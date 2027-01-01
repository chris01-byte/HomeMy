"""Tight places with the outline as it is. All of them come from homes that independent agents designed (2026-12-29)."""

import math
from dataclasses import replace

import numpy as np
import pytest

from homemy_navigation import door_path, true_shape
from homemy_navigation.door_path import (Door, DoorPath, Jut, Lane, Limits, Passage, Spot, WayBack, backwards, cuts_corners, driven,
                                         handles_on_slanted_leaves, on_the_floor, out_of_view, resample)
from homemy_navigation.true_shape import (NEAR, NEARLY_SQUARE, TIGHT, Ahead, Sill, Things, closed_across, meets_askew, poses_on, stage,
                                          to_an_open_place, turned, way_through)
from homemy_navigation.way_off import KEEPS


def wall(a, b, step=0.01):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    return a + np.linspace(0.0, 1.0, max(2, round(math.dist(a, b) / step) + 1))[:, None] * (b - a)


def box(x0, x1, y0, y1):
    return np.vstack([wall((x0, y0), (x1, y0)), wall((x1, y0), (x1, y1)), wall((x1, y1), (x0, y1)), wall((x0, y1), (x0, y0))])


def lane(free, begin=0.9, end=1.7):
    """Two stacks of books with so much room between them, on both sides of the x axis."""

    return np.vstack([box(begin, end, free / 2, free / 2 + 0.4), box(begin, end, -free / 2 - 0.4, -free / 2)])


def least_room(way, points, hands=False):
    away = np.hypot(way[:, 0] - way[0, 0], way[:, 1] - way[0, 1]) >= NEAR
    return Things(points, hands).parts(way[away]).min()


def test_where_the_path_fits_nothing_is_searched():
    ahead = way_through((0.0, 0.0, 0.0), resample([(0.0, 0.0), (3.0, 0.0)], 0.05), lane(0.75))
    assert ahead.fits and ahead.way is None and ahead.stuck is None


@pytest.mark.parametrize("hands", [False, True])
def test_askew_between_two_stacks_it_goes_in_straight(hands):
    """The robot is 62 cm wide and went in at a slant of 7 degrees, as the circle of the planner allows. It got stuck eleven times."""

    points, robot = lane(0.71), (0.0, -0.10, math.radians(4.0))
    path = resample([robot[:2], (2.6, 0.20)], 0.05)
    ahead = way_through(robot, path, points, hands)
    assert not ahead.fits and ahead.keeps == KEEPS
    between = ahead.way[(ahead.way[:, 0] > 0.95) & (ahead.way[:, 0] < 1.65)]
    assert len(between) > 5 and np.abs(between[:, 1]).max() < 0.012 and np.degrees(np.abs(np.angle(np.exp(1j * between[:, 2])))).max() < 3.1
    assert least_room(ahead.way, points, hands) >= KEEPS - 0.004
    assert math.dist(ahead.way[0, :2], robot[:2]) < 0.01 and np.hypot(*(path - ahead.way[-1, :2]).T).min() < 0.036      # there the path goes on


@pytest.mark.parametrize("beside, found, round_, sill, wedged, takes", [
    (0.005, 0.0, 200.0, False, False, "path"), (0.005, 0.0, 60.0, False, False, "way"), (0.014, 0.0, 280.0, False, False, "way"),
    (0.014, 0.0, 350.0, False, False, "nothing"), (0.005, 0.010, 60.0, False, False, "path"), (0.0, 0.0, 200.0, True, False, "path"),
    (0.0, 0.0, 60.0, True, False, "way"), (0.014, 0.0, 280.0, False, True, "way"), (0.014, 0.0, 350.0, False, True, "none")])
def test_it_does_not_turn_all_the_way_round_for_a_little_more_room(monkeypatch, beside, found, round_, sill, wedged, takes):
    """Between the posts of a door of 68 cm its path met the threshold 11 degrees askew, and it left that path for a way that turned by 399 degrees. After
    the first 140 it stood askew beside the leaf, for good (calculated drive, home 24, 2026-12-30). The next day the same with a way out of the door, round
    in front of it, and in again (whole software, GitHub). beside: m from the middle of a lane with 4.4 cm on each side to its path. found: to the way that
    the search finds. round_: degrees by which that turns before it goes in. sill: the path fits, but its casters meet a threshold askew that the drive
    wheels have felt. wedged: so it also asks for a better way than the one it is on, and keeps that if there is none."""

    robot, points = (0.0, beside, 0.0), lane(0.708)
    path = resample([(0.0, beside), (2.6, beside)], 0.05)
    spin = [(0.0, beside, math.radians(a)) for a in np.r_[np.arange(0.0, round_ / 2, 3.0), np.arange(round_ / 2, -0.1, -3.0)]]
    way = np.array([*spin, *((x, found + (beside - found) * max(0.0, 1.0 - x / 0.5), 0.0) for x in np.arange(0.03, 2.2, 0.03))])
    monkeypatch.setattr(true_shape, "search", lambda *_: true_shape.Way(way, 1000))
    monkeypatch.setattr(true_shape, "in_the_middle", lambda poses, *_: poses)
    if sill:
        monkeypatch.setattr(true_shape, "_over_it_askew", lambda *_: 0.5)
    ahead = way_through(robot, path, points, wedged=wedged, sills=(Sill(0.0, 1.0, 0.0, 0.10, 0.80, True),) if sill else ())
    assert takes == ("path" if ahead.fits else "way" if ahead.way is not None else "none" if ahead.stuck is None else "nothing")


@pytest.mark.parametrize("robot", [(0.0, -0.30, math.radians(35.0)), (0.0, 0.25, math.radians(-40.0)), (0.1, 0.0, math.radians(30.0))])
def test_it_looks_straight_ahead_before_it_goes_into_a_narrow_place(robot):
    """Its way turned the last 8 degrees between the posts of a door of 70 cm. The robot is never quite as far round as its way, and there it had no
    room to turn on (home w4_4, whole software, 2026-12-29)."""

    points = lane(0.70)
    found = way_through(robot, resample([robot[:2], (1.3, -robot[1] - 0.05), (2.6, 0.0)], 0.05), points)
    way, room = found.way, Things(points).parts(found.way).min(axis=1)
    turned = np.abs(np.angle(np.exp(1j * np.diff(way[:, 2]))))
    narrow = np.flatnonzero((room < KEEPS) & (np.hypot(way[:, 0] - robot[0], way[:, 1] - robot[1]) > NEAR))
    run = np.r_[0.0, np.cumsum(np.hypot(*np.diff(way[:, :2], axis=0).T))]
    before = (run >= run[narrow[0]] - 0.10) & (run <= run[narrow[-1]])
    assert narrow.size and math.degrees(turned[before[1:]].sum()) < 3.5, np.degrees(turned[before[1:]].sum())


@pytest.mark.parametrize("aside", [0.0, 0.003, -0.005, 0.007])
def test_a_narrow_place_is_passed_in_the_middle_to_a_millimetre_or_two(aside):
    """The search knows places one centimetre apart: 3.3 cm on one side and 4.7 on the other."""

    points, robot = lane(0.70) + (0.0, aside), (0.0, -0.20, math.radians(20.0))
    way = way_through(robot, resample([robot[:2], (1.3, 0.15), (2.6, 0.0)], 0.05), points).way
    between = way[(way[:, 0] > 1.0) & (way[:, 0] < 1.6)]
    assert len(between) > 5 and np.abs(between[:, 1] - aside).max() < 0.0025
    assert Things(points).parts(between).min() > 0.036


def test_past_the_end_of_a_half_open_leaf_it_goes_in_a_curve():
    """The bedroom door stood open by 68 degrees. The straight line through it, the only one that the rules for doors know, hits the leaf: in
    230 s and three attempts the robot did not come out. There is room for it, but only turned as the leaf stands."""

    leaf = math.radians(68.0)
    room = np.vstack([wall((0.0, 0.0), (0.0, 1.5)), wall((0.0, -0.86), (0.0, -2.0)), wall((-0.1, -0.86), (0.0, -0.86)), wall((-0.1, 0.0), (0.0, 0.0)),
                      wall((0.0, 0.0), (0.84 * math.sin(leaf), -0.84 * math.cos(leaf)))])
    robot, path = (-0.9, -0.43, 0.0), resample([(-0.9, -0.43), (0.5, -0.43), (0.9, 0.2), (1.2, 1.2)], 0.05)
    ahead = way_through(robot, path, room)
    assert ahead.way is not None and least_room(ahead.way, room) >= TIGHT
    beside_the_end = ahead.way[np.abs(ahead.way[:, 0] - 0.78) < 0.1]
    assert len(beside_the_end) and beside_the_end[:, 1].max() < -0.31 - 0.03


