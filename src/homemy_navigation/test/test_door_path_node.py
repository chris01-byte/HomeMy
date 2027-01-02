"""The node around door_path: map, scan, and position in, the driven path out; in any doubt the planner's path."""

import asyncio
import contextlib
import json
import math
import os
import pathlib
import subprocess
import sys
import threading
import time
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

rclpy = pytest.importorskip("rclpy")

from action_msgs.msg import GoalStatus                               # noqa: E402
from geometry_msgs.msg import PoseStamped, TransformStamped          # noqa: E402
from nav2_msgs.action import ComputePathToPose, SmoothPath            # noqa: E402
from map_msgs.msg import OccupancyGridUpdate                          # noqa: E402
from nav_msgs.msg import OccupancyGrid, Odometry, Path                # noqa: E402
from rclpy.duration import Duration                                   # noqa: E402
from rclpy.time import Time                                           # noqa: E402
from sensor_msgs.msg import LaserScan, PointCloud2                    # noqa: E402
from std_msgs.msg import Bool, Header, String  # noqa: E402

from homemy_navigation import door_path, door_path_node                 # noqa: E402
from homemy_navigation.door_path import Limits, clearance               # noqa: E402
from homemy_navigation.door_path_node import OCCUPIED_WITHIN, PERHAPS_WITHIN, DoorPathNode              # noqa: E402
from homemy_navigation.true_shape import Things                          # noqa: E402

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


def stand(node, x, y, wheels=None, yaw=0.0) -> None:
    """The localization puts the robot at x, y on the map. wheels: where its odometry says it is, if that is not the same."""

    wheels = wheels or (x, y)
    for parent, child, dx, dy in (("map", "odom", x - wheels[0], y - wheels[1]), ("odom", "base_link", *wheels),
                                  ("base_link", "lidar_link", LIDAR_X, 0.0)):
        t = TransformStamped()
        t.header.frame_id, t.child_frame_id = parent, child
        turn = yaw if child == "base_link" else 0.0
        t.transform.translation.x, t.transform.translation.y = dx, dy
        t.transform.rotation.z, t.transform.rotation.w = math.sin(turn / 2.0), math.cos(turn / 2.0)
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


def test_what_is_gone_from_the_map_makes_no_narrow_place_any_more(node):
    """The map has the wall with its door, and in truth nothing stands there any more (gone.py)."""

    node._on_map(grid())
    stand(node, 0.8, 0.86)
    node.scan = scan(node, 0.8, 0.86, half=9.0)
    _, status = ask(node, planned())
    assert len(status["doors"]) == 1
    update = OccupancyGridUpdate(x=59, y=0, width=2, height=100, data=[0] * 200)
    update.header.frame_id = "map"
    node._on_map_update(update)
    for _ in range(2):                                                      # the tree goes on with the very same path
        path, _ = ask(node, planned())
        assert node.doors.passages == [] and path == planned()
    walls = node.doors.walls
    node._on_map_update(update)
    assert node.doors.walls is walls                                        # told once more: nothing new
    node.doors = None                                                       # and it still knows it when it begins anew
    ask(node, planned())
    assert node.doors.passages == []
    node._on_map(grid(half=0.30))
    assert node.update is None                                              # another map


@pytest.mark.parametrize("wrong", [dict(x=119, y=0, width=2, height=1), dict(frame="odom")])
def test_an_update_that_does_not_fit_the_map_is_ignored(node, wrong):
    node._on_map(grid())
    update = OccupancyGridUpdate(x=wrong.get("x", 59), y=wrong.get("y", 0), width=wrong.get("width", 1), height=wrong.get("height", 1), data=[0])
    update.header.frame_id = wrong.get("frame", "map")
    node._on_map_update(update)
    assert node.update is None


def test_the_same_map_once_more_is_no_new_one(node):
    """After a crash of the localization the map is loaded again, and in the middle of a door the robot forgot all that it had measured
    there: it stood in front of the handle until the mission gave up (whole software, GitHub, 2026-12-26)."""

    node._on_map(grid())
    stand(node, 0.8, 0.86)
    node.scan = scan(node, 0.8, 0.86)
    ask(node, planned())
    doors, holds = node.doors, node.holds
    assert doors.passages[0].seen is not None and holds is not None
    again = grid()
    again.info.map_load_time = again.header.stamp = node.get_clock().now().to_msg()
    node._on_map(again)
    assert node.doors is doors and node.holds is holds
    for other in (grid(half=0.45), grid()):                             # the door is wider, and then the map lies elsewhere
        other.info.origin.position.x += 0.0 if other.data != grid().data else 0.05
        node._on_map(other)
        assert node.doors is None and node.holds is None and node.map is other
        node.doors, node.holds = doors, holds


@pytest.mark.parametrize("missing", ["map", "scan", "position", "old scan"])
def test_whatever_is_missing_the_planners_path_goes_back(node, missing):
    node.began -= node.first_look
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


@pytest.mark.parametrize("missing", ["map", "scan"])
def test_right_after_its_start_the_robot_waits_until_this_program_sees_something(node, missing):
    """It had crashed in the middle of a door. The controller got the planner's path for a moment, found a post too near beside it, and the
    drive was over (whole software, 2026-12-26)."""

    stand(node, 0.8, 0.86)
    if missing != "map":
        node.map = grid()
    if missing != "scan":
        node.scan = scan(node, 0.8, 0.86)
    path, status = ask(node, planned())
    assert status["waiting"] == "not measured" and status["controller"] == "Through" and status["reason"]
    assert [(round(p.pose.position.x, 3), round(p.pose.position.y, 3)) for p in path.poses] == [(0.8, 0.86)] * 2
    node.map, node.scan = grid(), scan(node, 0.8, 0.86)
    path, status = ask(node, planned())                                 # and then it goes on
    assert len(path.poses) > 20 and not status["waiting"] and not status["reason"]


def test_without_a_door_the_message_is_not_touched(node):
    node.map = grid()
    node.map.data = [0] * len(node.map.data)
    stand(node, 0.8, 0.86)
    node.scan = scan(node, 0.8, 0.86, half=0.60)                            # and nothing stands so near that the path would move away from it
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


def test_the_answer_is_never_an_empty_path(node):
    """Whatever comes out of the rule: the controller takes a path without poses for an error, and the drive is over."""

    node.map = grid(0.325)
    x, y = 1.45, DOOR_Y
    stand(node, x, y)
    node.scan = scan(node, x, y, half=0.47)             # nothing like the door on the map: not measured, so it waits here
    route = planned()
    route.poses = [p for p in route.poses if p.pose.position.x > x]
    for points in (None, np.array([[x, y]]), np.empty((0, 2))):
        if points is not None:
            node.doors.result = lambda *_, points=points: points
        path, status = ask(node, route)
        assert len(path.poses) >= 2 and (status is None or status["reason"] == ""), status          # None: the same as before
        assert math.dist((path.poses[-1].pose.position.x, path.poses[-1].pose.position.y), (x, y)) < 0.1


@pytest.mark.parametrize("to_a_table", [False, True])
def test_once_at_the_goal_it_only_turns_until_it_is_clearly_beside_it(node, to_a_table):
    """At 15 cm it went on turning to and fro between the way and the heading of the goal (found by the L2 session, 2026-12-24).

    In front of a table it comes no closer either. With 8 cm it went on to where it could not turn round any more (GitHub, 2027-01-01)."""

    node._on_to_a_table(Bool(data=to_a_table))
    node.map = grid()
    node.map.data = [0] * len(node.map.data)
    route, end = planned(), planned().poses[-1].pose
    heading = end.orientation.z, end.orientation.w

    def answer(away, given=route):
        stand(node, end.position.x - away, end.position.y)
        node.scan = scan(node, end.position.x - away, end.position.y)
        path, status = ask(node, given)
        assert status is None or status["reason"] == ""
        here = [(p.pose.position.x, p.pose.orientation.z, p.pose.orientation.w) for p in path.poses]
        if path == given:
            return "drives"
        assert here == 2 * [pytest.approx((end.position.x - away, *heading))], here
        return "turns"

    assert [answer(away) for away in (0.40, 0.16, 0.149, 0.16, 0.163, 0.14)] == ["drives", "drives", "turns", "turns", "turns", "turns"]
    assert [answer(away) for away in (0.166, 0.16, 0.14)] == ["drives", "drives", "turns"]
    other = planned()                                       # the next order leads to the same place, but looks the other way
    other.poses[-1].pose.orientation.z = -0.6
    assert answer(0.16, other) == "drives"


def test_where_the_approach_to_a_table_begins_it_has_to_stand_straight(node):
    """Nav2 calls a goal reached 15 cm and 17 degrees before it. So 17 of 17 approaches began askew, the L2 saw too little behind one of the shoulders, and
    the arm took nothing (whole software with the program of the arm, 2027-01-01)."""

    clock, goal = [100.0], (2.0, 1.0, 0.5)
    node._seconds = lambda: clock[0]
    at = lambda away, askew: node._checker_for(goal, (2.0 - away, 1.0, 0.5 + askew))                                        # noqa: E731
    assert at(0.10, 0.2) == "goal_checker"                              # nobody says that this leads to a table
    node._on_to_a_table(Bool(data=True))
    assert [at(away, 1.0) for away in (0.60, 0.40, 0.10)] == ["goal_checker", "at_a_table", "at_a_table"]
    node.way_back.stuck_at = (0.0, 0.0)
    assert node.way_back.going and at(0.10, 0.2) == "goal_checker"
    node.way_back.stuck_at = None
    told, clock[0] = [], 199.0
    at(0.40, 1.0)
    for clock[0] in (200.0, 204.0, 207.9, 208.1, 212.0):                # something holds it 10 cm and 11 degrees before it
        told.append(at(0.10, 0.2))
    assert told == ["at_a_table"] * 3 + ["goal_checker"] * 2
    assert at(0.10, 0.5) == at(0.10, 0.2) == "at_a_table"               # it has moved on since then: so once more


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


def test_a_turn_with_hardly_more_room_than_it_needs_is_a_slow_one(node):
    """3 cm beside an arm as soon as it had turned 5 degrees too far: at full speed the motion gate would not let it begin (home w3_4, 2026-12-29)."""

    node.map = grid()
    stand(node, 1.0, 0.88)
    node.scan = scan(node, 1.0, 0.88)
    ask(node, planned())
    doors = node.doors
    robot, path = (1.0, 1.0, 0.0), np.array([1.0, 1.0]) + np.arange(0.0, 0.41, 0.05)[:, None] * (math.cos(0.17), math.sin(0.17))       # 10 degrees
    corner = lambda turned, room: np.array([1.0, 1.0]) + (0.343 + room) * np.array([math.cos(turned - 2.42), math.sin(turned - 2.42)])  # noqa: E731
    for room, slowly in ((0.10, False), (0.030, True)):                     # a post behind the right rear corner, where that comes after 15 degrees
        post = corner(0.26, room) + 0.004 * np.array([(a, b) for a in range(3) for b in range(3)])
        doors.things = Things(post), robot
        assert doors.turns_tight(path, robot) is slowly, room
    assert not doors.turns_tight(np.array([1.0, 1.0]) + np.arange(0.0, 0.41, 0.05)[:, None] * (1.0, 0.0), robot)       # straight on
    doors.things = None
    assert not doors.turns_tight(path, robot)


