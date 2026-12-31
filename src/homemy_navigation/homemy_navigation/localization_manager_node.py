"""Localization manager: mapping with slam_toolbox, or navigation on the saved map.

The one owner of slam_toolbox, map_server, and AMCL (all lifecycle nodes):

- mapping mode active: AMCL and map_server inactive, slam_toolbox active;
  every new mapping run resets the map;
- mapping ended: slam_toolbox paused, its map stays until it is saved;
- the SLAM map saved (the map store reports a saved version with the live
  map's fingerprint): slam_toolbox inactive, map_server loads that version,
  AMCL starts at the robot's last SLAM pose;
- start-up with a saved map: navigation on the newest saved version, starting
  at the last trusted pose stored for exactly that map;
- whenever the position is not trusted while the robot stands still, for
  example because it was carried elsewhere, the whole map is searched for
  the place where the current scan fits (global_scan_matcher, ported from
  Amadeus). Two searches on different scans must agree; then AMCL starts
  there. A search without a result is repeated after a pause; nothing
  latches;
- when door_path reports that the wheels have been spinning since some
  moment, for example at the edge of a carpet, the robot still stands where it
  was trusted to be before that moment. It may have turned a little: the
  position is trusted no longer, which stops the robot, and AMCL starts again
  where the scan fits best near that place;
- when the mission manager reports that the planner finds no way, it looks again
  in the same way from where the robot stands: a position that is off by a few
  centimetres closes a narrow door on the costmap, and so do marks from before
  it was put right. The costmap is emptied even if the scan fits nowhere better;
- the same after an emergency stop, because the robot may have been pushed while
  its motors had no power, and its wheels report nothing of that. Up to 60 cm
  and 60 degrees it is found at once. Beyond, the scan can fit well at the rim
  of that search and yet be wrong: then the position is trusted no longer
  until the search of the whole map has found the robot;
- in front of an open cupboard, which was closed during the mapping run, only
  half of the scan fits. Then what lies behind the edge of the map does not
  count (OccupancyIndex.on_known_ground). If all around looks different while the
  robot stands, two scans tell whether somebody has moved it.

It publishes ``/homemy/localization/ready`` (std_msgs/Bool, 5 Hz) only while
navigating, with AMCL confident and the scan agreeing with the map
(localization_core.ReadinessGuard). It commands no motion.
"""

from __future__ import annotations

import json
import math
import os
import signal
import time
from array import array
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Callable, Deque, Optional, Tuple

import numpy as np
import rclpy
from geometry_msgs.msg import PolygonStamped, PoseStamped, PoseWithCovarianceStamped
from lifecycle_msgs.msg import State, Transition
from lifecycle_msgs.srv import ChangeState, GetState
from map_msgs.msg import OccupancyGridUpdate
from nav2_msgs.srv import ClearCostmapAroundRobot, ClearEntireCostmap, LoadMap
from nav_msgs.msg import OccupancyGrid, Odometry
from rcl_interfaces.srv import GetParameters
from rclpy.clock import Clock, ClockType
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from slam_toolbox.srv import Pause, Reset
from std_msgs.msg import Bool, Header, String
from std_msgs.msg import Empty as EmptyMessage
from std_srvs.srv import Empty
from tf2_ros import Buffer, TransformException, TransformListener

from homemy_motion_gate.real_way import RealWay
from homemy_navigation.global_scan_matcher import MapScorer, SearchResult, search_around, search_global_pose, transform_points
from homemy_navigation.gone import Gone
from homemy_navigation.relocalization_core import STATE_SEARCHING, SearchConfig, SearchPlanner
from homemy_navigation.scan_pair import after_step, been_moved, step_between
from homemy_navigation.localization_core import (
    MODE_IDLE,
    MODE_MAPPING,
    MODE_NAVIGATION,
    MODE_SLAM_HOLD,
    VOUCHES_M,
    Anchor,
    Around,
    Check,
    Moment,
    OccupancyIndex,
    StaleObstacles,
    ReadinessConfig,
    ReadinessGuard,
    TrustedWay,
    SavedMapRef,
    Slipped,
    desired_mode,
    load_last_pose,
    save_last_pose,
    sigmas_from_covariance,
    step_from,
    yaw_from_quaternion,
)

LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
SETTLED = {State.PRIMARY_STATE_UNCONFIGURED, State.PRIMARY_STATE_INACTIVE, State.PRIMARY_STATE_ACTIVE, State.PRIMARY_STATE_FINALIZED}
# Of the scans that the robot remembers, the one from so long before the drive reported that it had lost its motors: it notices that
# after 0.4 s at most, and until then the robot rolled on uncounted.
UNNOTICED_S = 0.6
# At the rim the scan has to fit better by so much than where the robot was thought to be. For robots at rest no place was ever better
# by more than 0.001, for those pushed by 30 cm it was 0.03 to 0.25 (105 scans each, simulation, 2026-12-24).
NEARBY = dict(reach_m=0.10, reach_deg=8.0)
BESIDE = dict(reach_m=0.20, reach_deg=10.0)         # around where two scans say that the robot was moved to
BETTER_ELSEWHERE = 0.01
# So much better the scan has to fit where the wheels say than where AMCL says. The right one of two poses was better by 0.08 in 99 of
# 100 cases (MapScorer.better_by).
BETTER_BY_WHEELS = 0.05
# So little may a match put right that rests on the known part of a hardly known room. With somebody in the picture the best one lay
# 47 cm away; within this it stayed below 10 cm at the door (320 random places, simulation, 2026-12-26). More heals in several steps.
A_LITTLE = 0.10, math.radians(6.0)
# So much of the scan at least fits the map where the robot really stands: never less than 0.59 in the homes of independent agents, however much
# had been moved there. At a wrong place half the scans reach less than 0.37 (calculated, 2026-12-29).
HARDLY_ANYTHING = 0.40
AROUND_M = 2.5                          # to each side of the robot: what stands there it sees from where it stands
SETTLES_S = 0.7                         # until a new position counts: AMCL dates its transforms 0.5 s ahead (transform_tolerance)
HINTED_S = 2.0                          # since the last word of the program of the L2: until then somebody notices when the wheels slip
# So often it looks whether the three programs still run as it has set them up: one that crashed comes back unconfigured.
LOOK_AFTER_S = 1.0


Pose = Tuple[float, float, float]


class StepFailed(Exception):
    pass


@dataclass
class Look:
    """The next scan at rest is to be matched with the map near there."""

    near: Pose
    asked_at: float
    where: str
    maybe_moved: bool = False                               # the motors had no power
    before: Optional[Tuple[LaserScan, Pose]] = None         # what the robot saw when it still had, and where it was
    unsure_m: Optional[float] = None                        # it certainly stands there; so far it had come since its scan last fitted well