def test_where_it_does_not_fit_in_any_direction_it_says_so_and_knows_between_what():
    points, robot = lane(0.66), (0.0, 0.0, 0.0)
    ahead = way_through(robot, resample([(0.0, 0.0), (3.0, 0.0)], 0.05), points)
    assert ahead.way is None and not ahead.fits and 0.7 < ahead.stuck[0] < 1.2
    a, b = closed_across(ahead.stuck, points)
    assert a[1] == pytest.approx(0.38, abs=0.01) and b[1] == pytest.approx(-0.38, abs=0.01)            # 5 cm into both of them
    assert closed_across(ahead.stuck, points[points[:, 1] > 0]) is None                        # one side is open


def test_with_less_room_it_goes_only_if_it_may_and_if_nothing_else_leads_on():
    """3.0 cm beside each arm: with its usual 3 cm the motion gate lets it pass there in one scan of twenty, so there is no way. With 3.6 cm there is:
    since the gate takes the mean of three scans it lets every one of them pass there (docs/decisions/2026-12-29-steady-scan-in-the-gate.md)."""

    robot, path = (0.0, -0.05, 0.0), resample([(0.0, -0.05), (3.0, 0.10)], 0.05)
    narrow, may = lane(0.680), 0.022
    ahead = way_through(robot, path, narrow)
    assert ahead.way is None and ahead.stuck is not None
    ahead = way_through(robot, path, narrow, tight=may)
    assert ahead.keeps == may and 0.022 < least_room(ahead.way, narrow) < TIGHT
    ahead = way_through(robot, path, lane(0.692))
    assert ahead.keeps == TIGHT <= least_room(ahead.way, lane(0.692)) < KEEPS
    beside = np.vstack([box(0.9, 1.0, 0.346, 0.36), box(0.9, 1.0, -1.2, -0.346)])                # there is a wider way beside one of them
    ahead = way_through((0.0, 0.15, 0.0), resample([(0.0, 0.15), (3.0, 0.15)], 0.05), beside, tight=may)
    assert ahead.keeps == KEEPS and ahead.way[:, 1].max() > 0.69


@pytest.mark.parametrize("away, alone, back", ((0.20, None, True), (0.25, 90.0, True), (0.35, 0.0, False)))
def test_close_in_front_of_a_gap_it_goes_back_a_little_rather_than_turn_to_and_fro(away, alone, back):
    """With something in its hands it stood in front of a gap of 70 cm between a clothes horse and a wall, 6 cm beside its middle. Forwards only a turn
    all the way round led there, or nothing. It got as far as the wall and stood there for good (home w5_4, whole software, 2026-12-30). alone: so
    many degrees at least it turns if it knows no way back, None: then there is no way. From further away it does not go back."""

    gap, robot = np.vstack([lane(0.70, away, away + 1.2), box(-1.0, away, -0.45, -0.44)]), (0.0, 0.06, 0.0)
    path, came = resample([(0.0, 0.06), (3.0, 0.0)], 0.05), np.array([(-0.02 * k, 0.06, 0.0) for k in range(1, 16)])

    def turned(way):
        return math.degrees(np.abs(np.diff(np.unwrap(way[:, 2]))).sum())

    way = way_through(robot, path, gap, True).way
    assert way is None if alone is None else turned(way) > alone
    ahead = way_through(robot, path, gap, True, behind=came)
    assert turned(ahead.way) < 60.0 and least_room(ahead.way, gap, True) >= TIGHT - 0.001
    assert 0.10 < ahead.back <= 0.30 if back else ahead.back == 0.0
    assert np.allclose(ahead.way[0, :2], (-ahead.back, 0.06), atol=0.01)


def test_nothing_may_stand_under_it_nor_where_the_l2_would_stop_it():
    pole = box(1.0, 1.02, -0.01, 0.01)
    ahead = way_through((0.0, 0.0, 0.0), resample([(0.0, 0.0), (3.0, 0.0)], 0.05), pole)
    c, s = np.cos(ahead.way[:, 2]), np.sin(ahead.way[:, 2])
    along, across = (1.01 - ahead.way[:, 0]) * c - ahead.way[:, 1] * s, -(1.01 - ahead.way[:, 0]) * s - ahead.way[:, 1] * c
    assert not ((along > -0.29) & (along < 0.16) & (np.abs(across) < 0.25)).any()
    assert np.abs(across[(along > -0.15) & (along < 0.0)]).min() > 0.31 + KEEPS - 0.011


def test_a_way_comes_in_pieces_first_a_turn_then_a_curve_up_to_the_next_turn():
    turned = lambda yaw, x=0.0: (x, 0.0, math.radians(yaw))                                     # noqa: E731
    way = np.array([turned(0), turned(3), turned(6), turned(6, 0.1), turned(9, 0.1), turned(9, 0.2), *(turned(9 + 3 * k, 0.2) for k in range(1, 8)),
                    turned(30, 0.3)])
    spot, curve, end = stage(way, 0)
    assert math.degrees(spot) == pytest.approx(6.0) and curve[:, 0] == pytest.approx([0.0, 0.1, 0.1, 0.2])    # 3 degrees belong to the curve
    assert end == 5 and curve[-1] == pytest.approx(way[end])
    spot, curve, end = stage(way, 5)
    assert math.degrees(spot) == pytest.approx(21.0) and curve[:, 0] == pytest.approx([0.2, 0.3]) and end == len(way) - 1


def test_what_lies_inside_the_outline_is_no_room():
    """Three centimetres from the edge of an arm, but on the inner side."""

    at = lambda x, y, hands=False: bool(Things(np.array([(x, y)]), hands).struck(np.array([(0.0, 0.0, 0.0)]))[0])               # noqa: E731
    assert at(-0.09, 0.28) and at(-0.09, -0.28) and at(0.05, 0.0) and at(-0.28, 0.0) and at(0.09, 0.14)
    assert not at(-0.09, 0.305) and not at(-0.09, 0.33) and not at(0.0, 0.28) and not at(0.105, 0.0) and not at(0.10, 0.24) and not at(0.15, 0.24)
    assert at(0.15, 0.24, True) and not at(0.15, 0.24) and not at(0.20, 0.24, True) and not at(0.15, 0.0, True)
    turned = Things(np.array([(1.0, 2.0)])).struck(np.array([(1.28, 2.09, math.pi / 2), (1.28, 2.30, 0.0)]))
    assert turned.tolist() == [True, False]


# In DoorPath

def in_front_of(points, path, robot):
    doors = DoorPath(np.array([[-9.0, -9.0]]), 0.025)
    doors.set_path(path, robot, points)
    return doors


def test_the_robot_stays_on_its_way_until_the_path_fits_again():
    points, robot = lane(0.71), (0.0, -0.10, math.radians(4.0))
    path = resample([robot[:2], (2.6, 0.20)], 0.05)
    doors = in_front_of(points, path, robot)
    told = doors.result(robot, points)
    way = doors.way
    assert way is not None and doors.precise and doors.creeps and doors.waiting == "" and np.hypot(*(told[0] - robot[:2])) < 0.03
    for k in range(4, int((way[:, 0] > 1.6).argmax()), 5):
        noise = np.random.default_rng(k).normal(0.0, 0.004, points.shape)
        doors.result(tuple(way[k] + (0.005, -0.005, 0.02)), points + noise)
        assert doors.way is way and abs(doors.way_at - k) <= 2                                 # the same one, not a new one every second
    beyond = way[-1] + (0.4, 0.0, 0.0)
    doors.result(tuple(beyond), points)
    assert doors.way is None


def test_behind_the_posts_the_outline_is_asked_as_well():
    """The rule for doors led it on into the corner between a leaf that stood open at a slant and its handle, and there it stuck. The outline had
    known a way past that with 4.2 cm to spare, but between the posts nobody asked it (home w1_2, whole software, 2026-12-29)."""

    points, robot = lane(0.74), (0.45, 0.0, 0.0)
    for aside, own in ((0.045, True), (0.0, False)):                        # so far beside the middle the line would lead it
        path = resample([robot[:2], (0.9, aside), (2.6, aside)], 0.05)
        doors = in_front_of(points, path, robot)
        doors._through_the_doors = lambda robot, scan, more: setattr(doors, "inside", True) or path
        told, closed = doors.result(robot, points), doors.no_way
        assert (doors.way is not None) is own and (own or told is path) and closed is None
    doors = in_front_of(lane(0.66), path, robot)                            # nothing leads on: in a door it does not close the door behind itself
    doors._through_the_doors = lambda robot, scan, more: setattr(doors, "inside", True) or path
    for _ in range(8):
        assert doors.result(robot, lane(0.66)) is path and doors.no_way is None and not doors.shut


