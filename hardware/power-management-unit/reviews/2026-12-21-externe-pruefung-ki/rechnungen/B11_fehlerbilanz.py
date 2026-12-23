#!/usr/bin/env python3
"""B11: Fehlerbilanz jeder Messgroesse vom Fuehler bis zum Zahlenwert der Firmware, Minimum / nominal / Maximum (lineare Summe der
ungünstigsten Einzelfehler) und RSS (quadratische Summe).
Quellen
 Shunt   Bourns CSS4J-4026 Rev. 01/26, S. 1: ±1 %, TK ±100 ppm/K (L500), Loetwaerme 0,5 %, Load Life 1 %
 INA228  TI SLYS021A, S. 5: VOS ±1 µV, Drift ±10 nV/K, CMRR 154 dB, PSRR ±0,5 µV/V, Verstärkung ±0,05 % ±20 ppm/K, INL ±2 m%, RDIFF 92 kΩ,
         VBUS ±2,5 mV ±20 µV/K, ±0,05 % ±20 ppm/K, ZVBUS 0,8-1,2 MΩ; S. 32: 15,1 rauschfreie Bit bei 540 µs, 4 Mittelungen, ±163,84 mV
 TPS48110 TI SLUSEE5E, S. 9: VOS(SET) ±200 µV, Verstärkungsfehler ±1,27 %, I(CS-) 160/183/200 µA; Faktor 0,9 (S. 26, Gl. 12)
 ESP32-S3 Espressif Datenblatt v2.2, Tab. 5-6: Gesamtfehler nach Kalibrierung bei 25 °C: 0 dB ±5 mV (bis 850 mV), 2,5 dB ±6 mV (1100),
         6 dB ±10 mV (1600), 12 dB ±50 mV (2900). Firmware board.c benutzt fuer alle sieben Kanaele ADC_ATTEN_DB_12.
 TMUX1511 TI SCDS390B, S. 6: Leckstrom ein ±50 nA; ESP32-S3-Pin ±50 nA
 RC0805FR-07 YAGEO RC_L V.14 S. 5: ±1 %, ±100 ppm/K;  RT0805BRD07 ±0,1 %, ±25 ppm/K
 NTC     Murata NTHCG83 (R-T-Tabelle min/mitte/max), Vishay 29049 (NTCLE100E3103GB0: 2 %, B25/85 3977 K ±0,75 %)
 TLV1117LV33 TI SBVS160C S. 5: ±1,5 %; dazu Last/Leitung -> gerechnet ±2 %
 ACS71240 Allegro Rev. 16 S. 10: 010B3 132 mV/A, Nullpunkt ±15 mV (25-125 °C), ±28 mV über Lebensdauer, Empfindlichkeit ±2 % (±5,1 % Lebensdauer)
 Leitungswiderstaende: B11_kelvin.txt; Masseversatz BATT_N(R59/R61) gegen LOGIC_GND(NT9): B11_massepotential.txt (+9,4 mV je 50 A bei 20 °C)
"""
import json, math, itertools
from pathlib import Path
A = Path(__file__).resolve().parent.parent
RS = 0.5e-3
def zeile(name, soll, pos, neg, einheit, rss):
    print('  %-8s %10.3f  %10.3f … %10.3f %-3s  Fehler %+8.3f / %+8.3f %s (%s)  RSS ±%.3f' % (name, soll, soll-neg, soll+pos, einheit, -neg, pos, einheit, ('%+.1f/%+.1f %%' % (-100*neg/soll, 100*pos/soll)) if soll else '-', rss))
def summe(teile):
    pos = sum(max(a, b) for _, a, b in teile if max(a, b) > 0); neg = -sum(min(a, b) for _, a, b in teile if min(a, b) < 0)
    return pos, neg, math.sqrt(sum(((a-b)/2)**2 for _, a, b in teile))