def test_when_something_stands_beside_the_path_it_asks_the_planner_for_another_one(node, monkeypatch):
    """0.32 m beside it: valid for the planner, which knows 0.26 m, and too near for the arms. At most three times: there may be no other."""

    clock, words = [100.0], []
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.plan_pub.publish = lambda message: words.append(message.data)
    node.map = grid()
    node.map.data = [0] * len(node.map.data)                            # no door on the way
    stand(node, 0.8, 0.86)
    node.scan = scan(node, 0.8, 0.86)
    nothing = [math.inf] * len(node.scan.ranges)
    k = round((math.atan2(0.32, 1.0 - LIDAR_X) + math.pi) / node.scan.angle_increment)         # 1 m ahead
    box = nothing[:k - 4] + [math.hypot(0.32, 1.0 - LIDAR_X)] * 9 + nothing[k + 5:]
    node.scan.ranges = nothing
    ask(node, planned())
    assert words == ["keep"]
    node.scan.ranges = box
    told = []
    for _ in range(9):
        clock[0] += 1.0
        node.scan.header.stamp = node.get_clock().now().to_msg()        # on a slow computer nine answers take longer than a scan stays fresh
        status = ask(node, planned())[1]                                # None: the same as before
        told.append(status and status["asks_for_another_path"])
    assert words[1:] == ["anew", "keep", "keep"] * 3 and told == [True, False, None] * 3
    for node.scan.ranges in (nothing, box):                             # it has gone: then it counts from the beginning
        node.scan.header.stamp = node.get_clock().now().to_msg()
        ask(node, planned())
    assert words[-2:] == ["keep", "anew"]


def test_when_the_shorter_way_closes_it_stands_for_some_seconds_and_asks_for_it_anew(node, monkeypatch):
    clock, words = [100.0], []
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.plan_pub.publish = lambda message: words.append(message.data)
    node.map = grid()
    node.map.data = [0] * len(node.map.data)
    stand(node, 0.8, 0.86)
    node.scan = scan(node, 0.8, 0.86)
    node.scan.ranges = [math.inf] * len(node.scan.ranges)

    def answer(path):
        clock[0] += 1.0
        node.scan.header.stamp = node.get_clock().now().to_msg()
        shown, status = ask(node, path)
        return math.hypot(shown.poses[-1].pose.position.x - 0.8, shown.poses[-1].pose.position.y - 0.86), status

    way_round = planned()
    for x, y in ((0.8, 4.0), (3.95, 4.0), (3.95, 1.116)):
        pose = PoseStamped(header=way_round.header)
        pose.pose.position.x, pose.pose.position.y, pose.pose.orientation.w = x, y, 1.0
        way_round.poses.append(pose)
    del way_round.poses[17:-3]
    assert answer(planned())[0] > 3.0 and words == ["keep"]
    far, status = answer(way_round)
    assert far < 0.01 and status["waiting"] == "shorter way" and status["asks_for_another_path"] and words[-1] == "anew"
    assert answer(planned())[0] > 3.0 and words[-1] == "keep"
    assert [answer(way_round)[0] < 0.01 for _ in range(8)] == [True] * 6 + [False] * 2 and words[-1] == "keep"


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
    for _ in range(Limits().looks):                     # after the first looks it still waits: a handle could be in the way
        node.cloud = cloud(node, drawer - (0.6 - 0.0906, 0.85, 0.0), age)
        after, _ = ask(node, planned())
    way = np.array([(p.pose.position.x, p.pose.position.y) for p in after.poses])
    if counts:
        assert clearance(way, drawer[:, :2]) > Limits().half_width + 0.02 > clearance(
            np.array([(p.pose.position.x, p.pose.position.y) for p in before.poses]), drawer[:, :2])
    else:
        assert after == before


def test_it_tells_the_motion_gate_how_little_room_is_enough_and_falls_silent_again(node):
    told, leads, leans = [], [], []
    node.side_pub.publish = lambda message: told.append(round(message.data, 4))
    node.leads_pub.publish = lambda message: leads.append(message.data)
    node.leans_pub.publish = lambda message: leans.append(message.data)
    node._tell()                                        # nothing known yet
    assert leads == []                                  # started anew in the middle of a door it says nothing before its first answer
    node.map = grid(half=0.33)
    stand(node, 1.0, 0.95)
    node.scan = scan(node, 1.0, 0.95, half=0.34)
    path, status = ask(node, planned())
    assert status["doors"][0]["measured"] and status["controller"] == "Door"
    assert not node.at_work
    node._tell()
    assert told == [] and leads == [False]              # still 1 m away
    stand(node, DOOR_X - 0.2, DOOR_Y + OFF)
    node._tell()
    assert told == [0.005] and leads == [False, True] and leans == [False]
    stand(node, DOOR_X + 0.05, DOOR_Y + OFF, yaw=math.radians(6.0))         # one wheel leaves the threshold before the other
    node._tell()
    assert told == [0.005, 0.0135] and leads == [False, True, True] and leans == [False, True]
    node.holds = *node.holds[:3], node.holds[3] - Duration(seconds=3)       # the tree has stopped asking
    node._tell()
    assert len(told) == len(leans) == 2 and leads == [False, True, True, False]
    node.at_work = True                                 # it cannot finish an answer: the motion gate shall stop the robot
    node._tell()
    assert len(told) == len(leans) == 2 and leads == [False, True, True, False]


def test_on_its_way_back_it_may_come_as_close_again_as_it_was_let_on_its_way_there(node):
    """Behind a measured door it stood 1.6 cm beside the slanted leaf. With the usual 3 cm it could not go back out of there (home w1_4, 2026-12-30)."""

    told = []
    node.side_pub.publish = lambda message: told.append(round(message.data, 3))

    def tells(x, back):
        margin = SimpleNamespace(back=back, limits=Limits(), at=lambda robot: 0.01 if robot[0] < 2.30 else 0.03 if back else None, leans=lambda robot: False)
        stand(node, x, DOOR_Y)
        node.holds = margin, (0.0, 0.0, 0.0), back, node.get_clock().now()
        told.clear()
        node._tell()
        return told[-1] if told else None

    assert [tells(x, True) for x in (2.25, 2.34)] == [0.01, 0.03]                                       # it does not know how it came there
    assert [tells(x, False) for x in (2.10, 2.16, 2.22, 2.28, 2.34)] == [0.01] * 4 + [None]
    assert [tells(x, True) for x in (2.34, 2.32, 2.28, 2.50)] == [0.01] * 3 + [0.03]
    assert node._as_it_came((2.28, DOOR_Y, 0.1)) and not node._as_it_came((2.28, DOOR_Y, math.pi)) and not node._as_it_came((2.28, DOOR_Y + 0.2, 0.0))
    node._on_moved(Header(frame_id="moved"))
    assert tells(2.34, True) == 0.03


def test_it_goes_on_telling_while_it_works_out_the_next_answer(node):
    """That took a slow computer half a second. So long nobody told the margin, the motion gate fell back to 3 cm in the middle of the door and
    shut, 25 times in one drive (GitHub, 2026-12-25)."""

    told, at_work = [], []
    node.side_pub.publish = lambda message: told.append((round(message.data, 4), bool(at_work)))
    node.map = grid(half=0.33)
    stand(node, 1.0, 0.95)
    node.scan = scan(node, 1.0, 0.95, half=0.34)
    ask(node, planned())
    stand(node, DOOR_X - 0.2, DOOR_Y + OFF)
    works_out = node.doors.result

    def slowly(*known):
        at_work.append(1)
        node.doors.passages[0].seen = None                              # half way through, nothing about the door is known any more
        until = time.monotonic() + 1.0
        while time.monotonic() < until:
            np.linalg.inv(np.random.rand(60, 60))
        at_work.clear()
        return works_out(*known)

    node.doors.result = slowly
    telling = threading.Thread(target=node.keep_telling)
    telling.start()
    try:
        ask(node, planned())
    finally:
        node.done.set()
        telling.join(2.0)
    assert not telling.is_alive() and sum(during for _, during in told) >= 3 and {margin for margin, during in told if during} == {0.005}


def test_when_the_position_on_the_map_leaps_in_front_of_a_narrow_door_the_robot_does_not_notice(node):
    """The localization moves the robot 6.4 cm aside on the map; its wheels have not moved it. Until the next answer the
    controller must not steer for that, and the motion gate must still hear how little room is enough (simulation, 2026-12-24)."""

    told, shown, x, y = [], [], DOOR_X - 0.2, DOOR_Y + OFF
    node.side_pub.publish = lambda message: told.append(round(message.data, 4))
    node.path_pub.publish = shown.append
    node.map = grid(half=0.325)
    for here in (1.0, 1.4, x):
        stand(node, here, y, wheels=(here - 3.0, y + 1.0))
        node.scan = scan(node, here, y, half=0.34)
        before, status = ask(node, planned())
    middle = lambda path, door: np.mean([p.pose.position.y for p in path.poses if 0.0 < p.pose.position.x - door < 0.25])     # noqa: E731
    assert status["controller"] in ("Door", "Through") and before.header.frame_id == before.poses[0].header.frame_id == "odom"
    assert middle(before, DOOR_X - 3.0) == pytest.approx(y + 1.0, abs=0.01)         # by the wheels, straight on
    assert shown[-1].header.frame_id == "map" and middle(shown[-1], DOOR_X) == pytest.approx(y, abs=0.01)
    stand(node, x + 0.024, y - 0.064, wheels=(x - 3.0, y + 1.0))
    node._tell()
    assert told == [0.005]
    node.scan = scan(node, x, y, half=0.34)
    after, status = ask(node, planned())
    assert middle(after, DOOR_X - 3.0) == pytest.approx(y + 1.0, abs=0.01) and status["waiting"] == ""
    assert middle(shown[-1], DOOR_X) == pytest.approx(y - 0.064, abs=0.01)          # and the door lies there on the map now
    node._tell()
    assert told == [0.005, 0.005]


