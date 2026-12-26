#!/usr/bin/python3.12
"""LA2: Reihenrechnung je Variante über alle Ereignisse; Ergebnis je Fall in LA2_work/erg_<Name>.json. Aufruf: LA2_lauf.py Name "dict(...)" N Teil/Teile [Ereignis ...]"""
from LA2_ereignisse import *
if __name__ == '__main__':
    name, var, N, teil = sys.argv[1], eval(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; a, b = map(int, teil.split('/')); nm = (sys.argv[5:] or list(ER))[a::b]; D = {}; t0 = time.time()
    for n_ in nm:
        T, W = reihe(n_, var, N); D[n_] = dict(T=T, W=[{k: float('%.5g' % v) for k, v in w.items()} for w in W]); json.dump(dict(var=str(var), N=N, erg=D), open(WK + 'erg_%s_%d.json' % (name, a), 'w'))
    print(name, teil, '%.0f s' % (time.time() - t0), 'Fehler', sum(w['fehler'] > 0 for d in D.values() for w in d['W']))
