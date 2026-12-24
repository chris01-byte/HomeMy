"""The localization manager after the wheels have spun: the robot stands where it stood, a little turned."""

import math
import pathlib

import numpy as np
import pytest

rclpy = pytest.importorskip("rclpy")
from geometry_msgs.msg import TransformStamped  # noqa: E402
from nav_msgs.msg import OccupancyGrid, Odometry  # noqa: E402
from sensor_msgs.msg import LaserScan  # noqa: E402
from std_msgs.msg import Header, String  # noqa: E402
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

    def sees(pose, moving, beside=25.0):
        """One second later: the odometry, and a scan from there. ``beside``: something that the map does not know stands so near
        ahead."""

        node.clock += 1.0
        odometry = Odometry()
        odometry.twist.twist.linear.x = 0.1 * moving
        node._on_odom(odometry)
        world.pose[:] = pose
        angles, ranges = world.laser(720, 25.0, 0.01, rng)
        ranges = np.where(np.abs(angles) < 0.9, np.minimum(ranges, beside), ranges)
        scan = LaserScan(angle_min=float(angles[0]), angle_increment=2 * math.pi / 720, range_min=0.05, range_max=25.0)
        scan.header.frame_id = "lidar_link"
        scan.ranges = [float(r) for r in apply_mask(ranges, float(angles[0]), 2 * math.pi / 720, sectors)]
        node._on_scan(scan)
        node._match_nearby(node.clock)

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
    assert manager.sent == [] and manager.look_near is None
    manager.trusted.add(49.0, (3.0, 1.5, 0.0))                          # and there the scan does not fit at all
    manager._on_wheels_spin(spin_since(50))
    manager.sees(NOW, moving=False)
    manager.sees(NOW, moving=False)
    assert manager.sent == [] and manager.look_near is None             # the search of the whole map takes over


def test_without_a_way_it_looks_where_it_stands_and_forgets_old_obstacles(manager, monkeypatch):
    """A position 8 cm off closes a narrow door on the costmap, and a robot at rest never puts it right by itself."""

    off = (NOW[0] + 0.05, NOW[1] - 0.06, NOW[2] - math.radians(1.5))
    monkeypatch.setattr(manager, "_robot_pose", lambda: off)
    manager.sees(NOW, moving=True)                                      # it has just arrived there
    manager.guard.ready = True
    manager._on_look_again(String(data="no way"))
    assert manager.guard.ready and manager.obstacles.stale              # nobody plans before the costmap is empty
    manager.sees(NOW, moving=False)
    [(pose, sigmas, _)] = manager.sent
    assert math.dist(pose[:2], NOW[:2]) < 0.04 and abs(math.degrees(pose[2] - NOW[2])) < 1.5 and sigmas == (0.05, 2.0)
    manager.obstacles.stale = False                                     # beside something big that the map does not know
    manager._on_look_again(String(data="no way"))
    manager.sees(NOW, moving=False, beside=0.45)
    assert len(manager.sent) == 1 and manager.look_near is None and manager.obstacles.stale     # the costmap is emptied all the same
    assert manager.guard.ready and not manager.moved                    # where little fits, the trust could not be gained anew


