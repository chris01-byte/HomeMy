#!/usr/bin/python3.12
"""LA2: Empfindlichkeit des Satzes K gegen Bauform und Werte (Zuleitungsinduktivität der Reihenwiderstände, ein einheitlicher Wert 0,2 Ohm, R400). Aufruf: LA2_empf.py Teil/Teile"""
from LA2_voll import *; from LA2_saetze import *
EVP = ['Stopp 45 A', 'Stopp 110 A', 'Kurzschluss J3 aus 45 A', 'Kurzschluss J9', 'Kurzschluss J10', 'Kurzschluss Systembus, Motion ein', 'Kurzschluss Systembus, Motion aus', 'Kurzschluss Akkuzuleitung', 'Wackelkontakt, Bus 8 V tiefer']
V = {'K': (K, PK), 'K +L (2512)': (dict(K, dLC408=5e-9, Lc21=10e-9, RCin=(1., 'X7S475', .33, 9e-9)), PK), 'alle 0,2 Ohm +4 nH': (dict(K, dRC408=.2, dLC408=4e-9, RCin3=.2, Lc21=9e-9, RCin=(1., 'X7S475', .33, 8e-9)), PK), 'alle 0,2 Ohm, Eingang 0,2': (dict(K, dRC408=.2, dLC408=4e-9, RCin3=.2, Lc21=9e-9, RCin=(1., 'X7S475', .2, 8e-9)), PK),
     'alle 0,2 Ohm, Eingang 2x0,2': (dict(K, dRC408=.2, dLC408=4e-9, RCin3=.2, Lc21=9e-9, RCin=(1., 'X7S475', .4, 10e-9)), PK), 'R400 10k': (dict(K, Rc400=1e4), PK), 'R400 2,2k': (dict(K, Rc400=2200.), PK)}
if __name__ == '__main__':
    a, b = map(int, sys.argv[1].split('/')); R_ = {k: {} for k in V}
    for k in list(V)[a::b]:
        for ev in EVP: T, W = reihe2(ev, V[k], 24, seed=17); R_[k][ev] = (T, W)
    json.dump({k: {e: dict(T=T, W=W) for e, (T, W) in d.items()} for k, d in R_.items() if d}, open(WK + 'empf_%d.json' % a, 'w'))
