#!/usr/bin/env python3
"""Was ist in einer Wohnung körperlich möglich? Rechnet nur mit dem wahren Umriss des Roboters, den Wänden und den Möbeln.

    python3 gutachter.py <Wohnung.json> [--traegt right:mug]

Der Gutachter kennt die Fahrsoftware nicht und benutzt nichts von ihr. Er lässt den Umriss fahren, wie die Räder es können: geradeaus
und auf der Stelle drehen, mit einem gewissen Abstand zu allem. So sagt er zu jedem Auftrag:

    frei        mit mindestens 3 cm Abstand ringsum möglich. So viel bleibt in der engsten Tür des Projektinhabers (68 cm).
    knapp       nur mit 1 bis 3 cm. Ankommen ist gut, sauber aufgeben ist erlaubt.
    zurueck     nur, wenn er unterwegs ein Stück rückwärts fährt. Blind zurück darf er nicht; auch hier ist sauber aufgeben erlaubt.
    versperrt   gar nicht. Er muss es merken, nichts berühren und es sagen.

Dazu entwirft er den Weg, auf dem ein Mensch den Roboter beim Einrichten von Hand durch alle Räume fährt.
"""
import argparse
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

from homemy_simulation import carried
from homemy_simulation.mujoco_world import SLICES, arm_parts

FEIN, ZELLE, GRAD = 0.005, 0.01, 5              # m: Raster der Dinge, der Stellungen; Grad zwischen zwei Drehungen
ACHSE = 0.0906                                  # m: So weit liegt die Radachse vor der Mitte des Roboters; alle Stellungen meinen die Achse
UNGENAU = 0.005                                 # m: So viel kann der Gutachter danebenliegen, zugunsten von „möglich“
STUFEN = (0.0, 0.01, 0.03, 0.06, 0.10)          # m Abstand ringsum
RAND = 0.60


def _schritt(n):
    """Der kurze Schritt auf dem Raster, der am besten in diese Richtung zeigt."""
    w = math.radians(n * GRAD)
    return min(((dx, dy) for dx in range(-15, 16) for dy in range(-15, 16) if 5 <= math.hypot(dx, dy) <= 15.5),
               key=lambda v: (round(abs(math.remainder(math.atan2(v[1], v[0]) - w, 2 * math.pi)), 3), math.hypot(*v)))


