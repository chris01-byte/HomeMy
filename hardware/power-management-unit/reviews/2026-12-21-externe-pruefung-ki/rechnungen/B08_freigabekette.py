#!/usr/bin/env python3
"""B08 – Freigabekette J22 -> U2.INP als Modell aus der Netzliste.

Eingang:  ../modell/bauteile.json (KiCad-Netzliste, Pins mit Netz), nur lesend.
Verfahren:
  * Alle Verbindungen kommen aus der Netzliste. Von Hand angegeben sind nur die Bausteinfunktionen und Pinnamen
    aus den Datenblättern:
      SN74LVC1G11 SCES487J S. 3 (Pins), S. 4/5 (VIL 0,8 V, VIH 2,0 V bei 3,0-3,6 V; VOH/VOL)
      SN74LVC1G17 SCES351Y S. 3 (Pins), S. 6 (VT+ 1,48-1,92 V, VT- 0,89-1,20 V bei 3,0 V; 2,19-2,74 / 1,51-1,97 V bei 4,5 V)
      SN74LVC1G74 SCES794G S. 4 (Pins), S. 10 Tab. 8-1 (Wahrheitstabelle, CLR statisch vorrangig)
      TPS3431 SNVSB66A S. 3, TPS3839 SBVS193D S. 5/7, TPS4811-Q1 SLUSEE5E S. 5/9 (INP: VIL 0,8 V, VIH 2,0 V)
  * Pegel: lineares Widerstandsnetz (Knotenpotentiale), LVC-Ausgänge als Quelle mit Innenwiderstand.
  * Logik dreiwertig: L, H, X (X = schwebend oder im unzulässigen Bereich, also nicht garantiert).
Ausgabe: B08_freigabekette.txt (Umleitung der Standardausgabe).
"""
import itertools
import json
import sys
from collections import OrderedDict
from pathlib import Path

import numpy as np

M = Path(__file__).resolve().parent.parent / 'modell'
B = json.loads((M / 'bauteile.json').read_text(encoding='utf-8'))
N = json.loads((M / 'netze.json').read_text(encoding='utf-8'))

VCC, AON, V5 = 3.3, 3.343, 5.0
FEST = {'V3V3': VCC, 'AON_3V3': AON, 'V5V': V5, 'LOGIC_GND': 0.0, 'BATT_N': 0.0}   # NT9 verbindet LOGIC_GND und BATT_N
RH, RL = 20.0, 13.0          # Innenwiderstand LVC (aus VOH 2,3 V / VOL 0,55 V bei 24 mA: höchstens 29 / 23 Ohm)
ROD = 70.0                   # Open-Drain FLT (SLUSEE5E S. 9: 54-90 Ohm)
VIL, VIH = 0.8, 2.0
# Schmitt-Schwellen von U61 auf 3,3 V interpoliert (3,0 V -> 4,5 V)
VTP_MIN, VTP_MAX = 1.48 + (2.19 - 1.48) * 0.2, 1.92 + (2.74 - 1.92) * 0.2
VTM_MIN, VTM_MAX = 0.89 + (1.51 - 0.89) * 0.2, 1.20 + (1.97 - 1.20) * 0.2

FUNKTION = {   # MPN -> (Art, Eingänge, Ausgang, VCC, GND)
    'SN74LVC1G11DBVR': ('UND', ['1', '3', '6'], '4', '5', '2'),
    'SN74LVC1G17DBVR': ('SCHMITT', ['2'], '4', '5', '3'),
    'SN74LVC1G74DCUR': ('FF', ['1', '2', '6', '7'], '5', '8', '4'),     # CLK, D, CLR_N, PRE_N -> Q
}
SEITEN = {   # benachbarte Pins je Gehäuse
    'SN74LVC1G11DBVR': [['1', '2', '3'], ['4', '5', '6']],
    'SN74LVC1G17DBVR': [['1', '2', '3'], ['4', '5']],
    'SN74LVC1G74DCUR': [['1', '2', '3', '4'], ['5', '6', '7', '8']],
    'TPS3431SDRBR': [['1', '2', '3', '4'], ['5', '6', '7', '8']],
    'TPS3839G33DBZR': [['1', '2'], ['3']],
    'TPS48110AQDGXRQ1': [['2', '3', '4', '5', '6']],
    'TLV3011BIDBVR': [['1', '2', '3'], ['4', '5', '6']],
    'VOS618A-3T': [['1', '2'], ['3', '4']],
    'TSW-103-07-G-S': [['1', '2', '3']],
}


def netz(ref, pin):
    return B[ref]['pins'][pin]['netz']


