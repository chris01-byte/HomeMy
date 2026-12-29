"""Stage D4 with ROS 2, while somebody drives a made-up robot by hand. Part 2 needs Nav2 and the built package."""

import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

rclpy = pytest.importorskip("rclpy")

from ament_index_python.packages import PackageNotFoundError, get_package_prefix
from sensor_msgs.msg import Joy

from homemy_l2 import stops_node
from homemy_l2.faults import HALVES, Person, Trouble, in_words, wanted
from homemy_l2.faults_node import children
from homemy_l2.measure import Result, load, save

DRIVE = '''
import json, sys, time
import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import String
rclpy.init()
node, dry = rclpy.create_node("made_up_drive"), sys.argv[1] == "dry"
command, state = node.create_publisher(Twist, "/cmd_vel", 10), node.create_publisher(String, "/homemy/drivebase/state_json", 10)
wheels = node.create_publisher(Odometry, "/odom", 10)
began, x, v, told = time.monotonic(), 0.0, 0.0, [(0.0, 0.0)]
for tick in range(1500):
    now = time.monotonic() - began
    wanted = 0.2 if now > 1.5 and (now - 1.5) % 2.6 < 1.4 else 0.0         # 1.4 s ahead, 1.2 s rest
    if tick % 5 == 0:
        m = Twist(); m.linear.x = wanted; command.publish(m); told.append((now, wanted))
        state.publish(String(data=json.dumps({"dry_run": dry})))
    follows = next(w for at, w in reversed(told) if at <= now - 0.10 or at == 0.0)
    v += max(-0.008, min(0.008, follows - v))                               # 0.8 m/s^2
    x += v * 0.01
    if tick % 6 == 0:                                                       # 17 times a second, like the real one
        m = Odometry(); m.header.stamp = node.get_clock().now().to_msg(); m.pose.pose.position.x, m.pose.pose.orientation.w = x, 1.0
        wheels.publish(m)
    time.sleep(max(0.0, began + (tick + 1) * 0.01 - time.monotonic()))
'''


class Listener(Person):
    def __init__(self):
        self.told = []

    def tell(self, text):
        print(text)
        self.told.append(text)


@pytest.fixture
def drive(request):
    process = subprocess.Popen([sys.executable, "-c", DRIVE, request.param])
    yield
    process.kill()
    process.wait()


@pytest.mark.parametrize("drive", ["free"], indirect=True)
def test_measures_the_stops_of_a_drive(drive, tmp_path):
    file, person = tmp_path / "drive.jsonl", Listener()
    save(Result("1", "Hand im Weg", None, [(True, "")], {"reaktion": [0.25, 0.40]}), tmp_path / "faults.jsonl")
    assert stops_node.brake(file, 2, person, tmp_path / "faults.jsonl") == 0, person.told
    assert not any("D3 fehlt" in said for said in person.told)
    [entry] = load(file)
    assert entry["was"] == "bremse" and entry["ok"] and len(entry["werte"]["halte"]) == 2
    for speed, way, _, _ in entry["werte"]["halte"]:
        # 0.1 s late, then 0.8 m/s^2: 4.5 cm. The zero command comes every 50 ms, and a busy computer makes both a little uneven.
        assert speed == pytest.approx(0.2, abs=0.02) and way == pytest.approx(0.045, abs=0.012)


@pytest.mark.parametrize("drive", ["dry"], indirect=True)
def test_a_locked_drive_only_repeats_what_it_was_told(drive, tmp_path):
    person = Listener()
    assert stops_node.brake(tmp_path / "drive.jsonl", 2, person) == 1
    assert "rechnet nur" in person.told[-1] and not (tmp_path / "drive.jsonl").exists()


def test_says_when_no_drive_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(stops_node, "FOUND_WITHIN", 1.0)
    person = Listener()
    assert stops_node.brake(tmp_path / "drive.jsonl", 2, person) == 1 and "meldet sich nicht" in person.told[-1]


# ---- part 2: towards an obstacle, with the real programs of the L2 -------------------------------------------------------

