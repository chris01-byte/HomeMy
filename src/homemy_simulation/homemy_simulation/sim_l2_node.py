#!/usr/bin/env python3
"""The Unitree L2 on the simulated robot: looks into the home and sends the device's own packets. Simulation only.

``homemy_l2.sim`` has the packets, the timing, the noise and the faults of the device. This node only says what every
ray hits: the home in three dimensions and the robot's own body, seen from where the robot really is, tilt included.
The unchanged driver of ``homemy_l2`` reads the packets over UDP on this computer.

It runs beside ``sim_base`` in its own program with its own copy of the home, and follows ``/homemy/sim/state_json``:
65 000 rays per second must not slow down the physics.
"""

from __future__ import annotations

import json
import math
import signal
import threading
import time

import numpy as np
import rclpy
import yaml
from rclpy.executors import ExternalShutdownException
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from std_msgs.msg import String

import mujoco
from homemy_l2.frames import Pose, rpy
from homemy_l2.server import serve
from homemy_l2.sim import REACH, SimulatedL2

from homemy_simulation.arms import ArmFollower
from homemy_simulation.mujoco_world import HOME, HULL, HomeWorld3D, cast, load


class HomeView:
    """The scene for SimulatedL2: ``cast`` answers for rays in base_footprint, wherever the robot stands."""

    def __init__(self, world: HomeWorld3D) -> None:
        self.world, self.shift, self.lock = world, world.shift, threading.Lock()
        self.rotation, self.turning = np.eye(3), 0.0
        pose = world.pose
        self.follow(dict(x=float(world.centre[0]), y=float(world.centre[1]), yaw=float(pose[2]), height=0.0, pitch=0.0, roll=0.0, v=0.0, w=0.0,
                         time=time.time()))

    def follow(self, state: dict) -> None:
        self.state = state
        for person, now in zip(self.world.people, state.get("people", ())):
            person.follow(now)

    def place(self, now: float) -> None:
        """Puts the robot where it is now; the state is up to 40 ms old, so it is carried on with its speed."""

        data, s = self.world.data, self.state
        age = min(max(now - s["time"], 0.0), 0.2)
        yaw = s["yaw"] + s["w"] * age
        self.rotation, self.turning = rpy(s["roll"], s["pitch"], yaw), s["w"]
        # The robot turns around its axle: the state gives the place of its centre and the speed of its axle.
        axle = np.array([s["x"] + self.shift * math.cos(s["yaw"]), s["y"] + self.shift * math.sin(s["yaw"])])
        axle += s["v"] * age * np.array([math.cos(yaw - s["w"] * age / 2), math.sin(yaw - s["w"] * age / 2)])
        q = data.qpos
        q[:3] = axle[0] - self.shift * math.cos(yaw), axle[1] - self.shift * math.sin(yaw), s["height"]
        mujoco.mju_mat2Quat(q[3:7], self.rotation.ravel())
        self.world.show_people()
        mujoco.mj_kinematics(self.world.model, data)

    def carry(self, carries: str, reaching: dict) -> None:
        with self.lock:                                 # the rays are cast in a thread of their own
            self.world.carry(carries, reaching)

    def cast(self, origins: np.ndarray, directions: np.ndarray) -> np.ndarray:
        """Distances, inf where nothing is hit. The origins of one sweep lie within a millimetre of each other.

        The homes are drawn without a ceiling, so that one can look into them, but the L2 needs it: the costmaps forget something only
        when a ray comes back from behind it. Without a ceiling the rays above the walls never did, and a person who had stood close in
        front of the robot stayed there as a ghost after leaving (found by the L2 session, 2026-12-26).
        """

        with self.lock:
            self.place(time.time())
            origin = self.world.data.xpos[self.world.body] + self.rotation @ np.asarray(origins).mean(axis=0)
            rays = np.asarray(directions) @ self.rotation.T
            found = cast(self.world.model, self.world.data, origin, rays, (HOME, HULL), REACH)
        up = rays[:, 2] > 1e-6
        found[up] = np.minimum(found[up], (self.world.home.wall_height - origin[2]) / rays[up, 2])
        return np.where(found >= REACH, np.inf, found)


