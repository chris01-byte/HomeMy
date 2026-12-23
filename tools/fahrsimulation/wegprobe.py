"""Viele Fahrten in einer Minute: echter Planer, echte Türregel, echte Schutzregel, Regler und Roboter als Rechenmodell.

Aufruf: python3 wegprobe.py <welt.json> [--fahrten 40] [--saat 1] [--kerne 4] [--ausfuehrlich]

Dazu eine verzogene Karte, eine ungenaue Ortung und Laserrauschen. Kein Ersatz für fahrt.py: Motoren, Reifen, AMCL und
die Takte von Nav2 fehlen. Gedacht, um in Sekunden zu sehen, WO ein Weg klemmt, bevor die langen Fahrten laufen.
"""
import argparse
import collections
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

QUELLE = Path(__file__).resolve().parents[2] / "src"
for paket in ("homemy_navigation", "homemy_simulation", "homemy_lidar_bringup", "homemy_motion_gate"):
    sys.path.insert(0, str(QUELLE / paket))
if os.environ.get("WEGPROBE_VERSUCH"):                    # eine andere Fassung der Pakete, zum Vergleichen
    sys.path.insert(0, os.environ["WEGPROBE_VERSUCH"])
from homemy_lidar_bringup.scan_grid import smooth_near  # noqa: E402
from homemy_motion_gate.protection_core import FootprintGuard, Outline  # noqa: E402
from homemy_navigation.door_path import DoorPath  # noqa: E402
from homemy_simulation.home import Home, clear_opening  # noqa: E402
from homemy_simulation.world import FloorPlanWorld, RobotGeometry, raycast  # noqa: E402

GEOMETRIE = yaml.safe_load((QUELLE / "homemy_description/config/geometry.yaml").read_text())
NAV2 = yaml.safe_load((QUELLE / "homemy_navigation/config/nav2.yaml").read_text())
TOR = yaml.safe_load((QUELLE / "homemy_motion_gate/config/motion_gate.yaml").read_text())["motion_gate"]["ros__parameters"]
REGLER = NAV2["controller_server"]["ros__parameters"]["FollowPath"]
GENAU = NAV2["controller_server"]["ros__parameters"]["Door"]                  # für enge Türen
UMRISS = np.array(yaml.safe_load(NAV2["local_costmap"]["local_costmap"]["ros__parameters"]["footprint"]))
LIDAR = tuple(GEOMETRIE["lidar"][k] for k in ("x", "y")) if "lidar" in GEOMETRIE else (0.0694, 0.0)
STRAHLEN, SCHRITT, KASTEN = 1080, 0.05, 0.05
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


class Wohnung:
    """Grundriss auf Laserhöhe, dazu Räume mit Fahrzielen."""

    def __init__(self, datei, tuerbreite=None):
        daten = json.loads(Path(datei).read_text())
        if tuerbreite:                                              # die engen Türen von zuhause_2 auf ein anderes Maß
            for t in daten["doors"]:
                if t["name"] == "Küchentür":
                    t["box"][2] = 1.68 - tuerbreite
                if t["name"] == "Badtür":
                    t["box"][3] = 3.33 + tuerbreite
        geo = RobotGeometry.from_yaml_dict(GEOMETRIE)
        if daten.get("format") == 2:
            heim = Home(daten)
            plan = heim.floor_plan(GEOMETRIE["lidar"]["z"] if "lidar" in GEOMETRIE and "z" in GEOMETRIE["lidar"] else 0.164)
            self.welt = FloorPlanWorld(geo, daten["start"], plan["rooms"], plan["doors"], plan["furniture"])
            self.ziele = {k: tuple(r["ziel"]) for k, r in daten["rooms"].items() if "ziel" in r}
        else:
            self.welt = FloorPlanWorld.from_file(str(datei), geo)
            self.ziele = {"wohnzimmer": (3.0, 1.0, math.pi), "kueche": (6.2, 0.6, 0.0), "schlafzimmer": (8.3, 2.2, 0.0)}
        self.kisten = np.array([[*b.min(0), *b.max(0)] for b in self.welt.obstacles])
        self.tueren = [clear_opening(d, [(k[0], k[2], k[1], k[3]) for k in self.kisten]) for d in self.welt.doors]

    def abstand(self, punkte):
        """Kleinster Abstand der Punkte zu irgendetwas; 0 bei Berührung."""
        p, k = punkte[:, None, :], self.kisten[None]
        aussen = np.maximum(np.maximum(k[..., :2] - p, p - k[..., 2:]), 0.0)
        return float(np.sqrt((aussen ** 2).sum(-1)).min())

    def scan(self, x, y, g, rng, rauschen=0.01):
        """Punkte relativ zur Achse, wie der STL-27L sie nach Maske und Glättung liefert."""
        r = raycast(self.welt.obstacles, lagen(np.array(LIDAR), x, y, g), WINKEL + g, 12.0)
        r = smooth_near(np.where(r < 11.9, r + rng.normal(0.0, rauschen, STRAHLEN), np.nan).astype(np.float32))
        gut = SICHT & np.isfinite(r) & (r > 0.05)
        return np.stack([LIDAR[0] + r[gut] * np.cos(WINKEL[gut]), r[gut] * np.sin(WINKEL[gut])], axis=1)


