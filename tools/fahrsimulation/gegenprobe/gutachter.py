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

from homemy_simulation import carried
from homemy_simulation.mujoco_world import SLICES, arm_parts

FEIN, ZELLE, GRAD = 0.005, 0.01, 2.5            # m: Raster der Dinge, der Stellungen; Grad zwischen zwei Drehungen
ACHSE = 0.0906                                  # m: So weit liegt die Radachse vor der Mitte des Roboters; alle Stellungen meinen die Achse
UNGENAU = 0.005                                 # m: So viel kann der Gutachter danebenliegen, zugunsten von „möglich“
STUFEN = (0.0, 0.01, 0.03, 0.06, 0.10)          # m Abstand ringsum
NULL = 100
RAND = 0.60


def _schritt(n):
    """Der kurze Schritt auf dem Raster, der am besten in diese Richtung zeigt."""
    w = math.radians(n * GRAD)
    return min(((dx, dy) for dx in range(-15, 16) for dy in range(-15, 16) if 5 <= math.hypot(dx, dy) <= 15.5),
               key=lambda v: (round(abs(math.remainder(math.atan2(v[1], v[0]) - w, 2 * math.pi)), 2), math.hypot(*v)))


SCHRITTE = [_schritt(n) for n in range(round(360 / GRAD))]


def umriss(traegt="", hoch=0.0):
    """[(z von, z bis, Punkte im Roboter mit der Achse bei 0, Eckenradius)]. hoch: so viel Luft brauchen die Arme auch nach oben und unten, m."""
    teile = [(max(0.012, z0) if z0 > 0.04 else 0.012, z1, m - a + r, m + a - r, -b + r, b - r, r) for z0, z1, a, b, r, m in SLICES]
    teile += [(z0 - hoch, z1 + hoch, x0 + r, x1 - r, y0 + r, y1 - r, r) for seite in arm_parts(carried.parse(traegt)).values() for z0, z1, x0, x1, y0, y1, r in seite]
    aus = []
    for z0, z1, x0, x1, y0, y1, r in teile:
        weit = 0.015 if r < 0.03 else 0.035
        xs, ys = (np.linspace(a, b, max(2, math.ceil((b - a) / weit) + 1)) for a, b in ((x0, x1), (y0, y1)))
        punkte = [(x, y) for x in xs for y in (y0, y1)] + [(x, y) for x in (x0, x1) for y in ys[1:-1]]
        punkte += [(x, y) for x in np.arange(x0 + 0.06, x1 - 0.03, 0.08) for y in np.arange(y0 + 0.06, y1 - 0.03, 0.08)]
        aus.append((z0, z1, np.array(punkte) - (ACHSE, 0.0), r))
    return aus


