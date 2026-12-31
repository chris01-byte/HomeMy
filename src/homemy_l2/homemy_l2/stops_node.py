"""Stufe D4, der Teil mit ROS. Was ein Halt ist und wie er beurteilt wird: stops.py."""

import json
import math
import time
from dataclasses import replace

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rcl_interfaces.srv import GetParameters, SetParameters
from rclpy.parameter import Parameter, parameter_value_to_python
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import Joy
from std_msgs.msg import String
from std_srvs.srv import Trigger

from . import faults
from .drive import COMMAND
from .faults import Person, Trouble
from .faults_node import OURS, Robot, agrees, at_work
from .filter_node import measured_at
from .measure import load, save
from .stops import APPROACHES, STOPS, Course, Listener, Track, braking_result, cm, missing, number

try:
    from homemy_bringup.robot_check import GATE         # die Gründe der Bewegungsfreigabe in Worten
except ImportError:
    GATE = {}

FOUND_WITHIN = 10.0             # s, die der Antrieb Zeit hat, sich zu melden
PAD_SILENT = 0.25               # s ohne ein Wort vom Controller, dann hält der Roboter an; joy_node wiederholt 20-mal je Sekunde
SILENT_WHEELS = 2.0             # s, dann ist die Software des Roboters weg
LET_GO_WITHIN = 60.0            # s, die ein Mensch Zeit hat, das Steuerkreuz am Ende loszulassen
LET_GO_FOR = 0.3                # s, die es losgelassen bleiben muss; von vorn nach hinten rollt der Daumen kürzer über die Mitte
LOCKED = "Der Antrieb ist gesperrt und rechnet nur. Zuerst Abschnitt 7 der Anleitung für den ersten Start."

BRAKE = """Stufe D4, Teil 1: die Bremse messen

HomeMY fährt hier nur, wenn du ihn mit dem Controller fährst. Dieses Programm hört nur zu.
Vorher:
  1. Der Antrieb ist abgenommen und geeicht, Abschnitt 7 der Anleitung für den ersten Start.
  2. Das Startprofil läuft, und in der App ist „Von Hand fahren“ an.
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
            raise Trouble(LOCKED)


def brake(path, stops=STOPS, person=None, before=faults.LOCAL):
    """Hört so vielen Halten zu und urteilt. Gibt 0 zurück, wenn der Antrieb bremst wie angenommen. before: Ergebnisse von D3."""
    person = person or Person()
    person.tell(BRAKE)
    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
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


DRIVES = """Stufe D4, Teil 2: auf Hindernisse zu

Du fährst mit dem Steuerkreuz und lässt es nicht los: HomeMY muss von selbst anhalten. Lässt du los, steht er sofort.
Vorher:
  1. Die Stufe D3 und Teil 1 sind bestanden.
  2. Das Startprofil läuft ohne use_l2:=true, und in der App ist „Von Hand fahren“ an. Den L2 startet dieses Programm selbst dazu.
  3. Jemand hat die Hand am Not-Halt. Die Arme hängen.
  4. Bereit liegen: ein weicher Karton, Schaumstoff für die Kanten, ein Zollstock.
