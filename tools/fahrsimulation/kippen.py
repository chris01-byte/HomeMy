#!/usr/bin/env python3
"""Fällt HomeMY nach vorn, wenn seine Räder in der Fahrt auf einen Schlag stehen? NUR SIMULATION.

    python3 tools/fahrsimulation/kippen.py [--kg 35] [--stuetze 12] [--akku-zurueck 0]

So halten sie bei jedem Stromausfall der Motoren und beim Not-Halt, denn das Getriebe hemmt sich selbst. Die Räder sitzen vorn, vor
ihnen stützt nichts. Entscheidend ist, wie stark beide Arme samt Last nach vorn ziehen: Gewicht mal Weg nach vorn, ab der
Robotermitte, in kg·m. Die Gewichte stehen in src/homemy_simulation/config/mass_model.yaml und sind geschätzt.

--stuetze       mm über dem Boden, so hoch endet eine Stütze vorn unter der Bodenplatte, 18 cm vor der Mitte und 20 cm breit; 0: keine.
                Nur zum Vergleich: HomeMY bekommt vorerst keine
--akku-zurueck  cm, um die Akku und PC weiter hinten sitzen als geplant
Ergebnis und Entscheidung: docs/decisions/2026-12-27-arms-rule-against-falling.md
"""
import argparse
import copy
import math
import sys
from pathlib import Path

import mujoco
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src" / "homemy_simulation"))
from homemy_simulation import mujoco_world                                      # noqa: E402
from homemy_simulation.home import Home                                         # noqa: E402

SCHULTER, ARM, LAST = 0.9, 2.5, 0.85            # kg je Seite: was am Turm bleibt, Arm ab J1 (gewogen), größte Last
HOCH = 1.05                                     # m, so hoch gehalten
GEFALLEN = 45.0                                 # Grad


def gewichte(tabelle, zug, kg, zurueck):
    """Die Gewichtstabelle, aber beide Arme samt Last ziehen zusammen mit ``zug`` kg·m nach vorn. None: Sie hängen, ohne Last."""
    teile = [dict(teil, kg=teil["kg"] * kg / sum(t["kg"] for t in tabelle["parts"])) for teil in tabelle["parts"]]
    for teil in teile:
        if teil["name"] in ("Akku", "Linux-PC"):
            teil["at"] = [teil["at"][0] - zurueck, *teil["at"][1:]]
    if zug is not None:
        vorn = zug / (2 * (ARM + LAST))
        teile = [t for t in teile if not t["name"].startswith("Arm ")]
        teile += [{"name": "Arm", "kg": m, "at": [x, seite * 0.25, HOCH]} for seite in (1, -1) for m, x in ((SCHULTER, 0.0), (ARM + LAST, vorn))]
    return dict(copy.deepcopy(tabelle), parts=teile, total_kg=sum(t["kg"] for t in teile))


def gerechnet(modell, achse):
    """(m, um die der Schwerpunkt hinter der Radachse liegt; m/s, ab denen er über die Räder fällt). Vorsichtig: ohne Bodenplatte."""
    kg, mitte, traegheit = mujoco_world.mass_properties(modell)
    dahinter, hoch = achse - mitte[0], mitte[2]
    if dahinter <= 0.0:
        return dahinter, 0.0
    um_die_achse = traegheit[1, 1] + kg * (hoch ** 2 + dahinter ** 2)
    return dahinter, math.sqrt(2 * 9.81 * (math.hypot(hoch, dahinter) - hoch) * um_die_achse / (kg * hoch ** 2))


def halt(home, geometrie, modell, tempo):
    """Grad, um die er nickt, und um die er danach vorn überhängt. Die Räder stehen nach rund 5 ms und bleiben stehen."""
    welt = mujoco_world.HomeWorld3D(home, geometrie, modell, start=(2.4, 2.34, 0.0))
    welt.model.actuator_forcerange[:] *= 10.0
    for _ in range(60):
        welt.integrate_span((tempo, 0.0), 0.02)
    vorher, steht, groesste = welt.tilt[0], welt.data.qpos[welt.wheel_q].copy(), -math.inf
    for _ in range(1250):
        welt.data.ctrl[:] = steht
        mujoco.mj_step(welt.model, welt.data, 2)
        groesste = max(groesste, welt.tilt[0])
        if math.degrees(groesste) > GEFALLEN:
            return math.inf, math.inf
    return math.degrees(groesste - vorher), math.degrees(welt.tilt[0] - vorher)


def main():
    lesen = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lesen.add_argument("--kg", type=float, default=35.0, help="Gewicht des Roboters mit Armen, ohne Last")
    lesen.add_argument("--stuetze", type=float, default=0.0)
    lesen.add_argument("--akku-zurueck", type=float, default=0.0)
    wahl = lesen.parse_args()
    quelle = REPO / "src"
    geometrie = yaml.safe_load((quelle / "homemy_description" / "config" / "geometry.yaml").read_text())
    tabelle = yaml.safe_load((quelle / "homemy_simulation" / "config" / "mass_model.yaml").read_text())
    home = Home.from_file(str(quelle / "homemy_simulation" / "worlds" / "zuhause_2.json"))
    if wahl.stuetze:
        mujoco_world.SLICES += ((wahl.stuetze / 1000, 0.038, 0.006, 0.100, 0.0, 0.182),)
    print(f"{'Arme ziehen nach vorn':24s}{'Schwerpunkt':>16s}{'fällt gerechnet ab':>20s}   Halt aus 0,12 / 0,20 / 0,30 m/s")
    for zug in (None, 1.0, 1.5, 2.0, 2.4):
        modell = gewichte(tabelle, zug, wahl.kg, wahl.akku_zurueck / 100)
        dahinter, grenze = gerechnet(modell, geometrie["design_to_base_link_x"])
        halte = [halt(home, geometrie, modell, tempo) for tempo in (0.12, 0.20, 0.30)]
        worte = ["fällt" if nickt == math.inf else f"nickt {nickt:.0f}°" + (f", lehnt {bleibt:.0f}°" if bleibt > 2.5 else "") for nickt, bleibt in halte]
        print(f"{'hängen, ohne Last' if zug is None else f'{zug:.1f} kg·m':24s}{100 * dahinter:10.1f} cm dahinter{grenze:14.2f} m/s   {' / '.join(worte)}")


if __name__ == "__main__":
    main()
