"""Tests of the reactive obstacle protection (no ROS)."""

import math

import numpy as np
import pytest

from homemy_motion_gate.protection_core import FootprintGuard, Outline, SteadyScan, scan_to_points, steadied

# HomeMy outline from homemy_description/config/geometry.yaml.
HOMEMY = Outline(x_min=-0.2906, x_max=0.1094, y_half=0.250, corner_radius=0.100)


def guard(**kwargs):
    options = dict(margin_m=0.05, horizon_s=1.0, step_s=0.05, min_lookahead_m=0.05)
    options.update(kwargs)
    return FootprintGuard(HOMEMY, **options)


def test_signed_distance_inside_on_and_outside():
    d = HOMEMY.signed_distance([[0.0, 0.0], [0.1094, 0.0], [0.2094, 0.0], [0.0, 0.35]])
    assert d[0] < 0
    assert d[1] == pytest.approx(0.0, abs=1e-9)
    assert d[2] == pytest.approx(0.10)
    assert d[3] == pytest.approx(0.10)


def test_rounded_corner_is_rounded():
    # A point diagonally off the front-left corner: distance to the arc.
    corner_centre = np.array([0.1094 - 0.1, 0.25 - 0.1])
    point = corner_centre + 0.15 * np.array([math.cos(math.pi / 4), math.sin(math.pi / 4)])
    assert HOMEMY.signed_distance([point])[0] == pytest.approx(0.05)


def test_max_radius_is_the_rear_corner_swing():
    # The rear corners swing widest when turning on the spot.
    assert HOMEMY.max_radius() == pytest.approx(math.hypot(0.1906, 0.15) + 0.1)


def test_no_points_and_no_motion_pass():
    g = guard()
    assert g.check(0.0, 0.0, np.empty((0, 2))).allowed
    assert g.check(0.2, 0.0, np.empty((0, 2))).allowed


def test_wall_ahead_blocks_forward_but_not_reverse_or_standstill():
    g = guard()
    wall = np.array([[0.30, y] for y in np.linspace(-0.4, 0.4, 41)])
    assert not g.check(0.20, 0.0, wall).allowed  # reaches it within 1 s
    assert g.check(-0.20, 0.0, wall).allowed  # backing away
    assert g.check(0.0, 0.0, wall).allowed


def test_far_obstacle_does_not_block():
    g = guard()
    wall = np.array([[1.5, y] for y in np.linspace(-0.4, 0.4, 41)])
    assert g.check(0.20, 0.0, wall).allowed


def test_obstacle_beside_does_not_block_straight_driving():
    g = guard()
    side = np.array([[x, 0.40] for x in np.linspace(-0.5, 0.5, 21)])  # 15 cm off the side
    assert g.check(0.20, 0.0, side).allowed


def test_rotation_near_a_rear_obstacle_is_blocked():
    g = guard()
    # A post just behind the rear-left corner, outside the outline now.
    post = np.array([[-0.33, 0.20]])
    assert HOMEMY.signed_distance(post)[0] > 0.0
    # Turning left swings the rear-left corner into the post; turning right
    # swings it away.
    assert not g.check(0.0, 0.6, post).allowed
    assert g.check(0.0, -0.6, post).allowed


def test_point_already_inside_margin_allows_moving_away():
    g = guard()
    touching = np.array([[0.13, 0.0]])  # 2 cm in front of the bumper
    assert not g.check(0.10, 0.0, touching).allowed
    assert g.check(-0.10, 0.0, touching).allowed


def test_creeping_speed_still_looks_ahead_min_lookahead():
    g = guard(horizon_s=0.2, min_lookahead_m=0.10)
    wall = np.array([[0.1094 + 0.12, 0.0]])
    # 0.01 m/s for 0.2 s is only 2 mm, but the lookahead stretches to 10 cm.
    assert not g.check(0.01, 0.0, wall).allowed


