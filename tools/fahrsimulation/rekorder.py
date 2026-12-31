"""Fahrtschreiber: nimmt eine Simulationsfahrt auf und schreibt sie für die App (tools/fahrsimulation_app).

Aufgenommen wird, was der Roboter wirklich tat (Lage, Neigung, Tempo, Abstand aus der Physik), was er sah
(Scan des STL-27L, Karte, Plan) und was die Software dazu sagte (/rosout). Nichts davon geht an den Roboter zurück.
"""
import base64
import json
import math
import re
import time
from functools import partial

import numpy as np
from nav_msgs.msg import OccupancyGrid, Path
from rcl_interfaces.msg import Log
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import JointState, LaserScan, PointCloud2
from std_msgs.msg import String
from tf2_ros import Buffer, TransformListener

from homemy_simulation.carried import ARM_OF, parse

LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
MANY = QoSProfile(depth=1000, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
TAKT = 0.05                 # s zwischen zwei Lagen in der Datei
MENSCHEN_TAKT = 0.1
STRAHLEN = 540              # so viele Richtungen je Scan behält die Datei
SCAN_PAUSE = 0.24           # s zwischen zwei gespeicherten Scans
KARTEN_PAUSE = 4.0
WOLKEN_PAUSE = 0.9          # s zwischen zwei gespeicherten Wolken des L2
WOLKEN_RASTER = 0.08        # m; ein Punkt je Würfel, sonst wird die Datei für das Handy zu groß
STUFEN = {30: "warn", 40: "fehler", 50: "fehler"}
FARBE = re.compile(r"\x1b\[[0-9;]*m")


def b64(feld, art):
    return base64.b64encode(np.asarray(feld, dtype=art).tobytes()).decode()


def lauflaenge(zellen):
    """Uint8-Paare (Wert, Anzahl bis 255)"""
    aus = bytearray()
    grenzen = np.flatnonzero(np.diff(zellen)) + 1
    for a, b in zip(np.append(0, grenzen), np.append(grenzen, len(zellen))):
        n = int(b - a)
        while n > 0:
            aus += bytes((int(zellen[a]), min(255, n)))
            n -= 255
    return base64.b64encode(bytes(aus)).decode()


def einpassen(paare):
    """Drehung und Verschiebung, mit denen die Karte am besten auf der echten Wohnung liegt: [x, y, Winkel].

    paare: Zeilen (x, y in der Karte, x, y in der Wohnung), beide für denselben Augenblick. Eine Karte ist immer etwas
    verdreht. Nur am Startpunkt angelegt, wirken 1,5 Grad am anderen Ende der Wohnung wie 15 cm Fehler beim Orten.
    Zu wenig Weg legt keinen Winkel fest, dann kommt None zurück.
    """
    p = np.asarray(paare, dtype=float).reshape(-1, 4)
    if len(p) < 10 or np.ptp(p[:, :2], axis=0).max() < 1.0:
        return None
    k, w = p[:, :2] - p[:, :2].mean(0), p[:, 2:] - p[:, 2:].mean(0)
    a = math.atan2((k[:, 0] * w[:, 1] - k[:, 1] * w[:, 0]).sum(), (k * w).sum())
    x, y = p[:, 2:].mean(0) - drehen(p[:, :2].mean(0), a)
    return [float(x), float(y), a]


def zusammenfassen(logs, pause=10.0):
    """Dieselbe Warnung innerhalb von ``pause`` Sekunden nur einmal, mit ihrer Anzahl. Eine Kostenkarte wiederholt ihre fünfmal je Sekunde."""
    aus, offen = [], {}
    for zeit, art, wer, text in sorted(logs, key=lambda z: z[0]):
        schluessel = wer, re.sub(r"[-+\d.]+", "", text)
        alt = offen.get(schluessel)
        if art in ("warn", "fehler") and alt and zeit - alt["bis"] < pause:
            alt.update(bis=zeit, mal=alt["mal"] + 1)
            continue
        aus.append([zeit, art, wer, text])
        if art in ("warn", "fehler"):
            offen[schluessel] = dict(bis=zeit, mal=1, zeile=aus[-1])
            aus[-1].append(offen[schluessel])
    for zeile in aus:
        if len(zeile) > 4:
            wie_oft = zeile.pop()
            if wie_oft["mal"] > 1:
                zeile[3] += f" ({wie_oft['mal']}-mal bis {int(wie_oft['bis'] // 60)}:{int(wie_oft['bis'] % 60):02d})"
    return aus


def drehen(punkte, a):
    p = np.asarray(punkte, dtype=float)
    return np.stack([math.cos(a) * p[..., 0] - math.sin(a) * p[..., 1], math.sin(a) * p[..., 0] + math.cos(a) * p[..., 1]], axis=-1)


WARTEN = {"not measured": "Der Laser hat sie noch nicht gemessen", "not looked beside": "Der L2 sieht nach, ob etwas vorsteht", "blocked": "Es steht etwas darin", "too narrow": "Sie ist zu schmal"}
KOMMT_NICHT_WEG = {"wheels spin": "Die Räder drehen durch", "turns behind": "In der Tür ist kein Platz zum Umdrehen: Er fährt erst hindurch", "too close": "Er steht zu dicht an etwas und weiß nicht, auf welchem Weg er dorthin kam"}


class Rekorder:
    def __init__(self, node, start):
        """start: Lage der Achse in der Welt beim Einschalten, dort liegt der Ursprung der ersten Karte."""
        self.node, self.start, self.t0 = node, tuple(start), None
        self.lagen, self.scans, self.karten, self.plaene, self.logs, self.marken = [], [], [], [], [], []
        self.letzter_scan = self.letzte_karte = self.letzte_wolke = 0.0
        self.wolken = []            # (t, Punkte in der Wohnung): was der L2 nach dem Filter als Hindernis meldet
        self.zustand = None
        self.menschen = []          # (t, [[x, y, Winkel, gelaufener Weg, geht gerade], ...])
        self.scan_art = None
        self.puffer = Buffer(node=node)
        self.zuhoerer = TransformListener(self.puffer, node)
        self.gemessen = []          # Türen, die seit dem letzten Ereignis schon im Protokoll stehen
        self.klinken, self.niedrig, self.wartet = [], [], ""
        self.tuerweg = []           # (t, Meldung von door_path im Wortlaut), für die Fehlersuche
        self.unwissend = []         # (von, bis): jemand hat den Roboter weggeschoben, und er kann noch nicht wissen, wo er steht
        self.ortung = []            # (t, x, y, Winkel in der Karte, x, y, Winkel in der Wohnung), jeweils die Achse
        node.create_subscription(String, "/homemy/sim/state_json", self._lage, 50)
        node.create_subscription(LaserScan, "/scan", self._scan, qos_profile_sensor_data)
        node.create_subscription(OccupancyGrid, "/map", self._karte, LATCHED)
        node.create_subscription(Path, "/homemy/door_path/path", self._plan, 5)      # der Weg, den der Regler fährt
        node.create_subscription(String, "/homemy/door_path/status_json", self._tuer, LATCHED)
        node.create_subscription(Log, "/rosout", self._log, MANY)
        node.create_subscription(PointCloud2, "/l2/obstacles", self._l2, qos_profile_sensor_data)     # nur mit L2
        node.create_timer(0.5, self._orten)
        self.arme, self.haelt = {}, {}                          # {"left": [(t, [6 Winkel in rad]), ...]} und {"left": [was, [[von, bis], ...]]}

    def arm_dazu(self, was):
        """Ein Arm, den ein Programm bewegt, wie arm_programs der Simulation: left:mug."""
        for seite, ding in parse(was).items():
            self.arme[seite], self.haelt[seite] = [], [ding, []]
            vor = f"/arm_{ARM_OF[seite]}/"
            self.node.create_subscription(JointState, vor + "joint_states", partial(self._gelenke, self.arme[seite]), 5)
            self.node.create_subscription(String, vor + "arm/auftrag", partial(self._arm, self.haelt[seite][1]), LATCHED)

    def _gelenke(self, reihe, m):
        """Zehnmal je Sekunde, solange er sich bewegt. Vor jeder Bewegung noch einmal die alte Haltung, sonst schwebte er langsam los."""
        if self.t0 is None or reihe and self.jetzt() - reihe[-1][0] < 0.1 or not all(map(math.isfinite, m.position[:6])):
            return
        jetzt, winkel = self.jetzt(), list(m.position[:6])
        if not reihe or max(abs(a - b) for a, b in zip(winkel, reihe[-1][1])) > 0.005:
            if reihe and jetzt - reihe[-1][0] > 0.3:
                reihe.append((jetzt - 0.1, reihe[-1][1]))
            reihe.append((jetzt, winkel))

    def _arm(self, zeiten, m):
        if self.t0 is None:
            return
        haelt, offen = json.loads(m.data).get("in_der_hand") is True, bool(zeiten) and zeiten[-1][1] is None
        if haelt and not offen:
            zeiten.append([round(self.jetzt(), 2), None])
        elif offen and not haelt:
            zeiten[-1][1] = round(self.jetzt(), 2)

    def beginnen(self):
        self.t0 = time.time()

    def jetzt(self):
        return time.time() - self.t0

    def ereignis(self, text, art="gut", quelle="Ablauf"):
        """art: gut oder schlecht, für die Marke auf der Zeitleiste"""
        print(f"[{self.jetzt():6.1f}] {text}", flush=True)
        self.gemessen.clear()
        self.klinken.clear()
        self.niedrig.clear()
        self.marken.append([round(self.jetzt(), 2), art, text])
        self.logs.append([round(self.jetzt(), 2), "ereignis", quelle, text])

    def sagt(self, text):
        """Was die HomeMY-App dem Menschen gerade anzeigt"""
        self.logs.append([round(self.jetzt(), 2), "info", "mission", text])

    def _lage(self, m):
        z = json.loads(m.data)
        self.zustand = z
        if self.t0 is not None and "people" in z:
            self.menschen.append((z["time"] - self.t0, z["people"]))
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

    def _l2(self, m):
        """Eine Wolke je Sekunde, in die Wohnung gelegt: Die Punkte kommen im Rahmen der Robotermitte."""
        if self.t0 is None or len(self.lagen) < 2 or self.jetzt() - self.letzte_wolke < WOLKEN_PAUSE:
            return
        self.letzte_wolke = self.jetzt()
        p = np.frombuffer(bytes(m.data), np.uint8).reshape(-1, m.point_step)[:, :12].copy().view("<f4").reshape(-1, 3)
        # Mit der Lage, an der gemessen wurde: Die Wolke kommt 0,2 s später an, beim Drehen sind das 4 cm auf 1,5 m.
        t, spur = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9 - self.t0, np.array([z[:4] for z in self.lagen[-50:]])
        x, y, yaw = (np.interp(t, spur[:, 0], spalte) for spalte in (spur[:, 1], spur[:, 2], np.unwrap(spur[:, 3])))
        p = np.column_stack([drehen(p[:, :2], yaw) + [x, y], p[:, 2]])
        self.wolken.append((self.jetzt(), p[np.unique(np.floor(p / WOLKEN_RASTER).astype(int), axis=0, return_index=True)[1]]))

    def _karte(self, m):
        if self.t0 is None or (self.karten and self.jetzt() - self.letzte_karte < KARTEN_PAUSE):
            return
        self.letzte_karte = self.jetzt()
        z = np.asarray(m.data, dtype=np.int16)
        zellen = np.where(z < 0, 0, np.where(z >= 65, 2, np.where(z <= 25, 1, 0))).astype(np.uint8)
        self.karten.append(dict(t=round(self.jetzt(), 2), b=m.info.width, h=m.info.height, zelle=round(m.info.resolution, 4),
                                x=round(m.info.origin.position.x, 3), y=round(m.info.origin.position.y, 3),
                                zellen=lauflaenge(zellen)))

    def _plan(self, m):
        if self.t0 is None:
            return
        punkte, letzter = [], None
        for p in m.poses:
            x, y = p.pose.position.x, p.pose.position.y
            if letzter is None or math.hypot(x - letzter[0], y - letzter[1]) > 0.08:
                letzter = x, y
                punkte.append((x, y))
        if self.plaene and len(punkte) == len(self.plaene[-1]["xy"]):
            alt = self.plaene[-1]
            weiteste = max((math.dist(a, b) for a, b in zip(alt["xy"], punkte)), default=0.0)
            if weiteste < 0.005 or weiteste < 0.3 and self.jetzt() - alt["t"] < 2.0:
                return                                          # vor Türen rückt er jede Sekunde um Millimeter
        self.plaene.append(dict(t=round(self.jetzt(), 2), xy=punkte))

    def _tuer(self, m):
        """Je eine Zeile im Protokoll: Tür gemessen, Klinke erkannt, Roboter wartet davor, Weg zu knapp."""
        if self.t0 is None:
            return
        stand = json.loads(m.data)
        self.tuerweg.append(f"{self.jetzt():.2f} {m.data}")
        if stand["waiting"] != self.wartet:
            self.wartet = stand["waiting"]
            if self.wartet:
                self.logs.append([round(self.jetzt(), 2), "info", "door_path",
                                  KOMMT_NICHT_WEG.get(self.wartet) or "Wartet vor der Tür: " + WARTEN.get(self.wartet, self.wartet)])
        if stand.get("asks_for_another_path"):
            self.logs.append([round(self.jetzt(), 2), "info", "door_path", "Neben dem geplanten Weg steht etwas: Er sucht einen anderen"])
        neben = stand.get("low_thing")
        if neben and all(math.dist((neben["x"], neben["y"]), o) > 0.5 for o in self.niedrig):
            self.niedrig.append((neben["x"], neben["y"]))
            self.logs.append([round(self.jetzt(), 2), "info", "door_path",
                              f"Neben etwas Niedrigem bleiben {100 * neben['width_m']:.0f} cm: Er stellt sich in die Mitte und fährt gerade hindurch"])
        for t in stand["doors"]:
            if t.get("stands_out_cm") and all(math.dist((t["x"], t["y"]), o) > 0.3 for o in self.klinken):
                self.klinken.append((t["x"], t["y"]))
                self.logs.append([round(self.jetzt(), 2), "info", "door_path",
                                  f"Klinke erkannt: Der L2 sieht etwas {max(t['stands_out_cm']):.0f} cm in den Weg stehen, der Roboter weicht aus"])
            if t["measured"] and all(math.dist((t["x"], t["y"]), o) > 0.3 for o in self.gemessen):
                self.gemessen.append((t["x"], t["y"]))
                text = f"Tür gemessen: {100 * t['width_m']:.0f} cm breit, Mitte {abs(t['beside_map_cm']):.1f} cm weiter {'links' if t['beside_map_cm'] > 0 else 'rechts'} als auf der Karte"
                self.logs.append([round(self.jetzt(), 2), "info", "door_path", text.replace(".", ",")])

    def _log(self, m):
        if self.t0 is None or m.level < 20 or m.name.startswith("homemy_e2e") or m.name == "fahrt":
            return
        zeit = m.stamp.sec + m.stamp.nanosec * 1e-9 - self.t0
        if zeit < -0.5:
            return                                              # /rosout liefert auch, was vor der Aufnahme war
        if m.name == "controller_server" and m.msg.endswith("Aborting handle."):
            return                                              # harmlos: Der Regler wechselt, das ältere von zwei Zielen verfällt. Echte Abbrüche nennen ihren Grund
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
        z = self.zustand
        self.ortung.append((self.jetzt(), t.transform.translation.x, t.transform.translation.y, 2 * math.atan2(t.transform.rotation.z, t.transform.rotation.w),
                            z["x"] + 0.0906 * math.cos(z["yaw"]), z["y"] + 0.0906 * math.sin(z["yaw"]), z["yaw"]))

    def kartenlage(self):
        """Wo die Karte in der Wohnung liegt: bestens eingepasst, bei zu kurzer Fahrt am Startpunkt angelegt."""
        return einpassen([o[1:3] + o[4:6] for o in self.ortung]) or list(self.start)

    def ortungsfehler(self):
        """Je Zeile: Zeit und Abstand in m zwischen geglaubter und wahrer Lage, ohne die Verdrehung der ganzen Karte."""
        if not self.ortung:
            return None
        o, (x, y, a) = np.array(self.ortung), self.kartenlage()
        return np.column_stack([o[:, 0], np.linalg.norm(drehen(o[:, 1:3], a) + [x, y] - o[:, 4:6], axis=1)])

    def schreiben(self, pfad, kennung, zuhause, zahlen, v_max=0.15, dazu=(), traegt=None):
        """Schreibt die Datei für die App und gibt die Dauer zurück."""
        roh = np.array([z for z in self.lagen if z[0] >= 0.0])
        t = np.arange(0.0, roh[-1, 0], TAKT)
        spalten = "x y yaw nick roll hoehe v w vSoll wSoll abstand radL radR".split()
        spur = {}
        for i, name in enumerate(spalten, start=1):
            werte = np.unwrap(roh[:, i]) if name == "yaw" else roh[:, i]
            spur[name] = b64(np.interp(t, roh[:, 0], werte), "<f4")
        o, lage = self.ortungsfehler(), self.kartenlage()
        if o is not None:
            spur["ortung"] = b64(np.interp(t, o[:, 0], o[:, 1]), "<f4")
        karten = [dict(k, lage=[round(v, 4) for v in lage]) for k in self.karten]
        plaene = [dict(t=p["t"], xy=[round(float(v), 3) for v in (drehen(p["xy"], lage[2]) + lage[:2]).ravel()]) for p in self.plaene if p["xy"]]
        scans = [s for s in self.scans if s[0] >= 0.0]
        n, winkel0, schritt = self.scan_art or (1, 0.0, 1.0)
        daten = dict(format=1, id=kennung, zuhause=zuhause, takt=TAKT, dauer=round(float(t[-1]), 2), vMax=v_max, spur=spur,
                     scans=dict(t=[round(s[0], 2) for s in scans], n=n, winkel0=winkel0, schritt=schritt,
                                mm=b64(np.concatenate([s[1] for s in scans]) if scans else [], "<u2")),
                     karten=karten, plaene=plaene, kartenlage=[round(v, 4) for v in lage], logs=zusammenfassen(self.logs), marken=self.marken, zahlen=zahlen)
        if traegt:
            daten["traegt"] = traegt
        if self.arme:
            daten["arme"] = {seite: dict(t=[round(max(0.0, z[0]), 2) for z in reihe], was=self.haelt[seite][0], haelt=self.haelt[seite][1],
                                         grad=b64(np.rint(np.degrees([z[1] for z in reihe]) * 10).astype(np.int16) if reihe else [], "<i2"))
                             for seite, reihe in self.arme.items()}
        if self.menschen:
            zeiten, stand = np.array([m[0] for m in self.menschen]), np.array([m[1] for m in self.menschen], dtype=float)
            takte = np.arange(0.0, t[-1], MENSCHEN_TAKT)
            nummer = np.clip(np.searchsorted(zeiten, takte), 0, len(zeiten) - 1)         # nicht mitteln: Wer steht, dessen Beine stehen
            daten["menschen"] = dict(takt=MENSCHEN_TAKT, wer=[{name: b64(stand[nummer, n, i], "<f4") for i, name in enumerate(("x", "y", "yaw", "weg", "geht"))}
                                                             for n in range(stand.shape[1])])
        if dazu:
            daten["dazu"] = [dict(name=d["name"], farbe=d["farbe"], kisten=d["boxes"]) for d in dazu]
        if self.wolken:
            daten["l2"] = dict(schritt=0.001, t=[round(w[0], 2) for w in self.wolken], n=[len(w[1]) for w in self.wolken],
                               p=b64(np.rint(np.concatenate([w[1] for w in self.wolken]) * 1000).astype(np.int16), "<i2"))
        pfad.write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        return daten["dauer"]
