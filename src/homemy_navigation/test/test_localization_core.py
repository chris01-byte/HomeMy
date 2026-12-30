"""Tests of the localization logic (no ROS)."""

import math

import numpy as np
import pytest

from homemy_navigation.localization_core import (
    MODE_IDLE,
    MODE_MAPPING,
    MODE_NAVIGATION,
    MODE_SLAM_HOLD,
    VOUCHES_M,
    Anchor,
    Around,
    Check,
    Moment,
    OccupancyIndex,
    ReadinessConfig,
    ReadinessGuard,
    TrustedWay,
    SavedMapRef,
    Slipped,
    desired_mode,
    load_last_pose,
    save_last_pose,
    sigmas_from_covariance,
    step_from,
)
from homemy_navigation.scan_pair import after_step

SAVED = SavedMapRef(fingerprint="a" * 64, yaml_path="/maps/wohnung/v1/map.yaml", version="v1")


def test_mapping_mode_always_wins():
    for current in (MODE_IDLE, MODE_SLAM_HOLD, MODE_NAVIGATION, MODE_MAPPING):
        assert desired_mode(True, current, SAVED, "a" * 64) == MODE_MAPPING


def test_after_mapping_the_slam_map_is_held_until_it_is_saved():
    assert desired_mode(False, MODE_MAPPING, None, "b" * 64) == MODE_SLAM_HOLD
    # An older saved map does not replace the new, unsaved SLAM map.
    assert desired_mode(False, MODE_SLAM_HOLD, SAVED, "b" * 64) == MODE_SLAM_HOLD
    assert desired_mode(False, MODE_SLAM_HOLD, SAVED, None) == MODE_SLAM_HOLD
    # Saved: navigation on exactly that map.
    assert desired_mode(False, MODE_SLAM_HOLD, SAVED, "a" * 64) == MODE_NAVIGATION


def test_start_up_uses_the_newest_saved_map_or_waits_for_one():
    assert desired_mode(False, MODE_IDLE, SAVED, None) == MODE_NAVIGATION
    assert desired_mode(False, MODE_IDLE, None, None) == MODE_IDLE
    assert desired_mode(False, MODE_NAVIGATION, SAVED, "c" * 64) == MODE_NAVIGATION


def box_map():
    """A 4 x 3 m room with walls, 5 cm cells, origin at (-0.5, -0.5)."""

    width, height = 100, 80
    grid = np.zeros((height, width), dtype=int)
    grid[0, :] = grid[-1, :] = 100
    grid[:, 0] = grid[:, -1] = 100
    return grid.ravel().tolist(), width, height


def test_points_on_walls_agree_and_points_in_the_room_do_not():
    data, width, height = box_map()
    index = OccupancyIndex(data, width, height, 0.05, (-0.5, -0.5), radius_m=0.15)
    walls = np.array([[-0.5 + 0.025, y] for y in np.linspace(0.0, 3.0, 20)])
    middle = np.array([[2.0, 1.5]] * 20)
    assert index.agreement(walls) == (1.0, 20)
    assert index.agreement(middle)[0] == 0.0
    assert index.agreement(np.vstack([walls, middle]))[0] == pytest.approx(0.5)


def test_points_outside_the_map_and_non_finite_points():
    data, width, height = box_map()
    index = OccupancyIndex(data, width, height, 0.05, (-0.5, -0.5), radius_m=0.15)
    assert index.agreement(np.array([[50.0, 50.0]])) == (0.0, 1)
    assert index.agreement(np.array([[np.nan, 1.0]])) == (0.0, 0)


def test_dilation_reaches_the_radius_only():
    data, width, height = box_map()
    index = OccupancyIndex(data, width, height, 0.05, (-0.5, -0.5), radius_m=0.15)
    wall_x = -0.5 + 0.025
    assert index.agreement(np.array([[wall_x + 0.14, 1.5]]))[0] == 1.0
    assert index.agreement(np.array([[wall_x + 0.30, 1.5]]))[0] == 0.0


def good(t, agreement=0.95, **more):
    return Check(time=t, agreement=agreement, points=300, sigma_xy_m=0.05, sigma_yaw_deg=2.0, **more)


