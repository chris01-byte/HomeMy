"""Die ersten Anfahrten an Tisch, Küchenzeile und Regal, der Teil mit ROS. Was dran ist und wie geurteilt wird: tables.py.

Dieses Programm gibt nur Aufträge, dieselben wie die App (contracts/api/app-bridge.md), und hört zu. Es sendet keinen Fahrbefehl und öffnet
nichts: Ob und wie der Roboter fährt, entscheiden wie immer Auftragsverwaltung, Schutz und Bewegungsfreigabe.
"""

import json
import math
import os
import sys
import time
from dataclasses import replace

import rclpy
from geometry_msgs.msg import PolygonStamped, PoseStamped
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.time import Time
from std_msgs.msg import Bool, String
from tf2_ros import Buffer, TransformException, TransformListener

from . import faults, stops
from .edge_node import SURFACE, SURFACE_QOS
from .faults import Person, Skipped, Trouble
from .faults_node import at_work
from .measure import load, save
from .robot_model import load_body
from .stops_node import FOUND_WITHIN, LOCKED, not_yet
from .tables import VISITS, Edge, Guide, Orders, beside, missing, turned
from .zones import AXLE

try:
    from homemy_bringup.robot_check import ORDERS       # warum gerade kein Auftrag geht, in Worten
except ImportError:
    ORDERS = {}

STATUS_OLD = 2.5                # s, so lange gilt eine Meldung der Auftragsverwaltung, wie in der App
SURE_FOR = 1.0                  # s, so lange gilt, dass er weiß, wo er ist (contracts/ros/localization.md)
SILENT = 10.0                   # s ohne ein Wort von ihr; abgestürzt ist sie nach etwa 3 s wieder da
ANSWERS = 3.0                   # s, die sie für die Antwort auf einen Auftrag hat
AGAIN = 0.5                     # s, dann kommt ein Abbruch noch einmal, bis er gilt
ENDS = 4.0                      # s, die ein abgebrochener Auftrag höchstens noch läuft

INTRO = """Danach: die ersten Anfahrten an Tisch, Küchenzeile und Regal

HomeMY fährt hier selbst, aber jedes Mal erst nach deinem „ja“.
Vorher:
  1. Die Stufe D5 ist abgenommen.
  2. Das Startprofil läuft mit use_l2:=true, der Kartiermodus ist aus, Karte und Räume sind gespeichert.
  3. Du stehst daneben und hast die Hand am Not-Halt. Beide Arme hängen und bewegen sich nicht.
  4. Bereit liegen: ein Maßband und Schaumstoff für die Kanten. Auf der Vorderseite des Turms kleben zwei Marken, 10 cm links und 10 cm
     rechts von der Mitte: Von dort misst du.
„s“ und Enter überspringt eine Reihe, Strg+C hört auf. Fertiges bleibt gespeichert.
"""


def pose_of(transform):
    t = transform.transform
    return t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w)