class Thumb(Listener):
    """Presses the pad of the made-up robot, half a second after it is told to."""

    def __init__(self, *how):
        super().__init__()
        self.hand = None
        self.port = 21000 + 2 * (os.getpid() % 5000)            # Linux hands out those from 32768 on to anybody (GitHub, 2026-12-27)
        self.robot = subprocess.Popen([sys.executable, str(Path(__file__).with_name("made_up_robot.py")), str(self.port), *how],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, start_new_session=True)
        self.more = ("arms:=false", "sim:=home", f"l2_lidar_port:={self.port}", f"l2_host_port:={self.port + 1}")

    def press(self, pad, after=0.5):
        """What it is told last counts."""
        if self.hand:
            self.hand.cancel()
        self.hand = threading.Timer(after, self.says, [f"{pad}"])
        self.hand.start()

    def tell(self, text):
        super().tell(text)
        if re.match(r" +\d+ von \d+:", text):               # the stop was counted
            self.press(0)

    def call(self, text):
        super().tell(">>> " + text)
        if text.startswith(("Steuerkreuz", "Weit genug", "Loslassen", "Bis zum Hindernis")):
            self.press(1 if text.startswith("Steuerkreuz") else -1 if "rückwärts" in text else 0)

    def ask(self, text):
        super().tell("? " + text)

    def typed(self):
        return "" if self.told[-1].startswith("? ") else None

    def says(self, words):
        self.robot.stdin.write(words + "\n")
        self.robot.stdin.flush()

    def looks(self):
        """How the robot is now, x and v, and the fastest command ahead that it was given since the last look, by whomever."""
        self.says("?")
        return json.loads(self.robot.stdout.readline())

    def drives_by_hand(self):
        """How fast it goes backwards while R1 is held: 0.2 m/s with the program for the controller, 0 while that is quiet."""
        self.says("b5 -1")
        time.sleep(1.0)
        fast = -self.looks()["v"]
        self.says("b-1 0")
        time.sleep(0.6)
        return fast


@pytest.fixture
def thumb(tmp_path, monkeypatch, request):
    pytest.importorskip("nav2_msgs")
    try:
        get_package_prefix("teleop_twist_joy")
    except PackageNotFoundError:
        pytest.skip("needs teleop_twist_joy, the program for the controller")
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))        # there the latch remembers its release
    monkeypatch.setattr(stops_node, "FOUND_WITHIN", 5.0)
    person = Thumb(*request.param)
    yield person
    os.killpg(person.robot.pid, signal.SIGKILL)                 # with the controller's program: that of an earlier test drove along
    person.robot.wait()


@pytest.mark.parametrize("thumb", [()], indirect=True)
def test_the_real_protection_stops_whoever_keeps_pressing(thumb, tmp_path, monkeypatch):
    """And also R1, the button for driving faster: with it the controller's own program drove past the protection. After the first drive,
    with the pad let go, that program crashes and comes back with its own settings. (If it did so while somebody presses, only
    letting go would stop the robot, as always by hand.)"""
    file, crashed = tmp_path / "drive.jsonl", []
    thumb.says("b5")

    def then_it_crashes(result, path):
        save(result, path)
        if not crashed:
            crashed.append(True)
            time.sleep(0.8)
            thumb.says("crash")
            time.sleep(0.5)
    monkeypatch.setattr(stops_node, "save", then_it_crashes)
    assert stops_node.obstacles(file, ("karton",), times=1, sure=True, more=thumb.more, person=thumb) == 0, thumb.told
    assert crashed and thumb.looks()["fastest"] == pytest.approx(0.12, abs=0.001)       # not one of 0.2 m/s
    rests = {entry["name"]: entry["werte"]["abstand"][0] for entry in load(file)}
    print("RESULT left in front of the carton", rests)
    assert 0.02 <= rests["Karton, 0,05 m/s"] < 0.05 and 0.03 < rests["Karton, 0,12 m/s"] < rests["Karton, 0,12 m/s, sanft"] < 0.22
    assert thumb.drives_by_hand() == pytest.approx(0.2, abs=0.02)       # the controller has its program back
    assert not [line for line in children(os.getpid()).values() if any("/lib/homemy_l2/" in part or part == "l2.launch.py" for part in line)]


