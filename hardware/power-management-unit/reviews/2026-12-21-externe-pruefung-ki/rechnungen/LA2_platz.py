#!/usr/bin/python3.12
"""LA2: Platz auf der Platine: Bauteilumrisse, Bahnen und Durchkontaktierungen in einem Fenster; Suche nach freien Kreisen/Rechtecken. Aufruf: LA2_platz.py x0 y0 x1 y1 [Lage]"""
import json, sys, math; sys.dont_write_bytecode = True
M = 'A/modell/'
B = json.load(open(M + 'platine_bauteile.json')); T = json.load(open(M + 'platine_bahnen.json')); V = json.load(open(M + 'platine_vias.json')); Z = json.load(open(M + 'platine_zonen.json')); A_ = json.load(open(M + 'platine_allgemein.json'))
def teile(x0, y0, x1, y1): return [(r, b['umriss'], b['seite'], b['wert'][:28]) for r, b in B.items() if b['umriss'] and b['umriss'][0] < x1 and b['umriss'][2] > x0 and b['umriss'][1] < y1 and b['umriss'][3] > y0]
def frei(x0, y0, x1, y1, seite='oben', rand=.3):
    """freies Rechteck: keine Bauteilumrisse der Seite"""
    return [r for r, u, s, w in teile(x0 - rand, y0 - rand, x1 + rand, y1 + rand) if s == seite]
if __name__ == '__main__':
    x0, y0, x1, y1 = map(float, sys.argv[1:5]); la = sys.argv[5] if len(sys.argv) > 5 else None
    print('Bauteile im Fenster'); [print('  %-7s %s %s %s' % (r, [round(q, 1) for q in u], s, w)) for r, u, s, w in sorted(teile(x0, y0, x1, y1), key=lambda z: z[1][1])]
    k = list(T[0].keys()) if isinstance(T, list) else None; 
    if k: print('Bahnfelder', k)
    for t in T:
        xs = [t['x1'], t['x2']] if 'x1' in t else [t['start'][0], t['ende'][0]]; ys = [t['y1'], t['y2']] if 'y1' in t else [t['start'][1], t['ende'][1]]
        if min(xs) < x1 and max(xs) > x0 and min(ys) < y1 and max(ys) > y0 and (la is None or t.get('lage') == la): print('  Bahn', t.get('netz'), t.get('lage'), [round(q, 2) for q in (xs[0], ys[0], xs[1], ys[1])], t.get('breite'))
    n = {}
    for v in V:
        if x0 < v['x'] < x1 and y0 < v['y'] < y1: n.setdefault(v['netz'], []).append((round(v['x'], 1), round(v['y'], 1)))
    print('Vias', {k: (len(q), q[:6]) for k, q in n.items()})