class Verzug:
    """Wie die gespeicherte Karte neben der Wohnung liegt: etwas gedreht und um wenige Zentimeter gewellt."""

    def __init__(self, rng, start):
        self.start, self.dreh = np.array(start[:2]), math.radians(rng.normal(0.0, 1.0))
        self.welle = [(rng.normal(0.0, 0.015, 2), rng.uniform(0.6, 1.4, 2) * rng.choice([-1, 1], 2), rng.uniform(0, 6.28)) for _ in range(3)]

    def karte(self, p):
        p = np.asarray(p, dtype=float)
        q = lagen(p - self.start, 0.0, 0.0, self.dreh)
        return q + sum(a * np.sin((p * k).sum(-1, keepdims=True) + f) for a, k, f in self.welle)


class Planer:
    """map_server und planner_server von Nav2 mit den echten Einstellungen, auf einer Karte aus dem Grundriss."""

    def __init__(self, wohnung, verzug, rng, domain, werte):
        os.environ["ROS_DOMAIN_ID"] = str(domain)
        import rclpy
        import rclpy.signals
        from nav2_msgs.action import ComputePathToPose
        from rclpy.action import ActionClient
        self.rclpy, self.art = rclpy, ComputePathToPose
        self.ordner = tempfile.TemporaryDirectory(prefix="wegprobe-")
        ecken = []
        for x0, y0, x1, y1 in wohnung.kisten:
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
        fein = np.arange(0.0, 1.0, KASTEN / 3)
        for x0, x1, y0, y1 in raeume:
            gx, gy = np.meshgrid(np.arange(x0, x1, KASTEN / 3), np.arange(y0, y1, KASTEN / 3))
            z = ((verzug.karte(np.stack([gx.ravel(), gy.ravel()], 1)) - self.null) / KASTEN).astype(int)
            bild[z[:, 1], z[:, 0]] = 254
        z = ((waende - self.null) / KASTEN).astype(int)
        anzahl = np.zeros_like(bild, dtype=int)
        np.add.at(anzahl, (z[:, 1], z[:, 0]), 1)
        bild[anzahl >= 2] = 0
        del fein
        y, x = np.nonzero(bild == 0)
        self.waende = np.stack([self.null[0] + (x + 0.5) * KASTEN, self.null[1] + (y + 0.5) * KASTEN], 1)
        ordner = Path(self.ordner.name)
        (ordner / "karte.pgm").write_bytes(f"P5\n{breite} {hoehe}\n255\n".encode() + bild[::-1].tobytes())
        (ordner / "karte.yaml").write_text(yaml.safe_dump(dict(
            image="karte.pgm", resolution=KASTEN, origin=[float(self.null[0]), float(self.null[1]), 0.0], negate=0,
            occupied_thresh=0.65, free_thresh=0.25, mode="trinary")))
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
        self.kunde = ActionClient(self.knoten, ComputePathToPose, "/compute_path_to_pose")
        frist = time.time() + 30.0
        erstes, zweites = list(wohnung.ziele.values())[:2]
        while time.time() < frist and self.weg(verzug.karte(erstes[:2]), verzug.karte(zweites[:2])) is None:
            time.sleep(0.3)

    def _los(self, *befehl):
        self.prozesse.append(subprocess.Popen(befehl, stdout=self.log, stderr=self.log, start_new_session=True))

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


