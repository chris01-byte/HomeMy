"""ROS 2 node: brings the robot to a table by its measured edge and away again (contracts/ros/table-approach.md).

It asks for speeds in front of the velocity smoother, as the Nav2 controller does, and only while a goal runs. What the
robot may do is decided behind it: smoother, governor, collision monitor, stop latch, and motion gate.
"""

import json
import math
import os
import tempfile
import time
from collections import deque
from pathlib import Path

import numpy as np
import rclpy
from builtin_interfaces.msg import Duration
from geometry_msgs.msg import Point32, PolygonStamped, PoseStamped, Twist
from nav2_msgs.action import DockRobot, UndockRobot
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import LaserScan, PointCloud2
from std_msgs.msg import Bool, Header, String
from tf2_ros import Buffer, TransformException, TransformListener

from .approach import IN_FRONT, ApproachLimits, TableApproach, arm_rule, heights, on_the_edge, rule_to_put_down
from .edge import EYE, EdgeFinder, EdgeLimits
from .edge_node import SURFACE, SURFACE_QOS
from .filter_node import measured_at, read_cloud, read_scan, seconds
from .frames import rotation_of
from .latch_node import BOOT_ID, keep
from .parameters import parameter
from .space import OLD, SpaceBeside

# dock_type: (the arm that shall reach the place, does it put down there what it holds)
ARMS = {"": (None, False), "rechts": ("rechts", False), "links": ("links", False),
        "rechts abstellen": ("rechts", True), "links abstellen": ("links", True)}
NOT_VALID, NO_EDGE, NOT_ARRIVED, OUT_OF_REACH = 902, 904, 905, 906      # of nav2_msgs/action/DockRobot; 906 there: it stands,
                                                    # but does not get what it came for
BLOCKED = 907                                       # its own: something stands in front of the edge, such as a chair
LOOKS, DRIVES, AGAIN = 2, 3, 5                      # its feedback
DOES = {"looks for the edge": LOOKS, "checks the place": LOOKS, "looks whether it stands at a table": LOOKS,
        "goes back to try again": AGAIN, "goes back": AGAIN}
PERIOD = 0.05                   # s
NO_ORDER = 1.5                  # s without a word that an order is active; the motion gate waits as long
NO_POSITION = 0.5               # s after which a position is too old to drive by
PATIENCE = 5.0                  # s for the frames to appear after the start of a goal
OTHERS = 3                      # commands of somebody else; one alone may still have been on its way
TOLD = 0.05                     # m to which the height of the surface is known that comes with a goal
MOVED = 0.01, math.radians(1.0)         # m and rad; when the robot has moved further, what it saw beside its place counts no more
ANEW = 20.0                     # s after which it looks through all of its way again while somebody asks for the room: some of it is too old then
WATCHED = 1.0                   # s without a scan of the base after which nobody sees any more who steps beside the robot
STAYED = 120.0, 0.05, math.radians(3.0)     # s, m, and rad since the last goal ended: so it has not been anywhere else since then
# s and m between two orders: it is the same object, and the arm did not get it from there. It has measured the place meanwhile. If it did
# get it and brings it back, the other side is as good.
SAME = 600.0, 0.30


def table_file():
    """Remembers the table over a crash of this program, but not over a reboot or a proper exit."""
    return Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()) / f"homemy_table_{os.getuid()}"


def rule_of_the_arm(node, rule, without):
    """None on a robot without the arm's package, such as most simulations, or with one that is too old for this rule."""
    try:
        return rule()
    except ImportError:
        node.get_logger().info(f"no roboterarm_planning here that knows {rule.__name__}: {without}")
    except Exception as error:                      # a broken arm package must not keep the robot from its tables
        node.get_logger().error(f"the arm's {rule.__name__} does not work: {error}")
    return None


