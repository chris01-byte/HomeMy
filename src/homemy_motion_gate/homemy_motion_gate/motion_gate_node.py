"""ROS node of the motion gate.

Subscribes to every input of contracts/ros/motion-gate.md, decides with
gate_core and protection_core, and publishes the drive command on
``/cmd_vel`` at a fixed rate: the gated command when open, zero otherwise.
The fixed rate keeps the drive watchdog fed with an explicit zero.
"""

from __future__ import annotations

import json
import math
import time
from collections import deque
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
import rclpy
import yaml
from diagnostic_msgs.msg import DiagnosticStatus
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    QoSProfile,
    ReliabilityPolicy,
    qos_profile_sensor_data,
)
from sensor_msgs.msg import JointState, LaserScan
from std_msgs.msg import Bool, Float32, Header, String
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformException, TransformListener

from homemy_motion_gate.arms_core import ArmPoses
from homemy_motion_gate.behind_the_struts import BehindTheStruts
from homemy_motion_gate.real_way import RealWay
from homemy_motion_gate.gate_core import (
    AFTER_ESTOP,
    AFTER_MOTOR_FAULT,
    AFTER_POWER_LOSS,
    MODE_MISSION,
    WHEELS,
    GateConfig,
    GateInputs,
    ModeLimits,
    MotionGate,
    PowerCut,
    Stamped,
    fresh,
    hands_ahead,
    protected,
    select_mode,
    wheels_have_power,
)
from homemy_motion_gate.protection_core import FootprintGuard, Outline, SteadyScan, scan_to_points

LATCHED = QoSProfile(
    depth=1,
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
)


def load_outline(geometry_file: str, carrying: bool = False) -> Outline:
    """carrying: with a hand ahead of each arm."""

    with open(geometry_file, encoding="utf-8") as handle:
        geometry = yaml.safe_load(handle)
    outline, arms = geometry["base_outline"], geometry.get("hanging_arms")
    hands = tuple((float(x), float(y)) for x, y in geometry["carrying_hands"]["outline"]) if carrying else ()
    return Outline(
        x_min=float(outline["x_min"]),
        x_max=float(outline["x_max"]),
        y_half=float(outline["y_half"]),
        corner_radius=float(outline["corner_radius"]),
        arms=(float(arms["x_min"]), float(arms["x_max"]), float(arms["y_outer"])) if arms else None,
        hands=hands,
    )


def load_arm_poses(geometry_file: str) -> ArmPoses:
    with open(geometry_file, encoding="utf-8") as handle:
        return ArmPoses(yaml.safe_load(handle)["arm_poses"])


