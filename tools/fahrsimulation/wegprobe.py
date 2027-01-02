"""Viele Fahrten in einer Minute: echter Planer, echte Türregel, echte Schutzregel, Regler und Roboter als Rechenmodell.

Aufruf: python3 wegprobe.py <welt.json> [--fahrten 40] [--saat 1] [--kerne 4] [--ausfuehrlich]

Mit --physik fährt der Roboter aus der 3D-Simulation: mit Reifen, Stützrollen und Schwellen, etwa zehnmal langsamer.
Mit --tische fährt er dahin, wo die Anfahrt an einen Tisch beginnt, und ist erst da, wenn er dort gerade steht.

Dazu eine verzogene Karte, eine ungenaue Ortung und Laserrauschen. Türklinken sieht der Unitree L2 (hier: wenige ungenaue
Punkte), ebenso alles andere, was nicht in der Ebene des kleinen Lasers steht: Schuhe, Tischplatten, Waschbecken. Davor
bremst sein Tempowächter, seine Haltezonen halten an, und seine Sperre ebenso, wenn ein Arm oder das Heck etwas zu nahe käme.
Mit --schuhe stehen bei jeder Reihe andere niedrige Dinge an den Wänden. Kein Ersatz für fahrt.py: Motoren, Reifen, AMCL und
die Takte von Nav2 fehlen. Gedacht, um in Sekunden zu sehen, WO ein Weg klemmt, bevor die langen Fahrten laufen.
"""
import argparse
import collections
import ctypes
import json
import math
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import yaml
from scipy.spatial import cKDTree

QUELLE = Path(__file__).resolve().parents[2] / "src"
for paket in ("homemy_navigation", "homemy_simulation", "homemy_lidar_bringup", "homemy_motion_gate", "homemy_l2"):
    sys.path.insert(0, str(QUELLE / paket))
if os.environ.get("WEGPROBE_VERSUCH"):                    # eine andere Fassung der Pakete, zum Vergleichen
    sys.path.insert(0, os.environ["WEGPROBE_VERSUCH"])
from homemy_l2.governor import Governor  # noqa: E402
from homemy_l2.latch import ARM_MARGIN, SPARE_ANGLE  # noqa: E402
from homemy_l2.obstacles import LOOK_AHEAD, LOOK_ROUND, arms_free  # noqa: E402
from homemy_l2.robot_model import BODY_MODEL, RobotModel, load_body  # noqa: E402
from homemy_l2.shapes import Shape  # noqa: E402
from homemy_l2.zones import AXLE, stopping_angle, stopping_distance, zones  # noqa: E402
from homemy_lidar_bringup.scan_grid import drop_points_in_the_air, smooth_near  # noqa: E402
from homemy_motion_gate.behind_the_struts import BehindTheStruts  # noqa: E402
from homemy_motion_gate.protection_core import FootprintGuard, Outline, SteadyScan, _hull  # noqa: E402
from homemy_navigation.another_way import Floor  # noqa: E402
from homemy_navigation.door_path import DoorPath, Limits, WayBack, carried, seen_by_the_l2_alone  # noqa: E402
from homemy_navigation.gone import Gone  # noqa: E402
from homemy_navigation.seen_before import SeenBefore  # noqa: E402
from homemy_navigation.spin_watch import SpinWatch  # noqa: E402
from homemy_simulation.home import Home, clear_opening  # noqa: E402
from homemy_simulation.lidar_faults import EDGES, LOST, with_faults  # noqa: E402
from homemy_simulation.world import FloorPlanWorld, RobotGeometry, raycast  # noqa: E402

GEOMETRIE = yaml.safe_load((QUELLE / "homemy_description/config/geometry.yaml").read_text())
NAV2 = yaml.safe_load((QUELLE / "homemy_navigation/config/nav2.yaml").read_text())
TOR = yaml.safe_load((QUELLE / "homemy_motion_gate/config/motion_gate.yaml").read_text())["motion_gate"]["ros__parameters"]
REGLER = NAV2["controller_server"]["ros__parameters"]["FollowPath"]
GENAU = NAV2["controller_server"]["ros__parameters"]["Door"]                  # für enge Türen
LANGSAM = NAV2["controller_server"]["ros__parameters"]["Turn"]                # wie GENAU, dreht halb so schnell, wo es eng ist
ZIELEN = NAV2["controller_server"]["ros__parameters"]["Aim"]                  # und so die letzten Grad, wo der Bogen keinen Platz hat
DURCH = NAV2["controller_server"]["ros__parameters"]["Through"]               # zwischen Pfosten und neben dem Blatt
RADSPUR = 0.3994                                                            # m zwischen den Mitten der Antriebsräder (homemy_drivebase)
UEBER = NAV2["controller_server"]["ros__parameters"]["Over"]                  # solange die Stützrollen auf einer Schwelle sein können
DA, AM_TISCH = (NAV2["controller_server"]["ros__parameters"][pruefer] for pruefer in ("goal_checker", "at_a_table"))          # wann Nav2 ein Ziel erreicht nennt
UMRISS = np.array(yaml.safe_load(NAV2["local_costmap"]["local_costmap"]["ros__parameters"]["footprint"]))
LIDAR = tuple(GEOMETRIE["lidar"][k] for k in ("x", "y")) if "lidar" in GEOMETRIE else (0.0694, 0.0)
L2, HALTEZONEN = (0.155 - AXLE, 0.0), [z for z in zones() if z.name in ("creep", "slow", "creep_back", "turn")]      # Rahmen des L2: Robotermitte
STRAHLEN, SCHRITT, KASTEN = 2160, 0.05, 0.03                      # Kästchen wie auf den Karten des Roboters (slam_toolbox.yaml)
# ROS_DOMAIN_ID der ersten Rechnung. Ab 102 liegen ihre Ports in dem Bereich, aus dem Linux jedem Programm welche gibt. Mit 180 und mehr kam der
# Planer in einem von vier Strängen nie zustande, und zehn Rechnungen fehlten (GitHub, 01.01.2027).
DOMAENE = 90
# So lange muss der Weg wieder frei sein, bevor es weitergeht: die Bewegungsfreigabe (clear_time_s) und der Halteriegel des L2. Ohne das
# kam der Roboter hier von einer Wand weg, an der er mit der ganzen Software zwei Minuten lang stand (25.12.2026).
WIEDER_AUF = {"Freigabe": TOR["clear_time_s"], "L2": 2.5, "L2 am Arm": 2.5}
# So lange rechnet die Türregel an einer Antwort, und so lange braucht ein Fahrbefehl bis zum Rad, in Schritten. Ohne das sah
# diese Rechnung nicht, dass der L2 den Roboter mit einem zu trägen Bogen in jeder zweiten engen Tür anhielt (24.12.2026).
ANTWORT, BEFEHL = (2, 7), 4
# So oft je Sekunde und so weit (m) springt die Ortung, während er fährt. Mit dem Wandern dazwischen sind das 1,7 cm Streuung je
# Achse, wie in 104 Fahrten der ganzen Software; dort sprang sie bei 3 % der Antworten über 2 cm, einmal 6,4 cm zwischen den Pfosten.
SPRUENGE = 0.27, 0.0092
# So oft zeigt ein Blick des L2 eine Klinke nicht, obwohl sie da ist, und so oft beginnt damit eine Zeit von 5 bis 12 s, in der er
# sie gar nicht zeigt: 4 von 15 Blicken in Fahrten der ganzen Software, einmal 10 s lang (24.12.2026). Solange sie hier jeder
# Blick zeigte, fiel nicht auf, dass die Türregel sie zu leicht vergaß.
UEBERSEHEN = 0.20, 0.05
# So oft meldet er das ganze Türblatt als vorstehend, weil ihm in dem Augenblick die Radlage oder ein frischer Blick des kleinen
# Lasers fehlt: auf langsamen Rechnern bis zu 30-mal in einer Minute. Die gemerkte Klinke wuchs dadurch von 13 auf 44 cm.
GANZES_BLATT = 0.15
# So genau (m) kennt er den Ort einer Klinke neben einem Arm, und so lange (s) bleibt ein Fehler. Näher als so weit (m) sieht er dort nichts mehr und behält, was er
# zuletzt gemessen hat. In 490 Vorbeifahrten der ganzen Software hielt er den Roboter bei 3,5 bis 4 cm in jeder vierten fest, bei 4 bis 4,5 in jeder zehnten und
# darüber nie, obwohl er 3 cm verlangt (1.1.2027).
IRRT_SICH = 0.009, 8.0, 0.05
# An so vielen engen Türen hält ihn etwas fest, irgendwo von 0,5 m davor bis 0,8 m dahinter und 1 bis 20 s lang (--anhalten).
ANHALTEN = 0.0
LASERFEHLER = EDGES, LOST      # wie in der ganzen Simulation: Punkte in der Luft neben Kanten, verlorene Strahlen (--sauberer-laser: keine)
AUFRAEUMEN = True           # aus mit --alles-bleibt
TRAEGT = False              # an mit --tragen: vor jedem Arm eine Hand mit Gegenstand, 0,50 bis 0,82 m über dem Boden
IN_DEN_HAENDEN = "both:bottle"                                    # mit --tragen und --physik, wie in homemy_simulation/carried.py
HAND = np.array(GEOMETRIE["carrying_hands"]["outline"])
WINKEL = -math.pi + np.arange(STRAHLEN) * 2 * math.pi / STRAHLEN
G = np.abs(np.degrees(WINKEL))
SICHT = ~(((G > 71.5) & (G < 77.5)) | ((G > 125.5) & (G < 139.5)) | ((G > 156.0) & (G < 161.5)))


def lagen(p, x, y, g):
    """Punkte aus dem Rahmen einer Lage in den darüber."""
    c, s = math.cos(g), math.sin(g)
    p = np.asarray(p, dtype=float)
    return np.stack([x + c * p[..., 0] - s * p[..., 1], y + s * p[..., 0] + c * p[..., 1]], axis=-1)


def dicht(weg, schritt=0.02):
    w = np.asarray(weg, dtype=float)
    lauf = np.r_[0.0, np.cumsum(np.hypot(*np.diff(w, axis=0).T))]
    gut = np.r_[True, np.diff(lauf) > 1e-9]
    t = np.append(np.arange(0.0, lauf[-1], schritt), lauf[-1])
    return np.stack([np.interp(t, lauf[gut], w[gut, i]) for i in (0, 1)], axis=1)


def rand(vieleck, abstand):
    return np.vstack([a + (b - a) * np.linspace(0, 1, max(2, int(np.hypot(*(b - a)) / abstand)), endpoint=False)[:, None]
                      for a, b in zip(vieleck, np.roll(vieleck, -1, axis=0))])


def sockelrand(abstand):
    """Der Sockel ohne die Arme: Nur er kommt an ein flaches Schuhregal heran, die Arme hängen 34 cm darüber."""
    u, r = GEOMETRIE["base_outline"], GEOMETRIE["base_outline"]["corner_radius"]
    mitten = [(u["x_max"] - r, u["y_half"] - r, 0), (u["x_min"] + r, u["y_half"] - r, 90), (u["x_min"] + r, r - u["y_half"], 180), (u["x_max"] - r, r - u["y_half"], 270)]
    return rand(np.array([(x + r * math.cos(math.radians(a + d)), y + r * math.sin(math.radians(a + d))) for x, y, a in mitten for d in range(0, 91, 15)]), abstand)


def _quader(x0, x1, y0, y1, z0, z1):
    """Eine Form für den L2. x von der Achse aus; er selbst rechnet von der Robotermitte."""
    return Shape("box", np.eye(3), np.array([(x0 + x1) / 2 + AXLE, (y0 + y1) / 2, (z0 + z1) / 2]), np.array([x1 - x0, y1 - y0, z1 - z0]))