def door_with_a_leaf(wide, degrees):
    """(posts of a door in x = 0 ... 0.10 and its leaf half open behind it on the right, with the end of the handle on that; its passage)"""

    half, turn, door = wide / 2, math.radians(degrees), Door(0.0, 0.0, 0.0, wide)
    along, away, hinge = np.array([math.sin(turn), math.cos(turn)]), np.array([-math.cos(turn), math.sin(turn)]), np.array([0.10, -half])
    points = np.vstack([box(0.0, 0.10, half, half + 0.5), box(0.0, 0.10, -half - 0.5, -half), hinge + np.arange(0.0, 0.72, 0.01)[:, None] * along,
                        hinge + 0.64 * along + np.arange(0.01, 0.061, 0.01)[:, None] * away])
    return points, Passage(door, seen=door, entered=True, fitted=True, used=Lane(door), after=0.60)


@pytest.mark.parametrize("measured", [False, True])
def test_the_line_through_a_door_does_not_answer_for_the_handle_behind_it(measured):
    """The leaf stood half open. From between the posts there was a way past its handle with 3.3 to 4.5 cm. The line led to 7 mm from that, five times,
    and the robot went back and took the line again (home w1_4, whole software, 2026-12-30)."""

    (points, p), robot = door_with_a_leaf(0.74, 70.0), (0.04, 0.0, 0.0)
    path = resample([robot[:2], (0.22, 0.05), (0.45, 0.22), (0.62, 0.32), (0.70, 0.47), (0.75, 1.6)], 0.05)
    doors = in_front_of(points, path, robot)
    doors._through_the_doors = lambda robot, scan, more: setattr(doors, "inside", True) or path
    doors.passages = [p]
    p.bent = {(1, -1): Jut(0.10, 0.5, 0.6)} if measured else {}
    told = doors.result(robot, points)
    assert least_room(poses_on(path, robot, 1.0)[0], points) < 0.02
    if measured:                                                            # past that the line leads by half a centimetre
        assert doors.way is None and told is path
    else:
        assert doors.way is not None and least_room(doors.way, points) >= TIGHT - 0.001


@pytest.mark.parametrize("wide, between", ((0.74, 0.036), (0.68, 0.010), (0.90, 0.036)))
def test_between_the_posts_the_line_needs_the_room_that_the_door_promises_and_behind_them_as_much_as_anywhere(wide, between):
    _, p = door_with_a_leaf(wide, 67.0)
    for x, needs in ((0.0, between), (0.24, between), (0.26, 0.036), (0.55, 0.036)):
        for room in (needs + 0.002, needs - 0.002):
            beside = np.array([(x - 0.09, 0.31 + room)])
            doors = in_front_of(beside, resample([(0.0, 0.0), (2.0, 0.0)], 0.05), (0.0, 0.0, 0.0))
            doors.passages, doors.certain = [p], Things(beside)
            assert doors._between_the_posts(np.array([(x, 0.0, 0.0), (0.61, 0.0, 0.0)])).tolist() == [room > needs, False]


def visible(eye, points):
    """The nearest of these points in every half degree."""

    to = points - eye
    direction, far = np.round(np.degrees(np.arctan2(to[:, 1], to[:, 0])) * 2).astype(int), np.hypot(to[:, 0], to[:, 1])
    order = np.lexsort((far, direction))
    return points[order[np.unique(direction[order], return_index=True)[1]]]


BEHIND_A_LEAF = np.vstack([wall((-2.0, 0.0), (-0.34, 0.0)), wall((0.34, 0.0), (2.0, 0.0)), wall((-2.0, 0.0), (-2.0, 3.0)), wall((2.0, 0.0), (2.0, 3.0))])


def test_the_wall_behind_an_open_leaf_is_there_although_nobody_sees_it(monkeypatch):
    """What the LiDAR did not see there counted as free, and the robot was to go round the leaf and through the wall (calculated drive, home 49,
    2026-12-29)."""

    robot, eye = (-0.05, 1.0, -math.pi / 2), (-0.05, 0.93)
    leaf, chair = wall((0.36, 0.0), (0.36, 0.72), 0.002), box(-0.15, 0.15, 0.25, 0.45)           # the chair stands in the doorway
    scan = visible(np.array(eye), np.vstack([BEHIND_A_LEAF, leaf, chair]))
    hidden = out_of_view(eye, scan, BEHIND_A_LEAF)
    assert len(hidden) > 100 and hidden.min(axis=0) == pytest.approx([0.51, 0.0], abs=0.02) and hidden[:, 1].max() < 0.01
    assert np.sqrt(((hidden[:, None] - scan[None]) ** 2).sum(-1)).min() > 0.15                   # where it looks it knows better than the map
    told = []
    monkeypatch.setattr(door_path, "way_through", lambda robot, path, points, *more: told.append(points) or Ahead(fits=True))
    for known in (np.array([[-9.0, -9.0]]), BEHIND_A_LEAF):
        doors = DoorPath(known, 0.025)
        doors.set_path(resample([robot[:2], (0.0, -1.5)], 0.05), robot, scan)
        doors._through_the_doors = lambda robot, scan, more: doors.path
        doors.result(robot, scan)
    without, with_map = (np.hypot(*(points - (1.0, 0.0)).T).min() for points in (told[0], told[-1]))
    assert without > 0.4 and with_map < 0.02


def test_a_handle_that_is_only_supposed_does_not_lead_away_from_a_measured_door():
    """In front of the same door: 5 cm in front of its leaf the robot supposed a handle, so the line through the door was none any more."""

    robot = 0.0, 1.2, -math.pi / 2
    scan = visible(np.array([0.0, 1.13]), np.vstack([BEHIND_A_LEAF, wall((0.36, 0.0), (0.36, 0.72), 0.002)]))
    doors = DoorPath(BEHIND_A_LEAF, 0.025)
    path = resample([robot[:2], (0.0, -1.5)], 0.05)
    doors.set_path(path, robot, scan)
    for _ in range(4):
        doors.look(robot, scan)
        doors.result(robot, scan)
    assert doors.passages[0].fitted and doors._perhaps_handles(robot, scan).size and doors.way is None and doors.no_way is None


def test_a_way_that_ends_where_it_begins_is_not_over_before_it_has_turned():
    """The robot had to go on by a hand's breadth and turn there by 200 degrees. That way ended 10 cm ahead, so it counted as driven, and every
    second a new one was found (whole software, 2026-12-29)."""

    points, robot = lane(0.66), (0.0, 0.0, 0.0)
    doors = in_front_of(points, resample([(0.0, 0.0), (3.0, 0.0)], 0.05), robot)
    way = np.array([(0.0, 0.0, math.radians(-3.0 * k)) for k in range(67)])
    doors.way, doors.way_keeps, doors.fine = way, KEEPS, resample([(0.0, 0.0), (3.0, 0.0)], 0.05)
    for degrees in range(0, -186, -15):
        yaw = math.radians(degrees)
        told = doors.result((0.0, 0.0, yaw), points)
        asked = math.remainder(math.atan2(told[-1, 1] - told[0, 1], told[-1, 0] - told[0, 0]) - yaw, 2.0 * math.pi)
        assert doors.way is way and asked < 0.0 and asked >= -1.76                              # to the right, however far it is
    doors.result((0.0, 0.0, math.radians(-198.0)), points)
    assert doors.way is not way


def test_it_knows_where_it_has_to_stop_and_turn():
    """1.3 to 1.6 s lie between two answers: until the next one came it had rolled 3 to 7 cm too far (whole software, 2026-12-29)."""

    points, robot = np.array([[9.0, 9.0]]), (0.0, 0.0, 0.0)
    doors = in_front_of(points, resample([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)], 0.05), robot)
    turns = [(0.3, 0.0, math.radians(3.0 * k)) for k in range(1, 11)]
    way = np.array([(0.1 * k, 0.0, 0.0) for k in range(4)] + turns + [(0.3 + 0.1 * k * math.cos(math.radians(30.0)), 0.05 * k, math.radians(30.0)) for k in (1, 2)])
    doors.way, doors.way_at, doors.way_keeps = way, 0, KEEPS
    doors._still_on = lambda way, path, robot, seen: int(np.hypot(*(way[:, :2] - robot[:2]).T).argmin())
    doors.fine = resample([(0.0, 0.0), (1.0, 0.0)], 0.05)
    told = doors._as_it_really_is(doors.fine, robot, points)
    assert doors.inside and doors.left_to_the_turn(robot) == pytest.approx(0.3) and told[-1, 0] == pytest.approx(0.6, abs=0.03)
    assert doors.left_to_the_turn((0.28, 0.004, 0.01)) == pytest.approx(0.02, abs=0.001)
    assert doors.left_to_the_turn((0.33, 0.0, 0.0)) == pytest.approx(-0.03)                     # already past it
    here = 0.295, 0.004, 0.02
    told = doors.turn_there(here)
    assert np.allclose(told[0], (0.3, 0.0)) and math.atan2(*(told[3] - told[0])[::-1]) == pytest.approx(math.radians(30.0), abs=0.001)
    assert not doors.inside and doors.left_to_the_turn(here) is None