class MotionGateNode(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("motion_gate", **node_options)
        declare = self.declare_parameter
        declare("geometry_file", "")
        declare("base_frame", "base_link")
        declare("output_topic", "/cmd_vel")
        declare("status_topic", "/homemy/motion_gate/status_json")
        declare("teleop_topic", "/homemy/cmd_vel/teleop")
        declare("app_pad_topic", "")                # /homemy/cmd_vel/app_pad: the direction pad in the app
        declare("app_pad_link_topic", "/homemy/app_pad/link")
        declare("nav_topic", "/homemy/cmd_vel/nav")
        declare("mapping_active_topic", "/homemy/mapping_mode/active")
        declare("mission_drive_active_topic", "/homemy/mission/drive_active")
        declare("lifecycle_state_topic", "/homemy/lifecycle/state")
        declare("estop_topic", "/homemy/safety/estop")
        declare("drive_state_topic", "/homemy/drivebase/state_json")
        declare("controller_link_topic", "")       # /homemy/controller/link: who drives by hand must be heard
        declare("pmu_status_topic", "")             # /pmu/status on a robot with a PMU
        declare("pmu_drive_stop_now_service", "/pmu/drive_stop_now")        # takes the power from wheels and lift
        declare("pmu_stop_now_service", "/pmu/motion_stop_now")             # and this one from the arms too
        declare("localization_ready_topic", "/homemy/localization/ready")
        declare("steers_by_edge_topic", "/table_approach/steers")
        declare("scan_topic", "/scan_masked")
        declare("odom_topic", "/odom")              # only for what has just got behind a strut of the LiDAR (behind_the_struts.py) ...
        declare("real_way_topic", "/homemy/localization/real_way")  # the same: how far the robot has really come, although its wheels slip
        declare("moved_topic", "/homemy/localization/moved")        # ... until somebody has moved the robot
        declare("publish_rate_hz", 20.0)
        declare("status_period_s", 0.5)
        declare("mapping_max_linear_mps", 0.20)
        declare("mapping_max_angular_rps", 0.70)
        declare("mission_max_linear_mps", 0.25)
        declare("mission_max_angular_rps", 0.60)
        declare("mode_timeout_s", 1.5)
        declare("lifecycle_timeout_s", 3.0)
        declare("estop_timeout_s", 1.0)
        declare("command_timeout_s", 0.25)
        declare("app_pad_timeout_s", 0.2)
        declare("controller_link_timeout_s", 0.2)
        declare("localization_timeout_s", 1.0)
        declare("steers_by_edge_timeout_s", 0.3)
        declare("scan_timeout_s", 0.3)
        declare("drive_timeout_s", 1.0)
        # Later than the guard of the drive program, which ends a hanging one after 0.7 s and stops the motors itself.
        declare("power_cut_after_s", 1.5)
        declare("pmu_timeout_s", 1.0)
        declare("clear_time_s", 0.5)
        declare("protect_manual_driving", True)
        declare("protection_margin_m", 0.05)
        declare("protection_horizon_s", 1.0)
        declare("protection_min_lookahead_m", 0.05)
        declare("protection_min_points", 2)
        declare("protection_scans", 3)              # a beam counts as the mean of so many scans that measured almost the same ...
        declare("protection_scans_apart_m", 0.020)
        declare("protection_neighbours", 6)         # ... and of so many beams on each side
        declare("protection_neighbours_apart_m", 0.010)
        declare("door_side_margin_topic", "/homemy/door_path/side_margin")
        declare("door_leans_topic", "/homemy/door_path/leans")
        declare("door_side_margin_min_m", 0.03)
        declare("door_side_margin_max_linear_mps", 0.05)
        declare("door_side_margin_timeout_s", 0.5)
        declare("door_path_leads_topic", "/homemy/door_path/leads")
        declare("door_path_timeout_s", 1.0)
        declare("arm_joint_topics", [""])
        declare("arms_timeout_s", 0.5)
        declare("hands_ahead_topic", "/homemy/motion_gate/hands_ahead")

        def value(name):
            return self.get_parameter(name).value

        geometry_file = str(value("geometry_file"))
        if not geometry_file:
            raise ValueError("geometry_file is required: the outline comes from the robot model")
        self.guard = FootprintGuard(
            load_outline(geometry_file),
            margin_m=float(value("protection_margin_m")),
            horizon_s=float(value("protection_horizon_s")),
            min_lookahead_m=float(value("protection_min_lookahead_m")),
            min_points=int(value("protection_min_points")),
        )
        self.steady = SteadyScan(int(value("protection_scans")), float(value("protection_scans_apart_m")),
                                 int(value("protection_neighbours")), float(value("protection_neighbours_apart_m")))
        arm_topics = [str(topic) for topic in value("arm_joint_topics") if topic]
        self.outlines = {carrying: load_outline(geometry_file, carrying) if carrying else self.guard.outline for carrying in (False, bool(arm_topics))}
        self.gate = MotionGate(
            GateConfig(
                mapping_limits=ModeLimits(
                    float(value("mapping_max_linear_mps")), float(value("mapping_max_angular_rps"))
                ),
                mission_limits=ModeLimits(
                    float(value("mission_max_linear_mps")), float(value("mission_max_angular_rps"))
                ),
                mode_timeout_s=float(value("mode_timeout_s")),
                lifecycle_timeout_s=float(value("lifecycle_timeout_s")),
                estop_timeout_s=float(value("estop_timeout_s")),
                command_timeout_s=float(value("command_timeout_s")),
                app_pad_timeout_s=float(value("app_pad_timeout_s")),
                controller_link_timeout_s=float(value("controller_link_timeout_s")),
                localization_timeout_s=float(value("localization_timeout_s")),
                steers_by_edge_timeout_s=float(value("steers_by_edge_timeout_s")),
                scan_timeout_s=float(value("scan_timeout_s")),
                door_path_timeout_s=float(value("door_path_timeout_s")),
                drive_timeout_s=float(value("drive_timeout_s")),
                clear_time_s=float(value("clear_time_s")),
                protect_manual_driving=bool(value("protect_manual_driving")),
                with_controller_link=bool(value("controller_link_topic")),
                with_pmu=bool(value("pmu_status_topic")),
                pmu_timeout_s=float(value("pmu_timeout_s")),
                with_arms=bool(arm_topics),
                arms_timeout_s=float(value("arms_timeout_s")),
            )
        )
        if not self.gate.config.protect_manual_driving:
            self.get_logger().warning("Driving by hand has no collision protection (protect_manual_driving: false).")
        if not self.gate.config.with_controller_link:
            self.get_logger().warning("After a silent radio loss a held direction goes on for up to 20 s (no controller_link_topic).")
        self.door_side_min, self.door_side_timeout = float(value("door_side_margin_min_m")), float(value("door_side_margin_timeout_s"))
        self.door_side_speed = float(value("door_side_margin_max_linear_mps"))
        if not 0.0 < self.door_side_min <= self.guard.margin_m:
            raise ValueError("door_side_margin_min_m must be positive and not above protection_margin_m")
        self.door_side: Optional[Stamped] = None
        self.door_leans: Optional[Stamped] = None       # driving on, the robot will lean by as much as door_side
        self.base_frame = str(value("base_frame"))
        self.inputs = GateInputs()
        self.drive_events: dict = {}            # when what happened to the motors, as the drive reports it, None: nothing so far
        self.turning = False                    # a motor was told to turn and has not confirmed a stop since
        self.stop_note: Optional[Tuple[str, int]] = None            # where the guard of the drive writes, and for which program
        self.power_cut = PowerCut(drive_timeout_s=float(value("power_cut_after_s")))
        self.wheels_have_power: Optional[Stamped] = None            # as the PMU says
        self.estop_seq = ""                     # the number of the last emergency stop in the log of the PMU, "": not heard yet
        self.points = np.empty((0, 2))
        self.struts, self.wheels = BehindTheStruts(), deque(maxlen=200)         # the wheels: (when, x, y, yaw)
        self.way = RealWay()                    # what it has seen before stays where it is, also when the wheels slip
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.sensor_pose: Optional[Tuple[str, float, float, float]] = None
        self.last_summary = None
        self.last_status_at = 0.0
        self.status_period_s = float(value("status_period_s"))

        self.output = self.create_publisher(Twist, str(value("output_topic")), 10)
        self.status = self.create_publisher(String, str(value("status_topic")), LATCHED)
        self.hands, self.hands_pub = None, self.create_publisher(Bool, str(value("hands_ahead_topic")), LATCHED)
        if arm_topics:
            self.arm_poses = load_arm_poses(geometry_file)
            self.inputs.arms = {topic: None for topic in arm_topics}
            for topic in arm_topics:
                self.create_subscription(JointState, topic, lambda message, arm=topic: self._on_arm(arm, message), qos_profile_sensor_data)
                self.create_subscription(String, topic.rsplit("/", 1)[0] + "/arm/waechter", lambda message, arm=topic: self._on_arm_guard(arm, message),
                                         LATCHED)

        self.create_subscription(Twist, str(value("teleop_topic")), self._on_teleop, 10)
        if value("app_pad_topic"):
            self.create_subscription(Twist, str(value("app_pad_topic")), self._on_app_pad, 10)
            self.create_subscription(Bool, str(value("app_pad_link_topic")), self._setter("app_pad_link"), 10)
        self.create_subscription(Twist, str(value("nav_topic")), self._on_nav, 10)
        self.create_subscription(Bool, str(value("mapping_active_topic")), self._setter("mapping_active"), LATCHED)
        self.create_subscription(
            Bool, str(value("mission_drive_active_topic")), self._setter("mission_drive_active"), LATCHED
        )
        self.create_subscription(String, str(value("lifecycle_state_topic")), self._on_lifecycle, LATCHED)
        self.create_subscription(Bool, str(value("estop_topic")), self._on_estop, 10)
        self.create_subscription(String, str(value("drive_state_topic")), self._on_drive, 1)
        if self.gate.config.with_controller_link:
            self.create_subscription(Bool, str(value("controller_link_topic")), self._setter("controller_link"), 10)
        if self.gate.config.with_pmu:
            self.create_subscription(DiagnosticStatus, str(value("pmu_status_topic")), self._on_pmu, 10)
            self.drive_stop_now = self.create_client(Trigger, str(value("pmu_drive_stop_now_service")))
            self.stop_now = self.create_client(Trigger, str(value("pmu_stop_now_service")))
        self.create_subscription(
            Bool, str(value("localization_ready_topic")), self._setter("localization_ready"), 10
        )
        self.create_subscription(Bool, str(value("steers_by_edge_topic")), self._setter("steers_by_edge"), 10)
        self.create_subscription(Float32, str(value("door_side_margin_topic")), self._on_door_side, 10)
        self.create_subscription(Bool, str(value("door_leans_topic")), self._on_door_leans, 10)
        self.create_subscription(Bool, str(value("door_path_leads_topic")), self._setter("door_path_leads"), 10)
        self.create_subscription(Odometry, str(value("odom_topic")), self._on_odom, QoSProfile(depth=50, reliability=ReliabilityPolicy.BEST_EFFORT))
        self.create_subscription(PoseStamped, str(value("real_way_topic")), self._on_real_way, 5)
        self.create_subscription(Header, str(value("moved_topic")), lambda _: self.struts.forget(), 10)
        self.create_subscription(LaserScan, str(value("scan_topic")), self._on_scan, qos_profile_sensor_data)

        rate = float(value("publish_rate_hz"))
        if not (math.isfinite(rate) and rate > 0):
            raise ValueError("publish_rate_hz must be positive")
        self.create_timer(1.0 / rate, self._tick, clock=Clock(clock_type=ClockType.STEADY_TIME))

    @staticmethod
    def _now() -> float:
        return time.monotonic()

    def _setter(self, field_name):
        def callback(message: Bool) -> None:
            setattr(self.inputs, field_name, Stamped(bool(message.data), self._now()))

        return callback

    def _on_estop(self, message: Bool) -> None:
        self.inputs.estop_pressed = Stamped(bool(message.data), self._now())
        if message.data:
            self.gate.stopped(AFTER_ESTOP)          # now: it may be released before the next cycle

    def _on_drive(self, message: String) -> None:
        """The drive notices what nobody else can see: that its motors had no power, which is all that the switch of the prototype
        does, that one does not turn as told, and that one does not even answer the stop.

        With a PMU new power says nothing: every enable gives it, and it would end the order that asked for it.
        """

        try:
            state = json.loads(message.data)
            ready = state.get("ready")
        except (ValueError, AttributeError):
            return
        if isinstance(ready, bool):
            self.inputs.drive_ready = Stamped(ready, self._now())
        self.inputs.drive_cannot_stop, self.turning = bool(state.get("cannot_stop")), bool(state.get("turning"))
        note, program = state.get("stop_note"), state.get("pid")
        self.stop_note = (note, program) if isinstance(note, str) and isinstance(program, int) else None
        if self._happened("power", state.get("motors_on_since")) and not self.gate.config.with_pmu:
            self.gate.stopped(AFTER_POWER_LOSS)
        if self._happened("fault", state.get("motor_fault_since")):
            self.gate.stopped(AFTER_MOTOR_FAULT)

    def _happened(self, what: str, since) -> bool:
        """Has it happened since the drive was heard last? The first time that is heard may be an old one."""

        before = self.drive_events.get(what, "unheard")
        if since is not None or before == "unheard":
            self.drive_events[what] = since
        return since is not None and before not in ("unheard", since)

    def _cut_the_power_if_nothing_else_helps(self, now: float) -> None:
        power = self.wheels_have_power.value if fresh(self.wheels_have_power, now, self.gate.config.pmu_timeout_s) else None
        drive = self.inputs.drive_ready
        if self.turning and drive and now - drive.received_at > 0.1:
            self._ask_the_guard_of_the_motors()
        what = self.power_cut.step(now, self.inputs.drive_cannot_stop, self.turning, drive.received_at if drive else None, power)
        if not what:
            return
        if what == WHEELS and self.drive_stop_now.service_is_ready():
            self.drive_stop_now.call_async(Trigger.Request()).add_done_callback(self._on_wheels_answered)
            then = "the PMU takes the power from wheels and lift."
        elif self.stop_now.service_is_ready():
            self.stop_now.call_async(Trigger.Request())
            then = "the PMU cuts the power of all motors, raised arms drop."
        else:
            then = "press the emergency stop, the PMU does not answer."
        self.get_logger().error("A wheel may go on turning, and no command reaches it any more: " + then)

    def _on_wheels_answered(self, future) -> None:
        answer = future.result()
        if not answer.success:
            self.get_logger().error(f"The PMU does not take the power from the wheels alone: {answer.message}")
        self.power_cut.answered(answer.success)

    def _ask_the_guard_of_the_motors(self) -> None:
        """The drive program is silent. If it is gone, its guard has told both motors to stop and written down which of them turned and
        did not confirm it (homemy_drivebase/motor_guard.py). Raised arms drop with the power: it may only go if one turns on."""

        try:
            note = json.loads(Path(self.stop_note[0]).read_text())
            if note["driver"] == self.stop_note[1] and note["open"] is not None:
                self.turning = self.inputs.drive_cannot_stop = bool(note["open"])
        except (OSError, ValueError, KeyError, TypeError):      # not written yet, or the guard is dead too: then only the time decides
            pass

    def _on_pmu(self, message: DiagnosticStatus) -> None:
        """Whether the PMU has enabled motion, and whether there was an emergency stop that nobody here has heard of
        (contracts/ros/pmu-linux.md)."""

        values = {item.key: item.value for item in message.values}
        self.wheels_have_power = Stamped(wheels_have_power(values.get("motion_state"), values.get("drive_power")), self._now())
        self.inputs.pmu_enabled = Stamped(values.get("motion_state") == "ENABLED", self._now())
        number = values.get("estop_seq", "")
        if number:                                  # empty: not known at the moment
            if self.estop_seq not in ("", number):
                self.gate.stopped(AFTER_ESTOP)
            self.estop_seq = number

    def _on_lifecycle(self, message: String) -> None:
        self.inputs.lifecycle_state = Stamped(str(message.data).strip(), self._now())

    def _on_teleop(self, message: Twist) -> None:
        self.inputs.teleop_command = Stamped((message.linear.x, message.angular.z), self._now())

    def _on_app_pad(self, message: Twist) -> None:
        self.inputs.app_pad = Stamped((message.linear.x, message.angular.z), self._now())

    def _on_nav(self, message: Twist) -> None:
        self.inputs.nav_command = Stamped((message.linear.x, message.angular.z), self._now())

    def _on_arm(self, arm: str, message: JointState) -> None:
        pose = self.arm_poses.name(message.name, message.position)
        if pose is not None:
            self.inputs.arms[arm] = Stamped(pose, self._now())

    def _on_arm_guard(self, arm: str, message: String) -> None:
        """Before the battery is empty, or when a motor gets too hot, an arm lays itself down. Its angles alone told of it 5.5 s late (simulation,
        2027-01-01). If its guard falls silent meanwhile, what it said last still counts."""

        try:
            self.inputs.arms_go_down[arm] = json.loads(message.data).get("zustand") == "senkt"
        except (ValueError, AttributeError):
            pass

    def _on_door_side(self, message: Float32) -> None:
        self.door_side = Stamped(float(message.data), self._now())

    def _on_door_leans(self, message: Bool) -> None:
        self.door_leans = Stamped(bool(message.data), self._now())

    def _side_margin(self, v: float) -> Optional[float]:
        """The smaller margin beside the robot in a measured narrow door, None: the usual one all round.

        Only for a mission at walking pace and only while door_path says so. How small it may get is decided here.
        """

        now = self._now()
        if (not fresh(self.door_side, now, self.door_side_timeout) or not self.door_side.value > 0.0      # NaN as well
                or abs(v) > self.door_side_speed + 1e-6 or select_mode(self.inputs, now, self.gate.config) != MODE_MISSION):
            return None
        side = max(self.door_side_min, self.door_side.value)
        return side if side < self.guard.margin_m else None

    def _sensor_pose(self, frame: str) -> Optional[Tuple[float, float, float]]:
        if self.sensor_pose is not None and self.sensor_pose[0] == frame:
            return self.sensor_pose[1:]
        try:
            transform = self.tf_buffer.lookup_transform(self.base_frame, frame, rclpy.time.Time())
        except TransformException:
            return None
        t = transform.transform.translation
        q = transform.transform.rotation
        yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        self.sensor_pose = (frame, t.x, t.y, yaw)
        # The LiDAR is fixed to the robot. Every motion of the wheels and of the robot on the map would go on waking this program, 40 times
        # a second for nothing.
        self.tf_listener.unregister()
        return self.sensor_pose[1:]

    def _on_scan(self, message: LaserScan) -> None:
        pose = self._sensor_pose(message.header.frame_id)
        if pose is None:
            # Without the sensor transform the scan cannot be used: treat as missing.
            return
        ranges = self.steady.add(self._now(), message.ranges, (message.angle_min, message.angle_increment))
        self.points = scan_to_points(
            ranges,
            message.angle_min,
            message.angle_increment,
            message.range_min,
            message.range_max,
            (pose[0], pose[1]),
            pose[2],
        )
        taken = message.header.stamp.sec + 1e-9 * message.header.stamp.nanosec
        at = min(self.wheels, key=lambda told: abs(told[0] - taken), default=None)
        if at is None or abs(at[0] - taken) > 0.3:
            self.struts.forget()
        else:
            self.points = np.vstack([self.points, self.struts.look(self._now(), self.way.really(at[1:]), self.points, ranges, message.angle_min,
                                                                   message.angle_increment, pose)])
        self.inputs.scan_received_at = self._now()

    def _on_real_way(self, message: PoseStamped) -> None:
        taken, p, q = message.header.stamp.sec + 1e-9 * message.header.stamp.nanosec, message.pose.position, message.pose.orientation
        at = min(self.wheels, key=lambda told: abs(told[0] - taken), default=None)
        if at is not None and abs(at[0] - taken) < 0.05:
            self.way.told(self._now(), (p.x, p.y, 2.0 * math.atan2(q.z, q.w)), at[1:])

    def _on_odom(self, message: Odometry) -> None:
        p, q, stamp = message.pose.pose.position, message.pose.pose.orientation, message.header.stamp
        self.wheels.append((stamp.sec + 1e-9 * stamp.nanosec, p.x, p.y, 2.0 * math.atan2(q.z, q.w)))

    def _protection(self, v: float, w: float):
        leans = fresh(self.door_leans, self._now(), self.door_side_timeout) and self.door_leans.value
        result = self.guard.check(v, w, self.points, self._side_margin(v), leans)
        return result.allowed, result.reason

    def _tick(self) -> None:
        now = self._now()
        if self.gate.config.with_pmu:
            self._cut_the_power_if_nothing_else_helps(now)
        hands = hands_ahead(self.inputs, now, self.gate.config)
        self.guard.outline = self.outlines[hands]
        if hands != self.hands:
            self.hands = hands
            self.hands_pub.publish(Bool(data=hands))
        decision = self.gate.step(self.inputs, now, self._protection)
        twist = Twist()
        twist.linear.x = float(decision.command[0])
        twist.angular.z = float(decision.command[1])
        self.output.publish(twist)

        summary = (decision.mode, decision.open, decision.reasons)
        if summary != self.last_summary or now - self.last_status_at >= self.status_period_s:
            if summary != self.last_summary:
                state = "open" if decision.open else "closed: " + ", ".join(decision.reasons)
                self.get_logger().info(f"Motion gate {decision.mode}, {state}.")
            self.last_summary = summary
            self.last_status_at = now
            payload = {
                "schema_version": 1,
                "mode": decision.mode,
                "open": decision.open,
                "reasons": list(decision.reasons),
                "steered_by": decision.steered_by,
                "arms": {arm: pose.value if fresh(pose, now, self.gate.config.arms_timeout_s) else None
                         for arm, pose in self.inputs.arms.items()} or None,
                "hands_ahead": hands,
                "protected": protected(decision.mode, self.gate.config),
                "side_margin_m": self._side_margin(decision.command[0]) or self.guard.margin_m,
                "command": {"linear_mps": decision.command[0], "angular_rps": decision.command[1]},
                "time": time.time(),
            }
            self.status.publish(String(data=json.dumps(payload, allow_nan=False)))

    def stop(self) -> None:
        """Publish one explicit zero, e.g. before shutdown."""

        if rclpy.ok(context=self.context):
            try:
                self.output.publish(Twist())
            except Exception:  # noqa: BLE001 - shutdown race; the drive watchdog stops anyway
                pass


def main(args=None) -> None:
    rclpy.init(args=args)
    node = MotionGateNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.stop()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
