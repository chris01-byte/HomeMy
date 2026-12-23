#!/usr/bin/env python3
"""B07 - Zustandsmodell der Start-, Halte- und Fehlerlogik der PMU Rev A3.

Die Verknuepfung aller SN74LVC-Gatter und Flipflops wird aus modell/bauteile.json (KiCad-Netzliste) gelesen, nicht abgetippt.
Die Zeitglieder sind nach Datenblatt nachgebaut:
  LTC2954-1   2954fb S. 3 (Zeiten), S. 5, 6, 8-11 (Ablauf)        LTC6993-1  Rev. F S. 4-5, 10, 12-14
  TPS3839K33/G33 SBVS193D S. 7-8                                   TPS3431S   SNVSB66A S. 5-6, 9-12
  LM74930-Q1  SNOSDF6 S. 6-9, 15-20 (EN, UVLO, FLT, Latch-off)     LT3014B    3014bfb S. 4
  DDR-30L-5   DDR-30-SPEC S. 2, Prüfbericht DDR-30L-5-rpt.pdf (Mean Well) S. 2, 3, 5: Eingangselko C5 680 uF/80 V,
              Setup höchstens 120 ms (Muster 27,2 ms), Anstieg höchstens 85 ms (Muster 7,2 ms), Haltezeit 21,8 ms bei 48 V und Volllast
  SN74LVC1G14/1G17 Schwellen: SCES218AA S. 7, SCES351Y S. 6 (bei 3,0 V und 4,5 V, auf 3,34 V interpoliert)
Aufruf: B07_zustandsmodell.py [szenario ...]    ohne Angabe: alle Szenarien; Ausgabe auf stdout (-> B07_zustandsmodell.txt)
"""
import json
import math
import sys
from pathlib import Path

A = Path(__file__).resolve().parent.parent
B = json.loads((A / 'modell/bauteile.json').read_text(encoding='utf-8'))
ms, us = 1e-3, 1e-6

# ---------------------------------------------------------------- Gatter aus der Netzliste
GATTER = {}
for ref, c in B.items():
    if c['mpn'].startswith('SN74LVC'):
        p = {v['name'].rsplit('_', 1)[0]: v['netz'] for v in c['pins'].values()}
        GATTER[ref] = (c['mpn'][:11], p)


def R(ref):
    w = B[ref]['wert'].split()[0].upper()
    w = w.replace('R', '.') if w.endswith('R') or (w[0].isdigit() and 'R' in w) else w
    for e, f in (('K', 1e3), ('M', 1e6)):
        if e in w:
            a, b = w.split(e)
            return float(a + ('.' + b if b else '')) * f
    return float(w.rstrip('.'))


# ---------------------------------------------------------------- Parameter: typisch, dazu Ecken
TYP = dict(
    # LTC2954 (S. 3); ONT 22 nF, PDT 1 uF nach t = C/1,56e-4 + 1 ms
    t_db_on=32 * ms, t_ont=142 * ms, t_blank=512 * ms, t_rel=32 * ms, t_db_off=32 * ms, t_intmin=32 * ms, t_pdt=6.411,
    t_lock=256 * ms, t_kill=30 * us, ltc_uv_f=2.3, ltc_uv_r=2.7, flanke_noetig=True,
    # LTC6993-1: 2^21 * 120k/50k * 1 us
    t_grant=5.0332, t_start6993=1.2 * ms,
    k33_f=2.93, k33_r=2.959, k33_td=200 * ms, g33_f=3.08, g33_r=3.111, g33_td=200 * ms, t_sup=20 * us,
    t_wd=1.6, t_wdrst=0.200,
    c254=1.0e-6, c202=10e-9, vtp=1.86, vtm=1.17,
    # LT3014B, Speisung
    v_aon=3.343, c_aon=2.95e-6, i_aon_ein=0.52e-3, i_aon_aus=0.175e-3, r_feed=9.98e3, c200=95e-9, v_do=0.25,
    # LM74930: Anlauf 175 us + C2*6,6 V/2,7 mA; Gate-Rampe; UVLO mit C6-Filter 9,91 kOhm * 47 uF; OV mit C7
    t_cap=2.6 * ms, t_gate=6 * ms, tau_uv=0.466, k_uv=10.1 / 533.1, uv_r=0.600, uv_f=0.550,
    k_ov=10 / 742., tau_ov=0.99e-3, ov_r=0.600, ov_f=0.550, en_r=0.8, en_f=0.7, flt_in_shutdown=0,
    # Last und Hochlauf hinter dem Hauptschalter (DDR-30L-5: 120 ms Setup, 85 ms Anstieg, EIN 18 V, AUS 17 V)
    c_sys=14.3e-6, c_in5=680e-6, c_pc=220e-6, p_pc=25.0, eta5=0.75, i5=0.30, c5=2000e-6, t_set5=0.120, t_rise5=0.085,
    v5_extern=None, t_boot=0.6, fw_ok=True, fw_haengt=False, t_fw_aus=1.0, c_batt=120e-9,
    fw_schutz=False, r_sw=0.0,
    # LM74930: Rückstromsperre (MODE = EN = high) über die Regelschleife an DGATE: rund 85 nF Gate, 0,15..0,4 V, 5/13,5 uA (S. 8) -> 1..6 ms;
    # so lange speist der Systembus den Akkuknoten nach einer Unterbrechung noch zurück
    t_rcb=1.5 * ms)