def test_what_lies_behind_the_edge_of_the_map_does_not_count():
    """The inside of a cupboard that was closed during the mapping run, for example."""

    data, width, height = box_map()
    grid = np.array(data).reshape(height, width)
    grid[60:, :], grid[59, :] = -1, 100                     # a closed front at y = 2.45 to 2.5, nobody knows what is behind it
    index = OccupancyIndex(grid.ravel(), width, height, 0.05, (-0.5, -0.5), radius_m=0.15)
    front, inside, leaf = [(x, 2.47) for x in np.linspace(0.0, 1.0, 11)], [(x, 3.0) for x in np.linspace(0.0, 1.0, 10)], [(2.0, 1.5), (2.0, 1.6)]
    assert index.agreement(front + inside)[0] == pytest.approx(11 / 21) and index.on_known_ground(front + inside) == pytest.approx((1.0, 11 / 21))
    assert index.on_known_ground(front + inside + leaf) == pytest.approx((11 / 13, 13 / 23))        # its door stands in the room and counts
    assert index.on_known_ground([(2.0, 2.65), (2.0, 2.55)])[1] == 1.0  # just behind the front: that is still the front
    assert index.on_known_ground(inside) == index.on_known_ground([(50.0, 0.0)]) == index.on_known_ground([(math.nan, 1.0)]) == (0.0, 0.0)


def test_readiness_needs_consecutive_good_checks():
    guard = ReadinessGuard(ReadinessConfig())
    assert not guard.update(good(0.0))
    assert guard.update(good(0.5))
    assert guard.is_ready(0.6)


def test_small_covariance_with_a_disagreeing_scan_is_not_ready():
    # The Amadeus 1.95 m case: confident filter, scan does not fit the walls.
    guard = ReadinessGuard(ReadinessConfig())
    for t in range(5):
        guard.update(Check(time=float(t), agreement=0.40, points=300, sigma_xy_m=0.12, sigma_yaw_deg=9.5))
    assert not guard.is_ready(4.1)
    assert guard.reason == "scan_disagrees"


def test_hysteresis_holds_and_then_drops():
    guard = ReadinessGuard(ReadinessConfig())
    guard.update(good(0.0))
    guard.update(good(0.5))
    assert guard.update(good(1.0, agreement=0.70))  # below acquire, above hold
    assert not guard.update(good(1.5, agreement=0.50))
    assert not guard.is_ready(1.6)


def test_after_a_match_no_more_can_be_asked_for_than_fitted_there():
    """A chair before the robot hides a fifth of the walls: 78 % fit where it stands, and 80 % were asked for."""

    guard = ReadinessGuard(ReadinessConfig())
    for matched, agreement, ready in ((1.0, 0.77, False), (0.78, 0.77, True), (0.78, 0.69, False), (0.62, 0.59, False), (0.62, 0.61, True)):
        guard.reset("initial_pose_set", matched)
        for t in range(3):
            guard.update(good(float(t), agreement=agreement))
        assert guard.ready is ready, (matched, agreement)
    guard.reset("switching")
    assert not guard.update(good(9.0, agreement=0.77)) and guard.acquire_agreement == 0.80


def test_in_front_of_an_open_cupboard_the_known_ground_is_enough_to_go_on():
    """Only half of the scan fitted there, at the right position. The robot stopped trusting it and never came away (found by the L2 session,
    2026-12-27). Only where it was known to be: at a wrong position the known ground alone agrees more easily."""

    def sees(guard, agreement, known, share, start=0.0):
        for t in range(3):
            guard.update(good(start + t / 2, agreement=agreement, on_known_ground=(known, share)))
        return guard.ready

    guard = ReadinessGuard(ReadinessConfig())
    assert not sees(guard, 0.55, 0.85, 0.65)                                            # it has never been sure
    assert sees(guard, 0.90, 0.95, 0.95) and sees(guard, 0.54, 0.82, 0.66) and sees(guard, 0.44, 0.67, 0.66)
    assert not sees(guard, 0.44, 0.64, 0.66) and not sees(guard, 0.44, 0.74, 0.66) and sees(guard, 0.54, 0.76, 0.66)      # hysteresis
    assert not sees(guard, 0.44, 0.99, 0.49) and not sees(guard, 0.44, 0.99, 0.49)      # too little is known
    assert sees(guard, 0.54, 0.76, 0.66) and not guard.is_ready(9.0) and sees(guard, 0.54, 0.76, 0.66, 9.0)       # no scan for a while
    guard.reset("moved")
    assert not sees(guard, 0.55, 0.85, 0.65)
    guard.reset("initial_pose_set", expected=True)
    assert sees(guard, 0.55, 0.85, 0.65)


