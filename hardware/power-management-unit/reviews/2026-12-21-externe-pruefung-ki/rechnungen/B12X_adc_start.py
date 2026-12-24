#!/usr/bin/env python3
"""B12X: eigene Nachrechnung zu B12-01 (ADC-GPIO beim Start zwischen 1,4 V und 2,0 V).

Quellen:
 - Espressif ESP32-S3 Hardware Design Guidelines v1.9, gedruckte S. 18 (1.3.11, Attention): <= 1,4 V oder > 2,0 V in den
   ersten 5 ms nach CHIP_PU = 0,75 x VDD.
 - Netzliste A/modell/netze.json (Werte siehe unten), Bauteiltoleranzen Yageo RC0805FR 1 %, TNPW0805 0,1 %.
 - TI TLV1117LV SBVS160C S. 5: 3,3 V +-1,5 %.
 - Murata NTHCG83 R-T-Tabelle NCP18XH103F03RB (Rmin/Rmitte/Rmax).
 - Vishay 29049: NTCLE100E3103GB0, 10 kOhm +-2 %, B25/85 = 3977 K +-0,75 %.
 - Allegro ACS71240 Rev. 16 S. 10: 1,65 V, 132 mV/A, Nullpunktfehler (Datenblatt) +-10 mV angesetzt.
"""
import math, re
from pathlib import Path
A = Path(__file__).resolve().parent.parent
VL, VH = 1.4, 2.0
V3 = (3.3*0.985, 3.3, 3.3*1.015)

# --- 1. NTC-Teiler TH20/TH21 aus der Herstellertabelle
tab = {}
for z in (A/'datenblaetter/ic_modul/NCP18XH103F03RB_RT-Tabelle.txt').read_text(errors='replace').splitlines():
    m = re.match(r'\s*(-?\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$', z)
    if m: tab[int(m[1])] = tuple(float(x)*1e3 for x in m.groups()[1:])
T = sorted(tab)
def r_ntc(t, k):
    a = min(max(T[0], math.floor(t)), T[-2]); f = t-a
    return math.exp((1-f)*math.log(tab[a][k]) + f*math.log(tab[a+1][k]))
def temp_bei(v, vcc, rv, k):
    r = rv*v/(vcc-v)
    lo, hi = -39.0, 120.0
    for _ in range(60):
        mid = (lo+hi)/2
        if r_ntc(mid, k) > r: lo = mid
        else: hi = mid
    return lo
print('1) TH20/TH21 (NCP18XH103F03RB) mit 10 kOhm an V3V3')
nom = (temp_bei(VH, 3.3, 10e3, 1), temp_bei(VL, 3.3, 10e3, 1))
unten = min(temp_bei(VH, v, 10e3*f, k) for v in V3 for f in (0.99, 1.01) for k in (0, 1, 2))
oben = max(temp_bei(VL, v, 10e3*f, k) for v in V3 for f in (0.99, 1.01) for k in (0, 1, 2))
sicher_u = max(temp_bei(VH, v, 10e3*f, k) for v in V3 for f in (0.99, 1.01) for k in (0, 1, 2))
sicher_o = min(temp_bei(VL, v, 10e3*f, k) for v in V3 for f in (0.99, 1.01) for k in (0, 1, 2))
print('   verboten nominal %.1f bis %.1f °C; mit Toleranz moeglich ab %.1f bis %.1f °C; in jedem Fall verboten %.1f bis %.1f °C' % (*nom, unten, oben, sicher_u, sicher_o))
print('   Spannung bei 25 °C: %.3f V' % (3.3*10/(20)))

# --- 2. J15-NTC (NTCLE100E3103GB0) mit R324 10,0 kOhm 0,1 %
def r_vishay(t, tol=0.0, b=3977.0):
    # Vishay-Erweiterung S. 2: ln-Reihe; hier B-Modell um 25 °C (Fehler im Bereich 0..45 °C < 1,5 %)
    return 10e3*(1+tol)*math.exp(b*(1/(t+273.15)-1/298.15))
def temp_v(v, vcc, rv, tol, b):
    r = rv*v/(vcc-v)
    return 1/(1/298.15 + math.log(r/(10e3*(1+tol)))/b) - 273.15
g = [temp_v(VH, v, 10e3*f, t, b) for v in V3 for f in (0.999, 1.001) for t in (-.02, 0, .02) for b in (3977*.9925, 3977*1.0075)]
h = [temp_v(VL, v, 10e3*f, t, b) for v in V3 for f in (0.999, 1.001) for t in (-.02, 0, .02) for b in (3977*.9925, 3977*1.0075)]
print('2) J15-NTC: verboten nominal %.1f bis %.1f °C, mit Toleranz %.1f bis %.1f °C' % (temp_v(VH, 3.3, 10e3, 0, 3977), temp_v(VL, 3.3, 10e3, 0, 3977), min(g), max(h)))

# --- 3. Hall-Eingang
print('3) Hall-Eingang J24')
for name, q, s in (('ACS71240-010B3 (Pololu 5240)', 1.65, 0.132),):
    print('   %s: verboten von %+.2f bis %+.2f A' % (name, (VL-q)/s, (VH-q)/s))
print('   Umgekehrte Einbaurichtung (Ladestrom senkt die Spannung): bei 0 A weiter 1,65 V -> verboten')
r_pu, r_pd, r403 = 10e3, 10e3, 100e3
rp = r_pd*r403/(r_pd+r403)
print('   Ersatz am Pruefstand 2 x 10 kOhm mit R403 = 100 kOhm nach Masse: %.3f V (nicht 1,65 V)' % (3.3*rp/(rp+r_pu)))
vals = []
for a in (.95, 1.05):
    for b in (.95, 1.05):
        for v in V3:
            p = r_pd*b*r403/(r_pd*b+r403); vals.append(v*p/(p+r_pu*a))
