#!/usr/bin/env python3
"""Vergleicht, was der Roboter getan hat, mit dem, was körperlich möglich war. Der Maßstab steht in README.md und stand vor den Fahrten fest.

    python3 auswerten.py --satz satz_a <Ausgabe von fahren.py> ... [--aufnahmen <Ordner>] [--ergebnis alle.json]

Verschärft am 29.12.2026, ehe die ersten Ergebnisse gelesen waren, nachdem ein unabhängiger Prüfer gefunden hatte, wo diese Auswertung
schönte:

- Verglichen wird mit der Auftragsliste. Was nie gefahren wurde, zählt als nicht geschafft.
- „Angekommen“ ist er nur, wenn er wirklich höchstens 30 cm neben dem Ziel steht.
- Sauber aufgegeben hat er nur mit „kein Weg“ oder „etwas steht im Weg“, und nur, wenn der nächste freie Auftrag danach gelingt. Verlorene
  Ortung, eine Ablehnung oder „fahr mich bitte von Hand weg“ sind kein sauberes Aufgeben.
- Festgefahren hat er sich, wenn ein freier Auftrag misslingt und danach in diesem Lauf nichts mehr gelingt.
- War der Prüfrechner zu langsam, zählt die Fahrt nicht, eine Berührung aber immer.
- Aufträge in den Raum, in dem er schon am Ziel steht, zählen nicht.
"""
import argparse
import base64
import json
import math
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from gutachter import Gutachten

TRAEGT = {"haengend": "", "tragend": "right:mug,left:bottle"}
ART = {"haengend": "leere Hände", "tragend": "Tasse und Flasche in den Händen"}
STUFE = ("leicht", "mittel", "schwer", "extrem")
ZU_LANGSAM = 10.0               # verspätete Daten je Minute: Mit so einem Rechner zählt die Fahrt nicht
DANEBEN, SCHON_DA = 0.30, 0.35  # m
RAEDER = ((0.0, 0.195), (0.0, -0.195), (-0.2406, 0.17), (-0.2406, -0.17))       # Antriebsräder und Stützrollen, von der Achse aus
FLACH = (0.012, 0.038)          # m: höher als ein Teppich, aber so flach, dass der Rumpf darüber hinweggeht


def zeilen(dateien, marke):
    for datei in dateien:
        for zeile in Path(datei).read_text(encoding="utf-8", errors="replace").splitlines():
            if (wo := zeile.find(marke + " {")) >= 0:
                yield json.loads(zeile[wo + len(marke) + 1:])


def ueberfahren(jetzt, aufnahme, z):
    """Über welche flachen Dinge die Räder bei diesem Auftrag gerollt sind; der Simulator meldet nur Berührungen des Rumpfs."""
    flach = [(k["name"], b) for k in jetzt["bodies"] for b in k["boxes"] if b[4] < 0.01 and FLACH[0] < b[5] <= FLACH[1]]
    if not flach or not aufnahme.exists():
        return []
    a = json.loads(aufnahme.read_text(encoding="utf-8"))
    x, y, w = (np.frombuffer(base64.b64decode(a["spur"][n]), "<f4").astype(float) for n in ("x", "y", "yaw"))
    t = np.arange(len(x)) * a["takt"]
    da = (t >= z["ab_s"]) & (t <= z["ab_s"] + z["dauer"])
    x, y, w = x[da] + 0.0906 * np.cos(w[da]), y[da] + 0.0906 * np.sin(w[da]), w[da]
    gefunden = set()
    for a_, b_ in RAEDER:
        rx, ry = x + a_ * np.cos(w) - b_ * np.sin(w), y + a_ * np.sin(w) + b_ * np.cos(w)
        for name, b in flach:
            if ((rx > b[0]) & (rx < b[1]) & (ry > b[2]) & (ry < b[3])).any():
                gefunden.add(name)
    return sorted(gefunden)


