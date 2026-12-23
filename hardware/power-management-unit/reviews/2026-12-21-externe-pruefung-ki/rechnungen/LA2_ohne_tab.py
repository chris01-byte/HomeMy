#!/usr/bin/python3.12
"""LA2: Auswertung der Reihe LA2_ohne.py: je Variante die Kennwerte, die über 90 % des Grenzwerts liegen; dazu Funktionsgrößen"""
from LA2_voll import *
D = {}
for f in ('0', '1', '2', 'a', 'b', 'pin'):
    try: D.update(json.load(open(WK + 'ohne_%s.json' % f)))
    except FileNotFoundError: pass
ref = D['K vollständig']; basis = {k: stat(ref, k) for k in GRENZ}
print('Satz K: Kennwerte mit Ausnutzung über 90 % (Ziehung oder Eckfall)')
for k in GRENZ:
    b = basis[k]; m = {q: mark(k, b[q][0]) for q in b}
    if any(m[q] != 'ok' for q in ('typ', 'zieh', 'eck') if q in m): print('   %-16s Grenze %6.1f: %s' % (k, GRENZ[k], ' | '.join('%s %.2f %s (%s)' % (q, b[q][0], m[q], kn(b[q][1])[:18]) for q in ('typ', 'p95', 'zieh', 'eck') if q in b)))
for nm, d in D.items():
    if nm == 'K vollständig': continue
    print('--', nm)
    for k in GRENZ:
        if not any(k in w for T, W in d.values() for w in W): continue
        b = stat(d, k); r = basis[k]; neu = [q for q in ('typ', 'zieh', 'eck') if q in b and mark(k, b[q][0]) != 'ok' and (mark(k, b[q][0]) != mark(k, r[q][0]) or abs(b[q][0] - r[q][0]) > .15 * abs(GRENZ[k]))]
        if neu: print('   %-16s Grenze %6.1f: %s' % (k, GRENZ[k], ' | '.join('%s %.2f statt %.2f %s (%s)' % (q, b[q][0], r[q][0], mark(k, b[q][0]), kn(b[q][1])[:18]) for q in neu)))
def fk(d, e, g): W = [w for w in d[e][1] if not w['fehler']]; return 100 * np.mean([g(w) for w in W]) if W else float('nan')
print('Funktion (Anteil aller Fälle in %): OVP-Trennung Stopp 45/110, J3-45; U3 trennt bei Stopp 25/45/110; U1-SCP bei J3-45/J3; EN<0,41 bei J3; VS unter Rücksetzschwelle bei SYS aus')
for nm, d in D.items():
    if 'taus3' not in d['Stopp 45 A'][1][0]: continue
    ov = lambda w: w['OVP3'] >= 0 or w['OVP4'] >= 0; print('   %-26s OVP %3.0f/%3.0f/%3.0f | U3 %3.0f/%3.0f/%3.0f | U1 %3.0f/%3.0f | EN %3.0f | POR %3.0f | Ioff U2 max %.0f typ %.0f A' % (nm, fk(d, 'Stopp 45 A', ov), fk(d, 'Stopp 110 A', ov), fk(d, 'Kurzschluss J3 aus 45 A', ov), *[fk(d, 'Stopp %d A' % i, lambda w: w['taus3'] >= 0) for i in (25, 45, 110)], fk(d, 'Kurzschluss J3 aus 45 A', lambda w: w['U1 toff'] > 0), fk(d, 'Kurzschluss J3/J4 Klemme', lambda w: w['U1 toff'] > 0), fk(d, 'Kurzschluss J3/J4 Klemme', lambda w: w['U1.EN|min'] < .41), fk(d, 'Kurzschluss Systembus, Motion aus', lambda w: w['tpor'] > 0), max(w['U2 Ioff'] for w in d['Kurzschluss J3 aus 45 A'][1]), d['Kurzschluss J3 aus 45 A'][1][0]['U2 Ioff']))
