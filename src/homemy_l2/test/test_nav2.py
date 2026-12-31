"""Costmap, collision monitor and latch with Nav2's own programs. Needs Nav2 and takes about a minute."""

import errno
import math
import subprocess
import time
from pathlib import Path

import numpy as np
import pytest
import yaml
from conftest import BODY_MODEL
from eyes import Eyes, place

try:
    import rclpy
    from ament_index_python.packages import PackageNotFoundError, get_package_prefix
    from geometry_msgs.msg import TransformStamped, Twist
    from nav2_msgs.msg import CollisionMonitorState
    from nav_msgs.msg import OccupancyGrid
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.parameter import Parameter
    from rclpy.qos import DurabilityPolicy, QoSProfile
    from sensor_msgs.msg import JointState, PointCloud2
    from std_msgs.msg import Bool, Header
    from std_srvs.srv import Trigger
    from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster
    PROGRAMS = [Path(get_package_prefix(p)) / "lib" / p / n for p, n in (
        ("nav2_costmap_2d", "nav2_costmap_2d"), ("nav2_collision_monitor", "collision_monitor"),
        ("nav2_lifecycle_manager", "lifecycle_manager"))]
except ImportError:
    pytest.skip("ROS 2 with Nav2 is not available", allow_module_level=True)
except PackageNotFoundError as error:
    pytest.skip(f"Nav2 is not available: {error}", allow_module_level=True)

from homemy_l2.drive import ODOMETRY, STEP, Drivetrain, Scanner, VirtualRobot, start_gap
from homemy_l2.driver_node import to_stamp
from homemy_l2.filter_node import ARMS_FREE as NAMES
from homemy_l2.filter_node import cloud_message
from homemy_l2.frames import Pose, quaternion_wxyz, rpy
from homemy_l2.governor_node import SpeedGovernor
from homemy_l2.latch_node import StopLatch
from homemy_l2.robot_model import RobotModel, load_body
from homemy_l2.scene import Boxes, room, table
from homemy_l2.zones import FRONT

CONFIG = Path(__file__).resolve().parents[1] / "config" / "nav2_l2.yaml"
WALLS = room(3.0, 2.5, 2.5) + [((-2.5, -2.5, 2.5), (3.0, 2.5, 2.6))]       # and a ceiling


ARMS_FREE = (0.8, 1.3, 1.3)     # what the filter reports for arms with nothing around them


STILL, LATE = 0.15, 0.45        # s that this computer stood still, or that a cloud was old when it came. In 40 drives with nothing else running 0.05 and 0.32 at most


def with_room(boxes=()):
    return Boxes(list(boxes) + WALLS)


