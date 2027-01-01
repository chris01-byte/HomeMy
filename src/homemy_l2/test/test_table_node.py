"""The node that drives to a table and away again (contracts/ros/table-approach.md). Needs a sourced ROS 2 environment.

The way itself runs in the time of the virtual robot, through sensor, filter, and the whole protection."""

import errno
import gc
import math
import sys
import time
import types
from pathlib import Path

import pytest
from conftest import BODY_MODEL

try:
    import rclpy
    from action_msgs.msg import GoalStatus
    from geometry_msgs.msg import PolygonStamped, PoseStamped, TransformStamped, Twist
    from nav2_msgs.action import DockRobot, UndockRobot
    from rclpy.action import ActionClient
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.node import Node
    from rclpy.parameter import Parameter
    from rclpy.qos import DurabilityPolicy, QoSProfile
    from sensor_msgs.msg import LaserScan, PointCloud2
    from std_msgs.msg import Bool, Header, String
    from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster
except ImportError:
    pytest.skip("ROS 2 is not available", allow_module_level=True)

from homemy_l2 import filter_node, table_node
from homemy_l2.approach import Seen
from homemy_l2.drive import SCANNER, VirtualRobot
from homemy_l2.driver_node import to_stamp
from homemy_l2.edge_node import SURFACE, SURFACE_QOS
from homemy_l2.filter_node import cloud_message, seconds
from homemy_l2.latch import LatchLimits
from homemy_l2.robot_model import RobotModel, load_body
from homemy_l2.scene import Boxes, room, round_table, table
from test_edge import clouds
from test_newcomers import come as watched
from test_newcomers import person, scan
from test_space import STAND, at, beside, come

SMOOTHED = (0.12, 0.05, 0.25), (0.12, 0.30, 0.30, 0.60)     # velocity_smoother in nav2.yaml: speeds, and how fast they change