def test_the_way_leads_round_a_handle_that_was_not_seen_while_turning(node):
    """The handle as the L2 filter reports it: a few points beside the way. While the robot turns, they smear. So it waits
    in front of the door until it has had a good look: turning in from the hall, it once met the handle unprepared."""

    node.map = grid()
    stand(node, 1.0, DOOR_Y + OFF)
    footprint = TransformStamped()
    footprint.header.frame_id, footprint.child_frame_id = "base_link", "base_footprint"
    footprint.transform.translation.x, footprint.transform.rotation.w = -0.0906, 1.0
    node.tf.set_transform_static(footprint, "test")
    handle = np.array([(DOOR_X + away, DOOR_Y + OFF + 0.31, 1.05) for away in (0.60, 0.65, 0.72)])      # 9 cm nearer than the post
    turning = Odometry()
    turning.twist.twist.angular.z = 0.2

    def answer(times, turn):
        for _ in range(times):
            if turn:
                node._on_odom(turning)
            node.scan, node.cloud = scan(node, 1.0, DOOR_Y + OFF), cloud(node, handle - (1.0 - 0.0906, DOOR_Y + OFF, 0.0))
            made, _ = ask(node, planned())
        return np.array([(p.pose.position.x, p.pose.position.y) for p in made.poses]), json.loads(node.told)

    way, status = answer(4, turn=True)
    assert way[-1, 0] < DOOR_X - 0.5 and status["waiting"] == "not looked beside" and status["doors"][0]["stands_out_cm"] == []
    node.turned_at, node.yaw_rate = node.turned_at - Duration(seconds=2.0), 0.0
    way, status = answer(3, turn=False)
    room = clearance(way[np.abs(way[:, 0] - DOOR_X) < 1.0], handle[:, :2])
    assert room > 0.35 and status["waiting"] == "" and status["doors"][0]["stands_out_cm"] == [pytest.approx(9.0, abs=1.5)] and status["controller"] == "Door"


def test_stuck_in_a_narrow_door_the_robot_goes_back_on_its_own_way_and_tries_again(node, monkeypatch):
    """The odometry says where it came from; map and odometry differ by a shift here. The path back ends 15 cm (the goal
    tolerance) behind the 30 cm that are allowed, and the robot keeps looking ahead. So long it tells the stop latch of the
    L2 that it steers along a measured way."""

    clock, y, word = [100.0], DOOR_Y + OFF, []
    node.steers_back_pub.publish = word.append
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid(0.325)

    def at(x):
        stand(node, x, y, wheels=(x - 5.0, y))
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", x - 5.0, y
        message.pose.pose.orientation.w = 1.0
        node._on_odom(message)
        node.scan = scan(node, x, y, 0.34)
        path, _ = ask(node, planned())
        clock[0] += 1.0
        return path, json.loads(node.told)["controller"]

    for x in np.arange(1.20, 1.66, 0.05):
        assert at(float(x))[1] == "Door"
    node._tell()
    assert word == []
    node._on_stop_latch(String(data="closed: stopped: invalid source; waits for: no present obstacle cloud"))
    assert [at(1.65)[1] for _ in range(15)] == ["Door"] * 15            # the L2 is missing: nothing is in the way
    for _ in range(12):                                                 # it comes and goes, and is there whenever somebody asks
        node._on_stop_latch(String(data="closed: stopped: invalid source; waits for: no present obstacle cloud"))
        node._on_stop_latch(String(data="closed: stopped: invalid source; waits for a clear way"))
        assert at(1.65)[1] == "Door"
    clock[0] += 3.0                                                     # it stays, and still the robot does not get on
    stuck = [at(1.65) for _ in range(9)]
    node._tell()
    assert [message.data for message in word] == [True]
    assert [controller for _, controller in stuck[:7]] == ["Door"] * 7 and stuck[-1][1] == "Back"
    back = stuck[-1][0]
    assert back.header.frame_id == "odom" and back.poses[0].pose.position.x == pytest.approx(1.65 - 5.0, abs=0.01)
    assert back.poses[-1].pose.position.x == pytest.approx(1.65 - 5.0 - 0.45, abs=0.03)
    assert all(abs(p.pose.orientation.z) < 0.01 and abs(p.pose.position.y - y) < 0.01 for p in back.poses)
    went = [at(x) for x in (1.60, 1.55, 1.50, 1.45, 1.40)]
    assert [controller for _, controller in went] == ["Back"] * 4 + ["Door"]
    # Then it stands. The wheels still roll, and a turn that has room where this answer began may have none a few centimetres further back.
    assert all(math.dist((p.pose.position.x, p.pose.position.y), (1.40 - 5.0, y)) < 0.005 for p in went[-1][0].poses)
    node._tell()
    assert len(word) == 1
    path, _ = at(1.40)
    assert path.poses[-1].pose.position.x > DOOR_X - 5.0 + 0.5          # through the door again


@pytest.mark.parametrize("half, x, pause, first", [(0.34, 2.00, 20.0, "Back"), (0.34, 1.85, 20.0, "Back"), (0.34, 1.65, 20.0, "Door"), (0.34, 2.00, 90.0, "Through"),
                                                   (0.45, 2.00, 20.0, "FollowPath")])
def test_an_order_between_the_posts_of_a_narrow_door_begins_with_a_run_up(node, monkeypatch, half, x, pause, first):
    """A motor had failed in the kitchen door. From where it stood the robot came too late for the bend round the handle behind the door, stuck beside that
    four times, and the order failed (whole software, GitHub, 2026-12-31). Not in front of the door, not in a wide one, and not after a minute: then
    somebody may stand behind it. x: there it was halted, m."""

    clock, y, spot = [100.0], DOOR_Y + OFF, door_path.DoorPath.spot
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    monkeypatch.setattr(door_path.DoorPath, "spot", lambda *where: (there := spot(*where)) and replace(there, fresh=True))     # ``scan`` shows no posts from within
    node.map = grid(half - 0.015)

    def at(x):
        stand(node, x, y, wheels=(x - 5.0, y))
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", x - 5.0, y
        message.pose.pose.orientation.w = 1.0
        node._on_odom(message)
        node.scan = scan(node, x, y, half)
        path, _ = ask(node, planned())
        clock[0] += 1.0
        return path, json.loads(node.told)["controller"]

    before = {at(float(there))[1] for there in np.arange(1.20, x + 0.01, 0.05)}
    assert "Back" not in before
    clock[0] += pause
    path, controller = at(x)
    assert controller == first
    if first == "Back":
        assert path.poses[-1].pose.position.x == pytest.approx(x - 5.0 - 0.45, abs=0.04)          # 30 cm, and what the controller calls close enough
        went = [at(x - gone)[1] for gone in (0.05, 0.10, 0.15, 0.20, 0.25, 0.25, 0.20, 0.10, 0.0)]
        assert went[:4] == ["Back"] * 4 and "Back" not in went[4:]                                # only once


@pytest.mark.parametrize("left, speed, waits", [(0.045, 0.05, True), (0.12, 0.05, False), (0.045, 0.0, False), (-0.02, 0.05, True)])
def test_the_answer_comes_when_the_robot_is_where_it_has_to_turn(node, left, speed, waits):
    """Not a second later. If something holds the robot, or another answer comes before that, there is nothing to wait for."""

    began = time.monotonic()
    at = lambda: 1.0 + speed * (time.monotonic() - began)                                       # noqa: E731
    node.on_map = 0.0, 0.0, 0.0
    node._pose = lambda *names: (at(), 0.5, 0.0)

    class Doors:
        left_to_the_turn = staticmethod(lambda robot: 1.0 + left - robot[0])

    node.doors = Doors()
    robot = node._where_it_turns(node.get_clock().now())
    assert (robot is not None) == waits and time.monotonic() - began < 1.5
    if waits:
        assert robot[0] == pytest.approx(1.0 + max(left, 0.0) - 0.005, abs=0.006)


def test_as_soon_as_the_casters_are_off_the_threshold_it_may_steer_not_only_at_the_next_answer(node):
    """There are 18 cm left to move over in front of the handle, and the next answer comes up to a second later: 5 cm."""

    y, told = DOOR_Y + OFF, []
    node.map = grid(0.325)
    node.controller_pub.publish = lambda message: told.append(message.data)

    def rolls(x):
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", x + 7.0, y - 3.0
        message.pose.pose.orientation.w = 1.0
        node._on_odom(message)

    for x in (1.20, 1.60, 2.00, 2.20):
        rolls(x)
        stand(node, x, y, wheels=(x + 7.0, y - 3.0))
        node.scan = scan(node, x, y, 0.34)
        ask(node, planned())
    assert told == ["Door", "Door", "Through", "Over"]
    for x in np.arange(2.20, 2.40, 0.01):
        rolls(float(x))
    face = DOOR_X - 0.05
    assert told[4:] == ["Through"] and node.doors.over_for == pytest.approx(face + 0.33 - 2.20, abs=0.02)


def test_handles_and_going_back_can_be_switched_off(node, monkeypatch):
    node.evade, node.may_go_back = False, False
    clock, y = [100.0], DOOR_Y + OFF
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid(0.325)
    footprint = TransformStamped()
    footprint.header.frame_id, footprint.child_frame_id, footprint.transform.rotation.w = "base_link", "base_footprint", 1.0
    node.tf.set_transform_static(footprint, "test")
    for x in (1.0, 1.2, 1.4, *[1.65] * 14):
        stand(node, x, y)
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", x, y
        message.pose.pose.orientation.w = 1.0
        node._on_odom(message)
        node.scan = scan(node, x, y, 0.34)
        node.cloud = cloud(node, [(DOOR_X + 0.6 - x, 0.28, 1.05), (DOOR_X + 0.7 - x, 0.28, 1.05)])
        ask(node, planned())
        clock[0] += 1.0
        status = json.loads(node.told)
        assert status["doors"][0]["stands_out_cm"] == [] and status["controller"] != "Back"


def test_with_spinning_wheels_in_a_door_it_goes_back_at_once(node, monkeypatch):
    """On the edge of a threshold the odometry runs on, but the LiDAR sees the same picture. The way back is the way it
    came before the wheels began to spin."""

    clock, y = [100.0], DOOR_Y + OFF
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid(0.325)
    node.lidar_x = LIDAR_X

    def drive(x, truth):
        """x: what the odometry says. Ten scans for every 5 cm, then the question of the behavior tree."""

        for part in np.linspace(-0.045, 0.0, 10):
            message = Odometry()
            message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", x + part, y
            message.pose.pose.orientation.w, message.header.stamp = 1.0, node.get_clock().now().to_msg()
            node._on_odom(message)
            node._on_scan(scan(node, truth(x + part), y, 0.34))
        stand(node, truth(x), y, wheels=(x, y))
        node.scan = scan(node, truth(x), y, 0.34)
        ask(node, planned())
        clock[0] += 1.0
        return json.loads(node.told)["controller"]

    for x in np.arange(1.00, 1.51, 0.05):
        assert drive(float(x), lambda v: v) == "Door"
    controllers = [drive(1.50 + 0.05 * i, lambda v: 1.50) for i in range(1, 6)]
    assert "Back" in controllers and controllers.index("Back") <= 3     # not after 8 s
    way = np.array([p[1:3] for p in node.way_back.track])
    assert np.ptp(way[:, 0]) == pytest.approx(0.50, abs=0.07)            # without the 15 cm that the wheels only spun


