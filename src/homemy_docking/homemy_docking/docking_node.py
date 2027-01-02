"""ROS 2 node: docks at the charging station, leaves it, and decides when charging ends (contracts/hardware/charging-station.md).

It asks for speeds in front of the velocity smoother, as the Nav2 controller and the table approach do, and only while a goal runs. What the
robot may do is decided behind it: smoother, governor, collision monitor, stop latch, and motion gate.
"""

import json
import math
import os
import signal
import time
from pathlib import Path

import numpy as np
import rclpy
from builtin_interfaces.msg import Duration
from diagnostic_msgs.msg import DiagnosticStatus
from geometry_msgs.msg import PoseStamped, Twist
from nav2_msgs.action import DockRobot, UndockRobot
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.clock import Clock, ClockType
from rclpy.duration import Duration as Span
from rclpy.executors import ExternalShutdownException
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.task import Future
from rclpy.time import Time
from sensor_msgs.msg import BatteryState, LaserScan, PointCloud2
from std_msgs.msg import Bool, String
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformException, TransformListener

from .charging import Battery, Charging, ChargingLimits
from .docking import NO_SUPPLY, NOT_ARRIVED, NOT_VALID, Approach, DockingLimits, Leave, Now
from .module_link import NoModule, SerialModule
from .notch import NotchLimits, Watch, find, points_of
from .station import AXLE, DOCKED, ahead, seen_from, then

PERIOD = 0.05                   # s
NO_ORDER = 1.5                  # s without a word that an order is active; the motion gate waits as long
OLD = 0.5                       # s after which a position is too old to drive by
OTHERS = 3                      # commands of somebody else; one alone may still have been on its way
LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
NEWEST = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
AHEAD = (1.0, 0.0, math.pi)     # where the station is looked for if nobody knows better: right in front of the robot
STAYS = 30.0                    # s: whoever has touched the pad, and the robot has not moved since, does not want to drive it away
STANDS_BEFORE = 1.00            # m from the contact plane to the middle of the robot, where Nav2 shall bring it, with its face to the station
PLACE = (0.06, 0.95, 0.38)      # m in the frame of the station: from here to there and so far to both sides it turns round and goes back
LIES = 3                        # points of the L2 in there: something lies or stands in its way
NOTHING = {"command_stale", "mode_off"}     # reasons of the motion gate that only mean that nobody drives
LOOKS_S = 4.0                   # s that it looks for a station that it is to remember
MAP_S = 1.5                     # s at the start of a goal until the position of the map is known
# Answers of remember_station; the app shows them
REMEMBERED = "Die Ladestation ist gemerkt."
BUSY = "HomeMY dockt gerade an oder ab. Bitte danach noch einmal."
NO_MAP = "Es ist keine Karte geladen. Die Ladestation lässt sich nur auf einer Karte merken."
NOT_SEEN = "Vor HomeMY ist keine Ladestation zu sehen. Er muss rund einen Meter davor stehen und sie ansehen."
LOST = "HomeMY weiß gerade nicht sicher, wo er auf der Karte steht. Bitte gleich noch einmal."
NO_POWER = "Die Ladestation versorgt HomeMY nicht. Vielleicht ist sie ohne Strom, oder die Kontakte sind verschmutzt."
STATE_OF = {"looks for the station": 2, "waits for the station": 4, "feels for the contacts": 4, "lets the station switch off": 4, "presses the contacts": 4,
            "goes away to try again": 5, "goes away for more room": 5}   # of the feedback of DockRobot; everything else is 3
BACKWARDS = ("goes back to the contacts", "feels for the contacts", "presses the contacts")


def pose_of(t):
    """(x, y, turn) of a transform or a pose."""
    p, q = (t.translation, t.rotation) if hasattr(t, "translation") else (t.position, t.orientation)
    return p.x, p.y, 2 * math.atan2(q.z, q.w)


def write_pose(pose, message):
    message.pose.position.x, message.pose.position.y = float(pose[0]), float(pose[1])
    message.pose.orientation.z, message.pose.orientation.w = math.sin(pose[2] / 2), math.cos(pose[2] / 2)
    return message


