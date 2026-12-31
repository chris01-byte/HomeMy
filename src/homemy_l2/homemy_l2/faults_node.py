"""Stufe D3, der Teil mit ROS: startet die Programme des L2, spielt Räder und Fahrbefehl und hört zu. Fälle und Urteil: faults.py.

Es läuft kein Programm, das die Motoren kennt. cmd_vel_protected, was sonst zum Antrieb ginge, hört hier nur dieses Programm.
"""

import math
import os
import signal
import subprocess
import sys
import tempfile
import time
from collections import deque
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import rclpy
import yaml
from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import TransformStamped, Twist
from lifecycle_msgs.srv import GetState
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import PointCloud2
from std_msgs.msg import String
from std_srvs.srv import Trigger
from tf2_ros import TransformBroadcaster

from .drive import COMMAND, ODOMETRY
from .faults import CASES, HALVES, SPEED, START, WARM, Bench, Person, Trouble, World, missing, wanted
from .filter_node import measured_at, read_cloud
from .measure import load, save
from .zones import FRONT, MIN_POINTS, SIDE, SPEEDS, stopping_distance

PROBE = 0.0005                  # m/s, so wenig, dass weder Riegel noch Motoren es für Fahren halten
QUICK, QUICK_WITHIN = 8, 0.8    # so viele Proben lässt er in so vielen s durch: Er hat Messungen und hört die Räder
SILENT = 0.3                    # s ohne ein Wort vom Riegel; so lange wartet auch die Bewegungsfreigabe, dann steht der Roboter
OURS = ("l2_driver", "l2_filter", "table_edge", "speed_governor", "collision_monitor", "stop_latch")
DRIVING = ("motion_gate", "drivebase", "velocity_smoother")
LOCAL_VALUES = "~/.config/homemy/robot_local.yaml"
# Der Aufpasser: Endet dieses Programm, auch hart, schließt sich seine Leitung, und er beendet alle Programme des L2 zugleich. Ein Signal
# nur an ros2 launch ließ sie weiterlaufen: Es wartet dann darauf, dass sie selbst eines bekommen (Test, 27.12.2026).
GUARD = """
import os, signal, sys, time
signal.signal(signal.SIGINT, signal.SIG_IGN)
sys.stdin.read()
for how in (signal.SIGINT, signal.SIGKILL):
    try:
        os.killpg(int(sys.argv[1]), how)
    except ProcessLookupError:
        break
    time.sleep(10)
"""
ZONE = stopping_distance(next(speed for speed in SPEEDS if speed >= SPEED))      # m vor dem Sockel, so weit reicht die Schutzzone

INTRO = """Stufe D3: Fehler erzwingen

Es laufen nur die Programme des L2, und nichts bewegt sich: Der Fahrbefehl ist eine Nachricht, die hier endet.
Vorher:
  1. Fahr- und Armmotoren sind stromlos.
  2. Der L2 läuft, das Kabel steckt.
  3. Vor dem Roboter sind 2 m frei. Du stehst daneben, nicht davor.
Es piept, wenn du etwas tun sollst. „s“ und Enter überspringt einen Fall, Strg+C hört auf. Fertiges bleibt gespeichert.
"""


def _hears_ctrl_c():
    signal.signal(signal.SIGINT, signal.SIG_DFL)            # im Hintergrund gestartet, wäre es sonst taub dafür


class CtrlC:
    """Strg+C und was dasselbe heißt, zum Beispiel ein geschlossenes Fenster. Es bricht sofort ab, nur nicht mitten in rclpy.

    Dort blieb der Executor danach gesperrt. Das Programm kam nicht mehr dazu, das Steuerkreuz bis zum Loslassen stumm zu halten, und der
    Roboter wäre unter dem Daumen ohne Schutz weitergefahren (GitHub, 29.12.2026).
    """

    def __init__(self):
        self.listening = self.asked = False

    def __call__(self, *_):
        if not self.listening:
            raise KeyboardInterrupt
        self.asked = True

    def spin_once(self, node, seconds):
        self.listening = True
        try:
            rclpy.spin_once(node, timeout_sec=seconds)
        finally:
            self.listening = False
        if self.asked:
            self.asked = False
            raise KeyboardInterrupt


ctrl_c = CtrlC()


