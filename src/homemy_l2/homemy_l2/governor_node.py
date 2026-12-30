"""ROS 2 node: slows commands down in front of obstacles, between the planner and the collision monitor."""

import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from sensor_msgs.msg import JointState, PointCloud2
from std_msgs.msg import String

from .filter_node import ARMS_FREE, measured_at, read_cloud
from .governor import Governor


class SpeedGovernor(Node):
    def __init__(self, **kwargs):
        super().__init__("speed_governor", **kwargs)
        self.governor = Governor()
        self.command_pub = self.create_publisher(Twist, "cmd_vel_limited", 1)
        self.state, self.state_pub = None, self.create_publisher(
            String, "speed_governor/state", QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        make = self.create_subscription
        make(Twist, "cmd_vel_smoothed", self._command, 1)
        make(PointCloud2, "l2/obstacles_near", self._obstacles, 2)
        make(JointState, "l2/arms_free", self._arms, 2)

    def _obstacles(self, msg):
        self.governor.on_obstacles(measured_at(msg.header), read_cloud(msg)[0])

    def _arms(self, msg):
        value = dict(zip(msg.name, msg.position))
        self.governor.on_arms(measured_at(msg.header), *(value[name] for name in ARMS_FREE))

    def _command(self, msg):
        msg.linear.x, msg.angular.z = map(float, self.governor.limit(msg.linear.x, msg.angular.z, time.monotonic()))
        self.command_pub.publish(msg)
        held = self.governor.held
        kind = held.split(",")[0]                       # not again for every centimetre
        if kind != self.state:
            self.state = kind
            self.state_pub.publish(String(data=f"holds: {held}" if held else "free"))


def main(args=None):
    rclpy.init(args=args)
    try:
        rclpy.spin(SpeedGovernor())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except Exception:
        if rclpy.ok():
            raise


if __name__ == "__main__":
    main()