def test_it_wonders_only_where_hardly_anything_speaks_for_its_position():
    guard = ReadinessGuard(ReadinessConfig())
    for agreement, known, wonders in ((0.45, (0.70, 0.6), True), (0.45, (0.76, 0.6), False), (0.45, (0.99, 0.4), True), (0.61, (0.0, 0.0), False)):
        assert guard.looks_elsewhere(good(1.0, agreement=agreement, on_known_ground=known)) is wonders


def test_from_the_last_sure_place_the_wheels_tell_where_the_robot_is():
    anchor, quarter = Anchor(room_m=0.10, room_deg=5.0), math.pi / 2
    assert anchor.by_the_wheels((1.0, 0.0, 0.0)) is None
    anchor.set((5.0, 3.0, quarter), (1.0, 0.0, 0.0))            # on the map it looks to the left, by the wheels ahead
    wheels = anchor.by_the_wheels((2.0, 0.5, quarter))          # 1 m ahead, half a metre to its left, turned to the left
    assert wheels == pytest.approx((4.5, 4.0, math.pi), abs=1e-9)
    x, y, yaw = wheels
    way = math.hypot(1.0, 0.5)
    assert not anchor.differs((x + 0.10 + 0.029 * way, y, yaw), wheels) and anchor.differs((x + 0.10 + 0.031 * way, y, yaw), wheels)
    room = math.radians(5.0 + 1.5 * way) + 0.03 * quarter
    assert not anchor.differs((x, y, -math.pi + room - 0.01), wheels) and anchor.differs((x, y, -math.pi + room + 0.01), wheels)
    anchor.forget()
    assert anchor.by_the_wheels((2.0, 0.5, quarter)) is None


def test_in_a_rearranged_home_the_wheels_vouch_for_the_position():
    """12 of 380 orders ended because the robot gave up a position that was right to 11 cm: beside a wheelchair and suitcases less than 60 % of
    the scan fitted the map (homes of independent agents, whole software, 2026-12-29)."""

    def sees(guard, **more):
        check = good(0.0, agreement=0.45, on_known_ground=(0.5, 0.9), **more)
        assert guard.doubts(check) == (guard.ready or guard.expected)
        for _ in range(3):
            guard.update(check)
        return guard.ready

    guard = ReadinessGuard(ReadinessConfig())
    assert not sees(guard, vouched=True)                        # nobody has ever known where it is
    for _ in range(2):
        guard.update(good(0.0))
    assert not guard.doubts(good(0.0)) and sees(guard, vouched=True) and sees(guard, best_here=True) and not sees(guard)
    assert sees(guard, vouched=True) and not sees(guard) and sees(guard, best_here=True)            # both also give the trust back
    wide = Check(time=0.0, agreement=0.95, points=300, sigma_xy_m=0.35, sigma_yaw_deg=2.0)
    assert guard.doubts(wide) and guard.update(wide.__class__(**{**wide.__dict__, "vouched": True})) and not guard.update(wide)