class LTC2954:
    def __init__(s, p):
        s.p, s.st, s.en, s.int_n, s.t0, s.pb_alt, s.kill_t = p, 'UVLO', 0, 1, 0., 1, None

    def aus(s, t):
        s.st, s.en, s.int_n, s.t0, s.kill_t = 'LOCK', 0, 1, t, None

    def step(s, t, v, pb, kill):
        p = s.p
        if s.st == 'UVLO':
            s.en, s.int_n = 0, 1
            if v > p['ltc_uv_r']:
                s.st, s.pb_alt = 'OFF', pb
            return
        if v < p['ltc_uv_f']:
            s.st, s.en, s.int_n = 'UVLO', 0, 1
            return
        if s.st in ('REL', 'ON', 'ODB', 'INT', 'PDT'):                       # KILL ueberwacht (nicht in BLANK)
            if kill:
                s.kill_t = None
            else:
                s.kill_t = t if s.kill_t is None else s.kill_t
                if t - s.kill_t >= p['t_kill']:
                    s.aus(t)
                    s.pb_alt = pb
                    return
        fall = s.pb_alt and not pb
        if s.st == 'OFF':
            if fall or (not pb and not p['flanke_noetig']):
                s.st, s.t0 = 'NDB', t
        elif s.st == 'NDB':
            if pb:
                s.st = 'OFF'
            elif t - s.t0 >= p['t_db_on'] + p['t_ont']:
                s.st, s.en, s.t0 = 'BLANK', 1, t
        elif s.st == 'BLANK':
            if t - s.t0 >= p['t_blank']:
                if not kill:
                    s.aus(t)
                else:
                    s.st, s.t0 = 'REL', t
        elif s.st == 'REL':                                                  # Loslassen des Starttasters entprellen
            if not pb:
                s.t0 = t
            elif t - s.t0 >= p['t_rel']:
                s.st = 'ON'
        elif s.st == 'ON':
            if not pb:
                s.st, s.t0 = 'ODB', t
        elif s.st == 'ODB':
            if pb:
                s.st = 'ON'
            elif t - s.t0 >= p['t_db_off']:
                s.st, s.int_n, s.t0 = 'INT', 0, t
        elif s.st == 'INT':
            if t - s.t0 >= p['t_intmin']:
                s.st, s.t0 = 'PDT', t
        elif s.st == 'PDT':
            if pb:
                s.st, s.int_n = 'ON', 1
            elif t - s.t0 >= p['t_pdt']:
                s.aus(t)
        elif s.st == 'LOCK':
            if t - s.t0 >= p['t_lock']:
                s.st = 'OFF'
        s.pb_alt = pb


class LTC6993:
    def __init__(s, p):
        s.p, s.st, s.out, s.t0, s.alt = p, 'POR', 0, 0., 0

    def step(s, t, v, trig):
        if v < 1.95:
            s.st, s.out, s.t0 = 'POR', 0, t
        elif s.st == 'POR':
            if t - s.t0 >= s.p['t_start6993']:
                s.st = 'IDLE'
        elif s.st == 'IDLE' and trig and not s.alt:
            s.st, s.out, s.t0 = 'AKTIV', 1, t
        elif s.st == 'AKTIV' and t - s.t0 >= s.p['t_grant']:
            s.st, s.out = 'IDLE', 0
        s.alt = trig


class TPS3839:
    def __init__(s, f, r, td, ts):
        s.f, s.r, s.td, s.ts, s.out, s.gut, s.schl = f, r, td, ts, 0, None, None

    def step(s, t, v):
        if v < s.f:
            s.schl = t if s.schl is None else s.schl
            if t - s.schl >= s.ts:
                s.out, s.gut = 0, None
        else:
            s.schl = None
            if s.out == 0:
                if v >= s.r:
                    s.gut = t if s.gut is None else s.gut
                    if t - s.gut >= s.td:
                        s.out = 1
                else:
                    s.gut = None


class TPS3431:
    def __init__(s, p):
        s.p, s.wdo, s.t0, s.alt, s.an = p, 0, 0., 0, False

    def step(s, t, v, wdi):
        if v < 1.8:
            s.wdo, s.an, s.t0 = 0, False, t
            return
        if not s.wdo:
            if t - s.t0 >= s.p['t_wdrst']:
                s.wdo, s.t0 = 1, t
        elif s.alt and not wdi:
            s.t0 = t
        elif t - s.t0 >= s.p['t_wd']:
            s.wdo, s.t0 = 0, t
        s.alt = wdi


class Netze(dict):
    """Netzwerte; ein Haftfehler in fest überstimmt jeden Treiber"""
    fest = {}

    def __setitem__(s, k, v):
        dict.__setitem__(s, k, s.fest.get(k, v))


