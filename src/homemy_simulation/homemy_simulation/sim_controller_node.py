#!/usr/bin/env python3
"""Stand-in for the wireless controller, joy_node, the radio-link watchdog, and the person using them, or a phone with the app.

Simulation only. Publishes at ``rate_hz`` while ``connected`` is true:

- ``sensor_msgs/Joy`` on ``/joy`` in the DualShock 4 layout of the ROS
  joystick driver (axis 6 direction pad left/right, left = +1; axis 7
  up/down, up = +1; button 5 = R1);
- ``std_msgs/Bool`` on ``/homemy/controller/link``: the controller is heard.

With ``connected`` false nothing is published, as when the controller is
switched off. With ``radio_lost`` true it is out of range: the driver repeats
what was pressed last, whatever the person does, the watchdog says after
``link_timeout_s`` that the controller is not heard, and after
``supervision_timeout_s`` Linux removes it.

With ``with_app`` true the person has the phone in the hand instead, and the
controller lies in the drawer: what is pressed goes to
``/homemy/app_pad/pressed_json``, as the app says it over the bridge. While
``radio_lost`` nothing arrives, and then everything at once, as with TCP.

What is pressed:

- ``follow_route`` true: a careful person drives the mapping route of the
  world file with the direction pad: turn on the spot towards the next
  waypoint, then drive straight, using the simulated ground-truth pose
  (``/homemy/sim/ground_truth``). Progress is published on
  ``/homemy/sim/operator_status``.
- ``route`` set while it runs: from then on the person drives this one, written
  as ``mapping_route`` in the world file. Without waypoints: none any more.
- otherwise ``driving`` true holds "forward" (the S1 behaviour).

``driving`` false presses nothing in both cases: the person lets go.

Parameters can be changed at runtime, e.g.:

    ros2 param set /homemy_sim_controller driving false
    ros2 param set /homemy_sim_controller radio_lost true
"""

from __future__ import annotations

import json
import math
import signal
import time
from typing import List, Optional, Sequence, Tuple, Union

import rclpy
from geometry_msgs.msg import PoseStamped
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from sensor_msgs.msg import Joy
from std_msgs.msg import Bool, String

AXIS_TURN = 6
AXIS_DRIVE = 7
BUTTON_TURBO = 5


TAP_EVERY, TAP_LENGTH = 8, 2       # calls at 20 Hz: a tap of 0.1 s at most every 0.4 s
# The drive takes over a new command only every 0.1 s: half of all taps of 0.05 s never reached the wheels (whole software, 2026-12-25).
LINE_TAP_EVERY = 6
CASTER_BEHIND, CASTER_ASIDE = 0.166, 0.170           # where the casters touch the floor, m from the middle of the robot
TAP_FROM = math.radians(1.5)


class RouteFollower:
    """Direction-pad decisions of a careful person. Pure logic; no ROS.

    ``taps``: while driving, the person corrects the direction with short taps, as anybody does who
    steers through a door, instead of letting the robot drift until it has to stop and turn.
    """

    def __init__(self, waypoints: List[Tuple[float, float]], tolerance_m: float = 0.12,
                 start_turn_deg: float = 12.0, stop_turn_deg: float = 4.0, taps: bool = False) -> None:
        self.waypoints = list(waypoints)
        self.index = 0
        self.taps, self.calls = taps, 0
        self.tolerance_m = tolerance_m
        self.start_turn = math.radians(start_turn_deg)
        self.stop_turn = math.radians(stop_turn_deg)
        self.turning = True

    @property
    def done(self) -> bool:
        return self.index >= len(self.waypoints)

    def press(self, pose: Tuple[float, float, float], room: float = math.inf) -> Tuple[float, float]:
        """Return (turn axis, drive axis) for the current pose. room: this person does not look at it."""

        while not self.done:
            tx, ty = self.waypoints[self.index]
            away = math.hypot(tx - pose[0], ty - pose[1])
            bearing = math.atan2(ty - pose[1], tx - pose[0]) - pose[2]
            # With taps the person is content to have passed the point closely.
            passed = self.taps and not self.turning and away < 2 * self.tolerance_m and math.cos(bearing) < 0.3
            if away > self.tolerance_m and not passed:
                break
            self.index += 1
            self.turning = True
        if self.done:
            return 0.0, 0.0
        tx, ty = self.waypoints[self.index]
        error = math.atan2(ty - pose[1], tx - pose[0]) - pose[2]
        error = math.atan2(math.sin(error), math.cos(error))
        if self.turning and abs(error) < self.stop_turn:
            self.turning = False
        elif not self.turning and abs(error) > self.start_turn:
            self.turning = True
        if self.turning:
            return (1.0 if error > 0 else -1.0), 0.0
        self.calls += 1
        if self.taps and abs(error) > TAP_FROM and self.calls % TAP_EVERY < TAP_LENGTH:
            return (1.0 if error > 0 else -1.0), 1.0
        return 0.0, 1.0