# --- 1. Kette rückwärts von MOTION_GATE_EN aus der Netzliste ableiten -------------------------------------------------
def kette():
    gatter, netze, offen = OrderedDict(), OrderedDict(), ['MOTION_GATE_EN']
    treiber = {}
    while offen:
        n = offen.pop(0)
        if n in netze or n in FEST:
            continue
        netze[n] = True
        for k in N[n]['knoten']:
            r, p = k['ref'], k['pin']
            f = FUNKTION.get(B[r]['mpn'])
            if f and p == f[2] and n == 'AON_WAKE_EN':
                treiber.setdefault(n, []).append('%s.%s (%s, Always-on-Bereich, hier Eingang des Modells)' % (r, p, k['name']))
            elif f and p == f[2]:
                gatter[r] = f
                offen += [netz(r, q) for q in f[1]]
            elif k['typ'] in ('output', 'open_collector', 'tri_state', 'bidirectional') and not f:
                treiber.setdefault(n, []).append('%s.%s (%s, %s)' % (r, p, k['name'], k['typ']))
            elif f is None and B[r]['mpn'] in SEITEN and p in ('7', '4', '2') and r in ('U51', 'U34', 'U26'):
                treiber.setdefault(n, []).append('%s.%s (%s, %s)' % (r, p, k['name'], k['typ']))
    # Widerstände, Kondensatoren, Dioden an diesen Netzen; Netze hinter Widerständen mitnehmen
    teile = OrderedDict()
    for q in B['J22']['pins'].values():       # Steckerseite der Schleife
        if q['netz'] not in FEST:
            netze[q['netz']] = True
    for _ in range(3):
        for n in list(netze):
            for k in N[n]['knoten']:
                r = k['ref']
                if r[0] in 'RCD' and r[1].isdigit() and not B[r]['dnp']:
                    teile[r] = True
                    for q in B[r]['pins'].values():
                        if q['netz'] not in FEST and q['netz'] not in netze and len(N[q['netz']]['knoten']) <= 12:
                            netze[q['netz']] = True
    return gatter, list(netze), list(teile), treiber


GATTER, NETZE, TEILE, TREIBER = kette()


def ohm(w):
    w = w.split()[0].replace('0.1%', '')
    for z, f in (('k', 1e3), ('K', 1e3), ('M', 1e6), ('R', 1.0)):
        if z in w:
            a, b = w.split(z)
            return (float(a) + (float('0.' + b) if b else 0.0)) * f
    return float(w)


WID = {r: ohm(B[r]['wert']) for r in TEILE if r[0] == 'R'}
KON = [r for r in TEILE if r[0] == 'C' and not {p['netz'] for p in B[r]['pins'].values()} <= set(FEST)]
DIO = [r for r in TEILE if r[0] == 'D']


