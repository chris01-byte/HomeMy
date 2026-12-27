"""Stufe D4, der Teil mit ROS. Was ein Halt ist und wie er beurteilt wird: stops.py."""

import json
import math
import time

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from std_msgs.msg import String

from . import faults
from .faults import Person, Trouble
from .filter_node import measured_at
from .measure import load, save
from .stops import STOPS, Listener, braking_result, cm, number

FOUND_WITHIN = 10.0             # s, die der Antrieb Zeit hat, sich zu melden

BRAKE = """Stufe D4, Teil 1: die Bremse messen

HomeMY fährt hier nur, wenn du ihn mit dem Controller fährst. Dieses Programm hört nur zu.
Vorher:
  1. Der Antrieb ist abgenommen und geeicht, Abschnitt 7 der Anleitung für den ersten Start.
  2. Das Startprofil läuft, der Kartiermodus ist an.
  3. Vor ihm sind 3 m frei. Von Hand schützt ihn nichts vor Zusammenstößen. Jemand hat die Hand am Not-Halt.
Fahr geradeaus, mindestens 2 Sekunden lang, und lass dann los. Strg+C hört auf.
"""


class Ears:
    """Hört, was der Antrieb befohlen bekommt und was die Räder melden."""

    def __init__(self):
        self.node, self.listener, self.found = rclpy.create_node("l2_fahrt"), Listener(), []
        self.drive, self.wheels_at, self.own = {}, -math.inf, False
        hear = self.node.create_subscription
        hear(Twist, "/cmd_vel", self._command, 10)
        # Mischt ein Programm den Lagesensor dazu, melden sich die Räder allein unter dem zweiten Namen.
        hear(Odometry, "/odom", lambda m: self._wheels(m, False), qos_profile_sensor_data)
        hear(Odometry, "/wheel/odom", lambda m: self._wheels(m, True), qos_profile_sensor_data)
        hear(String, "/homemy/drivebase/state_json", self._state, 10)

    def _command(self, msg):
        halt = self.listener.on_command(time.monotonic(), msg.linear.x, msg.angular.z)
        self.found += [halt] if halt else []

    def _wheels(self, msg, own):
        if own and not self.own:
            self.own, self.listener = True, Listener()
        if own == self.own:
            self.wheels_at, p, q = time.monotonic(), msg.pose.pose.position, msg.pose.pose.orientation
            self.listener.on_wheels(measured_at(msg.header), p.x, p.y, 2 * math.atan2(q.z, q.w))

    def _state(self, msg):
        self.drive = json.loads(msg.data)

    def until(self, true, seconds=math.inf):
        end = time.monotonic() + seconds
        while not true() and time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=0.05)
        return true()

    def ready(self):
        """Fährt hier überhaupt etwas? Im Trockenlauf meldet der Antrieb nur, was befohlen war."""
        if not self.until(lambda: self.drive and time.monotonic() - self.wheels_at < 0.5, FOUND_WITHIN):
            raise Trouble("Der Antrieb meldet sich nicht. Läuft das Startprofil?")
        if self.drive.get("dry_run", True):
            raise Trouble("Der Antrieb ist gesperrt und rechnet nur. Zuerst Abschnitt 7 der Anleitung für den ersten Start.")


def brake(path, stops=STOPS, person=None, before=faults.LOCAL):
    """Hört so vielen Halten zu und urteilt. Gibt 0 zurück, wenn der Antrieb bremst wie angenommen. before: Ergebnisse von D3."""
    person = person or Person()
    person.tell(BRAKE)
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    ears, halts = Ears(), []
    try:
        ears.ready()
        person.tell(f"Los geht es: {stops} Halte.")
        while len(halts) < stops:
            ears.until(lambda: ears.found)
            halt = ears.found.pop(0)
            if isinstance(halt, str):
                person.tell(f"        zählt nicht: {halt}")
                continue
            halts.append(halt)
            person.tell(f"  {len(halts)} von {stops}: {number(halt.speed)} m/s, steht nach {cm(halt.way)} cm")
    except Trouble as trouble:
        person.tell(f"FEHLER  {trouble}")
        return 1
    except KeyboardInterrupt:
        person.tell("\nAbgebrochen, nichts gespeichert.")
        return 1
    finally:
        ears.node.destroy_node()
        rclpy.shutdown()
    result = braking_result(halts, faults.slowest(load(before)))
    for good, text in result.lines:
        person.tell({True: "ok      ", False: "FEHLER  ", None: "        "}[good] + text)
    save(result, path)
    person.tell(f"Kennzahlen gespeichert in {path}.")
    return 0 if result.good else 1
