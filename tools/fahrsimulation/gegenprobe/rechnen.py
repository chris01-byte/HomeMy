#!/usr/bin/env python3
"""Rechenfahrten durch einen Prüfsatz: viele Fahrten in Minuten, aber nur ein Modell (../wegprobe.py).

    python3 rechnen.py satz_a --je 12 [--nur w1_1,w1_2] [--ergebnis alle.json]

Die Rechnung kennt nur eine Karte, die zur Wohnung passt: Was nach dem Einrichten verschoben wurde, prüft erst die ganze Software
(fahren.py). Hier zeigt sich, ob schräge und runde Möbel, enge Stellen und fremde Grundrisse überhaupt gehen.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HIER = Path(__file__).resolve().parent
ARTEN = {"haengend": [], "tragend": ["--tragen"]}


def eine(ordner, d, platz, art, je):
    weiten = d["abstand_cm"][art]
    welt = dict(d["jetzt"], mapping_route=[])
    # Die Rechnung beginnt damit, dass der Planer von Raum 1 nach Raum 2 einen Weg nennt. Also stehen zwei verbundene vorn.
    paar = max(weiten, key=weiten.get).split(">")
    welt["rooms"] = {**{n: welt["rooms"][n] for n in paar}, **welt["rooms"]}
    datei = Path(ordner) / f"{d['kennung']}_{art}.json"
    datei.write_text(json.dumps(welt), encoding="utf-8")
    lauf = subprocess.run([sys.executable, str(HIER.parent / "wegprobe.py"), str(datei), "--teil", str(platz), "--fahrten", str(je), "--saat", "1",
                           "--sekunden", "200", *ARTEN[art]], capture_output=True, text=True, env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1"))
    aus = [dict(json.loads(z[1:]), kennung=d["kennung"], stufe=d["stufe"], art=art) for z in lauf.stdout.splitlines() if z.startswith("#")]
    for f in aus:
        f["moeglich_cm"] = weiten[f"{f['von']}>{f['nach']}"]
    frei = [f for f in aus if f["moeglich_cm"] >= 3]
    print(f"  {d['kennung']} {d['stufe']:7s} {art:8s}: {sum(f['an'] for f in frei)} von {len(frei)} freien an, {sum(f['abstand'] <= 0.05 for f in aus)} Berührungen"
          + (f"; {(lauf.stdout + lauf.stderr)[-200:]}" if lauf.returncode or not aus else ""), flush=True)
    for f in frei:
        if not f["an"] or f["abstand"] <= 0.05:
            print(f"      {f['von']} -> {f['nach']}: {f['anlaeufe']} Anläufe, {f['dauer']} s, näher als {f['abstand']} cm war er nirgends, "
                  + ", ".join(f"{k} {v:g}" for k, v in f["halte"].items() if v), flush=True)
    return aus


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("satz")
    p.add_argument("--je", type=int, default=12)
    p.add_argument("--nur", default="")
    p.add_argument("--kerne", type=int, default=4)
    p.add_argument("--ergebnis")
    wahl = p.parse_args()
    dateien = [d for d in sorted(Path(wahl.satz).glob("*.json")) if not wahl.nur or d.stem in wahl.nur.split(",")]
    alle = []
    with tempfile.TemporaryDirectory(prefix="gegenprobe-") as ordner, ThreadPoolExecutor(wahl.kerne) as becken:
        def strang(platz):                                      # gleichzeitige Rechnungen brauchen eigene ROS-Bereiche
            for datei in dateien[platz::wahl.kerne]:
                for art in ARTEN:
                    alle.extend(eine(ordner, json.loads(datei.read_text(encoding="utf-8")), platz, art, wahl.je))
        list(becken.map(strang, range(wahl.kerne)))
    if wahl.ergebnis:
        Path(wahl.ergebnis).write_text(json.dumps(alle, ensure_ascii=False), encoding="utf-8")
    for art in ARTEN:
        for name, von, bis in (("frei, ab 3 cm", 3, 99), ("knapp, 1 bis 3 cm", 1, 3), ("sonst", 0, 1)):
            if teil := [f for f in alle if f["art"] == art and von <= f["moeglich_cm"] < bis]:
                print(f"{art:9s} {name:20s} {sum(f['an'] for f in teil):4d} von {len(teil):4d} an, {sum(f['abstand'] <= 0.05 for f in teil)} mit Berührung")


if __name__ == "__main__":
    main()