SCHRITTE = [_schritt(n) for n in range(360 // GRAD)]


def umriss(traegt=""):
    """[(z von, z bis, Punkte im Roboter mit der Achse bei 0, Eckenradius)]"""
    teile = [(max(0.012, z0) if z0 > 0.04 else 0.012, z1, m - a + r, m + a - r, -b + r, b - r, r) for z0, z1, a, b, r, m in SLICES]
    teile += [(z0, z1, x0 + r, x1 - r, y0 + r, y1 - r, r) for seite in arm_parts(carried.parse(traegt)).values() for z0, z1, x0, x1, y0, y1, r in seite]
    aus = []
    for z0, z1, x0, x1, y0, y1, r in teile:
        weit = 0.015 if r < 0.03 else 0.035
        xs, ys = (np.linspace(a, b, max(2, math.ceil((b - a) / weit) + 1)) for a, b in ((x0, x1), (y0, y1)))
        punkte = [(x, y) for x in xs for y in (y0, y1)] + [(x, y) for x in (x0, x1) for y in ys[1:-1]]
        punkte += [(x, y) for x in np.arange(x0 + 0.06, x1 - 0.03, 0.08) for y in np.arange(y0 + 0.06, y1 - 0.03, 0.08)]
        aus.append((z0, z1, np.array(punkte) - (ACHSE, 0.0), r))
    return aus


class Gutachten:
    def __init__(self, welt, traegt="", faeden=4):
        raeume = [r["box"] for r in welt["rooms"].values()]
        self.x0, self.y0 = min(r[0] for r in raeume) - RAND, min(r[2] for r in raeume) - RAND
        nx, ny = (int(math.ceil((max(r[k] for r in raeume) + RAND - o) / FEIN)) for k, o in ((1, self.x0), (3, self.y0)))
        offen = np.zeros((nx, ny), dtype=bool)
        for b in raeume + [t["box"] for t in welt["doors"]]:
            offen[self._fleck(b)] = True
        kaesten = [b for k in welt["bodies"] for b in k["boxes"]]
        abstaende, teile = {}, []
        for z0, z1, punkte, r in umriss(traegt):
            hier = tuple(i for i, b in enumerate(kaesten) if b[4] < z1 and b[5] > z0)
            if hier not in abstaende:
                frei = offen.copy()
                for i in hier:
                    frei[self._fleck(kaesten[i], mindestens=True)] = False
                abstaende[hier] = (distance_transform_edt(frei) * FEIN - FEIN / 2).astype(np.float32)
            teile.append((abstaende[hier], punkte, r))
        k = round(ZELLE / FEIN)
        self.rand = round(RAND * 0.75 / FEIN / k) * k
        self.form = tuple((n - 2 * self.rand) // k for n in (nx, ny))
        self.k = k

        def eine(n):
            w = math.radians(n * GRAD)
            c, s = math.cos(w), math.sin(w)
            luft = np.full(self.form, 9.0, dtype=np.float32)
            for abstand, punkte, r in teile:
                unten = np.full(self.form, 9.0, dtype=np.float32)
                for dx, dy in sorted({(round((c * x - s * y) / FEIN), round((s * x + c * y) / FEIN)) for x, y in punkte}):
                    a, b = self.rand + dx, self.rand + dy
                    np.minimum(unten, abstand[a:a + self.form[0] * k:k, b:b + self.form[1] * k:k], out=unten)
                np.minimum(luft, unten - r, out=luft)
            return luft

        with ThreadPoolExecutor(faeden) as becken:
            self.luft = np.stack(list(becken.map(eine, range(360 // GRAD))))
        self._teile = {}

    def _fleck(self, b, mindestens=False):
        a = [int(math.ceil((v - o) / FEIN - 0.5)) for v, o in ((b[0], self.x0), (b[1], self.x0), (b[2], self.y0), (b[3], self.y0))]
        if mindestens:
            a[1], a[3] = max(a[1], a[0] + 1), max(a[3], a[2] + 1)
        return slice(max(a[0], 0), max(a[1], 0)), slice(max(a[2], 0), max(a[3], 0))

    def stelle(self, x, y, w):
        return round(math.degrees(w) / GRAD) % (360 // GRAD), int((x - self.x0) / ZELLE - self.rand / self.k), int((y - self.y0) / ZELLE - self.rand / self.k)

    def ort(self, i, j):
        return self.x0 + (i + self.rand / self.k) * ZELLE + FEIN / 2, self.y0 + (j + self.rand / self.k) * ZELLE + FEIN / 2

    def _frei(self, stufe):
        """(freie Stellungen, von welchen aus ein Schritt voraus frei ist), beide als flache Felder"""
        if stufe not in self._teile:
            frei = self.luft >= max(0.0, stufe - UNGENAU)
            voraus = frei.copy()
            for n, (dx, dy) in enumerate(SCHRITTE):
                for t in np.linspace(0.0, 1.0, 5)[1:]:
                    voraus[n] &= np.roll(frei[n], (-round(t * dx), -round(t * dy)), axis=(0, 1))
            self._teile[stufe] = frei.ravel(), voraus.ravel()
        return self._teile[stufe]

    def _erreicht(self, stufe, anfang, wie="vor"):
        """Alle Stellungen, die er von diesen aus erreicht. wie: „vor“ fährt vorwärts und dreht auf der Stelle, „her“ dasselbe rückwärts
        gelesen (von wo er dorthin kommt), „zurueck“ nur gerade zurück."""
        frei, voraus = self._frei(stufe)
        flach = self.form[0] * self.form[1]
        weit = np.array([dx * self.form[1] + dy for dx, dy in SCHRITTE])
        war = np.zeros(frei.size, dtype=bool)
        rand = np.unique(np.asarray(anfang, dtype=np.int64))
        war[rand] = True
        while rand.size:
            if wie == "vor":
                a = rand[voraus[rand]]
                neu = [a + weit[a // flach]]
            else:
                a = rand - weit[rand // flach]
                a = a[(a >= 0) & (a // flach == rand // flach)]
                neu = [a[voraus[a]]]
            if wie != "zurueck":
                neu += [(rand + flach) % frei.size, (rand - flach) % frei.size]
            neu = np.concatenate(neu)
            neu = np.unique(neu[frei[neu] & ~war[neu]])
            war[neu] = True
            rand = neu
        return war

    def _um(self, stufe, lage, weit, grad):
        """Die freien Stellungen um eine Lage."""
        n, i, j = self.stelle(*lage)
        z = round(weit / ZELLE)
        N, I, J = np.meshgrid([(n + d) % len(SCHRITTE) for d in range(-round(grad / GRAD), round(grad / GRAD) + 1)],
                              np.arange(max(0, i - z), min(self.form[0], i + z + 1)), np.arange(max(0, j - z), min(self.form[1], j + z + 1)), indexing="ij")
        nah = (I - i) ** 2 + (J - j) ** 2 <= z * z
        k = ((N * self.form[0] + I) * self.form[1] + J)[nah]
        return k[self._frei(stufe)[0][k]]

    def _start(self, stufe, lage):
        for weit, grad in ((0.02, 0), (0.05, 5), (0.10, 15), (0.16, 25)):               # steht er selbst enger, darf er erst ein wenig rücken
            if len(k := self._um(stufe, lage, weit, grad)):
                return k
        return []

    def abstaende(self, lagen, stufen=STUFEN[1:]):
        """{(von, nach): größte Stufe, mit der er vorwärts und mit Drehen auf der Stelle hinkommt, sonst 0,0} für benannte Lagen"""
        aus = {(a, b): 0.0 for a in lagen for b in lagen if a != b}
        for stufe in stufen:
            start, dort = ({n: f(stufe, lage) for n, lage in lagen.items()} for f in (self._start, lambda s, lage: self._um(s, lage, 0.12, 15)))
            erster = next((n for n in lagen if len(start[n])), None)
            if erster is None:
                break
            hin, her = self._erreicht(stufe, start[erster]), self._erreicht(stufe, dort[erster], "her") if len(dort[erster]) else None
            for a in lagen:
                if not len(start[a]):
                    continue
                gleich = a == erster or (her is not None and her[start[a]].any() and hin[start[a]].any())        # gehört zusammen: derselbe Bereich
                bereich = hin if gleich else self._erreicht(stufe, start[a])
                for b in lagen:
                    if a != b and len(dort[b]) and bereich[dort[b]].any():
                        aus[a, b] = stufe
            if not any(w == stufe for w in aus.values()):
                break
        return aus

    def zurueck(self, von, nach, stufe=0.01):
        """Kommt er hin, wenn er einmal unterwegs beliebig weit gerade zurückfährt?"""
        dort = self._um(stufe, nach, 0.12, 15)
        if not len(dort) or not len(start := self._start(stufe, von)):
            return False
        da = self._erreicht(stufe, start)
        da = self._erreicht(stufe, np.flatnonzero(da), "zurueck")
        return bool(self._erreicht(stufe, np.flatnonzero(da))[dort].any())

    def urteile(self, lagen):
        """{(von, nach): frei, knapp, zurueck oder versperrt}"""
        return {ab: "frei" if w >= 0.03 else "knapp" if w >= 0.01 else "zurueck" if self.zurueck(lagen[ab[0]], lagen[ab[1]]) else "versperrt"
                for ab, w in self.abstaende(lagen, STUFEN[1:3]).items()}

    # ---- der Weg des Menschen beim Einrichten ----------------------------------------------------------------------------------

    def route(self, start, ziele, schritt=5, mindestens=0.010):
        """(Wegpunkte, Reihenfolge der Räume, kleinster Abstand unterwegs): von start zu allen Zielen, immer zum nächsten."""
        richtungen = [(1, 0), (2, 1), (1, 1), (1, 2), (0, 1), (-1, 2), (-1, 1), (-2, 1), (-1, 0), (-2, -1), (-1, -1), (-1, -2), (0, -1), (1, -2), (1, -1), (2, -1)]
        fach = [round(math.degrees(math.atan2(dy, dx)) / GRAD) % (360 // GRAD) for dx, dy in richtungen]
        # Durch eine Tür darf die Linie um bis zu 2 cm neben dem groben Raster liegen; am Ende rückt sie genau in die Mitte.
        quer = {}
        for r, (dx, dy) in enumerate(richtungen):
            l = self.luft[fach[r]]
            if dx * dy == 0:
                l = np.max([np.roll(l, v, axis=1 if dy == 0 else 0) for v in range(-2, 3)], axis=0)
            quer[r] = l
        nx, ny = (n // schritt for n in self.form)
        nummer = lambda r, i, j: (r * nx + i) * ny + j                                                                          # noqa: E731
        von, nach, kosten = [], [], []
        I, J = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
        for r, (dx, dy) in enumerate(richtungen):
            gut = (I + dx >= 0) & (I + dx < nx) & (J + dy >= 0) & (J + dy < ny)
            i, j = I[gut], J[gut]
            l = np.full(i.shape, 9.0, dtype=np.float32)
            for t in np.linspace(0, 1, 4):
                l = np.minimum(l, quer[r][np.round((i + t * dx) * schritt).astype(int), np.round((j + t * dy) * schritt).astype(int)])
            ok = l >= mindestens
            von.append(nummer(r, i, j)[ok])
            nach.append(nummer(r, i + dx, j + dy)[ok])
            kosten.append(schritt * ZELLE * math.hypot(dx, dy) * (1 + 10 * np.exp(-l[ok] / 0.02) + 3 * np.exp(-l[ok] / 0.12)))
            weiter = (r + 1) % len(richtungen)                          # auf der Stelle drehen, in beide Richtungen
            schritte = (fach[weiter] - fach[r]) % (360 // GRAD)
            l = np.min([self.luft[(fach[r] + s) % (360 // GRAD)][::schritt, ::schritt][:nx, :ny] for s in range(schritte + 1)], axis=0)
            i, j = np.nonzero(l >= mindestens + 0.01)
            preis = 0.12 * (1 + 10 * np.exp(-l[i, j] / 0.02) + 3 * np.exp(-l[i, j] / 0.12))
            for a, b in ((r, weiter), (weiter, r)):
                von.append(nummer(a, i, j))
                nach.append(nummer(b, i, j))
                kosten.append(preis)
        n = len(richtungen) * nx * ny
        graph = coo_matrix((np.concatenate(kosten), (np.concatenate(von), np.concatenate(nach))), shape=(n, n)).tocsr()

        def knoten(lage):
            f, i, j = self.stelle(*lage)
            r = min(range(len(richtungen)), key=lambda r: min((fach[r] - f) % (360 // GRAD), (f - fach[r]) % (360 // GRAD)))
            return r, min(nx - 1, round(i / schritt)), min(ny - 1, round(j / schritt))

        hier, offen, folge, spur = nummer(*knoten(start)), dict(ziele), [], []
        while offen:
            weit, vorher = dijkstra(graph, indices=hier, return_predecessors=True)
            naechstes, preis, ende = None, math.inf, None
            for name, lage in offen.items():
                _, i, j = knoten(lage)
                for r in range(len(richtungen)):                        # beim Einrichten ist egal, wohin er dort blickt
                    for a in range(max(0, i - 1), min(nx, i + 2)):
                        for b in range(max(0, j - 1), min(ny, j + 2)):
                            if weit[nummer(r, a, b)] < preis:
                                naechstes, preis, ende = name, weit[nummer(r, a, b)], nummer(r, a, b)
            if naechstes is None:
                raise ValueError(f"kein Weg zu {', '.join(offen)}")
            stueck = [ende]
            while stueck[-1] != hier:
                stueck.append(vorher[stueck[-1]])
            spur += stueck[::-1] if not spur else stueck[::-1][1:]
            hier = ende
            folge.append(naechstes)
            del offen[naechstes]
        lagen = [(k // (nx * ny), (k // ny) % nx * schritt, k % ny * schritt) for k in spur]
        return (*self._linie(lagen, richtungen, fach), folge)

    def _linie(self, lagen, richtungen, fach):
        """Gerade Stücke; jedes rückt quer dorthin, wo ringsum am meisten Platz ist."""
        stuecke, i = [], 0
        while i < len(lagen) - 1:
            k = i
            while k < len(lagen) - 1 and lagen[k + 1][0] == lagen[i][0] and lagen[k + 1][1:] != lagen[k][1:]:
                k += 1
            if k > i:
                stuecke.append((lagen[i][0], np.array(lagen[i][1:], float), np.array(lagen[k][1:], float)))
            i = max(k, i + 1)
        engste, linien = math.inf, []
        for r, a, b in stuecke:
            u = np.array(richtungen[r], float)
            u /= np.hypot(*u)
            q = np.array([-u[1], u[0]])
            t = np.linspace(0, np.hypot(*(b - a)), max(2, int(np.hypot(*(b - a))) + 1))
            beste = None
            for v in sorted(range(-4, 5), key=abs):
                p = np.round(a + v * q + t[:, None] * u).astype(int)
                p[:, 0], p[:, 1] = np.clip(p[:, 0], 0, self.form[0] - 1), np.clip(p[:, 1], 0, self.form[1] - 1)
                l = float(self.luft[fach[r], p[:, 0], p[:, 1]].min())
                if beste is None or min(l, 0.08) > min(beste[0], 0.08) + 0.0005:
                    beste = l, v
            engste = min(engste, beste[0])
            linien.append((a + beste[1] * q, b + beste[1] * q, u))
        punkte = [linien[0][0]]
        for (a, b, u), (c, d, v) in zip(linien, linien[1:]):
            kreuz = u[0] * v[1] - u[1] * v[0]
            if abs(kreuz) > 0.3:                                        # der Schnitt der beiden Linien
                punkte.append(a + u * ((c - a)[0] * v[1] - (c - a)[1] * v[0]) / kreuz)
            else:
                punkte += [b] if np.hypot(*(c - b)) < 0.5 else [b, c]
        punkte.append(linien[-1][1])
        aus = []
        for p in punkte:
            p = [round(v, 3) for v in self.ort(*p)]
            if not aus or math.dist(p, aus[-1]) > 0.03:
                aus.append(p)
        return aus, engste


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datei", nargs="+")
    p.add_argument("--traegt", default="")
    wahl = p.parse_args()
    for datei in wahl.datei:
        daten = json.loads(Path(datei).read_text(encoding="utf-8"))
        g = Gutachten(daten["jetzt"], wahl.traegt)
        ziele = {n: r["ziel"] for n, r in daten["jetzt"]["rooms"].items() if "ziel" in r}
        weit = g.abstaende(ziele)
        print(daten["kennung"], wahl.traegt or "hängend")
        for a in ziele:
            print("  " + a.ljust(14) + "  ".join(f"{b} {100 * weit[a, b]:.0f} cm" for b in ziele if a != b))


if __name__ == "__main__":
    main()