class Caller:
    """The node and somebody who gives it orders, as the mission manager will."""

    def __init__(self, tmp_path, **parameters):
        self.file = tmp_path / "table"
        self.node = table_node.TableNode(parameter_overrides=[
            Parameter(name, value=value) for name, value in dict(table_file=str(self.file), **parameters).items()])
        self.me, self.executor = rclpy.create_node("caller"), SingleThreadedExecutor()
        for node in (self.node, self.me):
            self.executor.add_node(node)
        self.order_pub, self.nav = self.me.create_publisher(Bool, table_node.TableNode.ORDER, 1), self.me.create_publisher(Twist, "cmd_vel_nav_raw", 1)
        self.moved = self.me.create_publisher(Header, "/homemy/localization/moved", 10)
        self.tf, self.fixed = TransformBroadcaster(self.me), StaticTransformBroadcaster(self.me)
        self.commands, self.states, self.feedback = [], [""], []           # the first state may still be on its way
        self.surfaces = []
        self.me.create_subscription(PoseStamped, SURFACE, self.surfaces.append, SURFACE_QOS)
        self.me.create_subscription(Twist, "cmd_vel_nav_raw", lambda m: self.commands.append((m.linear.x, m.angular.z)), 50)
        self.me.create_subscription(String, "table_approach/state", lambda m: self.states.append(m.data),
                                    QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.clients = {kind: ActionClient(self.me, kind, name) for kind, name in ((DockRobot, "table_approach"), (UndockRobot, "table_leave"))}
        self.ordered = True

    def spin(self, until, seconds=5.0, odometry=True):
        """In real time. The robot stands at x = -1.0 m, looking along x, unless its odometry is missing."""
        end = time.monotonic() + seconds
        while not until():
            assert time.monotonic() < end, self.states
            if odometry:
                self.position(-1.0, 0.0, 0.0, time.time())
            if self.ordered is not None:
                self.order_pub.publish(Bool(data=self.ordered))
            until_next = time.monotonic() + 0.02
            while time.monotonic() < until_next:
                self.executor.spin_once(timeout_sec=0.005)

    def position(self, x, y, yaw, stamp, send=None):
        msg = TransformStamped(child_frame_id="base_footprint")
        msg.header.frame_id, msg.header.stamp = "odom", to_stamp(stamp)
        msg.transform.translation.x, msg.transform.translation.y = float(x), float(y)
        msg.transform.rotation.z, msg.transform.rotation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        (send or self.tf.sendTransform)(msg)

    def ask(self, kind=DockRobot, x=0.15, y=0.0, z=0.0, frame="odom", **fields):
        """Sends a goal. Returns its handle, None if it was refused."""
        goal = kind.Goal(**fields)
        if kind is DockRobot:
            goal.use_dock_id, goal.navigate_to_staging_pose = fields.get("use_dock_id", False), False
            goal.dock_pose.header.frame_id, place = frame, goal.dock_pose.pose.position
            place.x, place.y, place.z = x, y, z
        assert self.clients[kind].wait_for_server(5)
        self.spin(lambda: not self.ordered or self.node._ordered())
        answer = self.clients[kind].send_goal_async(goal, feedback_callback=lambda f: self.feedback.append(f.feedback))
        self.spin(answer.done)
        return answer.result() if answer.result().accepted else None

    def result(self, goal, seconds=5.0, **how):
        found = goal.get_result_async()
        self.spin(found.done, seconds, **how)
        return found.result().status, found.result().result

    def crash(self):
        """The program is gone, but for its file. Call this before the next one starts: now and then the last state of the old one came after
        that of the new one, and a test was red (GitHub, 2027-01-01)."""
        self.executor.remove_node(self.node)
        Node.destroy_node(self.node)
        self.node.destroy_node = lambda: None

    def close(self):
        self.executor.shutdown()
        self.node.destroy_node()
        self.me.destroy_node()


@pytest.fixture
def caller(tmp_path):
    rclpy.init()
    made = []

    def make(**parameters):
        made.append(Caller(tmp_path, **parameters))
        return made[-1]

    yield make
    while made:
        made.pop().close()
    rclpy.shutdown()
    # The nodes hold each other in circles. Python took them away some time later, in the middle of the next test: its client had
    # found the old server too, and once it waited in vain for the new one after that (GitHub, 2026-12-27).
    gc.collect()


def laser(seen, stamp):
    """A scan as the topic scan_masked delivers it."""
    msg = LaserScan(angle_min=seen.angle_min, angle_increment=seen.increment, range_min=0.02, range_max=25.0, ranges=seen.ranges.tolist())
    msg.header.frame_id, msg.header.stamp = "laser", to_stamp(stamp)
    return msg


def drive(caller, robot, monkeypatch, kind, limit, **goal):
    """One goal in the time of the virtual robot, which stands in for sensors, protection, and drive."""

    class Clock:
        monotonic, time = staticmethod(lambda: 5e3 + robot.now), staticmethod(lambda: 1.8e9 + robot.now)

    node, smooth, robot.on_surroundings = caller.node, [0.0, 0.0], None
    monkeypatch.setattr(node.timer, "reset", lambda: None)                      # only this loop calls it
    handle = caller.ask(kind, **goal)
    assert handle, "refused"
    for program in (table_node, filter_node):
        monkeypatch.setattr(program, "time", Clock)
    node.started, node._ordered = Clock.monotonic(), lambda: True

    def surroundings(stamp, points, where):
        if node.goal:
            caller.position(*where, 1.8e9 + stamp, lambda m: node.buffer.set_transform(m, "wheels"))
            node._on_cloud(cloud_message(points, "base_footprint", to_stamp(1.8e9 + stamp)))

    mount = TransformStamped(child_frame_id="laser")
    mount.header.frame_id, mount.transform.rotation.w = "base_footprint", 1.0
    mount.transform.translation.x, mount.transform.translation.y, mount.transform.translation.z = SCANNER
    node.mount, robot.on_scan = mount.transform, lambda seen, where: node.goal and node._on_scan(laser(seen, 1.8e9 + seen.stamp))
    robot.on_surroundings, end, fastest = surroundings, robot.now + limit, [0.0, 0.0]
    while node.goal and robot.now < end:
        caller.position(*robot.believed, 1.8e9 + robot.now, lambda m: node.buffer.set_transform(m, "wheels"))
        node._step()
        for _ in range(3):
            caller.executor.spin_once(timeout_sec=0.0)                          # feedback, and its own commands come back
        wanted = node.sent[-1] if node.goal and node.sent else (0.0, 0.0)
        (ahead, back, turn), (up, down, turn_up, turn_down) = SMOOTHED
        for i, (want, low, high, faster, slower) in enumerate(((wanted[0], -back, ahead, up, down), (wanted[1], -turn, turn, turn_up, turn_down))):
            want, step = min(max(want, low), high), (faster if abs(wanted[i]) > abs(smooth[i]) else slower) * 0.05
            smooth[i] += min(max(want - smooth[i], -step), step)
        fastest = [min(fastest[0], robot.drivetrain.linear), max(fastest[1], robot.drivetrain.linear)]
        for _ in range(10):
            robot.step(*smooth)
        assert robot.gap(coarse=True) > 0.03
    monkeypatch.undo()
    del node._ordered
    status, result = caller.result(handle)
    return status, result, fastest


@pytest.mark.parametrize("crashes", [True, False])
def test_to_the_table_and_back_through_the_whole_protection(caller, monkeypatch, crashes):
    c, world = caller(), table(0.0) + room(4.0)
    robot = VirtualRobot(RobotModel(load_body(BODY_MODEL), None), world, Boxes(world), {}, x=-1.05, drift=(0.02, -0.02))
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    status, result, speeds = drive(c, robot, monkeypatch, DockRobot, 40, x=0.15, y=0.1)
    assert (status, result.success, result.error_code) == (GoalStatus.STATUS_SUCCEEDED, True, 0), result.error_msg
    assert -robot.x == pytest.approx(0.28, abs=0.015) and abs(math.degrees(robot.yaw)) < 2
    assert robot.y == pytest.approx(0.1, abs=0.07) and speeds[1] < 0.125 and not robot.latch.closed
    c.spin(lambda: c.states[-1].startswith("stands at the table") and {f.state for f in c.feedback} == {table_node.LOOKS, table_node.DRIVES})
    assert c.file.exists()
    # On the way the small LiDAR has seen where nothing stood. Whoever steps beside the robot now is new.
    newcomers = c.node.stands[2].newcomers
    assert len(newcomers.way) > 12 and not len(newcomers.look(robot.scanner.scan(robot._world(), robot.now)))
    robot.place(world, Boxes(world + person(robot.x - 0.05, robot.y - 0.65)))
    assert newcomers.look(robot.scanner.scan(robot._world(), robot.now))[:, 1].max() < -0.4
    robot.place(world, Boxes(world))
    # Whoever measures here for the arm hears which surface it is, and where.
    c.spin(lambda: c.surfaces and c.surfaces[-1].header.frame_id == "odom")
    place = c.surfaces[-1].pose.position
    assert (place.x, place.y, place.z) == (pytest.approx(0.0, abs=0.03), pytest.approx(0.1, abs=0.03), pytest.approx(0.75, abs=0.004))

    # The program crashes and is started again. It still knows the table. After a proper restart it looks what is ahead.
    if not crashes:
        c.file.unlink()
    c.crash()
    again = caller()
    assert again.node.table == (pytest.approx(c.node.table) if crashes else None)
    again.spin(lambda: again.surfaces)
    assert again.surfaces[-1].pose.position.z == (pytest.approx(place.z) if crashes else 0.0)
    status, result, speeds = drive(again, robot, monkeypatch, UndockRobot, 30, max_undocking_time=60.0)
    assert (status, result.success) == (GoalStatus.STATUS_SUCCEEDED, True), result.error_msg
    assert -robot.x == pytest.approx(0.68, abs=0.03) and speeds[0] > -0.055 and not again.file.exists()
    assert not crashes or again.surfaces[-1].header.frame_id        # the arm still measures this one before it swings

    # Once it is away there is nothing to leave any more.
    robot.wait(0.5)                                 # until it has rolled to a stop
    before = robot.x
    status, result, _ = drive(again, robot, monkeypatch, UndockRobot, 5)
    assert result.success and "no table" in result.error_msg and robot.x == pytest.approx(before, abs=0.001)


def before_a_round_table():
    """(robot, place of the object, how it stands). 1 m wide, the object 12 cm behind its edge and 25 degrees beside the way there."""
    world, (x, y) = round_table(0.0, 0.5) + room(4.0, ceiling=True), (0.5 - 0.38 * math.cos(0.44), 0.38 * math.sin(0.44))
    robot = VirtualRobot(RobotModel(load_body(BODY_MODEL), None), world, Boxes(world), {}, x=-1.05, drift=(0.02, -0.02))
    robot.y = y + 0.31 - 0.15                           # 15 cm beside the line that goes straight along x
    robot.believed = robot.x, robot.y, robot.yaw
    robot.track = [(0.0, *robot.believed)]
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]

    def before():
        """m to the edge, m that the object lies behind it and to the left, deg that the middle of the table lies to the left of the object"""
        c, s = math.cos(robot.yaw), math.sin(robot.yaw)
        edge = c * (0.5 - robot.x) - s * robot.y - 0.5
        return (edge, c * (x - robot.x) + s * (y - robot.y) - edge, c * (y - robot.y) - s * (x - robot.x),
                math.degrees(math.atan2(-y, 0.5 - x) - robot.yaw))

    return robot, dict(x=x, y=y, dock_type="rechts"), before