def fahren(wohnung, planer, verzug, rng, von, nach, tuerweg=True, frist=300.0, abstand=None, rutschen=(0.0, 0.0), seitlich=None):
    """Eine Fahrt. Gibt zurück: angekommen, Anläufe, kleinster Abstand, Klemmstellen, Türversatz, Dauer.

    rutschen: Streuung (m, rad), um die eine Schwelle den Roboter versetzt, ohne dass die Räder es merken.
    seitlich: anderer Schutzabstand nur zur Seite; nach vorn bleibt der eigentliche.
    """
    u, arme = GEOMETRIE["base_outline"], GEOMETRIE["hanging_arms"]
    abstand = abstand or TOR["protection_margin_m"]
    schmaler = abstand - (abstand if seitlich is None else seitlich)
    schutz = FootprintGuard(Outline(u["x_min"], u["x_max"], u["y_half"] - schmaler, u["corner_radius"],
                                    (arme["x_min"], arme["x_max"], arme["y_outer"] - schmaler)), abstand,
                            TOR["protection_horizon_s"], min_lookahead_m=TOR["protection_min_lookahead_m"],
                            min_points=TOR["protection_min_points"])
    umriss, fein = rand(UMRISS, 0.015), rand(UMRISS, 0.01)
    zelle = NAV2["local_costmap"]["local_costmap"]["ros__parameters"]["resolution"]
    versatz = rng.uniform(0, zelle, 2)
    fehler = np.r_[rng.normal(0.0, 0.012, 2), math.radians(rng.normal(0.0, 0.4))]
    unruhe, wandern = np.array([0.010, 0.010, math.radians(0.25)]), np.zeros(3)      # die Ortung wandert in 10 s um gut 1 cm
    x, y, g = von[0] + rng.uniform(-0.12, 0.12), von[1] + rng.uniform(-0.12, 0.12), von[2] + rng.uniform(-0.3, 0.3)
    ziel = verzug.karte(np.array(nach[:2]))
    regel = DoorPath(planer.waende, KASTEN / 2) if tuerweg else None
    v = w = 0.0
    kleinster, klemmen, spur, t = 9.0, [], [], 0.0
    offen, spruenge = [d for d in wohnung.tueren], []

    def richtung(weg):
        """Wohin der Regler auf diesem Weg gerade zielt."""
        i = int(np.hypot(weg[:, 0] - kx, weg[:, 1] - ky).argmin())
        fern = np.flatnonzero(np.hypot(weg[i:, 0] - kx, weg[i:, 1] - ky) >= 0.30)
        q = weg[i + fern[0]] if len(fern) else weg[-1]
        return math.atan2(q[1] - ky, q[0] - kx)

    def geglaubt():
        k = verzug.karte(np.array([x, y])) + fehler[:2] + wandern[:2]
        return k[0], k[1], g + verzug.dreh + fehler[2] + wandern[2]

    for anlauf in range(1, 4):
        roh = planer.weg(geglaubt()[:2], ziel)
        if roh is None:
            klemmen.append(("kein Weg", round(x, 2), round(y, 2)))
            t += 3.0
            continue
        if regel:
            regel.set_path(roh)
        p, i, stand, naechster, gesperrt, wartet = dicht(roh), 0, (t, x, y), 0.0, 0.0, 0.0
        while t < frist:
            kx, ky, kg = geglaubt()
            if t >= naechster:                                          # Laser und Türregel einmal je Sekunde
                naechster = t + 1.0
                punkte = lagen(wohnung.scan(x, y, g, rng), kx, ky, kg)
                if regel:
                    regel.look((kx, ky), punkte, abs(w) > 0.10)
                    alt, p = p, dicht(regel.result((kx, ky), punkte))
                    if t - stand[0] < 100.0 and len(spur) > 5:
                        d = richtung(p) - richtung(alt)
                        spruenge.append(abs(math.degrees(math.atan2(math.sin(d), math.cos(d)))))
                i = int(np.hypot(p[:, 0] - kx, p[:, 1] - ky).argmin())
            if math.hypot(kx - ziel[0], ky - ziel[1]) < 0.15:
                return True, anlauf, kleinster, klemmen, spur, t, spruenge
            R = GENAU if getattr(regel, "precise", False) else REGLER
            i += int(np.hypot(p[i:i + 60, 0] - kx, p[i:i + 60, 1] - ky).argmin())
            j = i
            while j < len(p) - 1 and math.hypot(p[j, 0] - kx, p[j, 1] - ky) < R["lookahead_dist"]:
                j += 1
            dx, dy = p[j] - (kx, ky)
            vorn, quer = math.cos(kg) * dx + math.sin(kg) * dy, -math.sin(kg) * dx + math.cos(kg) * dy
            a = math.atan2(quer, vorn)
            if getattr(regel, "waiting", "") and math.hypot(*(p[-1] - (kx, ky))) < 0.15:
                ende = p[-1] - p[max(0, len(p) - 3)]                    # vor der Tür: zur Tür drehen, messen, notfalls warten
                a = math.atan2(ende[1], ende[0]) - kg
                a = math.atan2(math.sin(a), math.cos(a))
                vs, ws, wartet = 0.0, math.copysign(0.20, a) if abs(a) > 0.15 else 0.0, wartet + SCHRITT
            elif abs(a) > R["rotate_to_heading_min_angle"]:
                vs, ws = 0.0, math.copysign(R["rotate_to_heading_angular_vel"], a)
            else:
                k = 2 * quer / max(vorn * vorn + quer * quer, 1e-6)
                vs = R["desired_linear_vel"]
                if k and abs(1 / k) < R["regulated_linear_scaling_min_radius"]:
                    vs = max(min(vs, R["regulated_linear_scaling_min_speed"]), vs * abs(1 / k) / R["regulated_linear_scaling_min_radius"])
                ws = vs * k
            ws = max(-0.25, min(0.25, ws))
            v += max(-0.30 * SCHRITT, min(0.12 * SCHRITT, vs - v))
            w += (lambda d: max(-d, min(d, ws - w)))((0.60 if abs(ws) < abs(w) else 0.30) * SCHRITT)
            fahr, dreh = v, w
            if int(round(t / SCHRITT)) % 2 == 0:                          # Schutzregel und Kollisionsprüfung mit 10 Hz
                sicht = wohnung.scan(x, y, g, rng)
                frei = schutz.check(v, w, sicht).allowed
                nahe = sicht[np.hypot(sicht[:, 0], sicht[:, 1]) < 0.8]
                belegt = set(map(tuple, np.floor((lagen(nahe, x, y, g) + versatz) / zelle).astype(int)))
                for s in (0.35, 0.7, 1.0) if R["use_collision_detection"] else ():
                    q = (v * s * math.cos(w * s / 2), v * s * math.sin(w * s / 2), w * s)
                    if any(tuple(c) in belegt for c in np.floor((lagen(lagen(fein, *q), x, y, g) + versatz) / zelle).astype(int)):
                        frei = False
                        break
                gesperrt = 0.0 if frei else gesperrt + 2 * SCHRITT
            if gesperrt > 0.0:
                fahr = dreh = 0.0
                v = w = 0.0
            x, y, g = x + fahr * math.cos(g) * SCHRITT, y + fahr * math.sin(g) * SCHRITT, g + dreh * SCHRITT
            t += SCHRITT
            wandern += rng.normal(0.0, 1.0, 3) * unruhe * math.sqrt(2 * SCHRITT / 8.0) - wandern * SCHRITT / 8.0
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
                spur.append((x, y, g))
            if math.hypot(x - stand[1], y - stand[2]) > 0.10:
                stand = (t, x, y)
            if gesperrt > 2.0 or t - stand[0] > 25.0:
                art = "gesperrt" if gesperrt > 2.0 else "wartet: " + regel.waiting if wartet > 10.0 else "kein Fortschritt"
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


