"""The localization manager after the wheels have spun: the robot stands where it stood, a little turned."""

import json
import math
import pathlib
from types import SimpleNamespace

import numpy as np
import pytest

rclpy = pytest.importorskip("rclpy")
from geometry_msgs.msg import Point32, PolygonStamped, PoseStamped, TransformStamped  # noqa: E402
from nav_msgs.msg import OccupancyGrid, Odometry  # noqa: E402
from sensor_msgs.msg import LaserScan  # noqa: E402
from std_msgs.msg import Bool, Header, String  # noqa: E402
from test_relocalization_in_apartment import ORIGIN, RESOLUTION, geometry, lidar_like_map, sectors, world  # noqa: E402, F401

from homemy_lidar_bringup.scan_mask_core import apply_mask  # noqa: E402
from homemy_navigation import localization_manager_node as lm  # noqa: E402
from homemy_navigation.localization_core import step_from  # noqa: E402
from homemy_navigation.scan_pair import after_step  # noqa: E402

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
    node.told, node.moved_pub = [], SimpleNamespace(publish=lambda message: node.told.append(message.frame_id))
    node.heard_drive = True                     # else it says once that it does not know, see below
    node.sent = []
    node.puts = node._send_initial_pose
    node._send_initial_pose = lambda pose, sigmas, source, matched=1.0, unsure_m=0.0, goes_on=False: node.sent.append((pose, sigmas, source, matched))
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
        scan.header.frame_id, scan.header.stamp.sec = "lidar_link", int(node.clock)
        scan.ranges = [float(r) for r in apply_mask(ranges, float(angles[0]), 2 * math.pi / 720, sectors)]
        node._on_scan(scan)
        node._match_nearby(node.clock)

    node.sees = sees
    yield node
    node.destroy_node()
    rclpy.shutdown(context=context)


def drive(manager, ready, since, cannot_stop=None):
    manager._on_drive(String(data=json.dumps({"ready": ready, "motors_on_since": since, "cannot_stop": cannot_stop})))


def without_power(manager, until):
    """The motors lose their power now and have it back ``until`` seconds later. The wheels report nothing in between."""

    drive(manager, False, manager.motors_on_since)
    manager.clock += until
    drive(manager, False, manager.clock)
    drive(manager, True, manager.clock)
    drive(manager, True, manager.clock)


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
    [(pose, sigmas, *_)] = manager.sent
    assert math.dist(pose[:2], NOW[:2]) < 0.04 and abs(math.degrees(pose[2] - NOW[2])) < 1.5
    assert sigmas == (0.05, 2.0)
    manager.sees(NOW, moving=False)
    assert len(manager.sent) == 1


def test_where_too_much_is_new_it_stands_where_the_wheels_began_to_spin(manager, monkeypatch):
    """With its casters at a threshold it turned, and the wheels spun. 9 cm off by its odometry it searched the whole map, where 74 % of the scan
    fitted at best, and lost the order (home of an independent agent, whole software, 2026-12-29)."""

    manager.anchor.set(BEFORE, (0.0, 0.0, 0.0), path_m=1.5)
    monkeypatch.setattr(lm, "search_around", lambda scorer, points, pose, **laser: SimpleNamespace(
        x_m=pose[0] + 0.4, y_m=pose[1], yaw_rad=pose[2], at_rim=False, endpoint_within_0_15_m_ratio=0.7, score=0.7))
    sent = []
    monkeypatch.setattr(manager, "_send_initial_pose", lambda *what: sent.append(what))
    for i in range(10):
        manager.trusted.add(40.0 + i, BEFORE)
    manager._on_wheels_spin(spin_since(49))
    manager.sees(BEFORE, moving=True)
    manager.sees(BEFORE, moving=False)
    [(pose, _sigmas, source, _matched, unsure_m)] = sent
    assert pose == BEFORE and source == "where the wheels began to spin" and unsure_m == 1.5


def test_it_does_not_guess(manager):
    manager._on_wheels_spin(spin_since(50))                             # nobody knows where it was
    manager.sees(NOW, moving=False)
    assert manager.sent == [] and manager.look is None
    manager.trusted.add(49.0, (3.0, 1.5, 0.0))                          # and there the scan does not fit at all
    manager._on_wheels_spin(spin_since(50))
    manager.sees(NOW, moving=False)
    manager.sees(NOW, moving=False)
    assert manager.sent == [] and manager.look is None             # the search of the whole map takes over


def test_without_a_way_it_looks_where_it_stands_and_forgets_old_obstacles(manager, monkeypatch):
    """A position 8 cm off closes a narrow door on the costmap, and a robot at rest never puts it right by itself."""

    off = (NOW[0] + 0.05, NOW[1] - 0.06, NOW[2] - math.radians(1.5))
    monkeypatch.setattr(manager, "_robot_pose", lambda: off)
    manager.sees(NOW, moving=True)                                      # it has just arrived there
    manager.guard.ready = True
    manager._on_look_again(String(data="no way"))
    assert manager.guard.ready and manager.obstacles.stale              # nobody plans before the costmap is empty
    manager.sees(NOW, moving=False)
    [(pose, sigmas, *_)] = manager.sent
    assert math.dist(pose[:2], NOW[:2]) < 0.04 and abs(math.degrees(pose[2] - NOW[2])) < 1.5 and sigmas == (0.05, 2.0)
    manager.obstacles.stale = False                                     # beside something big that the map does not know
    manager._on_look_again(String(data="no way"))
    manager.sees(NOW, moving=False, beside=0.45)
    assert len(manager.sent) == 1 and manager.look is None and manager.obstacles.stale     # the costmap is emptied all the same
    assert manager.guard.ready and not manager.moved                    # where little fits, the trust could not be gained anew