def test_where_something_is_near_it_does_not_cut_corners():
    """The path led round a corner with room enough for the outline. The controller for open rooms cut it by 5 cm and came too near."""

    corner, robot = resample([(0.0, 0.0), (0.7, 0.0), (1.4, 0.7), (2.4, 1.7)], 0.05), (0.40, 0.0, 0.0)
    cut = cuts_corners(robot, corner)
    beside = np.array([np.hypot(*(corner - pose[:2]).T).min() for pose in cut])
    assert 0.03 < beside.max() < 0.07 and np.hypot(*(cut[-1, :2] - cut[0, :2])) > 0.5
    straight = resample([(0.0, 0.0), (3.0, 0.0)], 0.05)
    assert np.abs(cuts_corners((0.0, 0.0, 0.0), straight)[:, 1]).max() < 0.001
    turned = cuts_corners((0.0, 0.0, 0.0), resample([(0.0, 0.0), (0.0, 2.0)], 0.05))
    assert np.hypot(*turned[: np.flatnonzero(turned[:, 2] > 1.2)[0], :2].T).max() < 0.001        # first on the spot
    post, askew = np.array([[0.52, 0.37]]), (0.45, 0.02, math.radians(10.0))
    assert Things(post).parts(cuts_corners(askew, corner)).min() < 0.03 and Things(post).parts(poses_on(corner, askew, 1.2)[0]).min() > 0.06
    for path, things, precise in ((corner, np.array([[9.0, 9.0]]), False), (straight, wall((0.0, -0.375), (3.0, -0.375)), False), (corner, post, True)):
        doors = in_front_of(things, path, askew)
        doors.result(askew if path is corner else robot, things)
        assert doors.precise is precise and doors.way is None


def test_close_to_something_it_comes_back_to_its_way_as_fast_as_there_is_room():
    """In a door of 70 cm it was 4 mm beside its way and a degree askew. The controller steered back so hard that an arm swung out, and the motion
    gate held it (home w4_4, whole software, 2026-12-29). Always half a metre for it was too gentle: beginning anew with every answer, it stayed 8 mm
    beside its way (home w5_4, 2026-12-30)."""

    def told(free, robot):
        points = lane(free, -0.5, 1.5)
        doors = in_front_of(points, resample([(0.0, 0.0), (3.0, 0.0)], 0.05), robot)
        doors.way, doors.way_at, doors.way_keeps = np.array([(0.04 * k, 0.0, 0.0) for k in range(25)]), 0, 0.035
        doors._still_on = lambda way, path, robot, seen: int(np.hypot(*(way[:, :2] - robot[:2]).T).argmin())
        doors.fine, doors.things = resample([(0.0, 0.0), (3.0, 0.0)], 0.05), (Things(points), robot)
        return doors._as_it_really_is(doors.fine, robot, points)

    def bend(path, robot):
        return (driven(path, robot, 0.01)[0, 2] - robot[2]) / 0.01

    for side in (1.0, -1.0):
        robot = 0.41, side * 0.005, side * math.radians(-1.0)                                   # its rear corner is the nearest, and swings out further
        room = lambda poses: Things(lane(0.70, -0.5, 1.5)).parts(poses).min()                   # noqa: B023, E731 - asked at once
        tight, wide = told(0.70, robot), told(0.90, robot)
        assert -side * bend(tight, robot) < -side * bend(wide, robot)
        assert room(driven(tight, robot, 0.06)) > room(driven(wide, robot, 0.06)) and room(driven(tight, robot, 0.06)) > 0.0315
        for _ in range(6):                                                                      # told anew every 6 cm it is on its way 36 cm on
            robot = tuple(driven(told(0.70, robot), robot, 0.06)[-1])
        assert abs(robot[1]) < 0.0015
        far = 0.41, side * 0.03, 0.0
        assert bend(told(0.70, far), far) == pytest.approx(bend(told(0.90, far), far))          # so far beside it, it has to get back


def test_between_posts_too_it_turns_where_its_way_turns():
    """The rule for doors had said that only curves may be driven there. The robot cut the corner, came out 3 cm beside its way, and the motion
    gate held it (home w1_4, kitchen door, whole software, 2026-12-29)."""

    points, robot = np.array([[9.0, 9.0]]), (0.0, 0.0, 0.0)
    doors = in_front_of(points, resample([(0.0, 0.0), (1.0, 1.0)], 0.05), robot)
    turns = [(0.0, 0.0, math.radians(3.0 * k)) for k in range(16)]
    doors.way = np.array(turns + [(0.05 * k, 0.05 * k, math.radians(45.0)) for k in (1, 2, 3)])
    doors.way_at, doors.way_keeps, doors.inside = 0, KEEPS, True
    doors._still_on = lambda way, path, robot, seen: 0
    doors.fine = resample([(0.0, 0.0), (1.0, 1.0)], 0.05)
    told = doors._as_it_really_is(doors.fine, robot, points)
    assert not doors.inside and DoorPath._asks_to_turn(told, robot) == pytest.approx(math.radians(45.0), abs=0.01)


def test_standing_on_its_way_it_looks_for_one_from_there_or_goes_back(monkeypatch):
    points, robot = lane(0.71), (0.0, -0.10, math.radians(4.0))
    doors = in_front_of(points, resample([robot[:2], (2.6, 0.20)], 0.05), robot)
    doors.result(robot, points)
    first = doors.way
    beside = tuple(first[4] + (0.0, 0.03, 0.0))
    for _ in range(3):
        doors.result(beside, points)
        assert doors.way is first and not doors.wedged
    doors.result(beside, points)                                                                # something holds it: a new one from where it is
    assert doors.way is not first and np.allclose(doors.way[0], beside, atol=0.03) and not doors.wedged
    second = doors.way
    monkeypatch.setattr(door_path, "way_through", lambda *_: Ahead(stuck=np.array(beside)))
    for _ in range(2):
        doors.result(beside, points)
        assert doors.way is second and not doors.wedged
    for _ in range(3):
        doors.result(beside, points)                                                            # nothing leads on from there: back
        assert doors.way is second and doors.wedged
    monkeypatch.undo()
    doors.result(tuple(second[6]), points)
    assert doors.way is second and not doors.wedged                                             # it moves again


def test_an_edge_that_it_sees_need_not_be_remembered_three_centimetres_beside_it():
    """The L2 had shown the edge of a leaf. A minute later the position had moved by 3 cm, and one remembered point stood in the door of 70 cm: it was
    closed (home w4_4, whole software, 2026-12-29). The end of a handle, which only the L2 shows, stays in mind."""

    points, robot = lane(0.70), (0.0, -0.10, 0.0)
    path = resample([robot[:2], (1.3, 0.10), (2.6, 0.0)], 0.05)
    for before, leads_on in (([(0.95, 0.32), (1.30, -0.32)], True), ([(1.30, 0.29)], False)):
        doors = in_front_of(points, path, robot)
        doors.before = np.array(before)
        doors.result(robot, points)
        assert (doors.way is not None) is leads_on and len(doors.before) == (0 if leads_on else 1)


def test_after_a_turn_it_goes_on_along_its_way():
    """It has turned before the next answer comes, and drives on. Told a straight line in the new direction, it got a centimetre or two further
    beside its way each time, and in front of a door of 70 cm it was 4 (home w4_4, whole software, 2026-12-29)."""

    points, robot = np.array([[9.0, 9.0]]), (0.01, -0.01, 0.0)
    doors = in_front_of(points, resample([(0.0, 0.0), (1.0, 1.0)], 0.05), robot)
    way = [(0.0, 0.0, math.radians(3.0 * k)) for k in range(9)]                                 # 24 degrees on the spot, and then a curve
    for k in range(9, 16):
        x, y, yaw = way[-1]
        way.append((x + 0.05 * math.cos(yaw), y + 0.05 * math.sin(yaw), yaw + math.radians(4.0)))
    doors._still_on = lambda way, path, robot, seen: 0
    doors.way, doors.way_at, doors.way_keeps, doors.fine = np.array(way), 0, KEEPS, resample([(0.0, 0.0), (1.0, 1.0)], 0.05)
    told = doors._as_it_really_is(doors.fine, robot, points)
    assert not doors.inside and np.hypot(*(told[0] - way[8][:2])) < 0.001 and doors.turns_at is None
    near = told[np.hypot(*(told - way[8][:2]).T) < 0.30]
    assert np.hypot(*(near[:, None] - np.array(way)[None, 8:, :2]).T).min(axis=0).max() < 0.03 and len(near) > 5
    short = np.array([*way[:9], *(np.array(way[8]) + (0.03 * k, 0.013 * k, 0.0) for k in (1, 2)), *((0.06, 0.03, 0.5 + 0.06 * k) for k in range(12))])
    doors.way = short                                                                           # and there it has to turn again at once
    told = doors._as_it_really_is(doors.fine, robot, points)
    assert np.allclose(told[0], robot[:2]) and math.atan2(*(told[-1] - told[0])[::-1]) == pytest.approx(math.radians(24.0), abs=0.001)