print('   mit 5-%%-Widerstaenden und V3V3-Toleranz: %.3f bis %.3f V' % (min(vals), max(vals)))

# --- 4. SYS_BUS_ADC: laeuft mit SW_RESET_N (= EN) hoch
print('4) SYS_BUS_ADC (R250+R251 200 kOhm / R252 10 kOhm, C247 1 nF, U60, R253 100 kOhm, C248 100 nF)')
def bus(u, ro, ru, rb, c):
    g = 1/ro + 1/ru + 1/rb
    return u/ro/g, c/g
def zeit_im_verbot(u, ro, ru, rb, c, ende=5e-3):
    vend, tau = bus(u, ro, ru, rb, c)
    if vend <= VL: return vend, None, 0.0
    t1 = -tau*math.log(1-VL/vend)
    t2 = -tau*math.log(1-VH/vend) if vend > VH else math.inf
    return vend, t1, max(0.0, min(ende, t2)-t1)
for u in (27.5, 31.5, 33, 36, 39, 42):
    v, t1, d = zeit_im_verbot(u, 200e3, 10e3, 100e3, 101e-9)
    print('   %.1f V: Endwert %.3f V, 1,4 V nach %s, im Verbot %.2f ms der 5 ms' % (u, v, '%.2f ms' % (t1*1e3) if t1 else '-', d*1e3))
print('   Grenze 1,4 V bei Bus %.1f V nominal, %.1f bis %.1f V mit 1 %%' % (VL*200e3*(1/200e3+1/10e3+1/100e3), VL*198e3*(1/198e3+1/10.1e3+1/101e3), VL*202e3*(1/202e3+1/9.9e3+1/99e3)))
for ru in (6.2e3, 6.8e3):
    print('   mit R252 = %.1f kOhm: 1,4 V erst bei %.1f V (1-%%-Ecke %.1f V); Endwert bei 42 V %.3f V' % (ru/1e3, VL*200e3*(1/200e3+1/ru+1/100e3), VL*198e3*(1/198e3+1/(1.01*ru)+1/101e3), bus(42, 200e3, ru, 100e3, 1e-7)[0]))

# --- 5. Abhilfe NTC per Bestueckung: Vorwiderstand 33 kOhm
print('5) NTC-Vorwiderstand 33 kOhm: 1,4 V ueberschritten unter %.1f °C (nominal), %.1f °C (unguenstig); Spannung bei 25 °C %.3f V, bei 85 °C %.3f V'
      % (temp_bei(VL, 3.3, 33e3, 1), max(temp_bei(VL, v, 33e3*f, k) for v in V3 for f in (.99, 1.01) for k in (0, 1, 2)), 3.3*10/43, 3.3*tab[85][1]/(33e3+tab[85][1])))

# --- 6. Abhilfe Hall ohne Eingriff in die Platine
# --- 5b. Folge dieser Abhilfe fuer die Temperaturmessung (HDG v1.9 S. 18: ATTEN=3 +-50 mV, ATTEN=0 +-5 mV bis 850 mV)
print('5b) Messfehler der NTC-Kanaele (Firmware board.c: alle Kanaele ADC_ATTEN_DB_12)')
for rv in (10e3, 33e3):
    for t in (60, 70, 80):
        f = lambda x: 3.3*r_ntc(x, 1)/(rv+r_ntc(x, 1))
        st = f(t)-f(t+1)
        print('   %2.0f kOhm, %d °C: %.3f V, %.1f mV/K -> +-50 mV (ATTEN 3) = +-%.1f K; +-5 mV (ATTEN 0) = +-%.1f K' % (rv/1e3, t, f(t), st*1e3, 50/(st*1e3), 5/(st*1e3)))
print('   33 kOhm: 850 mV (Ende ATTEN 0) bei %.1f °C' % temp_bei(0.85, 3.3, 33e3, 1))
print('6) Hall-Eingang ohne Leiterbahn-Nacharbeit')
print('   a) Sensor mit 3,3 V und Nullpunkt 0,1 x VS = 0,33 V (z. B. TI TMCS1101A1U..A4U: 50/100/200/400 mV/A):')
for s in (0.05, 0.1, 0.2, 0.4):
    vmax = VL-0.33*1.015
    print('      %3.0f mV/A: unter 1,4 V bis %.1f A Ladestrom' % (s*1e3, vmax/s))
print('   b) Teiler auf vorhandenen Plaetzen: R404 = 1 kOhm, C404 durch Widerstand R ersetzt, Ladestrom senkt die Spannung:')
for r in (2.2e3, 3.3e3, 4.7e3):
    k = r/(r+1e3)
    print('      R = %.1f kOhm: 0 A -> %.3f V (max. %.3f V), -10 A -> %.3f V, Last am Sensor %.1f kOhm (Datenblatt fordert >= 10 kOhm)' % (r/1e3, 1.65*k, 1.67*k*1.004, 0.33*k, (r+1e3)/1e3))
print('   c) Teiler am Sensor im Kabel: 4,7 kOhm in Reihe, 10 kOhm nach Masse (Last 14,7 kOhm), Ladestrom senkt die Spannung:')
rp10 = 10e3*100e3/(110e3); k = rp10/(rp10+4.7e3)
print('      0 A -> %.3f V (max. %.3f V), -5 A -> %.3f V, -10 A -> %.3f V' % (1.65*k, 1.67*k*1.01, (1.65-.66)*k, .33*k))
