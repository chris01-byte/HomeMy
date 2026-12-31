"""The PMU dummy on a robot as docs/runbooks/pmu-dummy.md starts it, with the real drive driver, the real motion gate and simulated
motors. Nothing here has a switch for the power of the motors but the emergency-stop switch of the robot, which tells nobody.
"""
import json
import math
import os
import signal
import subprocess
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path

import pytest

rclpy = pytest.importorskip("rclpy")
from ament_index_python.packages import PackageNotFoundError, get_package_prefix  # noqa: E402
from geometry_msgs.msg import PoseStamped  # noqa: E402
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue  # noqa: E402
from rcl_interfaces.srv import SetParameters  # noqa: E402
from rclpy.executors import SingleThreadedExecutor  # noqa: E402
from sensor_msgs.msg import BatteryState  # noqa: E402
from std_msgs.msg import String  # noqa: E402
from std_srvs.srv import Trigger  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "src" / "homemy_boot_manager" / "test"), str(REPO / "src" / "homemy_pmu_bridge" / "test"),
                str(REPO / "src" / "homemy_pmu_service")]
from chain_support import free_tcp_port, own_place, robot_network  # noqa: E402
from homemy_pmu_service import web  # noqa: E402
from test_chain import MotionController, call, motion_gate, post  # noqa: E402

PASSWORD = "nur-fuer-den-test-1"
PROGRAMS = {"the dummy": "pmu_sim", "its service": "homemy_pmu_service", "pmu_bridge": "/pmu_bridge", "the lifecycle manager": "/boot_manager"}


class Robot:
    """HomeMY with the dummy: what it does, what it says, and the switch that a person presses."""

    def __init__(self, node, gate, page, domain):
        self.node, self.gate, self.page, self.domain = node, gate, page, domain
        self.drive, self.places, self.battery, self.life = {}, [], None, []
        node.create_subscription(String, "/homemy/drivebase/state_json", lambda m: self.drive.update(json.loads(m.data)), 10)
        node.create_subscription(PoseStamped, "/homemy/sim/ground_truth",
                                 lambda m: self.places.append((time.monotonic(), m.pose.position.x, m.pose.position.y)), 10)
        node.create_subscription(BatteryState, "/pmu/battery", lambda m: setattr(self, "battery", m), 10)
        node.create_subscription(String, "/homemy/lifecycle/state", lambda m: self.life.append(m.data), 10)
        self.motors = node.create_client(SetParameters, "/homemy_sim_base/set_parameters")
        self.arms = MotionController(node, park_s=0.5)                  # without somebody who lays them down a planned stop takes 20 s

    def switch(self, power):
        """The emergency-stop switch: takes the power from the motors, and no program is told."""
        value = ParameterValue(type=ParameterType.PARAMETER_BOOL, bool_value=power)
        self.motors.call_async(SetParameters.Request(parameters=[Parameter(name="motor_power", value=value)]))

    def way(self, seconds):
        """m, in the time that begins now."""
        begins = time.monotonic()
        time.sleep(seconds)
        there = [place for place in self.places if place[0] >= begins]
        return math.dist(there[0][1:], there[-1][1:])

    def enable(self):
        """By a person, as the runbook says: once nothing speaks against it any more."""
        self.gate.wait(lambda: self.gate.pmu.get("motion_state") == "LOCKED" and self.gate.pmu.get("inhibit_bits") == "", 25.0)
        self.gate.wait(lambda: call(self.node, Trigger, "/pmu/motion_enable", Trigger.Request()).success, 10.0)
        self.gate.wait(lambda: self.gate.pmu["motion_state"] == "ENABLED", 10.0)

    def drives(self):
        self.gate.ahead.linear.x = 0.0
        self.gate.wait(lambda: self.gate.says["open"] and self.drive.get("ready"), 10.0)
        self.gate.ahead.linear.x = 0.1
        self.gate.wait(lambda: self.drive.get("turning") == "both", 5.0)
        time.sleep(0.5)
        assert self.way(0.5) > 0.03

    def kill(self, program):
        """kill -9 for a program of this robot, as a fault in it."""
        for folder in Path("/proc").glob("[0-9]*"):
            with suppress(OSError):
                if (f"ROS_DOMAIN_ID={self.domain}".encode() in (folder / "environ").read_bytes().split(b"\0")
                        and program.encode() in (folder / "cmdline").read_bytes() and int(folder.name) != os.getpid()):
                    os.kill(int(folder.name), signal.SIGKILL)
                    return
        raise AssertionError(f"{program} does not run")


