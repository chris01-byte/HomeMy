"""Lässt die echte HomeMY-Software durch eine virtuelle Wohnung fahren und nimmt die Fahrt für die App auf.

Aufruf (ROS, Pakete und Herstellertreiber gesourct):
    python3 fahrt.py kartieren --lager ~/fahrsim/zuhause_1
    python3 fahrt.py raum --ziel kueche --lager ~/fahrsim/zuhause_1 [--l2]

kartieren: Ein nachgebildeter Mensch fährt am Controller durch alle Räume, SLAM baut die Karte. Danach liegen Karte,
           Räume und Endlage im Lager.
raum:      Neustart an der Endlage aus dem Lager, dann „fahre in Raum ...“ wie aus der HomeMY-App.

Diese Datei spielt Mensch und App. Alles andere ist die unveränderte Roboter-Software gegen nachgebildete Geräte.
"""
import argparse
import heapq
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "src" / "homemy_bringup" / "test"), str(Path(__file__).resolve().parent)]
from ament_index_python.packages import PackageNotFoundError, get_package_prefix  # noqa: E402
from e2e_support import free_udp_ports, launched, set_parameter  # noqa: E402
from geometry_msgs.msg import PoseWithCovarianceStamped  # noqa: E402
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue  # noqa: E402
from rcl_interfaces.srv import SetParameters  # noqa: E402
from rclpy.experimental import EventsExecutor  # noqa: E402
from rclpy.qos import QoSProfile  # noqa: E402
from rclpy.time import Time  # noqa: E402
from std_msgs.msg import String  # noqa: E402
from std_srvs.srv import Trigger  # noqa: E402

from homemy_simulation.carried import ARM_OF, parse  # noqa: E402
from homemy_simulation.home import Home  # noqa: E402

from rekorder import LATCHED, Rekorder, drehen  # noqa: E402
from tueren import durchfahrten  # noqa: E402

APP = REPO / "tools" / "fahrsimulation_app" / "daten"
WELTEN = REPO / "src" / "homemy_simulation" / "worlds"
BEFEHL = {"modus": "/homemy/mapping_mode/command_json", "karte": "/homemy/map_manager/command_json",
          "raeume": "/homemy/room_manager/command_json", "mission": "/homemy/mission/command_json"}
STATUS = {"modus": "/homemy/mapping_mode/status_json", "karte": "/homemy/map_manager/status_json",
          "raeume": "/homemy/room_manager/status_json", "mission": "/homemy/mission/status_json",
          "ortung": "/homemy/localization/status_json", "tor": "/homemy/motion_gate/status_json"}


ZU_SPAET = "timestamps differ on"       # so meldet der Kollisionswächter Daten des L2, die zu alt bei ihm ankommen
# Öfter als das, und der Auftrag gelang nicht: Schuld war der Rechner. Auf GitHub stand der Roboter so mit 241 alten Meldungen drei
# Minuten in einer Tür, durch die er am selben Tag ohne eine einzige fuhr (25.12.2026). Eigener Rückgabewert, wie EX_TEMPFAIL.
ZU_LANGSAM, RECHNER_ZU_LANGSAM = 100, 75
ABSTAND = 11                    # Stelle des Abstands zum nächsten Ding in Rekorder.lagen
# Auf dem Roboter hat die Software den Rechner für sich, hier teilt sie ihn mit der nachgebildeten Welt. Als der Prüfrechner
# zeitweise nur halb so schnell war, kamen die Daten des L2 hundertmal je Fahrt zu spät (24.12.2026). Was nicht warten kann, geht vor:
EILIG = ("sim_base", "sim_l2", "drivebase", "hwt601_imu", "yaw_rate", "ldlidar_stl_ros2_node", "scan_normalize", "scan_mask", "l2_driver",
         "l2_filter", "table_edge", "speed_governor", "collision_monitor", "stop_latch", "velocity_smoother", "motion_gate")


def eingriffe(protokoll):
    """Wie oft musste etwas eingreifen? Aus dem Protokoll der Software: Riegel des L2 nach der ersten Freigabe zu, zurückgesetzt, neuer Anlauf."""
    riegel, offen = 0, False
    for zeile in protokoll.splitlines():
        if "stop latch open" in zeile:
            offen = True
        elif offen and "stop latch closed" in zeile:
            riegel, offen = riegel + 1, False
    return dict(l2_riegel=riegel, zurueck=protokoll.count("goes back on the way it has just come"), neue_anlaeufe=protokoll.count("Goal failed"),
                zu_spaet=protokoll.count(ZU_SPAET))


NORMAL = ("observation buffer", "Aborting handle", "No goal checker", "No progress checker")      # beim Wechsel des Reglers und beim Start


def mitschrift(protokoll, t0, dauer, pause=10.0):
    """Was Schutz, Türregel und Ortung während der Fahrt gemeldet haben und alle Warnungen, mit der Zeit der Fahrt.

    Dieselbe Meldung innerhalb von ``pause`` Sekunden steht nur einmal da, mit ihrer Anzahl."""
    zeilen, offen = [], {}
    for zeile in protokoll.splitlines():
        teile = re.match(r"\[(\w+)-\d+\] \[(\w+)\] \[([\d.]+)\] \[[^\]]*\]: (.*)", zeile)
        if not teile or any(n in zeile for n in NORMAL) or not t0 <= float(teile[3]) <= t0 + dauer:
            continue
        wer, art, zeit, text = teile[1], teile[2], float(teile[3]) - t0, teile[4]
        if art == "INFO" and wer not in ("stop_latch", "door_path", "localization_manager", "l2_filter", "greifer"):
            continue
        dieselbe = offen.get(schluessel := (wer, re.sub(r"[-+\d.]+", "", text)))
        if dieselbe and zeit - dieselbe[4] < pause:
            dieselbe[3:] = dieselbe[3] + 1, zeit
        else:
            zeilen.append([zeit, wer, text[:200], 1, zeit])
            offen[schluessel] = zeilen[-1]
    return "\n".join(f"  {von:6.1f} {wer}: {text}" + (f"  ({mal}-mal bis {bis:.1f})" if mal > 1 else "") for von, wer, text, mal, bis in zeilen)


def tuerregel(meldungen, hoechstens=80):
    """Was die Türregel gemessen hat, sooft sich etwas änderte: worauf sie wartet, welcher Regler fährt und wo Klinken stehen."""
    zeilen, alt = [], None
    for zeile in meldungen:
        zeit, meldung = zeile.split(" ", 1)
        meldung = json.loads(meldung)
        klinken = [(n, "hinter" if wo > 0 else "vor", "links" if seite > 0 else "rechts", von, bis, tuer["width_m"], ragt)
                   for n, tuer in enumerate(meldung["doors"], 1) for (wo, seite, von, bis, _), ragt in zip(tuer["stands_out_where"], tuer["stands_out_cm"])]
        neu = meldung["waiting"], meldung["controller"], [(n, wo, seite, round(20 * von), round(20 * bis), round(50 * weit), round(ragt)) for n, wo, seite, von, bis, weit, ragt in klinken]
        if neu != alt:
            alt = neu
            zeilen.append(f"  {float(zeit):6.1f} {meldung['controller']}, wartet auf „{meldung['waiting']}“" + "".join(
                f", {n}. Tür ({100 * weit:.0f} cm): Klinke {100 * von:.0f} bis {100 * bis:.0f} cm {wo} der Wand {seite}, ragt {ragt:.0f} cm vor"
                for n, wo, seite, von, bis, weit, ragt in klinken))
    return "\n".join(zeilen[-hoechstens:])


def auszug(protokoll, letzte=60):
    """Jede Warnung beim ersten Mal, dann das Ende. Ohne die Kostenkarten, die fünfmal je Sekunde dasselbe melden."""
    zeilen = [z for z in protokoll.splitlines() if "observation buffer" not in z and "CMD:" not in z]
    neu, gesehen = [], set()
    for zeile in zeilen[:-letzte]:
        ohne_zahlen = re.sub(r"[\d.]+", "", zeile)
        if re.search(r"\[(WARN|ERROR|FATAL)\]|Traceback|Error:", zeile) and ohne_zahlen not in gesehen:
            gesehen.add(ohne_zahlen)
            neu.append(zeile)
    return "\n".join([*neu, "[...]", *zeilen[-letzte:]])


class Gescheitert(Exception):
    pass


def programme(domaene, namen):
    """Die Ordner in /proc der Programme dieser Fahrt, die so heißen."""
    for p in Path("/proc").iterdir():
        try:
            if p.name.isdigit() and f"ROS_DOMAIN_ID={domaene}".encode() in (p / "environ").read_bytes().split(b"\0"):
                teile = [Path(teil).name for teil in (p / "cmdline").read_text(errors="replace").split("\0") if "/lib/" in teil]
                if any(name in teile for name in namen):
                    yield p
        except OSError:
            continue


def vorrang(domaene):
    """Die eiligen Programme dieser Fahrt vor alle übrigen setzen; die Aufnahme tritt ganz zurück. Ohne das Recht dazu bleibt alles, wie es ist."""
    if not any(programme(domaene, ["drivebase"])):
        print("Der Motortreiber ist nicht zu finden, er bekommt keinen Vorrang.", flush=True)
    for p in programme(domaene, EILIG):
        try:
            for faden in (p / "task").iterdir():
                os.setpriority(os.PRIO_PROCESS, int(faden.name), -10)
        except OSError:
            continue
    for faden in os.listdir("/proc/self/task"):
        os.setpriority(os.PRIO_PROCESS, int(faden), 10)


