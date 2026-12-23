"""Door path: puts the planner's path on the line through a door that the LiDAR measures (door_path.py).

The behavior tree asks once a second, between planner and controller, through the action ``door_path``
(nav2_msgs/action/SmoothPath, the interface of Nav2's own path smoothers).

Without a door ahead, without map, position, or a fresh scan, and after any error, the planner's path goes back
unchanged. If that lasts only a moment, the last good answer stays, or the path would jump between two lines.

In front of a narrow door that is not measured, blocked, or too narrow the path ends; the tree asks again until it
goes on. Near a narrow door the node names the controller that drives slowly and exactly.

With the Unitree L2 (/l2/obstacles) the way to and from a door also keeps clear of what the small LiDAR cannot see, such
as an open drawer or a table top.

On the measured line through a narrow door it tells the motion gate how little room is enough beside the robot.

The node commands no motion; controller and motion gate check the path like any other.
"""

from __future__ import annotations

import json
import math
from typing import Optional

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import SmoothPath
from nav_msgs.msg import OccupancyGrid, Odometry, Path
from rclpy.action import ActionServer
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan, PointCloud2
from std_msgs.msg import Float32, String
from tf2_ros import Buffer, TransformException, TransformListener

from homemy_navigation.door_path import DoorPath, seen_by_the_l2_alone
from homemy_navigation.localization_core import yaw_from_quaternion

LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
OCCUPIED = 65
FOLLOW, EXACT = "FollowPath", "Door"          # controllers in nav2.yaml


def scan_points(message: LaserScan, max_range: float) -> np.ndarray:
    ranges = np.asarray(message.ranges, dtype=float)
    angles = message.angle_min + np.arange(len(ranges)) * message.angle_increment
    valid = np.isfinite(ranges) & (ranges > max(message.range_min, 0.05)) & (ranges < min(message.range_max, max_range))
    return np.stack((ranges[valid] * np.cos(angles[valid]), ranges[valid] * np.sin(angles[valid])), axis=1)


def cloud_points(message: PointCloud2, highest: float) -> np.ndarray:
    """x, y of the points below ``highest``. x, y, z are the first three fields (homemy_l2/driver_node.py)."""

    raw = np.frombuffer(bytes(message.data), np.uint8).reshape(-1, message.point_step)[:, :12]
    points = raw.copy().view("<f4").reshape(-1, 3).astype(float)
    return points[points[:, 2] < highest, :2]


def moved(points: np.ndarray, x: float, y: float, yaw: float) -> np.ndarray:
    c, s = math.cos(yaw), math.sin(yaw)
    return np.stack((x + c * points[:, 0] - s * points[:, 1], y + s * points[:, 0] + c * points[:, 1]), axis=1)


def occupied_points(grid: OccupancyGrid) -> np.ndarray:
    info = grid.info
    rows, columns = np.nonzero(np.asarray(grid.data, dtype=np.int16).reshape(info.height, info.width) >= OCCUPIED)
    q = info.origin.orientation
    cells = np.stack(((columns + 0.5) * info.resolution, (rows + 0.5) * info.resolution), axis=1)
    return moved(cells, info.origin.position.x, info.origin.position.y, yaw_from_quaternion(q.x, q.y, q.z, q.w))


def as_path(points: np.ndarray, original: Path) -> Path:
    """The points as a path in the frame of the original one. If it ends at the goal, it keeps the goal's heading."""

    path = Path(header=original.header)
    ahead = np.diff(points, axis=0, append=2 * points[-1:] - points[-2:-1])
    for (x, y), (dx, dy) in zip(points, ahead):
        pose = PoseStamped(header=original.header)
        pose.pose.position.x, pose.pose.position.y = float(x), float(y)
        yaw = math.atan2(dy, dx)
        pose.pose.orientation.z, pose.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        path.poses.append(pose)
    if math.dist(points[-1], (original.poses[-1].pose.position.x, original.poses[-1].pose.position.y)) < 0.02:
        path.poses[-1] = original.poses[-1]
    return path