@pytest.mark.parametrize("thumb, says", [(("dry",), "rechnet nur"), (("off",), "„Von Hand fahren“ ist aus"), (("l2",), "Der L2 läuft schon mit")],
                         indirect=["thumb"])
def test_says_what_is_not_ready_and_touches_nothing(thumb, tmp_path, says):
    assert stops_node.obstacles(tmp_path / "drive.jsonl", ("karton",), sure=True, more=thumb.more, person=thumb) == 1
    assert any(says in text for text in thumb.told), thumb.told
    assert thumb.drives_by_hand() == pytest.approx(0.2, abs=0.02)


@pytest.mark.parametrize("thumb, how", [((), signal.SIGINT), ((), signal.SIGKILL)], indirect=["thumb"])
def test_the_robot_stands_when_the_program_ends_in_the_middle_of_a_drive(thumb, tmp_path, how):
    program = subprocess.Popen([sys.executable, "-m", "homemy_l2", "fahrt", "hindernisse", "--ja", "--nur", "0,05", "--datei", str(tmp_path / "drive.jsonl"),
                                "--start", *thumb.more], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, start_new_session=True)
    try:
        while "Steuerkreuz nach vorn" not in (line := program.stdout.readline()):
            assert line, "ended too early"
        thumb.press(1, 0.0)
        end = again = time.monotonic() + 6.0
        while (seen := thumb.looks())["v"] < 0.045:
            assert time.monotonic() < end + 20.0, seen
            if time.monotonic() > again:                # a stop for another reason, such as a late cloud: let go and press once more
                again += 6.0
                thumb.press(0, 0.0)
                time.sleep(1.0)
                thumb.press(1, 0.0)
            time.sleep(0.05)
        others = children(program.pid)
        program.send_signal(how)
        time.sleep(0.8)
        stood = thumb.looks()
        assert stood["v"] == 0.0 and stood["x"] - seen["x"] < 0.04       # although the pad is still pressed
        if how == signal.SIGINT:
            assert program.poll() is None                               # it gives the pad back only once it is let go
        # Not to be heard is not to let go: on GitHub's busy computer it gave the pad back then, and the robot would have driven on.
        thumb.says("hush")
        time.sleep(1.0)
        for button in ("b4", "b5"):
            thumb.looks()
            thumb.says(button)
            time.sleep(0.4)
            assert thumb.looks()["fastest"] == 0.0
        if how == signal.SIGINT:
            thumb.press(0, 0.0)
        program.wait(20)
        end = time.monotonic() + 20.0
        # Without a command line it has ended already: process 1 of GitHub's container never collects such orphans.
        while left := [line for pid, line in children(1).items() if pid in others and any(line)]:
            assert time.monotonic() < end, left
            time.sleep(0.2)
        # Killed, it could not give the pad back, and nothing moves until the software of the robot is started again.
        assert thumb.drives_by_hand() == pytest.approx(0.0 if how == signal.SIGKILL else 0.2, abs=0.02)
        if how == signal.SIGKILL:
            assert stops_node.obstacles(tmp_path / "drive.jsonl", sure=True, more=thumb.more, person=thumb) == 1
            assert any("noch vom letzten Mal stumm" in text for text in thumb.told), thumb.told
    finally:
        thumb.press(0, 0.0)
        if program.poll() is None:
            program.kill()


