"""The filter node with clouds of the synthetic L2. Needs a sourced ROS 2 environment."""

import json
import math
import threading
import time

import numpy as np
import pytest
from conftest import ARM_URDF, BODY_MODEL
from test_obstacles import out_of_the_shadow

try:
    import rclpy
    from diagnostic_msgs.msg import DiagnosticArray
    from geometry_msgs.msg import PoseStamped, TransformStamped
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.parameter import Parameter
    from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
    from sensor_msgs.msg import JointState, LaserScan, PointCloud2
    from std_msgs.msg import Bool, Float32, Header, String
    from tf2_msgs.msg import TFMessage
    from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster
except ImportError:
    pytest.skip("ROS 2 is not available", allow_module_level=True)

from homemy_l2.drive import SCANNER, Scanner
from homemy_l2.driver_node import cloud_message, to_stamp
from homemy_l2.filter_node import JointHistory, L2Filter, measured_at, read_cloud
from homemy_l2.robot_model import ArmModel, RobotModel, load_body
from homemy_l2.scene import Boxes, Pose, narrow_door, room, table
from homemy_l2.shapes import Solids
from homemy_l2.sim import SimulatedL2
from homemy_l2.stream import Stream
from homemy_l2.zones import REAR

ANGLES = {"shoulder": 0.3, "elbow": 1.3}


@pytest.fixture
def ros():
    rclpy.init()
    yield
    rclpy.shutdown()