def test_in_a_room_that_the_map_hardly_knows_it_compares_what_the_map_does_know(manager, monkeypatch):
    """Turning round in the kitchen left it 3 degrees askew. 72 % of the scan fitted, 85 were wanted, nothing was put right, and for two
    minutes no way led out of the door: on the costmap its posts stood twice (simulation, 2026-12-26)."""

    here = (5.6, 0.5, 2.8)
    grid = np.array(manager.latest_map.data, dtype=np.int16).reshape(manager.latest_map.info.height, -1)
    xs = ORIGIN[0] + (np.arange(grid.shape[1]) + 0.5) * RESOLUTION
    ys = ORIGIN[1] + (np.arange(grid.shape[0]) + 0.5) * RESOLUTION
    grid[np.ix_((ys > -0.9) & (ys < 1.65), (xs > 6.1) & (xs < 7.8))] = -1       # whoever mapped only looked in through the door
    manager.latest_map.data = grid.ravel().tolist()
    monkeypatch.setattr(manager, "_robot_pose", lambda: (here[0] - 0.01, here[1] + 0.01, here[2] + math.radians(3.0)))
    manager.sees(here, moving=True)
    manager.guard.ready = True
    manager._on_look_again(String(data="no way"))
    manager.sees(here, moving=False)
    [(pose, _sigmas, source, matched)] = manager.sent
    assert math.dist(pose[:2], here[:2]) < 0.04 and abs(math.degrees(pose[2] - here[2])) < 1.0
    assert source == "a match near where it stood" and 0.6 < matched < 0.85     # so much and no more can be asked for afterwards
    manager._on_look_again(String(data="no way"))
    manager.sees(here, moving=False, beside=0.45)                       # somebody stands there on known ground: that is no evidence
    assert len(manager.sent) == 1


def test_a_robot_that_was_pushed_without_motor_power_finds_itself_or_knows_that_it_does_not_know(manager, monkeypatch):
    """Its wheels report nothing, and here it has not seen anything before that. The search up to 12 cm took a wrong place for certain
    in 7 of 10 cases after 30 cm (simulation, 2026-12-24)."""

    monkeypatch.setattr(manager, "_robot_pose", lambda *_: (NOW[0] + 0.30, NOW[1] - 0.25, NOW[2] + math.radians(35.0)))
    manager.sees(NOW, moving=False)
    manager.guard.ready = True
    drive(manager, False, None)
    without_power(manager, until=8.0)
    manager.sees(NOW, moving=False)
    [(pose, *_)] = manager.sent
    assert math.dist(pose[:2], NOW[:2]) < 0.04 and abs(math.degrees(pose[2] - NOW[2])) < 1.5
    assert manager.told == ["unknown"]                                  # no scan from before says how it came here

    # Too far for this search. At its rim the scan fits well and is wrong.
    monkeypatch.setattr(manager, "_robot_pose", lambda *_: (NOW[0], NOW[1] + 0.75, NOW[2]))
    for power_lost in (False, True):
        manager.guard.ready, moved = True, power_lost
        if power_lost:
            without_power(manager, until=8.0)
        else:
            manager._on_look_again(String(data="no way"))
        manager.sees(NOW, moving=False)
        assert len(manager.sent) == 1 and manager.moved is moved and manager.guard.ready is not moved
    monkeypatch.setattr(manager.guard, "update", lambda check: pytest.fail("trusted again without a search"))
    manager.last_check_at = 0.0
    manager.sees(NOW, moving=False)
    lm.LocalizationManager._send_initial_pose(manager, NOW, (0.1, 3.0), "global_search")
    assert not manager.moved                                            # found


def test_after_an_emergency_stop_of_any_length_it_looks_whether_somebody_has_moved_it(manager):
    """tf2 forgets after 10 s. The wheels report again a moment before AMCL does, and then no time has both. It said that nobody knows, forgot
    the way it had come, and waited for a person in the middle of a door (long drive "nothalt" on main, 2026-12-31)."""

    def tells(parent, child, pose, at):
        message = TransformStamped()
        message.header.frame_id, message.child_frame_id, message.header.stamp.sec = parent, child, int(at)
        message.transform.translation.x, message.transform.translation.y = pose[:2]
        message.transform.rotation.z, message.transform.rotation.w = math.sin(pose[2] / 2.0), math.cos(pose[2] / 2.0)
        manager.tf_buffer.set_transform(message, "test")

    drive(manager, True, None)
    for _ in range(4):
        tells(manager.map_frame, manager.odom_frame, (0.0, 0.0, 0.0), manager.clock + 1.0)
        tells(manager.odom_frame, manager.base_frame, NOW, manager.clock + 1.0)
        manager.sees(NOW, moving=False)
        manager.trusted.add(manager.clock, NOW)
    drive(manager, False, None)
    manager.clock += 60.0
    drive(manager, False, manager.clock)
    for _ in range(2):
        manager.clock += 1.0
        tells(manager.odom_frame, manager.base_frame, NOW, manager.clock)
    assert manager._robot_pose() is None
    drive(manager, True, manager.clock)
    manager.sees(NOW, moving=False)
    assert manager.told == [] and manager.look is None                  # it stands where it stood
    [(pose, *_)] = manager.sent
    assert math.dist(pose[:2], NOW[:2]) < 0.04


HERE = (6.3, 3.2, 2.2)                          # in the bedroom, which the map knows from its door only
PUSHED = (HERE[0] - 0.10, HERE[1] + 0.05, HERE[2] + math.radians(20.0))


@pytest.fixture
def hardly_known(manager, monkeypatch):
    """The robot has stood there for a while, sure of its position. Half of the scan fits the map there."""

    info, data = manager.latest_map.info, np.array(manager.latest_map.data, dtype=np.int16).reshape(manager.latest_map.info.height, -1)
    x = info.origin.position.x + (np.arange(info.width) + 0.5) * info.resolution
    data[:, x > 7.2] = -1
    manager.latest_map.data = data.ravel().tolist()
    manager.latest_map.header.frame_id = "map"
    manager._on_map(manager.latest_map)
    manager.asked_for = []
    monkeypatch.setattr(manager, "_robot_pose", lambda stamp=None: manager.asked_for.append(stamp) or HERE)
    drive(manager, True, None)
    for _ in range(4):
        manager.sees(HERE, moving=False)
        manager.trusted.add(manager.clock, HERE)
    manager.guard.ready = True
    return manager