class Modell:
    """Ein Lauf. reiz(m, t) setzt Eingaenge: m.taster, m.batt (V oder None = offen), m.oc, m.motion_flt, m.j22 ..."""

    def __init__(m, reiz, tend, batt=36.0, **kw):
        p = dict(TYP)
        p.update(kw)
        m.p, m.reiz, m.tend = p, reiz, tend
        m.taster, m.batt, m.oc, m.motion_flt, m.j22, m.v33_kurz = 0, batt, False, 1, 1, False
        m.en_j21, m.esp_reset = 1, False                                     # J21.5 gegen Masse; interner Reset des ESP32
        m.t = 0.
        m.v_b = m.v_ldo = m.v_aon = m.v_sys = m.v_in5 = m.v5 = m.v33 = 0.
        m.t_weg = None
        m.vuv = m.vov = 0.
        m.pbraw = m.crc = 0.
        m.oclatch = False
        m.lm_t = None
        m.uv = True
        m.ov = False
        m.t18 = None
        m.ltc = LTC2954(p)
        m.lt69 = LTC6993(p)
        m.u17 = TPS3839(p['k33_f'], p['k33_r'], p['k33_td'], p['t_sup'])
        m.u26 = TPS3839(p['g33_f'], p['g33_r'], p['g33_td'], p['t_sup'])
        m.wd = TPS3431(p)
        m.ff = {r: 0 for r, (t, _) in GATTER.items() if t == 'SN74LVC1G74'}
        m.clk = {r: 0 for r in m.ff}
        m.sch = {}
        m.n = Netze()
        m.esp = dict(an=False, t0=0., hold=0, aus_t=None, wdi=0, req=0, rst=0, weg=False, t_wdi=0., serve=False)
        m.log, m.alt = [], {}
        m.fest = {}                                                          # Haftfehler: Netz -> 0/1
        m.haupt_ein = []                                                     # Zeitpunkte, zu denen AON_WAKE_EN steigt

    # ---- Digitalteil: alle Gatter bis zum stabilen Zustand
    def schmitt(m, ref, v, vcc):
        k = vcc / 3.343 if vcc > 1.5 else 1.
        s = m.sch.get(ref, 0)
        s = 1 if v >= m.p['vtp'] * k else 0 if v <= m.p['vtm'] * k else s
        m.sch[ref] = s
        return s

    def settle(m):
        n = m.n
        va, v3 = m.v_aon, m.v33
        vcc = {'AON_3V3': va, 'V3V3': v3}
        n['LOGIC_GND'], n['AON_3V3'], n['V3V3'] = 0, int(va >= 0.9), int(v3 >= 0.9)      # an die eigene Versorgung gelegte Pins
        n['AON_RESET_N'], n['SW_RESET_N'] = m.u17.out, m.u26.out
        n['STARTUP_GRANT'] = m.lt69.out
        n['ESP_MAIN_HOLD_AON'] = m.esp['hold']
        n['ESP_MOTION_REQUEST'], n['ESP_MOTION_RESET'], n['ESP_WDI'] = m.esp['req'], m.esp['rst'], m.esp['wdi']
        n['ESP_CHIP_EN'] = m.u26.out & m.en_j21                                   # R218 1k: SW_RESET_N bleibt high (Rechnung 9)
        n['ESP_WDO_N'] = m.wd.wdo
        n['MOTION_FLT_N'], n['MOTION_TEMP_FLT_N'], n['CHOP_FAULT_N'] = m.motion_flt, 1, 1
        n['MOTION_PERMIT_RAW'] = m.j22 * n['V3V3']
        n['PB_RAW_N'], n['MAIN_CAPTURE_RC'] = m.pbraw, m.crc
        n['WAKE_EN_OD'] = va * 1e6 / 1.047e6 if m.ltc.en else 0.
        teil = 330. / 377. if n['SW_RESET_N'] else 1.
        n['MAIN_FAULT_N'] = 0. if m.flt_low else va * teil
        fest = n.fest = m.fest
        dict.update(n, fest)
        for _ in range(40):
            alt = dict(n)
            for ref, (typ, q) in GATTER.items():
                v = vcc[q['VCC']]
                if v < 0.9:                                                  # stromlos: Ausgang hochohmig, Pull-down
                    if typ == 'SN74LVC1G74':
                        n[q['Q']], n[q['Q_N']] = 0, 0
                        m.ff[ref] = 0
                    elif typ == 'SN74LVC2G00':
                        n[q['1Y']] = n[q['2Y']] = 0
                    else:
                        n[q['Y']] = 0
                    continue
                g = lambda k: n.get(q[k], 0)
                if typ == 'SN74LVC1G14':
                    x = g('A')
                    n[q['Y']] = 1 - (m.schmitt(ref, x, v) if isinstance(x, float) else int(bool(x)))
                elif typ == 'SN74LVC1G17':
                    x = g('A')
                    n[q['Y']] = m.schmitt(ref, x, v) if isinstance(x, float) else int(bool(x))
                elif typ == 'SN74LVC1G11':
                    n[q['Y']] = g('A') & g('B') & g('C')
                elif typ == 'SN74LVC1G32':
                    n[q['Y']] = g('A') | g('B')
                elif typ == 'SN74LVC2G00':
                    n[q['1Y']] = 1 - (g('1A') & g('1B'))
                    n[q['2Y']] = 1 - (g('2A') & g('2B'))
                elif typ == 'SN74LVC1G74':
                    pre, clr, ck = g('PRE_N'), g('CLR_N'), g('CLK')
                    if not clr and pre:
                        m.ff[ref] = 0
                    elif not pre:
                        m.ff[ref] = 1
                    elif ck and not m.clk[ref]:
                        m.ff[ref] = g('D')
                    m.clk[ref] = ck
                    n[q['Q']] = m.ff[ref]
                    n[q['Q_N']] = 1 - m.ff[ref] if (clr or pre) and (pre or clr) else 1
            if n == alt:
                break
        else:
            raise RuntimeError('Logik schwingt bei t=%.6f' % m.t)
        n['WAKE_KILL'] = 0 if n['MAIN_FAULT_LATCHED'] else n['KILL_HOLD_OR']

    # ---- ein Zeitschritt
    def step(m, dt):
        p, t = m.p, m.t
        m.reiz(m, t)
        n = m.n
        ein = n.get('AON_WAKE_EN', 0)
        # LM74930
        ven = m.v_aon * 0.5 if ein else 0.
        lm_an = m.lm_t is not None
        if not lm_an and ven > p['en_r'] and m.v_b > 4.0:
            m.lm_t = t
        elif lm_an and (ven < p['en_f'] or m.v_b < 2.1):
            m.lm_t, m.oclatch = None, False
        m.vuv += (m.v_b * p['k_uv'] - m.vuv) * (1 - math.exp(-dt / p['tau_uv']))
        m.vov += (m.v_b * p['k_ov'] - m.vov) * (1 - math.exp(-dt / p['tau_ov']))
        m.uv = m.vuv < (p['uv_r'] if m.uv else p['uv_f'])
        m.ov = m.vov > (p['ov_f'] if m.ov else p['ov_r'])
        if m.lm_t is None:
            m.uv = True if m.vuv < p['uv_r'] else m.uv                       # Vergleicher startet im Zustand "Unterspannung"
            m.flt_low, m.haupt = bool(p['flt_in_shutdown']), False
        else:
            if m.oc and t - m.lm_t > p['t_cap']:
                m.oclatch = True
            stoer = m.uv or m.ov or m.oclatch
            m.flt_low = stoer
            m.haupt = not stoer and t - m.lm_t > p['t_cap'] + p['t_gate']
        # Batterieknoten, AON-Speisung
        if m.batt is not None:
            m.v_b, m.t_weg = m.batt, None
        elif m.haupt and t - (m.t_weg if m.t_weg is not None else t) < p['t_rcb']:
            m.t_weg = t if m.t_weg is None else m.t_weg
            m.v_b = m.v_sys
        else:
            m.t_weg = t if m.t_weg is None else m.t_weg
            i = m.v_b / 533e3 + m.v_b / 742e3 + m.v_b / 1e6 + (0.7e-3 if m.lm_t is not None else 3e-6) + (m.v_b - m.v_ldo) / p['r_feed']
            m.v_b = max(0., m.v_b - i * dt / p['c_batt'])
            if m.haupt and m.v_b > m.v_sys:
                m.v_b = m.v_sys
        i_last = (p['i_aon_ein'] if ein else p['i_aon_aus']) * max(m.v_aon, 0) / 3.343
        i_feed = (m.v_b - m.v_ldo) / p['r_feed']
        kopf = m.v_ldo - m.v_aon - p['v_do'] * min(1, max(m.v_aon, 0) / 1.)
        i_ldo = 0.
        if kopf > 0 and m.v_aon <= p['v_aon']:
            i_ldo = min(30e-3, p['c_aon'] * (p['v_aon'] - m.v_aon) / dt + i_last, p['c200'] * kopf / dt + max(i_feed, 0))
        m.v_ldo = max(0., m.v_ldo + (i_feed - i_ldo) * dt / p['c200'])
        m.v_aon = max(0., m.v_aon + (i_ldo - i_last) * dt / p['c_aon'])
        # Systembus, 5-V-Wandler (eFuse leitet auch rueckwaerts: eine gemeinsame Kapazitaet), PC-Wandler
        c = p['c_sys'] + p['c_in5'] + p['c_pc']
        p5 = 0.                                                              # Eigenverbrauch am Bus: U3, U4 je 1,7 mA (SLVSE94G S. 6), U2, Teiler 30 uS
        if m.v_sys >= 18 and m.t18 is None:
            m.t18 = t
        if m.v_sys < 17:
            m.t18 = None
        v5soll = 0.
        if m.t18 is not None and t - m.t18 > p['t_set5']:
            v5soll = 5.0 * min(1., (t - m.t18 - p['t_set5']) / p['t_rise5'])
            p5 = 5.0 * p['i5'] / p['eta5'] if p['v5_extern'] is None else 0.  # Prüfstand: J10 leer, 5 V kommen von außen
        last = p5 + (p['p_pc'] if m.v_sys > 20 else 0.)
        if m.haupt and m.batt is not None:
            m.v_sys = m.v_b
        elif m.v_sys > 0:
            m.v_sys = max(0., m.v_sys - (last / max(m.v_sys, 5.) + m.v_sys * 30e-6 + (3.8e-3 if m.v_sys > 24 else 0.5e-3 if m.v_sys > 5 else 0)) * dt / c)
        if p['v5_extern'] is not None:
            m.v5 = p['v5_extern']
        elif v5soll > m.v5:
            m.v5 = v5soll
        elif v5soll < 5.0:
            m.v5 = max(0., m.v5 - p['i5'] * dt / p['c5']) if m.v5 > v5soll else m.v5
        m.v33 = 0. if m.v33_kurz else min(3.3, max(0., m.v5 - 0.1))
        # RC-Glieder
        rs = R('R205') + p['r_sw']
        ziel, rr = (m.v_aon * rs / (rs + R('R204')), 1 / (1 / rs + 1 / R('R204'))) if m.taster else (m.v_aon, R('R204'))
        m.pbraw += (ziel - m.pbraw) * (1 - math.exp(-dt / (rr * p['c202'])))
        ziel = m.v_aon if n.get('WAKE_RAW_EN', 0) else 0.
        m.crc += (ziel - m.crc) * (1 - math.exp(-dt / (R('R262') * p['c254'])))
        m.pbraw, m.crc = float(m.pbraw), float(m.crc)
        # Zeitglieder
        m.u17.step(t, m.v_aon)
        m.u26.step(t, m.v33)
        m.settle()
        m.ltc.step(t, m.v_aon, n['PB_LTC_N'], n['WAKE_KILL'])
        m.settle()
        m.lt69.step(t, m.v_aon, n['WAKE_RAW_EN'])
        m.wd.step(t, m.v33, n['ESP_WDI'])
        m.esp_step(t)
        m.settle()
        m.t += dt
        if n['AON_WAKE_EN'] and not m.alt.get('AON_WAKE_EN'):
            m.haupt_ein.append(t)
        for k in ('AON_RESET_N', 'BUTTON_ARMED', 'PB_LTC_N', 'WAKE_RAW_EN', 'STARTUP_GRANT', 'ESP_MAIN_HOLD_AON', 'WAKE_KILL',
                  'MAIN_CAPTURE_EN', 'MAIN_FAULT_ANY', 'MAIN_FAULT_LATCHED', 'SW_RESET_N', 'SW_POWER_SEEN', 'AON_WAKE_EN',
                  'MOTION_CLEAR_N', 'MOTION_ARMED', 'MOTION_GATE_EN', 'ESP_WDO_N'):
            if n[k] != m.alt.get(k):
                m.log.append((t, k, n[k]))
                m.alt[k] = n[k]
        for k, w in (('LTC', m.ltc.st), ('HAUPT', int(m.haupt)), ('INT_N', m.ltc.int_n)):
            if w != m.alt.get(k):
                m.log.append((t, k, w))
                m.alt[k] = w

    def esp_step(m, t):
        e, p = m.esp, m.p
        if m.esp_reset == 'cpu' and m.u26.out and m.en_j21:                  # CPU-Reset (esp_restart, Absturz): Ausgänge behalten ihren Pegel
            e['cpu'] = True                                                  # ESP-IDF v5.5 misc_system_api: "Peripherals ... are not reset"; TRM v1.8 S. 527
            return
        if e.pop('cpu', False):                                              # board_init(): Anforderung, Reset und WDI auf low, HOLD bleibt high
            e.update(req=0, rst=0, wdi=0, hold=1, serve=False, neu=t)
        lebt = m.u26.out and m.v33 > 2.8 and m.en_j21 and not m.esp_reset
        if not lebt:
            halt = p.get('pad_hold') and m.esp_reset and m.v33 > 2.8         # gpio_hold_en(IO14) übersteht nur interne Resets
            if halt:
                e.update(an=False, wdi=0, req=0, rst=0, aus_t=None)
                return
            e.update(an=False, hold=0, wdi=0, req=0, rst=0, aus_t=None, weg=False, serve=False)
            return
        if not e['an']:
            e.update(an=True, t0=t)
        if p['fw_haengt'] and e['hold']:
            return
        if not p['fw_ok'] or t - e['t0'] < p['t_boot']:
            return
        if not e['weg']:
            e['hold'] = 1
        if m.ltc.int_n == 0 and e['aus_t'] is None:
            e['aus_t'] = t
        if e['aus_t'] is not None and t - e['aus_t'] >= p['t_fw_aus']:
            e['hold'], e['weg'] = 0, True
        e['bus'] = e.get('bus') or m.v_sys > 0.9 * m.v_b > 20               # Bus war einmal oben
        if p['fw_schutz'] and e['hold'] and e['bus'] and t >= e.get('tast', 0.):  # Abhilfe: Regelschleife der Firmware alle 10 ms (main.c, tick % 10)
            e['tast'] = t + 10 * ms
            e['tief'] = e.get('tief', 0) + 1 if m.v_sys < m.v_b - 2.5 or m.v_b < 20 else 0
            if e['tief'] >= 2:                                               # zweimal nacheinander Bus > 2,5 V unter Akku -> HOLD lösen
                e['hold'], e['weg'] = 0, True
        if e['serve'] and t - e['t_wdi'] >= 10 * ms:
            e['wdi'], e['t_wdi'] = 1 - e['wdi'], t

    def lauf(m, fein=(), dt_f=20 * us, dt_g=400 * us):
        """fein: Liste (von, bis) mit kleinem Schritt; dazu automatisch fein nach jedem Ereignis und bei wegfallendem Akku"""
        letzte = 0
        while m.t < m.tend:
            nahe = (m.log and m.t - m.log[-1][0] < 12 * ms) or m.t < 30 * ms or m.batt is None or any(a <= m.t < b for a, b in fein) \
                or m.v_aon < m.p['v_aon'] - 0.05
            m.step(dt_f if nahe else dt_g)
        return m


