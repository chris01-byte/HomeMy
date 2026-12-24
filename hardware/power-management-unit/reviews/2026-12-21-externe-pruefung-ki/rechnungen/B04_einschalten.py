#!/usr/bin/env python3
"""B04.1: Einschalten von Q1-Q3 über HGATE (U1) auf Kapazität, Last und Kurzschluss; Belastung gegen die SOA.

Eingangswerte und Quellen
  U1 LM74930-Q1, SNOSDF6 (Oktober 2023)
    S. 8  I(HGATE) Quelle 39/55/75 uA, Senke 128 (min)/180 (typ) mA; V(HGATE)-V(OUT) 10/11,1/14,5 V
    S. 7  V(HV_SCP) 17,4/20/22 mV; ISCP 9,5/11/12 uA; S. 8 tSCP_DLY 3,5 typ / 5,5 max us
    S. 20 Abschnitt 7.3.6.1: LV_SCP (20 mV) wirkt nur bei V(CS-) < 3 V, hier liegt CS- immer an der Akkuspannung
  Netzliste: R23 = 3,65 kOhm, C5 = 1 nF, RSH1 = 0,5 mOhm ±1 % ±100 ppm/K, R11-R13 = 10 MOhm, kein CdVdT an MAIN_HGATE
  FET: B04_fetmodell.py (PSMN1R0-100ASF)
Annahmen (benannt)
  Akku 42,0 V, Quelle und Leitung 60 mOhm (Bereich 20..100 mOhm), Mounting-Base-Temperatur konstant während des Pulses.
  Kapazität am Systembus: C408-C410 je 4,7 uF X7S 100 V, bei 42 V auf 45..100 % (keine Bias-Kurve im Paket), C21/C26 100 nF.
  Kapazität hinter einem durchlegierten Motion-Gate: 3921 uF (Entwurf, gemessen) + 416 uF Lift-Wandler (gemessen) = 4337 uF.
Verfahren: Zustandsgleichungen je FET mit eigener Schwelle (dVth) und Sperrschichttemperatur (Foster-Netz aus Zth);
  Bewertung nach TI SLVA673A: gleichwertiger Rechteckpuls t = E/Pmax bei VDS(Pmax) gegen die SOA-Kurve.
"""
import math
import sys

import numpy as np

import B04_fetmodell as F

R_F, TAU = F.foster()
VBAT, RSH = 42.0, 0.5e-3


def lauf(cbus, rlast=None, rkurz=None, ih=55e-6, cgs=23.9e-9, fcrss=1.0, dvth=(0, 0, 0), tmb=25.0, rq=60e-3, vscp=60.15e-3,
         tscp=3.65e-6 + 3.5e-6, isenke=0.18, vth_offset=0.0, tmax=40e-3, dt0=2e-7, vd=0.8, iecl=0.0, soatab=F.SOA, u0=0.0):
    """Ein Lauf. dvth: Abweichung der Schwelle je FET. Rückgabe Kennwerte."""
    n = len(dvth)
    vg = u0            # Gate gegen gemeinsame Source, Start bei 0
    vs = 0.0           # MAIN_COMMON (hinter Diode: Bus = vs - vd)
    ub = 0.0
    dT = np.zeros((n, len(TAU)))
    t, ausgeloest, tdet = 0.0, None, None
    E = np.zeros(n)
    Pm, Vpm, Ipm, Imax, Tmax = np.zeros(n), np.zeros(n), np.zeros(n), 0.0, tmb
    leck = 11.0 / 10e6 * n
    spur = []
    while t < tmax:
        tj = tmb + dT.sum(axis=1)
        isat = np.array([F.id_von_vgs(vg - vth_offset - dvth[k], tj[k]) for k in range(n)])
        itot_soll = isat.sum()
        # Knoten: VDS = VBAT - i*(rq+..) - vs
        # Quelle/Source: bei Kapazität folgt vs aus dem Strom, bei Kurzschluss aus R
        if rkurz is not None:
            vsq = vd + itot_soll * rkurz
            vds = VBAT - itot_soll * (rq + RSH) - vsq
        else:
            vsq = vs
            vds = VBAT - itot_soll * (rq + RSH) - vs
        if vds < 0.05:      # Triodenbereich erreicht: Rampe beendet
            vds = 0.05
            i = np.full(n, max(0.0, (VBAT - vsq) / (rq + RSH)) / n)
            itot = i.sum()
            triode = True
        else:
            i, itot, triode = isat, itot_soll, False
        # Gate-Bilanz: ih = n*Cgs*dVGS + sum(Crss)*d(VG-VD) ; VG = VGS + vs, VD ~ VBAT - i*rq
        cg = n * cgs
        cd = n * F.crss(vds) * fcrss
        icap = itot
        if rkurz is not None:
            dvs = 0.0
        else:
            il = iecl
            if rlast:
                il += max(ub, 0) / rlast
            icap = itot - il
            dvs = icap / cbus if not triode else 0.0
        if ausgeloest is None:
            iq = ih - leck
            dvg = (iq - cd * dvs) / (cg + cd)
        else:
            dvg = -isenke / (cg + cd)
        # Zeitschritt
        dt = dt0
        if itot < 0.01 and ausgeloest is None:
            dt = 2e-6
        elif itot < 1 and ausgeloest is None:
            dt = 5e-7
        p = i * vds
        E += p * dt
        for k in range(n):
            if p[k] > Pm[k]:
                Pm[k], Vpm[k], Ipm[k] = p[k], vds, i[k]
        ex = np.exp(-dt / TAU)                      # exakte Lösung je Schritt, stabil auch für dt > TAU
        dT = dT * ex[None, :] + p[:, None] * R_F[None, :] * (1 - ex[None, :])
        Imax = max(Imax, itot)
        Tmax = max(Tmax, tj.max())
        vg = min(vg + dvg * dt, 11.1)
        if vg < 0:
            break
        vs = min(vs + dvs * dt, VBAT)
        ub = max(vs - vd, 0)
        if itot * RSH > vscp and tdet is None:
            tdet = t
        if tdet is not None and ausgeloest is None and t - tdet >= tscp:
            ausgeloest = t
        if ausgeloest is not None and itot < 0.5:
            break
        if triode and ausgeloest is None:
            break
        t += dt
        spur.append((t, vg, vs, itot, vds, i.max(), tj.max()))
    k = int(np.argmax(E))
    teq = E[k] / Pm[k] if Pm[k] > 0 else 0
    isoa = F.soa(max(Vpm[k], 1.0), max(teq, 1e-5), tmb, soatab)
    isoan = F.soa(max(Vpm[k], 1.0), max(teq, 1e-5), tmb, soatab, 'NX')
    return dict(t_ende=t, ausgeloest=ausgeloest, Imax=Imax, IFETmax=Ipm[k], VDS=Vpm[k], Pmax=Pm[k], E=E[k], teq=teq, Isoa=isoa,
                ausnutzung=Ipm[k] / isoa if isoa else 0, ausnutzung_nx=Ipm[k] / isoan if isoan else 0, Tjmax=Tmax, ub=ub, anteil=E[k] / E.sum() if E.sum() else 0, spur=spur)