def test_somebody_who_left_while_it_looked_elsewhere_is_gone_in_a_large_room_too(node, monkeypatch):
    """The small LiDAR looks through where they stood, and its beams end 3.5 m behind that (seen_before.py, long drive "menschen", GitHub, 2026-12-31)."""

    clock, somebody = [100.0], np.array([(1.0 + 0.2 * math.cos(a), 1.0 + 0.2 * math.sin(a), z) for a in np.linspace(0, 6.2, 25) for z in (0.4, 0.8, 1.2)])
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map, node.lidar_x = grid(), LIDAR_X
    cells = np.zeros((100, 120), dtype=np.int8)
    cells[[0, -1], :] = cells[:, [0, -1]] = 100                         # a room of 6 x 5 m with nothing in it
    node.map.data = cells.ravel().tolist()
    footprint = TransformStamped()
    footprint.header.frame_id, footprint.child_frame_id = "base_link", "base_footprint"
    footprint.transform.translation.x, footprint.transform.rotation.w = -0.0906, 1.0
    node.tf.set_transform_static(footprint, "test")

    def look(x, y, yaw, there, l2=True):
        """The robot stands at x, y, yaw. there: somebody stands at 1.0, 1.0. l2: the L2 shows them. What counts for it although the L2 cannot look?"""

        stand(node, x, y)
        turned = TransformStamped()
        turned.header.frame_id, turned.child_frame_id = "odom", "base_link"
        turned.transform.translation.x, turned.transform.translation.y = x, y
        turned.transform.rotation.z, turned.transform.rotation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        node.tf.set_transform_static(turned, "test")
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", x, y
        message.pose.pose.orientation = turned.transform.rotation
        node._on_odom(message)
        c, s = math.cos(yaw), math.sin(yaw)
        eye, node.scan = (x + LIDAR_X * c, y + LIDAR_X * s), scan(node, x, y)
        way = yaw + node.scan.angle_min + np.arange(2160) * node.scan.angle_increment
        with np.errstate(divide="ignore"):
            ranges = np.minimum(np.where(np.cos(way) > 0, 4.95 - eye[0], -0.95 - eye[0]) / np.cos(way), np.where(np.sin(way) > 0, 3.45 - eye[1], -1.45 - eye[1]) / np.sin(way))
        for leg in ((1.0, 0.9), (1.0, 1.1)) if there else ():
            along, beside = (leg[0] - eye[0]) * np.cos(way) + (leg[1] - eye[1]) * np.sin(way), (leg[1] - eye[1]) * np.cos(way) - (leg[0] - eye[0]) * np.sin(way)
            on = (along > 0) & (np.abs(beside) < 0.05)
            ranges[on] = np.minimum(ranges[on], along[on] - np.sqrt(0.0025 - beside[on] ** 2))
        node.scan.ranges = ranges.astype(np.float32).tolist()
        middle = somebody - (x - 0.0906 * c, y - 0.0906 * s, 0.0)
        points = np.stack([middle[:, 0] * c + middle[:, 1] * s, middle[:, 1] * c - middle[:, 0] * s, middle[:, 2]], axis=1)
        node.cloud = cloud(node, points if there and l2 else [(2.0, 0.0, 0.5)])
        ask(node, planned())
        clock[0] += 1.3
        return len(node.doors.before)

    assert [look(0.1, 1.0, 0.0, True) for _ in range(4)][-1] == 0       # it looks at them: the present cloud counts
    beside = 0.45, 1.1, math.radians(110.0)
    assert min([look(*beside, True, False) for _ in range(12)][-8:]) > 10                    # it looks elsewhere, and they still stand there
    assert [look(*beside, False) for _ in range(6)][-1] == 0            # they have gone


def test_it_knows_the_rooms_of_the_map_that_it_drives_on_and_no_others(node):
    """A place that joins two rooms is a door (test_door_path.py). homemy_room_manager tells them, latched, as often as anything changes there."""

    room = lambda x0, x1: dict(id="a", name="A", polygon=[dict(x=x, y=y) for x, y in ((x0, -1.5), (x1, -1.5), (x1, 3.5), (x0, 3.5))])      # noqa: E731
    told = dict(map_ref=dict(width=120, height=100, resolution=0.05000000074505806, origin=dict(position=dict(x=-1.0, y=-1.5, z=0.0), yaw=0.0)),
                rooms=[room(-1.0, 1.95), room(2.05, 5.0)])
    say = lambda semantic_map: node._on_rooms(String(data=json.dumps(dict(semantic_map=semantic_map))))       # noqa: E731
    say(told)                                                           # before there is a map
    node.map, node.lidar_x = grid(half=0.36), LIDAR_X
    stand(node, 1.0, DOOR_Y)
    node.scan = scan(node, 1.0, DOOR_Y, half=0.34)
    ask(node, planned())
    assert len(node.doors.rooms) == 2 and [p.real for p in node.doors.passages] == [True]
    say(dict(told, rooms=[room(-1.0, 5.0)]))                            # one large room: then it is a gap in the middle of it
    assert [p.real for p in node.doors.passages] == [False]
    say(dict(told, map_ref=dict(told["map_ref"], width=121)))           # those of another map say nothing
    assert node.doors.rooms == []
    for nothing in (None, dict(told, map_ref=None, rooms=[])):          # none are drawn
        say(nothing)
        assert node.doors.rooms == [] and node.rooms is None


@pytest.mark.parametrize("allowed", [True, False])
def test_at_the_edge_of_a_carpet_the_robot_goes_back_and_tries_again(node, monkeypatch, allowed):
    """Owner decision 2026-12-23. The odometry runs on, but the LiDAR sees the same picture. No door is near."""

    clock, edge = [100.0], 0.60
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map, node.lidar_x, node.may_go_back_on_floor = grid(), LIDAR_X, allowed
    told = []
    node.spin_pub.publish = told.append

    def drive(x, truth):
        for part in np.linspace(-0.045, 0.0, 10):
            message = Odometry()
            message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", x + part, DOOR_Y
            message.pose.pose.orientation.w, message.header.stamp = 1.0, node.get_clock().now().to_msg()
            node._on_odom(message)
            node._on_scan(scan(node, truth(x + part), DOOR_Y))
        stand(node, truth(x), DOOR_Y, wheels=(x, DOOR_Y))
        node.scan = scan(node, truth(x), DOOR_Y)
        path, _ = ask(node, planned())
        clock[0] += 1.0
        return path, json.loads(node.told)

    for x in np.arange(0.0, edge + 0.01, 0.05):
        assert drive(float(x), lambda v: v)[1]["controller"] == "FollowPath"
    said = [drive(edge + 0.05 * i, lambda v: edge) for i in range(1, 7 if allowed else 30)]
    if not allowed:
        gives_up = [status["waiting"] for _, status in said].index("wheels spin")           # it has tried on twice before that
        assert 15 <= gives_up <= 25 and all(status["controller"] != "Back" for _, status in said)
        return
    since = told[0]
    assert since.stamp.sec + since.stamp.nanosec * 1e-9 == pytest.approx(112.0, abs=1.1)    # when it reached the edge
    [back, status] = next(s for s in said if s[1]["controller"] == "Back")
    here = node.good[4].poses                                           # on the map; the controller gets it by the wheels
    assert status["waiting"] == "" and back.header.frame_id == "odom" and here[0].pose.position.x == pytest.approx(edge, abs=0.01)
    assert here[-1].pose.position.x == pytest.approx(edge - 0.45, abs=0.04)                 # 15 cm behind the 30 cm, the goal tolerance


def test_it_goes_past_a_shoe_rack_that_only_the_l2_sees_in_the_middle_and_says_so(node):
    """A hall of 1.15 m along x, and at its left wall a rack 10 cm high that leaves 0.74 m."""

    node.map = grid()
    cells = np.zeros((100, 120), dtype=np.int8)
    cells[[38, 62], :] = 100                                            # y 0.40 to 0.45 and 1.60 to 1.65
    node.map.data = cells.ravel().tolist()
    x, y = -0.5, 1.02
    stand(node, x, y)
    footprint = TransformStamped()
    footprint.header.frame_id, footprint.child_frame_id = "base_link", "base_footprint"
    footprint.transform.translation.x, footprint.transform.rotation.w = -0.0906, 1.0
    node.tf.set_transform_static(footprint, "test")
    node.scan = scan(node, x, y)
    angles = node.scan.angle_min + np.arange(2160) * node.scan.angle_increment
    with np.errstate(divide="ignore"):
        node.scan.ranges = np.where(np.sin(angles) > 0.0, (1.60 - y) / np.sin(angles), (0.45 - y) / np.sin(angles)).clip(0.0, 9.0).astype(np.float32).tolist()
    path = planned()
    for pose in path.poses:                                             # as the planner draws it: in the middle only behind the front edge
        pose.pose.position.x -= 0.5
        pose.pose.position.y = float(np.interp(pose.pose.position.x, [0.4, 1.1], [1.02, 0.85]))
    rack = np.array([(a, b, 0.10) for a in np.arange(1.0, 1.8, 0.02) for b in np.arange(1.19, 1.60, 0.02)])
    for _ in range(2):
        node.cloud = cloud(node, rack - (x - 0.0906, y, 0.0))
        answer, status = ask(node, path)
    assert status["low_thing"]["width_m"] == pytest.approx(0.74, abs=0.03) and status["low_thing"]["length_m"] == pytest.approx(0.8, abs=0.08)
    way = np.array([(p.pose.position.x, p.pose.position.y) for p in answer.poses])
    beside = way[(way[:, 0] > 0.65) & (way[:, 0] < 1.9)]
    assert len(beside) > 20 and np.abs(beside[:, 1] - 0.82).max() < 0.02
    assert status["controller"] == "FollowPath" and answer.poses[-1] == path.poses[-1]


def beside_a_wall(node, away, front=None) -> LaserScan:
    """A wall to the right of the robot, ``away`` from its axle and parallel to it, and one in front of it."""

    message = scan(node, 0.0, DOOR_Y)
    angles = message.angle_min + np.arange(2160) * message.angle_increment
    with np.errstate(divide="ignore"):
        side = np.where(np.sin(angles) < -0.02, -away / np.sin(angles), np.inf)
        ahead = np.where(np.cos(angles) > 0.02, ((front or 99.0) - LIDAR_X) / np.cos(angles), np.inf)
    message.ranges = np.minimum(np.minimum(side, ahead), 9.0).astype(np.float32).tolist()
    return message