class DoorPathNode(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("door_path", **node_options)
        declare = self.declare_parameter
        declare("map_topic", "/map")
        declare("scan_topic", "/scan_masked")
        declare("base_frame", "base_link")
        declare("scan_timeout_s", 0.5)
        declare("scan_range_m", 4.0)
        declare("odom_topic", "/odom")
        declare("turning_rps", 0.10)
        declare("bridge_s", 3.0)
        declare("side_margin_s", 2.5)           # so long after the last measurement
        declare("l2_topic", "/l2/obstacles")    # silent without the L2
        declare("robot_height_m", 1.40)         # as in the costmap layer of the L2
        value = lambda name: self.get_parameter(name).value         # noqa: E731
        self.base_frame, self.scan_range = str(value("base_frame")), float(value("scan_range_m"))
        self.scan_timeout = float(value("scan_timeout_s"))
        self.turning_from, self.yaw_rate = float(value("turning_rps")), 0.0
        self.tf = Buffer(node=self)
        self.tf_listener = TransformListener(self.tf, self)
        self.map: Optional[OccupancyGrid] = None
        self.scan: Optional[LaserScan] = None
        self.cloud: Optional[PointCloud2] = None
        self.height = float(value("robot_height_m"))
        self.doors: Optional[DoorPath] = None
        self.create_subscription(OccupancyGrid, str(value("map_topic")), self._on_map, LATCHED)
        self.create_subscription(LaserScan, str(value("scan_topic")), self._on_scan, qos_profile_sensor_data)
        self.create_subscription(PointCloud2, str(value("l2_topic")), self._on_cloud, qos_profile_sensor_data)
        self.create_subscription(Odometry, str(value("odom_topic")), self._on_odom, qos_profile_sensor_data)
        self.path_pub = self.create_publisher(Path, "/homemy/door_path/path", LATCHED)
        self.controller_pub = self.create_publisher(String, "/homemy/door_path/controller", LATCHED)
        self.status_pub = self.create_publisher(String, "/homemy/door_path/status_json", LATCHED)
        self.side_pub = self.create_publisher(Float32, "/homemy/door_path/side_margin", 10)
        self.side_for, self.fitted_at = Duration(seconds=float(value("side_margin_s"))), None
        self.create_timer(0.2, self._tell_side_margin)
        self.server = ActionServer(self, SmoothPath, "door_path", self._execute)
        self.bridge, self.good = float(value("bridge_s")), None      # good: (planner's path, answer, controller, time)
        self.told = ""

    def _on_map(self, message: OccupancyGrid) -> None:
        self.map, self.doors = message, None

    def _on_scan(self, message: LaserScan) -> None:
        self.scan = message

    def _on_cloud(self, message: PointCloud2) -> None:
        self.cloud = message

    def _on_odom(self, message: Odometry) -> None:
        self.yaw_rate = message.twist.twist.angular.z

    def _pose(self, frame: str, child: str, stamp: Time) -> tuple:
        transform = self.tf.lookup_transform(frame, child, stamp).transform
        q = transform.rotation
        return transform.translation.x, transform.translation.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)

    def _more(self, frame: str, robot: tuple, scan: np.ndarray) -> np.ndarray:
        """What only the L2 sees within 2.5 m, in the frame of the path. Nothing without a fresh cloud."""

        cloud = self.cloud
        if cloud is None or self.get_clock().now() - Time.from_msg(cloud.header.stamp) > Duration(seconds=2 * self.scan_timeout):
            return np.empty((0, 2))
        try:
            centre = self._pose(frame, cloud.header.frame_id, Time.from_msg(cloud.header.stamp))
        except TransformException:
            centre = self._pose(frame, cloud.header.frame_id, Time())
        points = moved(cloud_points(cloud, self.height), *centre)
        near = lambda p: p[np.hypot(p[:, 0] - robot[0], p[:, 1] - robot[1]) < 2.5]     # noqa: E731
        return seen_by_the_l2_alone(near(points), near(np.vstack([scan, self.doors.walls])))

    def _fit(self, original: Path) -> tuple:
        """(path, what was done). Raises when something is missing."""

        frame = original.header.frame_id
        if self.map is None or self.map.header.frame_id != frame:
            raise LookupError(f"no map in the frame of the path ({frame})")
        if self.doors is None:
            self.doors = DoorPath(occupied_points(self.map), self.map.info.resolution / 2)
        robot = self._pose(frame, self.base_frame, Time())
        scan = self.scan
        if scan is None or self.get_clock().now() - Time.from_msg(scan.header.stamp) > Duration(seconds=self.scan_timeout):
            raise LookupError("no fresh scan")
        try:
            sensor = self._pose(frame, scan.header.frame_id, Time.from_msg(scan.header.stamp))
        except TransformException:                      # the scan is a little newer than the last odometry
            sensor = self._pose(frame, scan.header.frame_id, Time())
        points = moved(scan_points(scan, self.scan_range), *sensor)
        planned = np.array([(p.pose.position.x, p.pose.position.y) for p in original.poses])
        self.doors.set_path(planned)
        self.doors.look(robot, points, abs(self.yaw_rate) > self.turning_from)
        result = self.doors.result(robot, points, self._more(frame, robot, points))
        self.fitted_at = self.get_clock().now()
        ahead = [dict(x=round(p.door.x, 2), y=round(p.door.y, 2), width_m=round((p.seen or p.door).width, 2),
                      measured=p.seen is not None, straight=p.fitted,
                      beside_map_cm=round(100 * float(p.door.local([(p.seen.x, p.seen.y)])[0, 1]), 1) if p.seen else None)
                 for p in self.doors.passages if not p.passed]
        return (original if result is self.doors.path else as_path(result, original)), ahead

    def _tell_side_margin(self) -> None:
        """Five times a second while it holds. Silence means the usual margin."""

        if self.doors is None or self.fitted_at is None or self.get_clock().now() - self.fitted_at > self.side_for:
            return
        try:
            margin = self.doors.side_margin(self._pose(self.map.header.frame_id, self.base_frame, Time()))
        except TransformException:
            return
        if margin is not None:
            self.side_pub.publish(Float32(data=margin))

    def _execute(self, goal_handle) -> SmoothPath.Result:
        started = self.get_clock().now()
        planned = goal_handle.request.path
        result = SmoothPath.Result(path=planned, was_completed=True)
        status = dict(doors=[], reason="", waiting="", controller=FOLLOW)
        try:
            if len(result.path.poses) > 2:
                result.path, status["doors"] = self._fit(result.path)
                status["waiting"] = self.doors.waiting
                status["controller"] = EXACT if self.doors.precise else FOLLOW
            self.good = planned, result.path, status["controller"], started
        except Exception as error:                      # noqa: BLE001 - in any doubt the planner's path
            status["reason"] = f"{type(error).__name__}: {error}"[:200]
            if self.good and self.good[0] == planned and started - self.good[3] < Duration(seconds=self.bridge):
                result.path, status["controller"] = self.good[1:3]
                status["reason"] = "bridged: " + status["reason"]
            else:
                self.get_logger().warning(f"The planner's path stays: {status['reason']}", throttle_duration_sec=5.0)
        result.smoothing_duration = (self.get_clock().now() - started).to_msg()
        text = json.dumps(status)
        if text != self.told:
            self.told = text
            self.status_pub.publish(String(data=text))
        self.path_pub.publish(result.path)
        self.controller_pub.publish(String(data=status["controller"]))
        goal_handle.succeed()
        return result


def main(args=None) -> None:
    rclpy.init(args=args)
    node = DoorPathNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