def was_der_arm_trifft():
    """Arme, und was sie tragen, und der Rumpf, der beim Drehen ausschwenkt: wie der L2 sie kennt."""
    arm, hand = GEOMETRIE["hanging_arms"], GEOMETRIE["carrying_hands"]
    beide = lambda x0, x1, innen, aussen, unten, oben: [_quader(x0, x1, *sorted((s * innen, s * aussen)), unten, oben) for s in (1, -1)]          # noqa: E731
    bewegt = beide(arm["x_min"], arm["x_max"], arm["y_inner"], arm["y_outer"], arm["z_bottom"], arm["z_top"])
    if TRAEGT:
        bewegt += beide(HAND[:, 0].min(), 0.135, *HAND[HAND[:, 0] < 0.15, 1][[-1, 0]], hand["z_bottom"], hand["z_top"])
        bewegt += beide(0.135, HAND[:, 0].max(), 0.19, 0.28, hand["z_bottom"], hand["z_top"])
    return bewegt, RobotModel(load_body(QUELLE.parent / BODY_MODEL), None).outline()


def arm_haelt(fahrt, drehung, frei):
    """Hält die Sperre des L2 diesen Befehl an, weil ein Arm oder das Heck etwas zu nahe käme (latch.Latch._arms_stop)? Rückwärts nie: Dort ist er gerade gekommen."""
    vorn, links, rechts = frei
    braucht = max(0.0, stopping_angle(drehung) - SPARE_ANGLE) if abs(drehung) > 0.001 else 0.0
    return fahrt > -0.001 and (fahrt > 0.001 and vorn < stopping_distance(fahrt) + ARM_MARGIN or (links if drehung > 0 else rechts) < braucht)


class Wohnung:
    """Grundriss auf Laserhöhe, dazu Räume mit Fahrzielen."""

    def __init__(self, datei, tuerbreite=None, physik=False, rollen=None, schuhe=0, rng=None):
        daten = json.loads(Path(datei).read_text())
        self.daten, self.rollen, self.koerper = daten if physik else None, rollen, None
        self.hoehe = GEOMETRIE["lidar"]["z"] if "z" in GEOMETRIE.get("lidar", {}) else 0.164
        if tuerbreite:                                              # die engen Türen von zuhause_2 auf ein anderes Maß
            for t in daten["doors"]:
                if t["name"] == "Küchentür":
                    t["box"][2] = 1.68 - tuerbreite
                if t["name"] == "Badtür":
                    t["box"][3] = 3.33 + tuerbreite
        geo = RobotGeometry.from_yaml_dict(GEOMETRIE)
        if daten.get("format") == 2:
            heim = Home(daten)
            plan = heim.floor_plan(self.hoehe)
            self.welt = FloorPlanWorld(geo, daten["start"], plan["rooms"], plan["doors"], plan["furniture"])
            self.ziele = {k: tuple(r["ziel"]) for k, r in daten["rooms"].items() if "ziel" in r}
            self.tische = {k: tuple(t["start"]) for k, t in daten.get("tische", {}).items()}            # wo die Anfahrt an den Tisch beginnt
        else:
            self.welt = FloorPlanWorld.from_file(str(datei), geo)
            self.ziele = {"wohnzimmer": (3.0, 1.0, math.pi), "kueche": (6.2, 0.6, 0.0), "schlafzimmer": (8.3, 2.2, 0.0)}
        self.kisten = np.array([[*b.min(0), *b.max(0)] for b in self.welt.obstacles])
        self.stufen = [b["box"] for b in daten.get("floor_patches", []) if b["height"] >= 0.003]            # Schwellen und Teppiche, die der Lagesensor spürt
        self.nur_karte = np.empty((0, 4))                           # stand nur beim Kartieren da: x0, y0, x1, y1
        # Was nur der L2 sieht: über oder unter der Ebene des kleinen Lasers, höchstens so hoch wie der Roboter. Klinken zählen für sich.
        hoch = GEOMETRIE["hanging_arms"]["z_bottom"]
        neben = [(*b[:4], b[5] > hoch) for k in daten.get("bodies", []) if k["name"] != "Türklinken" for b in k.get("boxes", [])
                 if len(b) > 5 and b[5] > 0.02 and b[4] < 1.40 and not b[4] <= self.hoehe <= b[5]]
        self.nur_l2 = np.array([b[:4] for b in neben]).reshape(-1, 4)
        if schuhe:
            mehr = self._schuhe(schuhe, rng)
            daten["bodies"] += [dict(name="Schuhe", farbe="#6b4a3a", boxes=[[*k, 0.0, 0.10]]) for k in mehr]
            neben, self.nur_l2 = neben + [(*k, False) for k in mehr], np.vstack([self.nur_l2, np.reshape(mehr, (-1, 4))])
        self.fuer_arme = np.array([b[4] for b in neben], dtype=bool)                            # so hoch, dass auch ein Arm daran käme
        hand = GEOMETRIE["carrying_hands"]
        auf_handhoehe = [b[:4] for k in daten.get("bodies", []) if k["name"] != "Türklinken" for b in k.get("boxes", [])
                         if len(b) > 5 and b[5] > hand["z_bottom"] and b[4] < hand["z_top"] and not b[4] <= self.hoehe <= b[5]]
        self.fuer_haende = np.array(auf_handhoehe).reshape(-1, 4)[:, [0, 2, 1, 3]]
        flaechen = [np.stack(np.meshgrid(np.r_[np.arange(x0, x1, 0.03), x1], np.r_[np.arange(y0, y1, 0.03), y1]), -1).reshape(-1, 2) for x0, x1, y0, y1 in self.nur_l2]
        self.flaechen = np.vstack([np.empty((0, 2)), *flaechen])
        self.klinken = np.array([b[:4] for k in daten.get("bodies", []) if k["name"] == "Türklinken" for b in k["boxes"]]).reshape(-1, 4)
        # Der L2 sieht sie mit seinem Rauschen bis zu 0,5 cm größer; hier in der Mitte davon.
        self.klinkenpunkte = np.array([(x, y) for x0, x1, y0, y1 in self.klinken for x in np.linspace(x0, x1, 7) for y in (y0 - 0.0025, y1 + 0.0025)]).reshape(-1, 2)
        self.klinkenpunkte = np.vstack([self.klinkenpunkte, self.flaechen])                     # davor halten seine Haltezonen
        # Für seine Arme zählt auch die Höhe: die Klinken, die Flächen, und alles Hohe, das auch der kleine Laser sieht.
        oben = [b[5] for k in daten.get("bodies", []) if k["name"] != "Türklinken" for b in k.get("boxes", [])
                if len(b) > 5 and b[5] > 0.02 and b[4] < 1.40 and not b[4] <= self.hoehe <= b[5]] + [0.10] * schuhe
        mitte = [(b[4] + b[5]) / 2 for k in daten.get("bodies", []) if k["name"] == "Türklinken" for b in k["boxes"] for _ in range(14)]
        self.neben_arm = np.column_stack([self.klinkenpunkte, [*mitte, *(h for h, f in zip(oben, flaechen) for _ in f)]]) if len(self.klinkenpunkte) else np.empty((0, 3))
        arm = GEOMETRIE["hanging_arms"]
        hoch = [(*b[:4], min(1.0, b[5])) for k in daten.get("bodies", []) if k["name"] != "Türklinken" for b in k.get("boxes", [])
                if len(b) > 5 and b[4] < 1.0 and b[5] > arm["z_bottom"]] + [(x0, x1, y0, y1, 1.0) for x0, y0, x1, y1 in self.kisten]
        self.hohes = np.vstack([np.empty((0, 3)), *(np.column_stack([r, np.full(len(r), z)]) for x0, x1, y0, y1, z in hoch
                                                    for r in [rand(np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), 0.03)])])
        self.irrt = np.zeros((len(self.klinken), 2))                # so weit daneben (m, vor und links) hat der L2 jede Klinke zuletzt gemessen
        self.formen = None
        self.verdeckt = {}                                          # je Klinke: von wann bis wann der L2 sie nicht zeigt
        self.gemerkt = np.full(len(self.flaechen), -math.inf)       # je Stelle eines Möbels: wann der L2 sie zuletzt gesehen hat
        self.tueren = [clear_opening(d, [(k[0], k[2], k[1], k[3]) for k in self.kisten]) for d in self.welt.doors]

    def _schuhe(self, anzahl, rng, tiefen=(0.18, 0.32), frei=0.75):
        """Dinge an zufälligen Stellen der Wände. Daneben bleibt Platz zum Vorbeifahren, und vor keiner Tür liegt etwas im Weg."""
        tueren = [((d[0] + d[1]) / 2, (d[2] + d[3]) / 2, d[1] - d[0] < d[3] - d[2]) for d in self.welt.doors]
        gefunden = []
        for _ in range(4000):
            if len(gefunden) == anzahl:
                break
            x0, x1, y0, y1 = list(self.welt.rooms.values())[int(rng.integers(len(self.welt.rooms)))]
            tief, breit, an = rng.uniform(*tiefen), rng.uniform(0.20, 0.45), rng.uniform(0.005, 0.03)
            wand, laengs = int(rng.integers(4)), None
            if wand < 2:
                laengs = rng.uniform(y0, y1 - breit)
                k = (x0 + an, x0 + an + tief, laengs, laengs + breit) if wand == 0 else (x1 - an - tief, x1 - an, laengs, laengs + breit)
            else:
                laengs = rng.uniform(x0, x1 - breit)
                k = (laengs, laengs + breit, y0 + an, y0 + an + tief) if wand == 2 else (laengs, laengs + breit, y1 - an - tief, y1 - an)
            mitte = np.array([(k[0] + k[1]) / 2, (k[2] + k[3]) / 2])
            ecken = rand(np.array([[k[0], k[2]], [k[1], k[2]], [k[1], k[3]], [k[0], k[3]]]), 0.04)
            # An einer Wand steht es wirklich, und in den Raum hinein sind noch 75 cm frei, auch von anderen solchen Dingen.
            hinein = {0: 0.0, 1: math.pi, 2: math.pi / 2, 3: -math.pi / 2}[wand]
            vor, quer = np.array([math.cos(hinein), math.sin(hinein)]), np.array([-math.sin(hinein), math.cos(hinein)])
            platz = mitte + np.array([(tief / 2 + a) * vor + b * quer for a in np.arange(0.01, frei, 0.04) for b in np.linspace(-breit / 2 - 0.05, breit / 2 + 0.05, 7)])
            dinge = np.vstack([self.kisten, self.nur_l2[:, [0, 2, 1, 3]], np.reshape(gefunden, (-1, 4))[:, [0, 2, 1, 3]]])
            if self.abstand(ecken) < 0.004 or self.abstand(platz, dinge) == 0.0:
                continue
            if raycast(self.welt.obstacles, mitte, np.array([hinein + math.pi]), 5.0)[0] > tief / 2 + 0.06:
                continue
            # Nicht dort, wo er aus einer Tür kommt oder in sie hineinfährt, und an keinem Ziel.
            quer = [np.abs((ecken - t[:2])[:, 1 if t[2] else 0]).min() for t in tueren if np.abs((ecken - t[:2])[:, 0 if t[2] else 1]).min() < 1.3]
            if min(quer, default=9.0) < 0.33 or min(np.hypot(*(ecken - z[:2]).T).min() for z in self.ziele.values()) < 0.60:
                continue
            if gefunden and min(np.hypot(*(np.array([(g[0] + g[1]) / 2, (g[2] + g[3]) / 2]) - mitte)) for g in gefunden) < 1.2:
                continue
            gefunden.append(tuple(round(float(v), 3) for v in k))
        return gefunden

    def physik(self, x, y, g):
        """Der Roboter der 3D-Simulation mit der Achse bei x, y, oder nichts."""
        return None if self.daten is None else self._modell(x, y, g)

    def _modell(self, x, y, g):
        from homemy_simulation import mujoco_world
        with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
            json.dump(self.daten, f)
            f.flush()
            with tempfile.NamedTemporaryFile("w", suffix=".yaml") as gewicht:
                modell = yaml.safe_load((QUELLE / "homemy_simulation/config/mass_model.yaml").read_text())
                yaml.safe_dump(dict(modell, casters_mm=self.rollen or modell["casters_mm"]), gewicht)
                gewicht.flush()
                return mujoco_world.load(f.name, str(QUELLE / "homemy_description/config/geometry.yaml"), gewicht.name, start=[x, y, g],
                                         carries=IN_DEN_HAENDEN if TRAEGT else "")

    def abstand(self, punkte, kisten=None):
        """Kleinster Abstand der Punkte zu irgendetwas; 0 bei Berührung."""
        p, k = punkte[:, None, :], (self.kisten if kisten is None else kisten)[None]
        aussen = np.maximum(np.maximum(k[..., :2] - p, p - k[..., 2:]), 0.0)
        return float(np.sqrt((aussen ** 2).sum(-1)).min())

    def strahl(self, auge, winkel, weit):
        """Entfernung bis zum ersten Hindernis in Höhe des kleinen Lasers. Mit Physik rechnet sie das: Bei vielen Körpern
        dauerte ein Bild sonst eine Zehntelsekunde."""
        if self.daten is None:
            return raycast(self.welt.obstacles, auge, winkel, weit)
        from homemy_simulation import mujoco_world
        if self.koerper is None:
            self.koerper = self._modell(*self.welt.start)
        ecken = np.stack([np.cos(winkel), np.sin(winkel), np.zeros(len(winkel))], axis=1)
        return mujoco_world.cast(self.koerper.model, self.koerper.data, (*auge, self.hoehe), ecken, (mujoco_world.HOME,), weit)

    def scan(self, x, y, g, rng, rauschen=0.01):
        """Punkte relativ zur Achse, wie der STL-27L sie nach Maske und Glättung liefert."""
        r = with_faults(self.strahl(lagen(np.array(LIDAR), x, y, g), WINKEL + g, 12.0), 11.9, rng, *LASERFEHLER)
        r = drop_points_in_the_air(np.where(r < 11.9, r + rng.normal(0.0, rauschen, STRAHLEN), np.nan), WINKEL[1] - WINKEL[0])
        r = smooth_near(r)
        gut = SICHT & np.isfinite(r) & (r > 0.05)
        return np.stack([LIDAR[0] + r[gut] * np.cos(WINKEL[gut]), r[gut] * np.sin(WINKEL[gut])], axis=1)


    def l2(self, x, y, g, rng, t):
        """Was der Filter des L2 von den Klinken als vorstehend meldet, relativ zur Achse: 1 bis 6 Punkte je sichtbarer Klinke.

        Hinter dem Roboter verdeckt der Turm die Sicht. Was der L2 dort bis 25 cm neben dem Roboter in den letzten 60 s von Möbeln gesehen hat,
        meldet sein Filter weiter (obstacles.py, _keep_near). Ohne das drehte HomeMY hier neben einer Tischecke, die er eben noch gesehen hatte, bis sein eigener
        L2 ihn festhielt (erfundene Wohnung 6, 29.12.2026)."""
        auge, aus = lagen(np.array(L2), x, y, g), [np.empty((0, 2))]
        for nummer, (x0, x1, y0, y1) in enumerate(self.klinken):
            weg = np.array([(x0 + x1) / 2, (y0 + y1) / 2]) - auge
            fern = math.hypot(*weg)
            bis = self.verdeckt.get(nummer, (0.0, 0.0))
            if not bis[0] <= t < bis[1] and rng.random() < UEBERSEHEN[1]:
                bis = self.verdeckt[nummer] = t, t + rng.uniform(5.0, 12.0)
            if bis[0] <= t < bis[1] or rng.random() < UEBERSEHEN[0] or math.cos(math.atan2(weg[1], weg[0]) - g) < -0.2:
                continue
            if fern < 3.0 and self.strahl(auge, np.array([math.atan2(weg[1], weg[0])]), 4.0)[0] > fern - 0.02:
                n = rng.integers(1, 7)
                aus.append(np.stack([rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)], 1) + rng.normal(0.0, 0.007, (n, 2)))
        welche = np.flatnonzero(np.hypot(*(self.flaechen - auge).T) < 2.5)
        if len(welche):                                             # groß und deutlich: Die übersieht er kaum
            nah = self.flaechen[welche]
            weg = nah - auge
            winkel, fern = np.arctan2(weg[:, 1], weg[:, 0]), np.hypot(*weg.T)
            vorn = np.cos(winkel - g) > -0.2
            frei = vorn & (self.strahl(auge, winkel, 4.0) > fern - 0.02) & (rng.random(len(nah)) < 0.7)
            self.gemerkt[welche[frei]] = t
            hinten, links = (nah - (x, y)) @ (-math.cos(g), -math.sin(g)), (nah - (x, y)) @ (-math.sin(g), math.cos(g))
            daneben = np.hypot(np.maximum(np.abs(hinten - 0.09) - 0.20, 0.0), np.maximum(np.abs(links) - 0.31, 0.0)) < 0.25
            da = frei | ~vorn & daneben & (t - self.gemerkt[welche] < 60.0)
            aus.append(nah[da] + rng.normal(0.0, 0.007, (int(da.sum()), 2)))
        p = np.vstack(aus) - (x, y)
        c, s = math.cos(g), math.sin(g)
        p = p @ np.array([[c, -s], [s, c]])
        if rng.random() < GANZES_BLATT:
            alles = self.scan(x, y, g, rng)
            p = np.vstack([p, alles[np.hypot(alles[:, 0], alles[:, 1]) < 1.6] + rng.normal(0.0, 0.005, (int((np.hypot(alles[:, 0], alles[:, 1]) < 1.6).sum()), 2))])
        return p


    def arme_frei(self, x, y, g, rng, sicht, in_der_tuer):
        """(m vorwärts, rad links, rad rechts), bis ein Arm oder das Heck etwas zu nahe kommt: die Regel des L2 selbst (obstacles.arms_free). In einer gemessenen Tür
        bewacht er nur, was vorsteht, und überlässt Pfosten und Blatt dem kleinen Laser. Bis 1.1.2027 fehlte das hier. Die Türregel plante an Klinken mit 1 cm,
        der L2 verlangt dort 3, und nur die langen Fahrten zeigten es.
        """
        c, s = math.cos(g), math.sin(g)
        # Was beim Drehen in die Reichweite von Armen und Heck kommt, und was ihnen voraus liegt: mehr spielt bei diesem Tempo keine Rolle.
        nah = lambda p: p[(np.hypot(p[:, 0], p[:, 1]) < 0.47) | (np.abs(p[:, 1]) < 0.36) & (np.abs(p[:, 0] - 0.15) < 0.35)]                 # noqa: E731
        von_hier = lambda p: np.column_stack([(p[:, :2] - (x, y)) @ np.array([[c, -s], [s, c]]), p[:, 2]])              # noqa: E731
        dinge, zahl = von_hier(self.neben_arm), 14 * len(self.klinken)
        if zahl:
            k = dinge[:zahl].reshape(-1, 14, 3)
            arm = GEOMETRIE["hanging_arms"]
            weg = np.hypot(np.maximum(np.maximum(arm["x_min"] - k[..., 0], k[..., 0] - arm["x_max"]), 0.0), np.maximum(np.abs(k[..., 1]) - arm["y_outer"], 0.0)).min(axis=1)
            neu = self.irrt + rng.normal(0.0, IRRT_SICH[0] * math.sqrt(0.4 / IRRT_SICH[1]), self.irrt.shape) - self.irrt * 0.2 / IRRT_SICH[1]      # alle 0,2 s
            self.irrt = np.where((weg > IRRT_SICH[2])[:, None], neu, self.irrt)
            dinge[:zahl, :2] += np.repeat(self.irrt, 14, axis=0)
        laser = np.column_stack([sicht, np.full(len(sicht), self.hoehe)])
        dinge = np.vstack([nah(dinge), nah(laser[sicht[:, 0] < -0.38]) if in_der_tuer else np.vstack([nah(laser), nah(von_hier(self.hohes))])])
        if not len(dinge):
            return LOOK_AHEAD, LOOK_ROUND, LOOK_ROUND
        self.formen = self.formen or was_der_arm_trifft()
        return arms_free(dinge + (AXLE, 0.0, 0.0), *self.formen)

    @staticmethod
    def strahlen(punkte):
        """(Winkel, Entfernungen) aus den Punkten eines Bildes, wie sie der Laser selbst misst."""
        p, r = punkte - np.array(LIDAR), np.full(STRAHLEN, np.nan)
        r[np.round((np.arctan2(p[:, 1], p[:, 0]) - WINKEL[0]) / (WINKEL[1] - WINKEL[0])).astype(int) % STRAHLEN] = np.hypot(p[:, 0], p[:, 1])
        return WINKEL, r