def zeige(m, nur=None):
    for t, k, v in m.log:
        if nur is None or k in nur:
            print('      %9.4f s  %-20s %s' % (t, k, v))


WICHTIG = ('LTC', 'WAKE_RAW_EN', 'STARTUP_GRANT', 'ESP_MAIN_HOLD_AON', 'WAKE_KILL', 'MAIN_FAULT_LATCHED', 'SW_RESET_N', 'SW_POWER_SEEN',
           'AON_WAKE_EN', 'HAUPT', 'AON_RESET_N', 'BUTTON_ARMED', 'MOTION_ARMED', 'MOTION_GATE_EN', 'INT_N')


def druck(*iv):
    """Taster gedrueckt in den Intervallen (von, bis)"""
    return lambda t: any(a <= t < b for a, b in iv)


def prell(a, b, n=6, d=1.5 * ms):
    """Druck von a bis b mit Prellen am Anfang und Ende"""
    iv = [(a + 2 * i * d, a + (2 * i + 1) * d) for i in range(n)] + [(a + 2 * n * d, b)] + [(b + (2 * i + 1) * d, b + (2 * i + 2) * d) for i in range(n)]
    return druck(*iv)


SZ = {}


def szen(name, titel, soll):
    def w(f):
        SZ[name] = (titel, soll, f)
        return f
    return w


