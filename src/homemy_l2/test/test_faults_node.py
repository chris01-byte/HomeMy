"""Stage D3 with the real programs and the synthetic L2. The test plays the person. Needs ROS 2, Nav2 and the built package."""

import math
import os
import signal
import threading
from pathlib import Path

import numpy as np
import pytest

try:
    import rclpy
    from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
    get_package_share_directory("homemy_l2")
    get_package_share_directory("nav2_collision_monitor")
except (ImportError, PackageNotFoundError):
    pytest.skip("needs ROS 2, Nav2 and the built package", allow_module_level=True)

from homemy_l2 import faults_node
from homemy_l2.faults import START, Person, Trouble
from homemy_l2.measure import load
from homemy_l2.scene import Boxes, Pose
from homemy_l2.server import serve
from homemy_l2.sim import Faults, SimulatedL2
from homemy_l2.zones import FRONT

ROOM = [((2.5, -3.0, 0.0), (2.6, 3.0, 2.5))]
CARTON = [((FRONT + 0.05, -0.2, 0.0), (FRONT + 0.35, 0.2, 0.5))]


class Helper(Person):
    """Pulls the cable of the synthetic L2 and puts things in front of it, one second after it is asked to."""

    def __init__(self, sensor):
        self.sensor, self.told = sensor, []

    def tell(self, text):
        print(text)
        self.told.append(text)

    def typed(self):
        return None

    def call(self, text):
        print(">>>", text)
        if "abel" in text:
            change = dict(faults=Faults() if "wieder" in text else Faults(unplugged=((0.0, math.inf),)))
        else:
            change = dict(scene=Boxes(ROOM + (CARTON if text.startswith("Stell") else [])))
        threading.Timer(1.0, lambda: vars(self.sensor).update(change)).start()


@pytest.fixture
def person(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))        # there the latch remembers its release; two runs at once shared it
    sensor, done = SimulatedL2(Boxes(ROOM), Pose.mounted(), noise=0.005), threading.Event()
    port = 21000 + 2 * (os.getpid() % 5000)                     # Linux hands out those from 32768 on to anybody
    thread = threading.Thread(target=serve, args=(sensor, ("127.0.0.1", port), ("127.0.0.1", port + 1)), kwargs={"stop": done.is_set})
    thread.start()
    helper = Helper(sensor)
    helper.more = ("arms:=false", "sim:=home", f"l2_lidar_port:={port}", f"l2_host_port:={port + 1}")
    yield helper
    done.set()
    thread.join()


@pytest.mark.parametrize("half, only", [(1, ("Einschalten", "Kabel", "Karton", "Räder")), (2, ("Kabel", "Riegel", "Räder"))])
def test_the_real_protection_passes(person, tmp_path, half, only):
    file = tmp_path / "faults.jsonl"
    assert faults_node.run(file, (half,), only, times=1, sure=True, more=person.more, person=person) == 0, person.told
    entries = {entry["name"]: entry for entry in load(file)}
    assert len(entries) == len(only) and all(entry["ok"] for entry in entries.values()), entries
    [halt] = entries["Netzwerkkabel ab"]["werte"]["halt"]
    assert 0.2 < halt < 0.8
    if half == 1:
        carton = entries["Karton im Weg"]["werte"]
        assert START in entries and 0.03 < carton["abstand"][0] < 0.10 and 0.02 < carton["reaktion"][0] < 1.0
        print(f"RESULT from the measurement to the zero command {1000 * carton['reaktion'][0]:.0f} ms")
    else:
        assert 2.0 < entries["Netzwerkkabel ab"]["werte"]["weiter"][0] < 8.0
    # Next time these cases are done.
    left = faults_node.chosen(load(file), half, (), False)
    assert left and not any(name in left for name in entries)


def test_ctrl_c_leaves_nothing_running(person, tmp_path):
    started, programs = [], faults_node.children

    def pressed(_):
        started.extend(programs(os.getpid()))
        raise KeyboardInterrupt

    person.call = pressed
    assert faults_node.run(tmp_path / "faults.jsonl", (2,), ("Kabel",), sure=True, more=person.more, person=person) == 1
    assert any("Abgebrochen" in text for text in person.told)
    assert len(started) >= 8 and not any(Path(f"/proc/{pid}").exists() for pid in started)


def test_ctrl_c_in_the_middle_of_rclpy_does_not_lock_it(monkeypatch):
    """Between two steps of its executor it left that locked: close() ended with an error, and the direction pad drove on without
    protection (GitHub, 2026-12-29)."""
    class Listening:
        log = None

        def __init__(self, more):
            self.node, self.closed = rclpy.create_node("listening"), False

        def step(self):
            faults_node.ctrl_c.spin_once(self.node, 0.005)

        def close(self):
            self.step()
            self.node.destroy_node()
            self.closed = True

    person = Helper(None)
    with faults_node.at_work(Listening, (), person) as robot:
        executor = rclpy.get_global_executor()
        done = executor._exit_spin

        def interrupted():
            monkeypatch.setattr(executor, "_exit_spin", done)
            os.kill(os.getpid(), signal.SIGINT)
            for _ in range(1000):                       # by now the signal is there
                pass
            done()
        monkeypatch.setattr(executor, "_exit_spin", interrupted)
        robot.step()
        pytest.fail("goes on after Ctrl+C")
    assert robot.closed and person.told[-1].startswith("\nAbgebrochen")
    with pytest.raises(KeyboardInterrupt):              # while it waits for an answer it ends at once
        faults_node.CtrlC()()


def test_refuses_while_the_software_of_the_robot_runs(tmp_path, person):
    rclpy.init()
    other = rclpy.create_node("motion_gate")
    robot = faults_node.Robot(person.more)
    try:
        with pytest.raises(Trouble, match="Es läuft schon Software des Roboters .motion_gate"):
            robot.alone()
    finally:
        robot.close()
        other.destroy_node()
        rclpy.shutdown()


def test_what_lies_ahead():
    wall = np.array([(FRONT + 0.5, y, 0.5) for y in np.linspace(-0.2, 0.2, 9)])
    beside, one = [(FRONT + 0.05, 0.6, 0.5)] * 3, [(FRONT + 0.02, 0.0, 0.5)]
    assert faults_node.ahead(np.vstack([wall, beside, one])) == pytest.approx(0.5) and faults_node.ahead(np.empty((0, 3))) == math.inf


def test_only_the_release_differs_from_the_local_file(tmp_path):
    local = tmp_path / "robot_local.yaml"
    local.write_text("l2_driver:\n  ros__parameters:\n    lidar_ip: 192.168.77.62\nstop_latch:\n  ros__parameters:\n    note: x\n")
    for itself, after in ((False, 0.0), (True, 2.5)):
        values = faults_node.own_values(itself, local)
        assert values["l2_driver"]["ros__parameters"]["lidar_ip"] == "192.168.77.62"
        assert values["stop_latch"]["ros__parameters"] == {"note": "x", "self_release_after": after}
    assert faults_node.own_values(False, tmp_path / "none.yaml") == {"stop_latch": {"ros__parameters": {"self_release_after": 0.0}}}
