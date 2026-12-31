#!/usr/bin/env python3
"""The HomeMy test stand: simulated drive, LiDAR, odometry, and IMU. Simulation only.

Replaces only the devices; everything behind them is the real HomeMy code.
A world file of format 2 (a home in three dimensions) runs with real physics,
weight, casters and both ramps of the motors (mujoco_world); the older flat
worlds keep their simple drive model.
Modelled on the Amadeus test stand (``Anlage`` in tools/simulation/
sh_robustheit.py, roboter_ws 940a748), changed for HomeMy:

- the drive, in one of two forms (parameter ``drive_interface``):
  ``cmd_vel``: ``/cmd_vel`` (geometry_msgs/Twist) drives the robot directly,
  with a 0.25 s watchdog, and the test stand publishes ``/odom`` and TF
  itself; ``modbus``: two simulated ESS23-RS motors on a simulated RS485 bus
  (ess23_sim), so that the real drive driver runs against them and produces
  ``/odom`` and TF from their encoder counts;
- the LiDAR, in one of three forms (parameter ``lidar_interface``):
  ``scan``: ``/scan`` (sensor_msgs/LaserScan, frame ``lidar_link``) at 10 Hz,
  360 degrees counter-clockwise from -pi, with self-returns from the struts
  and slot webs, max range as +inf, and optional noise; ``raw``: ``/scan_raw``
  as the STL-27L vendor driver sends it: a beam count that changes with every
  scan, angles from 0 to 360 degrees with the first direction repeated at the
  end, frame ``lidar_raw``, the device's zero direction turned against the
  robot, and NaN where nothing is measured. The real scan normalisation then
  produces ``/scan``; ``serial``: a simulated STL-27L on a pseudo-terminal
  (stl27l_sim), sending the device's own packets, so that the unchanged
  vendor driver reads them and publishes ``/scan_raw`` itself;
- ``/odom`` and TF odom -> base_link at 50 Hz, with optional scale drift
  (``cmd_vel`` form only);
- the IMU, in one of two forms (parameter ``imu_interface``): ``topic``:
  ``/imu/data`` (sensor_msgs/Imu, frame ``imu_link``): yaw rate with bias and
  noise, no orientation; ``modbus``: a simulated HWT601 on its own simulated
  RS485 line (hwt601_sim), mounted upside down, so that the real IMU reader
  runs against it and the yaw-rate aid has to apply the mounting sign;
- ``/joint_states`` for the two wheel joints;
- for tests only: ``/homemy/sim/ground_truth`` (PoseStamped in frame
  ``world``) and ``/homemy/sim/status_json`` (collision, clearance, travel).

The physics runs in its own thread, apart from the ROS executor, so that no
sensor timer can starve it and it cannot starve the sensors (Amadeus lesson:
a starved sensor timer caused constant navigation restarts). Wall-clock
time; no /clock.
"""

from __future__ import annotations

import dataclasses
import json
import math
import signal
import threading
import time

import numpy as np
import rclpy
import yaml
from geometry_msgs.msg import PoseStamped, TransformStamped, Twist
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import SetParametersResult
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu, JointState, LaserScan
from std_msgs.msg import String
from tf2_ros import TransformBroadcaster

from homemy_simulation.arms import ArmFollower
from homemy_simulation.ess23_sim import Ess23Bus, Ess23Motor, PtyBusServer
from homemy_simulation.hwt601_sim import GRAVITY, Hwt601Bus
from homemy_simulation.lidar_faults import EDGES, LOST, with_faults
from homemy_simulation.people import SPEED
from homemy_simulation.stl27l_sim import PtyStream, Stl27lDevice
from homemy_simulation.world import FloorPlanWorld, RobotGeometry


PUSHED_CLEAR_M = 0.015          # nobody pushes the robot closer to anything by hand


def open_world(path, geometry, geometry_data, wheel_radius, mass_file, total_kg, casters_mm="", carries=""):
    """The flat test stand or, for a world file of format 2, the home with physics."""

    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if data.get("format") != 2:
        return FloorPlanWorld.from_file(path, geometry)
    from homemy_simulation.home import Home
    from homemy_simulation.mujoco_world import HomeWorld3D

    if not mass_file:
        raise ValueError("a home in three dimensions needs mass_file")
    with open(mass_file, encoding="utf-8") as handle:
        mass_model = yaml.safe_load(handle)
    if total_kg > 0.0:
        mass_model["total_kg"] = total_kg
    if casters_mm:
        mass_model["casters_mm"] = [float(v) for v in casters_mm.split(",")]
    return HomeWorld3D(Home(data), geometry_data, mass_model, wheel_radius, geometry.wheel_separation, carries=carries)