def test_pushed_where_the_map_hardly_knows_the_room_it_knows_how_far_it_was_moved(hardly_known):
    """It believed to stand where it stood before the push, planned from there and found no way three times (simulation, 2026-12-25)."""

    manager = hardly_known
    without_power(manager, until=8.0)
    stamp = next(stamp for stamp in manager.asked_for if stamp is not None)
    assert manager.clock - 8.0 - 1.0 == stamp.nanoseconds * 1e-9         # until the drive notices it, the robot rolls on uncounted
    manager.sees(PUSHED, moving=False)
    [(pose, _, source, matched)] = manager.sent
    assert math.dist(pose[:2], PUSHED[:2]) < 0.03 and abs(math.degrees(pose[2] - PUSHED[2])) < 1.5
    assert source == "how far it was moved" and 0.4 < matched < 0.8 and not manager.moved
    assert manager.told == ["moved"]                                    # whoever remembers a way back forgets it


def test_pushed_too_far_there_it_does_not_trust_its_position_any_more(hardly_known):
    without_power(hardly_known, until=8.0)
    hardly_known.sees((7.0, 2.2, 0.4), moving=False)
    assert hardly_known.sent == [] and hardly_known.moved and not hardly_known.guard.ready
    assert hardly_known.told == ["moved"]


def test_not_pushed_it_goes_on_trusting_its_position_there(hardly_known):
    without_power(hardly_known, until=8.0)
    hardly_known.sees(HERE, moving=False)
    assert hardly_known.sent == [] and not hardly_known.moved and hardly_known.guard.ready and hardly_known.look is None
    assert hardly_known.told == []                                      # and it still knows on which way it came


@pytest.fixture
def sure(manager, monkeypatch):
    """The robot stands at NOW and is sure of it, as in a drive: every scan is checked against the map there."""

    here = TransformStamped()
    here.header.frame_id, here.child_frame_id = "map", "base_link"
    here.transform.translation.x, here.transform.translation.y = NOW[:2]
    here.transform.rotation.z, here.transform.rotation.w = math.sin(NOW[2] / 2), math.cos(NOW[2] / 2)
    manager.tf_buffer.set_transform_static(here, "test")
    manager.latest_map.header.frame_id, manager.initial_pose_sent_at = "map", 50.0
    manager._on_map(manager.latest_map)
    monkeypatch.setattr(manager, "_robot_pose", lambda *_: NOW)
    drive(manager, True, None)
    manager.amcl_cov = (200.0, 0.02, 0.5)
    for _ in range(4):
        manager.sees(NOW, moving=False)
    assert manager.guard.ready and manager.rest is not None
    return manager


def test_somebody_carries_the_robot_away_while_its_wheels_stand(sure):
    """Nothing reports that. The scan fits no more, and two scans tell that it was moved. Too far to say where to: the whole map is searched."""

    sure.sees(HERE, moving=False)
    assert not sure.guard.ready and sure.look is not None or sure.moved
    sure.sees(HERE, moving=False)
    assert sure.moved and not sure.guard.ready and sure.sent == [] and sure.told == ["moved"]


def test_somebody_drags_the_robot_a_little_while_its_wheels_stand(sure):
    there = (NOW[0] - 0.30, NOW[1] + 0.25, NOW[2] + math.radians(40.0))
    for _ in range(2):
        sure.sees(there, moving=False)
    [(pose, _, source, _matched)] = sure.sent
    assert math.dist(pose[:2], there[:2]) < 0.04 and abs(math.degrees(pose[2] - there[2])) < 1.5
    assert source == "how far it was moved" and not sure.moved


def test_a_new_thing_that_fills_half_the_view_costs_it_nothing_if_the_rest_fits(sure, monkeypatch):
    """Somebody opens a cupboard right in front of it. All around looks different, but on known ground enough fits."""

    monkeypatch.setattr(sure.index, "on_known_ground", lambda points: (0.76, 0.65))
    for beside in (0.5, 0.5, 0.5):
        sure.sees(NOW, moving=False, beside=beside)
    assert sure.guard.last.agreement < 0.85 and sure.guard.ready and sure.look is None and sure.told == []


def test_while_it_drives_the_scan_from_the_last_halt_says_nothing(sure, monkeypatch):
    monkeypatch.setattr(sure.index, "agreement", lambda points: (0.45, 400))
    monkeypatch.setattr(sure.index, "on_known_ground", lambda points: (0.66, 0.65))
    sure.sees((NOW[0] + 0.4, NOW[1], NOW[2]), moving=True)
    assert sure.rest is None and sure.look is None and sure.guard.ready


@pytest.fixture
def driving(manager, monkeypatch):
    """The robot drives from a place where it was sure of its position. ``goes(there, amcl, wheels)``: where it is, and what AMCL and its
    wheels say about that, all on the map."""

    def frame(parent, child, pose):
        transform = TransformStamped()
        transform.header.frame_id, transform.child_frame_id = parent, child
        transform.transform.translation.x, transform.transform.translation.y = pose[:2]
        transform.transform.rotation.z, transform.transform.rotation.w = math.sin(pose[2] / 2), math.cos(pose[2] / 2)
        manager.tf_buffer.set_transform_static(transform, "test")

    def goes(there, amcl, wheels, beside=25.0):
        odom = step_from(BEFORE, wheels)                                # by the wheels it began at 0
        frame("odom", "base_link", odom)
        frame("map", "odom", after_step(amcl, step_from(odom, (0.0, 0.0, 0.0))))
        manager.amcl_cov = (manager.clock + 1.0, 0.02, 0.5)
        manager.sees(there, moving=True, beside=beside)

    manager.goes = goes
    manager.latest_map.header.frame_id, manager.initial_pose_sent_at = "map", 50.0
    manager._on_map(manager.latest_map)
    drive(manager, True, None)
    for _ in range(3):
        goes(BEFORE, BEFORE, BEFORE)
    assert manager.guard.ready and manager.anchor.pose == pytest.approx(BEFORE)
    return manager


def ahead(pose, metres, aside=0.0, turned=0.0):
    return after_step(pose, (metres, aside, math.radians(turned)))


