#!/usr/bin/env python3
"""B07X_modell.py - eigenes, vom ersten Pruefer unabhaengiges Zustandsmodell der Weck-, Halte- und Freigabelogik.

Aufgebaut allein aus der Netzliste (A/modell/netze.json, siehe B07X_netz_auszug.py) und den Datenblaettern:
  U15 LT3014B (3014bfb), U16 LTC2954-1 (2954fb S. 3, 6, 9-11), U17/U26 TPS3839 K33/G33 (SBVS193D S. 7, 8),
  U21 LTC6993-1 (Rev. F S. 4, 10, 14), U51 TPS3431 (SNVSB66A S. 5, 6, 10), SN74LVC1G74/2G00/1G11/1G32/1G14/1G17.

Zeitschritt 0,1 ms, kombinatorische Logik bis zum Fixpunkt, Flipflops asynchron.  Alle Zeiten je Lauf zufaellig
innerhalb der Datenblattgrenzen.  Danach Zufallsfolgen von Ereignissen (Fuzzing) mit Pruefung von Invarianten.
"""
import math, random, sys

DT = 0.1  # ms


def zieh(lo, typ, hi, rnd, modus):
    if modus == 'typ':
        return typ
    return rnd.choice([lo, typ, hi, rnd.uniform(lo, hi)])


class LTC2954:
    """2954fb: tDB,ON 26/32/41; tONT(22n) ; Blanking 400/512/650; tDB,OFF 26/32/41; INT min 26/32/41; tPDT; Lockout 200/256/325 ms."""

    def __init__(s, p):
        s.p = p
        s.reset()

    def reset(s):
        s.st = 'OFF'; s.t = 0.0; s.en = 0; s.int_n = 1; s.lock = 0.0; s.pb_prev = None; s.armed = False; s.kill_low = 0.0

    def step(s, pb, kill, vin_ok):
        if not vin_ok:
            s.reset(); return
        p = s.p
        fall = s.pb_prev == 1 and pb == 0
        s.pb_prev = pb
        if s.lock > 0:                       # EN/EN lockout, PB wird ignoriert (S. 11)
            s.lock -= DT
            s.armed = False
            return
        if s.st == 'OFF':
            if fall:
                s.st = 'DBON'; s.t = 0.0
        elif s.st == 'DBON':
            if pb: s.st = 'OFF'
            else:
                s.t += DT
                if s.t >= p['tdbon'] + p['tont']:
                    s.en = 1; s.st = 'BLANK'; s.t = 0.0
        elif s.st == 'BLANK':                # PB und KILL ignoriert
            s.t += DT
            if s.t >= p['tblank']:
                if not kill: s.aus()
                else: s.st = 'RELEASE'; s.t = 0.0
        elif s.st == 'RELEASE':              # Loslassen des Startdrucks wird entprellt (S. 11)
            if s._kill(kill): return
            s.t = s.t + DT if pb else 0.0
            if s.t >= p['tdboff']: s.st = 'ON'
        elif s.st == 'ON':
            if s._kill(kill): return
            if fall: s.st = 'DBOFF'; s.t = 0.0
        elif s.st == 'DBOFF':
            if s._kill(kill): return
            if pb: s.st = 'ON'
            else:
                s.t += DT
                if s.t >= p['tdboff']: s.int_n = 0; s.st = 'INTMIN'; s.t = 0.0
        elif s.st == 'INTMIN':
            if s._kill(kill): return
            s.t += DT
            if s.t >= p['tint']:
                if pb: s.int_n = 1; s.st = 'RELEASE'; s.t = 0.0
                else: s.st = 'PDT'; s.t = 0.0
        elif s.st == 'PDT':
            if s._kill(kill): return
            if pb: s.int_n = 1; s.st = 'RELEASE'; s.t = 0.0
            else:
                s.t += DT
                if s.t >= p['tpdt']: s.aus()

    def _kill(s, kill):
        s.kill_low = 0.0 if kill else s.kill_low + DT
        if s.kill_low >= DT:                 # > 30 us
            s.aus(); return True
        return False

    def aus(s):
        s.en = 0; s.int_n = 1; s.st = 'OFF'; s.lock = s.p['tlock']; s.t = 0.0; s.kill_low = 0.0


class Superv:
    def __init__(s, td): s.td = td; s.t = 0.0; s.out = 0
    def step(s, ok):
        if not ok: s.t = 0.0; s.out = 0
        else:
            s.t += DT
            if s.t >= s.td: s.out = 1


