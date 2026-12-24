#!/usr/bin/env python3
"""B05: Einschalten des Motion-Gates. Elektrothermisches Modell von Q7/Q8 im Linearbetrieb mit dem bestückten Gate-Netzwerk.

Schaltung (Netzliste): PU -> R34 180k -> MOTION_GATE_DRIVE; C400 47 nF + R400 1k nach BATT_N; R17-R20 je 10M; C_BST 9,4 uF nominal;
Q7||Q8 (Drain an SYS über RSH2) -> MOTION_COMMON -> Q9||Q10 -> MOTION_BUS_P. Beim Hochlaufen liegt die ganze Spannung an Q7/Q8.
Kennlinien: PSMN1R4-100ASE, 20.10.2025, S. 4 Fig. 3 (SOA), S. 5 Fig. 5 (Zth), S. 7 Fig. 10 (Übertragungskennlinie, typ.), S. 8 Fig. 15,
abgelesen mit B05_mosfetdaten.py. VGS(th) 2,0/2,64/3,6 V (S. 6): die Streuung zwischen zwei parallelen FETs wird als Versatz dVth gerechnet.
U2: V(BST-SRC) 11,0/12,0/13,0 V, t_SC 3,6/4,0/5,0 us (SLUSEE5E S. 8, 10, 12).
Quelle: Annahme 42,0 V Leerlauf, 60 mOhm (40-100 mOhm) Innen- und Leitungswiderstand.
Bus-Kapazität: Platine C312+C313+C300 = 941 uF +-20 %; Lift-Wandler 404-416 uF (externe Stückliste, gemessen);
Arme und Fahrantriebe 2981 uF (4x72 + 8x286 + 2x202,4 uF, Messwerte des Projektinhabers laut Entwurfsskript a3_einschalten_asf_ase.py) - Annahme.
"""
import json
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
D = json.load(open(HIER / 'B05_mosfetdaten.json'))
ID = np.array([1e-3, 1, 2, 5, 10, 25, 50, 75, 100, 125, 150, 200, 300.0])
V25 = np.array([2.64] + D['uebertragung']['vgs_25'])
V175 = np.array([1.60] + D['uebertragung']['vgs_175'])
ZT = D['zth']


def foster():
    """Foster-Netz an die Einzelpulskurve Zth(j-mb) (Grenzwertkurve, Endwert 0,16 K/W) anpassen."""
    from scipy.optimize import nnls
    t = np.array([z[0] for z in ZT[:7]])
    z = np.array([z[1] for z in ZT[:7]])
    tt = np.logspace(-6, 0, 61)
    zz = np.exp(np.interp(np.log(tt), np.log(t), np.log(z)))
    tau = np.array([3e-6, 3e-5, 3e-4, 1e-3, 3e-3, 1e-2, 5e-2])
    a = (1 - np.exp(-tt[:, None] / tau)) / zz[:, None]
    r, _ = nnls(a, np.ones(len(tt)))
    return r, tau


RF, TF = foster()


def soa(T, tp, v):
    """Zulässiger Strom (A) bei Einzelpuls tp (s) und VDS (V), Tmb 25 oder 125 degC; dazwischen und darüber logarithmisch."""
    def kurve(k):
        p = sorted(D['soa'][k][name])
        return p

    def lies(p):
        x, y = np.log([q[0] for q in p]), np.log([q[1] for q in p])
        return float(np.exp(np.interp(np.log(max(v, 3.0)), x, y)))
    k = str(T)
    lt = np.log([1e-5, 1e-4, 1e-3, 1e-2, 1e-1])
    li = []
    for name in ('10us', '100us', '1ms', '10ms', '100ms'):
        p = sorted(D['soa'][k][name])
        # nur der fallende Teil (rechts vom Maximum) zählt
        imax = max(range(len(p)), key=lambda i: p[i][1])
        li.append(np.log(lies(p[imax:])))
    return float(np.exp(np.interp(np.log(np.clip(tp, 1e-5, 1e-1)), lt, li)))


def i_sat(vgs, T, dv):
    f = (np.clip(T, -55, 300) - 25) / 150.0
    vt = V25 + (V175 - V25) * f + dv
    if vgs <= vt[0]:
        return 1e-3 * 10 ** ((vgs - vt[0]) / 0.1) if vgs > vt[0] - 0.5 else 0.0
    if vgs >= vt[-1]:
        return ID[-1] + (vgs - vt[-1]) * 200.0
    return float(np.interp(vgs, vt, ID))


