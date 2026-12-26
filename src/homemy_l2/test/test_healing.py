"""The whole chain as the launch file starts it. Every program is killed once and must come back by itself."""

import os
import shutil
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import pytest

try:
    import rclpy
    from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
    from geometry_msgs.msg import TransformStamped, Twist
    from std_msgs.msg import String
    from std_srvs.srv import Trigger
    from tf2_ros import TransformBroadcaster
    get_package_share_directory("homemy_l2")
    get_package_share_directory("nav2_collision_monitor")
except (ImportError, PackageNotFoundError):
    pytest.skip("needs ROS 2, Nav2 and the built package", allow_module_level=True)

from conftest import BODY_MODEL

from homemy_l2.driver_node import to_stamp

PROGRAMS = ("l2_driver", "l2_filter", "speed_governor", "collision_monitor", "stop_latch")


class Robot:
    """Sends odometry and one command without a pause, as a planner that knows nothing of the faults."""

    def __init__(self):
        self.node = rclpy.create_node("planner")
        self.command = self.node.create_publisher(Twist, "cmd_vel_smoothed", 1)
        self.odometry = TransformBroadcaster(self.node)
        self.release = self.node.create_client(Trigger, "stop_latch/release")
        self.speed, self.moving_at, self.monitored_at, self.states = 0.0, 0.0, 0.0, []
        self.node.create_subscription(Twist, "cmd_vel_protected", self._protected, 10)
        self.node.create_subscription(Twist, "cmd_vel_monitored", self._monitored, 10)
        self.node.create_subscription(String, "stop_latch/state", lambda m: self.states.append(m.data), 10)

    def _protected(self, msg):
        if msg.linear.x > 0.1:
            self.moving_at = time.time()

    def _monitored(self, _):
        self.monitored_at = time.time()

    def run(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            t = TransformStamped(child_frame_id="base_footprint")
            t.header.frame_id, t.header.stamp, t.transform.rotation.w = "odom", to_stamp(time.time()), 1.0
            self.odometry.sendTransform(t)
            if self.speed:
                msg = Twist()
                msg.linear.x = self.speed
                self.command.publish(msg)
            until = time.time() + 0.05
            while time.time() < until:
                rclpy.spin_once(self.node, timeout_sec=0.01)

    def moves(self):
        return time.time() - self.moving_at < 0.3

    def until_it_moves(self, limit):
        start = time.time()
        while not self.moves():
            assert time.time() - start < limit, self.states[-3:]
            self.run(0.1)
        return time.time() - start


def processes(name):
    found = subprocess.run(["pgrep", "-f", f"/{name} --ros-args.*__node:={name}"], capture_output=True, text=True)
    return [int(pid) for pid in found.stdout.split()]


@contextmanager
def running(tmp_path_factory, *arguments):
    env = dict(os.environ, ROBOTERARM_KOERPER=str(BODY_MODEL), XDG_RUNTIME_DIR=str(tmp_path_factory.mktemp("run")))
    del env["FASTDDS_BUILTIN_TRANSPORTS"]                   # the launch file has to set it
    file = tmp_path_factory.mktemp("log") / "launch.log"
    log = file.open("w")
    launch = subprocess.Popen([sys.executable, shutil.which("ros2"), "launch", "homemy_l2", "l2.launch.py", "sim:=true", "arms:=false",
                               "protection:=true", *arguments], env=env, stdout=log, stderr=log, start_new_session=True)
    rclpy.init()
    r = Robot()
    r.log = file
    try:
        assert r.release.wait_for_service(20), file.read_text()[-2000:]
        for _ in range(15):
            r.run(1.0)
            answer = r.release.call_async(Trigger.Request())
            rclpy.spin_until_future_complete(r.node, answer, timeout_sec=2)
            if answer.done() and answer.result().success:
                break
        r.speed = 0.2
        r.until_it_moves(10)
        yield r
    finally:
        os.killpg(launch.pid, signal.SIGINT)
        try:
            launch.wait(15)
        except subprocess.TimeoutExpired:
            os.killpg(launch.pid, signal.SIGKILL)
        rclpy.shutdown()


@pytest.fixture(scope="module")
def robot(tmp_path_factory):
    with running(tmp_path_factory) as r:
        yield r


def test_the_monitor_comes_back_even_if_it_starts_slowly(tmp_path_factory):
    """On a busy computer it took longer than 4 s. Nav2's lifecycle manager then told the dead monitor to stop and waited
    for its answer for good, and the robot stood still until somebody started everything anew (CI, 2026-12-23)."""
    slowly = tmp_path_factory.mktemp("slowly") / "slowly.sh"
    slowly.write_text('sleep 5\nexec "$@"\n')
    with running(tmp_path_factory, f"launch-prefix:=sh {slowly}", "launch-prefix-filter:=collision_monitor") as robot:
        [monitor] = processes("collision_monitor")
        os.kill(monitor, signal.SIGKILL)
        robot.run(1.0)
        start = time.time()
        while time.time() - robot.monitored_at > 0.3:
            assert time.time() - start < 25, robot.log.read_text()[-3000:]
            robot.run(0.1)
        print(f"watches again after {1 + time.time() - start:.1f} s")
        assert processes("collision_monitor") != [monitor]


@pytest.fixture(scope="module")
def robot(tmp_path_factory):
    with running(tmp_path_factory) as r:
        yield r


def test_the_monitor_comes_back_even_if_it_starts_slowly(tmp_path_factory):
    """On a busy computer it took longer than 4 s. Nav2's lifecycle manager then told the dead monitor to stop and waited
    for its answer for good, and the robot stood still until somebody started everything anew (CI, 2026-12-23)."""
    slowly = tmp_path_factory.mktemp("slowly") / "slowly.sh"
    slowly.write_text('sleep 5\nexec "$@"\n')
    with running(tmp_path_factory, f"launch-prefix:=sh {slowly}", "launch-prefix-filter:=collision_monitor") as robot:
        [monitor] = processes("collision_monitor")
        os.kill(monitor, signal.SIGKILL)
        robot.run(1.0)
        start = time.time()
        while time.time() - robot.monitored_at > 0.3:
            assert time.time() - start < 25, robot.log.read_text()[-3000:]
            robot.run(0.1)
        print(f"watches again after {1 + time.time() - start:.1f} s")
        assert processes("collision_monitor") != [monitor]


def test_the_monitor_may_crash_while_it_is_being_set_up(robot):
    """The lifecycle manager waits for its answer then, without a limit, and did not hear that it should end. The robot stood
    still for good (found by the session for navigation in its own programs, 2026-12-26)."""
    for _ in range(5):                              # until the crash falls into that moment
        before, end = len(robot.log.read_text()), time.time() + 15
        for pid in processes("collision_monitor"):
            os.kill(pid, signal.SIGKILL)
        while "Configuring collision_monitor" not in robot.log.read_text()[before:]:
            assert time.time() < end, robot.log.read_text()[before:][-3000:]
        for pid in processes("collision_monitor"):
            os.kill(pid, signal.SIGSTOP)
        robot.run(0.5)
        waits = "Activating collision_monitor" not in robot.log.read_text()[before:]
        for pid in processes("collision_monitor"):
            os.kill(pid, signal.SIGKILL)
        robot.run(1.0)
        robot.until_it_moves(20)
        if waits:
            return
    raise AssertionError("it was always set up before it could be stopped")


def test_nobody_uses_shared_memory(robot):
    """A killed program would leave its lock in there and stop the others for good."""
    for name in PROGRAMS:
        [pid] = processes(name)
        assert "/dev/shm/fastrtps" not in Path(f"/proc/{pid}/maps").read_text(), name


@pytest.mark.parametrize("program", PROGRAMS)
def test_comes_back_by_itself(robot, program):
    robot.run(1.0)
    before = processes(program)
    assert before and robot.moves()
    for pid in before:
        os.kill(pid, signal.SIGKILL)
    robot.run(1.0)
    assert not robot.moves(), f"moves without {program}"
    print(f"{program}: drives again after {1 + robot.until_it_moves(30):.1f} s")
    assert processes(program) != before