class Fahrt:
    def __init__(self, stack, welt, start):
        self.stack, self.welt, self.start, self.n = stack, welt, tuple(start), 0
        self.node = stack["node"]
        self.executor = EventsExecutor(context=stack["context"])
        self.executor.add_node(self.node)
        self.status, self.bediener, self.anlage, self.auftrag, self.nothalt, self.begegnungen = {}, None, None, 0, None, None
        self.absturz, self.nichts_geht, self.gescheitert = None, 0, False
        self.senden = {k: self.node.create_publisher(String, t, 10) for k, t in BEFEHL.items()}
        self.gesagt = ""
        self.antworten = {}                 # je Kennung; die nächste Meldung kommt nach 0,1 s und darf sie nicht verdrängen
        alle = QoSProfile(depth=50, reliability=LATCHED.reliability, durability=LATCHED.durability)
        for k, t in STATUS.items():
            self.node.create_subscription(String, t, lambda m, k=k: self._status(k, json.loads(m.data)), alle)
        self.node.create_subscription(String, "/homemy/sim/operator_status", lambda m: setattr(self, "bediener", json.loads(m.data)), 10)
        self.node.create_subscription(String, "/homemy/sim/status_json", lambda m: setattr(self, "anlage", json.loads(m.data)), 10)
        self.rek = Rekorder(self.node, start)

    def _status(self, von, meldung):
        self.status[von] = meldung
        if meldung.get("request_id"):
            self.antworten[meldung["request_id"]] = meldung
        if von == "mission" and self.rek.t0 is not None and meldung.get("message") not in ("", None, self.gesagt):
            self.gesagt = meldung["message"]                # steht so in der HomeMY-App
            self.rek.sagt(self.gesagt)

    def warte(self, sekunden):
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            self.executor.spin_once(timeout_sec=0.02)

    def bis(self, wahr, frist, was):
        ende = time.monotonic() + frist
        while time.monotonic() < ende:
            self.executor.spin_once(timeout_sec=0.02)
            if wahr():
                return
        raise Gescheitert(f"nach {frist:.0f} s nicht erreicht: {was() if callable(was) else was}")

    def befehl(self, wohin, frist=20.0, **inhalt):
        self.n += 1
        kennung = f"fahrt-{self.n}"
        self.senden[wohin].publish(String(data=json.dumps(dict(inhalt, request_id=kennung))))
        self.bis(lambda: kennung in self.antworten, frist, f"Antwort auf {inhalt.get('command')}, letzte Meldung: {self.status.get(wohin)}")
        antwort = self.antworten.pop(kennung)
        if not antwort.get("ok"):
            raise Gescheitert(f"{inhalt.get('command')} abgelehnt: {antwort.get('message')}")
        return antwort

    def lage(self):
        z = self.rek.zustand
        return z["x"] + 0.0906 * math.cos(z["yaw"]), z["y"] + 0.0906 * math.sin(z["yaw"]), z["yaw"]

    def zu_karte(self, x, y):
        sx, sy, w = self.start_karte
        dx, dy = x - sx, y - sy
        return math.cos(w) * dx + math.sin(w) * dy, -math.sin(w) * dx + math.cos(w) * dy


def enge_tueren(welt):
    return [(d["name"], d["box"]) for d in welt["doors"] if max(d["box"][1] - d["box"][0], d["box"][3] - d["box"][2]) < 0.75]


def in_der_tuer(box, lage, bis=0.12):
    """(steht die Achse gerade zwischen den Pfosten, wie weit ist sie weg, liegt die Tür quer zu y)

    bis: so weit hinter der Mitte der Wand zählt es noch, m."""
    (x0, x1, y0, y1), (x, y, w) = box, lage
    quer = x1 - x0 < y1 - y0                                                # die Wand steht quer zu x
    weg, seite, vorn = x - (x0 + x1) / 2, y - (y0 + y1) / 2, math.cos(w)
    if not quer:
        weg, seite, vorn = seite, weg, math.sin(w)
    return abs(vorn) > 0.9 and abs(seite) < 0.15 and bis - 0.14 < math.copysign(weg, weg * vorn) < bis, math.hypot(weg, seite), quer


class Springer:
    """Setzt die Ortung in jeder engen Tür einmal auf die andere Seite der wahren Lage, ``weite`` m daneben.

    Am 24.12.2026 sprang sie zwischen den Pfosten von selbst, von 2,8 cm auf der einen auf 3,6 cm auf der anderen Seite. Der
    Roboter fand die Tür nicht wieder und blieb darin stehen.
    """

    def __init__(self, f, weite):
        self.f, self.weite, self.war = f, weite, None
        self.tueren = enge_tueren(f.welt)
        self.setzen = f.node.create_publisher(PoseWithCovarianceStamped, "/initialpose", 10)
        f.node.create_timer(0.05, self.schauen)

    def schauen(self):
        lage = self.f.lage()                                                # die Achse
        for name, box in self.tueren:
            darin, weit, quer = in_der_tuer(box, lage)
            if self.war == name and weit > 0.9:
                self.war = None
            if self.war != name and darin:
                self.war = name
                self.springen(name, lage, int(quer))

    def springen(self, name, wahr, achse):
        """achse: 0 oder 1, x oder y der Wohnung, zur Seite in dieser Tür."""
        kx, ky, dreh = self.f.rek.kartenlage()                              # die Karte in der Wohnung
        t = self.f.rek.puffer.lookup_transform("map", "base_link", Time()).transform
        glaubt = drehen([[t.translation.x, t.translation.y]], dreh)[0] + (kx, ky)
        fehler = glaubt[achse] - wahr[achse]
        neu = [wahr[0], wahr[1]]
        neu[achse] -= math.copysign(self.weite, fehler)
        (x, y), = drehen([[neu[0] - kx, neu[1] - ky]], -dreh)
        m = PoseWithCovarianceStamped()
        m.header.frame_id, m.header.stamp = "map", self.f.node.get_clock().now().to_msg()
        m.pose.pose.position.x, m.pose.pose.position.y, m.pose.pose.orientation = float(x), float(y), t.rotation
        m.pose.covariance[0] = m.pose.covariance[7] = 0.01 ** 2
        m.pose.covariance[35] = math.radians(0.5) ** 2
        self.setzen.publish(m)
        weit = 100 * (abs(fehler) + self.weite)
        self.f.rek.ereignis(f"{name}: Ortung absichtlich um {weit:.1f} cm zur Seite versetzt.".replace(".", ",", 1), quelle="Prüfung")


class Ausfall:
    """In jedem Auftrag kommt nach 1,5 m, oder zu Beginn des genannten Abschnitts, so viele Sekunden lang nichts vom L2, als startete
    er sich nach einer Störung neu."""

    def __init__(self, f, wie):
        dauer, _, self.abschnitt = wie.partition("@")
        self.f, self.dauer, self.auftrag, self.ab, self.bis = f, float(dauer), None, 0.0, None
        f.node.create_timer(0.1, self.schauen)

    def schauen(self):
        jetzt, weg = time.monotonic(), self.f.rek.zustand["travel"]
        if self.auftrag != self.f.auftrag:
            self.auftrag, self.ab = self.f.auftrag, weg + 1.5
        so_weit = self.f.status["mission"]["mission"]["phase"] == self.abschnitt if self.abschnitt else self.ab and weg >= self.ab
        if self.ab is not None and so_weit:
            self.ab, self.bis = None, jetzt + self.dauer
            self.signal(signal.SIGSTOP)
            self.f.rek.ereignis(f"Der L2 liefert absichtlich {self.dauer:.0f} s lang nichts.", quelle="Prüfung")
        if self.bis is not None and jetzt >= self.bis:
            self.ende()
            self.f.rek.ereignis("Der L2 liefert wieder.", quelle="Prüfung")

    def signal(self, welches):
        for p in programme(self.f.node.context.get_domain_id(), ["l2_driver"]):
            os.kill(int(p.name), welches)

    def ende(self):
        """Auch wenn die Fahrt vorher endet: Ein angehaltenes Programm lässt sich nicht beenden."""
        if self.bis is not None:
            self.bis = None
            self.signal(signal.SIGCONT)


class Absturz:
    """Je Auftrag stürzt ein Programm mitten in der Arbeit ab (kill -9): „bt_navigator“ nach 1,5 m Fahrt, „drivebase@0.5“ nach 0,5 m,
    „table_approach@approaching_table“ 3 s nach dem Beginn dieses Abschnitts. Mehrere in einem Auftrag mit +.

    „usb_lidar“ und „usb_imu“ sind Stecker: 2 s draußen, dann ist das Gerät unter neuem Namen wieder da."""

    STECKER_S = 2.0

    def __init__(self, f, liste):
        self.f, self.liste, self.auftrag, self.offen, self.stecken, self.fehlt = f, liste, None, [], None, None
        self.welt = f.node.create_client(SetParameters, "/homemy_sim_base/set_parameters")
        f.node.create_timer(0.1, self.schauen)

    def stecker(self, draussen):
        self.welt.call_async(SetParameters.Request(parameters=[Parameter(name="unplugged", value=ParameterValue(
            type=ParameterType.PARAMETER_STRING, string_value=draussen))]))

    def schauen(self):
        jetzt, weg = time.monotonic(), self.f.rek.zustand["travel"]
        if self.stecken and jetzt >= self.stecken:
            self.stecken = None
            self.stecker("")
            self.f.rek.ereignis("Der Stecker ist wieder drin.", quelle="Prüfung")
        if self.auftrag != self.f.auftrag:
            self.auftrag, self.weg = self.f.auftrag, weg
            wer = self.liste[self.auftrag - 1] if self.auftrag <= len(self.liste) else ""
            self.offen = [[*teil.partition("@")[::2], None] for teil in wer.split("+") if teil]
        abschnitt = self.f.status["mission"]["mission"]["phase"]
        for eintrag in list(self.offen):
            name, wann, seit = eintrag
            nach_metern = not wann or wann.replace(".", "").isdigit()
            if not nach_metern:
                eintrag[2] = (seit or jetzt) if wann == abschnitt else None
            if weg >= self.weg + float(wann or 1.5) if nach_metern else seit and jetzt - seit >= 3.0:
                self.offen.remove(eintrag)
                if name.startswith("usb_"):
                    self.stecken = jetzt + self.STECKER_S
                    self.stecker(name.removeprefix("usb_"))
                    self.f.rek.ereignis(f"Jemand zieht kurz den USB-Stecker: {name.removeprefix('usb_')}.", quelle="Prüfung")
                    continue
                pids = [int(p.name) for p in programme(self.f.node.context.get_domain_id(), [name])]
                for pid in pids:
                    os.kill(pid, signal.SIGKILL)
                if pids:
                    self.f.rek.ereignis(f"Das Programm „{name}“ stürzt ab (Absicht).", quelle="Prüfung")
                else:
                    self.fehlt = name               # sonst prüfte die Fahrt still nichts


