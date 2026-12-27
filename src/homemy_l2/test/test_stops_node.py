"""Stage D4 with ROS 2: the program listens to a made-up drive in a process of its own, while somebody drives it by hand."""

import subprocess
import sys

import pytest

pytest.importorskip("rclpy")

from homemy_l2 import stops_node
from homemy_l2.faults import Person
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
