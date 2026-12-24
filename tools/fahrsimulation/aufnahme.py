"""Eine Aufnahme durch die Ausgabe eines GitHub-Laufs schicken. Den Speicher der Artefakte erreicht nicht jede Umgebung.

  python3 aufnahme.py ausgeben <aufnahme.json>
  gh api repos/<Besitzer>/<Repository>/actions/jobs/<Nummer>/logs | python3 aufnahme.py lesen <Ordner>

Beim Ausgeben wird sie kleiner: weniger Bilder der Laser und gröbere Wolken des L2, bei langen Fahrten mehr als bei kurzen.
"""
import base64
import gzip
import json
import re
import sys
from pathlib import Path

import numpy as np

ZEILE = "Aufnahme: "
BREITE = 3000


def zahlen(text, art, spalten):
    return np.frombuffer(base64.b64decode(text), art).reshape(-1, spalten)


def text(felder):
    return base64.b64encode(np.concatenate(felder).tobytes()).decode() if felder else ""


def mit_abstand(zeiten, pause):
    """Welche davon bleiben, wenn zwischen zweien wenigstens so viele Sekunden liegen sollen."""
    aus, letzte = [], -pause
    for i, t in enumerate(zeiten):
        if t - letzte >= pause:
            aus.append(i)
            letzte = t
    return aus


def kleiner(daten):
    lang = min(1.0, daten["dauer"] / 600.0)
    scans = daten["scans"]
    if scans["t"]:
        bild = zahlen(scans["mm"], "<u2", scans["n"])
        bleibt = mit_abstand(scans["t"], 0.2 + 0.3 * lang)
        scans.update(t=[scans["t"][i] for i in bleibt], mm=text([bild[i] for i in bleibt]))
    if "l2" in daten:
        wolken, punkte = daten["l2"], zahlen(daten["l2"]["p"], "<i2", 3)
        ab, wuerfel = np.cumsum([0, *wolken["n"]]), round(90 + 30 * lang)         # mm
        bleibt = mit_abstand(wolken["t"], 0.9 + 1.7 * lang)
        neu = [p[np.unique(p // wuerfel, axis=0, return_index=True)[1]] for p in (punkte[ab[i]:ab[i + 1]] for i in bleibt)]
        wolken.update(t=[wolken["t"][i] for i in bleibt], n=[len(p) for p in neu], p=text(neu))
    daten["logs"] = [z for z in daten["logs"] if not z[3].endswith("Aborting handle.")]
    return daten


def ausgeben(datei):
    daten = json.dumps(kleiner(json.loads(Path(datei).read_text(encoding="utf-8"))), ensure_ascii=False, separators=(",", ":"))
    gepackt = base64.b64encode(gzip.compress(daten.encode(), 9)).decode()
    print(f"{ZEILE}beginnt {Path(datei).stem} {len(gepackt)}")
    for i in range(0, len(gepackt), BREITE):
        print(ZEILE + gepackt[i:i + BREITE])
    print(f"{ZEILE}endet")


def lesen(ausgabe, ordner):
    """Schreibt jede vollständige Aufnahme aus dem Text in den Ordner."""
    name, teile = None, []
    for zeile in ausgabe:
        teil = zeile.partition(ZEILE)[2].strip()
        if anfang := re.fullmatch(r"beginnt ([\w-]+) (\d+)", teil):
            name, laenge, teile = anfang[1], int(anfang[2]), []
        elif teil == "endet" and name:
            gepackt = "".join(teile)
            if len(gepackt) != laenge:
                sys.exit(f"{name}: unvollständig, {len(gepackt)} statt {laenge} Zeichen")
            daten = json.loads(gzip.decompress(base64.b64decode(gepackt)))
            ziel = Path(ordner) / f"{name}.json"
            ziel.write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            print(f"{ziel}: {ziel.stat().st_size / 1e6:.1f} MB, {daten['dauer']:.0f} s")
            name = None
        elif teil and name and re.fullmatch(r"[A-Za-z0-9+/=]+", teil):
            teile.append(teil)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("ausgeben", "lesen"):
        sys.exit(__doc__)
    ausgeben(sys.argv[2]) if sys.argv[1] == "ausgeben" else lesen(sys.stdin, sys.argv[2])
