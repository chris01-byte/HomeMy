"""ROS 2 driver of the L2: publishes points, IMU and diagnostics. Never writes to the L2."""

import array
import time

import numpy as np
import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import Imu, PointCloud2, PointField

from . import protocol as p
from .link import Link
from .parameters import parameter
from .stream import Limits, Stream

POINT = np.dtype([(name, "<f4") for name in ("x", "y", "z", "intensity", "time")])
FIELDS = [PointField(name=name, offset=4 * i, datatype=PointField.FLOAT32, count=1)
          for i, name in enumerate(POINT.names)]
TICK = 0.05                     # s between two looks at the status and at ROS
REPORT = 1.0                    # s between two reports of an unchanged status
WARM_UP = 120.0                 # s; longer without points is an error
REPAIR_AFTER = {"narrow_view": 3.0, "head_stopped": 10.0, "no_points": WARM_UP}     # s until the L2 is restarted


def to_stamp(seconds):
    return Time(nanoseconds=int(seconds * 1e9)).to_msg()


def cloud_message(cloud, frame):
    data = np.empty(len(cloud.points), POINT)
    data["x"], data["y"], data["z"] = cloud.points.T
    data["intensity"], data["time"] = cloud.intensity, cloud.offsets
    msg = PointCloud2(height=1, width=len(data), fields=FIELDS, is_bigendian=False,
                      point_step=POINT.itemsize, row_step=data.nbytes, is_dense=True)
    msg.header.frame_id, msg.header.stamp = frame, to_stamp(cloud.stamp)
    msg.data = array.array("B", data.tobytes())
    return msg


def imu_message(data, arrival, frame):
    msg = Imu()
    msg.header.frame_id, msg.header.stamp = frame, to_stamp(arrival)
    q, w, a = (data[name].tolist() for name in ("quaternion", "angular_velocity",
                                                "linear_acceleration"))
    o = msg.orientation
    o.w, o.x, o.y, o.z = q
    msg.angular_velocity.x, msg.angular_velocity.y, msg.angular_velocity.z = w
    msg.linear_acceleration.x, msg.linear_acceleration.y, msg.linear_acceleration.z = a
    return msg


class L2Driver(Node):
    def __init__(self, **kwargs):
        super().__init__("l2_driver", **kwargs)

        def param(name, default):
            return parameter(self, name, default)

        self.lidar = param("lidar_ip", p.LIDAR_IP), param("lidar_port", p.LIDAR_PORT)
        self.host = param("host_ip", p.HOST_IP), param("host_port", p.HOST_PORT)
        self.frame = param("frame_id", "l2_lidar")
        self.imu_frame = param("imu_frame_id", "l2_imu")
        self.publish_unusable = param("publish_unusable", False)
        self.stream = Stream(Limits(**{name: param(name, value) for name, value in vars(Limits()).items()}))
        self.cloud_pub = self.create_publisher(PointCloud2, "l2/points", 5)
        self.imu_pub = self.create_publisher(Imu, "l2/imu", 50)
        self.diagnostics_pub = self.create_publisher(DiagnosticArray, "/diagnostics", 10)
        self.link, self.next_try, self.link_error = None, 0.0, ""
        self.next_tick, self.next_report, self.reported = 0.0, 0.0, None
        self.self_repair, self.repair_pause = param("self_repair", True), param("repair_pause", 180.0)
        self.state, self.state_since, self.next_repair, self.repairs = None, 0.0, 0.0, 0

    def step(self):
        """Handles one datagram or waits at most one tick; looks at the status every tick."""
        if self.link is None:
            self._connect()
        got = self.link.receive(TICK) if self.link else time.sleep(TICK)
        if got:
            clouds, imus = self.stream.feed(*got)
            for data in imus:
                self.imu_pub.publish(imu_message(data, got[1], self.imu_frame))
            for cloud in clouds:
                if self.publish_unusable or self.stream.status(got[1]).usable:
                    self.cloud_pub.publish(cloud_message(cloud, self.frame))
        now = time.monotonic()
        if now >= self.next_tick:
            self.next_tick = now + TICK
            self._report(now)
            rclpy.spin_once(self, timeout_sec=0)

    def _repair(self, now, state):
        """A restart of the L2 cures a wrong work mode, a blocked head and a warm-up that never ends."""
        if state != self.state:
            self.state, self.state_since = state, now
        patience = REPAIR_AFTER.get(state)
        if (not self.self_repair or patience is None or self.link is None or now < self.next_repair
                or now - self.state_since < patience):
            return
        self.next_repair, self.repairs = now + self.repair_pause, self.repairs + 1      # it needs time to warm up
        self.get_logger().error(f"L2 {state} for {patience:.0f} s: restarting it, attempt {self.repairs}")
        if state == "narrow_view":
            self.link.send(p.work_mode(p.MODE_WIDE))
            time.sleep(0.2)
        self.link.send(p.command(p.CMD_RESET, 1))

    def _connect(self):
        now = time.monotonic()
        if now < self.next_try:
            return
        self.next_try = now + 1.0
        try:
            self.link = Link(self.lidar, self.host)
        except OSError as error:            # e.g. the network adapter is missing or has no address
            self.link_error = f"cannot listen on {self.host[0]}:{self.host[1]}: {error.strerror}"

    def _report(self, now):
        status = self.stream.status(time.time())
        state, text = status.state, status.text
        if self.link is None:
            state, text = "no_network", self.link_error
        self._repair(now, state)
        if state == self.reported and now < self.next_report:
            return
        warming = state == "starting" or (state == "no_points" and status.values["waiting_s"] < WARM_UP)
        level = (DiagnosticStatus.OK if status.usable
                 else DiagnosticStatus.WARN if warming else DiagnosticStatus.ERROR)
        if state != self.reported:
            if status.usable:               # two lines: rclpy allows one severity per call site
                self.get_logger().info(f"L2 {state}: {text}")
            else:
                self.get_logger().warning(f"L2 {state}: {text}")
        self.reported, self.next_report = state, now + REPORT
        values = {"state": state, "usable": str(status.usable).lower()}
        values.update({name: f"{value:.4g}" for name, value in {**status.values, "repairs": self.repairs}.items()})
        msg = DiagnosticArray(status=[DiagnosticStatus(
            level=level, name="l2_driver: point cloud", message=text, hardware_id="unitree_l2",
            values=[KeyValue(key=key, value=value) for key, value in values.items()])])
        msg.header.stamp = to_stamp(time.time())
        self.diagnostics_pub.publish(msg)

    def destroy_node(self):
        if self.link:
            self.link.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = L2Driver()
    try:
        while rclpy.ok():
            node.step()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except Exception:
        if rclpy.ok():              # a signal shuts ROS down in the middle of a step
            raise


if __name__ == "__main__":
    main()