def away_from_the_wall() -> Path:
    path = planned()
    path.poses = path.poses[:40]
    for i, pose in enumerate(path.poses):
        pose.pose.position.x, pose.pose.position.y = -2.0 - 0.01 * i, 0.5 + 0.05 * i
    return path


def test_beside_a_wall_it_is_led_out_by_the_two_controllers_for_doors(node):
    """The arm 6 cm from the wall, the way on 100 degrees to the left: the motion gate would stop every turn on the spot.
    Meanwhile it tells the full 3 cm, so that the L2 leaves the wall that the small LiDAR sees to the motion gate."""

    told = []
    node.side_pub.publish = lambda message: told.append(round(message.data, 4))
    node.map = grid()
    stand(node, -2.0, 0.5, wheels=(3.0, 0.5))
    node.scan = beside_a_wall(node, 0.37)
    path, status = ask(node, away_from_the_wall())
    assert status["controller"] == "Through" and path.header.frame_id == "odom" and status["waiting"] == ""
    first, last = path.poses[0].pose.position, path.poses[-1].pose.position
    assert first.x == pytest.approx(3.0, abs=0.01) and last.x > 3.3 and 0.0 < last.y - 0.5 < 0.3    # forwards, along the wall and away from it
    node._tell()
    assert told == [0.03]
    node.scan = beside_a_wall(node, 0.60)
    path, status = ask(node, away_from_the_wall())
    assert status["controller"] == "FollowPath" and path.header.frame_id == "map"
    node._tell()
    assert told == [0.03]                                               # at the usual speed the L2 guards everything again


@pytest.mark.parametrize("stood, steers", [(600.0, False), (5.0, True)])
def test_wedged_in_beside_a_wall_it_goes_back_and_steers_itself_if_it_has_just_come(node, monkeypatch, stood, steers):
    """Something stands right in front of it as well. What it did a minute ago and longer the stop latch undoes command by command. But the last one
    had been the beginning of a turn for which there was no room: it "went back 0 cm" until the order ended (whole software, 2026-12-29)."""

    clock, word = [100.0], []
    node.steers_back_pub.publish = word.append
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid()
    for x in np.arange(2.0, 3.001, 0.01):
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", float(x), 0.5
        message.pose.pose.orientation.w = 1.0
        node._on_odom(message)
        clock[0] += 0.1
    clock[0] += stood
    stand(node, -2.0, 0.5, wheels=(3.0, 0.5))
    told = []
    for _ in range(6):
        node.scan = beside_a_wall(node, 0.345, front=0.20)
        path, status = ask(node, away_from_the_wall())
        told.append(json.loads(node.told)["controller"])
        if told[-1] != "Back":                                          # somebody may just be leaving. Until then it stands
            assert len(path.poses) == 2 and path.poses[0].pose == path.poses[1].pose
            assert (path.poses[0].pose.position.x, path.poses[0].pose.position.y) == pytest.approx((3.0, 0.5), abs=0.01)
        clock[0] += 1.0
    assert told[-1] == "Back" and "Back" not in told[:4]
    assert path.poses[-1].pose.position.x == pytest.approx(3.0 - 0.45, abs=0.04)                # 15 cm behind the 30 cm, the goal tolerance
    node._tell()
    assert [w.data for w in word] == [True] * steers


@pytest.mark.parametrize("says, after", [
    ("closed: stopped: stop_zone; waits for a clear way", 4),
    ("closed: an arm, the object in the gripper or the rear would touch something; waits for a clear way", 4),
    ("closed: stopped: invalid source; waits for a clear way", 12),                         # data were late. It opens by itself, unless something is there
    ("closed: stopped: stop_zone; something is behind it; waits for a clear way", None),
    ("closed: stopped: stop_zone; waits for: no present obstacle cloud", None),
    ("open", None)])
def test_where_the_l2_holds_it_although_it_has_room_it_goes_back(node, monkeypatch, says, after):
    """Closer than 3 cm to the edge of a table, the L2 let it neither go on nor turn. By its own reckoning it had room, and it stood there until the
    order ended, for this one and the next. The way back was free (home w3_3, whole software, GitHub, 2026-12-30)."""

    clock = [100.0]
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    monkeypatch.setattr(door_path.DoorPath, "way_out_of_here", lambda *what: None)
    monkeypatch.setattr(door_path_node, "LEAVES_AFTER", 1000.0)
    node.map = grid()
    for x in np.arange(2.0, 3.001, 0.01):
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", float(x), 0.5
        message.pose.pose.orientation.w = 1.0
        node._on_odom(message)
        clock[0] += 0.1
    stand(node, -2.0, 0.5, wheels=(3.0, 0.5))
    ask(node, away_from_the_wall())
    node._on_stop_latch(String(data=says))
    began, told = clock[0], []
    for _ in range(16):
        node.scan = beside_a_wall(node, 0.60)
        ask(node, away_from_the_wall())
        told.append(json.loads(node.told)["controller"])
        clock[0] += 1.0
    assert ("Back" in told) is (after is not None)
    if after is not None:
        assert told.index("Back") == after and told[0] == "FollowPath"


def test_where_it_goes_back_in_vain_it_looks_for_another_way_out(node, monkeypatch):
    """Beside a leaf the L2 and the motion gate held it on the way back as well: 55 times (home w1_4, whole software, GitHub, 2026-12-30)."""

    clock, asked, said, told = [100.0], [], [], []
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    monkeypatch.setattr(door_path.DoorPath, "way_out_of_here", lambda *what: asked.append(clock[0]))
    monkeypatch.setattr(node.get_logger(), "info", lambda text, **_: said.append(text))
    node.map = grid()
    for x in np.arange(2.0, 3.001, 0.01):
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", float(x), 0.5
        message.pose.pose.orientation.w = 1.0
        node._on_odom(message)
        clock[0] += 0.1
    stand(node, -2.0, 0.5, wheels=(3.0, 0.5))
    node._on_stop_latch(String(data="closed: stopped: stop_zone; waits for a clear way"))
    began = clock[0]
    for _ in range(40):
        node.scan = beside_a_wall(node, 0.60)
        ask(node, away_from_the_wall())
        told.append("b" if json.loads(node.told)["controller"] == "Back" else "-")
        clock[0] += 1.0
    vain = [text for text in said if text.startswith("Went back 0 cm")]
    assert len(vain) >= 3 and asked and 10.0 < asked[0] - began < 25.0
    # In between it is told to drive on for so long that the latch could open: a clear way does that after 2.5 s. After two times in vain it had been 1.5 s,
    # and the latch stayed closed for 57 s with a clear way ahead (home w6_3, GitHub, the same day).
    assert min(len(pause) for pause in "".join(told).strip("-").split("b") if pause) >= 4


@pytest.mark.parametrize("in_vain, got_on", [(0, False), (2, False), (5, False), (2, True)])
def test_it_gives_the_stop_latch_of_the_l2_as_long_as_that_takes(node, monkeypatch, in_vain, got_on):
    """After each time that it had opened in vain the latch wants to see a clear way for twice as long. Each time that this program tried to go back again
    in between, it began anew. So it never opened, and the order failed in front of a clear way (whole software, GitHub, 2027-01-01)."""

    clock, told = [100.0], []
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    monkeypatch.setattr(door_path.DoorPath, "way_out_of_here", lambda *what: None)
    node.map = grid()
    for x in np.arange(2.0, 3.001, 0.01):
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", float(x), 0.5
        message.pose.pose.orientation.w = 1.0
        node._on_odom(message)
        clock[0] += 0.1
    stand(node, -2.0, 0.5, wheels=(3.0, 0.5))
    shut = String(data="closed: an arm, the object in the gripper or the rear would touch something; waits for a clear way")
    node._on_stop_latch(shut)
    for _ in range(in_vain):
        clock[0] += 3.0
        node._on_stop_latch(String(data="open"))
        clock[0] += 1.0
        node._on_stop_latch(shut)
    if got_on:                                              # the last time it came 12 cm further: that helped
        node._on_stop_latch(String(data="open"))
        node.at = (node.at[0] - 0.12, *node.at[1:])
        node._on_stop_latch(shut)
    for _ in range(90):
        node.scan = beside_a_wall(node, 0.60)
        ask(node, away_from_the_wall())
        told.append("b" if json.loads(node.told)["controller"] == "Back" else "-")
        clock[0] += 1.0
    pauses = [len(pause) for pause in "".join(told).strip("-").split("b") if pause]
    latch = min(30.0, 2.5 * 2 ** (0 if got_on else in_vain))
    assert pauses and min(pauses) > latch and min(pauses) < latch + 5.0


def test_turned_round_at_the_end_of_its_way_it_first_turns_back_and_then_goes_back(node, monkeypatch):
    """On the spot, slowly beside the wall, 100 degrees at most at once, and then backwards as ever (GitHub, home 50, 2026-12-29). Only where the
    search for the true outline finds no way out forwards."""

    monkeypatch.setattr(door_path, "way_through", lambda *what: door_path.Ahead(fits=True))
    monkeypatch.setattr(door_path.DoorPath, "free_on", lambda *what: True)       # so near to a wall it would not turn back either
    clock = [100.0]
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid()

    def wheels(x, yaw):
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", float(x), 0.5
        message.pose.pose.orientation.z, message.pose.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        node._on_odom(message)
        clock[0] += 0.1

    for x in np.arange(2.0, 3.001, 0.01):
        wheels(x, 0.0)
    for yaw in np.arange(0.0, 2.401, 0.05):
        wheels(3.0, yaw)

    def answers(yaw):
        stand(node, -2.0, 0.5, wheels=(3.0, 0.5))
        turned = node.tf.lookup_transform("odom", "base_link", Time())
        turned.transform.rotation.z, turned.transform.rotation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        node.tf.set_transform_static(turned, "test")
        node.scan = beside_a_wall(node, 0.345, front=0.20)
        path, _ = ask(node, away_from_the_wall())
        clock[0] += 1.0
        ends = [pose.pose.position for pose in (path.poses[0], path.poses[-1])]
        return json.loads(node.told)["controller"], math.atan2(ends[1].y - ends[0].y, ends[1].x - ends[0].x)

    told = [answers(2.4) for _ in range(6)]
    assert told[-1][0] == "Turn" and told[-1][1] == pytest.approx(2.4 - 1.75, abs=0.05)
    for yaw in np.arange(2.2, 0.15, -0.2):
        wheels(3.0, yaw)
        told.append(answers(yaw))
        assert told[-1][0] == "Turn" and abs(told[-1][1]) < max(0.1, yaw - 1.7), yaw
    wheels(3.0, 0.05)
    controller, way = answers(0.05)
    assert controller == "Back" and abs(abs(way) - math.pi) < 0.15


