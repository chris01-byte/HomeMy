#!/usr/bin/python3.12
"""LA2: Auswertung der Endstudie: je Variante die Kennwerte, die gegenüber der Bezugsreihe (K bzw. O) schlechter werden und dabei 90 % des Grenzwerts überschreiten, sowie Funktionsgrößen"""
from LA2_voll import *; import glob
D = {}
for f in sorted(glob.glob(WK + 'end_*.json')): D.update(json.load(open(f)))
def fk(d, e, g): W = [w for t, w in zip(*d[e]) if not w['fehler'] and t[0] == 'z']; return 100 * np.mean([g(w) for w in W])
def aus(nm, ref):
    d, r = D[nm], D[ref]; Z = []
    for k in GRENZ:
        b, c = stat(d, k), stat(r, k); lo = k.endswith('|min'); g = GRENZ[k]; neu = []
        for q in ('typ', 'zieh', 'eck'):
            m = mark(k, b[q][0]); schl = (c[q][0] - b[q][0] if lo else b[q][0] - c[q][0]) > .03 * abs(g)
            if (m != 'ok' and schl) or nm == ref and m != 'ok': neu.append('%s %.2f%s %s (%s)' % (q, b[q][0], '' if nm == ref else ' statt %.2f' % c[q][0], m, kn(b[q][1])[:16]))
        if neu: Z.append('   %-15s Grenze %6.1f: %s' % (k, g, ' | '.join(neu)))
    return Z
ov = lambda w: w['OVP3'] >= 0 or w['OVP4'] >= 0
for nm in D:
    ref = 'O' if nm.startswith('O') else 'K'; print('--', nm); [print(z) for z in aus(nm, ref)]; d = D[nm]
    print('   Funktion: OVP-Trennung Stopp 45/110/J3-45 %.0f/%.0f/%.0f %%; U3 trennt Stopp 25/45 %.0f/%.0f %%; U1 löst bei J3/J3-45/Wackel mit aus %.0f/%.0f/%.0f %%; EN<0,41 bei J3 %.0f %%; VS<2,45 SYS aus %.0f %%, Akku %.0f %%; Ioff U2 J3-45 typ %.0f max %.0f A; Rückstrom U3 J3-45 typ %.0f, SYS aus max %.0f A; D1 max %.0f A' % (*[fk(d, e, ov) for e in ('Stopp 45 A', 'Stopp 110 A', 'Kurzschluss J3 aus 45 A')], *[fk(d, 'Stopp %d A' % i, lambda w: w['taus3'] >= 0) for i in (25, 45)], *[fk(d, e, lambda w: w['U1 toff'] > 0) for e in ('Kurzschluss J3/J4 Klemme', 'Kurzschluss J3 aus 45 A', 'Wackelkontakt, Bus 8 V tiefer')], fk(d, 'Kurzschluss J3/J4 Klemme', lambda w: w['U1.EN|min'] < .41), fk(d, 'Kurzschluss Systembus, Motion aus', lambda w: w['tpor'] > 0), fk(d, 'Kurzschluss Akkuzuleitung', lambda w: w['tpor'] > 0), d['Kurzschluss J3 aus 45 A'][1][0]['U2 Ioff'], max(w['U2 Ioff'] for w in d['Kurzschluss J3 aus 45 A'][1]), d['Kurzschluss J3 aus 45 A'][1][0]['I(U3) rück'], max(w['I(U3) rück'] for w in d['Kurzschluss Systembus, Motion aus'][1]), max(w['I D1'] for e in d for w in d[e][1])))