class Funkabriss:
    """Beim Kartieren reißt der Funk zum Controller ab, während die Person vorwärts drückt, je Fahrt dreimal für so viele Sekunden.

    Der Joystick-Treiber wiederholt dann die letzte Richtung. HomeMY muss stehen, bis der Funk wieder da ist, und danach
    weiterfahren (Entscheidung des Projektinhabers, docs/decisions/2026-12-25-stop-when-the-controller-is-lost.md).

    Mit der App ist es das WLAN, zuerst halb so lang, dann ganz, dann wieder halb. Der Finger bleibt auf dem Steuerkreuz. Nach einer
    Lücke bis 2 s fährt HomeMY weiter, nach einer längeren erst, wenn der Finger einmal weg war (contracts/hardware/manual-drive.md).
    """

    WEITER = 0.15           # m darf er danach noch rollen

    def __init__(self, f, dauer, app=False):
        self.f, self.app, self.bis = f, app, None
        self.dauern = [dauer / 2, dauer, dauer / 2] if app else [dauer] * 3
        self.alle = 0.5 if app else 4.0                                 # m zwischen zwei Abrissen
        self.ab = f.rek.zustand["travel"] + 0.5 if app else 2.0
        self.zuegig = self.los = self.steht = None

    def setzen(self, weg):
        set_parameter(self.f.stack, "homemy_sim_controller", "radio_lost", weg)

    def schauen(self):
        jetzt, z = time.monotonic(), self.f.rek.zustand
        if self.bis is None:
            self.zuegig = (self.zuegig or jetzt) if z["v"] > 0.1 else None
            if self.dauern and z["travel"] >= self.ab and self.zuegig and jetzt - self.zuegig > 1.0:
                self.los, self.steht, self.bis = z["travel"], None, jetzt + self.dauern.pop(0)
                self.setzen(True)
                self.f.rek.ereignis("Das WLAN reißt ab. Der Finger bleibt auf dem Steuerkreuz." if self.app else
                                    "Der Funk zum Controller reißt ab. Der Treiber ruft weiter „vorwärts“.", quelle="Prüfung")
            return
        weiter = self.f.rek.zustand["travel"] - self.los
        if self.steht is None and abs(z["v"]) < 0.003:
            self.steht = jetzt
            self.f.rek.ereignis(f"HomeMY steht nach {100 * weiter:.0f} cm.", quelle="Prüfung")
        if weiter > self.WEITER and not self.f.ohne_waechter:
            raise Gescheitert(f"rollt ohne Funk weiter, schon {100 * weiter:.0f} cm")
        if jetzt >= self.bis:
            self.setzen(False)
            self.ab, self.bis, self.zuegig = z["travel"] + self.alle, None, None
            self.f.rek.ereignis("Das WLAN ist wieder da." if self.app else "Der Funk ist wieder da.", quelle="Prüfung")


class Geduld:
    """Wer drückt und sieht, dass sich so viele Sekunden lang nichts rührt, lässt los und drückt neu.

    So geht es weiter, wenn schon jemand drückte, als die Motoren erst Strom bekamen: Dann muss man einmal loslassen (Regel 6 der
    Bewegungsfreigabe). Der nachgebildete Mensch hielt auf einem langsamen Rechner zehn Minuten lang fest (GitHub, 25.12.2026).
    """

    def __init__(self, f, sekunden):
        self.f, self.sekunden, self.seit, self.lage = f, sekunden, time.monotonic(), None

    def schauen(self, wartet=False):
        lage = tuple(round(self.f.rek.zustand[k], 2) for k in ("x", "y", "yaw"))
        if lage != self.lage or wartet:
            self.seit, self.lage = time.monotonic(), lage
        elif time.monotonic() - self.seit > self.sekunden:
            self.f.rek.ereignis(f"Er rührt sich nicht ({', '.join(self.f.status['tor']['reasons']) or 'Freigabe offen'}): "
                                "Der Mensch lässt los und drückt neu.")
            set_parameter(self.f.stack, "homemy_sim_controller", "driving", False)
            self.f.warte(0.5)
            set_parameter(self.f.stack, "homemy_sim_controller", "driving", True)
            self.seit, self.lage = time.monotonic(), None


ZU_DICHT = 0.05         # m: Erst ab da sieht der L2 etwas neben sich wieder sicher (homemy_l2/latch.py). Hat ihn jemand näher herangerollt, verlangt er einen Menschen


