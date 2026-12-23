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
from geometry_msgs.msg import TransformStamped
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import Imu, JointState, LaserScan, PointCloud2, PointField
from std_msgs.msg import Float32, String
from tf2_ros import Buffer, StaticTransformBroadcaster, TransformException, TransformListener

from .frames import IMU_IN_L2, Pose, quaternion_wxyz
from .obstacles import FilterLimits, ObstacleFilter
from .parameters import parameter
from .robot_model import ArmModel, HeldObject, RobotModel, load_body

XYZ = [PointField(name=name, offset=4 * i, datatype=PointField.FLOAT32, count=1) for i, name in enumerate("xyz")]
HISTORY = 1.0                   # s of joint states kept
ARMS_FREE = ("forward", "left", "right", "left_seen", "right_seen")    # names in l2/arms_free, m and rad
NEAR = 1.7                      # m; as far as the largest zone of the collision monitor. Small and therefore quick
CLOUD_TIMEOUT = 0.5             # s without a cloud before the node reports it
GRIPPER_TIMEOUT = 1.0           # s; an older report counts as an empty gripper: the object becomes an obstacle


# Of what the small LiDAR sees too, its measurement counts: see standing_out. In a narrow door, while door_path says that
# the robot is on the measured line (the same message lets the motion gate go closer there), even for the stop zones.
IN_A_DOOR = 0.5                 # s the message counts
PLANE_MEMORY = 3.0              # s of scans: struts hide parts of a post, and the robot moves past at 0.05 m/s
PLANE_PAUSE = 0.25              # s between two of them
PLANE_BEAMS = 1100              # of each: more cost time and show nothing new at 3 cm
ODOMETRY_LAG = 0.2              # s
PLANE_FRESH = 0.5               # s; without a fresh scan everything counts that the L2 sees
PLANE_REACH = 4.5               # m; a little more than max_range


def seconds(stamp):
    return stamp.sec + stamp.nanosec * 1e-9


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


