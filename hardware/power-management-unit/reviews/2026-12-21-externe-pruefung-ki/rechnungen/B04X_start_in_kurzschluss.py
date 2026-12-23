#!/usr/bin/env python3
"""B04X: eigene Nachrechnung zu B04-01 (Einschalten von Q1-Q3 in einen Kurzschluss bzw. auf den entladenen Motion-Bus).

Eigenes Modell, unabhängig vom Skript des ersten Prüfers:
 - Transferkennlinien 25/175 °C, Ciss/Crss über VDS, Zth und SOA aus den Vektordaten des Datenblatts
   (PSMN1R0-100ASF, 20.10.2025, S. 4 Fig. 3, S. 5 Fig. 5, S. 7 Fig. 10, S. 8 Fig. 15; B04X_soa_daten.py)
 - U1: I(HGATE) 39/55/75 uA (SNOSDF6 S. 8), HV_SCP 17,4/20/22 mV, ISCP 9,5/11/12 uA (S. 7), R23 3,65 kOhm, RSH1 0,5 mOhm
 - drei FETs mit wählbarem Unterschied der Schwellenspannung, je eigener Sperrschichttemperatur (Zth-Faltung über Foster-Netz)
 - Bewertung: Rechteckpuls gleicher Energie (E/Pmax) gegen die SOA bei VDS im Leistungsmaximum, logarithmisch interpoliert,
   Abwertung (175 °C - Tmb)/150 K (Vorgehen TI SLVA673A, S. 8-10)
"""
import json, math, sys
import numpy as np
from pathlib import Path
A = Path(__file__).resolve().parent.parent
K = json.loads((A / 'notizen/B04X_kurven.json').read_text())

# --- Transferkurven: ID -> VGS bei 25 und 175 °C
def reinige(l):
    l = [(v, i) for v, i in l if i > 1.5 and v > 2]
    v = np.array([a for a, _ in l]); i = np.array([b for _, b in l])
    i0 = np.maximum.accumulate(i)
    ix = np.unique(np.round(i0, 3), return_index=True)[1]
    return i0[ix], v[ix]
tr = sorted(K['transfer'], key=lambda l: np.interp(100, reinige(l)[0], reinige(l)[1]))
I175, V175 = reinige(tr[0]); I25, V25 = reinige(tr[1])
IG = np.concatenate([np.geomspace(1e-3, 2, 40)[:-1], np.linspace(2, 400, 400)])
def erweitert(I, V):
    # unterhalb 2 A: exponentieller Verlauf durch Vth(1 mA) laut Tabelle (3 V bei 25 °C, 1,46 V bei 175 °C)
    vth = 3.0 if I is I25 else 1.46
    v2 = np.interp(2, I, V)
    return np.where(IG < 2, vth + (v2 - vth) * np.log(IG / 1e-3) / math.log(2 / 1e-3), np.interp(IG, I, V))
VG25, VG175 = erweitert(I25, V25), erweitert(I175, V175)
def strom(vgs, T, vds, dv=0.0, lam=0.0):
    k = (T - 25) / 150
    v = VG25 + k * (VG175 - VG25) + dv
    if vgs <= v[0]:
        return 0.0
    i = float(np.interp(vgs, v, IG)) if vgs < v[-1] else IG[-1] + (vgs - v[-1]) * 420
    i *= 1 + lam * max(0.0, vds - 8)
    r = 0.99e-3 * (1 + 0.0087 * (T - 25)) * 1.0
    # linearer Bereich: höchstens VDS/RDSon
    return min(i, vds / r)

def tab(l):
    x = np.log([a for a, _ in l]); y = np.log([b for _, b in l])
    return lambda v: float(np.exp(np.interp(math.log(max(v, 0.1)), x, y))) * 1e-12
ciss, coss, crss = [tab(l) for l in K['kapazitaet']]

