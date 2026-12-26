#!/usr/bin/env python3
"""B05: Schwellen, Zeiten und Pegel des Motion-Gates (U2, TPS48110-Q1) als Minimum / typisch / Maximum.

Quellen
  TPS4811-Q1, SLUSEE5E (Jan. 2022, rev. April 2026), A/datenblaetter/ti/tps4811-q1.pdf
    S. 7 Grenzwerte, S. 8-9 Kennwerte (UVLO, BST, I(TMR), V(TMR), I(ISCP), V(SNS_WRN), V(SNS_SCP), IMON), S. 10 Schaltzeiten,
    S. 18 Gl. 1, S. 20 Gl. 3/4, S. 22 Gl. 6, S. 24 Gl. 10, S. 25 Gl. 11, S. 26 Gl. 12/13
  RSH2 Bourns CSS4J-4026R-L500F: 0,5 mOhm +-1 %, +-100 ppm/K, < 3 nH (S. 1)
  C10 TDK B32522C0106J000: 10 uF +-5 % (S. 12), Zeitkonstante >= 1250 s (S. 19)
  C9/C29 KEMET C1206C475K3RACTU: 4,7 uF +-10 %, X7R +-15 %, -40 % typisch bei 12 V, -13 % bei 7,6 V (Datenblattkurve DC-Bias)
  C406 TDK C2012X5R0J476M125AC: 47 uF +-20 %, X5R +-15 %, 6,3 V (keine DC-Bias-Kurve verfügbar; Annahme 0 bis -25 % bei 1,8 V)
  Hauptschalter: LM74930-Q1 SNOSDF6 S. 7, 9; R21 49,9, R22+R64 = 14,7k+301, R23 3,65k, C3 33 uF +-10 %, R24 100k
Werte der Bauteile: Netzliste A/modell/netz.net
"""
from itertools import product
from math import log, inf


def mmm(f, **k):
    """f über alle Ecken; k: name=(min, typ, max). Rückgabe (min, typ, max)."""
    typ = f(**{n: v[1] for n, v in k.items()})
    werte = [f(**dict(zip(k, c))) for c in product(*[(v[0], v[2]) for v in k.values()])]
    return min(werte + [typ]), typ, max(werte + [typ])


def zeig(t, w, e, s=1.0, n=2):
    print('  %-58s %9.*f / %9.*f / %9.*f %s' % (t, n, w[0] * s, n, w[1] * s, n, w[2] * s, e))


def tol(x, p):
    return x * (1 - p), x, x * (1 + p)


print('1. Überstrom (IWRN) und Kurzschluss (ISCP), RSH2 = 0,5 mOhm')
# Shunt: 1 % Toleranz, dazu 100 ppm/K über -20 K .. +85 K (Umgebung 5 degC bis Shunt 110 degC): -0,2 % .. +0,85 %, beide Vorzeichen
rs = (0.5e-3 * 0.99 * (1 - 0.0085), 0.5e-3, 0.5e-3 * 1.01 * (1 + 0.0085))
rset = tol(100, 0.001 + 25e-6 * 85)
i_oc = mmm(lambda v, r: v / r, v=(29.2e-3, 30.6e-3, 31.5e-3), r=rs)
zeig('Überstromschwelle I_OC (Tabelle 29,2/30,6/31,5 mV)', i_oc, 'A')
riscp = tol(2740, 0.001 + 25e-6 * 85)
v_scp = mmm(lambda i, r: i * (r + 464), i=(13.7e-6, 15.6e-6, 17.6e-6), r=riscp)
# Datenblatt-Tabelle: RISCP = 2,1k -> 35/40/45 mV (+-12,5 %); gleiche relative Breite für 2,74k
v_scp_tab = (0.875 * 49.98e-3, 49.98e-3, 1.125 * 49.98e-3)
zeig('V(SNS_SCP) aus I(ISCP) 13,7/15,6/17,6 uA', v_scp, 'mV', 1e3)
zeig('V(SNS_SCP) aus Tabelle +-12,5 %', v_scp_tab, 'mV', 1e3)
i_sc = mmm(lambda v, r: v / r, v=v_scp, r=rs)
i_sc2 = mmm(lambda v, r: v / r, v=v_scp_tab, r=rs)
zeig('Kurzschlussschwelle I_SC (aus I(ISCP))', i_sc, 'A')
zeig('Kurzschlussschwelle I_SC (aus Tabelle)', i_sc2, 'A')