def beurteilen(satz, kennung, art, gefahren, aufnahmen):
    """Alle Aufträge dieser Art, auch die nie gefahrenen, mit dem Urteil von der Stelle aus, an der er wirklich stand."""
    d = json.loads((Path(satz) / f"{kennung}.json").read_text(encoding="utf-8"))
    jetzt, plan = d["jetzt"], d["auftraege"][art]
    g = Gutachten(jetzt, TRAEGT[art], faeden=1, hoch=0.03)               # 3 cm ringsum, also auch über und unter den Armen
    alle, hier = [], None
    for nummer, name in enumerate(plan):
        dort = jetzt["rooms"][name]["ziel"]
        if nummer < len(gefahren):
            z = gefahren[nummer]
            if z["ziel"] != name:
                raise ValueError(f"{kennung} {art}: Auftrag {nummer + 1} ging nach {z['ziel']} statt nach {name}")
        else:
            z = dict(ziel=name, ergebnis="fehlt", grund="nie gefahren", von=hier or jetzt["rooms"][plan[nummer - 1]]["ziel"], bis=hier or dort, dauer=0, weg=0.0,
                     neben_dem_ziel=None, abstand_cm=None, klasse="", kennung=kennung, stufe=d["stufe"], art=art, lauf=99, nummer=nummer + 1)
        hier = z["bis"]
        z["urteil"], weit = g.urteil(z["von"], dort)
        z["moeglich_cm"] = round(100 * weit)
        z["langsam"] = bool(z.get("zu_spaet") and z.get("lauf_s") and 60.0 * z["zu_spaet"] / z["lauf_s"] > ZU_LANGSAM)
        z["schon_da"] = math.dist(z["von"][:2], dort[:2]) <= SCHON_DA
        z["roh"] = z["ergebnis"]
        if z["ergebnis"] == "an" and z["neben_dem_ziel"] > DANEBEN:
            z["ergebnis"] = "daneben"
        if aufnahmen and z["roh"] != "fehlt":
            z["ueberfahren"] = ueberfahren(jetzt, Path(aufnahmen) / f"{kennung}_{art}_{z['lauf']}.json", z)
        alle.append(z)
    for n, z in enumerate(alle):
        folgen = [f for f in alle[n + 1:] if f["lauf"] == z["lauf"] and f["urteil"] == "frei" and not f["schon_da"]]
        z["danach"] = folgen[0]["ergebnis"] if folgen else None
        if z["roh"] in ("gemeldet", "abgelehnt"):
            weg = z["klasse"].startswith(("navigation_failed:", "too_tight")) and z["roh"] == "gemeldet" and not any(hilfe in z["grund"] for hilfe in ("von Hand", "Freigabe"))
            z["ergebnis"] = "sauber" if weg and z["danach"] in (None, "an") else "hilflos"
        z["fest"] = z["urteil"] == "frei" and z["ergebnis"] not in ("an", "fehlt") and not any(f["roh"] == "an" for f in alle[n + 1:] if f["lauf"] == z["lauf"])
    return alle


