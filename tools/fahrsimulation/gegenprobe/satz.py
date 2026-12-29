#!/usr/bin/env python3
"""Macht aus den Entwürfen fremder Leute einen Prüfsatz: Weg beim Einrichten, Aufträge, Urteil des Gutachters.

    python3 satz.py --nach <Ordner> <Wohnung.json> ...

An den Wohnungen ändert sich dabei nichts. Welche Aufträge es werden, entscheidet nur der Name der Wohnung: alle Räume in zufälliger
Reihenfolge, zweimal mit hängenden Armen, einmal mit Tasse und Flasche in den Händen.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from gutachter import Gutachten

PLATZ_AM_ENDE = 0.05            # m ringsum bei jeder Drehung: Dort steht er nach dem Einrichten und wird später eingeschaltet


def frei_dort(g, lage):
    _, i, j = g.stelle(*lage)
    return float(g.luft[:, i, j].min())


def auftraege(kennung, raeume, zuletzt):
    """{Art: Räume in dieser Reihenfolge}, nie zweimal hintereinander derselbe"""
    r = np.random.default_rng(int.from_bytes(hashlib.sha256(kennung.encode()).digest()[:4], "big"))
    aus = {}
    for art, runden in (("haengend", 2), ("tragend", 1)):
        folge, letzter = [], zuletzt
        for _ in range(runden):
            while True:
                teil = [str(n) for n in r.permutation(raeume)]
                if teil[0] != letzter:
                    break
            folge += teil
            letzter = teil[-1]
        aus[art] = folge
    return aus


def bauen(datei, nach):
    d = json.loads(Path(datei).read_text(encoding="utf-8"))
    karte, jetzt = d["karte"], d["jetzt"]
    g, j = Gutachten(karte), Gutachten(jetzt)
    ziele = {n: r["ziel"] for n, r in karte["rooms"].items() if "ziel" in r}
    start, ohne = karte["start"], []
    while True:
        try:
            weg, enge, folge = g.route(start, ziele)
            break
        except ValueError as fehler:                            # so schmal, dass auch ein Mensch ihn nicht hineinbringt
            weitere = [n for n in str(fehler).removeprefix("kein Weg zu ").split(", ")]
            ohne += weitere
            ziele = {n: z for n, z in ziele.items() if n not in weitere}
    weiten = {}
    for art, traegt in (("haengend", ""), ("tragend", "right:mug,left:bottle")):
        weiten[art] = (j if not traegt else Gutachten(jetzt, traegt)).abstaende(ziele)
    # Dort bleibt er nach dem Einrichten stehen: wo jetzt Platz ist und wohin die meisten Wege offen sind, sonst im letzten Raum.
    offen = {n: (frei_dort(j, z) >= PLATZ_AM_ENDE, sum(w >= 0.03 for (a, _), w in weiten["haengend"].items() if a == n), n == folge[-1]) for n, z in ziele.items()}
    ende = max(offen, key=offen.get)
    if ende != folge[-1]:
        weiter, e, _ = g.route([*weg[-1], ziele[folge[-1]][2]], {ende: ziele[ende]})
        weg, enge = weg + weiter[1:], min(enge, e)
    for welt in (karte, jetzt):
        for n, r in welt["rooms"].items():
            if n not in ziele:
                r.pop("ziel", None)
                r["ohne_ziel"] = True
        welt["bodies"] = [dict(k, boxes=[[round(v, 3) for v in b] for b in k["boxes"]]) for k in welt["bodies"]]
    karte["mapping_route"] = dict(person=dict(line=True), waypoints=weg)
    jetzt["mapping_route"] = karte["mapping_route"]
    urteile = {art: {f"{a}>{b}": round(100 * w) for (a, b), w in u.items()} for art, u in weiten.items()}
    jetzt["versperrt"] = {art: [n for n in ziele if u.get(f"{ende}>{n}", 9) == 0] for art, u in urteile.items()}       # vom Platz nach dem Einrichten aus
    laenge = sum(math.dist(a, b) for a, b in zip(weg, weg[1:]))
    aus = dict(kennung=d["kennung"], titel=d["titel"], stufe=d["stufe"], beschreibung=d["beschreibung"], aenderungen=d["aenderungen"], ohne=ohne,
               auftraege=auftraege(d["kennung"], list(ziele), ende), abstand_cm=urteile, karte=karte, jetzt=jetzt)
    Path(nach).mkdir(parents=True, exist_ok=True)
    (Path(nach) / f"{d['kennung']}.json").write_text(json.dumps(aus, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    wie_viele = [sum(w >= 3 for w in u.values()) for u in urteile.values()]
    print(f"{d['kennung']}: {len(ziele)} Räume mit Ziel{', ohne ' + ', '.join(ohne) if ohne else ''}; Einrichten {laenge:.0f} m, {len(weg)} Wegpunkte, "
          f"engste Stelle {100 * enge:.1f} cm; von {len(urteile['haengend'])} Verbindungen frei: hängend {wie_viele[0]}, tragend {wie_viele[1]}", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dateien", nargs="+")
    p.add_argument("--nach", required=True)
    wahl = p.parse_args()
    for datei in wahl.dateien:
        bauen(datei, wahl.nach)


if __name__ == "__main__":
    main()