def test_what_comes_into_the_way_ends_it():
    points, robot = lane(0.71), (0.0, -0.10, math.radians(4.0))
    doors = in_front_of(points, resample([robot[:2], (2.6, 0.20)], 0.05), robot)
    doors.result(robot, points)
    way, person = doors.way, box(1.9, 2.2, -0.2, 0.2)
    doors.result(robot, np.vstack([points, person]))
    assert doors.way is not way


def test_where_it_does_not_fit_the_place_is_closed_for_whoever_plans(monkeypatch):
    """An order through a gap of 66 cm ended only when somebody fetched the robot. Now it is closed after three searches, not at the first view, and
    in between it does not search again: that takes a slow computer a second."""

    points, robot, asked = lane(0.66), (0.0, 0.0, 0.0), []
    search = door_path.way_through
    monkeypatch.setattr(door_path, "way_through", lambda *what: asked.append(what) or search(*what))
    doors = in_front_of(points, resample([(0.0, 0.0), (3.0, 0.0)], 0.05), robot)
    told = []
    for _ in range(8):
        doors.result(robot, points)
        told.append(doors.leaves_alone(robot))
    assert told == [False] * 6 + [True, False] and len(asked) == 3
    [(a, b)] = doors.shut
    assert abs(a[0] - b[0]) < 0.3 and doors.width_left == pytest.approx(0.66, abs=0.02)


def test_closer_than_3_cm_only_if_it_is_allowed_and_only_at_the_sides_of_its_arms():
    """Not delivered: 3 cm hold everywhere outside a measured door until the owner decides otherwise (own_way_side_margin_m)."""

    points, robot, path = lane(0.678), (0.0, 0.0, 0.0), resample([(0.0, 0.0), (3.0, 0.0)], 0.05)
    assert way_through(robot, path, points).way is None
    for allowed, told in ((0.03, None), (0.01, 0.01)):
        doors = in_front_of(points, path, robot)
        doors.limits = replace(doors.limits, own_way=allowed)
        doors.result(robot, points)
        assert (doors.way is not None) is (allowed < 0.03)
        if doors.way is not None:
            assert doors.way_keeps == pytest.approx(0.022) and 0.022 <= least_room(doors.way, points) < TIGHT
            between = int((doors.way[:, 0] > 1.2).argmax())
            assert doors.margin_to_tell(tuple(doors.way[between])) == told
            assert doors.margin_to_tell(tuple(doors.way[between] + (0.0, 0.06, 0.0))) == 0.03          # not on its way
            assert np.abs(doors.way[(doors.way[:, 0] > 1.0) & (doors.way[:, 0] < 1.7), 1]).max() < 0.006         # in the middle
            way, doors.way = doors.way, None
            assert doors.margin_to_tell(tuple(way[between])) == 0.01                                 # also when it has just lost it there
            doors.way = way
            others = np.setdiff1d(np.arange(8), (0, 4))
            assert Things(points).parts(doors.way)[1:, others].min() >= TIGHT                        # ahead and behind as ever


def test_standing_in_it_it_closes_nothing():
    points, robot = lane(0.66), (0.62, 0.0, 0.0)                # whoever plans the way could not begin there
    doors = in_front_of(points, resample([robot[:2], (3.0, 0.0)], 0.05), robot)
    for _ in range(12):
        doors.result(robot, points)
        assert not doors.leaves_alone(robot)


# Handles

DOOR = Door(2.0, 1.0, 0.0, 0.86)


def leaf(degrees, side, begin=0.0, long=0.82):
    """A leaf open by so many degrees behind the wall, its hinge at the post on that side: (what the small LiDAR sees of it, its handles)."""

    turn = math.radians(degrees)
    hinge, to = np.array([2.0 + begin, 1.0 + side * 0.43]), np.array([math.sin(turn), -side * math.cos(turn)])
    face = hinge + np.arange(0.02, long, 0.01)[:, None] * to
    across = side * np.array([-to[1], to[0]])                   # away from the middle of the door, where the robot looks at it from
    at = hinge + (long - 0.12) * to
    return face, [at + out * across for out in (-0.055, 0.095)]


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("degrees", [30, 60, 90, 120, 150])
def test_handles_are_supposed_on_a_leaf_however_far_it_is_open(degrees, side):
    """Beside a leaf open by 62 degrees the robot turned until its arm touched the handle, which the L2 had not shown."""

    face, handles = leaf(degrees, side)
    posts, eye = np.vstack([wall((2.0, 1.45), (2.0, 2.5)), wall((2.0, 0.55), (2.0, -0.5))]), np.array([2.6 if degrees == 150 else 1.6, 1.0])         # not in line with it
    noise = np.random.default_rng(degrees).normal(0.0, 0.004, face.shape)
    end = face[-1]
    past = np.array([eye + (end + s * (end - face[-20]) - eye) * 3.0 for s in np.arange(0.05, 1.0, 0.05)])         # what beams beyond its end meet
    found = handles_on_slanted_leaves(DOOR, np.vstack([posts, face + noise, past]), Limits(), eye)
    assert max(np.hypot(*(found - handles[0]).T).min(), np.hypot(*(found - handles[1]).T).min()) < 0.02
    assert np.hypot(found[:, 0] - 2.0, found[:, 1] - 1.0).max() < 1.25
    on_the_map = handles_on_slanted_leaves(DOOR, np.vstack([posts, face + noise, past]), Limits(), eye, face[::5] + 0.02)
    assert len(on_the_map) == 0                                 # the pier between two openings


def test_a_wall_or_a_wardrobe_is_no_leaf():
    posts = np.vstack([wall((2.0, 1.45), (2.0, 2.5)), wall((2.0, 0.55), (2.0, -0.5))])
    hall = np.vstack([wall((2.0, 1.43), (2.0 + 2.5, 1.43)), wall((2.0, 0.57), (2.0 + 2.5, 0.57)), wall((4.5, 0.57), (4.5, 1.43))])
    for more in (posts[:0], wall((2.7, 0.0), (2.7, 2.0)), hall):
        assert len(handles_on_slanted_leaves(DOOR, np.vstack([posts, more]), Limits(), (1.2, 1.0))) == 0


# Back on its own way

def test_beside_a_clothes_horse_it_does_not_turn_to_go_back():
    """An arm stood 2.7 cm beside its frame, 95 cm above the floor, and turned with 0.2 rad/s: twice it touched it. Straight back beside the frame it may go,
    as far as it has come there looking much the same."""

    frame = wall((-0.6, 0.337), (0.4, 0.337))
    robot = (0.0, 0.0, 0.0)
    doors = in_front_of(frame, resample([robot[:2], (0.0, 2.0)], 0.05), robot)
    doors.result(robot, frame)
    assert doors.free_on(np.array([(-0.1, 0.0, 0.0), (-0.2, 0.0, 0.0)])) and not doors.free_on(np.array([(0.0, 0.0, -0.10)]))
    for came_askew, far in ((0.0, 0.29), (-0.35, 0.14), (-1.75, None)):
        back = WayBack()
        for k in range(12):                                     # it has come from 40 cm further back
            x = -0.4 + 0.4 * k / 11
            back.drive(float(k), x, 0.0, came_askew * (1.0 - k / 11.0))
            back.ask(float(k), on_the_floor((x, 0.0, came_askew * (1.0 - k / 11.0))), free=doors.free_on)
        way = None
        for k in range(12, 24):
            back.drive(float(k), 0.0, 0.0, 0.0)
            way = way if way is not None else back.ask(float(k), on_the_floor(robot), wedged=True, free=doors.free_on)
        assert (way is None) if far is None else (np.abs(way[:, 1:]).max() < 0.01 and way[-1, 0] == pytest.approx(-far, abs=0.03))