class Nothalt:
    """In jedem Auftrag drückt jemand mitten in der ersten engen Tür den Not-Halt, 8 s lang, am Schalter 20 s: Nach zehn vergisst tf2, was
    vorher war, und HomeMY muss trotzdem nachsehen können, ob ihn jemand verschoben hat. Danach darf sich nichts bewegen, bis ein neuer Auftrag kommt (Entscheidung des Projektinhabers, docs/decisions/2026-12-24-after-an-emergency-stop.md).

    knopf:    Die Software erfährt davon, wie später von der PMU.
    schalter: Nur die Motoren verlieren den Strom, wie am Prototyp. Kein Programm erfährt davon.
    schieben: Wie schalter, und jemand rollt den Roboter zurück, so weit es geht, und dreht ihn ein wenig. Die Räder melden davon nichts.
              Steht er danach zu dicht an etwas, hilft die Person ihm so heraus, wie er es sagt (befreit).
    ziel:     Wie schieben, aber erst am Ziel des Auftrags und nur ein Stück. Der nächste Auftrag beginnt von dort.
    abbruch:  Kein Not-Halt: Jemand tippt in der App auf „Abbrechen“. Der nächste Auftrag beginnt mitten in der Tür, bei abbruch@20
              20 cm weiter drin.
    motor:    Kein Not-Halt: Der linke Fahrmotor schaltet sich ab und antwortet weiter. HomeMY muss es merken und beide anhalten, sonst
              dreht ihn der rechte um das stehende Rad. Danach drückt ein Mensch den Not-Halt und löst ihn, das löscht den Alarm.
    """

    MOTOR_GRAD = 10.0       # höchstens so weit darf er sich nach dem Ausfall eines Motors noch drehen

    SCHUEBE = {"push_m": (-0.45, -0.40, -0.35, -0.30, -0.25), "push_deg": (12.0, -12.0, 8.0, -8.0, 4.0, -4.0, 0.0)}     # der erste, für den Platz ist
    AM_ZIEL = {"push_m": (-0.10, -0.06), "push_deg": (20.0, -20.0)}

    ARTEN = {"knopf": ("lifecycle_bridge", "estop_pressed", True, "emergency_stop", "Not-Halt gedrückt, mitten in der"),
             "schalter": ("homemy_sim_base", "motor_power", False, "motor_power_lost", "Not-Halt am Schalter, die Motoren sind ohne Strom, mitten in der")}
    ARTEN["schieben"] = ARTEN["schalter"]
    ARTEN["motor"] = ("homemy_sim_base", "left_motor_fault", "alarm", "motor_fault", "Der linke Fahrmotor schaltet sich ab, mitten in der")

    def __init__(self, f, arten):
        self.f, self.arten, self.auftrag, self.art, self.seit, self.stand, self.abgebrochen, self.dicht, self.laengs = f, arten, 0, None, None, None, 0, None, 0.0
        self.dienste = {art[0]: f.node.create_client(SetParameters, f"/{art[0]}/set_parameters") for art in self.ARTEN.values()}
        f.bis(lambda: all(d.service_is_ready() for d in self.dienste.values()), 20, "Schalter für den Not-Halt")

    def schauen(self):
        """Zehnmal je Sekunde während eines Auftrags: ist es so weit?"""
        if self.auftrag == self.f.auftrag or len(self.arten) < self.f.auftrag:
            return
        art, _, tief = self.arten[self.f.auftrag - 1].partition("@")
        if art not in [*self.ARTEN, "abbruch"]:
            return
        for name, box in enge_tueren(self.f.welt):
            if in_der_tuer(box, self.f.lage(), 0.12 + float(tief or 0) / 100)[0]:
                if art == "abbruch":
                    self.auftrag = self.abgebrochen = self.f.auftrag
                    self.f.rek.ereignis(f"Jemand tippt auf „Abbrechen“, mitten in der {name}.", quelle="Prüfung")
                    self.f.befehl("mission", command="cancel")
                    return
                self.auftrag, self.art, self.seit = self.f.auftrag, self.ARTEN[self.arten[self.f.auftrag - 1]], time.monotonic()
                self.stand = self.f.lage()
                self.setzen(self.art[1], self.art[2])
                self.f.rek.ereignis(f"{self.art[4]} {name}.", quelle="Prüfung")

    def setzen(self, name, wert):
        wert = (ParameterValue(type=ParameterType.PARAMETER_BOOL, bool_value=wert) if isinstance(wert, bool)
                else ParameterValue(type=ParameterType.PARAMETER_STRING, string_value=wert) if isinstance(wert, str)
                else ParameterValue(type=ParameterType.PARAMETER_DOUBLE, double_value=wert))
        return self.dienste[self.art[0]].call_async(SetParameters.Request(parameters=[Parameter(name=name, value=wert)]))

    def am_ziel(self):
        """Der Roboter ist angekommen."""
        if self.arten[self.f.auftrag - 1:self.f.auftrag] != ["ziel"]:
            return
        self.art = self.ARTEN["schalter"]
        self.setzen(self.art[1], self.art[2])
        self.f.rek.ereignis("Not-Halt am Schalter, die Motoren sind ohne Strom.", quelle="Prüfung")
        self.f.warte(4.0)
        self.schieben(self.AM_ZIEL)
        self.f.warte(1.0)
        self.setzen(self.art[1], not self.art[2])
        self.f.rek.ereignis("Not-Halt gelöst.", quelle="Prüfung")
        self.f.warte(5.0)
        self.wiedergefunden()

    def wiedergefunden(self):
        self.f.bis(lambda: self.f.status["ortung"].get("ready"), 60, "die Ortung nach dem Schieben")
        self.f.rek.unwissend.append((self.geschoben_um, self.f.rek.jetzt()))
        weit = 100 * self.f.rek.ortungsfehler()[-1, 1]
        self.f.rek.ereignis(f"HomeMY weiß wieder, wo er steht, auf {weit:.0f} cm genau.")

    def schieben(self, schuebe):
        getan, self.geschoben_um, self.laengs = {}, self.f.rek.jetzt(), self.f.rek.zustand["yaw"]
        for name, werte in schuebe.items():
            for wert in werte:
                ruf = self.setzen(name, wert)
                self.f.bis(ruf.done, 10.0, "Antwort der Simulation")
                if ruf.result().results[0].successful:
                    getan[name] = wert
                    break
            else:
                raise Gescheitert(f"ließ sich nicht schieben: {ruf.result().results[0].reason}")
        gedreht = f"dreht ihn um {abs(getan['push_deg']):.0f}°" if getan["push_deg"] else "hat keinen Platz, ihn zu drehen"
        self.f.rek.ereignis(f"Jemand rollt HomeMY von Hand {-100 * getan['push_m']:.0f} cm zurück und {gedreht}. Die Räder merken davon nichts.",
                            quelle="Prüfung")
        self.f.warte(0.5)
        self.dicht = frei if (frei := self.f.rek.zustand["clearance"]) < ZU_DICHT else None

    def befreit(self, meldung):
        """Beim Rollen kam er so dicht an etwas heran, dass der L2 es nicht mehr sieht, zum Beispiel an eine Türklinke. Dann verlangt der zu Recht einen
        Menschen, und HomeMY sagt ihm, was zu tun ist. Das tut die Person hier: Sie fährt ihn von Hand 30 cm gerade weiter und gibt den Auftrag noch
        einmal. Nur dann, und nur einmal je Schieben. Vorher hing es vom Zufall ab, ob diese Fahrt gelingen konnte (main 8df00a8c und 24efbc2b, 17 und 16 mm)."""
        dicht, self.dicht = self.dicht, None
        if dicht is None or "„Von Hand fahren“" not in meldung:
            return False
        (x, y, _), w = self.f.lage(), self.laengs            # in die Richtung, in der er vorher stand, also längs der Tür
        self.f.rek.ereignis(f"Er steht {1000 * dicht:.0f} mm neben etwas und sagt: „{meldung}“ Die Person tut das.", quelle="Prüfung")
        von_hand(self.f, None, None, 60.0, weg=dict(waypoints=[[x, y], [x + 0.30 * math.cos(w), y + 0.30 * math.sin(w)]], person=dict(line=True)))
        return True

    def loesen(self):
        """Der Auftrag ist zu Ende, oder er wartet. True: Es war dieser Not-Halt, und seither hat sich nichts bewegt."""
        if self.seit is None:
            return False
        self.f.warte(max(0.0, (20.0 if self.art is self.ARTEN["schalter"] else 8.0) - (time.monotonic() - self.seit)))
        geschoben, motor = (self.arten[self.f.auftrag - 1] == art for art in ("schieben", "motor"))
        if geschoben:
            self.schieben(self.SCHUEBE)
            self.f.warte(1.0)
        if motor:
            grad = abs(math.degrees(math.remainder(self.f.lage()[2] - self.stand[2], 2.0 * math.pi)))
            gemerkt, weit = self.f.status["mission"]["mission"]["result"] == self.art[3], f"{grad:.1f}".replace(".", ",")
            self.f.rek.ereignis(f"HomeMY hat es {'gemerkt und steht' if gemerkt else 'nicht gemerkt'}. "
                                f"Er hat sich danach noch um {weit}° gedreht.")
            if grad > self.MOTOR_GRAD:
                raise Gescheitert(f"nach dem Ausfall eines Motors noch um {grad:.0f}° gedreht")
            self.setzen("motor_power", False)
            self.f.rek.ereignis("Ein Mensch drückt den Not-Halt. Das löscht den Alarm des Motors.", quelle="Prüfung")
            self.f.warte(3.0)
        self.seit, vorher = None, self.f.lage()
        self.setzen(*(("motor_power", True) if motor else (self.art[1], not self.art[2])))
        self.f.rek.ereignis("Not-Halt gelöst.", quelle="Prüfung")
        self.f.warte(12.0)
        nachher, auftrag = self.f.lage(), self.f.status["mission"]["mission"]
        weit = math.hypot(nachher[0] - vorher[0], nachher[1] - vorher[1])
        if weit > 0.005 or abs(nachher[2] - vorher[2]) > math.radians(0.5):
            raise Gescheitert(f"nach dem Not-Halt {100 * weit:.1f} cm von selbst gefahren")
        if (auftrag["state"], auftrag["result"]) != ("canceled", self.art[3]):
            raise Gescheitert(f"nach dem Not-Halt endete der Auftrag mit {auftrag['state']}, {auftrag['result']}")
        self.f.rek.ereignis("12 Sekunden später: HomeMY steht noch genau dort und wartet auf einen neuen Auftrag.")
        if geschoben:
            self.wiedergefunden()
        return True


class Begegnungen:
    """Menschen, die dem Roboter begegnen, je Auftrag höchstens einer (begegnungen.json): Er kommt, sobald der Roboter nahe genug ist,
    bleibt eine Weile und geht wieder."""

    def __init__(self, f, namen, vorrat):
        self.f, self.namen, self.vorrat, self.auftrag, self.bis, self.art = f, namen, vorrat, 0, None, None
        self.senden = f.node.create_publisher(String, "/homemy/sim/people_json", 10)

    def losschicken(self, name, weg, schaut=None):
        self.senden.publish(String(data=json.dumps(dict(name=name, way=weg, face=schaut))))

    def schauen(self):
        """Zehnmal je Sekunde während eines Auftrags."""
        f, jetzt = self.f, time.monotonic()
        if self.bis is not None and jetzt >= self.bis:
            self.bis = None
            if self.art["geht"]:
                self.losschicken(self.name, self.art["geht"])
                f.rek.ereignis("Der Mensch geht wieder.", quelle="Prüfung")
        name = self.namen[f.auftrag - 1] if f.auftrag <= len(self.namen) else ""
        if self.auftrag == f.auftrag or not name:
            return
        art = self.vorrat[name]
        if math.dist(f.lage()[:2], art["an"]) > art["wenn_naeher_m"] > 0.0:
            return
        self.auftrag, self.art, self.name = f.auftrag, art, mensch(name)
        weg = sum(math.dist(a, b) for a, b in zip([art["steht"][:2], *art["kommt"]], art["kommt"]))
        self.bis = jetzt + weg / 0.8 + art["bleibt_s"]
        if art["kommt"]:
            self.losschicken(self.name, art["kommt"], art.get("schaut"))
        f.rek.ereignis(f"Ein Mensch {art['was']}.", quelle="Prüfung")


def mensch(begegnung):
    """Der Name, unter dem die nachgebildete Welt ihn kennt"""
    return "Mensch " + begegnung


def winkel(w):
    """Zwischen -π und +π, auch nach dem Runden."""
    return max(-3.1415, min(3.1415, round(math.atan2(math.sin(w), math.cos(w)), 4)))


def ziel(raum):
    return raum.get("ziel") or [(raum["box"][0] + raum["box"][1]) / 2, (raum["box"][2] + raum["box"][3]) / 2, 0.0]


