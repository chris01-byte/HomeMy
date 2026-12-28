"""A made-up robot in front of a made-up table, in a process of its own: position, navigation, table program, and all that has to be well
before an order is taken. The mission manager is the real one.

    made_up_home.py [mapping] [dry] [no_l2] [slow]          on stdin: ? how is it, a word: from now on so, no word: not any more

mapping: the mapping mode is on. dry: the drive only calculates. no_l2: no table program. slow: it creeps for a minute.
carton: something holds the robot. button: the emergency stop is pressed. switch: that of the prototype, it only takes the power from the
motors. somebody: stands beside it.
"""

import json
import math
import sys
import threading
import time
from pathlib import Path

# homemy_mission from the clone: this package cannot name it as a dependency, for it depends on this one by way of the simulation, and
# GitHub's tests see only the packages that are named.
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2] / "homemy_mission")]

import rclpy
from geometry_msgs.msg import Point32, PolygonStamped, PoseStamped, TransformStamped
from homemy_mission.mission_node import LATCHED, MissionManager
from nav2_msgs.action import DockRobot, NavigateToPose, UndockRobot
from rclpy.action import ActionServer, CancelResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from std_msgs.msg import Bool, String
from tf2_ros import TransformBroadcaster

from homemy_l2.edge_node import SURFACE, SURFACE_QOS
from homemy_l2.tables import Edge, beside, turned
from homemy_l2.zones import AXLE

TABLE = Edge(2.0, 1.0, 0.7, 0.75)               # on the map
ORIGIN = 5.0, -3.0, 1.1                         # of the wheels' count, on the map
MAP = "f" * 64
ROOMS = [{"id": "flur", "name": "Flur", "polygon": [[-9, -9], [-5, -9], [-5, -5]], "navigation_goal": {"x": -6.0, "y": -8.0, "yaw": 0.0}},
         {"id": "keller", "name": "Keller", "polygon": [[0, 9], [1, 9], [1, 8]]},
         {"id": "kueche", "name": "Küche", "polygon": [[0, 0], [4, 0], [4, 4], [0, 4]], "navigation_goal": {"x": 1.0, "y": 0.5, "yaw": 0.7}}]