class Setup:
    """Filter node, a source of clouds and joint states, and a listener in one executor."""

    def __init__(self, scene=None, **overrides):
        values = dict(body_model=str(BODY_MODEL), arm_description=ARM_URDF, **overrides)
        self.filter = L2Filter(parameter_overrides=[Parameter(k.replace("__", "."), value=v) for k, v in values.items()])
        self.node = rclpy.create_node("surroundings")
        self.obstacles, self.clearing, self.states, self.transforms = [], [], [], []
        self.values, self.arms_free, self.footing = {}, [], []
        make = self.node.create_subscription
        make(PointCloud2, "l2/obstacles", self.obstacles.append, 10)
        make(PointCloud2, "l2/clearing", self.clearing.append, 10)
        make(DiagnosticArray, "/diagnostics", self.on_diagnostics, 10)
        make(JointState, "l2/arms_free", self.arms_free.append, 10)
        make(PoseStamped, "l2/footing", self.footing.append, 10)
        self.odometry = TransformBroadcaster(self.node)
        self.gripper = self.node.create_publisher(String, "arm_rechts/greifer/status", 10)
        self.moved = self.node.create_publisher(Header, "/homemy/localization/moved", 10)
        make(TFMessage, "/tf_static", lambda m: self.transforms.extend(m.transforms),
             QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.cloud_pub = self.node.create_publisher(PointCloud2, "l2/points", 5)
        self.scan_pub = self.node.create_publisher(LaserScan, "scan_masked", qos_profile_sensor_data)
        self.scanner, self.next_scan, self.around = Scanner(), 0.0, Boxes([((-0.5, -0.1, 0), (-0.45, 0.1, 1.0))])
        t = TransformStamped(child_frame_id="lidar_link")
        t.header.frame_id, t.transform.rotation.w = "base_footprint", 1.0
        t.transform.translation.x, t.transform.translation.y, t.transform.translation.z = SCANNER
        self.fixed = StaticTransformBroadcaster(self.node)
        self.fixed.sendTransform(t)
        names = ("arm_rechts", "arm_links", "lift")
        self.joint_pubs = {n: self.node.create_publisher(JointState, f"{n}/joint_states", 50) for n in names}
        self.executor = SingleThreadedExecutor()
        for node in (self.filter, self.node):
            self.executor.add_node(node)
        robot = RobotModel(load_body(BODY_MODEL), ArmModel(ARM_URDF))
        arms = robot.moving({name: ANGLES for name in robot.arms}, 0.1)
        self.sensor = SimulatedL2(Solids(arms, Boxes(table(0.9))) if scene is None else scene, Pose.mounted())
        self.stream = Stream()

    def on_diagnostics(self, msg):
        self.values = {v.key: v.value for v in msg.status[0].values}
        self.states.append(self.values["state"])

    def send_odometry(self):
        t = TransformStamped(child_frame_id="base_footprint")
        t.header.frame_id, t.header.stamp, t.transform.rotation.w = "odom", to_stamp(time.time()), 1.0
        self.odometry.sendTransform(t)

    def send_joints(self, silent=()):
        for name, pub in self.joint_pubs.items():
            if name not in silent:
                q = {"lift": 0.1} if name == "lift" else ANGLES
                msg = JointState(name=list(q), position=list(q.values()))
                msg.header.stamp = to_stamp(time.time())
                pub.publish(msg)

    def send_scan(self):
        scan = self.scanner.scan(self.around, time.time())
        msg = LaserScan(angle_min=float(scan.angle_min), angle_increment=float(scan.increment), range_min=0.02,
                        range_max=25.0, ranges=scan.ranges.tolist())
        msg.header.frame_id, msg.header.stamp = "lidar_link", to_stamp(scan.stamp)
        self.scan_pub.publish(msg)

    def spin(self, seconds, silent=(), gripper=None):
        start, began = time.time(), self.sensor.now
        while (now := time.time() - start) < seconds:
            self.send_joints(silent)
            if "odometry" not in silent:
                self.send_odometry()
            if "scan" not in silent and time.time() >= self.next_scan:
                self.next_scan = time.time() + 0.1
                self.send_scan()
            if gripper is not None:
                self.gripper.publish(String(data=gripper))
            for t, datagram in self.sensor.advance(began + now):
                for cloud in self.stream.feed(datagram, start - began + t)[0]:
                    self.cloud_pub.publish(cloud_message(cloud, "l2_lidar"))
            until = time.time() + 0.01
            while time.time() < until:
                self.executor.spin_once(timeout_sec=0.002)

    def close(self):
        self.executor.shutdown()
        self.filter.destroy_node()
        self.node.destroy_node()


@pytest.fixture
def setup(ros):
    made = []

    def make(**overrides):
        made.append(Setup(**overrides))
        return made[-1]

    yield make
    for s in made:
        s.close()


def test_obstacles_and_mount(setup):
    s = setup()
    s.spin(2.0)
    assert len(s.obstacles) > 8 and len(s.obstacles) == len(s.clearing)
    msg = s.obstacles[-1]
    assert msg.header.frame_id == "base_footprint"
    points, _ = read_cloud(msg)
    assert points[:, 0].min() == pytest.approx(0.9, abs=0.07)       # the table, no arm in front of it
    assert (read_cloud(s.clearing[-1])[0][:, 2] < 0.02).any()
    assert s.states[-1] == "ok"
    mount = {t.child_frame_id: t for t in s.transforms}
    v = mount["l2_lidar"].transform.translation
    assert (v.x, v.y, v.z) == pytest.approx((0.1132, 0, 0.9652), abs=1e-4)
    assert mount["l2_imu"].header.frame_id == "l2_lidar"


@pytest.mark.parametrize("silent", ["arm_links", "lift"])
def test_nothing_without_every_joint_state(setup, silent):
    s = setup()
    s.spin(1.5)
    assert s.obstacles
    before = len(s.obstacles)
    s.spin(1.0, silent=(silent,))
    assert len(s.obstacles) <= before + 4 and s.states[-1] == "no_joint_state"      # of some 9: what was on its way
    s.spin(1.0)
    assert len(s.obstacles) > before + 4 and s.states[-1] == "ok"


@pytest.mark.parametrize("clock_stands", [False, True])
def test_no_cloud_is_reported(setup, clock_stands):
    """Also when the clock was set back. A timer that follows it stands still for as long, as here: nobody sends /clock."""
    s = setup(with_arms=False, lift__topic="", use_sim_time=clock_stands)
    end = time.time() + 0.5
    while time.time() < end:
        s.executor.spin_once(timeout_sec=0.05)
    assert s.states[-1] == "no_cloud"


@pytest.mark.parametrize("age, counts_as", [(0.3, 0.3), (-5.0, 0.0)])
def test_nothing_was_measured_in_the_future(age, counts_as):
    """The clock was set back by 5 s: the last cloud before that would count as fresh for as long, whether another came or not."""
    msg = PointCloud2()
    msg.header.stamp = to_stamp(time.time() - age)
    assert time.monotonic() - measured_at(msg.header) == pytest.approx(counts_as, abs=0.05)


def test_robot_without_arms_needs_no_joint_states(setup):
    s = setup(with_arms=False, lift__topic="")
    s.spin(1.0, silent=("arm_rechts", "arm_links", "lift"))
    assert s.obstacles and s.filter.arms == {}


def test_joint_history_interpolates_and_ages():
    history = JointHistory(["b", "a"])
    for t, a in ((10.0, 0.0), (10.1, 1.0), (10.05, 9.0)):           # the last one comes late
        msg = JointState(name=["a", "b", "c"], position=[a, 2 * a, 0.0])
        msg.header.stamp = to_stamp(t)
        history.add(msg)
    assert history.at(10.05, 0.1) == pytest.approx({"a": 0.5, "b": 1.0})
    assert history.at(10.15, 0.1) == pytest.approx({"a": 1.0, "b": 2.0})
    assert history.at(10.25, 0.1) is None
    history.add(JointState(name=["a"], position=[1.0]))             # incomplete
    assert len(history.states) == 2
    assert JointHistory(["a"]).at(0.0, 1.0) is None
    assert np.isclose(history.states[-1][0], 10.1)


def back_of(s):
    """m free behind the base in the last message."""
    return dict(zip(s.arms_free[-1].name, s.arms_free[-1].position))["back"]


def test_free_way_of_the_arms_is_published_with_the_clouds(setup):
    s = setup(held__link="tip")
    s.spin(1.5)
    assert len(s.arms_free) == len(s.obstacles) > 5
    assert s.arms_free[-1].header.stamp == s.obstacles[-1].header.stamp
    free = dict(zip(s.arms_free[-1].name, s.arms_free[-1].position))
    assert list(free) == ["forward", "left", "right", "left_seen", "right_seen", "back",
                          "only_l2_forward", "only_l2_left", "only_l2_right", "only_l2_body"]
    assert 0.0 <= free["forward"] <= 0.8 and 0.0 <= free["left_seen"] <= 1.33


def test_the_scan_of_the_base_shows_what_is_behind(setup):
    s, near = setup(), []
    s.node.create_subscription(PointCloud2, "l2/obstacles_near", near.append, 10)
    s.spin(1.5)
    assert s.states[-1] == "ok" and back_of(s) == pytest.approx(0.45 - 0.204, abs=0.02)
    assert (read_cloud(near[-1])[0][:, 0] < -0.4).any()
    assert not (read_cloud(s.obstacles[-1])[0][:, 0] < 0).any()         # Nav2's costmap has the scan as its own source
    count = len(s.obstacles)
    s.spin(1.5, silent=("scan",))
    assert s.states[-1] == "rear_unseen" and math.isnan(back_of(s))
    assert len(s.obstacles) > count + 8                                 # goes on without it


def test_a_scan_without_a_known_place_is_not_used(setup):
    s = setup()
    s.fixed.sendTransform = None
    s.send_scan = lambda: s.scan_pub.publish(LaserScan(ranges=[0.5] * 100, angle_increment=0.06))
    s.spin(1.5)
    assert s.states[-1] == "rear_unseen" and len(s.obstacles) > 5


@pytest.mark.parametrize("report", [json.dumps({"haelt": False}), json.dumps({"haelt": None}), json.dumps([1]), "{broken"])
def test_only_a_clear_report_counts_as_holding(setup, report):
    s = setup(held__link="tip")
    s.spin(1.3, gripper=json.dumps({"haelt": True}))
    assert s.values["holding"] == "1"
    s.spin(1.3, gripper=report)
    assert s.values["holding"] == "0" and s.states[-1] == "ok"


def test_silent_gripper_counts_as_empty(setup):
    s = setup(held__link="tip")
    s.spin(1.3, gripper=json.dumps({"haelt": True}))
    assert s.values["holding"] == "1"
    s.spin(2.3)
    assert s.values["holding"] == "0"


@pytest.mark.parametrize("word", ["moved", "unknown"])
def test_forgets_what_it_remembers_when_somebody_may_have_moved_the_robot(setup, monkeypatch, word):
    s, forgotten = setup(with_arms=False, lift__topic=""), []
    monkeypatch.setattr(s.filter.filter, "forget", lambda: forgotten.append(True))
    s.spin(0.8)
    known = s.filter.plane
    assert known.scans and not forgotten
    s.moved.publish(Header(frame_id=word))
    s.spin(0.3)
    assert forgotten == [True] and s.filter.plane is not known


def test_knows_from_the_motion_gate_whether_its_outline_has_a_hand_ahead(setup, monkeypatch):
    """The gate says it once, and again when it changes. Until then its outline has hanging arms."""
    s, told = setup(with_arms=False, lift__topic=""), []
    process = s.filter.filter.process
    monkeypatch.setattr(s.filter.filter, "process", lambda *args: told.append(args[-1]) or process(*args))
    s.spin(0.5)
    gate = s.node.create_publisher(Bool, "/homemy/motion_gate/hands_ahead", QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    for word in (True, False):
        assert told and set(told) == {not word}
        gate.publish(Bool(data=word))
        s.spin(0.4)
        told.clear()
        s.spin(0.4)


def test_missing_odometry_is_reported(setup):
    s = setup()
    s.spin(1.5, silent=("odometry",))
    assert s.obstacles and s.states[-1] == "no_odometry" and s.values["usable"] == "true"
    s.spin(1.5)
    assert s.states[-1] == "ok"


@pytest.mark.parametrize("wheels_alone", [False, True])
def test_wheels_that_spin_do_not_move_what_it_remembers(setup, wheels_alone):
    """The scan shows that the robot stands. wheels_alone is the way back to how it was before."""
    s, start = setup(with_arms=False, lift__topic="", wheels_alone=wheels_alone), time.time()
    s.around = Boxes([((-2.1, -1.5, 0), (-2.0, 1.5, 2)), ((2.0, -1.5, 0), (2.1, 1.5, 2)), ((-2, 1.5, 0), (2, 1.6, 2)), ((-2, -1.6, 0), (2, -1.5, 2))])

    def spinning():
        t = TransformStamped(child_frame_id="base_footprint")
        t.header.frame_id, t.header.stamp, t.transform.rotation.w = "odom", to_stamp(now := time.time()), 1.0
        t.transform.translation.x = 0.1 * (now - start)
        s.odometry.sendTransform(t)

    s.send_odometry = spinning
    s.spin(2.5, silent=("arm_rechts", "arm_links", "lift"))
    where, *_ = s.filter.filter.near
    assert where[0] == pytest.approx(0.1 * (time.time() - start), abs=0.08) if wheels_alone else abs(where[0]) < 0.03
    assert (float(s.values["slipped_mm"]) > 100) != wheels_alone
    if wheels_alone:
        assert not s.footing
    else:                                                               # and it tells the others
        assert s.footing[-1].header.frame_id == "odom" and abs(s.footing[-1].pose.position.x) < 0.03
        assert time.time() - measured_at(s.footing[-1].header) - (time.time() - time.monotonic()) < 0.5


def test_late_odometry_is_carried_on_for_a_moment(setup):
    node, start = setup().filter, time.time()
    for i in range(20):                                                 # until 0.38 s, 0.3 m/s and 0.5 rad/s
        t = TransformStamped(child_frame_id="base_footprint")
        t.header.frame_id, t.header.stamp = "odom", to_stamp(start + 0.02 * i)
        t.transform.translation.x = 0.3 * 0.02 * i
        t.transform.rotation.z, t.transform.rotation.w = math.sin(0.005 * i), math.cos(0.005 * i)
        node.buffer.set_transform(t, "test")
    for late in (0.21, 0.38, 0.45, 0.55):
        assert node._where(to_stamp(start + late)) == pytest.approx((0.3 * late, 0.0, 0.5 * late), abs=1e-3)
    assert node._where(to_stamp(start + 0.60)) is None


def test_a_filter_that_is_always_busy_does_not_fall_behind_its_inputs(setup):
    """On a slow computer it read one position of robot and arms for each cloud, while 6 and 12 had come."""
    s, running = setup(), threading.Event()
    silent = ("odometry", "arm_rechts", "arm_links", "lift")

    def drive():
        while not running.wait(0.01):
            s.send_odometry()
            s.send_joints()

    def slowly(*args, process=s.filter.filter.process):
        result, end = process(*args), time.perf_counter() + 0.13
        while time.perf_counter() < end:
            pass
        return result

    s.filter.filter.process = slowly
    thread = threading.Thread(target=drive)
    thread.start()
    try:
        s.spin(1.5, silent=silent)
        s.states.clear()
        s.spin(4.0, silent=silent)
    finally:
        running.set()
        thread.join()
    assert set(s.states) == {"ok"}


def test_an_error_in_an_input_ends_the_program(setup, monkeypatch):
    """Otherwise it would go on without them for good, and nobody would start it again."""
    def broken(self, msg):
        raise RuntimeError("broken input")
    monkeypatch.setattr(JointHistory, "add", broken)
    s = setup()
    with pytest.raises(RuntimeError, match="broken input"):
        s.spin(3.0)


def test_takes_the_newest_cloud_and_leaves_out_what_it_missed(setup):
    s = setup(with_arms=False, lift__topic="")
    s.spin(1.0)
    s.obstacles.clear()
    now = time.time()
    stamps = [to_stamp(now + 0.1 * i) for i in range(3)]
    for i, stamp in enumerate(stamps):
        cloud = next(c for _, g in s.sensor.advance(s.sensor.now + 0.2) for c in s.stream.feed(g, now + 0.1 * i)[0])
        msg = cloud_message(cloud, "l2_lidar")
        msg.header.stamp = stamp
        s.cloud_pub.publish(msg)
    time.sleep(0.2)
    end = time.time() + 1.0
    while time.time() < end:
        s.executor.spin_once(timeout_sec=0.01)
    # On a slow machine one from before was still on its way (GitHub, 2026-12-26).
    assert [m.header.stamp for m in s.obstacles if m.header.stamp in stamps] == stamps[-1:]


def test_in_a_measured_door_the_stop_zones_see_only_what_stands_out(setup):
    boxes, behind = narrow_door(), ((-0.5, -0.1, 0), (-0.45, 0.1, 1.0))
    s = setup(scene=Boxes(boxes), with_arms=False, lift__topic="")
    s.around = Boxes(boxes)
    near, alone = [], []
    s.node.create_subscription(PointCloud2, "l2/obstacles_near", near.append, 10)
    s.node.create_subscription(PointCloud2, "l2/standing_out", alone.append, 10)
    door_pub = s.node.create_publisher(Float32, "/homemy/door_path/side_margin", 5)

    def drive(seconds, door, silent=()):
        for _ in range(round(seconds / 0.1)):
            if door is not None:
                door_pub.publish(Float32(data=door))
            s.spin(0.1, silent=("arm_rechts", "arm_links", "lift", *silent))
        return beside(near)

    def beside(clouds):
        """Beside its way. Further to the side, a strut hides the wall from the small LiDAR while the robot stands."""
        points, _ = read_cloud(clouds[-1])
        return out_of_the_shadow(points[(np.abs(points[:, 1]) < 0.55) & (points[:, 0] < 1.25)], boxes)

    assert len(drive(1.5, None)) > 40                                   # posts and leaf
    assert 1 <= len(beside(alone)) < 10                                 # the costmaps get the handle, the scan has the rest
    left = drive(1.5, 0.005)
    assert 2 <= len(left) < 15 and (np.abs(left[:, 2] - 1.05) < 0.06).all() and (left[:, 1] < 0.32).all()     # the handle
    s.around = Boxes([*boxes, behind])                                  # somebody steps right behind the robot
    left = drive(0.5, 0.005)
    assert (left[:, 0] < REAR).sum() >= 2 and back_of(s) == pytest.approx(0.25, abs=0.03)
    s.around = Boxes(boxes)
    assert len(drive(1.0, float("nan"))) > 40                           # no longer on the measured line
    drive(0.5, 0.005)
    assert len(drive(1.0, 0.005, silent=("scan",))) > 40                # without the small LiDAR the L2 guards everything
    assert len(beside(alone)) > 40
