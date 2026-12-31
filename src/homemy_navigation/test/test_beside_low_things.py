import math

import numpy as np
import pytest

from homemy_navigation.beside_low_things import NARROWEST, WIDEST, Gap, is_the_same, low_things, middle_of, narrow_place
from homemy_navigation.door_path import DoorPath

RNG = np.random.default_rng(5)
HALL, FRONT, LENGTH = 1.15, 1.0, 0.80               # m: a hall along x, and in it a shoe rack from there on


def rack_in_the_hall(free, front=FRONT, length=LENGTH, turn=0.0, noise=0.010):
    """(scan, what only the L2 sees): a hall along +x, its right wall at y = 0, and a rack at the left wall that leaves ``free``."""

    x = np.arange(-1.5, 4.0, 0.02)
    walls = np.vstack([np.stack([x, np.zeros(len(x))], 1), np.stack([x, np.full(len(x), HALL)], 1)])
    along, across = np.meshgrid(np.arange(front + 0.015, front + length, 0.03), np.arange(free + 0.015, HALL - 0.08, 0.03))
    rack = np.stack([along.ravel(), across.ravel()], axis=1)
    rack = rack[RNG.random(len(rack)) < 0.7]
    scan = walls[RNG.random(len(walls)) < 0.5]
    c, s = math.cos(turn), math.sin(turn)
    seen = (np.unique(np.floor((rack + RNG.normal(0.0, noise, rack.shape)) / 0.03).astype(int), axis=0) + 0.5) * 0.03
    return tuple(p @ np.array([[c, s], [-s, c]]) for p in (scan + RNG.normal(0.0, 0.006, scan.shape), seen))


def path_through(free, turn=0.0, begin=-0.8, end=3.2):
    """As the planner draws it: in the middle only behind the front edge."""

    x = np.arange(begin, end, 0.05)
    y = np.interp(x, [begin, FRONT - 0.6, FRONT + 0.1, end], [HALL / 2, HALL / 2 + 0.02, free / 2 + 0.03, free / 2 + 0.03])
    c, s = math.cos(turn), math.sin(turn)
    return np.stack([x, y], axis=1) @ np.array([[c, s], [-s, c]])


@pytest.mark.parametrize("free, turn", [(0.74, 0.0), (0.68, 0.4), (0.86, -1.2), (0.80, 2.9)])
def test_the_middle_beside_a_shoe_rack_is_right_to_a_centimetre(free, turn):
    for _ in range(12):
        scan, low = rack_in_the_hall(free, turn=turn)
        gap = narrow_place(path_through(free, turn), scan, low)
        back = Gap(0.0, 0.0, turn, 0.0, 0.0)
        ends = back.local([(gap.x, gap.y), gap.world(gap.length, 0.0)])
        assert ends[:, 1] == pytest.approx(free / 2, abs=0.012)
        assert ends[0, 0] == pytest.approx(FRONT, abs=0.07) and ends[1, 0] == pytest.approx(FRONT + LENGTH, abs=0.07)
        assert abs(math.remainder(gap.yaw - turn, 2 * math.pi)) < math.radians(1.0) and gap.width == pytest.approx(free, abs=0.03)


def test_no_help_where_there_is_room_and_none_where_it_does_not_fit():
    for free in (WIDEST + 0.03, NARROWEST - 0.05):
        scan, low = rack_in_the_hall(free)
        assert narrow_place(path_through(free), scan, low) is None
    scan, low = rack_in_the_hall(0.74)
    assert narrow_place(path_through(0.74), scan, low[:0]) is None                          # only the hall
    assert narrow_place(path_through(0.74)[-12:], scan, low) is None                        # behind it
    crossing = np.stack([np.full(60, 0.2), np.arange(-1.5, 1.5, 0.05)], axis=1)
    assert narrow_place(crossing, scan, low) is None                                        # the way crosses the hall in front of it


