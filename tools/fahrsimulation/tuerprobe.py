#!/usr/bin/env python3
"""Kommt HomeMy durch Türen, die niemand vorher kannte? Zufällige erfundene Türen, mit der echten Türregel gefahren.

Jede Tür ist anders: Tiefe der Zarge, Winkel und Seite des Türblatts, Klinke, sichtbare Wand, Wände neben dem Weg, Möbel, und
bei jeder zweiten irgendwo eine Schwelle, die den Roboter gerade richtet. Dazu Laserrauschen und ein einfacher Regler. Die
Bewegungsfreigabe und der L2 halten ihn hier nicht an; was sich berühren würde, zählt als berührt. Etwa 1,5 s je Tür.

    python3 tuerprobe.py --tueren 40 --breite 0.68 --saat 1
"""

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
sys.path[:0] = [str(HIER), str(HIER.parents[1] / "src/homemy_navigation")]

from homemy_navigation.door_line import room_along  # noqa: E402
from homemy_navigation.door_path import DoorPath, Limits, resample  # noqa: E402

GRENZEN = Limits()                       # mit --tragen steht vor jedem Arm eine Hand mit Gegenstand
VORAUS, SCHRITT = 0.14, 0.02            # m: so weit blickt der Regler voraus, so weit fährt er je Schritt; jede zweite Antwort zählt


def rechteck(x0, x1, y0, y1):
    return [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]


def ringsum(ecken):
    return [(*ecken[i], *ecken[(i + 1) % len(ecken)]) for i in range(len(ecken))]


class Tuer:
    """Eine erfundene Tür als Strecken (x0, y0, x1, y1). x läuft hindurch, die Vorderseite der Wand ist bei 0, y zeigt nach links."""

    def __init__(self, zufall, breite, winkel=None):
        self.halb, self.tiefe = breite / 2, zufall.uniform(0.08, 0.25)
        self.seite, self.richtung = int(zufall.choice([-1, 1])), int(zufall.choice([-1, 1]))     # 1: links, und hinter der Wand
        self.winkel = float(np.clip(zufall.normal(90.0, 5.0), 78.0, 105.0)) if winkel is None else winkel
        strecken = []
        for seite in (-1, 1):
            vorn, hinten = zufall.choice([0.12, 0.25, 0.5, 1.2], 2)             # so viel Wand ist neben der Öffnung
            strecken += rechteck(0.0, self.tiefe, *sorted((seite * self.halb, seite * (self.halb + max(vorn, hinten) + 0.1))))
            for da, x0, x1 in ((vorn, -zufall.uniform(0.5, 2.5), 0.0), (hinten, self.tiefe, self.tiefe + zufall.uniform(0.5, 2.5))):
                if zufall.random() < 0.7:                                       # und dann eine Wand längs zum Weg
                    strecken += rechteck(x0, x1, *sorted((seite * (self.halb + da), seite * (self.halb + da + 0.1))))
        strecken += rechteck(self.tiefe + zufall.uniform(1.5, 3.0), 6.0, -3.0, 3.0) + rechteck(-6.0, -zufall.uniform(2.1, 3.5), -3.0, 3.0)
        lang, w = breite + 0.02, math.radians(self.winkel)
        band = np.array([self.tiefe if self.richtung > 0 else 0.0, self.seite * self.halb])
        blatt = np.array([self.richtung * math.sin(w), -self.seite * math.cos(w)])               # vom Band zur Klinke
        dicke = np.array([self.richtung * math.cos(w), self.seite * math.sin(w)])                # vom Weg weg
        strecken += ringsum([band, band + lang * blatt, band + lang * blatt + 0.04 * dicke, band + 0.04 * dicke])
        self.klinke = np.array([band + s * blatt - vor * dicke for s in np.linspace(lang - 0.17, lang - 0.05, 7) for vor in (0.03, 0.055)])
        for _ in range(zufall.integers(0, 3)):                                  # Möbel, irgendwie gedreht
            x, y = zufall.choice([-1, 1]) * zufall.uniform(0.3, 1.2), zufall.choice([-1, 1]) * zufall.uniform(0.55, 1.0)
            a = zufall.uniform(0.0, math.pi)
            strecken += ringsum([(x + 0.21 * math.cos(a + k * math.pi / 2), y + 0.21 * math.sin(a + k * math.pi / 2)) for k in range(4)])
        self.schwelle = zufall.uniform(0.0, max(0.01, self.tiefe - 0.04)) if zufall.random() < 0.5 else None
        self.strecken = np.array(strecken, dtype=float)
        punkte = np.vstack([np.linspace(s[:2], s[2:], max(2, int(math.dist(s[:2], s[2:]) / 0.005))) for s in self.strecken])
        self.wand = punkte[(np.abs(punkte[:, 0]) < 1.6) & (np.abs(punkte[:, 1]) < 0.9)]
        self.karte = np.array([(x, seite * (self.halb + y)) for seite in (-1, 1) for x in np.arange(0.02, self.tiefe, 0.05)
                               for y in np.arange(0.02, 0.35, 0.05)])

    def strahl(self, auge, winkel, weit):
        """Entfernungen vom Auge aus, wie ``Wohnung.strahl`` in wegprobe.py."""
        richtung = np.stack([np.cos(winkel), np.sin(winkel)], axis=1)
        a, e = self.strecken[:, :2] - np.asarray(auge), self.strecken[:, 2:] - self.strecken[:, :2]
        nenner = richtung[:, None, 0] * e[None, :, 1] - richtung[:, None, 1] * e[None, :, 0]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (a[None, :, 0] * e[None, :, 1] - a[None, :, 1] * e[None, :, 0]) / nenner
            u = (a[None, :, 0] * richtung[:, None, 1] - a[None, :, 1] * richtung[:, None, 0]) / nenner
        return np.where((t > 0.01) & (u >= 0.0) & (u <= 1.0), t, weit).min(axis=1)