def test_the_wheels_vouch_only_on_a_short_way_and_only_if_amcl_has_followed_them():
    anchor = Anchor()
    assert not anchor.vouches((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    anchor.set((5.0, 3.0, 0.0), (0.0, 0.0, 0.0))
    for x in np.arange(0.5, 6.4, 0.5):
        assert anchor.vouches((5.0 + x, 3.05, 0.0), (x, 0.0, 0.0)) == (x <= VOUCHES_M)
    anchor.set((5.0, 3.0, 0.0), (0.0, 0.0, 0.0))
    assert not anchor.vouches((6.0, 3.2, 0.0), (1.0, 0.0, 0.0)) and anchor.vouches((6.0, 3.1, 0.0), (1.0, 0.0, 0.0))
    anchor.set((5.0, 3.0, 0.0), (0.0, 0.0, 0.0), path_m=5.5)    # the scan did not fit well when it was put there
    assert anchor.vouches((5.4, 3.0, 0.0), (0.4, 0.0, 0.0)) and not anchor.vouches((5.6, 3.0, 0.0), (0.6, 0.0, 0.0))


def test_does_the_scan_fit_nowhere_better_around():
    around, here = Around(), (2.0, 1.0, 3.13)
    assert around.best_here(0.0, (0.0, 0.0, 0.0)) is None and around.wants(0.0, (0.0, 0.0, 0.0))
    around.ask(0.0, here, (0.0, 0.0, 0.0))
    assert not around.wants(0.1, (0.0, 0.0, 0.0)) and around.best_here(0.1, (0.0, 0.0, 0.0)) is None
    around.found((2.05, 1.05, -3.11), False)
    assert around.best_here(0.3, (0.1, 0.0, 0.0)) is True and not around.wants(0.3, (0.05, 0.0, 0.0))
    assert around.wants(0.3, (0.2, 0.0, 0.0)) and around.wants(1.2, (0.0, 0.0, 0.0))
    assert around.best_here(0.3, (0.3, 0.0, 0.0)) is None and around.best_here(3.0, (0.0, 0.0, 0.0)) is None        # too far, too long ago
    for there, at_rim in (((2.0, 1.0, 3.13), True), ((2.0, 1.12, 3.13), False), ((2.0, 1.0, 3.03), False), (None, False)):
        around.ask(1.0, here, (0.0, 0.0, 0.0))
        around.found(there, at_rim)
        assert around.best_here(1.1, (0.0, 0.0, 0.0)) is False
    for there, exact in (((2.03, 1.03, 3.11), True), ((2.0, 1.06, 3.13), False), ((2.0, 1.0, 3.09), False)):
        around.ask(1.0, here, (0.0, 0.0, 0.0))
        around.found(there, False)
        assert around.best_here(1.1, (0.0, 0.0, 0.0)) is True and around.exactly_here(1.1, (0.0, 0.0, 0.0)) is exact
    around.forget()
    around.found(here, False)                                   # the answer to a question that is no longer asked
    assert around.best_here(1.1, (0.0, 0.0, 0.0)) is None


def test_found_three_times_at_the_same_place_that_is_where_it_is():
    """The wheels had slipped at a threshold, and the position ran 25 cm ahead. 14 searches in a row found the robot where it really was, and nobody
    listened (home w6_3, whole software, 2026-12-30)."""

    def searches(finds, fits=(0.5, 0.8), rolls=0.05, begin=0.0):
        """Each second one, while it drives on: it takes itself to be at x = 1 m plus what the wheels count, and is found so far behind that."""

        around = Around()
        for k, (behind, aside) in enumerate(finds):
            odom = (begin + rolls * k, 0.0, 0.0)
            around.ask(float(k), (1.0 + rolls * k, 2.0, 0.0), odom)
            around.found((1.0 + rolls * k - behind, 2.0 + aside, 0.0), False, fits)
        return around, float(k) + 0.3, (begin + rolls * k + 0.01, 0.0, 0.0)

    around, now, odom = searches([(0.25, 0.0), (0.27, 0.01), (0.24, 0.0)])
    assert around.put_right(now, odom) == pytest.approx((1.0 + 0.10 - 0.24 + 0.01, 2.0, 0.0))           # and it goes along with the wheels since then
    assert around.put_right(now + 5.0, odom) is None                                                    # too long ago
    for finds in ([(0.25, 0.0)] * 2, [(0.25, 0.0), (0.25, 0.10), (0.25, 0.0)], [(0.25, 0.0), (0.25, 0.0), (0.03, 0.0)], [(0.05, 0.0)] * 4):
        assert searches(finds)[0].put_right(now, odom) is None                                          # not often enough, or not at one place
    for fits in ((0.5, 0.58), (0.75, 0.8)):                                                             # too little fits there, or hardly more than here
        assert searches([(0.25, 0.0)] * 4, fits)[0].put_right(now, odom) is None
    around.forget()
    assert around.put_right(now, odom) is None


def test_stale_checks_drop_readiness():
    guard = ReadinessGuard(ReadinessConfig(check_timeout_s=1.0))
    guard.update(good(0.0))
    guard.update(good(0.5))
    assert guard.is_ready(1.4)
    assert not guard.is_ready(1.6)
    assert guard.reason == "check_stale"


def test_too_few_points_is_not_ready():
    guard = ReadinessGuard(ReadinessConfig())
    for t in range(3):
        guard.update(Check(time=float(t), agreement=1.0, points=10, sigma_xy_m=0.01, sigma_yaw_deg=1.0))
    assert not guard.is_ready(2.1)
    assert guard.reason == "too_few_points"


def test_sigmas_from_covariance():
    cov = [0.0] * 36
    cov[0], cov[7], cov[35] = 0.04, 0.01, math.radians(5.0) ** 2
    sigma_xy, sigma_yaw = sigmas_from_covariance(cov)
    assert sigma_xy == pytest.approx(0.2)
    assert sigma_yaw == pytest.approx(5.0)
    assert sigmas_from_covariance([0.0] * 5) == (math.inf, math.inf)
    cov[0] = float("nan")
    assert sigmas_from_covariance(cov) == (math.inf, math.inf)


def test_last_pose_is_bound_to_its_map(tmp_path):
    path = str(tmp_path / "localization" / "last_pose.json")
    save_last_pose(path, "a" * 64, (1.0, 2.0, 0.5), 1000.0)
    assert load_last_pose(path, "a" * 64) == (1.0, 2.0, 0.5)
    assert load_last_pose(path, "b" * 64) is None
    assert load_last_pose(str(tmp_path / "missing.json"), "a" * 64) is None
    (tmp_path / "broken.json").write_text("{not json")
    assert load_last_pose(str(tmp_path / "broken.json"), "a" * 64) is None


def test_invalid_readiness_config_is_refused():
    with pytest.raises(ValueError):
        ReadinessConfig(acquire_agreement=0.5, hold_agreement=0.6)
    with pytest.raises(ValueError):
        ReadinessConfig(minimum_points=0)
    for wrong in (dict(acquire_on_known_ground=0.5), dict(hold_on_known_ground=0.0), dict(least_known=1.1)):
        with pytest.raises(ValueError):
            ReadinessConfig(**wrong)


def test_obstacles_seen_before_the_position_was_known_are_forgotten_once():
    from homemy_navigation.localization_core import StaleObstacles

    o = StaleObstacles(timeout_s=2.0, settle_s=1.5)
    assert o.step(0.0, True, False) == "fine"
    o.pose_set()
    assert o.step(1.0, True, False) == "call"
    assert o.step(1.2, True, False) == "wait"
    assert o.step(1.4, True, True) == "wait"            # emptied, but not refilled yet
    assert o.step(2.8, True, True) == "wait"
    assert o.step(2.9, True, True) == "fine"
    o.pose_set()                                         # carried elsewhere and found again
    assert o.step(5.0, True, True) == "call"
    assert o.step(7.1, True, False) == "wait"           # the service never answered: go on after 2 s
    assert o.step(8.7, True, False) == "fine"


def test_it_forgets_everything_if_anybody_asked_for_that():
    from homemy_navigation.localization_core import StaleObstacles

    o = StaleObstacles()
    o.pose_set(everywhere=False)
    assert o.step(1.0, True, False) == "call" and not o.everywhere
    o.pose_set()
    o.pose_set(everywhere=False)                        # it is where it thinks, but nobody has cleared yet what it saw from elsewhere
    assert o.step(2.0, True, False) == "call" and o.everywhere
    assert o.step(2.1, True, True) == "wait"
    o.pose_set(everywhere=False)
    assert o.step(5.0, True, False) == "call" and not o.everywhere


def test_without_a_costmap_there_is_nothing_to_forget():
    from homemy_navigation.localization_core import StaleObstacles

    o = StaleObstacles()
    o.pose_set()
    assert o.step(1.0, False, False) == "fine" and o.step(1.1, True, False) == "fine"


def test_where_the_robot_was_trusted_to_be_when_its_wheels_began_to_spin():
    way = TrustedWay(keep_s=10.0, gap_s=2.0)
    assert way.at(1.0) is None
    for i in range(100):
        way.add(100.0 + 0.2 * i, (0.02 * i, 1.0, 0.1))
    assert way.at(115.05) == pytest.approx((0.02 * 75, 1.0, 0.1))
    assert way.at(121.5) == pytest.approx((0.02 * 99, 1.0, 0.1))        # trust was lost a moment before
    assert way.at(125.0) is None and way.at(105.0) is None              # lost long before, or forgotten
    assert len(way.poses) <= 51


class AtTheThreshold:
    """The robot at the threshold of a door, ten looks a second. ``goes``: so far the wheels turn, and so far it really comes. ``says``: what two scans
    show, from where it really was to where it is."""

    def __init__(self, says=lambda came: came):
        self.slipped, self.says, self.now, self.asked = Slipped(), says, 0.0, 0
        self.wheels = self.really = (0.0, 0.0, 0.0)

    def goes(self, seconds, wheels, really, turned=0.0, amcl=True):
        for _ in range(round(10 * seconds)):
            self.now += 0.1
            self.wheels, self.really = (after_step(pose, (0.1 * v, 0.0, 0.1 * math.radians(turned))) for pose, v in ((self.wheels, wheels), (self.really, really)))
            moment = Moment(self.now, lambda: None, self.wheels, self.really, self.wheels, after_step(HERE, self.wheels) if amcl else None)
            then = self.slipped.look(moment)
            if then is not None:
                self.asked += 1
                self.slipped.compared(then, moment, self.says(step_from(then.footing, self.really)))
            self.found = self.slipped.really(self.really)
        return self

    def off(self):
        """m that it takes itself to be beside the truth, None: AMCL knows."""

        return None if self.found is None else math.dist(self.found[1][:2], after_step(HERE, self.really)[:2])


HERE = 5.0, 3.0, 0.6


def test_as_long_as_the_wheels_tell_it_rightly_no_scans_are_compared():
    robot = AtTheThreshold().goes(10.0, 0.10, 0.10).goes(5.0, 0.0, 0.0, turned=20.0).goes(5.0, 0.05, 0.05)
    assert robot.asked == 0 and robot.off() is None and not robot.slipped.unproven


def test_when_the_wheels_slip_the_robot_is_where_the_scans_say():
    """At a threshold they went on at 5 cm/s, and the robot stood."""

    robot = AtTheThreshold().goes(4.0, 0.10, 0.10).goes(0.5, 0.05, 0.0)
    assert robot.asked == 0 and robot.off() is None
    robot.goes(0.3, 0.05, 0.0)
    assert robot.asked == 1 and robot.off() < 0.001
    really, on_the_map = robot.goes(10.0, 0.05, 0.0).goes(1.0, 0.05, 0.05).found
    assert robot.off() < 0.001 and really == pytest.approx(robot.really) and 2 <= robot.asked <= 6


def test_after_ten_slips_in_the_same_door_nothing_has_added_up():
    """Compared with where it was 5 s ago, a little was left over each time: 20 cm in the end (home w6_3, whole software, 2026-12-30)."""

    robot = AtTheThreshold().goes(4.0, 0.10, 0.10)
    for _ in range(10):
        robot.goes(2.0, 0.05, 0.0).goes(2.0, -0.05, -0.05).goes(2.0, 0.05, 0.05).goes(1.0, 0.0, 0.0)
        assert robot.off() < 0.001


def test_if_two_scans_contradict_nobody_is_believed():
    robot = AtTheThreshold(says=lambda came: (came[0] + 0.07, came[1], came[2])).goes(4.0, 0.10, 0.10).goes(3.0, 0.05, 0.0)
    assert robot.asked >= 2 and robot.off() is None
    for off in (0.0, 0.05):                                                     # so far they may be wrong themselves, and then they are no better
        robot = AtTheThreshold(says=lambda came: (came[0] + off, came[1], came[2])).goes(4.0, 0.10, 0.10).goes(3.0, 0.05, 0.0)     # noqa: B023
        assert robot.off() < 0.001


def test_what_the_scans_cannot_confirm_is_not_proven():
    """Then what the map says counts again, and the robot stops and looks when its wheels spin."""

    robot = AtTheThreshold(says=lambda came: None).goes(4.0, 0.10, 0.10).goes(3.0, 0.05, 0.0)
    assert robot.asked >= 2 and robot.off() is None and robot.slipped.unproven


def test_further_on_it_counts_from_another_place_and_from_where_it_really_was():
    robot = AtTheThreshold().goes(4.0, 0.10, 0.10).goes(4.0, 0.05, 0.0)
    before = robot.slipped.then
    while robot.slipped.then is before:
        robot.goes(0.1, 0.10, 0.10)
    then = robot.slipped.then
    assert then.pose == pytest.approx(after_step(HERE, robot.really)) and then.really == pytest.approx(robot.really) and robot.off() is None
    assert math.dist(before.footing[:2], then.footing[:2]) > 0.50


def test_when_the_program_of_the_l2_begins_anew_the_robot_has_not_leapt():
    """Its first word is that nothing has slipped so far. Two scans would notice that, but only 3 s later."""

    robot = AtTheThreshold().goes(4.0, 0.10, 0.10).goes(4.0, 0.05, 0.0)
    assert robot.off() < 0.001
    robot.really = robot.wheels
    robot.goes(0.2, 0.0, 0.0)
    assert robot.found is None and not robot.slipped.unproven


def test_while_amcl_has_not_answered_nothing_is_counted_from_there():
    robot = AtTheThreshold().goes(1.0, 0.10, 0.10, amcl=False)
    assert robot.slipped.then is None and robot.goes(0.2, 0.10, 0.10).slipped.then is not None