print('\n2. Zeitglied TMR: C10 = 10 uF, R33 = 100k, Quelle 73/82/91 uA')
c10 = (10e-6 * 0.95 * 0.97, 10e-6, 10e-6 * 1.05 * 1.03)   # +-5 % Toleranz, +-3 % Temperatur/Alterung (Annahme, TDK-Kurve fehlt)
r33 = tol(100e3, 0.001 + 25e-6 * 60)
t = lambda c, r, i, v: -r * c * log(1 - v / (r * i))
t_flt = mmm(t, c=c10, r=r33, i=(73e-6, 82e-6, 91e-6), v=(1.03, 1.1, 1.2))
t_oc = mmm(t, c=c10, r=r33, i=(73e-6, 82e-6, 91e-6), v=(1.112, 1.2, 1.3))
zeig('t_FLT (FLT_I low -> U27 gelöscht -> INP low = wirksam)', t_flt, 'ms', 1e3, 1)
zeig('t_OC (eigene Abschaltung von U2)', t_oc, 'ms', 1e3, 1)
v_latch = mmm(lambda i, r: i * r, i=(2.1e-6, 2.5e-6, 3.3e-6), r=r33)
zeig('Verriegelung: Endwert von TMR mit 2,5-uA-Quelle', v_latch, 'V', 1, 3)
print('    V(TMR_OC) min 1,112 V, V(TMR_LOW) max 0,22 V: der obere Umschaltpunkt wird nie erreicht -> verriegelt, kein Wiederversuch')

print('\n3. Versorgung EN/UVLO: R35 226k, R36 10k, C406 47 uF')
r35, r36 = tol(226e3, 0.001 + 25e-6 * 85), tol(10e3, 0.001 + 25e-6 * 85)
il = (0.0, 0.061e-6 + 0.2e-6, 0.32e-6 + 1.7e-6)   # Pin 61/320 nA, C406: Annahme bis 1,7 uA (IR 50 MOhm*uF)
vin = lambda v, a, b, i: (v / b + i) * a + v
ein = mmm(vin, v=(1.16, 1.18, 1.20), a=r35, b=r36, i=il)
aus = mmm(vin, v=(1.10, 1.11, 1.13), a=r35, b=r36, i=il)
zeig('U2 ein (V_SYS steigend)', ein, 'V')
zeig('U2 aus (V_SYS fallend)', aus, 'V')
rth = 226e3 * 10e3 / 236e3
tau = (rth * 47e-6 * 0.8 * 0.85 * 0.75, rth * 47e-6, rth * 47e-6 * 1.2 * 1.05)
zeig('Zeitkonstante am EN/UVLO', tau, 's', 1, 3)
for v in (30.0, 36.0, 42.0):
    vf = v * 10 / 236
    vals = []
    for ta, th in zip(tau, (1.16, 1.18, 1.20)):
        vals.append(ta * log(vf / (vf - th)) if vf > th else inf)
    print('    bis EN/UVLO-Freigabe nach Einschalten von SYS_BUS bei %.0f V: %.2f / %.2f / %.2f s' % (v, *vals))
cb = 2 * 4.7e-6
cb8 = (cb * 0.9 * 0.85 * 0.85, cb * 0.93, cb * 1.1 * 1.0)   # wirksam bis rund 8 V (DC-Bias -7 % im Mittel)
t_bst = mmm(lambda c, v, i: c * v / i, c=cb8, v=(7.0, 7.6, 8.1), i=(80e-6, 100e-6, 126e-6))
zeig('Aufladen von BST bis zur Freigabe des Treibers', t_bst, 's')
cb12 = (cb * 0.9 * 0.85 * 0.9 * 0.60, cb * 0.60, cb * 1.1 * 0.62)
zeig('C_BST wirksam bei 12 V', cb12, 'uF', 1e6)
q400 = 47e-9 * (42 + 12.3)
qg = (4 * 122e-9 * 1.2, 4 * 244e-9 * 1.2, 4 * 366e-9 * 1.2)
print('    Ladung je Einschaltung: C400 %.2f uC + Qg %.2f/%.2f/%.2f uC; Datenblatt Gl. 4: C_BST > Qg/1V + 10*C1 = %.2f uF' %
      (q400 * 1e6, *[q * 1e6 for q in qg], (qg[2] / 1.0 + 10 * 47e-9) * 1e6))
print('    Spannungsabfall an C_BST ohne Nachladen höchstens %.2f V (UVLO-Schwelle fallend max. 6,9 V)' % ((q400 + qg[2]) / cb12[0]))

print('\n4. Statische Gate-Spannung (Leckstrom über R34 = 180k)')
for name, vb, ileck, rleck in (('typisch', 12.0, 0.1e-6, 1e12), ('ungünstig: D415 5 uA heiß, IGSS 4x100 nA, Platine 1 uA', 11.0, 6.4e-6, 1e12),
                               ('Leckpfad 1 MOhm Gate-Source (Feuchte, Flussmittel, ESD-Schaden)', 11.0, 0.5e-6, 1e6),
                               ('Leckpfad 300 kOhm', 11.0, 0.5e-6, 300e3), ('Leckpfad 100 kOhm', 11.0, 0.5e-6, 100e3)):
    vg = (vb / 180e3 - ileck) / (1 / 180e3 + 1 / 2.5e6 + 1 / rleck)
    print('    %-66s VGS = %5.2f V' % (name, vg))
