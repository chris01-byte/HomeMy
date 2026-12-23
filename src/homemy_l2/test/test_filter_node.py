"""The filter node with clouds of the synthetic L2. Needs a sourced ROS 2 environment."""

import json
import time

import numpy as np
import pytest
from conftest import ARM_URDF, BODY_MODEL

try:
    import rclpy
    from diagnostic_msgs.msg import DiagnosticArray
    from geometry_msgs.msg import TransformStamped
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.parameter import Parameter
    from rclpy.qos import DurabilityPolicy, QoSProfile
    from sensor_msgs.msg import JointState, LaserScan, PointCloud2
    from std_msgs.msg import Float32, String
    from tf2_msgs.msg import TFMessage
    from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster
except ImportError:
    pytest.skip("ROS 2 is not available", allow_module_level=True)

from homemy_l2.driver_node import cloud_message, to_stamp
from homemy_l2.filter_node import JointHistory, L2Filter, read_cloud
from homemy_l2.robot_model import ArmModel, RobotModel, load_body
from homemy_l2.scene import Boxes, Pose, narrow_door, outline_at, table
from homemy_l2.shapes import Solids
from homemy_l2.sim import SimulatedL2
from homemy_l2.stream import Stream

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
        self.values, self.arms_free = {}, []
        make = self.node.create_subscription
        make(PointCloud2, "l2/obstacles", self.obstacles.append, 10)
        make(PointCloud2, "l2/clearing", self.clearing.append, 10)
        make(DiagnosticArray, "/diagnostics", self.on_diagnostics, 10)
        make(JointState, "l2/arms_free", self.arms_free.append, 10)
        self.odometry = TransformBroadcaster(self.node)
        self.gripper = self.node.create_publisher(String, "arm_rechts/greifer/status", 10)
        make(TFMessage, "/tf_static", lambda m: self.transforms.extend(m.transforms),
             QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.cloud_pub = self.node.create_publisher(PointCloud2, "l2/points", 5)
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

    def spin(self, seconds, silent=(), gripper=None):
        start, began = time.time(), self.sensor.now
        while (now := time.time() - start) < seconds:
            for name, pub in self.joint_pubs.items():
                if name not in silent:
                    q = {"lift": 0.1} if name == "lift" else ANGLES
                    msg = JointState(name=list(q), position=list(q.values()))
                    msg.header.stamp = to_stamp(time.time())
                    pub.publish(msg)
            if "odometry" not in silent:
                self.send_odometry()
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
    assert len(s.obstacles) <= before + 2 and s.states[-1] == "no_joint_state"
    s.spin(1.0)
    assert len(s.obstacles) > before + 4 and s.states[-1] == "ok"


def test_no_cloud_is_reported(setup):
    s = setup(with_arms=False, lift__topic="")
    end = time.time() + 0.5
    while time.time() < end:
        s.executor.spin_once(timeout_sec=0.05)
    assert s.states[-1] == "no_cloud"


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


def test_free_way_of_the_arms_is_published_with_the_clouds(setup):
    s = setup(held__link="tip")
    s.spin(1.5)
    assert len(s.arms_free) == len(s.obstacles) > 5
    assert s.arms_free[-1].header.stamp == s.obstacles[-1].header.stamp
    free = dict(zip(s.arms_free[-1].name, s.arms_free[-1].position))
    assert list(free) == ["forward", "left", "right", "left_seen", "right_seen"]
    assert 0.0 <= free["forward"] <= 0.8 and 0.0 <= free["left_seen"] <= 1.33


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


def test_missing_odometry_is_reported(setup):
    s = setup()
    s.spin(1.5, silent=("odometry",))
    assert s.obstacles and s.states[-1] == "no_odometry" and s.values["usable"] == "true"
    s.spin(1.5)
    assert s.states[-1] == "ok"


def scan_of(boxes, x=0.16):
    """What the small LiDAR sees of the door from x ahead of the robot's centre: every side, for simplicity."""

    points = outline_at(boxes, 0.164) - (x, 0.0)
    ranges = np.full(2160, np.inf)
    at = np.floor((np.arctan2(points[:, 1], points[:, 0]) + np.pi) / (2 * np.pi) * 2160).astype(int) % 2160
    np.minimum.at(ranges, at, np.hypot(points[:, 0], points[:, 1]))
    msg = LaserScan(angle_min=-np.pi, angle_increment=2 * np.pi / 2160, range_min=0.05, range_max=25.0, ranges=ranges.tolist())
    msg.header.frame_id = "lidar_link"
    return msg


def test_in_a_measured_door_the_stop_zones_see_only_what_stands_out(setup):
    boxes = narrow_door()
    s = setup(scene=Boxes(boxes), with_arms=False, lift__topic="")
    near, alone = [], []
    s.node.create_subscription(PointCloud2, "l2/obstacles_near", near.append, 10)
    s.node.create_subscription(PointCloud2, "l2/standing_out", alone.append, 10)
    scan_pub, door_pub = s.node.create_publisher(LaserScan, "/scan_masked", 5), s.node.create_publisher(Float32, "/homemy/door_path/side_margin", 5)
    fixed, mount = StaticTransformBroadcaster(s.node), TransformStamped(child_frame_id="lidar_link")
    mount.header.frame_id, mount.transform.translation.x, mount.transform.rotation.w = "base_footprint", 0.16, 1.0
    fixed.sendTransform(mount)
    silent, scan = ("arm_rechts", "arm_links", "lift"), scan_of(boxes)

    def drive(seconds, door, scans=True):
        for _ in range(round(seconds / 0.1)):
            if scans:
                scan.header.stamp = to_stamp(time.time())
                scan_pub.publish(scan)
            if door is not None:
                door_pub.publish(Float32(data=door))
            s.spin(0.1, silent=silent)
        return beside(near)

    def beside(clouds):
        points, _ = read_cloud(clouds[-1])
        return points[(np.abs(points[:, 1]) < 0.60) & (points[:, 0] < 1.25)]

    assert len(drive(1.5, None)) > 40                                   # posts and leaf
    assert 1 <= len(beside(alone)) < 10                                 # the costmaps get the handle, the scan has the rest
    left = drive(1.5, 0.005)
    assert 2 <= len(left) < 15 and (np.abs(left[:, 2] - 1.05) < 0.06).all() and (left[:, 1] < 0.32).all()     # the handle
    assert len(drive(1.0, float("nan"))) > 40                           # no longer on the measured line
    drive(0.5, 0.005)
    assert len(drive(1.0, 0.005, scans=False)) > 40                     # without the small LiDAR the L2 guards everything
    assert len(beside(alone)) > 40
