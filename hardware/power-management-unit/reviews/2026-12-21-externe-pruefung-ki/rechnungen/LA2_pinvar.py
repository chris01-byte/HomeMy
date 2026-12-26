#!/usr/bin/python3.12
"""LA2: Varianten der Anschlussnetze bei gleichem Leistungskreis (Satz K): welche Teile an U1, U2, U11, U30 nötig sind. Aufruf: LA2_pinvar.py Teil/Teile"""
from LA2_voll import *; from LA2_saetze import *
EVP = ['Stopp 45 A', 'Stopp 110 A', 'Überstrom U1 90 A', 'Kurzschluss J3 aus 45 A', 'Kurzschluss J3/J4 Klemme', 'Kurzschluss Systembus, Motion ein', 'Kurzschluss Systembus, Motion aus', 'Kurzschluss Akkuzuleitung', 'Freigabe auf Kurzschluss, Trennen durch U2', 'Freigabe auf Kurzschluss, Abbruch durch Firmware', 'Wackelkontakt, Bus 8 V tiefer', 'Rückspeisung 15 A', 'Kurzschluss J9', 'Kurzschluss J8']
KS = dict(K, dRC408=.2, dLC408=4e-9, RCin3=.15, Lc21=8e-9, RCin=(1., 'X7S475', .33, 8e-9), Rc400=1e4)
def oh(*k): return {a: b for a, b in PK.items() if a not in k}
VP = {'K': PK, 'VS ohne Diode': dict(PK, Dvs=None), 'VS ohne RC (0 Ohm, C2)': oh('Rvs', 'Cvs', 'Dvs'), 'VS 10 Ohm + 1 µF + Diode': dict(PK, Rvs=10.), 'VS 47 Ohm + 1 µF + Diode': dict(PK, Rvs=47.), 'VS 100 Ohm + 100 nF + Diode': dict(PK, Cvs=67e-9), 'CS- ohne Klemme': dict(PK, Dn=None), 'CS+/ISCP ohne Klemme': dict(PK, Dp=None, Di1=None), 'C ohne Klemme': dict(PK, Dc=None), 'C4 1 nF': dict(PK, C4=1e-9), 'C4 10 nF': dict(PK, C4=1e-8), 'C5 1 nF': dict(PK, C5=1e-9), 'U2 ohne RC': oh('Rn2', 'Cn2', 'Rk2', 'Ck2', 'Rs2', 'Cs2', 'C11', 'R30', 'R32'), 'U11 wie heute': oh('Ri', 'Cic', 'Civ'), 'U11 nur 100 Ohm': oh('Cic', 'Civ'), 'U30 ohne 100 Ohm': dict(PK, R30U=0.)}
if __name__ == '__main__':
    a, b = map(int, sys.argv[1].split('/')); R = {k: {} for k in VP}
    for ev in EVP[a::b]:
        fix, dauer, zus = ER[ev]; rng = np.random.default_rng(23); F = [('typ', {})] + list(ECKEN.items())
        for i in range(24):
            p = ziehung(rng)
            for k, f in zus.items(): u = rng.random(); p.update(f[0](math.exp(dreieck(u, math.log(f[1]), math.log(f[2]), math.log(f[3]))) if f[4] else dreieck(u, f[1], f[2], f[3])))
            F.append(('z%d' % i, p))
        for k in VP: R[k][ev] = ([], [])
        for t, p in F:
            q = dict(fix); q.update(p); e = rechne(q, KS, dauer, ndump=9000)
            if e['fehler']: continue
            b0 = werte(e)
            for k, pk in VP.items():
                x = pins(e['spur'], **pk); w = {y: x[y] for y in x if y in GRENZ}; w.update({'U1.CSD|max': x['U1.CSD|abs'], 'U1.ISCPD|max': x['U1.ISCPD|abs'], 'U2.I CS+|max': x['U2.I CS+'], 'U2.CS-|s33|max': max(x['U2.CSN|s33'], x['U2.CSP|s33'], x['U2.ISCP|s33']), 'fehler': 0, 'tpor': x['tpor']})
                if 'U30.IN|min' not in w: w['U30.IN|min'] = b0['U30.IN|min']
                R[k][ev][0].append(t); R[k][ev][1].append(w)
    json.dump(R, open(WK + 'pinvar_%d.json' % a, 'w'))