def test_a_narrow_hall_that_the_small_lidar_sees_is_none():
    x = np.arange(-1.5, 4.0, 0.02)
    scan = np.vstack([np.stack([x, np.zeros(len(x))], 1), np.stack([x, np.full(len(x), 0.88)], 1)])
    low = np.stack([RNG.uniform(0.5, 1.5, 12), RNG.uniform(0.80, 0.86, 12)], axis=1)         # the L2 sees the same wall 2 to 8 cm nearer
    path = np.stack([np.arange(-0.8, 3.2, 0.05), np.full(80, 0.44)], axis=1)
    gap = narrow_place(path, scan, low)
    assert gap is None or gap.width > 0.78


def test_nobody_counts_as_a_low_thing():
    """Of somebody who stands in the hall the small LiDAR sees the legs. The robot must not squeeze past him because the L2 sees his arms."""

    walls = np.stack([np.arange(-1.0, 3.0, 0.05), np.zeros(80)], axis=1)
    legs = np.array([[1.0, 0.60], [1.02, 0.61], [1.0, 0.80], [1.02, 0.79]])
    arms = np.array([[1.0, 0.45], [1.03, 0.45], [1.0, 0.95], [1.03, 0.95]])
    rack = np.array([[2.2, 0.30], [2.25, 0.30], [2.3, 0.30]])
    left = low_things(np.vstack([arms, rack]), np.vstack([walls + (0.0, 0.03), legs]), walls)
    assert left.tolist() == rack.tolist()
    assert len(low_things(arms, walls, walls)) == 4 and len(low_things(arms[:0], walls, walls)) == 0


def test_several_views_of_one_place():
    views = []
    for _ in range(5):
        scan, low = rack_in_the_hall(0.74)
        views.append(narrow_place(path_through(0.74), scan, low))
    assert all(is_the_same(views[0], other) for other in views)
    assert not is_the_same(views[0], Gap(FRONT + 0.6, 0.37, 0.0, 0.74, 0.3)) and not is_the_same(views[0], Gap(FRONT, 0.37, 0.3, 0.74, 0.8))
    one = middle_of(views[:4] + [Gap(FRONT, 0.42, 0.05, 0.60, 0.5)])                          # a bad one among them does no harm
    assert (one.x, one.y) == pytest.approx((FRONT, 0.37), abs=0.05) and abs(one.y - 0.37) < 0.012 and abs(one.yaw) < 0.02
    assert one.sides().shape[1] == 2 and np.abs(one.local(one.sides())[:, 1]) == pytest.approx(one.width / 2)


# --- driven by door_path.py ---------------------------------------------------------------------------------------------------------------

def drive_up_to(free, robot=(-0.6, HALL / 2, 0.0), looks=2):
    x = np.arange(-1.6, 4.1, 0.05)
    walls = np.vstack([np.stack([x, np.full(len(x), -0.025)], 1), np.stack([x, np.full(len(x), HALL + 0.025)], 1)])
    doors = DoorPath(walls, 0.025)
    doors.set_path(path_through(free))
    for _ in range(looks):
        scan, low = rack_in_the_hall(free)
        path = doors.result(robot, scan, low)
    return doors, path, scan, low


def beside_the_middle(path, free, begin, end):
    """The furthest that the path is off the middle line between there and there, m, and its steepest slant, rad."""

    p = path[(path[:, 0] > begin) & (path[:, 0] < end)]
    d = np.diff(p, axis=0)
    return np.abs(p[:, 1] - free / 2).max(), np.abs(np.arctan2(d[:, 1], d[:, 0])).max()


@pytest.mark.parametrize("free", [0.72, 0.77, 0.86])
def test_the_way_past_a_shoe_rack_is_straight_and_in_the_middle_from_well_before_it(free):
    planned = path_through(free)
    off, slant = beside_the_middle(planned, free, FRONT - 0.35, FRONT + LENGTH + 0.1)
    assert off > 0.08 and slant > math.radians(8.0)
    doors, path, *_ = drive_up_to(free)
    off, slant = beside_the_middle(path, free, FRONT - 0.35, FRONT + LENGTH + 0.1)
    assert off < 0.016 and slant < math.radians(1.5) and doors.gap is not None
    assert np.allclose(path[-1], planned[-1]) and np.hypot(*np.diff(path, axis=0).T).max() < 0.12
    assert not doors.precise                                                                # still far away
    doors.result((FRONT - 0.3, free / 2, 0.0), *drive_up_to(free)[2:])
    assert doors.precise is (free < 0.78)