def kartieren(f, args):
    rek = f.rek
    f.bis(lambda: rek.zustand and "tor" in f.status and "modus" in f.status, 60, "Software läuft")
    vorrang(f.node.context.get_domain_id())
    # Auch bis das Kartieren freigegeben ist: Auf einem langsamen Rechner kam „enable“ zu früh und wurde abgelehnt (GitHub, 25.12.2026).
    f.bis(lambda: (m := f.status["modus"]["mapping_mode"])["controller_connected"] and not m["enable_block_reason"], 60, "Kartiermodus bereit")
    set_parameter(f.stack, "homemy_sim_controller", "with_app", args.app)
    f.warte(2.0)
    rek.beginnen()
    rek.ereignis("Alles gestartet. Der Kartiermodus wird eingeschaltet.")
    f.befehl("modus", command="enable")
    gesamt, zuletzt = len(f.welt["mapping_route"]["waypoints"]), None
    set_parameter(f.stack, "homemy_sim_controller", "driving", True)
    ende = time.monotonic() + args.frist
    funk, geduld = Funkabriss(f, args.funkabriss, args.app) if args.funkabriss else None, Geduld(f, 2.0 if args.app else 5.0)
    while not (f.bediener and f.bediener["done"]):
        f.warte(0.05 if funk else 0.2)
        if funk:
            funk.schauen()
        geduld.schauen(wartet=bool(funk and funk.bis))
        raum = next((r["titel"] for r in f.welt["rooms"].values()
                     if r["box"][0] <= rek.zustand["x"] <= r["box"][1] and r["box"][2] <= rek.zustand["y"] <= r["box"][3]), zuletzt)
        if raum != zuletzt:
            zuletzt = raum
            rek.ereignis(f"Raum: {raum}")
        if rek.zustand["touched"]:
            raise Gescheitert(f"Berührung mit {rek.zustand['touched']}")
        if time.monotonic() > ende:
            raise Gescheitert(f"Route nach {args.frist:.0f} s nicht fertig, Wegpunkt {f.bediener['waypoint_index']} von {gesamt}, "
                              f"Freigabe: {', '.join(f.status['tor']['reasons']) or 'offen'}")
    f.warte(1.0)
    f.befehl("modus", command="disable")
    rek.ereignis("Alle Räume abgefahren, die Karte wird gespeichert.")
    f.warte(4.0)
    f.bis(lambda: f.status.get("karte", {}).get("map", {}).get("snapshot_available"), 20, "Karte bereit")
    abdruck = f.status["karte"]["map"]["summary"]["fingerprint"]
    f.befehl("karte", command="save", name="wohnung")          # diesen Namen erwartet die Ortung
    f.bis(lambda: f.status.get("ortung", {}).get("mode") == "navigation" and f.status["ortung"].get("ready"), 90, "Ortung auf der gespeicherten Karte")
    rek.ereignis("Karte gespeichert, der Roboter weiß, wo er steht.")
    # Die Karte ist in sich richtig, liegt aber als Ganzes ein bis vier Grad verdreht in der Wohnung: So genau weiß der Roboter nach der ersten
    # Drehung, wohin er anfangs sah. Wer ihn einrichtet, tippt ein Ziel dort auf die Karte, wo er es sieht. Am Startpunkt angelegt, lagen Ziele bis
    # 41 cm neben ihrem Platz, und neun Ankünfte zählten als „daneben“ (Gegenprobe, 29.12.2026).
    f.start_karte = tuple(rek.kartenlage())
    f.bis(lambda: (f.status.get("raeume", {}).get("semantic_map") or {}).get("editable") is True, 20, "Räume bearbeitbar")
    stand = f.status["raeume"]["semantic_map"]["revision"]
    k = rek.karten[-1]
    links, unten = k["x"] + 0.05, k["y"] + 0.05
    rechts, oben = k["x"] + k["b"] * k["zelle"] - 0.05, k["y"] + k["h"] * k["zelle"] - 0.05
    for name, raum in f.welt["rooms"].items():
        if raum.get("ohne_ziel"):                                       # dort war beim Einrichten niemand
            continue
        x0, x1, y0, y1 = raum["box"]
        ecken = [f.zu_karte(x, y) for x, y in ((x0 + .05, y0 + .05), (x1 - .05, y0 + .05), (x1 - .05, y1 - .05), (x0 + .05, y1 - .05))]
        ecken = [(min(max(x, links), rechts), min(max(y, unten), oben)) for x, y in ecken]
        zx, zy, zw = ziel(raum)
        mx, my = f.zu_karte(zx, zy)
        antwort = f.befehl("raeume", command="upsert_room", map_fingerprint=abdruck, base_revision=stand,
                           room={"id": name, "name": raum["titel"], "color": "#31A8FF", "polygon": [{"x": round(x, 3), "y": round(y, 3)} for x, y in ecken],
                                 "navigation_goal": {"x": round(mx, 3), "y": round(my, 3), "yaw": winkel(zw - f.start_karte[2])}})
        stand = antwort["semantic_map"]["revision"]
    rek.ereignis(f"{len(f.welt['rooms'])} Räume eingetragen.")
    f.warte(3.0)


def verdrehen(f, grad):
    """Vor dem nächsten Auftrag steht die Ortung schief, wie nach dem Umdrehen in einem Raum, den die Karte kaum kennt: Mit 3° in der
    Küche standen die Pfosten der 68-cm-Tür doppelt auf der Kostenkarte, und zwei Minuten lang führte kein Weg hinaus (26.12.2026)."""
    t = f.rek.puffer.lookup_transform("map", "base_link", Time()).transform
    schief = 2.0 * math.atan2(t.rotation.z, t.rotation.w) + math.radians(grad)
    m = PoseWithCovarianceStamped()
    m.header.frame_id, m.header.stamp = "map", f.node.get_clock().now().to_msg()
    m.pose.pose.position.x, m.pose.pose.position.y = t.translation.x, t.translation.y
    m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(schief / 2.0), math.cos(schief / 2.0)
    m.pose.covariance[0] = m.pose.covariance[7] = 0.01 ** 2
    m.pose.covariance[35] = math.radians(0.2) ** 2
    f.ortung_setzen.publish(m)
    f.rek.ereignis(f"Die Ortung wird um {grad:g}° verdreht (Absicht).", quelle="Prüfung")
    f.warte(1.0)


def zu_ende(f, frist, wohin, dort, dabei=lambda: None):
    """Wartet, bis der Auftrag erfüllt ist, und ruft so lange dabei(). False: Ein Not-Halt oder ein Absturz dieser Prüfung hat ihn beendet,
    er ist noch einmal zu geben. None: Jemand hat ihn abgebrochen, der nächste folgt."""
    beginn = time.monotonic()
    while f.status["mission"]["mission"]["state"] not in ("succeeded", "failed", "canceled"):
        f.warte(0.1)
        dabei()
        if f.begegnungen is not None:
            f.begegnungen.schauen()
        if f.nothalt is not None:
            f.nothalt.schauen()
            if f.nothalt.seit is not None:
                break
        if f.rek.zustand["touched"]:
            raise Gescheitert(f"Berührung mit {f.rek.zustand['touched']}")
        if f.absturz and f.absturz.fehlt:
            raise Gescheitert(f"„{f.absturz.fehlt}“ sollte abstürzen, läuft hier aber nicht")
        if f.absturz and f.status["mission"]["mission"]["state"] == "idle":
            f.rek.ereignis("Der Auftrag ist mit seinem Programm abgestürzt. Ein Mensch gibt ihn noch einmal.")
            f.warte(5.0)
            return False
        if time.monotonic() - beginn > frist:
            raise Gescheitert(f"nach {frist:.0f} s nicht in {wohin}, noch {math.dist(dort, f.lage()[:2]):.2f} m entfernt")
    if f.nothalt is not None and f.nothalt.loesen():
        return False
    ergebnis = f.status["mission"]["mission"]["state"]
    f.warte(1.0)
    if ergebnis == "canceled" and f.nothalt is not None and f.nothalt.abgebrochen == f.auftrag:
        return None
    if ergebnis != "succeeded":
        auftrag = f.status["mission"]
        if ergebnis == "failed" and f.nothalt is not None and f.nothalt.befreit(auftrag.get("message") or ""):
            return False
        raise Gescheitert(f"Auftrag {wohin} endete mit „{ergebnis}“ ({auftrag['mission'].get('result')}): {auftrag.get('message', '')}")
    return True


def stelle_am(f, tisch, hoehe):
    """Raum, Stelle auf dem Tisch und Fahrziel davor, wie der Auftragsverwalter sie nimmt. hoehe: der Fläche, None: soll er selbst messen."""

    def karte(x, y):
        return dict(zip("xy", (round(v, 3) for v in f.zu_karte(x, y))))

    sx, sy, sw = tisch["start"]
    return dict(room_id=tisch["raum"], table=dict(karte(*tisch["stelle"]), **({"z": hoehe} if hoehe else {})),
                start=dict(karte(sx, sy), yaw=winkel(sw - f.start_karte[2])))


def steht_davor(f, tisch, nah, fern, daneben_hoechstens=0.17):
    """cm vor der Kante und Grad schief. Wirft Gescheitert, wenn der Arm von dort nicht arbeiten kann."""
    (x, y), (sx, sy, sw) = tisch["stelle"], tisch["start"]
    z, (vor, quer) = f.rek.zustand, (math.cos(sw), math.sin(sw))            # die Mitte des Roboters, nicht seine Achse
    ab = (x - z["x"]) * vor + (y - z["y"]) * quer - tisch["kante"]
    daneben = (sx - z["x"]) * quer - (sy - z["y"]) * vor
    schief = math.degrees(math.remainder(z["yaw"] - sw, 2 * math.pi))
    if not (nah <= ab <= fern and abs(schief) <= 3.0 and abs(daneben) <= daneben_hoechstens):
        raise Gescheitert(f"steht {100 * ab:.1f} cm vor der Kante, {schief:+.1f}° schief, {100 * daneben:+.0f} cm neben der Linie: so kann der Arm nicht arbeiten")
    return ab, abs(schief)


def an_tisch(f, args, name, frist):
    """Mit Nav2 vor den Tisch und dann an seine Kante, die der L2 misst (contracts/ros/table-approach.md)."""
    rek, tisch = f.rek, f.welt["tische"][name]
    rek.ereignis(f"Auftrag: Fahre an den {tisch['titel']}.")
    beginn, weg0 = time.monotonic(), rek.zustand["travel"]
    f.befehl("mission", command="go_to_table", arm=tisch["arm"], **stelle_am(f, tisch, tisch.get("hoehe")))     # im Regal sagt die Höhe, welches Fach
    if not zu_ende(f, frist, tisch["titel"], tisch["start"][:2]):
        return an_tisch(f, args, name, frist)
    ab, schief = steht_davor(f, tisch, *tisch.get("abstand", (0.25, 0.30)))     # je nach Höhe und Tiefe der Stelle (contracts/ros/table-approach.md)
    rek.ereignis(f"Steht am {tisch['titel']}: {100 * ab:.1f} cm vor der Kante, {schief:.1f}° schief, {rek.zustand['travel'] - weg0:.1f} m "
                 f"in {time.monotonic() - beginn:.0f} s. Jetzt könnte der Arm arbeiten.")
    f.warte(6.0)
    return ab


SCHRITTE = {"leaving_table": "Weg vom Tisch", "driving": "Fahren", "approaching_table": "An den Tisch", "taking": "Greifen", "putting_down": "Abstellen",
            "arm_to_driving_pose": "Arm in die Fahrhaltung"}
DINGE = {"mug": ("Tasse", "becher"), "can": ("Dose", "dose"), "bottle": ("Flasche", "dose"), "box": ("Schachtel", "schachtel")}     # Name, Form für den Arm