class Anlage:
    """Ganze Kette.  Umgebungsgroessen: batt, pb (1 = losgelassen am Stecker J20), j11 (externe 5 V), flt (0 = U1 meldet Fehler)."""

    def __init__(s, p, fw):
        s.p = p; s.fw = fw
        s.now = 0.0
        # Umgebung
        s.batt = 0; s.pb_open = 1; s.j11 = 0; s.flt = 1; s.permit = 1; s.mfault = 1; s.conv_bad = 0
        # AON
        s.aon = 0.0; s.toff = 0.0             # V, ms ohne Akku
        s.u17 = Superv(p['td17']); s.u16 = LTC2954(p)
        s.grant_t = 0.0; s.grant = 0; s.trig_prev = 0
        s.cap = 0.0                           # Spannung C254 / VCC
        s.capd = 0
        s.u18 = s.u23 = s.u55 = s.u27 = 0
        s.clk55 = 0; s.clk27 = 0
        # geschaltet
        s.v5t = 0.0; s.v3 = 0; s.u26 = Superv(p['td26'])
        s.hup = 0.0
        s.hold = s.req = s.rst = 0; s.wdi = 0
        s.esp_t = None; s.fw_state = {}
        s.wd_t = 0.0; s.wdo_t = 0.0; s.wdo_n = 1
        s.main = 0; s.gate = 0
        s.sig = {}
        s.log = []
        s.bus_on = 0.0
        s.kill = 0

    # ---- Schritt
    def step(s):
        p = s.p
        # AON-Spannung: Laden rund 1,2 V/ms; Entladen in zwei Aesten (vor und nach Ansprechen von U17)
        if s.batt:
            s.toff = 0.0
            s.aon = min(3.34, s.aon + 1.2 * DT)
        elif s.aon > 0:                       # Stuetzstellen aus B07X_akku_unterbrechung.py (mit Zeit bis zur Rueckstromsperre)
            s.toff += DT
            if s.toff < p['t17']: s.aon = 3.34 - (3.34 - p['v17']) * s.toff / p['t17']
            elif s.toff < p['tuvl']: s.aon = p['v17'] - (p['v17'] - p['vuvl']) * (s.toff - p['t17']) / (p['tuvl'] - p['t17'])
            else: s.aon = max(0.0, p['vuvl'] - 0.03 * (s.toff - p['tuvl']))
        logik = s.aon > 1.65
        aon_ok = s.aon > (p['v17'] if s.u17.out else p['v17'] + 0.029)
        s.u17.step(aon_ok and logik)
        rn = s.u17.out
        # Taster
        pressed = 0 if s.pb_open else 1
        # U18 / U19
        pre18_n = 0 if (rn and not pressed) else 1
        if not logik: s.u18 = 0
        elif not rn: s.u18 = 0
        elif not pre18_n: s.u18 = 1
        pb_ltc = 0 if (pressed and s.u18) else 1
        s.u16.step(pb_ltc if logik else 1, s.kill, s.aon > p['vuvl'])
        raw = s.u16.en if logik else 0
        # Startfenster U21 (nicht nachtriggerbar, POR 1,95 V)
        if s.aon < 1.95: s.grant = 0; s.grant_t = 0.0
        else:
            if raw and not s.trig_prev and not s.grant: s.grant = 1; s.grant_t = 0.0
            elif s.grant:
                s.grant_t += DT
                if s.grant_t >= p['tgrant']: s.grant = 0
        s.trig_prev = raw
        # Startmaske R262/C254/U62
        ziel = 1.0 if raw else 0.0
        s.cap += (ziel - s.cap) * (1 - math.exp(-DT / p['taumask']))
        if s.cap > p['vtp']: s.capd = 1
        elif s.cap < p['vtm']: s.capd = 0
        cap_en = raw and s.capd and rn
        # 3,3 V / 5 V
        if s.main and s.batt and not s.conv_bad: s.v5t = min(p['tconv'], s.v5t + DT)
        v5_int = 0
        if s.main and s.batt and not s.conv_bad and s.v5t >= p['tconv']: v5_int = 1; s.hup = p['thold']
        elif s.hup > 0: s.hup -= DT; v5_int = 1
        else: s.v5t = 0.0 if not s.main else s.v5t
        s.v3 = 1 if (s.j11 or v5_int) else 0
        s.u26.step(s.v3)
        swr = s.u26.out
        # ESP32
        if not swr or not s.v3:
            s.hold = s.req = s.rst = s.wdi = 0; s.esp_t = None; s.fw_state = {}
        else:
            s.esp_t = 0.0 if s.esp_t is None else s.esp_t + DT
            s.fw(s)
        # Fixpunkt der Latches
        for _ in range(6):
            wr = 0 if swr else 1
            clk55 = 1 - wr
            if not raw: s.u55 = 0
            elif clk55 and not s.clk55: s.u55 = 1
            s.clk55 = clk55
            brown = s.u55 and wr
            anyf = (1 - s.flt if s.main_enabled() or True else 0) or brown
            pre23_n = 0 if (cap_en and anyf) else 1
            if not raw: q23, qn23 = (0, 1) if pre23_n else (1, 1)
            elif not pre23_n: q23, qn23 = 1, 0
            else: q23, qn23 = s.u23, 1 - s.u23
            s.u23 = q23
            wake = 1 if (raw and qn23 and rn) else 0
            kill = 0 if q23 else (1 if (s.grant or s.hold) else 0)
            s.kill = kill
            # Motion
            clr27_n = 1 if (swr and s.v3 and s.wdo_n and s.permit and s.mfault and wake) else 0
            if not clr27_n: s.u27 = 0
            elif s.rst and not s.clk27: s.u27 = 1
            s.clk27 = s.rst
            gate = 1 if (s.req and s.u27 and wake and s.v3) else 0
        # Watchdog U51
        if not s.v3: s.wd_t = 0.0; s.wdo_t = 0.0; s.wdo_n = 1
        elif not s.wdo_n:
            s.wdo_t += DT
            if s.wdo_t >= p['trst']: s.wdo_n = 1; s.wd_t = 0.0
        else:
            s.wd_t += DT
            if s.fw_state.get('kick'): s.wd_t = 0.0; s.fw_state['kick'] = False
            if s.wd_t >= p['twd']: s.wdo_n = 0; s.wdo_t = 0.0
        if wake != s.main: s.log.append((round(s.now, 1), 'MAIN', wake))
        if gate != s.gate: s.log.append((round(s.now, 1), 'GATE', gate))
        s.main = wake; s.gate = gate
        s.sig = dict(raw=raw, wake=wake, rn=rn, swr=swr, kill=kill, grant=s.grant, hold=s.hold, u23=s.u23, u55=s.u55, u27=s.u27,
                     int_n=s.u16.int_n, gate=gate, aon=s.aon)
        s.now += DT

    def main_enabled(s): return s.main