def einfach(tast, tend, batt=lambda t: 36.0, oc=lambda t: False, extra=None, **kw):
    def reiz(m, t):
        m.taster, m.batt, m.oc = int(tast(t)), batt(t), oc(t)
        if extra:
            extra(m, t)
    return Modell(reiz, tend, **kw).lauf()


def an(m):
    return m.n['AON_WAKE_EN']


@szen('S01', 'Akku anstecken, Taster offen, 3 s warten', 'bleibt aus')
def s01():
    m = einfach(lambda t: False, 3.0)
    return m, m.haupt_ein == []


@szen('S02', 'Akku mit gedrücktem Taster anstecken, erst nach 4 s loslassen, bei 5 s neu drücken', 'kein Start vor dem neuen Druck')
def s02():
    m = einfach(prell(0, 4.0), 8.0)
    m2 = einfach(lambda t: prell(0, 4.0)(t) or prell(5.0, 5.5)(t), 8.0)
    return m2, m.haupt_ein == [] and len(m2.haupt_ein) == 1 and m2.haupt_ein[0] > 5.0


@szen('S03', 'Kurzer Druck (0,5 s) bei 2 s, ESP32 übernimmt', 'ein, bleibt nach Ende des Startfensters ein')
def s03():
    m = einfach(prell(2.0, 2.5), 9.0)
    return m, len(m.haupt_ein) == 1 and an(m) == 1


