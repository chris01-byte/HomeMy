"""The node around door_path: map, scan, and position in, the driven path out; in any doubt the planner's path."""

import json
import math

import numpy as np
import pytest

rclpy = pytest.importorskip("rclpy")

from geometry_msgs.msg import PoseStamped, TransformStamped          # noqa: E402
from nav2_msgs.action import SmoothPath                               # noqa: E402
from nav_msgs.msg import OccupancyGrid, Path                          # noqa: E402
from rclpy.duration import Duration                                   # noqa: E402
from sensor_msgs.msg import LaserScan, PointCloud2                    # noqa: E402

from homemy_navigation.door_path import Limits, clearance               # noqa: E402
from homemy_navigation.door_path_node import DoorPathNode             # noqa: E402

DOOR_X, DOOR_Y, OFF = 2.0, 1.0, 0.04          # the real door lies 4 cm beside the one on the map
LIDAR_X = 0.0694


@pytest.fixture()
def node():
    rclpy.init()
    node = DoorPathNode()
    yield node
    node.destroy_node()
    rclpy.shutdown()


def grid(half=0.40) -> OccupancyGrid:
    message = OccupancyGrid()
    message.header.frame_id = "map"
    message.info.resolution, message.info.width, message.info.height = 0.05, 120, 100
    message.info.origin.position.x, message.info.origin.position.y = -1.0, -1.5
    message.info.origin.orientation.w = 1.0
    cells = np.zeros((100, 120), dtype=np.int8)
    ys = -1.5 + (np.arange(100) + 0.5) * 0.05
    cells[np.abs(ys - DOOR_Y) > half, 59:61] = 100                      # x 1.95 to 2.05
    message.data = cells.ravel().tolist()
    return message


def scan(node, x, y, half=0.40) -> LaserScan:
    """The wall as the LiDAR sees it from x, y looking along +x."""

    message = LaserScan()
    message.header.frame_id, message.header.stamp = "lidar_link", node.get_clock().now().to_msg()
    message.angle_min, message.angle_increment = -math.pi, 2 * math.pi / 2160
    message.angle_max, message.range_min, message.range_max = math.pi, 0.02, 25.0
    angles = message.angle_min + np.arange(2160) * message.angle_increment
    with np.errstate(divide="ignore"):
        ranges = np.where(np.cos(angles) > 0.05, (DOOR_X - 0.05 - x - LIDAR_X) / np.cos(angles), np.inf)
    hits = y + ranges * np.sin(angles)
    message.ranges = np.where(np.abs(hits - DOOR_Y - OFF) > half, ranges, np.inf).astype(np.float32).tolist()
    return message


def planned() -> Path:
    path = Path()
    path.header.frame_id = "map"
    for x in np.arange(0.0, 4.0, 0.05):
        pose = PoseStamped()
        pose.header.frame_id = "map"
        pose.pose.position.x, pose.pose.position.y, pose.pose.orientation.w = float(x), 0.8 + 0.08 * float(x), 1.0
        path.poses.append(pose)
    path.poses[-1].pose.orientation.z, path.poses[-1].pose.orientation.w = 0.6, 0.8
    return path


def stand(node, x, y) -> None:
    for parent, child, dx, dy in (("map", "base_link", x, y), ("base_link", "lidar_link", LIDAR_X, 0.0)):
        t = TransformStamped()
        t.header.frame_id, t.child_frame_id = parent, child
        t.transform.translation.x, t.transform.translation.y, t.transform.rotation.w = dx, dy, 1.0
        node.tf.set_transform_static(t, "test")


class Goal:
    def __init__(self, path):
        self.request, self.done = SmoothPath.Goal(path=path), False

    def succeed(self):
        self.done = True


def ask(node, path):
    told = []
    node.status_pub.publish = lambda message: told.append(json.loads(message.data))
    goal = Goal(path)
    result = node._execute(goal)
    assert goal.done and result.was_completed
    return result.path, told[-1] if told else None


def test_the_path_goes_through_the_measured_middle_and_ends_at_the_goal(node):
    node.map = grid()
    stand(node, 0.8, 0.86)
    node.scan = scan(node, 0.8, 0.86)
    path, status = ask(node, planned())
    middle = [p.pose.position.y for p in path.poses if abs(p.pose.position.x - DOOR_X) < 0.25]
    assert len(middle) > 5 and max(abs(y - DOOR_Y - OFF) for y in middle) < 0.012
    assert path.poses[-1] == planned().poses[-1] and path.header.frame_id == "map"
    [door] = status["doors"]
    assert door["measured"] and door["straight"] and door["beside_map_cm"] == pytest.approx(100 * OFF, abs=1.0)
    assert status["reason"] == ""


