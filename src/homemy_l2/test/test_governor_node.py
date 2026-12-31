"""What the governor tells the other programs. Needs a sourced ROS 2 environment."""

import math
import time

import numpy as np
import pytest

try:
    import rclpy
    from geometry_msgs.msg import Twist
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.qos import DurabilityPolicy, QoSProfile
    from sensor_msgs.msg import JointState, PointCloud2
    from std_msgs.msg import Header, String
except ImportError:
    pytest.skip("ROS 2 is not available", allow_module_level=True)

from homemy_l2.driver_node import to_stamp
from homemy_l2.filter_node import ARMS_FREE, cloud_message
from homemy_l2.governor_node import SpeedGovernor


def test_says_once_what_it_holds():
    rclpy.init()
    governor, node, executor, states = SpeedGovernor(), rclpy.create_node("planner"), SingleThreadedExecutor(), []
    for n in (governor, node):
        executor.add_node(n)
    node.create_subscription(String, "speed_governor/state", lambda m: states.append(m.data),
                             QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    clouds, arms = node.create_publisher(PointCloud2, "l2/obstacles_near", 5), node.create_publisher(JointState, "l2/arms_free", 5)
    command, back = node.create_publisher(Twist, "cmd_vel_smoothed", 1), Twist()
    back.linear.x = -0.05
    try:
        for free in (0.8, 0.04, 0.03, 0.8):
            until = time.time() + 0.6
            while time.time() < until:
                header = Header(frame_id="base_footprint", stamp=to_stamp(time.time()))
                clouds.publish(cloud_message(np.empty((0, 3)), header.frame_id, header.stamp))
                arms.publish(JointState(header=header, name=list(ARMS_FREE), position=[0.8, 1.3, 1.3, math.inf, math.inf, free]))
                command.publish(back)
                for _ in range(5):
                    executor.spin_once(timeout_sec=0.01)
        assert states[-3:] == ["free", "holds: back, 0.04 m free", "free"]
    finally:
        executor.shutdown()
        governor.destroy_node()
        node.destroy_node()
        rclpy.shutdown()