@pytest.mark.parametrize("failed, crashes", [(False, True), (True, False)])
def test_to_a_round_table_and_back_through_the_whole_protection(caller, monkeypatch, failed, crashes):
    """The robot stands square to a line that touches the table. If the arm did not get the object from there, it comes from where the
    middle of the table lies behind the object."""
    c, (robot, goal, before) = caller(), before_a_round_table()
    c.node.brought = (5e3, (goal["x"] + 0.05, goal["y"])) if failed else None
    status, result, _ = drive(c, robot, monkeypatch, DockRobot, 40, **goal)
    assert (status, result.success, result.error_code) == (GoalStatus.STATUS_SUCCEEDED, True, 0), result.error_msg
    edge, deep, aside, middle = before()
    assert (abs(middle) < 9 if failed else abs(middle) > 15) and c.node.brought[1] == pytest.approx((goal["x"], goal["y"]))
    assert edge == pytest.approx(0.28, abs=0.02) and 0.09 < deep < 0.2 and aside == pytest.approx(-0.31, abs=0.07) and not robot.latch.closed
    assert any("round, 9" in state for state in c.states)           # 1 m wide, it says 90 to 99 cm
    c.spin(lambda: c.surfaces and c.surfaces[-1].header.frame_id == "odom")
    place, turned = c.surfaces[-1].pose.position, 2 * math.asin(c.surfaces[-1].pose.orientation.z)
    # It tells of the line, not of the edge itself. There somebody would find nothing 0.3 m beside the object.
    assert math.cos(turned) * (place.x - robot.x) + math.sin(turned) * (place.y - robot.y) == pytest.approx(edge, abs=0.04)
    if not crashes:
        c.file.unlink()
    c.crash()
    again = caller()
    assert (again.node.table is not None) == crashes
    status, result, _ = drive(again, robot, monkeypatch, UndockRobot, 30, max_undocking_time=60.0)
    assert (status, result.success) == (GoalStatus.STATUS_SUCCEEDED, True), result.error_msg
    assert before()[0] == pytest.approx(0.68, abs=0.03) and not again.file.exists()