class Verzug:
    """Wie die gespeicherte Karte neben der Wohnung liegt: etwas gedreht und um wenige Zentimeter gewellt."""

    def __init__(self, rng, start):
        self.start, self.dreh = np.array(start[:2]), math.radians(rng.normal(0.0, 1.0))
        self.welle = [(rng.normal(0.0, 0.015, 2), rng.uniform(0.6, 1.4, 2) * rng.choice([-1, 1], 2), rng.uniform(0, 6.28)) for _ in range(3)]

    def karte(self, p):
        p = np.asarray(p, dtype=float)
        q = lagen(p - self.start, 0.0, 0.0, self.dreh)
        return q + sum(a * np.sin((p * k).sum(-1, keepdims=True) + f) for a, k, f in self.welle)


class EigeneKarte:
    """Die Karte, die der Roboter mit fahrt.py selbst gemacht hat, und wie sie neben der Wohnung liegt.

    Auf der gerechneten Karte sieht man jede Wand ganz. Auf der eigenen blieben neben einer Tür am Ende des Flurs nur 6 und
    15 cm Wand, und daran scheiterte die Türregel, obwohl hier 66 von 66 Fahrten gelangen (25.12.2026).
    """

    def __init__(self, lager, wohnung):
        lager = Path(lager).expanduser()
        ordner = max((lager / "speicher" / "maps" / "wohnung").glob("*/map.yaml")).parent
        self.angaben = yaml.safe_load((ordner / "map.yaml").read_text())
        with open(ordner / self.angaben["image"], "rb") as datei:
            zeilen = []
            while len(zeilen) < 3:
                zeile = datei.readline()
                zeilen += [] if zeile.startswith(b"#") else [zeile]
            breite, hoehe = map(int, zeilen[1].split())
            self.bild = np.frombuffer(datei.read(), np.uint8).reshape(hoehe, breite)[::-1]
        kasten, self.null = self.angaben["resolution"], np.array(self.angaben["origin"][:2])
        y, x = np.nonzero((255 - self.bild.astype(float)) / 255 > self.angaben["occupied_thresh"])
        self.waende = self.null + (np.stack([x, y], 1) + 0.5) * kasten
        self.start = np.array(json.loads((lager / "lage.json").read_text())["start_karte"], dtype=float)
        self.dreh = -self.start[2]
        self._vermessen(wohnung)

    def _vermessen(self, wohnung):
        """Um wie viel die Karte an jeder Stelle neben den Wänden ringsum liegt: Daran richtet sich dort auch die Ortung aus."""
        punkte, quer = [], []
        for x0, y0, x1, y1 in wohnung.kisten:
            if max(x1 - x0, y1 - y0) > 0.4:
                for a, b, n in (((x0, y0), (x1, y0), 1), ((x0, y1), (x1, y1), 1), ((x0, y0), (x0, y1), 0), ((x1, y0), (x1, y1), 0)):
                    k = max(2, round(math.dist(a, b) / 0.03))
                    punkte.append(np.linspace(a, b, k))
                    quer += [n] * k
        punkte, quer = np.vstack(punkte), np.array(quer)
        weite, naechste = cKDTree(self.waende).query(lagen(punkte - self.start[:2], 0.0, 0.0, self.dreh))
        zurueck = lagen(self.waende[naechste], *self.start)              # die nächste belegte Stelle der Karte, in der Wohnung
        self.gitter = np.array([(x, y) for x0, x1, y0, y1 in wohnung.welt.rooms.values()
                                for x in np.arange(x0, x1 + 0.3, 0.3) for y in np.arange(y0, y1 + 0.3, 0.3)])
        self.neben = np.zeros_like(self.gitter)
        for i, g in enumerate(self.gitter):
            nah = (np.hypot(*(punkte - g).T) < 2.0) & (weite < 0.12)
            for n in (0, 1):
                eine = nah & (quer == n)
                self.neben[i, n] = np.median(zurueck[eine, n] - punkte[eine, n]) if eine.sum() > 20 else 0.0
        self.baum = cKDTree(self.gitter)

    def karte(self, p):
        p = np.asarray(p, dtype=float)
        weite, nah = self.baum.query(p, k=6)
        gewicht = np.exp(-(weite / 0.3) ** 2) + 1e-9
        versatz = (self.neben[nah] * gewicht[..., None]).sum(-2) / gewicht.sum(-1)[..., None]
        return lagen(p + versatz - self.start[:2], 0.0, 0.0, self.dreh)