def zeile(name, r):
    return '%-66s Imax %6.1f A | FET max %6.1f A bei VDS %4.1f V | E %6.3f J | t_eq %6.0f us | SOA %6.1f A | Ausnutzung %5.2f (NX %5.2f) | Tj(1D) %4.0f °C | %s Bus %4.1f V' % (
        name, r['Imax'], r['IFETmax'], r['VDS'], r['E'], r['teq'] * 1e6, r['Isoa'], r['ausnutzung'], r['ausnutzung_nx'], r['Tjmax'],
        'Auslösung %5.2f ms' % (r['ausgeloest'] * 1e3) if r['ausgeloest'] else 'keine Auslösung   ', r['ub'])


if __name__ == '__main__':
    print('Schwelle Kurzschluss (HV_SCP): V = Vth + R23*ISCP')
    for n, v, i, rs in (('min', 17.4e-3, 9.5e-6, RSH * 1.01 * 1.0085), ('typ', 20e-3, 11e-6, RSH), ('max', 22e-3, 12e-6, RSH * 0.99 * 0.9915)):
        vs = v + 3650 * i
        print('   %s: %.2f mV -> %.1f A' % (n, vs * 1e3, vs / rs))
    print('\n1) Normales Einschalten: nur Platinenkapazität am Systembus, Motion-Gate aus, eFuses noch gesperrt')
    for n, kw in (('typ: 7 uF, 55 uA', dict(cbus=7.0e-6)),
                  ('schnell: 15 uF, 75 uA, Crss x0,1, Cgs min', dict(cbus=15.7e-6, ih=75e-6, fcrss=0.1, cgs=14.2e-9, dvth=(0,))),
                  ('langsam: 15 uF, 39 uA', dict(cbus=15.7e-6, ih=39e-6, cgs=33.3e-9)),
                  ('heiß (Tmb 100 °C): 15 uF, 75 uA, Crss x0,1, 1 FET', dict(cbus=15.7e-6, ih=75e-6, fcrss=0.1, cgs=14.2e-9, dvth=(0,), tmb=100.0))):
        print('  ', zeile(n, lauf(**kw)))
    print('\n2) Einschalten in einen Kurzschluss am Systembus (5 mOhm)')
    faelle = []
    for tmb in (25.0, 90.0):
        for nm, ih, cgs, vs, td, rq in (('55 uA, Ciss typ, SCP typ, Quelle 60 mOhm', 55e-6, 23.9e-9, 60.15e-3, 7.15e-6, 60e-3),
                                        ('75 uA, Ciss min, SCP min, Quelle 100 mOhm', 75e-6, 14.2e-9, 52.08e-3, 7.15e-6, 100e-3),
                                        ('39 uA, Ciss max, SCP max, Quelle 20 mOhm', 39e-6, 33.3e-9, 65.8e-3, 9.2e-6, 20e-3)):
            for dn, dv in (('3 FETs gleich', (0, 0, 0)), ('dVth 0,2 V', (0, 0.2, 0.2)), ('ein FET trägt alles', (0, 1.5, 1.5))):
                r = lauf(1, rkurz=5e-3, ih=ih, cgs=cgs, vscp=vs, tscp=td, dvth=dv, tmb=tmb, rq=rq)
                faelle.append(r)
                print('  ', zeile('Tmb %3.0f °C, %s, %s' % (tmb, nm, dn), r))
    print('   Spanne der Ausnutzung: %.2f ... %.2f (Abwertung TI), %.2f ... %.2f (Abwertung NX)' % (min(x['ausnutzung'] for x in faelle), max(x['ausnutzung'] for x in faelle), min(x['ausnutzung_nx'] for x in faelle), max(x['ausnutzung_nx'] for x in faelle)))
    print('\n   Vergleich A: Auslösung bei 40 A (20 mV, LV_SCP; nur wirksam, wenn der Shunt hinter den FETs liegt, SNOSDF6 S. 20)')
    for tmb in (25.0, 90.0):
        for dn, dv in (('dVth 0,2 V', (0, 0.2, 0.2)), ('ein FET trägt alles', (0, 1.5, 1.5))):
            print('  ', zeile('Tmb %3.0f °C, 55 uA, typ, %s' % (tmb, dn), lauf(1, rkurz=5e-3, vscp=20e-3, tscp=4e-6, dvth=dv, tmb=tmb)))
    print('   Vergleich B: wie typ, aber SOA-Kurve des PSMN1R0-100ASE (nur SOA getauscht)')
    for tmb in (25.0, 90.0):
        for dn, dv in (('dVth 0,2 V', (0, 0.2, 0.2)), ('ein FET trägt alles', (0, 1.5, 1.5))):
            print('  ', zeile('Tmb %3.0f °C, 55 uA, typ, %s' % (tmb, dn), lauf(1, rkurz=5e-3, dvth=dv, tmb=tmb, soatab=F.SOA_ASE)))
    print('\n3) Teilkurzschluss/Last am Systembus: Widerstand, Kapazität 7 uF')
    for rl in (4.2, 2.1, 1.0, 0.6, 0.4, 0.3):
        for tmb in (25.0, 90.0):
            print('  ', zeile('R = %.1f Ohm, Tmb %3.0f °C, typ, dVth 0,2 V' % (rl, tmb), lauf(7e-6, rlast=rl, dvth=(0, 0.2, 0.2), tmb=tmb)))
    print('\n4) Einschalten auf 4337 uF (Motion-Gate durchlegiert, Antriebe und Lift-Wandler entladen)')
    for tmb in (25.0, 90.0):
        for nm, kw in (('55 uA, typ', {}), ('75 uA, Crss x0,3, Ciss min, SCP max', dict(ih=75e-6, fcrss=0.3, cgs=14.2e-9, vscp=65.8e-3)),
                       ('39 uA, Ciss max, SCP max', dict(ih=39e-6, cgs=33.3e-9, vscp=65.8e-3)), ('55 uA, typ, SCP min', dict(vscp=52.08e-3))):
            for dn, dv in (('3 FETs gleich', (0, 0, 0)), ('dVth 0,2 V', (0, 0.2, 0.2)), ('ein FET trägt alles', (0, 1.5, 1.5))):
                print('  ', zeile('Tmb %3.0f °C, %s, %s' % (tmb, nm, dn), lauf(4337e-6, dvth=dv, tmb=tmb, vd=1.4, **kw)))
    print('\n5) Abhilfen im Vergleich (Start in Kurzschluss und auf 4337 uF, 55 uA, typische Werte, ein FET trägt alles)')
    var = (('heute: 3 x PSMN1R0-100ASF', dict()), ('3 x PSMN1R0-100ASE', dict(soatab=F.SOA_ASE)), ('3 x PSMN1R4-100ASE (wie Q7-Q10)', dict(soatab=F.SOA_1R4, cgs=18.5e-9, fcrss=0.53)),
           ('2 x PSMN1R0-100ASE', dict(soatab=F.SOA_ASE, dvth=(0, 1.5))))
    for tmb in (25.0, 90.0):
        for nm, kw in var:
            k = dict(dvth=(0, 1.5, 1.5)); k.update(kw)
            print('  ', zeile('Tmb %3.0f °C, Kurzschluss, %s' % (tmb, nm), lauf(1, rkurz=5e-3, tmb=tmb, **k)))
            print('  ', zeile('Tmb %3.0f °C, 4337 uF, %s' % (tmb, nm), lauf(4337e-6, tmb=tmb, vd=1.4, **k)))