@pytest.mark.parametrize("fits", [0.67, None])
def test_if_amcl_drifts_away_from_the_wheels_the_scan_decides_who_is_right(driving, monkeypatch, fits):
    """In front of an open cupboard AMCL took the back of it for the closed front, in small steps, and at first enough of the scan fitted
    after each of them (simulation, 2026-12-27)."""

    if fits is not None:
        monkeypatch.setattr(driving.index, "agreement", lambda points: (fits, 400))
    for step in range(1, 9):
        there = ahead(BEFORE, 0.05 * step)
        driving.goes(there, ahead(there, -0.02 * step, aside=0.01 * step, turned=0.5 * step), there)
        if driving.sent:
            break
        assert driving.anchor.pose == pytest.approx(BEFORE)
    [(pose, sigmas, source, matched)] = driving.sent
    assert step in (5, 6) and pose == pytest.approx(there) and source == "its wheels" and sigmas == (0.02, 1.0)
    assert matched == fits or fits is None and matched > 0.9


def test_if_the_wheels_have_slipped_amcl_goes_on(driving):
    there = ahead(BEFORE, 0.4)
    for beside in (25.0, 0.6):                                          # the second time somebody stands ahead
        driving.goes(there, there, ahead(there, 0.2, aside=0.1, turned=6.0), beside=beside)
        assert driving.sent == [] and driving.guard.ready and driving.anchor.pose == pytest.approx(there)


def test_among_new_things_it_goes_on_trusting_its_position_as_long_as_the_wheels_vouch_for_it(driving, monkeypatch):
    monkeypatch.setattr(driving.index, "agreement", lambda points: (0.45, 400))
    monkeypatch.setattr(driving.index, "on_known_ground", lambda points: (0.5, 0.9))
    asked = []
    monkeypatch.setattr(driving, "_best_around", lambda now, scan: asked.append(now) or False)
    monkeypatch.setattr(driving, "_exactly_here", lambda now, scan: False)                      # that is for what has gone
    for step in range(1, 13):
        there = ahead(BEFORE, 0.05 * step)
        driving.goes(there, there, there)
        assert driving.guard.ready and not asked
    driving.anchor.path_m = 6.0                                 # now it has come too far without a scan that fits: the search around decides
    driving.goes(ahead(BEFORE, 0.65), ahead(BEFORE, 0.65), ahead(BEFORE, 0.65))
    assert not driving.guard.ready and len(asked) == 1


@pytest.mark.parametrize("there, trusted", [((0.0, 0.0), True), ((0.25, 0.0), False)])
def test_where_the_wheels_no_longer_vouch_the_search_around_it_decides(driving, monkeypatch, there, trusted):
    monkeypatch.setattr(driving.index, "agreement", lambda points: (0.45, 400))
    monkeypatch.setattr(driving.index, "on_known_ground", lambda points: (0.5, 0.9))
    monkeypatch.setattr(lm, "search_around", lambda scorer, points, pose, **laser: SimpleNamespace(
        x_m=pose[0] + there[0], y_m=pose[1] + there[1], yaw_rad=pose[2], at_rim=False))
    driving.anchor.path_m = 6.1
    for _ in range(3):
        driving.goes(BEFORE, BEFORE, BEFORE)
        if driving.around_future is not None:
            driving.around_future.exception(timeout=5.0)
    assert driving.guard.ready is trusted


@pytest.mark.parametrize("fits, right", [(0.80, True), (0.50, False)])
def test_found_elsewhere_three_times_it_goes_there_although_the_wheels_vouch(driving, monkeypatch, fits, right):
    """The wheels had slipped, AMCL had followed them, and nothing contradicted: the robot stayed 25 cm beside the truth (home w6_3, 2026-12-30)."""

    really = ahead(BEFORE, -0.25)
    monkeypatch.setattr(driving.index, "agreement", lambda points: (0.55, 400))
    monkeypatch.setattr(driving, "_agreement", lambda pose, points, laser: fits if math.dist(pose[:2], really[:2]) < 0.05 else 0.45)
    monkeypatch.setattr(lm, "search_around", lambda scorer, points, pose, **laser: SimpleNamespace(
        x_m=really[0], y_m=really[1], yaw_rad=really[2], at_rim=False))
    driving.trusted.add(1.0, BEFORE)
    for _ in range(6):
        driving.goes(BEFORE, BEFORE, BEFORE)
        if driving.around_future is not None:
            driving.around_future.exception(timeout=5.0)
        if driving.sent:
            break
    assert [pose == pytest.approx(really) for pose, *_ in driving.sent] == [True] * right
    if right:
        assert driving.sent[0][2:] == ("where the scan fits 25 cm away", 0.80) and driving.trusted.at(1.0) is None       # that was wrong as well


def the_l2_says(manager, really):
    """``/l2/footing`` for the scan that has just come: there the middle of the robot really is, as seen from where its wheels began to count."""

    message, (x, y, yaw) = PoseStamped(), after_step(step_from(BEFORE, really), (-0.0906, 0.0, 0.0))
    message.header.stamp, message.header.frame_id = manager.latest_scan.header.stamp, "odom"
    message.pose.position.x, message.pose.position.y = x, y
    message.pose.orientation.z, message.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    manager._on_footing(message)
    if manager.slip_check is not None:
        manager.slip_check[0].exception(timeout=5.0)
        manager._on_footing(message)                                    # one more word of it, and the answer is there


@pytest.fixture
def slipping(driving):
    """It crawls through a door, and at the threshold the wheels slip on: the robot stands, and AMCL believes the wheels."""

    driving.ways = []
    driving.way_pub = SimpleNamespace(publish=driving.ways.append)

    def slips(metres, step=0.05):
        for k in range(1, round(metres / step) + 1):
            wheels = ahead(BEFORE, step * k)
            driving.goes(BEFORE, wheels, wheels)
            the_l2_says(driving, BEFORE)
            if driving.sent:
                return k
        return None

    middle = TransformStamped()
    middle.header.frame_id, middle.child_frame_id = "base_link", "base_footprint"
    middle.transform.translation.x, middle.transform.rotation.w = -0.0906, 1.0
    driving.tf_buffer.set_transform_static(middle, "test")
    driving.slips = slips
    the_l2_says(driving, BEFORE)
    return driving