class Halt:
    """Ein absichtlicher Halt an einer engen Tür, wie ihn der Riegel des L2 macht. Jeder zweite sperrt auch rückwärts."""

    def __init__(self, wohnung, rng):
        self.rng, self.tueren = rng, [t for t in wohnung.tueren if max(t[1] - t[0], t[3] - t[2]) < 0.75]
        self.tuer, self.stelle, self.dauer, self.auch_zurueck, self.seit = None, None, 0.0, False, None

    def haelt(self, t, x, y, v):
        for tuer in self.tueren:
            x0, x1, y0, y1 = tuer
            laengs = x - (x0 + x1) / 2 if x1 - x0 < y1 - y0 else y - (y0 + y1) / 2
            if math.hypot(x - (x0 + x1) / 2, y - (y0 + y1) / 2) > 1.0:
                self.tuer = None if self.tuer is tuer else self.tuer
                continue
            if self.tuer is not tuer:                                   # er kommt gerade erst in ihre Nähe
                self.tuer, self.her, self.seit = tuer, math.copysign(1.0, laengs), None
                self.stelle = self.rng.uniform(-0.5, 0.8) if self.rng.random() < ANHALTEN else 9.9
                self.dauer, self.auch_zurueck = self.rng.uniform(1.0, 20.0), self.rng.random() < 0.5
            if self.seit is None and -self.her * laengs >= self.stelle:
                self.seit = t
            return self.seit is not None and t - self.seit < self.dauer and (v >= 0.0 or self.auch_zurueck)
        return False


def mit_mir_enden():
    """Endet dieses Programm, enden auch die von Nav2. Übrig gebliebene beantworteten die nächste Reihe mit ihrer alten Karte (25.12.2026)."""
    ctypes.CDLL(None).prctl(1, signal.SIGKILL)          # 1: PR_SET_PDEATHSIG


class Planer:
    """map_server und planner_server von Nav2 mit den echten Einstellungen, auf einer Karte aus dem Grundriss oder der eigenen."""

    def __init__(self, wohnung, verzug, rng, domain, werte):
        os.environ["ROS_DOMAIN_ID"] = str(domain)
        import rclpy
        import rclpy.signals
        from nav2_msgs.action import ComputePathToPose
        from rclpy.action import ActionClient
        self.rclpy, self.art = rclpy, ComputePathToPose
        self.ordner = tempfile.TemporaryDirectory(prefix="wegprobe-")
        ordner = Path(self.ordner.name)
        if hasattr(verzug, "bild"):
            bild, self.null, self.waende = verzug.bild.copy(), verzug.null, verzug.waende
        else:
            bild = self._zeichnen(wohnung, verzug, rng)
        # Der Planer kennt, was nur der L2 sieht, aus dessen Schicht der Kostenkarte; die Türregel kennt es nicht von der Karte.
        z = ((verzug.karte(wohnung.flaechen) - self.null) / KASTEN).astype(int) if len(wohnung.flaechen) else np.empty((0, 2), int)
        z = self.nur_l2 = z[(z >= 0).all(1) & (z < bild.shape[::-1]).all(1)]
        gemalt = np.where(bild == 0, 100, np.where(bild == 254, 0, -1))
        bild[z[:, 1], z[:, 0]] = 0
        (ordner / "karte.pgm").write_bytes(f"P5\n{bild.shape[1]} {bild.shape[0]}\n255\n".encode() + bild[::-1].tobytes())
        (ordner / "karte.yaml").write_text(yaml.safe_dump(dict(
            image="karte.pgm", resolution=KASTEN, origin=[float(self.null[0]), float(self.null[1]), 0.0], negate=0,
            occupied_thresh=0.65, free_thresh=0.196, mode="trinary")))          # wie die Karten des Roboters: Unbekanntes ist nicht frei
        p = json.loads(json.dumps(NAV2))
        for pfad, wert in werte.items():
            *weg, letzter = pfad.split(".")
            ziel = p
            for k in weg:
                ziel = ziel.setdefault(k, {})
            ziel[letzter] = wert
        p["map_server"] = {"ros__parameters": {"yaml_filename": str(ordner / "karte.yaml"), "topic_name": "map", "frame_id": "map"}}
        (ordner / "werte.yaml").write_text(yaml.safe_dump(p))
        self.namen = p["planner_server"]["ros__parameters"]["planner_plugins"]
        self.log = open(ordner / "log.txt", "w")
        self.prozesse = []
        datei = ["--ros-args", "--params-file", str(ordner / "werte.yaml")]
        nav2 = "/opt/ros/jazzy/lib/"
        self._los("/opt/ros/jazzy/lib/tf2_ros/static_transform_publisher", "--frame-id", "map", "--child-frame-id", "base_link")
        self._los(nav2 + "nav2_map_server/map_server", *datei)
        self._los(nav2 + "nav2_planner/planner_server", *datei)
        self._los(nav2 + "nav2_lifecycle_manager/lifecycle_manager", "--ros-args", "-r", "__node:=wegprobe_lm", "-p", "autostart:=true",
                  "-p", "node_names:=['map_server','planner_server']", "-p", "bond_timeout:=0.0")
        rclpy.init(signal_handler_options=rclpy.signals.SignalHandlerOptions.NO)     # sonst rechnet ein Abbruch ohne Planer weiter
        self.knoten = rclpy.create_node("wegprobe")
        from map_msgs.msg import OccupancyGridUpdate
        # Was der Laser auf der Karte nicht mehr findet, nimmt die Ortung heraus (gone.py): für den Planer und die Türregel.
        self.engstellen = Gone(gemalt, bild.shape[1], bild.shape[0], KASTEN, self.null)
        self.fort = self.engstellen if AUFRAEUMEN else None
        self.stueck, self.meldung = OccupancyGridUpdate, self.knoten.create_publisher(OccupancyGridUpdate, "/map_updates", 1)
        self.kunde = ActionClient(self.knoten, ComputePathToPose, "/compute_path_to_pose")
        frist = time.time() + 60.0
        erstes, zweites = list(wohnung.ziele.values())[:2]
        while self.weg(verzug.karte(erstes[:2]), verzug.karte(zweites[:2])) is None:
            if time.time() > frist:                         # sonst zählte jede Fahrt als „kein Weg“ (überlasteter Start, 24.12.2026)
                self.ende()
                raise RuntimeError("Der Planer von Nav2 nennt nach 60 s keinen Weg zwischen den ersten beiden Zielen")
            time.sleep(0.3)

    def blick(self, auge, richtung, weiten):
        """Ein Blick des Lasers von einer sicheren Lage. Ist etwas fort, erfährt es der Planer, und die Türregel bekommt die übrigen Wände."""
        if self.fort is None or not self.fort.look(auge, WINKEL[0] + richtung, WINKEL[1] - WINKEL[0], weiten):
            return None
        return self._melden()

    def boden(self):
        """Wo die Karte freien Boden zeigt, wie floor_of im Knoten der Türregel."""
        return Floor(self.engstellen.free(), tuple(self.engstellen.origin), self.engstellen.resolution)

    def schliessen(self, linien):
        """Was die Türregel in Ruhe lässt (DoorPath.shut), zählt für den Planer als Wand, wie bei localization_manager_node."""
        return self._melden() if self.engstellen.close(linien) else None

    def _melden(self):
        spalte, zeile, zellen = self.engstellen.update()
        z = self.nur_l2 - (spalte, zeile)
        z = z[(z >= 0).all(1) & (z < zellen.shape[::-1]).all(1)]
        zellen[z[:, 1], z[:, 0]] = 100                              # dort sieht der kleine Laser immer hindurch, der L2 nicht
        meldung = self.stueck(x=spalte, y=zeile, width=zellen.shape[1], height=zellen.shape[0], data=zellen.ravel().tolist())
        meldung.header.frame_id = "map"
        self.meldung.publish(meldung)
        return self.engstellen.walls()

    def _zeichnen(self, wohnung, verzug, rng):
        ecken = []
        for x0, y0, x1, y1 in np.vstack([wohnung.kisten, wohnung.nur_karte]):
            ecken.append(rand(np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]), 0.01))
        p = np.vstack(ecken)
        raeume = list(wohnung.welt.rooms.values()) + wohnung.tueren
        nah = np.zeros(len(p), dtype=bool)
        for x0, x1, y0, y1 in raeume:                       # nur was ein Raum oder eine Tür zeigt, steht in der Karte
            nah |= (p[:, 0] > x0 - 0.012) & (p[:, 0] < x1 + 0.012) & (p[:, 1] > y0 - 0.012) & (p[:, 1] < y1 + 0.012)
        waende = verzug.karte(p[nah]) + rng.normal(0.0, 0.004, (int(nah.sum()), 2))
        self.null = waende.min(0) - 0.5 - rng.uniform(0, KASTEN, 2)
        breite, hoehe = np.ceil((waende.max(0) + 0.5 - self.null) / KASTEN).astype(int)
        bild = np.full((hoehe, breite), 205, np.uint8)
        for x0, x1, y0, y1 in raeume:
            gx, gy = np.meshgrid(np.arange(x0, x1, KASTEN / 3), np.arange(y0, y1, KASTEN / 3))
            z = ((verzug.karte(np.stack([gx.ravel(), gy.ravel()], 1)) - self.null) / KASTEN).astype(int)
            bild[z[:, 1], z[:, 0]] = 254
        z = ((waende - self.null) / KASTEN).astype(int)
        anzahl = np.zeros_like(bild, dtype=int)
        np.add.at(anzahl, (z[:, 1], z[:, 0]), 1)
        bild[anzahl >= 2] = 0
        y, x = np.nonzero(bild == 0)
        self.waende = np.stack([self.null[0] + (x + 0.5) * KASTEN, self.null[1] + (y + 0.5) * KASTEN], 1)
        return bild

    def _los(self, *befehl):
        self.prozesse.append(subprocess.Popen(befehl, stdout=self.log, stderr=self.log, start_new_session=True, preexec_fn=mit_mir_enden))

    def weg(self, von, nach):
        for name in self.namen:
            ziel = self.art.Goal(use_start=True, planner_id=name)
            for lage, q in ((ziel.start, von), (ziel.goal, nach)):
                lage.header.frame_id = "map"
                lage.pose.position.x, lage.pose.position.y, lage.pose.orientation.w = float(q[0]), float(q[1]), 1.0
            f = self.kunde.send_goal_async(ziel)
            self.rclpy.spin_until_future_complete(self.knoten, f, timeout_sec=3.0)
            griff = f.result()
            if griff is None or not griff.accepted:
                return None
            r = griff.get_result_async()
            self.rclpy.spin_until_future_complete(self.knoten, r, timeout_sec=3.0)
            if r.result() is not None and len(r.result().result.path.poses) > 2:
                return np.array([[q.pose.position.x, q.pose.position.y] for q in r.result().result.path.poses])
        return None

    def ende(self):
        for p in self.prozesse:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        self.knoten.destroy_node()
        self.rclpy.shutdown()
        self.log.close()
        self.ordner.cleanup()