@pytest.mark.parametrize("thumb", [()], indirect=True)
def test_nobody_else_may_drive_by_hand(thumb, tmp_path):
    """A second program for the controller would drive past the protection."""
    second = subprocess.Popen([sys.executable, "-c", "import rclpy; from geometry_msgs.msg import Twist; rclpy.init(); n = rclpy.create_node('second'); "
                               "p = n.create_publisher(Twist, '/homemy/cmd_vel/teleop', 1); rclpy.spin(n)"])
    try:
        assert stops_node.obstacles(tmp_path / "drive.jsonl", sure=True, more=thumb.more, person=thumb) == 1
        assert any("Noch ein Programm gibt Fahrbefehle" in text for text in thumb.told), thumb.told
        assert thumb.drives_by_hand() == pytest.approx(0.2, abs=0.02)
    finally:
        second.kill()
        second.wait()


def test_a_closed_motion_gate_is_the_reason_before_anything_else():
    robot = object.__new__(stops_node.Driven)
    robot.lines, robot.states, robot.gate = ["closed: stopped: stop_zone; needs a person"], {}, {"reasons": ["command_stale"]}
    assert in_words(robot.said()) == "etwas steht zu nah"
    robot.gate = {"reasons": ["estop_pressed"]}
    assert in_words(robot.said()) in ("Not-Halt gedrückt", "estop_pressed")         # the words belong to homemy_bringup


def test_ends_when_the_software_of_the_robot_is_gone():
    """Its wheels were told as rolling for ever, and the program would have waited for the stop."""
    rclpy.init()
    robot = stops_node.Driven()
    try:
        robot.step()                                                # before the pad is its own nothing is missing
        robot.pad = {}
        with pytest.raises(Trouble, match="Räder"):
            robot.step()
        robot.pad = None
    finally:
        robot.close()
        rclpy.shutdown()


def test_only_a_new_press_counts():
    """The person's thumb is the approval. What was pressed before, or before the controller fell silent, is none."""
    rclpy.init()
    robot = stops_node.Driven()
    robot.pad = {"axis_linear.x": 1, "axis_angular.yaw": 0, "scale_linear.x": 0.12, "scale_angular.yaw": 0.4, **stops_node.Driven.QUIET}
    robot._only_one = lambda: None
    ahead, back, none = Joy(axes=[0.0, 1.0]), Joy(axes=[0.0, -1.0]), Joy(axes=[0.0, 0.0])

    def hears(*messages):
        for message in messages:
            robot._joy(message)
        return robot.pressed, robot.opening
    try:
        assert hears(ahead, ahead) == (False, False)                # held since before this program took the pad
        assert hears(none, ahead) == (True, False)                  # the L2 is not ready yet: it must not start by itself later
        robot.path(0.05, False, True)
        assert hears(ahead) == (True, False)
        robot.answer = "an old one"
        assert hears(none, ahead) == (True, True) and robot.answer is None      # only the answer to this press may open the latch
        robot.pad_at = robot.wheels_at = robot.now
        robot.step()
        assert robot.pressed and not robot.let_go
        robot.pad_at -= 0.3                                         # the controller is silent
        robot.step()
        assert not robot.pressed and not robot.let_go
        assert hears(ahead, ahead) == (False, False) and not robot.let_go       # still held: silence was no letting go
        assert hears(none) == (False, False) and robot.let_go
        assert hears(ahead) == (True, True)
        assert hears(back) == (False, False) and robot.back and not robot.let_go
    finally:
        robot.pad = None
        robot.close()
        rclpy.shutdown()


def test_warns_of_what_comes_before(tmp_path):
    faults, own = tmp_path / "faults.jsonl", tmp_path / "drive.jsonl"
    assert [text.split()[1] for text in stops_node.not_yet(faults, own)] == ["Stufe", "Bremse"]
    save(Result("bremse", "", None, [(True, "")], {}), own)
    for half in HALVES:
        for name in wanted(half):
            save(Result(str(half), name, None, [(True, "")], {}), faults)
    assert stops_node.not_yet(faults, own) == []


def test_nothing_starts_without_a_yes(tmp_path):
    class No(Listener):
        def ask(self, text):
            assert "darf HomeMY fahren" in text

        def typed(self):
            return "nein"
    person = No()
    assert stops_node.obstacles(tmp_path / "drive.jsonl", person=person) == 1 and person.told[-1] == "Nichts gestartet."
