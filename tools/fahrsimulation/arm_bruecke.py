#!/usr/bin/env python3
"""Lässt die echte Arm-Software und die Fahrsoftware zusammen arbeiten, jede in ihrer eigenen Simulation. Nur Simulation.

    python3 arm_bruecke.py --welt <welt.json> --arm left:mug [--arm-bereich 77]

In der Fahrsimulation fährt HomeMY, in der Simulation des Arm-Repos (roboterarm_bringup, auftrag_sim.launch.py) steht er, und der Tisch
kommt auf ihn zu. Beide haben eine eigene Uhr, eigene Gelenke und ein eigenes TF, deshalb läuft jede in ihrem eigenen ROS-Bereich. Dieses
Programm startet die Simulation des Arms, ist in beiden Bereichen zugleich und übersetzt:

    Fahrsimulation                                  Simulation des Arms
    /arm_links/arm/holen, abstellen, haltung   →    arm/holen, abstellen, haltung, mit Rückmeldung, Abbruch und Ergebnis
    /l2/table_edge, /l2/table_space            →    flaeche/kante, flaeche/platz: was der L2 der Fahrsoftware wirklich misst
    wahre Lage vor dem Tisch                   →    sim/umgebung: so weit weg und so hoch steht er dort
    der Gegenstand auf dem Tisch               →    sim/gegenstaende_setzen, wenn der Auftrag zum Holen kommt
    /arm_links/joint_states, arm/auftrag       ←    joint_states, arm/auftrag

Es spielt auch die Person, die Arm und Greifer freigibt. Die Simulation des Arms kennt nur den rechten Arm. Arbeitet der linke, sieht sie alles
gespiegelt, und die Gelenkwinkel bleiben gleich: So ist er gebaut (hardware/arm-body-model/homemy.yaml).

Vier Prozessorkerne reichen nicht für beide auf einmal, und die Fahrt kann nicht langsamer laufen. Solange der Arm nichts zu tun hat, bekommen
seine Programme deshalb nur ein Achtel der Zeit. Seine Uhr läuft dann ebenso viel langsamer, und Regler und Wächter folgen ihr (roboterarm_sim,
Gleichtakt). Arbeitet er, steht HomeMY. Dann gehen seine Bahnplanung und sein Auftragsprogramm allem anderen vor, sobald der L2 ihm den Tisch
vermessen hat: Sie rechnen nach der Wanduhr, höchstens 5 s je Weg. Ohne das brauchten sie zehnmal so lange wie allein, und der Arm sah zehnmal
statt dreimal hin und fand trotzdem keinen Weg (31.12.2026). Der nachgebildete Greifer geht immer vor, denn er steht für ein Gerät.
"""
import argparse
import json
import math
import os
import signal
import subprocess
import sys
import threading
import time
import traceback
from collections import deque
from functools import partial
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve()
sys.path.insert(0, str(HIER.parents[2] / "src" / "homemy_simulation"))
from homemy_simulation.carried import ARM_OF, parse  # noqa: E402

WORT = {"holen": "Greifen", "abstellen": "Abstellen", "haltung": "Fahrhaltung"}
ARTEN = {"mug": "becher", "can": "dose", "bottle": "dose", "box": "schachtel"}      # so heißen die Dinge in der Simulation des Arms
WEG = 1.25                      # m vor der Kante: Dort steht die Fläche, solange er vor keinem Tisch steht
VOR_IHM = 1.20                  # m: näher zählt ein Tisch als der, vor dem er steht
SCHIEF, DANEBEN = math.radians(20.0), 0.8
NACHRANG, MISST, ARBEITET = 10, 0, -2                   # Rang des Arms ohne Auftrag, solange der L2 für ihn misst, und danach. Die Fahrt: 0 bis -10
KAMERA = b"roboterarm_nachmessen/tiefe_attrappe"
DABEI = {b"moveit_ros_move_group/move_group": -20, b"roboterarm_auftrag/arm": -20, KAMERA: 5}          # sie zeichnet ununterbrochen, so viel braucht niemand
# Immer: der nachgebildete Servo des Greifers und sein Treiber. Am Roboter antwortet ein Gerät, hier ein Programm. Bekam es 0,3 bis 0,4 s lang keine Zeit,
# war für den Treiber das Kabel gezogen, und das Zugreifen endete mit „klemmt oder antwortet nicht“ („holen“ auf GitHub, 31.12.2026).
WIE_EIN_GERAET = {b"roboterarm_greifer/greifer": -20}
RECHNET, RUHT = 0.03, 0.21      # s: ohne Auftrag im Wechsel. Der Wächter verträgt 0,5 s ohne Sollwert, und wer länger schwiege, gälte in ROS als fort
GEBREMST = (b"roboterarm_mujoco/welt_mujoco", b"roboterarm_sim/attrappe", b"roboterarm_nachmessen/tiefe_attrappe", b"roboterarm_auftrag/arm",
            b"moveit_ros_move_group/move_group", b"robot_state_publisher/robot_state_publisher")        # ohne Frist nach der Wanduhr