def dahinter(a, b):
    """Die Lage b (x, y, Winkel), die im Rahmen a angegeben ist, dort angegeben, wo auch a angegeben ist."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], a[2] + b[2]


def radrahmen(karte, rad):
    """Wo auf der Karte die Radmessung beginnt, wenn beide dieselbe Lage nennen."""
    g = karte[2] - rad[2]
    x, y, _ = dahinter((0.0, 0.0, g), rad)
    return karte[0] - x, karte[1] - y, g


def fahren(wohnung, planer, verzug, rng, von, nach, tuerweg=True, frist=300.0, abstand=None, rutschen=(0.0, 0.0), wandern_mal=1.0, streuen=1.0,
           tisch=False):
    """Eine Fahrt. Gibt zurück: angekommen, Anläufe, kleinster Abstand, Klemmstellen, Türversatz, Dauer.

    rutschen: Streuung (m, rad), um die eine Schwelle den Roboter versetzt, ohne dass die Räder es merken.
    streuen: Er beginnt bis zu 12 cm und 17 Grad neben ``von``; 0: genau dort.
    tisch: Bei ``nach`` beginnt die Anfahrt an einen Tisch. Angekommen ist er erst, wenn er dort gerade steht. Sonst genügen 15 cm bis zum Ziel, ohne
    das letzte Eindrehen. Das fehlte hier, und so fiel nicht auf, dass er sich vor einem Tisch in 6 von 22 Fahrten festfuhr (1.1.2027).
    """
    u, arme = GEOMETRIE["base_outline"], GEOMETRIE["hanging_arms"]
    abstand = abstand or TOR["protection_margin_m"]
    ruhe = SteadyScan(TOR["protection_scans"], TOR["protection_scans_apart_m"], TOR["protection_neighbours"], TOR["protection_neighbours_apart_m"])
    schutz = FootprintGuard(Outline(u["x_min"], u["x_max"], u["y_half"], u["corner_radius"],
                                    (arme["x_min"], arme["x_max"], arme["y_outer"]), tuple(map(tuple, HAND)) if TRAEGT else ()), abstand,
                            TOR["protection_horizon_s"], min_lookahead_m=TOR["protection_min_lookahead_m"],
                            min_points=TOR["protection_min_points"])
    huelle = np.array(_hull(np.vstack([UMRISS, HAND, HAND * (1, -1)]))) if TRAEGT else UMRISS         # so kennt ihn der Regler (door_path_node)
    umriss, fein, sockel = rand(UMRISS, 0.015), rand(huelle, 0.01), sockelrand(0.015)
    haende = np.vstack([rand(HAND, 0.015), rand(HAND * (1, -1), 0.015)]) if TRAEGT else None
    arm = rand(np.array([[arme["x_min"], arme["y_outer"]], [arme["x_max"], arme["y_outer"]], [arme["x_max"], -arme["y_outer"]],
                         [arme["x_min"], -arme["y_outer"]]]), 0.015)
    zelle = NAV2["local_costmap"]["local_costmap"]["ros__parameters"]["resolution"]
    versatz = rng.uniform(0, zelle, 2)
    fehler, kein_anlauf = np.r_[rng.normal(0.0, 0.012, 2), math.radians(rng.normal(0.0, 0.4))], 0.0
    unruhe, wandern = wandern_mal * np.array([0.010, 0.010, math.radians(0.25)]), np.zeros(3)      # die Ortung wandert in 10 s um gut 1 cm

    def luft(x, y, g):
        haende_da = lagen(haende, x, y, g) if TRAEGT else None
        return min(wohnung.abstand(lagen(np.vstack([umriss, arm]), x, y, g)), wohnung.abstand(haende_da) if TRAEGT else 9.0,
                   wohnung.abstand(haende_da, wohnung.fuer_haende) if TRAEGT and len(wohnung.fuer_haende) else 9.0)

    for _ in range(50):                                                 # nicht näher als 5 cm an etwas: dorthin fährt er selbst nie
        x, y, g = von[0] + streuen * rng.uniform(-0.12, 0.12), von[1] + streuen * rng.uniform(-0.12, 0.12), von[2] + streuen * rng.uniform(-0.3, 0.3)
        if luft(x, y, g) > 0.05:
            break
    ziel, echt = verzug.karte(np.array(nach[:2])), wohnung.physik(x, y, g)
    weiter = dict(back_to_turn=float(os.environ["WEGPROBE_ZURUECK"])) if os.environ.get("WEGPROBE_ZURUECK") else {}        # Versuch: weiter als 30 cm zurück
    regel, zurueck, raeder, waechter = None, WayBack(Limits(**weiter)), SpinWatch(), Governor() if len(wohnung.klinkenpunkte) else None
    gesehen, stege = SeenBefore(), [BehindTheStruts(), BehindTheStruts()]         # stege: was hinter die Stege des kleinen Lasers geriet (Türregel, Freigabe)
    if tuerweg:                                                     # eine für alle Fahrten: Sie merkt sich die Klinken
        regel = planer.regel = getattr(planer, "regel", None) or DoorPath(planer.waende, KASTEN / 2, Limits(hands=TRAEGT))
        regel.with_l2 = len(wohnung.klinkenpunkte) > 0
        regel.floor = planer.boden()
        regel.knows_rooms([verzug.karte(np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])) for x0, x1, y0, y1 in wohnung.welt.rooms.values()])
        if regel.shut:                                              # eine neue Fahrt: Alle Engstellen sind wieder offen
            regel.shut = []
            regel.other_walls(planer.schliessen([]))
            regel.floor = planer.boden()
    v = w = 0.0
    kleinster, klemmen, spur, t = 9.0, [], [], 0.0
    rad = x, y, g                                                       # Lage laut Rädern
    # Er ist selbst hierher gefahren und kennt das letzte Stück Weg. Ohne das stand er mit etwas in den Händen im engen Bad, wo er sich nicht
    # drehen kann, und kam nie weg (erfundene Wohnung 6, GitHub, 29.12.2026).
    if all(luft(x - s * math.cos(g), y - s * math.sin(g), g) > 0.03 for s in np.arange(0.05, 0.41, 0.05)):
        for s in np.arange(-0.40, 0.001, 0.01):
            zurueck.drive(-10.0 + s, x + s * math.cos(g), y + s * math.sin(g), g)
    rahmen = None                                                       # wo sie bei der letzten Antwort auf der Karte begann
    wohnung.verdeckt.clear()
    wohnung.gemerkt[:] = -math.inf
    offen, spruenge, rueck, rueckwaerts = [d for d in wohnung.tueren], [], None, 0
    vorhin, unterwegs = collections.deque(maxlen=ANTWORT[1] + 1), collections.deque([(0.0, 0.0)] * BEFEHL)
    halte = wohnung.halte = collections.Counter()                       # wer ihn wie oft und wie viele Sekunden lang anhält
    wohnung.an_der_klinke = 9.0                                         # so nahe (m) kam ein Arm einer Klinke
    oben, gespuert = [True, True], []                                   # steht das linke, das rechte Antriebsrad auf etwas; was sie seither erklommen haben
    halt, arme_frei = Halt(wohnung, rng) if ANHALTEN else None, None
    blick, da, wartet_nur, fast_da, pruefer = nach[2] + verzug.dreh, False, False, None, DA        # nur mit tisch: siehe unten

    def richtung(weg):
        """Wohin der Regler auf diesem Weg gerade zielt."""
        i = int(np.hypot(weg[:, 0] - kx, weg[:, 1] - ky).argmin())
        fern = np.flatnonzero(np.hypot(weg[i:, 0] - kx, weg[i:, 1] - ky) >= 0.30)
        q = weg[i + fern[0]] if len(fern) else weg[-1]
        return math.atan2(q[1] - ky, q[0] - kx)

    def geglaubt():
        k = verzug.karte(np.array([x, y])) + fehler[:2] + wandern[:2]
        return k[0], k[1], g + verzug.dreh + fehler[2] + wandern[2]

    def lenkt():
        """Von wo aus der Regler dem Weg folgt. Nahe einer engen Tür zählen seit der letzten Antwort nur die Räder."""
        return dahinter(rahmen, rad) if rahmen and (getattr(regel, "precise", False) or zurueck.going) else geglaubt()

    for anlauf in range(1, 4):
        raeder.reset()
        zurueck.drive(t, *rad)
        roh = planer.weg(geglaubt()[:2], ziel)
        if roh is None and regel and hasattr(zurueck, "further_back") and (hinten := zurueck.further_back(radrahmen(geglaubt(), rad))):
            roh = planer.weg(hinten[:2], ziel)                      # wie plan_from_behind im Knoten: Er steht zu dicht an etwas und setzt erst zurück
        if roh is None:
            klemmen.append(("kein Weg", round(x, 2), round(y, 2)))
            t += 3.0
            continue
        if regel:
            lage = geglaubt()
            regel.set_path(roh, lage, lagen(wohnung.scan(x, y, g, rng), *lage))
        p, i, stand, naechster, gesperrt, wartet, zu_bis, halter, faellig = dicht(roh), 0, (t, x, y), 0.0, 0.0, 0.0, 0.0, "", 0.0
        while t < frist:
            vorhin.append((geglaubt(), (x, y, g), rad))
            if t >= naechster:                                          # Laser und Türregel einmal je Sekunde
                (kx, ky, kg), (ex, ey, eg), raeder_da = vorhin[-min(len(vorhin), 1 + int(rng.integers(*ANTWORT)))]     # als sie zu rechnen begann
                naechster, ort, sagte, rahmen = t + 1.0, (kx, ky), rahmen, radrahmen((kx, ky, kg), raeder_da)
                if regel and sagte and not zurueck.stood and regel.put_right(dahinter(sagte, raeder_da), (kx, ky, kg)):
                    zurueck.put_right(dahinter(sagte, raeder_da), (kx, ky, kg))
                bild = wohnung.scan(ex, ey, eg, rng)
                punkte = lagen(bild, kx, ky, kg)
                if regel:
                    dunkel = stege[0].look(t, raeder_da, bild, np.where(SICHT, 1.0, np.nan), WINKEL[0], WINKEL[1] - WINKEL[0], (*LIDAR, 0.0))
                    regel.steady = np.vstack([punkte, lagen(dunkel, kx, ky, kg)])
                if abs(w) < 0.10 and (rest := planer.blick(lagen(np.array(LIDAR), kx, ky, kg), kg, wohnung.strahlen(bild)[1])) is not None and regel:
                    regel.other_walls(rest)
                    regel.floor = planer.boden()
                    faellig = time.time() + 1.2                             # so lange braucht die Kostenkarte, bis sie es weiß
                if regel:
                    regel.look((kx, ky, kg), punkte, abs(w) > 0.10)
                    if hasattr(regel, "feel"):                              # wie im Knoten: Er spürt mit den Antriebsrädern, was die Lenkrollen noch vor sich haben
                        regel.feels = True
                        regel.feel((kx, ky, kg), [(*(verzug.karte(np.array(dort)) + fehler[:2] + wandern[:2]), kg) for dort in gespuert])
                        gespuert.clear()
                    mehr = np.empty((0, 2))                                 # wie im Knoten: was nur der L2 sieht, geht zweimal an die Türregel
                    if len(wohnung.klinkenpunkte):
                        mehr = lagen(wohnung.l2(ex, ey, eg, rng, t), kx, ky, kg)
                        if abs(w) < 0.10:
                            regel.look_beside((kx, ky, kg), mehr, punkte)
                        regel.look_near((kx, ky, kg), mehr, punkte)
                        nahe_waende = regel.walls[np.hypot(regel.walls[:, 0] - kx, regel.walls[:, 1] - ky) < 2.5]
                        gesehen.look(t, rad, *(carried(p, (kx, ky, kg), rad) for p in (regel.edges, punkte, nahe_waende)))
                        regel.before = carried(gesehen.out_of_sight(rad), rad, (kx, ky, kg))
                        mehr = seen_by_the_l2_alone(mehr, np.vstack([punkte, planer.waende[np.hypot(*(planer.waende - (kx, ky)).T) < 3.0]]))
                    if hasattr(zurueck, "behind"):                          # eine ältere Fassung (WEGPROBE_VERSUCH) kennt keinen Anlauf
                        regel.came = None if raeder.spinning or t < kein_anlauf else zurueck.behind(t, regel.where((kx, ky, kg)), regel.free_on)
                    regel.stood_for = 0.0 if zurueck.going else zurueck.stood_for(t)
                    alt, p = p, dicht(regel.result((kx, ky, kg), punkte, mehr))
                    if regel.rolls:                                         # wie der Knoten: Für den neuen Versuch bekommt er neue Zeit
                        zurueck.has_another_way(t)
                    # Wie der Baum bei „anew“: hindurch, und dahinter ist Platz zum Umdrehen, oder neben dem Weg steht etwas. Der Planer nennt
                    # hier nur dann einen anderen Weg, wenn seither etwas aus der Karte verschwunden ist.
                    schliesst = regel.leaves_alone((kx, ky, kg)) and (rest := planer.schliessen(regel.shut)) is not None
                    if schliesst:
                        halte["Engstelle gelassen"] += 1
                        regel.other_walls(rest)
                        regel.floor = planer.boden()
                        faellig = time.time() + 1.2
                    if (schliesst or getattr(regel, "turns_behind", None) or faellig) and (schliesst or regel.plan_anew((kx, ky, kg), np.vstack([punkte, mehr]), t)):
                        time.sleep(max(0.0, min(1.2, faellig - time.time())))
                        faellig, neu = 0.0, planer.weg((kx, ky), ziel)
                        if neu is None and schliesst:                       # doch kein anderer Weg: wieder auf
                            regel.shut = []
                            regel.other_walls(planer.schliessen([]))
                            regel.floor = planer.boden()
                        if neu is not None:
                            regel.set_path(neu, (kx, ky, kg), punkte)
                            p = dicht(regel.result((kx, ky, kg), punkte, mehr))
                    ging, rueck = zurueck.going, zurueck.ask(t, regel.where((kx, ky, kg), raeder.spinning), raeder.spinning, too_late=regel.too_late,
                                                                    **{k: v for k, v in dict(wedged=getattr(regel, "wedged", None), clear=getattr(regel, "clear", None), turns=getattr(regel, "turns", None), on_map=rahmen, free=getattr(regel, "free_on", None), run_up=getattr(regel, "run_up", None),
                                                                                              turns_round=regel.turns_round_in if weiter else None,
                                                                                              looks=regel.looks_beside() if hasattr(regel, "looks_beside") else None).items() if v is not None})
                    if rueck is not None and len(rueck) > 1:                # wie im Knoten (back_path): geradeaus weiter, sonst zielt der Regler auf das nahe Ende
                        a, b, c = rueck[-1]
                        rueck = np.vstack([rueck, (a - 0.15 * math.cos(c), b - 0.15 * math.sin(c), c)])
                    if zurueck.going and not ging:
                        raeder.reset()
                    if ging and rueck is None:
                        regel.start_again(zurueck.runs_up or zurueck.rolled < 0.02)       # wie im Knoten: Kam er gar nicht weg, lernt er daraus nichts
                        p = np.array([(kx, ky), (kx + 0.001 * math.cos(kg), ky + 0.001 * math.sin(kg))])      # wie der Knoten: Erst steht er
                    elif rueck is None and getattr(regel, "run_up", 0.0) and not zurueck.soon(t):
                        kein_anlauf, regel.came = t + 10.0, None            # er darf dort nicht zurück: der beste Weg von hier aus
                        p = dicht(regel.result((kx, ky, kg), punkte, mehr))
                    if t - stand[0] < 100.0 and len(spur) > 5:
                        d = richtung(p) - richtung(alt)
                        spruenge.append(abs(math.degrees(math.atan2(math.sin(d), math.cos(d)))))
                if tisch and regel:                                         # wie der Knoten (_checker_for, _stays_at), und wann er nur abwartet
                    noch, schief = math.dist((kx, ky), roh[-1]), abs(math.remainder(blick - kg, 2.0 * math.pi))
                    fast_da = None if noch > DA["xy_goal_tolerance"] or schief > DA["yaw_goal_tolerance"] else t if fast_da is None else fast_da
                    pruefer = AM_TISCH if noch < 0.50 and not zurueck.going and (fast_da is None or t - fast_da <= 8.0) else DA
                    wartet_nur = rueck is None and (ging or raeder.spinning or zurueck.stands_by or regel.run_up > 0.0 and zurueck.soon(t))
                    da = rueck is None and not wartet_nur and not regel.inside and noch < pruefer["xy_goal_tolerance"] + 0.014 * da
                kx, ky, kg = lenkt()
                i = int(np.hypot(p[:, 0] - kx, p[:, 1] - ky).argmin())
            kx, ky, kg = vorhin[-1][0]
            noch, schief = math.hypot(kx - ziel[0], ky - ziel[1]), math.remainder(blick - kg, 2.0 * math.pi)
            if not tisch and noch < 0.15:
                return True, anlauf, kleinster, klemmen, spur, t, spruenge
            # Der Regler dreht sich zum Tisch, sobald das Ende des Wegs so nahe ist, wie es dem Zielprüfer genügt. Ein Weg, der dort endet, wo der
            # Roboter steht, gilt Nav2 sofort als gefahren, auch wenn er nur abwarten soll. So nahe am Ziel ist die Fahrt dann zu Ende.
            dreht = tisch and (da or not wartet_nur and not zurueck.going and math.dist(p[-1], roh[-1]) < 0.02
                               and math.dist(lenkt()[:2], p[-1]) < pruefer["xy_goal_tolerance"])
            if tisch and noch < 0.19 and (wartet_nur or dreht and abs(schief) < pruefer["yaw_goal_tolerance"]):
                spur.append((x, y, g))
                if abs(schief) < DA["yaw_goal_tolerance"]:
                    return True, anlauf, kleinster, klemmen, spur, t, spruenge
                klemmen.append(("verdreht am Ziel", round(x, 3), round(y, 3), round(math.degrees(g), 1)))
                return False, anlauf, kleinster, klemmen, spur, t, spruenge
            kx, ky, kg = lenkt()
            zurueck.drive(t, *rad)
            if regel and not zurueck.going and (links := regel.left_to_the_turn((kx, ky, kg))) is not None and links < 0.005:
                p, i = dicht(regel.turn_there((kx, ky, kg))), 0             # wie im Knoten: genau dort hält er und dreht
            if zurueck.going and getattr(zurueck, "turn_to", None) is not None:             # erst nimmt er die letzte Drehung zurück
                links = math.remainder(zurueck.turn_to - kg, 2.0 * math.pi)
                vs, ws = 0.0, math.copysign(0.20, links) if abs(links) > 0.10 else 0.0
            elif zurueck.going and len(rueck) > 1:                      # rückwärts auf der eigenen Spur, der Regler zielt 0,20 m voraus
                hinten = rueck[int(np.hypot(rueck[:, 0] - kx, rueck[:, 1] - ky).argmin()):]
                hinten = hinten[min(len(hinten) - 1, int(np.searchsorted(np.hypot(hinten[:, 0] - kx, hinten[:, 1] - ky), 0.20)))]
                dx, dy = hinten[0] - kx, hinten[1] - ky
                vorn, quer = math.cos(kg) * dx + math.sin(kg) * dy, -math.sin(kg) * dx + math.cos(kg) * dy
                k = 2 * quer / max(vorn * vorn + quer * quer, 1e-6)
                vs, ws = (-0.05, max(-0.25, min(0.25, -0.05 * k))) if vorn < -0.01 else (0.0, 0.0)
                rueckwaerts += 1
            R = REGLER if not getattr(regel, "precise", False) else UEBER if regel.over and math.dist(ort, (kx, ky)) < regel.over_for else DURCH if regel.inside else GENAU
            if R is GENAU and hasattr(regel, "turns_tight") and regel.turns_tight(p, (kx, ky, kg)):
                R = LANGSAM
            elif (R is GENAU or R is DURCH) and regel and not zurueck.going and hasattr(regel, "turns_first") and regel.turns_first(p, (kx, ky, kg)):
                R = ZIELEN
            i += int(np.hypot(p[i:i + 60, 0] - kx, p[i:i + 60, 1] - ky).argmin())
            j = i
            while j < len(p) - 1 and math.hypot(p[j, 0] - kx, p[j, 1] - ky) < R["lookahead_dist"]:
                j += 1
            dx, dy = p[j] - (kx, ky)
            vorn, quer = math.cos(kg) * dx + math.sin(kg) * dy, -math.sin(kg) * dx + math.cos(kg) * dy
            a = math.atan2(quer, vorn)
            if zurueck.going:
                pass
            elif (raeder.spinning or getattr(zurueck, "stands_by", False)) and regel:       # wie der Knoten: Der Weg endet hier
                vs = ws = 0.0
            elif dreht:
                vs, ws = 0.0, math.copysign(min(0.20, math.sqrt(0.6 * abs(schief))), schief)
            elif getattr(regel, "waiting", "") and math.hypot(*(p[-1] - (kx, ky))) < 0.15:
                ende = p[-1] - p[max(0, len(p) - 3)]                    # vor der Tür: zur Tür drehen, messen, notfalls warten
                a = math.atan2(ende[1], ende[0]) - kg
                a = math.atan2(math.sin(a), math.cos(a))
                vs, ws, wartet = 0.0, math.copysign(0.20, a) if abs(a) > 0.15 else 0.0, wartet + SCHRITT
                if wartet < 40.0:                                       # am Ende dieses kurzen Wegs beginnt die Uhr des Reglers neu
                    stand = (t, x, y)
            elif math.hypot(*(p[-1] - (kx, ky))) < 0.15 < math.dist(p[-1], ziel):
                vs = ws = 0.0                                           # das Ende eines Wegstücks: Der Regler nennt es erreicht, und gleich wird neu gefragt
            elif R["use_rotate_to_heading"] and abs(a) > R["rotate_to_heading_min_angle"]:
                vs, ws = 0.0, math.copysign(R["rotate_to_heading_angular_vel"], a)
            else:
                k = 2 * quer / max(vorn * vorn + quer * quer, 1e-6)
                vs = R["desired_linear_vel"]
                if k and R["use_regulated_linear_velocity_scaling"] and abs(1 / k) < R["regulated_linear_scaling_min_radius"]:
                    vs = max(min(vs, R["regulated_linear_scaling_min_speed"]), vs * abs(1 / k) / R["regulated_linear_scaling_min_radius"])
                if tisch:                                               # auf das Ende des Wegs zu wird der Regler langsamer
                    vs = min(vs, max(R["min_approach_linear_velocity"], vs * float(np.hypot(*np.diff(p[i:], axis=0).T).sum()) / R["approach_velocity_scaling_dist"]))
                ws = vs * k
            ws = max(-0.25, min(0.25, ws))
            v += max(-0.30 * SCHRITT, min(0.12 * SCHRITT, vs - v)) if vs >= 0.0 else max(-0.12 * SCHRITT, min(0.30 * SCHRITT, vs - v))
            w += (lambda d: max(-d, min(d, ws - w)))((0.60 if abs(ws) < abs(w) else 0.30) * SCHRITT)
            # Der Tempowächter des L2 bremst, bevor eine Haltezone etwas berührt. Ohne ihn hielt der L2 hier neben einer Wand, an der der
            # Roboter in der ganzen Software langsam weiterfährt (25.12.2026).
            bv, bw = waechter.limit(v, w, t) if waechter else (v, w)
            unterwegs.append((bv, bw))
            fahr, dreh = unterwegs.popleft()
            if int(round(t / SCHRITT)) % 2 == 0:                          # Schutzregel und Kollisionsprüfung mit 10 Hz
                sicht = wohnung.scan(x, y, g, rng)
                neben = getattr(regel, "margin_to_tell", getattr(regel, "side_margin", None))(dahinter(rahmen, rad), zurueck.going and getattr(zurueck, "turn_to", None) is None) if regel and abs(v) <= TOR["door_side_margin_max_linear_mps"] + 1e-6 else None
                davor = raeder.spinning
                if echt is not None and raeder.look(*rad, *wohnung.strahlen(sicht), LIDAR[0]) and not davor:
                    zurueck.spun(raeder.since)
                    klemmen.append(("Räder drehen durch", round(x, 3), round(y, 3), round(math.degrees(g), 1)))
                if waechter:                                            # was der L2 meldet
                    c, s, d = math.cos(g), math.sin(g), wohnung.klinkenpunkte - (x, y)
                    d = np.stack([c * d[:, 0] + s * d[:, 1] + AXLE, -s * d[:, 0] + c * d[:, 1]], 1)
                    if neben is None:                                   # ohne die Meldung der Türregel bewacht er auch Pfosten und Blatt
                        d = np.vstack([d, sicht + (AXLE, 0.0)])
                    waechter.on_obstacles(t, d)
                    if int(round(t / SCHRITT)) % 4 == 0 or arme_frei is None:
                        arme_frei = wohnung.arme_frei(x, y, g, rng, sicht, neben is not None)
                    waechter.on_arms(t, *arme_frei, math.inf, math.inf)
                    bv, bw = waechter.limit(v, w, t)
                winkel, strahl = wohnung.strahlen(sicht)                    # die Freigabe mittelt über Bilder und Nachbarstrahlen
                strahl = ruhe.add(t, strahl)
                ruhig = np.stack([LIDAR[0] + strahl * np.cos(winkel), strahl * np.sin(winkel)], axis=1)
                ruhig = np.vstack([ruhig, stege[1].look(t, rad, ruhig, np.where(SICHT, 1.0, np.nan), WINKEL[0], WINKEL[1] - WINKEL[0], (*LIDAR, 0.0))])
                neigt_sich = neben is not None and regel.margin(zurueck.going and getattr(zurueck, "turn_to", None) is None).leans(dahinter(rahmen, rad))
                frei = schutz.check(bv, bw, ruhig, neben and max(neben, TOR["door_side_margin_min_m"]), neigt_sich).allowed
                wer = "" if frei else "Freigabe"
                if frei and waechter and (abs(bv) > 0.001 or abs(bw) > 0.001):  # die Haltezonen des L2
                    zone = next((z for z in HALTEZONEN if z.linear[0] <= bv <= z.linear[1] + 1e-6 and z.turning[0] <= bw <= z.turning[1]), HALTEZONEN[-1])
                    frei = zone.holds(*d.T).sum() < 2
                    wer = "" if frei else "L2"
                    if frei and arm_haelt(bv, bw, arme_frei):
                        frei, wer = False, "L2 am Arm"
                if halt and halt.haelt(t, x, y, v):
                    frei, wer = False, "Absicht"
                nahe = sicht[np.hypot(sicht[:, 0], sicht[:, 1]) < 0.8]
                belegt = set(map(tuple, np.floor((lagen(nahe, x, y, g) + versatz) / zelle).astype(int)))
                for s in (0.35, 0.7, 1.0) if R["use_collision_detection"] else ():
                    q = (v * s * math.cos(w * s / 2), v * s * math.sin(w * s / 2), w * s)
                    if any(tuple(c) in belegt for c in np.floor((lagen(lagen(fein, *q), x, y, g) + versatz) / zelle).astype(int)):
                        frei = False
                        break
                if not frei and wer:
                    halte[wer + " mal"] += gesperrt == 0.0
                    halte[wer + " s"] += 2 * SCHRITT
                if not frei:
                    halter, zu_bis = wer, t + WIEDER_AUF.get(wer, 0.0)
                offen_zurueck = halter.startswith("L2") and v < -0.001  # auf der eigenen Spur zurück darf er auch bei geschlossenem Riegel
                gesperrt = 0.0 if frei and (t >= zu_bis or offen_zurueck) else gesperrt + 2 * SCHRITT
            if gesperrt > 0.0:
                fahr = dreh = 0.0
                unterwegs = collections.deque([(0.0, 0.0)] * BEFEHL)
                if halter not in WIEDER_AUF:                            # sonst laufen die Befehle davor weiter: Die Freigabe prüft das volle Tempo
                    v = w = 0.0
            rad = rad[0] + fahr * math.cos(rad[2]) * SCHRITT, rad[1] + fahr * math.sin(rad[2]) * SCHRITT, rad[2] + dreh * SCHRITT
            laut_raedern = np.array([x + fahr * math.cos(g) * SCHRITT, y + fahr * math.sin(g) * SCHRITT, g + dreh * SCHRITT])
            if echt is None:
                x, y, g = laut_raedern
            else:
                echt.integrate_span((fahr, dreh), SCHRITT)
                if echt.collision and kleinster > 0.0:                      # auch ein Arm, den eine Schwelle zur Seite neigt
                    klemmen.append(("berührt: " + echt.touched, round(x, 3), round(y, 3), round(math.degrees(g), 1)))
                    kleinster = 0.0
                x, y, g = echt.pose[:3]
                g = laut_raedern[2] + math.remainder(g - laut_raedern[2], 2 * math.pi)
                # Die Ortung glaubt den Rädern und findet einen Fehler erst auf dem nächsten Stück Weg.
                fehler = (fehler + laut_raedern - (x, y, g)) * math.exp(-abs(fahr) * SCHRITT / 0.3)
            for k, seitlich in enumerate((RADSPUR / 2, -RADSPUR / 2)):
                dort, vorher = (x - seitlich * math.sin(g), y + seitlich * math.cos(g)), oben[k]
                oben[k] = any(b[0] <= dort[0] <= b[1] and b[2] <= dort[1] <= b[3] for b in wohnung.stufen)
                if oben[k] and not vorher:
                    gespuert.append(dort)
            t += SCHRITT
            wandern += rng.normal(0.0, 1.0, 3) * unruhe * math.sqrt(2 * SCHRITT / 8.0) - wandern * SCHRITT / 8.0
            if abs(fahr) + abs(dreh) > 0.001 and rng.random() < SPRUENGE[0] * SCHRITT:
                wandern[:2] += rng.laplace(0.0, wandern_mal * SPRUENGE[1], 2)
            if rutschen[0] > 0.0:
                fehler *= 1.0 - SCHRITT / 3.0                               # die Ortung findet es nach und nach
                for d in list(offen):
                    if d[0] <= x <= d[1] and d[2] <= y <= d[3]:
                        offen.remove(d)
                        quer, dg = rng.normal(0.0, rutschen[0]), rng.normal(0.0, rutschen[1])
                        x, y, g = x - quer * math.sin(g), y + quer * math.cos(g), g + dg
                        fehler -= np.array([-quer * math.sin(g + verzug.dreh), quer * math.cos(g + verzug.dreh), dg])
            if int(round(t / SCHRITT)) % 4 == 0:
                kleinster = min(kleinster, wohnung.abstand(lagen(umriss, x, y, g)))
                if TRAEGT:
                    dort = lagen(haende, x, y, g)
                    kleinster = min(kleinster, wohnung.abstand(dort), wohnung.abstand(dort, wohnung.fuer_haende) if len(wohnung.fuer_haende) else 9.0)
                if len(wohnung.klinken):
                    wohnung.an_der_klinke = min(wohnung.an_der_klinke, wohnung.abstand(lagen(arm, x, y, g), wohnung.klinken[:, [0, 2, 1, 3]]))
                    kleinster = min(kleinster, wohnung.an_der_klinke)
                for teil, welche in ((sockel, slice(None)), (arm, wohnung.fuer_arme)):
                    if len(dinge := wohnung.nur_l2[welche]):
                        kleinster = min(kleinster, wohnung.abstand(lagen(teil, x, y, g), dinge[:, [0, 2, 1, 3]]))
                spur.append((x, y, g))
            if math.hypot(x - stand[1], y - stand[2]) > 0.10:
                stand = (t, x, y)
            if gesperrt > 12.0 or t - stand[0] > 25.0:
                art = "gesperrt" if gesperrt > 12.0 else "wartet: " + regel.waiting if wartet > 10.0 else "kein Fortschritt"
                klemmen.append((art, round(x, 3), round(y, 3), round(math.degrees(g), 1)))
                t += 3.0
                break
        else:
            break
    return False, 3, kleinster, klemmen, spur, t, spruenge


def tuerversatz(wohnung, spur):
    """Versatz der Achse zur wahren Türmitte in cm, je Durchfahrt."""
    s, aus = np.array(spur).reshape(-1, 3), []
    for x0, x1, y0, y1 in wohnung.tueren:
        quer = x1 - x0 < y1 - y0
        l, q = (s[:, 0], s[:, 1]) if quer else (s[:, 1], s[:, 0])
        wand, mitte, halb = ((x0 + x1) / 2, (y0 + y1) / 2, (y1 - y0) / 2) if quer else ((y0 + y1) / 2, (x0 + x1) / 2, (x1 - x0) / 2)
        for i in np.flatnonzero(np.diff(np.sign(l - wand)) != 0):
            if abs(q[i] - mitte) < halb:
                aus.append(100 * float(q[i] - mitte))
    return aus


def drehungen(spur):
    """(Grad insgesamt, Sekunden auf der Stelle): ein Weg, der jede Sekunde anders liegt, lässt ihn sich hin und her drehen."""
    s = np.array(spur).reshape(-1, 3)
    dreh, fahr = np.abs(np.diff(s[:, 2])), np.hypot(*np.diff(s[:, :2], axis=0).T)
    return float(np.degrees(dreh.sum())), 4 * SCHRITT * int(((dreh > math.radians(1.0)) & (fahr < 0.002)).sum())


def reihe(datei, anzahl, saat, domain, werte, tuerweg, von=None, nach=None, tuer=None, abstand=None, rutschen=(0.0, 0.0), nur=(),
          sekunden=math.inf, wandern=1.0, physik=False, rollen=None, karte=None, schuhe=0, nur_karte=(), tische=False):
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("abgebrochen"))        # damit auch der Planer endet
    rng, ende = np.random.default_rng(saat), time.time() + sekunden
    wohnung = Wohnung(datei, tuer, physik, rollen, schuhe, np.random.default_rng(1000 + saat))
    kisten = wohnung._schuhe(int(nur_karte[0][0]), np.random.default_rng(2000 + saat), (0.35, 0.60), 0.56) if len(nur_karte) == 1 and len(nur_karte[0]) == 1 else nur_karte
    wohnung.nur_karte = np.reshape([(k[0], k[2], k[1], k[3]) for k in kisten], (-1, 4))
    verzug = EigeneKarte(karte, wohnung) if karte else Verzug(rng, wohnung.welt.start)
    planer = Planer(wohnung, verzug, rng, domain, werte)
    aus = []
    try:
        if von:
            wohnung.ziele["Start"] = von
        ziele = wohnung.tische if tische else wohnung.ziele
        paare = [(a, b) for a in wohnung.ziele for b in ziele if a != b and b != "Start" and (not von or a == "Start") and nach in (None, b)
                 and (not nur or a in nur or b in nur)]
        for k in range(anzahl):
            if time.time() > ende:
                break
            a, b = paare[(k + saat) % len(paare)]
            r = fahren(wohnung, planer, verzug, rng, wohnung.ziele[a], ziele[b], tuerweg, abstand=abstand, rutschen=rutschen, wandern_mal=wandern, tisch=tische)
            aus.append(dict(von=a, nach=b, an=r[0], rest=round(100 * math.dist(r[4][-1][:2], ziele[b][:2])) if r[4] else 999, anlaeufe=r[1], abstand=round(100 * r[2], 1), klemmen=r[3], tueren=tuerversatz(wohnung, r[4]), dauer=round(r[5]),
                            sprung=round(max(r[6], default=0.0)), spruenge=sum(s > 15.0 for s in r[6]), gedreht=round(drehungen(r[4])[0]),
                            stelle=round(drehungen(r[4])[1], 1), klinke=round(100 * min(wohnung.an_der_klinke, 0.99), 1), halte={k: round(v, 1) for k, v in wohnung.halte.items()}))
            print("#" + json.dumps(aus[-1], ensure_ascii=False), flush=True)
        if planer.fort is not None:                                                     # was fehlt der Karte jetzt, und steht davon etwas noch da?
            echt = verzug.karte(np.vstack([rand(np.array([[a, b], [c, b], [c, d], [a, d]]), 0.01) for a, b, c, d in wohnung.kisten]))
            fort = planer.fort.cells[planer.fort.gone]
            falsch = int((cKDTree(echt).query(fort)[0] < 0.04).sum()) if len(fort) else 0
            print("%" + json.dumps(dict(fort=len(fort) - falsch, falsch=falsch, alle=len(planer.fort.cells))), flush=True)
    finally:
        planer.ende()
    return aus


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("welt")
    a.add_argument("--fahrten", type=int, default=40)
    a.add_argument("--saat", type=int, default=1)
    a.add_argument("--kerne", type=int, default=4)
    a.add_argument("--sekunden", type=float, default=50.0, help="danach beginnt keine neue Fahrt mehr")
    a.add_argument("--werte", default="{}", help='JSON, zum Beispiel {"global_costmap.global_costmap.ros__parameters.robot_radius": 0.32}')
    a.add_argument("--von", help="x,y,Blickrichtung in Grad")
    a.add_argument("--nach", help="Raum")
    a.add_argument("--nur", default="", help="nur Fahrten von oder zu diesen Räumen, zum Beispiel kueche,bad")
    a.add_argument("--tuer", type=float, help="lichte Weite der engen Türen in zuhause_2, m")
    a.add_argument("--abstand", type=float, help="Schutzabstand der Bewegungsfreigabe NUR in dieser Rechnung, m")
    a.add_argument("--karte", help="auf der Karte fahren, die der Roboter mit fahrt.py --lager <Ordner> selbst gemacht hat")
    a.add_argument("--kasten", type=float, default=KASTEN, help="Kästchengröße der Karte, m")
    a.add_argument("--schuhe", type=int, default=0, metavar="N", help="je Reihe N andere niedrige Dinge an den Wänden, die nur der L2 sieht")
    a.add_argument("--nur-karte", default="", metavar="x0,x1,y0,y1;...", help="stand nur beim Kartieren da und ist jetzt weg, zum Beispiel eine Kiste im "
                   "Flur; eine einzelne Zahl: je Reihe so viele Kisten an zufälligen Stellen")
    a.add_argument("--sauberer-laser", action="store_true", help="keine Punkte in der Luft neben Kanten, kein verlorener Strahl")
    a.add_argument("--alles-bleibt", action="store_true", help="nichts aus der Karte nehmen, was nicht mehr da ist")
    a.add_argument("--rutschen", default="0,0", help="Streuung an jeder Schwelle: cm,Grad")
    a.add_argument("--wandern", type=float, default=1.0, help="so viel mal unruhiger ist die Ortung")
    a.add_argument("--anhalten", type=float, default=0.0, help="an so vielen engen Türen (0 bis 1) hält ihn etwas 1 bis 20 s lang fest")
    a.add_argument("--physik", action="store_true", help="mit Reifen, Stützrollen und Schwellen; braucht MuJoCo")
    a.add_argument("--rollen", type=lambda s: [float(v) for v in s.split(",")],
                   help="mit --physik: Durchmesser und Nachlauf der Stützrollen in mm, zum Beispiel 30,8 wie in der CAD gezeichnet")
    a.add_argument("--tragen", action="store_true", help="vor jedem Arm eine Hand mit Gegenstand (docs/decisions/2026-12-29-carrying-pose.md)")
    a.add_argument("--tische", action="store_true", help="aus jedem Raum dahin, wo die Anfahrt an einen Tisch beginnt; erst gerade steht er dort richtig")
    a.add_argument("--streng", action="store_true", help="Fehler melden, wenn er etwas berührt oder an einem Ziel in mehr als einer von 20 Fahrten kurz davor scheitert")
    a.add_argument("--ohne-tuerweg", action="store_true")
    a.add_argument("--ausfuehrlich", action="store_true")
    a.add_argument("--teil", type=int, help=argparse.SUPPRESS)
    args = a.parse_args()
    KASTEN, ANHALTEN, AUFRAEUMEN, TRAEGT = args.kasten, args.anhalten, not args.alles_bleibt, args.tragen
    LASERFEHLER = (0.0, 0.0) if args.sauberer_laser else LASERFEHLER
    if args.teil is not None:
        start = [float(v) for v in args.von.split(",")] if args.von else None
        reihe(args.welt, args.fahrten, args.saat + 100 * args.teil, int(os.environ.get("WEGPROBE_DOMAENE", DOMAENE + args.teil)), json.loads(args.werte), not args.ohne_tuerweg,
              start and (start[0], start[1], math.radians(start[2])), args.nach, args.tuer, args.abstand,
              (lambda q: (q[0] / 100, math.radians(q[1])))([float(v) for v in args.rutschen.split(",")]), [n for n in args.nur.split(",") if n], args.sekunden, args.wandern, args.physik, args.rollen, args.karte, args.schuhe,
              [[float(v) for v in k.split(",")] for k in args.nur_karte.split(";") if k], args.tische)
        sys.exit(0)
    je = max(1, args.fahrten // args.kerne)
    umgebung = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    laeufe = [subprocess.Popen([sys.executable, __file__, *[s for s in sys.argv[1:] if s != "--ausfuehrlich"], "--fahrten", str(je), "--teil", str(k)],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=umgebung) for k in range(args.kerne)]
    alle, karten = [], []
    for lauf in laeufe:
        text, _ = lauf.communicate()
        alle += [json.loads(z[1:]) for z in text.splitlines() if z.startswith("#")]
        karten += [json.loads(z[1:]) for z in text.splitlines() if z.startswith("%")]
        if lauf.returncode:
            print(text[-1500:])
    if not alle:
        sys.exit("keine Fahrt gelungen")
    versatz = np.abs([v for f in alle for v in f["tueren"]] or [0.0])
    print(f"{Path(args.welt).stem}: {sum(f['an'] for f in alle)} von {len(alle)} angekommen, {sum(f['an'] and f['anlaeufe'] == 1 for f in alle)} im ersten Anlauf; "
          f"{sum(f['abstand'] <= 0.05 for f in alle)} mit Berührung, kleinster Abstand {min(f['abstand'] for f in alle):.1f} cm, Median {np.median([f['abstand'] for f in alle]):.1f} cm; "
          f"{len(versatz)} Türen, im Mittel {versatz.mean():.1f} cm neben der Mitte, größter {versatz.max():.1f} cm")
    print(f"   Wegsprünge über 15 Grad: {sum(f['spruenge'] for f in alle)} in {sum(f['spruenge'] > 0 for f in alle)} Fahrten, größter {max(f['sprung'] for f in alle)} Grad; Dauer im Median {np.median([f['dauer'] for f in alle]):.0f} s")
    print(f"   Gedreht je Fahrt im Mittel {np.mean([f['gedreht'] for f in alle]):.0f} Grad, davon {np.mean([f['stelle'] for f in alle]):.1f} s auf der Stelle")
    halte = sum((collections.Counter(f["halte"]) for f in alle), collections.Counter())
    print("   Angehalten:", ", ".join(f"{wer} {halte[wer + ' mal']:.0f}-mal, zusammen {halte[wer + ' s']:.0f} s" for wer in WIEDER_AUF))
    if karten:
        print("   Aus der Karte genommen, je Reihe:", ", ".join(f"{k['fort']} Zellen, die es nicht mehr gibt, und {k['falsch']} von {k['alle']}, die noch da sind" for k in karten))
    orte = collections.Counter((k[0], round(k[1] * 2) / 2, round(k[2] * 2) / 2) for f in alle for k in f["klemmen"])
    for (art, x, y), n in orte.most_common(8):
        print(f"   {n}-mal {art} bei x {x} y {y}")
    if args.ausfuehrlich:
        for f in alle:
            if f["klemmen"] or not f["an"] or max(map(abs, f["tueren"]), default=0.0) > 1.0:
                print("  ", f)
    dorthin, kurz_davor = (collections.Counter(f["nach"] for f in alle if da(f)) for da in (lambda f: True, lambda f: not f["an"] and f["rest"] < 50))
    if args.tische or args.streng:
        print("   Kurz vor dem Ziel gescheitert:", ", ".join(f"{ziel} {kurz_davor[ziel]} von {n}" for ziel, n in dorthin.items()))
    if args.streng and (any(f["abstand"] <= 0.05 for f in alle) or any(kurz_davor[ziel] > 0.05 * n for ziel, n in dorthin.items())):
        sys.exit("Er scheitert an einem Ziel zu oft kurz davor, oder er hat etwas berührt")