def standing_at(x, world, y=0.0):
    """A virtual robot that has driven to x, looking at the table, and whose latch lets it go straight back from there."""
    robot = VirtualRobot(RobotModel(load_body(BODY_MODEL), None), world, Boxes(world), {}, x=x, limits=LatchLimits(straight_back=0.45))
    robot.y = y
    robot.believed = robot.x, robot.y, robot.yaw
    robot.track = [(0.0, *robot.believed)]
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    return robot


def test_an_approach_that_begins_anew_right_at_the_table_goes_back_first(caller, monkeypatch):
    """The localization had restarted and did not know whether somebody had moved the robot. 0.35 m before the edge it turned
    to the object, which lay 41 degrees aside, was held askew by the protection, and the order failed."""
    c, world = caller(), table(0.0) + room(4.0)
    robot, turned, told, step = standing_at(-0.56, world, y=0.31), [], [], c.node._step

    def watched():
        run = c.node.run
        if run and not told and run.state == "creeps to the table" and robot.x > -0.36:
            told.append(robot.now)
            c.node._on_moved(Header(frame_id="unknown"))
            robot.latch.on_moved(False)
        elif told and robot.x > -0.55:
            turned.append(abs(math.degrees(robot.yaw)))
        step()

    monkeypatch.setattr(c.node, "_step", watched)
    monkeypatch.setattr(c.node.ahead_pub, "publish", lambda _: robot.latch.on_table_ahead(robot.now))
    status, result, _ = drive(c, robot, monkeypatch, DockRobot, 60, x=0.05, y=0.0, dock_type="rechts")
    assert told and (status, result.success) == (GoalStatus.STATUS_SUCCEEDED, True), result.error_msg
    assert max(turned) < 4 and -robot.x == pytest.approx(0.28, abs=0.02)


def test_says_that_a_chair_stands_before_the_table(caller, monkeypatch):
    """With a code of its own, for the app tells the person to move it. As soon as it is gone the same order works."""
    chair = [((-0.30, 0.10, 0.43), (0.10, 0.50, 0.46)), ((-0.30, 0.10, 0.46), (-0.27, 0.50, 0.90))]
    c, robot = caller(), standing_at(-1.2, table(0.0) + room(4.0) + chair, y=0.31)
    status, result, _ = drive(c, robot, monkeypatch, DockRobot, 20, x=0.15, y=0.0, dock_type="rechts")
    assert (status, result.error_code) == (GoalStatus.STATUS_ABORTED, 907) and result.error_msg == "something stands in front of the edge"


def test_a_table_that_it_has_left_is_forgotten_even_if_there_was_no_room_for_more(caller, monkeypatch):
    """A chair 24 cm behind it: it is away from 0.47 m on. The next order must not find that it still stands too close."""
    chair = ((-1.05, -0.2, 0.0), (-0.75, 0.2, 0.9))
    c, world = caller(), table(0.0) + [chair] + room(4.0)
    robot = standing_at(-0.28, world)
    monkeypatch.setattr(c.node.ahead_pub, "publish", lambda _: robot.latch.on_table_ahead(robot.now))
    _, result, _ = drive(c, robot, monkeypatch, UndockRobot, 30, max_undocking_time=60.0)
    assert result.success and "hanging arms" in result.error_msg and 0.45 < -robot.x < 0.55
    assert c.node.table is None and not c.file.exists()


def test_is_not_held_up_by_a_table_beside_which_its_way_back_leads(caller, monkeypatch):
    """It has come past the end of a table and turned to it on the spot, 36 cm before the edge. Its way back turns it away again and leads
    past the end of the table. By the edge it was no further away then: it waited three times for a minute, knew that edge from then on,
    and the next order waited as long (homes of others, w5_4, 2026-12-29)."""
    c, robot = caller(), standing_at(-0.27, table(0.0) + room(4.0), y=1.40)
    robot.yaw = math.radians(-90.0)
    robot.believed = robot.x, robot.y, robot.yaw
    for speeds, seconds in (((0.08, 0.0), 6.6), ((0.0, 0.0), 0.5), ((0.0, 0.2), 7.8), ((0.0, 0.0), 0.5)):
        for _ in range(round(seconds / 0.005)):
            robot.step(*speeds)
    assert abs(math.degrees(robot.yaw)) < 6 and robot.x == pytest.approx(-0.36, abs=0.03) and robot.y == pytest.approx(0.78, abs=0.05)
    monkeypatch.setattr(c.node.ahead_pub, "publish", lambda _: robot.latch.on_table_ahead(robot.now))
    began, known, remember = robot.now, [], c.node._remember
    monkeypatch.setattr(c.node, "_remember", lambda: (remember(), known.append(c.node.table)))
    status, result, _ = drive(c, robot, monkeypatch, UndockRobot, 30, max_undocking_time=60.0)
    assert (status, result.success) == (GoalStatus.STATUS_SUCCEEDED, True), c.states
    assert robot.now - began < 15 and c.states.count("looks whether it stands at a table") > 1, (robot.now - began, c.states)
    assert len(known) > 2 and not any(known) and not c.file.exists()


