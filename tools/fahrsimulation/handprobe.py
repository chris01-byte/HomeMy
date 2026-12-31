"""Streift die nachgebildete Person etwas, wenn sie HomeMY mit dem Controller durch eine enge Tür fährt?

Von Hand schützt HomeMY nichts (Entscheidung vom 23.12.2026). Auf GitHub streifte sie beim Kartieren und bei „Von Hand fahren“ in 4 von 100
langen Fahrten einen Pfosten oder ein Türblatt, und die Fahrt war rot, ohne dass HomeMY etwas dafür konnte. Hier fährt sie dieselben Linien
(``mapping_route_thorough`` der Wohnung) durch jede enge Tür, oft und schnell: die Wohnung mit Physik, die Rampen der Motoren, der Antrieb im
Takt von 0,1 s, ohne ROS. Etwa 4 s je Durchfahrt.

    python3 handprobe.py zuhause_2 --anzahl 50
"""

import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np

ORT = Path(__file__).resolve().parents[2] / "src"
sys.path[:0] = [str(ORT / "homemy_simulation")]

from homemy_simulation import mujoco_world  # noqa: E402
from homemy_simulation.ess23_sim import Ess23Motor  # noqa: E402
from homemy_simulation.sim_controller_node import load_follower  # noqa: E402

WELTEN = ORT / "homemy_simulation" / "worlds"
EIGENE = str(ORT / "homemy_description" / "config" / "geometry.yaml"), str(ORT / "homemy_simulation" / "config" / "mass_model.yaml")
RADIUS, HALB, GETRIEBE = 0.0762, 0.3994 / 2, 10
TEMPO, DREHEN = 0.12, 0.4                   # m/s und rad/s am Steuerkreuz
ENG, DAVOR = 0.75, 1.0                      # m: so schmal ist eine enge Tür, und so weit vor und hinter ihr fährt sie die Linie


def durchfahrten(welt):
    """(Tür, Richtung, Stück der Kartierlinie) für jedes Mal, dass die Linie durch eine enge Tür führt."""

    punkte = np.array(welt["mapping_route_thorough"]["waypoints"], dtype=float)
    weg, fein, gefunden = np.r_[0.0, np.cumsum(np.hypot(*np.diff(punkte, axis=0).T))], [], []
    fein = np.stack([np.interp(np.arange(0.0, weg[-1], 0.01), weg, punkte[:, k]) for k in (0, 1)], axis=1)
    for tuer in welt["doors"]:
        x0, x1, y0, y1 = tuer["box"]
        if max(x1 - x0, y1 - y0) >= ENG:
            continue
        drin = (fein[:, 0] > x0) & (fein[:, 0] < x1) & (fein[:, 1] > y0) & (fein[:, 1] < y1)
        for i in np.flatnonzero(drin[1:] & ~drin[:-1]) + 1:
            a, b = max(0, i - round(100 * DAVOR)), min(len(fein) - 1, i + round(100 * DAVOR))
            quer = fein[b] - fein[a]
            gefunden.append((tuer["name"], "nach " + ("rechts" if quer[0] > 0 else "links") if abs(quer[0]) > abs(quer[1]) else
                             "nach " + ("oben" if quer[1] > 0 else "unten"), fein[a:b + 1:5]))
    return gefunden


def fahren(world, datei, linie, zufall):
    """Eine Durchfahrt: (berührt, kleinster Abstand in cm, wie oft sie zurücksetzte)."""

    richtung = math.atan2(*(linie[3] - linie[0])[::-1])
    world.collision, world.touched = False, ""
    world.place((linie[0][0] + zufall.uniform(-0.03, 0.03), linie[0][1] + zufall.uniform(-0.03, 0.03), richtung + zufall.uniform(-0.15, 0.15)))
    person = load_follower(datei, dict(waypoints=linie.tolist(), person=dict(line=True)))
    motoren = [Ess23Motor(1, running=True), Ess23Motor(2, running=True)]
    t, blick, takt = 0.0, zufall.uniform(0.0, 0.05), zufall.uniform(0.0, 0.1)
    alter, unterwegs = zufall.uniform(0.02, 0.06), zufall.uniform(0.01, 0.04)           # s: der Blick auf den Roboter, der Druck auf dem Weg zu ihm
    lagen, druck, gilt = [], [], (0.0, 0.0)
    while t < 120.0 and not person.done and not world.collision:
        lagen = [*lagen, (t, tuple(world.pose))][-10:]
        if t >= blick:
            blick += 0.05 if zufall.random() > 0.02 else 0.1
            gesehen = next((lage for wann, lage in reversed(lagen) if wann <= t - alter), lagen[0][1])
            druck.append((t + unterwegs, person.press(gesehen, world.clearance()[0])))
        while druck and druck[0][0] <= t:
            gilt = druck.pop(0)[1]
        if t >= takt:
            takt += 0.1
            for motor, tempo in zip(motoren, (TEMPO * gilt[1] - DREHEN * gilt[0] * HALB, TEMPO * gilt[1] + DREHEN * gilt[0] * HALB)):
                drehzahl = float(round(tempo / (2 * math.pi * RADIUS) * 60 * GETRIEBE))
                motor._pending.append((t, drehzahl, drehzahl == 0.0))
        links, rechts = (motor.advance(t) / GETRIEBE / 60 * 2 * math.pi * RADIUS for motor in motoren)
        world.integrate_span(((links + rechts) / 2, (rechts - links) / (2 * HALB)), 0.01)
        t += 0.01
    return world.touched if world.collision else "" if person.done else "nicht angekommen", 100 * world.minimum_clearance, len(person.tried)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("wohnung", help="zuhause_2 oder die Datei einer Wohnung mit mapping_route_thorough")
    p.add_argument("--anzahl", type=int, default=25, help="Durchfahrten je Tür und Richtung")
    p.add_argument("--saat", type=int, default=1)
    args = p.parse_args()
    datei = args.wohnung if args.wohnung.endswith(".json") else str(WELTEN / f"{args.wohnung}.json")
    welt = json.loads(Path(datei).read_text(encoding="utf-8"))
    world, zufall, gestreift, alle = mujoco_world.load(datei, *EIGENE), random.Random(args.saat), 0, 0
    for tuer, wohin, linie in durchfahrten(welt):
        beginn, ergebnis = time.monotonic(), [fahren(world, datei, linie, zufall) for _ in range(args.anzahl)]
        schlecht, luft = [e[0] for e in ergebnis if e[0]], sorted(e[1] for e in ergebnis)
        gestreift, alle = gestreift + len(schlecht), alle + len(ergebnis)
        print(f"{tuer:20} {wohin:12} {len(schlecht):3} von {len(ergebnis)} gestreift, Luft mindestens {luft[0]:.1f} cm, in der Mitte {luft[len(luft) // 2]:.1f} cm, "
              f"{sum(e[2] for e in ergebnis)}-mal zurückgesetzt, {time.monotonic() - beginn:.0f} s  {', '.join(sorted(set(schlecht)))}", flush=True)
    print(f"Zusammen {gestreift} von {alle} gestreift.")
    return 1 if gestreift > 0.03 * alle else 0


if __name__ == "__main__":
    sys.exit(main())
