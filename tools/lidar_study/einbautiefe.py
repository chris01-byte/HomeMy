"""Sicht des L2 je Einbautiefe: Glocke, Sockel und runde Öffnung in der Turmfront.

Aufruf: python einbautiefe.py 0.155 [0.95 [20]]   Scanpunkt vor der Mitte (m), Höhe (m), Neigung (Grad)
Ein Strahl zählt nur, wenn ein Bündel von 20 mm Durchmesser frei durchkommt. Die Breite ist angenommen.
Punkte je Haushaltsfall: kleinster Wert über Abstände von 0 bis 2 m, mehr als 3 cm über dem Boden.
"""
import math, sys
import numpy as np
import abtastung as ab
import strahlen
from faelle import robot_parts

FRONT = 0.1375                         # Außenseite der Turmfront, Blende bündig
OEFFNUNG = (0.956, 0.043)              # Höhe der Mitte und Halbmesser (m)
BUENDEL = 0.010
ABSTAENDE = (0, .02, .05, .1, .2, .4, .8, 1.2, 1.6, 2.0)


class Sicht:
    def __init__(self, x, z=0.95, neigung=20.0, pose='ruhe'):
        t = math.radians(neigung)
        self.pos, self.achse = np.array([x, 0, z]), np.array([math.cos(t), 0, -math.sin(t)])
        self.koerper = strahlen.Szene(robot_parts(pose))

    def _abstand(self, o, d):
        """Abstand bis zum eigenen Körper; von innen kommt ein Strahl nur durch die Öffnung hinaus."""
        o, weg, zu = o.copy(), np.zeros(len(d)), np.zeros(len(d), bool)
        innen = o[:, 0] < FRONT + 2e-4
        zu |= innen & (d[:, 0] <= 1e-6)
        i = np.flatnonzero(innen & ~zu)
        weg[i] = (FRONT + 3e-4 - o[i, 0]) / d[i, 0]
        o[i] += d[i] * weg[i, None]
        zu[i] = np.hypot(o[i, 1], o[i, 2] - OEFFNUNG[0]) > OEFFNUNG[1]
        return np.where(zu, 0.0, self.koerper.cast(o, d)[0] + weg)

    def frei(self, d, weit):
        """Kommt das ganze Bündel in Richtung d bis zur Entfernung weit?"""
        h = np.cross(d, [0, 1.0, 0]); h /= np.linalg.norm(h, axis=1)[:, None]
        k = np.cross(d, h)
        ok = d @ self.achse >= math.cos(math.radians(ab.L2.fov))
        for v in (0 * h, h, -h, k, -k):
            ok &= self._abstand(self.pos + BUENDEL * v, d) > weit - 0.012
        return ok

    def sieht(self, ziele):
        v = np.asarray(ziele, float) - self.pos
        weit = np.linalg.norm(v, axis=1)
        return self.frei(v / weit[:, None], weit)

    def boden(self, y):
        """Erster sichtbarer Bodenpunkt vor der Sockelkante (x = 0,20 m) in cm."""
        d = np.arange(0, 1.2, 0.0025)
        ok = self.sieht(np.column_stack([0.2 + d, np.full(len(d), y), np.zeros(len(d))]))
        return 100 * d[ok][0] if ok.any() else math.inf

    def seite(self, grad):
        """Sichtbarer Anteil (%) in 0,6 m Abstand von der Mitte, 0,3 bis 1,2 m hoch, links und rechts."""
        a = math.radians(grad)
        return 100 * self.sieht([[.6 * math.cos(a), s * .6 * math.sin(a), h]
                                 for s in (1, -1) for h in np.linspace(.3, 1.2, 46)]).mean()

    def punkte(self, fall, fenster, rng):
        kleinste = []
        for abstand in ABSTAENDE:
            teile = ab.szene(fall, abstand)
            d = ab.rays(ab.L2, self.achse, fenster, rng=rng)
            t, g = strahlen.Szene([(n, m) for n, m, _ in teile]).cast(self.pos, d)
            ok = np.isin(g, [i for i, (_, _, wichtig) in enumerate(teile) if wichtig])
            ok[ok] = (self.pos + d[ok] * t[ok, None])[:, 2] > 0.03
            ok[ok] = self.frei(d[ok], t[ok])
            kleinste.append(int(ok.sum()))
        return min(kleinste)


if __name__ == '__main__':
    werte = [float(v) for v in sys.argv[1:]]
    s, rng = Sicht(*werte), np.random.default_rng(1)
    print(f'Scanpunkt {werte}: Boden ab', ' / '.join(f'{s.boden(y):.1f}' for y in (0, .125, .25)),
          'cm vor dem Sockel (Mitte, 12,5 cm, 25 cm daneben)')
    print('  sichtbar:', ', '.join(f'±{w}° {s.seite(w):.0f} %' for w in (0, 45, 60, 70, 75, 80, 90)))
    print('  Punkte in 0,1 s:', ', '.join(f'{f} {s.punkte(f, .1, rng)}' for f in
                                          ('tisch', 'wandregal', 'haengeschrank', 'schublade', 'stuhl')),
          '- in 0,3 s: schuh', s.punkte('schuh', .3, rng))
