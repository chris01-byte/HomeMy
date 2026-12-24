#!/usr/bin/python3.12
"""LA2: Tabellen aus voll_<Satz>_*.json. Aufruf: LA2_volltab.py Satz [Satz ...]"""
from LA2_voll import *
import glob
def lade(n):
    D = {}
    for f in sorted(glob.glob(WK + 'voll_%s_[0-9]*.json' % n)): D.update(json.load(open(f))['erg'])
    return {k: (D[k]['T'], D[k]['W']) for k in ER if k in D}
if __name__ == '__main__':
    R_ = {n: lade(n) for n in sys.argv[1:]}
    for k in GRENZ:
        print('%-16s Grenze %6.1f' % (k, GRENZ[k]))
        for n, D in R_.items():
            b = stat(D, k); lo = k.endswith('|min'); g = GRENZ[k]
            zz = [w[k] for T, W in D.values() for t, w in zip(T, W) if t[0] == 'z' and k in w]; ant = 100 * np.mean([(v < g if lo else v > g) for v in zz])
            print('    %-4s %s  %s  außerhalb %.1f %% aller Ziehungen' % (n, ' | '.join('%s %7.2f (%s)' % (q, b[q][0], kn(b[q][1])[:22]) for q in ('typ', 'p95', 'zieh', 'eck') if q in b), ''.join(mark(k, b[q][0]) for q in ('typ', 'zieh', 'eck') if q in b), ant))
    print('\nFunktion je Ereignis (Anteil der Ziehungen in %)')
    for n, D in R_.items():
        print(n)
        for e, (T, W) in D.items():
            Z = [w for t, w in zip(T, W) if t[0] == 'z' and not w['fehler']]; f = lambda g: 100 * np.mean([g(w) for w in Z]); print('   %-44s U1-SCP %3.0f | U1 Rückstromsperre %3.0f | OVP %3.0f | U3/U4 trennt %3.0f/%3.0f | EN<0,41 %3.0f | VS<2,45 %3.0f | U2 Ioff typ %.0f max %.0f | Rückstrom U3 typ %.0f max %.0f | PC min %.1f | D1 max %.0f A %.0f mJ | D2 max %.0f A | Q7/8 %.0f mJ, Lawine %.0f A | SYS %.1f..%.1f' % (e[:44], f(lambda w: w['U1 toff'] > 0), f(lambda w: w['U1 trev'] > 0), f(lambda w: w['OVP3'] >= 0 or w['OVP4'] >= 0), f(lambda w: w['taus3'] >= 0), f(lambda w: w['taus4'] >= 0), f(lambda w: w['U1.EN|min'] < .41), f(lambda w: w.get('tpor', 0) > 0), W[0]['U2 Ioff'], max(w['U2 Ioff'] for w in W), W[0]['I(U3) rück'], max(w['I(U3) rück'] for w in W), min(w['PCmin'] for w in W), max(w['I D1'] for w in W), 1e3 * max(w['E D1'] for w in W), max(w['I D2'] for w in W), 1e3 * max(w['E Q7/8'] for w in W), max(w['Iav Q7/8'] for w in W), min(w['SYS|min'] for w in W), max(w['SYS|max'] for w in W)))