@szen('S04', 'Kurzer Druck, ESP32 übernimmt nicht', 'aus nach 4,80-5,27 s, kein Neustart')
def s04():
    m = einfach(prell(2.0, 2.5), 10.0, fw_ok=False)
    return m, len(m.haupt_ein) == 1 and an(m) == 0


@szen('S05', 'Tastimpuls 100 ms (kürzer als die Entprellung)', 'kein Start')
def s05():
    m = einfach(druck((2.0, 2.1)), 4.0)
    return m, m.haupt_ein == []


@szen('S06', 'Taster nach dem Start 12 s gehalten', 'startet, schaltet durch den Startdruck nicht wieder ab')
def s06():
    m = einfach(druck((2.0, 14.0)), 15.0)
    return m, len(m.haupt_ein) == 1 and an(m) == 1


@szen('S07', 'Kurzer Druck im Betrieb (0,3 s), Firmware löst nach 1 s die Selbsthaltung', 'INT, geordnet aus, bleibt aus')
def s07():
    m = einfach(lambda t: prell(2.0, 2.5)(t) or prell(9.0, 9.3)(t), 13.0)
    return m, len(m.haupt_ein) == 1 and an(m) == 0


@szen('S08', 'Kurzer Druck im Betrieb, Firmware hängt (HOLD dauernd high)', 'bleibt ein (nur Bitte)')
def s08():
    m = einfach(lambda t: prell(2.0, 2.5)(t) or prell(9.0, 9.3)(t), 13.0, fw_haengt=True)
    return m, len(m.haupt_ein) == 1 and an(m) == 1


@szen('S09', 'Langer Druck im Betrieb, HOLD hängt high, danach Taster weiter gedrückt', 'aus nach tPD,min + tPDT, kein Wiederanlauf')
def s09():
    m = einfach(lambda t: prell(2.0, 2.5)(t) or prell(9.0, 22.0)(t), 23.0, fw_haengt=True)
    t_aus = [t for t, k, v in m.log if k == 'AON_WAKE_EN' and v == 0][-1]
    print('      Abschaltung %.2f s nach Druckbeginn' % (t_aus - 9.0))
    return m, len(m.haupt_ein) == 1 and an(m) == 0


@szen('S10', 'Überstrom/Kurzschluss (LM74930 verriegelt, FLT dauernd low) im Betrieb bei 9 s', 'aus, bleibt aus; neuer Druck startet')
def s10():
    m = einfach(lambda t: prell(2.0, 2.5)(t) or prell(12.0, 12.5)(t), 19.0, oc=lambda t: 9.0 <= t < 9.001)
    return m, len(m.haupt_ein) == 2 and m.haupt_ein[1] > 12.0


@szen('S11', 'Kurzschluss liegt schon beim Einschalten an (während der Startmaske)', 'nach Ablauf der Maske verriegelt, aus nach KILL-Ausblendung')
def s11():
    m = einfach(prell(2.0, 2.5), 9.0, oc=lambda t: t > 1.0, t_cap=0.5 * ms)
    return m, len(m.haupt_ein) == 1 and an(m) == 0


@szen('S12', 'Fehler im Startfenster (0,3 s nach EN), Taster 3,2 s später erneut', 'zweiter Start erhält nur das Restfenster')
def s12():
    m = einfach(lambda t: prell(2.0, 2.4)(t) or prell(5.9, 6.4)(t), 13.0, oc=lambda t: 2.5 <= t < 2.501)
    g = [t for t, k, v in m.log if k == 'STARTUP_GRANT']
    print('      Startfenster aktiv %.2f-%.2f s; EN-Flanken %s; am Ende %s' % (g[1], g[2], ['%.2f' % x for x in m.haupt_ein], 'ein' if an(m) else 'aus'))
    return m, len(m.haupt_ein) == 2


@szen('S13', '3,3-V-Einbruch 5 ms im Betrieb (9 s)', 'Hauptlatch, aus, kein Neustart')
def s13():
    m = einfach(prell(2.0, 2.5), 13.0, extra=lambda m, t: setattr(m, 'v33_kurz', 9.0 <= t < 9.005))
    return m, len(m.haupt_ein) == 1 and an(m) == 0