def children(pid):
    """Alle Nachkommen eines Prozesses: {Pid: Befehlszeile}"""
    parents = {}
    for folder in Path("/proc").iterdir():
        try:
            if folder.name.isdigit():
                parents[int(folder.name)] = int((folder / "stat").read_text().rpartition(")")[2].split()[1])
        except (OSError, IndexError, ValueError):       # gerade zu Ende gegangen
            continue
    found, new = {}, {pid}
    while new := {child for child, parent in parents.items() if parent in new}:
        for child in new:
            try:
                found[child] = Path(f"/proc/{child}/cmdline").read_bytes().decode(errors="replace").split("\0")
            except OSError:
                continue
    return found


def ahead(points):
    """m vor dem Sockel bis zum nächsten Hindernis auf dem Weg; ein Punkt allein kann Rauschen sein."""
    way = np.maximum(points[(points[:, 0] > FRONT - 0.08) & (np.abs(points[:, 1]) < SIDE), 0] - FRONT, 0.0)
    return float(np.partition(way, MIN_POINTS - 1)[MIN_POINTS - 1]) if len(way) >= MIN_POINTS else math.inf


def own_values(itself, path=LOCAL_VALUES):
    """Die örtliche Datei des Roboters, nur mit einem anderen Wert dafür, wer nach einem Halt freigibt."""
    path = Path(path).expanduser()
    values = (yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None) or {}
    delivered = yaml.safe_load((Path(get_package_share_directory("homemy_l2")) / "config" / "nav2_l2.yaml").read_text())
    after = delivered["stop_latch"]["ros__parameters"]["self_release_after"]
    values.setdefault("stop_latch", {}).setdefault("ros__parameters", {})["self_release_after"] = float(after) if itself else 0.0
    return values


