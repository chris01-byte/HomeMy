#!/usr/bin/python3.12
"""LA2: äußere Schottkydiode vor den Wandlern (S06-01): Nebenwirkung auf IN von U3/U4 beim Kurzschluss am Systembus und passende Dämpfung an C21/C26. Aufruf: LA2_dj9.py Teil/Teile"""
from LA2_voll import *; from LA2_saetze import *
EVP = ['Stopp 45 A', 'Kurzschluss J3 aus 45 A', 'Kurzschluss J9', 'Kurzschluss J10', 'Kurzschluss Systembus, Motion ein', 'Kurzschluss Systembus, Motion aus', 'Wackelkontakt, Bus 8 V tiefer']
D9 = dict(DJ9=(.42, .02)); D3 = dict(DJ9=(.42, .02))
V = {'K': (K, PK), 'K+D, 0,15 Ohm': (dict(K, **D9), PK), 'K+D, 0,2 Ohm': (dict(K, RCin3=.2, **D9), PK), 'K+D, 0,3 Ohm': (dict(K, RCin3=.3, **D9), PK), 'K+D, 0,47 Ohm': (dict(K, RCin3=.47, **D9), PK), 'K, 0,3 Ohm': (dict(K, RCin3=.3), PK), 'K+D, 0,3 Ohm, C408 0,3 Ohm': (dict(K, RCin3=.3, dRC408=.3, **D9), PK), 'K+D, 0,2 Ohm, C408 0,3 Ohm': (dict(K, RCin3=.2, dRC408=.3, **D9), PK)}
if __name__ == '__main__':
    a, b = map(int, sys.argv[1].split('/')); R_ = {}
    for k in list(V)[a::b]: R_[k] = {ev: reihe2(ev, V[k], 30, seed=41) for ev in EVP}
    json.dump(R_, open(WK + 'dj9_%d.json' % a, 'w'))