def test_a_robot_that_was_pushed_after_an_emergency_stop_finds_itself_or_knows_that_it_does_not_know(manager, monkeypatch):
    """Without motor power its wheels report nothing. The search up to 12 cm took a wrong place for certain in 7 of 10 cases after
    30 cm (simulation, 2026-12-24)."""

    monkeypatch.setattr(manager, "_robot_pose", lambda: (NOW[0] + 0.30, NOW[1] - 0.25, NOW[2] + math.radians(35.0)))
    manager.sees(NOW, moving=False)
    manager.guard.ready = True
    manager._on_look_again(String(data=lm.MAYBE_MOVED))
    manager.sees(NOW, moving=False)
    [(pose, _, _)] = manager.sent
    assert math.dist(pose[:2], NOW[:2]) < 0.04 and abs(math.degrees(pose[2] - NOW[2])) < 1.5

    # Too far for this search. At its rim the scan fits well and is wrong.
    monkeypatch.setattr(manager, "_robot_pose", lambda: (NOW[0], NOW[1] + 0.75, NOW[2]))
    for reason, moved in (("no way", False), (lm.MAYBE_MOVED, True)):
        manager.guard.ready = True
        manager._on_look_again(String(data=reason))
        manager.sees(NOW, moving=False)
        assert len(manager.sent) == 1 and manager.moved is moved and manager.guard.ready is not moved
    monkeypatch.setattr(manager.guard, "update", lambda check: pytest.fail("trusted again without a search"))
    manager.last_check_at = 0.0
    manager.sees(NOW, moving=False)
    lm.LocalizationManager._send_initial_pose(manager, NOW, (0.1, 3.0), "global_search")
    assert not manager.moved                                            # found


def answers(state, label):
    """A lifecycle node in this state; ``asked`` collects the transitions."""

    reply = type("Reply", (), {"current_state": type("Now", (), {"id": state, "label": label})()})()
    asked = []

    def client(respond):
        return type("Client", (), {"service_is_ready": lambda _s: True, "call_async": lambda _s, request: respond(request)})()

    return (client(lambda _request: reply), client(lambda request: asked.append(request.transition.id))), asked


def test_slam_that_is_just_being_switched_does_not_count_as_off(manager):
    """It became active right after that and disturbed the localization for good (build server, 2026-12-24)."""

    for state, label, plan in ((lm.State.TRANSITION_STATE_CONFIGURING, "configuring", None), (lm.State.TRANSITION_STATE_ACTIVATING, "activating", None),
                               (lm.State.PRIMARY_STATE_UNCONFIGURED, "unconfigured", 0), (lm.State.PRIMARY_STATE_INACTIVE, "inactive", 0),
                               (lm.State.PRIMARY_STATE_ACTIVE, "active", 1)):
        manager.lifecycle_clients["slam"], _ = answers(state, label)
        manager.steps.clear()
        manager._ensure_state("slam", False)()
        future, after = manager.pending
        if plan is None:
            with pytest.raises(lm.StepFailed):
                after(future)
        else:
            after(future)
            assert len(manager.steps) == plan


def test_only_the_localization_manager_switches_slam():
    from launch.actions import DeclareLaunchArgument
    from launch.launch_description_sources import get_launch_description_from_python_launch_file
    from launch_ros.actions import LifecycleNode

    file = pathlib.Path(__file__).resolve().parents[1] / "launch" / "slam.launch.py"
    argument, slam = get_launch_description_from_python_launch_file(str(file)).entities
    assert isinstance(argument, DeclareLaunchArgument) and isinstance(slam, LifecycleNode)


def test_the_position_is_checked_on_while_it_looks_again_but_not_after_the_wheels_have_spun(manager, monkeypatch):
    checks = []
    monkeypatch.setattr(manager.guard, "update", checks.append)
    monkeypatch.setattr(manager, "_robot_pose", lambda: NOW)
    here = TransformStamped()
    here.header.frame_id, here.child_frame_id = "map", "base_link"
    here.transform.translation.x, here.transform.translation.y = NOW[:2]
    here.transform.rotation.z, here.transform.rotation.w = math.sin(NOW[2] / 2), math.cos(NOW[2] / 2)
    manager.tf_buffer.set_transform_static(here, "test")
    manager.latest_map.header.frame_id, manager.amcl_cov, manager.initial_pose_sent_at = "map", (200.0, 0.02, 0.5), 50.0
    manager._on_map(manager.latest_map)
    manager.trusted.add(49.0, NOW)
    manager._on_wheels_spin(spin_since(50))
    manager.sees(NOW, moving=True)
    assert manager.look_near is not None and checks == []
    manager.look_near, manager.guard.ready = None, True
    manager._on_look_again(String(data="no way"))
    manager.sees(NOW, moving=True)
    assert manager.look_near is not None and len(checks) == 1