class Robot(World):
    """Die echten Programme des L2. more: weitere Angaben für l2.launch.py."""

    def __init__(self, more=()):
        self.more, self.launch, self.guard, self.files = tuple(more), None, None, Path(tempfile.mkdtemp(prefix="l2_fehler_"))
        self.log = self.files / "protokoll.txt"
        self.node = rclpy.create_node("l2_pruefung")
        self.commands = [self.node.create_publisher(Twist, name, 1) for name in ("cmd_vel_limited", "cmd_vel_smoothed")]
        self.itself, self.wish = False, SPEED       # itself: der ganze Weg, sonst am Tempobegrenzer vorbei; wish: m/s
        self.place, self.placed = TransformBroadcaster(self.node), True         # Ersatz: Ohne Lage der Räder hält der Schutz immer an
        self.opener = self.node.create_client(Trigger, "stop_latch/release")
        self.monitor, self.monitor_says = self.node.create_client(GetState, "collision_monitor/get_state"), None
        self.asked, self.next_command, self.next_place, self.heard, self.heard_at = False, 0.0, 0.0, 0.0, -math.inf
        self.lines, self.states, self.answers = [], {}, deque(maxlen=QUICK)
        hear = self.node.create_subscription
        hear(Twist, "cmd_vel_monitored", lambda m: self.answers.append(self.now) if m.linear.x > 0.0 else self.answers.clear(), 10)
        hear(Twist, "cmd_vel_protected", self._output, 10)
        hear(String, "stop_latch/state", lambda m: self._say("stop_latch", m.data),
             QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        hear(DiagnosticArray, "/diagnostics", self._diagnostics, 20)
        hear(PointCloud2, "l2/points", self._cloud, 5, raw=True)        # nur, dass sie kommt
        hear(PointCloud2, "l2/obstacles_near", self._obstacles, 5)

    # ---- hören -----------------------------------------------------------------------------------------------------

    def _output(self, msg):
        if self.heard and not msg.linear.x:
            self.stood_at = time.monotonic()
        self.heard, self.heard_at = msg.linear.x, time.monotonic()

    def _obstacles(self, msg):
        self.nearest = ahead(read_cloud(msg)[0])
        if self.met_at is None and self.nearest < ZONE:
            self.met_at = measured_at(msg.header)

    def _cloud(self, _):
        self.cloud_at = time.monotonic()

    def _say(self, who, line):
        if self.states.get(who) != line:
            self.states[who] = line
            self.lines.append(line)

    def _diagnostics(self, msg):
        for status in msg.status:
            who = status.name.partition(":")[0]
            if who in ("l2_driver", "l2_filter"):
                values = {pair.key: pair.value for pair in status.values}
                self._say(who, f"{values.get('state')}: {status.message}")
                self.states[who + " usable"] = values.get("usable") == "true"

    @property
    def now(self):
        return time.monotonic()

    @property
    def output(self):
        return self.heard if self.now - self.heard_at < SILENT else 0.0

    @property
    def healthy(self):
        return all(self.states.get(f"{who} usable") for who in ("l2_driver", "l2_filter"))

    def said(self):
        return (*self.lines, *(line for who, line in self.states.items() if not who.endswith("usable")))

    def listen(self):
        self.lines, self.met_at = [], None

    # ---- tun -------------------------------------------------------------------------------------------------------

    def step(self):
        end = self.now + 0.02
        while (left := end - self.now) > 0:
            if self.placed and self.now >= self.next_place:
                self.next_place = max(self.next_place + ODOMETRY, self.now)     # so selten wie am Roboter: Der Wächter wartet darauf
                t = TransformStamped(child_frame_id="base_footprint")
                t.header.frame_id, t.header.stamp, t.transform.rotation.w = "odom", self.node.get_clock().now().to_msg(), 1.0
                self.place.sendTransform(t)
            if self.asked and self.now >= self.next_command:
                self.next_command = max(self.next_command + COMMAND, self.now)
                command = Twist()
                command.linear.x = self.wish
                self.commands[self.itself].publish(command)
            ctrl_c.spin_once(self.node, min(left, 0.005))

    def _until(self, true, seconds):
        end = self.now + seconds
        while not true() and self.now < end:
            self.step()
        return true()

    def drive(self, on):
        self.asked = on

    def wheels(self, on):
        self.placed = on

    def release(self):
        answer = self.opener.call_async(Trigger.Request())
        if not self._until(answer.done, 2.0):
            self.opener.remove_pending_request(answer)
            return False, "der Riegel antwortet nicht"
        return answer.result().success, answer.result().message

    def _programs(self, name):
        return [pid for pid, line in children(self.launch.pid).items() if any(Path(part).name == name for part in line[:2])]

    def runs(self, program):
        return bool(self._programs(program))

    def kill(self, program):
        pids = self._programs(program)
        for pid in pids:
            os.kill(pid, signal.SIGKILL)
        return bool(pids)

    def alone(self):
        """Läuft schon etwas vom Roboter, wäre nicht klar, wer hier fährt und wer hält."""
        self._until(lambda: False, 2.0)
        found = sorted({name for name in self.node.get_node_names() if name in OURS + DRIVING})
        if found:
            raise Trouble(f"Es läuft schon Software des Roboters ({', '.join(found)}). Erst beenden, dann noch einmal.")

    def _monitor_works(self):
        """Nav2 fährt den Kollisionswächter erst nach den anderen hoch. Bis dahin hielte der Riegel ihn für ausgefallen."""
        if self.monitor_says is None or self.monitor_says.done() and self.monitor_says.result().current_state.label != "active":
            self.monitor_says = self.monitor.call_async(GetState.Request()) if self.monitor.service_is_ready() else None
        return self.monitor_says is not None and self.monitor_says.done()

    def _monitor_answers(self):
        """Lässt er schon etwas durch? Neben dreißig laufenden Programmen dauert es einige Sekunden, bis er die Lage der Räder findet, und
        bis dahin hielte der erste Fahrbefehl gleich wieder an (Generalprobe, 27.12.2026)."""
        if self.now >= self.next_command:
            self.next_command = self.now + COMMAND
            command = Twist()
            command.linear.x = PROBE
            self.commands[0].publish(command)
        return len(self.answers) == QUICK and self.now - self.answers[0] < QUICK_WITHIN

    def start(self, itself):
        self.stop()
        self.itself = itself
        values = self.files / "werte.yaml"
        values.write_text(yaml.safe_dump(own_values(itself)), encoding="utf-8")
        with self.log.open("a") as log:
            self.launch = subprocess.Popen(["ros2", "launch", "homemy_l2", "l2.launch.py", "protection:=true", "table_approach:=false",
                                            f"l2_params_file:={values}", *self.more], stdout=log, stderr=log, start_new_session=True,
                                           preexec_fn=_hears_ctrl_c)
        self.guard = subprocess.Popen([sys.executable, "-c", GUARD, str(self.launch.pid)], stdin=subprocess.PIPE, start_new_session=True)
        ready = self._until(lambda: self.opener.service_is_ready() and self.healthy and self.now - self.cloud_at < 0.5 and self._monitor_works()
                            or self.launch.poll() is not None, WARM)
        if not ready or self.launch.poll() is not None:
            raise Trouble("Die Programme des L2 kommen nicht in Gang. Zuerst „python3 -m homemy_l2 pruefen“ ausführen.")
        self._until(self._monitor_answers, 20.0)
        if self.node.count_subscribers("cmd_vel_protected") > 1:
            raise Trouble("Noch jemand hört auf den Fahrbefehl. Die Software des Roboters beenden, dann noch einmal.")

    def stop(self):
        self.asked, self.placed, self.states, self.lines = False, True, {}, []
        self.cloud_at, self.nearest, self.monitor_says = -math.inf, math.inf, None
        self.answers.clear()
        if self.launch is None:
            return
        for how, seconds in ((signal.SIGINT, 15), (signal.SIGKILL, 5)):
            try:
                os.killpg(self.launch.pid, how)
                self.launch.wait(seconds)
                break
            except ProcessLookupError:
                break
            except subprocess.TimeoutExpired:
                continue
        self.guard.kill()
        self.guard.communicate()
        self.launch = self.guard = None

    def close(self):
        self.stop()
        self.node.destroy_node()


def chosen(entries, half, only, anew):
    """Die Fälle, die jetzt dran sind: was noch fehlt, oder genau die genannten."""
    if only:
        return [name for name in wanted(half) if any(word.lower() in name.lower() for word in only)]
    return wanted(half) if anew else missing(entries, half)


@contextmanager
def at_work(kind, more, person):
    """Ein Robot, der hinterher sicher aufgeräumt ist, auch nach Strg+C und wenn das Fenster zugeht."""
    # Wie die Programme des L2: Mit dem gemeinsamen Speicher von Fast DDS hört nach einem Absturz manchmal niemand mehr etwas.
    os.environ.setdefault("FASTDDS_BUILTIN_TRANSPORTS", "UDPv4?sockets_size=4MB")
    try:                                # und wie robot.launch.py: Dann melden sich alle jede Sekunde statt alle drei
        shared = Path(get_package_share_directory("homemy_bringup")) / "config" / "fastdds.xml"
        os.environ.setdefault("FASTRTPS_DEFAULT_PROFILES_FILE", str(shared))
    except PackageNotFoundError:
        pass
    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)         # sonst wäre ROS nach Strg+C zu, bevor hier aufgeräumt ist
    # Strg+Z ließe es nur einschlafen: Der Auftrag liefe weiter, und niemand könnte ihn noch mit Enter anhalten.
    before = {number: signal.signal(number, ctrl_c) for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGTSTP, signal.SIGQUIT)}
    robot = kind(more)
    try:
        yield robot
    except Trouble as trouble:
        person.tell(f"FEHLER  {trouble}" + (f"\n        Protokoll: {robot.log}" if robot.log and robot.log.exists() else ""))
    except KeyboardInterrupt:
        person.tell("\nAbgebrochen. Derselbe Befehl macht später dort weiter.")
    finally:
        for number in before:                               # wer noch einmal Strg+C drückt, stört das Aufräumen nicht
            signal.signal(number, signal.SIG_IGN)
        ctrl_c.asked = False
        robot.close()
        rclpy.shutdown()
        for number, handler in before.items():
            signal.signal(number, handler)


