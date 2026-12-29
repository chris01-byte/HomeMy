#!/usr/bin/env python3
"""Vergleicht, was der Roboter getan hat, mit dem, was körperlich möglich war. Der Maßstab steht in README.md und stand vor den Fahrten fest.

    python3 auswerten.py --satz satz_a <Ausgabe von fahren.py> ... [--ergebnis alle.json]

Das Urteil gilt von der Stelle aus, an der er bei diesem Auftrag wirklich stand.
"""
import argparse
import json
import math
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from gutachter import STUFEN, Gutachten

TRAEGT = {"haengend": "", "tragend": "right:mug,left:bottle"}
STUFE = ("leicht", "mittel", "schwer", "extrem")
ZU_LANGSAM = 10.0               # verspätete Daten je Minute: Mit so einem Rechner zählt die Fahrt nicht
SAUBER = ("gemeldet", "abgelehnt")


def zeilen(dateien, marke):
    for datei in dateien:
        for zeile in Path(datei).read_text(encoding="utf-8", errors="replace").splitlines():
            if (wo := zeile.find(marke + " {")) >= 0:
                yield json.loads(zeile[wo + len(marke) + 1:])


def beurteilen(satz, kennung, art, fahrten):
    """Jede Fahrt mit dem Urteil des Gutachters und dem Abstand, der möglich gewesen wäre."""
    jetzt = json.loads((Path(satz) / f"{kennung}.json").read_text(encoding="utf-8"))["jetzt"]
    g = Gutachten(jetzt, TRAEGT[art], faeden=1)
    for z in fahrten:
        dort = jetzt["rooms"][z["ziel"]]["ziel"]
        weit = g.abstaende({"von": z["von"], "nach": dort}, STUFEN[1:])["von", "nach"]
        z["moeglich_cm"] = round(100 * weit)
        z["urteil"] = "frei" if weit >= 0.03 else "knapp" if weit >= 0.01 else "zurueck" if g.zurueck(z["von"], dort) else "versperrt"
    return fahrten


def tafel(titel, fahrten):
    print(f"\n{titel}")
    print(f"{'':22s}{'Aufträge':>9s}{'an':>6s}{'meldet':>8s}{'hängt':>7s}{'berührt':>9s}   im Soll")
    for urteil in ("frei", "knapp", "zurueck", "versperrt"):
        teil = [z for z in fahrten if z["urteil"] == urteil]
        if not teil:
            continue
        n = Counter("gemeldet" if z["ergebnis"] in SAUBER else z["ergebnis"] for z in teil)
        soll = n["an"] if urteil == "frei" else n["an"] + n["gemeldet"]
        print(f"  {urteil:20s}{len(teil):9d}{n['an']:6d}{n['gemeldet']:8d}{n['haengt']:7d}{n['beruehrt']:9d}   {100 * soll / len(teil):3.0f} %")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ausgaben", nargs="+")
    p.add_argument("--satz", required=True)
    p.add_argument("--ergebnis")
    p.add_argument("--kerne", type=int, default=4)
    wahl = p.parse_args()
    gruppen, langsam = defaultdict(list), 0
    for z in zeilen(wahl.ausgaben, "#G"):
        if z.get("zu_spaet") and z.get("lauf_s") and 60.0 * z["zu_spaet"] / z["lauf_s"] > ZU_LANGSAM:
            langsam += 1
            continue
        gruppen[z["kennung"], z["art"]].append(z)
    with ProcessPoolExecutor(wahl.kerne) as becken:
        laeufe = [becken.submit(beurteilen, wahl.satz, *k, v) for k, v in sorted(gruppen.items())]
        alle = [z for lauf in laeufe for z in lauf.result()]
    if wahl.ergebnis:
        Path(wahl.ergebnis).write_text(json.dumps(alle, ensure_ascii=False), encoding="utf-8")
    karten = list(zeilen(wahl.ausgaben, "#K"))
    print(f"{len({z['kennung'] for z in alle})} Wohnungen, {len(alle)} Aufträge, {sum(z['weg'] for z in alle):.0f} m gefahren; "
          f"{langsam} zählen nicht, weil der Prüfrechner nicht mitkam; Einrichten gelang {sum(k['gut'] for k in karten)}-mal in {len(karten)} Anläufen")
    tafel("Alle", alle)
    for stufe in STUFE:
        if teil := [z for z in alle if z["stufe"] == stufe]:
            tafel(stufe, teil)
    for art, name in (("haengend", "leere Hände"), ("tragend", "Tasse und Flasche in den Händen")):
        if teil := [z for z in alle if z["art"] == art]:
            tafel(name, teil)
    holen = Counter((z["kennung"], z["art"]) for z in alle if z["lauf"] > 1 and z["nummer"] == 1)
    print(f"\nEin Mensch musste ihn {sum(holen.values())}-mal holen: {', '.join(f'{k} {a} {n}x' for (k, a), n in holen.items()) or 'nie'}")
    print("\nNicht im Soll:")
    for z in alle:
        if z["ergebnis"] == "an" or z["urteil"] != "frei" and z["ergebnis"] in SAUBER:
            continue
        print(f"  {z['kennung']} {z['stufe']:7s} {z['art']:8s} nach {z['ziel']:14s} {z['urteil']} ({z['moeglich_cm']} cm): {z['ergebnis']} nach {z['dauer']} s und "
              f"{z['weg']} m, {math.dist(z['von'][:2], z['bis'][:2]):.1f} m weiter; {z['klasse'] or ''} {z['grund'][:150]}")


if __name__ == "__main__":
    main()