def bringen(f, args, von_nach, frist):
    """„kuechentisch>schreibtisch“: holt dort etwas und bringt es hierher. Den Arm spielt die Attrappe aus dem Arm-Repo (--arm-programm)."""
    rek, tische = f.rek, [f.welt["tische"][name] for name in von_nach.split(">")]
    seite, _, ding = args.arm_programm.partition(":")
    name, form = DINGE.get(ding, DINGE["mug"])
    rek.ereignis(f"Auftrag: Hole eine {name} vom {tische[0]['titel']} und stelle sie auf den {tische[1]['titel']}.")
    beginn, weg0, war = time.monotonic(), rek.zustand["travel"], [""]
    f.befehl("mission", command="bring", arm=ARM_OF[seite], object={"name": name, "form": form},
             **{"from": stelle_am(f, tische[0], tische[0]["platte"]), "to": stelle_am(f, tische[1], None)})

    def dabei():
        auftrag = f.status["mission"]["mission"]
        if (schritt := auftrag["phase"]) == war[0] or schritt not in SCHRITTE:
            return
        war[0] = schritt
        dazu = ""
        if schritt in ("taking", "putting_down"):
            # Zum Abstellen steht er weiter weg, denn der Gegenstand muss über die Kante (Arm-Repo, contracts/auftrag.md, „Holen und
            # bringen“). Neben etwas, das dem Arm im Weg ist, rückt er 15 cm zur Seite. Dazu kommt, was die Ortung falsch liegt: Den
            # Platz sucht der Arm selbst, im Umkreis von 15 cm um die gewünschte Stelle. Ist es die echte Arm-Software, weiß sie auch selbst, ob
            # sie von dort heranreicht: Hält ihn etwas zu früh an, bleibt er manchmal weiter weg stehen (contracts/ros/table-approach.md).
            weit = 0.05 if args.arm_echt else 0.0
            nah, fern, daneben = (0.39, 0.44 + weit, 0.21) if schritt == "putting_down" else (0.25, 0.30 + 3 * weit, 0.17)
            ab, schief = steht_davor(f, tische[schritt == "putting_down"], nah, fern, daneben)
            dazu = f": steht {100 * ab:.1f} cm vor der Kante, {schief:.1f}° schief"
        rek.ereignis(f"{SCHRITTE[schritt]}{f' mit der {name}' if auftrag.get('carries') and schritt != 'putting_down' else ''}{dazu}.")

    if not zu_ende(f, 3 * frist, tische[1]["titel"], tische[1]["start"][:2], dabei):
        return bringen(f, args, von_nach, frist)
    rek.ereignis(f"Die {name} steht auf dem {tische[1]['titel']}: {rek.zustand['travel'] - weg0:.1f} m in {time.monotonic() - beginn:.0f} s.")


class ArmDazu:
    """Die echte Arm-Software in ihrer eigenen Simulation, verbunden mit dieser (arm_bruecke.py). Was sie sagt, steht in der Aufnahme."""

    def __init__(self, f, args, stack, welt_datei, protokoll):
        self.f, self.protokoll, bereit = f, protokoll, threading.Event()
        self.lauf = subprocess.Popen([sys.executable, str(Path(__file__).with_name("arm_bruecke.py")), "--welt", str(welt_datei), "--arm", args.arm_programm,
                                      "--protokoll", str(protokoll)], env=dict(os.environ, ROS_DOMAIN_ID=str(stack["context"].get_domain_id())),
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)

        def hoeren():
            for zeile in self.lauf.stdout:
                print(zeile, end="", flush=True)
                if zeile.startswith("[Arm] "):
                    bereit.set() if zeile.startswith("[Arm] bereit") else f.rek.t0 is not None and f.rek.ereignis(zeile[6:].strip())

        threading.Thread(target=hoeren, daemon=True).start()
        ende = time.monotonic() + 240.0
        while not bereit.is_set():
            f.warte(0.5)
            if self.lauf.poll() is not None or time.monotonic() > ende:
                self.ende()
                raise SystemExit("Die Simulation des Arms kam nicht in Gang.")

    def ende(self):
        if self.lauf.poll() is None:
            os.killpg(self.lauf.pid, signal.SIGTERM)
            try:
                self.lauf.wait(30.0)
            except subprocess.TimeoutExpired:
                os.killpg(self.lauf.pid, signal.SIGKILL)


def in_raum(f, args, raum_name, frist):
    rek, raum = f.rek, f.welt["rooms"][raum_name]
    zx, zy, zw = ziel(raum)
    rek.ereignis(f"Auftrag: Fahre in Raum {raum['titel']}.")
    beginn, weg0 = time.monotonic(), rek.zustand["travel"]
    f.befehl("mission", command="go_to_room", room_id=raum_name)
    if not (fertig := zu_ende(f, frist, raum["titel"], (zx, zy))):
        return None if fertig is None else in_raum(f, args, raum_name, frist)
    x, y, w = f.lage()
    fehler, dreh = math.hypot(zx - x, zy - y), math.degrees(abs(math.atan2(math.sin(w - zw), math.cos(w - zw))))
    rek.ereignis(f"Angekommen in {raum['titel']}: {100 * fehler:.0f} cm neben dem Ziel, {dreh:.0f}° verdreht, {rek.zustand['travel'] - weg0:.1f} m in {time.monotonic() - beginn:.0f} s.")
    return fehler


def versuch(f, args, name, fahre):
    """Ein Auftrag von vielen (--weiter): Was daraus wurde, kommt als eine Zeile in die Datei, und der nächste folgt. False: Weiter geht es nicht."""
    von, beginn, t0, weg0 = f.lage(), time.monotonic(), f.rek.jetzt(), f.rek.zustand["travel"]
    ergebnis, grund = "an", ""
    try:
        fahre(f, args, name, args.frist)
    except Gescheitert as fehler:
        f.gescheitert, grund, stand = True, str(fehler), f.status["mission"]["mission"]["state"]
        ergebnis = ("beruehrt" if f.rek.zustand["touched"] else "abgelehnt" if " abgelehnt: " in grund else "gemeldet" if stand == "failed" else "haengt")
        f.rek.ereignis(grund, "schlecht")
    seit = [lage for lage in f.rek.lagen if lage[0] >= t0] or f.rek.lagen[-1:]              # sofort abgelehnt: Er stand nur da
    bis = f.lage()
    zeile = dict(ziel=name, ergebnis=ergebnis, grund=grund, von=[round(v, 3) for v in von], bis=[round(v, 3) for v in bis], dauer=round(time.monotonic() - beginn),
                 weg=round(f.rek.zustand["travel"] - weg0, 1), neben_dem_ziel=round(math.dist(ziel(f.welt["rooms"][name])[:2], bis[:2]), 2) if name in f.welt["rooms"] else None,
                 abstand_cm=round(100 * min(lage[ABSTAND] for lage in seit), 1), ab_s=round(t0), nahe=f.rek.zustand["nearest"],
                 klasse=(f.status["mission"]["mission"].get("result") or ""), sagt=f.status["mission"].get("message", "")[:200])
    with open(args.weiter, "a", encoding="utf-8") as datei:
        datei.write(json.dumps(zeile, ensure_ascii=False) + "\n")
    print("#A " + json.dumps(zeile, ensure_ascii=False), flush=True)
    if ergebnis == "haengt":                                            # ein Mensch verliert die Geduld und bricht ab
        try:
            f.befehl("mission", command="cancel")
            f.bis(lambda: f.status["mission"]["mission"]["state"] in ("succeeded", "failed", "canceled"), 30, "Auftrag abgebrochen")
        except Gescheitert as fehler:
            f.rek.ereignis(str(fehler), "schlecht")
            return False
    f.warte(1.5)
    if name not in f.welt.get("versperrt", {}).get("tragend" if args.traegt else "haengend", ()):        # dorthin kommt niemand, das zählt nicht
        f.nichts_geht = 0 if ergebnis == "an" else f.nichts_geht + 1
    return ergebnis != "beruehrt" and f.nichts_geht < 2                 # sonst muss ein Mensch helfen


def weg_von_hand(welt, hier, dort):
    """Ohne Umweg von einer Stelle zur anderen, auf den Linien, auf denen die Wohnung kartiert wurde: Dort ist überall Platz."""
    weg = welt.get("mapping_route_thorough", welt["mapping_route"])
    punkte = [tuple(weg["waypoints"][0])]
    for a, b in zip(weg["waypoints"], weg["waypoints"][1:]):
        n = max(1, round(math.dist(a, b) / 0.1))
        punkte += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
    anfang, ende = (min(range(len(punkte)), key=lambda i: math.dist(punkte[i], stelle)) for stelle in (hier, dort))
    weit, vorher, offen = {anfang: 0.0}, {}, [(0.0, anfang)]
    while offen:
        bis, i = heapq.heappop(offen)
        if i == ende:
            break
        for j, punkt in enumerate(punkte):
            schritt = math.dist(punkte[i], punkt)
            if (abs(i - j) == 1 or schritt < 0.07) and bis + schritt < weit.get(j, math.inf):      # weiter auf der Linie, oder eine andere kreuzt
                weit[j], vorher[j] = bis + schritt, i
                heapq.heappush(offen, (weit[j], j))
    teil = [ende]
    while teil[-1] != anfang:
        teil.append(vorher[teil[-1]])
    return dict(weg, waypoints=[list(hier)] + [[round(v, 3) for v in punkte[i]] for i in reversed(teil)])


def mit_app(f, args, name, frist):
    von_hand(f, args, name, frist, app=True)


