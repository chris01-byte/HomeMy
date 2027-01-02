"""Door path: puts the planner's path on the line through a door that the LiDAR measures (door_path.py).

The behavior tree asks once a second, between planner and controller, through the action ``door_path``
(nav2_msgs/action/SmoothPath, the interface of Nav2's own path smoothers).

Without a door ahead, without map, position, or a fresh scan, and after any error, the planner's path goes back
unchanged. If that lasts only a moment, the last good answer stays, or the path would jump between two lines.

In front of a narrow door that is not measured, blocked, or too narrow the path ends; the tree asks again until it
goes on. With the L2 it also ends in front of a door in which a handle could be in the way, until the L2 has looked
through it twice without turning. Near a narrow door the node names the controller that drives slowly and exactly.

With the Unitree L2 (/l2/standing_out) the way to and from a door also keeps clear of what the small LiDAR cannot see,
such as an open drawer or a table top, and leads round the handle of an open door.

Stuck in a door for 8 s, or anywhere with spinning wheels, such as at the edge of a carpet, the robot goes back at most
30 cm on the way it has just come, at 0.05 m/s, and tries again. When its wheels spin and that does not help, the path
ends where it stands, and the status says so ("wheels spin"): the mission manager ends the mission with that reason.

On the measured line through a narrow door it tells the motion gate how little room is enough beside the robot.

The position on the map is put right every few centimetres, now and then by 6 cm at once. That moves the robot on the map,
not in the door. So what it has measured goes along, between two answers the wheels alone say how far it has come, and near a
narrow door the path is given in the frame of the odometry.

The node commands no motion; controller and motion gate check the path like any other.
"""

from __future__ import annotations

import json
import math
import signal
import threading
import time
from collections import deque
from dataclasses import replace
from typing import List, Optional

import numpy as np
import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import Point32, PointStamped, Polygon, PolygonStamped, PoseStamped
from map_msgs.msg import OccupancyGridUpdate
from nav2_msgs.action import ComputePathToPose, SmoothPath
from nav_msgs.msg import OccupancyGrid, Odometry, Path
from rclpy.action import ActionClient, ActionServer
from rclpy.clock import Clock, ClockType
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan, PointCloud2
from std_msgs.msg import Bool, Float32, Header, String
from tf2_ros import Buffer, TransformException, TransformListener

from homemy_motion_gate.behind_the_struts import BehindTheStruts
from homemy_motion_gate.real_way import NOWHERE, RealWay, onward, seen_from
from homemy_navigation.another_way import Floor, ShorterWay
from homemy_navigation.calm_scan import calm, with_neighbours
from homemy_navigation.door_path import DoorPath, Limits, WayBack, carried, seen_by_the_l2_alone
from homemy_navigation.localization_core import step_from, yaw_from_quaternion
from homemy_navigation.seen_before import SeenBefore
from homemy_navigation.spin_watch import SpinWatch

LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
ALL_OF_THE_WHEELS = QoSProfile(depth=100, reliability=ReliabilityPolicy.BEST_EFFORT)     # two seconds of it wait here while an answer is worked out
OCCUPIED = 65
COSTMAP_KNOWS = 2.0         # s until the costmap of the planner has a change of the map: it comes by way of the localization_manager, once a second
OPEN_AGAIN = 6.0            # s without a question: the drive has ended, or there is no other way after all
NO_STRAIGHTER = 8.0         # s for the last 14 degrees in front of a table, which take 1 or 2 (_checker_for)
DRIVE_IS_OVER = 20.0        # s without a question for a path or for a way from further back
LOOKS_ROUND_AFTER, GIVES_UP_AFTER = 4, 10   # times gone back at one place, on the way to one goal: then it takes another way, if one leads there, or gives up
SPINS_FOR, SPINS_AT_MOST = 4.0, 3           # s that it stands where its wheels spin and it does not go back, before it tries on; and so often at one place
STEPS_OUT_AFTER = 6.0       # s without a way: perhaps somebody only passes, and the localization has looked twice
# As in latch.py of the L2: a clear way opens its stop latch after so many s, twice as long after each time in vain, and at most so long. In vain: it closes
# again within 10 s, and the robot has neither moved 10 cm nor turned by 10 degrees.
LATCH_OPENS, LATCH_AT_MOST, SETTLED, PROGRESS, PROGRESS_ANGLE = 2.5, 30.0, 10.0, 0.10, math.radians(10)
SPARE = 1.5                 # s on top of that
FOR_DATA, DATA_LATER = ("invalid source", "no present", "unknown", "silent", "restart"), 8.0        # so it says that data were missing; and so many s more then
IN_VAIN = 2                 # so often it went back and did not roll: then it looks for a way out that leads on, before it tries that again
FACES_FOR = 8               # looks from the same place in front of a door, one a second, without a line through it
LEAVES_AFTER = 10.0         # s: by then it would have gone back, if it could (Limits.stuck_after, wedged_for)
# The outline for Nav2, m from the axle, left side from the front to the rear: as in config/nav2.yaml while both arms hang, and the hull with
# a hand that carries something ahead of each arm (homemy_description/config/geometry.yaml).
REAR = ((-0.1396, 0.31), (-0.2613, 0.2207), (-0.283, 0.1883), (-0.2906, 0.15))
OUTLINES = {False: ((0.1094, 0.15), (0.1018, 0.1883), (0.0801, 0.2207), (-0.0416, 0.31), *REAR), True: ((0.214, 0.250), (0.182, 0.293), (0.135, 0.311), *REAR)}
CREEPS = 0.05           # m/s on a way of its own
ASKS_EVERY = 1.1        # s from one answer to the next question (RateController of the behaviour tree), and until the controller has it
STOPS_IN = 0.010        # m from the answer until the robot stands
WAITS_AT_MOST = 3.0     # s for an answer: the behaviour tree gives up after 4
HELD_FOR = 3.0          # s after the data are back: the stop latch needs 2.5 s to open. When they come and go it changes ten times a second
OCCUPIED_WITHIN = 0.26  # m from the axle to the middle of an occupied cell: robot_radius of the global costmap, no way begins there
PERHAPS_WITHIN = 0.30   # and here it may be so: the robot stands anywhere in its cell, and its position is a little off
SOMEBODY = 20.0         # s: so long it may be a person who stands in front of it and leaves again
FOLLOW, EXACT, THROUGH, OVER, BACK = "FollowPath", "Door", "Through", "Over", "Back"      # controllers in nav2.yaml
ARRIVED, AT_A_TABLE = "goal_checker", "at_a_table"          # goal checkers there
TURN, AIM = "Turn", "Aim"               # EXACT, and it turns slowly; and the same for the last few degrees


def scan_points(message: LaserScan, max_range: float, ranges: Optional[np.ndarray] = None) -> np.ndarray:
    """ranges: in place of those of the message."""

    ranges = np.asarray(message.ranges, dtype=float) if ranges is None else ranges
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


def on(frame: tuple, pose: tuple) -> tuple:
    """The pose (x, y, yaw) in the frame in which its own frame lies at ``frame``."""

    x, y = moved(np.array([pose[:2]]), *frame)[0]
    return float(x), float(y), frame[2] + pose[2]


def the_same_map(one: OccupancyGrid, other: OccupancyGrid) -> bool:
    """When it was loaded does not matter."""

    a, b = one.info, other.info
    return (one.header.frame_id == other.header.frame_id and (a.resolution, a.width, a.height) == (b.resolution, b.width, b.height)
            and a.origin == b.origin and one.data == other.data)


def occupied_points(grid: OccupancyGrid, update: Optional[OccupancyGridUpdate] = None) -> np.ndarray:
    """update: a piece of the map as it is now (gone.py)."""

    info = grid.info
    cells = np.array(grid.data, dtype=np.int16).reshape(info.height, info.width)
    if update is not None:
        cells[update.y:update.y + update.height, update.x:update.x + update.width] = np.reshape(update.data, (update.height, update.width))
    rows, columns = np.nonzero(cells >= OCCUPIED)
    q = info.origin.orientation
    cells = np.stack(((columns + 0.5) * info.resolution, (rows + 0.5) * info.resolution), axis=1)
    return moved(cells, info.origin.position.x, info.origin.position.y, yaw_from_quaternion(q.x, q.y, q.z, q.w))


def floor_of(grid: OccupancyGrid, update: Optional[OccupancyGridUpdate] = None) -> Optional[Floor]:
    """Where the map shows free floor, not where it knows nothing."""

    info, q = grid.info, grid.info.origin.orientation
    if abs(yaw_from_quaternion(q.x, q.y, q.z, q.w)) > 1e-3:
        return None                                     # no map of this robot is turned
    cells = np.array(grid.data, dtype=np.int16).reshape(info.height, info.width)
    if update is not None:
        cells[update.y:update.y + update.height, update.x:update.x + update.width] = np.reshape(update.data, (update.height, update.width))
    return Floor(((cells >= 0) & (cells < OCCUPIED)).T, (info.origin.position.x, info.origin.position.y), info.resolution)


