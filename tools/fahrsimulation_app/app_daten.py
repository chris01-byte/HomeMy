"""Schreibt die Wohnung für die App: dieselben Quader, die auch die Simulation benutzt.

Aufruf: python3 app_daten.py <worlds/zuhause_1.json> <ausgabe.json>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "homemy_simulation"))
from homemy_simulation.home import Home  # noqa: E402

home = Home.from_file(sys.argv[1])
rooms = home.data["rooms"]
Path(sys.argv[2]).write_text(json.dumps({
    "name": home.name, "start": home.start,
    "raeume": [{"titel": r["titel"], "box": r["box"], "boden": r["boden"]} for r in rooms.values()],
    "tueren": [{"name": name, "box": box} for name, box, _ in home.doors],
    "teile": [{"name": p.name, "art": p.kind, "farbe": p.colour, "kisten": [[round(v, 4) for v in b] for b in p.boxes]} for p in home.parts],
}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