def test_non_finite_points_are_ignored():
    g = guard()
    points = np.array([[np.nan, 0.0], [np.inf, 1.0]])
    assert g.check(0.2, 0.0, points).allowed


@pytest.mark.parametrize(
    "kwargs",
    [dict(margin_m=0.0), dict(horizon_s=-1.0), dict(step_s=2.0), dict(min_lookahead_m=-0.1)],
)
def test_invalid_configuration_is_refused(kwargs):
    with pytest.raises(ValueError):
        guard(**kwargs)


def test_outline_must_fit_its_corner_radius():
    with pytest.raises(ValueError):
        Outline(x_min=0.0, x_max=0.1, y_half=0.25, corner_radius=0.1)


def test_scan_to_points_uses_sensor_pose_and_drops_invalid():
    ranges = np.array([1.0, np.nan, np.inf, 0.01, 2.0])
    points = scan_to_points(
        ranges,
        angle_min=0.0,
        angle_increment=math.pi / 2,
        range_min=0.05,
        range_max=10.0,
        sensor_xy=(0.0694, 0.0),
        sensor_yaw=0.0,
    )
    assert points.shape == (2, 2)
    assert points[0] == pytest.approx([1.0694, 0.0])
    # The fifth beam points at 2*pi, straight ahead again.
    assert points[1] == pytest.approx([2.0694, 0.0], abs=1e-9)


ARMED = Outline(x_min=-0.2906, x_max=0.1094, y_half=0.250, corner_radius=0.100, arms=(-0.1396, -0.0416, 0.310))


def test_hanging_arms_widen_the_outline_only_beside_them():
    d = ARMED.signed_distance([[-0.09, 0.35], [0.05, 0.35], [0.0594, 0.24], [0.2094, 0.0]])
    assert d[0] == pytest.approx(0.04)                     # beside the arm
    assert d[1] == pytest.approx(math.hypot(0.0916, 0.04))   # ahead of the arm: distance to its corner
    assert d[2] == pytest.approx(HOMEMY.signed_distance([[0.0594, 0.24]])[0])
    assert d[3] == pytest.approx(0.10)
    assert ARMED.max_radius() == pytest.approx(HOMEMY.max_radius())      # the rear corners still swing widest


def test_a_door_post_beside_the_arm_stops_the_drive():
    """0.70 m door, centred: the base would pass with 10 cm to spare, the arms with 4 cm. The margin is 5 cm."""

    post = np.array([[0.30, 0.35], [0.30, -0.35]])
    options = dict(margin_m=0.05, horizon_s=5.0)
    assert FootprintGuard(HOMEMY, **options).check(0.1, 0.0, post).allowed
    assert not FootprintGuard(ARMED, **options).check(0.1, 0.0, post).allowed
    wide = np.array([[0.30, 0.40], [0.30, -0.40]])
    assert FootprintGuard(ARMED, **options).check(0.1, 0.0, wide).allowed


def test_one_noisy_reading_does_not_stop_but_two_do():
    options = dict(margin_m=0.03, horizon_s=1.0, min_points=2)
    one = np.array([[0.1094 + 0.05, 0.0]])
    assert FootprintGuard(ARMED, **options).check(0.1, 0.0, one).allowed
    assert not FootprintGuard(ARMED, **options).check(0.1, 0.0, np.vstack([one, one + 0.003])).allowed
    with pytest.raises(ValueError):
        FootprintGuard(ARMED, margin_m=0.03, horizon_s=1.0, min_points=0)


def door_posts(half_width=0.34, begins=0.0):
    """Both posts of a door in a wall of 10 cm, from the robot's point of view."""

    return np.array([(x, s * half_width) for x in np.arange(begins, begins + 0.101, 0.01) for s in (1, -1)])


def in_a_door(**kwargs):
    return FootprintGuard(ARMED, **dict(dict(margin_m=0.03, horizon_s=1.0, min_points=2), **kwargs))