class L2OnTheRobot(SimulatedL2):
    """The device in the tower of a robot that turns and tilts: its IMU feels both."""

    def _imu(self, t):
        mounted, view = self.pose, self.scene
        self.pose, self.turning = Pose(view.rotation @ mounted.rotation, mounted.position), np.array([0.0, 0.0, view.turning])
        try:
            return super()._imu(t)
        finally:
            self.pose = mounted


LATE = 0.1                      # s that the simulated device may be behind the clock


class InRealTime:
    """The device for ``serve`` on a computer that may be too busy for it: every packet as soon as it is worked out, and what
    the device is behind by more than LATE it leaves out. Its head goes on from where it was.

    When it caught up instead, and sent the packets of a pause only once it had them all, a computer that was busy for a
    moment made every pause longer than the one before: 0.2 s, 0.4 s, 3 s, 11 s. The driver never saw a whole second of
    packets, no cloud ever came, and the stop latch stayed closed (tests on a busy computer, 2026-12-24).
    """

    def __init__(self, sensor: SimulatedL2) -> None:
        self.sensor = sensor

    def __getattr__(self, name):
        return getattr(self.sensor, name)

    def advance(self, until):
        sensor = self.sensor
        behind = until - min(sensor.next_imu, sensor.next_sweep) - LATE
        if behind > 0.0:
            sensor.next_imu, sensor.next_sweep = sensor.next_imu + behind, sensor.next_sweep + behind
        while not sensor.standby and (t := min(sensor.next_imu, sensor.next_sweep)) <= until:
            yield from sensor.advance(t)


class SimL2(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("homemy_sim_l2", **node_options)
        declare = self.declare_parameter
        declare("world_file", "")
        declare("geometry_file", "")
        declare("mass_file", "")
        declare("carries", "")                          # what the hands hold, as in carried.py
        declare("arm_programs", "")                     # arms that a program moves (arms.py)
        declare("lidar_port", 6101)                     # the device's side
        declare("host_port", 6201)                      # the driver's side
        declare("head_hz", 4.36)                        # as recorded from a real one; Unitree specifies 5.55
        declare("noise_m", 0.01)                        # assumed, like the L2's own tests
        declare("warmup_s", 0.0)
        declare("edges", 0.5)                           # how often a ray beside an edge ends in the air (homemy_l2/sim.py)
        declare("seed", 11)
        value = lambda name: self.get_parameter(name).value         # noqa: E731
        world = load(str(value("world_file")), str(value("geometry_file")), str(value("mass_file")), carries=str(value("carries")))
        self.view = HomeView(world)
        self.sensor = L2OnTheRobot(self.view, Pose.mounted(), head_hz=float(value("head_hz")), noise=float(value("noise_m")),
                                   warmup=float(value("warmup_s")), seed=int(value("seed")), edges=float(value("edges")))
        self.ports = int(value("lidar_port")), int(value("host_port"))
        self.create_subscription(String, "/homemy/sim/state_json", lambda m: self.view.follow(json.loads(m.data)), 5)
        if str(value("arm_programs")):
            with open(str(value("geometry_file")), encoding="utf-8") as handle:
                self.arm_follower = ArmFollower(self, str(value("arm_programs")), yaml.safe_load(handle), self.view.carry)
        self.get_logger().warning(f"SIMULATION: Unitree L2 in {value('world_file')}, sending to UDP port {self.ports[1]} of this computer.")


def main(args=None) -> None:
    rclpy.init(args=args)
    node = SimL2()
    listener = threading.Thread(target=lambda: _spin(node), daemon=True)
    listener.start()
    try:
        serve(InRealTime(node.sensor), ("127.0.0.1", node.ports[0]), ("127.0.0.1", node.ports[1]), stop=lambda: not rclpy.ok())
    except KeyboardInterrupt:
        pass
    finally:
        signal.alarm(10)            # not gone by then? Linux ends it, so that it starts anew (docs/decisions/2026-12-27-cheaper-waiting.md)
        if rclpy.ok():
            rclpy.shutdown()


def _spin(node: Node) -> None:
    try:
        rclpy.spin(node, EventsExecutor())
    except (ExternalShutdownException, KeyboardInterrupt):
        pass


if __name__ == "__main__":
    main()
