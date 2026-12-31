#!/usr/bin/env python3
"""Wie weit dreht eine Schwelle HomeMY, ohne dass seine Räder es merken? NUR SIMULATION.

    python3 tools/fahrsimulation/schwelle.py [--rollen 30,16] [--hoehe 5] [--tempo 0.05]

Er rollt schräg auf eine scharfe Kante zu. Die Antriebsräder kommen hinüber. Von den beiden Lenkrollen ist eine zuerst da, und dort
entscheidet sich, ob sie klettert oder ihn dreht. Verglichen wird: geradeaus weiter, weiter von der Geraden weg lenken, und so
lenken, wie er es tut, seit er Kanten spürt: sich zur Kante gerade stellen.

--rollen  Durchmesser des Rads und Nachlauf der Lenkrollen, mm; ohne Angabe die von HomeMY
--hoehe   der Schwelle, mm
--tempo   m/s
Ergebnis und Entscheidung: docs/decisions/2026-12-30-the-wheels-feel-the-threshold.md
"""
import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src" / "homemy_simulation"))
from homemy_simulation import mujoco_world                                      # noqa: E402

SIM = REPO / "src" / "homemy_simulation"
GEOMETRIE = REPO / "src" / "homemy_description" / "config" / "geometry.yaml"
KANTE = 1.60                                    # m: dort beginnt die Schwelle, 15 cm tief, quer durch das leere Wohnzimmer
ROLLEN = 0.2406, 0.17                           # m hinter der Achse und neben der Mitte
SPUR = 0.3994                                   # m zwischen den Antriebsrädern
NACH_JEDEM = 1.3                                # s: so oft entscheidet die Navigation neu


def lenken(art, schief):
    """Krümmung, 1/m."""
    if art == "gerade stellen":
        return -max(-3.0, min(3.0, schief / math.radians(7.0)))
    return math.copysign(1.0, schief) if art == "weiter weg" else 0.0


def fahre(ordner, art, grad, tempo, schritt=0.01):
    """(unbemerkt gedreht, Grad; so weit laufen die Räder voraus, cm; kommt er hinüber)"""
    schief = math.radians(grad)
    welt = mujoco_world.load(str(ordner / "wohnung.json"), str(GEOMETRIE), str(ordner / "gewicht.yaml"),
                             start=[KANTE - 0.35, 2.15 - 0.35 * math.tan(schief), schief])
    anfang, raeder, gedreht, vorher, kruemmung, hinten = welt.pose.copy(), np.array(welt.wheel_angles), 0.0, schief, 0.0, [0.0]
    for k in range(round(1.2 / tempo / schritt)):
        x, _, yaw = welt.pose
        hinten = [x - ROLLEN[0] * math.cos(yaw) - seite * ROLLEN[1] * math.sin(yaw) for seite in (1, -1)]
        if min(hinten) > KANTE + 0.35:
            break
        if k % round(NACH_JEDEM / schritt) == 0:
            kruemmung = lenken(art, yaw) if any(KANTE - 0.05 < h < KANTE + 0.19 for h in hinten) else 0.0
        welt.integrate_span((tempo, tempo * kruemmung), schritt)
        gedreht += math.remainder(welt.pose[2] - vorher, 2 * math.pi)
        vorher = welt.pose[2]
    links, rechts = np.array(welt.wheel_angles) - raeder
    return (math.degrees(gedreht - (rechts - links) / SPUR), 100 * ((links + rechts) / 2 - float(np.linalg.norm(welt.pose[:2] - anfang[:2]))),
            min(hinten) > KANTE + 0.20)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rollen", default="")
    p.add_argument("--hoehe", type=float, default=5.0)
    p.add_argument("--tempo", type=float, default=0.05)
    wahl = p.parse_args()
    wohnung = json.loads((SIM / "worlds" / "zuhause_2.json").read_text(encoding="utf-8"))
    wohnung["bodies"] = []
    wohnung["floor_patches"] = [dict(name="Schwelle", box=[KANTE, KANTE + 0.15, 0.1, 4.2], height=wahl.hoehe / 1000, farbe="#888888")]
    gewicht = yaml.safe_load((SIM / "config" / "mass_model.yaml").read_text(encoding="utf-8"))
    if wahl.rollen:
        gewicht["casters_mm"] = [float(wert) for wert in wahl.rollen.split(",")]
    arten = ("geradeaus", "weiter weg", "gerade stellen")
    print(f"Lenkrollen {gewicht['casters_mm'][0]:.0f} mm mit {gewicht['casters_mm'][1]:.0f} mm Nachlauf, Schwelle {wahl.hoehe:.0f} mm, {wahl.tempo} m/s. "
          "Unbemerkt gedreht, Räder voraus:")
    print("  schräg" + "".join(f"{art:>20}" for art in arten))
    with tempfile.TemporaryDirectory() as ordner:
        ordner = Path(ordner)
        (ordner / "wohnung.json").write_text(json.dumps(wohnung), encoding="utf-8")
        (ordner / "gewicht.yaml").write_text(yaml.safe_dump(gewicht), encoding="utf-8")
        for grad in (5, 10, 15, 20, 30):
            zeilen = [fahre(ordner, art, grad, wahl.tempo) for art in arten]
            print(f"{grad:7d}°" + "".join(f"{f'{abs(dreht):.0f}°, {weit:.0f} cm' if drueber else 'klemmt':>20}" for dreht, weit, drueber in zeilen), flush=True)


if __name__ == "__main__":
    main()