@pytest.mark.parametrize("beside_the_middle, side, passes", [
    (0.005, None, False),                               # 0.68 m leave 3 cm on each side: with 3 cm all round it never fits
    (0.005, 0.01, True),
    (0.018, 0.01, True),
    (0.022, 0.01, False),
    (0.022, 0.005, True),
    (0.027, 0.005, False),
])
def test_in_a_measured_door_less_is_enough_beside_the_arms(beside_the_middle, side, passes):
    posts = door_posts() + (0.0, beside_the_middle)
    assert in_a_door().check(0.05, 0.0, posts, side).allowed is passes


def test_ahead_of_arms_and_base_the_whole_margin_stays():
    guard = in_a_door()
    before_the_arm = np.array([(0.035, 0.300), (0.035, 0.305)])         # 7.7 cm ahead of the arm, 5 cm more in one second
    assert not guard.check(0.05, 0.0, before_the_arm, 0.005).allowed
    before_the_base = np.array([(0.1094 + 0.07, 0.0), (0.1094 + 0.07, 0.02)])
    assert not guard.check(0.05, 0.0, before_the_base, 0.005).allowed
    behind_the_base = np.array([(-0.2906 - 0.07, 0.0), (-0.2906 - 0.07, 0.02)])
    assert not guard.check(-0.05, 0.0, behind_the_base, 0.005).allowed


def test_between_the_posts_it_may_straighten_up_but_not_turn_into_them():
    """The arms stand between the posts, 4 degrees askew: turning back frees them, turning on would touch."""

    askew = math.radians(4.0)
    c, s = math.cos(askew), math.sin(askew)
    posts = (door_posts(begins=-0.14)) @ np.array([[c, -s], [s, c]])    # the robot is turned left against the door
    guard = in_a_door()
    assert guard.check(0.0, -0.05, posts, 0.005).allowed
    assert not guard.check(0.0, 0.20, posts, 0.005).allowed


def test_where_it_will_lean_that_much_has_to_be_free_before_it_drives_on():
    """15 degrees askew between the posts an arm was 12 mm from the edge of the leaf, and along that edge it came no closer. So the gate let the robot go on,
    the one drive wheel left the threshold before the other, and it leaned by 13 mm into the leaf (long drive "andere_wohnung", GitHub, 2027-01-02)."""

    guard, edge = in_a_door(), np.array([(-0.04, -0.310 - 0.012), (-0.045, -0.310 - 0.012), (-0.05, -0.310 - 0.012)])
    assert guard.check(0.05, 0.0, edge, 0.0135).allowed                     # no closer than it is now
    assert not guard.check(0.05, 0.0, edge, 0.0135, leans=True).allowed
    assert guard.check(-0.05, 0.0, edge, 0.0135, leans=True).allowed        # it can always go back
    assert guard.check(0.05, 0.0, edge - (0.0, 0.003), 0.0135, leans=True).allowed


def test_the_side_margin_never_exceeds_the_margin():
    for bad in (0.0, -0.01, 0.031, math.nan):
        with pytest.raises(ValueError):
            in_a_door().check(0.05, 0.0, door_posts(), bad)


# The noise of the scan (docs/decisions/2026-12-29-steady-scan-in-the-gate.md)

BEAMS, STEP, LIDAR = 2160, 2.0 * math.pi / 2160, 0.0694            # as scan_normalize delivers them; m ahead of the axle


def seen_from_the_lidar(at):
    """Ranges to a wall along the robot's left side that begins just ahead of its arm, ``at`` m from its middle line."""

    angles = -math.pi + STEP * np.arange(BEAMS)
    with np.errstate(divide="ignore", invalid="ignore"):
        ranges = np.where(np.sin(angles) > 0.05, at / np.sin(angles), np.inf)
    x = LIDAR + ranges * np.cos(angles)
    return np.where((x > -0.02) & (x < 0.30), ranges, np.inf)