def yaw_to_quaternion(yaw: float):
    return 0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)


class SimBase(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("homemy_sim_base", **node_options)
        declare = self.declare_parameter
        declare("world_file", "")
        declare("geometry_file", "")
        # Only for homes in three dimensions: the mass table, another total weight (0: the table's), other casters
        # ("30,8": diameter and trail in mm; empty: the table's),
        # and whether the motors follow their ramp registers.
        declare("mass_file", "")
        declare("total_kg", 0.0)
        declare("casters_mm", "")
        declare("carries", "")
        declare("arm_programs", "")         # arms that a program moves, and what stands where they grip: "left:mug" (arms.py)
        declare("motor_ramps", False)
        # So long a motor takes to answer: about 2 ms on the wire at 115200 baud, 1 ms in the motor, 1 ms in the USB adapter if the
        # driver has told it to hurry. An FTDI chip that nobody has told waits for up to 16 ms.
        declare("bus_answer_ms", 4.0)
        declare("cmd_topic", "/cmd_vel")
        declare("cmd_timeout_s", 0.25)
        declare("physics_rate_hz", 100.0)
        declare("odom_rate_hz", 50.0)
        declare("scan_rate_hz", 10.0)
        declare("beams", 720)
        declare("range_max_m", 25.0)
        declare("lidar_noise_m", 0.01)
        declare("lidar_edges", EDGES)       # so often a beam beside an edge ends in the air behind it, and ...
        declare("lidar_lost", LOST)         # ... so many beams bring nothing back (lidar_faults.py), but not in the form "scan": that
        #                                     is what is left after the preparation. Both assumed, not measured
        # "raw" mimics the STL-27L vendor driver, "serial" the device itself; see the module text.
        declare("lidar_interface", "scan")
        declare("lidar_port_link", "")
        # Fault for tests: true = the LiDAR sends nothing, but its device stays.
        declare("lidar_silent", False)
        # Fault for tests: the USB plugs of these devices are out, "drive", "lidar", "imu" or several with commas. The device is really
        # gone then, and comes back under a new name.
        declare("unplugged", "")
        declare("raw_beams_min", 2146)
        declare("raw_beams_max", 2176)
        # Bearing of the simulated device's zero direction in lidar_link.
        declare("lidar_device_yaw_deg", 0.0)
        declare("odom_yaw_scale_error", 0.02)
        declare("odom_length_scale_error", -0.01)
        declare("imu_bias_rps", 0.001)
        declare("imu_noise_rps", 0.002)
        # "topic": /imu/data directly. "modbus": a simulated HWT601 on a pseudo-terminal.
        declare("imu_interface", "topic")
        declare("imu_port_link", "")
        # Faults for tests: the IMU does not answer; it answers with a broken checksum.
        declare("imu_silent", False)
        declare("imu_corrupt", False)
        # Fault for tests: turns the chassis by this many degrees without the
        # wheels turning, like a tile joint or a push. Set again for the next kick.
        declare("yaw_kick_deg", 0.0)
        declare("seed", 7)
        # Optional start pose [x, y, yaw] in the world, e.g. to restart where
        # the robot stood before; empty means the world file's start pose.
        declare("start_pose", [0.0])
        # "cmd_vel": driven by /cmd_vel directly. "modbus": simulated ESS23-RS
        # motors on a pseudo-terminal for the real drive driver.
        declare("drive_interface", "cmd_vel")
        declare("modbus_port_link", "")
        declare("left_motor_id", 1)
        declare("right_motor_id", 2)
        declare("counts_per_motor_revolution", 1000.0)
        declare("gear_ratio", 10.0)
        # The built robot differs a little from its nominal geometry; the
        # driver's odometry, computed with nominal values, is therefore off.
        declare("true_wheel_radius_scale", 0.99)
        declare("true_wheel_separation_scale", 1.02)
        # Fault injection for the drive driver, settable while running:
        # bus_silent cuts the simulated bus; encoder_jump_counts shifts both
        # position counters once; motor_power false is the emergency stop of the
        # prototype, which cuts the power of the motors. Without power somebody
        # can roll the robot by push_m and turn it by push_deg. The motor faults
        # are "", "alarm" and "cut", see Ess23Bus.set_fault.
        declare("bus_silent", False)
        declare("motor_power", True)
        declare("left_motor_fault", "")
        declare("right_motor_fault", "")
        declare("push_m", 0.0)
        declare("push_deg", 0.0)
        declare("encoder_jump_counts", 0)

        def value(name):
            return self.get_parameter(name).value

        world_file, geometry_file = str(value("world_file")), str(value("geometry_file"))
        if not world_file or not geometry_file:
            raise ValueError("world_file and geometry_file are required")
        with open(geometry_file, encoding="utf-8") as handle:
            geometry = yaml.safe_load(handle)
        self.geometry = RobotGeometry.from_yaml_dict(geometry)
        self.wheel_radius = float(geometry["drive_wheels"]["radius"])
        self.drive_interface = str(value("drive_interface"))
        if self.drive_interface not in ("cmd_vel", "modbus"):
            raise ValueError("drive_interface must be cmd_vel or modbus")
        self.bus_server = None
        self.motors = None
        if self.drive_interface == "modbus":
            link = str(value("modbus_port_link"))
            if not link:
                raise ValueError("drive_interface modbus needs modbus_port_link")
            self.wheel_radius *= float(value("true_wheel_radius_scale"))
            self.geometry = dataclasses.replace(
                self.geometry,
                wheel_separation=self.geometry.wheel_separation * float(value("true_wheel_separation_scale")))
            self.gear_ratio = float(value("gear_ratio"))
            self.counts_per_revolution = float(value("counts_per_motor_revolution"))
            # Left motor: positive rpm drives forward. Right motor: mounted
            # mirrored, positive rpm drives backward.
            self.motors = (Ess23Motor(int(value("left_motor_id"))), Ess23Motor(int(value("right_motor_id"))))
            self.motor_signs = (1.0, -1.0)
            self.bus = Ess23Bus(list(self.motors))
            self.bus.set_power(bool(value("motor_power")))          # false: switched on with the emergency stop pressed
            self.bus_server = PtyBusServer(self.bus, link, float(value("bus_answer_ms")) / 1000.0)
        self.world = open_world(world_file, self.geometry, geometry, self.wheel_radius,
                                str(value("mass_file")), float(value("total_kg")), str(value("casters_mm")), str(value("carries")))
        self.physical = hasattr(self.world, "imu")
        self.motor_ramps = bool(value("motor_ramps"))
        if self.motor_ramps and not self.physical:
            # The flat home has a lag of its own in place of the ramps. Both together delayed the wheels twice.
            self.world.tau_up_s = self.world.tau_down_s = 1e-3
        start_pose = [float(v) for v in value("start_pose")]
        if len(start_pose) == 3:
            self.world.place(start_pose)
        elif start_pose != [0.0]:
            raise ValueError("start_pose must be [x, y, yaw]")
        self.cmd_timeout_s = float(value("cmd_timeout_s"))
        self.beams = int(value("beams"))
        self.range_max = float(value("range_max_m"))
        self.lidar_noise = float(value("lidar_noise_m"))
        self.lidar_faults = float(value("lidar_edges")), float(value("lidar_lost"))
        self.yaw_scale = 1.0 + float(value("odom_yaw_scale_error"))
        self.length_scale = 1.0 + float(value("odom_length_scale_error"))
        self.imu_bias = float(value("imu_bias_rps"))
        self.imu_noise = float(value("imu_noise_rps"))
        self.scan_period = 1.0 / float(value("scan_rate_hz"))
        self.rng = np.random.default_rng(int(value("seed")))
        # The simulated serial LiDAR samples from its own thread.
        self.lidar_rng = np.random.default_rng(int(value("seed")) + 2)

        self.lock = threading.Lock()
        self.command = (0.0, 0.0)
        self.command_at = None
        self.odom_pose = np.zeros(3)
        self.last_physics = time.monotonic()
        self.max_gap = 0.0

        self.physics_period = 1.0 / float(value("physics_rate_hz"))
        self.ticks = 0

        self.create_subscription(Twist, str(value("cmd_topic")), self._on_cmd, 10)
        self.create_subscription(String, "/homemy/sim/people_json", self._on_people, 10)
        if str(value("arm_programs")):
            self.arm_follower = ArmFollower(self, str(value("arm_programs")), geometry, self._arms)
        self.lidar_interface = str(value("lidar_interface"))
        if self.lidar_interface not in ("scan", "raw", "serial"):
            raise ValueError("lidar_interface must be 'scan', 'raw', or 'serial'")
        self.raw_beams = (int(value("raw_beams_min")), int(value("raw_beams_max")))
        if not 2 <= self.raw_beams[0] <= self.raw_beams[1]:
            raise ValueError("raw_beams_min and raw_beams_max must satisfy 2 <= min <= max")
        self.lidar_device_yaw = math.radians(float(value("lidar_device_yaw_deg")))
        self.scan_pub = None
        self.lidar_stream = None
        if self.lidar_interface == "serial":
            link = str(value("lidar_port_link"))
            if not link:
                raise ValueError("lidar_interface serial needs lidar_port_link")
            self.lidar_stream = PtyStream(Stl27lDevice(self._sample_lidar, seed=int(value("seed")) + 1), link)
            self.lidar_stream.silent = bool(value("lidar_silent"))
        else:
            self.scan_pub = self.create_publisher(
                LaserScan, "/scan" if self.lidar_interface == "scan" else "/scan_raw", qos_profile_sensor_data
            )
        self.add_on_set_parameters_callback(self._on_fault_parameters)
        self.odom_pub = self.create_publisher(Odometry, "/odom", 10)
        self.imu_interface = str(value("imu_interface"))
        if self.imu_interface not in ("topic", "modbus"):
            raise ValueError("imu_interface must be 'topic' or 'modbus'")
        self.kick_remaining = 0.0
        self.kick_rate = 0.0
        self.imu_pub = None
        self.imu_bus = None
        self.imu_server = None
        self.imu_rng = np.random.default_rng(int(value("seed")) + 3)
        if self.imu_interface == "modbus":
            link = str(value("imu_port_link"))
            if not link:
                raise ValueError("imu_interface modbus needs imu_port_link")
            self.imu_bus = Hwt601Bus(self._sample_imu)
            self.imu_bus.silent = bool(value("imu_silent"))
            self.imu_bus.corrupt = bool(value("imu_corrupt"))
            self.imu_server = PtyBusServer(self.imu_bus, link)
        else:
            self.imu_pub = self.create_publisher(Imu, "/imu/data", qos_profile_sensor_data)
        self.joint_pub = self.create_publisher(JointState, "/joint_states", 10)
        self.truth_pub = self.create_publisher(PoseStamped, "/homemy/sim/ground_truth", 10)
        self.status_pub = self.create_publisher(String, "/homemy/sim/status_json", 10)
        self.state_pub = self.create_publisher(String, "/homemy/sim/state_json", 10) if self.physical else None
        self.asked = (0.0, 0.0)
        self.tf = TransformBroadcaster(self)

        self.create_timer(1.0 / float(value("odom_rate_hz")), self._odometry)
        if self.scan_pub is not None:
            self.create_timer(self.scan_period, self._scan)
        self.create_timer(0.5, self._status)
        self.running = True
        self.physics_thread = threading.Thread(target=self._physics_loop, daemon=True)
        self.physics_thread.start()
        self.get_logger().warning(
            f"SIMULATION: test stand with world {world_file}; start pose "
            f"{[round(float(v), 3) for v in self.world.pose]}; drive interface {self.drive_interface}."
        )
        if self.bus_server is not None:
            self.get_logger().warning(
                f"SIMULATION: simulated ESS23-RS motors on {self.bus_server.link_path} -> {self.bus_server.device}.")
        if self.lidar_stream is not None:
            self.get_logger().warning(
                f"SIMULATION: simulated STL-27L on {self.lidar_stream.link_path} -> "
                f"{self.lidar_stream.device_path}.")
        if self.imu_server is not None:
            self.get_logger().warning(
                f"SIMULATION: simulated HWT601 on {self.imu_server.link_path} -> {self.imu_server.device}.")

    def _on_cmd(self, message: Twist) -> None:
        command = (float(message.linear.x), float(message.angular.z))
        if not all(math.isfinite(c) for c in command):
            self.get_logger().error("Non-finite drive command ignored.")
            return
        with self.lock:
            self.command = command
            self.command_at = time.monotonic()

    def _physics_loop(self) -> None:
        with self.lock:
            self.last_physics = time.monotonic()  # do not count the node's start-up as a gap
        next_tick = time.monotonic()
        while self.running:
            next_tick += self.physics_period
            self._physics()
            delay = next_tick - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            else:
                next_tick = time.monotonic()

    def destroy_node(self):
        self.running = False
        if self.physics_thread.is_alive():
            self.physics_thread.join(timeout=1.0)
        if self.bus_server is not None:
            self.bus_server.close()
        if self.lidar_stream is not None:
            self.lidar_stream.close()
        if self.imu_server is not None:
            self.imu_server.close()
        return super().destroy_node()

    def _arms(self, carries: str, reaching: dict) -> None:
        with self.lock:
            self.world.carry(carries, reaching)

    def _on_people(self, message: String) -> None:
        """{"name", "way": [[x, y], ...], "speed": m/s, "face": rad}: this person of the world file sets off now."""

        try:
            order = json.loads(message.data)
            with self.lock:
                person = next(p for p in self.world.people if p.name == order["name"])
                person.go(order["way"], float(order.get("speed", SPEED)), order.get("face"))
        except (ValueError, KeyError, TypeError, AttributeError, StopIteration) as error:
            self.get_logger().error(f"SIMULATION: nobody can do that: {message.data} ({error!r})")

    def _on_fault_parameters(self, parameters):
        for parameter in parameters:
            if parameter.name == "lidar_silent" and self.lidar_stream is not None:
                self.lidar_stream.silent = bool(parameter.value)
                self.get_logger().warning(f"SIMULATION: LiDAR silent = {self.lidar_stream.silent}.")
            elif parameter.name == "unplugged":
                refused = self._unplug(str(parameter.value))
                if refused:
                    return SetParametersResult(successful=False, reason=refused)
                self.get_logger().warning(f"SIMULATION: unplugged = {parameter.value!r}.")
            elif parameter.name == "imu_silent" and self.imu_bus is not None:
                self.imu_bus.silent = bool(parameter.value)
                self.get_logger().warning(f"SIMULATION: IMU silent = {self.imu_bus.silent}.")
            elif parameter.name == "imu_corrupt" and self.imu_bus is not None:
                self.imu_bus.corrupt = bool(parameter.value)
                self.get_logger().warning(f"SIMULATION: IMU corrupt = {self.imu_bus.corrupt}.")
            elif parameter.name == "yaw_kick_deg" and float(parameter.value) != 0.0:
                with self.lock:
                    self.kick_remaining += math.radians(float(parameter.value))
                self.get_logger().warning(f"SIMULATION: chassis kicked by {float(parameter.value)} degrees.")
            elif self.bus_server is None:
                continue
            elif parameter.name == "bus_silent":
                self.bus.silent = bool(parameter.value)
                self.get_logger().warning(f"SIMULATION: bus silent = {self.bus.silent}.")
            elif parameter.name == "motor_power":
                self.bus.set_power(bool(parameter.value))
                self.get_logger().warning(f"SIMULATION: motor power = {self.bus.power}.")
            elif parameter.name in ("left_motor_fault", "right_motor_fault"):
                try:
                    self.bus.set_fault(self.motors[parameter.name == "right_motor_fault"].motor_id, str(parameter.value))
                except ValueError as error:
                    return SetParametersResult(successful=False, reason=str(error))
                self.get_logger().warning(f"SIMULATION: {parameter.name} = {parameter.value!r}.")
            elif parameter.name in ("push_m", "push_deg") and float(parameter.value) != 0.0:
                refused = self._push(**{parameter.name: float(parameter.value)})
                if refused:
                    return SetParametersResult(successful=False, reason=refused)
                self.get_logger().warning(f"SIMULATION: somebody pushes the robot, {parameter.name} = {float(parameter.value)}.")
            elif parameter.name == "encoder_jump_counts" and int(parameter.value) != 0:
                with self.bus.lock:
                    for motor in self.motors:
                        motor.offset_counts += int(parameter.value)
                self.get_logger().warning(f"SIMULATION: encoder counters jumped by {int(parameter.value)}.")
        return SetParametersResult(successful=True)

    def _unplug(self, names: str) -> str:
        """The USB plugs of these devices are out, all others are in. Returns why it is not possible, or ""."""

        plugs = {"drive": "bus_server", "lidar": "lidar_stream", "imu": "imu_server"}
        out = {name.strip() for name in names.split(",") if name.strip()}
        if missing := [name for name in out if getattr(self, plugs.get(name, ""), None) is None]:
            return f"no USB plug here: {', '.join(missing)}"
        for name, attribute in plugs.items():
            port = getattr(self, attribute)
            if name in out:
                port.close()
            elif port is not None and port.closed:
                setattr(self, attribute, port.again())
        return ""

    def _push(self, push_m: float = 0.0, push_deg: float = 0.0) -> str:
        """Somebody moves the robot by hand; its wheels report nothing of that. Returns why it is not possible, or ""."""

        if self.bus.power:
            return "the motors hold the wheels"
        with self.lock:
            x, y, yaw = self.world.pose
            nearest, self.world.minimum_clearance = self.world.minimum_clearance, math.inf
            try:
                self.world.place((x + push_m * math.cos(yaw), y + push_m * math.sin(yaw), yaw + math.radians(push_deg)), in_a_door=True)
                if self.world.minimum_clearance < PUSHED_CLEAR_M:
                    raise ValueError("nobody pushes it so close to something")
            except ValueError as error:
                self.world.place((x, y, yaw), in_a_door=True)
                return str(error)
            finally:
                self.world.minimum_clearance = min(nearest, self.world.minimum_clearance)
        return ""

    def _motor_command(self):
        """(v, w) the simulated motors are asking for, from their setpoints."""

        metres_per_revolution = 2.0 * math.pi * self.wheel_radius
        with self.bus.lock:
            now = time.monotonic()
            targets = [motor.advance(now) if self.motor_ramps else motor.target_rpm() for motor in self.motors]
            self.asked = tuple(motor.target_rpm() for motor in self.motors)
        left, right = (
            sign * rpm / self.gear_ratio * metres_per_revolution / 60.0
            for sign, rpm in zip(self.motor_signs, targets))
        return (left + right) / 2.0, (right - left) / self.geometry.wheel_separation

    def _update_motor_feedback(self) -> None:
        """Write encoder counts and actual speeds into the simulated motors."""

        metres_per_revolution = 2.0 * math.pi * self.wheel_radius
        v, w = self.world.velocity
        half = self.geometry.wheel_separation / 2.0
        speeds, now = (v - w * half, v + w * half), time.monotonic()
        with self.bus.lock:
            for motor, sign, metres, speed in zip(self.motors, self.motor_signs, self.world.wheel_angles, speeds):
                revolutions = sign * metres / metres_per_revolution * self.gear_ratio
                motor.position_counts = int(round(revolutions * self.counts_per_revolution)) + motor.offset_counts
                motor.speed_rpm = sign * speed / metres_per_revolution * 60.0 * self.gear_ratio
                motor.counts_per_s, motor.fed_at = motor.speed_rpm / 60.0 * self.counts_per_revolution, now

    def _physics(self) -> None:
        now = time.monotonic()
        with self.lock:
            span = now - self.last_physics
            self.last_physics = now
            self.max_gap = max(self.max_gap, span)
            if self.motors is not None:
                command = self._motor_command()  # no watchdog: motors keep their setpoint
            else:
                fresh = self.command_at is not None and now - self.command_at <= self.cmd_timeout_s
                command = self.command if fresh else (0.0, 0.0)
            before = self.world.pose.copy()
            self.world.integrate_span(command, min(span, 0.5))
            after = self.world.pose.copy()
            # A kick turns the chassis without the wheels; after "after", so
            # that neither the encoders nor the simple odometry see it.
            self.kick_rate = 0.0
            if self.kick_remaining != 0.0 and self.physical:
                self.kick_remaining = 0.0
                self.get_logger().error("SIMULATION: a home with physics has no yaw kick.")
            if self.kick_remaining != 0.0 and span > 0.0:
                step = math.copysign(min(abs(self.kick_remaining), 0.35 * min(span, 0.5)), self.kick_remaining)
                self.kick_remaining -= step
                self.kick_rate = step / min(span, 0.5)
                self.world.pose[2] = math.atan2(
                    math.sin(self.world.pose[2] + step), math.cos(self.world.pose[2] + step))
            if self.motors is not None:
                self._update_motor_feedback()
            # Odometry: the same motion seen through scale errors of the encoders.
            dx, dy = after[0] - before[0], after[1] - before[1]
            c, s = math.cos(before[2]), math.sin(before[2])
            forward = (c * dx + s * dy) * self.length_scale
            dyaw = math.atan2(math.sin(after[2] - before[2]), math.cos(after[2] - before[2])) * self.yaw_scale
            ox, oy, oyaw = self.odom_pose
            mid = oyaw + dyaw / 2.0
            self.odom_pose[:] = (ox + forward * math.cos(mid), oy + forward * math.sin(mid),
                                 math.atan2(math.sin(oyaw + dyaw), math.cos(oyaw + dyaw)))

    def _odometry(self) -> None:
        stamp = self.get_clock().now().to_msg()
        with self.lock:
            x, y, yaw = self.odom_pose
            v, w = self.world.velocity
            truth = self.world.pose.copy()
            wheels = self.world.wheel_angles.copy()
        qx, qy, qz, qw = yaw_to_quaternion(yaw)
        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = "odom"
        odom.child_frame_id = "base_link"
        odom.pose.pose.position.x, odom.pose.pose.position.y = float(x), float(y)
        odom.pose.pose.orientation.z, odom.pose.pose.orientation.w = qz, qw
        odom.twist.twist.linear.x = float(v) * self.length_scale
        odom.twist.twist.angular.z = float(w) * self.yaw_scale
        for i, variance in zip((0, 7, 35), (1e-3, 1e-3, 3e-3)):
            odom.pose.covariance[i] = variance
            odom.twist.covariance[i] = variance
        if self.motors is None:
            # With simulated motors the real drive driver publishes odometry and TF.
            self.odom_pub.publish(odom)
            transform = TransformStamped()
            transform.header = odom.header
            transform.child_frame_id = "base_link"
            transform.transform.translation.x, transform.transform.translation.y = float(x), float(y)
            transform.transform.rotation.z, transform.transform.rotation.w = qz, qw
            self.tf.sendTransform(transform)

        if self.imu_pub is not None:
            imu = Imu()
            imu.header.stamp = stamp
            imu.header.frame_id = "imu_link"
            imu.orientation_covariance[0] = -1.0  # the HWT601 yaw input carries no absolute heading
            imu.angular_velocity.z = float(w + self.imu_bias + self.rng.normal(0.0, self.imu_noise))
            imu.angular_velocity_covariance[8] = self.imu_noise ** 2
            imu.linear_acceleration.z = 9.81
            self.imu_pub.publish(imu)

        self.ticks += 1
        if self.ticks % 2:
            return  # wheel joints and ground truth at half the odometry rate

        joints = JointState()
        joints.header.stamp = stamp
        joints.name = ["left_wheel_joint", "right_wheel_joint"]
        joints.position = [float(wheels[0] / self.wheel_radius), float(wheels[1] / self.wheel_radius)]
        self.joint_pub.publish(joints)

        pose = PoseStamped()
        pose.header.stamp = stamp
        pose.header.frame_id = "world"
        pose.pose.position.x, pose.pose.position.y = float(truth[0]), float(truth[1])
        _, _, tz, tw = yaw_to_quaternion(truth[2])
        pose.pose.orientation.z, pose.pose.orientation.w = tz, tw
        self.truth_pub.publish(pose)
        if self.state_pub is not None:
            self._state(truth)

    def _state(self, axle) -> None:
        """Everything the drive recorder wants to know about the robot, at 25 Hz."""

        with self.lock:
            world = self.world
            (pitch, roll), centre, (v, w) = world.tilt, world.centre.copy(), world.body_velocity
            clearance, nearest = min(world.clearance(), world.clearance_to_people())
            people, beside_people = [person.state() for person in world.people], world.nearest_to_a_person
            wheels, travel, touched = world.wheel_angles.copy(), world.travel, world.touched if world.collision else ""
            metres = 2.0 * math.pi * self.wheel_radius / 60.0 / (self.gear_ratio if self.motors else 1.0)
            left, right = ((sign * rpm * metres for sign, rpm in zip(self.motor_signs, self.asked)) if self.motors
                           else (self.command[0], self.command[0]))
        self.state_pub.publish(String(data=json.dumps({
            "time": time.time(), "x": round(float(centre[0]), 4), "y": round(float(centre[1]), 4), "yaw": round(float(axle[2]), 5),
            "height": round(float(centre[2]), 5), "pitch": round(pitch, 5), "roll": round(roll, 5), "v": round(v, 4), "w": round(w, 4),
            "v_asked": round((left + right) / 2, 4), "w_asked": round((right - left) / self.geometry.wheel_separation, 4),
            "wheels": [round(float(a) / self.wheel_radius, 4) for a in wheels], "clearance": round(clearance, 4),
            "nearest": nearest, "travel": round(travel, 3), "touched": touched,
            **({"people": people, "beside_people": round(min(beside_people, 99.0), 4)} if people else {})})))

    def _scan(self) -> None:
        if self.lidar_interface == "raw":
            self._scan_raw()
            return
        with self.lock:
            angles, ranges = self.world.laser(self.beams, self.range_max, self.lidar_noise, self.rng)
        scan = LaserScan()
        scan.header.stamp = self.get_clock().now().to_msg()
        scan.header.frame_id = "lidar_link"
        scan.angle_min = float(angles[0])
        scan.angle_increment = float(2 * math.pi / self.beams)
        scan.angle_max = float(angles[-1])
        scan.scan_time = self.scan_period
        scan.time_increment = self.scan_period / self.beams
        scan.range_min = 0.03
        scan.range_max = self.range_max
        ranges = np.where(ranges >= self.range_max, np.inf, ranges)
        scan.ranges = ranges.astype(float).tolist()
        self.scan_pub.publish(scan)

    def _sample_imu(self):
        """What the simulated HWT601 measures, in its own axes.

        It is mounted upside down (turned about its x axis): its z axis
        points down, its y axis to the robot's right. A turn of the robot to
        the left is therefore a negative rate on the sensor's z axis.
        """

        if self.physical:
            with self.lock:
                force, rate = self.world.imu()
            noise = self.imu_rng.normal(0.0, self.imu_noise, 3)
            return ((float(force[0]), -float(force[1]), -float(force[2])),
                    (float(rate[0] + noise[0]), -float(rate[1] + noise[1]), -float(rate[2] + self.imu_bias + noise[2])))
        with self.lock:
            yaw_rate = float(self.world.velocity[1]) + self.kick_rate
        measured = yaw_rate + self.imu_bias + float(self.imu_rng.normal(0.0, self.imu_noise))
        noise = self.imu_rng.normal(0.0, self.imu_noise, 2)
        return (0.0, 0.0, -GRAVITY), (float(noise[0]), float(noise[1]), -measured)

    def _sample_lidar(self, device_angles: np.ndarray) -> np.ndarray:
        """Ranges for the simulated device: angles counter-clockwise in the device's frame."""

        with self.lock:
            _, ranges = self.world.laser(
                maximum=self.range_max, noise_m=self.lidar_noise, rng=self.lidar_rng,
                angles=np.asarray(device_angles) + self.lidar_device_yaw,
            )
        ranges = with_faults(ranges, self.range_max, self.lidar_rng, *self.lidar_faults)
        return np.where(ranges >= self.range_max, np.nan, ranges)

    def _scan_raw(self) -> None:
        """A scan as the STL-27L vendor driver publishes it (ldlidar_stl_ros2 demo.cpp)."""

        beams = int(self.rng.integers(self.raw_beams[0], self.raw_beams[1] + 1))
        increment = 2 * math.pi / (beams - 1)
        device_angles = np.arange(beams) * increment
        with self.lock:
            _, ranges = self.world.laser(
                maximum=self.range_max, noise_m=self.lidar_noise, rng=self.rng,
                angles=device_angles + self.lidar_device_yaw,
            )
        ranges = with_faults(ranges, self.range_max, self.rng, *self.lidar_faults)
        scan = LaserScan()
        scan.header.stamp = self.get_clock().now().to_msg()
        scan.header.frame_id = "lidar_raw"
        scan.angle_min = 0.0
        scan.angle_max = float(2 * math.pi)
        scan.angle_increment = float(increment)
        scan.scan_time = self.scan_period
        scan.time_increment = self.scan_period / (beams - 1)
        scan.range_min = 0.02
        scan.range_max = self.range_max
        ranges = np.where(ranges >= self.range_max, np.nan, ranges)
        scan.ranges = ranges.astype(float).tolist()
        scan.intensities = np.where(np.isnan(ranges), np.nan, 200.0).tolist()
        self.scan_pub.publish(scan)

    def _status(self) -> None:
        with self.lock:
            payload = {
                "collision": bool(self.world.collision),
                "minimum_clearance_m": None if math.isinf(self.world.minimum_clearance)
                else round(float(self.world.minimum_clearance), 4),
                "travel_m": round(float(self.world.travel), 3),
                "pose": [round(float(v), 4) for v in self.world.pose],
                "room": self.world.room_of(self.world.pose[:2]),
                "max_physics_gap_s": round(self.max_gap, 4),
                "drive_interface": self.drive_interface,
                "bus_requests": None if self.motors is None else self.bus.requests,
                "bus_crc_errors": None if self.motors is None else self.bus.crc_errors,
                "imu_requests": None if self.imu_bus is None else self.imu_bus.requests,
                "imu_non_read_requests": None if self.imu_bus is None else self.imu_bus.non_read_requests,
            }
        self.status_pub.publish(String(data=json.dumps(payload)))


def main(args=None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = SimBase()
        rclpy.spin(node, EventsExecutor())
    except KeyboardInterrupt:
        pass
    finally:
        signal.alarm(10)            # not gone by then? Linux ends it, so that it starts anew (docs/decisions/2026-12-27-cheaper-waiting.md)
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