def durchfahrt(tuer, zufall, laser):
    """Fährt von 1,55 m vor der Wand hindurch. laser: eine ``Wohnung`` (wegprobe.py), die mit ``strahl`` der Tür sieht."""

    laser.strahl = tuer.strahl
    regel = DoorPath(tuer.karte, 0.025, GRENZEN)
    regel.set_path(resample([(-1.65, 0.0), (2.0, 0.0)], 0.05))
    x, y, g = -1.55, zufall.uniform(-0.03, 0.03), math.radians(zufall.uniform(-3.0, 3.0))
    ausgabe, weg, wartet, gerichtet = dict(an=False, wand=9.0, klinke=9.0), None, 0, False
    for k in range(140):
        if k % 2 == 0:
            c, s = math.cos(g), math.sin(g)
            punkte = laser.scan(x, y, g, zufall) @ np.array([[c, s], [-s, c]]) + (x, y)
            regel.look((x, y), punkte)
            gesehen = tuer.klinke + zufall.normal(0.0, 0.004, tuer.klinke.shape)
            gesehen = gesehen[zufall.random(len(gesehen)) < 0.5]
            if len(gesehen) and zufall.random() > 0.2:                          # einer von fünf Blicken des L2 zeigt sie nicht
                regel.look_beside((x, y, g), gesehen, punkte)
            weg = regel.result((x, y, g), punkte)
        if regel.waiting:
            wartet += 1
            if wartet > 16:
                break
            continue
        wartet = 0
        voraus = weg[int(np.hypot(weg[:, 0] - x, weg[:, 1] - y).argmin()):]
        lang = np.r_[0.0, np.cumsum(np.hypot(*np.diff(voraus, axis=0).T))]
        zx, zy = np.interp(VORAUS, lang, voraus[:, 0]) - x, np.interp(VORAUS, lang, voraus[:, 1]) - y
        dreht = 2.0 * (math.cos(g) * zy - math.sin(g) * zx) / max(0.05, math.hypot(zx, zy)) ** 2 * SCHRITT
        dreht = max(-math.radians(3.0), min(math.radians(3.0), dreht))
        x, y, g = x + SCHRITT * math.cos(g + dreht / 2), y + SCHRITT * math.sin(g + dreht / 2), g + dreht
        if tuer.schwelle is not None and not gerichtet and x > tuer.schwelle + 0.19:
            gerichtet, g = True, 0.0 if abs(g) < math.radians(12.0) else g      # ihre Kante richtet ihn quer zu sich aus
        lage = np.array([[x, y, g, 0.0]])
        for was, dinge in (("wand", tuer.wand), ("klinke", tuer.klinke)):
            ausgabe[was] = min(ausgabe[was], room_along(lage, dinge, GRENZEN.arms, GRENZEN.half_width, GRENZEN.hands and was == "wand"))
        if x > 0.98:
            ausgabe["an"] = True
            break
    return dict(ausgabe, bei=round(x, 2), wartet=regel.waiting, blatt=round(tuer.winkel, 1), zarge=round(tuer.tiefe, 2),
                richtung=tuer.richtung, schwelle=tuer.schwelle is not None)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--tueren", type=int, default=20)
    a.add_argument("--breite", type=float, default=0.68, help="lichte Weite in Metern")
    a.add_argument("--saat", type=int, default=1)
    a.add_argument("--winkel", type=float, help="alle Türblätter so weit offen, in Grad; sonst 90 mit 5 Grad Streuung")
    a.add_argument("--tragen", action="store_true", help="vor jedem Arm eine Hand mit Gegenstand (carrying_hands in geometry.yaml)")
    args = a.parse_args()
    global GRENZEN
    GRENZEN = Limits(hands=args.tragen)
    from wegprobe import Wohnung
    ergebnisse = []
    for i in range(args.tueren):
        zufall = np.random.default_rng(1000 * args.saat + i)
        r = durchfahrt(Tuer(zufall, args.breite, args.winkel), zufall, Wohnung.__new__(Wohnung))
        frei = r["an"] and min(r["wand"], r["klinke"]) > 0.0
        ergebnisse.append(dict(r, frei=frei))
        if not frei:
            print(json.dumps(dict(r, tuer=i), ensure_ascii=False), flush=True)
    eng = [100 * r["wand"] for r in ergebnisse if r["frei"]]
    print(f"{sum(r['frei'] for r in ergebnisse)} von {len(ergebnisse)} Türen frei durchfahren, "
          f"{sum(min(r['wand'], r['klinke']) <= 0.0 for r in ergebnisse)} berührt, Rest wartet; "
          f"engster Abstand zur Wand {min(eng, default=0.0):.1f} cm, in der Mitte {np.median(eng or [0.0]):.1f} cm")


if __name__ == "__main__":
    main()