@pytest.mark.parametrize("room, drives", [(0.040, True), (0.036, True), (0.028, False), (0.020, False)])
def test_the_mean_takes_the_noise_and_leaves_the_margin(room, drives):
    """The arm comes past with so much room. The margin is 3 cm. A beam errs by 1 cm, and scan_normalize has taken the mean of five."""

    rng, gate = np.random.default_rng(3), FootprintGuard(ARMED, margin_m=0.03, horizon_s=1.0, min_points=2)

    def passes(scans, neighbours, room=room):
        seen, steady, passed = seen_from_the_lidar(0.31 + room), SteadyScan(scans, 0.02, neighbours, 0.010), []
        for k in range(60):
            scan = steady.add(0.1 * k, seen + np.convolve(rng.normal(0.0, 0.010, BEAMS), np.full(5, 0.2), "same"))
            passed.append(gate.check(0.05, 0.0, scan_to_points(scan, -math.pi, STEP, 0.03, 25.0, (LIDAR, 0.0), 0.0)).allowed)
        return np.mean(passed[2:])

    assert (passes(3, 6) >= 0.95) if drives else (passes(3, 6) <= 0.02)
    if room == 0.036:
        assert passes(3, 6, 0.035) >= 0.85 and passes(1, 0, 0.035) <= 0.35      # there it stood until now


def test_what_comes_new_counts_at_once_and_what_comes_slowly_a_centimetre_late_at_most():
    def seen(*ranges):
        steady = SteadyScan(3, 0.02, 0, 0.01)
        return [float(steady.add(0.1 * k, np.array([r]))[0]) for k, r in enumerate(ranges)][-1]

    assert seen(0.50, 0.50, 0.40) == pytest.approx(0.40)                        # somebody steps there
    assert seen(0.50, 0.50, np.inf) == math.inf and seen(np.inf, np.nan, 0.40) == pytest.approx(0.40)
    assert seen(0.51, 0.505, 0.50) == pytest.approx(0.505)                      # the robot comes nearer at 0.05 m/s
    assert max(seen(0.5 + 2 * step, 0.5 + step, 0.5) - 0.5 for step in np.arange(0.0, 0.05, 0.0005)) <= 0.0101
    steady = SteadyScan(3, 0.02, 0, 0.01)
    steady.add(0.0, np.array([0.51]), (0.0, 0.1))
    assert steady.add(0.1, np.array([0.50]), (0.1, 0.1))[0] == pytest.approx(0.50)      # another grid: the beams look elsewhere
    assert steady.add(0.9, np.array([0.49]), (0.1, 0.1))[0] == pytest.approx(0.49)      # and that was too long ago
    for wrong in ((0, 0.02, 6, 0.01), (3, 0.04, 6, 0.01), (3, 0.02, -1, 0.01), (3, 0.02, 6, 0.0)):
        with pytest.raises(ValueError):
            SteadyScan(*wrong)


def test_what_stands_out_of_a_wall_stays_as_sharp_as_it_is():
    wall = np.full(200, 0.350)
    for deep, wide in ((0.011, 3), (0.100, 1)):                     # a screw head of 3 mm, and a cable in front of the wall
        scan = wall.copy()
        scan[100:100 + wide] -= deep
        steady = steadied(scan, 6, 0.010)
        assert np.allclose(steady, scan)
    slanted = 0.35 + 0.001 * np.arange(200)                         # a wall seen askew: the mean lies on it
    assert np.allclose(steadied(slanted, 6, 0.010)[6:-6], slanted[6:-6])


def test_beams_that_bring_nothing_back_stay_out_of_it():
    scan = np.array([0.5, np.nan, 0.504, np.inf, 0.5, 0.502])
    steady = steadied(scan, 5, 0.015)
    assert np.isnan(steady[1]) and np.isinf(steady[3]) and np.allclose(steady[[0, 2, 4, 5]], np.mean([0.5, 0.504, 0.5, 0.502]))
    assert np.array_equal(steadied(scan, 0, 0.015), scan, equal_nan=True) and len(steadied(np.array([]), 4, 0.015)) == 0
