#!/usr/bin/env python3
"""Wie soll HomeMY einen Gegenstand halten, während er fährt? Rechnet Armhaltungen durch. NUR SIMULATION.

    python3 tools/fahrsimulation/tragehaltung.py --arm <Arm-Repo> [--haltung 0,0,5,25,90,65] [--suche] [--huelle]

Ohne Angabe vergleicht es die Haltungen aus HALTUNGEN; die letzte darin ist die gewählte, danach dieselbe mit einem Greifer, der
beim Zugreifen 20 oder 40 Grad nach unten zeigte. --huelle zeigt ihren Umriss von oben, daraus ist carrying_hands in
homemy_description/config/geometry.yaml. --suche geht alle Haltungen durch, in denen der Gegenstand senkrecht
steht (Raster 5 Grad, etwa 20 s), und zeigt die kürzesten, die nicht breiter sind als die hängenden Arme.

Je Haltung: wie weit Arm und Gegenstand nach außen und nach vorn reichen (cm ab der Robotermitte), der Kreis, den sie beim
Drehen auf der Stelle brauchen, der kleinste Abstand zum eigenen Körper (Netze aus der CAD, Greifer halb und ganz offen), wie
viel vom Dauermoment das am stärksten belastete Gelenk mit 0,85 kg braucht, wie stark beide Arme nach vorn ziehen, und was sie
dem L2 vorn seitlich verdecken. Geometrie und Massen kommen aus dem Arm-Repo (integration/arm bindet es ein), der Körper aus
hardware/arm-body-model/homemy.yaml. Ergebnis und Entscheidung: docs/decisions/2026-12-29-carrying-pose.md
"""
import argparse
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import yaml

REPO = Path(__file__).resolve().parents[2]
GEOMETRIE = yaml.safe_load((REPO / "src/homemy_description/config/geometry.yaml").read_text())
ACHSE = GEOMETRIE["design_to_base_link_x"]
L2 = np.array(yaml.safe_load((REPO / "src/homemy_l2/config/l2.yaml").read_text())["l2_filter"]["ros__parameters"]["mount"]["scan_point"])
GELENKE = [f"arm_j{i}" for i in range(1, 7)]
HALTUNGEN = {"hängt": (0, 0, 0, 0, 0, 0), "tragen (Arm-Repo)": (0, 0, 0, 90, 90, 0), "tragen am Tisch": (-55, 88, 134, 107, 161, 41),
             "Hand gerade vor": (0, 0, 0, 0, 90, 90), "tragen beim Fahren": tuple(GEOMETRIE["arm_poses"]["carrying"]["told"])}
GEGENSTAENDE = {"Tasse": (0.042, 0.095), "Dose": (0.033, 0.115), "Flasche 30 cm": (0.040, 0.30)}          # Radius, Höhe
LAST = 0.85                                 # kg, mehr hebt der Arm nicht (contracts/griff.md im Arm-Repo)
DAUER = np.array([6.0, 30.0, 6.0, 6.0, 3.6, 3.6])                       # Nm am Gelenk, die der Motor dauerhaft hält (docs/treiber.md)