class Ordered(Orders):
    """Der echte Roboter, seine Software läuft schon."""

    def __init__(self, more=()):
        self.node, self.log = rclpy.create_node("l2_tische"), None
        self.sends = self.node.create_publisher(String, "/homemy/mission/command_json", 10)
        self.status, self.status_at, self.order, self.asked, self.answer = {}, -math.inf, {}, "", None
        self.leaving, self.stopping, self.closing, self.stop_at, self.number, self.sure_at = False, False, False, 0.0, 0, -math.inf
        self.words, self.speaks, self.rooms, self.motors, self.edge, self.watching = [], False, [], {}, None, []
        self.buffer = Buffer()
        self.listener = TransformListener(self.buffer, self.node)
        hear, last = self.node.create_subscription, QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        hear(String, "/homemy/mission/status_json", self._on_status, last)
        hear(String, "/homemy/room_manager/status_json", self._on_rooms, last)
        hear(String, "/homemy/drivebase/state_json", lambda m: setattr(self, "motors", json.loads(m.data)), 10)
        hear(Bool, "/homemy/localization/ready", lambda m: setattr(self, "sure_at", self.now if m.data else -math.inf), 10)
        hear(String, "table_approach/state", self._on_words, last)
        hear(PoseStamped, SURFACE, self._on_surface, SURFACE_QOS)

    # ---- hören -----------------------------------------------------------------------------------------------------

    def _on_status(self, msg):
        self.status, self.status_at = json.loads(msg.data), self.now
        if self.status.get("request_id") == self.asked:
            self.answer = self.status
            self.running = self.status["ok"]                    # erst von jetzt an gehört der laufende Auftrag diesem Programm
        if self.running:
            mission = self.status["mission"]
            self.running, self.phase, self.hint = mission["state"] == "running", mission["phase"], self.status["hint"] or ""
            self.result = mission["result"] or ""

    def _on_rooms(self, msg):
        rooms = (json.loads(msg.data).get("semantic_map") or {}).get("rooms") or ()
        self.rooms = [room for room in rooms if room.get("navigation_goal")]

    def _on_words(self, msg):
        self.speaks = True
        self.words.append(msg.data)
        if self.running and self.leaving and msg.data.startswith("is away"):        # er soll nur zurück; der Auftrag brächte ihn noch einmal hin
            self.stop()

    def _on_surface(self, msg):
        p, q = msg.pose.position, msg.pose.orientation
        self.edge = Edge(p.x, p.y, 2 * math.atan2(q.z, q.w), p.z) if msg.header.frame_id else None

    def _on_space(self, msg):
        across = [corner.y for corner in msg.polygon.points]
        self.space = self.space[0], max(across), -min(across)

    def heard(self):
        words, self.words = self.words, []
        return words

    @property
    def now(self):
        return time.monotonic()

    def _where(self, frame, child):
        try:
            return pose_of(self.buffer.lookup_transform(frame, child, Time()))
        except TransformException:
            return None

    @property
    def wheels(self):
        return self._where("odom", "base_footprint")

    def on_map(self, pose):
        origin = self._where("map", "odom")
        return *beside(origin, pose[0], pose[1]), turned(origin[2] + pose[2])

    @property
    def trusted(self):
        return self.now - self.sure_at < SURE_FOR

    @property
    def blocked(self):
        if self.now - self.status_at > STATUS_OLD:
            return "die Auftragsverwaltung meldet sich nicht"
        if reason := self.status.get("start_block_reason"):
            return ORDERS.get(reason, reason)
        if not self.rooms:
            return "noch kein Raum mit Fahrziel, leg in der App einen an"
        return "" if self.wheels and self._where("map", "odom") else "er weiß noch nicht, wo er ist"

    # ---- tun -------------------------------------------------------------------------------------------------------

    def step(self):
        end = self.now + 0.02
        while (left := end - self.now) > 0:
            rclpy.spin_once(self.node, timeout_sec=min(left, 0.005))
        if self.stopping and self.now >= self.stop_at and self.running:
            self._cancel()
        if self.running and not self.closing and self.now - self.status_at > SILENT:
            raise Trouble("Die Auftragsverwaltung meldet sich nicht mehr, und ohne sie steht HomeMY. Das Startprofil neu starten.")

    def _until(self, true, seconds):
        end = self.now + seconds
        while not true() and self.now < end:
            self.step()
        return true()

    def _name(self):
        self.number += 1
        return f"l2-tische-{self.node.get_clock().now().nanoseconds}-{self.number}"

    def _send(self, **command):
        self.sends.publish(String(data=json.dumps(command)))

    def _cancel(self):
        self.stop_at = self.now + AGAIN
        self._send(command="cancel", request_id=self._name())

    def _starts(self, leaving):
        self.leaving, self.stopping, self.answer, self.asked = leaving, False, None, self._name()       # erst merken, dann senden
        self._send(**self.order, request_id=self.asked)
        if not self._until(lambda: self.answer, ANSWERS):
            self.stop()                                         # vielleicht ging nur die Antwort verloren
            return "die Auftragsverwaltung antwortet nicht"
        return "" if self.answer["ok"] else ORDERS.get(self.answer["start_block_reason"], self.answer["message"])

    def go(self, place, start, height, arm):
        (x, y), (at_x, at_y), yaw = place, beside(start, AXLE), start[2]          # die Navigation zielt mit der Mitte zwischen den Rädern
        # Der Auftrag muss einen Raum mit Fahrziel nennen, der steht dann in der App. Wohin er fährt, sagt aber der Startplatz.
        room = min(self.rooms, key=lambda one: math.dist((one["navigation_goal"]["x"], one["navigation_goal"]["y"]), (at_x, at_y)))
        self.order = dict(command="go_to_table", room_id=room["id"], table={"x": x, "y": y, **({"z": height} if height else {})},
                          start={"x": at_x, "y": at_y, "yaw": yaw}, arm=arm)
        return self._starts(False)

    def leave(self):
        return self._starts(True)

    def rooms_to_go(self):
        return [room["name"] for room in self.rooms]

    def visit(self, room):
        self.order = dict(command="go_to_room", room_id=next(one["id"] for one in self.rooms if one["name"] == room))
        return self._starts(False)

    def watch(self, on):
        self.space = "", 0.0, 0.0
        for subscription in self.watching:
            self.node.destroy_subscription(subscription)
        hear = self.node.create_subscription
        self.watching = [hear(String, "l2/table_space/state", lambda m: setattr(self, "space", (m.data, *self.space[1:])), 5),
                         hear(PolygonStamped, "l2/table_space", self._on_space, 5)] if on else []

    def stop(self):
        self.stopping = True
        self._cancel()

    def ready(self):
        """Wartet, bis alle da sind, oder sagt, wer fehlt."""
        if not self._until(lambda: self.now - self.status_at < STATUS_OLD and self.sends.get_subscription_count(), FOUND_WITHIN):
            raise Trouble("Die Auftragsverwaltung meldet sich nicht. Läuft das Startprofil?")
        if not self._until(lambda: self.speaks, FOUND_WITHIN):
            raise Trouble("Der L2 fährt nicht mit. Das Startprofil mit use_l2:=true neu starten, dann noch einmal.")
        if self._until(lambda: self.motors, FOUND_WITHIN) and self.motors.get("dry_run", True):
            raise Trouble(LOCKED)

    def close(self):
        """Wer hier aufhört, während der Roboter fährt, hält ihn an, auch wenn die Antwort auf den Auftrag noch unterwegs ist."""
        if self.running or self.asked and self.answer is None:
            self.closing = True
            self.stop()
            if not self._until(lambda: not self.running and self.answer, ENDS):
                print("FEHLER  Der Auftrag läuft vielleicht noch. Jetzt den Not-Halt drücken!", flush=True)
        self.listener.unregister()
        self.node.destroy_node()