def lauf(c_bus=4.33e-3, r_last=1e9, i_last=0.0, u_last=5.0, v0=42.0, rq=0.06, tmb=40.0, dvth=(0.0, 0.0), vbst=12.0, r34=180e3, c400=47e-9,
         cgs=18.6e-9, isc=100.0, tsc=4.0e-6 + 2.7e-6, ioc=61.2, tflt=0.144, tende=0.4, dt=10e-6, r_on=1.4e-3, einzel=False, tk=True, crss=115e-12, spur=None):
    """Zeitschrittverfahren; Strom, Bus- und Drainspannung werden je Schritt implizit gelöst (Bisektion), das Gate explizit."""
    from math import exp, tanh
    vg = vs = vc = 0.0
    dv = list(dvth) if not einzel else [0.0, 99.0]
    nf = len(RF)
    th = [[0.0] * nf, [0.0] * nf]
    ex = [exp(-dt / x) for x in TF]
    T = [tmb, tmb]
    e, ppk, vpk, ipk = [0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]
    tpk, tjmax, itot_max = 0.0, tmb, 0.0
    t_oc = t_sc = aus = t95 = None
    ca = 4 * cgs
    kb = 1.0 / (1.0 + dt / (r_last * c_bus))
    itot = 0.0
    t = 0.0
    for k in range(int(tende / dt)):
        t = k * dt
        s = [i_sat(vg - vs, T[j] if tk else 25.0, dv[j]) for j in (0, 1)]
        il = i_last if vs > u_last else 0.0
        lo, hi = 0.0, s[0] + s[1]
        for _ in range(40):
            i = 0.5 * (lo + hi)
            vsn = max((vs + dt / c_bus * (i - il)) * kb, 0.0)
            vds = v0 - rq * i - vsn
            f = sum(x * tanh(max(vds, 0.0) / max(x * r_on, 1e-9)) for x in s if x > 0)
            if f > i:
                lo = i
            else:
                hi = i
            if hi - lo < 1e-4:
                break
        itot = 0.5 * (lo + hi)
        vsn = max((vs + dt / c_bus * (itot - il)) * kb, 0.0)
        vds = max(v0 - rq * itot - vsn, 0.0)
        ii = [x * tanh(vds / max(x * r_on, 1e-9)) if x > 0 else 0.0 for x in s]
        itot_max = max(itot_max, itot)
        for j in (0, 1):
            p = ii[j] * vds
            thj = th[j]
            for m in range(nf):
                thj[m] = thj[m] * ex[m] + p * RF[m] * (1 - ex[m])
            T[j] = tmb + sum(thj)
            e[j] += p * dt
            if p > ppk[j]:
                ppk[j], vpk[j], ipk[j], tpk = p, vds, ii[j], t
        tjmax = max(tjmax, T[0], T[1])
        if spur is not None and k % 10 == 0:
            spur.append((t, vg, vs, itot, vds, T[0], T[1]))
        if itot >= isc and t_sc is None:
            t_sc = t
        if t_sc is not None and t - t_sc >= tsc:
            aus = ('Kurzschluss', t)
            break
        if itot >= ioc:
            t_oc = t if t_oc is None else t_oc
            if t - t_oc >= tflt:
                aus = ('Überstrom', t)
                break
        else:
            t_oc = None
        idrv = max(vs + vbst - vg, 0.0) / r34 - (vg - vs) / 2.5e6
        i400 = (vg - vc) / 1e3
        vc += dt * i400 / c400
        dvs = vsn - vs
        vg += (dt * (idrv - i400) + ca * dvs) / (ca + 2 * crss)
        vs = vsn
        if t95 is None and vs > 0.95 * (v0 - rq * itot) and vds < 1.0:
            t95 = t
        if t95 is not None and t > t95 + 0.2:
            break
    return dict(t95=t95, aus=aus, i_max=itot_max, e=np.array(e), ppk=np.array(ppk), vpk=vpk, ipk=ipk, tpk=tpk, tj=tjmax, vs=vs, t=t)


def ausnutzung(r, T):
    """Verhältnis Strom zu SOA; gleichwertige Pulsdauer = Energie / Spitzenleistung des stärker belasteten FET."""
    j = int(np.argmax(r['ppk']))
    tp = r['e'][j] / r['ppk'][j]
    return r['ipk'][j] / soa(T, tp, r['vpk'][j]), tp, j


def zeile(name, r):
    a25, tp, j = ausnutzung(r, 25)
    a125, _, _ = ausnutzung(r, 125)
    print('  %-66s I max %6.1f A  t95 %-7s E %5.2f/%5.2f J  Ppk %6.0f W bei %4.1f V  tp %5.1f ms  SOA25 %4.2f  SOA125 %4.2f  Tj max %4.0f degC  %s' % (
        name, r['i_max'], ('%.1f ms' % (r['t95'] * 1e3)) if r['t95'] else '-', r['e'][0], r['e'][1], r['ppk'][j], r['vpk'][j], tp * 1e3, a25, a125, r['tj'],
        ('Aus: %s nach %.1f ms' % (r['aus'][0], r['aus'][1] * 1e3)) if r['aus'] else ''))


