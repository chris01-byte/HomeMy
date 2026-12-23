"""Door path: puts the planner's path on the line through a door that the LiDAR measures (door_path.py).

The behavior tree asks once a second, between planner and controller, through the action ``door_path``
(nav2_msgs/action/SmoothPath, the interface of Nav2's own path smoothers).

Without a door ahead, without map, position, or a fresh scan, and after any error, the planner's path goes back
unchanged. If that lasts only a moment, the last good answer stays, or the path would jump between two lines.

In front of a narrow door that is not measured, blocked, or too narrow the path ends; the tree asks again until it
goes on. Near a narrow door the node names the controller that drives slowly and exactly.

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
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener

from homemy_navigation.door_path import DoorPath
from homemy_navigation.localization_core import yaw_from_quaternion

LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
OCCUPIED = 65
FOLLOW, EXACT = "FollowPath", "Door"          # controllers in nav2.yaml


def scan_points(message: LaserScan, max_range: float) -> np.ndarray:
    ranges = np.asarray(message.ranges, dtype=float)
    angles = message.angle_min + np.arange(len(ranges)) * message.angle_increment
    valid = np.isfinite(ranges) & (ranges > max(message.range_min, 0.05)) & (ranges < min(message.range_max, max_range))
    return np.stack((ranges[valid] * np.cos(angles[valid]), ranges[valid] * np.sin(angles[valid])), axis=1)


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
        value = lambda name: self.get_parameter(name).value         # noqa: E731
        self.base_frame, self.scan_range = str(value("base_frame")), float(value("scan_range_m"))
        self.scan_timeout = float(value("scan_timeout_s"))
        self.turning_from, self.yaw_rate = float(value("turning_rps")), 0.0
        self.tf = Buffer(node=self)
        self.tf_listener = TransformListener(self.tf, self)
        self.map: Optional[OccupancyGrid] = None
        self.scan: Optional[LaserScan] = None
        self.doors: Optional[DoorPath] = None
        self.create_subscription(OccupancyGrid, str(value("map_topic")), self._on_map, LATCHED)
        self.create_subscription(LaserScan, str(value("scan_topic")), self._on_scan, qos_profile_sensor_data)
        self.create_subscription(Odometry, str(value("odom_topic")), self._on_odom, qos_profile_sensor_data)
        self.path_pub = self.create_publisher(Path, "/homemy/door_path/path", LATCHED)
        self.controller_pub = self.create_publisher(String, "/homemy/door_path/controller", LATCHED)
        self.status_pub = self.create_publisher(String, "/homemy/door_path/status_json", LATCHED)
        self.server = ActionServer(self, SmoothPath, "door_path", self._execute)
        self.bridge, self.good = float(value("bridge_s")), None      # good: (planner's path, answer, controller, time)
        self.told = ""

    def _on_map(self, message: OccupancyGrid) -> None:
        self.map, self.doors = message, None

    def _on_scan(self, message: LaserScan) -> None:
        self.scan = message

    def _on_odom(self, message: Odometry) -> None:
        self.yaw_rate = message.twist.twist.angular.z

    def _pose(self, frame: str, child: str, stamp: Time) -> tuple:
        transform = self.tf.lookup_transform(frame, child, stamp).transform
        q = transform.rotation
        return transform.translation.x, transform.translation.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)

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
        result = self.doors.result(robot, points)
        ahead = [dict(x=round(p.door.x, 2), y=round(p.door.y, 2), width_m=round((p.seen or p.door).width, 2),
                      measured=p.seen is not None, straight=p.fitted,
                      beside_map_cm=round(100 * float(p.door.local([(p.seen.x, p.seen.y)])[0, 1]), 1) if p.seen else None)
                 for p in self.doors.passages if not p.passed]
        return (original if result is self.doors.path else as_path(result, original)), ahead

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
