"""The node between its topics, in real time, with a virtual robot, station, PMU, and charge module. Needs a sourced ROS 2 environment."""

import json
import math
import os
import time

import numpy as np
import pytest
from virtual import DOCKED, Virtual, room, scan

try:
    import rclpy
    from action_msgs.msg import GoalStatus
    from diagnostic_msgs.msg import DiagnosticStatus, KeyValue
    from geometry_msgs.msg import PoseStamped, TransformStamped, Twist
    from nav2_msgs.action import DockRobot, UndockRobot
    from rclpy.action import ActionClient
    from rclpy.clock import Clock, ClockType
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.parameter import Parameter
    from sensor_msgs.msg import BatteryState, LaserScan, PointCloud2
    from std_msgs.msg import Bool, String
    from std_srvs.srv import Trigger
    from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster
except ImportError:
    pytest.skip("ROS 2 is not available", allow_module_level=True)

from homemy_docking import docking_node
from homemy_docking.docking_node import LATCHED, DockingNode
from homemy_docking.module_link import ModuleState
from homemy_docking.station import seen_from, then, turn

ON_MAP = (2.0, 1.0, 0.7)                # the station on the map


def to_the_station():
    return DockRobot.Goal(use_dock_id=False, navigate_to_staging_pose=False)


class Module:
    """The charge module, on the virtual robot."""

    def __init__(self, robot):
        self.robot, self.hold, self.heard, self.wishes = robot, False, True, []

    @property
    def state(self):
        return ModuleState(self.robot.supplied, self.robot.stop, self.hold, 21.0)

    def want(self, stop, hold):
        self.robot.stop, self.hold = bool(stop), bool(hold)
        if self.wishes[-1:] != [(self.robot.stop, self.hold)]:
            self.wishes.append((self.robot.stop, self.hold))

    def close(self):
        pass