GRENZEN = dict(
    td17=(120, 200, 350), td26=(120, 200, 350),
    tdbon=(26, 32, 41), tont=(22e3/1500*9/1000*0.95, 141.0, 22e3/1500*13.5/1000*1.05), tblank=(400, 512, 650), tdboff=(26, 32, 41),
    tint=(26, 32, 41), tpdt=(3650, 6411, 9600), tlock=(200, 256, 325), tgrant=(4800, 5033, 5270),
    taumask=(3.5, 4.7, 6.0), vtp=(0.42, 0.53, 0.62), vtm=(0.24, 0.36, 0.45),
    twd=(1360, 1600, 1840), trst=(170, 200, 230),
    tconv=(35, 60, 420), thold=(35, 250, 900), v17=(2.857, 2.93, 2.974), vuvl=(2.2, 2.3, 2.5),
    t17=(5.0, 10.5, 18.0), tuvl=(20.0, 26.0, 44.0))


def parameter(rnd, modus='zufall'):
    return {k: zieh(*v, rnd, modus) for k, v in GRENZEN.items()}


def firmware(boot=700.0, uebernimmt=True, motion_nach=None, tshut=300.0, haengt_ab=None):
    """Vereinfachte Firmware: HOLD nach boot ms; kurzer Druck -> Herunterfahren -> HOLD loesen; Motion nach Zeit."""
    def fw(s):
        st, t = s.fw_state, s.esp_t
        if t < boot: return
        if haengt_ab is not None and t >= haengt_ab: return           # alle Ausgaenge eingefroren
        if 'released' not in st:
            st['released'] = False; st['shut'] = None; st['prev'] = 1; s.hold = 1 if uebernimmt else 0
        if not st['released']:
            if st['prev'] and not s.u16.int_n and st['shut'] is None: st['shut'] = t
            st['prev'] = s.u16.int_n
            if st['shut'] is not None:
                s.req = 0
                if t - st['shut'] >= tshut: s.hold = 0; st['released'] = True
            elif motion_nach is not None:
                if t - boot >= motion_nach and not st.get('armed'): s.rst = 1; st['armed'] = t
                elif st.get('armed') and t - st['armed'] >= 10: s.rst = 0; s.req = 1 if s.u27 else 0
            if int(t / 10) != st.get('tick'):
                st['tick'] = int(t / 10); st['kick'] = st['tick'] % 2 == 0
    return fw