@pytest.fixture()
def robot(tmp_path):
    try:
        get_package_prefix("homemy_pmu_dummy")
    except PackageNotFoundError:
        pytest.skip("homemy_pmu_dummy is not built")
    before = dict(os.environ)
    domain, base, lock = own_place()
    env = dict(robot_network(domain), ROS_LOG_DIR=str(tmp_path / "ros_log"))
    (tmp_path / "pw").write_text(web.hash_password(PASSWORD, iterations=1000))
    page, said = f"127.0.0.1:{free_tcp_port()}", open(tmp_path / "launch.txt", "w", encoding="utf-8")
    launches = [subprocess.Popen(["ros2", "launch", *arguments], env=env, stdout=said, stderr=said, start_new_session=True) for arguments in (
        ["homemy_pmu_dummy", "pmu_dummy.launch.py", f"port:={base}", f"http:={page}", f"state:={tmp_path / 'state'}", f"password_file:={tmp_path / 'pw'}"],
        ["homemy_bringup", "drivebase_sim.launch.py", "unlocked:=true", f"sim_id:=dummy{os.getpid()}"])]
    rclpy.init()
    node = rclpy.create_node("test_person")
    ex = SingleThreadedExecutor()
    ex.add_node(node)
    threading.Thread(target=ex.spin, daemon=True).start()
    try:
        with motion_gate(node, f"http://{page}") as gate:
            yield Robot(node, gate, f"http://{page}", domain)
    finally:
        ex.shutdown()
        node.destroy_node()
        rclpy.shutdown()
        for launch in launches:
            os.killpg(launch.pid, signal.SIGINT)
        for launch in launches:
            try:
                launch.wait(15)
            except subprocess.TimeoutExpired:
                os.killpg(launch.pid, signal.SIGKILL)
                launch.wait()
        lock.close()
        said.close()
        lines = open(said.name, encoding="utf-8").readlines()               # the start tells more than the end
        print("".join(lines if len(lines) < 140 else [*lines[:90], "...\n", *lines[-40:]]))
        os.environ.clear()
        os.environ.update(before)


def test_nobody_mistakes_it_for_a_pmu_and_the_switch_ends_the_order(robot):
    """A new dummy needs nobody to set it up, says what it is, and lets nothing move before a person enables motion. The emergency-stop
    switch cuts the power of the motors and tells nobody: once they have it back, HomeMY stands until somebody enables motion and gives
    a new order, as with the real PMU (docs/decisions/2026-12-24-after-an-emergency-stop.md)."""

    gate = robot.gate
    gate.wait(lambda: gate.says.get("reasons") == ["pmu_not_enabled"] and robot.battery, 40.0)
    assert gate.pmu["dummy"] == "true" and robot.life[-1] == "READY"
    assert robot.battery.location == "dummy, not measured" and robot.battery.voltage > 36.0
    gate.ahead.linear.x = 0.1
    assert robot.way(1.0) < 0.002
    robot.enable()
    robot.drives()

    number = gate.pmu["estop_seq"]
    robot.switch(False)
    gate.closed_by("drive_not_ready", 3.0)
    assert robot.way(2.0) < 0.002 and gate.pmu["estop_seq"] == number               # nobody has told the dummy of a switch
    robot.switch(True)
    gate.wait(lambda: robot.drive["ready"], 20.0)
    assert robot.way(3.0) < 0.002, "drove on by itself"                             # the pad is still held
    gate.wait(lambda: gate.pmu["estop_seq"] not in ("", number), 5.0)
    assert gate.pmu["motion_state"] == "LOCKED"
    robot.enable()
    assert robot.way(2.0) < 0.002 and gate.says["reasons"] == ["after_estop"]
    robot.drives()

    gate.ahead.linear.x = 0.0                                                       # pressed again, while HomeMY stands
    gate.wait(lambda: not robot.drive["turning"], 5.0)
    number = gate.pmu["estop_seq"]
    robot.switch(False)
    gate.closed_by("drive_not_ready", 5.0)
    robot.switch(True)
    gate.wait(lambda: gate.pmu["estop_seq"] not in ("", number) and gate.pmu["motion_state"] == "LOCKED", 25.0)


@pytest.mark.parametrize("program", PROGRAMS)
def test_a_crash_of_the_dummy_side_stops_the_robot_and_heals(robot, program):
    """Whichever of the four programs dies: the robot stands soon, and all of it comes back by itself."""

    gate = robot.gate
    gate.wait(lambda: gate.says.get("reasons") == ["pmu_not_enabled"], 40.0)
    robot.enable()
    robot.drives()
    robot.kill(PROGRAMS[program])
    crashed = time.monotonic()
    gate.wait(lambda: not gate.says["open"], 3.0)
    print(f"{program} dead: the gate closes after {time.monotonic() - crashed:.2f} s")
    time.sleep(0.3)
    assert robot.way(1.0) < 0.002
    gate.wait(lambda: robot.life[-1] == "READY" and gate.pmu.get("motion_state") == "LOCKED", 40.0)
    robot.enable()
    robot.drives()


def test_an_empty_battery_can_be_played_through(robot):
    """The page changes the simulated battery. HomeMY stops and asks for the shutdown as with a real one, but the computer stays on."""

    gate = robot.gate
    gate.wait(lambda: gate.says.get("reasons") == ["pmu_not_enabled"], 40.0)
    robot.enable()
    robot.drives()
    post(robot.page, "/api/login", {"password": PASSWORD})
    assert post(robot.page, "/api/sim", {"cmd": "battery 32"})["reply"] == "ok"
    gate.wait(lambda: robot.life[-1] == "SHUTTING_DOWN", 15.0)
    gate.wait(lambda: not gate.says["open"], 1.0)
    assert "SHUTDOWN_PENDING" in gate.pmu["request_codes"]