print('    RDS(on) ist bei VGS = 10 V festgelegt; Fig. 9 (typ.): 8 V 1,35 mOhm, 7 V 1,9 mOhm, 6,5 V 3 mOhm')

print('\n5. IMON: R59 10k || (R60 20k + R61 10k || R258 100k)')
r59, r60, r61, r258 = tol(10e3, 0.001), tol(20e3, 0.001), tol(10e3, 0.001), tol(100e3, 0.01)


def imon(i, os, ge, rsn, a, b, c, d):
    p = c * d / (c + d)
    iout = 0.9 * (i * rsn + os) / 100.0 * ge
    return iout * a * (b + p) / (a + b + p) * p / (b + p)


for i in (5, 13, 45, 60, 100, 160):
    w = mmm(lambda **k: imon(i, **k), os=(-200e-6, 0, 200e-6), ge=(1 - .0127, 1, 1 + .0127), rsn=rs, a=r59, b=r60, c=r61, d=r258)
    e = 10.465e-3
    print('    I = %3d A: U(ADC) = %6.1f / %6.1f / %6.1f mV  -> mit 10,465 mV/A gelesen %.1f / %.1f / %.1f A; IMON-Pin %.2f V' %
          (i, w[0] * 1e3, w[1] * 1e3, w[2] * 1e3, w[0] / e, w[1] / e, w[2] / e, 0.9 * i * 0.5e-3 / 100 * 7442))
print('    ohne R258: %.3f mV/A, mit R258: %.3f mV/A; IMON linear bis 5,5 V am Pin = %.0f A; Klemme 6,5 V typ. -> ADC-Pfad höchstens %.2f V' %
      (0.9 * 0.5e-3 / 100 * 7500 / 3 * 1e3, imon(1, 0, 1, .5e-3, 10e3, 20e3, 10e3, 100e3) * 1e3, 5.5 / (0.9 * .5e-3 / 100 * 7442), 7.5 / 3))
rq = 1 / (1 / 10e3 + 1 / 30e3)
print('    Filter: %.0f us (C28) und %.2f ms (C251) -> Grenzfrequenz rund %.0f Hz' % (rq * 10e-9 * 1e6, 6.98e3 * 110e-9 * 1e3, 1 / (2 * 3.14159 * 6.98e3 * 110e-9)))

print('\n6. Vergleich mit dem Hauptschalter (nur für die Selektivität; Prüfung des Hauptschalters: B04)')
rs1 = rs
rlim = tol(15001, 0.001 + 25e-6 * 85)
# Gl. 3: R_ILIM = 12 * R_SET / (I_LIM * R_SNS), also Spiegelverhältnis 1,22 V / 12 = 0,1017; OCP-Komparator 1,08/1,22/1,32 V;
# Toleranz des Spiegels wie V(GE_SET) 82/90/97; Offset +-2,1 mV (nur für 6-30 mV angegeben, hier 40 mV: Annahme gleich)
i_oh = mmm(lambda vth, ge, os, r, rl: (vth * 49.9 / (1.22 / 12 * ge / 90 * rl) - os) / r,
           vth=(1.08, 1.22, 1.32), ge=(82, 90, 97), os=(-2.1e-3, 0, 2.1e-3), r=rs1, rl=rlim)
zeig('Hauptschalter Überstrom (aus Komparator, Verstärkung, Offset)', i_oh, 'A')
i_sh = mmm(lambda v, i, r, a: (v + i * a) / r, v=(17.4e-3, 20e-3, 22e-3), i=(9.5e-6, 11e-6, 12e-6), r=rs1, a=tol(3650, 0.001 + 25e-6 * 85))
zeig('Hauptschalter Kurzschluss', i_sh, 'A')
c3 = (33e-6 * 0.9 * 0.97, 33e-6, 33e-6 * 1.1 * 1.03)
th = mmm(t, c=c3, r=r33, i=(65e-6, 85e-6, 97e-6), v=(1.04, 1.1, 1.2))
zeig('Hauptschalter t_FLT (wirksam über Fehlerlatch)', th, 'ms', 1e3, 1)
print('    Zeitabstand Hauptschalter min - Motion max = %.0f ms' % ((th[0] - t_flt[2]) * 1e3))
print('    Stromfenster: Motion löst erst ab %.1f A sicher aus; PC- und 5-V-Zweig ziehen dazu bis etwa 5 A; Hauptschalter kann ab %.1f A auslösen' % (i_oc[2], i_oh[0]))
print('    Kurzschluss: Motion %.0f-%.0f A, Hauptschalter %.0f-%.0f A -> Überlappung %.0f A' % (i_sc[0], i_sc[2], i_sh[0], i_sh[2], i_sc[2] - i_sh[0]))