class PlaneMemory:
    """What the small LiDAR has seen in the last seconds, in the odometry frame."""

    def __init__(self):
        self.scans = deque()                            # (time, (n, 2) points)

    def wants(self, t):
        return not self.scans or not 0 <= t - self.scans[-1][0] < PLANE_PAUSE

    def add(self, t, points):
        if self.scans and t < self.scans[-1][0]:        # the clock was set back
            self.scans.clear()
        self.scans.append((t, points))
        while self.scans[0][0] < t - PLANE_MEMORY:
            self.scans.popleft()

    def around(self, where, t):
        """(n, 2) points seen from the robot at where (x, y, yaw); None without a fresh scan."""
        if where is None or not self.scans or t - self.scans[-1][0] > PLANE_FRESH:
            return None
        points = np.vstack([p for _, p in self.scans]) - where[:2]
        c, s = math.cos(where[2]), math.sin(where[2])
        return points @ np.array([[c, -s], [s, c]])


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

        self.arms = {name: JointHistory(arm.names) for name in robot.arms}
        for name, history in self.arms.items():
            self.create_subscription(JointState, param(f"joint_states.{name}", f"arm_{name}/joint_states"), history.add, 50)
            self.create_subscription(String, param(f"gripper_status.{name}", f"arm_{name}/greifer/status"),
                                     lambda msg, name=name: self._gripper(name, msg), 10)
        self.held_until = {}
        lift_topic, self.lift_lowered = param("lift.topic", "lift/joint_states"), param("lift.fixed", 0.0)
        self.lift = JointHistory([param("lift.joint", "lift")]) if lift_topic else None
        if self.lift:
            self.create_subscription(JointState, lift_topic, self.lift.add, 50)

        self.near_pub = self.create_publisher(PointCloud2, "l2/obstacles_near", 5)
        self.obstacles_pub = self.create_publisher(PointCloud2, "l2/obstacles", 5)
        self.alone_pub = self.create_publisher(PointCloud2, "l2/standing_out", 5)
        self.clearing_pub = self.create_publisher(PointCloud2, "l2/clearing", 5)
        self.surroundings_pub = self.create_publisher(PointCloud2, "l2/surroundings", 5)
        self.arms_free_pub = self.create_publisher(JointState, "l2/arms_free", 5)
        self.diagnostics_pub = self.create_publisher(DiagnosticArray, "/diagnostics", 10)
        self._publish_mount(param("frame_id", "l2_lidar"), param("imu_frame_id", "l2_imu"))
        # First, so that the odometry that has arrived during the last cloud is read before the next one.
        self.odom, self.buffer = param("odom_frame", "odom"), Buffer()
        self.listener = TransformListener(self.buffer, self)
        self.create_subscription(PointCloud2, "l2/points", self._cloud, 2)
        self.create_subscription(Imu, "l2/imu", self._imu, 50)
        self.plane, self.lidar_at, self.in_a_door = PlaneMemory(), None, -math.inf
        self.create_subscription(LaserScan, param("scan_topic", "/scan_masked"), self._scan, qos_profile_sensor_data)
        if door := param("door_side_margin_topic", "/homemy/door_path/side_margin"):     # "": the L2 guards everything, always
            self.create_subscription(Float32, door, self._door, 10)
        self.last_cloud, self.reported, self.next_report = None, None, 0.0
        self.create_timer(0.1, self._watch)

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
            self.in_a_door = time.monotonic()

    def _scan(self, msg):
        stamp = seconds(msg.header.stamp)
        if not self.plane.wants(stamp):
            return
        where = self._where(msg.header.stamp)
        if self.lidar_at is None:
            try:
                t = self.buffer.lookup_transform(self.frame, msg.header.frame_id, Time()).transform
            except TransformException:
                return
            self.lidar_at = t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w)
        if where is None:
            return
        step = max(1, len(msg.ranges) // PLANE_BEAMS)
        ranges = np.asarray(msg.ranges, float)[::step]
        good = np.isfinite(ranges) & (ranges > max(msg.range_min, 0.05)) & (ranges < PLANE_REACH)
        x, y, yaw = self.lidar_at
        a, r = msg.angle_min + np.flatnonzero(good) * step * msg.angle_increment + yaw, ranges[good]
        seen = np.column_stack([x + r * np.cos(a), y + r * np.sin(a)])
        c, s = math.cos(where[2]), math.sin(where[2])
        self.plane.add(stamp, seen @ np.array([[c, s], [-s, c]]) + where[:2])

    def _cloud(self, msg):
        started = time.perf_counter()
        self.last_cloud = time.monotonic()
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
            where, stamp = self._where(msg.header.stamp), seconds(msg.header.stamp)
            in_a_door = time.monotonic() - self.in_a_door < IN_A_DOOR
            result = self.filter.process(self.pose.to_base(points), angles, lowered, holding, stamp, where,
                                         self.plane.around(where, stamp), in_a_door)
        except ValueError as error:                 # e.g. a lift position outside its travel
            self._report("bad_joint_state", str(error), False)
            return
        if not result.floor_sure:
            self._report("floor_differs", "the robot stands tilted, or on or in front of something flat: check it", False)
            return
        near = np.hypot(result.guarded[:, 0], result.guarded[:, 1]) < NEAR
        self.near_pub.publish(cloud_message(result.guarded[near], self.frame, msg.header.stamp))
        self.obstacles_pub.publish(cloud_message(result.obstacles, self.frame, msg.header.stamp))
        self.alone_pub.publish(cloud_message(result.alone, self.frame, msg.header.stamp))
        self.clearing_pub.publish(cloud_message(result.clearing, self.frame, msg.header.stamp))
        free = JointState(name=list(ARMS_FREE), position=[*result.arms_free, *result.turns_seen])
        free.header.frame_id, free.header.stamp = self.frame, msg.header.stamp
        self.arms_free_pub.publish(free)
        if self.surroundings_pub.get_subscription_count():
            self.surroundings_pub.publish(cloud_message(result.surroundings, self.frame, msg.header.stamp))
        forward, left, height = result.floor
        values = {**result.counts, "floor_forward_deg": forward, "floor_left_deg": left, "floor_height_m": height,
                  "holding": len(holding), "arms_free_m": result.arms_free[0],
                  "noise_mm": 1000 * self.filter.noise,
                  "milliseconds": 1000 * (time.perf_counter() - started)}
        if not result.floor_seen:
            self._report("floor_unseen", "too little floor in view: the last known one is used", True, values)
        elif where is None:
            self._report("no_odometry", "the robot is taken for standing still while obstacles are remembered", True, values)
        else:
            self._report("ok", "obstacles without robot and floor", True, values)

    def _imu(self, msg):
        q = msg.orientation
        if q.w or q.x or q.y or q.z:
            self.filter.on_gravity(self.pose.up(q.w, q.x, q.y, q.z))

    def _where(self, stamp):
        """(x, y, yaw) of the robot in the odometry frame, None without odometry."""
        for at in (Time.from_msg(stamp), Time()):       # it may lag behind a little: then its newest value
            try:
                found = self.buffer.lookup_transform(self.odom, self.frame, at)
            except TransformException:
                continue
            if abs(seconds(stamp) - seconds(found.header.stamp)) < ODOMETRY_LAG:
                t = found.transform
                return t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w)
        return None

    def _watch(self):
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
    try:
        rclpy.spin(L2Filter())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except Exception:
        if rclpy.ok():                              # a signal shuts ROS down in the middle of a callback
            raise


if __name__ == "__main__":
    main()
