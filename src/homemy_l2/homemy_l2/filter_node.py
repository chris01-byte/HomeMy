"""ROS 2 node: L2 cloud in, obstacles without the robot and the floor out.

Publishes nothing while it does not know where the arms are.
"""

import array
import json
import math
import os
import time
from collections import deque

import numpy as np
import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import PoseStamped, TransformStamped
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import Imu, JointState, LaserScan, PointCloud2, PointField
from std_msgs.msg import Bool, Float32, Header, String
from tf2_ros import Buffer, StaticTransformBroadcaster, TransformException, TransformListener

from .footing import LATE, Footing
from .frames import IMU_IN_L2, Pose, quaternion_wxyz
from .obstacles import FilterLimits, ObstacleFilter
from .parameters import parameter
from .robot_model import ArmModel, HeldObject, RobotModel, load_body
from .scan import PlaneMemory, Scan

XYZ = [PointField(name=name, offset=4 * i, datatype=PointField.FLOAT32, count=1) for i, name in enumerate("xyz")]
HISTORY = 1.0                   # s of joint states kept
ARMS_FREE = ("forward", "left", "right", "left_seen", "right_seen", "back")        # names in l2/arms_free, m and rad
MAY_VANISH = tuple("only_l2_" + name for name in ("forward", "left", "right", "body"))      # there too, see Result.may_vanish
NEAR = 1.7                      # m; as far as the largest zone of the collision monitor. Small and therefore quick
CLOUD_TIMEOUT = 0.5             # s without a cloud before the node reports it
MASK_ERROR = 20                 # rays of a scan that end inside the robot before the mask is reported as wrong
GRIPPER_TIMEOUT = 1.0           # s; an older report counts as an empty gripper: the object becomes an obstacle


# In a narrow door, while door_path says that the robot is on the measured line (the same message lets the motion gate go
# closer there), the measurement of the small LiDAR counts even for the stop zones: see obstacles.standing_out.
IN_A_DOOR = 0.5                 # s the message counts
# With the full margin of the motion gate, 0.03 m, the robot manoeuvres beside a wall or furniture. A chair leg may be there
# that a strut hides from the small LiDAR at this moment. The motion gate remembers nothing, so the L2 goes on guarding it.
MANOEUVRES = 0.029              # m
ODOMETRY_LAG = 0.2              # s
SLIPPED, SLIPPED_TURN = 0.03, math.radians(5)   # so wrong the wheels are only on a threshold or where they spin
GRAVITY = 0.4                   # s over which the direction of gravity is averaged


def seconds(stamp):
    return stamp.sec + stamp.nanosec * 1e-9


def measured_at(header):
    """When this was measured, on time.monotonic(). Never in the future: the clock of the computer may have been set back."""
    return time.monotonic() - max(0.0, time.time() - seconds(header.stamp))


def read_scan(msg, stamp, mount):
    """A scan of the STL-27L. mount: the transform of its frame in base_footprint."""
    ranges = np.array(msg.ranges, float)
    ranges[ranges < msg.range_min] = np.nan
    at, turned = mount.translation, mount.rotation
    return Scan(stamp, ranges, msg.angle_min, msg.angle_increment, (at.x, at.y, at.z), 2 * math.atan2(turned.z, turned.w))


def read_cloud(msg):
    """(n, 3) points and the time of the last one after the stamp."""
    offsets = {f.name: f.offset for f in msg.fields if f.datatype == PointField.FLOAT32}
    names = [n for n in ("x", "y", "z", "time") if n in offsets]
    layout = np.dtype({"names": names, "formats": ["<f4"] * len(names), "offsets": [offsets[n] for n in names],
                       "itemsize": msg.point_step})
    data = np.frombuffer(msg.data, layout)
    duration = float(data["time"].max()) if "time" in names and len(data) else 0.0
    return np.column_stack([data["x"], data["y"], data["z"]]).astype(float), duration