@pytest.mark.parametrize("missing", ["map", "scan", "position", "old scan"])
def test_whatever_is_missing_the_planners_path_goes_back(node, missing):
    if missing != "map":
        node.map = grid()
    if missing != "position":
        stand(node, 0.8, 0.86)
    if missing != "scan":
        node.scan = scan(node, 0.8, 0.86)
    if missing == "old scan":
        node.scan.header.stamp.sec -= 2
    path, status = ask(node, planned())
    assert path == planned() and status["doors"] == [] and status["reason"]


def test_without_a_door_the_message_is_not_touched(node):
    node.map = grid()
    node.map.data = [0] * len(node.map.data)
    stand(node, 0.8, 0.86)
    node.scan = scan(node, 0.8, 0.86)
    path, status = ask(node, planned())
    assert path == planned() and (status is None or status["reason"] == "")


def test_a_short_gap_in_the_scan_keeps_the_last_good_answer(node):
    node.map = grid()
    stand(node, 0.8, 0.86)
    node.scan = scan(node, 0.8, 0.86)
    good, _ = ask(node, planned())
    node.scan.header.stamp.sec -= 2
    path, status = ask(node, planned())
    assert path == good != planned() and status["reason"].startswith("bridged")
    node.bridge = 0.0
    path, status = ask(node, planned())
    assert path == planned() and not status["reason"].startswith("bridged")


def test_near_a_narrow_door_the_exact_controller_drives(node):
    told = []
    node.controller_pub.publish = lambda message: told.append(message.data)
    node.map = grid()
    stand(node, 1.0, 0.88)
    node.scan = scan(node, 1.0, 0.88)
    ask(node, planned())
    node.doors.limits = Limits(narrow=0.85)
    ask(node, planned())
    assert told == ["FollowPath", "Door"]


def cloud(node, points, age=0.0) -> PointCloud2:
    """Points in base_footprint, in the format of homemy_l2."""

    data = np.zeros((len(points), 5), dtype="<f4")
    data[:, :3] = points
    message = PointCloud2(height=1, width=len(points), point_step=20, row_step=20 * len(points), is_dense=True, data=data.tobytes())
    message.header.frame_id = "base_footprint"
    message.header.stamp = (node.get_clock().now() - Duration(seconds=age)).to_msg()
    return message


@pytest.mark.parametrize("height, age, counts", [(0.6, 0.0, True), (1.6, 0.0, False), (0.6, 3.0, False)])
def test_what_only_the_l2_sees_moves_the_way_to_the_door(node, height, age, counts):
    """An open drawer in front of the door; a lamp above the robot and an old cloud change nothing."""

    node.map = grid()
    stand(node, 0.6, 0.85)
    footprint = TransformStamped()
    footprint.header.frame_id, footprint.child_frame_id = "base_link", "base_footprint"
    footprint.transform.translation.x, footprint.transform.rotation.w = -0.0906, 1.0
    node.tf.set_transform_static(footprint, "test")
    node.scan = scan(node, 0.6, 0.85)
    before, status = ask(node, planned())
    assert status["reason"] == "" and status["doors"][0]["measured"]
    drawer = np.array([(x, y, height) for x in np.arange(0.95, 1.25, 0.02) for y in np.arange(0.35, 0.68, 0.02)])      # x, y on the map
    node.cloud = cloud(node, drawer - (0.6 - 0.0906, 0.85, 0.0), age)
    after, _ = ask(node, planned())
    way = np.array([(p.pose.position.x, p.pose.position.y) for p in after.poses])
    if counts:
        assert clearance(way, drawer[:, :2]) > Limits().half_width + 0.02 > clearance(
            np.array([(p.pose.position.x, p.pose.position.y) for p in before.poses]), drawer[:, :2])
    else:
        assert after == before


def test_it_tells_the_motion_gate_how_little_room_is_enough_and_falls_silent_again(node):
    told = []
    node.side_pub.publish = lambda message: told.append(round(message.data, 4))
    node._tell_side_margin()                            # nothing known yet
    node.map = grid(half=0.33)
    stand(node, 1.0, 0.95)
    node.scan = scan(node, 1.0, 0.95, half=0.34)
    path, status = ask(node, planned())
    assert status["doors"][0]["measured"] and status["controller"] == "Door"
    node._tell_side_margin()
    assert told == []                                   # still 1 m away
    stand(node, DOOR_X - 0.2, DOOR_Y + OFF)
    node._tell_side_margin()
    assert told == [0.005]
    node.fitted_at -= Duration(seconds=3)               # the tree has stopped asking
    node._tell_side_margin()
    assert told == [0.005]