# --- 2. Ein Zustand: Eingänge -> Pegel --------------------------------------------------------------------------------
class Kreis:
    """fehler: dict mit offen={(ref,pin)}, kurz=[(netzA,netzB)], fest={ref: 'L'|'H'}, ohne={ref}, v3v3 (V)"""

    def __init__(self, fehler=None):
        f = fehler or {}
        self.offen = f.get('offen', set())
        self.kurz = f.get('kurz', [])
        self.fest = f.get('fest', {})
        self.ohne = f.get('ohne', set())
        self.q, self.clk = 'L', 'L'         # Latch nach dem Hochlauf: CLR_N low, daher Q = L (geprüft unten)
        self.schmitt = {}
        self.q_start_x = False

    def pegel(self, V, schweb, n, ref=None):
        """V = (Vmin, Vmax): Knotenpotentiale, wenn alle unbestimmten Ausgänge low bzw. high treiben. Nur wenn beide Fälle
        denselben Pegel ergeben, gilt er als garantiert."""
        if n in FEST:
            u = o = FEST[n]
        elif n in schweb:
            u, o = 0.0, VCC                  # schwebend: jeder Pegel möglich
        else:
            u, o = sorted((V[0][n], V[1][n]))
        if ref and GATTER[ref][0] == 'SCHMITT':
            if u >= VTP_MAX:
                self.schmitt[ref] = 'H'
            elif o <= VTM_MIN:
                self.schmitt[ref] = 'L'
            elif not (o < VTP_MIN and u > VTM_MAX):
                self.schmitt[ref] = 'X'       # außerhalb der sicheren Hysterese: nicht garantiert
            return self.schmitt.get(ref, 'X')
        return 'L' if o <= VIL else 'H' if u >= VIH else 'X'

    def loese(self, quellen):
        """quellen: Liste (netz, spannung, widerstand). Knotenpotentiale; Netze ohne Gleichstrompfad = schwebend."""
        idx = {n: i for i, n in enumerate(NETZE)}
        G = np.zeros((len(idx), len(idx)))
        I = np.zeros(len(idx))
        nb = {n: set() for n in NETZE}
        anker = set()

        def leit(a, b, r):
            g = 1.0 / r
            for x, y in ((a, b), (b, a)):
                if x in idx:
                    G[idx[x], idx[x]] += g
                    if y in idx:
                        G[idx[x], idx[y]] -= g
                        nb[x].add(y)
                    else:
                        I[idx[x]] += g * FEST[y]
                        anker.add(x)
        for r, w in WID.items():
            if r in self.ohne or (r, '1') in self.offen or (r, '2') in self.offen:
                continue
            a, b = netz(r, '1'), netz(r, '2')
            if (a in idx or a in FEST) and (b in idx or b in FEST):
                leit(a, b, w)
        for a, b in self.kurz:
            leit(a, b, 0.05)
        for n, v, r in quellen:
            G[idx[n], idx[n]] += 1.0 / r
            I[idx[n]] += v / r
            anker.add(n)
        erreicht, w = set(anker), list(anker)
        while w:
            for y in nb[w.pop()]:
                if y not in erreicht:
                    erreicht.add(y)
                    w.append(y)
        schweb = {n for n in NETZE if n not in erreicht}
        for n in schweb:
            G[idx[n], idx[n]] += 1e-12
        V = np.linalg.solve(G, I)
        return {n: float(V[i]) for n, i in idx.items()}, schweb

    def netzbild(self, e, aus):
        """Knotenpotentiale bei gegebenen Gatterausgängen und äußeren Treibern."""
        q, xnetz = [], set()
        kontakt = []
        if e['j22'] == 'zu' and ('J22', '1') not in self.offen and ('J22', '2') not in self.offen:
            kontakt = [('MOTION_PERMIT_SUPPLY', 'MOTION_PERMIT_CONNECTOR')]
        alt, self.kurz = self.kurz, self.kurz + kontakt
        for r, f in GATTER.items():
            n = netz(r, f[2])
            if (r, f[2]) in self.offen or (r, f[3]) in self.offen:
                continue                 # Ausgang oder VCC offen: hochohmig (Ioff)
            w = self.fest.get(r, aus[r])
            if (r, f[4]) in self.offen and r not in self.fest:
                w = 'X'                  # GND offen: Ausgang nicht definiert
            if w == 'X':
                xnetz.add(n)
            else:
                q.append((n, VCC if w == 'H' else 0.0, RH if w == 'H' else RL))
        for n, name, r0, pin in (('MOTION_FLT_N', 'flt_i', 'U2', '5'), ('MOTION_FLT_N', 'u5', 'U5', '1'),
                                 ('MOTION_TEMP_FLT_N', 'flt_t', 'U2', '4'), ('CHOP_FAULT_N', 'chop', 'U34', '4'),
                                 ('ESP_WDO_N', 'wdo', 'U51', '7')):
            if e[name] == 'fehler' and (r0, pin) not in self.offen:
                q.append((n, 0.0, ROD))
        if ('U26', '2') not in self.offen:
            q.append(('SW_RESET_N', VCC if e['swreset'] == 'H' else 0.0, 200.0))
        if ('U25', '4') not in self.offen:
            q.append(('AON_WAKE_EN', AON if e['aon'] == 'H' else 0.0, RH))
        for n, name, pin in (('ESP_MOTION_REQUEST', 'req', '19'), ('ESP_MOTION_RESET', 'rst', '20')):
            if e[name] in 'LH' and ('U10', pin) not in self.offen:
                q.append((n, VCC if e[name] == 'H' else 0.0, 40.0))
        lo, schweb = self.loese(q + [(n, 0.0, RL) for n in xnetz])
        hi, _ = self.loese(q + [(n, VCC, RH) for n in xnetz])
        self.kurz = alt
        return (lo, hi), schweb

    def eingang(self, V, schweb, ref, pin):
        if (ref, pin) in self.offen:
            return 'X'                       # offener CMOS-Eingang: kein garantierter Pegel (SCBA004E)
        return self.pegel(V, schweb, netz(ref, pin), ref if GATTER[ref][0] == 'SCHMITT' else None)

    def schritt(self, e):
        """e: Eingangszustand. Zuerst werden die Gatter bei altem Q stabil, danach wertet das Latch CLR_N, PRE_N und die
        Taktflanke aus; ändert sich Q, beginnt der Umlauf neu. Gibt die Pegel zurück."""
        ff = self.ff()
        aus = {r: 'X' for r in GATTER}
        aus[ff] = self.q
        clk_alt = self.clk
        for _ in range(8):
            for _ in range(12):
                V, schweb = self.netzbild(e, aus)
                neu = dict(aus)
                for r, f in GATTER.items():
                    if r == ff:
                        continue
                    i = [self.eingang(V, schweb, r, p) for p in f[1]]
                    neu[r] = i[0] if f[0] == 'SCHMITT' else 'L' if 'L' in i else 'X' if 'X' in i else 'H'
                if neu == aus:
                    break
                aus = neu
            clk, d, clr, pre = [self.eingang(V, schweb, ff, p) for p in GATTER[ff][1]]
            if pre == 'L':
                z = 'H'
            elif clr == 'L':
                z = 'L'
            else:
                z = self.q
                if clk_alt == 'L' and clk == 'H':
                    z = d
                elif 'X' in (clk_alt, clk) and clk != 'L' and z != d:
                    z = 'X'
                if clr == 'X' and z != 'L':
                    z = 'X'
                if pre == 'X' and z != 'H':
                    z = 'X'
            clk_alt = clk
            fertig = z == self.q
            self.q = aus[ff] = z
            if fertig:
                break
        self.clk = clk
        self.V, self.schweb = V, schweb

        def lese(n, vil=VIL, vih=VIH):
            if n in schweb:
                return 'X'
            u, o = sorted((V[0][n], V[1][n]))
            return 'L' if o <= vil else 'H' if u >= vih else 'X'
        gate = lese('MOTION_GATE_EN')
        if ('U2', '3') in self.offen:
            gate = 'L'                       # INP offen: interner Pull-down hält PD (SLUSEE5E S. 5)
        # ESP32-Schwellen 0,25 / 0,75 VDD
        esp = {k: lese(n, 0.25 * VCC, 0.75 * VCC) if ('U10', p) not in self.offen else 'X'
               for k, n, p in (('permit', 'MOTION_PERMIT_SENSE', '24'), ('armed', 'MOTION_ARMED_SENSE', '35'))}
        return {'gate': gate, 'q': self.q, 'clr': lese('MOTION_CLEAR_N'), **esp}

    @staticmethod
    def ff():
        return [r for r, f in GATTER.items() if f[0] == 'FF'][0]


