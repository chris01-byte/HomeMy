#!/usr/bin/python3.12
"""LA2: Netz an CS+/CS-/ISCP von U2 und an CS- von U1: Einfluss der 0,2 mm breiten, 122 bis 124 mm langen Messleitungen (0,3 bis 0,5 Ohm), der Kondensatortoleranz und kleinerer Vorwiderstände. Aufruf: LA2_pinvar2.py Teil/Teile"""
from LA2_voll import *; from LA2_saetze import *
EVP = ['Stopp 45 A', 'Stopp 110 A', 'Kurzschluss J3 aus 45 A', 'Kurzschluss Armkabel 1 m', 'Kurzschluss J9', 'Kurzschluss Systembus, Motion ein', 'Kurzschluss Systembus, Motion aus', 'Kurzschluss Akkuzuleitung', 'Wackelkontakt, Bus 8 V tiefer', 'Freigabe auf Kurzschluss, Trennen durch U2']
g = dict(Rt2=.4); C0 = 100e-9; N1 = dict(Rn2=10., Cn2=C0, Rk2=10., Ck2=C0, Rs2=10., Cs2=C0); N2 = dict(Rn2=4.99, Cn2=2 * C0, Rk2=10., Ck2=C0, Rs2=10., Cs2=C0)
VP = {'K ohne Leitung': PK, 'K mit 0,4 Ohm': dict(PK, **g), '100 nF C0G': dict(PK, **N1, **g), '100 nF, CS- 5 Ohm+200 nF': dict(PK, **N2, **g), '... CS- +5 %': dict(PK, **dict(N2, Cn2=2.1 * C0), **g), '... CS- -5 %': dict(PK, **dict(N2, Cn2=1.9 * C0), **g), '... ISCP +5 %, CS- -5 %': dict(PK, **dict(N2, Cn2=1.9 * C0, Ck2=1.05 * C0), **g), '... ISCP -5 %, CS- +5 %': dict(PK, **dict(N2, Cn2=2.1 * C0, Ck2=.95 * C0), **g), 'C12 2,2 nF': dict(PK, **N2, C12=2.2e-9, **g), 'U1 CS- 2,2 Ohm': dict(PK, Rn=2.2), 'U1 CS- 4,7 Ohm': dict(PK, Rn=4.7)}
if __name__ == '__main__':
    a, b = map(int, sys.argv[1].split('/')); R = {k: {} for k in VP}
    for ev in EVP[a::b]:
        fix, dauer, zus = ER[ev]; rng = np.random.default_rng(29); F = [('typ', {})] + list(ECKEN.items())
        for i in range(24):
            p = ziehung(rng)
            for k, f in zus.items(): u = rng.random(); p.update(f[0](math.exp(dreieck(u, math.log(f[1]), math.log(f[2]), math.log(f[3]))) if f[4] else dreieck(u, f[1], f[2], f[3])))
            F.append(('z%d' % i, p))
        for k in VP: R[k][ev] = ([], [])
        for t, p in F:
            q = dict(fix); q.update(p); e = rechne(q, K, dauer, ndump=9000)
            if e['fehler']: continue
            for k, pk in VP.items():
                x = pins(e['spur'], **pk); w = {y: x[y] for y in x if y in GRENZ}; w.update({'U1.CSD|max': x['U1.CSD|abs'], 'U1.ISCPD|max': x['U1.ISCPD|abs'], 'U2.I CS+|max': x['U2.I CS+'], 'U2.CS-|s33|max': max(x['U2.CSN|s33'], x['U2.CSP|s33'], x['U2.ISCP|s33']), 'fehler': 0, 'fehl': x['U2.Fehlansprechen'], 'csd2': x['U2.CSD|abs']}); R[k][ev][0].append(t); R[k][ev][1].append(w)
    json.dump(R, open(WK + 'pinvar2_%d.json' % a, 'w'))