def test_the_position_may_come_after_the_frame_of_the_place(caller):
    """Every goal builds a new listener. With map -> odom there first, the approach failed after 0.1 s: "no position"."""
    c = caller()
    c.fixed.sendTransform(_turned("odom", "map", 0.0, 0.0, 0.0))
    c.spin(c.node._ordered, odometry=False)
    goal = DockRobot.Goal(use_dock_id=False, navigate_to_staging_pose=False)
    goal.dock_pose.header.frame_id, goal.dock_pose.pose.position.x = "map", 0.15
    assert c.clients[DockRobot].wait_for_server(5)
    c.clients[DockRobot].send_goal_async(goal)
    c.spin(lambda: c.node.run, odometry=False)
    end = time.monotonic() + 0.5
    c.spin(lambda: time.monotonic() > end, odometry=False)
    assert c.node.goal and set(c.commands) == {(0.0, 0.0)}
    end = time.monotonic() + 0.5
    c.spin(lambda: time.monotonic() > end)
    assert c.node.goal and c.states[-1] == "looks for the edge"


@pytest.fixture
def arm(monkeypatch):
    """A stand-in for the arm's package. arm(None): it is there, but broken. Without abstellen it is an older one."""
    def bind(bester, **abstellen):
        def broken(*_):
            raise FileNotFoundError("standplatz.yaml")

        rule = types.SimpleNamespace(bester=bester or broken, spielraum=lambda *_: 0.05, **abstellen)
        for name, module in (("roboterarm_planning", types.ModuleType("roboterarm_planning")), ("roboterarm_planning.standplatz", rule)):
            monkeypatch.setitem(sys.modules, name, module)
    return bind


def test_asks_the_arm_where_to_stand_and_says_what_it_cannot_reach(caller, arm):
    arm(lambda height, depth: 0.43 if 0.04 <= depth <= 0.20 else None)
    c = caller()
    goal = c.ask(x=0.40, dock_type="rechts")
    c.spin(lambda: c.node.run)
    run, now = c.node.run, time.monotonic()
    assert run.rule(0.92, 0.10) == 0.43
    c.node._drive = lambda *_: table_node.TableNode._drive(c.node, time.monotonic(), (-0.50, 0.31, 0.0))
    run.track.seen.extend([Seen(now + 5.0, 0.0, (0.0, 0.31), 0.92)] * 4)                   # the edge at x = 0, measured from 0.50 m
    run.top_at, run.cloud_at = now, now + 5.0
    run._go("checks the place", now)
    status, result = c.result(goal)
    assert (status, result.error_code) == (GoalStatus.STATUS_ABORTED, table_node.OUT_OF_REACH), result.error_msg
    assert "40 cm behind the edge" in result.error_msg


def puts_down(height):
    """As roboterarm_planning/standplatz.py: from so many m before the edge, so many m behind it."""
    return (0.42, (0.05, 0.14)) if 0.60 <= height <= 0.95 else None


@pytest.mark.parametrize("dock_type, side", [("rechts abstellen", -1), ("links abstellen", 1)])
def test_asks_the_arm_from_where_it_puts_something_down(caller, arm, dock_type, side):
    arm(lambda *_: 0.28, abstellen=puts_down)
    c = caller()
    c.ask(dock_type=dock_type, z=0.56)              # the height is known to 5 cm, and the arm puts things down from 0.60 m on
    c.spin(lambda: c.node.run)
    run = c.node.run
    assert run.puts_down and run.side == side and (run.rule(0.75, 0.10), run.rule(0.75, 0.20), run.rule(0.57, 0.10)) == (0.42, None, None)
    assert c.node.finder.height == pytest.approx(0.60)


@pytest.mark.parametrize("rule, z, code, why", [
    (dict(abstellen=puts_down), 0.50, table_node.NO_EDGE, "0.50 m high, the arm works from 0.60 to 0.93 m"), ({}, 0.75, table_node.NOT_VALID, "too old")])
def test_says_at_once_that_nothing_can_be_put_down(caller, arm, rule, z, code, why):
    """With an older package of the arm it goes on driving to where the arm takes something."""
    arm(lambda *_: 0.28, **rule)
    c = caller()
    status, result = c.result(c.ask(z=z, dock_type="links abstellen"))
    assert (status, result.error_code) == (GoalStatus.STATUS_ABORTED, code) and why in result.error_msg
    c.ask(z=0.75, dock_type="links")
    c.spin(lambda: c.node.run)
    assert not c.node.run.puts_down and c.node.run.rule(0.75, 0.10) == 0.28