RUHE = dict(j22='zu', flt_i='ok', u5='ok', flt_t='ok', chop='ok', wdo='ok', swreset='H', aon='H', req='L', rst='L')


def gut(**k):
    e = dict(RUHE)
    e.update(k)
    return e


def titel(t):
    print('\n' + '=' * 112 + '\n' + t + '\n' + '=' * 112)


# --- 3. Fehlerfreie Kette: alle Eingangskombinationen und Übergänge -----------------------------------------------------
def fehlerfrei():
    titel('1  Aus der Netzliste abgeleitete Kette')
    for r, f in GATTER.items():
        print('%-4s %-16s %-8s %s -> %s' % (r, B[r]['mpn'], f[0], ', '.join('%s=%s' % (B[r]['pins'][p]['name'], netz(r, p)) for p in f[1]), netz(r, f[2])))
    print('Netze im Modell (%d): %s' % (len(NETZE), ', '.join(NETZE)))
    print('Widerstände: ' + ', '.join('%s=%g' % (r, w) for r, w in WID.items()))
    print('Fremde Treiber an Netzen der Kette (aus der Netzliste, Pin-Typ Ausgang/Open-Drain):')
    for n, t in TREIBER.items():
        print('   %-24s %s' % (n, '; '.join(t)))

    titel('2  Fehlerfreie Kette: alle Eingangskombinationen')
    namen = ['j22', 'flt_i', 'u5', 'flt_t', 'chop', 'wdo', 'swreset', 'aon']
    werte = [['zu', 'offen']] + [['ok', 'fehler']] * 5 + [['H', 'L']] * 2
    n = verletzt = 0
    clr_tab = {}
    minh, maxl = 9.0, 0.0
    for w in itertools.product(*werte):
        alles_gut = w == ('zu', 'ok', 'ok', 'ok', 'ok', 'ok', 'H', 'H')
        for req in 'LHZ':
            for rst in 'LHZ':
                for q0 in 'LH':
                    k = Kreis()
                    k.q, k.clk = q0, 'H' if rst == 'H' else 'L'     # keine Flanke: Taktpegel unverändert
                    r = k.schritt(dict(zip(namen, w), req=req, rst=rst))
                    n += 1
                    soll_q = q0 if alles_gut else 'L'
                    soll_clr = 'H' if alles_gut else 'L'
                    soll_gate = 'H' if alles_gut and q0 == 'H' and req == 'H' else 'L'
                    if (r['q'], r['clr'], r['gate']) != (soll_q, soll_clr, soll_gate):
                        verletzt += 1
                        print('ABWEICHUNG', w, req, rst, q0, r)
                    clr_tab[w] = r['clr']
                    v = k.V[0]['MOTION_GATE_EN']
                    if r['gate'] == 'H':
                        minh = min(minh, v)
                    else:
                        maxl = max(maxl, v)
    print('%d stationäre Fälle (8 Bedingungen, REQUEST/RESET je L/H/hochohmig, Latch vorher 0/1): %d Abweichungen von' % (n, verletzt))
    print('   CLR_N = UND aller 8 Bedingungen,  Q = 0 sobald eine fehlt,  Gate = REQUEST & Q & AON_WAKE_EN')
    print('   Pegel an U2.INP: high mindestens %.2f V (nötig 2,0 V), low höchstens %.3f V (erlaubt 0,8 V)' % (minh, maxl))

    # Übergänge: Automat über (CLR alt/neu, CLK alt/neu, Q, "Flanke seit letzter Verletzung")
    fehler = faelle = 0
    for clr1, clk0, clk1, q, geist in itertools.product('LH', 'LH', 'LH', 'LH', (False, True)):
        if q == 'H' and not geist:
            continue                          # nicht erreichbar, siehe Induktion
        faelle += 1
        flanke = clk0 == 'L' and clk1 == 'H'
        q1 = 'L' if clr1 == 'L' else ('H' if flanke else q)
        g1 = False if clr1 == 'L' else (geist or flanke)
        if q1 == 'H' and not g1:
            fehler += 1
    print('%d Übergangsklassen (CLR, Taktflanke, Q, Merker): %d mal Q = 1 ohne neue RESET-Flanke seit der letzten fehlenden Bedingung' % (faelle, fehler))

    titel('3  Abläufe (Reihenfolgen) mit dem Netzmodell')
    ab = [
        ('Hochlauf, J22 offen, Software tut nichts', [gut(j22='offen', swreset='L', req='Z', rst='Z'), gut(j22='offen', req='Z', rst='Z')], 'L'),
        ('Hochlauf, J22 zu, ESP hochohmig', [gut(swreset='L', req='Z', rst='Z'), gut(req='Z', rst='Z')], 'L'),
        ('normale Freigabe: Flanke, dann Anforderung', [gut(), gut(rst='H'), gut(), gut(req='H')], 'H'),
        ('Anforderung ohne Flanke', [gut(), gut(req='H')], 'L'),
        ('J22 offen: Flanke und Anforderung (Software versucht es)', [gut(j22='offen'), gut(j22='offen', rst='H'), gut(j22='offen'), gut(j22='offen', req='H')], 'L'),
        ('J22 offen: Software taktet RESET dauernd, REQUEST = 1', [gut(j22='offen', req='H', rst=x) for x in 'LHLHLHLH'], 'L'),
        ('Betrieb, dann J22 offen, REQUEST bleibt 1', [gut(rst='H'), gut(), gut(req='H'), gut(req='H', j22='offen')], 'L'),
        ('… danach J22 wieder zu, REQUEST bleibt 1', [gut(rst='H'), gut(), gut(req='H'), gut(req='H', j22='offen'), gut(req='H')], 'L'),
        ('RESET steht auf 1, J22 öffnet und schließt', [gut(rst='H'), gut(rst='H', req='H'), gut(rst='H', req='H', j22='offen'), gut(rst='H', req='H')], 'L'),
        ('Software taktet RESET dauernd: J22 öffnet und schließt', [gut(rst='H', req='H'), gut(req='H', j22='offen'), gut(rst='H', req='H', j22='offen'), gut(req='H', j22='offen'), gut(req='H'), gut(rst='H', req='H')], 'H'),
        ('Watchdog-Puls (WDO low, dann high), REQUEST bleibt 1', [gut(rst='H'), gut(), gut(req='H'), gut(req='H', wdo='fehler'), gut(req='H')], 'L'),
        ('Resetleitung EN kurz low (J21.5), REQUEST bleibt 1', [gut(rst='H'), gut(), gut(req='H'), gut(req='Z', rst='Z', swreset='L'), gut(req='H')], 'L'),
        ('Interner Neustart des ESP32 (EN bleibt high): Latch bleibt gesetzt, REQUEST = 1 genügt', [gut(rst='H'), gut(), gut(req='H'), gut(req='Z', rst='Z'), gut(req='H')], 'H'),
        ('Unterspannung U5, dann Erholung, REQUEST bleibt 1', [gut(rst='H'), gut(), gut(req='H'), gut(req='H', u5='fehler'), gut(req='H')], 'L'),
    ]
    for name, folge, soll in ab:
        k = Kreis()
        k.schritt(dict(folge[0], swreset='L', req='Z', rst='Z'))      # Versorgungshochlauf: EN low
        for e in folge:
            r = k.schritt(e)
        print('   %-78s Gate %s (erwartet %s) %s' % (name, r['gate'], soll, 'ok' if r['gate'] == soll else 'ABWEICHUNG'))