class Arm:
    """Der rechte Arm am Roboter, Lift ganz oben. Punkte im Rahmen base_footprint."""

    def __init__(self, ordner):
        quelle = Path(ordner) / "src"
        sys.path.insert(0, str(quelle / "roboterarm_planning"))
        from roboterarm_planning import koerper, pruefung
        urdf = subprocess.run(["xacro", str(quelle / "roboterarm_description/urdf/roboterarm.urdf.xacro")], check=True, capture_output=True, text=True).stdout
        self.modell = pruefung.ArmGeometry(urdf, quelle / "roboterarm_description/meshes/visual")
        self.netz = {glied: pruefung.duenner(punkte, 0.006) for glied, punkte in self.modell.points.items()}
        self.massen = yaml.safe_load((quelle / "roboterarm_sim/config/sim.yaml").read_text())["links"]
        self.grenzen = np.array([[float(j.find("limit").get(k)) for k in ("lower", "upper")] for j in _gelenke(urdf)])
        koerper = koerper.load(REPO / "hardware/arm-body-model/homemy.yaml")
        self.fuss = koerper.fuss("rechts")
        self.koerper = [(np.array(t.von, float), np.array(t.bis, float), t.name) for t in koerper.teile if t.gehoert_zu != "rechts"]

    def lagen(self, winkel):
        return self.modell.poses(dict(zip(GELENKE, winkel)))

    def flaeche(self, winkel, was=None):
        """Punkte auf Arm und Gegenstand. Er steht 6 cm unter dem Greifpunkt auf, ein niedriger weniger tief, und senkrecht, auch wenn
        der Greifer beim Zugreifen bis zu 40 Grad nach unten zeigte."""
        lagen = self.lagen(winkel)
        punkte = {glied: p @ lagen[glied][0].T + lagen[glied][1] + self.fuss for glied, p in self.netz.items()}
        if was:
            (radius, hoch), (dreh, ort) = GEGENSTAENDE[was], lagen["arm_grasp_point"]
            if self.schief(winkel) < 45.0:
                dreh = np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]).T @ np.eye(3)
            unten, rund = max(0.03, min(0.06, hoch - 0.025)), np.linspace(0, 2 * math.pi, 48, endpoint=False)
            punkte[was] = np.array([(h, radius * math.cos(r), radius * math.sin(r)) for h in np.linspace(-unten, hoch - unten, 24) for r in rund]) @ dreh.T + ort + self.fuss
        return punkte

    def schief(self, winkel):
        """Grad, um die ein aufrecht gegriffener Gegenstand kippt."""
        return math.degrees(math.acos(max(-1.0, min(1.0, self.lagen(winkel)["arm_grasp_point"][0][2, 0]))))

    def momente(self, winkel):
        """(Haltemoment je Gelenk in Nm, kg·m, mit denen dieser Arm samt Last nach vorn zieht)."""
        lagen = self.lagen(winkel)
        teile = [(m["mass"], lagen[g][0] @ np.array(m["com"]) + lagen[g][1], int(g[-1])) for g, m in self.massen.items()] + [(LAST, lagen["arm_grasp_point"][1], 6)]
        halten = []
        for i, gelenk in enumerate((g for g in self.modell.joints if g["type"] == "revolute"), 1):
            dreh, ort = lagen[gelenk["child"]]
            halten.append(sum(np.cross(s - ort, [0, 0, -9.81 * kg]) @ (dreh @ gelenk["axis"]) for kg, s, glied in teile if glied >= i))
        return np.abs(halten), sum(kg * s[0] for kg, s, _ in teile)

    def aufrecht(self, vier):
        """J5 und J6 dazu, damit der Gegenstand senkrecht steht, oder None. Hängt der Unterarm senkrecht, ist J5 frei: nach vorn."""
        a, b, c = self.lagen([*vier, 0, 0])["arm_link4"][0][2]
        j5 = math.atan2(a, b) if math.hypot(a, b) > 1e-6 else math.pi / 2 - vier[2]
        winkel = np.array([*vier, j5 + 2 * math.pi * (j5 < self.grenzen[4, 0]), math.asin(max(-1.0, min(1.0, c)))])
        return winkel if np.all((winkel >= self.grenzen[:, 0]) & (winkel <= self.grenzen[:, 1])) else None


def _gelenke(urdf):
    import xml.etree.ElementTree as ET
    return [j for j in ET.fromstring(urdf).findall("joint") if j.get("type") == "revolute"]


def umriss(punkte):
    """(außen, vorn, Drehkreis um die Radachse) in m."""
    p = np.vstack(list(punkte.values()))
    return np.abs(p[:, 1]).max(), p[:, 0].max(), np.hypot(p[:, 0] - ACHSE, p[:, 1]).max()


def zum_koerper(arm, punkte):
    """(kleinster Abstand in m, wozu). Fuß und Schulter sitzen am Körper und zählen nicht."""
    p = np.vstack([q for glied, q in punkte.items() if glied not in ("arm_base_link", "arm_link1")])
    return min((float(_quader(p, von, bis).min()), name) for von, bis, name in arm.koerper)


def _quader(p, von, bis):
    aussen = np.maximum(von - p, p - bis)
    return np.where(aussen.max(axis=1) > 0, np.linalg.norm(np.maximum(aussen, 0), axis=1), aussen.max(axis=1))