# --- Zth: Foster-Netz an die Einzelpulskurve
tz = np.array([1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.0]); zz = np.array([1.606, 5.028, 14.21, 35.47, 83.12, 96.13, 96.99]) * 1e-3
from scipy.optimize import nnls
tau = np.array([3e-7, 3e-6, 2.5e-5, 2e-4, 1.5e-3, 5e-3, 3e-2])
tt = np.geomspace(1e-6, 1, 60); zzt = np.exp(np.interp(np.log(tt), np.log(tz), np.log(zz)))
M = 1 - np.exp(-tt[:, None] / tau[None, :])
Rf, res = nnls(M / zzt[:, None], np.ones(len(tt)))

# --- SOA
def soa_kurve(satz, idx):
    return K[satz][idx]
ASF = {0.1: K['asf_soa'][1], 1e-2: K['asf_soa'][2], 1e-3: K['asf_soa'][3], 1e-4: K['asf_soa'][4], 1e-5: K['asf_soa'][5]}
ASE = {0.1: K['ase_soa'][1], 1e-2: K['ase_soa'][2], 1e-3: K['ase_soa'][3], 1e-4: K['ase_soa'][4], 1e-5: K['ase_soa'][5]}
def soa(vds, t, S=ASF):
    ts = sorted(S)
    lg = [math.log(np.exp(np.interp(math.log(vds), np.log([a for a, _ in S[x]]), np.log([b for _, b in S[x]])))) for x in ts]
    return math.exp(np.interp(math.log(t), np.log(ts), lg))

RS = 0.5e-3; R23 = 3650.0
def scp(ecke):
    v = {'min': (17.4e-3, 9.5e-6, 1.0185), 'typ': (20e-3, 11e-6, 1.0), 'max': (22e-3, 12e-6, 0.9815)}[ecke]
    return (v[0] + R23 * v[1]) / (RS * v[2])

def lauf(V0=42.0, Rq=0.06, Rk=5e-3, CL=0.0, Tmb=25.0, Ihg=55e-6, cf=1.0, crf=1.0, dv=(0, 0, 0), ecke='typ', nfet=3, lam=0.0, tmax=0.04, S=ASF, dt=2e-6, ESR=0.01):
    Itrip = scp(ecke)
    n = nfet
    vg, vout = 0.0, 0.0
    T = [Tmb] * n; st = np.zeros((n, len(tau)))
    E = [0.0] * n; Pm = [(0, 0, 0)] * n; Tm = [Tmb] * n
    t = 0.0; tr_t = None; Imax = 0
    dec = np.exp(-dt / tau)
    vds = V0
    while t < tmax:
        # Strom iterativ (Quellwiderstand)
        def ges(vd):
            return [strom(vg, T[k], vd, dv[k], lam) for k in range(n)]
        lo, hi = 0.0, V0 - vout
        for _ in range(26):
            mid = 0.5 * (lo + hi)
            i = sum(ges(mid))
            rest = V0 - vout - i * (Rq + RS + Rk + (ESR if CL else 0))
            if rest > mid:
                lo = mid
            else:
                hi = mid
        vds_n = 0.5 * (lo + hi)
        ii = ges(vds_n); I = sum(ii); Imax = max(Imax, I)
        dvds = (vds_n - vds) / dt; vds = vds_n
        cg = sum(ciss(max(vds, 0.1)) * cf for _ in range(n)); cgd = sum(crss(max(vds, 0.1)) * crf for _ in range(n))
        ig = Ihg - n * vg / 10e6
        vg = min(vg + dt * max(0.0, ig + cgd * dvds) / cg, 11.1)
        if CL:
            vout += I * dt / CL
        for k in range(n):
            p = ii[k] * vds
            st[k] = st[k] * dec + p * Rf * (1 - dec)
            T[k] = Tmb + st[k].sum(); Tm[k] = max(Tm[k], T[k])
            E[k] += p * dt
            if p > Pm[k][0]:
                Pm[k] = (p, vds, ii[k])
        t += dt
        if I >= Itrip and tr_t is None:
            tr_t = t
            break
        if CL and vds < 0.3:
            break
    k = int(np.argmax(E))
    P, Vp, Ip = Pm[k]
    teq = E[k] / P
    # Abschaltanteil: rund 12 us mit vollem Strom (Filter, 3,5-5,5 us Verzögerung, Gate-Entladung)
    s = soa(Vp, teq, S) * (175 - Tmb) / 150
    return dict(I=Imax, Itrip=Itrip, t=tr_t, E=E[k], Eg=sum(E), P=P, V=Vp, Ik=Ip, teq=teq, soa=s, ausn=Ip / s, Tj=Tm[k], vout=vout)