if __name__ == '__main__':
    print('Foster-Netz Zth(j-mb): R = %s K/W, tau = %s s, Summe %.3f' % (np.round(RF, 4), TF, RF.sum()))
    print('\nA. Rampe ohne Last (Handrechnung): dV/dt = (V_BST - VGS)/R34 / (C400 + 2*Crss)')
    for n, vb, vg_, r, c, cr in (('langsam', 11.0, 4.5, 181.8e3, 49.4e-9, 2 * 600e-12), ('typisch', 12.0, 3.6, 180e3, 47e-9, 2 * 250e-12), ('schnell', 13.0, 2.6, 178.2e3, 44.7e-9, 2 * 60e-12)):
        s = ((vb - vg_) / r - vg_ / 2.5e6) / (c + cr)
        print('   %-8s %6.0f V/s -> 42 V in %.0f ms; Ladestrom %.2f A je mF' % (n, s, 42 / s * 1e3, s * 1e-3))
    print('\nB. Einschalten auf Kapazität (ein FET trägt alles, ungünstigste Aufteilung); Ausnutzung gegen die SOA eines FET')
    for name, kw in (('Platine allein 941 uF', dict(c_bus=941e-6)), ('mit Lift 1,36 mF', dict(c_bus=1.357e-3)),
                     ('mit Antrieben 4,33 mF', dict(c_bus=4.33e-3)), ('4,33 mF +20 %, schnelle Rampe, 2 A Last', dict(c_bus=5.2e-3, vbst=13.0, c400=44.7e-9, r34=178.2e3, i_last=2.0)),
                     ('4,33 mF +20 %, schnelle Rampe, 5 A Last', dict(c_bus=5.2e-3, vbst=13.0, c400=44.7e-9, r34=178.2e3, i_last=5.0)),
                     ('10 mF, schnelle Rampe, 5 A Last', dict(c_bus=10e-3, vbst=13.0, c400=44.7e-9, r34=178.2e3, i_last=5.0))):
        zeile(name + ', Tmb 65', lauf(einzel=True, tmb=65.0, **kw))
    print('   Aufteilung auf Q7/Q8 bei 4,33 mF:')
    for dv in (0.0, 0.1, 0.3, 0.6):
        r = lauf(dvth=(0.0, dv), tmb=65.0)
        print('     dVth %.1f V: Energie %.2f / %.2f J, Anteil des stärkeren %.0f %%' % (dv, r['e'][0], r['e'][1], 100 * r['e'][0] / r['e'].sum()))
    print('\nC. Einschalten auf Kurzschluss am Motion-Bus (5 mOhm), mit Quelle 60 mOhm')
    for name, kw in (('gleiche FETs, typisch, Tmb 25', dict(tmb=25.0)), ('gleiche FETs, typisch, Tmb 65', dict(tmb=65.0)),
                     ('dVth 0,3 V, typisch, Tmb 25', dict(tmb=25.0, dvth=(0.0, 0.3))),
                     ('dVth 0,3 V, typisch, Tmb 65', dict(tmb=65.0, dvth=(0.0, 0.3))),
                     ('dVth 0,6 V, typisch, Tmb 65', dict(tmb=65.0, dvth=(0.0, 0.6))),
                     ('dVth 1,0 V, typisch, Tmb 65', dict(tmb=65.0, dvth=(0.0, 1.0))),
                     ('günstig: gleiche FETs, I_SC 86 A, schnelles Gate, Tmb 25', dict(tmb=25.0, isc=86.0, vbst=13.0, cgs=11.2e-9, c400=44.7e-9, r34=178.2e3, tsc=5e-6)),
                     ('ungünstig: dVth 0,6 V, I_SC 115 A, langsames Gate, Tmb 65', dict(tmb=65.0, dvth=(0.0, 0.6), isc=115.0, vbst=11.0, cgs=26e-9, c400=49.4e-9, r34=181.8e3, tsc=8e-6)),
                     ('Quelle 100 mOhm, dVth 0,3 V, Tmb 65', dict(tmb=65.0, dvth=(0.0, 0.3), rq=0.1)),
                     ('Akku 33 V, dVth 0,3 V, Tmb 65', dict(tmb=65.0, dvth=(0.0, 0.3), v0=33.0))):
        zeile(name, lauf(r_last=5e-3, c_bus=941e-6, **kw))
    print('\nD. Einschalten auf einen niederohmigen Fehler oder eine Widerstandslast (dVth 0,3 V, Tmb 65, 4,33 mF)')
    for r in (0.05, 0.1, 0.2, 0.3, 0.45, 0.6, 0.8, 1.2, 2.0, 4.1, 8.2):
        zeile('R = %.2f Ohm' % r, lauf(r_last=r, tmb=65.0, dvth=(0.0, 0.3)))
    print('\nE. Zeitkonstante Leistung des Lift-Wandlers während der Rampe (Annahme: 24 V / 20 A, Wirkungsgrad 0,9, startet ab 18 V Bus): als Stromsenke genähert')
    for i in (13.0, 20.0, 26.0):
        zeile('4,33 mF, Konstantstrom %.0f A ab 18 V, ein FET, Tmb 65' % i, lauf(einzel=True, tmb=65.0, i_last=i, u_last=18.0))
    print('\nF. Wirkung möglicher Abhilfen auf das Einschalten auf Kurzschluss (dVth 0,3 V, Tmb 65); keine Lösungsvorgabe, nur Größenordnung')
    for name, kw in (('bestückt: R34 180k, C400 47 nF, I_SC 100 A', {}),
                     ('R34 39k, C400 220 nF (gleiche Rampe)', dict(r34=39e3, c400=220e-9)),
                     ('Abbruch durch Firmware bei 10 ms (Bus bleibt bei 0 V)', dict(tende=10e-3)),
                     ('Abbruch durch Firmware bei 8 ms', dict(tende=8e-3)),
                     ('I_SC 60 A', dict(isc=60.0))):
        r = lauf(r_last=5e-3, c_bus=941e-6, tmb=65.0, dvth=(0.0, 0.3), **kw)
        zeile(name, r)
    r = lauf(tmb=65.0, einzel=True, r34=39e3, c400=220e-9)
    zeile('Kontrolle: Rampe auf 4,33 mF mit R34 39k, C400 220 nF, ein FET', r)
    # PSMN1R0-100ASEJ (ursprüngliche Wahl E2a), Datenblatt 20.10.2025, S. 4 Fig. 3, aus der Vektorgrafik abgelesen bei 35,5 V:
    # 25 degC: 1 ms 119,0 A, 10 ms 50,8 A; 125 degC rund 0,70-fach (70,4 A statt 100,5 A bei 42 V, 1 ms). Ciss 26 nF (S. 6).
    r = lauf(r_last=5e-3, c_bus=941e-6, tmb=65.0, dvth=(0.0, 0.3), cgs=26e-9)
    j = int(np.argmax(r['ppk']))
    tp = r['e'][j] / r['ppk'][j]
    i25 = 119.0 * (tp / 1e-3) ** (np.log10(50.8 / 119.0))
    print('  PSMN1R0-100ASEJ statt 1R4 (Übertragungskennlinie wie 1R4 angenommen): %.0f A bei %.1f V, tp %.1f ms -> SOA25 %.2f, SOA125 %.2f' % (r['ipk'][j], r['vpk'][j], tp * 1e3, r['ipk'][j] / i25, r['ipk'][j] / i25 / 0.70))
    print('\nG. Abbruch durch die Firmware, wenn IMON in der Rampe über 15 A meldet, der Bus aber unter 3 V steht (Reaktionszeit einschließlich IMON-Filter und Abtastung)')
    for ecke, kw in (('typisch', {}), ('langsam, dVth 0,6 V, VBST 11 V, Ciss 26 nF', dict(dvth=(0.0, 0.6), vbst=11.0, cgs=26e-9, c400=49.4e-9, r34=181.8e3)),
                     ('schnell, VBST 13 V, Ciss 11 nF', dict(vbst=13.0, cgs=11.2e-9, c400=44.7e-9, r34=178.2e3))):
        for td in (1e-3, 2e-3, 3e-3):
            a = dict(dvth=(0.0, 0.3))
            a.update(kw)
            r1 = lauf(r_last=5e-3, c_bus=941e-6, tmb=65.0, isc=15.0, tsc=td, **a)
            r2 = lauf(r_last=5e-3, c_bus=941e-6, tmb=65.0, **a)
            r = r1 if r1['aus'][1] < r2['aus'][1] else r2
            zeile('%s, Reaktion %.0f ms' % (ecke, td * 1e3), r)
    print('   Beginn der Leitung (10 % des Busses) im Normalfall:')
    for ecke, kw in (('typisch', {}), ('langsam', dict(vbst=11.0, cgs=26e-9, c400=49.4e-9, r34=181.8e3, dvth=(0.96, 0.96))), ('schnell', dict(vbst=13.0, cgs=11.2e-9, c400=44.7e-9, r34=178.2e3, dvth=(-0.64, -0.64)))):
        sp = []
        lauf(tmb=65.0, spur=sp, **kw)
        t1 = next(x[0] for x in sp if x[2] > 1.0)
        t4 = next(x[0] for x in sp if x[2] > 4.2)
        print('     %-8s Bus 1 V nach %.1f ms, 4,2 V nach %.1f ms, größter Strom %.1f A' % (ecke, t1 * 1e3, t4 * 1e3, max(x[3] for x in sp)))
