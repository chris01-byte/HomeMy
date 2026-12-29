#!/usr/bin/env python3
"""Erfindet Wohnungen für die Fahrsimulation, jede Saat eine andere. Kein echtes Zuhause.

    python3 tools/fahrsimulation/erfinden.py --saat 1 --anzahl 40 --nach <Ordner>

Ein Flur, Räume auf beiden Seiten, in jeden führt eine Tür mit offenem Blatt und Klinken. Zufällig sind Breite und Länge des
Flurs, Zahl und Größe der Räume, die lichte Weite der Türen (68 bis 86 cm), das Band, Möbel, Schwellen, Teppiche und Schuhe.
Es ist immer so viel Platz, dass HomeMY ankommen kann: Außer in den Türen passt überall ein Kreis von 72 cm hindurch, denn so
viel braucht er zum Drehen. Wie eng es sonst ist, entscheidet der Zufall.

Mit solchen Wohnungen zeigt sich, ob eine Regel für alle taugt oder nur für die drei, an denen sie entstanden ist.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt, label

WAND, RASTER = 0.10, 0.025
KREIS = 0.36                    # m: der Drehkreis der hinteren Ecken (0,345) und ein wenig Luft
AM_ZIEL = 0.52                  # m um die Zielpunkte der Räume
TUEREN = (0.68, 0.68, 0.71, 0.76, 0.78, 0.81, 0.86)             # m lichte Weite neben dem offenen Blatt
HOLZ = ("#a9794b", "#94673f", "#c9a26b", "#7b5a3c", "#b99b73")
STOFFE = ("#7a6f9b", "#8fa3b8", "#6f8f86", "#b5805f", "#5f6b73")


# --- Möbel: Kästen (x0, x1, y0, y1, z0, z1), die Rückseite liegt bei y = 0, nach vorn wächst y -------------------------

def tisch(b, t, h=0.75):
    beine = [(x, x + 0.05, y, y + 0.05, 0.0, h - 0.03) for x in (0.03, b - 0.08) for y in (0.03, t - 0.08)]
    return [(0.0, b, 0.0, t, h - 0.03, h), *beine]


def sofa(b, t):
    return [(0.0, b, 0.0, t, 0.12, 0.43), (0.0, b, 0.0, 0.22, 0.43, 0.85), (0.0, 0.18, 0.0, t, 0.43, 0.62), (b - 0.18, b, 0.0, t, 0.43, 0.62),
            (0.05, 0.10, 0.05, 0.10, 0.0, 0.12), (b - 0.10, b - 0.05, t - 0.10, t - 0.05, 0.0, 0.12)]


def zeile(b):
    return [(0.0, b, 0.0, 0.56, 0.0, 0.10), (0.0, b, 0.0, 0.60, 0.10, 0.88), (0.0, b, 0.0, 0.62, 0.88, 0.92)]


def kasten(b, t, h):
    return [(0.0, b, 0.0, t, 0.0, h)]


def waschbecken():
    return [(0.0, 0.55, 0.0, 0.43, 0.70, 0.86), (0.18, 0.37, 0.0, 0.20, 0.0, 0.70)]


def lampe():
    return [(0.0, 0.28, 0.0, 0.28, 0.0, 0.03), (0.125, 0.155, 0.125, 0.155, 0.03, 1.6)]


def einrichtung(art, r):
    """[(Name, Farbe, Kästen, steht an der Wand)] für eine Raumart, das Wichtigste zuerst."""
    h, s, u = r.choice(HOLZ), r.choice(STOFFE), r.uniform
    return {
        "bad": [("Dusche", "#e6eef0", kasten(u(0.8, 0.95), u(0.8, 0.9), 0.15), True), ("WC", "#f7f7f7", kasten(0.38, 0.55, 0.42), True),
                ("Waschbecken", "#f7f7f7", waschbecken(), True), ("Waschmaschine", "#eef0f0", kasten(0.6, 0.55, 0.85), True)],
        "kueche": [("Küchenzeile", "#dfe6e4", zeile(u(1.6, 2.6)), True), ("Kühlschrank", "#c9ced1", kasten(0.6, 0.65, 1.85), True),
                   ("Esstisch", h, tisch(u(1.0, 1.5), u(0.7, 0.85)), bool(r.random() < 0.6))],
        "wohnzimmer": [("Sofa", s, sofa(u(1.7, 2.3), u(0.8, 0.95)), True), ("Schrank", h, kasten(u(1.0, 2.0), 0.42, u(0.5, 2.0)), True),
                       ("Couchtisch", h, tisch(u(0.8, 1.1), u(0.5, 0.6), 0.42), False), ("Esstisch", h, tisch(u(1.2, 1.6), 0.85), True),
                       ("Stehlampe", "#3d4045", lampe(), True)],
        "schlafzimmer": [("Bett", s, [(0.0, 1.75, 0.0, 2.05, 0.1, 0.5), (0.0, 1.75, 0.0, 0.08, 0.0, 1.05)], True),
                         ("Kleiderschrank", h, kasten(u(1.2, 2.2), 0.6, 2.1), True), ("Kommode", h, kasten(u(0.7, 1.0), 0.43, 0.85), True)],
        "kinderzimmer": [("Kinderbett", s, kasten(0.95, 2.0, 0.45), True), ("Schreibtisch", h, tisch(1.2, 0.62, 0.70), True),
                         ("Regal", h, kasten(u(0.8, 1.2), 0.3, 1.2), True), ("Kiste", "#d9574a", kasten(0.5, 0.35, 0.30), True)],
        "arbeitszimmer": [("Schreibtisch", h, tisch(u(1.2, 1.6), 0.75), True), ("Bücherregal", h, kasten(u(0.8, 1.6), 0.33, 2.0), True),
                          ("Papierkorb", "#5f6b73", kasten(0.25, 0.25, 0.35), True)],
    }[art]


TITEL = dict(flur="Flur", bad="Bad", kueche="Küche", wohnzimmer="Wohnzimmer", schlafzimmer="Schlafzimmer", kinderzimmer="Kinderzimmer",
             arbeitszimmer="Arbeitszimmer")
KLEINSTE = dict(bad=(2.0, 2.0), kueche=(2.6, 2.6), wohnzimmer=(3.6, 3.6), schlafzimmer=(3.0, 3.2), kinderzimmer=(2.6, 3.0), arbeitszimmer=(2.5, 2.6))
GROESSTE = dict(bad=(2.7, 2.7), kueche=(3.6, 3.8), wohnzimmer=(5.0, 4.8), schlafzimmer=(4.0, 4.2), kinderzimmer=(3.6, 3.8), arbeitszimmer=(3.4, 3.6))


def gestellt(kaesten, wand, stelle, raum):
    """Ein Möbel mit der Rückseite an einer Wand des Raums: u, o, l, r (unten, oben, links, rechts), stelle in m entlang der Wand."""
    x0, x1, y0, y1 = raum
    dreh = {"u": lambda a, b: (x0 + a, y0 + b), "o": lambda a, b: (x1 - a, y1 - b), "l": lambda a, b: (x0 + b, y1 - a), "r": lambda a, b: (x1 - b, y0 + a)}[wand]
    fertig = []
    for a0, a1, b0, b1, z0, z1 in kaesten:
        (xa, ya), (xb, yb) = dreh(stelle + a0, b0), dreh(stelle + a1, b1)
        fertig.append([round(v, 3) for v in (min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb), z0, z1)])
    return fertig


def grundriss(kaesten):
    k = np.array(kaesten)
    return k[:, 0].min(), k[:, 1].max(), k[:, 2].min(), k[:, 3].max()


def beruehrt(a, b, luft=0.0):
    return a[0] < b[1] + luft and b[0] < a[1] + luft and a[2] < b[3] + luft and b[2] < a[3] + luft


class Plan:
    """Freie Fläche eines Raums als Raster: wo der Drehkreis Platz hat, und ob das von der Tür aus zu erreichen ist."""

    def __init__(self, raum, kaesten):
        self.x0, x1, self.y0, y1 = raum
        self.form = round((x1 - self.x0) / RASTER) + 2, round((y1 - self.y0) / RASTER) + 2
        frei = np.ones(self.form, dtype=bool)
        frei[[0, -1]], frei[:, [0, -1]] = False, False
        for a0, a1, b0, b1, z0, z1 in kaesten:
            if z0 < 1.30:
                i, j = (max(0, math.floor((v - n) / RASTER) + 1) for v, n in ((a0, self.x0), (b0, self.y0)))
                frei[i:math.ceil((a1 - self.x0) / RASTER) + 1, j:math.ceil((b1 - self.y0) / RASTER) + 1] = False
        self.weit = distance_transform_edt(frei) * RASTER

    def erreichbar(self, von, radius):
        gebiete, _ = label(self.weit >= radius)
        i, j = round((von[0] - self.x0) / RASTER) + 1, round((von[1] - self.y0) / RASTER) + 1
        i, j = min(max(i, 0), self.form[0] - 1), min(max(j, 0), self.form[1] - 1)
        hier = gebiete[max(0, i - 6):i + 7, max(0, j - 6):j + 7]
        nummern = np.unique(hier[hier > 0])
        return np.isin(gebiete, nummern) & (gebiete > 0)

    def ort(self, i, j):
        return self.x0 + (i - 1) * RASTER, self.y0 + (j - 1) * RASTER


def moeblieren(art, raum, tuer_mitte, von_unten, blatt, r):
    """(Möbel, Ziel) für einen Raum, oder None, wenn darin kein Weg bliebe. tuer_mitte: x der Tür in seiner Wand zum Flur."""
    x0, x1, y0, y1 = raum
    innen = (tuer_mitte, y0 + 0.50) if von_unten else (tuer_mitte, y1 - 0.50)
    tuerbereich = (tuer_mitte - 0.50, tuer_mitte + 0.50, *((y0, y0 + 0.95) if von_unten else (y1 - 0.95, y1)))
    radius, moebel, belegt = KREIS + r.uniform(0.0, 0.05), [], [grundriss(blatt), tuerbereich]
    for name, farbe, kaesten, an_wand in einrichtung(art, r):
        breit, tief = max(k[1] for k in kaesten), max(k[3] for k in kaesten)
        for _ in range(40):
            wand = r.choice(list("uolr"))
            lang, quer = (x1 - x0, y1 - y0) if wand in "uo" else (y1 - y0, x1 - x0)
            if lang < breit + 0.02 or quer < tief + 2 * radius:
                continue
            stelle = r.uniform(0.0, lang - breit) if r.random() < 0.6 else r.choice([0.01, lang - breit - 0.01])
            abstand = 0.01 if an_wand else r.uniform(2 * radius, max(2 * radius, quer - tief - 0.01))
            stehend = gestellt([(a, b, c + abstand, d + abstand, e, f) for a, b, c, d, e, f in kaesten], wand, stelle, raum)
            flaeche = grundriss(stehend)
            if any(beruehrt(flaeche, b, 0.02) for b in belegt):
                continue
            plan = Plan(raum, [k for m in moebel for k in m["boxes"]] + stehend + blatt)
            frei = plan.erreichbar(innen, radius)
            if frei.sum() * RASTER ** 2 < 0.25 + 0.05 * (x1 - x0) * (y1 - y0):
                continue
            moebel.append(dict(name=name, farbe=farbe, boxes=stehend))
            belegt.append(flaeche)
            break
    plan = Plan(raum, [k for m in moebel for k in m["boxes"]] + blatt)
    # Am Ziel ist mehr Platz als unterwegs: Er kommt daneben an, und dort beginnt die nächste Fahrt.
    frei = np.argwhere(plan.erreichbar(innen, radius) & (plan.weit >= AM_ZIEL))
    if not len(frei):
        return None
    orte = np.array([plan.ort(*z) for z in frei])
    fern = orte[np.hypot(*(orte - innen).T) > min(1.0, np.hypot(*(orte - innen).T).max() - 1e-6)]
    x, y = fern[r.integers(len(fern))]
    return moebel, [round(float(x), 2), round(float(y), 2), round(float(r.uniform(-math.pi, math.pi)), 4)]


def wohnung(saat):
    r = np.random.default_rng(saat)
    breit = round(float(r.uniform(0.98, 1.45)), 2)
    raeume, tueren, moebel, klinken, boden = {}, [], [], [], []
    arten = ["kueche", "wohnzimmer", "schlafzimmer", "kinderzimmer", "arbeitszimmer"]
    r.shuffle(arten)
    seiten = {"oben": arten[::2], "unten": arten[1::2]}
    seiten[str(r.choice(["oben", "unten"]))].append("bad")
    if r.random() < 0.4:
        seiten[str(r.choice(["oben", "unten"]))].pop(0)
    lang = {}
    for seite, liste in seiten.items():
        x = 0.0
        r.shuffle(liste)
        for art in liste:
            art = str(art)
            for _ in range(60):
                b, t = (round(float(r.uniform(a, c)), 2) for a, c in zip(KLEINSTE[art], GROESSTE[art]))
                raum = (x, round(x + b, 2), *((breit + WAND, round(breit + WAND + t, 2)) if seite == "oben" else (round(-WAND - t, 2), -WAND)))
                licht = float(r.choice(TUEREN))
                roh, links = licht + 0.03, bool(r.random() < 0.5)
                tuer = round(float(r.uniform(x + 0.12, x + b - roh - 0.12)), 3)
                band = tuer if links else tuer + roh                       # das Blatt steht 3 cm in der Öffnung
                blatt_x = (band - 0.01, band + 0.03) if links else (band - 0.03, band + 0.01)
                innen, hinein = (raum[2], 1.0) if seite == "oben" else (raum[3], -1.0)
                y = sorted((innen, innen + hinein * (roh + 0.025)))
                blatt = [[round(v, 3) for v in (*blatt_x, *y, 0.008, 1.985)]]
                griff = sorted((innen + hinein * (roh + 0.025 - 0.185), innen + hinein * (roh + 0.025 - 0.055)))
                mitte = tuer + (0.03 if links else 0.0) + licht / 2
                gelungen = moeblieren(art, raum, mitte, seite == "oben", blatt, r)
                if gelungen is not None:
                    break
            else:
                raise ValueError(f"Saat {saat}: {art} lässt sich nicht einrichten")
            dinge, ziel = gelungen
            raeume[art] = dict(titel=TITEL[art], box=[round(v, 3) for v in raum], ziel=ziel, boden="fliesen" if art in ("bad", "kueche") else "parkett")
            wand = (breit, breit + WAND) if seite == "oben" else (-WAND, 0.0)
            tueren.append(dict(name=TITEL[art] + "tür", box=[round(v, 3) for v in (tuer, tuer + roh, *wand)], height=2.0))
            moebel += [dict(name="Türblatt " + TITEL[art], farbe="#f4f1ea", boxes=blatt), *dinge]
            klinken += [[round(v, 3) for v in (*s, *griff, 1.04, 1.06)] for s in ((blatt_x[0] - 0.055, blatt_x[0]), (blatt_x[1], blatt_x[1] + 0.055))]
            if r.random() < 0.4:
                boden.append(dict(name="Schwelle " + TITEL[art], box=[round(v, 3) for v in (tuer, tuer + roh, *wand)], height=0.005, farbe="#8a8f94"))
            if art not in ("bad", "kueche") and r.random() < 0.6:
                a, c = r.uniform(1.0, raum[1] - raum[0] - 0.4), r.uniform(1.0, raum[3] - raum[2] - 0.6)
                e, f = r.uniform(raum[0] + 0.2, raum[1] - a - 0.1), r.uniform(raum[2] + 0.3, raum[3] - c - 0.2)
                boden.append(dict(name="Teppich " + TITEL[art], box=[round(float(v), 3) for v in (e, e + a, f, f + c)], height=0.01, farbe=str(r.choice(STOFFE)), weich=True))
            x = round(x + b + WAND, 2)
        lang[seite] = x - WAND
    ende = round(max(lang.values()), 2)
    raeume = dict(flur=dict(titel="Flur", box=[0.0, ende, 0.0, breit], ziel=[round(ende * float(r.uniform(0.35, 0.65)), 2), round(breit / 2, 2), 0.0], boden="parkett"), **raeume)
    schrank = 0.17 if breit > 2 * KREIS + 0.22 else 0.0
    if schrank and r.random() < 0.6:                                    # ein Schuhkipper, wo keine Tür ist
        for _ in range(20):
            a, oben = float(r.uniform(0.05, ende - 0.85)), bool(r.random() < 0.5)
            platz = (a, a + 0.75, *((breit - schrank, breit) if oben else (0.0, schrank)))
            if not any(platz[0] < t["box"][1] + 0.35 and t["box"][0] - 0.35 < platz[1] for t in tueren):
                moebel.append(dict(name="Schuhkipper", farbe="#d9d2c5", boxes=[[round(v, 3) for v in (*platz, 0.0, 1.10)]]))
                break
    return dict(format=2, name=f"Erfunden {saat}", description="Zufällig erfundene Wohnung (tools/fahrsimulation/erfinden.py), kein echtes Zuhause.",
                units="metres, world frame; x east, y north, z up", start=[raeume["flur"]["ziel"][0], raeume["flur"]["ziel"][1], 0.0],
                walls=dict(thickness=WAND, height=2.5), rooms=raeume, doors=tueren, floor_patches=boden,
                bodies=[*moebel, dict(name="Türklinken", farbe="#8f949c", boxes=klinken)], mapping_route=[])


def main():
    lesen = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lesen.add_argument("--saat", type=int, default=1)
    lesen.add_argument("--anzahl", type=int, default=1)
    lesen.add_argument("--nach", required=True, help="Ordner für die Weltdateien")
    wahl = lesen.parse_args()
    nach = Path(wahl.nach)
    nach.mkdir(parents=True, exist_ok=True)
    for saat in range(wahl.saat, wahl.saat + wahl.anzahl):
        w = wohnung(saat)
        (nach / f"erfunden_{saat}.json").write_text(json.dumps(w, ensure_ascii=False), encoding="utf-8")
        eng = [min(t["box"][1] - t["box"][0], 9.0) - 0.03 for t in w["doors"]]
        print(f"erfunden_{saat}: {len(w['rooms'])} Räume, Flur {w['rooms']['flur']['box'][3]:.2f} m breit, Türen " + " ".join(f"{100 * e:.0f}" for e in eng) + " cm")


if __name__ == "__main__":
    main()