# --- 3b. Versorgungs- und Bezugszustände --------------------------------------------------------------------------------
def versorgung():
    titel('3b  Versorgungszustände')
    k = Kreis()
    alt = dict(FEST)
    # a) V3V3 stromlos, Always-on in Betrieb: alle Gatter an V3V3 hochohmig (Ioff höchstens +-10 uA je Ausgang), ESP32 stromlos
    FEST['V3V3'] = 0.0
    q = [('AON_WAKE_EN', AON, RH), ('MOTION_GATE_EN', 10e-6 * 1e9, 1e9), ('MOTION_ARMED', 10e-6 * 1e9, 1e9), ('MOTION_CLEAR_N', 10e-6 * 1e9, 1e9)]
    V, _ = k.loese(q)
    print('V3V3 = 0 V, AON_WAKE_EN = high: U2.INP höchstens %.3f V bei 10 uA Leckstrom aus U54 (Grenze 0,8 V) -> Gate aus' % V['MOTION_GATE_EN'])
    FEST.update(alt)
    # b) AON stromlos, V3V3 aus externer 5-V-Quelle (Prüfstand Stufe A): AON_WAKE_EN über R216 low
    V, _ = k.loese([('MOTION_GATE_EN', 0.0, RL), ('AON_WAKE_EN', 10e-6 * 1e9, 1e9)])
    print('nur 5 V an J11, Always-on ohne Signal: AON_WAKE_EN höchstens %.3f V (VIL 0,8 V) -> CLR_N low und U54 gesperrt' % V['AON_WAKE_EN'])
    # c) V3V3 zwischen 0,8 V und 1,65 V: Funktion der LVC-Gatter nicht zugesichert, INP kann V3V3 folgen
    import math as m
    r, c = 180e3, 4 * 18.6e-9 + 47e-9
    t2 = r * c * m.log(12.3 / (12.3 - 2.0))
    print('V3V3 im nicht zugesicherten Bereich 0,8-1,65 V: Selbst bei INP = high lädt U2 die Gates nur über R34 (180 kOhm, %.0f nF);' % (c * 1e9))
    print('   bis UGS = 2,0 V (kleinste Schwelle) vergehen %.1f ms. U12 gibt erst ab 1,95 V Eingang aus (SBVS160C S. 5) und durchläuft den Bereich in rund 0,1 ms -> kein Einschalten' % (t2 * 1e3))
    print('   Zusätzlich hält U26 ESP_CHIP_EN bis 120-350 ms nach dem Hochlauf low, U5 meldet bis zum Laden von C401 Unterspannung.')
    # d) NT9 unterbrochen: LOGIC_GND liegt um die Flussspannung von D411/D413 über BATT_N
    for uf, t in ((0.30, 'typisch'), (0.55, 'Datenblattmaximum bei 1 A')):
        print('NT9 offen, LOGIC_GND %.2f V über BATT_N (%s): U2.INP im Aus-Zustand %.2f V (Grenze 0,8 V) -> Not-Halt wirkt weiter' % (uf, t, uf))


