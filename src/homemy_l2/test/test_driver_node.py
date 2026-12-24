"""The node against the synthetic L2 over UDP. Needs a sourced ROS 2 environment."""

import socket
import threading
import time

import numpy as np
import pytest

try:
    import rclpy
    from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
    from rclpy.parameter import Parameter
    from sensor_msgs.msg import Imu, PointCloud2
    from sensor_msgs_py import point_cloud2
except ImportError:
    pytest.skip("ROS 2 is not available", allow_module_level=True)

from homemy_l2 import driver_node
from homemy_l2.driver_node import L2Driver
from homemy_l2.scene import Boxes, Pose, room, table
from homemy_l2.sim import Faults, SimulatedL2


@pytest.fixture
def ros():
    rclpy.init()
    yield
    rclpy.shutdown()


class Listener:
    def __init__(self):
        self.node = rclpy.create_node("listener")
        self.clouds, self.imus, self.states = [], [], []
        self.node.create_subscription(PointCloud2, "l2/points", self._cloud, 10)
        self.node.create_subscription(Imu, "l2/imu", self.imus.append, 100)
        self.node.create_subscription(DiagnosticArray, "/diagnostics", self._diagnostics, 10)

    def _cloud(self, msg):
        self.clouds.append((time.time(), msg))

    def _diagnostics(self, msg):
        values = {v.key: v.value for v in msg.status[0].values}
        self.states.append((time.time(), values["state"], msg.status[0].level, values["usable"]))


def drive(seconds, listener, lidar, host, **overrides):
    names = dict(lidar_ip=lidar[0], lidar_port=lidar[1], host_ip=host[0], host_port=host[1], **overrides)
    node = L2Driver(parameter_overrides=[Parameter(name, value=value) for name, value in names.items()])
    end = time.monotonic() + seconds
    try:
        while time.monotonic() < end:
            node.step()
            rclpy.spin_once(listener.node, timeout_sec=0)
    finally:
        node.destroy_node()
        listener.node.destroy_node()


def test_publishes_cloud_imu_and_diagnostics(ros, on_network):
    listener = Listener()
    sensor = SimulatedL2(Boxes(table(0.6) + room()), Pose.mounted())
    with on_network(sensor) as (lidar, host):
        drive(3.0, listener, lidar, host)
    assert len(listener.clouds) > 12
    received, msg = listener.clouds[-1]
    assert msg.header.frame_id == "l2_lidar"
    age = received - (msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9)
    assert 0.1 < age < 0.25
    fields = point_cloud2.read_points(msg)
    assert fields.dtype.names == ("x", "y", "z", "intensity", "time")
    xyz = sensor.pose.to_base(np.column_stack([fields[n] for n in "xyz"]))
    top = xyz[(xyz[:, 0] > 0.65) & (xyz[:, 0] < 1.3) & (np.abs(xyz[:, 1]) < 0.5) & (xyz[:, 2] > 0.6)]
    assert np.median(top[:, 2]) == pytest.approx(0.75, abs=0.005)
    q = listener.imus[-1].orientation
    axis = 2 * (q.x * q.z + q.w * q.y), 1 - 2 * (q.x * q.x + q.y * q.y)
    assert axis == pytest.approx((0.940, -0.342), abs=0.001)                # 20 degrees down
    assert listener.states[-1][1:] == ("ok", DiagnosticStatus.OK, "true")


def test_no_cloud_while_the_cable_is_off(ros, on_network):
    listener = Listener()
    start = time.time()
    with on_network(SimulatedL2(Boxes(room()), Pose.mounted(),
                                faults=Faults(unplugged=((1.5, 3.0),)))) as (lidar, host):
        drive(4.5, listener, lidar, host)
    arrivals = np.array([t for t, _ in listener.clouds]) - start
    assert (arrivals < 1.5).any() and (arrivals > 3.4).any()
    assert not ((arrivals > 1.7) & (arrivals < 3.4)).any()
    lost = [t - start for t, state, level, _ in listener.states
            if state == "no_data" and level == DiagnosticStatus.ERROR and t - start > 1.0]
    assert 1.7 < lost[0] < 2.1


def test_unusable_stream_is_reported_but_not_published(ros, on_network):
    listener = Listener()
    with on_network(SimulatedL2(Boxes(room()), Pose.mounted(), mode=0)) as (lidar, host):
        drive(1.5, listener, lidar, host)
    assert listener.clouds == []
    assert listener.states[-1][1:] == ("narrow_view", DiagnosticStatus.ERROR, "false")


def test_network_problem_is_reported_and_retried(ros, on_network):
    listener = Listener()
    with on_network(SimulatedL2(Boxes(room()), Pose.mounted())) as (lidar, host):
        other = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        other.bind(host)                                    # stands for a missing address
        threading.Timer(0.5, other.close).start()
        drive(2.2, listener, lidar, host)
    assert listener.states[0][1:] == ("no_network", DiagnosticStatus.ERROR, "false")
    assert listener.states[-1][1] == "ok"


@pytest.mark.parametrize("trouble, state", [
    (dict(mode=0), "narrow_view"), (dict(faults=Faults(no_points=((0.0, 2.5),))), "no_points"),
    (dict(faults=Faults(head_held=((0.0, 2.5),))), "head_stopped")])
def test_repairs_the_sensor_by_a_restart(ros, on_network, monkeypatch, trouble, state):
    monkeypatch.setattr(driver_node, "REPAIR_AFTER", dict.fromkeys(("narrow_view", "no_points", "head_stopped"), 1.0))
    listener, sensor = Listener(), SimulatedL2(Boxes(room()), Pose.mounted(), warmup=0.5, **trouble)
    with on_network(sensor) as (lidar, host):
        drive(6.0, listener, lidar, host, repair_pause=2.0)
    assert state in [s for _, s, _, _ in listener.states]
    assert listener.states[-1][1] == "ok" and listener.clouds
    assert sensor.powered_at > 0.5


def test_self_repair_can_be_switched_off(ros, on_network, monkeypatch):
    monkeypatch.setattr(driver_node, "REPAIR_AFTER", {"narrow_view": 0.5})
    listener, sensor = Listener(), SimulatedL2(Boxes(room()), Pose.mounted(), mode=0)
    with on_network(sensor) as (lidar, host):
        drive(2.0, listener, lidar, host, self_repair=False)
    assert sensor.powered_at == 0 and listener.clouds == []