class LocalizationManager(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("localization_manager", **node_options)
        declare = self.declare_parameter
        declare("maps_root", "~/.local/share/homemy/maps")
        declare("map_name", "wohnung")
        declare("last_pose_file", "~/.local/share/homemy/localization/last_pose.json")
        declare("new_map_topic", "/homemy/mapping_mode/new_map")        # not when somebody only drives by hand
        declare("map_status_topic", "/homemy/map_manager/status_json")
        declare("scan_topic", "/scan_masked")
        declare("map_topic", "/map")
        declare("amcl_pose_topic", "/amcl_pose")
        declare("initial_pose_topic", "/initialpose")
        declare("ready_topic", "/homemy/localization/ready")
        declare("status_topic", "/homemy/localization/status_json")
        declare("slam_node", "/slam_toolbox")
        declare("map_server_node", "/map_server")
        declare("amcl_node", "/amcl")
        declare("clear_costmap_services", ["/global_costmap/clear_entirely_global_costmap",
                                           "/local_costmap/clear_entirely_local_costmap"])
        declare("clear_around_service", "/global_costmap/clear_around_global_costmap")      # instead of the first of them, if it only looks again
        declare("map_frame", "map")
        declare("odom_frame", "odom")
        declare("base_frame", "base_link")
        declare("mapping_active_timeout_s", 2.0)
        declare("agreement_radius_m", 0.15)
        declare("check_period_s", 0.5)
        declare("handover_sigma_xy_m", 0.10)
        declare("handover_sigma_yaw_deg", 5.0)
        # A switched-off robot does not move; the stored pose is therefore
        # taken as precise. If someone moved it, the scan check rejects it.
        declare("stored_sigma_xy_m", 0.15)
        declare("stored_sigma_yaw_deg", 8.0)
        declare("save_pose_period_s", 2.0)
        declare("service_timeout_s", 5.0)
        # While standing, AMCL only updates when asked. After an initial pose
        # it is asked repeatedly, so that the scan confirms or rejects it.
        declare("nomotion_updates", 30)
        declare("nomotion_period_s", 0.5)
        # Global search (relocalization_core.SearchConfig).
        declare("wheels_spin_topic", "/homemy/door_path/wheels_spin_since")
        declare("look_again_topic", "/homemy/localization/look_again")
        declare("spin_sigma_xy_m", 0.05)
        declare("spin_sigma_yaw_deg", 2.0)
        declare("wheels_sigma_xy_m", 0.02)                   # where the wheels say, against the drift of AMCL: the narrower, the longer it holds
        declare("wheels_sigma_yaw_deg", 1.0)
        declare("footing_topic", "/l2/footing")              # how far the robot has really come. Silent without the L2
        declare("footing_frame", "base_footprint")           # and of which frame that speaks
        declare("odom_topic", "/odom")
        declare("drive_state_topic", "/homemy/drivebase/state_json")
        declare("search_start_after_s", 5.0)
        declare("search_minimum_scan_points", 200)
        declare("nearby_minimum_endpoint_ratio", 0.85)      # for a match near where the robot stands; there is no next place to lead
        declare("nearby_minimum_endpoint_ratio_on_known_ground", 0.82)
        declare("search_pause_after_failure_s", 10.0)
        declare("search_sigma_xy_m", 0.15)
        declare("search_sigma_yaw_deg", 5.0)
        declare("search_max_range_m", 12.0)
        declare("standstill_linear_mps", 0.01)
        declare("standstill_angular_rps", 0.02)
        declare("standstill_time_s", 1.0)

        def value(name):
            return self.get_parameter(name).value

        self.maps_root = os.path.expanduser(str(value("maps_root")))
        self.map_name = str(value("map_name"))
        self.last_pose_file = os.path.expanduser(str(value("last_pose_file")))
        self.map_frame = str(value("map_frame"))
        self.odom_frame = str(value("odom_frame"))
        self.base_frame, self.footing_frame = str(value("base_frame")), str(value("footing_frame"))
        self.mapping_timeout_s = float(value("mapping_active_timeout_s"))
        self.agreement_radius_m = float(value("agreement_radius_m"))
        self.check_period_s = float(value("check_period_s"))
        self.handover_sigma = (float(value("handover_sigma_xy_m")), float(value("handover_sigma_yaw_deg")))
        self.stored_sigma = (float(value("stored_sigma_xy_m")), float(value("stored_sigma_yaw_deg")))
        self.spin_sigma = (float(value("spin_sigma_xy_m")), float(value("spin_sigma_yaw_deg")))
        self.wheels_sigma = (float(value("wheels_sigma_xy_m")), float(value("wheels_sigma_yaw_deg")))
        self.trusted = TrustedWay()
        self.look: Optional[Look] = None
        self.heard_drive = False
        self.moved = False          # somebody has moved the robot: the position is wrong, even where it looks right
        self.motors_on_since = "unheard"        # as the drive reports it, None: it has noticed nothing since its own start
        self.wheels_count, self.uncounted = False, False    # whether the motors hold the wheels and count their turns now, and whether
        #                                                     the robot may have moved while they did not
        self.scans: Deque[Tuple[float, LaserScan]] = deque()        # of the last second in which they did
        self.before: Optional[Tuple[LaserScan, Pose]] = None        # the last one, and where that was
        self.rest: Optional[Tuple[LaserScan, Pose]] = None          # the first one since the robot stands, if it was sure where
        self.anchor = Anchor()
        self.way, self.slipped = RealWay(), Slipped()
        self.slip_check: Optional[tuple] = None         # (future, of these two moments the scans are compared)
        self.recent: Deque[LaserScan] = deque(maxlen=80)            # of the last seconds
        self.hinted_at = self.way_told_at = -math.inf
        self.gone: Optional[Gone] = None                # what the map still shows and is not there any more
        self.gone_looked_at, self.gone_told_at, self.gone_logged, self.turning = 0.0, 0.0, 0, 0.0
        self.save_pose_period_s = float(value("save_pose_period_s"))
        self.service_timeout_s = float(value("service_timeout_s"))
        self.nomotion_updates = int(value("nomotion_updates"))
        self.nomotion_period_s = float(value("nomotion_period_s"))
        self.nomotion_left = 0
        self.nomotion_at = 0.0
        self.planner = SearchPlanner(SearchConfig(
            start_after_s=float(value("search_start_after_s")),
            minimum_scan_points=int(value("search_minimum_scan_points")),
            pause_after_failure_s=float(value("search_pause_after_failure_s")),
        ))
        self.nearby_ratio = float(value("nearby_minimum_endpoint_ratio"))
        self.nearby_known_ratio = float(value("nearby_minimum_endpoint_ratio_on_known_ground"))
        self.search_sigma = (float(value("search_sigma_xy_m")), float(value("search_sigma_yaw_deg")))
        self.search_max_range_m = float(value("search_max_range_m"))
        self.standstill = (float(value("standstill_linear_mps")), float(value("standstill_angular_rps")),
                           float(value("standstill_time_s")))
        self.search_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="search")
        self.search_future: Optional[Future] = None
        self.around, self.around_future = Around(), None
        self.around_seen: Optional[tuple] = None                # what it searches with, and where the robot took itself to be
        self.search_scan_stamp: Optional[Tuple[int, int]] = None
        self.scorer: Optional[MapScorer] = None
        self.scorer_map: Optional[OccupancyGrid] = None
        self.latest_scan: Optional[LaserScan] = None
        self.latest_scan_at: Optional[float] = None
        self.odom_at: Optional[float] = None
        self.moving_at: Optional[float] = None
        self.not_trusted_since: Optional[float] = None
        self.searches_done = 0
        self.guard = ReadinessGuard(ReadinessConfig())

        slam = str(value("slam_node")).rstrip("/")
        self.lifecycle_clients = {}
        for key, name in (("slam", slam), ("map_server", str(value("map_server_node")).rstrip("/")),
                          ("amcl", str(value("amcl_node")).rstrip("/"))):
            self.lifecycle_clients[key] = (
                self.create_client(GetState, f"{name}/get_state"),
                self.create_client(ChangeState, f"{name}/change_state"),
            )
        self.slam_reset = self.create_client(Reset, f"{slam}/reset")
        self.slam_pause = self.create_client(Pause, f"{slam}/pause_new_measurements")
        self.slam_params = self.create_client(GetParameters, f"{slam}/get_parameters")
        self.load_map_client = self.create_client(LoadMap, f"{str(value('map_server_node')).rstrip('/')}/load_map")
        self.nomotion_client = self.create_client(
            Empty, f"{str(value('amcl_node')).rstrip('/')}/request_nomotion_update")
        self.clear_clients = [self.create_client(ClearEntireCostmap, str(name)) for name in value("clear_costmap_services")]
        self.clear_around = self.create_client(ClearCostmapAroundRobot, str(value("clear_around_service")))
        self.looked_again: Optional[Tuple[float, Pose, int]] = None     # when and where there was no way, and how often in a row
        self.clearing = []
        self.obstacles = StaleObstacles()

        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

        # Unknown until the first switch has run, so that start-up always
        # brings the three lifecycle nodes into a defined state.
        self.mode = "unknown"
        self.target: Optional[str] = None
        self.steps: Deque[Callable[[], Optional[rclpy.task.Future]]] = deque()
        self.pending: Optional[Tuple[rclpy.task.Future, Callable]] = None
        self.pending_since = 0.0
        self.last_error: Optional[str] = None
        self.retry_after = 0.0
        self.asked: Optional[dict] = None       # what the programs in use are asked now: in which state are you?
        self.asked_at = 0.0
        self.slam_lost = False                  # slam_toolbox crashed with a map that nobody has saved yet
        self.mapping_active: Optional[bool] = None
        self.mapping_active_at: Optional[float] = None
        self.new_run = False
        self.live_fingerprint: Optional[str] = None
        self.saved: Optional[SavedMapRef] = None
        self.saved_scanned_at = -math.inf
        self.loaded: Optional[SavedMapRef] = None
        self.initial_pose_source: Optional[str] = None
        self.initial_pose_sent_at: Optional[float] = None
        self.amcl_cov: Optional[Tuple[float, float, float]] = None  # time, sigma_xy, sigma_yaw
        self.latest_map: Optional[OccupancyGrid] = None
        self.index: Optional[OccupancyIndex] = None
        self.index_frame: Optional[str] = None
        self.last_check_at = 0.0
        self.last_pose_saved_at = 0.0
        self.last_status = None
        self.last_status_at = 0.0

        self.initial_pose_pub = self.create_publisher(PoseWithCovarianceStamped, str(value("initial_pose_topic")), 10)
        self.ready_pub = self.create_publisher(Bool, str(value("ready_topic")), 10)
        self.moved_pub = self.create_publisher(Header, "/homemy/localization/moved", 10)
        self.map_lost_pub = self.create_publisher(EmptyMessage, "/homemy/localization/map_lost", 10)
        self.way_pub = self.create_publisher(PoseStamped, "/homemy/localization/real_way", 5)
        self.updates_pub = self.create_publisher(OccupancyGridUpdate, str(value("map_topic")) + "_updates", 1)
        self.status_pub = self.create_publisher(String, str(value("status_topic")), LATCHED)
        self.create_subscription(Bool, str(value("new_map_topic")), self._on_mapping_active, LATCHED)
        self.create_subscription(String, str(value("map_status_topic")), self._on_map_status, LATCHED)
        self.create_subscription(OccupancyGrid, str(value("map_topic")), self._on_map, LATCHED)
        self.shut: list = []                            # lines across narrow places that door_path leaves alone in this drive
        self.create_subscription(PolygonStamped, "/homemy/door_path/shut", self._on_shut, LATCHED)
        self.create_subscription(PoseWithCovarianceStamped, str(value("amcl_pose_topic")), self._on_amcl_pose, 10)
        self.create_subscription(LaserScan, str(value("scan_topic")), self._on_scan, qos_profile_sensor_data)
        self.create_subscription(Odometry, str(value("odom_topic")), self._on_odom, 10)
        self.create_subscription(PoseStamped, str(value("footing_topic")), self._on_footing, 5)
        self.create_subscription(Header, str(value("wheels_spin_topic")), self._on_wheels_spin, 10)
        self.create_subscription(String, str(value("look_again_topic")), self._on_look_again, 10)
        self.create_subscription(String, str(value("drive_state_topic")), self._on_drive, 10)
        self.create_timer(0.2, self._tick, clock=Clock(clock_type=ClockType.STEADY_TIME))

    # ------------------------------------------------------------ inputs

    def _on_mapping_active(self, message: Bool) -> None:
        active = bool(message.data)
        if active and self.mapping_active is False:
            self.new_run = True
        self.mapping_active = active
        self.mapping_active_at = time.monotonic()

    def _on_map_status(self, message: String) -> None:
        try:
            status = json.loads(message.data)
            summary = (status.get("map") or {}).get("summary") or {}
            fingerprint = summary.get("fingerprint")
            self.live_fingerprint = fingerprint if isinstance(fingerprint, str) else None
            last = (status.get("storage") or {}).get("last_saved")
            if isinstance(last, dict) and isinstance(last.get("fingerprint"), str) and isinstance(last.get("path"), str):
                if last.get("name") in (None, self.map_name):
                    self.saved = SavedMapRef(last["fingerprint"], os.path.join(last["path"], "map.yaml"),
                                             str(last.get("version", "")))
        except (ValueError, AttributeError, TypeError):
            pass

    def _on_map(self, message: OccupancyGrid) -> None:
        # Kept always; the index for the check is built when navigation uses it.
        self.latest_map = message
        self.index, self.gone, self.gone_logged = None, None, 0

    def _ensure_index(self) -> Optional[OccupancyIndex]:
        if self.index is None and self.latest_map is not None:
            info = self.latest_map.info
            try:
                self.index = OccupancyIndex(self.latest_map.data, info.width, info.height, info.resolution,
                                            (info.origin.position.x, info.origin.position.y), self.agreement_radius_m)
                self.gone = Gone(self.latest_map.data, info.width, info.height, info.resolution, (info.origin.position.x, info.origin.position.y))
                self.index_frame = self.latest_map.header.frame_id or self.map_frame
                self.gone.close(self.shut)
            except ValueError as error:
                self.get_logger().error(f"Map unusable for the localization check: {error}")
                self.latest_map = None
        return self.index

    def _on_amcl_pose(self, message: PoseWithCovarianceStamped) -> None:
        sigma_xy, sigma_yaw = sigmas_from_covariance(message.pose.covariance)
        self.amcl_cov = (time.monotonic(), sigma_xy, sigma_yaw)

    def _on_odom(self, message: Odometry) -> None:
        now = time.monotonic()
        self.odom_at = now
        twist = message.twist.twist
        self.turning = twist.angular.z
        if (self.moving_at is None or abs(twist.linear.x) > self.standstill[0]
                or abs(twist.angular.z) > self.standstill[1]):
            self.moving_at = now

    def _on_wheels_spin(self, message: Header) -> None:
        """If two scans can tell how far the robot has really come, nobody has to stop and look for that (``_on_footing``)."""

        if time.monotonic() - self.hinted_at < HINTED_S and self.slipped.then is not None and not self.slipped.unproven:
            return
        before = self.trusted.at(message.stamp.sec + message.stamp.nanosec * 1e-9)
        if self.mode == MODE_NAVIGATION and self.target is None and before is not None:
            if self.look is not None and self.look.maybe_moved:
                self._tell_moved(None)
            sure = self.anchor.pose is not None and self.anchor.path_m <= VOUCHES_M
            self.look = Look(before, time.monotonic(), "where the wheels began to spin", unsure_m=self.anchor.path_m if sure else None)
            self.guard.reset("wheels_spun")
            self.anchor.forget()

    def _on_footing(self, message: PoseStamped) -> None:
        """The program of the L2 has laid this scan on an earlier one: there the robot really is, as seen from where its wheels began to count, whether
        they have slipped or not (``Slipped``)."""

        now, stamp, p, q = time.monotonic(), message.header.stamp, message.pose.position, message.pose.orientation
        self.hinted_at = now
        if self.mode != MODE_NAVIGATION or self.target is not None or not self.guard.ready or self.look is not None:
            self.slipped.forget()
            return
        if self.slip_check is not None and self.slip_check[0].done():
            (future, then, seen), self.slip_check = self.slip_check, None
            try:
                self.slipped.compared(then, seen, future.result())
            except Exception as error:  # noqa: BLE001 - any failure of the comparison is "nobody knows"
                self.get_logger().warning(f"Comparison of two scans failed: {error}")
        at, laser = rclpy.time.Time.from_msg(stamp), self._laser_in_base()
        scan = next((scan for scan in reversed(self.recent) if scan.header.stamp == stamp), None)
        wheels, axle = self._pose_at(self.odom_frame, self.base_frame, at), self._latest(self.footing_frame, self.base_frame)
        if None in (scan, wheels, axle, laser):
            return
        # It speaks of the middle of the robot, 9 cm behind the axle around which that turns.
        footing = after_step((p.x, p.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)), axle)
        answered = self.amcl_cov is not None and self.initial_pose_sent_at is not None and (
            self.amcl_cov[0] >= self.initial_pose_sent_at and now - self.initial_pose_sent_at > SETTLES_S)
        seen = Moment(now, partial(self._scan_points_in_laser_frame, scan), wheels, footing, self.way.really(wheels),
                      self._pose_at(self.map_frame, self.base_frame, at) if answered else None)
        then = self.slipped.look(seen)
        if then is not None and self.slip_check is None:
            near = step_from(then.wheels, wheels)
            self.slip_check = self.search_pool.submit(lambda: step_between(then.points(), seen.points(), near, **Slipped.REACH, **laser)), then, seen
        found = self.slipped.really(footing)
        if found is None:
            return
        really, there = found
        by = math.dist(self.way.really(wheels)[:2], really[:2])
        self.way.put_right(really, wheels)
        if by > 0.01:
            self._tell_way(now)
        if answered:
            self._goes_by_the_scans(there, wheels)

    def _goes_by_the_scans(self, there: Pose, wheels: Pose) -> None:
        """AMCL has believed the wheels, or drifts. The position is put right at once, and the robot does not stop for that.

        there: on the map, when its wheels told that. Not even if the scan fits the map better where AMCL is. A leaf stood half open that was wide open
        on the map: 77 % of the scan fitted where the robot was, and 88 % where it was not, 11 cm aside (home w6_3, whole software, 2026-12-30)."""

        odom, pose, laser = self._latest(self.odom_frame, self.base_frame), self._robot_pose(), self._laser_in_base()
        if odom is None or pose is None or laser is None:
            return
        there = after_step(there, step_from(wheels, odom))
        if math.dist(there[:2], pose[:2]) < 0.04 and abs(math.remainder(there[2] - pose[2], 2.0 * math.pi)) < 0.06:
            return
        fits = self._agreement(there, self._scan_points_in_laser_frame(self.latest_scan), laser)
        self.trusted = TrustedWay()                     # where it was in the meantime is wrong
        self._send_initial_pose(there, self.wheels_sigma, f"its scans: the wheels have slipped, AMCL is {100 * math.dist(there[:2], pose[:2]):.0f} cm away",
                                fits, goes_on=True)

    def _tell_way(self, now: float) -> None:
        """To those who remember places (``RealWay``), once a second, as long as somebody would notice that the wheels slip."""

        if now - self.hinted_at > HINTED_S:
            return
        try:
            transform = self.tf_buffer.lookup_transform(self.odom_frame, self.base_frame, rclpy.time.Time())
        except TransformException:
            return
        t, q, self.way_told_at = transform.transform.translation, transform.transform.rotation, now
        message = PoseStamped(header=transform.header)
        message.pose.position.x, message.pose.position.y, yaw = self.way.really((t.x, t.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)))
        message.pose.orientation.z, message.pose.orientation.w = math.sin(yaw / 2.0), math.cos(yaw / 2.0)
        self.way_pub.publish(message)

    def _on_drive(self, message: String) -> None:
        """Without power the motors neither hold the wheels nor count their turns. Somebody may push the robot then, and nothing reports
        it. When they have their power back, the drive tells it (contracts/ros/motion-gate.md). And a motor that no longer answers
        while it turns goes on turning, and nobody counts that."""

        try:
            state = json.loads(message.data)
            since, ready = state.get("motors_on_since"), state.get("ready")
        except (ValueError, AttributeError):
            return
        now = time.monotonic()
        if self.wheels_count and not ready:
            self.before = self._where_it_stood(now - UNNOTICED_S)
        self.wheels_count = bool(ready)
        if since is not None and self.motors_on_since not in ("unheard", since):
            self.uncounted = True
        if state.get("cannot_stop") is not None:
            self.uncounted = True
        if since is not None or self.motors_on_since == "unheard":
            self.motors_on_since = since
        if not ready:
            return
        if not self.heard_drive:                        # it has just started: who knows what happened before
            self.heard_drive = True
            self._tell_moved(None)
        if self.uncounted:
            pose = self._robot_pose() or self._pose_by_the_wheels()     # after 10 s without power tf2 knows no time any more that had both
            if self.mode == MODE_NAVIGATION and self.target is None and pose is not None:
                self.look = Look(pose, now, "where it stood", maybe_moved=True, before=self.before)
                self.obstacles.pose_set()
            else:
                self._tell_moved(None)
        self.uncounted, self.before = False, None           # else only the connection was gone: the motors held the wheels

    def _where_it_stood(self, latest: float) -> Optional[Tuple[LaserScan, Pose]]:
        """The last scan not later than that, and the robot's position then. None: it was not trusted, or there is no such scan."""

        scan = next((scan for at, scan in reversed(self.scans) if at <= latest), None)
        self.scans.clear()
        if scan is None or self.mode != MODE_NAVIGATION:
            return None
        stamp = scan.header.stamp
        pose = self._robot_pose(rclpy.time.Time.from_msg(stamp))
        if pose is None or self.trusted.at(stamp.sec + stamp.nanosec * 1e-9) is None:
            return None
        return scan, pose

    def _on_look_again(self, message: String) -> None:
        """The robot does not get on from where it stands. Is it there, and is what the costmaps remember still true?

        In 493 scans from a robot at rest the match was 1.6 cm off on average and 4.8 cm at worst, AMCL 2.3 and 15 cm; a
        door of 68 cm is closed on the costmap from about 6 cm on (simulation, 2026-12-24). The position stays trusted
        meanwhile: beside a kitchen unit that the map does not know, 79 % of the scan fit, enough to hold the trust but not
        to gain it anew, and the mission ended there.
        """

        pose = self._robot_pose()
        if self.mode == MODE_NAVIGATION and self.target is None and self.look is None and pose is not None:
            now, last, nth = time.monotonic(), self.looked_again, 0
            self.look = Look(pose, now, "where it stood")
            if message.data == "no way":
                # In between it goes back a little, or the few metres to the next door: with 30 cm and 30 s it doubted only at the fourth time.
                nth = 1 + last[2] if last is not None and now - last[0] < 60.0 and math.dist(last[1][:2], pose[:2]) < 1.0 else 1
                self.looked_again = now, pose, nth % 3
            if nth == 2 and self.gone is not None and self.gone.doubt_small():
                self.get_logger().info(f"No way: {int(self.gone.doubted.sum())} cells of the map, small things that nobody has seen lately, may be gone.")
                self._tell_gone(now, True)
            self.obstacles.pose_set(everywhere=nth == 3)        # somebody may have stood further away

    def _match_nearby(self, now: float) -> None:
        """As soon as the robot has come to rest and there is a scan from there."""

        look = self.look
        if look is None:
            return
        if self.mode != MODE_NAVIGATION or self.target is not None or now - look.asked_at > 5.0:
            self.look = None                            # the search of the whole map takes over
            if look.maybe_moved:
                self._tell_moved(None)
            return
        if self.moving_at is None or self.latest_scan_at is None or self.latest_scan_at < max(self.moving_at + 0.4, look.asked_at):
            return
        self.look = None
        laser, scorer = self._laser_in_base(), self._ensure_scorer()
        points = self._scan_points_in_laser_frame(self.latest_scan)
        moved = been_moved(look.before[0].ranges, self.latest_scan.ranges) if look.before else None
        if look.maybe_moved:
            self._tell_moved(moved)
        if laser is None or scorer is None or len(points) < self.planner.config.minimum_scan_points:
            return
        if moved:
            self._was_moved(look, points, laser, scorer)
            return
        found, matched = search_around(scorer, points, pose=look.near, **laser), 1.0
        if found.endpoint_within_0_15_m_ratio < self.nearby_ratio:
            # Beside something new, which is no evidence, or in a room that the map hardly knows. There 72 % of the scan fitted where the
            # robot really stood, and 3 degrees went uncorrected: the door of 68 cm was closed on the costmap for good (simulation,
            # 2026-12-26). What lies beyond the edge of the map says nothing; of the rest 85 to 90 % fitted at 384 halts.
            known = points[scorer.known(points, look.near, **laser)]
            if look.maybe_moved or len(known) < max(self.planner.config.minimum_scan_points, len(points) / 2):
                self._still_there(look, points, laser)
                return
            found = search_around(scorer, known, pose=look.near, **laser)
            away = math.dist((found.x_m, found.y_m), look.near[:2]), abs(math.remainder(found.yaw_rad - look.near[2], 2.0 * math.pi))
            if found.endpoint_within_0_15_m_ratio < self.nearby_known_ratio or away[0] > A_LITTLE[0] or away[1] > A_LITTLE[1]:
                self._still_there(look, points, laser)
                return
            matched = self._agreement((found.x_m, found.y_m, found.yaw_rad), points, laser)
        if not found.at_rim:
            self._send_initial_pose((found.x_m, found.y_m, found.yaw_rad), self.spin_sigma, "a match near " + look.where, matched)
        elif look.maybe_moved and moved is None and found.score > BETTER_ELSEWHERE + search_around(
                scorer, points, pose=look.near, **laser, **NEARBY).score:
            self._nobody_knows(look.where)

    def _still_there(self, look: Look, points: np.ndarray, laser: dict) -> None:
        """The wheels have spun on one place, and too much is new there to match the scan. While they spun the LiDAR saw the same picture, so
        the robot stands where it was. Without this it searched the whole map, found nothing that fits, and lost its order (home of an
        independent agent, whole software, 2026-12-29)."""

        if look.unsure_m is not None and (fits := self._agreement(look.near, points, laser)) > HARDLY_ANYTHING:
            self._send_initial_pose(look.near, self.spin_sigma, look.where, fits, look.unsure_m)

    def _tell_moved(self, moved: Optional[bool]) -> None:
        """To those who remember on which way the robot has come. False: it stands where it stood. None: nobody can say."""

        if moved is not False:
            self.moved_pub.publish(Header(stamp=self.get_clock().now().to_msg(), frame_id="moved" if moved else "unknown"))

    def _was_moved(self, look: Look, points: np.ndarray, laser: dict, scorer: MapScorer) -> None:
        """The two scans say so. How far they know as well, even where the map hardly knows the room."""

        step = step_between(self._scan_points_in_laser_frame(look.before[0]), points, **laser)
        if step is None:
            self._nobody_knows(look.where)
            return
        self.get_logger().info(f"The robot was moved by {100 * math.hypot(*step[:2]):.0f} cm and "
                               f"{math.degrees(step[2]):.0f} deg while its wheels were not counted.")
        there = after_step(look.before[1], step)
        found = search_around(scorer, points, pose=there, **laser, **BESIDE)        # the position before was not exact either
        if found.endpoint_within_0_15_m_ratio >= self.nearby_ratio and not found.at_rim:
            there = found.x_m, found.y_m, found.yaw_rad
        self._send_initial_pose(there, self.spin_sigma, "how far it was moved", self._agreement(there, points, laser))

    def _nobody_knows(self, where: str) -> None:
        self.moved = True                               # until the search of the whole map has found the robot
        self.guard.reset("moved")
        self.get_logger().warning("The robot is not " + where + ": somebody must have moved it.")

    def _agreement(self, pose: Pose, points: np.ndarray, laser: dict) -> float:
        """How much of the scan fits the map if the robot stands there."""

        index = self._ensure_index()
        if index is None:
            return 0.0
        points = transform_points(points, laser["laser_translation_x"], laser["laser_translation_y"], laser["laser_yaw_rad"])
        return index.agreement(transform_points(points, *pose))[0]

    def _standing_still(self, now: float) -> bool:
        if self.odom_at is None or self.moving_at is None or now - self.odom_at > 1.0:
            return False
        return now - self.moving_at >= self.standstill[2]

    def _on_scan(self, message: LaserScan) -> None:
        now = time.monotonic()
        self.latest_scan = message
        self.latest_scan_at = now
        self.recent.append(message)
        if self.wheels_count:
            self.scans.append((now, message))
            while now - self.scans[0][0] > 2 * UNNOTICED_S:
                self.scans.popleft()
        if self.mode != MODE_NAVIGATION or self.target is not None or self._ensure_index() is None:
            return
        if not self._standing_still(now):
            self.rest = None
        elif self.rest is None and self.guard.ready and (pose := self._robot_pose()) is not None:
            self.rest = message, pose
        if self.look is not None and not self.guard.ready:
            return                                      # after the wheels have spun: the match first
        if self.moved:
            return                                      # in a corridor the scan fits a metre further on as well
        if now - self.last_check_at < self.check_period_s:
            return
        self.last_check_at = now
        if self.amcl_cov is None or self.initial_pose_sent_at is None or self.amcl_cov[0] < self.initial_pose_sent_at:
            return
        try:
            transform = self.tf_buffer.lookup_transform(self.index_frame, message.header.frame_id, rclpy.time.Time())
        except TransformException:
            self.guard.reset("no_transform", expected=self.guard.expected)
            return
        t = transform.transform.translation
        q = transform.transform.rotation
        yaw = yaw_from_quaternion(q.x, q.y, q.z, q.w)
        ranges = np.asarray(message.ranges, dtype=float)
        angles = message.angle_min + np.arange(len(ranges)) * message.angle_increment + yaw
        valid = np.isfinite(ranges) & (ranges >= message.range_min) & (ranges <= message.range_max)
        points = np.stack((t.x + ranges[valid] * np.cos(angles[valid]), t.y + ranges[valid] * np.sin(angles[valid])), axis=1)
        _, sigma_xy, sigma_yaw = self.amcl_cov
        check = Check(now, *self.index.agreement(points), sigma_xy, sigma_yaw, self.index.on_known_ground(points))
        if (self.guard.looks_elsewhere(check) and self.look is None and self.rest is not None
                and been_moved(self.rest[0].ranges, message.ranges)):
            # By its wheels the robot stands, and all around it looks different: somebody has carried it away, or almost everything here is new.
            self.look, self.rest = Look(self.rest[1], now, "where it stood", maybe_moved=True, before=self.rest), None
            self.guard.reset("scan_disagrees", expected=True)
            return
        if self.look is None and self._drawn_away(check.agreement, message):
            return
        if self.guard.doubts(check):
            pose, odom = self._robot_pose(), self._way_by_the_wheels()
            if pose is not None and odom is not None and self.anchor.vouches(pose, odom):
                check = replace(check, vouched=True)
            elif (best_here := self._best_around(now, message)) is None:
                return                                  # the search is on; if it takes too long, the last check is too old (ReadinessConfig)
            else:
                check = replace(check, best_here=best_here)
        was_ready = self.guard.ready
        if was_ready and not self.guard.update(check):
            self.get_logger().warning(f"Position not trusted ({self.guard.reason}): {100 * check.agreement:.0f} % of the scan fit the map, on known "
                                      f"ground {100 * check.on_known_ground[0]:.0f} % of {100 * check.on_known_ground[1]:.0f} %; "
                                      f"sigma {100 * sigma_xy:.0f} cm, {sigma_yaw:.0f} deg.")
        elif not was_ready:
            self.guard.update(check)
        # While it turns the scan is smeared, and where hardly enough of it fits the position itself may be wrong.
        if self.guard.ready and abs(self.turning) < 0.10 and now - self.gone_looked_at > 0.9 and (
                check.agreement >= self.guard.config.acquire_agreement or self._exactly_here(now, message)):
            self.gone_looked_at = now
            if self.gone.look((t.x, t.y), message.angle_min + yaw, message.angle_increment, np.where(valid, ranges, np.nan)):
                self._tell_gone(now, True)

    def _exactly_here(self, now: float, scan: LaserScan) -> bool:
        """In a home that has been rearranged nowhere 80 % of the scan fit. So nothing that had gone was ever told to those who plan, and the old
        coffee table barred the way on the map: 13 of 14 orders failed there (home of an independent agent, whole software, 2026-12-29).
        There the search around the robot has to find it where it takes itself to be, to 5 cm and 2 degrees. That also is a sure place to
        count from (Anchor)."""

        if not self._best_around(now, scan):
            return False
        pose, odom = self._robot_pose(), self._way_by_the_wheels()
        if pose is None or odom is None or not self.around.exactly_here(now, odom):
            return False
        self.anchor.set(pose, odom)
        return True

    def _best_around(self, now: float, scan: LaserScan) -> Optional[bool]:
        """Does the scan fit nowhere around better than where the robot takes itself to be? None: the answer is still to come. The search takes
        0.2 s, and runs beside everything else."""

        if self.around_future is not None and self.around_future.done():
            (future, seen, thought), self.around_future = (self.around_future, *self.around_seen), None
            try:
                found = future.result()
                there = found.x_m, found.y_m, found.yaw_rad
                self.around.found(there, found.at_rim, tuple(self._agreement(where, *seen) for where in (thought, there)))
            except Exception as error:  # noqa: BLE001 - any failure of the search is "no"
                self.get_logger().warning(f"Search around the robot failed: {error}")
                self.around.found(None, True)
        pose, odom, laser, scorer = self._robot_pose(), self._way_by_the_wheels(), self._laser_in_base(), self._ensure_scorer()
        if pose is None or odom is None or laser is None or scorer is None:
            return False
        if self.around_future is None and self.around.wants(now, odom):
            self.around.ask(now, pose, odom)
            points = self._scan_points_in_laser_frame(scan)
            self.around_seen = (points, laser), pose
            self.around_future = self.search_pool.submit(search_around, scorer, points, pose=pose, **laser)
        there = self.around.put_right(now, odom)
        if there is not None and now - self.hinted_at < HINTED_S and not self.slipped.unproven and self.anchor.vouches(pose, odom):
            # It has not slipped since the scan fitted well. A leaf stood half open that was wide open on the map: the scan fitted better 11 cm aside,
            # and a robot that knew where it was took a door for closed (home w6_3, whole software, 2026-12-30).
            self.get_logger().info(f"The scan fits better {100 * math.dist(there[:2], pose[:2]):.0f} cm away, but its way says that the robot is here: "
                                   "something stands otherwise than on the map.", throttle_duration_sec=30.0)
            there = None
        if there is not None and self.look is None:
            # The wheels had slipped. What was trusted since then was wrong as well, and so is what they would vouch for.
            self.trusted = TrustedWay()
            fits = self._agreement(there, self._scan_points_in_laser_frame(scan), laser)
            self._send_initial_pose(there, self.spin_sigma, f"where the scan fits {100 * math.dist(there[:2], pose[:2]):.0f} cm away", fits)
            return None
        return self.around.best_here(now, odom)

    def _on_shut(self, message: PolygonStamped) -> None:
        """door_path leaves these narrow places alone, because another way leads there. Without any: all are open again."""

        points = [(p.x, p.y) for p in message.polygon.points]
        self.shut = list(zip(points[::2], points[1::2]))
        if self.gone is not None and self.gone.close(self.shut):
            self._tell_gone(time.monotonic(), True)

    def _tell_gone(self, now: float, changed: bool = False) -> None:
        """To the costmap and to door_path, and again every few seconds: who has just started knows only the saved map."""

        if self.gone is None or not changed and (now - self.gone_told_at < 5.0 or not self.gone.told):
            return
        self.gone_told_at, (column, row, cells) = now, self.gone.update()
        if (many := int(self.gone.gone.sum())) >= self.gone_logged + 10:
            self.gone_logged = many
            self.get_logger().info(f"{many} cells of the map show what is not there any more. Ways are planned without them.")
        message = OccupancyGridUpdate(x=column, y=row, width=cells.shape[1], height=cells.shape[0], data=array("b", cells.tobytes()))
        message.header.frame_id, message.header.stamp = self.index_frame, self.get_clock().now().to_msg()
        self.updates_pub.publish(message)

    def _drawn_away(self, agreement: float, scan: LaserScan) -> bool:
        """AMCL has left the way of the wheels, the scan fits better where they say, and the position has been put back there."""

        pose, odom = self._pose_by_the_wheels(), self._way_by_the_wheels()
        if pose is None or odom is None or self.uncounted or self.heard_drive and not self.wheels_count:
            self.anchor.forget()                        # nobody has counted
            return False
        sure, wheels = agreement >= self.guard.config.acquire_agreement, self.anchor.by_the_wheels(odom)
        differs = wheels is not None and self.anchor.differs(pose, wheels)
        if not sure and not differs:
            return False
        laser, scorer, points = self._laser_in_base(), self._ensure_scorer(), self._scan_points_in_laser_frame(scan)
        better = None
        if wheels is not None and laser is not None and scorer is not None:
            better = scorer.better_by(points, wheels, pose, **laser)
        if better is None or better <= 0.0:             # AMCL is right, or nobody can say
            if sure or better is not None:
                self.anchor.set(pose, odom)
        elif differs and better > BETTER_BY_WHEELS:
            self.get_logger().warning(f"AMCL has drifted {100 * math.dist(pose[:2], wheels[:2]):.0f} cm and "
                                      f"{math.degrees(math.remainder(pose[2] - wheels[2], 2.0 * math.pi)):.0f} deg from the way of the "
                                      "wheels, and the scan fits better there.")
            self._send_initial_pose(wheels, self.wheels_sigma, "its wheels", self._agreement(wheels, points, laser))
            return True
        # Else the place before stays the one to count from. AMCL drifted in steps of 2 cm, 80 % of the scan fitted after each of them, and
        # nobody noticed it when the last one always counted (simulation, 2026-12-27).
        return False

    # ------------------------------------------------------------ helpers

    def _mapping_wanted(self) -> bool:
        fresh = self.mapping_active_at is not None and time.monotonic() - self.mapping_active_at <= self.mapping_timeout_s
        return bool(fresh and self.mapping_active)

    def _newest_saved(self) -> Optional[SavedMapRef]:
        """The newest saved map version on disk, verified by the map store's own code."""

        try:
            from homemy_map_manager.map_core import MapRepository

            repository = MapRepository(Path(self.maps_root), default_name=self.map_name)
            records = repository.list_versions(name=self.map_name, limit=1)
        except Exception as error:  # noqa: BLE001 - storage problems mean "no saved map"
            self.get_logger().warning(f"Saved maps unreadable: {error}")
            return None
        if not records:
            return None
        record = records[0]
        return SavedMapRef(record.fingerprint, os.path.join(str(record.path), "map.yaml"), record.version)

    def _robot_pose(self, stamp: rclpy.time.Time = rclpy.time.Time()) -> Optional[Pose]:
        try:
            transform = self.tf_buffer.lookup_transform(self.map_frame, self.base_frame, stamp)
        except TransformException:
            return None
        t = transform.transform.translation
        q = transform.transform.rotation
        return t.x, t.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)

    def _pose_by_the_wheels(self) -> Optional[Pose]:
        """Where the robot is by the last word of AMCL and by its wheels since then. AMCL may be gone meanwhile."""

        last, since = self._latest(self.map_frame, self.odom_frame), self._latest(self.odom_frame, self.base_frame)
        return None if last is None or since is None else after_step(last, since)

    def _way_by_the_wheels(self) -> Optional[Pose]:
        """Where the robot has come by its wheels, without their slipping if somebody tells that (RealWay)."""

        odom = self._latest(self.odom_frame, self.base_frame)
        return None if odom is None else self.way.really(odom)

    def _latest(self, parent: str, child: str) -> Optional[Pose]:
        return self._pose_at(parent, child, rclpy.time.Time())

    def _pose_at(self, parent: str, child: str, stamp: rclpy.time.Time) -> Optional[Pose]:
        try:
            transform = self.tf_buffer.lookup_transform(parent, child, stamp).transform
        except TransformException:
            return None
        t, q = transform.translation, transform.rotation
        return t.x, t.y, yaw_from_quaternion(q.x, q.y, q.z, q.w)

    # ------------------------------------------------------------ global search

    def _scan_points_in_laser_frame(self, message: LaserScan) -> np.ndarray:
        ranges = np.asarray(message.ranges, dtype=float)
        angles = message.angle_min + np.arange(len(ranges)) * message.angle_increment
        limit = min(message.range_max, self.search_max_range_m)
        valid = np.isfinite(ranges) & (ranges >= max(message.range_min, 0.1)) & (ranges <= limit)
        return np.stack((ranges[valid] * np.cos(angles[valid]), ranges[valid] * np.sin(angles[valid])), axis=1)

    def _laser_in_base(self) -> Optional[dict]:
        """Where the LiDAR of the latest scan sits on the robot, as the searches want it."""

        if self.latest_scan is None:
            return None
        try:
            transform = self.tf_buffer.lookup_transform(self.base_frame, self.latest_scan.header.frame_id, rclpy.time.Time())
        except TransformException:
            return None
        t, q = transform.transform.translation, transform.transform.rotation
        return dict(laser_translation_x=float(t.x), laser_translation_y=float(t.y),
                    laser_yaw_rad=yaw_from_quaternion(q.x, q.y, q.z, q.w))

    def _ensure_scorer(self) -> Optional[MapScorer]:
        if self.latest_map is None:
            return None
        if self.scorer is None or self.scorer_map is not self.latest_map:
            info = self.latest_map.info
            q = info.origin.orientation
            try:
                grid = np.asarray(self.latest_map.data, dtype=np.int16).reshape(info.height, info.width)
                self.scorer = MapScorer(grid, info.resolution, info.origin.position.x, info.origin.position.y,
                                        yaw_from_quaternion(q.x, q.y, q.z, q.w))
                self.scorer_map = self.latest_map
            except ValueError as error:
                self.get_logger().error(f"Map unusable for the global search: {error}")
                self.scorer = None
                self.scorer_map = self.latest_map
        return self.scorer

    def _search_tick(self, now: float, ready: bool) -> None:
        """Start, or collect, a search of the whole map while the position is not trusted."""

        navigating = self.mode == MODE_NAVIGATION and self.target is None
        if not navigating or ready:
            self.not_trusted_since = None
            if self.planner.state != STATE_SEARCHING:
                self.planner.reset()
            if self.search_future is not None and self.search_future.done():
                self.search_future = None  # a late result for a situation that is over
            return
        if self.not_trusted_since is None:
            self.not_trusted_since = now

        if self.search_future is not None:
            if not self.search_future.done():
                return
            future, self.search_future = self.search_future, None
            self.searches_done += 1
            result: Optional[SearchResult] = None
            error: Optional[str] = None
            try:
                result = future.result()
            except Exception as exception:  # noqa: BLE001 - any failure of the search is "no result"
                error = f"search_failed: {exception}"
            found = self.planner.note_result(now, result, error, None if self.moved else self._robot_pose())
            if result is not None:
                best = result.best
                self.get_logger().info(
                    f"Global search: best x={best.x_m:.2f} y={best.y_m:.2f} yaw={math.degrees(best.yaw_rad):.0f} deg, "
                    f"score {best.score:.3f}, wall share {best.endpoint_within_0_15_m_ratio:.2f}, "
                    f"margin {result.score_ratio:.2f}; {self.planner.last_reason}.")
            else:
                self.get_logger().warning(f"Global search without result: {error}.")
            if found is not None:
                self._send_initial_pose((found.x_m, found.y_m, found.yaw_rad), self.search_sigma, "global_search",
                                        found.endpoint_within_0_15_m_ratio)
                self.not_trusted_since = now
            return

        scan = self.latest_scan
        if scan is None or self.latest_scan_at is None or now - self.latest_scan_at > 1.0:
            return
        stamp = (scan.header.stamp.sec, scan.header.stamp.nanosec)
        if stamp == self.search_scan_stamp:
            return  # every attempt needs a new scan
        scorer = self._ensure_scorer()
        if scorer is None:
            return
        laser = self._laser_in_base()
        if laser is None:
            return
        points = self._scan_points_in_laser_frame(scan)
        reference = self.not_trusted_since
        if self.initial_pose_sent_at is not None:
            reference = max(reference, self.initial_pose_sent_at)
        not_trusted_for = None if self.initial_pose_sent_at is None else now - reference
        if not self.planner.may_start(now, not_trusted_for, self._standing_still(now), len(points)):
            return
        self.planner.note_started()
        self.search_scan_stamp = stamp
        self.get_logger().info(f"Position not trusted; searching the whole map (attempt {self.planner.attempts}).")
        self.search_future = self.search_pool.submit(search_global_pose, scorer, points, **laser)

    # ------------------------------------------------------------ steps

    def _call(self, client, request, check: Callable[[object], bool], what: str) -> Callable:
        def step():
            if not client.service_is_ready():
                raise StepFailed(f"{what}: service not available")
            future = client.call_async(request)
            self.pending = (future, lambda response: check(response) or self._fail(what))
            self.pending_since = time.monotonic()
            return future
        return step

    def _fail(self, what: str) -> bool:
        raise StepFailed(what)

    def _ensure_state(self, key: str, active: bool) -> Callable:
        get_client, change_client = self.lifecycle_clients[key]

        def step():
            if not get_client.service_is_ready():
                raise StepFailed(f"{key}: lifecycle service not available")
            future = get_client.call_async(GetState.Request())

            def after(response):
                state = response.current_state.id
                if state not in SETTLED:            # else it could become active right after it was found not to be
                    raise StepFailed(f"{key}: still {response.current_state.label}")
                plan = []
                if active:
                    if state == State.PRIMARY_STATE_UNCONFIGURED:
                        plan = [Transition.TRANSITION_CONFIGURE, Transition.TRANSITION_ACTIVATE]
                    elif state == State.PRIMARY_STATE_INACTIVE:
                        plan = [Transition.TRANSITION_ACTIVATE]
                    elif state != State.PRIMARY_STATE_ACTIVE:
                        raise StepFailed(f"{key}: unexpected lifecycle state {response.current_state.label}")
                elif state == State.PRIMARY_STATE_ACTIVE:
                    plan = [Transition.TRANSITION_DEACTIVATE]
                for transition in reversed(plan):
                    request = ChangeState.Request()
                    request.transition.id = transition
                    self.steps.appendleft(self._call(change_client, request, lambda r: bool(r.success),
                                                     f"{key}: transition {transition} failed"))
                return True

            self.pending = (future, after)
            self.pending_since = time.monotonic()
            return future
        return step

    def _slam_paused(self, paused: bool) -> Callable:
        def step():
            if not self.slam_params.service_is_ready():
                raise StepFailed("slam_toolbox parameters not available")
            request = GetParameters.Request()
            request.names = ["paused_new_measurements"]
            future = self.slam_params.call_async(request)

            def after(response):
                if not response.values:
                    raise StepFailed("slam_toolbox pause state unknown")
                if bool(response.values[0].bool_value) != paused:
                    self.steps.appendleft(self._call(self.slam_pause, Pause.Request(), lambda r: True,
                                                     "slam_toolbox pause toggle failed"))
                return True

            self.pending = (future, after)
            self.pending_since = time.monotonic()
            return future
        return step

    def _slam_reset(self) -> Callable:
        request = Reset.Request()
        request.pause_new_measurements = False
        return self._call(self.slam_reset, request, lambda r: True, "slam_toolbox reset failed")

    def _load_map(self, ref: SavedMapRef) -> Callable:
        request = LoadMap.Request()
        request.map_url = ref.yaml_path
        return self._call(self.load_map_client, request,
                          lambda r: r.result == LoadMap.Response.RESULT_SUCCESS, f"map_server could not load {ref.yaml_path}")

    def _immediate(self, action: Callable[[], None]) -> Callable:
        def step():
            action()
            return None
        return step

    def _plan(self, target: str) -> None:
        steps = []
        if target == MODE_MAPPING:
            steps = [self._ensure_state("amcl", False), self._ensure_state("map_server", False),
                     self._ensure_state("slam", True)]
            if self.new_run:                    # until it is done: if a step fails, all of them begin anew
                steps += [self._slam_reset(), self._immediate(lambda: setattr(self, "new_run", False))]
            steps.append(self._slam_paused(False))
            self.slam_lost = False
        elif target == MODE_SLAM_HOLD and self.slam_lost:
            steps = []                          # an empty map of its own would replace what the map manager still has
        elif target in (MODE_SLAM_HOLD, MODE_IDLE):
            steps = [self._ensure_state("amcl", False), self._ensure_state("map_server", False),
                     self._ensure_state("slam", True), self._slam_paused(True)]
        elif target == MODE_NAVIGATION:
            ref = self.saved
            handover = self._robot_pose() if self.mode == MODE_SLAM_HOLD else None
            if self.slam_lost or self.mode == MODE_NAVIGATION and ref == self.loaded:       # see _look_after_programs
                handover = self._pose_by_the_wheels()
            steps = [self._ensure_state("slam", False), self._ensure_state("map_server", True),
                     self._load_map(ref), self._ensure_state("amcl", True),
                     self._immediate(lambda: self._set_loaded(ref, handover))]
        self.target = target
        self.steps = deque(steps)
        self.guard.reset("switching")
        self.initial_pose_source = None
        self.initial_pose_sent_at = None
        self.get_logger().info(f"Localization: {self.mode} -> {target}.")

    def _set_loaded(self, ref: SavedMapRef, handover: Optional[Tuple[float, float, float]]) -> None:
        self.loaded, self.slam_lost = ref, False
        source = "after_a_crash" if self.mode == MODE_NAVIGATION else "slam_handover"
        if handover is None and self.mode == "unknown":
            # This program itself has crashed, and AMCL has gone on: it knows better than the pose stored 2 s before.
            handover, source = self._robot_pose(), "amcl_went_on"
        if handover is not None:
            self._send_initial_pose(handover, self.handover_sigma, source)
            return
        stored = load_last_pose(self.last_pose_file, ref.fingerprint)
        if stored is not None:
            self._send_initial_pose(stored, self.stored_sigma, "stored")
        else:
            self.initial_pose_source = None
            self.initial_pose_sent_at = None
            self.get_logger().info("No pose known on the saved map; the whole map will be searched.")

    def _send_initial_pose(self, pose, sigmas, source: str, matched: float = 1.0, unsure_m: float = 0.0, goes_on: bool = False) -> None:
        """goes_on: the position was known all the time, and now it is known better. The robot need not stop until AMCL is sure again."""

        message = PoseWithCovarianceStamped()
        message.header.frame_id = self.map_frame
        message.header.stamp = self.get_clock().now().to_msg()
        message.pose.pose.position.x, message.pose.pose.position.y = float(pose[0]), float(pose[1])
        message.pose.pose.orientation.z = math.sin(pose[2] / 2.0)
        message.pose.pose.orientation.w = math.cos(pose[2] / 2.0)
        message.pose.covariance[0] = message.pose.covariance[7] = sigmas[0] ** 2
        message.pose.covariance[35] = math.radians(sigmas[1]) ** 2
        self.initial_pose_pub.publish(message)
        self.initial_pose_source = source
        self.initial_pose_sent_at = time.monotonic()
        self.nomotion_left = self.nomotion_updates
        if not goes_on:
            self.guard.reset("initial_pose_set", matched, expected=source not in ("stored", "global_search"))
        self.moved, self.rest = False, None
        self.around.forget()
        if not goes_on:
            self.slipped.forget()
        odom, thought = self._way_by_the_wheels(), self._robot_pose()
        if goes_on:
            if self.anchor.pose is not None and odom is not None:
                self.anchor.set((float(pose[0]), float(pose[1]), float(pose[2])), odom, self.anchor.path_m)
        elif source == "stored" or odom is None:
            self.anchor.forget()
        else:
            self.anchor.set((float(pose[0]), float(pose[1]), float(pose[2])), odom, unsure_m)
        # What it has seen from a place 10 cm beside this one lies in the wrong place.
        if not goes_on:
            self.obstacles.pose_set(source in ("stored", "global_search") or thought is None or math.dist(thought[:2], pose[:2]) > 0.10
                                    or abs(math.remainder(thought[2] - pose[2], 2.0 * math.pi)) > math.radians(3.0))
        self.get_logger().info(f"Initial pose from {source}: x={pose[0]:.2f} y={pose[1]:.2f} yaw={math.degrees(pose[2]):.1f} deg.")

    # ------------------------------------------------------------ main loop

    def _look_after_programs(self, now: float) -> None:
        """One of the programs that are in use now has crashed and come back: it is not active then, and nobody else sets it up. The
        robot stood still for good, because it did not know its position any more. Everything is set up as at the start."""

        if self.target is not None or self.mode == "unknown" or now < self.retry_after or self.slam_lost and self.mode == MODE_SLAM_HOLD:
            self.asked = None
        elif self.asked is None:
            if now - self.asked_at >= LOOK_AFTER_S:
                used = ("map_server", "amcl") if self.mode == MODE_NAVIGATION else ("slam",)
                self.asked_at, self.asked = now, {
                    key: self.lifecycle_clients[key][0].call_async(GetState.Request())
                    for key in used if self.lifecycle_clients[key][0].service_is_ready()}
        elif all(future.done() for future in self.asked.values()):
            states = {key: future.result() for key, future in self.asked.items()}
            self.asked = None
            crashed = [key for key, response in states.items() if response is not None and response.current_state.id in (
                State.PRIMARY_STATE_UNCONFIGURED, State.PRIMARY_STATE_INACTIVE)]
            if crashed == ["slam"] and self.mode in (MODE_MAPPING, MODE_SLAM_HOLD):
                # Its map is gone. The map manager still has the last picture of it, and that can be saved. The person must know: a map
                # that silently began anew would lack all rooms before. Who goes on mapping nevertheless gets a new one.
                self.get_logger().warning("slam_toolbox came back after a crash; its map ends here.")
                self.slam_lost, self.mode, self.retry_after = True, MODE_SLAM_HOLD, now + 1.0
                self.map_lost_pub.publish(EmptyMessage())
            elif crashed:
                self.get_logger().warning(f"{' and '.join(crashed)} came back after a crash and is set up again.")
                self._plan(self.mode)
        elif now - self.asked_at > self.service_timeout_s:
            self.asked = None                   # it crashed before it could answer

    def _tick(self) -> None:
        now = time.monotonic()
        if self.saved is None and now - self.saved_scanned_at > 10.0:
            self.saved_scanned_at = now
            self.saved = self._newest_saved()

        self._run_steps(now)
        if self.target is None and now >= self.retry_after:
            wanted = desired_mode(self._mapping_wanted(), self.mode, self.saved, self.live_fingerprint)
            needs_plan = wanted != self.mode or (wanted == MODE_MAPPING and self.new_run)
            if wanted == MODE_NAVIGATION and self.mode == MODE_NAVIGATION and self.saved != self.loaded:
                needs_plan = True
            if needs_plan:
                self._plan(wanted)
                self._run_steps(now)

        self._look_after_programs(now)
        self._match_nearby(now)
        if now - self.way_told_at >= 1.0:
            self._tell_way(now)
        if self.mode == MODE_NAVIGATION:
            self._tell_gone(now)
        ready = self.mode == MODE_NAVIGATION and self.target is None and self.guard.is_ready(now)
        if ready:
            present = [client for client in self.clear_clients if client.service_is_ready()]
            todo = self.obstacles.step(now, bool(present), all(future.done() for future in self.clearing))
            if todo == "call":
                near = not self.obstacles.everywhere and self.clear_around.service_is_ready()
                self.clearing = [client.call_async(ClearEntireCostmap.Request()) for client in present if not near or client is not self.clear_clients[0]]
                if near:
                    self.clearing.append(self.clear_around.call_async(ClearCostmapAroundRobot.Request(reset_distance=2.0 * AROUND_M)))
                self.get_logger().info(f"Position known: the costmaps forget what they saw before{f' within {AROUND_M} m' if near else ''}.")
            ready = todo == "fine"
        if (not ready and self.mode == MODE_NAVIGATION and self.target is None and self.nomotion_left > 0
                and now - self.nomotion_at >= self.nomotion_period_s and self.nomotion_client.service_is_ready()):
            self.nomotion_left -= 1
            self.nomotion_at = now
            self.nomotion_client.call_async(Empty.Request())
        self.ready_pub.publish(Bool(data=bool(ready)))
        self._search_tick(now, ready)
        pose = self._robot_pose() if ready and self.loaded is not None else None
        if pose is not None:
            self.trusted.add(self.get_clock().now().nanoseconds * 1e-9, pose)
        if pose is not None and now - self.last_pose_saved_at >= self.save_pose_period_s:
            try:
                save_last_pose(self.last_pose_file, self.loaded.fingerprint, pose, time.time())
                self.last_pose_saved_at = now
            except OSError as error:
                self.get_logger().warning(f"Last pose not stored: {error}")
        self._publish_status(now, ready)

    def _run_steps(self, now: float) -> None:
        try:
            while True:
                if self.pending is not None:
                    future, after = self.pending
                    if not future.done():
                        if now - self.pending_since > self.service_timeout_s:
                            raise StepFailed("service call timed out")
                        return
                    self.pending = None
                    response = future.result()
                    if response is None:
                        raise StepFailed("service call failed")
                    after(response)
                if not self.steps:
                    if self.target is not None:
                        self.mode = self.target
                        self.target = None
                        self.last_error = None
                        self.get_logger().info(f"Localization mode: {self.mode}.")
                    return
                step = self.steps.popleft()
                step()
        except StepFailed as error:
            self.last_error = str(error)
            self.get_logger().warning(f"Localization switch to {self.target} failed: {error}; retrying.")
            self.steps.clear()
            self.pending = None
            self.target = None
            self.retry_after = now + 2.0

    def _status_pose(self) -> Optional[dict]:
        pose = self._robot_pose()
        if pose is None:
            return None
        return {"x": round(pose[0], 2), "y": round(pose[1], 2), "yaw": round(pose[2], 2)}

    def destroy_node(self):
        self.search_pool.shutdown(wait=False, cancel_futures=True)
        return super().destroy_node()

    def _publish_status(self, now: float, ready: bool) -> None:
        last = self.guard.last
        status = {
            "schema_version": 1,
            "mode": self.mode,
            "switching_to": self.target,
            "last_error": self.last_error,
            "ready": ready,
            "reason": "ok" if ready else (self.target and "switching") or (
                "not_navigating" if self.mode != MODE_NAVIGATION else
                ("no_initial_pose" if self.initial_pose_sent_at is None else self.guard.reason)),
            "map": None if self.loaded is None else {"fingerprint": self.loaded.fingerprint, "version": self.loaded.version},
            "initial_pose_source": self.initial_pose_source,
            "pose": self._status_pose() if ready else None,
            "search": {
                "state": self.planner.state,
                "attempt": self.planner.attempts,
                "rounds_without_result": self.planner.rounds_failed,
                "last_reason": self.planner.last_reason,
                "searches_done": self.searches_done,
            },
            "agreement": None if last is None else round(last.agreement, 3),
            "on_known_ground": None if last is None else [round(share, 3) for share in last.on_known_ground],
            "sigma_xy_m": None if last is None or not math.isfinite(last.sigma_xy_m) else round(last.sigma_xy_m, 3),
            "sigma_yaw_deg": None if last is None or not math.isfinite(last.sigma_yaw_deg) else round(last.sigma_yaw_deg, 2),
        }
        if status != self.last_status or now - self.last_status_at >= 1.0:
            self.last_status = status
            self.last_status_at = now
            payload = dict(status, time=time.time())
            self.status_pub.publish(String(data=json.dumps(payload, allow_nan=False)))


def main(args=None) -> None:
    rclpy.init(args=args)
    node = LocalizationManager()
    try:
        rclpy.spin(node, EventsExecutor())
    except KeyboardInterrupt:
        pass
    finally:
        signal.alarm(10)            # not gone by then? Linux ends it, so that it starts anew (docs/decisions/2026-12-27-cheaper-waiting.md)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
