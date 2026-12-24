"""The localization manager after the wheels have spun: the robot stands where it stood, a little turned."""

import math

import numpy as np
import pytest

rclpy = pytest.importorskip("rclpy")
from geometry_msgs.msg import TransformStamped  # noqa: E402
from nav_msgs.msg import OccupancyGrid, Odometry  # noqa: E402
from sensor_msgs.msg import LaserScan  # noqa: E402
from std_msgs.msg import Header  # noqa: E402
from test_relocalization_in_apartment import ORIGIN, RESOLUTION, geometry, lidar_like_map, sectors, world  # noqa: E402, F401

from homemy_lidar_bringup.scan_mask_core import apply_mask  # noqa: E402
from homemy_navigation import localization_manager_node as lm  # noqa: E402

BEFORE = (6.2, 0.6, 0.3)                        # in the kitchen
NOW = (6.23, 0.57, 0.3 + math.radians(7.0))     # there the casters have left it at the edge of the carpet


@pytest.fixture
def manager(world, geometry, sectors, monkeypatch):  # noqa: F811
    context = rclpy.Context()
    rclpy.init(context=context, domain_id=93)
    node = lm.LocalizationManager(context=context)
    node.clock = 100.0
    monkeypatch.setattr(lm.time, "monotonic", lambda: node.clock)
    node.mode, node.target, node.loaded = lm.MODE_NAVIGATION, None, object()
    grid = lidar_like_map(world)
    message = OccupancyGrid()
    message.info.resolution, (message.info.height, message.info.width) = RESOLUTION, grid.shape
    message.info.origin.position.x, message.info.origin.position.y = ORIGIN
    message.info.origin.orientation.w = 1.0
    message.data = grid.ravel().tolist()
    node.latest_map = message
    mount = TransformStamped()
    mount.header.frame_id, mount.child_frame_id = "base_link", "lidar_link"
    mount.transform.translation.x, mount.transform.translation.y = geometry.lidar_xy
    mount.transform.rotation.w = 1.0
    node.tf_buffer.set_transform_static(mount, "test")
    node.sent = []
    node._send_initial_pose = lambda pose, sigmas, source: node.sent.append((pose, sigmas, source))
    rng = np.random.default_rng(5)

    def sees(pose, moving):
        """One second later: the odometry, and a scan from there."""

        node.clock += 1.0
        odometry = Odometry()
        odometry.twist.twist.linear.x = 0.1 * moving
        node._on_odom(odometry)
        world.pose[:] = pose
        angles, ranges = world.laser(720, 25.0, 0.01, rng)
        scan = LaserScan(angle_min=float(angles[0]), angle_increment=2 * math.pi / 720, range_min=0.05, range_max=25.0)
        scan.header.frame_id = "lidar_link"
        scan.ranges = [float(r) for r in apply_mask(ranges, float(angles[0]), 2 * math.pi / 720, sectors)]
        node._on_scan(scan)
        node._match_after_spin(node.clock)

    node.sees = sees
    yield node
    node.destroy_node()
    rclpy.shutdown(context=context)


def spin_since(seconds):
    message = Header()
    message.stamp.sec = seconds
    return message


def test_after_the_wheels_have_spun_it_finds_itself_near_where_it_stood_as_soon_as_it_is_at_rest(manager):
    for i in range(10):
        manager.trusted.add(40.0 + i, (*BEFORE[:2], BEFORE[2]))
    manager.trusted.add(51.0, (6.4, 0.6, 0.5))                          # the wheels were spinning already
    manager.guard.ready = True
    manager._on_wheels_spin(spin_since(50))
    assert not manager.guard.ready                                      # the motion gate stops the robot
    manager.sees(NOW, moving=True)
    assert manager.sent == []                                           # it still turns: not yet
    manager.sees(NOW, moving=False)
    [(pose, sigmas, _)] = manager.sent
    assert math.dist(pose[:2], NOW[:2]) < 0.04 and abs(math.degrees(pose[2] - NOW[2])) < 1.5
    assert sigmas == (0.05, 2.0)
    manager.sees(NOW, moving=False)
    assert len(manager.sent) == 1


def test_it_does_not_guess(manager):
    manager._on_wheels_spin(spin_since(50))                             # nobody knows where it was
    manager.sees(NOW, moving=False)
    assert manager.sent == [] and manager.spun_from is None
    manager.trusted.add(49.0, (3.0, 1.5, 0.0))                          # and there the scan does not fit at all
    manager._on_wheels_spin(spin_since(50))
    manager.sees(NOW, moving=False)
    manager.sees(NOW, moving=False)
    assert manager.sent == [] and manager.spun_from is None             # the search of the whole map takes over
