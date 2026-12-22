"""ROS 2 node: publishes the front edge of the table ahead while somebody listens."""

import math
from collections import deque

import numpy as np
import rclpy
from geometry_msgs.msg import PoseWithCovarianceStamped
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import PointCloud2
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener

from .edge import EdgeLimits, find_edge
from .parameters import parameter
from .filter_node import read_cloud, seconds

GAP = 0.3                       # s between two clouds that still belong together


def edge_message(edge, header):
    """Pose of the edge: x points into the table, z up, origin where the robot's centre line meets it."""
    msg = PoseWithCovarianceStamped(header=header)
    pose = msg.pose.pose
    pose.position.x, pose.position.z = edge.distance, edge.height
    pose.orientation.z, pose.orientation.w = math.sin(edge.angle / 2), math.cos(edge.angle / 2)
    covariance = np.zeros((6, 6))
    covariance[[0, 2, 5], [0, 2, 5]] = edge.distance_error ** 2, edge.height_error ** 2, edge.angle_error ** 2
    msg.pose.covariance = covariance.ravel().tolist()
    return msg


class TableEdge(Node):
    def __init__(self, **kwargs):
        super().__init__("table_edge", **kwargs)
        self.limits = EdgeLimits(**{name: parameter(self, name, value)
                                    for name, value in vars(EdgeLimits()).items()})
        self.odom = self.declare_parameter("odom_frame", "odom").value
        self.clouds = deque(maxlen=self.declare_parameter("clouds", 2).value)
        self.buffer = Buffer()
        self.listener = TransformListener(self.buffer, self)
        self.edge_pub = self.create_publisher(PoseWithCovarianceStamped, "l2/table_edge", 5)
        self.state_pub = self.create_publisher(String, "l2/table_edge/state", 5)
        self.subscription = None
        self.create_timer(0.5, self._listen_on_demand)

    def _listen_on_demand(self):
        wanted = self.edge_pub.get_subscription_count() + self.state_pub.get_subscription_count() > 0
        if wanted and self.subscription is None:
            self.subscription = self.create_subscription(PointCloud2, "l2/surroundings", self._cloud, 2)
        elif not wanted and self.subscription is not None:
            self.destroy_subscription(self.subscription)
            self.subscription = None
            self.clouds.clear()

    def _cloud(self, msg):
        points, _ = read_cloud(msg)
        self.clouds.append((msg.header, points))
        parts = [self._seen_from(header, points, msg.header) for header, points in self.clouds]
        if len(parts) < self.clouds.maxlen or any(part is None for part in parts):
            self.state_pub.publish(String(data="waiting for clouds and odometry"))
            return
        edge, why = find_edge(np.vstack(parts), self.limits)
        self.state_pub.publish(String(data="ok" if edge else why))
        if edge:
            self.edge_pub.publish(edge_message(edge, msg.header))

    def _seen_from(self, header, points, now):
        """Points of an earlier cloud in the robot's present frame."""
        if header is now or header == now:
            return points
        if not 0 < seconds(now.stamp) - seconds(header.stamp) < GAP * self.clouds.maxlen:
            return None
        try:
            t = self.buffer.lookup_transform_full(now.frame_id, Time.from_msg(now.stamp), header.frame_id,
                                                  Time.from_msg(header.stamp), self.odom).transform
        except TransformException:
            return None
        yaw = 2 * math.atan2(t.rotation.z, t.rotation.w)        # the robot moves on a level floor
        c, s = math.cos(yaw), math.sin(yaw)
        return points @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + [t.translation.x, t.translation.y, 0]


def main(args=None):
    rclpy.init(args=args)
    try:
        rclpy.spin(TableEdge())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except Exception:
        if rclpy.ok():
            raise


if __name__ == "__main__":
    main()