class LineFollower:
    """A practised person at the direction pad who keeps to a line through narrow doors, with many short taps. Pure logic; no ROS.

    ``RouteFollower`` only heads for the next point, which leaves it a few centimetres beside the line on the way there. This one
    looks at the line a little ahead of the robot. It stops and turns only at sharp bends.

    Beside the robot it sees how much room there is. Nearer than ``too_near_m`` to something it goes back along the line until it has
    left the door, steering straight on the way, and tries again, three times at one place. Before it could, one drive in some thirty
    grazed a post at the bedroom door of the third home, where the best line leaves 3 cm (GitHub, 2026-12-25). Only 0.15 m back it had
    no way left to get straight, and the next try was worse.

    With less than ``tight_m`` beside the robot it steers in a bend and does not stop to turn on the spot, and while a caster is at a
    threshold (``sills``: x0, x1, y0, y1) it does not steer at all. Turning on the spot there set the casters across, one wheel spun for half a
    minute, and in the end an arm touched the open leaf (7 of 168 mapping drives got caught, 2 of them touched, GitHub until 2026-12-26).
    """

    def __init__(self, waypoints: List[Tuple[float, float]], ahead_m: float = 0.12, sharp_deg: float = 25.0,
                 start_turn_deg: float = 9.0, stop_turn_deg: float = 1.5, tap_from_deg: float = 0.8,
                 too_near_m: float = 0.010, back_m: float = 0.40, tight_m: float = 0.04,
                 sills: Sequence[Tuple[float, float, float, float]] = ()) -> None:
        self.waypoints = list(waypoints)
        self.too_near, self.back, self.tight, self.sills = too_near_m, back_m, tight_m, list(sills)
        self.back_from: Optional[Tuple[float, float]] = None        # there it began to go back
        self.tried: List[Tuple[float, float]] = []                  # and there it has before
        self.index = 0                      # of the point it is on the way to
        self.ahead = ahead_m
        self.sharp, self.start_turn, self.stop_turn, self.tap_from = (
            math.radians(v) for v in (sharp_deg, start_turn_deg, stop_turn_deg, tap_from_deg))
        self.turning, self.calls, self.held = True, 0, 0.25         # further off than that, rad, the pad stays pressed
        legs = list(zip(self.waypoints, self.waypoints[1:]))
        self.lengths = [math.dist(a, b) for a, b in legs]
        self.headings = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in legs]

    @property
    def done(self) -> bool:
        return self.index >= len(self.waypoints)

    def _bend(self, leg: int) -> bool:
        """The robot has to stop at the end of this leg."""

        return (leg + 1 >= len(self.lengths)
                or abs(math.remainder(self.headings[leg + 1] - self.headings[leg], 2 * math.pi)) > self.sharp)

    def _beside(self, leg: int, x: float, y: float) -> float:
        (ax, ay), heading = self.waypoints[leg], self.headings[leg]
        along = min(self.lengths[leg], max(0.0, (x - ax) * math.cos(heading) + (y - ay) * math.sin(heading)))
        return math.hypot(ax + along * math.cos(heading) - x, ay + along * math.sin(heading) - y)

    def _at_a_sill(self, x: float, y: float, yaw: float) -> bool:
        """One of the two casters is at a threshold or on it."""

        c, s = math.cos(yaw), math.sin(yaw)
        for aside in (CASTER_ASIDE, -CASTER_ASIDE):
            at = x - CASTER_BEHIND * c - aside * s, y - CASTER_BEHIND * s + aside * c
            if any(x0 - 0.03 < at[0] < x1 + 0.03 and y0 - 0.03 < at[1] < y1 + 0.03 for x0, x1, y0, y1 in self.sills):
                return True
        return False

    def _back(self, x: float, y: float, yaw: float) -> Tuple[float, float]:
        """Backwards along the line: looking a little to the side on which the robot is, it comes back onto it."""

        self.index = min(range(max(1, self.index - 3), self.index + 1), key=lambda i: self._beside(i - 1, x, y))
        (ax, ay), heading = self.waypoints[self.index - 1], self.headings[self.index - 1]
        aside = (y - ay) * math.cos(heading) - (x - ax) * math.sin(heading)
        error = math.remainder(heading + max(-0.12, min(0.12, 3.0 * aside)) - yaw, 2 * math.pi)
        self.calls += 1
        tap = self.calls % LINE_TAP_EVERY < TAP_LENGTH and not self._at_a_sill(x, y, yaw)
        return (math.copysign(1.0, error) if tap and abs(error) > self.tap_from else 0.0), -1.0

    def press(self, pose: Tuple[float, float, float], room: float = math.inf) -> Tuple[float, float]:
        """Return (turn axis, drive axis) for the current pose. room: to the nearest thing around the robot, m."""

        x, y, yaw = pose
        self.index = max(self.index, 1)     # the first point only says where the line begins
        if self.back_from is not None:
            if math.dist(self.back_from, (x, y)) < self.back:
                return self._back(x, y, yaw)
            self.back_from, self.turning = None, room > self.tight      # and on from there, first towards the line if there is room to turn
        elif room < self.too_near and not self.turning and not self.done and sum(math.dist(p, (x, y)) < 0.10 for p in self.tried) < 3:
            self.back_from = x, y
            self.tried.append((x, y))
            return self._back(x, y, yaw)
        along = 0.0
        while not self.done:
            leg = self.index - 1
            (ax, ay), heading = self.waypoints[leg], self.headings[leg]
            along = (x - ax) * math.cos(heading) + (y - ay) * math.sin(heading)
            if along < self.lengths[leg] - (0.02 if self._bend(leg) else 0.0):
                break
            self.turning = self.turning or self._bend(leg)
            self.index += 1
        if self.done:
            return 0.0, 0.0
        leg, rest = self.index - 1, max(0.0, along) + self.ahead
        while rest > self.lengths[leg] and not self._bend(leg):
            rest -= self.lengths[leg]
            leg += 1
        tx = self.waypoints[leg][0] + rest * math.cos(self.headings[leg])
        ty = self.waypoints[leg][1] + rest * math.sin(self.headings[leg])
        error = math.remainder(math.atan2(ty - y, tx - x) - yaw, 2 * math.pi)
        self.calls += 1
        if self._at_a_sill(x, y, yaw):
            self.turning = False
            return 0.0, 1.0
        if self.turning and abs(error) < self.stop_turn:
            self.turning = False
        elif not self.turning and abs(error) > self.start_turn and room > self.tight:
            self.turning = True
        turn = math.copysign(1.0, error)
        tap = self.calls % (LINE_TAP_EVERY if abs(error) < 0.05 else LINE_TAP_EVERY - 2) < TAP_LENGTH or abs(error) > self.held
        if self.turning:                    # the last degrees with taps: the robot turns on for a moment after each
            return (turn if tap else 0.0), 0.0
        return (turn if tap and abs(error) > self.tap_from else 0.0), 1.0


