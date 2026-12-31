"""ROS 2 node: publishes the front edge of the table ahead while somebody listens.

In front of a shelf there are several, one above the other. Then it is the one to which table_approach has driven.
"""

import math

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.time import Time
from sensor_msgs.msg import PointCloud2
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener

from .driver_node import to_stamp
from .edge import MOST, EdgeFinder, EdgeLimits, is_known
from .parameters import parameter
from .filter_node import read_cloud, seconds

SURFACE = "table_approach/surface"          # the surface at which the robot stands, latched, empty frame: none is known
SURFACE_QOS = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
THERE = 1.2                                 # m from its edge the robot still stands at that surface


def edge_message(edge, header):
    """Pose of the edge: x points into the table, z up, origin where the edge is known best: that is in the middle of what is seen of it.

    A board in a cupboard may lie half a metre beside the robot. On its centre line such an edge is known to 2 cm only, and the arm refused
    it, although it reached for the board itself, where it is known to 5 mm (calculated, 2026-12-29).
    A round table has the line for an edge that touches it square to the robot. Then the origin is where it does.
    """
    msg = PoseWithCovarianceStamped(header=header)
    pose = msg.pose.pose
    beside, error = (edge.across, None) if edge.radius else edge.best
    pose.position.x, pose.position.y, pose.position.z = edge.at(beside), beside, edge.height
    pose.orientation.z, pose.orientation.w = math.sin(edge.angle / 2), math.cos(edge.angle / 2)
    covariance = np.zeros((6, 6))
    covariance[[0, 2, 5], [0, 2, 5]] = (error or edge.distance_error) ** 2, edge.height_error ** 2, edge.angle_error ** 2
    msg.pose.covariance = covariance.ravel().tolist()
    return msg


class TableEdge(Node):
    def __init__(self, **kwargs):
        super().__init__("table_edge", **kwargs)
        limits = EdgeLimits(**{name: parameter(self, name, value) for name, value in vars(EdgeLimits()).items() if value is not None})
        self.odom = self.declare_parameter("odom_frame", "odom").value
        self.finder = EdgeFinder(limits, self.declare_parameter("clouds", 2).value)
        self.buffer, self.surface = Buffer(), None
        self.listener = TransformListener(self.buffer, self)
        self.create_subscription(PoseStamped, SURFACE, self._on_surface, SURFACE_QOS)
        self.edge_pub = self.create_publisher(PoseWithCovarianceStamped, "l2/table_edge", 5)
        self.state_pub = self.create_publisher(String, "l2/table_edge/state", 5)
        self.subscription = None
        self.create_timer(0.5, self._listen_on_demand, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def _listen_on_demand(self):
        wanted = self.edge_pub.get_subscription_count() + self.state_pub.get_subscription_count() > 0
        if wanted and self.subscription is None:
            self.subscription = self.create_subscription(PointCloud2, "l2/surroundings", self._cloud, 2)
        elif not wanted and self.subscription is not None:
            self.destroy_subscription(self.subscription)
            self.subscription = None
            self.finder.forget()

    def _on_surface(self, msg):
        place, turned = msg.pose.position, msg.pose.orientation
        self.surface = (place.x, place.y, place.z, 2 * math.atan2(turned.z, turned.w)) if msg.header.frame_id == self.odom else None

    def _cloud(self, msg):
        points, _ = read_cloud(msg)
        where = self._where(msg.header)
        there = where and self.surface and math.dist(where[:2], self.surface[:2]) < THERE
        self.finder.height = self.finder.measured = self.surface[2] if there else None
        edge, why = self.finder.add(seconds(msg.header.stamp), points, where)
        if self.finder.since is not None and self.finder.used < MOST:
            edge, why = None, "looks longer, for the robot stands"
        elif edge and there and not is_known(edge, where, self.surface):
            edge, why = None, "another edge than the one to which it has driven"
        self.state_pub.publish(String(data="ok" if edge else why))
        if edge:
            if self.finder.since is not None:       # it stands: whoever asks wants to know when the first of it was measured
                msg.header.stamp = to_stamp(self.finder.since)
            self.edge_pub.publish(edge_message(edge, msg.header))

    def _where(self, header):
        """(x, y, yaw) of the robot in the odometry frame, None without odometry."""
        try:
            t = self.buffer.lookup_transform(self.odom, header.frame_id, Time.from_msg(header.stamp)).transform
        except TransformException:
            return None
        return t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w)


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
