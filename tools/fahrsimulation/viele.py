#!/usr/bin/env python3
"""Fährt durch viele erfundene Wohnungen und vergleicht: mit hängenden Armen und mit Gegenständen in den Händen. NUR RECHNUNG.

    python3 tools/fahrsimulation/viele.py --saat 1 --anzahl 40 --je 3

Jede Wohnung kommt aus erfinden.py, jede Fahrt rechnet wegprobe.py: der echte Planer, die echte Türregel, die echte Schutzregel.
Beide Arten fahren dieselben Wege mit demselben Zufall. Etwa 20 s je Wohnung auf vier Kernen. --optionen reicht weitere Angaben
an wegprobe.py durch, zum Beispiel "--schuhe 3" oder "--rutschen 1,1".
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import erfinden

HIER = Path(__file__).resolve().parent
ARTEN = {"hängend": [], "tragend": ["--tragen"]}


def eine(ordner, saat, platz, art, je, optionen, zufall=0):
    """Die Fahrten einer Art in einer Wohnung; platz (0 bis 3) hält gleichzeitige Rechnungen auseinander. zufall: eine andere Zahl, andere Fahrten."""
    beginn = time.time()
    lauf = subprocess.run([sys.executable, str(HIER / "wegprobe.py"), str(ordner / f"erfunden_{saat}.json"), "--teil", str(platz), "--fahrten", str(je),
                           "--saat", str(saat + 1000 * zufall), "--sekunden", "240", *ARTEN[art], *optionen], capture_output=True, text=True,
                          env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1"))
    fahrten = [dict(json.loads(z[1:]), saat=saat, art=art) for z in lauf.stdout.splitlines() if z.startswith("#")]
    if lauf.returncode or not fahrten:
        print(f"erfunden_{saat} {art}: {(lauf.stdout + lauf.stderr)[-400:]}", flush=True)
    print(f"  erfunden_{saat} {art}: {sum(f['an'] for f in fahrten)} von {len(fahrten)} an, {time.time() - beginn:.0f} s gerechnet", flush=True)
    return fahrten


def zeile(name, f):
    abstand = [x["abstand"] for x in f]
    halte = sum(x["halte"].get("Freigabe mal", 0) for x in f)
    return (f"{name:26s} {sum(x['an'] for x in f):4d} von {len(f):4d} an, {sum(x['an'] and x['anlaeufe'] == 1 for x in f):4d} im ersten Anlauf, "
            f"{sum(a <= 0.05 for a in abstand):2d} mit Berührung, kleinster Abstand {min(abstand):4.1f} cm, Median {np.median(abstand):4.1f} cm, "
            f"{np.median([x['dauer'] for x in f]):4.0f} s, Freigabe hielt {halte:.0f}-mal")


def main():
    lesen = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lesen.add_argument("--saat", type=int, default=1)
    lesen.add_argument("--anzahl", type=int, default=12)
    lesen.add_argument("--je", type=int, default=3, help="Fahrten je Wohnung und Art")
    lesen.add_argument("--kerne", type=int, default=4)
    lesen.add_argument("--arten", default=",".join(ARTEN))
    lesen.add_argument("--optionen", default="", help='für wegprobe.py, zum Beispiel "--schuhe 3"')
    lesen.add_argument("--zufall", type=int, default=0, help="dieselben Wohnungen, aber andere Wege, andere Messfehler: Mit derselben Zahl rechnet GitHub immer "
                       "dieselben Fahrten, und viele Läufe waren eine einzige Stichprobe (1.1.2027)")
    lesen.add_argument("--ergebnis", help="alle Fahrten als JSON hierhin")
    lesen.add_argument("--streng", action="store_true", help="Fehler melden, wenn er etwas berührt oder weniger als neun von zehn Fahrten ankommen")
    wahl = lesen.parse_args()
    alle, ohne = [], []                                         # ohne: nicht gerechnet, auch nicht beim zweiten Versuch
    with tempfile.TemporaryDirectory(prefix="erfunden-") as ordner:
        ordner, weiten = Path(ordner), {}
        for saat in range(wahl.saat, wahl.saat + wahl.anzahl):
            w = erfinden.wohnung(saat)
            (ordner / f"erfunden_{saat}.json").write_text(json.dumps(w), encoding="utf-8")
            weiten[saat] = {raum: t["box"][1] - t["box"][0] - 0.03 for raum, t in zip(list(w["rooms"])[1:], w["doors"])}

        def strang(platz):
            for saat in range(wahl.saat + platz, wahl.saat + wahl.anzahl, wahl.kerne):
                for art in wahl.arten.split(","):
                    angaben = ordner, saat, platz, art, wahl.je, shlex.split(wahl.optionen), wahl.zufall
                    fahrten = eine(*angaben) or eine(*angaben)
                    alle.extend(fahrten)
                    if not fahrten:
                        ohne.append(f"erfunden_{saat} {art}")

        with ThreadPoolExecutor(wahl.kerne) as becken:
            list(becken.map(strang, range(wahl.kerne)))
    for f in alle:
        f["engste_cm"] = round(100 * min([weiten[f["saat"]][r] for r in (f["von"], f["nach"]) if r in weiten[f["saat"]]] or [9.0]))
    if wahl.ergebnis:
        Path(wahl.ergebnis).write_text(json.dumps(alle, ensure_ascii=False), encoding="utf-8")
    schlecht = []
    print(f"{wahl.anzahl} erfundene Wohnungen, Saat {wahl.saat} bis {wahl.saat + wahl.anzahl - 1}, Zufall {wahl.zufall}")
    for art in wahl.arten.split(","):
        meine = [f for f in alle if f["art"] == art]
        if not meine or any(f["abstand"] <= 0.05 for f in meine) or sum(f["an"] for f in meine) < 0.9 * len(meine):
            schlecht.append(art)
        if not meine:
            continue
        print(zeile(art, meine))
        for unter, bis, name in ((0, 70, "68 cm"), (70, 77, "71 bis 76 cm"), (77, 900, "ab 78 cm")):
            if teil := [f for f in meine if unter <= f["engste_cm"] < bis]:
                print(zeile(f"   engste Tür {name}", teil))
        for f in meine:
            if not f["an"] or f["abstand"] <= 0.05:
                print(f"   erfunden_{f['saat']} {f['von']} -> {f['nach']}: {'angekommen' if f['an'] else 'nicht angekommen'}, kleinster Abstand {f['abstand']} cm, Türen {f['engste_cm']} cm, {f['klemmen'][:4]}")
    if ohne:                                                    # sonst fehlten fünf Wohnungen, und niemand merkte es (GitHub, 01.01.2027)
        sys.exit("nicht gerechnet: " + ", ".join(sorted(ohne)))
    if wahl.streng and schlecht:
        sys.exit("nicht gut genug: " + ", ".join(schlecht))


if __name__ == "__main__":
    main()