DETAIL = True
print('1  Akkustrom ueber INA228 an RSH1 (Umrechnung Firmware: vsh*5/8 mA, 0,5 mΩ fest)')
def t_shunt(i): return 40+70*(min(i, 50)/50)**2+(25 if i > 100 else 0)       # eingebaut, 40 °C (laeufe/erwaermung.json: +69,9 K bei 50 A); 150 A 3 s: +25 K geschaetzt
for i in (0.1, 5, 50, 150):
    dT = t_shunt(i)-25; v = i*RS; tina = 45
    T = [('Shunt-Toleranz 1 %', .01*i, -.01*i), ('Shunt-TK 100 ppm/K x %.0f K' % dT, 1e-4*dT*i, -1e-4*dT*i), ('Shunt-Drift Loeten 0,5 % + Load Life 1 %', .015*i, -.015*i),
         ('INA228 Verstaerkung', (.0005+20e-6*tina)*i, -(.0005+20e-6*tina)*i), ('Filter 2x10,1 Ω an 92 kΩ', 0, -(20.2/92e3)*i), ('INL 2 m% v. E.', 2e-5*163.84e-3/RS, -2e-5*163.84e-3/RS),
         ('Offset 1 µV + 10 nV/K x %d K + CMRR/PSRR 0,4 µV' % tina, (1e-6+10e-9*tina+.4e-6)/RS, -(1e-6+10e-9*tina+.4e-6)/RS),
         ('Thermospannung (Annahme 3 µV/K x 5 K bei 50 A)', 15e-6*min((i/50)**2, 2)/RS, -15e-6*min((i/50)**2, 2)/RS), ('Rauschen 1 Wert (15,1 Bit)', 327.68e-3/2**15.1/2/RS, -327.68e-3/2**15.1/2/RS)]
    p, n, r = summe(T); zeile('%g A' % i, i, p, n, 'A', r)
    if DETAIL and i in (0.1, 50): print('        ' + '; '.join('%s %+.4f/%+.4f' % (a, b, c) for a, b, c in T))
    kal = [t for t in T if not t[0].startswith('Shunt-Tol')]; p2, n2, r2 = summe(kal)
    if i == 50: print('        davon nach Kalibrierung des Shunts (Parameter 0x0609, von der Firmware nicht benutzt): %+.2f/%+.2f A' % (-n2, p2))
print('\n2  Motionstrom ueber IMON (U2) -> R59/R60/R61 -> U60 -> R258 -> ADC 12 dB (Umrechnung 10,465 mV/A, Nullpunkt 0)')
def imon_adc(i, rs=RS, gain=1.0, vos=0.0, rset=100.0, rtr=0.28, ics=183e-6, rn=0.27, r59=10e3, r60=20e3, r61=10e3, r258=100e3, vg_je_a=9.4e-3/50, leck=0.0):
    vs = i*rs+ics*rn                                   # CS- liegt um I(CS-)*R tiefer
    im = max(0.0, 0.9*gain*(vs+vos)/(rset+rtr))
    vg = vg_je_a*i
    # Knoten RAW (u), INPUT (w): Bezug LOGIC_GND = 0, BATT_N = vg
    a11 = 1/r59+1/r60; a12 = -1/r60; a22 = 1/r60+1/r61+1/r258; b1 = im+vg/r59; b2 = vg/r61+leck
    det = a11*a22-a12*a12; w = (a11*b2-a12*b1)/det; u = (b1*a22-a12*b2)/det
    return w, u
print('   Nennwert: Empfindlichkeit %.3f mV/A (ohne Leitungs- und Masseeinfluss), mit Leitung und Masseversatz %.3f mV/A' % (imon_adc(50, rtr=0, ics=0, vg_je_a=0)[0]/50*1e3, (imon_adc(50)[0]-imon_adc(0)[0])/50*1e3))
for i in (0.1, 5, 12, 50, 150):
    nom = i
    f = lambda **k: imon_adc(i, **k)[0]*1e3/10.465
    b0 = f()
    ds = .01+1e-4*(t_shunt(i)-25)+.015
    T = [('Systematisch (Leitung, I(CS-), Masse)', b0-i, b0-i), ('Shunt', f(rs=RS*(1+ds))-b0, f(rs=RS*(1-ds))-b0), ('U2 Offset ±200 µV', f(vos=2e-4)-b0, f(vos=-2e-4)-b0), ('U2 Verstaerkung ±1,27 %', f(gain=1.0127)-b0, f(gain=.9873)-b0),
         ('Leitungen warm', f(rtr=.36, ics=2e-4, rn=.35, vg_je_a=9.4e-3/50*1.25)-b0, 0), ('Widerstaende 0,1 %/1 %', f(r59=10010, r61=10010, r60=19980, r258=101e3)-b0, f(r59=9990, r61=9990, r60=20020, r258=99e3)-b0),
         ('Leckstrom ±100 nA', f(leck=1e-7)-b0, f(leck=-1e-7)-b0), ('ADC 12 dB ±50 mV', 50/10.465, -50/10.465)]
    p, n, r = summe(T); n = min(n, i); zeile('%g A' % i, i, p, n, 'A', r)      # Anzeige kann nicht unter 0 fallen (ADC >= 0 mV)
    if i in (12, 50): print('        ' + '; '.join('%s %+.3f/%+.3f' % (a, b, c) for a, b, c in T))
    if i in (5, 12, 50):
        for at, e, vmax in (('0 dB', 5, 850), ('2,5 dB', 6, 1100)):
            T2 = [t for t in T if not t[0].startswith('ADC')]+[('ADC', e/10.465, -e/10.465)]; p, n, r = summe(T2)
            print('        mit %s (±%d mV, Bereich bis %.0f A): %+.2f / %+.2f A' % (at, e, vmax/10.465, -n, p))