def test_one_view_alone_moves_no_path():
    doors, path, *_ = drive_up_to(0.74, looks=1)
    assert doors.gap is None and np.allclose(path, path_through(0.74))


def test_it_stays_on_the_line_when_the_l2_looks_over_the_rack_and_forgets_it_behind_it():
    doors, _, scan, low = drive_up_to(0.74, looks=4)
    for x in np.arange(-0.3, FRONT + LENGTH - 0.1, 0.1):
        path = doors.result((x, 0.375, 0.01), scan, low if x < FRONT - 0.45 else low[:0])
        off, _ = beside_the_middle(path, 0.74, max(x + 0.1, FRONT - 0.35), FRONT + LENGTH + 0.1)
        assert off < 0.02 and doors.gap is not None, x
    path = doors.result((FRONT + LENGTH + 0.3, 0.375, 0.0), scan, low[:0])
    assert doors.gap is None and not doors.low and np.allclose(path, path_through(0.74))


def test_what_is_gone_is_forgotten_from_further_away_and_what_was_measured_goes_along_with_the_position():
    doors, _, scan, low = drive_up_to(0.74, looks=4)
    before = doors.gap
    assert doors.put_right((-0.6, HALL / 2, 0.0), (-0.56, HALL / 2 + 0.03, 0.0))
    assert (doors.low[0][-1].x, doors.low[0][-1].y) == pytest.approx((before.x + 0.04, before.y + 0.03), abs=0.03)
    doors.waits_for_data = True                                             # nothing holds it: it stands here only for this test
    for _ in range(6):
        path = doors.result((-0.6, HALL / 2, 0.0), scan, low[:0])
    assert doors.gap is None and np.allclose(path, path_through(0.74))


@pytest.mark.parametrize("free, asks", [(0.74, False), (0.64, True)])
def test_it_asks_for_no_other_path_where_it_fits_through_on_the_middle_line(free, asks):
    """The path of the planner comes nearer to the rack than an arm needs. That is no reason to ask for another one: the line does not."""

    doors, _, scan, low = drive_up_to(free)
    robot = (0.2, HALL / 2, 0.0)
    doors.result(robot, scan, low)
    assert doors.plan_anew(robot, np.vstack([scan, low]), 10.0) is asks
    doors.low = []                                                                          # as before, when it knew no line there
    assert doors.plan_anew(robot, np.vstack([scan, low]), 20.0)


def behind_a_door(shoes, robot, looks=3):
    """A door of 0.84 m at x = 0 on a path along x, and things that only the L2 sees."""

    y = np.arange(-1.5, 1.55, 0.05)
    walls = np.array([(dx, v) for v in y if abs(v) > 0.42 for dx in (-0.05, 0.0, 0.05)])
    walls = np.vstack([walls, np.stack([np.arange(0.1, 4.0, 0.05), np.full(78, -0.50)], 1)])
    doors = DoorPath(walls, 0.025)
    doors.set_path(np.stack([np.arange(-1.5, 3.6, 0.05), np.zeros(102)], axis=1))
    for x in np.linspace(-0.9, robot, looks):
        doors.look((x, 0.0, 0.0), walls)
        doors.result((x, 0.0, 0.0), walls, shoes)
    return doors


def test_at_a_door_and_in_its_run_that_one_decides_alone():
    """What stands beside the leaf is no low thing for this purpose. Behind the door it is, but not while the arms are between the posts."""

    at_the_leaf, further_on = (np.array([(a, b) for a in np.arange(begin, begin + 0.25, 0.03) for b in np.arange(0.30, 0.45, 0.03)]) for begin in (0.3, 1.3))
    assert behind_a_door(at_the_leaf, -0.8).gap is None and behind_a_door(at_the_leaf, -0.8).low == []
    doors = behind_a_door(further_on, -0.8)
    assert doors.passages[0].fitted and doors.gap is not None                               # from in front of the door it plans both
    assert behind_a_door(further_on, 0.1).gap is None
    assert behind_a_door(further_on, 0.9).gap is not None
