#!/usr/bin/python3.12
"""LA2: Kapazität und Reihenwiderstand des gedämpften Buskondensators: Kennfeld über Stopps, Wackelkontakt und Kurzschlüsse. Aufruf: LA2_karte.py Teil/Teile"""
from LA2_ereignisse import *
BAS = dict(R710=100., Rc400=4700., Cin3='X7S475', D2breit=1)
EV = ['Stopp 45 A', 'Stopp 80 A', 'Stopp 110 A', 'Stopp 45 A ohne Wandler', 'Stopp 80 A ohne Wandler', 'Wackelkontakt, Bus 8 V tiefer', 'Kurzschluss J3 aus 45 A']
if __name__ == '__main__':
    a, b = map(int, sys.argv[1].split('/')); D = {}; K = [(c, r) for c in (68, 100, 150, 220, 330) for r in (.05, .1, .2, .35, .5)][a::b]
    for c, r in K:
        var = dict(BAS, EK=(c * 1e-6, r, 8e-9, 'EKA'))
        for e in EV:
            T, W = reihe(e, var, 24); W = [w for w in W if not w['fehler']]; D['%g|%g|%s' % (c, r, e)] = dict(VS=[w['U1.VS|min'] for w in W], SYS=[w['SYS|max'] for w in W], IN=[max(w['U3.IN|max'], w['U4.IN|max']) for w in W], rev=[w['U1 trev'] > 0 for w in W], ovp=[w['OVP3'] >= 0 or w['OVP4'] >= 0 for w in W], aus3=[w['taus3'] >= 0 for w in W], Iek=[w['Iek'] for w in W], Imin=[w['U1 Imin'] for w in W], u1=[w['U1 toff'] > 0 for w in W], VSmax=[w['U1.VS|max'] for w in W])
        json.dump({k: {q: [float(x) for x in v] for q, v in d.items()} for k, d in D.items()}, open(WK + 'karte_%d.json' % a, 'w'))
