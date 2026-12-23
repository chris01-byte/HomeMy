"""Wie mittig fuhr der Roboter durch die Türen? Aufruf: python3 tueren.py <aufnahme.json> ...

Nennt je Durchfahrt den Versatz der Achse zur Türmitte und die Schräge, gemessen an der wahren Lage.
"""
import base64
import json
import math
import sys
from pathlib import Path

import numpy as np

WELTEN = Path(__file__).resolve().parents[2] / "src" / "homemy_simulation" / "worlds"


def durchfahrten(daten, tueren):
    f = {k: np.frombuffer(base64.b64decode(daten["spur"][k]), "<f4") for k in ("x", "y", "yaw")}
    x, y = f["x"] + 0.0906 * np.cos(f["yaw"]), f["y"] + 0.0906 * np.sin(f["yaw"])
    gefunden = []
    for t in tueren:
        x0, x1, y0, y1 = t["box"]
        quer = x1 - x0 < y1 - y0                        # die Wand läuft in y, durchgefahren wird in x
        entlang, seite = (x, y) if quer else (y, x)
        mitte, wand = ((y0 + y1) / 2, (x0 + x1) / 2) if quer else ((x0 + x1) / 2, (y0 + y1) / 2)
        wechsel = np.flatnonzero(np.diff(np.sign(entlang - wand)) != 0)
        for i in wechsel:
            if abs(seite[i] - mitte) < 0.6:
                w = f["yaw"][i] if quer else f["yaw"][i] - math.pi / 2
                schraeg = math.degrees(math.atan2(math.sin(2 * w), math.cos(2 * w)) / 2)
                gefunden.append((i * daten["takt"], t["name"], 100 * (seite[i] - mitte), schraeg))
    return sorted(gefunden)


if __name__ == "__main__":
    alle = []
    for datei in sys.argv[1:]:
        d = json.loads(Path(datei).read_text())
        g = durchfahrten(d, json.loads((WELTEN / f"{d['zuhause']}.json").read_text())["doors"])
        alle += [abs(v) for _, _, v, _ in g]
        print(d["id"] + ": " + ", ".join(f"{n} {v:+.1f} cm {s:+.0f}°" for _, n, v, s in g))
    if alle:
        print(f"{len(alle)} Durchfahrten, Versatz im Mittel {np.mean(alle):.1f} cm, größter {max(alle):.1f} cm")