class Planner:
    """Nav2's planner, which finds a way from everywhere but the place where the robot stands."""

    def __init__(self, finds=True):
        self.starts, self.finds = [], finds

    def server_is_ready(self):
        return True

    async def send_goal_async(self, goal):
        assert goal.use_start and goal.goal.pose.position.x == -3.0 and goal.planner_id == "Centred"
        self.starts.append((goal.start.pose.position.x, goal.start.pose.position.y))
        self.accepted, status = True, GoalStatus.STATUS_SUCCEEDED if self.finds else GoalStatus.STATUS_ABORTED

        async def answer():
            return type("Answer", (), dict(status=status, result=ComputePathToPose.Result(path=away_from_the_wall())))
        self.get_result_async = answer
        return self


def no_way_from_here(node, planner):
    """The tree asks for a way from further back. (did it get one, its error code)"""

    goal = Goal(Path())
    goal.request, goal.failed = ComputePathToPose.Goal(planner_id="Centred"), False
    goal.request.goal.header.frame_id, goal.request.goal.pose.position.x = "map", -3.0
    goal.abort = lambda: setattr(goal, "failed", True)
    node.planner = planner
    result = asyncio.run(node._plan_from_behind(goal))
    assert goal.done is not goal.failed and goal.done is (len(result.path.poses) > 0)
    return goal.done, result.error_code


NOSE_AT_THE_WALL = DOOR_X - 0.05 - 0.16         # the axle 16 cm from the wall, the nose 5 cm


def test_it_knows_how_close_to_a_wall_the_planner_lets_no_way_begin():
    config = yaml.safe_load((pathlib.Path(__file__).resolve().parents[1] / "config" / "nav2.yaml").read_text())
    costmap = config["global_costmap"]["global_costmap"]["ros__parameters"]
    assert costmap["robot_radius"] == OCCUPIED_WITHIN < PERHAPS_WITHIN < OCCUPIED_WITHIN + 2 * costmap["resolution"]


@pytest.mark.parametrize("x, box, comes, at_first, later", [
    (NOSE_AT_THE_WALL, False, "by hand", True, True), (0.5, False, "by hand", False, False),        # in the middle of the room something else is wrong
    (0.5, True, "by hand", False, True),                                # a box that the map does not know: perhaps somebody who leaves again
    (NOSE_AT_THE_WALL, False, "carried", False, False)])
def test_with_its_nose_at_a_wall_it_asks_for_a_way_from_where_it_has_come(node, monkeypatch, x, box, comes, at_first, later):
    clock, told = [100.0], []
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.status_pub.publish = lambda message: told.append(json.loads(message.data)["waiting"])
    node.map = grid()
    for run in np.arange(-0.8, 0.001, 0.01):
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", 5.0 + float(run), 0.0
        message.pose.pose.orientation.w = 1.0
        node._on_odom(message)
    if comes == "carried":
        node._on_moved(Header(frame_id="moved"))
    stand(node, x, -0.5, wheels=(5.0, 0.0))
    planner = Planner()
    for wait, finds in ((0.0, at_first), (5.0, at_first), (21.0, later), (22.0, later)):
        clock[0] = 100.0 + wait
        node.scan = beside_a_wall(node, 9.0, front=0.16 if box else None)
        assert no_way_from_here(node, planner) == ((True, 0) if finds else (False, ComputePathToPose.Result.NO_VALID_PATH))
    assert all(start == pytest.approx((x - 0.30, -0.5), abs=0.03) for start in planner.starts), (x, planner.starts)
    assert told == (["too close"] * 2 if comes == "carried" else [])    # then only a person can help
    assert no_way_from_here(node, Planner(finds=False)) == (False, ComputePathToPose.Result.NO_VALID_PATH)


def test_a_point_in_the_air_is_nothing_that_it_stands_too_close_to(node, monkeypatch):
    """The L2 now and then shows one or two where nothing is. And a new goal gets as long to find a way as the last one had."""

    clock, told = [100.0], []
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    monkeypatch.setattr(door_path.DoorPath, "way_out_of_here", lambda *what: None)
    node.status_pub.publish = lambda message: told.append(json.loads(message.data)["waiting"])
    node.map = grid()
    stand(node, 0.5, -0.5, wheels=(5.0, 0.0))
    for beams, says in ((2, []), (12, ["too close"] * 2)):                  # carried there: it knows no way back
        for wait in (0.0, 21.0):
            clock[0] += wait
            node.scan = beside_a_wall(node, 9.0)
            ranges = np.array(node.scan.ranges)
            ranges[1080:1080 + beams] = 0.10
            node.scan.ranges = ranges.astype(np.float32).tolist()
            assert not no_way_from_here(node, Planner())[0]
        assert told == says
    told.clear()
    node._on_the_way_to((7.0, 7.0))                                         # the next order: perhaps it is only somebody in front of it
    assert not no_way_from_here(node, Planner())[0] and told == []


def test_where_no_way_begins_it_first_goes_to_a_place_where_it_can_turn_round(node, monkeypatch):
    """In a door beside its open leaf it stood 5 cm from everything, and the planner found no way for any order (home w3_6, 2026-12-30)."""

    clock, y, planner = [100.0], DOOR_Y + OFF, Planner()
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid(0.35)
    stand(node, 1.80, y)                                                    # right in front of a door 69 cm wide, 4 cm from the wall
    node.scan = scan(node, 1.80, y, 0.345)
    ask(node, planned())
    clock[0] += 1.0
    node.scan.header.stamp = node.get_clock().now().to_msg()
    assert no_way_from_here(node, planner) == (True, 0)
    [(x, there)] = planner.starts
    out = node.leaves_on
    assert x > 2.15 and math.dist((x, there), out.way[-1, :2]) < 1e-6 and math.dist(out.way[0, :2], (1.80, y)) < 0.01
    path = planned()
    path.poses[0].pose.position.x, path.poses[0].pose.position.y = x, there
    ask(node, path)
    assert node.doors.way is out.way and node.leaves_on is None and len(node.doors.left_from) == 1
    node.leaves_on = out
    stand(node, 1.70, y)                                                    # somebody has pushed it meanwhile
    node.scan = scan(node, 1.70, y, 0.345)
    node.doors.way = None
    ask(node, path)
    assert node.doors.way is not out.way and len(node.doors.left_from) == 1


@pytest.mark.parametrize("round_it", [True, False])
def test_it_looks_for_another_way_after_four_times_back_and_gives_up_after_ten(node, monkeypatch, round_it):
    """It gave the place up after the fourth time, also where no other way led to its goal (counter-check, rounds 7 to 9, 2026-12-30). Only those count
    in which it got away from there: held by the L2 it "went back 0 cm" eight times in 50 s, and gave up its only way (home w6_3, the same day)."""

    class Back:
        off, gone, astray, runs_up, wedged, most, turn_to, tries, going, rolled = (0.0, 0.0), 0.3, False, False, True, 0.3, None, ["once"], False, 0.3

        def ask(self, *_):
            self.going = not self.going
            return np.array([(1.0, 2.0, 0.0), (0.9, 2.0, 0.0)]) if self.going else None

        def turns_back(self, _robot):
            return None

    called, told, back, ways, learnt = [], [], Back(), [round_it], []
    doors = SimpleNamespace(where=lambda *_: SimpleNamespace(in_a_door=False), too_late=False, wedged=True, clear=False, turns=True, free_on=None, run_up=0.0,
                            turns_round_in=None, looks_beside=lambda: False, start_again=lambda not_stuck: learnt.append(not not_stuck), width_left=0.7,
                            goes_round=lambda _: called.append(times) or bool(ways and ways.pop()), gives_up=lambda _: called.append("up") or True)
    monkeypatch.setattr(node, "way_back", back)
    monkeypatch.setattr(node, "doors", doors)
    monkeypatch.setattr(node, "_tell_shut", lambda: told.append(times))
    node.backs = [(8.0, 8.0)] * 3                                           # elsewhere, on the same way
    for times in range(1, 11):
        for back.rolled in (0.0, 0.01, 0.0, 0.3):
            assert node._go_back(planned(), (1.0 + 0.02 * times, 2.0, 0.0)) is not None and node._go_back(planned(), (1.0, 2.0, 0.0)) is None
        assert (back.tries == []) == (times >= 4)                           # from then on it may go back here again
        assert learnt[-4:] == [False, False, False, True]                   # nor does it forget the handles there, where it did not get away
    assert called == [4, 5, 6, 7, 8, 9, "up"] and told == ([4, 10] if round_it else [10]) and node.backs == []


def test_a_place_that_it_has_given_up_is_no_reason_to_wait(node, monkeypatch):
    clock, planner = [100.0], Planner(finds=False)
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid(0.35)
    stand(node, 1.80, DOOR_Y + OFF)
    node.scan = scan(node, 1.80, DOOR_Y + OFF, 0.345)
    ask(node, planned())
    monkeypatch.setattr(node, "_outside", lambda *_: (None, None))          # it does not stand in a narrow place
    said = []
    monkeypatch.setattr(node, "_say", lambda status: said.append(status["waiting"]))
    for given_up, after, words in (([], 7.0, []), ([((5.0, 5.0), (5.0, 6.0))], 0.0, []), ([((5.0, 5.0), (5.0, 6.0))], 7.0, ["gave up"])):
        node.no_way_at = -math.inf
        node.goal, node.doors.given_up, node.doors.shut = (-3.0, 0.0), given_up, list(given_up)
        assert no_way_from_here(node, planner) == (False, ComputePathToPose.Result.NO_VALID_PATH)
        clock[0] += after
        said.clear()
        no_way_from_here(node, planner)
        assert said == words
        clock[0] += 100.0