def test_when_the_wheels_slip_the_position_is_put_right_at_once(slipping):
    """It ran 10 to 45 cm ahead within 15 s, right between the posts, and the robot turned into the leaf (homes w4_4, w6_3 and w1_4, 2026-12-30)."""

    slipping.trusted.add(1.0, BEFORE)
    assert slipping.slips(0.40) == 1
    [(pose, sigmas, source, matched)] = slipping.sent
    assert math.dist(pose[:2], BEFORE[:2]) < 0.015 and abs(math.degrees(pose[2] - BEFORE[2])) < 1.0
    assert sigmas == (0.02, 1.0) and source == "its scans: the wheels have slipped, AMCL is 5 cm away" and matched > 0.9
    assert slipping.trusted.at(1.0) is None                             # where it was in the meantime is wrong
    # Whoever remembers places in the frame of the wheels hears of it at once.
    assert slipping.ways[-1].header.frame_id == "odom" and math.hypot(slipping.ways[-1].pose.position.x, slipping.ways[-1].pose.position.y) < 0.015


def test_turning_on_the_spot_is_no_slipping(slipping):
    """What the L2 speaks of lies 9 cm behind the axle. Taken for the axle, every turn looked like a slip (whole software, 2026-12-30)."""

    for step in range(1, 13):
        there = ahead(BEFORE, 0.0, turned=15.0 * step)
        slipping.goes(there, there, there)
        the_l2_says(slipping, there)
    assert slipping.sent == [] and not slipping.slipped.sure and not slipping.slipped.unproven


def test_the_robot_does_not_stop_for_that(slipping):
    slipping._send_initial_pose = slipping.puts
    ready, sent, path = slipping.guard.ready, slipping.initial_pose_sent_at, slipping.anchor.path_m
    slipping.slips(0.05)
    assert ready and slipping.guard.ready and slipping.initial_pose_sent_at > sent and not slipping.obstacles.stale
    assert slipping.anchor.pose[:2] == pytest.approx(BEFORE[:2], abs=0.015) and slipping.anchor.path_m >= path


def test_when_the_wheels_spin_nobody_stops_and_looks_as_long_as_the_scans_tell_it(slipping):
    """It stood there for 3 s each time, with its casters at the threshold (home w6_3, whole software, 2026-12-30)."""

    slipping.trusted.add(slipping.clock, BEFORE)
    slipping._on_wheels_spin(spin_since(int(slipping.clock)))
    assert slipping.guard.ready and slipping.look is None
    slipping.slipped.unproven = True                                    # the scans cannot be compared, or the program of the L2 is gone
    slipping._on_wheels_spin(spin_since(int(slipping.clock)))
    assert not slipping.guard.ready and slipping.look is not None
    slipping.look, slipping.guard.ready, slipping.slipped.unproven = None, True, False
    slipping.clock += 5.0
    slipping.trusted.add(slipping.clock, BEFORE)
    slipping._on_wheels_spin(spin_since(int(slipping.clock)))
    assert not slipping.guard.ready and slipping.look is not None


def test_a_place_where_the_scan_fits_better_does_not_mislead_it(driving, monkeypatch):
    """A leaf stood half open that was wide open on the map. Three times in a row the scan fitted better 11 cm aside, and the robot was put there
    (home w6_3, whole software, 2026-12-30)."""

    there = ahead(BEFORE, 0.0, aside=0.11)
    monkeypatch.setattr(driving.index, "agreement", lambda points: (0.77, 400))
    monkeypatch.setattr(driving, "_agreement", lambda pose, points, laser: 0.88 if math.dist(pose[:2], there[:2]) < 0.05 else 0.77)
    monkeypatch.setattr(lm, "search_around", lambda scorer, points, pose, **laser: SimpleNamespace(
        x_m=there[0], y_m=there[1], yaw_rad=there[2], at_rim=False))
    for told in (True, False):                                          # without the program of the L2 nobody would notice that the wheels slip
        for _ in range(6):
            driving.goes(BEFORE, BEFORE, BEFORE)
            if told:
                the_l2_says(driving, BEFORE)
            if driving.around_future is not None:
                driving.around_future.exception(timeout=5.0)
        assert bool(driving.sent) is not told


def test_what_the_wheels_did_not_count_proves_nothing_against_amcl(driving):
    driving.uncounted = True
    driving.goes(ahead(BEFORE, 0.4), ahead(BEFORE, 0.1), ahead(BEFORE, 0.4))
    assert driving.sent == [] and driving.anchor.pose is None


def test_after_its_own_start_it_cannot_know_what_happened_before(manager):
    manager.heard_drive = False
    drive(manager, False, None)
    assert manager.told == []
    drive(manager, True, None)
    drive(manager, True, None)
    assert manager.told == ["unknown"]


@pytest.mark.parametrize("why", ["no scan", "mapping", "it spins"])
def test_if_nobody_can_say_whether_it_was_pushed_it_says_so(hardly_known, why):
    """Then nobody may go back on the way that was known before."""

    manager = hardly_known
    if why == "mapping":
        manager.mode = lm.MODE_MAPPING
    without_power(manager, until=8.0)
    if why == "no scan":
        manager.clock += 6.0
        manager._match_nearby(manager.clock)
    elif why == "it spins":
        manager.trusted.add(manager.clock, HERE)
        manager._on_wheels_spin(spin_since(int(manager.clock)))
    assert manager.told == ["unknown"]


def test_a_connection_that_was_gone_for_a_moment_says_nothing_about_the_wheels(hardly_known):
    """The motors held them all the time, so the scan from before is no use at the next loss of power either."""

    drive(hardly_known, False, None)
    assert hardly_known.before is not None
    drive(hardly_known, True, None)
    assert hardly_known.before is None and hardly_known.look is None and hardly_known.told == []


