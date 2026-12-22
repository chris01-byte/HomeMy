"""ROS 2 node: slows commands down in front of obstacles, between the planner and the collision monitor."""

import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import JointState, PointCloud2

from .filter_node import ARMS_FREE, read_cloud, seconds
from .governor import Governor
from .parameters import parameter


class SpeedGovernor(Node):
    def __init__(self, **kwargs):
        super().__init__("speed_governor", **kwargs)
        self.governor = Governor(parameter(self, "check_arms", True))
        self.command_pub = self.create_publisher(Twist, "cmd_vel_limited", 1)
        make = self.create_subscription
        make(Twist, "cmd_vel_smoothed", self._command, 1)
        make(PointCloud2, "l2/obstacles_near", self._obstacles, 2)
        make(JointState, "l2/arms_free", self._arms, 2)

    @staticmethod
    def _measured(header):
        return time.monotonic() - time.time() + seconds(header.stamp)

    def _obstacles(self, msg):
        self.governor.on_obstacles(self._measured(msg.header), read_cloud(msg)[0])

    def _arms(self, msg):
        value = dict(zip(msg.name, msg.position))
        self.governor.on_arms(self._measured(msg.header), *(value[name] for name in ARMS_FREE))

    def _command(self, msg):
        msg.linear.x, msg.angular.z = map(float, self.governor.limit(msg.linear.x, msg.angular.z, time.monotonic()))
        self.command_pub.publish(msg)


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