print('   Spannung am IMON-Pin bei 150 A: %.2f V (linear bis min(VS-0,5 V; 5,5 V), SLUSEE5E S. 26)' % imon_adc(150)[1])
print('\n3  Akkuspannung ueber INA228 VBUS (BATT_SENSED_P gegen LOGIC_GND)')
for v in (0.02, 30, 42, 46):
    T = [('Offset', 2.5e-3+20e-6*45, -(2.5e-3+20e-6*45)), ('Verstaerkung', (.0005+20e-6*45)*v, -(.0005+20e-6*45)*v), ('R225 an 0,8-1,2 MΩ', 0, -10/.8e6*v), ('PSRR 0,25 mV/V x 0,1 V', 25e-6, -25e-6)]
    p, n, r = summe(T); zeile('%g V' % v, v, p, n, 'V', r)
print('   dazu lastabhaengig gegen die Akkuklemmen J1/J2: %.0f mV bei 50 A, %.0f mV bei 150 A (RSH1 + 96 µΩ, LOGIC_GND +11 mV je 50 A)' % (-(50*(RS+96e-6)*1e3+11), -(150*(RS+96e-6)*1e3+33)))
print('\n4  Busspannungen SYS_BUS_ADC / MOTION_BUS_ADC (200 kΩ : 10 kΩ || 100 kΩ = 1/23, ADC 12 dB), unkalibriert')
def teiler(v, ra=200e3, rb=10e3, rc=100e3, leck=0.0):
    g = 1/ra+1/rb+1/rc; return (v/ra+leck)/g
tol = .01+1e-4*40
for v in (0, 30, 42, 46):
    b0 = teiler(v)*23
    T = [('Widerstaende ±1 % ±100 ppm/K x 40 K', teiler(v, 200e3*(1-tol), 10e3*(1+tol), 100e3*(1+tol))*23-b0, teiler(v, 200e3*(1+tol), 10e3*(1-tol), 100e3*(1-tol))*23-b0),
         ('Leckstrom ±100 nA', teiler(v, leck=1e-7)*23-b0, teiler(v, leck=-1e-7)*23-b0), ('ADC ±50 mV', 1.15, -1.15)]
    p, n, r = summe(T); 
    if v == 0: n = 0.0
    zeile('%g V' % v, v, p, n, 'V', r); print('        V(ADC) %.3f V; ' % teiler(v) + '; '.join('%s %+.3f/%+.3f' % (a, b, c) for a, b, c in T))
print('   Einpunktabgleich der Verstaerkung (Firmware CALIBRATE_BUS_ADC) bei 38 V gegen INA228; Restfehler bei 45 V:')
e_ina = (.0005+20e-6*45)*38+3.4e-3
for e0, txt in ((50, 'Datenblattgrenze ±50 mV als reiner Nullpunktfehler'), (20, 'angenommen ±20 mV Nullpunkt')):
    r0 = e0*23/1e3*(45/38-1); inl = 8*.76*23/1e3
    print('     %s: %.3f V + INL ±8 LSB %.3f V + Abgleichwert (1 mV Raster, 4 Proben ±4 LSB) %.3f V + INA228 %.3f V = ±%.2f V' % (txt, r0, inl, (3)*23/1e3*45/38, e_ina*45/38, r0+inl+3*23/1e3*45/38+e_ina*45/38))
print('   groesster relativer Fehler unkalibriert bei 38 V: ±%.1f %% (Parametergrenze des Abgleichs ±5 %%)' % (100*(tol*2*22/23+1.17/38)))
print('   Schalterpruefung FW-65: defekter Schalter liegt 0,5 bis 0,8 V unter Akku; mit Fehler bei 42 V (%.2f V + INA228 0,06 V) scheinbar bis %.2f V darunter, Schwelle 3,0 V' % (2.281, .8+2.281+.063))
print('   Folge unkalibriert: Anzeige > 45,0 V (Motion-Sofortstopp) moeglich ab %.2f V, Warnung 43,5 V ab %.2f V;' % ((45-1.15-.02)/(1+1*(tol*2*22/23)), (43.5-1.15-.02)/(1+(tol*2*22/23))))
print('                       Anzeige < 45,0 V moeglich bis %.2f V (Hardware-Stopp 45,66 bis 46,34 V)' % ((45+1.15+.02)/(1-(tol*2*22/23))))
print('\n5  Temperaturen (10 kΩ an 3,3 V, NTC gegen Masse, 100 nF; Firmware: B = 3380 K, 3300 mV fest)')
tab = {}
for l in open(A/'datenblaetter/ic_modul/NCP18XH103F03RB_RT-Tabelle.txt'):
    p = l.split()
    try: tab[int(p[0])] = tuple(float(x)*1e3 for x in p[1:4])
    except (ValueError, IndexError): pass