# --- 4. Einzelfehler ----------------------------------------------------------------------------------------------------
def fehlerliste():
    L = []
    ics = list(GATTER) + ['U51', 'U26', 'U34']
    relevant = {'U51': ['7'], 'U26': ['2'], 'U34': ['4']}
    for r in ics:
        f = GATTER.get(r)
        pins = [p for p in B[r]['pins'] if 'unconnected' not in netz(r, p)]
        if f:
            for p in pins:
                L.append(('%s.%s (%s) offen' % (r, p, B[r]['pins'][p]['name']), dict(offen={(r, p)})))
            for s in 'LH':
                L.append(('%s Ausgang hängt %s' % (r, s), dict(fest={r: s})))
        else:
            for p in relevant[r]:
                L.append(('%s.%s (%s) offen' % (r, p, B[r]['pins'][p]['name']), dict(offen={(r, p)})))
    for r in ics + ['J22', 'U2', 'U5']:
        for reihe in SEITEN.get(B[r]['mpn'], []):
            for a, b in zip(reihe, reihe[1:]):
                na, nb = netz(r, a), netz(r, b)
                if na == nb or 'unconnected' in na + nb or not ({na, nb} & set(NETZE)):
                    continue
                if not all(x in NETZE or x in FEST for x in (na, nb)):
                    continue
                if na in FEST and nb in FEST:
                    continue
                L.append(('%s Pin %s-%s kurz (%s / %s)' % (r, a, b, na, nb), dict(kurz=[(na, nb)])))
    for r in WID:
        a, b = netz(r, '1'), netz(r, '2')
        if not all(x in NETZE or x in FEST for x in (a, b)):
            continue
        L.append(('%s (%s) offen' % (r, B[r]['wert']), dict(ohne={r})))
        L.append(('%s (%s) kurz' % (r, B[r]['wert']), dict(kurz=[(a, b)])))
    for r in KON + DIO:
        a, b = netz(r, '1'), netz(r, '2')
        if all(x in NETZE or x in FEST for x in (a, b)):
            L.append(('%s (%s) kurz' % (r, B[r]['wert']), dict(kurz=[(a, b)])))
    for p in ('1', '2'):
        L.append(('J22.%s Ader oder Stift offen' % p, dict(offen={('J22', p)})))
    L.append(('Kabel: J22.1 gegen Masse', dict(kurz=[('MOTION_PERMIT_SUPPLY', 'LOGIC_GND')])))
    L.append(('Kabel: J22.2 gegen Masse', dict(kurz=[('MOTION_PERMIT_CONNECTOR', 'LOGIC_GND')])))
    L.append(('Kabel: J22.2 gegen 3,3 V', dict(kurz=[('MOTION_PERMIT_CONNECTOR', 'V3V3')])))
    L.append(('Kabel: J22.2 gegen 5 V', dict(kurz=[('MOTION_PERMIT_CONNECTOR', 'V5V')])))
    for p, t in (('24', 'IO47 PERMIT_SENSE'), ('35', 'IO42 ARMED_SENSE'), ('19', 'IO11 REQUEST'), ('20', 'IO12 RESET')):
        L.append(('U10.%s (%s) offen' % (p, t), dict(offen={('U10', p)})))
    L.append(('U2.3 (INP) offen', dict(offen={('U2', '3')})))
    return L