class Home:
    def __init__(self, how):
        self.how, self.orders, self.powered_at = set(how), [], -math.inf
        self.at = (*beside((TABLE.x, TABLE.y, TABLE.into), -1.20, 0.10), TABLE.into + math.radians(2))
        self.node, together = rclpy.create_node("made_up_home"), ReentrantCallbackGroup()
        make = self.node.create_publisher
        self.says, self.surface = make(String, "table_approach/state", LATCHED), make(PoseStamped, SURFACE, SURFACE_QOS)
        self.steady = {name: make(kind, name, LATCHED) for kind, name in (
            (Bool, "/homemy/mapping_mode/active"), (String, "/homemy/lifecycle/state"), (String, "/homemy/motion_gate/status_json"),
            (Bool, "/homemy/localization/ready"), (String, "/homemy/localization/status_json"), (String, "/homemy/room_manager/status_json"),
            (String, "/homemy/drivebase/state_json"))}
        self.space, self.space_state = make(PolygonStamped, "l2/table_space", 5), make(String, "l2/table_space/state", 5)
        self.tf = TransformBroadcaster(self.node)
        self.node.create_timer(0.03, self._place, callback_group=together)
        self.node.create_timer(0.2, self._tell, callback_group=together)
        self.node.create_subscription(String, "/homemy/mission/command_json", lambda m: self.orders.append(json.loads(m.data)), 10)

        def server(kind, name, run):
            return ActionServer(self.node, kind, name, run, callback_group=together, cancel_callback=lambda _: CancelResponse.ACCEPT)
        self.servers = [server(NavigateToPose, "navigate_to_pose", self._navigate)]
        if "no_l2" not in self.how:
            self.servers += [server(DockRobot, "table_approach", self._approach), server(UndockRobot, "table_leave", self._leave)]
            self._say("idle")

    def _place(self):
        x, y, yaw = self.at
        c, s = math.cos(ORIGIN[2]), math.sin(ORIGIN[2])
        by_wheels = c * (x - ORIGIN[0]) + s * (y - ORIGIN[1]), c * (y - ORIGIN[1]) - s * (x - ORIGIN[0]), yaw - ORIGIN[2]
        sent = []
        for frame, child, (x, y, yaw) in (("map", "odom", ORIGIN), ("odom", "base_footprint", by_wheels)):
            t = TransformStamped(child_frame_id=child)
            t.header.frame_id, t.header.stamp = frame, self.node.get_clock().now().to_msg()
            t.transform.translation.x, t.transform.translation.y = x, y
            t.transform.rotation.z, t.transform.rotation.w = math.sin(yaw / 2), math.cos(yaw / 2)
            sent.append(t)
        self.tf.sendTransform(sent)
        return by_wheels

    def _gate(self):
        if "switch" in self.how:
            self.powered_at = time.monotonic()
            return ["drive_not_ready"]
        return ["estop_pressed"] if "button" in self.how else ["after_motor_power_loss"] if time.monotonic() - self.powered_at < 1.0 else []

    def _tell(self):
        rooms = {"schema_version": 1, "ok": True, "semantic_map": {"editable": True, "map_ref": {"fingerprint": MAP, "frame_id": "map"}, "revision": 1, "rooms": ROOMS}}
        for (name, topic), value in zip(self.steady.items(), (
                "mapping" in self.how, "READY", {"reasons": self._gate()}, True, {"mode": "navigation", "map": {"fingerprint": MAP}}, rooms,
                {"ready": True, "dry_run": "dry" in self.how})):
            text = value if isinstance(value, str) else json.dumps(value)
            topic.publish(Bool(data=value) if isinstance(value, bool) else String(data=text))
        polygon = PolygonStamped()
        polygon.polygon.points = [Point32(x=x, y=y) for x, y in ((-0.5, 0.8), (0.28, 0.8), (0.28, -0.52), (-0.5, -0.52))]
        self.space.publish(polygon)
        self.space_state.publish(String(data="ok, but somebody has stepped beside the robot" if "somebody" in self.how else "ok"))

    def _say(self, words):
        self.says.publish(String(data=words))

    def _goes(self, goal, to, seconds):
        """In a straight line there. False: canceled on the way."""
        (x, y, yaw), began = self.at, time.monotonic()
        while (part := (time.monotonic() - began) / seconds) < 1.0:
            if goal.is_cancel_requested:
                goal.canceled()
                self._say("stopped: canceled")
                return False
            self.at = x + part * (to[0] - x), y + part * (to[1] - y), yaw + part * turned(to[2] - yaw)
            time.sleep(0.02)
            held_at = time.monotonic()
            while self.how & {"carton", "switch"} and not goal.is_cancel_requested:
                time.sleep(0.02)
            began += time.monotonic() - held_at
        self.at = to
        return True

    def before(self, away, aside, askew=0.0):
        return *beside((TABLE.x, TABLE.y, TABLE.into), -away, aside), TABLE.into + math.radians(askew)

    def _navigate(self, goal):
        """It brings the middle between the wheels to its goal, not that of the robot, as Nav2 does here."""
        pose, turn = goal.request.pose.pose.position, goal.request.pose.pose.orientation
        yaw = 2 * math.atan2(turn.z, turn.w)
        if self._goes(goal, (*beside((pose.x, pose.y, yaw), -AXLE), yaw), 0.5):
            goal.succeed()
        return NavigateToPose.Result()

    def _approach(self, goal):
        self.surface.publish(PoseStamped())
        place, side = goal.request.dock_pose.pose.position, {"links": 1, "rechts": -1}[goal.request.dock_type]
        depth, aside = (-value for value in TABLE.seen_from((place.x, place.y, 0.0))[:2])
        line = -aside - 0.31 * side
        self._say("looks for the edge")
        self._say("goes straight on")
        if not self._goes(goal, self.before(0.50, line), 0.5):
            return DockRobot.Result()
        if depth > 0.34:
            why = f"the place lies {100 * depth:.0f} cm behind the edge, the arm reaches 25 cm there"
            self._say("gave up: " + why)
            goal.abort()
            return DockRobot.Result(error_code=906, error_msg=why)
        self._say("creeps to the table: shall stand 28 cm from it")
        if not self._goes(goal, self.before(0.284, line, 0.5), 60.0 if "slow" in self.how else 0.5):
            return DockRobot.Result()
        self._say("stands at the table: 28.4 cm, 0.5 deg, 75 cm high")
        x, y, yaw = self._place()
        msg = PoseStamped()
        msg.header.frame_id, place, facing = "odom", msg.pose.position, msg.pose.orientation
        into = yaw - math.radians(0.5)
        place.x, place.y, place.z = x + 0.284 * math.cos(into), y + 0.284 * math.sin(into), TABLE.height
        facing.z, facing.w = math.sin(into / 2), math.cos(into / 2)
        self.surface.publish(msg)
        goal.succeed()
        return DockRobot.Result(success=True)

    def _leave(self, goal):
        away, aside, askew = TABLE.seen_from(self.at)
        if away < 0.6:
            self._say("goes back")
            if not self._goes(goal, self.before(0.68, aside, math.degrees(askew)), 0.6):
                return UndockRobot.Result()
            time.sleep(0.3)         # it goes ten times as fast as the real one, and a position that is 0.1 s old would be 7 cm wrong
        self._say("is away" if away < 0.6 else "is away: stands at no table")
        goal.succeed()
        return UndockRobot.Result(success=True)


def main(*how):
    rclpy.init()
    home, manager = Home(how), MissionManager()
    executor = MultiThreadedExecutor(8)
    for node in (home.node, manager):
        executor.add_node(node)
    threading.Thread(target=executor.spin, daemon=True).start()
    for line in sys.stdin:
        word = line.strip()
        if word == "?":
            away, aside, askew = TABLE.seen_from(home.at)
            print(json.dumps(dict(at=home.at, away=away, aside=aside, askew=askew, orders=home.orders, running=bool(manager.mission and manager.mission.running))), flush=True)
        elif word.startswith("no "):
            home.how.discard(word[3:])
        else:
            home.how.add(word)


if __name__ == "__main__":
    main(*sys.argv[1:])