@szen('S14', '3,3-V-Einbruch 5 ms innerhalb des Startfensters (3,5 s, nach SW_RESET_N)', 'Hauptlatch, aus, kein Neustart aus dem Restfenster')
def s14():
    m = einfach(prell(2.0, 2.5), 10.0, extra=lambda m, t: setattr(m, 'v33_kurz', 3.5 <= t < 3.505))
    return m, len(m.haupt_ein) == 1 and an(m) == 0


@szen('S15', 'Wie S14, aber 5 V fremdgespeist (Prüfstand, J11): 3,3 V stand schon vor dem Tastendruck', 'Einbruch wird erkannt?')
def s15():
    m = einfach(prell(2.0, 2.5), 10.0, v5_extern=5.0, extra=lambda m, t: setattr(m, 'v33_kurz', 3.5 <= t < 3.505))
    print('      SW_POWER_SEEN vor dem Einbruch: %d' % [v for t, k, v in m.log if k == 'SW_POWER_SEEN' and t < 3.5][-1])
    return m, an(m) == 0


@szen('S16', 'Unterspannung: Akku 28 V ab 9 s', 'aus nach dem UVLO-Filter, kein Neustart bei Erholung auf 33 V')
def s16():
    m = einfach(prell(2.0, 2.5), 16.0, batt=lambda t: 36.0 if t < 9 else 28.0 if t < 12 else 33.0)
    return m, len(m.haupt_ein) == 1 and an(m) == 0


@szen('S17', 'Akku 1 s weg (im Betrieb) und wieder da', 'bleibt aus')
def s17():
    m = einfach(prell(2.0, 2.5), 14.0, batt=lambda t: None if 9.0 <= t < 10.0 else 36.0)
    return m, len(m.haupt_ein) == 1 and an(m) == 0


@szen('S18', 'Watchdog: Latch gesetzt, dann bleibt WDI ab 10 s aus', 'MOTION_ARMED fällt nach 1,36-1,84 s, kommt nicht wieder')
def s18():
    def extra(m, t):
        e = m.esp
        if e['hold']:
            e['serve'] = t < 10.0
            e['rst'] = int(9.0 <= t < 9.02)
            e['req'] = int(t >= 9.05)
    m = einfach(prell(2.0, 2.5), 14.0, extra=extra)
    ab = [t for t, k, v in m.log if k == 'MOTION_ARMED']
    print('      MOTION_ARMED: gesetzt %.3f s, gelöscht %.3f s' % (ab[-2], ab[-1]))
    return m, m.n['MOTION_ARMED'] == 0 and m.n['MOTION_GATE_EN'] == 0


@szen('S19', 'Tastendruck 0,4 s nach dem Anstecken eines Akkus mit 36 V (UVLO-Filter C6 noch nicht geladen)', 'Start?')
def s19():
    m = einfach(prell(0.40, 0.75), 6.0)
    print('      UVLO-Pin beim Einschalten %.3f V (Schwelle steigend 0,600 V)' % (36 * TYP['k_uv'] * (1 - math.exp(-m.haupt_ein[0] / TYP['tau_uv'])) if m.haupt_ein else 0))
    return m, len(m.haupt_ein) == 1 and an(m) == 1


@szen('S20', 'Beide Ereignisse gleichzeitig: Hauptfehler genau beim Loslassen von HOLD (kurzer Druck, 1 s später)', 'aus, bleibt aus')
def s20():
    m = einfach(lambda t: prell(2.0, 2.5)(t) or prell(9.0, 9.3)(t), 14.0, oc=lambda t: 10.03 <= t < 10.05)
    return m, len(m.haupt_ein) == 1 and an(m) == 0


@szen('S21', 'Schnelles Wiedereinschalten: HOLD gelöst (10,03 s), neuer Druck 0,3 s später, 3,3 V steht noch (PC aus; 680 uF am 5-V-Wandler, 540 uF am PC-Wandler angenommen)', 'neuer Start normal?')
def s21():
    m = einfach(lambda t: prell(2.0, 2.5)(t) or prell(9.0, 9.2)(t) or prell(10.34, 10.9)(t), 19.0, p_pc=0.0, i5=0.15, c_pc=540e-6)
    seen = [(round(t, 2), k, v) for t, k, v in m.log if k in ('SW_POWER_SEEN', 'SW_RESET_N') and t > 1]
    print('      ', seen, ' EN-Flanken', ['%.2f' % x for x in m.haupt_ein], ' Ende:', 'ein' if an(m) else 'aus')
    return m, len(m.haupt_ein) == 2 and an(m) == 1


@szen('S22', 'Wie S12, aber zweiter Druck 4,0 s nach dem ersten Start', 'zweiter Start erhält nur das Restfenster')
def s22():
    m = einfach(lambda t: prell(2.0, 2.4)(t) or prell(6.2, 6.7)(t), 14.0, oc=lambda t: 2.5 <= t < 2.501)
    g = [t for t, k, v in m.log if k == 'STARTUP_GRANT']
    print('      Startfenster aktiv %.2f-%.2f s; EN-Flanken %s; am Ende %s' % (g[1], g[2], ['%.2f' % x for x in m.haupt_ein], 'ein' if an(m) else 'aus'))
    return m, len(m.haupt_ein) == 2 and an(m) == 1


def motion(m, t, an_ab=9.0, req=None):
    e = m.esp
    if e['hold'] and e['an'] and t - e['t0'] >= m.p['t_boot']:
        e['serve'] = True
        e['rst'] = int(an_ab <= t < an_ab + .02)
        e['req'] = int(t >= an_ab + .05) if req is None else req


