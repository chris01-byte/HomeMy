#!/usr/bin/python3.12
"""LA2: freie Plätze (Bauteilumrisse Oberseite) für die neuen Teile des Satzes K; nur Umrisse geprüft, nicht die Leiterbahnen anderer Netze (werden als Hinweis genannt)"""
from LA2_platz import *
import numpy as np
AUS = {'C21', 'C26', 'C408', 'C409', 'C410', 'C300', 'D64', 'C1'}       # Teile, die ersetzt oder verschoben werden
U = [(r, b['umriss']) for r, b in B.items() if b['umriss'] and b['seite'] == 'oben' and r not in AUS]
def leer(x0, y0, x1, y1, rand=.25): return all(u[2] + rand <= x0 or u[0] - rand >= x1 or u[3] + rand <= y0 or u[1] - rand >= y1 for r, u in U)
def bahnen(x0, y0, x1, y1, lage='F.Cu'):
    n = {}
    for t in T:
        if t['lage'] != lage: continue
        k = np.linspace(0, 1, 40); x = t['x1'] + k * (t['x2'] - t['x1']); y = t['y1'] + k * (t['y2'] - t['y1'])
        if ((x > x0) & (x < x1) & (y > y0) & (y < y1)).any(): n[t['netz']] = n.get(t['netz'], 0) + 1
    v = {}
    for q in V:
        if x0 < q['x'] < x1 and y0 < q['y'] < y1: v[q['netz']] = v.get(q['netz'], 0) + 1
    return n, v
def suche(ziel, w, h, r=16., n=3):
    """bis zu n freie Rechtecke w x h (auch gedreht), der Mitte nach dem Ziel am nächsten"""
    Z = []
    for ww, hh in ((w, h), (h, w)):
        for x in np.arange(ziel[0] - r, ziel[0] + r, .5):
            for y in np.arange(ziel[1] - r, ziel[1] + r, .5):
                if leer(x - ww / 2, y - hh / 2, x + ww / 2, y + hh / 2): Z.append((math.hypot(x - ziel[0], y - ziel[1]), x, y, ww, hh))
    Z.sort(); return Z[:n]
if __name__ == '__main__':
    print('Fenster frei von Bauteilumrissen? (Netze der Bahnen auf F.Cu, Durchkontaktierungen)')
    for nm, f in (('Elko 220 µF', (84, 95, 97, 108)), ('R+C410 neu', (97.7, 89.9, 101.2, 102)), ('R+C409 neu', (102.8, 89.9, 106.3, 102)), ('R+C408 neu', (118.8, 89.9, 122.3, 102)), ('C21+R', (28.3, 159, 37.2, 168)), ('C26+R', (78, 159, 86.8, 168)), ('Klemmdiode Eingang', (39.2, 67.4, 47.2, 72.6)), ('RC Eingang', (39.2, 58, 51, 66.5)), ('U1 rechts', (78.3, 93, 88, 105)), ('U1 links', (54, 98, 63.5, 108)), ('U2 oben', (163, 78, 185, 88)), ('U11 oben', (24, 72.5, 30.5, 77.8)), ('U30', (208, 160, 215, 173))):
        print('   %-20s %-24s %s' % (nm, f, 'frei' if leer(*f) else 'belegt: ' + ', '.join(r for r, u in U if not (u[2] <= f[0] or u[0] >= f[2] or u[3] <= f[1] or u[1] >= f[3]))), *bahnen(*f))
    print('nächste freie Rechtecke')
    for nm, z, w, h in (('C 1206 an U2 Pin 17', (177.4, 100.), 4.6, 2.4), ('C 1206 an U2 Pin 18', (180.2, 100.4), 4.6, 2.4), ('C 1206 an U2 Pin 19', (180.3, 94.4), 4.6, 2.4), ('R 0805 an U2', (178., 96.), 3.4, 2.0), ('Diode SOD-123W an U1.19', (71.3, 101.1), 4.8, 2.4), ('Diode SOD-123W an U1.24', (68.8, 101.1), 4.8, 2.4), ('R 0805 an U1.24', (68.8, 101.1), 3.4, 2.0), ('R 1206 an U1.22', (69.8, 101.1), 4.6, 2.3), ('C 1206 an U1.22', (69.8, 101.1), 4.6, 2.4), ('BAT46W an U1.20', (70.8, 101.1), 4.8, 2.2), ('C 0805 an U11', (30., 78.), 3.4, 2.0), ('C 1210 an U30.8', (221., 169.), 4.7, 3.3), ('R 1206 an U30.8', (221., 169.), 4.6, 2.3)):
        print('   %-26s' % nm, ['(%.1f|%.1f) %.1fx%.1f, %.1f mm' % (x, y, a, b, d) for d, x, y, a, b in suche(z, w, h)])
