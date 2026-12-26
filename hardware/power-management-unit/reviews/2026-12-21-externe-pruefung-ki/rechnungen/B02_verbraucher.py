#!/usr/bin/env python3
"""B02.2: Verbraucher je Schiene mit Strom im Aus-Zustand und im Betrieb (min/typ/max in µA).

Anschlüsse aus modell/netze.json; das Skript bricht ab, wenn ein Bauteil einer Schiene nicht zugeordnet ist.
Werte aus Datenblättern (Seite in Klammern), Ordner datenblaetter/. "max" = Datenblattgrenze über Temperatur, soweit angegeben.
Aus-Zustand: AON_WAKE_EN = 0, U1 in Abschaltung, V5V = V3V3 = 0, Taster offen. Betrieb: Hauptschalter ein, Motion-Gate aus bzw. ein.
Annahmen: siehe Kommentare "Annahme".
"""
import json
import sys
from pathlib import Path

M = Path(__file__).resolve().parent.parent / 'modell'
B = json.loads((M / 'bauteile.json').read_text(encoding='utf-8'))
N = json.loads((M / 'netze.json').read_text(encoding='utf-8'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import re


def ohm(ref):
    t = B[ref]['wert'].split()[0].replace('1%', '')
    f = {'R': 1, 'K': 1e3, 'k': 1e3, 'M': 1e6}
    m = re.fullmatch(r'(\d+)([RKkM])(\d+)', t)
    if m:
        return float(m.group(1) + '.' + m.group(3)) * f[m.group(2)]
    m = re.fullmatch(r'([\d.]+)([RKkM]?)', t)
    return float(m.group(1)) * f.get(m.group(2) or 'R', 1)


def kette(*r):
    return sum(ohm(x) for x in r)


def R(u, *r, tol=0.01):
    i = u / kette(*r) * 1e6
    return (i / (1 + tol), i, i / (1 - tol))


VAON = 1.22 * (1 + ohm('R202') / ohm('R203'))
print('AON_3V3 = %.3f V (LT3014B ADJ 1,18/1,22/1,26 V, R202/R203)' % VAON)


def summe(l):
    return tuple(sum(x[i] for x in l) for i in range(3))


def zeile(name, w, quelle):
    print('   %-34s %9.1f %9.1f %9.1f   %s' % (name, *w, quelle))


def pruefe(netz, zugeordnet, ohne_strom):
    da = {k['ref'] for k in N[netz]['knoten']}
    fehlt = da - set(zugeordnet) - set(ohne_strom)
    zuviel = set(zugeordnet) - da
    if fehlt or zuviel:
        sys.exit('%s: nicht zugeordnet %s, nicht auf der Schiene %s' % (netz, fehlt, zuviel))


def aon_aus():
    """Strom aus AON_3V3 im Aus-Zustand"""
    iset = 1.0 / ohm('R208')
    ndiv = 2 ** 21
    tout = ndiv * ohm('R208') / 50e3 * 1e-6
    u21 = (VAON * ndiv * 7e-12 / tout + VAON / 500e3 + 1.8 * iset + 50e-6) * 1e6
    return {
        'R202 (Teiler ADJ)': (*R(VAON, 'R202', 'R203'),) and (R(VAON, 'R202', 'R203'), 'Netzliste'),
        'U16 LTC2954': ((0, 6, 12), 'LTC 2954fa S. 2'),
        'U21 LTC6993-1 wartend': ((u21 * 0.8, u21, u21 * 1.55), 'LTC 69931234fb S. 4 und Tab. 2 S. 19; max aus Verhältnis max/typ 1,33..1,64 geschätzt'),
        'U17 TPS3839': ((0, 0.15, 0.5), 'SBVS193D S. 7'),
        'R206 (EN-Pullup, Ausgang low)': (R(VAON, 'R206'), 'Netzliste, LTC2954-1 EN low im Aus-Zustand'),
        'R215 (FLT-Pullup)': ((0, 0, R(VAON, 'R215')[2]), 'max: falls LM74930 FLT bei EN=0 auf low zieht (Datenblatt nennt den Zustand nicht)'),
        'R209 (DIV-Teiler)': (R(VAON, 'R209', 'R210'), 'Netzliste'),
        'R204 (Taster offen)': ((0, 0, 0.1), 'Netzliste'),
        'U18-U20,U22-U25,U53,U55-U59,U62-U64 (16 x LVC)': ((0, 1.6, 160), 'TI LVC1G/2G: ICC max 10 µA je Baustein; typ 0,1 µA Annahme'),
    }


def aon_an():
    d = aon_aus()
    d['R206 (EN-Pullup, Ausgang low)'] = (R(VAON, 'R206', 'R207'), 'EN high, nur R207')
    d['R215 (FLT-Pullup)'] = (R(VAON, 'R215', 'R259'), 'über U60 auf R259 330 kOhm')
    d['U25 -> R216, R417+R29'] = (summe([R(VAON, 'R216'), R(VAON, 'R417', 'R29')]), 'AON_WAKE_EN high')
    d['U22 -> R213+R214'] = (R(VAON, 'R213', 'R214'), 'KILL high')
    return d


pruefe('AON_3V3', ['R202', 'U16', 'U21', 'U17', 'R206', 'R215', 'R209', 'R204'] + ['U%d' % i for i in (18, 19, 20, 22, 23, 24, 25, 53, 55, 56, 57, 58, 59, 62, 63, 64)],
       ['TP17', 'U15'] + [k['ref'] for k in N['AON_3V3']['knoten'] if k['ref'][0] == 'C'])


def ldo(i):
    """GND-Strom LT3014B: 0 mA 7/20, 100 µA 12/30, 1 mA 40/100 µA (S. 3), dazwischen linear"""
    def f(x, w):
        p = [(0, w[0]), (100, w[1]), (1000, w[2])]
        for (a, b), (c, d) in zip(p, p[1:]):
            if x <= c:
                return b + (d - b) * (x - a) / (c - a)
        return p[-1][1]
    return (i[0] + 5, i[1] + f(i[1], (7, 12, 40)), i[2] + f(i[2], (20, 30, 100)))


for u in (42.0, 36.0, 30.0):
    print('\n================ Aus-Zustand bei %.0f V ================' % u)
    print('   %-34s %9s %9s %9s' % ('Verbraucher', 'min µA', 'typ µA', 'max µA'))
    print(' vor RSH1 (BATT_FUSED_P)')
    d1 = (0, 0.1, 10)
    zeile('D1 PTVS1-043C-H', d1, 'Bourns S. 2: 10 µA bei 43 V, 25 °C; typ Annahme')
    pruefe('BATT_FUSED_P', ['D1'], ['J1', 'RSH1', 'TP1'])
    print(' zwischen RSH1 und Hauptschalter (BATT_SENSED_P, MAIN_KELVIN_P/N)')
    pruefe('BATT_SENSED_P', ['R25', 'R27', 'U1', 'R200', 'R225', 'Q1', 'Q2', 'Q3', 'C1', 'C2'], ['RSH1', 'TP2'])
    pruefe('MAIN_KELVIN_P', ['R21', 'R23', 'R223'], ['RSH1', 'TP3'])
    pruefe('MAIN_KELVIN_N', ['R224', 'U1'], ['RSH1', 'TP4', 'C4', 'C5'])
    a = aon_aus()
    ia = ldo(summe([x[0] for x in a.values()]))
    l = {'R25+R26 (Teiler UVLO)': (R(u, 'R25', 'R26', tol=.002), 'Netzliste'),
         'R27+R28 (Teiler OV)': (R(u, 'R27', 'R28', tol=.002), 'Netzliste'),
         'U1 LM74930 Abschaltung': ((1, 2.5, 5), 'SNOSDF6 S. 6: I(SHDN) 2,5/5 µA'),
         'U11 INA228 IN+, IN-, VBUS (VS=0)': ((0, 0.01, 0.1), 'SLYS021A S. 5: 2,5 nA je Eingang, VBUS 10 nA in Abschaltung; VS=0 nicht spezifiziert'),
         'Q1-Q3 Sperrstrom -> SYS_BUS_P': ((0, 0.4, 60), 'Nexperia S. 6: 0,14/2 µA bei 100 V, 25 °C; max bei 85 °C aus 200 µA/125 °C mit Verdopplung je 10 K geschätzt'),
         'AON-Zweig über R200/R201': (ia, 'Summe AON_3V3 + GND-Strom U15 (LT3014B S. 3)')}
    for n, (w, q) in l.items():
        zeile(n, w, q)
    s = summe([d1] + [x[0] for x in l.values()])
    zeile('SUMME Akku im Aus-Zustand', s, '= %.2f/%.2f/%.2f mA; 17,5 Ah reichen rechnerisch %.0f Tage (typ), %.0f Tage (max), ohne BMS-Eigenverbrauch' % (*[x / 1e3 for x in s], 17.5e6 / s[1] / 24, 17.5e6 / s[2] / 24))
    if u == 42.0:
        print('   davon AON_3V3:')
        for n, (w, q) in a.items():
            zeile('  ' + n, w, q)
        zeile('  Summe AON_3V3', summe([x[0] for x in a.values()]), '')
        # Restspannung SYS_BUS_P im Aus-Zustand
        ketten = [('R35', 'R36'), ('R62', 'R63'), ('R41', 'R42'), ('R43', 'R44'), ('R45', 'R46'), ('R51', 'R52'), ('R53', 'R54'), ('R55', 'R56'), ('R250', 'R251', 'R252')]
        rp = 1 / sum(1 / kette(*k) for k in ketten)
        print('   Restspannung SYS_BUS_P aus dem Sperrstrom: %.3f V (typ) / %.2f V (max) an %.1f kOhm Teilern' % (0.4e-6 * rp, 60e-6 * rp, rp / 1e3))

print('\n Hinter dem Hauptschalter im Aus-Zustand: SYS_BUS_P, MOTION_BUS_P, PC_BUCK_IN_P, LOGIC_BUCK_IN_P, V5V, V3V3 und CHOP_10V sind stromlos (nur Sperrströme, Restspannung oben).')
u = 42.0
print('\n================ Betrieb bei %.0f V, Hauptschalter ein ================' % u)
print(' vor RSH1: D1 wie oben; zwischen RSH1 und Hauptschalter:')
a = aon_an()
ia = ldo(summe([x[0] for x in a.values()]))
l = {'R25+R26': (R(u, 'R25', 'R26', tol=.002), 'Netzliste'), 'R27+R28': (R(u, 'R27', 'R28', tol=.002), 'Netzliste'),
     'U1 LM74930 Betrieb': ((500, 665, 780), 'S. 6: I(Q) 665/780 µA'), 'U11 VBUS 1 MOhm': ((35, 42, 52.5), 'S. 5: 0,8/1/1,2 MOhm'), 'AON-Zweig': (ia, '')}
for n, (w, q) in l.items():
    zeile(n, w, q)
vor = summe([x[0] for x in l.values()])
zeile('Summe vor dem Hauptschalter', vor, '')
print(' Systembus (SYS_BUS_P), Motion-Gate aus, ohne Wandlerlast')
pruefe('SYS_BUS_P', ['R35', 'R62', 'R41', 'R43', 'R45', 'R51', 'R53', 'R55', 'R250', 'R418', 'U3', 'U4', 'U1', 'D2', 'D404', 'C21', 'C26', 'C408', 'C409', 'C410'], ['Q4', 'Q5', 'Q6', 'RSH2', 'TP6'])
l = {'R35+R36 (U2 EN/UVLO)': R(u, 'R35', 'R36', tol=.002), 'R62+R63 (U5)': R(u, 'R62', 'R63', tol=.002),
     'R41+R42 (U3 UVLO)': R(u, 'R41', 'R42', tol=.002), 'R43+R44 (U3 OVP)': R(u, 'R43', 'R44', tol=.002), 'R45+R46 (U3 SHDN)': R(u, 'R45', 'R46'),
     'R51+R52 (U4 UVLO)': R(u, 'R51', 'R52', tol=.002), 'R53+R54 (U4 OVP)': R(u, 'R53', 'R54', tol=.002), 'R55+R56 (U4 SHDN)': R(u, 'R55', 'R56'),
     'R250..R252 (SYS_BUS_ADC)': R(u, 'R250', 'R251', 'R252'), 'R418 -> U2 TPS48110 I(Q)': (500, 613, 700), 'U3 TPS26631 I(Q)': (1000, 1380, 1700), 'U4 TPS26631 I(Q)': (1000, 1380, 1700),
     'R47+R48 (U3 PGTH, hinter U3)': R(u, 'R47', 'R48', tol=.002), 'R57+R58 (U4 PGTH, hinter U4)': R(u, 'R57', 'R58', tol=.002),
     'U1.24 C': (0, 9, 32), 'D2 PTVS1': (0, 0.1, 10), 'D404 STPS3H100U': (0, 1, 60)}
for n, w in l.items():
    zeile(n, w, {'R418 -> U2 TPS48110 I(Q)': 'SLUSEE5E S. 8', 'U3 TPS26631 I(Q)': 'SLVSE94G S. 6', 'U4 TPS26631 I(Q)': 'SLVSE94G S. 6', 'U1.24 C': 'SNOSDF6 S. 8 (I(C) 9,3/32 µA, andere Bedingung)', 'D404 STPS3H100U': 'ST S. 2: 1 µA/25 °C, 1 mA/125 °C bei 100 V; max 85 °C geschätzt'}.get(n, ''))
sysb = summe(l.values())
zeile('Summe Kleinverbraucher Systembus', sysb, '= %.2f/%.2f/%.2f mA' % tuple(x / 1e3 for x in sysb))
print(' Motion-Bus (MOTION_BUS_P), Gate ein, ohne Antriebe, Chopper in Ruhe')
pruefe('MOTION_BUS_P', ['R332', 'R302', 'R308', 'R254', 'U30', 'D60', 'D63', 'D64', 'C300', 'C312', 'C313', 'R415'], ['Q9', 'Q10', 'J3', 'J5', 'J7', 'J8', 'J12', 'TP10'])
pruefe('MOTION_SENSED_P', [], ['RSH2', 'Q7', 'Q8'])
i10 = {'R300+R301': R(10, 'R300', 'R301', tol=.002), 'R307 (Ausgang low)': R(10, 'R307', tol=.002), 'R310 (OV_OK high)': (0, 0, 1), 'R316+R317 (THERMAL_OK high)': R(10, 'R316', 'R317', tol=.002),
       'R318 (DISABLE low)': R(10, 'R318', tol=.002), 'R330 (QUALIFY_N low)': R(10, 'R330', tol=.002), 'R322 (Fehler-LED aus)': (0, 0, 1), 'R405 -> U400 LED (CHOP_READY)': tuple((10 - v) / ohm('R405') * 1e6 for v in (1.5, 1.2, 1.0)),
       'U31 REF5025': (600, 800, 1200), 'R311..R315,R325..R329 an 2,5 V': summe([(120, 125, 260), R(2.5, 'R312', 'R313', tol=.002), R(2.5, 'R314', 'R315', tol=.002), R(2.5, 'R325', 'R326', tol=.002), (170, 180, 190)]),
       'U32 LM339B': (800, 1000, 1600), 'U33 UCC27511': (60, 200, 400), 'U36 TPS3808': (1, 2.4, 6)}
u30 = summe(i10.values())
l = {'R332 (Entladung 22 kOhm)': R(u, 'R332'), 'R302..R304 (CHOP_SENSE)': R(u, 'R302', 'R303', 'R304', tol=.002), 'R308+R309 (CHOP_OV)': R(u, 'R308', 'R309', tol=.002),
     'R254..R256 (MOTION_BUS_ADC)': R(u, 'R254', 'R255', 'R256'), 'U30 (10-V-Versorgung des Choppers)': tuple(x + y for x, y in zip(u30, (15, 25, 65))), 'C312+C313 Reststrom': (5, 40, 940), 'D60/D61 SMCJ43A': (0, 0.2, 2), 'D63/D64 Sperrstrom': (0, 2, 100)}
for n, w in l.items():
    zeile(n, w, {'C312+C313 Reststrom': 'KYC: max 0,01CV = 470 µA je Stück bei 100 V nach 2 min; typ Annahme', 'U30 (10-V-Versorgung des Choppers)': 'Summe unten + IGND 25/65 µA (SBVS162B S. 5)'}.get(n, ''))
mot = summe(l.values())
zeile('Summe Kleinverbraucher Motion-Bus', mot, '= %.2f/%.2f/%.2f mA' % tuple(x / 1e3 for x in mot))
print('   davon CHOP_10V:')
for n, w in i10.items():
    zeile('  ' + n, w, '')
print(' V5V / V3V3 (mA), aus Datenblättern')
v3 = {'U10 ESP32-S3 (Funk aus)': (22, 80, 120), 'U11 INA228': (0.5, 0.64, 1.1), 'U13 VIO': (0.01, 0.09, 0.3), 'U51 TPS3431': (0, 0.01, 0.02), 'U60+U65 TMUX1511': (0, 0.07, 0.14), 'U401 + Hall-Sensor': (0, 7.5, 12.1), 'U5 TLV3011B': (0, 0.003, 0.005),
      'U26/LVC/Pullups bei Fehlerleitungen low': (0.1, 1, 6), 'R401 J22-Schleife geschlossen': (1.6, 1.7, 1.8), 'NTC-Teiler R260, R261, R324': (0.3, 0.5, 1.0)}
v5 = {'U12 -> V3V3 (Summe unten)': None, 'U12 IQ': (0, 0.05, 0.1), 'U13 TCAN1042 VCC (1 Mbit/s, dominant 40..80, Busfehler 110)': (1.5, 20, 110), 'U14 + R246 + LED-Datenleitung': (0, 0.6, 12)}
s3 = tuple(sum(x[i] for x in v3.values()) for i in range(3))
v5['U12 -> V3V3 (Summe unten)'] = s3
for n, w in v5.items():
    print('   %-58s %7.2f %7.2f %7.2f mA' % (n, *w))
s5 = tuple(sum(x[i] for x in v5.values()) for i in range(3))
print('   %-58s %7.2f %7.2f %7.2f mA  (fließt über LOGIC_GND und NT9 zurück)' % ('Summe Logik an V5V (ohne LED-Leiste)', *s5))
for n, w in v3.items():
    print('      V3V3: %-50s %7.2f %7.2f %7.2f mA' % (n, *w))
json.dump({'aon_v': VAON, 'logik_mA': s5}, open(Path(__file__).with_suffix('.json'), 'w'))