def test_after_a_motor_that_could_not_be_stopped_it_looks_how_far_the_robot_has_come(hardly_known):
    """Its wire broke while it turned. It went on and turned the robot by 27 degrees per second (simulation, 2026-12-25)."""

    manager = hardly_known
    drive(manager, False, None, cannot_stop="left")
    manager.clock += 1.5
    drive(manager, True, None)                                          # the driver reaches it again and has stopped it
    manager.sees(PUSHED, moving=False)
    [(pose, _, source, _matched)] = manager.sent
    assert math.dist(pose[:2], PUSHED[:2]) < 0.03 and abs(math.degrees(pose[2] - PUSHED[2])) < 1.5
    assert source == "how far it was moved" and not manager.moved and manager.told == ["moved"]


@pytest.mark.parametrize("broken", ["{", "[]", "3", "null"])
def test_a_broken_message_of_the_drive_is_ignored(manager, broken):
    manager._on_drive(String(data=broken))
    assert manager.motors_on_since == "unheard"


def test_both_costmaps_forget_what_nobody_can_see_any_more(manager, monkeypatch):
    """From nearby no ray of the L2 reaches as high as a head, and the place of somebody who had gone stayed occupied."""

    class Clear:
        def __init__(self, there):
            self.there, self.asked = there, 0

        def service_is_ready(self):
            return self.there

        def call_async(self, _request):
            self.asked += 1
            return type("Future", (), {"done": lambda _self: True})()

    monkeypatch.setattr(manager, "_robot_pose", lambda *_: NOW)
    monkeypatch.setattr(manager.guard, "is_ready", lambda _now: True)
    monkeypatch.setattr(lm, "save_last_pose", lambda *_: None)
    manager.loaded = manager.saved = lm.SavedMapRef("the map", "map.yaml", 1)
    for there in ((True, True), (True, False)):                         # one of them may not run yet
        manager.clear_clients = [Clear(t) for t in there]
        manager._on_look_again(String(data="ahead"))
        for _ in range(4):
            manager._tick()
            manager.clock += 1.0
        assert [client.asked for client in manager.clear_clients] == [int(t) for t in there]
        assert not manager.obstacles.stale
        manager.look = None


def test_what_it_does_not_see_from_here_it_does_not_forget(manager, monkeypatch):
    """A sofa barred the way into the living room, and the robot went round through the workshop. There it stopped to look again, forgot the sofa,
    turned back, saw the sofa: to and fro for a whole order of 420 s (home w1_6, whole software, 2026-12-30)."""

    class Clear:
        def __init__(self, there=True):
            self.there, self.asked = there, []

        def service_is_ready(self):
            return self.there

        def call_async(self, request):
            self.asked.append(getattr(request, "reset_distance", None))
            return SimpleNamespace(done=lambda: True)

    here, doubts, told = [NOW], [], []
    monkeypatch.setattr(manager, "_robot_pose", lambda *_: here[0])
    manager.gone = SimpleNamespace(doubt_small=lambda: doubts.append(1) or len(doubts) == 1, doubted=np.ones(4, dtype=bool), told=False)
    monkeypatch.setattr(manager, "_tell_gone", lambda now, changed=False: changed and told.append(now))
    monkeypatch.setattr(manager.guard, "is_ready", lambda _now: True)
    monkeypatch.setattr(lm, "save_last_pose", lambda *_: None)
    manager.loaded = manager.saved = lm.SavedMapRef("the map", "map.yaml", 1)

    def look_again(why, after_s=10.0):
        manager.clock += after_s
        everywhere, local, manager.clear_around = Clear(), Clear(), Clear()
        manager.clear_clients = [everywhere, local]
        manager._on_look_again(String(data=why))
        for _ in range(4):
            manager._tick()
            manager.clock += 1.0
        manager.look = None
        assert not manager.obstacles.stale and len(local.asked) == 1            # that one knows the surroundings only
        return len(everywhere.asked), manager.clear_around.asked

    near, everything = (0, [pytest.approx(5.0)]), (1, [])                       # 2.5 m to each side
    assert look_again("no way") == near and not doubts
    assert look_again("ahead") == near and not doubts                           # only something in front of it
    assert look_again("no way") == near and len(doubts) == len(told) == 1       # small things of the map may have been carried away
    assert look_again("no way") == everything                                   # and somebody may have stood where it does not see now
    assert look_again("no way") == near and look_again("no way") == near and len(doubts) == 2 and len(told) == 1
    here[0] = NOW[0] + 1.1, NOW[1], NOW[2]
    assert look_again("no way") == near and len(doubts) == 2                    # it stands somewhere else now
    assert look_again("no way", after_s=60.0) == near and len(doubts) == 2      # another order

    manager.clock += 60.0
    manager.clear_clients, manager.clear_around = [Clear(), Clear()], Clear(there=False)
    manager._on_look_again(String(data="ahead"))
    manager._tick()
    assert [len(client.asked) for client in manager.clear_clients] == [1, 1]    # a costmap that knows only how to forget everything


@pytest.mark.parametrize("source, beside, turned, everywhere", [
    ("where it stood", 0.03, 0.5, False), ("after moving", 0.05, 2.0, False), ("where it stood", 0.14, 0.5, True), ("where it stood", 0.02, 5.0, True),
    ("stored", 0.0, 0.0, True), ("global_search", 0.03, 0.5, True)])
def test_what_it_saw_from_a_wrong_place_it_forgets_everywhere(manager, monkeypatch, source, beside, turned, everywhere):
    monkeypatch.setattr(manager, "_robot_pose", lambda *_: (NOW[0] + beside, NOW[1], NOW[2] + math.radians(turned)))
    lm.LocalizationManager._send_initial_pose(manager, NOW, (0.05, 2.0), source, 0.8)
    assert manager.obstacles.stale and manager.obstacles.everywhere is everywhere


def answers(state, label):
    """A lifecycle node in this state; ``asked`` collects the transitions."""

    reply = type("Reply", (), {"current_state": type("Now", (), {"id": state, "label": label})()})()
    asked = []

    def client(respond):
        return type("Client", (), {"service_is_ready": lambda _s: True, "call_async": lambda _s, request: respond(request)})()

    return (client(lambda _request: reply), client(lambda request: asked.append(request.transition.id))), asked


