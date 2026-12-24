"""ROS 2 node of the latch: collision monitor in, command for the drive out."""

import os
import tempfile
import time
from pathlib import Path

import rclpy
from geometry_msgs.msg import Twist
from nav2_msgs.msg import CollisionMonitorState
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from sensor_msgs.msg import JointState, PointCloud2
from std_msgs.msg import Bool, String
from std_srvs.srv import Trigger

from .filter_node import ARMS_FREE, read_cloud, seconds
from .latch import BODY_CLOSE, Latch, LatchLimits
from .parameters import parameter
from .zones import MIN_POINTS, body_distance, zones


BOOT_ID = Path("/proc/sys/kernel/random/boot_id")


def in_use_file():
    """Remembers a person's release over a crash of this program, but not over a reboot or a proper exit."""
    return Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()) / f"homemy_stop_latch_{os.getuid()}"


class StopLatch(Node):
    def __init__(self, **kwargs):
        super().__init__("stop_latch", **kwargs)
        self.latch = Latch(LatchLimits(**{name: parameter(self, name, value)
                                          for name, value in vars(LatchLimits()).items()}))
        self.in_use, self.boot = Path(parameter(self, "in_use_file", "") or in_use_file()), BOOT_ID.read_text()
        if self.in_use.is_file() and self.in_use.read_text() == self.boot:
            self.latch.restarted()
        self.closest = zones()[0]
        self.state = None
        self.command_pub = self.create_publisher(Twist, "cmd_vel_protected", 1)
        self.state_pub = self.create_publisher(
            String, "stop_latch/state", QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        make = self.create_subscription
        make(Twist, "cmd_vel_limited", lambda m: self.latch.on_request(m.linear.x, m.angular.z, time.monotonic()), 1)
        make(Twist, "cmd_vel_monitored", self._command, 1)
        make(CollisionMonitorState, "collision_monitor_state", self._monitor, 10)
        make(PointCloud2, "l2/obstacles_near", self._obstacles, 2)
        make(JointState, "l2/arms_free", self._arms, 2)
        if topic := parameter(self, "steered_back_topic", "/homemy/door_path/steers_back"):     # "": only as the last commands led here
            make(Bool, topic, lambda m: m.data and self.latch.on_steered_back(time.monotonic()), 5)
            make(Odometry, "odom", lambda m: self.latch.on_wheels(m.twist.twist.linear.x, m.twist.twist.angular.z, time.monotonic()), qos_profile_sensor_data)
        self.create_service(Trigger, "stop_latch/release", self._release)
        self.create_timer(0.05, self._publish)

    def _command(self, msg):
        self.latch.on_command(msg.linear.x, msg.angular.z, time.monotonic())
        self._publish()

    def _monitor(self, msg):
        if msg.action_type == CollisionMonitorState.STOP:
            self.latch.on_stop(msg.polygon_name, time.monotonic())
            self._publish()

    def _obstacles(self, msg):
        points, _ = read_cloud(msg)
        inside = self.closest.holds(points[:, 0], points[:, 1]).sum()
        age = time.time() - seconds(msg.header.stamp)
        close_by = (body_distance(points) < BODY_CLOSE).sum() >= MIN_POINTS
        self.latch.on_obstacles(time.monotonic() - age, inside >= MIN_POINTS, close_by)

    def _arms(self, msg):
        value = dict(zip(msg.name, msg.position))
        self.latch.on_arms(time.monotonic() - time.time() + seconds(msg.header.stamp), *(value[n] for n in ARMS_FREE))

    def _release(self, _, response):
        response.success, response.message = self.latch.release(time.monotonic())
        self.get_logger().info(f"release asked for: {response.message}")
        if response.success:
            self.in_use.write_text(self.boot)
        self._publish()
        return response

    def _publish(self):
        command = Twist()
        command.linear.x, command.angular.z = self.latch.output(time.monotonic())
        self.command_pub.publish(command)
        state = f"closed: {self.latch.reason}; {self.latch.doing}" if self.latch.closed else "open"
        if state != self.state:
            self.state = state
            self.get_logger().info(f"stop latch {state}")
            self.state_pub.publish(String(data=state))

    def destroy_node(self):
        self.in_use.unlink(missing_ok=True)
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = StopLatch()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        node.destroy_node()
    except Exception:
        if rclpy.ok():
            raise


if __name__ == "__main__":
    main()