def von_hand(f, args, name, frist, app=False, weg=None):
    """Jemand fährt HomeMY mit dem Controller oder mit dem Steuerkreuz der App in diesen Raum, oder nur dieses Stück weg. Die Karte bleibt, und danach
    nimmt er sofort den nächsten Auftrag an."""
    rek, wohin = f.rek, "ein Stück weiter" if weg else f"in Raum {f.welt['rooms'][name]['titel']}"
    karte = f.status["ortung"]["map"]["fingerprint"]
    womit = "dem Steuerkreuz in der App" if app else "dem Controller"
    rek.ereignis(f"Jemand schaltet „Von Hand fahren“ ein und fährt HomeMY mit {womit} {wohin}.")
    set_parameter(f.stack, "homemy_sim_controller", "with_app", app)
    f.befehl("modus", command="drive")
    beginn, weg0 = time.monotonic(), rek.zustand["travel"]
    weg = weg or weg_von_hand(f.welt, (rek.zustand["x"], rek.zustand["y"]), ziel(f.welt["rooms"][name])[:2])
    f.bediener = None
    set_parameter(f.stack, "homemy_sim_controller", "route", json.dumps(weg))
    set_parameter(f.stack, "homemy_sim_controller", "driving", True)
    funk, geduld = Funkabriss(f, args.funkabriss, app=True) if app and args.funkabriss else None, Geduld(f, 2.0 if app else 5.0)
    while not (f.bediener and f.bediener["waypoints"] == len(weg["waypoints"]) and f.bediener["done"]):
        f.warte(0.05 if funk else 0.1)
        if funk:
            funk.schauen()
        geduld.schauen(wartet=bool(funk and funk.bis))
        if app and (tor := f.status["tor"])["steered_by"] == "controller" and any(tor["command"].values()):
            raise Gescheitert("der Controller fährt, nicht die App")
        if rek.zustand["touched"]:
            raise Gescheitert(f"Berührung mit {rek.zustand['touched']}")
        if (stand := f.status["ortung"])["mode"] != "navigation" or stand["map"]["fingerprint"] != karte:
            raise Gescheitert(f"beim Fahren von Hand ist die Karte weg: {stand['mode']}")
        if time.monotonic() - beginn > frist:
            raise Gescheitert(f"nach {frist:.0f} s nicht von Hand {wohin}, Freigabe: {', '.join(f.status['tor']['reasons']) or 'offen'}")
    set_parameter(f.stack, "homemy_sim_controller", "driving", False)
    f.warte(1.0)
    if funk:
        funk.setzen(False)
        if funk.dauern:
            raise Gescheitert(f"das WLAN riss {3 - len(funk.dauern)}-mal ab, nicht dreimal")
    f.befehl("modus", command="disable")
    set_parameter(f.stack, "homemy_sim_controller", "with_app", False)
    rek.ereignis(f"„Fahren von Hand beenden“ nach {rek.zustand['travel'] - weg0:.1f} m in {time.monotonic() - beginn:.0f} s. HomeMY hat seine Karte noch, "
                 f"seine Ortung liegt {100 * rek.ortungsfehler()[-1, 1]:.0f} cm neben der wahren Lage.")


def riegel_freigeben(f, frist=60.0):
    """Nach dem Einschalten hält der Riegel des L2, bis ein Mensch ihn freigibt; hier ist es dieses Programm."""
    dienst = f.node.create_client(Trigger, "/stop_latch/release")
    f.bis(dienst.service_is_ready, frist, "Halteriegel des L2 meldet sich")
    ende, antwort = time.monotonic() + frist, None
    while time.monotonic() < ende:
        ruf = dienst.call_async(Trigger.Request())
        f.bis(ruf.done, 10.0, "Antwort des Halteriegels")
        antwort = ruf.result()
        if antwort.success:
            return
        f.warte(1.0)
    raise Gescheitert(f"Halteriegel bleibt zu: {antwort and antwort.message}")


def raum(f, args):
    rek = f.rek
    f.bis(lambda: rek.zustand and "mission" in f.status, 60, "Software läuft")
    vorrang(f.node.context.get_domain_id())
    f.bis(lambda: f.status.get("ortung", {}).get("ready"), 120, "Ortung nach dem Einschalten")
    f.bis(lambda: not f.status["mission"].get("start_block_reason"), 60, lambda: f"Navigation bereit ({f.status['mission'].get('start_block_reason')})")
    f.warte(2.0)
    if args.l2:
        riegel_freigeben(f)
    rek.beginnen()
    rek.ereignis("Eingeschaltet. Der Roboter kennt seine Lage von vorhin.")
    f.warte(1.0)
    if args.spruenge:
        f.springer = Springer(f, args.spruenge / 100)
    f.nothalt = Nothalt(f, args.nothalt.split(",")) if args.nothalt else None
    f.begegnungen = Begegnungen(f, args.menschen.split(","), args.begegnungen) if args.menschen else None
    ausfall = Ausfall(f, args.ausfall) if args.ausfall else None
    f.absturz = Absturz(f, args.absturz.split(",")) if args.absturz else None
    f.ortung_setzen = f.node.create_publisher(PoseWithCovarianceStamped, "/initialpose", 10)
    try:
        for name in args.ziel.split(","):
            f.auftrag += 1
            if args.verdreht and f.auftrag > 1:
                verdrehen(f, args.verdreht)
            wie, _, dort = name.rpartition(":")
            fahre = {"hand": von_hand, "app": mit_app}.get(wie) or (bringen if ">" in dort else an_tisch if dort in f.welt.get("tische", {}) else in_raum)
            if args.weiter:
                if not versuch(f, args, dort, fahre):
                    break
                continue
            fahre(f, args, dort, args.frist)
            f.warte(1.5)
            if f.nothalt is not None:
                f.nothalt.am_ziel()
    finally:
        if ausfall:
            ausfall.ende()