def test_who_only_drives_by_hand_keeps_the_map(manager):
    """Only a new map stops the navigation. It listened to "somebody may drive by hand", and whoever moved the robot lost the map."""

    heard = {subscription.topic_name for subscription in manager.subscriptions}
    assert "/homemy/mapping_mode/new_map" in heard and "/homemy/mapping_mode/active" not in heard
    for new_map in (False, True, False):
        manager._on_mapping_active(Bool(data=new_map))
        assert manager._mapping_wanted() == new_map
    manager.clock += 3.0                        # the mode manager is silent: then nobody makes a map
    manager.mapping_active = True
    assert not manager._mapping_wanted()


def test_a_mapping_run_begins_with_an_empty_map_even_if_the_first_try_failed(manager):
    """The second try forgot the reset, and the new run went on with the map of the run before."""

    from rclpy.task import Future

    resets = []

    def reset(_request):
        resets.append(Future())
        return resets[-1]

    for key in ("amcl", "map_server"):
        manager.lifecycle_clients[key], _ = answers(lm.State.PRIMARY_STATE_INACTIVE, "inactive")
    manager.lifecycle_clients["slam"], _ = answers(lm.State.PRIMARY_STATE_ACTIVE, "active")
    for pair in manager.lifecycle_clients.values():
        for client in pair:
            reply = client.call_async
            client.call_async = lambda request, reply=reply: (lambda future, value: (future.set_result(value), future)[1])(Future(), reply(request))
    manager.slam_reset = SimpleNamespace(service_is_ready=lambda: True, call_async=reset)
    manager.slam_params = SimpleNamespace(service_is_ready=lambda: False)
    manager.new_run = True
    manager._plan(lm.MODE_MAPPING)
    manager._run_steps(manager.clock)
    assert len(resets) == 1
    manager.clock += manager.service_timeout_s + 0.1            # a busy computer: no answer in time
    manager._run_steps(manager.clock)
    assert manager.target is None and manager.new_run
    manager._plan(lm.MODE_MAPPING)
    manager._run_steps(manager.clock)
    assert len(resets) == 2
    resets[-1].set_result(object())
    manager._run_steps(manager.clock)
    assert not manager.new_run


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


@pytest.mark.parametrize("state, again", [("UNCONFIGURED", True), ("INACTIVE", True), ("ACTIVE", False), (None, False)])
def test_a_program_that_crashed_is_set_up_again(manager, state, again):
    """AMCL comes back unconfigured. Nobody else sets it up, and the robot stood still for good, because it did not know its position
    any more (2026-12-26). None: it crashed before it could answer."""

    from rclpy.task import Future

    asked = []

    def ask(_request):
        future = Future()
        if state is not None:
            number = getattr(lm.State, f"PRIMARY_STATE_{state}")
            future.set_result(SimpleNamespace(current_state=SimpleNamespace(id=number, label=state.lower())))
        asked.append(future)
        return future

    client = SimpleNamespace(service_is_ready=lambda: True, call_async=ask)
    manager.lifecycle_clients["amcl"] = (client, client)
    manager.lifecycle_clients["map_server"] = (SimpleNamespace(service_is_ready=lambda: False), None)
    planned = []
    manager._plan = planned.append
    for _ in range(10):
        manager.clock += 0.2
        manager._look_after_programs(manager.clock)
    assert bool(planned) is again and set(planned) <= {lm.MODE_NAVIGATION}
    assert state is not None or len(asked) == 1                 # one question at a time
    manager.clock += manager.service_timeout_s + 0.1
    manager._look_after_programs(manager.clock)
    manager.clock += lm.LOOK_AFTER_S + 0.1
    manager._look_after_programs(manager.clock)
    assert len(asked) >= 2                                      # it goes on asking


def test_after_a_crash_of_amcl_the_wheels_tell_where_the_robot_is(manager):
    """AMCL had last said that the odometry begins at (1, 2) and is turned by 90 degrees. Then it was gone, and the robot rolled on."""

    def frame(parent, child, x, y, yaw, second):
        transform = TransformStamped()
        transform.header.frame_id, transform.child_frame_id, transform.header.stamp.sec = parent, child, second
        transform.transform.translation.x, transform.transform.translation.y = x, y
        transform.transform.rotation.z, transform.transform.rotation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        manager.tf_buffer.set_transform(transform, "test")

    assert manager._pose_by_the_wheels() is None
    frame("map", "odom", 1.0, 2.0, math.pi / 2, 10)
    for second in range(8, 25):                                 # longer than the 10 s that TF remembers
        frame("odom", "base_link", 0.1 * second, 0.0, 0.0, second)
    assert manager._pose_by_the_wheels() == pytest.approx((1.0, 2.0 + 2.4, math.pi / 2))
    manager.saved = manager.loaded = SimpleNamespace(fingerprint="f", yaml_path="map.yaml", version="1")
    manager._plan(lm.MODE_NAVIGATION)
    manager.steps[-1]()
    [(pose, _sigmas, source, _matched)] = manager.sent
    assert source == "after_a_crash" and pose == pytest.approx((1.0, 4.4, math.pi / 2))


@pytest.mark.parametrize("wanted, then", [(False, lm.MODE_SLAM_HOLD), (True, lm.MODE_MAPPING)])
def test_after_a_crash_of_slam_the_map_until_then_is_kept_and_the_person_is_told(manager, wanted, then):
    """An empty map of the new slam_toolbox would replace the picture that can still be saved."""

    lost, planned, now = [], [], lm.State.PRIMARY_STATE_UNCONFIGURED
    manager.map_lost_pub = SimpleNamespace(publish=lost.append)
    manager.mode, manager.loaded, manager.saved, manager.saved_scanned_at = lm.MODE_MAPPING, None, None, manager.clock + 1000.0
    future = SimpleNamespace(done=lambda: True, result=lambda: SimpleNamespace(current_state=SimpleNamespace(id=now, label="")))
    manager.lifecycle_clients["slam"] = (SimpleNamespace(service_is_ready=lambda: True, call_async=lambda _request: future), None)
    manager._mapping_wanted = lambda: not lost or wanted        # the mapping mode hears it and ends, or nobody listens
    manager._plan = lambda target: planned.append((manager.clock, target))
    began = manager.clock
    for _ in range(15):
        manager.clock += 0.2
        manager._tick()
    assert len(lost) == 1 and manager.slam_lost and manager.mode == lm.MODE_SLAM_HOLD
    assert {target for _, target in planned} == ({then} if wanted else set())
    assert all(at - began > 1.0 for at, _ in planned)           # it leaves the mapping mode time to end