class World:
    """A robot in the odom frame that sees its surroundings through the synthetic L2 and the filter."""

    def __init__(self, in_use):
        self.start, self.yaw, self.rate, self.since = time.time(), 0.0, 0.0, 0.0
        self.x, self.drivetrain, self.stepped, self.next_wheels = 0.0, None, 0.0, 0.0
        self.arms, self.eyes = ARMS_FREE, Eyes(self.start, BODY_MODEL)
        self.stood_still, self.latest = 0.0, 0.0            # s, the longest pause of this computer and the oldest new cloud
        self.node = rclpy.create_node("world")
        self.moving, self.fixed = TransformBroadcaster(self.node), StaticTransformBroadcaster(self.node)
        self.fixed.sendTransform(self._transform("base_footprint", "l2_lidar", Pose.mounted()))
        pub, sub = self.node.create_publisher, self.node.create_subscription
        self.near = pub(PointCloud2, "/l2/obstacles_near", 5)
        self.obstacles, self.clearing = pub(PointCloud2, "/l2/obstacles", 5), pub(PointCloud2, "/l2/clearing", 5)
        self.planner, self.direct = pub(Twist, "cmd_vel_smoothed", 1), pub(Twist, "cmd_vel_limited", 1)
        self.request = self.direct                          # past the governor, to try the stop behind it
        self.arms_free = pub(JointState, "l2/arms_free", 5)
        self.release = self.node.create_client(Trigger, "stop_latch/release")
        self.map, self.monitored, self.protected, self.stops = None, [], [], []
        sub(OccupancyGrid, "/costmap", lambda m: setattr(self, "map", m),
            QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        sub(Twist, "cmd_vel_monitored", lambda m: self.monitored.append(m.linear.x), 10)
        sub(Twist, "cmd_vel_protected", self.on_protected, 10)
        sub(CollisionMonitorState, "collision_monitor_state",
            lambda m: self.stops.append((m.action_type, m.polygon_name)), 10)
        self.latch = StopLatch(parameter_overrides=[Parameter("in_use_file", value=str(in_use))])
        self.governor = SpeedGovernor()
        self.executor = SingleThreadedExecutor()
        for node in (self.node, self.latch, self.governor):
            self.executor.add_node(node)

    def on_protected(self, msg):
        self.protected.append((msg.linear.x, msg.angular.z))
        if self.drivetrain:
            self.drivetrain.command(msg.linear.x, msg.angular.z, time.time() - self.start)

    def put(self, x):
        """Somewhere else at once, which no real robot does: the memory of the filter begins anew."""
        self.x = x
        self.run(0.3)                       # the cloud that belongs to both places
        self.eyes.tell("forget")

    def anew(self):
        """As at the beginning of every test."""
        self.arms = ARMS_FREE
        self.show(with_room(), clouds=True, scanner=False)
        self.x, self.drivetrain = 0.0, None
        self.put(0.0)
        self.request = self.direct
        self.run(1.5)                   # sees an empty room again, which clears the map in front

    def turn(self, rate):
        """Turn on the spot from now on, rad/s."""
        now = time.time() - self.start
        self.yaw, self.rate, self.since = self.yaw + self.rate * (now - self.since), rate, now

    def show(self, scene=None, clouds=None, scanner=None):
        """Other surroundings from now on, clouds or none, and the STL-27L in the base if a test wants it."""
        for what, value in (("scene", scene), ("clouds", clouds), ("scanner", scanner)):
            if value is not None:
                self.eyes.tell(what, value)

    def _at(self, now):
        return now, self.x, self.drivetrain.linear if self.drivetrain else 0.0, self.yaw, self.since, self.rate

    def _roll(self, now):
        """Straight ahead with a virtual drivetrain that follows the commands behind the latch."""
        if self.drivetrain:
            while self.stepped < now:
                self.stepped += STEP
                self.x += self.drivetrain.step(self.stepped, STEP)[0] * STEP

    def drive_until_stop(self, speed, start):
        """x of the base's front once the robot stands."""
        self.x, self.drivetrain, self.stepped = start, Drivetrain(), time.time() - self.start
        try:
            self.until(lambda: self.latch.latch.closed and self.drivetrain.linear == 0, 12, speed=speed)
            return self.x + FRONT
        finally:
            self.x, self.drivetrain = 0.0, None

    def _transform(self, parent, child, pose):
        t = TransformStamped(child_frame_id=child)
        t.header.frame_id, t.header.stamp = parent, to_stamp(time.time())
        v, q = t.transform.translation, t.transform.rotation
        v.x, v.y, v.z = (float(c) for c in pose.position)
        q.w, q.x, q.y, q.z = (float(c) for c in quaternion_wxyz(pose.rotation))
        return t

    def run(self, seconds, speed=None, turning=0.0, end_when=lambda: False):
        """Let time pass. speed: request to move at 20 Hz; the robot itself moves only through turn()."""
        before = time.time()
        end, command = before + seconds, 0.0
        while not end_when() and (now := time.time()) < end:
            self.stood_still, before = max(self.stood_still, now - before), now
            self._roll(now - self.start)
            self.eyes.tell("at", self._at(now - self.start))
            if now >= self.next_wheels:                 # as rarely as the real drive: the monitor waits for them
                self.next_wheels = now + ODOMETRY
                x, y, yaw = place(self._at(now - self.start), now - self.start)
                self.moving.sendTransform(self._transform("odom", "base_footprint", Pose(rpy(0, 0, yaw), [x, y, 0])))
            if now >= command:
                command = now + 0.05
                if speed is not None:
                    msg = Twist()
                    msg.linear.x, msg.angular.z = speed, turning
                    self.request.publish(msg)
            for stamp, obstacles, near, clearing, back in self.eyes.seen():
                self.latest = max(self.latest, now - stamp)
                for pub, part in ((self.obstacles, obstacles), (self.near, near), (self.clearing, clearing)):
                    pub.publish(cloud_message(part, "base_footprint", to_stamp(stamp)))
                if self.arms:
                    msg = JointState(name=list(NAMES), position=[*self.arms, 1.3, 1.3, back])
                    msg.header.stamp = to_stamp(stamp)
                    self.arms_free.publish(msg)
            for _ in range(3):              # one message a round would let them pile up
                self.executor.spin_once(timeout_sec=0.002)

    def until(self, condition, limit, **kwargs):
        """Seconds until then. In steps of 0.1 s it was up to that much too long, and a stop after 0.54 s seemed to take more than 0.6."""
        start = time.time()
        self.run(limit, end_when=condition, **kwargs)
        assert condition(), "waited too long"
        return time.time() - start

    def cost(self, x0, x1, y0, y1):
        """Highest cost in every column of the costmap between y0 and y1, for x0 to x1 in odom."""
        info = self.map.info
        grid = np.array(self.map.data, int).reshape(info.height, info.width)
        i = [int(round((v - o) / info.resolution)) for v, o in
             ((x0, info.origin.position.x), (x1, info.origin.position.x), (y0, info.origin.position.y),
              (y1, info.origin.position.y))]
        return grid[i[2]:i[3], i[0]:i[1]]

    def ask_release(self):
        future = self.release.call_async(Trigger.Request())
        self.until(future.done, 3)
        return future.result().success, future.result().message

    def open_latch(self):
        self.run(1.0)
        assert self.ask_release() == (True, "released")

    def calmly(self, drive, tries=3):
        """drive(), and once more if it fails while this computer stood still: what comes late then says nothing about the robot.

        On a computer that ran through, the first failure counts. On GitHub's a stop took 0.65 s once instead of 0.60 (2026-12-31).
        """
        for left in reversed(range(tries)):
            self.stood_still = self.latest = 0.0
            try:
                return drive()
            except AssertionError:
                if not left or self.stood_still < STILL and self.latest < LATE:
                    raise
                print(f"once more: stood still for {self.stood_still:.2f} s, oldest cloud {self.latest:.2f} s")
                self.anew()

    def passes(self, speed, turning=0.0):
        """Does a request of this speed reach the drive?"""
        self.run(0.4, speed, turning)
        self.protected.clear()
        self.run(0.4, speed, turning)
        return set(self.protected) == {(speed, turning)}


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    folder = tmp_path_factory.mktemp("nav2")
    config = yaml.safe_load(CONFIG.read_text())
    costmap = config["local_costmap"]["local_costmap"]
    costmap["ros__parameters"].update(publish_frequency=5.0, always_send_full_costmap=True)
    files = {"costmap": {"costmap": costmap}, "collision_monitor": {
        "collision_monitor": config["collision_monitor"]}, "manager": {"lifecycle_manager": {"ros__parameters": {
            "autostart": True, "node_names": ["collision_monitor", "costmap"]}}}}
    running = []
    rclpy.init()
    w = World(folder / "in_use")
    try:
        for program, (name, content) in zip(PROGRAMS, files.items()):
            path = folder / f"{name}.yaml"
            path.write_text(yaml.safe_dump(content))
            log = (folder / f"{name}.log").open("w")
            running.append(subprocess.Popen([program, "--ros-args", "--params-file", path], stdout=log, stderr=log))
        w.until(lambda: w.map is not None and w.monitored, 30, speed=0.0)
        yield w
    finally:
        for process in running:
            process.terminate()
        for process in running:
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:       # left running it would talk into the next tests
                process.kill()
        w.executor.shutdown()
        w.eyes.close()
        rclpy.shutdown()


@pytest.fixture(autouse=True)
def fresh(world):
    world.anew()
    yield


def test_a_failure_counts_unless_this_computer_stood_still():
    class Counts(World):
        def __init__(self, pause):              # without the processes of a world
            self.pause, self.tries = pause, 0

        def anew(self):
            pass

        def drive(self):
            self.tries, self.stood_still = self.tries + 1, self.pause
            raise AssertionError

    for pause, tries in ((0.05, 1), (0.3, 3)):
        w = Counts(pause)
        with pytest.raises(AssertionError):
            w.calmly(w.drive)
        assert w.tries == tries


LETHAL = 100                    # 99 is the inflated area in which the robot would touch


def test_table_is_marked_and_not_erased_by_the_floor_below_it(world):
    world.show(with_room(table(1.0)))
    world.run(1.5)
    for _ in range(12):
        edge = world.cost(1.0, 1.1, -0.45, 0.45).max(axis=1)        # a marked cell for every y along the edge
        assert (edge >= LETHAL).mean() > 0.95
        assert world.cost(0.45, 0.8, -0.1, 0.1).max() < LETHAL
        world.run(0.25)


def test_removed_table_is_cleared(world):
    world.show(with_room(table(1.0)))
    world.run(1.5)
    assert world.cost(1.0, 1.7, -0.5, 0.5).max() >= LETHAL
    world.show(with_room())
    world.run(4.0)                      # the filter remembers it for 2.5 s
    assert (world.cost(1.0, 1.7, -0.5, 0.5) >= LETHAL).mean() < 0.01


def test_somebody_who_has_come_close_and_left_is_cleared_up_to_the_head(world):
    """Only rays that come back erase. The ceiling returns those above the walls; in the simulated homes, which had none,
    20 cells of somebody 0.5 m ahead stayed for good (2026-12-26)."""
    for x in (1.1, 0.8, 0.5):
        world.show(with_room([((x, -0.22, 0.0), (x + 0.25, 0.22, 1.75))]))
        world.run(0.8)
    assert world.cost(0.4, 1.4, -0.3, 0.3).max() >= LETHAL
    world.show(with_room())
    world.run(4.5)                      # the filter remembers it for 2.5 s
    assert (world.cost(0.25, 1.5, -0.5, 0.5) >= LETHAL).sum() == 0


def test_table_behind_the_robot_is_remembered(world):
    world.show(with_room(table(1.0)))
    world.run(1.5)
    world.turn(1.0)
    world.run(math.pi)
    world.turn(0.0)
    world.run(1.0)
    behind = (world.cost(1.0, 1.1, -0.45, 0.45).max(axis=1) >= LETHAL).mean()
    world.turn(1.0)                     # back again for the next test
    world.run(math.pi)
    world.turn(0.0)
    assert behind > 0.9


def test_starts_closed_and_passes_commands_after_the_release(world):
    assert not world.passes(0.2) or not world.latch.latch.closed
    world.open_latch()
    assert world.passes(0.2) and world.passes(0.45) and world.passes(0.1, 0.5)


def test_stop_in_front_of_a_table_and_waiting_afterwards(world):
    world.open_latch()
    world.show(with_room(table(0.35)))
    world.run(1.0, 0.0)
    assert world.passes(0.04)                                       # creeping is allowed at this distance
    assert not world.passes(0.25)
    assert set(world.protected) == {(0.0, 0.0)} and world.latch.latch.reason == "stopped: stop_zone"
    world.run(3.0, 0.25)                                            # somebody stands there for a while
    assert not world.latch.latch.needs_person
    world.show(with_room())
    world.run(2.8, 0.25)
    world.monitored.clear()
    assert not world.passes(0.25)
    assert 0.25 in world.monitored                                  # Nav2 alone would drive on here
    # 2.5 s after it got clear, which the filter believes after 2.5 s
    assert 0.2 < world.until(lambda: not world.latch.latch.closed, 8, speed=0.25)
    assert world.passes(0.25)


@pytest.mark.parametrize("name, box", [
    ("shelf board", ((0.36, -0.4, 0.98), (0.6, 0.4, 1.0))), ("shoe", ((0.36, -0.05, 0), (0.6, 0.05, 0.1))),
    ("chair leg", ((0.36, 0.1, 0), (0.38, 0.12, 0.45))), ("wall cabinet", ((0.36, -0.4, 1.2), (0.6, 0.4, 1.9)))])
def test_stops_for(world, name, box):
    def drive():
        world.open_latch()
        assert world.passes(0.25)
        world.show(with_room([box]))
        taken = world.until(lambda: world.latch.latch.closed, 1.0, speed=0.25)
        assert world.latch.latch.reason.startswith("stopped"), name
        assert taken <= 0.6

    world.calmly(drive)


def test_stops_when_the_clouds_end(world):
    world.open_latch()
    assert world.passes(0.2)
    world.show(clouds=False)
    assert world.until(lambda: world.latch.latch.closed, 1.0, speed=0.2) <= 0.8
    assert not world.passes(0.2)
    world.show(clouds=True)
    world.run(1.0, 0.2)
    assert not world.passes(0.2)
    world.until(lambda: not world.latch.latch.closed, 6, speed=0.2)
    assert world.passes(0.2)


def test_monitor_alone_also_stops_without_clouds(world):
    world.run(0.5, 0.2)
    world.show(clouds=False)
    world.run(1.0, 0.2)
    world.monitored.clear()
    world.run(0.5, 0.2)
    assert set(world.monitored) <= {0.0}
    assert world.stops[-1] == (CollisionMonitorState.STOP, "invalid source")


def test_reverse_goes_back_the_way_it_came_and_no_further(world):
    world.open_latch()
    assert not world.passes(-0.1) and set(world.protected) == {(0.0, 0.0)}      # it has not driven yet
    world.run(1.0, 0.2)
    world.protected.clear()
    world.run(3.0, -0.1)
    assert (-0.1, 0.0) in world.protected and world.protected[-1] == (0.0, 0.0)


def test_the_real_monitor_stops_before_something_behind(world):
    world.show(scanner=Scanner())
    world.show(with_room([((-0.40, -0.1, 0), (-0.29, 0.1, 1.0))]))                # 8.6 cm behind the base
    world.open_latch()
    world.run(1.0, 0.2)
    assert world.protected[-1] == (0.2, 0.0) and world.latch.latch.back == pytest.approx(0.075, abs=0.02)
    world.protected.clear()
    world.stops.clear()
    world.run(1.0, -0.1)
    assert (-0.1, 0.0) not in world.protected and CollisionMonitorState.STOP in [action for action, _ in world.stops]
    assert world.until(lambda: world.protected[-1] == (0.2, 0.0), 6, speed=0.2) > 1.0      # and leaves it to the front


def test_along_a_way_that_door_path_has_measured_the_command_steers_back(world):
    world.open_latch()
    world.run(1.5, 0.2)
    said = world.node.create_publisher(Bool, "/homemy/door_path/steers_back", 5)
    world.protected.clear()
    for turning, own_way in ((0.01, True), (0.04, False)):              # 1 degree, and then 4 more than on the way here
        for _ in range(12):
            said.publish(Bool(data=True))
            world.run(0.2, -0.05, turning)
        assert world.protected[-1] == pytest.approx((-0.05, turning))
        world.run(1.0)
        world.protected.clear()
        world.run(1.0, -0.05, turning)                                  # silence: its own commands backwards, straight here
        assert set(world.protected) <= {(-0.05, 0.0), (0.0, 0.0)} and ((-0.05, 0.0) in world.protected) == own_way


def test_object_in_the_gripper_stops_the_robot_before_the_base_would(world):
    world.open_latch()
    assert world.passes(0.2) and world.passes(0.0, 0.3)
    world.arms = (0.10, 1.3, 1.3)                                   # the way of the base itself is clear
    assert not world.passes(0.2)
    assert set(world.protected) == {(0.0, 0.0)} and "gripper" in world.latch.latch.reason
    world.arms = ARMS_FREE
    world.until(lambda: not world.latch.latch.closed, 8, speed=0.2)
    assert world.passes(0.2)


def test_stops_when_the_arms_are_unknown(world):
    world.open_latch()
    assert world.passes(0.2)
    world.arms = None
    assert world.until(lambda: world.latch.latch.closed, 1.0, speed=0.2) <= 0.8
    assert not world.passes(0.2) and "arms unknown" in world.latch.latch.doing
    world.arms = ARMS_FREE
    world.until(lambda: not world.latch.latch.closed, 6, speed=0.2)


@pytest.mark.parametrize("speed", [0.05, 0.12, 0.15, 0.3])
def test_virtual_monitor_stops_where_the_real_one_does(world, speed):
    """drive.py replaces Nav2's collision monitor; here both let the same robot drive at the same table."""
    room_and_table = with_room(table(1.2))
    start = 1.2 - FRONT - start_gap(speed)
    world.show(room_and_table)
    for _ in range(3):
        world.put(start)
        world.run(1.5)
        assert world.ask_release() == (True, "released")
        real = 1.2 - world.drive_until_stop(speed, start)
        if "stop_zone" in world.latch.latch.reason:
            break                               # and not because a busy test computer lost a cloud
    robot = VirtualRobot(RobotModel(load_body(BODY_MODEL), None), table(1.2), room_and_table, {}, x=start,
                         governor=False)
    robot.drive(speed)
    virtual = 1.2 - robot.x - FRONT
    print(f"{speed} m/s: real {100 * real:.1f} cm, virtual {100 * virtual:.1f} cm")
    assert real > 0.02 and virtual > 0.02
    # One cloud and one message of the wheels earlier or later. On GitHub's computer it was 0.145 s once (2026-12-27).
    assert real == pytest.approx(virtual, abs=0.01 + (0.12 + ODOMETRY) * speed)


def test_whole_numbers_are_accepted_as_parameters():
    """'self_release_after: 0' in a YAML file is an integer."""
    if not rclpy.ok():
        rclpy.init()
    node = StopLatch(parameter_overrides=[Parameter("self_release_after", value=0)])
    assert node.latch.limits.self_release_after == 0.0
    node.destroy_node()


def test_a_full_disk_does_not_keep_the_latch_from_being_released(tmp_path, monkeypatch):
    """The file is only for a crash. Writing it failed, and the program ended after every release."""
    if not rclpy.ok():
        rclpy.init()

    def full(path, *_):
        path.open("w").close()
        raise OSError(errno.ENOSPC, "No space left on device")

    node = StopLatch(parameter_overrides=[Parameter("in_use_file", value=str(tmp_path / "in_use"))])
    node.latch.on_obstacles(time.monotonic(), False)
    monkeypatch.setattr(Path, "write_text", full)
    assert node._release(None, Trigger.Response()).success
    monkeypatch.undo()
    assert not node.in_use.exists() and node._release(None, Trigger.Response()).success and node.in_use.exists()
    node.destroy_node()
    assert not node.in_use.exists()


def test_it_listens_to_the_wheels_also_without_a_measured_way_back():
    """steered_back_topic: "" is the documented way back to its own commands. It must not make the latch deaf for the wheels."""
    if not rclpy.ok():
        rclpy.init()
    node = StopLatch(parameter_overrides=[Parameter("steered_back_topic", value="")])
    topics = [subscription.topic_name for subscription in node.subscriptions]
    node.destroy_node()
    assert "/odom" in topics and "/homemy/door_path/steers_back" not in topics


def test_latch_goes_on_when_the_clock_is_set_back(tmp_path):
    """It says zero 20 times a second while it is closed. A timer that follows the clock would stand still, as here: no /clock."""
    if not rclpy.ok():
        rclpy.init()
    node = StopLatch(parameter_overrides=[Parameter("use_sim_time", value=True), Parameter("in_use_file", value=str(tmp_path / "in_use"))])
    said, executor = [], SingleThreadedExecutor()
    node.create_subscription(Twist, "cmd_vel_protected", said.append, 30)
    executor.add_node(node)
    end = time.monotonic() + 1.5
    while time.monotonic() < end:
        executor.spin_once(timeout_sec=0.05)
    executor.shutdown()
    node.destroy_node()
    assert 20 <= len(said) <= 31


def test_with_the_governor_it_stops_and_goes_on_by_itself(world):
    world.request = world.planner
    world.open_latch()
    assert world.passes(0.3)
    world.show(with_room(table(0.28)))
    world.until(lambda: world.protected and world.protected[-1] == (0.0, 0.0), 2, speed=0.3)
    world.run(2.0, 0.3)
    world.show(with_room())
    # a table out of nowhere: the hard stop may be faster than the governor, waits longer and looks again
    assert world.until(lambda: world.protected[-1][0] > 0.2, 14, speed=0.3) > 1.0
    assert not world.latch.latch.needs_person


@pytest.mark.parametrize("speed", [0.12, 0.15, 0.3])
def test_governor_and_real_monitor_together(world, speed):
    """Straight at a table: the monitor's hard stop is not needed. Missions drive 0.12 m/s.

    With nothing else running it came in none of 24 drives at 0.12 and 0.15 m/s, and in 2 of 16 at 0.3: the robot already stood, 6.9 cm in front
    of the table, without it 7.4 to 8.8 (2026-12-31). PROTECTION.md says what has to be done before anything drives that fast.
    """
    def drive():
        world.request = world.planner
        world.show(with_room(table(1.2)))
        world.put(1.2 - FRONT - start_gap(speed))
        world.run(1.5)
        assert world.ask_release() == (True, "released")
        world.stops.clear()
        world.drivetrain, world.stepped = Drivetrain(), time.time() - world.start
        world.run(6.0, speed)
        gap = 1.2 - FRONT - world.x
        assert world.drivetrain.linear == 0 and 0.05 < gap < 0.16
        if speed <= 0.15:
            assert not world.latch.latch.closed and all(action != CollisionMonitorState.STOP for action, _ in world.stops)

    world.calmly(drive)


def test_latch_remembers_its_release_over_a_crash_only(world, tmp_path):
    file = tmp_path / "in_use"

    def start():
        return StopLatch(parameter_overrides=[Parameter("in_use_file", value=str(file))])

    first = start()
    assert first.latch.needs_person
    first.latch.on_obstacles(time.monotonic(), False)
    assert first._release(None, Trigger.Response()).success and file.exists()
    after_crash = start()
    assert after_crash.latch.closed and not after_crash.latch.needs_person
    after_crash.destroy_node()                                      # a proper exit
    assert start().latch.needs_person
    file.write_text("another boot")
    assert start().latch.needs_person


@pytest.mark.parametrize("word", ["moved", "unknown"])
def test_latch_hears_that_somebody_may_have_moved_the_robot(world, word):
    told = world.node.create_publisher(Header, "/homemy/localization/moved", 10)
    world.until(told.get_subscription_count, 5)
    world.latch.latch.way.append((0.1, 0.0, 2.0))
    told.publish(Header(frame_id=word))
    world.until(lambda: not world.latch.latch.way, 3)