def back_path(way: np.ndarray, beyond: float, original: Path) -> Path:
    """The way back as a path. The robot keeps looking ahead: every pose has the heading it had there.

    beyond: the controller calls the goal reached so far before the end, so the path goes on straight for that much, the
    way the robot looked there. The direction from the robot to the end would be any, once it is close and 2 cm beside it.
    """

    a, b, c = way[-1]
    path = Path(header=original.header)
    for x, y, yaw in [*way, (a - beyond * math.cos(c), b - beyond * math.sin(c), c)]:
        pose = PoseStamped(header=path.header)
        pose.pose.position.x, pose.pose.position.y = float(x), float(y)
        pose.pose.orientation.z, pose.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        path.poses.append(pose)
    return path


def standing(robot: tuple, original: Path) -> Path:
    """A path that has already ended."""

    pose = PoseStamped(header=original.header)
    pose.pose.position.x, pose.pose.position.y = float(robot[0]), float(robot[1])
    pose.pose.orientation.z, pose.pose.orientation.w = math.sin(robot[2] / 2), math.cos(robot[2] / 2)
    return Path(header=original.header, poses=[pose, pose])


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


def points_of(path: Path) -> np.ndarray:
    return np.array([(p.pose.position.x, p.pose.position.y) for p in path.poses], dtype=float).reshape(-1, 2)


def by_the_wheels(path: Path, odom_frame: str, on_map: tuple) -> Path:
    """The same path in the frame of the odometry, which lies at on_map (x, y, yaw) on the map."""

    c, s = math.cos(on_map[2]), math.sin(on_map[2])
    back = -c * on_map[0] - s * on_map[1], s * on_map[0] - c * on_map[1], -on_map[2]
    header, poses = Header(stamp=path.header.stamp, frame_id=odom_frame), []
    for given in path.poses:
        q = given.pose.orientation
        x, y, yaw = on(back, (given.pose.position.x, given.pose.position.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)))
        pose = PoseStamped(header=header)
        pose.pose.position.x, pose.pose.position.y = x, y
        pose.pose.orientation.z, pose.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        poses.append(pose)
    return Path(header=header, poses=poses)


