#!/usr/bin/env python3
"""Fährt eine fremde Wohnung mit der ganzen Software (ROS, Pakete und Herstellertreiber gesourct).

    python3 fahren.py <Prüfsatz>/w1_1.json --lager <Ordner> [--arten haengend,tragend]

Zuerst fährt der nachgebildete Mensch den Roboter durch die Wohnung, wie sie beim Einrichten aussah. Danach steht alles so da wie
jetzt, und die Aufträge folgen einer nach dem anderen, auch nach einem gescheiterten. Nach einer Berührung, oder wenn zweimal
hintereinander nichts mehr ging, stellt ihn jemand an den Platz zurück, an dem er nach dem Einrichten stand; das wird gezählt.
Jeder Auftrag steht danach als eine Zeile „#G {...}“ in der Ausgabe. Wie gut es war, sagt erst auswerten.py.

Der Kreisel (IMU) zählt mit, wie am fertig eingerichteten Roboter: Eine Türschwelle dreht ihn um bis zu 40 Grad, und die Räder merken es nicht.
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

FAHRT = Path(__file__).resolve().parents[1] / "fahrt.py"
IMMER = ("--fusion",)
ARTEN = {"haengend": [], "tragend": ["--traegt", "right:mug,left:bottle"]}


def starten(*argumente):
    """(Rückgabewert, letzte JSON-Zeile): Die Ausgabe läuft mit."""
    lauf = subprocess.Popen([sys.executable, str(FAHRT), *map(str, argumente)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    letzte = {}
    for zeile in lauf.stdout:
        print(zeile, end="", flush=True)
        if zeile.startswith('{"id"'):
            letzte = json.loads(zeile)
    return lauf.wait(), letzte


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("wohnung")
    p.add_argument("--lager", required=True)
    p.add_argument("--arten", default=",".join(ARTEN))
    p.add_argument("--frist", type=float, default=420.0, help="s je Auftrag, danach bricht ein Mensch ihn ab")
    p.add_argument("--startwerte", default="", help="Argumente der Startdatei für Versuche, name:=wert, mit Komma getrennt; "
                   "auch ein Wert darf ein Komma enthalten, zum Beispiel casters_mm:=50,25")
    p.add_argument("--hoechstens", type=int, default=99, help="Aufträge je Art, zum Ausprobieren")
    wahl = p.parse_args()
    d = json.loads(Path(wahl.wohnung).read_text(encoding="utf-8"))
    kennung, lager = d["kennung"], Path(wahl.lager).resolve()
    lager.mkdir(parents=True, exist_ok=True)
    for wann in ("karte", "jetzt"):
        (lager / f"{kennung}_{wann}.json").write_text(json.dumps(d[wann], ensure_ascii=False), encoding="utf-8")
    beginn = time.time()
    for anlauf in range(5):                                     # der Mensch streift von Hand auch einmal eine Klinke; er kartiert dann neu
        code, zahlen = starten("kartieren", "--zuhause", lager / f"{kennung}_karte", "--lager", lager, "--kennung", f"karte_{kennung}", "--frist", 1800, *IMMER)
        print("#K " + json.dumps(dict(kennung=kennung, anlauf=anlauf + 1, gut=code == 0, grund=zahlen.get("grund", ""), dauer=zahlen.get("dauer"),
                                      zu_spaet=zahlen.get("zu_spaet")), ensure_ascii=False), flush=True)
        if code == 0:
            break
    else:
        sys.exit("Einrichten gelang fünfmal nicht. Das sagt nichts über den Roboter allein.")
    for art in wahl.arten.split(","):
        rest, lauf, seiten = d["auftraege"][art][:wahl.hoechstens], 0, 0
        while rest and lauf < 8:
            lauf += 1
            datei = lager / f"{art}_{lauf}.jsonl"
            datei.unlink(missing_ok=True)
            code, zahlen = starten("raum", "--l2", "--zuhause", lager / f"{kennung}_jetzt", "--lager", lager, "--kennung", f"{kennung}_{art}_{lauf}",
                                   "--ziel", ",".join(rest), "--weiter", datei, "--frist", wahl.frist, *IMMER, *ARTEN[art],
                                   *(teil for wert in re.split(r",(?=\w+:=)", wahl.startwerte) if wert for teil in ("--startwert", wert)))
            zeilen = [json.loads(z) for z in datei.read_text(encoding="utf-8").splitlines()] if datei.exists() else []
            for nummer, z in enumerate(zeilen, 1):
                print("#G " + json.dumps(dict(z, kennung=kennung, stufe=d["stufe"], art=art, lauf=lauf, nummer=nummer, zu_spaet=zahlen.get("zu_spaet"),
                                              lauf_s=zahlen.get("dauer")), ensure_ascii=False), flush=True)
            seiten += not zeilen
            if seiten > 1:                                      # zweimal ging es gar nicht erst los
                print("#X " + json.dumps(dict(kennung=kennung, art=art, rest=rest, grund=zahlen.get("grund", "startet nicht")), ensure_ascii=False), flush=True)
                break
            rest = rest[len(zeilen):]
    print(f"{kennung} fertig nach {(time.time() - beginn) / 60:.0f} min", flush=True)


if __name__ == "__main__":
    main()