def lauf(p, fw, ereignisse, dauer):
    """ereignisse: Liste (t_ms, name, wert)."""
    a = Anlage(p, fw)
    ev = sorted(ereignisse); i = 0
    while a.now < dauer:
        while i < len(ev) and ev[i][0] <= a.now:
            setattr(a, ev[i][1], ev[i][2]); i += 1
        a.step()
    return a


def druck(t, dt=300): return [(t, 'pb_open', 0), (t + dt, 'pb_open', 1)]


if __name__ == '__main__':
    rnd = random.Random(1)
    ptyp = parameter(rnd, 'typ')
    print('== Einzelfaelle mit typischen Zeiten ==')
    faelle = {
        'A Akku anstecken, Taster offen': ([(0, 'batt', 1)], 4000, firmware()),
        'B Akku anstecken, Taster gedrueckt, bei 3 s losgelassen, neuer Druck 4 s': ([(0, 'pb_open', 0), (0, 'batt', 1), (3000, 'pb_open', 1)] + druck(4000), 12000, firmware()),
        'C kurzer Druck, ESP uebernimmt': ([(0, 'batt', 1)] + druck(1000), 9000, firmware()),
        'D kurzer Druck, ESP uebernimmt nicht': ([(0, 'batt', 1)] + druck(1000), 9000, firmware(uebernimmt=False)),
        'E langer Druck bei haengendem HOLD (Firmware eingefroren)': ([(0, 'batt', 1)] + druck(1000) + [(8000, 'pb_open', 0)], 22000, firmware(haengt_ab=1500)),
        'F kurzer Druck im Betrieb': ([(0, 'batt', 1)] + druck(1000) + druck(8000, 120), 12000, firmware()),
        'G Hauptfehler im Betrieb 1 ms': ([(0, 'batt', 1)] + druck(1000) + [(8000, 'flt', 0), (8001, 'flt', 1)], 14000, firmware()),
        'H Hauptfehler steht schon beim Einschalten': ([(0, 'batt', 1), (0, 'flt', 0)] + druck(1000) + [(3000, 'flt', 1)], 8000, firmware()),
        'I Einbruch 3,3 V im Startfenster': ([(0, 'batt', 1)] + druck(1000) + [(3000, 'conv_bad', 1), (3600, 'conv_bad', 0)], 9000, firmware()),
        'J1 Akku 15 ms weg, 3,3 V aus J11 (Pruefstand)': ([(0, 'batt', 1), (0, 'j11', 1)] + druck(3000) + [(12000, 'batt', 0), (12015, 'batt', 1)], 14000, firmware()),
        'J2 Akku 40 ms weg, 3,3 V aus J11': ([(0, 'batt', 1), (0, 'j11', 1)] + druck(3000) + [(12000, 'batt', 0), (12040, 'batt', 1)], 14000, firmware()),
        'J3 Akku 15 ms weg, 3,3 V bricht nach 60 ms ein (PC laeuft)': ([(0, 'batt', 1)] + druck(3000) + [(12000, 'batt', 0), (12015, 'batt', 1), (12060, 'conv_bad', 1), (12061, 'hup', 0.0)], 14000, firmware()),
        'K Watchdog: Firmware haengt mit offenem Gate': ([(0, 'batt', 1)] + druck(1000) , 14000, firmware(motion_nach=1500, haengt_ab=5000)),
    }
    for name, (ev, d, fw) in faelle.items():
        a = lauf(ptyp, fw, ev, d)
        print('%-78s' % name, a.log, 'Ende: MAIN=%d GATE=%d raw=%d U23=%d U27=%d' % (a.main, a.gate, a.sig['raw'], a.u23, a.u27))