class DockingNode(Node):
    def __init__(self, module=None, clock=time.monotonic, **kwargs):
        super().__init__("docking", **kwargs)
        self.clock = clock
        number = ParameterDescriptor(dynamic_typing=True)

        def value(name, default):
            got = self.declare_parameter(name, default, number if isinstance(default, float) else ParameterDescriptor()).value
            return float(got) if isinstance(default, float) else got

        def limits(kind):
            return kind(**{name: value(name, default) for name, default in vars(kind()).items()})

        self.limits, self.notch = limits(DockingLimits), limits(NotchLimits)
        self.charging = Charging(limits(ChargingLimits))
        self.odom, self.base = value("odom_frame", "odom"), value("base_frame", "base_footprint")
        self.late = value("scan_late_s", 0.06)
        self.file = Path(value("station_file", "") or Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "homemy/charging_station.json")
        self.known = self._read()                               # {"map": whose map, "pose": of the station there, "nearer": of the LiDAR}
        port = value("module_port", "")
        self.module = module or (SerialModule(port, self.get_logger().info) if port else NoModule())
        self.buffer, self.listener, self.hears_position, self.hears_way = None, None, False, []
        self.stamp, self.stamp_at, self.mount, self.last_scan = None, -math.inf, None, None
        self.goal, self.run, self.started, self.sent, self.others, self.told_at = None, None, 0.0, [], 0, -math.inf
        self.docked_at, self.docked = None, False               # where the robot stood in odom when it docked
        self.ordered_at, self.needs_order = -math.inf, bool(value("order_topic", "/homemy/mission/drive_active"))
        self.stays_on, self.fingerprint, self.trusted, self.switched_off = True, None, False, False
        self.looking, self.station_seen = None, False
        self.watch, self.free, self.free_at = None, None, -math.inf     # free: what the L2 says about the place in front of the station
        self.held, self.obstacle, self.latched, self.by_hand = "", False, False, False
        self.pmu, self.pmu_at, self.battery, self.estop, self.asked_pmu = {}, -math.inf, Battery(), None, -math.inf
        self.pulse_until, self.supplied_at, self.hand_at = -math.inf, -math.inf, -math.inf

        self.command_pub = self.create_publisher(Twist, "cmd_vel_nav_raw", 1)
        self.steers_pub = self.create_publisher(Bool, "dock_approach/steers", 5)
        self.station_pub = self.create_publisher(PoseStamped, "dock_approach/station", 5)
        self.behind_pub = self.create_publisher(Bool, "dock_approach/right_behind", 5)
        self.words_pub = self.create_publisher(String, "dock_approach/state", LATCHED)
        self.state_pub = self.create_publisher(String, "/homemy/charging/state_json", LATCHED)
        self.goal_pub = self.create_publisher(PoseStamped, "/homemy/charging/station_goal", LATCHED)
        self.words = None

        self.scan_topic, self.l2_topic = value("scan_topic", "scan_masked"), value("l2_topic", "/l2/standing_out")
        if self.needs_order:
            self.create_subscription(Bool, self.get_parameter("order_topic").value, self._on_order, 5)
        self.create_subscription(String, "/homemy/charging/settings_json", self._on_settings, LATCHED)
        self.create_subscription(String, "/homemy/localization/status_json", self._on_localization, LATCHED)
        self.create_subscription(String, "/homemy/motion_gate/status_json", self._on_gate, 10)
        self.create_subscription(String, "/stop_latch/state", self._on_latch, LATCHED)
        self.create_subscription(DiagnosticStatus, "/pmu/status", self._on_pmu, 5)
        self.create_subscription(BatteryState, "/pmu/battery", self._on_battery, 5)
        for topic in ("/homemy/cmd_vel/teleop", "/homemy/cmd_vel/app_pad"):
            self.create_subscription(Twist, topic, self._on_hand, 5)
        # It waits for a scan. In the group of everything else nothing else would be heard meanwhile, the scan neither
        self.create_service(Trigger, "/homemy/charging/remember_station", self._remember_station, callback_group=ReentrantCallbackGroup())
        self.enable, self.lock, self.shutdown = (self.create_client(Trigger, f"/pmu/{name}") for name in ("motion_enable", "motion_stop_planned", "shutdown"))

        self.steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.timer = self.create_timer(PERIOD, self._step, clock=self.steady)
        self.timer.cancel()                                     # it runs only as long as a goal does
        self.create_timer(0.2, self._stand, clock=self.steady)
        self.create_timer(1.0, self._charge, clock=self.steady)
        self.servers = [ActionServer(self, kind, name, None, goal_callback=self._may_start, handle_accepted_callback=self._start,
                                     cancel_callback=lambda _: CancelResponse.ACCEPT)
                        for kind, name in ((DockRobot, "dock_approach"), (UndockRobot, "dock_leave"))]
        self._tell_goal()
        self._say("idle")

    # ---- what it hears ---------------------------------------------------------------------------------------------

    def _listen(self, position, way=False):
        """Position and scan come many times per second. It hears them only while it needs them."""
        if position and not self.hears_position:
            self.buffer = Buffer(cache_time=Span(seconds=5.0))
            self.listener = TransformListener(self.buffer, self)
        elif not position and self.hears_position:
            self.listener.unregister()
            self.buffer = self.listener = None
        if way and not self.hears_way:
            self.hears_way = [self.create_subscription(LaserScan, self.scan_topic, self._on_scan, NEWEST),
                              self.create_subscription(Twist, "cmd_vel_nav_raw", self._on_steering, 50),
                              self.create_subscription(PointCloud2, self.l2_topic, self._on_l2, NEWEST)]      # silent without the L2
        elif not way:
            while self.hears_way:
                self.destroy_subscription(self.hears_way.pop())
            self.last_scan = None
        self.hears_position = position

    def _on_order(self, message):
        self.ordered_at = self.clock() if message.data else -math.inf

    def _on_settings(self, message):
        try:
            self.stays_on = json.loads(message.data).get("stay_on", True) is not False
        except (ValueError, AttributeError):
            self.stays_on = True

    def _on_localization(self, message):
        """Which map is loaded, and whether the position on it can be trusted (contracts/ros/localization.md)."""
        try:
            status = json.loads(message.data)
            mark = (status.get("map") or {}).get("fingerprint") if status.get("mode") == "navigation" else None
            self.trusted = bool(status.get("ready"))
        except (ValueError, AttributeError):
            return
        if mark != self.fingerprint:
            self.fingerprint = mark
            self._tell_goal()

    def _on_gate(self, message):
        try:
            status = json.loads(message.data)
            reasons = [] if status.get("open") else [r for r in status.get("reasons", []) if r not in NOTHING]
        except (ValueError, AttributeError):
            return
        self.obstacle = "obstacle" in reasons
        self.held = ", ".join(r for r in reasons if r != "obstacle")

    def _on_latch(self, message):
        self.latched = message.data.startswith("closed: ")      # of the L2: something is in the way, or it does not see

    def _on_pmu(self, message):
        self.pmu, self.pmu_at = {v.key: v.value for v in message.values}, self.clock()

    def _on_battery(self, message):
        percentage = None if math.isnan(message.percentage) else 100.0 * message.percentage
        self.battery = Battery(None if math.isnan(message.voltage) else float(message.voltage),
                               message.power_supply_status == BatteryState.POWER_SUPPLY_STATUS_CHARGING, percentage)

    def _on_hand(self, message):
        """Somebody drives by hand. Nobody calls /dock_leave then, and the contacts must not part under current."""
        if not (message.linear.x or message.angular.z):
            return
        self.hand_at = self.clock()
        if (self.docked or self.module.state.supplied) and not self.by_hand:
            self.by_hand = True
            self.get_logger().info("somebody drives the robot by hand: the station is switched off")

    def _on_steering(self, message):
        command = message.linear.x, message.angular.z
        self.others += command != (0.0, 0.0) and command not in self.sent

    def _on_scan(self, message):
        if not (isinstance(self.run, Approach) and self.run.touched is None and self.near or self.looking) or self.buffer is None:
            return
        message, self.last_scan = self.last_scan, message       # the one before: by now it is known where the robot was then
        if message is None:
            return
        if self.mount is None:
            try:
                self.mount = pose_of(self.buffer.lookup_transform(self.base, message.header.frame_id, Time()).transform)
            except TransformException:
                return
        taken = Time.from_msg(message.header.stamp) - Span(seconds=self.late)
        where = self._place(self.odom, self.base, taken)
        if where is None:
            return
        points = points_of(np.array(message.ranges, float), message.angle_min, message.angle_increment, self.mount)
        if self.looking:
            self._looked(points)
        if not isinstance(self.run, Approach):
            return
        last = self.run.place.pose
        self.watch = self.watch or Watch(self.notch, self.mount[:2])
        seen = self.watch.look(self.clock(), points, seen_from(where, self.near), last and seen_from(where, last))
        if seen:
            self.run.measured(then(where, seen.pose), self.clock())

    def _on_l2(self, message):
        """What only the L2 sees. Does anything lie where the robot will turn round and go back to the station? Lower than 16 cm nobody else sees it."""
        station = isinstance(self.run, Approach) and self.run.place.pose
        # If the wheels have not told yet where it was then, where it is now will do: 5 mm at most
        where = station and (self._place(self.odom, message.header.frame_id, Time.from_msg(message.header.stamp)) or self._place(self.odom, message.header.frame_id))
        if not where:
            return
        x0, y0, a = seen_from(station, where)
        p = np.frombuffer(bytes(message.data), np.uint8).reshape(-1, message.point_step)[:, :12].copy().view("<f4").reshape(-1, 3).astype(float)     # x, y, z come first
        x, y = x0 + math.cos(a) * p[:, 0] - math.sin(a) * p[:, 1], y0 + math.sin(a) * p[:, 0] + math.cos(a) * p[:, 1]
        self.free = bool(((x > PLACE[0]) & (x < PLACE[1]) & (np.abs(y) < PLACE[2])).sum() < LIES)
        self.free_at = self.clock()

    # ---- where things are ------------------------------------------------------------------------------------------

    def _place(self, frame, of, at=None):
        if self.buffer is None:
            return None
        try:
            return pose_of(self.buffer.lookup_transform(frame, of, at or Time()).transform)
        except TransformException:
            return None

    def _position(self):
        """The robot in odom now, None without a present position."""
        if self.buffer is None:
            return None
        try:
            found = self.buffer.lookup_transform(self.odom, self.base, Time())
        except TransformException:
            return None
        stamp = found.header.stamp.sec, found.header.stamp.nanosec
        if stamp != self.stamp:
            self.stamp, self.stamp_at = stamp, self.clock()
        return pose_of(found.transform) if self.clock() - self.stamp_at < OLD else None

    def _read(self):
        try:
            known = json.loads(self.file.read_text())
            if len(known["pose"]) == 3 and all(map(math.isfinite, [*known["pose"], known.get("nearer") or 0.0])):
                return known
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def _keep(self, station_on_map, nearer, forget=False):
        """None: as before. forget: what it knew about its LiDAR is wrong, the next time it feels for the contacts again."""
        before = self.known or {}
        pose = station_on_map or before.get("pose")
        if pose is None or station_on_map is None and nearer is None and not forget:
            return
        self.known = {"map": self.fingerprint if station_on_map else before.get("map"), "pose": [round(v, 4) for v in pose],
                      "nearer": None if forget else round(nearer, 4) if nearer is not None else before.get("nearer")}
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.file.with_suffix(".new")
            temporary.write_text(json.dumps(self.known))
            temporary.replace(self.file)
        except OSError as error:
            self.get_logger().error(f"the place of the station is not kept: {error}")
        self._tell_goal()

    def _on_the_map(self):
        """The station on the map that is loaded now, None if it was never seen there."""
        return tuple(self.known["pose"]) if self.known and self.fingerprint and self.known.get("map") == self.fingerprint else None

    def _tell_goal(self):
        message, station = PoseStamped(), self._on_the_map()
        if station:
            message.header.frame_id, message.header.stamp = "map", self.get_clock().now().to_msg()
            write_pose(then(station, (STANDS_BEFORE, 0.0, math.pi)), message)
        self.goal_pub.publish(message)

    # ---- goals -----------------------------------------------------------------------------------------------------

    def _ordered(self):
        return not self.needs_order or self.clock() - self.ordered_at < NO_ORDER

    def _may_start(self, _):
        return GoalResponse.ACCEPT if self.goal is None and self._ordered() else GoalResponse.REJECT

    def _start(self, goal):
        self.goal, self.started, self.sent, self.others, self.told_at = goal, self.clock(), [], 0, -math.inf
        self.estop, self.asked_pmu, self.near, self.watch, self.free_at = self.pmu.get("estop_seq"), -math.inf, None, None, -math.inf
        self._listen(True, way=True)
        self.timer.reset()
        if isinstance(goal.request, UndockRobot.Goal):
            self.run = Leave(self.limits, self.docked or self.module.state.supplied)
            return
        request = goal.request
        p = request.dock_pose.pose
        if request.use_dock_id or request.navigate_to_staging_pose:
            self.run = None
            self._end(NOT_VALID, "use_dock_id and navigate_to_staging_pose must be false")
            return
        if not all(map(math.isfinite, (p.position.x, p.position.y, p.orientation.z, p.orientation.w))):
            self._end(NOT_VALID, "dock_pose needs finite numbers")
            return
        self.run = Approach(self.limits, (self.known or {}).get("nearer"))
        self.switched_off = False

    def _expected(self):
        """Where in odom the station should be: as the goal says, as it is remembered, or right ahead. None: not known yet."""
        asked = self.goal.request.dock_pose
        if asked.header.frame_id:
            frame = self._place(self.odom, asked.header.frame_id)
            return frame and then(frame, pose_of(asked.pose))
        station, where = self._on_the_map(), self._position()
        on_odom = station and self._place(self.odom, "map")
        if station and on_odom is None and self.clock() - self.started < MAP_S:
            return None                                             # it has only just begun to listen
        if on_odom and where:
            expected = then(on_odom, station)
            if math.dist(seen_from(where, expected)[:2], AHEAD[:2]) < 1.5:
                return expected
        return where and then(where, AHEAD)

    def _end(self, code, why):
        """Ends the goal: 0, one of the error codes, or None if it was canceled."""
        self.timer.cancel()
        self.command_pub.publish(Twist())
        leaving = isinstance(self.goal.request, UndockRobot.Goal)
        self._say("stopped: canceled" if code is None else f"gave up: {why}" if code else why or "done")
        result = (UndockRobot if leaving else DockRobot).Result(success=code == 0, error_code=code or 0, error_msg=why)

        def finish(goal):
            (goal.canceled if code is None else goal.abort if code else goal.succeed)()
            return result

        goal, self.goal, self.run = self.goal, None, None
        self._listen(self._stays_near())
        self._wish()
        goal.execute(finish)

    def _step(self):
        self._wish()
        if self.goal is None:
            return
        now = self.clock()
        if self.goal.is_cancel_requested:
            self._end(None, "canceled")
        elif not self._ordered():
            self._end(NOT_ARRIVED, "the order has ended")
        elif self.others >= OTHERS:
            self._end(NOT_ARRIVED, "somebody else steers")
        elif isinstance(self.run, Approach):
            self._approach(now)
        else:
            self._leave(now)

    def _now(self, now):
        return Now(now, self._position(), self.module.state.supplied, self.held, self.obstacle or self.latched, self.free if now - self.free_at < 1.0 else None)

    def _approach(self, now):
        if self.near is None:
            self.near = self._expected()
            if self.near is None and now - self.started > 5.0:
                self._end(NOT_VALID if self.goal.request.dock_pose.header.frame_id else NOT_ARRIVED, "no position, or the frame of dock_pose is not known")
                return
        run, known = self.run, self._now(now)
        command = run.step(known)
        self._steer(command)
        if run.place.pose:
            self._tell_station(run.place.pose)
        if run.doing in BACKWARDS:
            self.behind_pub.publish(Bool(data=True))
        self._say(run.doing)
        if now - self.told_at >= 1.0:
            self.told_at, spent = now, now - self.started
            self.goal.publish_feedback(DockRobot.Feedback(state=STATE_OF.get(run.doing, 3), num_retries=run.tried - 1,
                                                          docking_time=Duration(sec=int(spent), nanosec=int(spent % 1 * 1e9))))
        if run.result is None:
            return
        if run.result.success and known.supplied:
            self._has_docked(known.base, run)
        elif run.result.code == NO_SUPPLY and run.known:
            self._keep(None, None, forget=True)
        self._end(run.result.code, run.result.text)

    def _has_docked(self, base, run):
        self.docked, self.docked_at, self.by_hand = True, base, False
        nearer = run.learned()
        if nearer is not None and abs(nearer) > 0.03:
            nearer = None                                       # no LiDAR errs so much: it was docked already, or has seen something else
        self._keep(self._from_here(DOCKED), nearer)
        # Without a charge current the PMU only sees the station once the drives have lost their power (pmu-battery.md)
        if self.pmu.get("motion_state") == "ENABLED":
            self._ask(self.lock, "the drives to be locked at the station")

    def _from_here(self, robot):
        """The station on the map, if the robot stands at `robot` in its frame. None without a map or a trusted position on it."""
        on_map = self._place("map", self.base) if self.fingerprint and self.trusted else None
        return on_map and then(on_map, seen_from(robot, (0.0, 0.0, 0.0)))

    def _leave(self, now):
        run = self.run
        known = self._now(now)
        command = run.step(known)
        if run.doing == "waits for the wheels" and "pmu_not_enabled" in self.held and now - self.asked_pmu > 3.0 and now - self.pmu_at < 2.0:
            # Only now the PMU can give them free. Not after an emergency stop: then the order has ended, and a person gives the next one
            if self.pmu.get("estop_seq") == self.estop:
                self.asked_pmu = now
                self._ask(self.enable, "the drives to be enabled")
        self._steer(command)
        if run.doing == "drives out":
            self.docked = False
        if self.docked_at and known.base:
            self._tell_station(then(self.docked_at, seen_from(DOCKED, (0.0, 0.0, 0.0))))
        self._say(run.doing)
        if run.result is None and 0 < self.goal.request.max_undocking_time < now - self.started:
            self._end(NOT_ARRIVED, "took longer than max_undocking_time")
        elif run.result:
            if run.result.success:
                self.docked, self.docked_at = False, None
            self._end(run.result.code, run.result.text)

    def _steer(self, command):
        message = Twist()
        message.linear.x, message.angular.z = float(command[0]), float(command[1])
        self.sent = [*self.sent[-40:], (message.linear.x, message.angular.z)]
        self.steers_pub.publish(Bool(data=True))
        self.command_pub.publish(message)

    def _tell_station(self, pose):
        message = PoseStamped()
        message.header.frame_id, message.header.stamp = self.odom, self.get_clock().now().to_msg()
        self.station_pub.publish(write_pose(pose, message))

    # ---- standing in the station -----------------------------------------------------------------------------------

    def _stays_near(self):
        return bool(self.docked or self.by_hand or self.looking or self.module.state.supplied)

    def _wish(self):
        """What the charge module is asked for at this moment."""
        now = self.clock()
        stop = self.run is not None and self.run.stop or self.by_hand or self.charging.stop or now < self.pulse_until
        # STOP never without HOLD: if the diode in front of the converter failed, its capacitor would hold the relay closed for seconds
        self.module.want(stop, stop or self.charging.hold)

    def _stand(self):
        supplied = self.module.state.supplied
        if self.run is None:
            self._wish()
            self._listen(self._stays_near(), way=bool(self.looking))
        if supplied and not self.docked and self.run is None and not self.by_hand:
            self.docked, self.docked_at = True, self._position()        # the program has started again, or somebody has pushed it in
        where = self._position()
        if self.docked and self.run is None:
            if self.docked_at is None:
                self.docked_at = where
            elif where and math.dist(ahead(where, AXLE)[:2], ahead(self.docked_at, AXLE)[:2]) > 0.02:
                self.docked, self.by_hand = False, True                 # the wheels turn, and nobody has called /dock_leave
            elif self.docked_at:
                self._tell_station(then(self.docked_at, seen_from(DOCKED, (0.0, 0.0, 0.0))))
        if self.by_hand and not supplied and where and self.docked_at:
            moved = math.dist(where[:2], self.docked_at[:2])
            if moved > 0.10:
                self.by_hand, self.docked_at = False, None              # far enough: the station may recognise it again next time
            elif moved < 0.02 and self.docked and self.clock() - self.hand_at > STAYS:
                self.by_hand = False                                    # somebody has touched the pad, and it has not moved: it may charge again

    def _charge(self):
        now, state = self.clock(), self.module.state
        battery = self.battery._replace(celsius=state.celsius)
        if state.supplied:
            self.supplied_at = now
            self.charging.step(now, battery, self.stays_on)
            if self.charging.anew:
                self.pulse_until = now + 0.7
        # The station checks itself every half hour and supplies nothing for a second then: that is no end. If HOLD does not help, it stays off
        elif now - self.supplied_at > 5.0 and not isinstance(self.run, Leave) and not (self.charging.stop and self.docked):
            self.charging.gone()
        problem = self.charging.problem
        if self.docked and not state.supplied and now - self.supplied_at > 10.0 and now > self.pulse_until + 10.0 and not self.charging.stop and not self.by_hand:
            problem = NO_POWER
        self.state_pub.publish(String(data=json.dumps({
            "docked": self.docked, "supplied": state.supplied, "charging": state.supplied and battery.charging, "held": state.hold,
            "percentage": battery.percentage, "voltage": battery.voltage, "battery_c": battery.celsius,
            "minutes_left": self.charging.minutes_left(battery) if state.supplied else None, "problem": problem})))
        if self.charging.may_switch_off and not self.switched_off and self.goal is None and now - self.ordered_at > 60.0 and now - self.pmu_at < 2.0:
            self.switched_off = True
            self._ask(self.shutdown, "the robot to be switched off while it charges, as set in the app")

    def _ask(self, client, what):
        if not client.service_is_ready():
            self.get_logger().error(f"nobody can be asked for {what}")
            return
        self.get_logger().info(f"asks for {what}")
        client.call_async(Trigger.Request()).add_done_callback(
            lambda done: done.result() and not done.result().success and self.get_logger().warning(f"{what}: {done.result().message}"))

    # ---- remembering the station -----------------------------------------------------------------------------------

    async def _remember_station(self, _, response):
        if self.goal or self.looking:
            response.success, response.message = False, BUSY
            return response
        if not self.fingerprint:
            response.success, response.message = False, NO_MAP
            return response
        if self.docked:
            station, seen = self._from_here(DOCKED), True
        else:
            self.looking = looking = Future()
            self.station_seen = False
            self._listen(True, way=True)
            timer = self.create_timer(LOOKS_S, lambda: looking.done() or looking.set_result(None), clock=self.steady)
            station, seen = await looking, self.station_seen
            self.looking = None
            self.destroy_timer(timer)
        response.success = station is not None
        response.message = REMEMBERED if station else LOST if seen else NOT_SEEN
        if station:
            self._keep(station, None)
        return response

    def _looked(self, points):
        """AMCL dates the map half a second ahead. Whoever has only just begun to listen knows his place on it only after that time."""
        seen = None if self.looking.done() else find(points, AHEAD, self.notch, self.mount[:2])
        self.station_seen |= seen is not None
        on_map = self._place("map", self.base) if seen and self.trusted else None
        if on_map:
            self.looking.set_result(then(on_map, seen.pose))

    def _say(self, words):
        if words != self.words:
            self.words = words
            self.get_logger().info(f"docking: {words}")
            self.words_pub.publish(String(data=words))

    def destroy_node(self):
        self.module.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = DockingNode()
    try:
        rclpy.spin(node, EventsExecutor())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        signal.alarm(10)                                            # a program that hangs while it ends is never started anew
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