Vorwärts bremst der Schutz, rückwärts und beim Drehen schützt nichts, wie sonst auch von Hand.
„s“ und Enter überspringt ein Hindernis, Strg+C hört auf. Fertiges bleibt gespeichert.
"""


class Driven(Robot, Track):
    """Der Roboter, den der Mensch fährt. Seine Software läuft schon. Dieses Programm startet nur den L2 dazu und setzt ihn zwischen
    das Steuerkreuz und die Bewegungsfreigabe. Endet es, kommt von hier kein Befehl mehr, und der Roboter steht."""

    BY_HAND = "/homemy/cmd_vel/teleop"          # Fahrbefehle von Hand, an die Bewegungsfreigabe
    CONTROLLER = "/teleop_twist_joy_node"       # macht sonst aus dem Steuerkreuz den Fahrbefehl
    # So schweigt es: Es verlangt eine zweite Taste, und die gibt es nicht. Mit dem ersten Wert allein führe der Roboter mit L1 und mit R1,
    # der Taste für schnelles Fahren, am Schutz vorbei (Fund der Simulations-Sitzung, 27.12.2026).
    QUIET = {"require_enable_button": True, "enable_button": 99, "enable_turbo_button": -1}

    def __init__(self, more=()):
        super().__init__(more)
        self.placed, self.wish = False, 0.0     # die Räder melden sich selbst; vorwärts geht es erst mit path()
        self.to_gate = self.node.create_publisher(Twist, self.BY_HAND, 1)
        self.reads = self.node.create_client(GetParameters, self.CONTROLLER + "/get_parameters")
        self.writes = self.node.create_client(SetParameters, self.CONTROLLER + "/set_parameters")
        self.pressed, self.back, self.turns, self.pad_at = False, False, 0.0, -math.inf
        self.let_go, self.held_at = False, -math.inf        # let_go: Der Controller hat gesagt, dass niemand drückt. Stille sagt das nicht
        self.pad, self.straight, self.next_word = None, False, 0.0      # pad: Achsen und Tempi des Steuerkreuzes, sobald es übernommen ist
        self.opening, self.answer, self.ask_at, self.ending = False, None, 0.0, False
        self.speed, self.wheels_at, self.motors, self.gate = 0.0, -math.inf, {}, {}
        hear, last = self.node.create_subscription, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        hear(Joy, "/joy", self._joy, 10)
        hear(Odometry, "/odom", self._rolls, qos_profile_sensor_data)
        hear(String, "/homemy/drivebase/state_json", lambda m: setattr(self, "motors", json.loads(m.data)), 10)
        hear(String, "/homemy/motion_gate/status_json", lambda m: setattr(self, "gate", json.loads(m.data)), last)

    # ---- hören -----------------------------------------------------------------------------------------------------

    def _rolls(self, msg):
        self.speed, self.wheels_at = msg.twist.twist.linear.x, self.now

    def _joy(self, msg):
        if self.pad is None:
            return
        ahead, turns, self.pad_at = msg.axes[self.pad["axis_linear.x"]], msg.axes[self.pad["axis_angular.yaw"]], self.now
        held = max(abs(ahead), abs(turns)) > 0.5
        if held and not (self.let_go or self.pressed or self.back or self.turns):
            return                              # gedrückt seit vor einer Pause, oder seit vor diesem Programm: Erst loslassen
        self.let_go, self.held_at = not held, self.now if held else self.held_at
        if ahead > 0.5 and not self.pressed:                    # Jeder neue Druck gibt frei, aber erst, wenn der L2 läuft. Wer vorher
            self.opening, self.answer = self.wish > 0.0, None   # schon drückt, muss noch einmal drücken: Sonst führe er unerwartet los
        self.opening = self.opening and ahead > 0.5
        self.pressed, self.back, self.turns = ahead > 0.5, ahead < -0.5, turns if abs(turns) > 0.5 else 0.0
        self._pass_on()

    def _output(self, msg):
        super()._output(msg)
        self._pass_on()

    def said(self):
        shut = [reason for reason in self.gate.get("reasons", ()) if reason != "command_stale"]     # das hieße nur: Niemand drückt
        return [GATE.get(reason, reason) for reason in shut] or super().said()

    # ---- tun -------------------------------------------------------------------------------------------------------

    def path(self, speed, gently, straight):
        self._only_one()
        self.wish, self.itself, self.straight = speed, gently, straight

    def _only_one(self):
        """Außer diesem Programm darf nur das für den Controller Befehle von Hand geben, und das ist still. Ein zweites führe den Roboter
        am Schutz vorbei, und auch das erste, wenn es abgestürzt und mit seinen eigenen Werten wieder da ist. Geprüft wird vor jeder Fahrt.
        Käme es mitten in einer zurück, hielte ihn wie immer von Hand nur das Loslassen an."""
        def others():                           # nach Namen: Ein abgestürztes steht noch bis zu 20 s in der Liste, sein Nachfolger auch
            found = {info.node_name for info in self.node.get_publishers_info_by_topic(self.BY_HAND)}
            return found - {self.CONTROLLER.strip("/"), self.node.get_name()}
        if not self._until(lambda: not others(), 2.0):
            raise Trouble(f"Noch ein Programm gibt Fahrbefehle von Hand ({', '.join(others())}). Das Startprofil neu starten, dann noch einmal.")
        if self.pad is not None and self._values(self.QUIET) != self.QUIET and not self._controller(self.QUIET):
            raise Trouble("Das Steuerkreuz lässt sich nicht übernehmen.")

    def _pass_on(self):
        """Was das Steuerkreuz jetzt bedeutet, an die Bewegungsfreigabe: vorwärts nur, was der Schutz durchlässt."""
        if self.pad is None:
            return
        command = Twist()
        if self.pressed:
            command.linear.x = self.output if self.asked else 0.0
        elif self.back:
            command.linear.x = -self.pad["scale_linear.x"]
        if not self.straight:
            command.angular.z = self.turns * self.pad["scale_angular.yaw"]
        self.to_gate.publish(Twist() if self.ending else command)

    def _open(self):
        """Den Riegel freigeben, ohne darauf zu warten. Er nimmt es erst an, wenn eine halbe Sekunde lang niemand fahren wollte."""
        if self.states.get("stop_latch", "").startswith("open") or self.answer and self.answer.done() and self.answer.result().success:
            self.opening, self.answer = False, None
        elif self.now >= self.ask_at:
            self.ask_at, self.answer = self.now + 0.2, self.opener.call_async(Trigger.Request())

    def step(self):
        if self.now - self.pad_at > PAD_SILENT:
            self.pressed, self.back, self.turns, self.let_go, self.opening = False, False, 0.0, False, False
        if self.pad is not None and not self.ending and self.now - self.wheels_at > SILENT_WHEELS:
            raise Trouble("Die Räder melden sich nicht mehr. Läuft das Startprofil noch?")
        if self.pressed and self.opening:
            self._open()
        self.asked = self.pressed and not self.opening and not self.ending
        super().step()
        if self.now >= self.next_word:
            self.next_word = self.now + COMMAND
            self._pass_on()

    def _settings(self, client, request):
        for _ in range(10):                     # nach einem Absturz geht die erste Frage an den, der nicht mehr da ist
            answer = client.call_async(request)
            if self._until(answer.done, 1.0):
                return answer.result()
            client.remove_pending_request(answer)
        raise Trouble("Das Programm für den Controller antwortet nicht. Läuft das Startprofil?")

    def _values(self, names):
        found = self._settings(self.reads, GetParameters.Request(names=list(names)))
        return dict(zip(names, map(parameter_value_to_python, found.values)))

    def _controller(self, values):
        wish = [Parameter(name, value=value).to_parameter_msg() for name, value in values.items()]
        return all(result.successful for result in self._settings(self.writes, SetParameters.Request(parameters=wish)).results)

    def alone(self):
        """Der L2 darf noch nicht laufen, alles andere muss, und das Steuerkreuz gehört ab jetzt diesem Programm."""
        self._until(lambda: False, 2.0)
        if set(self.node.get_node_names()) & set(OURS):
            raise Trouble("Der L2 läuft schon mit. Das Startprofil ohne use_l2:=true neu starten, dann noch einmal.")
        if not self._until(lambda: self.motors and self.gate and self.now - self.wheels_at < 0.5, FOUND_WITHIN):
            raise Trouble("Antrieb oder Bewegungsfreigabe melden sich nicht. Läuft das Startprofil?")
        if self.motors.get("dry_run", True):
            raise Trouble(LOCKED)
        if self.gate.get("mode") != "mapping":
            raise Trouble("„Von Hand fahren“ ist aus. In der App einschalten, dann noch einmal.")
        found = self._values(["axis_linear.x", "axis_angular.yaw", "scale_linear.x", "scale_angular.yaw", *self.QUIET])
        if self.QUIET.items() <= found.items():
            raise Trouble("Das Steuerkreuz ist noch vom letzten Mal stumm. Das Startprofil neu starten, dann noch einmal.")
        self.pad = found                # zuerst merken, dann übernehmen: So gibt es close() auch nach einem Strg+C dazwischen zurück
        self._only_one()

    def stop(self):
        super().stop()
        self.placed = False

    def close(self):
        """Das Steuerkreuz zurückgeben, aber erst losgelassen: Sonst führe der Roboter sofort ohne Schutz weiter."""
        if self.pad is not None:
            self.ending, given = True, False
            self._pass_on()
            def free():
                return self.let_go and self.now - self.held_at > LET_GO_FOR
            if not self._until(free, 0.5):
                print("\a  >>>   Lass das Steuerkreuz los. Der Controller muss dabei an sein.", flush=True)
            if self._until(free, LET_GO_WITHIN):
                try:
                    given = self._controller({name: self.pad[name] for name in self.QUIET})
                except Trouble:
                    pass
            if not given:
                print("FEHLER  Das Steuerkreuz reagiert jetzt nicht mehr. Das Startprofil neu starten.", flush=True)
        super().close()


def not_yet(before, own):
    """Was vor dieser Fahrt noch fehlt: Fälle der Stufe D3 und die Bremse."""
    entries = load(before)
    left = [name for half in faults.HALVES for name in faults.missing(entries, half)]
    said = [f"In Stufe D3 fehlen noch {len(left)} Fälle, zum Beispiel „{left[0]}“."] if left else []
    return said + ["Die Bremse ist noch nicht gemessen, das ist Teil 1."] * all(entry["was"] != "bremse" for entry in load(own))


def obstacles(path, only=(), times=None, anew=False, sure=False, more=(), person=None, before=faults.LOCAL):
    """Führt durch die Fahrten auf Hindernisse zu. Gibt 0 zurück, wenn alles, was dran war, bestanden ist."""
    person = person or Person()
    plan = ([approach for approach in APPROACHES if any(word.lower() in approach.name.lower() for word in only)] if only
            else APPROACHES if anew else missing(load(path)))
    if not plan:
        person.tell("Nichts zu tun: Diese Fahrten sind schon bestanden. Mit --neu beginnt alles von vorn.")
        return 0
    person.tell(DRIVES)
    for text in not_yet(before, path):
        person.tell(f"ACHTUNG  {text}")
    if not sure and not agrees(person, "Ist das alles so, und darf HomeMY fahren? (ja)"):
        return 1
    results, passed = [], False
    with at_work(Driven, more, person) as robot:
        robot.alone()
        person.tell("Ich starte die Programme des L2, das dauert einen Moment.")
        robot.start(False)
        course = Course(robot, person)
        for approach in plan:
            result = course.run(replace(approach, times=times or approach.times))
            results.append(result)
            if result is None:
                continue
            save(result, path)
            [(good, text)] = result.lines
            person.tell(("ok      " if good else "FEHLER  ") + text)
            if "abstand" not in result.values:
                raise Trouble("Der Schutz hat nicht angehalten. Nicht weitermachen und melden.")
        passed = all(result is not None and result.good for result in results)
    person.tell("\nBericht: python3 -m homemy_l2 fahrt bericht")
    return 0 if passed else 1
