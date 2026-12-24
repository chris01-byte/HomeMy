#!/usr/bin/python3.12
"""LA2: Notwendigkeit der einzelnen Bausteine: Satz K vollständig und je Baustein ohne ihn. Aufruf: LA2_ohne.py Teil/Teile N"""
from LA2_voll import *
from LA2_saetze import *
EV = ['Stopp 25 A', 'Stopp 45 A', 'Stopp 110 A', 'Stopp 45 A ohne Wandler', 'Stopp 80 A ohne Wandler', 'Überstrom U1 90 A', 'Kurzschluss J3/J4 Klemme', 'Kurzschluss J3 aus 45 A', 'Kurzschluss Armkabel 0.3 m', 'Kurzschluss Armkabel 1 m', 'Freigabe auf Kurzschluss, Trennen durch U2', 'Kurzschluss J8', 'Kurzschluss J9', 'Kurzschluss J10', 'Kurzschluss Systembus, Motion ein', 'Kurzschluss Systembus, Motion aus', 'Kurzschluss Akkuzuleitung', 'Anstecken Akku', 'Rückspeisung 15 A', 'Wackelkontakt, Bus 8 V tiefer']
o = lambda *k, **v: {**{a: b for a, b in K.items() if a not in k}, **v}
pk = lambda *k, **v: {**{a: b for a, b in PK.items() if not any(a in q for q in k)}, **v}
VL = {'K vollständig': (K, PK), 'ohne Elko': (o('EK'), PK), 'ohne R an C408-C410': (o('dRC408'), PK), 'C21/C26 100 nF': (o('Cin3', 'RCin3'), PK), 'C21/C26 ohne R': (o('RCin3'), PK), 'R7-R10 10 Ohm': (o('R710'), PK), 'R7-R10 100 Ohm': (o(R710=100.), PK), 'R400 1 k': (o('Rc400'), PK), 'ohne RC am Eingang': (o('RCin'), PK), 'ohne Klemmdiode': (o('DNin'), PK), 'D2 schmal': (o('D2breit'), PK), 'ohne 1 nF an R29': (o('C29'), PK), 'ohne VS-Netz': (o('C1typ', 'C1n', 'C1R'), pk(U1_VS)), 'ohne D1': (o(Vbr1=400.), PK), 'ohne D2': (o(Vbr2=400.), PK)}
PV = {'ohne Klemmen an CS von U1': pk(U1_CS), 'ohne Klemme an C von U1': pk(U1_C), 'C4 1 nF': pk(C4=1e-9) if 0 else {**PK, 'C4': 1e-9}, 'ohne RC an CS von U2': pk(U2_CS), 'U11 wie heute': pk(U11_F), 'VS-Netz ohne Diode': pk(dict(Dvs=0))}
def pinreihe(N):
    """Varianten nur der Anschlussnetze auf denselben Verläufen des vollständigen Satzes"""
    D = {k: {} for k in PV}
    for ev in EV:
        fix, dauer, zus = ER[ev]; rng = np.random.default_rng(11); F = [('typ', {})] + list(ECKEN.items())
        for i in range(N):
            p = ziehung(rng)
            for k, f in zus.items(): u = rng.random(); p.update(f[0](math.exp(dreieck(u, math.log(f[1]), math.log(f[2]), math.log(f[3]))) if f[4] else dreieck(u, f[1], f[2], f[3])))
            F.append(('z%d' % i, p))
        for k in PV: D[k][ev] = ([], [])
        for t, p in F:
            q = dict(fix); q.update(p)
            try: e = rechne(q, K, dauer, ndump=9000)
            except Exception as x: continue
            if e['fehler']: continue
            for k in PV:
                a = pins(e['spur'], **PV[k]); w = {x: a[x] for x in a if x in GRENZ}; w.update({'U1.CSD|max': a['U1.CSD|abs'], 'U1.ISCPD|max': a['U1.ISCPD|abs'], 'U2.I CS+|max': a['U2.I CS+'], 'U2.CS-|s33|max': max(a['U2.CSN|s33'], a['U2.CSP|s33'], a['U2.ISCP|s33']), 'U2.CS-|s100|max': max(a['U2.CSN|s100'], a['U2.CSP|s100'], a['U2.ISCP|s100']), 'fehler': 0, 'tpor': a['tpor']}); D[k][ev][0].append(t); D[k][ev][1].append(w)
    return D
if __name__ == '__main__':
    N = int(sys.argv[2]); t0 = time.time(); ziel = sys.argv[1]; D = {}
    if sys.argv[3] == 'PIN': D = pinreihe(N); json.dump(D, open(WK + 'ohne_%s.json' % ziel, 'w')); print('Anschlussnetze %.0f s' % (time.time() - t0))
    else:
        for nm in sys.argv[3:]: D[nm] = {e: reihe2(e, VL[nm], N) for e in EV}; json.dump(D, open(WK + 'ohne_%s.json' % ziel, 'w')); print(nm, '%.0f s' % (time.time() - t0), flush=True)