class Blick:
    """Was der L2 nicht mehr sieht: ein Bild der Winkel um ihn, 0,6 Grad je Zelle, darin die Entfernung des Nächsten."""

    ZELLE = math.radians(0.6)

    def __init__(self, arm):
        fest = [_haut(von, bis) for von, bis, name in arm.koerper if name != "l2" and not name.startswith("arm_")]
        fest = np.vstack(fest)
        self.fest = fest[~((fest[:, 0] > 0.12) & (np.abs(fest[:, 1]) < 0.05) & (fest[:, 2] > 0.90) & (fest[:, 2] < 1.02))]     # dort sitzt er selbst
        x, y, z = np.meshgrid(np.arange(0.24, 0.70, 0.04), np.arange(-0.80, -0.33, 0.04), [0.03, 0.15, 0.30, 0.45, 0.60, 0.75, 0.90, 1.05, 1.20], indexing="ij")
        self.vorn_seitlich = np.stack([x, y, z], axis=-1).reshape(-1, 3)

    def _zelle(self, punkte, quer=0.0, hoch=0.0):
        d = punkte - L2
        weit = np.linalg.norm(d, axis=1)
        hebung = np.arcsin(d[:, 2] / weit)
        i = ((np.arctan2(d[:, 1], d[:, 0]) + quer / (weit * np.maximum(np.cos(hebung), 0.05)) + math.pi) / self.ZELLE).astype(int) % round(2 * math.pi / self.ZELLE)
        return i, np.clip(((hebung + hoch / weit + math.pi / 2) / self.ZELLE).astype(int), 0, round(math.pi / self.ZELLE) - 1), weit

    def verdeckt(self, rechts, links):
        """Anteil der Orte vorn rechts neben dem Weg, 3 cm bis 1,20 m hoch, die er nicht mehr sieht."""
        bild, alles = np.full((round(2 * math.pi / self.ZELLE), round(math.pi / self.ZELLE)), np.inf), np.vstack([self.fest, rechts, links * [1, -1, 1]])
        for quer in (-0.0035, 0.0, 0.0035):                             # jeder Punkt ist eine Scheibe von 7 mm
            for hoch in (-0.0035, 0.0, 0.0035):
                i, j, weit = self._zelle(alles, quer, hoch)
                np.minimum.at(bild, (i, j), weit)
        i, j, weit = self._zelle(self.vorn_seitlich)
        return float((bild[i, j] < weit - 0.02).mean())


def _haut(von, bis, abstand=0.012):
    achsen, seiten = [np.append(np.arange(a, b, abstand), b) for a, b in zip(von, bis)], []
    for k in range(3):
        i, j = (m for m in range(3) if m != k)
        a, b = np.meshgrid(achsen[i], achsen[j], indexing="ij")
        for wo in (von[k], bis[k]):
            p = np.zeros((a.size, 3))
            p[:, i], p[:, j], p[:, k] = a.ravel(), b.ravel(), wo
            seiten.append(p)
    return np.vstack(seiten)


def zeile(arm, blick, winkel):
    """Alle Werte einer Haltung als Text, je mit dem Gegenstand, für den sie am schlechtesten sind."""
    hart = {was: arm.flaeche(winkel, was) for was in GEGENSTAENDE} if arm.schief(winkel) < 45.0 else {"Flasche 30 cm": arm.flaeche(winkel)}      # hängend hält er nichts
    aussen, vorn, kreis = np.max([umriss(p) for p in hart.values()], axis=0)
    nah, wozu = min(zum_koerper(arm, p) for p in hart.values())
    momente, zug = arm.momente(winkel)
    haengt = np.vstack(list(arm.flaeche(np.zeros(6)).values()))
    weg = blick.verdeckt(np.vstack(list(hart["Flasche 30 cm"].values())), haengt)
    return (f"{100 * aussen:5.1f} {100 * vorn:5.1f} {100 * kreis:6.1f}   {100 * nah:5.1f} {wozu:10.10s} {100 * (momente / DAUER).max():4.0f} %  {2 * zug:4.2f} kg·m  {100 * weg:4.0f} %"
            f"   {arm.schief(winkel):3.0f}°")


KOPF = f"{'':20s} außen  vorn  Kreis   Abstand zu      Moment  Zug vorn  L2 blind  schief"