def cloud_message(points, frame, stamp):
    data = points.astype("<f4")
    msg = PointCloud2(height=1, width=len(data), fields=XYZ, is_bigendian=False, point_step=12,
                      row_step=data.nbytes, is_dense=True)
    msg.header.frame_id, msg.header.stamp = frame, stamp
    msg.data = array.array("B", data.tobytes())
    return msg


class JointHistory:
    """Joint positions over the last second."""

    def __init__(self, names):
        self.names, self.states = list(names), deque()

    def add(self, msg):
        positions = dict(zip(msg.name, msg.position))
        if any(name not in positions for name in self.names):
            return
        t = seconds(msg.header.stamp)
        if self.states and t <= self.states[-1][0]:
            if t > self.states[-1][0] - HISTORY:
                return                              # late or repeated
            self.states.clear()                     # the clock was set back
        self.states.append((t, np.array([positions[name] for name in self.names])))
        while self.states[0][0] < t - HISTORY:
            self.states.popleft()

    def at(self, t, tolerance):
        """Positions at time t between two states, or None if the nearest is further than tolerance away."""
        if not self.states or min(abs(s[0] - t) for s in self.states) > tolerance:
            return None
        times, values = zip(*self.states)
        values = np.array(values)
        return {name: float(np.interp(t, times, values[:, i])) for i, name in enumerate(self.names)}


class Mailbox(Node):
    """Messages that wait until somebody looks. No executor may spin this node.

    One callback after the other the filter fell behind on a slow computer: it read one position of robot and arms for
    each cloud while 6 to 12 came. In a second thread the 250 messages a second of the IMU interrupted its work, and the
    clouds came out up to 0.4 s old. All that has come, read at once, takes 1 or 2 ms (simulation, 2026-12-24).
    """

    def __init__(self, name, context):
        super().__init__(name, context=context, start_parameter_services=False, enable_rosout=False,
                         cli_args=["--ros-args", "-r", f"__node:={name}"])
        self.boxes = []

    def collect(self, kind, topic, use, depth):
        self.watch(self.create_subscription(kind, topic, use, depth), use)

    def watch(self, subscription, use):
        self.boxes.append((subscription, use))

    def read(self):
        for box, use in self.boxes:
            for _ in range(box.qos_profile.depth):
                with box.handle:
                    found = box.handle.take_message(box.msg_type, False)
                if found is None:
                    break
                use(found[0])