def run(path, only=(), times=None, anew=False, arm="links", person=None, before=faults.LOCAL):
    """Führt durch die Anfahrten. Gibt 0 zurück, wenn alles, was dran war, bestanden ist."""
    if person is None and not sys.stdin.isatty():
        print("Geht nicht: Ohne einen Menschen am Bildschirm, der „ja“ sagt und anhalten kann, fährt hier nichts.")
        return 1
    try:
        boxes = load_body(os.environ.get("ROBOTERARM_KOERPER", "")).boxes
    except (OSError, ValueError) as error:
        print(f"Geht nicht: {error}")
        return 1
    person, entries, results, guide = person or Person(), load(path), [], None
    plan = [visit for visit in VISITS if any(word.lower() in visit.name.lower() for word in only)] if only else VISITS if anew else missing(entries)
    if not plan:
        person.tell("Nichts zu tun: Diese Anfahrten sind schon bestanden. Mit --neu beginnt alles von vorn.")
        return 0
    person.tell(INTRO)
    left = len(stops.missing(entries))
    for text in not_yet(before, path) + [f"In Stufe D4 fehlen noch {left} Reihen auf Hindernisse zu."] * bool(left):
        person.tell(f"ACHTUNG  {text}")
    with at_work(Ordered, (), person) as robot:
        robot.ready()
        guide = Guide(robot, person, boxes, arm)
        for visit in plan:
            result = guide.run(replace(visit, times=times if times and visit.times > 1 else visit.times))
            results.append(result)
            if result is None:
                continue
            save(result, path)
            for good, text in result.lines:
                person.tell({True: "ok      ", False: "FEHLER  ", None: "        "}[good] + text)
            if guide.touched:
                raise Trouble("Nicht weitermachen und melden.")
        try:
            guide.leave()
        except Skipped:
            pass
    if guide and guide.near:
        person.tell("\nHomeMY steht noch an der Kante. Nicht drehen: Der nächste Auftrag fährt zuerst gerade zurück.")
    person.tell("\nBericht: python3 -m homemy_l2 fahrt bericht")
    return 0 if len(results) == len(plan) and all(result is not None and result.good for result in results) else 1
