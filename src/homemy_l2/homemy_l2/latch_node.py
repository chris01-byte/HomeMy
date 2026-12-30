"""ROS 2 node of the latch: collision monitor in, command for the drive out."""

import os
import tempfile
import time
from pathlib import Path

import rclpy
from geometry_msgs.msg import Twist
from nav2_msgs.msg import CollisionMonitorState
from nav_msgs.msg import Odometry
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from sensor_msgs.msg import JointState, PointCloud2
from std_msgs.msg import Bool, Header, String
from std_srvs.srv import Trigger

from .filter_node import ARMS_FREE, MAY_VANISH, measured_at, read_cloud
from .latch import Latch, LatchLimits, close_by, in_the_way
from .parameters import parameter


BOOT_ID = Path("/proc/sys/kernel/random/boot_id")


def keep(node, path, text):
    """Writes a file that helps only after a crash of this program, or removes it (text None).

    A full disk must not stop the robot. It ended this program right after every release (2026-12-26).
    """
    new = path.with_name(path.name + ".new")
    try:
        if text is None:
            path.unlink(missing_ok=True)
        else:
            new.write_text(text)
            new.replace(path)                       # never half of it
    except OSError as error:
        node.get_logger().error(f"after a crash this will not be known: {error}", throttle_duration_sec=60.0)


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
        if topic := parameter(self, "moved_topic", "/homemy/localization/moved"):               # "": its wheels always count
            make(Header, topic, lambda m: self.latch.on_moved(m.frame_id == "moved"), 10)
        make(Bool, "table_approach/right_ahead", lambda m: m.data and self.latch.on_table_ahead(time.monotonic()), 5)
        self.create_service(Trigger, "stop_latch/release", self._release)
        self.create_timer(0.05, self._publish, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def _command(self, msg):
        self.latch.on_command(msg.linear.x, msg.angular.z, time.monotonic())
        self._publish()

    def _monitor(self, msg):
        if msg.action_type == CollisionMonitorState.STOP:
            self.latch.on_stop(msg.polygon_name, time.monotonic())
            self._publish()

    def _obstacles(self, msg):
        points, _ = read_cloud(msg)
        self.latch.on_obstacles(measured_at(msg.header), *in_the_way(points), close_by(points), points)

    def _arms(self, msg):
        value = dict(zip(msg.name, msg.position))
        may_vanish = tuple(value[n] for n in MAY_VANISH if n in value) or None
        self.latch.on_arms(measured_at(msg.header), *(value[n] for n in ARMS_FREE), may_vanish)

    def _release(self, _, response):
        response.success, response.message = self.latch.release(time.monotonic())
        self.get_logger().info(f"release asked for: {response.message}")
        if response.success:
            keep(self, self.in_use, self.boot)
        self._publish()
        return response

    def _publish(self):
        command = Twist()
        command.linear.x, command.angular.z = self.latch.output(time.monotonic())
        self.command_pub.publish(command)
        state = self.latch.state
        if state != self.state:
            self.state = state
            self.get_logger().info(f"stop latch {state}")
            self.state_pub.publish(String(data=state))

    def destroy_node(self):
        keep(self, self.in_use, None)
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