class Bench:
    """Everything around the node."""

    def __init__(self, tmp_path, at=(1.0, 0.05, math.pi + 0.05), things=None, percentage=60.0, pmu=True, **parameters):
        self.robot = Virtual(at, np.random.default_rng(5), nearer=0.008, things=things)
        self.robot.time, self.robot.with_pmu = time.monotonic(), pmu
        self.module, self.file = Module(self.robot), tmp_path / "station.json"
        values = {"station_file": str(self.file), "stop_before_m": 0.0, **parameters}
        self.node = DockingNode(self.module, parameter_overrides=[Parameter(name, value=value) for name, value in values.items()])
        self.me, self.executor = rclpy.create_node("bench"), SingleThreadedExecutor()
        for node in (self.node, self.me):
            self.executor.add_node(node)
        me = self.me
        self.tf, self.fixed = TransformBroadcaster(me), StaticTransformBroadcaster(me)
        self.scan_pub, self.order_pub = me.create_publisher(LaserScan, "scan_masked", 1), me.create_publisher(Bool, "/homemy/mission/drive_active", 1)
        self.pmu_pub, self.battery_pub = me.create_publisher(DiagnosticStatus, "/pmu/status", 1), me.create_publisher(BatteryState, "/pmu/battery", 1)
        self.gate_pub, self.map_pub = me.create_publisher(String, "/homemy/motion_gate/status_json", 1), me.create_publisher(String, "/homemy/localization/status_json", LATCHED)
        self.settings_pub, self.hand_pub = me.create_publisher(String, "/homemy/charging/settings_json", LATCHED), me.create_publisher(Twist, "/homemy/cmd_vel/app_pad", 1)
        self.nav_pub = me.create_publisher(Twist, "cmd_vel_nav_raw", 1)
        self.command, self.states, self.goals, self.words, self.stations, self.asked, self.behind = (0.0, 0.0), [], [], [], [], [], []
        self.lies = None                                            # what the L2 sees in front of the station, points in its frame; None: no L2
        me.create_subscription(Twist, "cmd_vel_nav_raw", self._on_command, 10)
        me.create_subscription(String, "/homemy/charging/state_json", lambda m: self.states.append(json.loads(m.data)), LATCHED)
        me.create_subscription(PoseStamped, "/homemy/charging/station_goal", self.goals.append, LATCHED)
        me.create_subscription(String, "dock_approach/state", lambda m: self.words.append(m.data), LATCHED)
        me.create_subscription(PoseStamped, "dock_approach/station", self._on_station, 10)
        me.create_subscription(Bool, "dock_approach/right_behind", lambda m: self.behind.append(self.robot.tail()), 10)
        self.l2_pub = me.create_publisher(PointCloud2, "/l2/standing_out", 1)
        for name in ("motion_enable", "motion_stop_planned", "shutdown"):
            me.create_service(Trigger, f"/pmu/{name}", lambda _, answer, name=name: self._on_pmu(name, answer))
        self.actions = {kind: ActionClient(me, kind, name) for kind, name in ((DockRobot, "dock_approach"), (UndockRobot, "dock_leave"))}
        self.remember = me.create_client(Trigger, "/homemy/charging/remember_station")
        # PMU: what it locks itself for, and until when
        self.motion, self.percentage, self.voltage, self.estops = "ENABLED", percentage, 38.0, 3
        self.ordered, self.steps, self.parted = True, 0, []
        me.create_timer(0.05, self._tick, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.odom_on_map = then(then(ON_MAP, self.robot.true), seen_from(self.robot.odom, (0.0, 0.0, 0.0)))
        self.fixed.sendTransform(self._transform("base_footprint", "laser", (0.160, 0.0, 0.0)))
        self.map("home")

    def map(self, mark, ready=True):
        """As the localization says it (contracts/ros/localization.md)."""
        self.map_pub.publish(String(data=json.dumps({"mode": "navigation", "ready": ready, "map": mark and {"fingerprint": mark}})))

    def _transform(self, parent, child, pose, later=0.0):
        message = TransformStamped(child_frame_id=child)
        message.header.frame_id, message.header.stamp = parent, (self.me.get_clock().now() + rclpy.duration.Duration(seconds=later)).to_msg()
        message.transform.translation.x, message.transform.translation.y = float(pose[0]), float(pose[1])
        message.transform.rotation.z, message.transform.rotation.w = math.sin(pose[2] / 2), math.cos(pose[2] / 2)
        return message

    def _on_command(self, message):
        self.command = message.linear.x, message.angular.z

    def _on_station(self, message):
        p = message.pose
        told = p.position.x, p.position.y, 2 * math.atan2(p.orientation.z, p.orientation.w)
        self.stations.append(seen_from(self.robot.station_in_odom(), told))

    def _on_pmu(self, name, answer):
        self.asked.append((name, self.robot.supplied))
        answer.success = True
        if name == "motion_enable":
            answer.success = not self.robot.supplied and not self.robot.locked
            self.motion = "ENABLED" if answer.success else self.motion
        elif name == "motion_stop_planned":
            self.motion = "LOCKED"
        return answer

    def _tick(self):
        """Everything that is no node under test, 20 times per second."""
        robot, before = self.robot, self.robot.supplied
        self.motion = "LOCKED" if robot.locked else self.motion
        moves = self.motion == "ENABLED"
        robot.step(self.command if moves else (0.0, 0.0))
        if before and not robot.supplied:
            self.parted.append(robot.stop)
        self.steps += 1
        self.tf.sendTransform(self._transform("odom", "base_footprint", robot.odom))
        if self.steps % 2 == 0:                                     # AMCL dates it half a second ahead (transform_tolerance)
            self.tf.sendTransform(self._transform("map", "odom", self.odom_on_map, later=0.5))
        if self.steps % 2 == 0 and self.scan_pub.get_subscription_count():
            ranges, first, step = scan(robot.things, robot.true, robot.rng, nearer=robot.nearer)
            message = LaserScan(angle_min=first, angle_max=-first, angle_increment=step, range_min=0.02, range_max=25.0, ranges=ranges.astype(np.float32).tolist())
            message.header.frame_id, message.header.stamp = "laser", (self.me.get_clock().now() + rclpy.duration.Duration(seconds=0.06)).to_msg()
            self.scan_pub.publish(message)
        if self.steps % 4 == 1 and self.lies is not None:
            seen = np.array([[*seen_from(robot.true, (x, y, 0.0))[:2], z] for x, y, z in self.lies], np.float32).reshape(-1, 3)
            message = PointCloud2(height=1, width=len(seen), point_step=12, row_step=12 * len(seen), is_dense=True, data=seen.tobytes())
            message.header.frame_id, message.header.stamp = "base_footprint", self.me.get_clock().now().to_msg()
            self.l2_pub.publish(message)
        if self.steps % 4 == 0 and self.ordered is not None:
            self.order_pub.publish(Bool(data=self.ordered))
        if self.steps % 6 == 0:
            charging = robot.supplied and not self.module.hold
            self.battery_pub.publish(BatteryState(voltage=self.voltage, percentage=self.percentage / 100, power_supply_status=(
                BatteryState.POWER_SUPPLY_STATUS_CHARGING if charging else BatteryState.POWER_SUPPLY_STATUS_DISCHARGING)))
            self.pmu_pub.publish(DiagnosticStatus(values=[KeyValue(key="motion_state", value=self.motion), KeyValue(key="estop_seq", value=str(self.estops))]))
            self.gate_pub.publish(String(data=json.dumps({"open": moves, "reasons": [] if moves else ["pmu_not_enabled"]})))

    def spin(self, until, seconds=5.0):
        end = time.monotonic() + seconds
        while not (found := until()):
            assert time.monotonic() < end, (self.words[-3:], self.states[-1:], self.robot.true)
            self.executor.spin_once(timeout_sec=0.02)
        return found

    def let(self, seconds):
        end = time.monotonic() + seconds
        self.spin(lambda: time.monotonic() > end, seconds + 1.0)

    def go(self, kind, goal=None):
        """The goal handle, or None if it was not accepted."""
        client = self.actions[kind]
        self.spin(client.server_is_ready)
        sent = client.send_goal_async(goal or kind.Goal())
        self.spin(sent.done)
        return sent.result() if sent.result().accepted else None

    def end(self, handle, seconds=60.0):
        done = handle.get_result_async()
        self.spin(done.done, seconds)
        return done.result()

    def ask_to_remember(self):
        self.spin(self.remember.service_is_ready)
        done = self.remember.call_async(Trigger.Request())
        self.spin(done.done, 7.0)
        return done.result()

    def close(self):
        self.executor.shutdown()
        self.node.destroy_node()
        self.me.destroy_node()


@pytest.fixture
def bench(tmp_path):
    made = []

    def make(*args, **how):
        rclpy.init()
        made.append(Bench(tmp_path, *args, **how))
        return made[0]
    yield make
    for one in made:
        one.close()
    rclpy.shutdown()


def test_remembers_docks_charges_and_leaves(bench):
    """One whole visit. The station is not known before."""
    b = bench()
    b.spin(lambda: b.goals)
    assert b.goals[-1].header.frame_id == "" and b.me.count_subscribers("scan_masked") == 0
    b.ordered = False
    b.let(0.5)
    b.map("home", ready=False)
    b.let(0.3)
    answer = b.ask_to_remember()
    assert not answer.success and "nicht sicher, wo er" in answer.message       # it sees the station, but does not know where itself stands
    b.map("home")
    b.let(0.3)
    answer = b.ask_to_remember()
    assert answer.success and "gemerkt" in answer.message, answer.message
    goal = b.spin(lambda: b.goals[-1] if b.goals[-1].header.frame_id == "map" else None)
    expected = then(ON_MAP, (1.0, 0.0, math.pi))
    assert math.dist((goal.pose.position.x, goal.pose.position.y), expected[:2]) < 0.03
    assert abs(turn(2 * math.atan2(goal.pose.orientation.z, goal.pose.orientation.w) - expected[2])) < 0.03
    b.spin(lambda: b.me.count_subscribers("scan_masked") == 0)                  # it listens only while it needs the scan

    b.ordered = True
    b.let(0.5)
    done = b.end(b.go(DockRobot, to_the_station()))
    assert done.status == GoalStatus.STATUS_SUCCEEDED and done.result.success, done.result.error_msg
    assert b.robot.supplied and abs(b.robot.tail()[1]) < 0.006 and 0.010 < b.robot.hardest < 0.024
    assert b.behind and max(x for x, _, _ in b.behind) < 0.36
    assert b.stations and max(abs(x) for x, _, _ in b.stations) < 0.02 and max(abs(y) for _, y, _ in b.stations) < 0.015
    b.ordered = False
    state = b.spin(lambda: b.states[-1] if b.states[-1]["charging"] and b.states[-1]["docked"] else None)      # the station supplies it a moment earlier
    assert state["docked"] and state["supplied"] and not state["held"] and state["problem"] is None
    assert state["percentage"] == pytest.approx(60.0) and state["battery_c"] == 21.0 and state["minutes_left"] == pytest.approx(184, abs=1)
    b.spin(lambda: b.motion == "LOCKED")
    assert b.parted in ([], [True]) and [name for name, _ in b.asked].count("motion_stop_planned") <= 1
    b.parted.clear()
    kept = json.loads(b.file.read_text())
    assert kept["map"] == "home" and kept["nearer"] == pytest.approx(0.008, abs=0.006)
    assert math.dist(kept["pose"][:2], ON_MAP[:2]) < 0.03 and oct(os.stat(b.file).st_mode)[-3:] in ("644", "600", "664")

    b.ordered, b.stations = True, []
    b.let(0.5)
    done = b.end(b.go(UndockRobot))
    assert done.result.success, done.result.error_msg
    assert b.parted == [True] and [name for name, _ in b.asked].count("motion_enable") in (1, 2) and b.motion == "ENABLED"
    assert 0.77 < b.robot.true[0] < 0.85 and abs(b.robot.true[1]) < 0.03
    b.spin(lambda: not b.states[-1]["docked"] and not b.states[-1]["supplied"])
    assert b.module.wishes[-1] == (False, False)                                # the next robot, or this one, is charged again
    assert (True, True) in b.module.wishes and (True, False) not in b.module.wishes


def test_something_lies_in_front_of_the_station(bench):
    """Only the L2 sees it, for it is lower than the small LiDAR looks. What belongs to the station does not count."""
    b = bench()
    station = [(0.0, y, 0.09) for y in (-0.08, 0.0, 0.08)]
    b.lies = station + [(0.45, 0.10 + 0.05 * i, 0.10) for i in range(4)]
    b.let(0.3)
    handle = b.go(DockRobot, to_the_station())
    b.spin(lambda: b.words[-1:] == ["waits until the place is free"], 15.0)
    b.let(2.0)
    assert b.words[-1] == "waits until the place is free" and abs(turn(b.robot.true[2])) > 2.0
    b.lies = station
    b.spin(lambda: b.words[-1] == "turns round", 3.0)
    handle.cancel_goal_async()
    b.spin(lambda: b.words[-1] == "stopped: canceled")


def test_orders_it_does_not_take_and_orders_that_end(bench):
    b = bench()
    b.ordered = False
    b.let(0.5)
    assert b.go(DockRobot) is None                                              # nobody has given an order
    b.ordered = True
    b.let(0.5)
    wrong = DockRobot.Goal(use_dock_id=True)
    assert b.end(b.go(DockRobot, wrong)).result.error_code == 902
    lost = to_the_station()
    lost.dock_pose.header.frame_id = "moon"
    assert b.end(b.go(DockRobot, lost), 8.0).result.error_code == 902

    def moving():
        return b.command[0] > 0.02 or abs(b.command[1]) > 0.02
    running = b.go(DockRobot, to_the_station())
    b.spin(moving)
    assert b.go(DockRobot) is None                                              # one at a time
    canceled = running.cancel_goal_async()
    b.spin(canceled.done)
    assert b.end(running).status == GoalStatus.STATUS_CANCELED and b.command == (0.0, 0.0)
    running = b.go(DockRobot, to_the_station())
    b.spin(moving)
    b.ordered = False
    assert b.end(running, 4.0).result.error_code == 905 and "order" in b.words[-1]
    b.ordered = True
    b.let(0.5)
    running = b.go(DockRobot, to_the_station())
    b.spin(moving)
    other = Twist()
    other.linear.x = 0.123
    for _ in range(6):
        b.nav_pub.publish(other)
        b.let(0.05)
    assert b.end(running, 4.0).result.error_code == 905 and "somebody else steers" in b.words[-1]
    b.command = (0.0, 0.0)
    done = b.end(b.go(UndockRobot))
    assert done.result.success and b.asked == []                                # not docked: nothing to do


def test_no_station_in_front_and_one_of_another_map(bench):
    b = bench(things=room(with_station=False), look_s=1.5)
    b.file.write_text(json.dumps({"map": "home of others", "pose": [1.0, 2.0, 0.0], "nearer": None}))
    b.let(0.5)
    answer = b.ask_to_remember()
    assert not answer.success and "keine Ladestation zu sehen" in answer.message
    b.map(None)
    b.let(0.3)
    answer = b.ask_to_remember()
    assert not answer.success and "keine Karte" in answer.message
    assert b.end(b.go(DockRobot, to_the_station())).result.error_code == 904
    assert all(g.header.frame_id == "" for g in b.goals)


def test_by_hand_out_of_the_station(bench):
    """On a robot without a PMU, for the PMU locks the wheels here. Nobody calls /dock_leave then. The station is off before the contacts part,
    and it comes on again when the robot returns."""
    b = bench(at=DOCKED, pmu=False)
    b.spin(lambda: b.states and b.states[-1]["docked"] and b.states[-1]["charging"], 6.0)
    b.hand_pub.publish(Twist())                                                 # a pad that rests drives nobody
    b.let(0.3)
    assert b.robot.supplied
    go = Twist()
    go.linear.x = 0.05
    b.hand_pub.publish(go)
    b.spin(lambda: not b.robot.supplied, 0.5)
    b.let(0.5)
    assert b.robot.stop and b.parted == [True]
    for _ in range(80):
        b.command = (0.05, 0.0)
        b.let(0.05)
    b.command = (0.0, 0.0)
    b.spin(lambda: not b.robot.stop)
    assert not b.states[-1]["docked"] and b.robot.true[0] > 0.3


def test_a_touch_of_the_pad_does_not_end_the_charging_for_good(bench, monkeypatch):
    """The wheels are locked, so it does not move. Until it had gone 10 cm the station stayed off before, and the battery ran empty."""
    monkeypatch.setattr(docking_node, "STAYS", 1.0)
    b = bench(at=DOCKED)
    b.spin(lambda: b.states and b.states[-1]["docked"] and b.states[-1]["charging"], 6.0)
    go = Twist()
    go.linear.x = 0.05
    b.hand_pub.publish(go)
    b.spin(lambda: not b.robot.supplied, 0.5)
    b.let(0.5)
    assert b.robot.stop
    b.spin(lambda: b.robot.supplied, 5.0)
    assert not b.robot.stop and b.states[-1]["docked"]


def test_wheels_that_turn_without_anybody_asking_switch_it_off_as_well(bench):
    b = bench(at=DOCKED, pmu=False)
    b.spin(lambda: b.states and b.states[-1]["docked"], 6.0)
    b.let(0.5)
    b.command = (0.05, 0.0)
    b.spin(lambda: b.robot.stop, 2.0)
    assert b.robot.tail()[0] < 0.045


@pytest.mark.parametrize("percentage, settings, off", [(60.0, '{"stay_on": false}', True), (90.0, '{"stay_on": false}', False),
                                                       (60.0, '{"stay_on": true}', False), (60.0, "nonsense", False)])
def test_switches_itself_off_while_it_charges_if_the_app_says_so(bench, percentage, settings, off):
    b = bench(at=DOCKED, percentage=percentage, off_after_s=1.0)
    b.ordered = None
    b.settings_pub.publish(String(data=settings))
    b.spin(lambda: b.states and b.states[-1]["charging"], 6.0)
    b.let(4.0)
    assert [name for name, _ in b.asked].count("shutdown") == int(off)


def test_full(bench):
    b = bench(at=DOCKED, percentage=94.0, full_s=1.0)
    b.voltage = 41.35
    b.spin(lambda: b.states and b.states[-1]["charging"], 6.0)
    b.spin(lambda: b.states[-1]["held"] and not b.states[-1]["charging"] and b.states[-1]["supplied"], 6.0)
    assert b.module.wishes[-1] == (False, True) and b.states[-1]["problem"] is None
    b.robot.works = False                                                       # the station checks itself and supplies nothing meanwhile
    b.let(1.5)
    b.robot.works = True
    b.spin(lambda: b.robot.supplied, 3.0)
    b.let(1.2)
    assert b.module.wishes[-1] == (False, True) and b.states[-1]["held"] and b.states[-1]["problem"] is None