def tafel(titel, fahrten):
    print(f"\n{titel}")
    print(f"{'':12s}{'Aufträge':>9s}{'an':>6s}{'gibt auf':>10s}{'hilflos':>9s}{'hängt':>7s}{'berührt':>9s}{'daneben':>9s}{'fehlt':>7s}   im Soll")
    for urteil in ("frei", "knapp", "zurueck", "versperrt"):
        teil = [z for z in fahrten if z["urteil"] == urteil]
        if not teil:
            continue
        n = Counter(z["ergebnis"] for z in teil)
        soll = n["an"] if urteil == "frei" else n["an"] + n["sauber"]
        print(f"  {urteil:10s}{len(teil):9d}{n['an']:6d}{n['sauber']:10d}{n['hilflos']:9d}{n['haengt']:7d}{n['beruehrt']:9d}{n['daneben']:9d}{n['fehlt']:7d}   {100 * soll / len(teil):3.0f} %")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ausgaben", nargs="+")
    p.add_argument("--satz", required=True)
    p.add_argument("--aufnahmen", help="Ordner mit den Aufnahmen: Dann zählt auch, worüber die Räder gerollt sind")
    p.add_argument("--ergebnis")
    p.add_argument("--kerne", type=int, default=4)
    wahl = p.parse_args()
    gruppen = defaultdict(list)
    for z in zeilen(wahl.ausgaben, "#G"):
        gruppen[z["kennung"], z["art"]].append(z)
    karten = list(zeilen(wahl.ausgaben, "#K"))
    versucht = sorted({k["kennung"] for k in karten})
    alle_wohnungen = {d.stem for d in Path(wahl.satz).glob("*.json")}
    with ProcessPoolExecutor(wahl.kerne) as becken:
        laeufe = [becken.submit(beurteilen, wahl.satz, k, art, sorted(gruppen[k, art], key=lambda z: (z["lauf"], z["nummer"])), wahl.aufnahmen)
                  for k in versucht for art in TRAEGT]
        alle = [z for lauf in laeufe for z in lauf.result()]
    if wahl.ergebnis:
        Path(wahl.ergebnis).write_text(json.dumps(alle, ensure_ascii=False), encoding="utf-8")
    gilt = [z for z in alle if not z["schon_da"] and (not z["langsam"] or z["ergebnis"] == "beruehrt")]
    print(f"{len(versucht)} von {len(alle_wohnungen)} Wohnungen, {len(alle)} Aufträge, {sum(z['weg'] for z in alle):.0f} m gefahren. Es zählen {len(gilt)}: "
          f"{sum(z['schon_da'] for z in alle)}-mal stand er schon am Ziel, {sum(z['langsam'] for z in alle)}-mal kam der Prüfrechner nicht mit.")
    if fehlen := sorted(alle_wohnungen - set(versucht)):
        print(f"Noch gar nicht gefahren: {', '.join(fehlen)}")
    if schwer := [k for k in karten if not k["gut"]]:
        print("Einrichten misslang: " + "; ".join(f"{k['kennung']} im {k['anlauf']}. Anlauf ({k['grund'][:60]})" for k in schwer))
    tafel("Alle", gilt)
    for stufe in STUFE:
        if teil := [z for z in gilt if z["stufe"] == stufe]:
            tafel(stufe, teil)
    for art, name in ART.items():
        if teil := [z for z in gilt if z["art"] == art]:
            tafel(name, teil)
    laeufe_fest = sorted({(z["kennung"], z["art"], z["lauf"]) for z in gilt if z["fest"]})
    print(f"\nFestgefahren, ein Mensch muss ihn holen: {len(laeufe_fest)}-mal ({', '.join(f'{k} {a}' for k, a, _ in laeufe_fest) or 'nie'})")
    if wahl.aufnahmen:
        ueber = [z for z in gilt if z.get("ueberfahren")]
        print(f"Über etwas Flaches gerollt: {len(ueber)}-mal" + "".join(f"\n  {z['kennung']} {z['art']} nach {z['ziel']}: {', '.join(z['ueberfahren'])}" for z in ueber))
    print("\nNicht im Soll oder widersprüchlich:")
    for z in gilt:
        gut = z["ergebnis"] == "an" or z["urteil"] != "frei" and z["ergebnis"] == "sauber"
        if gut and not (z["ergebnis"] == "an" and z["urteil"] == "versperrt"):
            continue
        print(f"  {z['kennung']} {z['stufe']:7s} {z['art']:8s} {z['nummer']:2d}. nach {z['ziel']:14s} {z['urteil']} ({z['moeglich_cm']} cm): {z['ergebnis']} nach {z['dauer']} s und "
              f"{z['weg']} m, {math.dist(z['von'][:2], z['bis'][:2]):.1f} m weiter; {z['klasse'] or ''} {z['grund'][:150]}")


if __name__ == "__main__":
    main()