def arme_bekannt():
    """Der L2 blendet die Arme aus und schützt sie nach ihrer Beschreibung in der Arm-Sitzung (integration/arm). Fehlt sie, bricht das hier ab:
    Sonst führe ein Roboter, dessen L2 nichts von seinen Armen weiß."""

    try:
        get_package_prefix("roboterarm_description")
    except PackageNotFoundError:
        raise SystemExit("Das Paket roboterarm_description fehlt. So kennt der L2 die Arme nicht. Bitte integration/arm bauen und einbinden.") from None


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("was", choices=["kartieren", "raum"])
    p.add_argument("--ziel", default="kueche", help="Räume oder Tische, mit Komma getrennt, in dieser Reihenfolge; "
                   "hand:<Raum>: Dorthin fährt ihn jemand mit dem Controller, ohne neue Karte; app:<Raum>: mit dem Steuerkreuz der App")
    p.add_argument("--zuhause", default="zuhause_1")
    p.add_argument("--lager", required=True, help="Ordner für Karte, Räume und Endlage")
    p.add_argument("--kennung", help="Name der Aufnahme, sonst Szenario und Zeit")
    p.add_argument("--titel")
    p.add_argument("--kg", type=float, default=0.0)
    p.add_argument("--rollen", default="", help="andere Stützrollen: Raddurchmesser und Nachlauf in mm, zum Beispiel 30,8 wie in der CAD gezeichnet")
    p.add_argument("--frist", type=float, default=600.0, help="s für die Route oder je Raum")
    p.add_argument("--start", help="x,y,Drehung in Grad statt der Endlage im Lager")
    p.add_argument("--weiter", metavar="DATEI", help="nach einem gescheiterten Auftrag den nächsten geben; jeder steht danach als eine Zeile in dieser Datei")
    p.add_argument("--gruendlich", action="store_true", help="beim Kartieren auch durch enge Türen hinein (mapping_route_thorough der Wohnung)")
    p.add_argument("--app", action="store_true", help="beim Kartieren mit dem Steuerkreuz der App fahren statt mit dem Controller")
    p.add_argument("--fusion", action="store_true", help="Drehrate der IMU benutzen")
    p.add_argument("--dazu", default="", help="Gegenstände aus hindernisse.json, mit Komma getrennt; die Karte kennt sie nicht")
    p.add_argument("--traegt", default="", metavar="HAND:WAS", help="Gegenstand in der Hand, zum Beispiel right:mug oder both:bottle, siehe "
                   "homemy_simulation/carried.py; mit --l2 muss dafür roboterarm_description gebaut sein (integration/arm)")
    p.add_argument("--arm-programm", default="", metavar="HAND:WAS", help="die Attrappe des Arms (Arm-Repo, roboterarm_auftrag) nimmt Aufträge an und findet, "
                   "wo sie greift, zum Beispiel eine Tasse: left:mug. Für Ziele wie kuechentisch>schreibtisch")
    p.add_argument("--arm-echt", action="store_true", help="statt der Attrappe arbeitet die echte Arm-Software in ihrer eigenen Simulation (arm_bruecke.py)")
    p.add_argument("--l2", action="store_true", help="mit dem Unitree L2: Haltezonen, Riegel und Kostenkarten")
    p.add_argument("--spruenge", type=float, default=0.0, metavar="CM",
                   help="die Ortung in jeder engen Tür einmal auf die andere Seite setzen, so weit neben die wahre Lage")
    p.add_argument("--verdreht", type=float, default=0.0, metavar="GRAD",
                   help="die Ortung vor jedem Auftrag außer dem ersten so weit verdrehen")
    p.add_argument("--ausfall", default="", metavar="S[@ABSCHNITT]",
                   help="in jedem Auftrag so lange nichts vom L2, nach 1,5 m oder in diesem Abschnitt, zum Beispiel 40@approaching_table")
    p.add_argument("--funkabriss", type=float, default=0.0, metavar="S",
                   help="beim Kartieren dreimal so lange kein Funk zum Controller, während die Person vorwärts drückt; bei app:<Raum> dreimal "
                        "kein WLAN zum Handy, einmal so lange und zweimal halb so lang")
    p.add_argument("--nothalt", default="", metavar="ART",
                   help="je Auftrag knopf, schalter, schieben, motor, abbruch, ziel oder nichts, mit Komma getrennt: Not-Halt, Ausfall eines "
                        "Fahrmotors oder Abbruch mitten in der ersten engen Tür, bei ziel erst nach der Ankunft")
    p.add_argument("--menschen", default="", metavar="NAME", help="je Auftrag eine Begegnung aus begegnungen.json oder nichts, mit Komma getrennt")
    p.add_argument("--absturz", default="", metavar="PROGRAMM",
                   help="je Auftrag ein Programm, das unterwegs abstürzt, oder ein USB-Stecker, oder nichts, mit Komma getrennt; siehe Absturz")
    p.add_argument("--werte", help="andere örtliche Werte statt config/sim_robot_local.yaml")
    p.add_argument("--startwert", action="append", default=[], metavar="name:=wert",
                   help="weiteres Argument der Startdatei, für Versuche, zum Beispiel motion_gate_params_file:=<Datei>")
    args = p.parse_args()
    if args.arm_echt and not args.arm_programm:
        p.error("--arm-echt braucht --arm-programm, zum Beispiel left:mug")
    args.ausfall = args.ausfall if args.ausfall.strip("0.") else ""         # von GitHub kommt „0“
    welt_datei, lager = WELTEN / f"{args.zuhause}.json", Path(args.lager).expanduser()
    welt = json.loads(welt_datei.read_text(encoding="utf-8"))
    vorrat = json.loads((Path(__file__).parent / "hindernisse.json").read_text(encoding="utf-8"))
    dazu = [vorrat[name] for name in args.dazu.split(",") if name]
    if any(d["zuhause"] != args.zuhause for d in dazu):
        p.error("ein Gegenstand gehört in eine andere Wohnung")
    neu = {d["name"] for d in dazu}                     # was so heißt wie ein Möbel der Wohnung, steht an dessen Stelle
    welt["bodies"] = [b for b in welt["bodies"] if b["name"] not in neu] + dazu
    args.begegnungen = json.loads((Path(__file__).parent / "begegnungen.json").read_text(encoding="utf-8"))
    menschen = [name for name in args.menschen.split(",") if name]
    if any(args.begegnungen[name]["zuhause"] != args.zuhause for name in menschen):
        p.error("eine Begegnung gehört in eine andere Wohnung")
    welt["people"] = [dict(name=mensch(name), at=args.begegnungen[name]["steht"]) for name in dict.fromkeys(menschen)]
    if args.gruendlich:
        welt["mapping_route"] = welt["mapping_route_thorough"]
    if args.was == "kartieren":
        start = start_karte = welt["start"]
        shutil.rmtree(lager / "speicher", ignore_errors=True)
    else:
        gemerkt = json.loads((lager / "lage.json").read_text())
        start, start_karte = gemerkt["ende"], gemerkt["start_karte"]
        if args.start:
            x, y, w = (float(v) for v in args.start.split(","))
            start = [x, y, math.radians(w)]
    arbeit = lager / f"arbeit_{int(time.time())}"
    arbeit.mkdir(parents=True)
    if (lager / "speicher").exists():
        shutil.copytree(lager / "speicher", arbeit, dirs_exist_ok=True)
    welt_kopie = arbeit / "welt.json"
    welt_kopie.write_text(json.dumps(dict(welt, start=start)), encoding="utf-8")
    argumente = [f"world_file:={welt_kopie}", f"operator_route:={'true' if args.was == 'kartieren' else 'false'}", f"total_kg:={args.kg}",
                 f"sim_id:=f{int(time.time()) % 100000}", f"use_imu_fusion:={'true' if args.fusion else 'false'}"]
    if args.l2:
        os.environ["XDG_RUNTIME_DIR"] = str(arbeit)             # dort merkt sich der Riegel seine Freigabe
        os.environ.setdefault("ROBOTERARM_KOERPER", str(REPO / "hardware" / "arm-body-model" / "homemy.yaml"))
        lidar, host = free_udp_ports(2)
        argumente += ["use_l2:=true", f"l2_lidar_port:={lidar}", f"l2_host_port:={host}"]
        # Wie am Roboter kennt der L2 die Arme immer, auch wenn die Hände leer sind. Bis zum 29.12.2026 stand das hier nur mit --traegt: Dann
        # schützte er sie nicht, und dreimal berührte ein hängender Arm etwas in seiner Höhe (gegenprobe/README.md).
        arme_bekannt()
        argumente += ["l2_arms:=true", "arms_report:=true"]
    if args.traegt:
        argumente.append(f"carries:={args.traegt}")
    if args.arm_programm:
        argumente += [f"arm_programs:={args.arm_programm}", f"arm_stand_in:={'false' if args.arm_echt else 'true'}"]
    if args.rollen:
        argumente.append(f"casters_mm:={args.rollen}")
    argumente += args.startwert
    if args.werte:
        argumente.append(f"simulated_params_file:={Path(args.werte).resolve()}")
    kennung = args.kennung or f"{args.was}_{datetime.now():%m%d_%H%M%S}"
    gut, grund = True, ""
    with launched("home_sim.launch.py", argumente, ready_timeout=60.0, storage_root=str(arbeit)) as stack:
        f = Fahrt(stack, welt, start)
        f.start_karte = f.rek.start = tuple(start_karte)
        if args.arm_programm:
            f.rek.arm_dazu(args.arm_programm)
        arm = ArmDazu(f, args, stack, welt_kopie, lager / f"{args.kennung or 'fahrt'}_arm.log") if args.arm_echt else None
        f.ohne_waechter = any(a.startswith("motion_gate_params_file:=") for a in args.startwert)       # zum Vergleich mit früher
        try:
            {"kartieren": kartieren, "raum": raum}[args.was](f, args)
        except Gescheitert as fehler:
            gut, grund = False, str(fehler)
            if f.rek.t0 is None:
                print(auszug(Path(stack["log"]).read_text(errors="replace")))       # es ging gar nicht erst los
                raise
            f.rek.ereignis(grund, "schlecht")
        finally:
            if arm:
                arm.ende()
        f.warte(1.0)
        z, a = f.rek.zustand, f.anlage or {}
        o = f.rek.ortungsfehler()
        ort = [] if o is None else [weit for t, weit in o if not any(von <= t <= bis for von, bis in f.rek.unwissend)]
        zahlen = [[f"{z['travel']:.1f} m".replace(".", ","), "gefahren"], [f"{100 * a.get('minimum_clearance_m', 0) :.0f} cm", "kleinster Abstand"],
                  [f"{100 * max(ort):.0f} cm" if ort else "keine", "größter Ortungsfehler"], [f"{math.degrees(max(abs(l[4]) for l in f.rek.lagen)):.1f}°".replace(".", ","), "größte Neigung"]]
        if menschen:
            zahlen.append([f"{100 * z['beside_people']:.0f} cm", "näher fuhr er an keinen Menschen heran"])
        # Bei solchen Fahrten hält der L2 an, weil seine Daten zu alt sind. Über die Fahrregeln sagen sie nichts.
        gemeldet = Path(stack["log"]).read_text(errors="replace")
        griff_ein = eingriffe(gemeldet)
        if griff_ein["zu_spaet"] > 10 and not args.ausfall:
            zahlen.append([f"{griff_ein['zu_spaet']}-mal", "kam der Prüfrechner nicht mit"])
        APP.joinpath("fahrten").mkdir(parents=True, exist_ok=True)
        dauer = f.rek.schreiben(APP / "fahrten" / f"{kennung}.json", kennung, args.zuhause, zahlen, dazu=dazu, traegt=parse(args.traegt))
        ende, start_karte = f.lage(), f.start_karte
        protokoll = Path(stack["log"])
    if gut and args.was == "kartieren":
        shutil.rmtree(lager / "speicher", ignore_errors=True)
        shutil.copytree(arbeit, lager / "speicher")
        (lager / "lage.json").write_text(json.dumps(dict(ende=[round(v, 4) for v in ende], start_karte=list(start_karte))))
    shutil.copy(protokoll, lager / f"{kennung}.log")
    (lager / f"{kennung}.tuerweg").write_text("\n".join(f.rek.tuerweg))
    (lager / f"{kennung}.ortung").write_text("\n".join(" ".join(f"{v:.4f}" for v in o) for o in f.rek.ortung))
    shutil.rmtree(arbeit, ignore_errors=True)
    print("Meldungen unterwegs:", mitschrift(gemeldet, f.rek.t0, dauer), sep="\n")
    if arm:
        print("Meldungen des Arms:", mitschrift(arm.protokoll.read_text(errors="replace"), f.rek.t0, dauer), sep="\n")
    if not gut or f.gescheitert:
        print("Was die Türregel gemessen hat:", tuerregel(f.rek.tuerweg, 400 if args.weiter else 80), sep="\n")
    seitlich = [abs(v) for _, _, v, _ in durchfahrten(json.loads((APP / "fahrten" / f"{kennung}.json").read_text()), Home.from_file(str(welt_datei)).clear_doors(0.164))]
    tueren = f"{len(seitlich)}, neben der Mitte im Mittel {sum(seitlich) / len(seitlich):.1f} cm, höchstens {max(seitlich):.1f} cm" if seitlich else "keine"
    print(json.dumps(dict(id=kennung, gut=gut, grund=grund, dauer=dauer, zahlen=zahlen, ortung_max=round(max(ort), 3) if ort else None, **griff_ein, tueren=tueren,
                          zeit=datetime.now(timezone.utc).isoformat(timespec="seconds")), ensure_ascii=False))
    code = 0 if gut else 1
    if not gut and not args.ausfall and griff_ein["zu_spaet"] > ZU_LANGSAM:
        print(f"Der Prüfrechner kam {griff_ein['zu_spaet']}-mal nicht mit. Diese Fahrt sagt nichts über den Roboter.")
        code = RECHNER_ZU_LANGSAM
    # Alles ist geschrieben, die Programme der Fahrt sind beendet. Ohne Aufräumen hinaus: Dabei blieb eine gute Fahrt auf GitHub hängen,
    # bis die Zeitgrenze sie nach einer Stunde beendete („nothalt“ an 61a245d, 27.12.2026).
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)


if __name__ == "__main__":
    sys.exit(main())