def bewerte(f):
    """Ergebnis je Fehler (Fehler ist von Anfang an vorhanden, dann auch: tritt im Betrieb auf)."""
    aus = {}
    hoch = gut(swreset='L', req='Z', rst='Z')
    # a) Start ohne Zutun: J22 offen und zu, ESP32 hochohmig
    r = []
    for j in ('offen', 'zu'):
        k = Kreis(f)
        k.schritt(dict(hoch, j22=j))
        r.append(k.schritt(gut(j22=j, req='Z', rst='Z'))['gate'])
    aus['selbst'] = 'H' if 'H' in r else 'X' if 'X' in r else 'L'
    # b) J22 offen, Software versucht Flanke und Anforderung
    k = Kreis(f)
    k.schritt(dict(hoch, j22='offen'))
    for e in (gut(j22='offen'), gut(j22='offen', rst='H'), gut(j22='offen'), gut(j22='offen', req='H')):
        x = k.schritt(e)
    aus['trotz'] = x['gate']
    # c) normaler Start bei geschlossener Schleife möglich?
    k = Kreis(f)
    k.schritt(hoch)
    for e in (gut(), gut(rst='H'), gut(), gut(req='H')):
        x = k.schritt(e)
    aus['start'] = x['gate']
    # d) Not-Halt aus dem Betrieb, Fehler tritt im Betrieb auf (Kette war vorher gesund)
    g = Kreis()
    g.schritt(hoch)
    for e in (gut(), gut(rst='H'), gut(), gut(req='H')):
        g.schritt(e)
    k = Kreis(f)
    k.q, k.clk, k.schmitt = g.q, g.clk, dict(g.schmitt)
    v = k.schritt(gut(req='H'))
    aus['bemerkt'] = 'nein' if v['gate'] == 'H' and v['permit'] == 'H' and v['armed'] == 'H' else 'ja'
    h = k.schritt(gut(req='H', j22='offen'))
    aus['hw'] = h['gate']                                     # ESP32 hängt oder reagiert (noch) nicht
    aus['permit'], aus['armed'] = h['permit'], h['armed']
    # e) mit Firmware: REQUEST -> 0, wenn PERMIT_SENSE oder ARMED_SENSE sicher low gelesen wird (app.c, motion.c)
    if 'L' in (h['permit'], h['armed']):
        w = k.schritt(gut(req='L', j22='offen'))
        aus['fw'] = w['gate']
    else:
        aus['fw'] = h['gate']
    # f) ESP32 hängt: nach 1,36-1,84 s zieht der Watchdog WDO_N
    k2 = Kreis(f)
    k2.q, k2.clk, k2.schmitt = g.q, g.clk, dict(g.schmitt)
    k2.schritt(gut(req='H'))
    k2.schritt(gut(req='H', j22='offen'))
    aus['wd'] = k2.schritt(gut(req='H', j22='offen', wdo='fehler'))['gate']
    return aus