def suche(arm, schritt=5):
    """Alle Haltungen mit aufrechtem Gegenstand, die 2 cm Luft zum Körper lassen und nicht breiter sind als hängende Arme."""
    raster = [np.radians(np.arange(a, b + 1e-6, schritt)) for a, b in np.degrees(arm.grenzen[1:4])]
    gefunden, grob = [], {g: p[::12] for g, p in arm.netz.items()}
    for vier in ((0.0, j2, j3, j4) for j2 in raster[0] for j3 in raster[1] for j4 in raster[2]):          # J1 dreht wie J3, solange der Oberarm hängt
        if (winkel := arm.aufrecht(vier)) is None:
            continue
        lagen = arm.lagen(winkel)
        hand = lagen["arm_grasp_point"][1] + arm.fuss
        if not (-0.15 < hand[0] < 0.33 and hand[1] > -0.29 and hand[2] > 0.35) or abs(hand[0]) < 0.17 and abs(hand[1]) < 0.20:
            continue
        punkte = {g: p @ lagen[g][0].T + lagen[g][1] + arm.fuss for g, p in grob.items()}
        punkte["Tasse"] = hand + np.array([(0.042 * math.cos(r), 0.042 * math.sin(r), 0.0) for r in np.linspace(0, 2 * math.pi, 16)])
        aussen, vorn, kreis = umriss(punkte)
        if aussen < 0.315 and kreis < 0.345 and zum_koerper(arm, punkte)[0] > 0.02:
            gefunden.append((vorn, winkel))
    return [w for _, w in sorted(gefunden, key=lambda g: g[0])]


def geneigt(grad, griff):
    """Dieselbe Haltung mit einem Greifer, der beim Zugreifen um griff Grad nach unten zeigte: Der Gegenstand bleibt senkrecht."""
    *vorher, j4, j5, _ = grad
    return (*vorher, j4 + griff / 4, j5, 90 - griff - j4 - griff / 4)


def huelle(arm, grad):
    """Ecken der linken Hand mit Gegenstand von oben, ab der Radachse, und (tiefster, höchster Punkt)."""
    from scipy.spatial import ConvexHull
    lagen = [geneigt(grad, griff) for griff in (0, 10, 20, 30, 40)]
    punkte = np.vstack([np.vstack(list(arm.flaeche(np.radians(w), was).values())) for w in lagen for was in GEGENSTAENDE]) * [1, -1, 1] - [ACHSE, 0, 0]
    ecken, vorn = punkte[ConvexHull(punkte[:, :2]).vertices][:, :2], punkte[punkte[:, 0] > 0.05]
    return ecken[ecken[:, 0] > 0.0], (vorn[:, 2].min(), vorn[:, 2].max())


def main():
    lesen = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lesen.add_argument("--arm", required=True, help="Ordner des Arm-Repos in der eingebundenen Version")
    lesen.add_argument("--haltung", action="append", default=[], metavar="J1,..,J6", help="Winkel in Grad")
    lesen.add_argument("--suche", action="store_true")
    lesen.add_argument("--huelle", action="store_true")
    wahl = lesen.parse_args()
    arm = Arm(wahl.arm)
    if wahl.huelle:
        ecken, hoehe = huelle(arm, HALTUNGEN["tragen beim Fahren"])
        print("Ecken ab der Radachse (x, y):", ", ".join(f"({x:.3f}, {y:.3f})" for x, y in ecken))
        return print(f"Höhe {hoehe[0]:.2f} bis {hoehe[1]:.2f} m, weitester Punkt {np.hypot(*ecken.T).max():.3f} m von der Radachse")
    blick = Blick(arm)
    reihe = {h: [float(v) for v in h.split(",")] for h in wahl.haltung} or HALTUNGEN
    if wahl.suche:
        reihe = {",".join(f"{v:.0f}" for v in np.degrees(w)): np.degrees(w) for w in suche(arm)[:12]}
    elif not wahl.haltung:
        reihe |= {f"  Greifer {g}° geneigt": geneigt(HALTUNGEN["tragen beim Fahren"], g) for g in (20, 40)}
    print(KOPF)
    for name, grad in reihe.items():
        print(f"{name:20s} {zeile(arm, blick, np.radians(grad))}")


if __name__ == "__main__":
    main()