def load_follower(world_file: str, route: Optional[dict] = None) -> Union[RouteFollower, LineFollower]:
    """The person for this world, on its mapping route or on another one; ``person`` sets how carefully it steers. ``line``: it keeps
    to the line."""

    with open(world_file, encoding="utf-8") as handle:
        world = json.load(handle)
    route = route or world["mapping_route"]
    waypoints = [(float(x), float(y)) for x, y in route["waypoints"]]
    person = dict(route.get("person", {}))
    if not person.pop("line", False):
        return RouteFollower(waypoints, **person)
    sills = [patch["box"] for patch in world.get("floor_patches", ()) if not patch.get("weich")]
    return LineFollower(waypoints, sills=sills, **person)


class SimController(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("homemy_sim_controller", **node_options)
        declare = self.declare_parameter
        declare("joy_topic", "/joy")
        declare("ground_truth_topic", "/homemy/sim/ground_truth")
        declare("state_topic", "/homemy/sim/state_json")        # how much room there is, as a person sees it; only the 3D world says so
        declare("status_topic", "/homemy/sim/operator_status")
        declare("rate_hz", 20.0)
        declare("connected", True)
        declare("link_topic", "/homemy/controller/link")
        declare("radio_lost", False)
        declare("link_timeout_s", 0.15)
        declare("supervision_timeout_s", 20.0)
        declare("with_app", False)
        declare("app_pad_topic", "/homemy/app_pad/pressed_json")
        declare("driving", True)
        declare("follow_route", False)
        declare("world_file", "")
        declare("route", "")
        declare("turbo_on_straights", True)
        declare("axis_count", 8)
        declare("button_count", 13)
        declare("drive_axis", AXIS_DRIVE)

        self.follower: Union[RouteFollower, LineFollower, None] = None
        self.route, self.looks = "", None
        if self.get_parameter("follow_route").value:
            world_file = str(self.get_parameter("world_file").value)
            if not world_file:
                raise ValueError("follow_route needs world_file")
            self.follower = load_follower(world_file)
        self.pose: Optional[Tuple[float, float, float]] = None
        self.room = math.inf
        self.pressed: Optional[Joy] = None                  # what the driver repeats while the radio is lost ...
        self.lost_since: Optional[float] = None             # ... since then
        self.underway: List[str] = []                       # what the phone has said, and nobody has heard yet

        rate = float(self.get_parameter("rate_hz").value)
        self.joy_pub = self.create_publisher(Joy, self.get_parameter("joy_topic").value, 10)
        self.link_pub = self.create_publisher(Bool, self.get_parameter("link_topic").value, 10)
        self.app_pub = self.create_publisher(String, self.get_parameter("app_pad_topic").value, 100)
        self.status_pub = self.create_publisher(String, self.get_parameter("status_topic").value, 10)
        self.create_subscription(PoseStamped, self.get_parameter("ground_truth_topic").value, self._on_pose, 10)
        self._look()
        self.create_timer(1.0 / rate, self._on_tick)
        self.get_logger().warning("SIMULATION: simulierter Controller.")

    def _look(self) -> None:
        """Who drives a route looks at the room beside the robot."""

        if self.follower is not None and self.looks is None:
            self.looks = self.create_subscription(String, self.get_parameter("state_topic").value, self._on_state, 10)

    def _new_route(self, route: str) -> None:
        self.route, wanted = route, json.loads(route)
        self.follower = load_follower(str(self.get_parameter("world_file").value), wanted) if wanted["waypoints"] else None
        self._look()

    def _on_pose(self, message: PoseStamped) -> None:
        q = message.pose.orientation
        yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        self.pose = (message.pose.position.x, message.pose.position.y, yaw)

    def _on_state(self, message: String) -> None:
        self.room = float(json.loads(message.data)["clearance"])

    def _on_tick(self) -> None:
        if self.get_parameter("with_app").value:
            message = self._press()
            self.underway.append(json.dumps({
                "session": "sim", "at": time.monotonic(),
                "drive": round(message.axes[AXIS_DRIVE]), "turn": round(message.axes[AXIS_TURN])}))
            if not self.get_parameter("radio_lost").value:
                for said in self.underway:
                    self.app_pub.publish(String(data=said))
                self.underway.clear()
            return
        if not self.get_parameter("connected").value:
            return
        now = time.monotonic()
        self.lost_since = (self.lost_since or now) if self.get_parameter("radio_lost").value else None
        lost_for = now - self.lost_since if self.lost_since else 0.0
        if lost_for > self.get_parameter("supervision_timeout_s").value:
            return
        self.link_pub.publish(Bool(data=lost_for <= self.get_parameter("link_timeout_s").value))
        if self.lost_since and self.pressed is not None:
            self.pressed.header.stamp = self.get_clock().now().to_msg()
            self.joy_pub.publish(self.pressed)
            return
        self.pressed = self._press()
        self.joy_pub.publish(self.pressed)

    def _press(self) -> Joy:
        """What the person presses now, in the layout of the controller."""

        route = str(self.get_parameter("route").value)
        if route and route != self.route:
            self._new_route(route)
        message = Joy()
        message.header.stamp = self.get_clock().now().to_msg()
        message.header.frame_id = "sim_controller"
        message.axes = [0.0] * int(self.get_parameter("axis_count").value)
        message.buttons = [0] * int(self.get_parameter("button_count").value)
        if self.follower is not None:
            if self.pose is not None and self.get_parameter("driving").value:
                turn, drive = self.follower.press(self.pose, self.room)
                message.axes[AXIS_TURN] = turn
                message.axes[AXIS_DRIVE] = drive
                if drive and self.get_parameter("turbo_on_straights").value:
                    message.buttons[BUTTON_TURBO] = 1
            self.status_pub.publish(String(data=json.dumps({
                "waypoint_index": self.follower.index,
                "waypoints": len(self.follower.waypoints),
                "done": self.follower.done,
            })))
        else:
            axis = int(self.get_parameter("drive_axis").value)
            if self.get_parameter("driving").value and 0 <= axis < len(message.axes):
                message.axes[axis] = 1.0
        return message


def main(args=None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = SimController()
        rclpy.spin(node, EventsExecutor())
    except KeyboardInterrupt:
        pass
    finally:
        signal.alarm(10)            # not gone by then? Linux ends it, so that it starts anew (docs/decisions/2026-12-27-cheaper-waiting.md)
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
