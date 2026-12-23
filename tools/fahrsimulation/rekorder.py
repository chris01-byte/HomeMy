"""Fahrtschreiber: nimmt eine Simulationsfahrt auf und schreibt sie für die App (tools/fahrsimulation_app).

Aufgenommen wird, was der Roboter wirklich tat (Lage, Neigung, Tempo, Abstand aus der Physik), was er sah
(Scan des STL-27L, Karte, Plan) und was die Software dazu sagte (/rosout). Nichts davon geht an den Roboter zurück.
"""
import base64
import json
import math
import re
import time

import numpy as np
from nav_msgs.msg import OccupancyGrid, Path
from rcl_interfaces.msg import Log
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from tf2_ros import Buffer, TransformListener

LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
MANY = QoSProfile(depth=1000, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
TAKT = 0.05                 # s zwischen zwei Lagen in der Datei
STRAHLEN = 540              # so viele Richtungen je Scan behält die Datei
SCAN_PAUSE = 0.24           # s zwischen zwei gespeicherten Scans
KARTEN_PAUSE = 4.0
STUFEN = {30: "warn", 40: "fehler", 50: "fehler"}
FARBE = re.compile(r"\x1b\[[0-9;]*m")


def b64(feld, art):
    return base64.b64encode(np.asarray(feld, dtype=art).tobytes()).decode()


def lauflaenge(zellen):
    """Uint8-Paare (Wert, Anzahl bis 255)"""
    aus, i = bytearray(), 0
    grenzen = np.flatnonzero(np.diff(zellen)) + 1
    for a, b in zip(np.append(0, grenzen), np.append(grenzen, len(zellen))):
        n = int(b - a)
        while n > 0:
            aus += bytes((int(zellen[a]), min(255, n)))
            n -= 255
    return base64.b64encode(bytes(aus)).decode()


class Rekorder:
    def __init__(self, node, start):
        """start: Lage der Achse in der Welt beim Einschalten, dort liegt der Ursprung der ersten Karte."""
        self.node, self.start, self.t0 = node, tuple(start), None
        self.lagen, self.scans, self.karten, self.plaene, self.logs, self.marken = [], [], [], [], [], []
        self.letzter_scan = self.letzte_karte = 0.0
        self.zustand = None
        self.scan_art = None
        self.puffer = Buffer(node=node)
        self.zuhoerer = TransformListener(self.puffer, node)
        self.ortung = []            # (t, Fehler m, Fehler Grad)
        node.create_subscription(String, "/homemy/sim/state_json", self._lage, 50)
        node.create_subscription(LaserScan, "/scan", self._scan, qos_profile_sensor_data)
        node.create_subscription(OccupancyGrid, "/map", self._karte, LATCHED)
        node.create_subscription(Path, "/plan", self._plan, 5)
        node.create_subscription(Log, "/rosout", self._log, MANY)
        node.create_timer(0.5, self._orten)

    def beginnen(self):
        self.t0 = time.time()

    def jetzt(self):
        return time.time() - self.t0

    def ereignis(self, text, art="gut", quelle="Ablauf"):
        """art: gut oder schlecht, für die Marke auf der Zeitleiste"""
        print(f"[{self.jetzt():6.1f}] {text}", flush=True)
        self.marken.append([round(self.jetzt(), 2), art, text])
        self.logs.append([round(self.jetzt(), 2), "ereignis", quelle, text])

    def _lage(self, m):
        z = json.loads(m.data)
        self.zustand = z
        if self.t0 is not None:
            self.lagen.append((z["time"] - self.t0, z["x"], z["y"], z["yaw"], z["pitch"], z["roll"], z["height"], z["v"], z["w"], z["v_asked"],
                               z["w_asked"], z["clearance"], z["wheels"][0], z["wheels"][1]))

    def _scan(self, m):
        if self.t0 is None or self.jetzt() - self.letzter_scan < SCAN_PAUSE:
            return
        self.letzter_scan = self.jetzt()
        r, schritt = np.asarray(m.ranges, dtype=float), max(1, len(m.ranges) // STRAHLEN)
        r = r[::schritt][:STRAHLEN]
        self.scan_art = (len(r), m.angle_min, m.angle_increment * schritt)
        self.scans.append((m.header.stamp.sec + m.header.stamp.nanosec * 1e-9 - self.t0,
                           np.where(np.isfinite(r) & (r > 0.0) & (r < 60.0), np.rint(np.nan_to_num(r, posinf=0.0) * 1000), 0).astype(np.uint16)))

    def _karte(self, m):
        if self.t0 is None or (self.karten and self.jetzt() - self.letzte_karte < KARTEN_PAUSE):
            return
        self.letzte_karte = self.jetzt()
        z = np.asarray(m.data, dtype=np.int16)
        zellen = np.where(z < 0, 0, np.where(z >= 65, 2, np.where(z <= 25, 1, 0))).astype(np.uint8)
        self.karten.append(dict(t=round(self.jetzt(), 2), b=m.info.width, h=m.info.height, zelle=round(m.info.resolution, 4),
                                x=round(m.info.origin.position.x, 3), y=round(m.info.origin.position.y, 3), lage=[round(v, 4) for v in self.start],
                                zellen=lauflaenge(zellen)))

    def in_welt(self, x, y):
        sx, sy, w = self.start
        return sx + math.cos(w) * x - math.sin(w) * y, sy + math.sin(w) * x + math.cos(w) * y

    def _plan(self, m):
        if self.t0 is None:
            return
        punkte, letzter = [], None
        for p in m.poses:
            x, y = p.pose.position.x, p.pose.position.y
            if letzter is None or math.hypot(x - letzter[0], y - letzter[1]) > 0.08:
                letzter = x, y
                punkte += [round(v, 3) for v in self.in_welt(x, y)]
        if not self.plaene or self.plaene[-1]["xy"] != punkte:
            self.plaene.append(dict(t=round(self.jetzt(), 2), xy=punkte))

    def _log(self, m):
        if self.t0 is None or m.level < 20 or m.name.startswith("homemy_e2e") or m.name == "fahrt":
            return
        zeit = m.stamp.sec + m.stamp.nanosec * 1e-9 - self.t0
        if zeit < -0.5:
            return                                              # /rosout liefert auch, was vor der Aufnahme war
        zeile = [round(max(0.0, zeit), 2), STUFEN.get(m.level, "info"), m.name, FARBE.sub("", m.msg).strip()[:400]]
        if self.logs and self.logs[-1][2:] == zeile[2:] and zeile[0] - self.logs[-1][0] < 5.0:
            return                                              # dieselbe Zeile gleich noch einmal
        self.logs.append(zeile)

    def _orten(self):
        """Wo glaubt der Roboter zu sein, und wo ist er wirklich?"""
        if self.t0 is None or self.zustand is None:
            return
        try:
            t = self.puffer.lookup_transform("map", "base_link", Time())
        except Exception:                                       # noqa: BLE001 - noch keine Ortung
            return
        x, y = self.in_welt(t.transform.translation.x, t.transform.translation.y)
        g = 2 * math.atan2(t.transform.rotation.z, t.transform.rotation.w) + self.start[2]
        z = self.zustand
        ax, ay = z["x"] + 0.0906 * math.cos(z["yaw"]), z["y"] + 0.0906 * math.sin(z["yaw"])
        d = math.atan2(math.sin(g - z["yaw"]), math.cos(g - z["yaw"]))
        self.ortung.append((self.jetzt(), math.hypot(x - ax, y - ay), math.degrees(d)))

    def schreiben(self, pfad, kennung, zuhause, zahlen, v_max=0.15):
        """Schreibt die Datei für die App und gibt die Dauer zurück."""
        roh = np.array([z for z in self.lagen if z[0] >= 0.0])
        t = np.arange(0.0, roh[-1, 0], TAKT)
        spalten = "x y yaw nick roll hoehe v w vSoll wSoll abstand radL radR".split()
        spur = {}
        for i, name in enumerate(spalten, start=1):
            werte = np.unwrap(roh[:, i]) if name == "yaw" else roh[:, i]
            spur[name] = b64(np.interp(t, roh[:, 0], werte), "<f4")
        if self.ortung:
            o = np.array(self.ortung)
            spur["ortung"] = b64(np.interp(t, o[:, 0], o[:, 1]), "<f4")
        scans = [s for s in self.scans if s[0] >= 0.0]
        n, winkel0, schritt = self.scan_art or (1, 0.0, 1.0)
        daten = dict(format=1, id=kennung, zuhause=zuhause, takt=TAKT, dauer=round(float(t[-1]), 2), vMax=v_max, spur=spur,
                     scans=dict(t=[round(s[0], 2) for s in scans], n=n, winkel0=winkel0, schritt=schritt,
                                mm=b64(np.concatenate([s[1] for s in scans]) if scans else [], "<u2")),
                     karten=self.karten, plaene=self.plaene, logs=sorted(self.logs, key=lambda z: z[0]), marken=self.marken, zahlen=zahlen)
        pfad.write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        return daten["dauer"]
