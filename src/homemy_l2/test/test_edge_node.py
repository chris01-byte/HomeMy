"""The table edge node while the robot drives towards a table. Needs a sourced ROS 2 environment."""

import math
import time

import numpy as np
import pytest
from conftest import BODY_MODEL

try:
    import rclpy
    from geometry_msgs.msg import PoseWithCovarianceStamped, TransformStamped
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.parameter import Parameter
    from sensor_msgs.msg import PointCloud2
    from std_msgs.msg import String
    from tf2_ros import TransformBroadcaster
except ImportError:
    pytest.skip("ROS 2 is not available", allow_module_level=True)

from homemy_l2.driver_node import to_stamp
from homemy_l2.edge_node import TableEdge
from homemy_l2.filter_node import cloud_message, seconds
from homemy_l2.obstacles import ObstacleFilter
from homemy_l2.robot_model import RobotModel, load_body
from homemy_l2.scene import Boxes, Pose, room, table
from homemy_l2.sim import SimulatedL2
from homemy_l2.stream import Stream

SPEED, EDGE = 0.15, 0.80


class Approach:
    """Robot that drives straight towards a table, with odometry."""

    def __init__(self, odometry=True, **overrides):
        self.start, self.odometry = time.time(), odometry
        self.scene, self.sensor = Boxes(table(EDGE) + room(4.0)), SimulatedL2(self, Pose.mounted())
        self.stream, self.filter = Stream(), ObstacleFilter(RobotModel(load_body(BODY_MODEL), None))
        self.node, self.edge_node = rclpy.create_node("approach"), TableEdge(
            parameter_overrides=[Parameter(name, value=value) for name, value in overrides.items()])
        self.tf = TransformBroadcaster(self.node)
        self.pub = self.node.create_publisher(PointCloud2, "l2/surroundings", 5)
        self.executor = SingleThreadedExecutor()
        for n in (self.node, self.edge_node):
            self.executor.add_node(n)

    def x(self, t):
        return SPEED * t

    def cast(self, o, d):
        return self.scene.cast(o + [self.x(self.sensor.next_sweep), 0, 0], d)

    def run(self, duration):
        while (t := time.time() - self.start) < duration:
            if self.odometry:
                msg = TransformStamped(child_frame_id="base_footprint")
                msg.header.frame_id, msg.header.stamp = "odom", to_stamp(self.start + t)
                msg.transform.translation.x, msg.transform.rotation.w = self.x(t), 1.0
                self.tf.sendTransform(msg)
            for at, datagram in self.sensor.advance(t):
                for cloud in self.stream.feed(datagram, self.start + at)[0]:
                    seen = self.filter.process(self.sensor.pose.to_base(cloud.points), {}, 0.0).surroundings
                    self.pub.publish(cloud_message(seen, "base_footprint", to_stamp(cloud.stamp)))
            until = time.time() + 0.01
            while time.time() < until:
                self.executor.spin_once(timeout_sec=0.002)

    def close(self):
        self.executor.shutdown()
        self.edge_node.destroy_node()
        self.node.destroy_node()


@pytest.fixture
def approach():
    rclpy.init()
    made = []

    def make(**kwargs):
        made.append(Approach(**kwargs))
        return made[-1]

    yield make
    for a in made:
        a.close()
    rclpy.shutdown()


def test_edge_while_driving(approach):
    a = approach()
    found = []
    a.node.create_subscription(PoseWithCovarianceStamped, "l2/table_edge", found.append, 10)
    a.run(3.2)
    assert len(found) > 12
    for msg in found:
        pose = msg.pose.pose
        assert msg.header.frame_id == "base_footprint"
        true = EDGE - a.x(seconds(msg.header.stamp) - a.start)
        # A cloud takes 0.115 s, so its points are up to 17 mm of driving younger than its stamp.
        assert -0.030 < pose.position.x - true < 0.015
        assert pose.position.z == pytest.approx(0.75, abs=0.004)
        assert abs(math.degrees(2 * math.atan2(pose.orientation.z, pose.orientation.w))) < 2.5
        covariance = np.reshape(msg.pose.covariance, (6, 6))
        assert 0.004 <= math.sqrt(covariance[0, 0]) < 0.01 and covariance[5, 5] > 0


def test_nothing_without_odometry_and_why(approach):
    a = approach(odometry=False)
    found, states = [], []
    a.node.create_subscription(PoseWithCovarianceStamped, "l2/table_edge", found.append, 10)
    a.node.create_subscription(String, "l2/table_edge/state", lambda m: states.append(m.data), 10)
    a.run(2.0)
    assert not found and "odometry" in states[-1]


def test_works_only_while_somebody_listens(approach):
    a = approach()
    a.run(1.5)
    assert a.edge_node.subscription is None and a.pub.get_subscription_count() == 0


def test_starts_when_the_clock_was_set_back(approach):
    """Its timer would stand still for as long. Here the clock stands still: use_sim_time, and nobody sends /clock."""
    a = approach(use_sim_time=True)
    found = []
    a.node.create_subscription(PoseWithCovarianceStamped, "l2/table_edge", found.append, 10)
    a.run(2.5)
    assert len(found) > 5