@pytest.mark.parametrize("hands", [True, False])
def test_what_lies_inside_its_outline_already_does_not_hold_it_there(hands):
    """It stood with the mug in its hand under a door handle, or the position was a little off. From inside every way out leads across the edge of the
    outline, so every one came closer, and it stood there for 40 s (home w1_4, whole software, 2026-12-30). Further in it does not go."""

    bar = wall((0.05, 0.29), (0.30, 0.29)) if hands else wall((-0.12, 0.29), (-0.06, 0.29))             # 2 cm inside the outer side of hand or arm
    robot, path = (0.0, 0.0, 0.0), resample([(0.0, 0.0), (0.0, -2.0)], 0.05)
    doors = DoorPath(np.array([[-9.0, -9.0]]), 0.025, Limits(hands=hands))
    doors.set_path(path, robot, bar)
    doors.result(robot, bar)
    assert (doors.things[0].depth(np.array([robot]), bar) < 0.0).any()
    back, ahead, aside = (np.array([(k * dx, k * dy, 0.0) for k in range(1, 8)]) for dx, dy in ((-0.02, 0.0), (0.02, 0.0), (0.0, 0.01)))
    if hands:
        assert doors.free_on(back) and not doors.free_on(ahead)
    else:
        assert not doors.free_on(aside) and doors.free_on(-aside)
    beside = np.vstack([bar, wall((-0.20, -0.33), (0.30, -0.33))])           # and something else, 2 cm beside the other arm, counts as ever
    doors.result(robot, beside)
    assert not doors.free_on(np.array([(-0.01, -0.01, 0.0)]))


@pytest.mark.parametrize("degrees, corner, behind, first", [(3.5, -0.335, False, True), (8.0, -0.325, False, True), (3.5, -0.37, False, False),
                                                            (0.0, -0.335, False, False), (-5.0, -0.335, False, False), (3.5, -0.335, True, False)])
def test_beside_a_post_it_turns_the_last_degrees_on_the_spot_if_the_bend_has_no_room(degrees, corner, behind, first):
    """It stood 3.5 degrees askew to its way, 4.2 cm from the post of the kitchen door. The bend onto it came to 2.9 cm, and the motion gate stayed shut
    for five minutes (home w1_4, whole software, 2026-12-30). Not if there is room for the bend, nor if there is none to turn."""

    robot, angle = (0.0, 0.0, 0.0), math.radians(degrees)
    post = np.vstack([wall((0.21, corner), (0.21, corner - 0.2)), wall((0.21, corner), (0.33, corner)), wall((-0.26, -0.275), (-0.23, -0.275))[:3 * behind]])
    path = np.arange(0.0, 1.0, 0.05)[:, None] * (math.cos(angle), math.sin(angle))
    doors = DoorPath(np.array([[-9.0, -9.0]]), 0.025, Limits(hands=True))
    doors.set_path(path, robot, post)
    doors.result(robot, post)
    assert doors.turns_first(path) is first


def test_its_way_back_is_the_one_that_the_controller_steers():
    straight = np.stack([np.linspace(0.0, -0.30, 16), np.zeros(16), np.zeros(16)], axis=1)
    way = backwards((0.0, 0.0, 0.0), straight)
    assert np.allclose(way[:, 1:], 0.0) and way[-1, 0] == pytest.approx(-0.32, abs=0.02) and np.diff(way[:, 0]).max() < 0.0
    askew = backwards((0.0, 0.0, math.radians(25.0)), straight)
    assert askew[-1, 2] == pytest.approx(0.0, abs=0.12) and np.diff(askew[:, 2]).min() > -0.041                    # it comes round, at 0.2 rad/s
    assert len(backwards((0.0, 0.0, 0.0), straight, 1.0)) == 6


@pytest.mark.parametrize("table, handle, askew, goes", [(False, False, 25.0, True), (True, False, 25.0, False), (True, False, 0.0, True), (False, True, 25.0, True)])
def test_in_a_doorway_it_does_not_go_back_against_a_table_that_only_the_l2_has_shown(table, handle, askew, goes):
    """Right of the door behind it a hall table stood 7 cm into the way. The robot had turned on the threshold, came round while it went back, and
    touched the corner of the top. The small LiDAR saw one thin leg there (home of an independent agent, whole software, 2026-12-29)."""

    door, robot = Door(2.05, 1.0, 0.0, 0.87), (1.93, 1.0, math.radians(askew))
    top = box(1.2, 1.80, 0.25, 0.685)
    posts = np.vstack([wall((2.0, y), (2.0, to)) for y, to in ((1.435, 3.0), (0.565, -1.0))] + [wall((2.0, y), (2.1, y)) for y in (1.435, 0.565)])
    doors = in_front_of(posts, resample([robot[:2], (3.5, 1.0)], 0.05), robot)
    doors.edges = np.empty((0, 2))
    doors.before = top if table else np.empty((0, 2))
    if handle:                                                  # that is what the rule for the door measures, to the centimetre
        doors.before = box(1.80, 1.90, 0.60, 0.675)
        doors._handles_near = lambda *what, all_=True: doors.before
    doors.result(robot, posts)
    spot = Spot((2.05, 1.0), door, (robot[0] - door.x, 0.0, robot[2]), fresh=True)
    way = np.stack([np.linspace(robot[0], robot[0] - 0.30, 16), np.full(16, 1.0), np.zeros(16)], axis=1)
    assert spot.in_a_door and WayBack()._free(way, spot, doors.free_on) is goes


# Thresholds

def behind_a_wide_door(robot, path, more=np.empty((0, 2)), felt=None):
    """A door of 87 cm in a wall 10 cm deep that the robot has measured, and where it stands now: (the path that it is told, DoorPath).

    felt: what its drive wheels have climbed, (x, y, where the robot looked), None: nothing tells it."""

    scan = np.vstack([wall((2.0, y), (2.0, to)) for y, to in ((1.435, 3.0), (0.565, -1.0))] + [wall((2.0, y), (2.1, y)) for y in (1.435, 0.565)])
    doors = DoorPath(np.vstack([wall((2.05, 1.45), (2.05, 3.0), 0.05), wall((2.05, 0.55), (2.05, -1.0), 0.05)]), 0.025)
    doors.set_path(resample([(0.5, 1.0), (3.5, 1.0)], 0.05))
    for x in np.arange(0.9, robot[0], 0.1):
        doors.look((x, 1.0, 0.0), scan)
        doors.result((x, 1.0, 0.0), scan)
    doors.feels = felt is not None
    doors.set_path(resample([robot[:2], *path], 0.05), robot, np.vstack([scan, more]))
    doors.look(robot, np.vstack([scan, more]))
    doors.feel(robot, felt or [])
    return doors.result(robot, np.vstack([scan, more])), doors


def test_with_its_casters_at_a_threshold_it_goes_on_before_it_turns():
    """In a door of 87 cm it turned on the spot for a new path. A caster stood at the threshold, 5 mm high, and jammed: the wheels spun."""

    left = [(2.4, 2.0), (2.4, 2.8)]
    for x, straight in ((2.21, True), (2.30, True), (2.36, True), (2.45, False)):
        path, doors = behind_a_wide_door((x, 1.0, 0.0), left)
        turned = abs(DoorPath._asks_to_turn(path, (x, 1.0, 0.0)))
        assert (turned < 0.02) is straight and (turned > 0.3) is not straight, x
        if straight:
            assert doors.inside and doors.precise and path[-1, 0] > 2.40                       # with the controller that only drives curves
    path, _ = behind_a_wide_door((2.21, 1.0, 0.0), left, wall((2.40, 0.5), (2.40, 1.5)))
    assert np.abs(path[:, 0] - 2.21).max() < 0.2 or path[:, 1].max() > 1.5                      # somebody stands ahead
    path, _ = behind_a_wide_door((2.25, 1.0, 0.0), [(3.5, 1.05)])
    assert path[-1, 0] > 3.4                                                                    # the way leads on anyway
    # A curve of 13 degrees jammed them as well, three times in a row (home w6_3, whole software, 2026-12-30). But only where there is a threshold.
    for x, straight in ((2.28, True), (2.40, False)):
        path, _ = behind_a_wide_door((x, 1.0, 0.0), [(3.3, 1.24)], felt=[(2.05, 1.2, 0.0)])
        assert (abs(DoorPath._asks_to_turn(path, (x, 1.0, 0.0))) < 0.02) is straight, x


def test_its_drive_wheels_have_told_where_the_threshold_is():
    """24 cm before the casters get there. Where there is none it need not wait, and behind its front edge it may turn as well (homemy_state_estimation,
    floor_edge_core)."""

    left, front = [(2.4, 2.0), (2.4, 2.8)], [(2.0, 0.8, 0.0), (2.0, 1.2, 0.0)]
    felt_there = [(2.0, 1.2, math.pi)], [(1.6, 1.2, 0.0)]     # when it came the other way, and in the room before
    for x, felt, straight in ((2.28, [], False), (2.28, front, True), (2.34, front, False), (2.28, felt_there[0], False), (2.28, felt_there[1], False)):
        path, _ = behind_a_wide_door((x, 1.0, 0.0), left, felt=felt)
        turned = abs(DoorPath._asks_to_turn(path, (x, 1.0, 0.0)))
        assert (turned < 0.02) is straight and (turned > 0.3) is not straight, (x, felt)
    for x, square in ((2.05, True), (2.20, True), (2.36, False)):           # at once, as soon as the first wheel is up
        robot = (x, 1.0, math.radians(20.0))
        _, doors = behind_a_wide_door(robot, [(3.2, 1.0 + math.tan(robot[2]) * (3.2 - x))], felt=front[1:])
        assert doors.over is square, x