def test_puts_something_down_from_further_away_through_the_whole_protection(caller, monkeypatch, arm):
    arm(lambda *_: 0.28, abstellen=puts_down)
    c, world = caller(), table(0.0) + room(4.0, ceiling=True)
    robot = VirtualRobot(RobotModel(load_body(BODY_MODEL), None), world, Boxes(world), {}, x=-1.05, drift=(0.02, -0.02))
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    status, result, _ = drive(c, robot, monkeypatch, DockRobot, 60, x=0.10, y=-0.31, dock_type="rechts abstellen")
    assert (status, result.success, result.error_code) == (GoalStatus.STATUS_SUCCEEDED, True, 0), result.error_msg
    assert -robot.x == pytest.approx(0.42, abs=0.02) and robot.y == pytest.approx(0.0, abs=0.06) and not robot.latch.closed
    c.spin(lambda: c.surfaces and c.surfaces[-1].header.frame_id == "odom")
    assert c.surfaces[-1].pose.position.z == pytest.approx(0.75, abs=0.004)


@pytest.mark.parametrize("installed", [False, True])
def test_without_the_rule_of_the_arm_it_does_what_it_did_before(caller, arm, monkeypatch, installed):
    if installed:
        arm(None)                                   # its table is missing
    else:
        monkeypatch.setitem(sys.modules, "roboterarm_planning", None)
    c = caller()
    assert c.node.rule is None and c.node.rule_to_put_down is None
    c.ask()
    c.spin(lambda: c.node.run)
    assert c.node.run.stand == 0.28


def test_tells_the_arm_how_much_room_is_beside_the_robot(caller):
    """A cupboard door stands open on the right. The arm asks once it stands, and counts what was measured after that."""
    scene, c, told, why = table(0.0) + beside("door", 0.55, -1), caller(), [], []
    c.me.create_subscription(String, "l2/table_space/state", lambda m: why.append(m.data), 10)
    c.spin(lambda: why and why[-1] == "stands at no table to which it has driven itself")
    way, now = come(scene, edge=(-1.0 + STAND, 0.0), when=time.monotonic()), clouds(at(-STAND, scene), number=8)
    way.newcomers = watched(scene, edge=(-1.0 + STAND, 0.0))
    c.node.stands = (-1.0, 0.0, 0.0), STAND, way
    c.node._watch(True)
    mount = TransformStamped(child_frame_id="laser")
    mount.header.frame_id, mount.transform.rotation.w = "base_footprint", 1.0
    mount.transform.translation.x, mount.transform.translation.y, mount.transform.translation.z = SCANNER
    c.fixed.sendTransform(mount)
    pub, asked = c.me.create_publisher(PointCloud2, "l2/surroundings", 5), time.time()
    scans = c.me.create_publisher(LaserScan, "scan_masked", 5)
    c.me.create_subscription(PolygonStamped, "l2/table_space", told.append, 10)
    c.spin(lambda: pub.get_subscription_count() and scans.get_subscription_count())

    def look(x, number, people=()):
        """So many clouds and scans, the robot standing at x. people: legs beside it; None: the small LiDAR has failed."""
        for points in (now * 3)[:number]:
            stamp = time.time()
            c.position(x, 0.0, 0.0, stamp)
            if people is not None:
                scans.publish(laser(scan(scene + list(people), -STAND, 0.0), stamp))
            pub.publish(cloud_message(points, "base_footprint", to_stamp(stamp)))
            end = time.monotonic() + 0.06
            c.spin(lambda: time.monotonic() > end, odometry=False)

    def corners():
        return [(p.x, p.y) for p in told[-1].polygon.points]

    look(-1.0, 12)
    assert len(told) >= 3 and why[-1] == "ok" and all(seconds(m.header.stamp) >= asked and m.header.frame_id == "base_footprint" for m in told)
    x, y = zip(*((p.x, p.y) for p in told[-1].polygon.points))
    assert len(x) == 4 and max(y) == pytest.approx(0.80) and 0.52 < -min(y) <= 0.55
    assert max(x) == pytest.approx(STAND) and min(x) == pytest.approx(-0.51, abs=0.03)
    # Somebody steps to its left and goes away again. Then the small LiDAR fails, and nobody would see that any more.
    look(-1.0, 8, person(-STAND - 0.05, 0.75, 90))
    assert why[-1] == "ok, but somebody has stepped beside the robot" and 0.40 < max(y for _, y in corners()) < 0.60
    assert min(y for _, y in corners()) == pytest.approx(min(y), abs=0.02) and min(x for x, _ in corners()) == pytest.approx(min(x), abs=0.03)
    for i in range(1, 7):
        look(-1.0, 1, person(-STAND - 0.05, 0.75 + 0.2 * i, 90))
    look(-1.0, 5)
    assert why[-1] == "ok" and max(y for _, y in corners()) == pytest.approx(0.80)
    c.node.scan_at -= 2
    before = len(told)
    look(-1.0, 4, None)
    assert "nobody sees who steps beside" in why[-1] and len(told) <= before + 1
    look(-1.0, 6)
    assert why[-1] == "ok"
    seen, before = list(way.way), len(told)
    way.way.clear()
    way.way.extend((where, points, when - 400) for where, points, when in seen)     # after more than 5 minutes that counts no more,
    c.node.looked_at -= 30                                                          # also while somebody goes on asking
    look(-1.0, 6)
    assert why[-1] == "nobody has looked beside the robot" and len(told) <= before + 1
    look(-0.96, 8)                                  # nobody knows what is beside it there
    assert why[-1] == "the robot has moved" and len(told) <= before + 1
    c.ask()
    c.spin(lambda: c.node.goal)
    assert c.node.stands is None and not c.node.asked