def reihe(datei, anzahl, saat, domain, werte, tuerweg, von=None, nach=None, tuer=None, abstand=None, rutschen=(0.0, 0.0), nur=(), seitlich=None,
          sekunden=math.inf):
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("abgebrochen"))        # damit auch der Planer endet
    rng, ende = np.random.default_rng(saat), time.time() + sekunden
    wohnung = Wohnung(datei, tuer)
    verzug = Verzug(rng, wohnung.welt.start)
    planer = Planer(wohnung, verzug, rng, domain, werte)
    aus = []
    try:
        if von:
            wohnung.ziele["Start"] = von
        paare = [(a, b) for a in wohnung.ziele for b in wohnung.ziele if a != b and b != "Start" and (not von or a == "Start") and nach in (None, b)
                 and (not nur or a in nur or b in nur)]
        for k in range(anzahl):
            if time.time() > ende:
                break
            a, b = paare[(k + saat) % len(paare)]
            r = fahren(wohnung, planer, verzug, rng, wohnung.ziele[a], wohnung.ziele[b], tuerweg, abstand=abstand, rutschen=rutschen, seitlich=seitlich)
            aus.append(dict(von=a, nach=b, an=r[0], anlaeufe=r[1], abstand=round(100 * r[2], 1), klemmen=r[3], tueren=tuerversatz(wohnung, r[4]), dauer=round(r[5]),
                            sprung=round(max(r[6], default=0.0)), spruenge=sum(s > 15.0 for s in r[6])))
            print("#" + json.dumps(aus[-1], ensure_ascii=False), flush=True)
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
    a.add_argument("--seitlich", type=float, help="davon abweichender Schutzabstand zur Seite, NUR in dieser Rechnung, m")
    a.add_argument("--kasten", type=float, default=0.05, help="Kästchengröße der Karte, m")
    a.add_argument("--rutschen", default="0,0", help="Streuung an jeder Schwelle: cm,Grad")
    a.add_argument("--ohne-tuerweg", action="store_true")
    a.add_argument("--ausfuehrlich", action="store_true")
    a.add_argument("--teil", type=int, help=argparse.SUPPRESS)
    args = a.parse_args()
    KASTEN = args.kasten
    if args.teil is not None:
        start = [float(v) for v in args.von.split(",")] if args.von else None
        reihe(args.welt, args.fahrten, args.saat + 100 * args.teil, 180 + args.teil, json.loads(args.werte), not args.ohne_tuerweg,
              start and (start[0], start[1], math.radians(start[2])), args.nach, args.tuer, args.abstand,
              (lambda q: (q[0] / 100, math.radians(q[1])))([float(v) for v in args.rutschen.split(",")]), [n for n in args.nur.split(",") if n], args.seitlich, args.sekunden)
        sys.exit(0)
    je = max(1, args.fahrten // args.kerne)
    umgebung = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    laeufe = [subprocess.Popen([sys.executable, __file__, *[s for s in sys.argv[1:] if s != "--ausfuehrlich"], "--fahrten", str(je), "--teil", str(k)],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=umgebung) for k in range(args.kerne)]
    alle = []
    for lauf in laeufe:
        text, _ = lauf.communicate()
        alle += [json.loads(z[1:]) for z in text.splitlines() if z.startswith("#")]
        if lauf.returncode:
            print(text[-1500:])
    if not alle:
        sys.exit("keine Fahrt gelungen")
    versatz = np.abs([v for f in alle for v in f["tueren"]] or [0.0])
    print(f"{Path(args.welt).stem}: {sum(f['an'] for f in alle)} von {len(alle)} angekommen, {sum(f['an'] and f['anlaeufe'] == 1 for f in alle)} im ersten Anlauf; "
          f"{sum(f['abstand'] <= 0.05 for f in alle)} mit Berührung, kleinster Abstand {min(f['abstand'] for f in alle):.1f} cm, Median {np.median([f['abstand'] for f in alle]):.1f} cm; "
          f"{len(versatz)} Türen, im Mittel {versatz.mean():.1f} cm neben der Mitte, größter {versatz.max():.1f} cm")
    print(f"   Wegsprünge über 15 Grad: {sum(f['spruenge'] for f in alle)} in {sum(f['spruenge'] > 0 for f in alle)} Fahrten, größter {max(f['sprung'] for f in alle)} Grad; Dauer im Median {np.median([f['dauer'] for f in alle]):.0f} s")
    orte = collections.Counter((k[0], round(k[1] * 2) / 2, round(k[2] * 2) / 2) for f in alle for k in f["klemmen"])
    for (art, x, y), n in orte.most_common(8):
        print(f"   {n}-mal {art} bei x {x} y {y}")
    if args.ausfuehrlich:
        for f in alle:
            if f["klemmen"] or not f["an"]:
                print("  ", f)