def test_it_keeps_in_mind_with_the_door_what_it_has_felt_there():
    here, before, on_the_way_back = (2.21, 1.0, 0.0), (1.0, 1.0, 0.0), (3.0, 1.0, math.pi)
    _, doors = behind_a_wide_door(here, [(3.5, 1.0)], felt=[(2.02, 1.2, 0.0)])
    doors.feel(here, [(2.09, 0.8, 0.0)])                                    # the casters jam at it, and the wheels have run ahead
    [sill] = doors._sills(before)
    assert sill.felt and sill.x == pytest.approx(2.02, abs=0.015)
    [sill] = doors._sills(on_the_way_back)
    assert not sill.felt and sill.x == pytest.approx(2.10, abs=0.015)       # from that side it does not know, so the face of the wall may be one
    _, doors = behind_a_wide_door((2.30, 1.0, 0.0), [(3.5, 1.0)], felt=[])
    assert doors._sills(before) == () and len(doors._sills(on_the_way_back)) == 1       # through it, and there was nothing
    _, doors = behind_a_wide_door((2.30, 1.0, 0.0), [(3.5, 1.0)])
    assert doors._sills(before) == () and doors.sills == []                 # nothing feels it: the older rules


def console_and_leaf(open_to=62.0):
    """The bedroom door of home w6_3: 90 cm wide in a wall 15 cm deep, its leaf open to 62 degrees, and a console in front of its right side."""

    out = np.array([math.cos(math.radians(90.0 - open_to)), math.sin(math.radians(90.0 - open_to))])
    leaf = np.vstack([wall((0.15, 0.45) + side * 0.02 * out[::-1], np.array((0.15, 0.45)) + 0.86 * out * (1, -1) + side * 0.02 * out[::-1]) for side in (1, -1)])
    return np.vstack([wall((x, side * 0.45), (x, side * 1.2)) for x in (0.0, 0.15) for side in (1, -1)]
                     + [wall((0.0, side * 0.45), (0.15, side * 0.45)) for side in (1, -1)] + [leaf, box(-0.90, -0.10, -0.64, -0.36)])


def test_a_threshold_that_it_has_felt_it_crosses_square_with_two_turns_more():
    """Between the console and the half-open leaf the shortest way led over it 24 degrees askew. The casters jammed there in every drive, again and again,
    until the order ended. A square way was there, with 4.8 cm to spare (home w6_3, whole software, 2026-12-30)."""

    points, robot, path = console_and_leaf(), (-1.20, 0.02, 0.0), resample([(-1.20, 0.02), (0.15, -0.09), (0.95, -0.42), (1.9, -0.9)], 0.05)
    felt, askew = Sill(0.0, 0.0, 0.0, 0.0, 0.90, True), way_through(robot, path, points).way
    assert math.degrees(meets_askew(askew, felt)) > 15.0
    way = way_through(robot, path, points, sills=(felt,)).way
    assert least_room(way, points) > TIGHT - 0.001 and meets_askew(way, felt) < NEARLY_SQUARE and turned(way) > turned(askew) + math.radians(20.0)
    # From close in front of it only a slant leads over it, and after that the leaf is in its way. From a little further back it goes square again.
    near = (0.05, 0.04, math.radians(-14.0))
    assert way_through(near, path, points, sills=(felt,)).way is None
    came = np.array([(0.05 - k * 0.03, 0.04 + k * 0.004, math.radians(-14.0 + min(k, 14))) for k in range(1, 28)])
    again = way_through(near, path, points, sills=(felt,), behind=came)
    assert again.back > 0.10 and meets_askew(again.way, felt) < NEARLY_SQUARE


@pytest.mark.parametrize("slant", [20.0, -12.0])
def test_with_its_casters_at_a_threshold_it_comes_square(slant):
    """At any slant the threshold turns it square to the door, and its wheels do not notice. The controller steered against that, and it jammed for 5 s
    (home w6_3, whole software, 2026-12-30). Steered along with it nothing happens."""

    robot, felt = (2.21, 1.0 - 0.03 * math.copysign(1.0, slant), math.radians(slant)), [(2.03, 1.0 + math.copysign(0.2, slant), math.radians(slant))]
    path, doors = behind_a_wide_door(robot, [(3.2, robot[1] + math.tan(robot[2]) * 1.0)], felt=felt)
    end = path[-1] - np.array(robot[:2])
    assert doors.over and doors.precise and doors.over_for > 0.05
    assert abs(math.atan2(end[1], end[0])) < 0.02 and 0.30 < math.hypot(*end) < 0.36                    # towards a point in the direction of the door
    all_round = np.array([(math.cos(a) * 0.37 + robot[0] - 0.05, math.sin(a) * 0.37 + robot[1]) for a in np.arange(0.0, 6.3, 0.05)])
    doors.things = Things(all_round), robot
    assert doors._comes_square(robot, robot[2], 0.10) is None                                           # there is no room for that
    for x, slant_there, there in ((1.95, slant, []), (2.50, slant, felt), (2.21, 2.0, felt), (2.21, slant, [])):       # not yet, not any more, hardly
        _, doors = behind_a_wide_door((x, robot[1], math.radians(slant_there)), [(3.2, robot[1])], felt=there)          # askew, and no threshold
        assert not doors.over, (x, slant_there)


def dead_end(ahead=1.0):
    """A hall 0.69 m wide, closed behind the robot, and a room at its other end: the robot stands in it at 0, 0 and looks along it."""

    return np.vstack([wall((-0.5, 0.345), (ahead, 0.345)), wall((-0.5, -0.345), (ahead, -0.345)), wall((-0.5, -0.345), (-0.5, 0.345)), wall((ahead, 0.345), (ahead, 1.2)),
                      wall((ahead, -0.345), (ahead, -1.2)), wall((ahead, 1.2), (ahead + 2.0, 1.2)), wall((ahead, -1.2), (ahead + 2.0, -1.2)),
                      wall((ahead + 2.0, -1.2), (ahead + 2.0, 1.2))])


@pytest.mark.parametrize("ahead", [0.6, 1.8])
def test_out_of_a_place_where_it_cannot_turn_it_goes_to_the_next_one_where_it_can(ahead):
    """From 32 of 36 places where robots stood for good in homes of independent agents such a way led out (2026-12-30)."""

    points = dead_end(ahead)
    assert way_through((0.0, 0.0, 0.0), resample([(0.0, 0.0), (-3.0, 0.0)], 0.05), points).way is None            # it is sent back, and cannot turn
    out = to_an_open_place((0.0, 0.0, 0.0), points)
    assert out.keeps == TIGHT and out.way[0] == pytest.approx((0.0, 0.0, 0.0), abs=0.01) and least_room(out.way, points) > 0.027
    x, y, _ = out.way[-1]
    assert ahead + 0.2 < x < ahead + 0.7 and turned(out.way) < math.radians(20.0)
    there = np.column_stack([np.full(60, x), np.full(60, y), np.linspace(0.0, 2.0 * math.pi, 60)])
    assert Things(points).parts(there).min() > 0.04                                 # there it can turn all the way round
    assert len(to_an_open_place((x, y, 0.0), points).way) == 1                      # and from there it need not go anywhere


def test_out_of_there_it_goes_only_where_the_map_shows_floor_and_not_at_all_if_nothing_leads_out():
    points = dead_end(0.6)
    assert to_an_open_place((0.0, 0.0, 0.0), points, on_the_floor=lambda places: places[:, 0] < 0.5).way is None
    assert to_an_open_place((0.0, 0.0, 0.0), np.vstack([points, wall((0.5, -0.3), (0.5, 0.3))])).way is None