def test_a_full_disk_does_not_end_an_order(caller, monkeypatch):
    """The file helps only after a crash, and writing it was one: the program ended, and nobody ever answered the goal."""
    def full(path, *_):
        path.open("w").close()
        raise OSError(errno.ENOSPC, "No space left on device")

    c = caller()
    goal = c.ask()
    c.spin(lambda: c.node.run)
    c.node.run.track.seen.extend([Seen(time.monotonic(), 0.0, (-0.45, 0.0), 0.75)] * 4)         # an edge 0.55 m ahead
    monkeypatch.setattr(Path, "write_text", full)
    goal.cancel_goal_async()
    status, _ = c.result(goal)
    assert status == GoalStatus.STATUS_CANCELED and c.node.table and not c.file.exists()


@pytest.mark.parametrize("word", ["moved", "unknown"])
def test_forgets_the_table_when_somebody_may_have_moved_the_robot(caller, word):
    """By its wheels it still stood there, and without a table ahead it would have gone back all the same."""
    c = caller()
    c.node.table = 0.0, -0.7, 0.0, 0.75             # 0.30 m ahead
    c.node._tell_the_surface(c.node.table)
    c.spin(lambda: c.surfaces and c.surfaces[-1].pose.position.z == 0.75)
    c.file.write_text("the same")
    c.ask(UndockRobot, max_undocking_time=60.0)
    c.spin(lambda: c.states[-1] == "goes back")
    c.moved.publish(Header(frame_id=word))
    c.spin(lambda: c.states[-1] == "looks whether it stands at a table" and not c.surfaces[-1].header.frame_id)
    assert c.node.table is None and not c.file.exists()


def test_refuses_without_an_order_and_while_it_is_busy(caller):
    c = caller()
    c.ordered = False
    c.spin(lambda: c.order_pub.get_subscription_count())
    assert c.ask() is None
    c.ordered = True
    c.spin(c.node._ordered)
    first = c.ask()
    assert first and c.ask() is None and c.ask(UndockRobot) is None
    c.ordered = False                               # an emergency stop: the mission manager ends the order
    status, result = c.result(first)
    assert (status, result.error_code) == (GoalStatus.STATUS_ABORTED, table_node.NOT_ARRIVED) and "order" in result.error_msg
    assert c.commands[-1] == (0.0, 0.0)
    count, end = len(c.commands), time.monotonic() + 0.5
    c.ordered = True                                # the next order does not bring it back
    c.spin(lambda: time.monotonic() > end)
    assert len(c.commands) == count and c.node.goal is None


def test_an_order_that_nobody_confirms_any_more_ends_it(caller):
    c = caller()
    goal, c.ordered = c.ask(), None
    status, result = c.result(goal)
    assert status == GoalStatus.STATUS_ABORTED and "order" in result.error_msg


def test_remembers_what_it_saw_on_the_last_way_if_it_has_stayed_there(caller):
    """The next try begins 0.68 m before the edge. From there it sees too little behind its shoulders, and the arm refuses again.
    And if it stood at the place of this object already, it shall go to a round table from another side."""
    c, ways, agains = caller(), [], []

    def begin(x=0.15):
        goal = c.ask(x=x)
        c.spin(lambda: c.node.run and not c.node.recalls)
        ways.append(c.node.run.space)
        agains.append(c.node.run.again)
        goal.cancel_goal_async()
        c.result(goal)

    begin()
    begin()                                             # it has not moved since
    c.node.brought = time.monotonic(), (0.15, 0.0)      # now as if it had arrived
    begin(0.25)                                         # there the arm has seen it
    begin(0.55)                                         # another object
    c.moved.publish(Header(frame_id="unknown"))         # but perhaps somebody has moved it
    c.spin(lambda: c.node.ended is None)
    begin()
    position = c.position
    c.position = lambda x, *where, **how: position(x + 0.1, *where, **how)      # it has been somewhere else
    c.node.brought = time.monotonic(), (0.15, 0.0)
    begin()                                             # Nav2 has brought it to where it began the first time
    c.node.ended = c.node.ended[0] - 300, c.node.ended[1]       # a long time ago
    c.node.brought = c.node.brought[0] - 700, c.node.brought[1]
    begin()
    first, again, seen, other, unknown, elsewhere, later = ways
    assert again is first and seen is first and other is first and len({id(way) for way in (first, unknown, elsewhere, later)}) == 4
    assert agains == [False, False, True, False, False, True, False]