def murata(t, k=1):
    a = int(math.floor(t)); f = t-a; return math.exp(math.log(tab[a][k])*(1-f)+math.log(tab[min(a+1, 125)][k])*f)
def vishay(t, k=1):
    K = t+273.15; r = 10000*math.exp(-14.6337+4791.842/K-115334/K**2-3.730535e6/K**3)
    if k == 1: return r
    dr = .02+.0075*3977*abs(1/K-1/298.15); return r*(1+dr) if k == 2 else r*(1-dr)
def fw(mv): 
    if mv < 33 or mv > 3267: return None
    r = 10000*mv/(3300-mv); return 1/(1/298.15+math.log(r/10000)/3380)-273.15
for name, fkt, pu in (('TH20/TH21 NCP18XH103F03RB', murata, .01+1e-4*40), ('J15 NTCLE100E3103GB0 (R324 0,1 %)', vishay, .002)):
    print('  ' + name)
    for t in (-10, 0, 25, 60, 70, 80, 85, 100, 110):
        r = fkt(t); nom = 3300*r/(r+10000); f0 = fw(nom)
        lo = [3300*s*r_/(r_+10000*p_)+e for s in (.98, 1.02) for r_ in (fkt(t, 0), fkt(t, 2)) for p_ in (1-pu, 1+pu) for e in (-50, 50)]
        w = [fw(x) for x in lo]; w = [x for x in w if x is not None]
        lo5 = [3300*s*r_/(r_+10000*p_)+e for s in (.98, 1.02) for r_ in (fkt(t, 0), fkt(t, 2)) for p_ in (1-pu, 1+pu) for e in (-5, 5)]; w5 = [fw(x) for x in lo5 if fw(x) is not None]
        print('    wahr %4d °C: %6.0f mV, Anzeige %6.1f … %6.1f … %6.1f °C  (Fehler %+5.1f / %+5.1f / %+5.1f K)%s' % (t, nom, min(w), f0, max(w), min(w)-t, f0-t, max(w)-t, '   bei 0 dB (±5 mV): %+.1f / %+.1f K' % (min(w5)-t, max(w5)-t) if nom < 850 else ''))
print('\n6  Ladestrom ueber Hall-Sensor (Vorschlag Pololu 5240 = ACS71240-010B3) an J24, ADC 12 dB')
for i in (0, 0.3, 5, 10):
    v = 1650+132*i
    T = [('Nullpunkt ±28 mV (Lebensdauer)', 28/132, -28/132), ('Empfindlichkeit ±5,1 %', .051*i, -.051*i), ('R404 1 kΩ an ADC-Leckstrom', 1e-4/132, -1e-4/132), ('ADC ±50 mV', 50/132, -50/132)]
    p, n, r = summe(T); zeile('%g A' % i, i, p, n, 'A', r)
print('   V(ADC) bei +10 A %.0f mV (Datenblattbereich 12 dB bis 2900 mV); Ladeschwelle 0,3 A = %.1f mV gegen ±50 mV ADC-Fehler' % (1650+1320, .3*132))
print('   nach Nullpunktabgleich (Offset von Sensor und ADC weg): Restfehler 5 A ±%.2f A (Empfindlichkeit 5,1 %% + INL ±8 LSB)' % (.051*5+8*.76/132))
print('\n7  Ladezustandszaehlung (Akku 17,5 Ah)')
off = (1e-6+10e-9*45+.4e-6)/RS
print('   INA228-Nullpunkt %.1f mA = %.0f mAh/Tag; Verstaerkung (Shunt 1 %% + TK + Drift + INA) rund ±%.1f %% = ±%.0f mAh je 17,5 Ah' % (off*1e3, off*24e3, 100*(.01+.0085+.015+.0014), 17500*(.01+.0085+.015+.0014)))
print('   Hall: battery.c zaehlt jeden positiven Ladestrom, auch unter der Ladeschwelle. Restnullpunkt nach Abgleich z. B. +10 mV = +%.0f mA = +%.1f Ah/Tag (%.0f %% von 17,5 Ah)' % (10/132*1e3, 10/132*24, 10/132*24/17.5*100))
print('   Rauschen um null (nur positive Haelfte gezaehlt), Annahme sigma 4 mV: +%.0f mA = +%.2f Ah/Tag' % (4*.4/132*1e3, 4*.4/132*24))