def test_on_its_way_out_it_stays_until_it_is_there_and_then_asks_for_a_way_from_there():
    points, back = dead_end(0.8), resample([(0.0, 0.0), (-3.0, 0.0)], 0.05)
    doors = DoorPath(np.empty((0, 2)), 0.015)
    doors.set_path(back)
    robot = (0.0, 0.0, 0.0)
    doors.result(robot, points)
    assert doors.wedged and doors.way is None
    out = doors.way_out_of_here(robot)
    told, seen = doors.leave_here(out, robot), []
    assert doors.way is out.way and not doors.wedged and told[-1, 0] > 0.3 and np.abs(told[:, 1]).max() < 0.05
    for at in range(1, len(out.way)):
        robot = tuple(out.way[at])
        told = doors.result(robot, points)
        seen.append(doors.way is out.way)
        if not seen[-1]:
            break
        assert not doors.outside
    assert all(seen[:-1]) and math.dist(robot[:2], out.way[-1, :2]) < 0.09
    assert doors.outside and doors.plan_anew(robot, points, 100.0) and not doors.outside
    doors.left_from *= 2
    assert doors.way_out_of_here((0.1, 0.0, 0.0), points) is None and doors.way_out_of_here((0.7, 0.0, 0.0), points) is not None        # twice, not for ever


def test_beside_a_handle_it_goes_straight_on_until_the_l2_lets_it_steer():
    """Its way began with a bend of 4 degrees, only because the search rounds. The L2 did not let it steer there, and it stood for two minutes
    (home w5_4, whole software, 2026-12-30)."""

    robot, bends = (0.0, 0.0, 0.0), resample([(0.0, 0.0), (0.15, 0.012), (1.0, 0.03)], 0.05)
    handle, far = wall((-0.12, -0.34), (-0.05, -0.34)), wall((-1.0, 1.5), (3.0, 1.5))
    doors = DoorPath(np.empty((0, 2)), 0.015)

    def told(alone, more=np.empty((0, 2))):
        doors.alone, doors.things = alone, (Things(np.vstack([alone, more, far]), False), robot)
        return doors._straight_on(bends, robot)

    assert told(np.empty((0, 2))) is bends and told(wall((-0.12, -0.45), (-0.05, -0.45))) is bends             # room enough to steer
    path = told(handle)
    straight = path[np.abs(path[:, 1]) < 1e-9]
    assert 0.05 <= straight[-1, 0] <= 0.20 and doors._may_turn((straight[-1, 0], 0.0, 0.0), 0.08)
    assert path[-1] == pytest.approx(bends[-1]) and (np.diff(path[:, 0]) > 0.0).all()
    assert told(handle, wall((0.13, -0.1), (0.13, 0.1))) is bends                                              # straight on something stands
    assert told(wall((-0.12, -0.34), (0.60, -0.34))) is bends                                                  # there it nowhere may


@pytest.mark.parametrize("somebody", [False, True])
def test_told_to_turn_and_held_it_begins_its_next_way_otherwise(somebody):
    """Beside a chest it was to turn by 7 degrees, and the L2 did not let it. For 90 seconds it got the same answer (home w5_4, 2026-12-30)."""

    robot, points = (0.0, 0.0, 0.0), np.vstack([wall((-2.0, -1.5), (3.0, -1.5)), wall((-2.0, 2.5), (3.0, 2.5))])
    if somebody:
        points = np.vstack([points, wall((0.22, -0.2), (0.22, 0.2))])                   # right in front of it
    doors = DoorPath(np.empty((0, 2)), 0.015)
    doors.set_path(resample([(0.0, 0.0), (0.3, 1.5)], 0.05))                            # to the left
    side = lambda path: math.degrees(math.atan2(*(path[min(3, len(path) - 1)] - robot[:2])[::-1]))          # noqa: E731
    told = [side(doors.result(robot, points)) for _ in range(8)]
    assert all(at > 30.0 for at in told[:4])
    if somebody:
        assert not doors.held and all(at > 30.0 for at in told)                         # perhaps they go away
        return
    assert [held[3][0] for held in doors.held] == [1] and all(at < 5.0 for at in told[5:]), told
    doors.waits_for_data, doors.held, doors.told_for, doors.way = True, [], 0, None
    assert [doors.result(robot, points) is not None for _ in range(8)] and not doors.held               # then nothing stands in its way


def test_where_it_did_not_get_round_the_search_begins_otherwise():
    points, back = np.vstack([wall((-2.0, -1.5), (3.0, -1.5)), wall((-2.0, 1.5), (3.0, 1.5))]), resample([(0.0, 0.0), (0.0, 1.2)], 0.05)
    assert way_through((0.0, 0.0, 0.0), back, points).fits
    ways = {held: way_through((0.0, 0.0, 0.0), back, points, wedged=True, held=tuple((side, 0.03) for side in held)).way for held in ((), (1,), (1, -1))}
    first = {held: next((n for n, d in zip(way[1:], np.diff(np.unwrap(way[:, 2]))) if abs(d) > 0.01), way[-1]) for held, way in ways.items()}
    assert first[()][2] > 0.0 and math.hypot(*first[()][:2]) < 0.02                     # to the left on the spot
    assert first[(1,)][2] < 0.0 or math.hypot(*first[(1,)][:2]) > 0.02
    assert math.hypot(*first[(1, -1)][:2]) > 0.02                                       # to neither side: first a little straight on


@pytest.mark.parametrize("aside, askew", [(0.005, 3.0), (-0.005, -3.0), (0.004, 0.0)])
def test_in_a_hall_its_way_begins_so_gently_that_the_motion_gate_lets_it_go(aside, askew):
    """With 4.9 cm on each side the first bend, only from rounding, made 0.09 rad/s, and the gate held it for 13 to 50 s (home w1_4, 2026-12-30)."""

    hall = np.vstack([wall((-1.5, 0.359), (3.0, 0.359)), wall((-1.5, -0.359), (3.0, -0.359))])
    doors, robot = DoorPath(np.empty((0, 2)), 0.015), (0.0, 0.0, 0.0)
    doors.things, turn = (Things(hall, False), robot), math.radians(askew)
    way = np.array([(0.0, aside, turn)])                                                # where its way has it, a little beside where it is
    path = resample([(0.0, aside), (0.10, aside + 0.10 * math.tan(turn)), (0.4, 0.0), (2.0, 0.0)], 0.05)
    seen = lambda told: 100 * doors.things[0].parts(door_path.driven(told, robot, 0.05, as_it_begins=True)).min()                     # noqa: E731
    told = doors._gently(path, robot, way[0], None)
    assert seen(told) >= min(seen(path), 100 * door_path.LETS_PASS) - 0.05 and seen(told) >= 3.4, (seen(path), seen(told))
    assert np.allclose(told[-1], path[-1])


def test_in_a_hall_its_own_way_moves_over_to_the_middle_gently():
    """2 cm beside the middle of a hall it was led there within 10 cm. That bend was too sharp for the motion gate (home w1_4, 2026-12-30)."""

    robot, hall = (0.0, 0.0, 0.0), np.vstack([wall((-1.5, 0.379), (0.8, 0.379)), wall((-1.5, -0.339), (0.8, -0.339))])             # its middle 2 cm to the left
    ahead = way_through(robot, resample([(0.0, 0.0), (2.0, 0.02)], 0.05), hall, wanted=0.05)
    assert ahead.way is not None
    told, things = resample(ahead.way[:, :2], 0.05), Things(hall)
    seen = things.parts(door_path.driven(told, robot, 0.05, as_it_begins=True)).min()
    assert seen > things.parts(np.array([robot])).min() - 0.006
    there = ahead.way[(ahead.way[:, 0] > 0.50) & (ahead.way[:, 0] < 0.70)]
    assert len(there) and np.abs(there[:, 1] - 0.02).max() < 0.013                       # it moves over by 8 mm at most


def test_where_its_wheels_spun_in_a_turn_it_first_rolls_straight_on():
    """Its casters stood at the edge of a coconut mat: on the spot they catch there, straight on they roll over it (home w1_4, 2026-12-30)."""

    robot, points = (0.0, 0.0, 0.0), np.vstack([wall((-2.0, -1.5), (3.0, -1.5)), wall((-2.0, 1.5), (3.0, 1.5))])
    doors = DoorPath(np.empty((0, 2)), 0.015)
    doors.set_path(resample([(0.0, 0.0), (-2.0, 0.3)], 0.05))                           # to behind it, over its left side
    turns = lambda told: math.degrees(math.atan2(*(told[3] - robot[:2])[::-1]))                              # noqa: E731
    assert turns(doors.result(robot, points)) > 60.0 and doors.told_to == 1
    for _ in range(2):
        doors.turned_there = True                                                       # it has turned there, once more
        assert doors.tries_otherwise(robot)
        told = doors.result(robot, points)
        assert abs(turns(told)) < 3.0 and told[:, 0].max() > 0.10
    doors.turned_there = True
    assert not doors.tries_otherwise(robot)                                             # twice, then a person has to help
    assert doors.tries_otherwise((0.6, 0.0, 0.0))                                       # somewhere else
    doors.turned_there = False
    assert not doors.tries_otherwise((1.2, 0.0, 0.0))                                   # it did not turn