def test_says_with_every_command_that_it_needs_no_map(caller):
    """Beside an open cupboard door the position on the map was trusted no longer, and the motion gate let the robot neither on nor
    away (whole software, 2026-12-27)."""
    c, steers = caller(), []
    c.me.create_subscription(Bool, "table_approach/steers", lambda m: steers.append((time.monotonic(), m.data)), 50)
    for kind in (DockRobot, UndockRobot):
        steers.clear()
        goal = c.ask(kind)
        c.spin(lambda: len(steers) > 20)
        assert all(data for _, data in steers) and steers[-1][0] - steers[0][0] < 2.0
        goal.cancel_goal_async()
        c.result(goal)
        ended = time.monotonic() + 0.1                  # the last one may still be on its way
        c.spin(lambda: time.monotonic() > ended + 0.4)
        assert steers[-1][0] < ended


def test_can_be_canceled(caller):
    c = caller()
    goal = c.ask()
    c.spin(lambda: c.states[-1] == "looks for the edge")
    goal.cancel_goal_async()
    status, result = c.result(goal)
    assert status == GoalStatus.STATUS_CANCELED and not result.success
    c.spin(lambda: c.states[-1] == "stopped: canceled" and c.commands[-1] == (0.0, 0.0))
    assert c.ask()                                  # free for the next one


def test_gives_way_to_somebody_else_but_not_to_zeros(caller):
    c = caller()
    goal = c.ask()
    c.spin(lambda: c.states[-1] == "looks for the edge")
    for _ in range(10):
        c.nav.publish(Twist())                      # as the Nav2 controller does at the end of its way
    end = time.monotonic() + 0.4
    c.spin(lambda: time.monotonic() > end)
    assert c.node.goal
    other = Twist()
    other.linear.x = 0.07
    for _ in range(5):
        c.nav.publish(other)
    status, result = c.result(goal)
    assert result.error_code == table_node.NOT_ARRIVED and "somebody else" in result.error_msg


@pytest.mark.parametrize("wrong, why", [
    (dict(dock_type="mitte"), "dock_type"), (dict(dock_type=" abstellen"), "dock_type"), (dict(use_dock_id=True), "use_dock_id"), (dict(frame=""), "frame"), (dict(x=math.nan), "finite")])
def test_says_what_is_wrong_with_a_goal(caller, wrong, why):
    c = caller()
    status, result = c.result(c.ask(**wrong))
    assert (status, result.error_code) == (GoalStatus.STATUS_ABORTED, table_node.NOT_VALID) and why in result.error_msg


def test_the_place_may_be_given_in_any_frame(caller):
    c = caller()
    c.fixed.sendTransform(_turned("odom", "map", 1.0, 2.0, math.pi / 2))
    c.ask(frame="map", x=0.5, y=0.25, dock_type="links")
    c.spin(lambda: c.node.run)
    assert c.node.run.object_at == pytest.approx((1.0 - 0.25, 2.0 + 0.5)) and c.node.run.shoulder > 0


@pytest.mark.parametrize("frame, z, height", [("odom", 0.62, 0.62), ("odom", 0.0, None), ("camera", -0.60, 0.60), ("odom", 0.52, 0.55), ("odom", 0.81, 0.79)])
def test_the_place_may_have_the_height_of_its_surface(caller, frame, z, height):
    """In a shelf there are several, one above the other. It is known to 5 cm. 0: nobody knows it."""
    c = caller()
    lifted = _turned("odom", "camera", 0.0, 0.0, 0.0)
    lifted.transform.translation.z = 1.20
    c.fixed.sendTransform(lifted)
    c.ask(frame=frame, z=z)
    c.spin(lambda: c.node.run)
    assert c.node.finder.height == (height and pytest.approx(height))
    c.node._on_moved(Header(frame_id="moved"))      # first it looks whether it stands at any table, and that may have another height
    c.spin(lambda: c.node.run)
    assert c.node.finder.height is None


@pytest.mark.parametrize("z", [0.30, 1.40, -0.10])
def test_says_at_once_that_the_arm_does_not_work_at_that_height(caller, z):
    c = caller()
    status, result = c.result(c.ask(z=z))
    assert (status, result.error_code) == (GoalStatus.STATUS_ABORTED, table_node.NO_EDGE) and f"{z:.2f} m high" in result.error_msg
    assert set(c.commands) <= {(0.0, 0.0)}


def test_stands_without_a_position_and_gives_up_in_the_end(caller):
    c = caller(patience=2.0)
    goal = c.ask()
    c.spin(lambda: c.node.run)
    c.commands.clear()
    status, result = c.result(goal, odometry=False)
    assert result.error_code == table_node.NOT_ARRIVED and result.error_msg == "no position"
    assert set(c.commands) == {(0.0, 0.0)}


def test_goes_on_when_the_clock_is_set_back(caller):
    """Its timer would stand still for as long. Here the clock stands still: use_sim_time, and nobody sends /clock."""
    c = caller(use_sim_time=True)
    c.ask()
    c.spin(lambda: c.node.run)
    c.commands.clear()
    end = time.monotonic() + 1.0
    c.spin(lambda: time.monotonic() > end)
    assert 15 <= len(c.commands) <= 25


def _turned(parent, child, x, y, yaw):
    msg = TransformStamped(child_frame_id=child)
    msg.header.frame_id = parent
    msg.transform.translation.x, msg.transform.translation.y = x, y
    msg.transform.rotation.z, msg.transform.rotation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    return msg