def test_after_its_own_crash_it_asks_amcl_and_not_the_file(manager, monkeypatch):
    """The stored pose is up to 2 s old, and AMCL has gone on all the time."""

    monkeypatch.setattr(lm, "load_last_pose", lambda *_: (9.0, 9.0, 0.0))
    manager.mode, manager.loaded = "unknown", None
    for known, source, pose in ((None, "stored", (9.0, 9.0, 0.0)), ((1.0, 2.0, 0.3), "amcl_went_on", (1.0, 2.0, 0.3))):
        manager._robot_pose = lambda known=known: known
        manager._set_loaded(SimpleNamespace(fingerprint="f"), None)
        assert manager.sent.pop()[::2] == (pose, source)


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
    assert manager.look is not None and checks == []
    manager.look, manager.guard.ready = None, True
    manager._on_look_again(String(data="no way"))
    manager.sees(NOW, moving=True)
    assert manager.look is not None and len(checks) == 1


@pytest.mark.parametrize("fits, there, tells", [(None, None, True), (0.72, 0.03, True), (0.72, 0.08, False)])
def test_what_stood_there_only_while_the_map_was_made_is_told_to_those_who_plan(manager, monkeypatch, fits, there, tells):
    """A box in the hall that is gone: the planner went round it and the door rule waited beside it for good (2026-12-27). Also in a home that has
    been rearranged, where never enough of the scan fits: then the search around the robot has to find it right there (2026-12-29)."""

    ahead_of_it = after_step(BEFORE, (0.80, 0.0, 0.0))
    column, row = (int((ahead_of_it[i] - ORIGIN[i]) / RESOLUTION) for i in (0, 1))
    cells = np.asarray(manager.latest_map.data, dtype=np.int8).reshape(manager.latest_map.info.height, -1).copy()
    assert (cells[row:row + 3, column:column + 3] == 0).all()
    cells[row:row + 3, column:column + 3] = 100
    manager.latest_map.data = cells.ravel().tolist()
    here = TransformStamped()
    here.header.frame_id, here.child_frame_id = "map", "base_link"
    here.transform.translation.x, here.transform.translation.y = BEFORE[:2]
    here.transform.rotation.z, here.transform.rotation.w = math.sin(BEFORE[2] / 2), math.cos(BEFORE[2] / 2)
    manager.tf_buffer.set_transform_static(here, "test")
    manager.latest_map.header.frame_id, manager.initial_pose_sent_at = "map", 50.0
    manager._on_map(manager.latest_map)
    monkeypatch.setattr(manager, "_robot_pose", lambda *_: BEFORE)
    drive(manager, True, None)
    manager.amcl_cov = (200.0, 0.02, 0.5)
    told, before = [], manager.index.occupied_cells if manager.index else None
    manager.updates_pub = SimpleNamespace(publish=told.append)
    if fits is not None:
        odom = TransformStamped()
        odom.header.frame_id, odom.child_frame_id, odom.transform.rotation.w = "odom", "base_link", 1.0
        monkeypatch.setattr(manager, "_latest", lambda parent, child: (0.0, 0.0, 0.0) if parent == "odom" else BEFORE)
        for _ in range(3):
            manager.sees(BEFORE, moving=False)                          # once it was sure
        manager.gone.looks[:] = 0
        monkeypatch.setattr(manager.index, "agreement", lambda points: (fits, 400))
        monkeypatch.setattr(lm, "search_around", lambda scorer, points, pose, **laser: SimpleNamespace(
            x_m=pose[0] + there, y_m=pose[1], yaw_rad=pose[2], at_rim=False))
    for _ in range(40):
        manager.sees(BEFORE, moving=False)
        if manager.around_future is not None:
            manager.around_future.exception(timeout=5.0)
    assert manager.guard.ready and bool(told) is tells
    if not tells:
        return
    last = told[-1]
    assert last.header.frame_id == "map" and set(last.data) == {0}
    assert column - 1 <= last.x <= column + 2 and row - 1 <= last.y <= row + 2 and last.width <= 3 and last.height <= 3
    assert before is None or manager.index.occupied_cells == before         # the localization keeps the map as it was
    many = len(told)
    manager._tell_gone(manager.gone_told_at + 1.0)
    assert len(told) == many
    manager._tell_gone(manager.gone_told_at + 6.0)
    assert len(told) == many + 1 and told[-1].data == last.data             # again for those who have just started



def test_a_narrow_place_that_door_path_leaves_alone_is_a_wall_for_those_who_plan_until_it_is_open_again(manager):
    column, row = 20, 10
    at = lambda x, y: Point32(x=ORIGIN[0] + (x + 0.5) * RESOLUTION, y=ORIGIN[1] + (y + 0.5) * RESOLUTION)              # noqa: E731
    line = PolygonStamped()
    line.header.frame_id, line.polygon.points = "map", [at(column, row), at(column, row + 8)]
    told, saved = [], np.asarray(manager.latest_map.data, dtype=np.int8).reshape(manager.latest_map.info.height, -1)[row:row + 9, column].tolist()
    manager.updates_pub = SimpleNamespace(publish=told.append)
    manager._on_shut(line)                                                  # latched: it may come before the first look at the map
    assert not told
    manager._ensure_index()
    manager._tell_gone(100.0)
    assert (told[-1].x, told[-1].y, told[-1].width, told[-1].height) == (column, row, 1, 9) and set(told[-1].data) == {100}
    manager._on_shut(line)
    assert len(told) == 1                                                   # nothing new
    line.polygon.points = []
    manager._on_shut(line)
    assert len(told) == 2 and list(told[-1].data) == saved