def test_without_any_way_it_does_not_stay_in_a_narrow_place(node, monkeypatch):
    """Between a chest and the wall it had found out that the door behind them is shut. There it stood, for the next order as well (home w5_4)."""

    clock, y, planner = [100.0], DOOR_Y + OFF, Planner(finds=False)
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid(0.35)

    def there(x):
        stand(node, x, y)
        node.scan = scan(node, x, y, 0.345)

    there(1.80)
    ask(node, planned())
    node.doors.given_up = node.doors.shut = [((5.0, 5.0), (5.0, 6.0))]
    node.goal = (-3.0, 0.0)                                                 # that of ``no_way_from_here``
    assert no_way_from_here(node, planner) == (False, ComputePathToPose.Result.NO_VALID_PATH)          # perhaps somebody only passes
    clock[0] += 7.0
    there(1.80)
    goal = Goal(Path())
    goal.request = ComputePathToPose.Goal(planner_id="Centred")
    goal.request.goal.header.frame_id, goal.request.goal.pose.position.x = "map", -3.0
    path = asyncio.run(node._plan_from_behind(goal)).path
    out = node.leaves_on
    assert goal.done and path.header.frame_id == "map" and len(path.poses) == len(out.way) > 5
    end = path.poses[-1].pose.position
    assert (end.x, end.y) == pytest.approx(out.way[-1, :2]) and end.x > 2.15                           # through the door, where there is room
    ask(node, path)
    assert node.doors.way is out.way and node.doors.given_up and node.goal == (-3.0, 0.0)              # it is still on the way to the same goal
    assert node.plan == "keep"
    stand(node, end.x - 0.10, end.y)                                        # it has lost that way, right before its end
    node.scan = scan(node, end.x - 0.10, end.y, 0.345)
    node.doors.way = None
    told, _ = ask(node, path)
    last = told.poses[-1].pose.position
    assert node.plan == "over" or node.doors.way is node.doors.outwards and node.plan == "keep" and last.x - (end.x - 0.10) > 0.20
    stand(node, end.x, end.y)                                               # it has come out of there
    node.scan = scan(node, end.x, end.y, 0.345)
    for _ in range(2):
        ask(node, path)
    assert node.plan == "over"
    node.doors.left_from *= 2
    there(1.80)
    assert no_way_from_here(node, planner) == (False, ComputePathToPose.Result.NO_VALID_PATH)          # twice, not for ever


def test_a_way_out_that_only_turns_is_driven_as_well(node, monkeypatch):
    """It was a path of one point. Nobody asked ``door_path`` for more, and the robot stood there for 41 s, three times (home w1_6, round 8, 2026-12-30)."""

    clock, y = [100.0], DOOR_Y + OFF
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid(0.35)
    stand(node, 0.8, y)
    node.scan = scan(node, 0.8, y, 0.345)
    ask(node, planned())
    turn = np.column_stack([np.full(12, 0.8), np.full(12, y), np.linspace(0.0, 1.1, 12)])
    monkeypatch.setattr(node.doors, "way_out_of_here", lambda *what: door_path.Ahead(turn, 0.042))
    node.goal, node.no_way_since, node.no_way_at = (-3.0, 0.0), 90.0, 99.0
    goal = Goal(Path())
    goal.request = ComputePathToPose.Goal(planner_id="Centred")
    goal.request.goal.header.frame_id, goal.request.goal.pose.position.x = "map", -3.0
    path = asyncio.run(node._plan_from_behind(goal)).path
    assert goal.done and len(path.poses) > 2
    for _ in range(2):                                                      # and it goes on with that until it looks there
        told, _ = ask(node, path)
        a, b = told.poses[0].pose.position, told.poses[-1].pose.position
        assert node.plan == "keep" and math.atan2(b.y - a.y, b.x - a.x) == pytest.approx(1.1, abs=0.02) and math.dist((a.x, a.y), (b.x, b.y)) > 0.25


@pytest.mark.parametrize("before, blind", [(0, False), (30, False), (30, True)])
def test_standing_for_good_it_leaves_for_a_place_where_it_can_turn_round(node, monkeypatch, before, blind):
    """before: so many seconds it had stood there when it got its order, blind: and at first it sees nothing. That does not count. After an emergency
    stop it had stood beside the handle of a door for 35 s, and took this way out at once, not the usual one (whole software, GitHub, 2026-12-31)."""

    clock, y = [100.0], DOOR_Y + OFF
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid(0.35)
    message = Odometry()
    message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y, message.pose.pose.orientation.w = "odom", 1.80, y, 1.0
    stand(node, 1.80, y)
    back = planned()                                                        # it is sent back, and has no room to turn there
    back.poses = back.poses[36:0:-1]
    if before:
        for _ in range(3):
            node.scan = scan(node, 1.80, y, 0.345)
            node._on_odom(message)
            ask(node, back)
            clock[0] += 1.0
        clock[0] += before
    left_at = None
    for second in range(20):
        node.scan = None if blind and second < 2 else scan(node, 1.80, y, 0.345)
        node._on_odom(message)
        node.doors and monkeypatch.setattr(node.doors, "result", stuck(node.doors))
        ask(node, back)
        if node.doors.left_from:
            left_at = second
            break
        clock[0] += 1.0
    assert left_at is not None and 9 <= left_at <= 11 and node.doors.way is node.doors.outwards


def stuck(doors):
    """The rules for its path know no way on from here."""

    real = type(doors).result

    def result(*args):
        path = real(doors, *args)
        doors.wedged, doors.way = True, None
        return path

    return result


@pytest.mark.parametrize("moved", [False, True])
def test_moved_while_nobody_counted_its_wheels_it_knows_no_way_back(node, monkeypatch, moved):
    """After an emergency stop somebody has pushed it a little, and a person gives the next order. The wheels tell nothing of the push, so the
    old way led to where it had never been (test stand of the L2 session, 2026-12-25). Here it stands in a narrow door and does not get on."""

    clock, y = [100.0], DOOR_Y + OFF
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map = grid(0.325)

    def at(x, wheels):
        stand(node, x, y, wheels=(wheels, y))
        message = Odometry()
        message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", wheels, y
        message.pose.pose.orientation.w = 1.0
        node._on_odom(message)
        node.scan = scan(node, x, y, 0.34)
        ask(node, planned())
        clock[0] += 1.0
        return json.loads(node.told)["controller"]

    for x in np.arange(1.20, 1.66, 0.05):
        at(float(x), float(x) - 5.0)
    clock[0] += 20.0
    if moved:
        node._on_moved(Header(frame_id="moved"))
    said = [at(1.50, 1.65 - 5.0) for _ in range(12)]                    # 15 cm further back, and the wheels still say 1.65
    assert ("Back" in said) is not moved


def test_the_doors_stay_where_they_are_when_it_was_the_robot_that_moved(node):
    """Otherwise the position on the map is put right, and what the robot has measured goes along (see above)."""

    node.map, y = grid(half=0.325), DOOR_Y + OFF
    for x in (1.0, 1.4):
        stand(node, x, y, wheels=(x - 3.0, y))
        node.scan = scan(node, x, y, half=0.34)
        ask(node, planned())
    seen = lambda: (node.doors.passages[0].seen.x, node.doors.passages[0].seen.y)       # noqa: E731
    before = seen()
    node._on_moved(Header(frame_id="unknown"))
    stand(node, 1.4, y - 0.06, wheels=(1.4 - 3.0, y))
    node._put_right("map")
    assert seen() == before
    stand(node, 1.4, y - 0.01, wheels=(1.4 - 3.0, y))                   # from then on it is put right as always
    node._put_right("map")
    assert seen()[1] == pytest.approx(before[1] + 0.05, abs=0.001)


def comes(node, x, y) -> None:
    """The localization manager tells where the robot stands in the frame of its wheels, as if they had not slipped."""

    message = PoseStamped()
    message.header.frame_id, message.pose.position.x, message.pose.position.y, message.pose.orientation.w = "odom", x, y, 1.0
    node._on_real_way(message)


def test_when_the_wheels_slip_the_door_stays_as_far_away_as_the_robot_has_measured_it(node):
    """At a threshold they tell 10 cm too much, and AMCL believes them for a second (home w6_3, whole software, 2026-12-30)."""

    node.map, y = grid(half=0.325), DOOR_Y + OFF
    for x in (1.0, 1.4):
        stand(node, x, y, wheels=(x - 3.0, y))
        comes(node, x - 3.0, y)
        node.scan = scan(node, x, y, half=0.34)
        ask(node, planned())
    seen = lambda: node.doors.passages[0].seen.x        # noqa: E731
    before = seen()
    for told, on_the_map, off in ((1.404, 1.404, 0.0), (1.408, 1.408, 0.0), (1.412, 1.412, 0.012), (1.50, 1.50, 0.10), (1.50, 1.40, 0.0), (1.50, 1.40, 0.0)):
        stand(node, on_the_map, y, wheels=(told - 3.0, y))
        comes(node, 1.4 - 3.0, y)
        node._put_right("map")
        assert seen() == pytest.approx(before + off, abs=1e-6), (told, on_the_map)


def test_with_spinning_wheels_on_open_floor_the_path_ends_here_and_a_new_drive_tries_again(node, monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.map, node.lidar_x = grid(), LIDAR_X
    stand(node, 0.2, DOOR_Y)

    def drive(x):
        for part in np.linspace(-0.045, 0.0, 10):
            message = Odometry()
            message.header.frame_id, message.pose.pose.position.x, message.pose.pose.position.y = "odom", x + part, DOOR_Y
            message.pose.pose.orientation.w, message.header.stamp = 1.0, node.get_clock().now().to_msg()
            node._on_odom(message)
            node._on_scan(scan(node, 0.2, DOOR_Y))                      # it always sees the same
        path, _ = ask(node, planned())
        clock[0] += 1.0
        return path, json.loads(node.told)["waiting"]

    said = [drive(0.05 * i) for i in range(30)]
    stands = [{(p.pose.position.x, p.pose.position.y) for p in path.poses} == {(0.2, DOOR_Y)} for path, _ in said]
    gives_up = [waiting for _, waiting in said].index("wheels spin")
    # Its wheels spin, it stands for 4 s and tries on, two times: with its casters at a threshold the first try was the only one, and the order was over
    # after 8 s (home w1_4, whole software, GitHub, 2026-12-30). At the third time somebody has to help.
    assert 15 <= gives_up <= 25 and stands[gives_up] and stands[:gives_up + 1].count(True) >= 12 and not stands[0]
    assert "".join("s" if s else "-" for s in stands[:gives_up + 1]).strip("-").count("-s") == 2
    clock[0] += 5.0                                                     # the next mission
    assert drive(1.60)[1] == ""


TIDIES_UP_WHILE_A_THREAD_STARTS = """
import gc, threading, rclpy
from homemy_navigation.door_path_node import DoorPathNode
rclpy.init()
node = DoorPathNode()
node.destroy_node()
rclpy.shutdown()
gc.disable()
del node
usual = threading._maintain_shutdown_locks
threading._maintain_shutdown_locks = lambda: (gc.collect(), usual())
thread = threading.Thread(target=print, args=("it goes on",))
thread.start()
thread.join()
"""


@pytest.mark.skipif(not hasattr(threading, "_maintain_shutdown_locks"), reason="only up to Python 3.12 a starting thread holds that lock")
@pytest.mark.parametrize("waiting, inside, looks, leaves", [
    ("blocked", False, 7, False), ("blocked", False, 8, True), ("blocked", False, None, False), ("blocked", True, None, True), ("not measured", False, 8, False)])
def test_in_front_of_a_door_without_a_line_it_waits_for_some_looks_and_then_goes_back(node, monkeypatch, waiting, inside, looks, leaves):
    """Beside a toy car it stood 8 cm beside the line and 11 degrees askew. No further look puts that right, only another run at it: it stood there for
    70 s (home w3_4, whole software, 2026-12-30)."""

    monkeypatch.setattr(node.way_back, "stands", lambda now, seconds: True)
    node.doors = type("Doors", (), dict(waiting=waiting, inside=inside, faced=looks and ((0.0, 0.0), looks)))()
    assert node._stands_for_good() == leaves


@pytest.mark.parametrize("looks", [True, False])
def test_it_tells_the_way_back_that_it_stands_there_only_to_look(node, monkeypatch, looks):
    told = {}
    node.doors = door_path.DoorPath(np.empty((0, 2)), 0.025)
    monkeypatch.setattr(node.doors, "looks_beside", lambda: looks)
    monkeypatch.setattr(node.way_back, "ask", lambda *said, **more: told.update(said=said))
    assert node._go_back(planned(), (1.0, 2.0, 0.0)) is None
    assert told["said"][-1] is looks


def test_nothing_waits_for_good_when_python_tidies_the_old_node_away(tmp_path):
    """Every test here makes a node of its own. Python tidied an old one away while the thread of the next was just starting, and waited for
    a lock that it held itself. Twice all tests stood still until GitHub gave up after 45 minutes (2026-12-26)."""

    script = tmp_path / "tidies_up.py"
    script.write_text(TIDIES_UP_WHILE_A_THREAD_STARTS)
    done = subprocess.run([sys.executable, str(script)], env=dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, sys.path))),
                          timeout=60, capture_output=True, text=True)
    assert done.stdout == "it goes on\n", done.stderr


