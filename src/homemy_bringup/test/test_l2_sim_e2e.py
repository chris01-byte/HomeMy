"""The robot with the Unitree L2 as it is started: the device's packets over UDP, driver, filter, speed governor,
collision monitor, stop latch, both costmaps, and the motion gate.

Everything is simulated; the L2 looks into a home in three dimensions, which needs MuJoCo. Nothing moves here: the
motion gate stays closed. Whole drives with the L2: tools/fahrsimulation/fahrt.py raum --l2.
"""

import importlib.util
import json
import math
import pathlib
import socket
import time

import numpy as np
import pytest
from geometry_msgs.msg import Twist
from nav_msgs.msg import OccupancyGrid
from rclpy.executors import SingleThreadedExecutor
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_srvs.srv import Trigger

from e2e_support import launched

pytestmark = pytest.mark.skipif(importlib.util.find_spec("mujoco") is None, reason="needs MuJoCo, see homemy_simulation/requirements-mujoco.txt")

REPO = pathlib.Path(__file__).resolve().parents[3]
HOME = json.loads((REPO / "src" / "homemy_simulation" / "worlds" / "zuhause_1.json").read_text(encoding="utf-8"))
BEFORE_THE_TABLE = [4.1, 2.3, -math.pi / 2]
UNDER_THE_TABLE_TOP = (4.1, 0.9)        # between the two chairs; the small LiDAR sees nothing there


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Watcher:
    def __init__(self, stack) -> None:
        self.node, self.executor = stack["node"], SingleThreadedExecutor(context=stack["context"])
        self.executor.add_node(self.node)
        self.to_the_gate, self.costmap = [], None
        self.planner = self.node.create_publisher(Twist, "/cmd_vel_smoothed", 1)
        self.release = self.node.create_client(Trigger, "/stop_latch/release")
        self.node.create_subscription(Twist, "/homemy/cmd_vel/nav", lambda m: self.to_the_gate.append(m.linear.x), 10)
        self.node.create_subscription(OccupancyGrid, "/local_costmap/costmap", lambda m: setattr(self, "costmap", m),
                                      QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))

    def spin(self, seconds, done=lambda: False, speed=None) -> bool:
        end, next_command = time.monotonic() + seconds, 0.0
        while time.monotonic() < end and not done():
            if speed is not None and time.monotonic() > next_command:
                next_command = time.monotonic() + 0.05
                command = Twist()
                command.linear.x = speed
                self.planner.publish(command)
            self.executor.spin_once(timeout_sec=0.02)
        return bool(done())

    def cost_at(self, x, y) -> int:
        """Cost at a place in the home; the frame odom begins where the robot was switched on."""

        x0, y0, yaw = BEFORE_THE_TABLE
        dx, dy = x - x0, y - y0
        along, across = math.cos(yaw) * dx + math.sin(yaw) * dy, -math.sin(yaw) * dx + math.cos(yaw) * dy
        info = self.costmap.info
        column = int((along - info.origin.position.x) / info.resolution)
        row = int((across - info.origin.position.y) / info.resolution)
        return int(np.asarray(self.costmap.data).reshape(info.height, info.width)[row, column])


def test_the_l2_protects_and_maps_what_only_it_can_see(tmp_path, monkeypatch):
    monkeypatch.setenv("ROBOTERARM_KOERPER", str(REPO / "hardware" / "arm-body-model" / "homemy.yaml"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))                # where the latch remembers its release
    world = tmp_path / "home.json"
    world.write_text(json.dumps(dict(HOME, start=BEFORE_THE_TABLE)), encoding="utf-8")
    arguments = [f"world_file:={world}", f"sim_id:=l2{free_port()}", "operator_route:=false", "use_l2:=true",
                 f"l2_lidar_port:={free_port()}", f"l2_host_port:={free_port()}"]
    with launched("home_sim.launch.py", arguments, ready_timeout=90.0) as stack:
        robot = Watcher(stack)

        # The table top, which the small LiDAR looks past below, is an obstacle for the controller.
        assert robot.spin(60, lambda: robot.costmap is not None and robot.cost_at(*UNDER_THE_TABLE_TOP) >= 99)
        assert robot.cost_at(4.1, 1.75) < 99                            # and the floor in front of it is free

        # After switching on, the latch holds whatever the planner wants, until a person releases it.
        robot.to_the_gate.clear()
        robot.spin(2.0, speed=0.10)
        assert robot.to_the_gate and max(robot.to_the_gate) == 0.0
        assert robot.release.wait_for_service(20)
        for _ in range(20):
            answer = robot.release.call_async(Trigger.Request())
            assert robot.spin(5, answer.done)
            if answer.result().success:
                break
            robot.spin(1.0)
        assert answer.result().success, answer.result().message
        assert robot.spin(10, lambda: max(robot.to_the_gate) > 0.08, speed=0.10)

        # A planner that has died gives no command, and neither does the protection.
        robot.spin(1.5)
        robot.to_the_gate.clear()
        robot.spin(1.0)
        assert max(robot.to_the_gate, default=0.0) == 0.0