class Gutachten:
    def __init__(self, welt, traegt="", faeden=4, hoch=0.0):
        raeume = [r["box"] for r in welt["rooms"].values()]
        self.x0, self.y0 = min(r[0] for r in raeume) - RAND, min(r[2] for r in raeume) - RAND
        nx, ny = (int(math.ceil((max(r[k] for r in raeume) + RAND - o) / FEIN)) for k, o in ((1, self.x0), (3, self.y0)))
        offen = np.zeros((nx, ny), dtype=bool)
        for b in raeume + [t["box"] for t in welt["doors"]]:
            offen[self._fleck(b)] = True
        kaesten = [b for k in welt["bodies"] for b in k["boxes"]]
        abstaende, teile, k = {}, [], round(ZELLE / FEIN)
        for z0, z1, punkte, r in umriss(traegt, hoch):
            hier = tuple(i for i, b in enumerate(kaesten) if b[4] < z1 and b[5] > z0)
            if hier not in abstaende:
                frei = offen.copy()
                for i in hier:
                    frei[self._fleck(kaesten[i], mindestens=True)] = False
                abstaende[hier] = (distance_transform_edt(frei) * FEIN - FEIN / 2).astype(np.float32)
            # In ganzen Millimetern um 100 verschoben: 100 heißt, der Umriss liegt gerade an. Das geht viel schneller als mit Kommazahlen.
            mm = np.clip(np.rint(1000.0 * (abstaende[hier] - r)) + NULL, 0, 255).astype(np.uint8)
            teile.append(([[np.ascontiguousarray(mm[a::k, b::k]) for b in range(k)] for a in range(k)], punkte))
        self.rand = round(RAND * 0.75 / FEIN / k) * k
        self.form = tuple((n - 2 * self.rand) // k for n in (nx, ny))
        self.k = k

        def eine(n):
            w = math.radians(n * GRAD)
            c, s = math.cos(w), math.sin(w)
            luft = np.full(self.form, 255, dtype=np.uint8)
            for felder, punkte in teile:
                for dx, dy in sorted({(round((c * x - s * y) / FEIN), round((s * x + c * y) / FEIN)) for x, y in punkte}):
                    a, b = self.rand + dx, self.rand + dy
                    np.minimum(luft, felder[a % k][b % k][a // k:a // k + self.form[0], b // k:b // k + self.form[1]], out=luft)
            return luft

        with ThreadPoolExecutor(faeden) as becken:
            self.mm = np.stack(list(becken.map(eine, range(round(360 / GRAD)))))
        self._teile, self._netze, self._marke = {}, {}, np.empty(self.mm.size, dtype=np.int32)

    def _fleck(self, b, mindestens=False):
        a = [int(math.ceil((v - o) / FEIN - 0.5)) for v, o in ((b[0], self.x0), (b[1], self.x0), (b[2], self.y0), (b[3], self.y0))]
        if mindestens:
            a[1], a[3] = max(a[1], a[0] + 1), max(a[3], a[2] + 1)
        return slice(max(a[0], 0), max(a[1], 0)), slice(max(a[2], 0), max(a[3], 0))

    def stelle(self, x, y, w):
        return round(math.degrees(w) / GRAD) % (round(360 / GRAD)), int((x - self.x0) / ZELLE - self.rand / self.k), int((y - self.y0) / ZELLE - self.rand / self.k)

    def luft(self, *wo):
        """m Abstand zum nächsten Ding, höchstens 0,155, für Drehung, Spalte und Zeile oder ganze Bereiche davon"""
        return (self.mm[wo].astype(np.float32) - NULL) / 1000.0

    def ort(self, i, j):
        return self.x0 + (i + self.rand / self.k) * ZELLE + FEIN / 2, self.y0 + (j + self.rand / self.k) * ZELLE + FEIN / 2

    def _frei(self, stufe):
        """(freie Stellungen, von welchen aus ein Schritt voraus frei ist), beide als flache Felder"""
        if stufe not in self._teile:
            frei = self.mm >= NULL + round(1000 * max(0.0, stufe - UNGENAU))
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
            neu = neu[frei[neu] & ~war[neu]]
            war[neu] = True
            nummer = np.arange(neu.size, dtype=np.int32)                # jede Stellung nur einmal, ohne zu sortieren
            self._marke[neu] = nummer
            rand = neu[self._marke[neu] == nummer]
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
        for weit, grad in ((0.02, 2.5), (0.05, 5), (0.10, 15), (0.16, 25)):               # steht er selbst enger, darf er erst ein wenig rücken
            if len(k := self._um(stufe, lage, weit, grad)):
                return k
        return []

    def _bereich(self, stufe, lage):
        """Alles, was er von dieser Lage aus erreicht. Aus demselben zusammenhängenden Bereich heraus ist es dasselbe, das wird nur einmal gesucht."""
        start = self._start(stufe, lage)
        if not len(start):
            return None
        for hin, her in self._netze.setdefault(stufe, []):
            if (hin[start] & her[start]).any():
                return hin
        hin, her = self._erreicht(stufe, start), self._erreicht(stufe, start, "her")
        if len(self._netze[stufe]) < 2:
            self._netze[stufe].append((hin, her))
        return hin

    def abstand(self, von, nach, stufen=STUFEN[1:]):
        """Die größte Stufe, mit der er vorwärts und mit Drehen auf der Stelle hinkommt, sonst 0,0"""
        beste = 0.0
        for stufe in stufen:
            dort = self._um(stufe, nach, 0.12, 15)
            if not len(dort) or (bereich := self._bereich(stufe, von)) is None or not bereich[dort].any():
                break
            beste = stufe
        return beste

    def abstaende(self, lagen, stufen=STUFEN[1:]):
        """{(von, nach): Abstand} für benannte Lagen"""
        return {(a, b): self.abstand(lagen[a], lagen[b], stufen) for a in lagen for b in lagen if a != b}

    def zurueck(self, von, nach, stufe=0.01):
        """Kommt er hin, wenn er einmal unterwegs beliebig weit gerade zurückfährt?"""
        dort = self._um(stufe, nach, 0.12, 15)
        if not len(dort) or (da := self._bereich(stufe, von)) is None:
            return False
        da = self._erreicht(stufe, np.flatnonzero(da), "zurueck")
        return bool(self._erreicht(stufe, np.flatnonzero(da))[dort].any())

    def urteil(self, von, nach):
        """(frei, knapp, zurueck oder versperrt, Abstand in m: 0,03 heißt mindestens 3 cm)"""
        weit = self.abstand(von, nach, STUFEN[1:3])
        return "frei" if weit >= 0.03 else "knapp" if weit >= 0.01 else "zurueck" if self.zurueck(von, nach) else "versperrt", weit

    # ---- der Weg des Menschen beim Einrichten ----------------------------------------------------------------------------------

    def _suche(self, start, ziele, mindestens):
        """(Name des nächsten Ziels, Stellungen dorthin): der kürzeste Weg, wobei Enge zählt wie Umweg."""
        mm, flach, breit = self.mm.ravel(), self.form[0] * self.form[1], self.form[1]
        grenze = NULL + round(1000 * mindestens)
        weit = np.array([dx * breit + dy for dx, dy in SCHRITTE])
        zwischen = np.array([[round(t * dx) * breit + round(t * dy) for dx, dy in SCHRITTE] for t in (0.25, 0.5, 0.75, 1.0)])
        lang = np.array([max(1, round(math.hypot(*v) / 5)) for v in SCHRITTE])
        luft = np.maximum(np.arange(256) - NULL, 0) / 1000.0
        preis = np.rint(1 + 25 * np.exp(-luft / 0.012) + 4 * np.exp(-luft / 0.06)).astype(int)
        wohin = np.zeros(mm.size, dtype=np.uint8)
        namen = list(ziele)
        for i, n in enumerate(namen, 1):                                # beim Einrichten ist egal, wohin er dort blickt
            k = self._um(0.01, ziele[n], 0.04, 180)
            wohin[k[mm[k] >= grenze]] = i
        k = self._start(0.01, start)
        if not len(k):
            return None, []
        fertig, her, eimer, d, leer = np.zeros(mm.size, dtype=bool), np.zeros(mm.size, dtype=np.uint8), {0: [(k[:1], np.array([4], dtype=np.uint8))]}, 0, 0
        while leer < 200:
            if d not in eimer:
                d, leer = d + 1, leer + 1
                continue
            leer = 0
            k, wie = (np.concatenate(v) for v in zip(*eimer.pop(d)))    # wie: 1 voraus, 2 und 3 gedreht, 4 der Anfang
            neu = ~fertig[k]
            k, wie = k[neu], wie[neu]
            nummer = np.arange(k.size, dtype=np.int32)
            self._marke[k] = nummer
            neu = self._marke[k] == nummer
            k, wie = k[neu], wie[neu]
            fertig[k], her[k] = True, wie
            if wohin[k].any():
                ende = int(k[wohin[k] > 0][0])
                spur, name = [ende], namen[wohin[ende] - 1]
                while her[spur[-1]] != 4:
                    q = spur[-1]
                    spur.append(int(q - weit[q // flach]) if her[q] == 1 else int((q - flach) % mm.size) if her[q] == 2 else int((q + flach) % mm.size))
                return name, [(q // flach, q % flach // breit, q % breit) for q in spur[::-1]]
            r = k // flach
            links, rechts = (k + flach) % mm.size, (k - flach) % mm.size
            eng = np.min(mm[np.minimum(k + zwischen[:, r], mm.size - 1)], axis=0)
            n, l = np.concatenate([k + weit[r], links, rechts]), np.concatenate([eng, mm[links], mm[rechts]])
            kosten = preis[l] * np.concatenate([lang[r], np.ones(2 * k.size, dtype=int)])
            code = np.repeat(np.array([1, 2, 3], dtype=np.uint8), k.size)
            ok = (l >= grenze) & ~fertig[np.minimum(n, mm.size - 1)]
            n, kosten, code = n[ok], kosten[ok], code[ok]
            for c in np.unique(kosten):
                das = kosten == c
                eimer.setdefault(d + int(c), []).append((n[das], code[das]))
            d += 1
        return None, []

    def route(self, start, ziele, zuletzt=None):
        """(Wegpunkte, kleinster Abstand unterwegs, Reihenfolge der Räume, nicht erreicht): von start zu allen Zielen, immer zum nächsten,
        am Ende nach zuletzt. Gerade Stücke, die nirgends enger sind als der Weg, den sie abkürzen."""
        offen, hier, folge, ohne = {n: z for n, z in ziele.items() if n != zuletzt}, start, [], []
        wege, engste = [], math.inf
        while offen or zuletzt not in (None, *folge):
            for mindestens in (0.03, 0.022, 0.016, 0.012, 0.008):       # so weit wie möglich von allem weg, erst dann enger
                name, spur = self._suche(hier, offen or {zuletzt: ziele[zuletzt]}, mindestens)
                if name:
                    break
            if name is None:
                ohne += list(offen) or [zuletzt]
                if not offen:
                    break
                offen = {}
                continue
            stueck, enge = self._linie(spur)                            # für jeden Raum einzeln, sonst kürzte es über ihn hinweg ab
            wege += stueck if not wege else stueck[1:]
            engste = min(engste, enge)
            r, i, j = spur[-1]
            hier = (*self.ort(i, j), math.radians(r * GRAD))
            folge.append(name)
            offen.pop(name, None)
        return wege, engste, folge, ohne

    def _gerade(self, a, b, dabei=()):
        """(kleinster Abstand auf der geraden Linie von a nach b mit der Nase voraus, Drehung, Abstand dort, wo sie an diesen Punkten vorbeikommt)"""
        weit = np.array(b, float) - a
        lang = float(np.hypot(*weit))
        r = round(math.degrees(math.atan2(weit[1], weit[0])) / GRAD) % len(SCHRITTE)
        bei = lambda t: self.luft(r, np.rint(a[0] + t * weit[0]).astype(int), np.rint(a[1] + t * weit[1]).astype(int))            # noqa: E731
        neben = bei(np.clip((np.reshape(dabei, (-1, 2)) - a) @ weit / lang ** 2, 0, 1)) if len(dabei) else None
        return float(bei(np.linspace(0, 1, max(2, int(lang) + 1))).min()), r, neben

    def _drehung(self, ort, von, nach):
        """Abstand beim Drehen auf der Stelle, auf dem kurzen Weg"""
        um = (nach - von + len(SCHRITTE) // 2) % len(SCHRITTE) - len(SCHRITTE) // 2
        richtungen = [(von + s) % len(SCHRITTE) for s in range(0, um + (1 if um >= 0 else -1), 1 if um >= 0 else -1)]
        return float(self.luft(richtungen, ort[0], ort[1]).min())

    def _linie(self, stellungen):
        punkte, enge = [stellungen[0][1:]], []
        for (_, *a), (_, *b) in zip(stellungen, stellungen[1:]):
            if a != b:
                punkte.append(tuple(b))
                enge.append(self._gerade(a, b)[0])
        aus, a, richtung, engste = [punkte[0]], 0, stellungen[0][0], math.inf
        mitten, enge = (np.array(punkte[1:]) + np.array(punkte[:-1])) / 2, np.array(enge)
        while a < len(punkte) - 1:
            weiteste, davon = a + 1, self._gerade(punkte[a], punkte[a + 1])
            for b in range(a + 2, min(len(punkte), a + 90)):
                l, r, neben = self._gerade(punkte[a], punkte[b], mitten[a:b])
                # An keiner Stelle enger als der Weg, den sie abkürzt, sonst verließe sie in schmalen Türen die Mitte.
                if (neben >= np.minimum(enge[a:b], 0.06) - 0.002).all() and l >= min(enge[a:b].min(), 0.06) - 0.002 and self._drehung(punkte[a], richtung, r) >= 0.02:
                    weiteste, davon = b, (l, r)
            aus.append(punkte[weiteste])
            engste, richtung, a = min(engste, davon[0]), davon[1], weiteste
        wege = []
        for p in aus:
            p = [round(v, 3) for v in self.ort(*p)]
            if not wege or math.dist(p, wege[-1]) > 0.03:
                wege.append(p)
        return wege, engste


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