def test_a_hand_that_carries_changes_the_outline_everywhere(node):
    """The motion gate says so once; Nav2 forgets it when it starts again."""

    told = []
    node.outline_pub = type("Costmap", (), {"publish": staticmethod(told.append)})()
    node._tell_the_costmap()
    assert not told                                             # while both arms hang, its own file is right
    node._on_hands(Bool(data=True))
    node._on_hands(Bool(data=True))
    node._tell_the_costmap()
    assert len(told) == 2 and max(p.x for p in told[-1].points) == pytest.approx(0.214)
    assert sorted((round(p.x, 4), round(p.y, 4)) for p in told[-1].points) == sorted((round(p.x, 4), round(-p.y, 4)) for p in told[-1].points)

    node.map = grid()
    node._on_scan(scan(node, 0.0, 1.0))
    with contextlib.suppress(Exception):                        # nobody says here where the robot is
        node._fit(planned())
    assert node.doors.limits.hands
    node._on_hands(Bool(data=False))
    assert max(p.x for p in told[-1].points) == pytest.approx(0.1094)


def test_a_narrow_place_that_it_leaves_alone_is_told_the_planner_asked_anew_and_open_again_after_the_drive(node, monkeypatch):
    """Another way is not much longer (another_way.py). The costmap knows of the closed place only a moment later: until then it goes on."""

    clock, told, plans = [500.0], [], []
    monkeypatch.setattr(node, "_seconds", lambda: clock[0])
    node.shut_pub = type("Shut", (), {"publish": staticmethod(told.append)})()
    node.plan_pub = type("Plan", (), {"publish": staticmethod(lambda message: plans.append(message.data))})()
    node.map = grid()
    stand(node, 0.8, 0.96)
    monkeypatch.setattr("homemy_navigation.door_path.length_of_the_way", lambda floor, here, goal, closed=(), room=0.0: 4.0 + 1.5 * len(closed))
    for second in range(4):
        node.scan = scan(node, 0.8, 0.96, half=0.34)
        ask(node, planned())
        clock[0] += 1.0
    [message] = told
    assert message.header.frame_id == "map" and [p.x for p in message.polygon.points] == pytest.approx([DOOR_X - 0.05] * 2, abs=0.03)
    assert sorted(p.y for p in message.polygon.points) == pytest.approx([DOOR_Y + OFF - 0.39, DOOR_Y + OFF + 0.39], abs=0.03)
    assert plans.count("anew") == 1 and plans[0] != "anew"
    node._open_again()
    assert len(told) == 1                                                   # it still asks: the drive goes on
    clock[0] += 7.0
    node._open_again()
    node._open_again()
    assert len(told) == 2 and list(told[-1].polygon.points) == [] and node.doors.shut == []


def of_the_wheels(t, yaw) -> Odometry:
    message = Odometry()
    message.header.stamp = Time(nanoseconds=round(1e9 * (100.0 + t))).to_msg()
    message.pose.pose.orientation.z, message.pose.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    return message


def in_a_room(t, yaw) -> LaserScan:
    """The four walls of a room, as the LiDAR sees them at that time, looking there."""

    corners, angles = np.array([(-1.5, -1.0), (2.5, -1.0), (2.5, 1.8), (-1.5, 1.8)]), -math.pi + np.arange(720) * math.pi / 360
    c, s, far = np.cos(angles + yaw), np.sin(angles + yaw), np.full(720, np.inf)
    for (x0, y0), (x1, y1) in zip(corners, np.roll(corners, -1, axis=0)):
        dx, dy = x1 - x0, y1 - y0
        with np.errstate(divide="ignore", invalid="ignore"):
            across = c * dy - s * dx
            away, along = (x0 * dy - y0 * dx) / across, (x0 * s - y0 * c) / across
        far = np.fmin(far, np.where((away > 0.0) & (along >= 0.0) & (along <= 1.0), away, np.inf))
    seen = LaserScan(angle_min=-math.pi, angle_increment=math.pi / 360, range_min=0.05, range_max=25.0, ranges=far.tolist())
    seen.header.stamp = Time(nanoseconds=round(1e9 * (100.0 + t))).to_msg()
    return seen


@pytest.mark.parametrize("turns", [True, False])
def test_what_it_has_missed_of_the_wheels_while_it_worked_out_an_answer_is_no_spinning(node, turns):
    """Every other second it works, and of the wheels only the last tenth of that second is left, of the LiDAR the last half. The scans come 0.3 s late."""

    noticed, node.lidar_x = None, 0.0
    for second in range(12):
        works, came = second % 2 == 1, []
        for tick in range(50):
            t = second + 0.02 * tick
            yaw = 0.2 * (t % 3.0 if t % 3.0 < 1.5 else 3.0 - t % 3.0) if turns else 0.2 * t
            if not works or tick >= 45:
                came.append((0 if works else tick, lambda t=t, yaw=yaw: node._on_odom(of_the_wheels(t, yaw))))
            if tick % 5 == 0 and t >= 0.3 and (not works or tick >= 25):
                old = t - 0.3
                looks = 0.2 * (old % 3.0 if old % 3.0 < 1.5 else 3.0 - old % 3.0) if turns else 0.0           # the wheels spin, and it stands
                came.append((1 if works else tick, lambda old=old, looks=looks: node._on_scan(in_a_room(old, looks))))
        for _, comes in sorted(came, key=lambda one: one[0]):
            comes()
            noticed = second if noticed is None and node.wheels.spinning else noticed
        node.position_known = True
        node._on_ready(Bool(data=False))                                    # the localization is busy too: one look is enough
        noticed = second if noticed is None and node.wheels.spinning else noticed
    assert (noticed is None) if turns else (noticed is not None and noticed <= 3)


def test_what_got_behind_a_strut_of_the_lidar_on_the_way_back_is_still_among_its_things(node):
    """The corner of a wall behind the left arm had been in view until 8 cm before. Then the way back was free, and the arm came against it (home w1_4,
    whole software, GitHub, 2026-12-30)."""

    node.map, post = grid(), (0.8 - 0.33, 0.86 + 0.285)
    node.scan_timeout = 60.0                                                # nothing here is about old scans, and on a busy computer one got too old
    for gone in (0.0, 0.05, 0.10):
        x = 0.8 - gone
        stand(node, x, 0.86)
        node.scan = scan(node, x, 0.86)
        ranges, angles = np.array(node.scan.ranges), np.degrees(-math.pi + np.arange(2160) * node.scan.angle_increment)
        sees = np.abs(angles - math.degrees(math.atan2(post[1] - 0.86, post[0] - x - LIDAR_X))) < 1.0
        ranges[sees] = math.hypot(post[1] - 0.86, post[0] - x - LIDAR_X)
        ranges[(np.abs(angles) > 125.4) & (np.abs(angles) < 139.4)] = np.nan
        node.scan.ranges = ranges.tolist()
        wheels = Odometry()
        wheels.header.stamp, wheels.pose.pose.position.x, wheels.pose.pose.position.y, wheels.pose.pose.orientation.w = node.scan.header.stamp, x, 0.86, 1.0
        node._on_odom(wheels)
        node._on_scan(node.scan)
    ask(node, planned())
    assert np.isnan(ranges[sees]).all() and np.hypot(*(node.doors.steady - post).T).min() < 0.02 < np.hypot(*(node._points() - post).T).min()
    # Then its wheels tell 8 cm ahead, and it has not moved. Beside its arm the corner is where it was, wherever AMCL takes the robot to be.
    comes(node, x, 0.86)
    wheels.pose.pose.position.x = x + 0.08
    for on_the_map in (x + 0.08, x):
        stand(node, on_the_map, 0.86, wheels=(x + 0.08, 0.86))
        comes(node, x, 0.86)
        node._on_odom(wheels)
        node._on_scan(node.scan)
        ask(node, planned())
        assert np.hypot(*(node.doors.steady - (post[0] + on_the_map - x, post[1])).T).min() < 0.02
    node._on_moved(Header(frame_id="pushed"))                               # somebody has put it elsewhere
    ask(node, planned())
    assert np.hypot(*(node.doors.steady - post).T).min() > 0.10


@pytest.mark.parametrize("late", [0.0, 0.2])
def test_turning_to_and_fro_is_no_spinning_although_the_scan_comes_later_than_the_wheels(node, late):
    """Setting off it turned by 14 degrees, back by 9, and on again (home w5_4, whole software, GitHub, 2026-12-30)."""

    def yaw(t):                                                             # 0.2 rad/s to one side, half a second less back, and so on
        return 0.2 * (t % 2.0 if t % 2.0 < 1.0 else 2.0 - t % 2.0) + 0.02 * t

    node.lidar_x = 0.0
    for tick in range(500):                                                 # 10 s, 50 times a second
        t = 0.02 * tick
        node._on_odom(of_the_wheels(t, yaw(t)))
        if tick % 5 == 0 and t >= late:
            node._on_scan(in_a_room(t - late, yaw(t - late)))
            assert not node.wheels.spinning
            node.position_known = True
            node._on_ready(Bool(data=False))                                # it looks on half the way, and one look is enough
            assert not node.wheels.spinning, t