def agrees(person, question="Stimmt das alles? (ja)"):
    person.forget()
    person.ask(question)
    while (answer := person.typed()) is None:
        time.sleep(0.05)
    if answer != "ja":
        person.tell("Nichts gestartet.")
    return answer == "ja"


def run(path, halves=(1, 2), only=(), times=None, anew=False, sure=False, more=(), person=None):
    """Führt durch die Stufe D3. Gibt 0 zurück, wenn alles, was dran war, bestanden ist."""
    person, entries = person or Person(), load(path)
    plan = {half: chosen(entries, half, only, anew) for half in halves}
    if not any(plan.values()):
        person.tell("Nichts zu tun: Diese Fälle sind schon bestanden. Mit --neu beginnt alles von vorn.")
        return 0
    person.tell(INTRO)
    if not sure and not agrees(person):
        return 1
    results, passed = [], False

    def keep(result):
        results.append(result)
        if result is not None:
            save(result, path)

    with at_work(Robot, more, person) as robot:
        robot.alone()
        for half, names in plan.items():
            if not names:
                continue
            person.tell(f"\n=== {half}. Hälfte: {HALVES[half]} ===\nIch starte die Programme des L2, das dauert einen Moment.")
            robot.start(half == 2)
            bench = Bench(robot, person)
            if START in names:
                keep(bench.after_start())
            for case in CASES:
                if case.name in names and half in case.halves:
                    keep(bench.run(case, half, times))
        passed = all(result is not None and result.good for result in results)
    person.tell("\nBericht: python3 -m homemy_l2 fehler --bericht")
    return 0 if passed else 1