@szen('S23', 'EN an J21 im Betrieb 100 ms gegen Masse (Service-Reset), Motion war freigegeben', 'Motion aus, HOLD weg, ganzer Roboter aus, kein Hauptlatch nötig')
def s23():
    def x(m, t):
        motion(m, t)
        m.en_j21 = 0 if 11.0 <= t < 11.1 else 1
    m = einfach(prell(2.0, 2.5), 14.0, extra=x)
    print('      MAIN_FAULT_LATCHED je gesetzt: %s' % any(k == 'MAIN_FAULT_LATCHED' and v for _, k, v in m.log))
    return m, an(m) == 0 and m.n['MOTION_GATE_EN'] == 0


@szen('S24', 'Core-/System-Reset des ESP32 (RTC-Watchdog, Brownout) bei 11 s: Ausgänge hochohmig, ohne Haltefunktion', 'Motion aus, ganzer Roboter aus')
def s24():
    def x(m, t):
        motion(m, t)
        m.esp_reset = 11.0 <= t < 11.01
    m = einfach(prell(2.0, 2.5), 14.0, extra=x)
    return m, an(m) == 0 and m.n['MOTION_GATE_EN'] == 0


@szen('S25', 'Interner Reset mit gehaltenem IO14 (Update-Neustart FW-83), Startzeit 0,6 s, WDI danach sofort wieder', 'Hauptschalter bleibt ein; bleibt U27 gesetzt?')
def s25():
    def x(m, t):
        motion(m, t, req=0)
        m.esp_reset = 11.0 <= t < 11.01
    m = einfach(prell(2.0, 2.5), 14.0, extra=x, pad_hold=True)
    print('      MOTION_ARMED nach dem Neustart: %d (Latch überlebt den internen Reset, Gate nur über IO11 gesperrt)' % m.n['MOTION_ARMED'])
    return m, an(m) == 1 and m.n['MOTION_GATE_EN'] == 0


@szen('S26', 'IO11 (Anforderung) hängt high; J22 öffnet bei 11 s für 50 ms und schließt wieder', 'Motion aus, kein Wiederanlauf ohne neue Reset-Flanke')
def s26():
    def x(m, t):
        motion(m, t, req=1)
        m.j22 = 0 if 11.0 <= t < 11.05 else 1
    m = einfach(prell(2.0, 2.5), 13.0, extra=x)
    return m, an(m) == 1 and m.n['MOTION_GATE_EN'] == 0 and m.n['MOTION_ARMED'] == 0


@szen('S27', 'Software-Stopp: IO11 geht bei 11 s auf low, Watchdog wird weiter bedient', 'Gate zu; bleibt U27 gesetzt?')
def s27():
    def x(m, t):
        motion(m, t, req=int(9.05 <= t < 11.0))
    m = einfach(prell(2.0, 2.5), 15.0, extra=x)
    print('      MOTION_ARMED 4 s nach dem Stopp: %d' % m.n['MOTION_ARMED'])
    return m, m.n['MOTION_GATE_EN'] == 0


def absturz(bis):
    def x(m, t):
        e = m.esp
        if t < 11.0:
            motion(m, t)
        m.esp_reset = 'cpu' if 11.0 <= t < bis else False
        if t >= bis + .1 and 'neu' in e:                                     # Lebenszeichen wieder gültig (alle 100 ms): WDI wird wieder bedient
            e['serve'] = True
    return x


@szen('S28', 'Absturz oder esp_restart() bei 11 s mit freigegebenem Motion-Gate, board_init() nach 0,7 s', 'laut E12/WAKE_IO: HOLD fällt, alles aus')
def s28():
    m = einfach(prell(2.0, 2.5), 14.0, extra=absturz(11.7))
    g = [(t, v) for t, k, v in m.log if k == 'MOTION_GATE_EN' and t > 9]
    print('      Hauptschalter danach %s; Motion-Gate noch %.2f s nach dem Absturz offen; MOTION_ARMED am Ende %d' % ('ein' if an(m) else 'aus', g[-1][0] - 11.0, m.n['MOTION_ARMED']))
    return m, an(m) == 0


@szen('S29', 'Absturz mit Neustartschleife vor board_init() (Ausgänge bleiben stehen)', 'Watchdog U51 löscht U27')
def s29():
    m = einfach(prell(2.0, 2.5), 14.0, extra=absturz(99.))
    g = [(t, v) for t, k, v in m.log if k == 'MOTION_GATE_EN' and t > 9]
    print('      Hauptschalter danach %s; Motion-Gate %.2f s nach dem Absturz zu (nur durch U51)' % ('ein' if an(m) else 'aus', g[-1][0] - 11.0))
    return m, m.n['MOTION_GATE_EN'] == 0


if __name__ == '__main__':
    print('Gatter aus der Netzliste:')
    for r in sorted(GATTER, key=lambda x: int(x[1:])):
        t, q = GATTER[r]
        print('  %-4s %-12s %s' % (r, t, '  '.join('%s=%s' % (k, v) for k, v in q.items() if k not in ('GND', 'NC', 'VCC') and not v.startswith('unconn'))), '| VCC', q['VCC'])
    wahl = sys.argv[1:] or sorted(SZ)
    for s in wahl:
        titel, soll, f = SZ[s]
        print('\n%s  %s\n      Soll: %s' % (s, titel, soll))
        m, ok = f()
        zeige(m, WICHTIG)
        print('      -> %s' % ('wie beabsichtigt' if ok else 'ABWEICHUNG'))