class TableNode(Node):
    ORDER = "/homemy/mission/drive_active"

    def __init__(self, **kwargs):
        super().__init__("table_approach", **kwargs)

        def limits(kind):
            return kind(**{name: parameter(self, name, value) for name, value in vars(kind()).items() if value is not None})

        self.limits = limits(ApproachLimits)
        self.rule = rule_of_the_arm(self, arm_rule, "always the same distance from a table, and none above 0.79 m")
        self.rule_to_put_down = rule_of_the_arm(self, rule_to_put_down, "it does not drive anywhere to put something down")
        self.finder = EdgeFinder(limits(EdgeLimits), parameter(self, "clouds", 2), from_afar=True)
        self.odom, self.base = parameter(self, "odom_frame", "odom"), parameter(self, "base_frame", "base_footprint")
        self.goal, self.run, self.sent, self.others = None, None, deque(maxlen=40), 0
        self.unsure = False                         # an approach must first see whether it stands right at a table, and leave it
        self.ordered_at, self.order = -math.inf, parameter(self, "order_topic", self.ORDER)
        self.buffer, self.listening, self.position_stamp, self.position_at = None, [], None, -math.inf
        self.file, self.boot = Path(parameter(self, "table_file", "") or table_file()), BOOT_ID.read_text()
        self.table = self._remembered()             # the edge of the last table, None once the robot can turn again
        self.command_pub = self.create_publisher(Twist, "cmd_vel_nav_raw", 1)
        self.ahead_pub = self.create_publisher(Bool, "table_approach/right_ahead", 5)       # for the stop latch
        self.steers_pub = self.create_publisher(Bool, "table_approach/steers", 5)           # for the motion gate
        self.stands, self.beside, self.asked = None, None, []       # at a table: (where, m to its edge, SpaceBeside); what it sees there now
        self.seen, self.ended, self.recalls = SpaceBeside(), None, False        # on the last way to a table; (when, where) the last goal ended
        self.brought = None                         # (when, (x, y) of the object) it has arrived last
        self.looked_at = -math.inf                  # when it last looked through all of its way
        self.scan_topic, self.scanning = parameter(self, "scan_topic", "scan_masked"), None     # "": nobody watches who steps beside it
        self.mount, self.last_scan, self.people, self.scan_at = None, None, np.empty((0, 2)), -math.inf
        self.space_pub = self.create_publisher(PolygonStamped, "l2/table_space", 5)         # for the arm
        self.space_state_pub = self.create_publisher(String, "l2/table_space/state", 5)
        self.create_timer(0.5, self._tell_on_demand, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.surface_pub = self.create_publisher(PoseStamped, SURFACE, SURFACE_QOS)
        self._tell_the_surface(self.table)          # table_edge measures for the arm, and in a shelf it needs to know which board
        self.state_pub, self.state = self.create_publisher(
            String, "table_approach/state", QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)), None
        if self.order:                              # "": without orders, for trials
            self.create_subscription(Bool, self.order, self._on_order, 5)
        if moved := parameter(self, "moved_topic", "/homemy/localization/moved"):       # "": its wheels always count
            self.create_subscription(Header, moved, self._on_moved, 10)
        self.timer = self.create_timer(PERIOD, self._step, clock=Clock(clock_type=ClockType.STEADY_TIME), autostart=False)
        self.servers = [ActionServer(self, kind, name, None, goal_callback=self._may_start, handle_accepted_callback=self._start,
                                     cancel_callback=lambda _: CancelResponse.ACCEPT)
                        for kind, name in ((DockRobot, "table_approach"), (UndockRobot, "table_leave"))]
        self._say("idle, knows the table it stands at" if self.table else "idle")

    def _on_moved(self, _):
        """Somebody may have moved the robot while its wheels did not count: by them the table is still where it was.

        A goal that runs begins anew. Right at the table an approach turned to the place before it had looked for the edge,
        by up to 34 degrees with 10 cm of room, and failed (calculated drive, 2026-12-26). So it first looks whether it stands
        at a table, and goes back.
        """
        self.unsure = self.goal is not None
        self._anew()
        self.table = self.stands = self.ended = self.brought = None
        self._tell_the_surface(None)
        keep(self, self.file, None)
        if self.goal is None:
            self._watch(False)
            self._say("idle")

    # ---- goals -----------------------------------------------------------------------------------------------------

    def _on_order(self, msg):
        self.ordered_at = time.monotonic() if msg.data else -math.inf       # its end counts at once, silence later

    def _ordered(self):
        return not self.order or time.monotonic() - self.ordered_at <= NO_ORDER

    def _may_start(self, _):
        why = "another one is running" if self.goal else "" if self._ordered() else "no order is active"
        if why:
            self.get_logger().warning(f"goal refused: {why}")
        return GoalResponse.REJECT if why else GoalResponse.ACCEPT

    def _anew(self):
        self.run, self.began = None, time.monotonic()
        self.finder.forget()

    def _start(self, goal):
        self._anew()
        self.goal, self.others, self.started, self.unsure = goal, 0, self.began, False
        self.sent.clear()
        self.position_stamp, self.position_at = None, self.started      # the position may come after the frame of the place
        self._stop_telling()
        self.stands, self.told_at, self.buffer = None, -math.inf, Buffer()
        if not self.leaving:                        # when it has left, the arm still measures this one before it swings
            self._tell_the_surface(None)
        self.listening = [self.create_subscription(Twist, "cmd_vel_nav_raw", self._on_steering, 10),
                          self.create_subscription(PointCloud2, "l2/surroundings", self._on_cloud, 2)]
        self.listener = TransformListener(self.buffer, self)
        self._watch(True)
        self.timer.reset()

    @property
    def leaving(self):
        return isinstance(self.goal.request, UndockRobot.Goal)

    def _end(self, code, why):
        """Ends the goal: 0, one of the error codes, or None if it was canceled."""
        self.timer.cancel()
        self.command_pub.publish(Twist())
        self.listener.unregister()
        for subscription in self.listening:
            self.destroy_subscription(subscription)
        self.listening = []
        self._watch(self.stands is not None)
        self._remember()
        self.ended = time.monotonic(), self._position()
        if self.run and not self.leaving:
            self.seen = self.run.space
        if code:
            self._say(f"gave up: {why}")
        elif code is None:
            self._say("stopped: canceled")
        result = (UndockRobot if self.leaving else DockRobot).Result(success=code == 0, error_code=code or 0, error_msg=why)

        def finish(goal):                           # called by the action server; until then the goal counts as accepted
            (goal.canceled if code is None else goal.abort if code else goal.succeed)()
            return result

        goal, self.goal, self.run, self.buffer = self.goal, None, None, None
        goal.execute(finish)

    # ---- what it knows ---------------------------------------------------------------------------------------------

    def _on_cloud(self, msg):
        if self.run is None or self.run.state.startswith("goes back"):      # by the odometry alone
            return
        points, _ = read_cloud(msg)
        stamp, where = seconds(msg.header.stamp), self._place(msg.header.frame_id, Time.from_msg(msg.header.stamp))
        if where is None:
            self.run.no_edge = "no position"
            return
        self.run.space.on_way(points, where, time.monotonic())
        view, self.finder.measured = self.run.view(where), self.run.height
        self.run.on_edge(measured_at(msg.header), view, *self.finder.add(stamp, points, where, view))

    def _on_steering(self, msg):
        """Everything on the topic that steers, its own commands included. Zeros steer nobody: Nav2 sends one at its end."""
        command = msg.linear.x, msg.angular.z
        self.others += command != (0.0, 0.0) and command not in self.sent

    def _place(self, frame, at):
        """(x, y, yaw) of a frame in the odometry frame, None if unknown."""
        try:
            t = self.buffer.lookup_transform(self.odom, frame, at).transform
        except TransformException:
            return None
        return t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w)

    def _position(self):
        """(x, y, yaw) of the robot now, None without a present one."""
        try:
            found = self.buffer.lookup_transform(self.odom, self.base, Time())
        except TransformException:
            return None
        stamp = found.header.stamp.sec, found.header.stamp.nanosec
        if stamp != self.position_stamp:
            self.position_stamp, self.position_at = stamp, time.monotonic()
        if time.monotonic() - self.position_at > NO_POSITION:
            return None
        t = found.transform
        return t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w)

    def _remembered(self):
        try:
            known = json.loads(self.file.read_text())
            return tuple(known["edge"]) if known["boot"] == self.boot and len(known["edge"]) == 4 else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _remember(self):
        """The table at which the robot stands too close to turn. In a file, too: this program may crash."""
        where = self._position()
        if self.run is None or where is None:
            return
        # What it has left it has left, even if 10 cm more would have been better. It used to know that table still, and the
        # next order stood there for 3 minutes, because the way back was blocked (2026-12-26). And an edge to which it has not
        # driven is looked for anew: it was none, and the next order stood there for 3 minutes as well (homes of others, 2026-12-29).
        known = self.run.ahead is None and self.run.state != "is away" and self.run.too_close_to_turn(where)
        table = self.run.edge() if known else None
        if table != self.table:
            self.table = table
            keep(self, self.file, json.dumps({"boot": self.boot, "edge": table}) if table else None)

    def _tell_the_surface(self, table):
        """Where the robot stands at which surface, for everybody who measures there. None: at none that this program knows."""
        msg = PoseStamped()
        if table:
            msg.header.frame_id, msg.header.stamp = self.odom, self.get_clock().now().to_msg()
            place, turned = msg.pose.position, msg.pose.orientation
            (place.x, place.y), place.z = on_the_edge(*table), table[3]
            turned.z, turned.w = math.sin(table[0] / 2), math.cos(table[0] / 2)
        self.surface_pub.publish(msg)

    # ---- who comes -------------------------------------------------------------------------------------------------

    def _watch(self, on):
        """The small LiDAR in the base sees the legs of whoever steps beside the robot. It listens on the way to a table and there."""
        if on and self.scan_topic and not self.scanning:
            newest = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
            self.scanning = self.create_subscription(LaserScan, self.scan_topic, self._on_scan, newest)
        elif not on and self.scanning:
            self.destroy_subscription(self.scanning)
            self.scanning = None
        self.last_scan, self.people, self.scan_at = None, np.empty((0, 2)), -math.inf

    def _on_scan(self, msg):
        if self.mount is None:
            try:
                self.mount = self.buffer.lookup_transform(self.base, msg.header.frame_id, Time()).transform
            except (TransformException, AttributeError):            # not yet, or no goal runs any more
                return
        if self.goal is None and self.stands:
            self.people, self.scan_at = self.stands[2].newcomers.look(read_scan(msg, measured_at(msg.header), self.mount)), time.monotonic()
        # The one before: by now it is known where the robot was then.
        elif self.last_scan and self.run and not self.leaving:
            where = self._place(self.base, Time.from_msg(self.last_scan.header.stamp))
            if where:
                self.run.space.newcomers.on_way(read_scan(self.last_scan, measured_at(self.last_scan.header), self.mount), where)
        self.last_scan = msg

    # ---- room for the arm ------------------------------------------------------------------------------------------

    def _tell_on_demand(self):
        """While the robot stands at a table and somebody asks how much room there is beside it."""
        wanted = self.goal is None and self.space_pub.get_subscription_count() + self.space_state_pub.get_subscription_count() > 0
        if wanted and not self.asked:
            if self.stands is None:
                self.space_state_pub.publish(String(data="stands at no table to which it has driven itself"))
                return
            self.buffer = Buffer()
            self.listener = TransformListener(self.buffer, self)
            self.asked = [self.create_subscription(PointCloud2, "l2/surroundings", self._on_cloud_at_the_table, 2)]
        elif not wanted:
            self._stop_telling()

    def _stop_telling(self):
        if self.asked:
            self.listener.unregister()
            self.destroy_subscription(self.asked.pop())
            self.buffer = self.beside = None

    def _on_cloud_at_the_table(self, msg):
        if not self.asked or self.stands is None:
            return
        points, _ = read_cloud(msg)
        there, front, space = self.stands
        where = self._place(msg.header.frame_id, Time.from_msg(msg.header.stamp))
        found = None
        if where is None:
            why = "no position"
        elif math.dist(where[:2], there[:2]) > MOVED[0] or abs(math.remainder(where[2] - there[2], math.tau)) > MOVED[1]:
            why = "the robot has moved"
        else:
            now = time.monotonic()
            if self.beside is None or now - self.looked_at > ANEW:      # some 0.1 s: everything that it has seen on its way
                self.beside, self.looked_at = space.look(there, front, now=now), now
            self.beside.add(points, np.array(EYE))
            found, why = self.beside.space()
            if found and self.scan_topic and now - self.scan_at > WATCHED:
                found, why = None, "no present scan of the base: nobody sees who steps beside the robot"
            elif found and found != (left := found.without(self.people)):
                found, why = left, "ok, but somebody has stepped beside the robot"
        self.space_state_pub.publish(String(data=why or "ok"))
        if found:
            polygon = PolygonStamped(header=msg.header)
            polygon.polygon.points = [Point32(x=float(x), y=float(y)) for x, y in (
                (-found.back, found.left), (found.front, found.left), (found.front, -found.right), (-found.back, -found.right))]
            self.space_pub.publish(polygon)

    # ---- the way ---------------------------------------------------------------------------------------------------

    def _step(self):
        if self.goal is None:
            return
        now, where = time.monotonic(), self._position()
        if self.goal.is_cancel_requested:
            self._end(None, "canceled")
        elif not self._ordered():
            self._end(NOT_ARRIVED, "the order has ended")
        elif self.others >= OTHERS:
            self._end(NOT_ARRIVED, "somebody else steers")
        elif self.run is None:
            self._begin(now, where)
        elif where is None:
            self._steer(0.0, 0.0)
            if now - self.position_at > self.limits.patience:
                self._end(NOT_ARRIVED, "no position")
        else:
            self._drive(now, where)

    def _begin(self, now, where):
        request, late, height = self.goal.request, now - self.began > PATIENCE, None
        if self.leaving or self.unsure:
            if where is None:
                if late:
                    self._end(NOT_ARRIVED, "no position")
                return
            run = TableApproach.at_known_edge(*self.table, limits=self.limits) if self.table else None
            if run and run.too_close_to_turn(where):
                run.leave(now)
            else:
                run, self.table = TableApproach.at_unknown_place(where, self.limits), None
        else:
            o, frame = request.dock_pose.pose.position, request.dock_pose.header.frame_id
            if request.use_dock_id or request.navigate_to_staging_pose or request.dock_type not in ARMS:
                self._end(NOT_VALID, f"use_dock_id and navigate_to_staging_pose must be false, dock_type one of {[*ARMS]}")
                return
            arm, puts_down = ARMS[request.dock_type]
            rule = self.rule_to_put_down if puts_down else self.rule
            if puts_down and rule is None:
                self._end(NOT_VALID, "the arm here has no rule from where it can put something down: its package is missing or too old")
                return
            if not frame or not all(map(math.isfinite, (o.x, o.y, o.z))):
                self._end(NOT_VALID, "dock_pose needs a frame and finite numbers")
                return
            try:
                t = self.buffer.lookup_transform(self.odom, frame, Time()).transform
            except TransformException as error:
                if late:
                    self._end(NOT_VALID, f"dock_pose: {error}")
                return
            r, p = t.rotation, t.translation
            x, y, up = rotation_of(r.w, r.x, r.y, r.z) @ np.array([o.x, o.y, o.z]) + [p.x, p.y, p.z]
            lowest, highest = heights(rule, self.limits)
            if o.z:
                if not lowest - TOLD <= up <= highest + TOLD:
                    self._end(NO_EDGE, f"the surface is said to be {up:.2f} m high, the arm works from {lowest:.2f} to {highest:.2f} m")
                    return
                height = min(max(up, lowest), highest)
            run, self.recalls = TableApproach((x, y), arm, self.limits, rule, puts_down), True
        self.run, self.finder.height = run, height

    def _stayed(self, now, where):
        """Does the robot stand where the last goal has ended, a short time ago?"""
        at, there = self.ended or (-math.inf, None)
        return there is not None and now - at < STAYED[0] and math.dist(where[:2], there[:2]) < STAYED[1] and \
            abs(math.remainder(where[2] - there[2], math.tau)) < STAYED[2]

    def _drive(self, now, where):
        run, before = self.run, self.run.state
        if self.recalls:
            # When the arm did not reach the object, the next approach begins 0.68 m before the edge. From there the L2 sees only 0.17 m
            # behind the shoulders, the arm needs 0.5 m, and it would refuse every time. But the robot has just come this way.
            self.recalls, run.space = False, self.seen if self._stayed(now, where) else run.space
            at, there = self.brought or (-math.inf, run.object_at)
            run.again = now - at < SAME[0] and math.dist(there, run.object_at) < SAME[1]
        self._steer(*run.update(now, where))
        if run.state == "goes back":                # away from a table, not only to try again
            self.ahead_pub.publish(Bool(data=True))
        if run.state != before:
            self._remember()
            if run.state.startswith("looks whether"):       # once more, from somewhere else
                self.finder.forget()
        self._say(f"{run.state}: {run.why}" if run.why else run.state)
        if not self.leaving and (run.state != before or now - self.told_at >= 1.0):
            self.told_at, spent = now, now - self.started
            self.goal.publish_feedback(DockRobot.Feedback(
                state=DOES.get(run.state, DRIVES), num_retries=run.tries,
                docking_time=Duration(sec=int(spent), nanosec=int(spent % 1 * 1e9))))
        if run.done and self.unsure and not self.leaving and run.state == "is away":
            self.unsure = False
            self._anew()                            # and now to the table
        elif run.done:
            if run.state == "stands at the table":
                self._tell_the_surface(run.edge())
                self.stands, self.brought = (where, run.errors(where)[0], run.space), (now, run.object_at)
                run.space.newcomers.stand(where, now - OLD)
            why_not = (BLOCKED if run.why == IN_FRONT else NO_EDGE) if run.unseen else OUT_OF_REACH if run.out_of_reach else NOT_ARRIVED
            self._end(why_not if run.state == "gave up" else 0, run.why)
        elif self.leaving and 0 < self.goal.request.max_undocking_time < now - self.started:
            self._end(NOT_ARRIVED, "took longer than max_undocking_time")

    def _steer(self, linear, turning):
        command = Twist()
        command.linear.x, command.angular.z = float(linear), float(turning)
        self.sent.append((command.linear.x, command.angular.z))
        self.steers_pub.publish(Bool(data=True))    # by the edge and the wheels: it needs no trusted position on the map
        self.command_pub.publish(command)

    def _say(self, state):
        if state != self.state:
            self.state = state
            self.get_logger().info(f"table approach: {state}")
            self.state_pub.publish(String(data=state))

    def destroy_node(self):
        keep(self, self.file, None)
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = TableNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        node.destroy_node()
    except Exception:
        if rclpy.ok():
            raise


if __name__ == "__main__":
    main()