class DoorPathNode(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("door_path", **node_options)
        declare = self.declare_parameter
        declare("map_topic", "/map")
        declare("scan_topic", "/scan_masked")
        declare("base_frame", "base_link")
        declare("odom_frame", "odom")
        declare("scan_timeout_s", 0.5)
        declare("scan_range_m", 4.0)
        declare("odom_topic", "/odom")
        declare("turning_rps", 0.10)
        declare("bridge_s", 3.0)
        declare("first_look_s", 5.0)            # so long after its start the robot waits for the first scan and position
        declare("goal_tolerance_m", 0.15)       # xy_goal_tolerance of the controller server
        declare("goal_left_m", 0.164)           # from the end of the path; goal_reached_tol of the tree less half a cell of the map (config/nav2.yaml)
        declare("goal_tolerance_rad", 0.30)     # yaw_goal_tolerance of the controller server
        declare("side_margin_s", 2.5)           # so long after the last measurement
        declare("own_way_side_margin_m", 0.03)  # so close may an arm come on a way of its own between furniture (door_path.Limits.own_way)
        declare("go_back_to_turn_m", 0.30)      # so far back on its own way, if only there it can turn round again (door_path.Limits.back_to_turn)
        declare("l2_topic", "/l2/standing_out")     # silent without the L2
        declare("real_way_topic", "/homemy/localization/real_way")      # how far the robot has really come, although its wheels slip
        declare("room_status_topic", "/homemy/room_manager/status_json")      # the rooms on the map: a door joins two of them (homemy_room_manager)
        declare("stop_latch_state_topic", "/stop_latch/state")          # the same (homemy_l2, PROTECTION.md)
        declare("settle_s", 1.0)                # so long after turning the L2's points beside a door are not trusted
        declare("evade_handles", True)          # false: straight on beside a door handle, the stop zones of the L2 hold the robot
        declare("go_back", True)                # false: stuck in a door it stands until the mission gives up
        declare("go_back_on_floor", True)       # false: when the wheels spin away from doors as well, at the edge of a carpet
        declare("robot_height_m", 1.40)         # as in the costmap layer of the L2
        value = lambda name: self.get_parameter(name).value         # noqa: E731
        self.base_frame, self.odom_frame = str(value("base_frame")), str(value("odom_frame"))
        self.scan_range = float(value("scan_range_m"))
        self.scan_timeout = float(value("scan_timeout_s"))
        self.turning_from, self.yaw_rate = float(value("turning_rps")), 0.0
        self.evade, self.may_go_back = bool(value("evade_handles")), bool(value("go_back"))
        self.may_go_back_on_floor = bool(value("go_back_on_floor"))
        self.settle, self.turned_at = Duration(seconds=float(value("settle_s"))), None
        self.tf = Buffer(node=self)
        self.tf_listener = TransformListener(self.tf, None, spin_thread=True)         # it goes on listening while an answer is worked out
        self.map: Optional[OccupancyGrid] = None
        self.update: Optional[OccupancyGridUpdate] = None       # of the map: what is not there any more
        self.scan: Optional[LaserScan] = None
        self.scans: deque = deque(maxlen=8)
        self.all_round = np.empty((0, 2))                           # where the beams of the small LiDAR end now, however far away
        self.seen_before, self.spun_to = SeenBefore(), None         # (what only the L2 has shown, up to where the wheels have spun without moving it)
        self.struts = BehindTheStruts()                 # what has got into a blind sector of the small LiDAR since that has seen it
        # Both keep places where the robot has really been: what it had seen beside its arms seemed 10 cm further back than it was, after its wheels had
        # slipped at a threshold. And where it was (on the map, really) when what it had measured lay right around it.
        self.way_it_came, self.stood = RealWay(), None
        self.cloud: Optional[PointCloud2] = None
        self.height = float(value("robot_height_m"))
        self.doors: Optional[DoorPath] = None
        self.create_subscription(OccupancyGrid, str(value("map_topic")), self._on_map, LATCHED)
        self.create_subscription(OccupancyGridUpdate, str(value("map_topic")) + "_updates", self._on_map_update, 1)
        self.create_subscription(String, str(value("room_status_topic")), self._on_rooms, LATCHED)
        self.create_subscription(LaserScan, str(value("scan_topic")), self._on_scan, qos_profile_sensor_data)
        self.create_subscription(PointCloud2, str(value("l2_topic")), self._on_cloud, qos_profile_sensor_data)
        self.create_subscription(Odometry, str(value("odom_topic")), self._on_odom, ALL_OF_THE_WHEELS)
        self.create_subscription(PoseStamped, str(value("real_way_topic")), self._on_real_way, 5)
        self.create_subscription(String, str(value("stop_latch_state_topic")), self._on_stop_latch, LATCHED)
        self.create_subscription(Bool, "/homemy/localization/ready", self._on_ready, 10)
        self.create_subscription(Bool, "/homemy/motion_gate/hands_ahead", self._on_hands, LATCHED)
        self.create_subscription(Bool, "/homemy/mission/to_a_table", self._on_to_a_table, LATCHED)
        self.create_subscription(Header, "/homemy/localization/moved", self._on_moved, 10)
        self.create_subscription(PointStamped, "/homemy/floor/edge", self._on_edge, 10)
        self.create_subscription(Bool, "/homemy/floor/feels_edges", self._on_feels, 10)
        self.felt: deque = deque(maxlen=8)              # what its drive wheels have climbed since the last answer: (x, y, where it looked) by the odometry
        self.feels_at = -math.inf                       # until when they were sure to tell it
        self.path_pub = self.create_publisher(Path, "/homemy/door_path/path", LATCHED)
        # The controller of Nav2 looks ahead with the outline of its costmap. That one forgets it when Nav2 starts again.
        self.outline_pub = self.create_publisher(Polygon, "/local_costmap/footprint", 1)
        self.hands, self.tell_until = False, 0.0            # one of them carries something, ahead of its arm
        steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.create_timer(2.0, self._tell_the_costmap, clock=steady)
        # Narrow places that it leaves alone in this drive, in pairs of points; the localization_manager tells them the costmap (gone.py).
        self.shut_pub, self.anew_at = self.create_publisher(PolygonStamped, "/homemy/door_path/shut", LATCHED), None
        self.opened_at = -math.inf                      # when the last of them were opened again
        self.create_timer(1.0, self._open_again, clock=steady)
        self.controller_pub = self.create_publisher(String, "/homemy/door_path/controller", LATCHED)
        self.checker_pub = self.create_publisher(String, "/homemy/door_path/goal_checker", LATCHED)          # the same for the goal checker
        self.plan_pub = self.create_publisher(String, "/homemy/door_path/plan", LATCHED)      # "anew" or "keep", for the navigation tree
        self.status_pub = self.create_publisher(String, "/homemy/door_path/status_json", LATCHED)
        self.side_pub = self.create_publisher(Float32, "/homemy/door_path/side_margin", 10)
        self.leads_pub = self.create_publisher(Bool, "/homemy/door_path/leads", 10)      # through a narrow door: then the robot stands without it
        self.leans_pub = self.create_publisher(Bool, "/homemy/door_path/leans", 10)      # it will lean to the side: that margin has to be free before
        self.at_work = False                            # on an answer
        self.spin_pub = self.create_publisher(Header, "/homemy/door_path/wheels_spin_since", 10)     # for the localization_manager
        self.steers_back_pub = self.create_publisher(Bool, "/homemy/door_path/steers_back", 10)     # for the stop latch of the L2
        self.side_for = Duration(seconds=float(value("side_margin_s")))
        # Since the last answer: (Margin, where the odometry's frame lay on the map, does it go back on a measured way, when that was)
        self.holds: Optional[tuple] = None
        self.done = threading.Event()
        self.server = ActionServer(self, SmoothPath, "door_path", self._execute)
        self.planner = ActionClient(self, ComputePathToPose, "compute_path_to_pose")
        self.from_behind = ActionServer(self, ComputePathToPose, "plan_from_behind", self._plan_from_behind)
        self.no_way_since = self.no_way_at = -math.inf  # the planner finds none from here: first and last time that the tree has asked for this
        self.on_map: Optional[tuple] = None             # where the odometry's frame lay on the map at the last answer, (x, y, yaw)
        self.bridge, self.good = float(value("bridge_s")), None      # good: (planner's path, time, answer, controller, the answer on the map)
        self.began, self.first_look = self.get_clock().now(), Duration(seconds=float(value("first_look_s")))
        self.told, self.plan = "", "keep"
        self.shorter_way, self.waits_for_shorter = ShorterWay(), False
        self.leaves_on = None                           # a way out of here: from its end the planner has found one to the goal, or ...
        self.only_out: Optional[tuple] = None           # ... there is none, and it only leaves the narrow place where it stands: (x, y) of its end
        self.rooms: Optional[tuple] = None              # (which map, outlines of the rooms that are drawn on it)
        self.goal, self.backs = None, []                # where it is to go, and the places from which it has gone back on its way there
        self.spun_at: Optional[tuple] = None            # (since when, last) its wheels have spun and it has not gone back
        self.spun_there: list = []                      # and where it has tried on after that
        self.told_by_wheels: deque = deque(maxlen=100)  # (time, x, y, yaw) of the odometry, two seconds of it
        self.let_in: List[tuple] = []                   # (x, y, yaw) by the wheels where less than the usual margin was told, and how much
        if not Limits.back <= (to_turn := float(value("go_back_to_turn_m"))) <= 1.50:
            raise ValueError("go_back_to_turn_m must be between 0.30 and 1.50")
        self.way_back, self.beyond = WayBack(Limits(back_to_turn=to_turn)), float(value("goal_tolerance_m"))
        self.goal_left, self.arrived_at = float(value("goal_left_m")), None         # (x, y, yaw) of the goal that it has reached
        self.turned_from = float(value("goal_tolerance_rad"))
        self.to_a_table, self.arrives_by = False, ARRIVED       # does the drive end where the approach to a table begins? The goal checker that holds
        self.near_enough: Optional[float] = None                # s: since then it stands so that for a room it would have arrived
        self.wheels, self.at, self.lidar_x, self.spins = SpinWatch(), None, None, False
        self.own_way = None                             # the way for the true outline of which it has told last
        self.own_way_margin = float(value("own_way_side_margin_m"))
        if not 0.01 <= self.own_way_margin <= Limits.margin:
            raise ValueError("own_way_side_margin_m must be between 0.01 and 0.03")
        self.position_known = self.moved = False
        self.no_run_up = 0.0                            # time until which it does not ask for a way that begins further back
        self.held, self.held_at = False, -math.inf      # the stop latch of the L2 waits for data, not for a clear way; until when
        self.barred_since: Optional[float] = None       # since then it waits for a clear way
        self.opened, self.opened_in_vain = None, 0      # (time, position) at which it opened last; so often in a row that did not help (_barred_for)
        self.lets_go = None                             # (x, y) of the odometry and how far from there the controller Over drives

    def _on_map(self, message: OccupancyGrid) -> None:
        """Another map: everything begins anew. The same one once more is no other: after a crash of the localization it is loaded again, and
        between the posts of the kitchen door the robot forgot all that it had measured there. It took the back of the wall for its front,
        moved over 10 cm too late, and stood in front of the handle until the mission gave up (whole software, GitHub, 2026-12-26)."""

        if self.map is None or not the_same_map(self.map, message):
            self.map, self.doors, self.holds, self.update = message, None, None, None

    def _on_rooms(self, message: String) -> None:
        """The rooms as they are drawn on the map now, each as an outline, and which map that is."""

        try:
            drawn = json.loads(message.data)["semantic_map"]
            of, at = drawn["map_ref"], drawn["map_ref"]["origin"]["position"]
            self.rooms = ((of["width"], of["height"], float(of["resolution"]), float(at["x"]), float(at["y"])),
                          [np.array([(float(p["x"]), float(p["y"])) for p in room["polygon"]]) for room in drawn["rooms"]])
        except (ValueError, KeyError, TypeError):
            self.rooms = None                           # none are drawn yet
        if self.doors is not None:
            self.doors.knows_rooms(self._rooms_here())

    def _rooms_here(self) -> list:
        """Those of another map say nothing about this one."""

        if self.map is None or self.rooms is None:
            return []
        info, (width, height, *rest) = self.map.info, self.rooms[0]
        same = (width, height) == (info.width, info.height) and np.allclose(rest, (info.resolution, info.origin.position.x, info.origin.position.y), atol=0.001)
        return self.rooms[1] if same else []

    def _begins_anew(self) -> DoorPath:
        """On this map, as it is now."""

        doors = DoorPath(occupied_points(self.map, self.update), self.map.info.resolution / 2)
        doors.floor = floor_of(self.map, self.update)
        doors.knows_rooms(self._rooms_here())
        return doors

    def _on_map_update(self, message: OccupancyGridUpdate) -> None:
        """What stood there while the map was made and is gone: beside it there may have been a narrow place that is none any more."""

        if self.map is None or message.header.frame_id != self.map.header.frame_id or self.update is not None and self.update.data == message.data and (
                self.update.x, self.update.y, self.update.width) == (message.x, message.y, message.width):
            return
        if message.x < 0 or message.y < 0 or message.x + message.width > self.map.info.width or message.y + message.height > self.map.info.height:
            return                                      # of another map
        self.update = message
        if self.doors is not None:
            self.doors.other_walls(occupied_points(self.map, message))
            self.doors.floor = floor_of(self.map, message)

    def _on_scan(self, message: LaserScan) -> None:
        self.scan = message
        self.scans.append(message)
        if self.at is None:
            return
        if self.lidar_x is None:
            try:
                self.lidar_x = self._pose(self.base_frame, message.header.frame_id, Time())[0]
            except TransformException:
                return
        before, there = self.wheels.spinning, self._wheels_at(message)
        if before and not self.way_it_came.fresh(self._seconds()):
            self.struts.forget()                        # it stands where it stood, whatever the wheels tell
        elif there is not None:
            self.struts.look(self._seconds(), self.way_it_came.really(there), scan_points(message, self.scan_range) + (self.lidar_x, 0.0), message.ranges,
                             message.angle_min, message.angle_increment, (self.lidar_x, 0.0, 0.0))
        if there is not None and self.wheels.look(*there, *self._beams(message), lidar_x=self.lidar_x) and not before:
            self._spin()

    def _wheels_at(self, scan: LaserScan) -> Optional[tuple]:
        """What the wheels said when this scan was taken, None if nothing is left of that. It comes a tenth of a second or two later than they do.

        Setting off, the robot turned to one side, back, and to the first side again, at 0.2 rad/s. The scan was compared with where the wheels were
        by then, 3 degrees further, and seemed to have stood still: the order ended after 9 s with spinning wheels (home w5_4, 2026-12-30).

        And while an answer was worked out, only the last five words of the wheels were kept, a tenth of a second. Then a scan from before that was
        compared with where they were by now. In 8 of the 10 times that it said its wheels spin, in 16 homes, they did not (GitHub, 2026-12-30)."""

        taken = scan.header.stamp.sec + 1e-9 * scan.header.stamp.nanosec
        near = min(self.told_by_wheels, key=lambda told: abs(told[0] - taken), default=None)
        return None if near is None or abs(near[0] - taken) > 0.1 else near[1:]

    @staticmethod
    def _beams(message: LaserScan) -> tuple:
        step = max(1, len(message.ranges) // 540)
        ranges = np.asarray(message.ranges, dtype=float)[::step]
        return message.angle_min + np.arange(len(ranges)) * step * message.angle_increment, np.where(np.isfinite(ranges), ranges, np.nan)

    def _on_hands(self, message: Bool) -> None:
        if message.data != self.hands:
            self.hands, self.tell_until = message.data, time.monotonic() + 10.0
            self._tell_the_costmap()
            self.get_logger().info("A hand carries something: the robot is longer in front of its arms." if self.hands else "Both arms hang.")

    def _tell_the_costmap(self) -> None:
        """While both arms hang, Nav2 has the right outline from its own file, also after a crash."""

        if self.hands or time.monotonic() < self.tell_until:
            half = OUTLINES[self.hands]
            self.outline_pub.publish(Polygon(points=[Point32(x=x, y=y) for x, y in (*half, *((x, -y) for x, y in half[::-1]))]))

    def _tell_shut(self) -> None:
        message = PolygonStamped()
        message.header.frame_id, message.header.stamp = self.map.header.frame_id, self.get_clock().now().to_msg()
        message.polygon.points = [Point32(x=x, y=y) for line in self.doors.shut for x, y in line]
        self.doors.drawn(self.doors.shut)
        self.shut_pub.publish(message)

    def _open_again(self) -> None:
        """The drive is over, or the planner knows no way without the narrow places that it left alone: then nobody asks here any more."""

        doors, now, asked = self.doors, self._seconds(), self.way_back.asked_at or -math.inf
        if now - max(asked, self.no_way_at) > DRIVE_IS_OVER:
            self._on_the_way_to(None)
        if doors is not None and doors.shut and now - max(asked, self.opened_at) > OPEN_AGAIN:
            was = doors.shut
            doors.opens_again()
            self.anew_at, self.opened_at = None, now
            if doors.shut != was:                       # what it has given up for this goal stays closed
                self._tell_shut()

    def _on_the_way_to(self, goal: Optional[tuple]) -> None:
        """What it has given up on the way to one goal may lead to another."""

        if goal is not None and self.goal is not None and math.dist(goal, self.goal) < 0.5:
            return
        self.goal, self.backs, self.no_way_at = goal, [], -math.inf
        if self.doors is not None and self.doors.another_goal():
            self._tell_shut()

    def _on_ready(self, message: Bool) -> None:
        lost, self.position_known = self.position_known and not message.data, message.data
        there = self._wheels_at(self.scan) if lost and self.scan is not None and self.lidar_x is not None and not self.wheels.spinning else None
        if there is not None and self.wheels.lost(*there, *self._beams(self.scan), lidar_x=self.lidar_x):
            self._spin()

    def _on_moved(self, message: Header) -> None:
        """Somebody has moved the robot, or nobody can say that nobody has. The way back would lead over a way that it never came, and what it
        has measured of the doors stays where it is when the position is put right: this time it was the robot that moved."""

        if self.way_back.track or len(self.way_back.wheels) > 1:
            self.get_logger().info(f"Forgets on which way the robot has come ({message.frame_id}).")
        self.way_back.forget()
        self.let_in = []
        self.felt.clear()
        self.moved, self.seen_before = True, SeenBefore()
        self.struts.forget()

    def _on_real_way(self, message: PoseStamped) -> None:
        try:
            wheels = self._pose(self.odom_frame, self.base_frame, Time.from_msg(message.header.stamp))
        except TransformException:
            return
        p, q = message.pose.position, message.pose.orientation
        self.way_it_came.told(self._seconds(), (p.x, p.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)), wheels)

    def _its_room(self) -> tuple:
        """Where the frame in which the robot has really moved lies on the map, as the localization puts the robot there now."""

        return onward(on(self.on_map or NOWHERE, self.at), seen_from(self.way_it_came.really(self.at), NOWHERE))

    def _on_to_a_table(self, message: Bool) -> None:
        """Whoever gives the orders says with each drive whether it leads to where the approach to a table begins (mission manager)."""

        self.to_a_table = message.data

    def _on_feels(self, message: Bool) -> None:
        if message.data:
            self.feels_at = self._seconds()

    def _on_edge(self, message: PointStamped) -> None:
        """A drive wheel has just climbed something. The casters have it still before them."""

        try:
            robot = self._pose(self.odom_frame, self.base_frame, Time.from_msg(message.header.stamp))
        except TransformException:
            robot = self.at
        if robot is not None:
            self.felt.append(on(robot, (message.point.x, message.point.y, 0.0)))
            self.get_logger().info(f"The {'left' if message.point.y > 0.0 else 'right'} wheel has climbed {1000 * message.point.z:.0f} mm.")

    def _spin(self) -> None:
        self.get_logger().warning("The wheels turn, but the robot does not move: the LiDAR sees the same picture.")
        if (began := self.way_back.spun(self.wheels.since)) is not None:
            self.spin_pub.publish(Header(stamp=Time(nanoseconds=round(began * 1e9)).to_msg()))

    def _on_cloud(self, message: PointCloud2) -> None:
        self.cloud = message

    def _on_stop_latch(self, message: String) -> None:
        if self.held:                                   # it speaks only when something changes: until now it did
            self.held_at = self._seconds()
        self.held = message.data.startswith("closed: ") and "; waits for: " in message.data
        barred = message.data.startswith("closed: ") and message.data.endswith("; waits for a clear way") and "something is behind it" not in message.data
        since = self._seconds() + DATA_LATER * any(word in message.data for word in FOR_DATA)
        self.barred_since = None if not barred else since if self.barred_since is None else self.barred_since
        if message.data == "open":
            self.opened = self._seconds(), self.at
        elif self.opened is not None and "something is behind it" not in message.data:
            (then, there), self.opened = self.opened, None
            got_on = (self._seconds() - then >= SETTLED or there is None or self.at is None or math.dist(there[:2], self.at[:2]) >= PROGRESS
                      or abs(math.remainder(self.at[2] - there[2], 2.0 * math.pi)) >= PROGRESS_ANGLE)
            self.opened_in_vain = 0 if got_on else self.opened_in_vain + (not any(word in message.data for word in FOR_DATA))

    def _barred_for(self) -> float:
        """s after which the stop latch of the L2 would have opened in front of a clear way, and a little more. Until then it only helps to ask for the same.

        It takes twice as long after each time that it had opened in vain. This program knew only the first 2.5 s. After 4 it tried something else, with that
        the latch began to wait anew, and it never opened: 100 s in front of a clear way, until the order failed (whole software, GitHub, 2027-01-01)."""

        return min(LATCH_AT_MOST, LATCH_OPENS * 2.0 ** self.opened_in_vain) + SPARE

    def _on_odom(self, message: Odometry) -> None:
        self.yaw_rate = message.twist.twist.angular.z
        if abs(self.yaw_rate) > self.turning_from:
            self.turned_at = self.get_clock().now()
        pose, q = message.pose.pose.position, message.pose.pose.orientation
        self.at = pose.x, pose.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)
        self.told_by_wheels.append((message.header.stamp.sec + 1e-9 * message.header.stamp.nanosec, *self.at))
        self.way_back.drive(self._seconds(), *self.at)
        if self.lets_go is not None and math.dist(self.at[:2], self.lets_go[:2]) >= self.lets_go[2]:
            self.lets_go = None                         # off the threshold: now it may steer, not only at the next answer
            self.controller_pub.publish(String(data=THROUGH))

    def _seconds(self) -> float:
        return self.get_clock().now().nanoseconds * 1e-9

    def _go_back(self, original: Path, robot: tuple, at_once: bool = False) -> Optional[Path]:
        """The way back while the robot is stuck in a door or its wheels spin, else None (WayBack). at_once: it has stood there long enough."""

        went = self.way_back.going
        spot = self.doors.where(robot, self.wheels.spinning)
        way = self.way_back.ask(self._seconds(), spot, self.wheels.spinning,
                                self.may_go_back if spot.in_a_door else self.may_go_back_on_floor,
                                self.held or self._seconds() - self.held_at < HELD_FOR, self.doors.wedged, self.doors.clear, self.doors.turns,
                                self.on_map, self.doors.free_on, self.doors.run_up, at_once, self.doors.turns_round_in, self.doors.too_late,
                                0.0 if self.barred_since is None else self._barred_for(), self.doors.looks_beside())
        if way is not None and not went:
            self.wheels.reset()
        if way is None:
            if went:
                # Held where it stood, it has learnt nothing about the handles there. They counted as wrong all the same, it forgot them, and drove
                # straight on towards the one beside it (whole software, GitHub, 2027-01-01).
                self.doors.start_again(self.way_back.runs_up or self.way_back.rolled < 0.02)
                beside, askew = self.way_back.off
                left = f" It had left its way, {100 * beside:.0f} cm beside it and {math.degrees(askew):.0f} degrees askew."
                self.get_logger().info(f"Went back {100 * self.way_back.gone:.0f} cm on its own way, tries again." + left * self.way_back.astray)
                if self.way_back.rolled < 0.02:
                    # That was none, the L2 held it. Eight of ten in a row were such, in 50 s, and the robot gave up its only way into a bedroom
                    # (home w6_3, whole software, GitHub, 2026-12-30).
                    del self.backs[-1:]
                    return None
                times = sum(math.dist(self.backs[-1], there) < 0.8 for there in self.backs)
                if times >= GIVES_UP_AFTER and self.doors.gives_up(robot):
                    self._tell_shut()
                    self.anew_at, self.backs = self._seconds() + COSTMAP_KNOWS, []
                    self.get_logger().info(f"Does not get through a place of {100 * self.doors.width_left:.0f} cm: gives it up for this goal.")
                elif times >= LOOKS_ROUND_AFTER:
                    self.way_back.tries = []                    # it may go back here again
                    if self.doors.goes_round(robot):
                        self._tell_shut()
                        self.anew_at = self._seconds() + COSTMAP_KNOWS
                        self.get_logger().info(f"Does not get through a place of {100 * self.doors.width_left:.0f} cm: another way leads there.")
                    elif times == LOOKS_ROUND_AFTER:
                        self.get_logger().info("Has not got through here yet, and knows no other way: tries on.")
            return None
        if not went:
            self.backs.append(tuple(robot[:2]))
            why = ("Takes a straight run at it" if self.way_back.runs_up else "No room to turn here" if self.way_back.wedged else
                   "Stuck in a door" if spot.in_a_door else "The wheels spin")
            first = "first turns back, then " if self.way_back.turn_to is not None else ""
            self.get_logger().info(f"{why}: {first}goes back on the way it has just come, {100 * self.way_back.most:.0f} cm at most.")
        turn = self.way_back.turns_back(robot)
        return back_path(way, self.beyond, original) if turn is None else as_path(turn, original)

    def _pose(self, frame: str, child: str, stamp: Time) -> tuple:
        transform = self.tf.lookup_transform(frame, child, stamp).transform
        q = transform.rotation
        return transform.translation.x, transform.translation.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)

    def _more(self, robot: tuple, scan: np.ndarray) -> np.ndarray:
        """What only the L2 sees within 2.5 m, in the frame of the path. Nothing without a fresh cloud.

        Tells the doors, too: what stands out right beside the way through them, such as a handle, is left out here.
        """

        cloud, self.doors.with_l2, self.doors.edges = self.cloud, False, np.empty((0, 2))
        if self.at is not None:
            if self.wheels.spinning and not self.way_it_came.fresh(self._seconds()):
                # So long the robot has stood where it was: everything goes along with what the wheels tell.
                self.seen_before.carried(*step_from(self.spun_to or self.wheels.since or self.at, self.at), self.way_it_came.really(self.at))
            self.spun_to = self.at if self.wheels.spinning else None
            self.doors.before = moved(self.seen_before.out_of_sight(self.way_it_came.really(self.at)), *self._its_room())
        if cloud is None or self.get_clock().now() - Time.from_msg(cloud.header.stamp) > Duration(seconds=2 * self.scan_timeout):
            return np.empty((0, 2))
        self.doors.with_l2 = self.evade
        points = moved(cloud_points(cloud, self.height), *self._sensor(cloud.header))
        near = lambda p: p[np.hypot(p[:, 0] - robot[0], p[:, 1] - robot[1]) < 2.5]     # noqa: E731
        if self.evade and (self.turned_at is None or self.get_clock().now() - self.turned_at > self.settle):
            self.doors.look_beside(robot, near(points), near(scan))
        self.doors.look_near(robot, points, scan)
        if self.at is not None:
            self.seen_before.look(self._seconds(), self.way_it_came.really(self.at), *(
                carried(p, self._its_room(), NOWHERE) for p in (self.doors.edges, self.all_round, near(self.doors.walls))))
        return seen_by_the_l2_alone(near(points), near(np.vstack([scan, self.doors.walls])))

    def _calm(self, scan: LaserScan) -> np.ndarray:
        """Its ranges, averaged with the scans of the last second (calm_scan.py). The wheels tell where the LiDAR was then."""

        stamp, frame, before = Time.from_msg(scan.header.stamp), scan.header.frame_id, []
        ranges = lambda message: np.where((r := np.asarray(message.ranges, dtype=float)) < 25.0, r, np.nan)     # noqa: E731

        def seen_from(at: Time) -> tuple:
            try:
                return self._pose(self.odom_frame, frame, at)
            except TransformException:                  # it is a little newer than the last odometry
                return self._pose(self.odom_frame, frame, Time())

        for old in list(self.scans):
            age = (stamp - Time.from_msg(old.header.stamp)).nanoseconds * 1e-9
            if not 0.0 < age <= 1.0 or (old.angle_min, old.angle_increment, len(old.ranges)) != (scan.angle_min, scan.angle_increment, len(scan.ranges)):
                continue
            then = step_from(seen_from(stamp), seen_from(Time.from_msg(old.header.stamp)))
            if math.hypot(*then[:2]) < 0.12 and abs(math.remainder(then[2], 2.0 * math.pi)) < 0.25:
                before.append((then, ranges(old)))
        return calm(ranges(scan), before, scan.angle_min, scan.angle_increment)

    def _sensor(self, header: Header) -> tuple:
        """Where on the map a sensor was when it measured."""

        try:
            return on(self.on_map, self._pose(self.odom_frame, header.frame_id, Time.from_msg(header.stamp)))
        except TransformException:                      # it is a little newer than the last odometry
            return on(self.on_map, self._pose(self.odom_frame, header.frame_id, Time()))

    def _put_right(self, frame: str) -> tuple:
        """Takes over where the localization puts the robot now, and returns that. What the robot has measured goes along.

        Not while its wheels have spun: then they told a way that it never went, and the position goes back to where it stands. If somebody tells how
        far it has really come, that counts: when they slip, the robot is ahead of what it has measured, and when that is put right, it is back.
        """

        said, moved, self.moved = self.on_map, self.moved, False
        wheels, self.on_map = self._pose(self.odom_frame, self.base_frame, Time()), self._pose(frame, self.odom_frame, Time())
        robot, really = on(self.on_map, wheels), self.way_it_came.really(wheels)
        if said is not None and not moved and not self.way_back.stood:
            told = self.way_it_came.fresh(self._seconds()) and self.stood is not None
            was = onward(self.stood[0], seen_from(self.stood[1], really)) if told else on(said, wheels)
            if told and math.dist(was[:2], robot[:2]) < 0.01 and abs(math.remainder(robot[2] - was[2], 2.0 * math.pi)) < math.radians(1.0):
                return robot                            # the noise of the scans. It adds up from there until it is more
            if (told or said != self.on_map) and self.doors.put_right(was, robot):
                self.way_back.put_right(was, robot)
        self.stood = robot, really
        return robot

    def _fit(self, original: Path) -> tuple:
        """(path, the doors on it). Raises when something is missing."""

        frame = original.header.frame_id
        if self.way_back.begins(self._seconds()):       # a new drive
            self.wheels.reset()
            self.spun_at, self.spun_there = None, []
            if self.doors is not None:
                self.doors.left_from, self.doors.spun, self.doors.rolled_on = [], [], []
        self.spins = False
        if self.map is None or self.map.header.frame_id != frame:
            raise LookupError(f"no map in the frame of the path ({frame})")
        if self.doors is None:
            self.doors = self._begins_anew()
        if (self.doors.limits.hands, self.doors.limits.own_way) != (self.hands, self.own_way_margin):
            self.doors.limits = replace(self.doors.limits, hands=self.hands, own_way=self.own_way_margin)
        robot = self._put_right(frame)
        points = self._points()
        planned = np.array([(p.pose.position.x, p.pose.position.y) for p in original.poses])
        if self.only_out is None or math.dist(planned[-1], self.only_out) > 0.02:
            self._on_the_way_to(tuple(map(float, planned[-1])))
        self.waits_for_shorter = not self.way_back.going and self.shorter_way.waits(planned, robot, self._seconds(), self.doors.shut)
        if self.waits_for_shorter:
            self.plan, self.way_back.asked_at = "anew", self._seconds()         # it is the same drive when it goes on
            return standing(robot, original), []
        self.doors.set_path(planned, robot, points)
        leads_out = self.doors.only_out = self.only_out is not None and math.dist(planned[-1], self.only_out) <= 0.02
        self.doors.waits_for_data = self.held or not self.position_known
        self.doors.look(robot, points, abs(self.yaw_rate) > self.turning_from)
        self.doors.feels = self._seconds() - self.feels_at < 2.0
        self.doors.feel(robot, [on(self.on_map, self.felt.popleft()) for _ in range(len(self.felt))])
        more = self._more(robot, points)
        self.doors.came = None if self.wheels.spinning or self._seconds() < self.no_run_up else self.way_back.behind(
            self._seconds(), self.doors.where(robot), self.doors.free_on)
        self.doors.stood_for = 0.0 if self.way_back.going else self.way_back.stood_for(self._seconds())
        result = self.doors.result(robot, points, more)
        if self.doors.rolls:
            self.way_back.has_another_way(self._seconds())
            self.get_logger().info(f"Held beside the leaf of a door: first rolls straight on, with {100 * self.doors.way_room(robot):.1f} cm beside it.")
        elif self.doors.way is not None and self.doors.way is not self.own_way:
            self.get_logger().info(f"The path does not fit the outline: takes a way of its own for {math.dist(robot[:2], self.doors.way[-1, :2]):.1f} m, "
                                   f"with {100 * self.doors.way_room(robot):.1f} cm beside it.")
        self.own_way = self.doors.way
        out, self.leaves_on = self.leaves_on, None
        if out is not None and (math.dist(out.way[0, :2], robot[:2]) > 0.05 or abs(math.remainder(out.way[0, 2] - robot[2], 2.0 * math.pi)) > 0.10):
            out = None                                                  # it no longer stands there
        for_good, barred, in_vain = self._stands_for_good(), self._barred(robot, result), self.way_back.in_vain >= IN_VAIN
        if out is None and for_good and (in_vain or not barred):
            out = self.doors.way_out_of_here(robot)
        if out is None and (for_good or barred):
            # Beside a chest, 4 cm on each side, the L2 let it neither turn nor steer, and the door rule waited for the L2 to look at the next door. It
            # had gone back 8 cm, and stood there for good, for this order and the next two (home w5_4, whole software, GitHub, 2026-12-30).
            self.doors.wedged = True
        went = self.way_back.going
        if not self.doors.run_up and self.way_back.still_where_it_began(self._seconds()) and self.doors.in_a_narrow_door(robot):
            # Halted between the posts, by an emergency stop for example, and now it gets an order. From there it comes too late for the bend round a
            # handle behind the door: it stuck beside it four times, until the order failed (whole software, GitHub, 2026-12-31). So first a run-up.
            self.doors.run_up = self.doors.limits.back_enough * self.doors.limits.back
        back = None if out is not None else self._go_back(original, robot, for_good or barred)
        if out is None and back is None and for_good and barred and not in_vain:       # perhaps the L2 bars only the turn that it was told
            out = self.doors.way_out_of_here(robot)
        if out is None and back is None and for_good:
            self.get_logger().info(f"Stands there and gets neither on nor back{' (the L2 bars its way)' if barred else ''}: {self.way_back.why}.",
                                   throttle_duration_sec=10.0)
        if out is not None:
            result = self.doors.leave_here(out, robot, leads_out)
            self.get_logger().info(f"Neither on nor back: first {float(np.hypot(*np.diff(out.way[:, :2], axis=0).T).sum()):.1f} m to a place where it can "
                                   f"turn round, with {100 * self.doors.way_room(robot):.1f} cm beside it.")
        elif back is None and went:
            # It has gone back, and still rolls. Where it was when this answer began it had room to turn. It did that 5 cm further back, and there an arm
            # touched the handle of a door (whole software, GitHub, 2026-12-31). So first it stands, and the next answer looks from there.
            back = standing(robot, original)
        elif back is None and self.doors.last is None:
            result = self.doors.result(robot, points, more)
        elif back is None and self.doors.run_up and not self.way_back.soon(self._seconds()):
            self.no_run_up, self.doors.came = self._seconds() + 10.0, None        # it may not go back there: the best way from where it stands
            result = self.doors.result(robot, points, more)
        if back is None and self.wheels.spinning:
            if not self.way_back.soon(self._seconds()) and self.doors.tries_otherwise(robot):
                self.wheels.reset()
                result = self.doors.result(robot, points, more)
                self.get_logger().info("The wheels spin where it turns, and it does not go back: rolls straight on a little first.")
            elif not self.way_back.soon(self._seconds()) and self._tries_on(robot):
                self.wheels.reset()
                result = self.doors.result(robot, points, more)
                self.get_logger().info("The wheels spin, and it does not go back: tries on from where it stands.")
            else:
                back = standing(robot, original)
        if back is None and self.doors.plan_anew(robot, np.vstack([points, more]), self._seconds()):
            self.plan = "anew"
        if self.doors.leaves_alone(robot):
            self._tell_shut()
            self.anew_at = self._seconds() + COSTMAP_KNOWS
            self.get_logger().info(f"Leaves a narrow place of {100 * self.doors.width_left:.0f} cm alone: another way leads there.")
        if back is None and self.anew_at is not None and self._seconds() >= self.anew_at:
            self.plan, self.anew_at = "anew", None
        if back is None and (self.way_back.stands_by or self.doors.run_up and self.way_back.soon(self._seconds())):
            back = standing(robot, original)
        if back is None and leads_out and not (self.doors.way is not None and self.doors.way is self.doors.outwards) and (
                math.dist(planned[-1], robot[:2]) < self.beyond):
            self.plan = "over"                                      # that path only led out of there, and the robot has come out
        going = self.way_back.going and self.way_back.turn_to is None
        self.holds = self.doors.margin(going), self.on_map, going and self.way_back.steered, self.get_clock().now()
        ahead = [dict(x=round(p.door.x, 2), y=round(p.door.y, 2), width_m=round((p.seen or p.door).width, 2),
                      measured=p.seen is not None, straight=p.fitted,
                      stands_out_cm=[round(100 * (p.width() / 2 - jut.tip), 1) for jut in p.beside(self.doors.limits).values()],
                      # where that is: behind the wall 1 or before it -1, left 1 or right -1, from there to there, seen so often
                      stands_out_where=[[*key, round(jut.begin, 2), round(jut.end, 2), jut.views]
                                        for key, jut in p.beside(self.doors.limits).items()],
                      moves_over_cm=[round(100 * p.used.before, 1), round(100 * p.used.behind, 1)] if p.used else None,
                      beside_map_cm=round(100 * float(p.door.local([(p.seen.x, p.seen.y)])[0, 1]), 1) if p.seen else None)
                 for p in self.doors.passages if not p.passed]
        if back is None and len(result) < 2:
            back = standing(robot, original)                # a path without poses would end the drive
        goal = original.poses[-1].pose
        q = goal.orientation
        goal = goal.position.x, goal.position.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)
        self.arrives_by = self._checker_for(goal, robot)
        # The next place where it can turn round is mostly nearer than 15 cm. It counted as having come there, and did not move (whole software, 14 times
        # for 41 s each in round 8 of the counter-check, 2026-12-30).
        if back is None and not self.doors.inside and not leads_out and self._stays_at(goal, math.dist(robot[:2], goal[:2])):
            back = standing((*robot[:2], goal[2]), original)
        return back or (original if result is self.doors.path else as_path(result, original)), ahead

    def _stays_at(self, goal: tuple, away: float) -> bool:
        """It has come to the goal, and there it only turns, until its position is clearly beside it.

        15 cm beside the goal the position moved by a centimetre to and fro. Each time the robot turned back to the way there or
        on to the heading of the goal, until the progress checker gave up, up to 73 degrees askew (simulation, 2026-12-24)."""

        near = away < (self.goal_left if self.arrived_at == goal else self.beyond)
        self.arrived_at = goal if near else None
        return near

    def _checker_for(self, goal: tuple, robot: tuple) -> str:
        """The goal checker of the controller server that holds now (nav2.yaml): for a room 15 cm and 17 degrees are right.

        Where the approach to a table begins 17 degrees are not. From there the L2 has to see what stands beside and behind the robot later, and the arm takes
        nothing otherwise. In 17 of 17 approaches the robot stood 11 to 16 degrees askew. So the L2 saw too little behind one of the shoulders, and two of
        eight orders to fetch a mug failed (whole software with the program of the arm, 2027-01-01).

        Only on the last half metre: in front of a door a path ends as well. And where it cannot turn any further, it has arrived after a while as it does
        in a room."""

        away, askew = math.dist(robot[:2], goal[:2]), abs(math.remainder(goal[2] - robot[2], 2.0 * math.pi))
        if away > self.beyond or askew > self.turned_from:
            self.near_enough = None
        elif self.near_enough is None:
            self.near_enough = self._seconds()
        no_straighter = self.near_enough is not None and self._seconds() - self.near_enough > NO_STRAIGHTER
        return AT_A_TABLE if self.to_a_table and away < 0.50 and not self.way_back.going and not no_straighter else ARRIVED

    def keep_telling(self) -> None:
        """Five times a second, in a thread of its own: an answer takes a slow computer half a second, and so long nobody may wait for this
        (``Margin``)."""

        while not self.done.wait(0.2):
            try:
                self._tell()
            except Exception as error:                  # noqa: BLE001 - silence means the usual margin
                self.get_logger().error(f"Cannot tell the margin: {type(error).__name__}: {error}", throttle_duration_sec=5.0)

    def _tell(self) -> None:
        """While the last answer holds: how little room is enough beside the robot, and that it goes back on the way
        measured here. Silence means the usual margin, and the L2 lets it go back only as its last commands led here: beside a
        wall that is what the owner has allowed, however long ago it came, and the scanner must see the rear.

        And whether it leads the robot through a narrow door. Then silence means that this program is gone, and the motion gate stops the
        robot. So it says nothing before its first answer, nor when it cannot finish one."""

        if (holds := self.holds) is None:
            return
        margin, on_map, steers_back, since = holds
        if self.get_clock().now() - since > self.side_for:
            if not self.at_work:                        # nobody asks any more: that drive is over
                self.leads_pub.publish(Bool(data=False))
            return
        if steers_back:
            self.steers_back_pub.publish(Bool(data=True))
        try:
            here = self._pose(self.odom_frame, self.base_frame, Time())
        except TransformException:
            return
        beside = margin.at(on(on_map, here))
        if margin.back:
            beside = min([beside or math.inf, *self._as_it_came(here)])
            beside = None if beside == math.inf else beside
        elif beside is not None and beside < margin.limits.margin:
            self.let_in = [*self.let_in[-399:], (*here, beside)]
        self.leads_pub.publish(Bool(data=beside is not None))
        if beside is not None:
            self.leans_pub.publish(Bool(data=margin.leans(on(on_map, here))))
            self.side_pub.publish(Float32(data=beside))

    def _as_it_came(self, here: tuple) -> List[float]:
        """How close it was let to things beside it when it came here. On its way back it may come as close again, and it comes no closer.

        Behind a door it stood 1.6 cm beside the slanted leaf: on the line through a measured door the owner allows 1 cm. For its way back out of there the
        usual 3 cm held again. The leaf behind its arm would have come nearer than that, so the motion gate stayed shut, ten times in a row,
        and it was stuck for good (home w1_4 with a mug and a bottle, whole software, 2026-12-30)."""

        return [beside for x, y, yaw, beside in self.let_in
                if math.dist((x, y), here[:2]) < 0.12 and abs(math.remainder(yaw - here[2], 2.0 * math.pi)) < math.radians(12.0)]

    def _execute(self, goal_handle) -> SmoothPath.Result:
        started = self.get_clock().now()
        planned = shown = goal_handle.request.path      # shown: the answer on the map
        result = SmoothPath.Result(path=planned, was_completed=True)
        status = dict(doors=[], low_thing=None, reason="", waiting="", controller=FOLLOW)
        try:
            self.plan, self.at_work, self.arrives_by = "keep", True, ARRIVED
            if len(planned.poses) > 2:
                shown, status["doors"] = self._fit(planned)
                if (gap := self.doors.gap) is not None:             # beside something that only the L2 sees
                    status["low_thing"] = dict(x=round(gap.x, 2), y=round(gap.y, 2), width_m=round(gap.width, 2), length_m=round(gap.length, 2))
                status["waiting"] = "shorter way" if self.waits_for_shorter else "wheels spin" if self.spins else (
                    self.doors.waiting or "turns behind" * (self.doors.turns_behind is not None))
                turns_first = self.way_back.going and self.way_back.turn_to is not None
                status["controller"] = (EXACT if turns_first else BACK if self.way_back.going else FOLLOW if not self.doors.precise else
                                        OVER if self.doors.over else THROUGH if self.doors.inside else EXACT)
                here = self._where_it_turns(started) if status["controller"] == THROUGH else None
                if here is not None:
                    shown, status["controller"] = as_path(self.doors.turn_there(here), planned), EXACT
                if status["controller"] == EXACT and self.doors.turns_tight(points_of(shown), here):
                    status["controller"] = TURN
                elif status["controller"] in (EXACT, THROUGH) and here is None and self.doors.turns_first(points_of(shown)):
                    status["controller"] = AIM
                result.path = shown if status["controller"] == FOLLOW else by_the_wheels(shown, self.odom_frame, self.on_map)
            self.good = planned, started, result.path, status["controller"], shown
        except Exception as error:                      # noqa: BLE001 - in any doubt the planner's path
            status["reason"] = f"{type(error).__name__}: {error}"[:200]
            if self.good and self.good[0] == planned and started - self.good[1] < Duration(seconds=self.bridge):
                result.path, status["controller"], shown = self.good[2:]
                status["reason"] = "bridged: " + status["reason"]
            elif (here := self._only_just_started(planned.header.frame_id)) is not None:
                result.path = shown = standing(here, planned)
                status["controller"], status["waiting"] = THROUGH, "not measured"
            else:
                self.get_logger().warning(f"The planner's path stays: {status['reason']}", throttle_duration_sec=5.0)
        finally:
            self.at_work = False
            if self.way_back.asked_at is not None:
                self.way_back.asked_at = self._seconds()        # an answer may take 3 s where it searches in vain: that is no new drive
        result.smoothing_duration = (self.get_clock().now() - started).to_msg()
        status["asks_for_another_path"] = self.plan == "anew"
        self._say(status)
        self.path_pub.publish(shown)
        self.plan_pub.publish(String(data=self.plan))
        self.controller_pub.publish(String(data=status["controller"]))
        self.checker_pub.publish(String(data=self.arrives_by))
        self.lets_go = (*self.at[:2], self.doors.over_for) if status["controller"] == OVER and self.at is not None else None
        goal_handle.succeed()
        return result

    def _where_it_turns(self, started: Time) -> Optional[tuple]:
        """The robot as soon as it is where it has to stop and turn on its own way (``DoorPath.turns_at``). None: there will be another answer
        before that, or something holds it.

        The tree asks a second after the last answer, and until the next one the robot rolls 7 cm. In a hall, with a bottle in its hand, 4 cm were
        free all round where it was to turn, and 3 where it stood: there it could neither turn nor go on (whole software, 2026-12-29).
        """

        took = (self.get_clock().now() - started).nanoseconds * 1e-9
        robot = on(self.on_map, self._pose(self.odom_frame, self.base_frame, Time()))
        left = self.doors.left_to_the_turn(robot)
        if left is None or left > CREEPS * (ASKS_EVERY + took):
            return None
        nearest, since = left, time.monotonic()
        while left > STOPS_IN:
            if self.get_clock().now() - started > Duration(seconds=WAITS_AT_MOST) or time.monotonic() - since > 0.4:
                return None
            time.sleep(0.02)
            robot = on(self.on_map, self._pose(self.odom_frame, self.base_frame, Time()))
            left = self.doors.left_to_the_turn(robot)
            if left < nearest - 0.002:
                nearest, since = left, time.monotonic()
        self.wheels.reset()                             # what odometry and scan said meanwhile comes late and does not belong together
        return robot

    def _only_just_started(self, frame: str) -> Optional[tuple]:
        """Where the robot stands, (x, y, yaw), as long as this program has seen nothing yet after its start, else None.

        The path of the planner knows neither posts nor handle. After a crash in the middle of a door the controller got it for a moment, found a
        post too near beside it, and the drive was over (whole software, 2026-12-26).
        """

        if self.good is not None or self.get_clock().now() - self.began > self.first_look:
            return None
        try:
            return self._pose(frame, self.base_frame, Time())
        except TransformException:
            return None

    def _points(self) -> np.ndarray:
        """What the small LiDAR sees now, in the frame of the path."""

        scan = self.scan
        if scan is None or self.get_clock().now() - Time.from_msg(scan.header.stamp) > Duration(seconds=self.scan_timeout):
            raise LookupError("no fresh scan")
        calm_, sensor = self._calm(scan), self._sensor(scan.header)
        # Of its room it also counts what stands behind a strut of the LiDAR now. The door rule measures only what it sees.
        self.doors.steady = np.vstack([moved(scan_points(scan, self.scan_range, with_neighbours(calm_, scan.angle_increment)), *sensor),
                                       moved(self.struts.points, *(self._its_room() if self.at else NOWHERE))])
        self.all_round = moved(scan_points(scan, math.inf, calm_), *sensor)
        return moved(scan_points(scan, self.scan_range, calm_), *sensor)

    def _stands_for_good(self) -> bool:
        """It gets neither on nor back, and has stood there for some seconds. Not while it waits for data, or has just come to a door that is blocked.

        It may also wait for the L2 to look beside a door. Beside a cupboard it was told to turn round for that, and had no room to turn (home w5_4).
        And between the posts, where a leaf stands across the line through the door, nobody goes away (home w1_4, both 2026-12-30). In front of a door
        it may be the place where it stands from which no line leads in (``DoorPath.faced``): then it goes back for another run at it.

        While the latch of the L2 is closed it takes its time also after it has gone back in vain: a clear way opens that (``_barred_for``). It had changed
        its mind every two seconds, and so the latch stayed closed for 57 s, with a clear way ahead (home w6_3, GitHub, the same day)."""

        now, back, faced = self._seconds(), self.way_back, self.doors.faced
        in_vain = self.doors.inside or faced is not None and faced[1] >= FACES_FOR
        waits = self.doors.waiting not in ("", "not looked beside") and not (self.doors.waiting in ("blocked", "too narrow") and in_vain)
        barred_for = 0.0 if self.barred_since is None else self._barred_for()
        return not (waits or self.wheels.spinning or self.held or back.soon(now) or back.going) and (
            back.stands(now, max(LEAVES_AFTER, barred_for)) or back.in_vain >= IN_VAIN and back.stands(now, max(1.5, barred_for)))

    def _tries_on(self, robot: tuple) -> bool:
        """Its wheels spin, and it does not go back. It stands for some seconds and tries on, and only after the third time at one place it gives up.

        Its casters had jammed at a threshold, it had to look where it was, and the door was to be measured afresh. 8 s later the order was over, and
        14 orders of six rounds ended like that (home w1_4 and others, whole software, GitHub, 2026-12-30)."""

        now = self._seconds()
        since = self.spun_at[0] if self.spun_at is not None and now - self.spun_at[1] < 3.0 else now
        self.spun_at = since, now
        if now - since < SPINS_FOR:
            return False
        if sum(math.dist(there, robot[:2]) < 0.8 for there in self.spun_there) >= SPINS_AT_MOST - 1:
            self.spins = True
            return False
        self.spun_there.append(tuple(robot[:2]))
        self.spun_at = None
        return True

    def _barred(self, robot: tuple, told: np.ndarray) -> bool:
        """The L2 has held it for some seconds, although it is told to drive on.

        Closer than 3 cm to the edge of a table, the L2 lets it neither go on nor turn, only back. By its own reckoning it had room, and stood
        there until the order ended, for this one and the next (home w3_3, whole software, GitHub, 2026-12-30)."""

        now, back = self._seconds(), self.way_back
        told_to_drive = self.doors.waiting in ("", "not looked beside") and len(told) > 1 and math.dist(told[-1], robot[:2]) > self.beyond
        return (self.barred_since is not None and now - self.barred_since >= self._barred_for() and told_to_drive and not (back.going or self.wheels.spinning)
                and back.stands(now, self._barred_for()))

    async def _plan_from_behind(self, goal_handle) -> ComputePathToPose.Result:
        """The way to the goal from a little further back on the way on which the robot has come.

        The tree asks when the planner finds none from here. Somebody had parked the robot with its nose 5 cm from a wall. There its axle is
        closer to the wall than any robot can be, says the costmap, and every order failed after two minutes (whole software, 2026-12-25). From
        30 cm further back there is a way. The robot is wedged in here, so it goes back first (``WayBack``) and then follows that way.

        Or from the next place where it can turn round, wherever that lies (``DoorPath.way_out_of_here``). In a door beside its open leaf the robot
        stood 5 cm from everything, and there was no way for any of its orders (home w3_6, whole software, 2026-12-30).
        """

        request, now = goal_handle.request, self._seconds()
        self._on_the_way_to((request.goal.pose.position.x, request.goal.pose.position.y))
        if now - self.no_way_at > 30.0:
            self.no_way_since = now
        self.no_way_at = now
        result, self.too_close, out = ComputePathToPose.Result(error_code=ComputePathToPose.Result.NO_VALID_PATH), False, None
        for find, where in ((self._further_back, "from further back, where it has come from"), (self._outside, "from the next place where it can turn round")):
            try:
                start, out = find(request.goal.header.frame_id, now - self.no_way_since)
            except Exception as error:                  # noqa: BLE001 - then there is no way, as the planner said
                self.get_logger().warning(f"No way {where}: {type(error).__name__}: {error}", throttle_duration_sec=5.0)
                continue
            if start is None or not self.planner.server_is_ready():
                continue
            asked = await self.planner.send_goal_async(ComputePathToPose.Goal(goal=request.goal, start=start, use_start=True,
                                                                              planner_id=request.planner_id))
            if asked.accepted:
                answer = await asked.get_result_async()
                if answer.status == GoalStatus.STATUS_SUCCEEDED:
                    self.get_logger().info(f"No way from here, too close to something. There is one {where}.")
                    self.leaves_on = out
                    goal_handle.succeed()
                    return answer.result
        if out is not None and now - self.no_way_since >= STEPS_OUT_AFTER:
            # No way at all, and it stands where it cannot even turn round. In a gap beside a chest it had found out that the door behind it is shut, and
            # stayed there, 5 degrees askew: for the next order as well (home w5_4, whole software, 2026-12-30). So first out of there.
            self.get_logger().info("No way to there. It stands in a narrow place, and first goes out of it.")
            way, (x, y, yaw) = out.way, out.way[-1]
            if len(way) < 4 or float(np.hypot(*np.diff(way[:, :2], axis=0).T).sum()) < 0.03:
                # It only turns. That is no path for anybody: nobody asked here for the turn, and it stood there (home w1_6, 2026-12-30).
                way = np.array([(x + far * math.cos(yaw), y + far * math.sin(yaw), yaw) for far in (0.0, 0.01, 0.02, 0.03)])
            self.leaves_on, self.only_out = out, tuple(map(float, way[-1, :2]))
            result.path = Path(header=Header(frame_id=request.goal.header.frame_id, stamp=self.get_clock().now().to_msg()),
                               poses=[self._stamped(request.goal.header.frame_id, pose) for pose in way])
            result.error_code = ComputePathToPose.Result.NONE
            goal_handle.succeed()
            return result
        gave_up = out is None and self.doors is not None and self.doors.given_up and now - self.no_way_since >= STEPS_OUT_AFTER
        if self.too_close or gave_up:                   # only a person can help it out of there, or make room where it does not get through
            self.told = ""                              # every mission must hear it
            self._say(dict(doors=[], low_thing=None, reason="", waiting="too close" if self.too_close else "gave up", controller=FOLLOW,
                           asks_for_another_path=False))
        goal_handle.abort()
        return result

    def _outside(self, frame: str, _waits: float) -> tuple:
        """(the next place where the robot can turn all the way round, the way there), or None for both."""

        if self.doors is None:
            return None, None
        robot = self._put_right(frame)
        points = self._points()
        out = self.doors.way_out_of_here(robot, points, self._more(robot, points))
        return (None, None) if out is None else (self._stamped(frame, out.way[-1]), out)

    def _stamped(self, frame: str, there) -> PoseStamped:
        pose = PoseStamped(header=Header(frame_id=frame, stamp=self.get_clock().now().to_msg()))
        pose.pose.position.x, pose.pose.position.y = float(there[0]), float(there[1])
        pose.pose.orientation.z, pose.pose.orientation.w = math.sin(there[2] / 2), math.cos(there[2] / 2)
        return pose

    def _further_back(self, frame: str, waits: float) -> tuple:
        """Where the robot was ``Limits.back`` before, when it now stands so close to something that no way can begin here, else None. (That, None)"""

        if self.map is None or self.map.header.frame_id != frame:
            return None, None
        if self.doors is None:
            self.doors = self._begins_anew()
        if (self.doors.limits.hands, self.doors.limits.own_way) != (self.hands, self.own_way_margin):
            self.doors.limits = replace(self.doors.limits, hands=self.hands, own_way=self.own_way_margin)
        robot = self._put_right(frame)
        # What the sensors see counts from the fourth point on: a scan shows a hundred of whatever stands so near, and the L2 now and then one in the air.
        away = lambda p, k=0: float(np.partition(np.hypot(p[:, 0] - robot[0], p[:, 1] - robot[1]), k)[k]) if len(p) > k else math.inf       # noqa: E731
        nearest = away(self.doors.walls)
        if nearest > PERHAPS_WITHIN and waits >= SOMEBODY:                      # until then it may be a person: the map does not know it
            seen = [moved(points, *self._sensor(message.header)) for message, points in (
                (self.scan, self.scan and scan_points(self.scan, 1.0)), (self.cloud, self.cloud and cloud_points(self.cloud, self.height)))
                    if message is not None]
            nearest = min((away(points, 3) for points in seen), default=math.inf)
        if nearest > PERHAPS_WITHIN and not self.doors.near_a_line(robot):
            return None, None
        there = self.way_back.further_back(self.on_map) if self.may_go_back_on_floor else None
        # The localization has looked meanwhile where it stands: that alone may help.
        self.too_close = there is None and waits >= SOMEBODY and nearest < OCCUPIED_WITHIN
        return None if there is None else self._stamped(frame, there), None

    def _say(self, status: dict) -> None:
        text = json.dumps(status)
        if text != self.told:
            self.told = text
            self.status_pub.publish(String(data=text))

    def destroy_node(self) -> None:
        self.done.set()
        # The listener has a thread of its own as well. Whoever does not wait for its end leaves that to Python, which tidies up at any
        # moment, also while another thread is just starting. Then it waits for a lock that it holds itself, for good.
        self.tf_listener.executor.shutdown()
        self.tf_listener.dedicated_listener_thread.join(2.0)
        super().destroy_node()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = DoorPathNode()
    telling = threading.Thread(target=node.keep_telling, daemon=True)
    telling.start()
    try:
        rclpy.spin(node, EventsExecutor())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        signal.alarm(10)            # not gone by then? Linux ends it, so that it starts anew (docs/decisions/2026-12-27-cheaper-waiting.md)
        node.destroy_node()
        telling.join(1.0)
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