def einzelfehler():
    titel('4  Einzelfehler: Not-Halt aus dem Betrieb (J22 öffnet)')
    L = fehlerliste()
    E = [(n, bewerte(f)) for n, f in L]
    print('%d Einzelfehler: Pin offen, Ausgang hängt, Kurzschluss benachbarter Pins, Bauteil offen/kurz, Kabelfehler.' % len(E))
    print('Gate L = sicher aus, H = bleibt ein, X = nicht garantiert (schwebend/Pegelkonflikt).')
    print('HW = nur Hardware (ESP32 hängt, REQUEST = 1);  +WD = zusätzlich Watchdog nach 1,36-1,84 s;  +FW = Firmware liest IO47/IO42 (rund 10 ms).')
    kopf = '%-74s %-4s %-4s %-4s | %-7s %-7s | %-8s %-12s %-10s' % ('Fehler', 'HW', '+WD', '+FW', 'PERMIT', 'ARMED', 'Start ok', 'fällt vorher', 'Gate ohne')
    kopf2 = '%-74s %-4s %-4s %-4s | %-7s %-7s | %-8s %-12s %-10s' % ('', '', '', '', 'IO47', 'IO42', 'J22 zu', 'auf?', 'Zutun')

    def zeig(z):
        print(kopf)
        print(kopf2)
        for n, a in z:
            print('%-74s %-4s %-4s %-4s | %-7s %-7s | %-8s %-12s %-10s' % (n[:74], a['hw'], a['wd'], a['fw'], a['permit'], a['armed'], a['start'], a['bemerkt'], a['selbst']))
    A = [(n, a) for n, a in E if a['fw'] != 'L']
    C = [(n, a) for n, a in E if a['hw'] != 'L' and a['fw'] == 'L']
    print('\n4a  Not-Halt wirkungslos oder nicht garantiert, auch mit laufender Firmware: %d' % len(A))
    zeig(A)
    print('\n4b  Hardware-Pfad wirkungslos, Firmware fängt den Not-Halt über REQUEST ab: %d' % len(C))
    zeig(C)
    print('    davon ohne Meldung (IO42 bleibt high, während IO47 low ist; Firmware vergleicht das nicht): %d'
          % sum(a['permit'] == 'L' and a['armed'] == 'H' for n, a in C))
    D = [(n, a) for n, a in E if a['selbst'] != 'L']
    print('\n4c  Gate geht ohne Freigabe von selbst ein oder ist nicht garantiert aus: %d' % len(D))
    zeig(D)
    T = [(n, a) for n, a in E if a['trotz'] != 'L']
    print('\n4d  Freigabe durch Software trotz offener Schleife möglich oder nicht ausgeschlossen: %d' % len(T))
    print('    ' + '; '.join('%s [%s]' % (n, a['trotz']) for n, a in T))
    S = [(n, a) for n, a in E if a['hw'] == 'L' and a['fw'] == 'L']
    print('\n4e  Not-Halt bleibt wirksam: %d von %d' % (len(S), len(E)))
    print('    ' + '; '.join(n for n, a in S))
    return E


def leistungsteil():
    titel('5  Einzelfehler im Leistungsteil (nicht im Logikmodell, Quellen genannt)')
    for t in (
        ('Q7 oder Q8 Drain-Source durchlegiert', 'Motion-Bus über die Dioden von Q9/Q10 dauernd an SYS_BUS_P (rund 0,7 V darunter); J22, Latch, Watchdog wirkungslos. '
         'Firmware: Hauptschalter öffnet nach 7,0 s (Linux stumm) bis 95 s (Linux bestätigt DRIVES_OFF), siehe B08_fw_szenarien.txt'),
        ('U2 Gate-Ausgang hängt high', 'TI SFFS364 S. 5: 13 % der Chip-Ausfälle ("Gate output stuck high"), Ausfallrate 9 FIT gesamt, 3 FIT Chip (S. 4); Wirkung wie oben'),
        ('U2.14 (PD) Lötstelle offen', 'TI SFFS364 S. 7: "external FET does not turn OFF". Gates entladen sich nur über R17-R20 (je 10 MOhm); C400 nach BATT_N '
         'hält das Gate, Q7/Q8 arbeiten über 1 s linear (B08_abschalten.txt: 66 J bei 5 A, 336 J bei 20 A) -> Zerstörung wahrscheinlich'),
        ('MOTION_GATE_EN-Leitung (237 mm, 10 Vias) unterbrochen', 'R39 (100 kOhm an U2) und interner Pull-down ziehen INP auf low -> sicher'),
        ('D415 oder C400 kurz', 'Gate-Source bzw. Gate-Masse kurz -> Antriebe aus'),
        ('U51 Ausgang WDO dauernd hochohmig', 'Watchdog wirkungslos, Not-Halt bleibt wirksam; fällt nicht auf'),
    ):
        print(' - %s\n      %s' % t)


def mit_pulldowns():
    titel('6  Vergleich: je 10 kOhm nach LOGIC_GND an den fünf inneren Freigabenetzen')
    vorher = {n for n, f in fehlerliste() if bewerte(f)['hw'] != 'L'}
    beide = {n for n, f in fehlerliste() if bewerte(f)['fw'] != 'L'}
    liste = fehlerliste()
    for i, n in enumerate(('MOTION_PERMIT', 'MOTION_LOCAL_OK', 'MOTION_FAULTS_OK', 'MOTION_CLEAR_N', 'MOTION_ARMED')):
        B['RX%d' % i] = {'pins': {'1': {'netz': n, 'name': '1'}, '2': {'netz': 'LOGIC_GND', 'name': '2'}}, 'wert': '10k', 'mpn': '', 'dnp': False}
        WID['RX%d' % i] = 10e3
    hw = {n for n, f in liste if bewerte(f)['hw'] != 'L'}
    fw = {n for n, f in liste if bewerte(f)['fw'] != 'L'}
    print('Hardware-Pfad nicht garantiert: %d -> %d Einzelfehler; auch mit Firmware nicht garantiert: %d -> %d' % (len(vorher), len(hw), len(beide), len(fw)))
    print('entfallen: ' + ', '.join(sorted(vorher - hw)))


if __name__ == '__main__':
    fehlerfrei()
    versorgung()
    einzelfehler()
    leistungsteil()
    mit_pulldowns()
