#!/usr/bin/python3.12
"""LA2: Ereignistabelle heute (A3), Satz K, Satz O aus voll_*.json: je Ereignis die Kennwerte, die in mindestens einem der Sätze 90 % des Grenzwerts überschreiten"""
from LA2_volltab import *
G2 = {  # Name: (Text, Schlüssel (schlechtester), Grenze, Richtung)
 'VSmin': ('U1.VS gegen Masse, kleinster Wert [V]', ['U1.VS|min'], -1.), 'VSmax': ('U1.VS, größter Wert [V]', ['U1.VS|max'], 70.), 'CSmin': ('U1.CS−/CS+/ISCP, kleinster Wert [V]', ['U1.CS-|min', 'U1.CS+|min', 'U1.ISCP|min'], -1.), 'CSmax': ('U1.CS−/CS+/ISCP, größter Wert [V]', ['U1.CS-|max', 'U1.CS+|max', 'U1.ISCP|max'], 70.),
 'Cmin': ('U1.C, kleinster Wert [V]', ['U1.C|min'], -1.), 'Cmax': ('U1.C, größter Wert [V]', ['U1.C|max'], 70.), 'CSD': ('U1 CS+ gegen CS−, Betrag [V]', ['U1.CSD|max', 'U1.ISCPD|max'], .3), 'OVSmin': ('U1 OUT gegen VS, kleinster Wert [V]', ['U1.OUT-VS|min'], -65.), 'OVSmax': ('U1 OUT gegen VS, größter Wert [V]', ['U1.OUT-VS|max'], 16.5), 'CAPmin': ('U1 CAP gegen OUT, kleinster Wert [V]', ['U1.CAP-OUT|min'], -.3), 'CAPmax': ('U1 CAP gegen OUT, größter Wert [V]', ['U1.CAP-OUT|max'], 85.), 'CA': ('U1 C gegen A, größter Wert [V]', ['U1.C-A|max'], 85.),
 'U11': ('U11 IN+/IN−/VBUS, kleinster Wert [V]', ['U11.IN|min'], -.3), 'U11max': ('U11 IN+/IN−/VBUS, größter Wert [V]', ['U11.IN|max'], 85.), 'SRC': ('U2.SRC gegen Masse, kleinster Wert [V]', ['U2.SRC|min'], -30.), 'U2CS': ('U2.CS−/CS+/ISCP, kleinster Wert [V]', ['U2.CS-|min', 'U2.CS+|min', 'U2.ISCP|min'], -1.), 'CSSRC': ('U2 CS gegen SRC, größter Wert [V]', ['U2.CS-SRC|max'], 100.), 'PD': ('U2 PU/PD gegen SRC, größter Wert [V]', ['U2.PD-SRC|max'], 16.), 'CSD2': ('U2 CS+ gegen CS−, Betrag [V]', ['U2.CSD|max'], .3), 'ICS': ('U2 Strom in CS+ [A]', ['U2.I CS+|max'], .1), 'Flanke': ('U2 Flanke an CS−/CS+/ISCP, 100 ns [V/µs]', ['U2.CS-|s100|max'], 60.),
 'INmin': ('U3/U4.IN, kleinster Wert [V]', ['U3.IN|min', 'U4.IN|min'], -.3), 'INmax': ('U3/U4.IN, größter Wert [V]', ['U3.IN|max', 'U4.IN|max'], 67.), 'OUT': ('U3/U4.OUT, kleinster Wert [V]', ['U3.OUT|min', 'U4.OUT|min'], -.3), 'U30': ('U30.IN, kleinster Wert [V]', ['U30.IN|min'], -.3), 'V13': ('V(DS) Q1–Q3 [V]', ['VDS Q1-3|max'], 100.), 'V46': ('V(DS) Q4–Q6 [V]', ['VDS Q4-6|max'], 100.), 'V710': ('V(DS) Q7–Q10 [V]', ['VDS Q7-10|max'], 100.), 'EKV': ('Spannung am Elko [V]', ['EKV|max'], 100.)}
FUN = {'EN': ('U1.EN unter 0,41 V (Freigabe fällt kurz weg) [% der Ziehungen]', lambda w: w['U1.EN|min'] < .41), 'POR': ('U1.VS unter Rücksetzschwelle 2,45 V [% der Ziehungen]', lambda w: w['tpor'] > 0), 'OVP': ('Überspannungstrennung von U3/U4, Pause Millisekunden [% der Ziehungen]', lambda w: w['OVP3'] >= 0 or w['OVP4'] >= 0), 'TR': ('U3 oder U4 trennt kurz (rund 0,7 ms) [% der Ziehungen]', lambda w: w['taus3'] >= 0 or w['taus4'] >= 0), 'U1SCP': ('U1 schaltet mit aus, obwohl U2 oder U3/U4 zuständig ist [% der Ziehungen]', lambda w: w['U1 toff'] > 0)}
def zeile(D, e, q):
    if q == 'CSD2':
        for w in D[e][1]: w['U2.CSD|max'] = w['U2.CSD']
    T, W = D[e]; txt, ks, g = G2[q]; lo = ks[0].endswith('|min'); f = min if lo else max; w = lambda x: f(x[k] for k in ks); z = [w(x) for t, x in zip(T, W) if t[0] == 'z']; ec = [w(x) for t, x in zip(T, W) if t[0] != 'z' and t != 'typ']; ty = w(W[0]); bad = lambda v: v < g if lo else v > g; nah = lambda v: v < .9 * g if lo else v > .9 * g
    return dict(typ=ty, zieh=f(z), eck=f(ec), anteil=100 * np.mean([bad(v) for v in z]), p=float(np.percentile(z, 5 if lo else 95)), schlecht=bad(ty) or bad(f(z)) or bad(f(ec)), nah=nah(ty) or nah(f(z)) or nah(f(ec)))
if __name__ == '__main__':
    R = {n: lade(n) for n in ('A3', 'K', 'O')}; f = lambda v: ('%.1f' % v if abs(v) < 100 else '%.0f' % v) if abs(v) >= 1 else '%.2f' % v
    for e in R['A3']:
        print('==', e)
        for q in G2:
            Z = {n: zeile(R[n], e, q) for n in R}
            if not any(z['nah'] for z in Z.values()): continue
            print('   %-46s %6g | %s' % (G2[q][0], G2[q][2], ' | '.join('%s %s / %s / %s (%.0f %%)%s' % (n, f(z['typ']), f(z['zieh']), f(z['eck']), z['anteil'], ' !!' if z['schlecht'] else ' !' if z['nah'] else '') for n, z in Z.items())))
        for q, (txt, g) in FUN.items():
            a = {n: 100 * np.mean([g(w) for t, w in zip(*R[n][e]) if t[0] == 'z']) for n in R}
            if max(a.values()) > 0: print('   %-72s | %s' % (txt, ' | '.join('%s %.0f' % x for x in a.items())))