def netz_des_arms():
    """Beide Seiten hören nur auf diesen Rechner, so wie es am Roboter sein soll. Vor rclpy.init() und vor jedem Start."""
    from roboterarm_robstride import netz

    netz.nur_dieser_rechner()


def vor_welchem_tisch(tische, x, y, yaw):
    """(Name, Abstand der Mitte zur Kante, Höhe) des Tischs, vor dem er steht, oder None."""
    nah = []
    for name, t in tische.items():
        (sx, sy), w = t["stelle"], t["start"][2]
        ab = (sx - x) * math.cos(w) + (sy - y) * math.sin(w) - t["kante"]
        quer = -(sx - x) * math.sin(w) + (sy - y) * math.cos(w)
        if 0.0 < ab < VOR_IHM and abs(quer) < DANEBEN and abs(math.remainder(yaw - w, 2 * math.pi)) < SCHIEF:
            nah.append((ab, name, t.get("platte") or t.get("hoehe") or 0.75))
    return (lambda ab, name, hoch: (name, ab, hoch))(*min(nah)) if nah else None


def laufende(*namen):
    """Nummern der Programme, in deren Befehl einer dieser Namen steht."""
    gefunden = []
    for ordner in Path("/proc").iterdir():
        try:
            if ordner.name.isdigit() and any(name in (ordner / "cmdline").read_bytes() for name in namen):
                gefunden.append(int(ordner.name))
        except OSError:
            pass
    return gefunden


def signalisieren(zeichen, *namen):
    for nummer in laufende(*namen):
        try:
            os.kill(nummer, zeichen)
        except OSError:
            pass