class L2Filter(Node):
    def __init__(self, **kwargs):
        super().__init__("l2_filter", **kwargs)

        def param(name, default):
            return parameter(self, name, default)

        self.frame = param("base_frame", "base_footprint")
        self.pose = Pose.mounted(param("mount.scan_point", [0.155, 0.0, 0.95]), param("mount.tilt_deg", 20.0),
                                 yaw_deg=param("mount.yaw_deg", 0.0), roll_deg=param("mount.roll_deg", 0.0))
        body = load_body(param("body_model", os.environ.get("ROBOTERARM_KOERPER", "")))
        arm = ArmModel(param("arm_description", "")) if param("with_arms", True) else None
        self.tolerance = param("joint_state_tolerance", 0.1)
        held = HeldObject(**{name: param(f"held.{name}", value) for name, value in vars(HeldObject()).items()})
        robot = RobotModel(body, arm, held)
        self.filter = ObstacleFilter(robot, FilterLimits(
            **{name: param(name, value) for name, value in vars(FilterLimits()).items()}), pose=self.pose)

        self.inputs = Mailbox("l2_filter_inputs", self.context)
        small = self.inputs.collect
        self.arms = {name: JointHistory(arm.names) for name in robot.arms}
        self.held_until = dict.fromkeys(self.arms, 0.0)
        for name, history in self.arms.items():
            small(JointState, param(f"joint_states.{name}", f"arm_{name}/joint_states"), history.add, 50)
            small(String, param(f"gripper_status.{name}", f"arm_{name}/greifer/status"),
                  lambda msg, name=name: self._gripper(name, msg), 10)
        lift_topic, self.lift_lowered = param("lift.topic", "lift/joint_states"), param("lift.fixed", 0.0)
        self.lift = JointHistory([param("lift.joint", "lift")]) if lift_topic else None
        if self.lift:
            small(JointState, lift_topic, self.lift.add, 50)
        small(Imu, "l2/imu", self._imu, 1)
        self.imu_at = 0.0
        self.odom, self.buffer = param("odom_frame", "odom"), Buffer()
        self.listener = TransformListener(self.buffer, self.inputs)
        self.inputs.watch(self.listener.tf_static_sub, self.listener.static_callback)
        self.inputs.watch(self.listener.tf_sub, self.listener.callback)

        self.near_pub = self.create_publisher(PointCloud2, "l2/obstacles_near", 5)
        self.obstacles_pub = self.create_publisher(PointCloud2, "l2/obstacles", 5)
        self.alone_pub = self.create_publisher(PointCloud2, "l2/standing_out", 5)
        self.clearing_pub = self.create_publisher(PointCloud2, "l2/clearing", 5)
        self.surroundings_pub = self.create_publisher(PointCloud2, "l2/surroundings", 5)
        self.arms_free_pub = self.create_publisher(JointState, "l2/arms_free", 5)
        self.footing_pub = self.create_publisher(PoseStamped, "l2/footing", 5)
        self.diagnostics_pub = self.create_publisher(DiagnosticArray, "/diagnostics", 10)
        self._publish_mount(param("frame_id", "l2_lidar"), param("imu_frame_id", "l2_imu"))
        # Only the newest cloud and scan: whoever cannot keep up must not work through old ones.
        self.create_subscription(PointCloud2, "l2/points", self._cloud, 1)
        self.plane, self.filter.watch_rear = PlaneMemory(), param("watch_rear", True)
        self.footing, self.wheels_alone = Footing(param("scan_late", LATE)), param("wheels_alone", False)       # True: the scan never puts them right
        self.in_a_door, self.side_margin = -math.inf, 0.0
        if scan := param("scan_topic", "scan_masked"):
            self.create_subscription(LaserScan, scan, self._scan, QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
        if door := param("door_side_margin_topic", "/homemy/door_path/side_margin"):     # "": the L2 guards everything, always
            self.create_subscription(Float32, door, self._door, 10)
        self.hands = False
        if hands := param("hands_ahead_topic", "/homemy/motion_gate/hands_ahead"):       # "": the motion gate counts on hanging arms
            self.create_subscription(Bool, hands, self._hands_ahead, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        if moved := param("moved_topic", "/homemy/localization/moved"):                 # "": its wheels always count
            small(Header, moved, self._moved, 10)
        self.last_cloud, self.reported, self.next_report = None, None, 0.0
        # Not the wall clock, here and in the other programs: when it is set back, a timer that follows it stands still for as long.
        self.create_timer(0.1, self._watch, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def destroy_node(self):
        self.inputs.destroy_node()
        super().destroy_node()

    def _publish_mount(self, lidar, imu):
        poses = []
        for parent, child, position, rotation in ((self.frame, lidar, self.pose.position, self.pose.rotation),
                                                  (lidar, imu, IMU_IN_L2, np.eye(3))):
            t = TransformStamped(child_frame_id=child)
            t.header.frame_id, t.header.stamp = parent, self.get_clock().now().to_msg()
            v, q = t.transform.translation, t.transform.rotation
            v.x, v.y, v.z = (float(c) for c in position)
            q.w, q.x, q.y, q.z = (float(c) for c in quaternion_wxyz(rotation))
            poses.append(t)
        self.broadcaster = StaticTransformBroadcaster(self)
        self.broadcaster.sendTransform(poses)

    def _gripper(self, name, msg):
        try:
            holds = json.loads(msg.data).get("haelt") is True
        except (ValueError, AttributeError):
            holds = False
        self.held_until[name] = time.monotonic() + GRIPPER_TIMEOUT if holds else 0.0

    def _door(self, msg):
        if msg.data > 0.0:                              # never for NaN
            self.in_a_door, self.side_margin = time.monotonic(), msg.data

    def _hands_ahead(self, msg):
        """Whoever looks for room with the small LiDAR counts a hand that carries something ahead of each arm."""
        self.hands = msg.data

    def _moved(self, msg):
        """While its wheels did not count, somebody has moved the robot, or nobody can say that nobody has."""
        self.get_logger().info(f"what was remembered around the robot is forgotten ({msg.frame_id})")
        self.filter.forget()
        self.footing.forget()
        self.plane = PlaneMemory()

    def _cloud(self, msg):
        started = time.perf_counter()
        self.last_cloud = time.monotonic()
        self.inputs.read()
        points, duration = read_cloud(msg)
        middle = seconds(msg.header.stamp) + duration / 2
        angles = {name: history.at(middle, self.tolerance) for name, history in self.arms.items()}
        missing = [name for name, found in angles.items() if found is None]
        lowered = self.lift_lowered
        if self.lift:
            position = self.lift.at(middle, self.tolerance)
            missing += [] if position else ["lift"]
            lowered = next(iter(position.values())) if position else 0.0
        if missing:
            self._report("no_joint_state", f"no present position of: {', '.join(missing)}", False)
            return
        try:
            holding = [name for name, until in self.held_until.items() if time.monotonic() < until]
            stamp = seconds(msg.header.stamp)
            where = self.footing.where(stamp, self._where(msg.header.stamp))
            in_a_door = time.monotonic() - self.in_a_door < IN_A_DOOR
            result = self.filter.process(self.pose.to_base(points), angles, lowered, holding, stamp, where,
                                         self.plane.around(where, stamp), in_a_door, self.side_margin > MANOEUVRES, self.hands)
        except ValueError as error:                 # e.g. a lift position outside its travel
            self._report("bad_joint_state", str(error), False)
            return
        if not result.floor_sure:
            self._report("floor_differs", "the robot stands tilted, or on or in front of something flat: check it", False)
            return
        near = np.hypot(result.near[:, 0], result.near[:, 1]) < NEAR
        self.near_pub.publish(cloud_message(result.near[near], self.frame, msg.header.stamp))
        self.obstacles_pub.publish(cloud_message(result.obstacles, self.frame, msg.header.stamp))
        self.alone_pub.publish(cloud_message(result.alone, self.frame, msg.header.stamp))
        self.clearing_pub.publish(cloud_message(result.clearing, self.frame, msg.header.stamp))
        free = JointState(name=[*ARMS_FREE, *MAY_VANISH],
                          position=[*result.arms_free, *result.turns_seen, result.back, *result.may_vanish])
        free.header.frame_id, free.header.stamp = self.frame, msg.header.stamp
        self.arms_free_pub.publish(free)
        if self.surroundings_pub.get_subscription_count():
            self.surroundings_pub.publish(cloud_message(result.surroundings, self.frame, msg.header.stamp))
        forward, left, height = result.floor
        values = {**result.counts, "floor_forward_deg": forward, "floor_left_deg": left, "floor_height_m": height,
                  "holding": len(holding), "arms_free_m": result.arms_free[0],
                  "noise_mm": 1000 * self.filter.noise, "back_m": result.back,
                  "slipped_mm": 1000 * self.footing.slipped[0], "slipped_deg": math.degrees(self.footing.slipped[1]),
                  "milliseconds": 1000 * (time.perf_counter() - started)}
        if not result.floor_seen:
            self._report("floor_unseen", "too little floor in view: the last known one is used", True, values)
        elif where is None:
            self._report("no_odometry", "the position is missing: what is measured now counts but is not remembered", True, values)
        elif math.isnan(result.back):
            self._report("rear_unseen", "no present scan of the base: only short ways back", True, values)
        elif self.filter.scan.inside > MASK_ERROR:
            self._report("scan_sees_robot", "the scan ends inside the robot: check its mask and direction", True, values)
        else:
            self._report("ok", "obstacles without robot and floor", True, values)

    def _scan(self, msg):
        """The masked scan of the STL-27L. Its place on the robot comes from the frames, never from a guess."""
        self.inputs.read()
        try:
            t = self.buffer.lookup_transform(self.frame, msg.header.frame_id, Time()).transform
        except TransformException as error:
            self.get_logger().warning(f"scan not used: {error}", throttle_duration_sec=10.0)
            return
        scan, wheels = read_scan(msg, seconds(msg.header.stamp), t), self._where(msg.header.stamp)
        where = wheels if self.wheels_alone else self.footing.update(scan, wheels)
        if where is not None:
            way, turn = self.footing.slipped
            if way > SLIPPED or abs(turn) > SLIPPED_TURN:
                self.get_logger().info(f"the wheels were wrong by {100 * way:.0f} cm and {math.degrees(turn):.0f} degrees within 3 s; "
                                       "the scan has put that right", throttle_duration_sec=3.0)
            if not self.wheels_alone:
                self._publish_footing(msg.header.stamp, *self.footing.where(scan.stamp, wheels))
        for view in (self.filter.scan, self.plane):
            view.update(scan, where)

    def _imu(self, msg):
        q, at = msg.orientation, seconds(msg.header.stamp)
        if q.w or q.x or q.y or q.z:
            share = 1 - math.exp(-max(0.0, at - self.imu_at) / GRAVITY)         # however many messages were left out
            self.filter.on_gravity(self.pose.up(q.w, q.x, q.y, q.z), share)
            self.imu_at = at

    def _publish_footing(self, stamp, x, y, yaw):
        """Where the robot was at the time of that scan, in the frame of its wheels, but as if they had not slipped."""
        pose = PoseStamped()
        pose.header.frame_id, pose.header.stamp = self.odom, stamp
        pose.pose.position.x, pose.pose.position.y = float(x), float(y)
        pose.pose.orientation.z, pose.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        self.footing_pub.publish(pose)

    def _where(self, stamp):
        """(x, y, yaw) of the robot in the odometry frame as its wheels say, None without odometry.

        If the odometry comes late, its last movement is carried on for a moment.
        """
        def place(at):
            found = self.buffer.lookup_transform(self.odom, self.frame, at)
            t = found.transform
            return seconds(found.header.stamp), (t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w))

        try:
            return place(Time.from_msg(stamp))[1]
        except TransformException:
            pass
        try:
            newest, here = place(Time())
        except TransformException:
            return None
        late = seconds(stamp) - newest
        if abs(late) >= ODOMETRY_LAG:
            return None
        try:
            _, there = place(Time(seconds=newest - ODOMETRY_LAG / 2))
        except TransformException:
            return here
        share = max(0.0, late) / (ODOMETRY_LAG / 2)
        turned = math.remainder(here[2] - there[2], 2 * math.pi)
        return here[0] + share * (here[0] - there[0]), here[1] + share * (here[1] - there[1]), here[2] + share * turned

    def _watch(self):
        self.inputs.read()                          # also while no cloud comes, or old messages would count as new ones
        if self.last_cloud is None or time.monotonic() - self.last_cloud > CLOUD_TIMEOUT:
            self._report("no_cloud", "no cloud from the driver", False)

    def _report(self, state, text, usable, values=None):
        now = time.monotonic()
        if state == self.reported and now < self.next_report:
            return
        if state != self.reported:
            if usable:                              # two lines: rclpy allows one severity per call site
                self.get_logger().info(f"L2 filter {state}: {text}")
            else:
                self.get_logger().warning(f"L2 filter {state}: {text}")
        self.reported, self.next_report = state, now + 1.0
        level = (DiagnosticStatus.OK if state == "ok" else
                 DiagnosticStatus.WARN if usable else DiagnosticStatus.ERROR)
        pairs = {"state": state, "usable": str(usable).lower(),
                 **{name: f"{value:.4g}" for name, value in (values or {}).items()}}
        msg = DiagnosticArray(status=[DiagnosticStatus(
            level=level, name="l2_filter: obstacles", message=text, hardware_id="unitree_l2",
            values=[KeyValue(key=key, value=value) for key, value in pairs.items()])])
        msg.header.stamp = Time(nanoseconds=time.time_ns()).to_msg()
        self.diagnostics_pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = L2Filter()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except Exception:
        if rclpy.ok():                              # a signal shuts ROS down in the middle of a callback
            raise


if __name__ == "__main__":
    main()