def zeile(name, r):
    print('  %-66s Isumme %5.1f A | FET %5.1f A bei %4.1f V | E %.3f J | t_eq %5.0f us | SOA %6.1f A | Ausnutzung %.2f | Tj %3.0f °C | %s' % (
        name, r['I'], r['Ik'], r['V'], r['E'], r['teq'] * 1e6, r['soa'], r['ausn'], r['Tj'], 'Auslösung %.2f ms' % (r['t'] * 1e3) if r['t'] else 'keine Auslösung, Bus %.1f V' % r['vout']))

if __name__ == '__main__':
    print('Foster-Netz', ['%.2f mK/W' % (x * 1e3) for x in Rf], 'Restfehler %.3f' % res)
    print('Transfer 25 °C: 20 A %.2f V, 120 A %.2f V; 175 °C: 20 A %.2f V, 120 A %.2f V' % (np.interp(20, IG, VG25), np.interp(120, IG, VG25), np.interp(20, IG, VG175), np.interp(120, IG, VG175)))
    print('SOA PSMN1R0-100ASF bei 42 V: 100 us %.0f A, 1 ms %.1f A, 10 ms %.1f A; ASE: %.0f / %.1f / %.1f A' % (soa(42, 1e-4), soa(42, 1e-3), soa(42, 1e-2), soa(42, 1e-4, ASE), soa(42, 1e-3, ASE), soa(42, 1e-2, ASE)))
    print('SCP-Schwelle min/typ/max: %.1f / %.1f / %.1f A' % tuple(scp(e) for e in ('min', 'typ', 'max')))
    viel = (0, 5, 5)
    for Tmb in (25, 60, 90):
        print('\nStart in Kurzschluss 5 mOhm, Tmb %d °C' % Tmb)
        for nm, dv in (('drei gleiche FETs', (0, 0, 0)), ('Vth-Unterschied 0,1 V', (0, .1, .1)), ('0,2 V', (0, .2, .2)), ('0,3 V', (0, .3, .3)), ('0,5 V', (0, .5, .5)), ('ein FET trägt alles', viel)):
            zeile('typ (55 uA, Ciss typ, 120 A, 60 mOhm), ' + nm, lauf(Tmb=Tmb, dv=dv))
        for nm, dv in (('0,2 V', (0, .2, .2)), ('ein FET trägt alles', viel)):
            zeile('langsam (39 uA, Ciss max, SCP max, 20 mOhm), ' + nm, lauf(Tmb=Tmb, dv=dv, Ihg=39e-6, cf=1.4, ecke='max', Rq=0.02))
            zeile('schnell (75 uA, Ciss min, SCP min, 100 mOhm), ' + nm, lauf(Tmb=Tmb, dv=dv, Ihg=75e-6, cf=0.6, ecke='min', Rq=0.10))
    for Tmb in (25, 60, 90):
        print('\nStart auf 4337 uF (Q7/Q8 durchlegiert), Tmb %d °C' % Tmb)
        for nm, dv in (('drei gleiche FETs', (0, 0, 0)), ('0,2 V', (0, .2, .2)), ('ein FET trägt alles', viel)):
            zeile('typ, ' + nm, lauf(Tmb=Tmb, dv=dv, CL=4337e-6, Rk=2e-3))
            zeile('langsam, ' + nm, lauf(Tmb=Tmb, dv=dv, Ihg=39e-6, cf=1.4, ecke='max', Rq=0.02, CL=4337e-6, Rk=2e-3))
    print('\nGegenprobe PSMN1R0-100ASE (nur SOA getauscht), typ, Kurzschluss')
    for Tmb in (25, 90):
        zeile('Tmb %d, ein FET trägt alles' % Tmb, lauf(Tmb=Tmb, dv=viel, S=ASE))