class Bruecke:
    def __init__(self, welt, arm, bereich, gruppe):
        import rclpy
        from rclpy.action import ActionClient, ActionServer, CancelResponse, GoalResponse
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.node import Node
        from rclpy.parameter import Parameter
        from rclpy.qos import DurabilityPolicy, QoSProfile
        from rclpy.signals import SignalHandlerOptions
        from geometry_msgs.msg import PolygonStamped, PoseWithCovarianceStamped
        from roboterarm_interfaces.action import Abstellen, Haltung, Holen
        from roboterarm_nachmessen import kuenstlich
        from roboterarm_planning import flaeche
        from sensor_msgs.msg import JointState
        from std_msgs.msg import Bool, String

        self.flaeche, self.String, self.gruppe = flaeche, String, gruppe
        (self.seite, self.ding), = parse(arm).items()
        self.spiegel = -1.0 if self.seite == "left" else 1.0
        self.tische, self.szene = welt["tische"], kuenstlich.World().scene
        self.dort = [self.szene.table_front_x + self.szene.foot[0], self.szene.table_top_z - self.szene.floor_z]       # Kante und Höhe am Anfang
        self.lage, self.umgebung, self.gesetzt, self.laeuft, self.winkel, self.wach = None, [0.0, 0.0], False, 0, None, True
        self.selbst = False                                     # der Wächter des Arms bewegt oder hält ihn gerade selbst
        self.schloss, self.gemessen, self.misst = threading.Lock(), ([], []), True
        self.uhren = deque([(0.0, 0.0)], maxlen=400)                                            # (Wanduhr, seine), 20 s lang
        gehalten = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)

        self.zwei = rclpy.Context()                                                             # der Bereich des Arms
        rclpy.init(context=self.zwei, domain_id=bereich)
        rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
        self.fahrt = Node("arm_bruecke", namespace=f"arm_{ARM_OF[self.seite]}")
        self.arm = Node("fahr_bruecke", context=self.zwei, parameter_overrides=[Parameter("use_sim_time", value=True)])
        self.laeufer = [SingleThreadedExecutor(), SingleThreadedExecutor(context=self.zwei)]
        for laeufer, knoten in zip(self.laeufer, (self.fahrt, self.arm)):
            laeufer.add_node(knoten)
            threading.Thread(target=laeufer.spin, daemon=True).start()

        # Vom Arm zur Fahrsoftware
        self.gelenke = self.fahrt.create_publisher(JointState, "joint_states", 10)
        self.arm.create_subscription(JointState, "joint_states", lambda m: setattr(self, "winkel", m), 10)
        threading.Thread(target=self.gelenke_weiter, daemon=True).start()
        self.arm.create_subscription(String, "arm/waechter", self.waechter_merken, gehalten)
        for typ, thema in ((String, "arm/auftrag"), (Bool, "arm/frei"), (String, "arm/griff"), (String, "arm/waechter")):
            raus = self.fahrt.create_publisher(typ, thema, gehalten if typ is String else 10)
            self.arm.create_subscription(typ, thema, raus.publish, gehalten if typ is String else 10)

        # Von der Fahrsoftware zum Arm
        self.kante = self.arm.create_publisher(PoseWithCovarianceStamped, "flaeche/kante", 5)
        self.platz = self.arm.create_publisher(PolygonStamped, "flaeche/platz", 5)
        self.abos, self.themen = [], ((PoseWithCovarianceStamped, "/l2/table_edge", self.kante_weiter), (PolygonStamped, "/l2/table_space", self.platz_weiter))
        self.versetzen = self.arm.create_publisher(String, "sim/umgebung", gehalten)
        self.setzen = self.arm.create_publisher(String, "sim/gegenstaende_setzen", gehalten)
        self.fahrt.create_subscription(String, "/homemy/sim/state_json", self.lage_merken, 10)
        threading.Thread(target=self.tisch_ruecken, daemon=True).start()

        self.klienten = {}
        for typ, name in ((Holen, "holen"), (Abstellen, "abstellen"), (Haltung, "haltung")):
            self.klienten[name] = ActionClient(self.arm, typ, f"arm/{name}")
        self.server = [ActionServer(self.fahrt, typ, f"arm/{name}", execute_callback=partial(self.annehmen, name, typ),
                                    goal_callback=lambda _: GoalResponse.ACCEPT, cancel_callback=lambda _: CancelResponse.ACCEPT)
                       for typ, name in ((Holen, "holen"), (Abstellen, "abstellen"), (Haltung, "haltung"))]

    # ---- wo er steht ---------------------------------------------------------------------------------------------------

    def lage_merken(self, m):
        z = json.loads(m.data)
        self.lage = z["x"], z["y"], z["yaw"]

    def waechter_merken(self, m):
        self.selbst = json.loads(m.data).get("zustand") in ("senkt", "haelt")

    def tisch_ruecken(self):
        """Zwanzigmal je Sekunde: Der Tisch steht vor dem Arm, wo er in der Fahrsimulation vor HomeMY steht. Weit weg darf er springen."""
        zuletzt = None
        while True:
            time.sleep(0.05)
            self.uhren.append((time.time(), self.arm.get_clock().now().nanoseconds * 1e-9))
            if self.lage is None:
                continue
            davor = vor_welchem_tisch(self.tische, *self.lage)
            self.zuhoeren(davor is not None and self.misst)
            ziel = [davor[1] - self.dort[0], davor[2] - self.dort[1]] if davor else [WEG - self.dort[0], self.umgebung[1]]
            schritt = 0.025 if min(ziel[0], self.umgebung[0]) + self.dort[0] > 0.70 else 0.010
            self.umgebung = [a + max(-schritt, min(schritt, z - a)) for a, z in zip(self.umgebung, ziel)]
            neu = [round(v, 4) for v in self.umgebung]
            if neu != zuletzt:
                zuletzt = neu
                self.versetzen.publish(self.String(data=json.dumps(neu)))

    def im_roboter(self, x, y):
        """Eine Stelle der Wohnung vor der Mitte des Roboters: (vorn, links)."""
        rx, ry, w = self.lage
        return (x - rx) * math.cos(w) + (y - ry) * math.sin(w), -(x - rx) * math.sin(w) + (y - ry) * math.cos(w)

    def gegenstand_hinstellen(self, ort):
        """Einmal: Er steht auf dem Tisch, vor dem HomeMY gerade steht, dort, wo er in der Wohnung steht. ort: wo der Auftrag ihn vermutet, im Rahmen
        des Roboters. Hat ein Tisch mehrere Stellen, ist es die nächste."""
        davor = vor_welchem_tisch(self.tische, *self.lage)
        if self.gesetzt or davor is None:
            return
        _, ab, hoch = davor
        vorn, links = min((self.im_roboter(*t["stelle"]) for t in self.tische.values()), key=lambda stelle: math.dist(stelle, (ort.x, ort.y)))
        x, y, _ = self.flaeche.zum_arm(self.szene, (vorn, self.spiegel * links, hoch))
        self.setzen.publish(self.String(data=json.dumps([[ARTEN[self.ding], "ziel", round(float(x), 4), round(float(y), 4), 0.0]])))
        self.gesetzt = True
        self.sagen(f"Der Gegenstand steht {100 * (vorn - ab):.0f} cm hinter der Kante und {abs(100 * float(y)):.0f} cm {'außen' if y < 0.0 else 'innen'} neben "
                   "der Schulter.")
        time.sleep(1.5)

    # ---- Meldungen -----------------------------------------------------------------------------------------------------

    def gelenke_weiter(self):
        """Dreißigmal je Sekunde, wie langsam die Uhr des Arms auch läuft: Am Roboter kommen sie hundertmal."""
        while True:
            time.sleep(0.033)
            if (m := self.winkel) is not None:
                m.header.stamp = self.fahrt.get_clock().now().to_msg()
                self.gelenke.publish(m)

    def in_seiner_zeit(self, stempel):
        """Was seine Uhr zeigte, als der L2 maß. Sie läuft langsamer, und wie viel, wechselt. Der Arm nimmt nur Messungen, die nach seiner Frage
        begannen: Um ihr Alter nach der Wanduhr zurückgerechnet, schienen sie ihm zu alt."""
        from rclpy.time import Time

        wand, seine = zip(*list(self.uhren))
        return Time(seconds=float(np.interp(stempel.sec + stempel.nanosec * 1e-9, wand, seine))).to_msg()

    def zuhoeren(self, an):
        """Der L2 misst Kante und Platz nur, solange jemand zuhört, und das kostet einen halben Prozessorkern. Am Roboter hört der Arm nur zu, während
        er fragt. Hier geht es los, sobald HomeMY vor dem Tisch ist, denn auf einem vollen Rechner braucht der L2 für die erste Kante zu lange.

        Angelegt und gelöscht wird in dem Faden, der auf sie wartet. Aus einem anderen gelöscht, brach der manchmal mittendrin ab, und danach kam beim Arm
        nichts mehr an: „Das Programm des Arms läuft nicht“ (holen, GitHub, 01.01.2027)."""
        self.hoert_zu = an
        self.laeufer[0].create_task(self.zuhoeren_angleichen)

    def zuhoeren_angleichen(self):
        if self.hoert_zu and not self.abos:
            self.abos = [self.fahrt.create_subscription(typ, thema, weiter, 5) for typ, thema, weiter in self.themen]
        elif not self.hoert_zu:
            abos, self.abos = self.abos, []
            for abo in abos:
                self.fahrt.destroy_subscription(abo)

    def vermessen(self):
        """Womit der Arm jetzt plant: Er nimmt von der Kante die Mitte und auf jeder Seite den engsten Platz (Arm-Repo, contracts/flaeche.md)."""
        kanten, plaetze = (np.array(list(liste)) for liste in self.gemessen)
        if len(kanten) and len(plaetze):
            (ab, grad, hoch), (hinten, links, rechts) = np.median(kanten, axis=0), plaetze.min(axis=0)
            self.sagen(f"Der L2 misst für den Arm: Kante {100 * ab:.1f} cm vor HomeMY, {grad:+.1f}° verdreht, {100 * hoch:.1f} cm hoch, Platz links "
                       f"{100 * links:.0f} cm, rechts {100 * rechts:.0f} cm, nach hinten {100 * hinten:.0f} cm.")

    def kante_weiter(self, m):
        m.header.stamp = self.in_seiner_zeit(m.header.stamp)
        self.gemessen[0].append((m.pose.pose.position.x, math.degrees(2.0 * math.atan2(m.pose.pose.orientation.z, m.pose.pose.orientation.w)),
                                 m.pose.pose.position.z))
        m.pose.pose.position.y *= self.spiegel
        m.pose.pose.orientation.z *= self.spiegel
        self.kante.publish(m)

    def platz_weiter(self, m):
        m.header.stamp = self.in_seiner_zeit(m.header.stamp)
        ecken = m.polygon.points
        self.gemessen[1].append((-min(p.x for p in ecken), min([p.y for p in ecken if p.y > 0.0], default=0.0), min([-p.y for p in ecken if p.y < 0.0], default=0.0)))
        for p in ecken:
            p.y *= self.spiegel
        self.platz.publish(m)

    # ---- Aufträge ------------------------------------------------------------------------------------------------------

    async def annehmen(self, name, typ, ziel):
        """Der Auftrag läuft in einem eigenen Faden, die Meldungen gehen weiter."""
        from rclpy.task import Future

        fertig = Future(executor=self.laeufer[0])

        def arbeiten():
            try:
                fertig.set_result(self.auftrag(name, typ, ziel))
            except Exception:                                   # noqa: BLE001  der Auftragsverwalter soll es erfahren
                traceback.print_exc()
                ziel.abort()
                fertig.set_result(typ.Result())

        threading.Thread(target=arbeiten, daemon=True).start()
        return await fertig

    def auftrag(self, name, typ, ziel):
        """Ein Auftrag der Fahrsoftware an den Arm, von Anfang bis Ende."""
        from action_msgs.msg import GoalStatus
        from tf2_geometry_msgs import do_transform_point

        anfrage, beginn, vorrang = ziel.request, time.monotonic(), []
        with self.schloss:
            self.laeuft += 1
            self.reihen(MISST)
            for liste in self.gemessen:
                liste.clear()
        try:
            if name != "haltung" and anfrage.ort.header.frame_id:
                if anfrage.ort.header.frame_id != self.flaeche.RAHMEN:                     # so rechnet am Roboter der Arm selbst um, über TF
                    anfrage.ort = do_transform_point(anfrage.ort, self.umrechnung(anfrage.ort.header.frame_id))
                    anfrage.ort.header.frame_id = self.flaeche.RAHMEN
                if name == "holen":
                    self.gegenstand_hinstellen(anfrage.ort.point)
                anfrage.ort.point.y *= self.spiegel
            while name != "haltung" and len(self.gemessen[0]) < 3 and time.monotonic() - beginn < 10.0:
                time.sleep(0.05)                                # er fragt nur 6 s lang, und nach der Zeitlupe müssen sich beide erst wieder finden
            k = self.klienten[name]
            if not k.wait_for_server(timeout_sec=10.0):
                self.sagen(f"{name}: Der Arm antwortet nicht.")
                ziel.abort()
                return typ.Result()

            def weiter(m):
                ziel.publish_feedback(m.feedback)
                self.misst = name == "haltung" or m.feedback.schritt in ("", "messen")
                if m.feedback.schritt not in ("", "messen", *vorrang):
                    if not vorrang:
                        self.reihen(ARBEITET)
                        if name != "haltung":
                            self.vermessen()
                    vorrang.append(m.feedback.schritt)

            griff = self.warten(k.send_goal_async(anfrage, feedback_callback=weiter))
            if not griff.accepted:
                ziel.abort()
                return typ.Result()
            fertig, abbruch = griff.get_result_async(), False
            while not fertig.done():
                if ziel.is_cancel_requested and not abbruch:
                    abbruch = True
                    griff.cancel_goal_async()
                time.sleep(0.05)
            antwort = fertig.result()
            e = antwort.result.ergebnis
            if e.ort.header.frame_id:
                e.ort.point.y *= self.spiegel
                e.ort.header.stamp = self.fahrt.get_clock().now().to_msg()
            self.sagen(f"{WORT[name]} nach {time.monotonic() - beginn:.0f} s{'' if e.gelungen else f' misslungen ({e.grund})'}: {e.text}")
            {GoalStatus.STATUS_SUCCEEDED: ziel.succeed, GoalStatus.STATUS_CANCELED: ziel.canceled}.get(antwort.status, ziel.abort)()
            return antwort.result
        finally:
            with self.schloss:
                self.laeuft -= 1
                self.misst = True
                if not self.laeuft:
                    self.reihen(NACHRANG)

    def reihen(self, rang):
        """Für alle seine Programme. Vorrang darf nur root geben, sonst bleibt es, wie es ist.

        Außerhalb eines Containers teilt Linux die Zeit erst gleich unter die Sitzungen und beachtet den Rang nur innerhalb (sched_autogroup). Dann
        bekämen Arm und Fahrt immer gleich viel, deshalb auch der Rang der ganzen Sitzung.
        """
        def versuchen(was, *womit):
            try:
                was(*womit)
            except OSError:
                pass

        versuchen(os.setpriority, os.PRIO_PGRP, self.gruppe, rang)
        versuchen(Path(f"/proc/{self.gruppe}/autogroup").write_text, str(rang))
        for name, eigener in {**(DABEI if rang == ARBEITET else {}), **WIE_EIN_GERAET}.items():
            for nummer in laufende(name):
                for faden in Path(f"/proc/{nummer}/task").iterdir():
                    versuchen(os.setpriority, os.PRIO_PROCESS, int(faden.name), eigener)

    def umrechnung(self, rahmen):
        """Am Roboter rechnet der Arm selbst um, über TF. Hier hört dafür so lange dieses Programm zu, wie es dauert."""
        from rclpy.time import Time
        from tf2_ros import Buffer, TransformListener

        puffer, ende = Buffer(), time.monotonic() + 10.0
        hoerer = TransformListener(puffer, self.fahrt)
        try:
            while not puffer.can_transform(self.flaeche.RAHMEN, rahmen, Time()):
                if time.monotonic() > ende:
                    raise TimeoutError(f"keine Umrechnung aus {rahmen}")
                time.sleep(0.05)
            return puffer.lookup_transform(self.flaeche.RAHMEN, rahmen, Time())
        finally:
            hoerer.unregister()

    @staticmethod
    def warten(etwas, frist=30.0):
        ende = time.monotonic() + frist
        while not etwas.done():
            if time.monotonic() > ende:
                raise TimeoutError("keine Antwort aus der Simulation des Arms")
            time.sleep(0.02)
        return etwas.result()

    def bremsen(self):
        """Ohne Auftrag nur ein Achtel der Zeit. Die Simulation des Arms holt danach nichts auf (roboterarm_sim, takt.py). Legt er sich von selbst ab, weil
        der Akku leer wird, geht es mit voller Kraft: Sonst sank er in Zeitlupe, und HomeMY merkte es erst nach 28 s (01.01.2027)."""
        wer = laufende(*GEBREMST)
        while self.wach:
            for zeichen, dauer in ((signal.SIGCONT, 0.05),) if self.laeuft or self.selbst else ((signal.SIGCONT, RECHNET), (signal.SIGSTOP, RUHT)):
                for nummer in wer:
                    os.kill(nummer, zeichen)
                time.sleep(dauer)

    # ---- die Person ----------------------------------------------------------------------------------------------------

    def rufen(self, typ, dienst, anfrage, frist=60.0):
        k = self.arm.create_client(typ, dienst)
        if not k.wait_for_service(timeout_sec=frist):
            raise TimeoutError(f"Dienst {dienst} fehlt")
        return self.warten(k.call_async(anfrage), frist)

    def freigeben(self):
        """Eine Person gibt Arm und Greifer frei, wie am Roboter."""
        from builtin_interfaces.msg import Duration
        from controller_manager_msgs.srv import ListControllers, SwitchController
        from std_srvs.srv import SetBool, Trigger

        ende = time.monotonic() + 180.0
        while next((c.state for c in self.rufen(ListControllers, "controller_manager/list_controllers", ListControllers.Request()).controller
                    if c.name == "arm_controller"), "") != "inactive":
            if time.monotonic() > ende:
                raise TimeoutError("Der Bahnregler des Arms meldet sich nicht.")
            time.sleep(0.5)
        # Gleich nach dem Start klärt der Wächter des Arms, wie er steht, und lehnt so lange ab: „Es läuft schon eine Freigabe oder ein Absenken.“ Ein
        # Mensch drückt dann noch einmal. Hier war die Fahrt zu Ende, bevor sie begann (holen, GitHub, 02.01.2027).
        while not (a := self.rufen(SetBool, "arm/freigeben", SetBool.Request(data=True))).success and time.monotonic() < ende:
            time.sleep(1.0)
        time.sleep(1.0)
        b = self.rufen(SwitchController, "controller_manager/switch_controller", SwitchController.Request(
            activate_controllers=["arm_controller"], strictness=SwitchController.Request.STRICT, timeout=Duration(sec=5)))
        if not (a.success and b.ok):
            raise RuntimeError(f"Freigabe des Arms misslang: {a.message}")
        while True:                                             # solange der Rechner noch startet, antwortet der Greifer manchmal zu spät
            c = self.rufen(SetBool, "greifer/freigeben", SetBool.Request(data=True))
            d = self.rufen(Trigger, "greifer/referenzfahrt", Trigger.Request()) if c.success else c
            if d.success:
                break
            if time.monotonic() > ende:
                raise RuntimeError(f"Freigabe des Greifers misslang: {d.message}")
            time.sleep(4.0)
        self.sagen("Arm und Greifer sind freigegeben.")
        while not (e := self.probe()).gelungen:                 # nach dem Start finden sich seine Programme erst
            if time.monotonic() > ende:
                raise RuntimeError(f"Der Arm nimmt die Fahrhaltung nicht ein: {e.text}")
            time.sleep(1.0)

    def probe(self):
        """Einmal in die Fahrhaltung, noch vor dem ersten Auftrag."""
        from roboterarm_interfaces.action import Haltung

        k = self.klienten["haltung"]
        if not k.wait_for_server(timeout_sec=30.0):
            raise TimeoutError("Das Programm für die Aufträge des Arms meldet sich nicht.")
        griff = self.warten(k.send_goal_async(Haltung.Goal(haltung=Haltung.Goal.FAHREN)))
        return self.warten(griff.get_result_async(), 60.0).result.ergebnis

    @staticmethod
    def sagen(text):
        print(f"[Arm] {text}", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--welt", required=True, help="Datei der Wohnung mit ihren Tischen")
    p.add_argument("--arm", required=True, metavar="HAND:WAS", help="wie --arm-programm von fahrt.py, zum Beispiel left:mug")
    p.add_argument("--arm-bereich", type=int, default=77, help="ROS_DOMAIN_ID der Simulation des Arms")
    p.add_argument("--physik", default="attrappe", choices=["attrappe", "mujoco"], help="mujoco: mit Kontakt, wie sie das Arm-Repo für sich prüft. Auf vier "
                   "Kernen läuft sie neben der Fahrt zu langsam für den Greifer-Treiber, der nach der Wanduhr rechnet")
    p.add_argument("--protokoll", default="", help="Datei für die Ausgabe der Simulation des Arms")
    wahl = p.parse_args()
    netz_des_arms()
    umgebung = dict(os.environ, ROS_DOMAIN_ID=str(wahl.arm_bereich))
    ausgabe = open(wahl.protokoll, "w") if wahl.protokoll else subprocess.DEVNULL
    lauf = subprocess.Popen(["nice", "-n", str(NACHRANG), "ros2", "launch", "roboterarm_bringup", "auftrag_sim.launch.py", f"physik:={wahl.physik}"],
                            env=umgebung, stdout=ausgabe, stderr=subprocess.STDOUT, start_new_session=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    b = None
    try:
        b = Bruecke(json.loads(Path(wahl.welt).read_text(encoding="utf-8")), wahl.arm, wahl.arm_bereich, lauf.pid)
        b.freigeben()
        b.reihen(NACHRANG)
        threading.Thread(target=b.bremsen, daemon=True).start()
        print("[Arm] bereit", flush=True)
        while lauf.poll() is None:
            time.sleep(0.5)
        print("[Arm] Die Simulation des Arms ist zu Ende gegangen.", flush=True)
    except (KeyboardInterrupt, SystemExit):
        pass
    except Exception:                                           # noqa: BLE001  unten geht es ohne Aufräumen hinaus, sonst sähe das niemand
        traceback.print_exc()
    finally:
        if b is not None:
            b.wach = False
            time.sleep(0.2)
        signalisieren(signal.SIGCONT, *GEBREMST)                # angehalten ließen sie sich nicht beenden
        os.killpg(lauf.pid, signal.SIGINT)
        try:
            lauf.wait(15.0)
        except subprocess.TimeoutExpired:
            os.killpg(lauf.pid, signal.SIGKILL)
        sys.stdout.flush()
        os._exit(0)


if __name__ == "__main__":
    main()
