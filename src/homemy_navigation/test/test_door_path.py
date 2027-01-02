"""Doors: found on the saved map, measured by the LiDAR, driven straight through the middle."""

import math
from dataclasses import replace

import numpy as np
import pytest

from homemy_navigation.door_path import (EYE, Door, DoorPath, Jut, Lane, Limits, Margin, Passage, Spot, WayBack, carried, clearance, doors_on, doubles_back, follow,
                                         join, jut_points, juts, measure, not_reached, on_the_floor, resample, seen_by_the_l2_alone, sides, slipped,
                                         straighten, to_the_side, turns_there, where_handles_are)
from homemy_navigation.true_shape import Ahead
from homemy_navigation.way_off import UP_THERE, Room, towards

HALF_CELL = 0.025
WALL_X, NEXT_X = 2.0, 3.9               # two walls across the way, 1.9 m apart
RNG = np.random.default_rng(4)


@pytest.fixture(autouse=True)
def the_same_numbers_whatever_ran_before(monkeypatch):
    monkeypatch.setitem(globals(), "RNG", np.random.default_rng(4))


def wall(x, door_y=None, width=0.80, y0=-1.5, y1=3.5, step=0.05, thickness=0.10):
    """Points of a wall along y at x, with a door around door_y."""

    ys = np.arange(y0, y1, step)
    if door_y is not None:                              # the centres of the first cells lie half a cell behind the edge
        ys = np.r_[np.arange(door_y - width / 2 - HALF_CELL, y0, -step), np.arange(door_y + width / 2 + HALF_CELL, y1, step)]
    return np.array([(x + dx, y) for y in ys for dx in np.arange(-thickness / 2, thickness / 2 + 1e-9, step)])


def scan_of(x, door_y, width=0.80, noise=0.006, shift=(0.0, 0.0), turn=0.0, seen_from=-1.0):
    """What the LiDAR sees of the same wall: the near face and the inner sides of the posts, finely and with noise."""

    face = np.array([(x + seen_from * 0.05, y) for y in np.arange(-0.5, 2.6, 0.008) if abs(y - door_y) > width / 2])
    posts = np.array([(x + dx, door_y + side * width / 2) for side in (1, -1) for dx in np.arange(-0.05, 0.051, 0.008)])
    p = np.vstack([face, posts]) + RNG.normal(0.0, noise, (len(face) + len(posts), 2))
    c, s = math.cos(turn), math.sin(turn)
    q = p - (x, door_y)
    return np.stack([x + c * q[:, 0] - s * q[:, 1] + shift[0], door_y + s * q[:, 0] + c * q[:, 1] + shift[1]], axis=1)


def slanted(x0=0.0, y0=0.2, x1=5.5, y1=1.9):
    """A planner's path: meets the door at y = 1 slightly beside the middle and at an angle."""

    return resample([(x0, y0), (WALL_X, 0.95), (x1, y1)], 0.05)


def test_finds_the_door_its_middle_and_its_axis():
    [door] = doors_on(slanted(), wall(WALL_X, 1.0), HALF_CELL)
    assert door.x == pytest.approx(WALL_X, abs=0.06) and door.y == pytest.approx(1.0, abs=0.02)
    assert abs(math.degrees(door.yaw)) < 2.0 and door.width == pytest.approx(0.80, abs=0.02)
    [back] = doors_on(slanted()[::-1], wall(WALL_X, 1.0), HALF_CELL)
    assert abs(abs(math.degrees(back.yaw)) - 180.0) < 2.0              # yaw is the direction of travel


@pytest.mark.parametrize("walls", [
    np.zeros((0, 2)),                                                   # nothing around
    wall(WALL_X, 1.0, width=1.60),                                      # a wide passage
    np.vstack([wall(3.0)[:, ::-1] * (1, 0.0) + (0, 0.5), wall(3.0)[:, ::-1] * (1, 0.0) + (0, 1.4)]),    # a corridor along the way
])
def test_open_floor_wide_passages_and_corridors_are_no_doors(walls):
    path = resample([(0.0, 0.95), (3.0, 0.95)], 0.05)
    assert doors_on(path, walls, HALF_CELL) == []


@pytest.mark.parametrize("aside, gap, doors", [(0.22, 0.95, 1), (0.03, 0.95, 2), (0.22, 0.80, 2)])
def test_a_wide_gap_right_in_front_of_a_door_and_not_in_line_with_it_is_no_door(aside, gap, doors):
    """Straight out of a gap between furniture led 22 cm beside the door behind it. The robot turned to and fro there
    (calculated drives, 2026-12-24). A gap that may be a narrow door stays one, and so does one in line with the next."""

    for way in (1, -1):
        middle = np.array([(-1.0, 1.0 + aside), (WALL_X - 1.0, 1.0 + aside), (WALL_X - 0.5, 1.0), (4.0, 1.0)])[::way]
        walls = np.vstack([wall(WALL_X, 1.0, width=0.65), wall(WALL_X - 1.0, 1.0 + aside, width=gap)])
        found = doors_on(resample(middle, 0.05), walls, HALF_CELL)
        assert len(found) == doors and any(d.width < 0.70 for d in found)


def test_a_door_beside_the_way_is_not_touched():
    along_the_wall = resample([(1.4, -1.0), (1.4, 3.0)], 0.05)
    assert doors_on(along_the_wall, wall(WALL_X, 1.0), HALF_CELL) == []


def test_the_lidar_corrects_the_map():
    [door] = doors_on(slanted(), wall(WALL_X, 1.0), HALF_CELL)
    seen = measure(door, scan_of(WALL_X, 1.0, shift=(0.02, -0.05), turn=math.radians(2.0)))
    assert seen.measured
    assert seen.local([(WALL_X + 0.02, 0.95)])[0, 1] == pytest.approx(0.0, abs=0.012)
    assert math.degrees(seen.yaw) == pytest.approx(2.0, abs=1.0)


@pytest.mark.parametrize("scan", [
    np.zeros((0, 2)),
    scan_of(WALL_X, 1.0, shift=(0.0, 0.25)),                            # another opening, not this door
    scan_of(WALL_X, 1.0, width=0.62),                                   # half closed: not what the map knows
    np.array([p for p in scan_of(WALL_X, 1.0) if p[1] > 1.0]),          # only one side
])
def test_an_unbelievable_measurement_is_no_measurement(scan):
    [door] = doors_on(slanted(), wall(WALL_X, 1.0), HALF_CELL)
    assert measure(door, scan) is None


def test_a_door_that_the_map_draws_far_too_narrow_is_believed_from_right_in_front_of_it():
    """Crossed at an angle, a door seemed 14 cm narrower on the map than it was. It was never measured, and the robot waited there
    for ever (calculated drive, 2026-12-24)."""

    walls, scan = wall(WALL_X, 1.0, width=0.66), scan_of(WALL_X, 1.0, width=0.80)
    [door] = doors_on(resample([(0.0, 1.0), (4.0, 1.0)], 0.05), walls, HALF_CELL)
    assert measure(door, scan) is None and measure(door, scan, straight=True).width == pytest.approx(0.79, abs=0.02)
    assert measure(door, scan_of(WALL_X, 1.0, width=0.50), straight=True) is None                    # half closed is something else
    for start, known in (((0.9, 1.0), True), ((1.4, -0.1), False)):     # from the side an edge may be hidden
        doors = DoorPath(walls, HALF_CELL)
        doors.set_path(resample([(0.0, 1.0), (4.0, 1.0)], 0.05))
        doors.look(start, scan)
        assert (doors.passages[0].seen is not None) is known


def between(path, door, reach=0.30):
    q = door.local(path)
    return q[np.abs(q[:, 0]) <= reach]


def test_the_path_runs_straight_through_the_measured_middle():
    doors = DoorPath(wall(WALL_X, 1.0), HALF_CELL)
    planned, scan = slanted(), scan_of(WALL_X, 1.0, shift=(0.0, 0.04))
    doors.set_path(planned)
    doors.look((0.8, 0.5), scan)
    path = doors.result((0.8, 0.5), scan)
    truth = Door(WALL_X, 1.04, 0.0, 0.80)
    assert np.abs(between(path, truth)[:, 1]).max() < 0.012
    assert np.abs(between(planned, truth)[:, 1]).max() > 0.08
    assert np.allclose(path[0], planned[0]) and np.allclose(path[-1], planned[-1])
    assert np.hypot(*np.diff(path, axis=0).T).max() < 0.12               # no gap for the controller
    assert clearance(path, scan) > 0.37


def test_two_doors_one_after_the_other_both_keep_their_straight_piece():
    walls = np.vstack([wall(WALL_X, 1.0), wall(NEXT_X, 1.6)])
    scan = np.vstack([scan_of(WALL_X, 1.0), scan_of(NEXT_X, 1.6)])
    planned = resample([(0.0, 0.2), (WALL_X, 0.95), (NEXT_X, 1.55), (5.5, 1.9)], 0.05)
    doors = DoorPath(walls, HALF_CELL)
    doors.set_path(planned)
    assert len(doors.passages) == 2
    doors.look((1.2, 0.7), scan)
    path = doors.result((1.2, 0.7), scan)
    for x, y in ((WALL_X, 1.0), (NEXT_X, 1.6)):
        assert np.abs(between(path, Door(x, y, 0.0, 0.8))[:, 1]).max() < 0.02, x


def test_something_in_the_door_leaves_the_planners_path():
    scan = np.vstack([scan_of(WALL_X, 1.0), [(WALL_X, 1.0), (WALL_X, 1.02)]])
    doors = DoorPath(wall(WALL_X, 1.0), HALF_CELL)
    doors.set_path(slanted())
    doors.look((0.8, 0.5), scan)
    assert doors.result((0.8, 0.5), scan) is doors.path
    assert straighten(slanted(), Door(WALL_X, 1.0, 0.0, 0.8), scan) is None


def test_without_doors_the_path_is_the_planners_point_for_point():
    doors = DoorPath(np.zeros((0, 2)), HALF_CELL)
    planned = slanted()
    doors.set_path(planned)
    doors.look((0.0, 0.2), np.zeros((0, 2)))
    assert doors.result((0.0, 0.2), np.zeros((0, 2))) is doors.path and np.array_equal(doors.path, planned)


def test_between_the_posts_a_lost_scan_changes_nothing_and_behind_the_door_the_path_does_not_jump():
    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(slanted())
    doors.look((1.5, 1.0), scan)
    straight = doors.result((1.5, 1.0), scan)
    crowd = np.vstack([scan, [(WALL_X, 1.1), (WALL_X, 1.12)]])          # someone steps into the door
    doors.look((WALL_X, 1.0), crowd)
    assert doors.result((WALL_X, 1.0), crowd) is straight               # the motion gate stops, the path does not jump
    behind = (WALL_X + Limits().after + 0.1, 1.2)
    doors.look(behind, scan)
    assert doors.passages[0].passed and doors.result(behind, scan) is straight


def test_the_path_only_changes_for_a_reason():
    doors = DoorPath(wall(WALL_X, 1.0), HALF_CELL)
    doors.set_path(slanted())
    for _ in range(4):                                                  # until the measurement has settled
        doors.look((0.8, 0.5), scan_of(WALL_X, 1.0))
    first = doors.result((0.8, 0.5), scan_of(WALL_X, 1.0))
    for x in np.arange(0.8, 1.6, 0.1):
        scan = scan_of(WALL_X, 1.0)
        doors.look((x, 0.6), scan)
        assert doors.result((x, 0.6), scan) is first, x
    moved = scan_of(WALL_X, 1.0, shift=(0.0, 0.03))                      # the position was corrected
    doors.look((1.6, 0.9), moved)
    second = doors.result((1.6, 0.9), moved)
    assert second is not first and np.abs(between(second, Door(WALL_X, 1.03, 0.0, 0.8))[:, 1]).max() < 0.012


def test_something_beside_the_door_moves_the_way_to_it():
    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(slanted())
    doors.look((0.2, 0.3), scan)
    first = doors.result((0.2, 0.3), scan)
    box = first[int(np.abs(first[:, 0] - 0.9).argmin())] + (0.0, 0.25)  # a box where the arms would pass
    crowd = np.vstack([scan, box + RNG.normal(0.0, 0.01, (12, 2))])
    second = doors.result((0.2, 0.3), crowd)
    assert second is not first


def test_a_hidden_edge_does_not_widen_a_door_that_was_seen_whole():
    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(slanted())
    doors.look((1.0, 0.6), scan)
    whole = doors.passages[0].seen
    hidden = scan[~((scan[:, 1] > 1.3) & (scan[:, 1] < 1.48))]           # a blind sector covers the left edge
    doors.look((1.1, 0.7), hidden)
    assert doors.passages[0].seen == whole


@pytest.mark.parametrize("x, at_once", [(1.0, False), (WALL_X - 0.25, True)])
def test_one_view_alone_makes_a_door_no_narrower_unless_the_robot_is_right_in_front_of_it(x, at_once):
    """From 1 m beside it a door of 69 cm was 62 wide for one single view. Everything wider after that did not count, as if an edge were hidden, so the door
    was too narrow for the rest of the drive (calculated drive, home 92, 2027-01-01)."""

    scan, narrower = scan_of(WALL_X, 1.0, width=NARROW, noise=0.002), scan_of(WALL_X, 1.0, width=0.62, noise=0.002)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(resample([(0.0, 1.0), (WALL_X, 1.0), (3.6, 1.0)], 0.05))
    for _ in range(3):
        doors.look((x, 1.0), scan)
    [p] = doors.passages
    wide = p.seen.width
    doors.look((x, 1.0), narrower)
    assert bool(p.seen.width < 0.635) == at_once
    if not at_once:
        doors.look((x, 1.0), scan)                                      # and that was all
        assert p.seen.width == pytest.approx(wide, abs=0.008) and not p.doubted
        for _ in range(2):
            doors.look((x, 1.0), narrower)                              # twice in a row: then something did hide an edge before
        assert p.seen.width < 0.635


def test_a_door_that_seemed_too_narrow_from_beside_it_counts_as_it_is_seen_from_in_front():
    scan, narrower = scan_of(WALL_X, 1.0, width=NARROW, noise=0.002), scan_of(WALL_X, 1.0, width=0.62, noise=0.002)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(resample([(0.0, 1.0), (WALL_X, 1.0), (3.6, 1.0)], 0.05))
    doors.look((1.0, 1.9), narrower)                                    # the first view of all
    [p] = doors.passages
    assert p.seen.width < 0.635
    for _ in range(5):
        doors.look((1.0, 1.8), scan)                                    # still from beside it: perhaps an edge is hidden now
    assert p.seen.width < 0.635
    for _ in range(3):
        doors.look((1.2, 1.1), scan)
    assert p.seen.width == pytest.approx(NARROW, abs=0.012)


def test_a_new_plan_through_the_same_door_keeps_the_measurement():
    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(slanted())
    doors.look((1.0, 0.6), scan)
    seen = doors.passages[0].seen
    doors.set_path(slanted(x0=1.0, y0=0.6))
    assert doors.passages[0].seen == seen


def test_on_the_same_path_once_more_the_doors_lie_ahead_again():
    """Driven back by hand and sent off again from the same place: the planner gives the same path, point for point."""

    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(slanted(), (0.0, 0.2))
    for robot in ((1.0, 0.6), (WALL_X + 0.8, 1.0)):
        doors.look(robot, scan)
        doors.result(robot, scan)
    assert doors.passages[0].passed and doors.at > 0
    doors.set_path(slanted(), (WALL_X + 1.2, 1.2))                       # still on its way
    assert doors.passages[0].passed and doors.at > 0
    doors.set_path(slanted(), (0.05, 0.25))
    [p] = doors.passages
    assert not p.passed and p.seen is not None and p.looked == 0 and doors.at == 0
    doors.look((0.6, 0.4), scan)
    assert np.abs(between(doors.result((0.6, 0.4), scan), Door(WALL_X, 1.0, 0.0, 0.80))[:, 1]).max() < 0.012


# --- narrow doors ------------------------------------------------------------------------------------------------

NARROW = 0.68


def narrow_door(width=NARROW, map_width=0.65):
    """A door that is a little narrower on the map than in reality, as slam_toolbox draws it."""

    return DoorPath(wall(WALL_X, 1.0, width=map_width), HALF_CELL), scan_of(WALL_X, 1.0, width=width, noise=0.004)


def ends(path, doors):
    return doors.passages[0].door.local(path[-1:])[0]


def test_a_narrow_door_is_only_entered_on_a_measured_line():
    doors, scan = narrow_door()
    doors.set_path(slanted())
    path = doors.result((1.0, 0.7), scan)                                # close, but not measured yet
    assert doors.waiting == "not measured" and doors.precise
    along, across = ends(path, doors)
    assert -0.85 < along < -0.34 and abs(across) < 0.03                  # on the axis, with room to turn
    doors.look((1.0, 0.7), scan)
    path = doors.result((1.0, 0.7), scan)
    assert doors.waiting == "" and doors.precise
    assert np.abs(between(path, Door(WALL_X, 1.0, 0.0, NARROW))[:, 1]).max() < 0.01


def test_less_room_beside_the_robot_is_enough_only_on_the_measured_line_of_a_narrow_door():
    doors, scan = narrow_door()
    doors.set_path(slanted())
    doors.result((1.0, 0.7, 0.0), scan)
    assert doors.side_margin((1.7, 1.0, 0.0)) is None                    # not measured yet
    doors.look((1.0, 0.7), scan)
    doors.result((1.0, 0.7, 0.0), scan)
    assert doors.side_margin((1.7, 1.0, 0.0)) == 0.005 and doors.side_margin((WALL_X + 0.1, 1.01, 0.05)) == 0.005
    for elsewhere in ((0.9, 1.0, 0.0), (1.7, 1.06, 0.0), (1.7, 1.0, 0.38), (WALL_X + 0.9, 1.0, 0.0)):
        assert doors.side_margin(elsewhere) is None, elsewhere           # far away, beside it, askew, behind it
    # Somebody may have pushed it there. It stood fast at 11 degrees, 1.6 cm beside the leaf, though it had only to turn straight.
    assert doors.side_margin((1.7, 1.02, math.radians(-15.0))) == 0.005
    doors.look((WALL_X + 0.8, 1.0), scan)
    assert doors.side_margin((1.7, 1.0, 0.0)) is None                    # passed

    for width, margin in ((0.72, 0.01), (0.80, None)):
        doors, scan = narrow_door(width, width - 0.03)
        doors.set_path(slanted())
        doors.look((1.0, 0.7), scan)
        doors.result((1.0, 0.7, 0.0), scan)
        assert doors.side_margin((1.7, 1.0, 0.0)) == margin, width


ONE_ROOM = [np.array([(-1.0, -1.5), (6.0, -1.5), (6.0, 3.5), (-1.0, 3.5)])]
TWO_ROOMS = [np.array([(-1.0, -1.5), (WALL_X - 0.05, -1.5), (WALL_X - 0.05, 3.5), (-1.0, 3.5)]),
             np.array([(WALL_X + 0.05, -1.5), (6.0, -1.5), (6.0, 3.5), (WALL_X + 0.05, 3.5)])]


@pytest.mark.parametrize("width, rooms, margin, leads_through", [
    (0.68, TWO_ROOMS, 0.005, True), (0.72, TWO_ROOMS, 0.01, True),
    (0.72, ONE_ROOM, None, True), (0.68, ONE_ROOM, None, False),        # 5 cm on each side are enough, 3 are not
])
def test_only_a_place_that_joins_two_rooms_is_a_door_where_less_than_3_cm_are_enough(width, rooms, margin, leads_through):
    """Between a pile of books and boxes in the middle of a room an arm had passed the books at 1 cm. The owner has allowed that for doors only
    (home w6_6, whole software, 2026-12-30)."""

    doors, scan = narrow_door(width, width - 0.03)
    doors.knows_rooms(rooms)
    doors.set_path(slanted())
    doors.look((1.0, 0.7), scan)
    doors.result((1.0, 0.7, 0.0), scan)
    [place] = doors.passages
    assert place.real is (rooms is TWO_ROOMS) and place.fitted is leads_through
    assert doors.side_margin((1.7, 1.0, 0.0)) == margin
    if leads_through:
        assert np.abs(between(doors.result((1.0, 0.7, 0.0), scan), Door(WALL_X, 1.0, 0.0, width))[:, 1]).max() < 0.02
    doors.knows_rooms(TWO_ROOMS)                                        # somebody draws them while it drives
    assert place.real


def test_outside_of_the_drawn_rooms_the_map_tells_a_door_from_a_gap_between_furniture():
    """A wall is thin, and it goes on beside the door. Piles of books are 55 cm deep, and free floor is on no more than one side of a cupboard."""

    from homemy_navigation.another_way import Floor

    low, cell = np.array([-1.5, -2.0]), 0.05
    xs, ys = (low[k] + (np.arange(100) + 0.5) * cell for k in (0, 1))
    x, y = np.meshgrid(xs, ys, indexing="ij")

    def told(*boxes, unknown=()):
        """is_a_door for the gap at x = 0 between y = -0.36 and 0.36"""

        inside = lambda box: (x > box[0]) & (x < box[1]) & (y > box[2]) & (y < box[3])                   # noqa: E731
        stands = np.any([inside(box) for box in boxes], axis=0)
        doors = DoorPath(np.stack([x[stands], y[stands]], axis=1), cell / 2)
        doors.floor = Floor(~stands & ~np.any([inside(box) for box in unknown] or [np.zeros_like(stands)], axis=0), tuple(low), cell)
        gap = Door(0.0, 0.0, 0.0, 0.72)
        assert doors.is_a_door(replace(gap, yaw=math.pi)) is doors.is_a_door(gap)
        return doors.is_a_door(gap)

    left, right = (0.0, 0.1, 0.36, 2.5), (0.0, 0.1, -2.0, -0.36)
    leaf = (0.0, 0.9, 0.36, 0.40)
    assert told(left, right) and told(left, right, leaf)
    cupboards = (-0.4, 0.0, 0.36, 1.1), (-0.4, 0.0, -1.1, -0.36)         # beside the door, one on each side: the wall goes on behind them
    assert told(left, right, *cupboards)
    books = (-0.55, 0.0, 0.36, 0.60), (-0.7, 0.0, 0.60, 2.5), (-0.5, 0.3, -2.0, -0.36)
    assert not told(*books)
    shelves = (-0.6, 0.6, 0.36, 0.41), (-0.6, 0.6, -0.41, -0.36)         # two cupboards, of which the LiDAR has seen only the fronts
    assert not told(*shelves, unknown=((-0.6, 0.6, 0.41, 0.90), (-0.6, 0.6, -0.90, -0.41)))


def test_who_waits_beside_a_wall_for_a_door_is_not_stuck_there():
    """It has room to go on and stands all the same, but not because the motion gate holds it: it must not go back (WayBack)."""

    doors, scan = narrow_door()
    seen = np.vstack([scan, [(x, 1.36) for x in np.arange(0.0, WALL_X, 0.01)]])             # 5 cm beside the arm
    doors.set_path(resample([(0.0, 1.0), (4.0, 1.0)], 0.05))
    end = doors.result((0.9, 1.0, 0.0), seen)[-1]
    assert doors.waiting == "not measured" and doors.creeps and doors.clear                 # not there yet
    doors.result((*end, 0.0), seen)
    assert doors.waiting == "not measured" and doors.creeps and not doors.clear


def test_a_wide_door_never_makes_the_robot_wait():
    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(slanted())
    doors.result((1.0, 0.7), scan)
    assert doors.waiting == "" and not doors.precise


def test_when_something_of_the_map_is_gone_it_goes_on_from_where_it_is():
    """Behind the robot lie the door that it came through and 3 m of its way, ahead a narrow place that is gone, then another door."""

    first, phantom, second = (wall(x, 1.0, width=0.65) for x in (1.0, 5.0, 7.0))
    doors, way = DoorPath(np.vstack([first, phantom, second]), HALF_CELL), resample([(0.0, 1.0), (9.0, 1.0)], 0.05)
    there = np.vstack([scan_of(1.0, 1.0, width=0.68), scan_of(7.0, 1.0, width=0.68)])
    doors.set_path(way, (0.2, 1.0, 0.0), there)
    for x in np.arange(0.2, 4.31, 0.1):
        doors.look((x, 1.0, 0.0), there)
        path = doors.result((x, 1.0, 0.0), there)
    assert [(round(p.door.x), p.passed) for p in doors.passages] == [(1, True), (5, False), (7, False)] and doors.waiting == "not measured"
    before, robot = doors.passages[0], (float(path[-1, 0]) - 0.02, 1.0, 0.0)
    doors.other_walls(np.vstack([first, second]))
    doors.set_path(way, robot, there)                                       # the tree goes on with the same path
    doors.look(robot, there)
    path = doors.result(robot, there)
    assert [(round(p.door.x), p.passed) for p in doors.passages] == [(1, True), (7, False)] and doors.passages[0] is before and not doors.waiting
    ahead = path[int(np.hypot(*(path - robot[:2]).T).argmin()):]
    assert np.diff(ahead[:, 0]).min() > -0.01 and ahead[-1, 0] > 6.0        # and not back to where it began
    doors.other_walls(np.vstack([first, phantom, second]))                  # it is back
    assert [round(p.door.x) for p in doors.passages] == [1, 5, 7]
    [seen] = [p for p in doors.passages if p.door.x > 6.0]
    doors.look((6.2, 1.0, 0.0), there)
    assert seen.seen is not None
    doors.other_walls(first)                                                # what the LiDAR has measured it believes, whatever the map says
    assert [(round(p.door.x), p.passed) for p in doors.passages] == [(1, True), (5, True), (7, False)] and doors.passages[2] is seen


def test_somebody_in_a_narrow_door_stops_the_robot_in_front_of_it():
    doors, scan = narrow_door()
    doors.set_path(slanted())
    doors.look((0.6, 0.5), scan)
    foot = np.vstack([scan, [(WALL_X, 1.05), (WALL_X, 1.07), (WALL_X + 0.02, 1.06)]])
    path = doors.result((0.6, 0.5), foot)
    assert doors.waiting == "blocked" and ends(path, doors)[0] < -0.34
    path = doors.result((0.6, 0.5), scan)                                # gone again
    assert doors.waiting == "" and np.allclose(path[-1], slanted()[-1])


@pytest.mark.parametrize("where", [(1.20, 0.85), (1.35, 0.95), (1.50, 1.00), (1.80, 1.00)])
def test_planned_anew_right_in_front_of_a_door_that_it_must_not_enter_it_waits_there(where):
    """The way ended with one single point, that became a path without any, and the controller gave up: "Path is empty". Three
    times, and the mission was over (whole software on a slow computer, 2026-12-24)."""

    doors, scan = narrow_door()
    doors.set_path(resample([where, (3.0, 1.0), (5.5, 1.0)], 0.05))      # the route begins where the robot stands
    foot = np.vstack([scan, [(WALL_X, 1.05), (WALL_X, 1.07), (WALL_X + 0.02, 1.06)]])
    for waiting in ("not measured", "blocked"):
        path = doors.result((*where, 0.0), foot)
        assert doors.waiting == waiting and len(path) >= 2
        assert np.hypot(*(path[-1] - where)) < 0.17                     # here, on the lane
        assert math.atan2(*(path[-1] - path[-2])[::-1]) == pytest.approx(0.0, abs=0.05)        # and facing the door
        doors.look(where, scan)


@pytest.mark.parametrize("where", [(1.15, 0.80), (1.20, 1.22), (1.35, 0.82), (1.30, 1.15)])
def test_from_beside_the_line_it_comes_to_it_at_a_slant_instead_of_turning_across(where):
    """As soon as the line was less than 25 cm beside it, the path began there, right beside the robot: it turned across, drove over,
    and turned back, 60 degrees too much and 9 s in front of such a door (whole software in the third home, 2026-12-25)."""

    doors, scan = narrow_door()
    doors.set_path(resample([where, (1.75, 1.0), (5.5, 1.0)], 0.05))
    robot = (*where, math.atan2(1.0 - where[1], 0.5))
    for _ in range(3):
        doors.look(robot, scan)
        path = doors.result(robot, scan)
    assert doors.waiting == "" and doors.precise and not doors.inside
    away = np.hypot(*(path - where).T)
    at = path[int(away.argmin()):][int((away[int(away.argmin()):] >= 0.20).argmax())] - where           # what the controller looks at
    assert abs(math.atan2(at[1], at[0])) < math.radians(60.0)
    assert np.abs(path[(path[:, 0] > WALL_X - 0.34) & (path[:, 0] < WALL_X + 0.3), 1] - 1.0).max() < 0.012   # and on the line in time


@pytest.mark.parametrize("heading", [35.0, 50.0])
def test_it_goes_on_in_the_direction_in_which_it_looks_already(heading):
    """The first turn on the spot cost nothing in the search for the way to the line. So straight across to it seemed as good as at a slant,
    they took turns, and the robot turned to and fro: 340 degrees in 36 s in front of one door (whole software, 2026-12-25)."""

    doors, scan = narrow_door()
    where = (1.20, 0.50)
    doors.set_path(resample([where, (1.7, 1.0), (5.5, 1.0)], 0.05))
    robot, said = (*where, math.radians(heading)), []
    doors.waits_for_data = True                                             # nothing holds it: it stands here only for this test
    for _ in range(6):
        doors.look(robot, scan)
        doors.last = None                                                   # every answer from the beginning
        path = doors.result(robot, scan)
        said.append(math.degrees(math.atan2(*(path[4] - where)[::-1])))
    assert doors.waiting == "" and max(abs(told - heading) for told in said) < 30.0 and max(said) - min(said) < 12.0


def test_a_door_in_which_it_was_stuck_is_then_driven_through_slowly_and_exactly():
    """0.77 m is wide enough to drive as usual, but the 3 cm of the motion gate and 4 cm beside the line leave nothing. There it
    stood until the mission gave up (calculated drive, 2026-12-24)."""

    doors, scan = narrow_door(width=0.77, map_width=0.72)
    doors.set_path(resample([(0.0, 1.0), (5.5, 1.0)], 0.05))
    here = (WALL_X + 0.30, 1.0, 0.0)
    for where in ((1.0, 1.0, 0.0), (1.6, 1.0, 0.0), here):
        doors.look(where, scan)
        doors.result(where, scan)
    assert not doors.precise and doors.side_margin(here) is None
    doors.start_again()                                                 # it was stuck and has gone back, to here
    here = (WALL_X + 0.05, 1.0, 0.0)
    doors.set_path(resample([(0.0, 1.002), (5.5, 1.0)], 0.05))          # planned anew every second: it still knows
    doors.look(here, scan)
    doors.result(here, scan)
    assert doors.precise and doors.side_margin(here) == Limits().side
    wide, scan = narrow_door(width=0.86, map_width=0.80)
    wide.set_path(resample([(0.0, 1.0), (5.5, 1.0)], 0.05))
    for where in ((1.0, 1.0, 0.0), here):
        wide.look(where, scan)
        wide.result(where, scan)
    wide.start_again()
    wide.result(here, scan)
    assert not wide.precise and wide.side_margin(here) is None


def test_a_door_that_is_too_narrow_is_not_tried():
    doors, scan = narrow_door(width=0.61, map_width=0.60)
    doors.set_path(slanted())
    doors.look((0.8, 0.6), scan)
    path = doors.result((0.8, 0.6), scan)
    assert doors.waiting == "too narrow" and ends(path, doors)[0] < -0.34


def test_far_from_a_narrow_door_the_robot_drives_as_usual():
    walls = wall(3.4, 1.0, width=0.65)
    doors = DoorPath(walls, HALF_CELL)
    doors.set_path(resample([(0.0, 0.2), (3.4, 0.95), (5.5, 1.9)], 0.05))
    doors.result((0.0, 0.2), np.zeros((0, 2)))
    assert not doors.precise and doors.waiting == ""


def test_a_view_while_turning_does_not_replace_a_good_one():
    doors, scan = narrow_door()
    doors.set_path(slanted())
    doors.look((1.0, 0.7), scan)
    seen = doors.passages[0].seen
    smeared = scan_of(WALL_X, 1.0, width=NARROW, shift=(0.0, 0.03))
    doors.look((1.0, 0.7), smeared, turning=True)
    assert doors.passages[0].seen == seen
    doors.look((1.0, 0.7), smeared)
    assert doors.passages[0].seen != seen


def test_after_slipping_on_a_threshold_the_new_line_counts_at_once():
    doors, scan = narrow_door()
    doors.set_path(slanted())
    for x in (1.0, 1.1, 1.2):
        doors.look((x, 0.8), scan)
    doors.look((1.6, 1.0), scan_of(WALL_X, 1.0, width=NARROW, noise=0.004, shift=(0.0, 0.025)))      # it believes the door has moved
    assert doors.passages[0].seen.y == pytest.approx(1.025, abs=0.006)


def test_beside_an_open_door_leaf_the_robot_goes_on_until_it_may_turn_and_keeps_away_from_it():
    """The leaf stands 0.73 m into the room, 3 cm inside the opening. Turning beside it, the arms would touch it."""

    leaf = np.array([(WALL_X + 0.05 + s, 1.0 + 0.34) for s in np.arange(0.0, 0.73, 0.01)])
    walls = np.vstack([wall(WALL_X, 1.0, width=0.65), leaf])
    scan = np.vstack([scan_of(WALL_X, 1.0, width=NARROW, noise=0.004), leaf + RNG.normal(0.0, 0.004, leaf.shape)])
    planned = resample([(0.0, 0.2), (WALL_X, 0.95), (2.4, 0.9), (2.7, 0.2), (2.8, -0.6)], 0.05)
    doors = DoorPath(walls, HALF_CELL)
    doors.set_path(planned)
    doors.look((1.0, 0.7), scan)
    path = doors.result((1.0, 0.7), scan)
    axis = Door(WALL_X, 1.0, 0.0, NARROW)
    along = axis.local(path)
    first = int(np.flatnonzero(along[:, 0] > 0.80)[0])                    # where it comes out beside the leaf
    beside = along[:first][along[:first, 0] > -0.30]
    between = beside[beside[:, 0] < 0.19]
    assert doors.waiting == "" and len(beside) > 15 and np.abs(between[:, 1]).max() < 0.012
    assert -0.05 < beside[-1, 1] < -0.025 and np.degrees(np.abs(np.arctan(np.diff(beside[:, 1]) / np.diff(beside[:, 0]))).max()) < 5.0
    turn = along[np.flatnonzero(np.abs(along[:, 1]) < 0.06)[-1], 0]
    assert 0.80 < turn < 1.40
    back = DoorPath(walls, HALF_CELL)                                     # and the other way round: line up beyond the leaf
    back.set_path(planned[::-1])
    back.look((2.8, 0.2), scan)
    path = Door(WALL_X, 1.0, math.pi, NARROW).local(back.result((2.8, 0.2), scan))
    assert back.waiting == "" and np.abs(path[(path[:, 0] > -0.30) & (path[:, 0] < 0.3), 1]).max() < 0.012
    beside = path[(path[:, 0] > -0.75) & (path[:, 0] < -0.30) & (np.abs(path[:, 1]) < 0.3), 1]       # without what lies behind it
    assert len(beside) > 7 and beside.min() > -0.005 and 0.02 < beside.max() < 0.055         # the leaf is on the right now


def test_behind_the_posts_the_leaf_tells_how_far_the_position_is_off():
    """Blind sectors hide the posts there, and the position drifts by a centimetre or two while he drives along the leaf."""

    leaf = np.array([(WALL_X + 0.05 + s, 1.0 + 0.34) for s in np.arange(0.0, 0.73, 0.01)])
    doors = DoorPath(np.vstack([wall(WALL_X, 1.0, width=0.65), leaf]), HALF_CELL)
    doors.set_path(resample([(0.0, 0.9), (WALL_X, 1.0), (3.2, 1.0)], 0.05))

    def view(points, shift=(0.0, 0.0), noise=0.004):
        return points + shift + RNG.normal(0.0, noise, points.shape)

    for x in (0.9, 1.1, 1.3):                                             # from in front it sees everything
        doors.look((x, 1.0), np.vstack([scan_of(WALL_X, 1.0, width=NARROW, noise=0.004), view(leaf)]))
    first = doors.passages[0].seen
    assert len([key for key in doors.passages[0].picture if key[1] == 1]) >= 7                       # the whole leaf, on the left
    for x, drift in ((2.3, 0.008), (2.4, 0.016), (2.5, 0.022)):           # beside the leaf only the leaf
        for _ in range(2):
            doors.look((x, 1.0 + drift), view(leaf, (0.0, drift)))
        assert doors.passages[0].seen.local([(WALL_X, 1.0 + drift)])[0, 1] == pytest.approx(0.0, abs=0.007), x
    assert doors.passages[0].seen is not first
    seen, picture = doors.passages[0].seen, doors.passages[0].picture
    doors.set_path(resample([(1.6, 1.02), (WALL_X, 1.0), (3.2, 1.1)], 0.05))                     # planned anew
    assert doors.passages[0].seen is seen and doors.passages[0].picture is picture
    assert follow(first, {}, view(leaf)) is None                          # without a picture it does not guess
    crowd = RNG.uniform((WALL_X, 0.4), (WALL_X + 0.8, 1.6), (200, 2))
    assert follow(first, sides(first, view(leaf)), crowd) is None


def test_a_door_left_round_the_corner_is_passed():
    """It stayed on the list, was fitted anew two rooms later, and the robot turned round in the next door."""

    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(resample([(0.0, 1.0), (WALL_X + 0.45, 1.0), (WALL_X + 0.5, -2.0)], 0.05))
    way = [(1.2, 1.0), (1.8, 1.0), (2.1, 1.0), (2.35, 0.95), (2.45, 0.80)]
    passed = []
    for robot in way + [(2.5, 0.5), (2.5, -1.0)]:
        doors.look(robot, scan)
        passed.append(doors.passages[0].passed)
    assert passed == [False] * len(way) + [True, True]
    path = doors.result((2.5, -1.0), scan)
    assert np.hypot(*(path[int(np.hypot(*(path - (2.5, -1.0)).T).argmin())] - (2.5, -1.0))) < 0.05


@pytest.mark.parametrize("seed", [0, 1, 47, 83])
def test_the_path_always_comes_past_the_robot(seed, monkeypatch):
    """Worked out anew on the way, it once left the planner's path behind the robot, 1.1 m away, and the robot turned back.

    With the seeds 47 and 83 it once took the first door for passed 10 cm too early, and went half a metre to the side."""

    monkeypatch.setitem(globals(), "RNG", np.random.default_rng(seed))
    walls = np.vstack([wall(WALL_X, 1.0), wall(NEXT_X, 1.0)])
    doors = DoorPath(walls, HALF_CELL)
    doors.set_path(resample([(0.0, -0.6), (1.2, 0.6), (WALL_X, 0.95), (2.6, 0.5), (3.2, 0.5), (NEXT_X, 1.05), (5.0, 1.6)], 0.05))
    robot, last = np.array([0.0, -0.6]), None
    for i in range(60):
        drift = np.array([0.0, 0.02 * math.sin(i / 3.0)])                 # the position is never quite right
        scan = np.vstack([scan_of(WALL_X, 1.0), scan_of(NEXT_X, 1.0)]) + drift
        doors.look(robot, scan)
        path = resample(doors.result(robot, scan), 0.02)
        nearest = int(np.hypot(*(path - robot).T).argmin())
        assert np.hypot(*(path[nearest] - robot)) < 0.12, (i, robot, last)
        last = robot.copy()
        robot = path[min(nearest + 5, len(path) - 1)] + RNG.normal(0.0, 0.004, 2)                 # 10 cm further on
    assert robot[0] > 4.6


def test_beside_the_lane_behind_the_wall_the_planners_path_stays():
    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(resample([(0.0, 1.0), (WALL_X + 0.2, 1.0), (WALL_X + 0.35, 1.4), (WALL_X + 0.4, 2.6)], 0.05))
    for robot in ((1.0, 1.0), (1.8, 1.0), (2.05, 1.0), (2.25, 1.27), (2.3, 1.32), (2.38, 1.6)):
        doors.look(robot, scan)
        doors.last = None                                                 # as if everything had to be worked out anew
        path = doors.result(robot, scan)
        assert np.hypot(*(resample(path, 0.02) - robot).T).min() < 0.10, robot


def test_noise_never_makes_it_stop_measuring():
    """The width once kept the smallest value ever seen; after 20 views every right one looked too wide."""

    doors = DoorPath(wall(WALL_X, 1.0), HALF_CELL)
    doors.set_path(slanted())
    for i in range(40):
        drift = 0.001 * i                                                 # the position wanders by 4 cm on the way
        doors.look((0.4 + 0.03 * i, 1.0 + drift), scan_of(WALL_X, 1.0, shift=(0.0, drift), noise=0.006))
        seen = doors.passages[0].seen
        assert abs(seen.local([(WALL_X, 1.0 + drift)])[0, 1]) < 0.013 and seen.width == pytest.approx(0.80, abs=0.02), i


def test_planned_anew_between_the_posts_it_still_knows_the_door():
    doors, scan = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), scan_of(WALL_X, 1.0, width=NARROW, noise=0.004)
    doors.set_path(resample([(0.0, 0.9), (WALL_X, 1.0), (3.2, 1.0)], 0.05))
    doors.look((1.2, 1.0), scan)
    seen = doors.passages[0].seen
    for x in (2.02, 2.15):                                                # stopped there; the planner starts from the robot
        doors.set_path(resample([(x, 1.012), (2.6, 0.95), (3.2, 0.9)], 0.05))
        path = doors.result((x, 1.012), scan)
        assert [p.seen for p in doors.passages] == [seen] and doors.precise and not doors.waiting, x
        ahead = Door(WALL_X, 1.0, 0.0, NARROW).local(path)
        ahead = ahead[(ahead[:, 0] > x - WALL_X) & (ahead[:, 0] < 0.45)]
        assert np.abs(ahead[:, 1]).max() < 0.02, x
    doors.set_path(resample([(2.15, 1.0), (1.5, 1.0), (0.5, 1.0)], 0.05))                        # back through the door
    assert len(doors.passages) == 1 and math.cos(doors.passages[0].door.yaw) < -0.99


def test_before_the_door_the_robot_corrects_at_once_and_between_the_posts_gently():
    scan = scan_of(WALL_X, 1.0, width=NARROW, noise=0.002)
    for x, bend in ((1.4, False), (2.0, True)):
        doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
        doors.set_path(resample([(0.0, 0.9), (WALL_X, 1.0), (3.2, 1.0)], 0.05))
        for at in (1.0, 1.2):
            doors.look((at, 1.0), scan)
        path = doors.result((x, 1.02), scan)                              # 2 cm beside the line
        soon = path[int(np.abs(path[:, 0] - x - 0.05).argmin()), 1]
        assert soon == pytest.approx(1.018 if bend else 1.0, abs=0.006)


@pytest.mark.parametrize("beside, askew", [(0.012, 7.0), (-0.020, 7.0), (0.010, -6.0)])
def test_between_the_posts_it_turns_straight_and_comes_back_to_the_line_behind_them(beside, askew):
    """It came back to the line there and so was 7 degrees askew when one drive wheel left the threshold before the other. That leans it by 0.7 degrees,
    1.3 cm at the shoulders, and an arm brushed the wall (bathroom door of 68 cm, whole software, GitHub, 2027-01-01)."""

    scan = scan_of(WALL_X, 1.0, width=NARROW, noise=0.002)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(resample([(0.0, 1.0), (WALL_X, 1.0), (3.6, 1.0)], 0.05))
    for at in (1.0, 1.2):
        doors.look((at, 1.0), scan)
    x = WALL_X - 0.05
    path = doors.result((x, 1.0 + beside, math.radians(askew)), scan)
    way = np.degrees(np.arctan2(*np.diff(path, axis=0).T[::-1]))
    between = (path[:-1, 0] > x + 0.10) & (path[1:, 0] < WALL_X + 0.20)
    assert np.abs(way[between]).max() < 1.0                                     # straight, before the wheels leave the threshold
    there = path[np.abs(path[:, 0] - WALL_X - 0.10).argmin(), 1] - 1.0
    assert there == pytest.approx(beside + 0.035 * math.tan(math.radians(askew)), abs=0.003)        # as far beside the line as that takes
    assert abs(path[np.abs(path[:, 0] - WALL_X - 0.80).argmin(), 1] - 1.0) < 0.003                 # and behind the door back on it


@pytest.mark.parametrize("along, askew, held, squares", [
    (0.07, -8.0, 1.0, True), (0.07, 8.0, 2.0, True), (0.07, -8.0, 0.0, False),               # only where the motion gate held it
    (0.07, -0.8, 1.0, False), (-0.12, -8.0, 1.0, False), (0.16, -8.0, 1.0, False)])           # and only for its lean
def test_held_for_its_lean_it_turns_straight_on_the_spot_and_goes_straight_on(along, askew, held, squares):
    """8 degrees askew on the threshold of a bathroom door it was held, went back and came again three times, just as askew, until the order failed
    (calculated drive, home 40, 2027-01-02)."""

    doors, scan = narrow_door()
    doors.set_path(STRAIGHT)
    for at in (1.0, 1.2):
        doors.look((at, 1.0), scan)
        doors.result((at, 1.0, 0.0), scan)
    [p], x = doors.passages, WALL_X - 0.05
    robot = (x + along, 1.007, math.radians(askew))
    doors.stood_for = held
    path = doors.result(robot, scan)
    assert p.squares is squares and (not squares or doors.turns_first(path, robot))
    if squares:
        ahead = path[(path[:, 0] > robot[0]) & (path[:, 0] < x + 0.24)]
        assert np.abs(ahead[:, 1] - 1.007).max() < 0.003                        # from where it stands along the axis, not back to the line yet
        doors.stood_for, robot = 0.0, (robot[0] + 0.03, 1.007, 0.02)            # straight now, and it rolls
        path = doors.result(robot, scan)
        assert p.squares and not doors.turns_first(path, robot)
        doors.result((x + 0.26, 1.007, 0.0), scan)                              # its arms are out
        assert not p.squares


def test_in_front_of_the_posts_it_is_back_on_the_line_when_its_arms_come_between_them():
    scan = scan_of(WALL_X, 1.0, width=NARROW, noise=0.002)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(resample([(0.0, 1.0), (WALL_X, 1.0), (3.6, 1.0)], 0.05))
    for at in (1.0, 1.2):
        doors.look((at, 1.0), scan)
    path = doors.result((WALL_X - 0.24, 1.03, 0.0), scan)
    assert abs(path[np.abs(path[:, 0] - WALL_X - 0.05).argmin(), 1] - 1.0) < 0.002


@pytest.mark.parametrize("width, along, askew, margin", [
    (0.68, 0.08, 0.0, 0.005), (0.68, 0.08, 1.25, 0.00675), (0.68, 0.08, 6.0, 0.0135), (0.68, 0.08, -6.0, 0.0135),       # a wheel leaves the threshold
    (0.68, -0.10, 6.0, 0.005), (0.68, 0.16, 6.0, 0.005),                                                          # before that and after it
    (0.72, 0.08, 0.0, 0.010), (0.72, 0.08, 6.0, 0.0135)])
def test_askew_where_its_wheels_leave_a_threshold_it_keeps_as_far_from_the_posts_as_that_leans_it(width, along, askew, margin):
    """0.7 degrees are 1.3 cm at its shoulders. The small LiDAR looks at 16 cm and does not see that: 1.25 cm seemed to be left, and an arm brushed the
    wall (whole software, GitHub, 2027-01-01)."""

    door = Door(0.0, 0.0, 0.0, width, True)
    says, robot = Margin(((door, Lane(door), -0.80, 0.67, 0.10),), False, False, Limits()), (along, 0.0, math.radians(askew))
    assert says.in_a_door(robot) == pytest.approx(margin, abs=1e-4)
    assert says.leans(robot) == (margin not in (0.005, 0.010))              # that much has to be free before it drives on
    assert not replace(says, even=(door,)).leans(robot)                     # but not where its wheels have felt no threshold
    assert replace(says, back=True).in_a_door(robot) == pytest.approx(0.005 if width < 0.70 else 0.010) and not replace(says, back=True).leans(robot)


@pytest.mark.parametrize("sill", [True, False])
def test_it_leans_in_every_door_until_its_wheels_have_felt_that_there_is_no_threshold(sill):
    doors, scan = narrow_door()
    doors.set_path(STRAIGHT)
    for _ in range(3):
        doors.look((1.2, 1.0), scan)
        doors.result((1.2, 1.0, 0.0), scan)
    [p], doors.feels = doors.passages, True
    leaves = (*map(float, p.seen.world(p.far() - 0.02, 0.0)), p.seen.yaw + math.radians(6.0))
    assert doors.margin().leans(leaves)                                     # nobody knows it yet
    behind = (*map(float, p.seen.world(p.far() + 0.10, 0.0)), p.seen.yaw)
    doors.feel(behind, [(*map(float, p.seen.world(0.05, side)), p.seen.yaw) for side in (0.2, -0.2)] if sill else [])
    assert doors.margin().leans(leaves) is sill


def test_the_way_to_the_door_keeps_off_the_corner_of_a_bed():
    """The motion gate keeps 3 cm around the arms, 0.34 m from the axle: a path closer to a corner ends there."""

    bed = np.array([(x, y) for x in np.arange(0.0, 1.05, 0.02) for y in (-0.6, -0.55)] + [(1.04, y) for y in np.arange(-1.4, -0.55, 0.02)])
    walls, scan = np.vstack([wall(WALL_X, 1.0), bed]), np.vstack([scan_of(WALL_X, 1.0), bed])
    planned = resample([(-0.3, -0.2), (1.0, -0.25), (1.35, 0.0), (1.7, 0.7), (WALL_X, 0.95), (3.5, 1.4)], 0.05)
    doors = DoorPath(walls, HALF_CELL)
    doors.set_path(planned)
    doors.look((0.2, -0.2), scan)
    path = doors.result((0.2, -0.2), scan)
    beside = path[(path[:, 0] > 0.25) & (path[:, 0] < 1.5)]              # what lies behind the robot stays as it was
    assert doors.passages[0].fitted and clearance(beside, bed) > 0.34


@pytest.mark.parametrize("measured", [False, True])
def test_on_the_way_to_a_far_door_it_does_not_cut_the_corner_of_the_hall(measured):
    """Only what stands within 2 m of the door counted. From round the corner, 4.6 m before it, the way led straight at the door, 14 cm
    beside the corner, and the robot stood fast there in 3 of 5 calculated drives (Zuhause 3, 2026-12-25)."""

    corner, far, step = (0.0, 0.0), 4.6, 0.03
    below = [(x, dy) for x in np.arange(0.0, far, step) for dy in (0.0, -step)] + [(dx, y) for y in np.arange(-3.0, 0.0, step) for dx in (0.0, step)]
    outside = [(-1.05, y) for y in np.arange(-3.0, 1.1, step)] + [(x, 1.1) for x in np.arange(-1.05, far, step)]
    end = [(far + dx, y) for y in np.arange(0.0, 1.1, step) for dx in (0.0, 0.05, 0.10) if abs(y - 0.60) > 0.36]
    walls = np.array(below + outside + end)
    doors = DoorPath(walls, step / 2)
    doors.set_path(resample([(-0.42, -0.30), (-0.40, 0.15), (-0.25, 0.38), (0.20, 0.60), (far + 1.5, 0.60)], 0.05))
    [door] = doors.passages
    assert door.door.x == pytest.approx(far, abs=0.06)
    if measured:                                                        # then the scan counts, and it shows no wall behind the corner
        door.seen = Door(door.door.x, door.door.y, door.door.yaw, 0.75, True)
        scan = walls[(walls[:, 0] > -0.3) | (walls[:, 1] > 0.0)]
    else:
        scan = walls
    path = doors.result((-0.40, 0.15, math.radians(65.0)), scan)
    assert door.fitted and clearance(path, np.array([corner])) > 0.36 and abs(path[-1, 0] - far - 1.5) < 0.06


def drawer(x0=0.71, x1=1.07, y0=0.68, y1=1.12, noise=0.01):
    """An open drawer as the L2 sees it from above. The small LiDAR looks past below it."""

    p = np.array([(x, y) for x in np.arange(x0, x1, 0.02) for y in np.arange(y0, y1, 0.02)])
    return p + RNG.normal(0.0, noise, p.shape)


def test_what_the_small_lidar_sees_as_well_is_not_counted_twice():
    scan = scan_of(WALL_X, 1.0)
    noisy = scan + RNG.normal(0.0, 0.012, scan.shape)
    assert len(seen_by_the_l2_alone(noisy, scan)) == 0
    only = seen_by_the_l2_alone(np.vstack([noisy, drawer()]), scan)
    assert 100 < len(only) < 250 and only[:, 0].max() < 1.12
    assert len(seen_by_the_l2_alone(only, np.empty((0, 2)))) == len(only) and seen_by_the_l2_alone(np.empty((0, 2)), scan).shape == (0, 2)


def test_the_way_to_a_door_keeps_off_a_drawer_that_only_the_l2_sees():
    """Down a hall and round the corner into a door. The planner's path keeps away from the drawer, but the straight run
    began 0.80 m in front of the door whatever the planner knew: there the arms hit it (simulation, 2026-12-23)."""

    path = resample([(1.20, 3.4), (1.41, 1.9), (1.44, 1.45), (1.80, 1.05), (5.5, 1.0)], 0.05)
    robot, walls, scan, only = (1.30, 2.6, -math.pi / 2), wall(WALL_X, 1.0), scan_of(WALL_X, 1.0), drawer()
    assert clearance(path, only) > Limits().half_width + Limits().margin
    blind, seeing = DoorPath(walls, HALF_CELL), DoorPath(walls, HALF_CELL)
    for doors in (blind, seeing):
        doors.set_path(path)
        doors.look(robot, scan)
    assert clearance(blind.result(robot, scan), only) < Limits().half_width
    made = seeing.result(robot, scan, only)
    assert clearance(made, only) > Limits().half_width + Limits().margin
    [door] = [p.seen for p in seeing.passages]
    assert np.abs(between(made, door)[:, 1]).max() < 0.012 and made[-1] == pytest.approx(path[-1])
    # It appears while the robot is on its way: the path that was good a second ago is not kept.
    before = blind.result(robot, scan)
    assert clearance(before, only) < Limits().half_width < clearance(blind.result(robot, scan, only), only)


def test_what_the_l2_sees_does_not_disturb_the_measurement_of_a_narrow_door():
    walls, scan = wall(WALL_X, 1.0, width=0.65), scan_of(WALL_X, 1.0, width=NARROW)
    noise = seen_by_the_l2_alone(scan + RNG.normal(0.0, 0.012, scan.shape), np.vstack([scan, walls]))
    # The end of an open leaf, hidden from the small LiDAR: single points of the L2 lay 4 cm in the lane, and the path
    # jumped every second (simulation, 2026-12-23).
    leaf = np.array([(WALL_X + 0.76, 1.0 + 0.30), (WALL_X + 0.79, 1.0 + 0.30), (WALL_X + 0.76, 1.0 + 0.27)])
    standing = np.array([(WALL_X + 0.40, y) for y in (0.95, 0.98, 1.01, 1.04)])         # in the middle of the way
    results = []
    for more in (np.empty((0, 2)), noise, leaf, standing):
        doors = DoorPath(walls, HALF_CELL)
        doors.set_path(slanted())
        doors.look((1.1, 0.8), scan)
        results.append((doors.result((1.1, 0.8, 0.1), scan, more), doors.waiting))
        assert doors.precise
    assert not results[0][1] and all(np.array_equal(made, results[0][0]) and not waiting for made, waiting in results[1:3])
    assert results[3][1] == "blocked"


def with_a_leaf(width, direction, right=None, seen_from=-1.0):
    """(scan, handle): a door whose leaf stands open to its left, behind the wall (1) or in front of it (-1), square to it.

    The handle is what the L2 sees of it, 3.5 to 5.5 cm out of the leaf. right: a wall beside the way, so far from its middle.
    """

    away = np.arange(0.06, 0.78, 0.01)
    leaf = np.stack([WALL_X + direction * away, np.full(len(away), 1.0 + width / 2)], axis=1)
    if right is not None:
        leaf = np.vstack([leaf, leaf[away > 0.25] * (1.0, 0.0) + (0.0, 1.0 - right)])
    handle = np.stack([WALL_X + direction * RNG.uniform(0.60, 0.73, 5), 1.0 + width / 2 - np.r_[0.055, RNG.uniform(0.035, 0.055, 4)]], axis=1)
    return np.vstack([scan_of(WALL_X, 1.0, width=width, seen_from=seen_from), leaf + RNG.normal(0.0, 0.005, leaf.shape)]), handle


def behind_the_leaf(robot, passes, leaf_y, wall_y):
    """What the small LiDAR sees of a wall at wall_y through the places passes (along x) on the line of a leaf at leaf_y."""

    eye = np.array(robot[:2]) + EYE * np.array([math.cos(robot[2]), math.sin(robot[2])])
    way = np.stack([np.asarray(passes), np.full(len(passes), leaf_y)], axis=1) - eye
    return eye + way * ((wall_y - eye[1]) / way[:, 1])[:, None]


STRAIGHT = resample([(0.0, 1.0), (5.5, 1.0)], 0.05)


@pytest.mark.parametrize("direction", [1, -1])
@pytest.mark.parametrize("width", [0.68, 0.78])
def test_the_way_leads_round_the_handle_of_an_open_door(width, direction):
    """A robot with 9 cm less room than Amadeus: the arms are widest at the height of the handle, and the small LiDAR
    looks past below it. Between the posts the path stays in the middle."""

    scan, handle = with_a_leaf(width, direction)
    doors, robot = DoorPath(wall(WALL_X, 1.0, width=width - 0.03), HALF_CELL), (0.92, 1.0, 0.0)
    doors.set_path(STRAIGHT)
    for view in range(3):
        doors.look(robot, scan)
        doors.look_beside(robot, handle)
        path = doors.result(robot, scan)
        [p] = doors.passages
        # Beside the handle, from 0.14 m behind the axle (the arms) to 0.16 m ahead of it (the stop zone of the L2).
        q = p.seen.local(path)
        beside = q[(direction * q[:, 0] > 0.55) & (direction * q[:, 0] < 0.80)]
        if doors.way is not None:                       # it stands askew beside the leaf: a way of its own leads into the lane (true_shape.py)
            assert doors.things[0].parts(doors.way[np.hypot(*(doors.way[:, :2] - robot[:2]).T) > 0.15]).min() > 0.037
            return
        room = float((width / 2 - 0.055 - beside[:, 1]).min())
        assert room > 0.35 if view else width > 0.7 or room < 0.33, view       # one view alone may be noise
    assert np.abs(between(path, p.seen, 0.10)[:, 1]).max() < 0.015
    step = np.diff(q, axis=0)
    steep = np.degrees(np.abs(np.arctan2(step[:, 1], step[:, 0])))[(np.abs(q[1:, 0]) < 0.95) & (np.hypot(*step.T) > 0.01)]
    assert steep.max() < 16.0 and doors.precise and not doors.waiting


def test_on_the_way_to_a_door_the_path_passes_the_end_of_its_leaf_in_the_middle_and_its_line_stays():
    """The leaf stands open towards the robot, which comes along beside it, and a wardrobe stands opposite its end. The path led 32 cm past that
    end, with 41 cm on both sides in the middle, and three times the robot got no further there (GitHub, home 59, 2026-12-29)."""

    scan, handle = with_a_leaf(0.68, -1)                                # its end at (1.22, 1.34)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    for _ in range(3):
        doors.look((0.92, 1.0), scan)
        doors.look_beside((0.92, 1.0), handle)
        doors.result((0.92, 1.0, 0.0), scan)
    [p] = doors.passages
    line = np.array([p.used.point(along) for along in np.arange(-0.90, 0.60, 0.05)])
    path = resample(np.vstack([[(0.92, 2.40), (0.92, 1.25)], line, [(4.0, 1.0)]]), 0.05)
    wardrobe = np.array([(0.47, y) for y in np.arange(-0.5, 1.3, 0.02)])
    moved = doors._between_things(path, (0.92, 2.30, math.radians(-90.0)), np.vstack([scan, wardrobe]), np.empty((0, 2)))
    end = np.array([(1.22, 1.34)])
    assert clearance(path, end) < 0.31 and clearance(moved, end) > 0.36 and clearance(moved, wardrobe) > 0.36
    assert np.hypot(*(moved[:, None] - line[None]).T).min(axis=1).max() < 0.02


@pytest.mark.parametrize("where", [(0.95, 1.02), (1.05, 1.00), (1.05, 1.01), (1.05, 1.02), (1.05, 1.03), (0.78, 1.15)])
def test_no_slant_leads_past_a_handle_in_front_of_the_wall(where, monkeypatch):
    """The leaf stands open towards the robot, and its handle 0.6 to 0.73 m in front of the wall. Beside the line, the robot has to be on it
    before that. At a slant to the line behind the handle an arm would pass it at less than the 2 cm at which the L2 stops the robot."""

    monkeypatch.setitem(globals(), "RNG", np.random.default_rng(5))
    scan, handle = with_a_leaf(0.68, -1)
    doors, robot = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), (*where, 0.0)
    doors.set_path(resample([where, (1.8, 1.0), (5.5, 1.0)], 0.05))
    for _ in range(4):
        doors.look(robot, scan)
        doors.look_beside(robot, handle)
        path = doors.result(robot, scan)
    assert doors.waiting == "" and doors.passages[0].beside(doors.limits)
    ahead = path[int(np.hypot(*(path - where).T).argmin()):]
    beside = ahead[(ahead[:, 0] > handle[:, 0].min() - 0.05) & (ahead[:, 0] < handle[:, 0].max() + 0.14)]
    assert len(beside) > 3 and clearance(beside, handle) > 0.335            # half the width of the arms and 2.5 cm


def test_in_front_of_a_handle_seen_late_the_door_rule_decides_alone():
    """The robot has seen the handle only when an arm was right in front of it, and has to go back a little. The search for a way out of a
    tight place (way_off.py) called it wedged in now and then. Each time the way back that is measured at the door began anew, until
    after three attempts the mission gave up (calculated drive, 2026-12-25)."""

    said = []
    for _ in range(6):
        scan, handle = with_a_leaf(0.68, -1)
        doors, robot = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), (WALL_X - 0.69, 0.98, math.radians(3.0))
        doors.set_path(STRAIGHT)
        for _ in range(4):
            doors.look(robot, scan)
            doors.look_beside(robot, handle)
            doors.result(robot, scan, handle)
            said.append((doors.wedged, doors.off is None, doors.where(robot).in_a_door))
    assert set(said[3::4]) == {(False, True, True)}


def test_on_the_bend_round_a_handle_the_robot_is_still_on_the_measured_line():
    scan, handle = with_a_leaf(0.68, 1)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    for _ in range(2):
        doors.look((0.9, 1.0), scan)
        doors.look_beside((0.9, 1.0), handle)
        doors.result((0.9, 1.0, 0.0), scan)
    [p] = doors.passages
    x, y = p.used.point(0.35)
    assert math.degrees(p.used.slope(0.35)) < -11.0
    for turned in (p.used.slope(0.35), 0.0, math.radians(8.0), p.used.slope(0.35) - math.radians(8.0)):
        assert doors.side_margin((x, y, p.seen.yaw + turned)) == 0.005
    for askew in (math.radians(22.0), p.used.slope(0.35) - math.radians(22.0)):
        assert doors.side_margin((x, y, p.seen.yaw + askew)) is None     # the usual margin


@pytest.mark.parametrize("width, waiting", [(0.68, "blocked"), (0.78, "")])
def test_without_room_beside_the_handle_nothing_is_tried(width, waiting):
    scan, handle = with_a_leaf(width, 1, right=0.32)
    doors, robot = DoorPath(wall(WALL_X, 1.0, width=width - 0.03), HALF_CELL), (0.95, 1.0, 0.0)
    doors.set_path(STRAIGHT)
    for _ in range(3):
        doors.look(robot, scan)
        doors.look_beside(robot, handle)
        path = doors.result(robot, scan)
    assert doors.waiting == waiting and not doors.passages[0].fitted
    assert doors.precise is bool(waiting) and (waiting != "") == (path[-1, 0] < WALL_X)     # a wide door: the planner's path


def into_a_hall(width, begin=0.93, hall=1.05, side=-1):
    """(doors, scan, shoes, route) out of a room into a hall. Opposite, at the other wall, stand shoes that only the L2 sees."""

    front, back = WALL_X - 0.05, WALL_X + 0.05
    other = np.array([(back + hall, y) for y in np.arange(0.3, 1.71, 0.01)])
    scan = np.vstack([scan_of(WALL_X, 1.0, width=width, noise=0.004), other + RNG.normal(0.0, 0.005, other.shape)])
    shoes = np.array([(x, 1.0 + side * y) for x in np.arange(front + begin, back + hall - 0.02, 0.03) for y in np.arange(0.325, 0.55, 0.03)])
    walls = np.vstack([wall(WALL_X, 1.0, width=width - 0.03), wall(back + hall + 0.05)])
    doors = DoorPath(walls, HALF_CELL)
    route = resample([(0.6, 1.0), (back + hall / 2, 1.0), (back + hall / 2, 1.0 - side * 1.6)], 0.05)
    doors.set_path(route)
    return doors, scan, shoes + RNG.normal(0.0, 0.007, shoes.shape), route


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("hall, begin", [(1.05, 0.93), (1.05, 0.80), (0.95, 0.75), (1.20, 0.95)])
@pytest.mark.parametrize("width", [0.68, 0.74, 0.78])
def test_shoes_at_the_other_wall_of_a_hall_do_not_bar_the_door(width, hall, begin, side):
    """An open leaf may be as long as that, so they count as something to go straight past. Behind them is only the wall: there was no way, and
    the robot stood in front of an open door for three minutes (GitHub, 2026-12-25). It turns off before it comes to them."""

    doors, scan, shoes, route = into_a_hall(width, begin, hall, side)
    robot = (1.0, 1.02, 0.0)
    for _ in range(4):
        doors.look(robot, scan)
        doors.look_beside(robot, shoes)
        path = doors.result(robot, scan, shoes)
    [p] = doors.passages
    assert p.beside(doors.limits).keys() == {(1, side)} == p.short_of       # it knows them ...
    assert not doors.waiting and p.fitted and not p.passes() and 0.37 < p.after < begin     # ... and turns before it is there
    assert np.abs(between(path, p.seen)[:, 1]).max() < 0.015 and path[-1] == pytest.approx(route[-1])
    assert clearance(path, shoes) > Limits().half_width + Limits().margin
    # There it turns: no leaf and no post is beside its arms any more. While it does, it still knows that it need not go past the shoes.
    for turned in (0.0, -side * math.radians(50.0), -side * math.radians(90.0)):
        robot = (*p.used.point(p.after), turned)
        doors.look(robot, scan, turning=True)
        path = doors.result(robot, scan, shoes)
        assert not doors.waiting and not p.holds_the_arms(robot, doors.limits) and p.short_of
        # Where it takes a way for its true outline, the line for a turn on the spot only tells where to look. What counts are the poses.
        driven = path if doors.way is None else doors.way[:, :2]
        assert p.seen.local(driven)[:, 0].max() < begin - 0.10 and clearance(driven, shoes) > Limits().half_width + Limits().margin


@pytest.mark.parametrize("hall, where", [(0.52, 0.52), (0.30, 0.43), (0.90, 0.62), (None, 0.62)])
def test_it_turns_where_the_route_goes_along_the_hall(hall, where):
    """Half-way between the shoes and the other wall, as the planner has it. Never so near to the threshold that a caster swings back onto it,
    and in a wide hall or straight ahead where it always turned."""

    door = Door(WALL_X - 0.05, 1.0, 0.0, 0.74, True)
    route = [(1.0, 1.0), (door.x + (hall or 3.0), 1.0), *([(door.x + hall, 3.0)] if hall else [])]
    assert turns_there(resample(route, 0.05)[20:], door, 0.10, Limits()) == pytest.approx(where, abs=0.01)


def test_a_handle_beside_which_it_cannot_turn_has_to_be_passed():
    door = Door(WALL_X - 0.05, 1.0, 0.0, 0.68, True)
    scan, handle = with_a_leaf(0.68, 1)
    out = {key: replace(jut, views=4) for key, jut in juts(door, handle, Limits(), scan).items()}
    assert out.keys() == {(1, 1)}
    assert not not_reached(door, out, scan, Limits(), 0.10)                 # its leaf is 0.34 m beside the axle
    assert not_reached(door, out, scan_of(WALL_X, 1.0, width=0.68), Limits(), 0.10) == {(1, 1)}         # the same without a leaf
    assert not not_reached(door, {(-1, 1): out[1, 1]}, scan, Limits(), 0.10) and not not_reached(door, {}, scan, Limits(), 0.10)


def with_a_table_behind(side, table=1.25, turns=1):
    """(doors, scan, handle, table, route): behind a narrow door stands a low table, which only the L2 sees, and beside the way the open leaf
    (side 1: to the left). The route turns away from the leaf (turns 1) right behind the posts, or round its end."""

    front, flip = WALL_X - 0.05, lambda points: np.asarray(points) * (1.0, side) + (0.0, 1.0 - side)
    scan, handle = with_a_leaf(NARROW, 1)
    low = np.array([(x, y) for x in np.arange(front + table, front + table + 0.6, 0.04) for y in np.arange(0.55, 1.45, 0.04)])
    way = [(0.35, 0.0), (0.70, 0.40), (0.78, 0.9), (0.78, 2.4)] if turns > 0 else [(0.55, 0.05), (1.10, 0.0), (1.15, -0.9), (1.15, -2.4)]
    route = resample(flip([(0.6, 1.0), *((front + x, 1.0 - y) for x, y in way)]), 0.05)
    doors = DoorPath(wall(WALL_X, 1.0, width=NARROW - 0.03), HALF_CELL)
    doors.set_path(route)
    return doors, flip(scan), flip(handle), flip(low + RNG.normal(0.0, 0.005, low.shape)), route


def looks_from(doors, robot, scan, handle, low, times=4):
    for _ in range(times):
        doors.look(robot, scan)
        doors.look_beside(robot, handle)
        path = doors.result(robot, scan, low)
    return path


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("table", [1.10, 1.25, 1.32])
def test_where_there_is_no_room_behind_the_handle_it_moves_over_and_turns_off_before_it(side, table):
    """Past the handle it came too near to the table to turn. So the door counted as blocked, and the robot stood in front of it until the mission
    gave up, although its route led away from the leaf right behind the posts (calculated drives, homes 37 and 70, 2027-01-01)."""

    doors, scan, handle, low, route = with_a_table_behind(side, table)
    path = looks_from(doors, (1.0, 1.01, 0.0), scan, handle, low)
    [p] = doors.passages
    assert p.beside(doors.limits).keys() == {(1, side)} == p.short_of and not p.passes()           # it knows the handle, and does not go past it
    assert not doors.waiting and p.fitted and 0.37 <= p.after < p.bent[1, side].begin - 0.05
    around = np.vstack([scan, low, jut_points(p.seen, p.bent)])
    assert clearance(p.used.point(p.after)[None], around) > Limits().turning_radius + Limits().margin        # there it can turn on the spot
    assert clearance(path[p.seen.local(path)[:, 0] > p.after], around) > Limits().half_width + Limits().margin
    assert np.abs(between(path, p.seen, 0.20)[:, 1]).max() < 0.015 and path[-1] == pytest.approx(route[-1])
    # And so it goes on all the way there, and while it turns.
    for along, turned in ((-0.30, 0.0), (0.0, 0.0), (0.20, 0.0), (0.35, 0.0), (p.after, -side * math.radians(40.0)), (p.after, -side * math.radians(80.0))):
        looks_from(doors, (*p.used.point(along), turned + p.used.slope(along)), scan, handle, low, 1)
        assert not doors.waiting and not p.holds_the_arms((*p.used.point(along), turned), doors.limits) or along < 0.35


@pytest.mark.parametrize("side", [1, -1])
def test_with_room_behind_the_handle_it_still_goes_past_it(side):
    doors, scan, handle, low, route = with_a_table_behind(side, 1.80)
    looks_from(doors, (1.0, 1.01, 0.0), scan, handle, low)
    [p] = doors.passages
    assert not doors.waiting and p.fitted and p.passes().keys() == {(1, side)} and p.after > p.bent[1, side].end + 0.25


@pytest.mark.parametrize("side", [1, -1])
def test_round_the_end_of_the_leaf_no_way_leads_before_the_handle(side):
    """There the door is blocked, as it always was: to the other side of the leaf it gets only behind it, and there stands the table."""

    doors, scan, handle, low, route = with_a_table_behind(side, turns=-1)
    path = looks_from(doors, (1.0, 1.01, 0.0), scan, handle, low)
    assert doors.waiting == "blocked" and not doors.passages[0].fitted and path[-1, 0] < WALL_X


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("along", [0.05, 0.30, 0.45])
def test_between_the_posts_one_answer_changes_nothing_about_passing_the_handle_or_turning_off(side, along):
    """In the middle of the bend round a handle the way behind it seems shut for one answer. It must not turn off there: an arm is beside the handle."""

    doors, scan, handle, low, route = with_a_table_behind(side, 1.80)
    looks_from(doors, (1.0, 1.01, 0.0), scan, handle, low)
    [p] = doors.passages
    near = with_a_table_behind(side, 1.10)[3]                           # somebody comes by
    robot = (*p.used.point(along), p.used.slope(along))
    path = looks_from(doors, robot, scan, handle, near, 1)
    assert p.passes().keys() == {(1, side)} and p.used.handle_behind > 0.5 and not p.turns_off and p.seen.local(path)[:, 0].max() > 0.95

    doors, scan, handle, low, route = with_a_table_behind(side, 1.25)
    looks_from(doors, (1.0, 1.01, 0.0), scan, handle, low)
    [p] = doors.passages
    robot = (*p.used.point(along), p.used.slope(along))
    path = looks_from(doors, robot, scan, handle, np.empty((0, 2)), 1)  # the L2 does not show the table once
    onward = path[p.seen.local(path)[:, 0] > p.after]
    assert p.turns_off and not p.passes() and p.after < 0.6
    if not doors.over:                                                  # on a threshold every path leads straight on for a moment
        assert clearance(onward, jut_points(p.seen, p.bent)) > Limits().turning_radius + Limits().margin      # and away from the handle


def wide_open(aside=0.50):
    """(doors, scan, handle): the leaf behind a 0.74 m door stands wide open, 0.50 m to the right of the way, with its handle 6 cm out of it."""

    along = np.arange(0.08, 0.82, 0.01)
    leaf = np.stack([WALL_X + along, np.full(len(along), 1.0 - aside)], axis=1)
    handle = np.stack([WALL_X + RNG.uniform(0.60, 0.73, 6), 1.0 - aside + RNG.uniform(0.045, 0.06, 6)], axis=1)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.71), HALF_CELL)
    doors.set_path(resample([(0.6, 1.0), (2.9, 1.0), (3.1, 2.6)], 0.05))
    return doors, np.vstack([scan_of(WALL_X, 1.0, width=0.74), leaf + RNG.normal(0.0, 0.005, leaf.shape)]), handle


def test_the_handle_of_a_leaf_that_stands_wide_open_is_known_and_does_not_bend_the_way():
    doors, scan, handle = wide_open()
    for _ in range(3):
        doors.look((1.0, 1.0, 0.0), scan)
        doors.look_beside((1.0, 1.0, 0.0), handle, scan)
    path = doors.result((1.0, 1.0, 0.0), scan)
    [p] = doors.passages
    assert not p.out and p.wide.keys() == {(1, -1)} and p.wide[1, -1].tip == pytest.approx(0.44, abs=0.012)
    assert doors.waiting == "" and np.abs(between(path, p.seen)[:, 1]).max() < 0.012
    assert not juts(p.seen, handle, Limits(), scan_of(WALL_X, 1.0, width=0.74), wide=True)          # without a leaf it is something else
    # Planned anew it is still there, although the door may lie behind the robot.
    doors.set_path(resample([(3.0, 1.0), (5.0, 1.2)], 0.05))
    before = doors._handles_near((2.8, 1.0), scan)
    assert not doors.passages and len(before) and clearance(before, handle) < 0.02
    assert not len(doors._handles_near((4.8, 1.0), scan))
    # It goes along when the localization puts itself right, and it counts no longer when somebody has moved the leaf.
    assert doors.put_right((2.8, 1.0, 0.0), (2.83, 1.02, 0.0))
    assert doors._handles_near((2.83, 1.02), scan + [0.03, 0.02]) == pytest.approx(before + [0.03, 0.02])
    assert not len(doors._handles_near((2.83, 1.02), scan_of(WALL_X, 1.0, width=0.74)))


@pytest.mark.parametrize("known", [False, True])
def test_beside_the_handle_of_a_leaf_that_stands_wide_open_it_does_not_turn_on_the_spot(known):
    """Behind the door the way goes on to the left. Turning there, the right arm swings back towards the handle, 7 cm beside it. The L2 stopped
    the robot, nothing told it why, and it stood there for good (calculated drive in the owner's lab apartment, 2026-12-25)."""

    doors, scan, handle = wide_open()
    for _ in range(3):
        doors.look((1.0, 1.0, 0.0), scan)
        doors.look_beside((1.0, 1.0, 0.0), handle if known else handle[:0], scan)
    robot = (WALL_X + 0.74, 0.91, 0.0)
    assert 0.345 < clearance(np.array([robot[:2]]), handle) < 0.375 and clearance(np.array([robot[:2]]), scan) > 0.39
    doors.set_path(resample([robot[:2], (2.8, 1.8)], 0.05))                 # planned anew: nearly straight to the left
    path = doors.result(robot, scan)
    turns = abs(math.atan2(path[4, 1] - path[0, 1], path[4, 0] - path[0, 0])) > math.radians(45.0)
    assert turns is not known and (doors.way is not None or doors.off is not None or doors.wedged) is known


def test_a_handle_that_the_l2_shows_only_behind_the_door_counts_where_the_robot_turns():
    """In front of the door the L2 had not shown it. Behind it the way went on to the left, away from it, so the robot turned on the spot, its arm
    swung towards the handle 2 cm beside it, the L2 held it, and it stood there for good (calculated drive, second home, 2026-12-25)."""

    along = np.arange(0.08, 0.82, 0.01)
    leaf = np.stack([WALL_X + along, np.full(len(along), 1.0 - 0.41)], axis=1)
    handle = np.stack([WALL_X + RNG.uniform(0.68, 0.81, 6), np.full(6, 1.0 - 0.41 + 0.055) + RNG.normal(0.0, 0.004, 6)], axis=1)
    scan = np.vstack([scan_of(WALL_X, 1.0, width=0.81), leaf + RNG.normal(0.0, 0.004, leaf.shape)])
    doors, robot = DoorPath(wall(WALL_X, 1.0, width=0.78), HALF_CELL), (WALL_X + 0.74, 1.0, 0.0)
    doors.set_path(resample([(0.6, 1.0), (2.6, 1.0), (2.9, 1.9), (3.2, 2.6)], 0.05))
    for x in (0.9, 1.1, 1.3, 2.0, 2.3, 2.6):
        doors.look((x, 1.0, 0.0), scan)
        doors.look_beside((x, 1.0, 0.0), handle[:0], scan)
        doors.result((x, 1.0, 0.0), scan)
    doors.set_path(resample([robot[:2], (2.9, 1.9), (3.2, 2.6)], 0.05))
    for seen in range(4):
        doors.look(robot, scan)
        doors.look_beside(robot, handle, scan)
        path = doors.result(robot, scan)
    turns = abs(math.atan2(path[4, 1] - path[0, 1], path[4, 0] - path[0, 0])) > math.radians(30.0)
    assert len(doors._handles_near(robot, scan)) and (doors.wedged or doors.way is not None or doors.off is not None and not turns)  # back, or out
    if doors.way is not None:
        assert doors.things[0].parts(doors.way[np.hypot(*(doors.way[:, :2] - robot[:2]).T) > 0.15]).min() > 0.03
    # 30 cm back it may turn, and the handle stays known.
    path = doors.result((WALL_X + 0.44, 1.0, 0.0), scan)
    assert not doors.wedged and doors.off is None and len(doors._handles_near((WALL_X + 0.44, 1.0, 0.0), scan))


def test_a_handle_is_forgotten_when_the_door_is_seen_without_it_but_not_from_beside_it():
    scan, handle = with_a_leaf(0.78, 1)
    doors, robot = DoorPath(wall(WALL_X, 1.0, width=0.75), HALF_CELL), (0.6, 1.0, 0.0)
    doors.set_path(STRAIGHT)
    for _ in range(3):
        doors.look(robot, scan)
        doors.look_beside(robot, handle)
        doors.result(robot, scan)
    [p] = doors.passages
    assert p.beside(doors.limits) and p.bent
    for _ in range(6):
        doors.look_beside((WALL_X + 0.4, 1.0), np.empty((0, 2)))        # beside it the robot hides it
    assert p.beside(doors.limits)
    p.out.clear()                                                       # but there it can still learn of one that stops it
    for _ in range(3):
        doors.look_beside((WALL_X + 0.4, 1.0), handle)
    assert p.beside(doors.limits)
    for _ in range(6):
        doors.look_beside(robot, np.empty((0, 2)))
    doors.result(robot, scan)
    assert not p.out and not p.bent and not doors.precise


def test_what_stands_in_the_way_is_no_handle():
    door = Door(WALL_X, 1.0, 0.0, 0.80, True)
    assert juts(door, np.array([(WALL_X + 0.5, 1.0 + 0.20), (WALL_X + 0.5, 1.0 + 0.33)]), Limits()) == {}
    assert juts(door, np.array([(WALL_X + 1.2, 1.33), (WALL_X + 0.6, 1.40), (WALL_X, 1.33)]), Limits()) == {}      # far, wide, a post
    [(where, jut)] = juts(door, np.array([(WALL_X - 0.6, 0.70), (WALL_X - 0.7, 0.72)]), Limits()).items()
    assert where == (-1, -1) and jut.tip == pytest.approx(0.28) and (jut.begin, jut.end) == pytest.approx((0.6, 0.7))


def test_the_edge_of_a_table_beside_the_line_counts_however_long_it_is():
    """The small LiDAR sees only the legs, and for the line through this door nobody else looks at the edge. Left out as furniture from 45 cm on, a
    hand with a mug touched a coffee table (calculated drive, home 1, 2026-12-30)."""

    door, edge = Door(WALL_X, 1.0, 0.0, 0.80, True), np.array([(WALL_X + x, 1.0 - 0.31) for x in np.arange(0.30, 0.95, 0.02)])
    out = {key: replace(jut, views=Limits().views) for key, jut in juts(door, edge, Limits()).items()}
    [(where, jut)] = Passage(door, out=out).beside(Limits()).items()
    assert where == (1, -1) and jut.tip == pytest.approx(0.31) and jut.end - jut.begin > 0.60


# --- back on its own way -----------------------------------------------------------------------------------------


THERE = Door(5.0, 2.0, 0.7, 0.68, True)         # in the frame of the path


def at(along, across=0.0, yaw=0.0, tight=True, **more):
    return Spot((5.0, 2.0), THERE, (along, across, yaw), tight, **more)


class Drive:
    """A robot at that door. Its wheels report what they turn, the LiDAR what is true: they need not agree."""

    def __init__(self, along=-0.5, bend=0.3):
        self.way, self.now, self.bend = WayBack(), 0.0, bend
        self.true, self.wheels, self.came = np.array([along, 0.0, 0.0]), np.array([1.0, 1.0, 2.0]), []

    def second(self, speed=0.05, turn=None, slips=False, spinning=False, tight=True):
        """One second on, 20 times the odometry, then the question of the behavior tree. slips: the robot stays where it is."""

        turn = self.bend * speed if turn is None else turn
        for _ in range(20):
            self.now += 0.05
            for pose in (self.wheels,) if slips else (self.wheels, self.true):
                pose += np.array([speed * math.cos(pose[2]), speed * math.sin(pose[2]), turn]) * 0.05
            self.way.drive(self.now, *self.wheels)
        self.came.append(tuple(self.true))
        return self.way.ask(self.now, at(*self.true, tight=tight), spinning)

    def comes(self, length=0.8):
        for _ in range(round(length / 0.05)):
            assert self.second() is None                                # it moves
        return self

    def stands(self, seconds=9, **more):
        for _ in range(seconds):
            if (back := self.second(0.0, **more)) is not None:
                return back
        return None

    def beside_its_way(self, back):
        """How far the way back is beside the way it has come, m, and its length."""

        q = THERE.local(back[:, :2])
        true = resample(np.array(self.came)[:, :2], 0.005)
        beside = np.hypot(q[:, None, 0] - true[None, :, 0], q[:, None, 1] - true[None, :, 1]).min(axis=1).max()
        return beside, float(np.hypot(*np.diff(q, axis=0).T).sum())


def test_stuck_in_a_door_it_goes_back_the_way_it_came():
    robot = Drive().comes()
    back = robot.stands()
    assert back is not None and 7.0 <= robot.now - 16.0 <= 9.0 and robot.way.going
    beside, length = robot.beside_its_way(back)
    assert beside < 0.003 and length == pytest.approx(0.30, abs=0.015)
    assert back[0] == pytest.approx([*THERE.world(*robot.true[:2]), THERE.yaw + robot.true[2]])
    # On that way at 5 cm/s, asked once a second: at least 24 cm, never more than 30.
    from_there = robot.true.copy()
    while robot.way.going:
        robot.second(-0.05)
    assert 0.24 <= math.dist(from_there[:2], robot.true[:2]) <= 0.30
    assert robot.stands() is None                                       # further back it never goes


@pytest.mark.parametrize("ends", [-0.25, 0.25, 0.45])
def test_in_a_door_too_it_first_takes_back_the_turn_that_it_has_just_made(ends):
    """30 cm behind the posts it had turned by 22 degrees on the spot, beside the open leaf. It went back so askew, came round onto its way beside the
    handle, and an arm touched that (whole software, GitHub, 2026-12-31). ends: so far behind the front of the wall it has turned, m."""

    robot = Drive(ends - 0.8, bend=0.0).comes()
    for _ in range(4):
        assert robot.second(0.0, -0.1) is None
    assert robot.stands() is not None and robot.way.turn_to == pytest.approx(THERE.yaw, abs=0.02)
    there = robot.true.copy()
    while robot.way.turn_to is not None:
        robot.second(0.0, 0.1)
    assert robot.way.going and abs(robot.true[2]) < 0.15 and math.dist(robot.true[:2], there[:2]) < 0.001
    while robot.way.going:
        robot.second(-0.05)
    assert 0.20 < there[0] - robot.true[0] <= 0.31 and abs(robot.true[1]) < 0.05


def test_the_way_back_is_the_one_the_lidar_has_seen_not_the_one_the_wheels_remember():
    """A caster at the threshold turns the robot by 9 degrees without the wheels noticing; then they turn it by 15 degrees
    that never happen. In the simulation the robot went back 25 degrees askew, with one arm against the post."""

    robot = Drive().comes()
    robot.true[2] -= math.radians(9.0)
    for _ in range(3):
        robot.second(0.0, turn=math.radians(5.0), slips=True)
    back = robot.stands()
    beside, length = robot.beside_its_way(back)
    assert beside < 0.005 and length == pytest.approx(0.30, abs=0.015)
    assert back[0] == pytest.approx([*THERE.world(*robot.true[:2]), THERE.yaw + robot.true[2]])
    # Every second afresh from where the LiDAR sees the robot now: 1 cm beside it, the way leads back to the one it came.
    robot.true[1] += 0.01
    back = robot.second(-0.05)
    q = THERE.local(back[:, :2])
    assert robot.beside_its_way(back[2:])[0] < 0.005 and q[0, 1] == pytest.approx(robot.true[1])


@pytest.mark.parametrize("believes_the_wheels", [True, False])
def test_what_the_wheels_only_spun_is_no_way(believes_the_wheels):
    """The position believes the wheels, 15 cm too far, or the back of the wall has put it right already."""

    robot = Drive(bend=0.0).comes()
    since = tuple(robot.wheels)
    for _ in range(3):
        robot.second(0.05, slips=True)
        robot.true[0] += 0.05 * believes_the_wheels
    robot.way.spun(since)
    back = robot.second(0.0, spinning=True)                             # at once, not after 8 s
    q = THERE.local(back[:, :2])
    assert robot.way.gone < 0.03 and np.hypot(*np.diff(q, axis=0).T).sum() == pytest.approx(0.30, abs=0.03)
    assert np.abs(q[:, 1]).max() < 1e-6 and q[0, 0] == pytest.approx(robot.true[0])
    track = np.array([p[1:] for p in robot.way.track])
    assert np.ptp(track[:, 0]) == pytest.approx(0.75, abs=0.03)          # without the 15 cm


def test_it_waits_for_a_fresh_measurement_and_behind_the_posts_goes_back_only_a_little():
    """The jolt smears a view, and with the old one the robot went back 9 degrees askew, 10 cm deeper than it was."""

    robot = Drive().comes()
    assert robot.way.ask(robot.now + 1.0, at(*robot.true, fresh=False), True) is None and not robot.way.going
    back = robot.way.ask(robot.now + 2.0, at(*robot.true, most=0.07), True)
    assert robot.beside_its_way(back)[1] == pytest.approx(0.07, abs=0.011) and robot.way.going
    robot.now += 2.0
    from_there = robot.true.copy()
    while robot.way.going:
        robot.second(-0.05)
    assert math.dist(from_there[:2], robot.true[:2]) < 0.11


def test_when_a_short_way_back_did_not_help_the_next_is_longer_and_never_ends_further_back_than_30_cm():
    """It saw a handle too late. Behind the threshold it went back 9 cm, four times, and never had the room to move over beside it
    (calculated drive, 2026-12-24)."""

    robot = Drive(bend=0.0).comes()
    first, reached = robot.true.copy(), []
    for _ in range(4):
        back = robot.way.ask(robot.now + 0.5, at(*robot.true, most=0.09), True)
        assert back is not None and robot.beside_its_way(back)[0] < 0.004
        while robot.way.going:
            robot.second(-0.05)
        reached.append(float(first[0] - robot.true[0]))
        while robot.true[0] < first[0] - 0.01:                          # forward again to the same place
            robot.second(0.05)
    assert reached[0] < 0.12 and all(0.23 < far <= 0.31 for far in reached[1:])
    assert robot.way.ask(robot.now + 0.5, at(*robot.true, most=0.09), True) is None                 # four tries


def test_it_only_goes_back_when_it_is_stuck_in_a_door():
    robot = Drive().comes()
    assert robot.stands(12, tight=False) is None                        # in front of the door, or waiting on purpose
    way = Drive().comes().way
    assert all(way.ask(16.0 + s, None) is None for s in range(1, 13))   # somewhere else
    way = Drive().comes().way
    way.asked_at = -30.0
    assert all(way.ask(20.0 + s, at(0.3)) is None for s in range(7))    # it has not been driving for so long
    robot = Drive().comes()
    assert all(robot.second(0.0, turn=0.2) is None for _ in range(12))  # it turns on the spot
    robot = Drive().comes()
    robot.now += 70.0
    assert robot.stands(15) is None                                     # it came more than a minute ago: who is behind it?
    assert Drive().comes(0.05).stands(20) is None                       # it has hardly come anywhere


def test_where_it_turned_on_the_spot_before_its_way_does_not_count_as_askew():
    """It turned round at the goal in the room, drove 25 cm towards the door, and an arm stood before a handle that nobody knew.
    Its way began with points from the turn, because the measured place varies by 3 cm meanwhile: after 12 cm it seemed to be
    11 degrees askew to its own way, stopped, and had no room to move over (calculated drive, 2026-12-24)."""

    robot = Drive(along=-0.90, bend=0.0)
    robot.true[2] = math.radians(150.0)
    for shift in (0.0, 0.035, -0.02, 0.03, -0.01, 0.0, 0.035, 0.0, -0.03, 0.0, 0.01, 0.0, 0.0):
        robot.true[0] = -0.90 + shift
        assert robot.second(0.0, turn=-robot.true[2] / 0.5 if robot.true[2] < 0.2 else -0.2) is None
    robot.true[:] = -0.90, 0.0, 0.0
    robot.second(0.0)
    from_there = robot.comes(0.25).true.copy()
    assert robot.stands() is not None
    while robot.way.going:
        robot.second(-0.05)
        assert math.degrees(robot.way.off[1]) < 1.0
    assert 0.20 <= math.dist(from_there[:2], robot.true[:2]) <= 0.26


def test_it_gives_up_when_something_stands_behind_it_and_after_four_tries():
    robot = Drive().comes()
    assert robot.stands() is not None
    assert next(s for s in range(1, 9) if robot.second(0.0) is None) in (3, 4) and not robot.way.going

    robot, tries = Drive(bend=0.0).comes(), 0
    while robot.stands(12) is not None:
        tries += 1
        while robot.way.going:
            robot.second(-0.05)
        for _ in range(5):                                              # and forward again to the same place
            robot.second(0.05)
    assert tries == 4


@pytest.mark.parametrize("most", [0.30, 0.03])
def test_after_going_back_it_gets_as_long_to_come_forward_as_before(most):
    """It had been in the same place 8 seconds earlier, going back. That counted as stuck, and it went back again at once: after
    3 cm four times in a row, although the stop latch opens after 2.5 s of wanting forward (simulation, 2026-12-24)."""

    robot = Drive(bend=0.0).comes()
    while robot.way.ask(robot.now, at(*robot.true, most=most)) is None:
        robot.second(0.0)
    while robot.way.going:
        robot.second(-0.05 if most > 0.1 else -0.025)
    assert robot.way.asked_since == pytest.approx(robot.now + 1.1)      # for one answer it stands, and that does not count
    assert all(robot.second(0.0) is None for _ in range(4))             # the latch opens, the controller starts gently
    assert all(robot.second(0.02) is None for _ in range(12))
    assert robot.stands() is not None                                   # and stuck once more it goes back once more


@pytest.mark.parametrize("said, goes", [("L", False), ("LL", True), ("L.L", False), ("L.LL", True), ("L L", False)])
def test_one_answer_alone_that_it_comes_too_late_does_not_send_it_back(said, goes):
    """It stood 2.8 cm beside everything, was told once that no line leads on past the handle, and went back to where it had less room. From there it
    stuck three times more (whole software, GitHub, 2027-01-01). Told twice in a row, it does not wait any longer. " ": then comes a new order."""

    robot = Drive().comes()
    for answer in said:
        robot.now += 5.0 if answer == " " else 1.3
        if answer == " ":
            continue
        robot.way.drive(robot.now, *robot.wheels)
        back = robot.way.ask(robot.now, at(*robot.true), too_late=answer == "L")
    assert (back is not None) == goes == robot.way.going


def test_while_the_protection_waits_for_data_it_is_not_stuck():
    """Nothing is in the way then. On a slow computer it went back 24 cm again and again and lost what it had gained."""

    robot = Drive().comes()

    def seconds_until_it_goes_back(held, most):
        for waited in range(1, most + 1):
            robot.now += 1.0
            robot.way.drive(robot.now, *robot.wheels)
            if robot.way.ask(robot.now, at(*robot.true), held=held) is not None:
                return waited
        return None

    assert seconds_until_it_goes_back(True, 25) is None
    assert seconds_until_it_goes_back(False, 12) in (8, 9)              # the data are back, and still it does not get on


def test_a_try_that_did_not_move_it_is_none():
    """The L2 held the robot while its data came late, and three tries went by without a centimetre. When the way was free
    again, it was no longer allowed to go back (simulation, 2026-12-24)."""

    robot = Drive().comes()
    for _ in range(4):
        assert robot.stands(12) is not None
        while robot.way.going:
            robot.second(0.0)                                           # held
    back = robot.stands(12)
    assert back is not None and robot.beside_its_way(back)[1] == pytest.approx(0.30, abs=0.04)
    for _ in range(3):
        robot.second(-0.05)
    assert robot.way.gone > 0.10


class OnTheFloor:
    """A robot away from doors, on a gentle bend. ``believed`` is what the localization makes of the turning wheels,
    ``wheels`` the odometry in a frame of its own."""

    def __init__(self, x=2.0, y=1.0, yaw=0.5):
        self.way, self.now, self.true, self.came = WayBack(), 0.0, np.array([x, y, yaw]), []
        self.believed, self.wheels = self.true.copy(), np.array([-4.0, 7.0, 2.0])

    def second(self, speed=0.05, turn=0.02, slips=False, spinning=False):
        for _ in range(20):
            self.now += 0.05
            for pose in (self.wheels, self.believed) if slips else (self.wheels, self.believed, self.true):
                pose += np.array([speed * math.cos(pose[2]), speed * math.sin(pose[2]), turn if speed else 0.0]) * 0.05
            self.way.drive(self.now, *self.wheels)
        self.came.append(tuple(self.true))
        return self.way.ask(self.now, on_the_floor(self.believed), spinning)


def test_at_the_edge_of_a_carpet_it_goes_back_but_not_from_somebody_who_stands_in_front_of_it():
    """Owner decision 2026-12-23. The wheels have run on for 15 cm and 6 degrees that the robot has not moved, and the
    caught casters have turned it by 9 degrees the other way. Then the localization puts its position right."""

    robot = OnTheFloor()
    assert all(robot.second() is None for _ in range(16))
    assert all(robot.second(0.0) is None for _ in range(14))            # it stands: somebody is in its way, it waits
    since = tuple(robot.wheels)
    for _ in range(3):
        robot.second(0.05, 0.035, slips=True)
    robot.way.spun(since)
    assert robot.second(0.0, spinning=True) is not None and robot.way.going
    robot.true[2] -= math.radians(9.0)
    robot.believed = robot.true.copy()
    way = robot.second(0.0)[:, :2]
    came = resample(np.array(robot.came)[:, :2], 0.005)
    beside = np.hypot(way[:, None, 0] - came[None, :, 0], way[:, None, 1] - came[None, :, 1]).min(axis=1)
    assert beside.max() < 0.01                                          # the way it came, not turned along with the robot
    assert np.hypot(*np.diff(way, axis=0).T).sum() == pytest.approx(0.30, abs=0.03)
    assert math.dist(way[0], robot.true[:2]) < 1e-6


@pytest.mark.parametrize("aside", [0.12, -0.12])
def test_it_stops_going_back_when_it_leaves_its_own_way(aside):
    """Its casters push it askew: 7 degrees a second, against the open door that no sensor saw behind the arm."""

    robot = OnTheFloor()
    for _ in range(16):
        robot.second()
    robot.way.spun(tuple(robot.wheels))
    robot.true[2] += 0.1                                                # it began a little askew, and that is no reason
    robot.believed = robot.true.copy()
    assert robot.second(0.0, spinning=True) is not None and robot.second(-0.05, 0.0) is not None
    there, askew = robot.true.copy(), 0
    while robot.way.going:
        robot.second(-0.05, aside)
        askew += 1
    assert askew <= 3 and math.dist(there[:2], robot.true[:2]) < 0.16


@pytest.mark.parametrize("turned, comes_back", [(0.6, True), (0.6, False), (-0.5, True)])
def test_from_a_turn_on_the_spot_it_goes_back_as_long_as_it_comes_nearer_to_its_way(turned, comes_back):
    """Beside a table it had turned by 32 degrees until its own L2 held it. Askew to its way it went back 2 cm, gave up, and stood there for good
    (calculated drive, home 6, 2026-12-29)."""

    robot = OnTheFloor()
    for _ in range(16):
        robot.second()
    for _ in range(3):                                                  # on the spot, 0.2 rad a second
        for pose in (robot.true, robot.believed, robot.wheels):
            pose[2] += turned / 3
        robot.second(0.0)
    there, on_map = robot.true.copy(), (0.0, 0.0, 0.0)
    ask = lambda: robot.way.ask(robot.now, on_the_floor(robot.believed), clear=True, on_map=None)                         # noqa: E731
    for _ in range(12):                                                 # it stands although it seems to have room: as good as wedged
        robot.second(0.0)
        if ask() is not None:
            break
    assert robot.way.going
    seconds = 0
    while robot.way.going and seconds < 16:
        askew = math.remainder(robot.true[2] - robot.way.track[-1][3], 2.0 * math.pi)
        if comes_back and robot.way.turn_to is not None:                    # it has just turned here: first it takes that back (2026-12-30)
            for pose in (robot.true, robot.believed, robot.wheels):
                pose[2] -= min(0.2, abs(askew)) * np.sign(askew)
            robot.second(0.0)
        else:
            robot.second(-0.05, -0.15 * np.sign(askew) if comes_back and abs(askew) > 0.05 else 0.0 if comes_back else 0.12)
        seconds += 1
    assert (math.dist(there[:2], robot.true[:2]) > 0.17) is comes_back and (comes_back or seconds <= 2)          # 30 cm at most


def test_who_stood_to_look_beside_a_door_has_not_been_held():
    """It had turned round in front of a bathroom door and stood for 4.4 s until the L2 had looked beside it. As soon as the way led on, that counted as being
    held: it turned back and went 28 cm back, to where it could neither turn nor go on (long drive "runde", GitHub, 2027-01-02)."""

    robot = OnTheFloor()
    for _ in range(16):
        robot.second()
    for _ in range(3):                                                  # on the spot, 0.2 rad a second
        for pose in (robot.true, robot.believed, robot.wheels):
            pose[2] += 0.2
        robot.second(0.0)

    def ask(looks):                                                     # a little more than a second later, in the order of the node
        for _ in range(20):
            robot.now += 0.051
            robot.way.drive(robot.now, *robot.wheels)
        held = robot.way.stood_for(robot.now)
        return robot.way.ask(robot.now, on_the_floor(robot.believed), clear=True, looks=looks), held

    ask(True)
    assert all(ask(True) == (None, 0.0) for _ in range(9))              # it looks, however long that takes
    told = [ask(False) for _ in range(6)]                               # from here on it is told to go on, and stands all the same
    assert [way is not None for way, _ in told].index(True) == 4 and [held for _, held in told[:4]] == [0.0, 1.0, 2.0, 3.0]


@pytest.mark.parametrize("waiting, looking, looks", [("not looked beside", 3, True), ("not looked beside", 11, False), ("blocked", 3, False), ("", 0, False)])
def test_it_looks_beside_a_door_only_as_long_as_that_takes(waiting, looking, looks):
    doors = DoorPath(np.empty((0, 2)), 0.025)
    doors.waiting, doors.looking = waiting, looking
    assert doors.looks_beside() is looks


@pytest.mark.parametrize("thing, turn, may", [
    ((0.06, -0.30), 8, True), ((0.06, -0.30), 10, False), ((0.06, -0.30), -20, True),   # ahead of its right arm: 4 cm have to be left
    ((-0.005, -0.30), 3, False), ((-0.005, -0.30), -10, True),                          # 3.8 cm: no nearer, but away from it
    ((-0.21, -0.31), 5, True), ((-0.21, -0.31), 8, False),                              # beside its rear, which swings out
])
def test_beside_what_only_the_l2_sees_it_turns_until_4_cm_are_left(thing, turn, may):
    """Owner decision 2026-12-30, docs/decisions/2026-12-30-turning-until-four-centimetres.md. Until then the L2 wanted 17 degrees more than the turn."""

    doors = DoorPath(np.zeros((0, 2)), HALF_CELL)
    assert doors._may_turn((0.0, 0.0, 0.0), math.radians(turn))         # nothing is there
    doors.alone = np.array([thing])
    assert doors._may_turn((0.0, 0.0, 0.0), math.radians(turn)) is may
    carries = DoorPath(np.zeros((0, 2)), HALF_CELL, Limits(hands=True))
    carries.alone = np.array([(0.28, -0.25)])                           # 6.6 cm ahead of its right hand: after 5 degrees less than 5 cm are left
    assert carries._may_turn((0.0, 0.0, 0.0), math.radians(1.0)) and not carries._may_turn((0.0, 0.0, 0.0), math.radians(5.0))


def test_turning_to_and_fro_in_a_tight_place_it_does_not_forget_how_it_got_in():
    """Its memory held 400 steps, and turning by 23 degrees fills it with 20 of them. After two minutes of trying it knew no way back any more, and stood there
    for good (home w5_4, a hall beside a clothes horse, whole software, GitHub, 2026-12-30)."""

    way, now = WayBack(Limits(back_to_turn=1.5)), 0.0

    def moves(x, yaw):
        nonlocal now
        now += 0.2
        way.drive(now, x, 0.0, yaw)

    for x in np.arange(0.0, 2.0, 0.01):
        moves(x, 0.0)
    for _ in range(20):
        for yaw in (*np.arange(0.0, 0.4, 0.025), *np.arange(0.4, -0.4, -0.025), *np.arange(-0.4, 0.01, 0.025)):
            moves(1.99, yaw)
    came, already = way._driven_there((0.0, 0.0, 0.0))
    assert already == 0.0 and came[0][1] == pytest.approx(1.99 - 1.6, abs=0.04) and came[-1][1] == pytest.approx(1.99)
    assert way.further_back((0.0, 0.0, 0.0))[0] == pytest.approx(1.99 - 0.30, abs=0.04)


@pytest.mark.parametrize("back, knows", [(0.08, True), (0.12, False)])
def test_a_little_beside_its_way_it_still_knows_it(back, knows):
    """It had turned by 50 degrees and gone back 8 cm like that. Then it stood 6 cm beside the way it had come, and knew none any more: from 4 cm on it
    was lost. At 9 cm it is (home w3_6 and others, whole software, GitHub, 2026-12-30)."""

    way, now, x, y = WayBack(Limits(back_to_turn=1.5)), 0.0, 0.0, 0.0
    for speed, turn, times in ((0.01, 0.0, 200), (0.0, -0.025, 35), (-0.01, 0.0, round(100 * back))):
        for _ in range(times):
            now += 0.2
            yaw = way.wheels[-1][3] + turn if way.wheels else 0.0
            x, y = x + speed * math.cos(yaw), y + speed * math.sin(yaw)
            way.drive(now, x, y, yaw)
    assert abs(y) == pytest.approx(back * math.sin(0.875), abs=0.002)
    came, already = way._driven_there((0.0, 0.0, 0.0))
    long = sum(math.dist(a[1:3], b[1:3]) for a, b in zip(came, came[1:]))
    assert already == pytest.approx(back, abs=0.02) and (long > 1.3) is knows and (knows or long < 0.02)


@pytest.mark.parametrize("held", [False, True])
def test_turned_round_at_the_end_of_its_way_it_first_takes_that_turn_back(held):
    """It had come along a sofa and turned round at the end, by 145 degrees. Its way lay ahead of it then, so it could not go back on it, tried
    that for ever, and stood there for good (GitHub, home 50, 2026-12-29)."""

    robot = OnTheFloor()
    for _ in range(16):
        robot.second()
    came = robot.true[2]

    def turns(angle):
        for pose in (robot.true, robot.believed, robot.wheels):
            pose[2] += angle
        return robot.second(0.0)

    for _ in range(12):
        turns(-0.21)
    there = robot.true.copy()
    for tried in range(4 if held else 1):
        for _ in range(12):                                             # it stands although it seems to have room: as good as wedged
            robot.second(0.0)
            if robot.way.ask(robot.now, on_the_floor(robot.believed), clear=True) is not None:
                break
        assert robot.way.going and robot.way.turns_back(robot.believed) is not None
        for _ in range(20):
            if robot.way.turn_to is None:
                break
            path = robot.way.turns_back(robot.believed)
            way = math.atan2(*(path[-1] - path[0])[::-1])
            assert abs(math.remainder(way - robot.believed[2], 2.0 * math.pi)) < 1.76 and robot.way.going
            turns(0.0 if held else 0.2)                                 # the shorter way back is the one that it came
        assert robot.way.going is not held
    if held:                                                            # four tries, and then somebody is asked for help
        for _ in range(12):
            robot.second(0.0)
            assert robot.way.ask(robot.now, on_the_floor(robot.believed), clear=True) is None
        return
    assert abs(math.remainder(robot.true[2] - came, 2.0 * math.pi)) < 0.2 and robot.way.turns_back(robot.believed) is None
    while robot.way.going:
        robot.second(-0.05, -0.02)
    assert 0.20 < math.dist(there[:2], robot.true[:2]) < 0.31


def test_it_does_not_give_up_when_it_has_just_begun_to_roll():
    """In the simulation the gate opened after 4 s, and it gave up at the next question, 4 cm further back."""

    robot = OnTheFloor(yaw=math.pi)                                     # where the heading jumps from pi to -pi
    for _ in range(16):
        robot.second()
    robot.way.spun(tuple(robot.wheels))
    robot.second(0.0, spinning=True)
    for _ in range(4):
        assert robot.second(0.0) is not None
    there = robot.true.copy()
    assert robot.second(-0.035) is not None                             # 0.7 s at 0.05 m/s
    while robot.way.going:
        back = robot.second(-0.05, -0.02)
        assert back is None or abs(math.remainder(back[-1, 2] - robot.true[2], 2.0 * math.pi)) < 0.2
    assert 0.23 < math.dist(there[:2], robot.true[:2]) < 0.31


def test_it_waits_until_the_position_is_put_right_and_then_goes_back_the_whole_way():
    """The localization sets the robot back to where it stood when its wheels began to spin; until then the gate is shut."""

    robot = OnTheFloor()
    for _ in range(16):
        robot.second(turn=0.0)
    since = tuple(robot.wheels)
    for _ in range(3):
        robot.second(0.05, 0.0, slips=True)
    assert robot.way.spun(since) == pytest.approx(robot.now - 3.0, abs=0.35)
    assert robot.second(0.0, spinning=True) is not None
    robot.second(0.0)
    robot.believed = robot.true.copy()                                  # the jump back, 15 cm
    for _ in range(4):
        back = robot.second(0.0)
        assert back is not None and math.dist(back[0, :2], robot.true[:2]) < 1e-6
        assert np.hypot(*np.diff(back[:, :2], axis=0).T).sum() == pytest.approx(0.30, abs=0.03)
    there, seconds = robot.true.copy(), 0
    while robot.way.going:
        robot.second(-0.05, 0.0)
        seconds += 1
    assert 0.23 < math.dist(there[:2], robot.true[:2]) < 0.31 and seconds < 8
    shut = OnTheFloor()                                                 # the gate stays shut: it does not wait for ever
    for _ in range(16):
        shut.second()
    shut.way.spun(tuple(shut.wheels))
    shut.second(0.0, spinning=True)
    assert next(s for s in range(1, 20) if shut.second(0.0) is None) in (8, 9)
    assert shut.second(0.0, spinning=True) is not None                  # but it still knows the way for the next time


def test_the_way_it_came_stays_known_from_the_door_to_the_floor_and_back():
    robot, way, now = [], WayBack(), 0.0
    for along in np.arange(0.30, 1.001, 0.05):                          # straight out of the door; after 0.65 m it is at no door
        now += 1.0
        pose = (*map(float, THERE.world(along, 0.02)), THERE.yaw)
        robot.append(pose)
        way.drive(now, *pose)
        assert way.ask(now, at(along, 0.02) if along < 0.66 else on_the_floor(pose)) is None
        if 0.66 < along < 0.72:
            back = way.ask(now + 0.1, on_the_floor(pose), True)         # its wheels spin 2 cm behind the end of the door
            assert np.hypot(*np.diff(back[:, :2], axis=0).T).sum() == pytest.approx(0.30, abs=0.03)
            assert np.abs(THERE.local(back[:, :2])[:, 1] - 0.02).max() < 1e-6 and back[-1, 2] == pytest.approx(THERE.yaw)
            way.stuck_at, way.tries = None, []
    assert len(way.track) == len(robot)
    way.ask(now + 1.0, at(1.0, 0.02))                                   # and seen from the door again
    assert np.array(way.track)[:, 1] == pytest.approx(np.arange(0.30, 1.001, 0.05), abs=1e-6)


def test_between_the_posts_it_waits_for_a_fresh_measurement_but_not_for_ever():
    robot = Drive().comes()
    assert at(0.2).between_the_posts and not at(0.5).between_the_posts and not on_the_floor((0.2, 0.0, 0.0)).between_the_posts
    stale = at(*robot.true, fresh=False)
    assert robot.way.ask(robot.now + 1.0, stale, True) is None and robot.way.soon(robot.now + 1.0)
    assert all(robot.way.ask(robot.now + s, stale, True) is None for s in (2.0, 3.0, 4.0, 5.0, 6.5))
    assert not robot.way.soon(robot.now + 6.5)                          # now it is said that the wheels spin
    assert robot.way.ask(robot.now + 7.0, at(*robot.true), True) is not None
    robot = Drive().comes()
    robot.way.ask(robot.now + 1.0, stale, False)
    assert not robot.way.soon(robot.now + 1.0)                          # it is not stuck


def test_the_wheels_begin_to_spin_when_they_turn_again_not_when_the_robot_came_there():
    robot = OnTheFloor()
    for _ in range(16):
        robot.second(turn=0.0)
    since = tuple(robot.wheels)
    for _ in range(20):
        robot.second(0.0)                                               # it waits there for 20 s
    left = robot.now
    for _ in range(2):
        robot.second(0.05, 0.0, slips=True)
    assert robot.way.spun(since) == pytest.approx(left, abs=0.4)


def test_a_new_drive_may_try_again_and_a_place_far_away_is_no_way():
    robot, tries = OnTheFloor(), 0
    for _ in range(12):
        robot.second(turn=0.0)
    for _ in range(40):
        if robot.second(0.0, spinning=True) is not None:
            tries += 1
            while robot.way.going:
                robot.second(-0.05, 0.0)
            for _ in range(5):
                robot.second(0.05, 0.0)
    assert tries == 4
    robot.now += 5.0                                                    # the next mission, from the same place
    for _ in range(3):
        robot.second(0.05, 0.0)
    assert robot.second(0.0, spinning=True) is not None
    carried = OnTheFloor()
    for _ in range(12):
        carried.second()
    carried.believed += (0.8, 0.0, 0.0)
    assert carried.second(0.0, spinning=True) is None and len(carried.way.track) == 1


def test_four_tries_at_one_place_whether_it_is_seen_from_the_door_or_not():
    """A carpet begins right behind the door: now the door is measured, now the localization has to do."""

    robot, tries = Drive(along=0.3).comes(0.4), []
    def ask(on_the_floor_):
        pose = (*map(float, THERE.world(*robot.true[:2])), THERE.yaw + robot.true[2])
        robot.now += 1.0
        return robot.way.ask(robot.now, on_the_floor(pose) if on_the_floor_ else at(*robot.true), True)

    for floor in (False, True, False, True, False, True):
        tries.append(ask(floor) is not None)
        robot.way.stuck_at = None                                       # it has gone back and come again
    assert tries == [True, True, True, True, False, False]


def test_where_the_robot_is_at_a_door_and_where_it_may_go_back():
    doors, scan = narrow_door()
    doors.set_path(slanted())
    doors.result((1.0, 0.7, 0.0), scan)
    assert doors.waiting and doors.spot((1.5, 1.0, 0.0)) is None
    doors.look((1.0, 0.7), scan)
    doors.result((1.0, 0.7, 0.0), scan)
    spot = doors.spot((1.7, 1.0, 0.1))
    assert spot.tight and spot.place == pytest.approx((WALL_X, 1.0), abs=0.1)
    assert spot.pose == pytest.approx((-0.3, 0.0, 0.1), abs=0.06) and spot.door.world(*spot.pose[:2]) == pytest.approx((1.7, 1.0))
    assert not doors.spot((0.7, 1.0, 0.0)).tight and not doors.spot((1.7, 1.3, 0.0)).tight and doors.spot((0.2, 1.0, 0.0)) is None
    # On the threshold all the way, behind it not back onto it, and with the arms just out of the posts not back in between.
    for along, most in ((0.20, 0.30), (0.33, 0.06), (0.45, 0.08), (0.60, 0.23)):
        assert doors.spot((*doors.passages[0].seen.world(along), 0.0)).most == pytest.approx(most), along
    assert doors.where((1.7, 1.0, 0.0), True).in_a_door and doors.where((0.2, 1.0, 0.0)).place is None
    doors.passages[0].fresh = False                                     # it cannot be measured just now
    assert doors.where((1.9, 1.0, 0.0), True).in_a_door                 # between the posts it waits for that
    assert doors.where((1.5, 1.0, 0.0), True).place is None and doors.where((1.5, 1.0, 0.0)).place is not None
    behind = doors.where((*doors.passages[0].seen.world(0.45), 0.0), True)
    assert behind.place is None and behind.most == pytest.approx(0.08)  # by the localization alone no further back into the door
    wide = DoorPath(wall(WALL_X, 1.0), HALF_CELL)
    wide.set_path(slanted())
    wide.look((1.0, 0.7), scan_of(WALL_X, 1.0))
    wide.result((1.0, 0.7, 0.0), scan_of(WALL_X, 1.0))
    assert wide.passages[0].fitted and wide.spot((1.7, 1.0, 0.0)).tight and not wide.spot((1.4, 1.0, 0.0)).tight


def test_on_the_way_back_through_the_same_door_the_handle_is_already_known():
    scan, handle = with_a_leaf(0.68, 1)
    doors, there = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), (0.92, 1.0, 0.0)
    doors.set_path(STRAIGHT)
    for _ in range(3):
        doors.look(there, scan)
        doors.look_beside(there, handle)
        doors.result(there, scan)
    doors.set_path(STRAIGHT[::-1])
    [p] = doors.passages
    known = p.beside(doors.limits)[-1, -1]                              # now in front of the door and on the right
    scan, _ = with_a_leaf(0.68, 1, seen_from=1.0)
    doors.look((3.3, 1.0, math.pi), scan)
    seen = juts(p.seen, handle, doors.limits)[-1, -1]                   # measured from the other face of the wall
    assert (known.tip, known.begin, known.end) == pytest.approx((seen.tip, seen.begin, seen.end), abs=0.02)
    doors.result((3.3, 1.0, math.pi), scan)
    assert p.fitted and p.used.before == pytest.approx(0.075, abs=0.02)


@pytest.mark.parametrize("deeper", [-0.03, 0.03, 0.10])
def test_from_its_goal_right_behind_a_door_it_goes_out_through_the_same_door_again(deeper):
    """The goal lay 1 m behind the wall, and the next one behind the same door. The first 10 cm of the path led a little deeper into the room.
    So the robot seemed to be on its way in still, the door was not known in the other direction, and it followed the planner's path to the
    wall beside it (1 of 32 calculated drives, 2026-12-26)."""

    scan, handle = with_a_leaf(0.68, 1)
    doors, there = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), (0.92, 1.0, 0.0)
    doors.set_path(STRAIGHT, there, scan)
    for _ in range(3):
        doors.look(there, scan)
        doors.look_beside(there, handle)
        doors.result(there, scan)
    behind, _ = with_a_leaf(0.68, 1, seen_from=1.0)
    for x in np.arange(1.0, 3.001, 0.1):
        doors.look((x, 1.0, 0.0), scan if x < 1.9 else behind)
        doors.result((x, 1.0, 0.0), scan if x < 1.9 else behind)
    assert not doors.passages[0].passed                                     # so far it would go straight on
    robot = (3.0, 1.02, math.pi - 0.1)
    out = resample([robot[:2], (3.0 + deeper, 0.92), (2.8, 0.75), (2.4, 0.70), (2.0, 1.0), (0.5, 1.0)], 0.015)
    doors.set_path(out, robot, behind)
    assert [math.cos(p.door.yaw) < -0.99 for p in doors.passages] == [True]
    for _ in range(3):
        doors.look(robot, behind)
        path = doors.result(robot, behind)
    [p] = doors.passages
    assert p.fitted and not doors.waiting and p.used.before == pytest.approx(0.075, abs=0.02)     # past the handle, now to the right of it
    ahead = path[(path[:, 0] < 2.75) & (path[:, 0] > 1.5)]
    assert clearance(ahead[ahead[:, 0] > 2.5], handle) > 0.335 and np.abs(ahead[ahead[:, 0] < 2.2, 1] - 1.0).max() < 0.02


def driven_in(behind, map_off=0.0):
    """(doors, robot, scan): through a narrow door with its leaf open behind the wall, until the axle is so far behind the front of that.
    ``map_off``: so much further on the map draws the wall."""

    front, (before, handle) = WALL_X - 0.05, with_a_leaf(0.68, 1)
    after, _ = with_a_leaf(0.68, 1, seen_from=1.0)
    doors = DoorPath(wall(WALL_X + map_off, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT, (0.92, 1.0, 0.0), before)
    for x in np.r_[0.92, 0.92, np.arange(0.92, front + behind, 0.08), front + behind]:
        line = doors.passages[0].used                                       # on the line past the handle, and along it
        robot = (float(x), 1.0, 0.0) if line is None else (*line.point(x - front), line.door.yaw + line.slope(x - front))
        scan = before if x < WALL_X else after
        doors.look(robot, scan)
        doors.look_beside(robot, handle, scan)
        doors.result(robot, scan)
    return doors, robot, scan


@pytest.mark.parametrize("behind", [0.10, 0.20, 0.35, 0.50])
def test_sent_back_between_the_posts_it_goes_on_through_the_door_and_turns_round_behind_it(behind):
    """Somebody had stopped it in the kitchen door and sent it back to the hall. It cannot turn there, and the path back knew no door: the
    motion gate held it between the posts until the mission gave up (7 of 30 calculated drives, 2026-12-26)."""

    doors, robot, scan = driven_in(behind)
    back = resample([robot[:2], (1.2, 1.0), (0.5, 1.4)], 0.05)
    doors.set_path(back, robot, scan)
    for _ in range(2):
        doors.look(robot, scan)
        path = doors.result(robot, scan)
    door, turns_from = doors.turns_behind
    [p] = doors.passages
    assert p.fitted and p.door.yaw == pytest.approx(0.0, abs=0.05) and not doors.waiting and turns_from == pytest.approx(0.43, abs=0.03)
    assert doors.side_margin(robot) == pytest.approx(0.005, abs=0.001)      # so the motion gate lets it pass there, 1 degree askew with 5.2 mm
    ahead = path[int(np.hypot(*(path - robot[:2]).T).argmin()):]
    end = door.local(ahead[-1:])[0]
    assert np.diff(ahead[:, 0]).min() > -0.01 and 0.75 < end[0] < 1.7 and abs(end[1]) < 0.12
    assert not doors.plan_anew(robot, scan, 0.0)                            # no room here
    there = (*(ahead[-1] - (0.15, 0.0)), 0.0)                               # the controller calls a goal reached 0.15 m before it
    assert clearance(np.array([there[:2]]), scan) > 0.38 and doors.plan_anew(there, scan, 1.0)
    # The planner answers from there: back through the door, which it now knows from this side.
    doors.set_path(resample([there[:2], (2.6, 0.9), (WALL_X, 1.0), (0.5, 1.4)], 0.05), there, scan)
    assert doors.turns_behind is None and [math.cos(p.door.yaw) < -0.99 for p in doors.passages] == [True]


@pytest.mark.parametrize("map_off, behind", [(-0.025, 0.03), (-0.025, 0.04), (-0.015, 0.04)])
def test_sent_back_right_behind_the_front_of_the_wall_it_only_comes_out_backwards(map_off, behind):
    """So near to the middle of the wall the door counted as one that still lies ahead on the way back. There it was blocked, for the robot looks
    the other way and cannot turn. It went back 24 cm all the same, then the door told it to go straight on over the threshold, back into it,
    and so for 5 minutes (whole software, GitHub, 2026-12-27; 5 of 60 calculated stops 3 to 7 cm behind the front)."""

    doors, robot, scan = driven_in(behind, map_off)
    for robot, scan in ((robot, scan), ((robot[0] - 0.24, *robot[1:]), with_a_leaf(0.68, 1)[0])):
        x, y = robot[:2]
        doors.set_path(resample([(x, y), (x - 0.1, 1.03), (1.3, 1.6)], 0.05), robot, scan)
        for _ in range(3):
            doors.look(robot, scan)
            path = doors.result(robot, scan)
        assert doors.turns_behind is None and doors.passages == [] and not doors.waiting and not doors.over
        ahead = path[int(np.hypot(*(path - (x, y)).T).argmin()):]
        assert ahead[:, 0].max() < x + 0.01                                 # not back into the door


def test_only_where_it_cannot_turn_round_does_it_go_on_through_the_door_first():
    doors, robot, scan = driven_in(0.20)
    on = resample([robot[:2], (3.2, 1.0), (4.0, 1.5)], 0.05)
    doors.set_path(on, robot, scan)                                         # the next goal lies further on
    assert doors.turns_behind is None
    for behind in (-0.60, -0.05, 0.03):                                     # in front of the door there is room, and 30 cm further back as well
        doors, robot, scan = driven_in(behind)
        doors.set_path(resample([robot[:2], (0.5, 1.4)], 0.05), robot, scan)
        assert doors.turns_behind is None
    doors, robot, scan = driven_in(0.20)                                    # somebody stands behind the door
    person = np.array([WALL_X + 0.75, 1.0]) + 0.18 * np.array([(math.cos(a), math.sin(a)) for a in np.linspace(0, 6.2, 40)])
    doors.set_path(resample([robot[:2], (1.2, 1.0), (0.5, 1.4)], 0.05), robot, np.vstack([scan, person]))
    if doors.turns_behind is not None:                                      # then only as far as beyond that person, and the door rule says blocked
        doors.look(robot, np.vstack([scan, person]))
        doors.result(robot, np.vstack([scan, person]))
        assert doors.waiting == "blocked"


@pytest.mark.parametrize("deep", [0.10, 0.24])
def test_the_far_edge_of_the_wall_is_no_handle(deep):
    """Two noisy looks of the L2 showed it 5 cm behind the wall and 4 cm in the way. On the way back it lay 5 cm in front of the wall, which
    then counted as the leaf that it stands out of, so it was never forgotten. The way past it led 2 cm beside the middle of the door,
    and there the motion gate stopped the robot seven times, until the mission gave up (whole software, GitHub, 2026-12-26)."""

    front, back = scan_of(WALL_X, 1.0, width=0.68), scan_of(WALL_X, 1.0, width=0.68, seen_from=1.0)
    edge = np.array([(WALL_X - 0.05 + deep + away, 1.0 - 0.30) for away in (0.055, 0.06, 0.065)])
    doors, there = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), (1.75, 1.0, 0.0)
    doors.set_path(STRAIGHT)
    doors.look((0.92, 1.0, 0.0), front)
    [p] = doors.passages
    p.back = p.frame = deep
    for _ in range(3):
        doors.look_beside(there, edge, front)
    assert not p.out
    doors.set_path(STRAIGHT[::-1])
    for _ in range(3):
        doors.look((3.3, 1.0, math.pi), back)
        doors.look_beside((3.3, 1.0, math.pi), np.empty((0, 2)), back)
        doors.result((3.3, 1.0, math.pi), back)
    [p] = doors.passages
    assert p.fitted and not p.beside(doors.limits) and p.used.before == pytest.approx(0.0, abs=0.005)


def test_stuck_in_a_door_for_the_second_time_it_looks_again_for_handles():
    """Something that it once took for a handle, and that no look shows any more, must not keep it out of a room for ever."""

    scan, handle = with_a_leaf(0.68, 1)
    doors, there = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), (1.70, 1.0, 0.0)
    doors.set_path(STRAIGHT)
    doors.with_l2 = True
    for _ in range(4):
        doors.look((0.92, 1.0, 0.0), scan)
        doors.look_beside((0.92, 1.0, 0.0), handle, scan)
    [p] = doors.passages
    p.out[-1, 1] = Jut(0.30, 0.30, 0.30, 4)                             # this one is not there
    doors.handles = [(p.door, dict(p.out), 0.10)]
    for stuck in (1, 2):
        assert (-1, 1) in p.beside(doors.limits)
        doors.look(there, scan)
        doors.start_again()
        doors.set_path(STRAIGHT + (0.0, 0.001 * stuck))                 # planned anew every second
        [p] = doors.passages
        assert bool(p.beside(doors.limits)) == (stuck == 1)
    assert p.handle_unknown(doors.limits)                               # it waits until the L2 has looked again
    for _ in range(3):
        doors.look((1.45, 1.0, 0.0), scan)
        doors.look_beside((1.45, 1.0, 0.0), handle, scan)
    assert set(p.beside(doors.limits)) == {(1, 1)} and not p.handle_unknown(doors.limits)


@pytest.mark.parametrize("behind", [-0.03, 0.02, 0.08, 0.15, 0.30, 0.45, 0.60])
def test_begun_anew_in_the_middle_of_a_door_it_measures_it_from_there(behind):
    """This program had crashed, or somebody had driven the robot into the door. The LiDAR sees the back of the wall there, or no side of
    it at all. Taken for its front, the handle was 10 cm nearer than it seemed, and the robot stood in front of it until the mission gave up
    (whole software, GitHub, 2026-12-26). More than 20 cm behind the front the door was never measured."""

    leaf, handle = with_a_leaf(0.68, 1)
    leaf = leaf[(leaf[:, 0] > WALL_X + 0.10) & (np.abs(leaf[:, 1] - 1.34) < 0.03)]
    scan = scan_of(WALL_X, 1.0, width=0.68, seen_from=1.0)
    if behind < 0.05:                                                   # the LiDAR, 0.07 m ahead of the axle, is between the posts itself
        scan = scan[np.abs(scan[:, 1] - 1.0) < 0.36]
    scan, front, robot = np.vstack([scan, leaf]), WALL_X - 0.05, (WALL_X - 0.05 + behind, 1.0, 0.0)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.with_l2 = True
    for replanned in range(3):                                          # three plans, two answers each, from where the robot stands
        doors.set_path(resample([robot[:2], (4.0, 1.0)], 0.05) + (0.0, 0.0001 * replanned), robot, scan)
        for _ in range(2):
            doors.look(robot, scan)
            doors.look_beside(robot, handle, scan)
            doors.result(robot, scan)
        if behind < 0.45:                                               # further on its own arm is at the handle
            assert doors.waiting == ""
    [p] = [p for p in doors.passages if not p.passed]
    assert p.seen.x == pytest.approx(front, abs=0.02) and p.seen.y == pytest.approx(1.0, abs=0.012) and doors.waiting != "not measured"
    if behind < 0.45:                                                   # further on its own arm hides the handle
        assert [jut.begin for (where, _), jut in p.beside(doors.limits).items() if where > 0] == [pytest.approx(handle[:, 0].min() - front, abs=0.035)]


@pytest.mark.parametrize("off", [-0.06, -0.03, 0.03])
def test_begun_anew_behind_the_wall_it_takes_its_back_for_the_back_wherever_the_position_puts_it(off):
    """The position on the map was 6 cm off. So the back of the wall seemed to lie in front of its middle and was taken for the front."""

    leaf, handle = with_a_leaf(0.68, 1)
    leaf = leaf[(leaf[:, 0] > WALL_X + 0.10) & (np.abs(leaf[:, 1] - 1.34) < 0.03)]
    scan, robot = np.vstack([scan_of(WALL_X, 1.0, width=0.68, seen_from=1.0), leaf]) + (off, 0.0), (WALL_X + 0.40 + off, 1.0, 0.0)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.62), HALF_CELL)
    doors.set_path(resample([robot[:2], (4.0, 1.0)], 0.05), robot, scan)
    doors.look(robot, scan)
    [p] = [p for p in doors.passages if not p.passed]
    assert p.back >= 0.10 and WALL_X - 0.05 + off - 0.07 < p.seen.x < WALL_X - 0.05 + off + 0.02 and p.seen.y == pytest.approx(1.0, abs=0.015)


def test_begun_anew_in_a_door_with_a_post_behind_its_own_strut_it_goes_on_all_the_same():
    """25 cm deep the strut hides the edge of a post: the door looked 13 cm wider than on the map, that was not believed, and the robot
    stood there until the mission gave up (whole software, 2026-12-26). The map tells on which side that is."""

    leaf, handle = with_a_leaf(0.68, 1)
    leaf = leaf[(leaf[:, 0] > WALL_X + 0.10) & (np.abs(leaf[:, 1] - 1.34) < 0.03)]
    walls = scan_of(WALL_X, 1.0, width=0.68, seen_from=1.0)
    hidden = np.vstack([walls[(walls[:, 1] > 1.0) | (walls[:, 1] < 1.0 - 0.44)], leaf])
    doors, robot = DoorPath(wall(WALL_X, 1.0, width=0.61), HALF_CELL), (WALL_X + 0.25, 1.0, 0.0)
    doors.with_l2 = True
    for replanned in range(3):
        doors.set_path(resample([robot[:2], (4.0, 1.0)], 0.05) + (0.0, 0.0001 * replanned), robot, hidden)
        doors.look(robot, hidden)
        doors.look_beside(robot, handle, hidden)
        path = doors.result(robot, hidden)
    [p] = [p for p in doors.passages if not p.passed]
    assert doors.waiting == "" and math.dist(path[-1], (4.0, 1.0)) < 0.05
    assert p.seen.width == pytest.approx(0.70, abs=0.03) and p.seen.y == pytest.approx(1.0, abs=0.02) and p.seen.x == pytest.approx(WALL_X - 0.05, abs=0.02)
    assert doors.margin_to_tell(robot) == pytest.approx(0.01, abs=0.006)


@pytest.mark.parametrize("gap", [0.632, 0.70, 0.85])
@pytest.mark.parametrize("away, looks", [(0.53, -90.0), (0.45, -60.0), (0.53, 0.0), (0.36, 90.0), (0.30, 90.0)])
def test_with_a_table_behind_or_in_front_of_it_the_robot_stands_in_no_door(gap, away, looks):
    """With its back to the kitchen table it took the gap between the legs, 0.5 m away, for a door in which it stood, too narrow for it,
    and waited until the mission gave up (1 of 40 calculated drives, 2026-12-26). It has not come through there: nothing stands beside it.
    looks: +90 degrees with its nose to the table, as after the mission "to the table"; the way leads away from there."""

    legs = lambda step: np.array([(side * (gap / 2 + a), b) for side in (1, -1) for a in np.arange(0.0, 0.051, step) for b in np.arange(0.0, 0.051, step)])  # noqa: E731
    wall_ = np.array([(x, 0.70) for x in np.arange(-1.5, 1.5, 0.05)])
    scan = np.vstack([legs(0.01), wall_]) + RNG.normal(0.0, 0.004, (len(legs(0.01)) + len(wall_), 2))
    doors, robot = DoorPath(np.vstack([legs(0.05) + (HALF_CELL, 0.0) * np.sign(legs(0.05)[:, :1]), wall_]), HALF_CELL), (0.0, -away, math.radians(looks))
    path = resample([robot[:2], (0.0, -away - 0.40), (-0.6, -away - 0.80), (-2.5, -away - 0.80)], 0.05)
    assert doors_on(np.vstack([[(0.0, 0.40)], path]), doors.walls, HALF_CELL)                                             # it does look like one
    for replanned in range(3):
        doors.set_path(path + (0.0, 0.0001 * replanned), robot, scan)
        doors.look(robot, scan)
        doors.result(robot, scan)
        assert doors.passages == [] and doors.waiting == "" and not doors.inside


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("ends, dark", [(0.74, 0.0), (0.74, 0.06), (0.74, 0.15), (0.80, 0.0)])
def test_a_handle_is_supposed_at_the_free_end_of_the_leaf_even_if_the_robot_itself_hides_that_end(ends, dark, side):
    """One of the struts of the ring hid the last 6 cm of the leaf of the bathroom door. The handle was supposed 8 cm too near to the wall, and
    from place to place somewhere else, up to 15 cm (whole software and calculated drives, 2026-12-28). ends: where the leaf really ends;
    where the robot sees past it, that counts. dark: so much of the leaf before its end nobody sees, nor what is behind the next 25 cm."""

    door, robot = Door(WALL_X - 0.05, 1.0, 0.0, 0.68), np.array([WALL_X - 0.45, 1.0, 0.2 * side])
    away = np.arange(0.06, ends - dark, 0.01)
    leaf = np.stack([WALL_X - 0.05 - away, 1.0 + side * (0.34 + RNG.normal(0.0, 0.005, len(away)))], axis=1)
    beyond = behind_the_leaf(robot, WALL_X - 0.05 - np.arange(ends + (0.20 if dark else 0.005), 1.6, 0.01), 1.0 + side * 0.34, 1.0 + side * 1.34)
    eye, scan = robot[:2] + EYE * np.array([math.cos(robot[2]), math.sin(robot[2])]), np.vstack([leaf, beyond])
    q = door.local(where_handles_are(door, scan, Limits(), {}, eye)) * (-1.0, side)
    assert ends - 0.23 < q[:, 0].min() < ends - 0.16 and ends - 0.06 < q[:, 0].max() < ends + 0.01      # it is from 0.17 to 0.04 before the end
    assert np.all(np.abs(q[:, 1] - 0.28) < 0.01)
    # Nothing is supposed where the L2 has shown the whole handle. But the 4 cm that it remembered were only a piece.
    for begin, end, supposed in ((ends - 0.18, ends - 0.05, 0), (ends - 0.16, ends - 0.12, len(q))):
        assert len(where_handles_are(door, scan, Limits(), {(-1, side): Jut(0.285, begin, end, 4)}, eye)) == supposed


@pytest.mark.parametrize("seen_beyond, drawn_from, supposed", [(0.60, None, False), (0.0, (-0.7, 0.7), False), (0.0, (0.0, 0.7), True), (0.0, None, True)])
@pytest.mark.parametrize("side", [1, -1])
def test_a_wall_that_goes_on_through_the_opening_is_no_leaf(side, seen_beyond, drawn_from, supposed):
    """The wall of a hall ended at the door of the next room, 0.8 m in front of a narrow place, and passed for its open leaf. The handle supposed on it
    closed a gap of 71 cm beside a laundry basket (home w3_4, whole software, 2026-12-30). seen_beyond: so far behind the opening the small LiDAR
    sees that wall. drawn_from: from there to there the map draws it, 5 cm off, m behind the opening. A leaf begins at the opening."""

    def line(x0, x1, off):
        x = np.arange(x0, x1, 0.01)
        return np.stack([WALL_X + x, np.full(len(x), 1.0 + side * (0.42 - off))], axis=1)

    door = Door(WALL_X, 1.0, 0.0, 0.84)
    scan = np.vstack([line(-0.80, 0.0, 0.0), line(0.0, seen_beyond, 0.0)]) + RNG.normal(0.0, 0.003, (80 + round(100 * seen_beyond), 2))
    walls = np.empty((0, 2)) if drawn_from is None else line(-drawn_from[1], -drawn_from[0], 0.05)[::4]
    eye = np.array([WALL_X - 1.0, 1.0])
    assert (len(where_handles_are(door, scan, Limits(), {}, eye, walls)) > 0) == supposed


@pytest.mark.parametrize("wall_at, further_in, supposed", [(0.42, 0.0, True), (0.42, 0.12, False), (0.84, 0.0, False)])
def test_the_side_of_a_basket_is_no_leaf(wall_at, further_in, supposed):
    """A laundry basket stood in a hall 1.15 m wide, new since the map was made. The gap of 71 cm beside it was measured like a door, and its side passed
    for an open leaf with a handle: for the gap itself, and for the narrow place behind it, although it stood 12 cm further in than the shelf there
    (home w3_4, whole software, 2026-12-30). A leaf hangs at the post, and the post is a wall of the map. wall_at: m from the middle."""

    door, eye = Door(WALL_X, 1.0, 0.0, 0.84), np.array([WALL_X - 1.0, 1.0])
    along = np.arange(-0.75, -0.06, 0.01)
    scan = np.stack([WALL_X + along, np.full(len(along), 1.42 - further_in)], axis=1) + RNG.normal(0.0, 0.003, (len(along), 2))
    walls = np.stack([WALL_X + np.arange(0.0, 0.15, 0.05), np.full(3, 1.0 + wall_at)], axis=1)
    beyond = behind_the_leaf(np.array([*eye, 0.0]), WALL_X - 0.75 - np.arange(0.01, 0.6, 0.01), 1.42 - further_in, 2.0)
    assert (len(where_handles_are(door, np.vstack([scan, beyond]), Limits(), {}, eye, walls)) > 0) == supposed


@pytest.mark.parametrize("back, aside, askew, short, shown, piece", [
    (0.37, 0.006, 13.0, 0.0, 4, ()), (0.40, 0.012, 13.0, 0.010, 4, ()), (0.37, 0.006, 13.0, 0.0, 1, ()), (0.37, 0.006, 13.0, 0.0, 0, ()),
    (0.40, 0.012, 13.0, 0.0, 0, ()), (0.40, 0.012, 13.0, 0.025, 4, ()), (0.40, 0.012, 13.0, 0.0, 4, (0.62, 0.66)), (0.40, 0.012, 13.0, 0.0, 0, (0.62, 0.66)),
    (0.37, 0.012, 8.0, 0.0, 4, (0.62, 0.66)), (0.37, 0.012, 8.0, 0.0, 0, ()), (0.42, 0.007, -12.0, 0.0, 4, (0.61, 0.70)), (0.42, 0.007, -12.0, 0.0, 0, ())])
@pytest.mark.parametrize("side", [1, -1])
def test_rolled_back_beside_the_handle_and_askew_it_first_goes_on_a_little_and_then_turns(side, back, aside, askew, short, shown, piece):
    """Somebody had rolled it out of the door again, 40 cm back and 13 degrees askew, an arm 1.5 cm beside the handle of the open leaf. In
    front of a door it stands straight, so nobody looked, and it turned on the spot: past the handle at 3 mm (4 of 12 drives on GitHub,
    2026-12-26). short: the L2 shows the handle so much shorter than it is. With a fixed limit of 1 cm it then turned all the same.
    shown: so many views show the handle at all. Beside an arm the filter of the L2 leaves it out, and the arm hides it: with one view or
    none it turned on the spot as before, past the handle at 2.7 mm (whole software, 2026-12-26). But the small LiDAR sees the leaf.
    piece: only that much of its 13 cm has the L2 shown, and a strut of the robot hides the last 6 cm of the leaf from the small LiDAR. Then it
    turned on the spot once more, past the handle at 3.4 and 5.4 mm (whole software, 2026-12-28). askew: in degrees, towards the handle. Turned
    away from it a turn on the spot touches the handle, in 2 of 132 calculated drives, and beside it at 1 cm it came nearer than it stood.
    And it turns all the way: 6 degrees too early led it 9 mm out of the middle towards the leaf, and there the motion gate shuts."""

    scan, handle = with_a_leaf(0.68, -1)
    if piece:
        scan, handle[:, 0] = scan[(scan[:, 0] > WALL_X - 0.71) | (scan[:, 1] < 1.25)], WALL_X - np.linspace(*piece, len(handle))
    scan, handle = ((p - (0.0, 1.0)) * (1.0, side) + (0.0, 1.0) for p in (scan, handle))
    doors, robot = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), np.array([WALL_X - 0.05 - back, 1.0 - aside * side, math.radians(askew) * side])
    scan = np.vstack([scan, behind_the_leaf(robot, WALL_X - np.arange(0.99 if piece else 0.78, 1.6, 0.01), 1.0 + side * 0.34, 1.0 + side * 1.2)])
    doors.set_path(STRAIGHT, robot)
    for look in range(4):
        doors.look(robot, scan)
        doors.look_beside(robot, handle if look < shown else np.empty((0, 2)), scan)
    [p] = doors.passages
    known = jut_points(p.seen, p.beside(doors.limits))
    assert len(known) or shown < 2
    if shown < 2 or piece:
        known = np.array([(WALL_X - away, 1.0 + side * across) for away in np.arange(0.60, 0.731, 0.005) for across in (0.285, 0.315)])
    p.out = {key: replace(jut, tip=jut.tip + short) for key, jut in p.out.items()}
    room = lambda: float(Room(known, *robot[:2]).at(robot[None], UP_THERE).min())                                          # noqa: E731
    # It does not know to a millimetre where a handle is that nobody has seen, or not all of it.
    began, turned, out, least = room(), [], 0.0, 0.015 if shown > 1 and not piece else 0.008
    assert len(known) and 0.008 < began < (0.025 if askew > 0 else 0.060)
    for _ in range(5):                                                  # seconds
        path = doors.result(robot, scan)
        turn = float(towards(robot[None], path, 0.20)[0])
        turned.append(abs(turn) > 0.10 and not doors.inside)
        for _ in range(20):
            turn = float(towards(robot[None], path, 0.20)[0])
            ahead, round_ = (0.0, math.copysign(0.15, turn)) if turned[-1] and abs(turn) > 0.10 else (0.05, 0.5 * turn)     # Door in nav2.yaml
            robot += np.array([ahead * math.cos(robot[2]), ahead * math.sin(robot[2]), round_]) * 0.05
            out = max(out, side * (robot[1] - 1.0))
            assert room() > min(began - 0.003, least), turned
    assert not turned[0] and (any(turned) or abs(askew) < 10.0)         # first out of there, and then towards the line: 8 degrees in a curve
    assert abs(robot[2]) < math.radians(6.0) and out < (0.0065 if piece or shown < 2 else 0.010)


def test_a_look_in_the_other_direction_does_not_forget_the_handle():
    """The way out of a room begins at its goal, with the back to the door. That one look was enough to forget the handle, two
    more had to show it again, and once they did so only 8 cm before the arm was there (whole software, 2026-12-24)."""

    scan, handle = with_a_leaf(0.68, 1)
    doors, there, nothing = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), (0.92, 1.0, 0.0), np.empty((0, 2))
    doors.set_path(STRAIGHT)
    for _ in range(3):
        doors.look(there, scan)
        doors.look_beside(there, handle)
        doors.result(there, scan)
    doors.set_path(STRAIGHT[::-1])
    [p] = doors.passages
    doors.look((3.3, 1.0, math.pi), with_a_leaf(0.68, 1, seen_from=1.0)[0])
    for _ in range(3):
        doors.look_beside((3.3, 1.0, 0.3), nothing)
    assert p.beside(doors.limits) and p.looked == 0
    from_there = with_a_leaf(0.68, 1, seen_from=1.0)[0]
    for _ in range(12):
        doors.look_beside((3.3, 1.0, math.pi), nothing, from_there)     # nor does this one, but its leaf still stands there
    assert p.beside(doors.limits)
    for _ in range(3):
        doors.look_beside((3.3, 1.0, math.pi), nothing, scan_of(WALL_X, 1.0, width=0.68, seen_from=1.0))    # somebody has moved it
    assert not p.beside(doors.limits) and not p.handle_unknown(doors.limits)


def test_now_and_then_a_look_does_not_show_a_handle_that_is_there():
    """4 of 15 did not in the whole software (2026-12-24). After two that showed it, a single one more made it unknown again,
    and the way past it came and went."""

    scan, handle = with_a_leaf(0.68, 1)
    robot, nothing = (0.92, 1.0, 0.0), np.empty((0, 2))

    def known(looks):
        doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
        doors.with_l2 = True
        doors.set_path(STRAIGHT)
        told = []
        for shown in looks:
            doors.look(robot, scan)
            doors.look_beside(robot, handle if shown == "x" else nothing)
            doors.result(robot, scan)
            told.append("wait" if doors.waiting else "x" if doors.passages[0].bent else "-")
        return told

    assert known("xx-x--x") == ["wait", "x", "x", "x", "x", "x", "x"]   # once known it stays
    assert known("-xx") == ["wait", "wait", "x"]                        # after a miss it waits for one look more
    assert known("---") == ["wait", "wait", "-"]                        # none there: three looks are enough
    assert known("xx---") == ["wait", "x", "x", "x", "-"]               # the leaf was moved


def test_close_to_the_handle_and_almost_on_its_line_the_robot_does_not_go_back_to_where_the_line_begins():
    """It had gone back beside the handle. The planner's route kept 32 cm away from the leaf, and so the way led 40 cm back
    first: the robot turned on the spot beside the handle, and the L2 held it there for good (calculated drive, 2026-12-24)."""

    scan, handle = with_a_leaf(0.68, -1)                                # the leaf stands on the left in front of the door
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    robot = (1.22, 1.0 - 0.047, math.radians(-7.5))
    doors.set_path(resample([robot[:2], (1.45, 0.68), (1.80, 0.92), (2.0, 1.0), (4.0, 1.0)], 0.05))
    for _ in range(3):
        doors.look(robot, scan)
        doors.look_beside(robot, handle, scan)
    path = doors.result(robot, scan)
    [p] = doors.passages
    assert p.fitted and p.used.before == pytest.approx(-0.074, abs=0.015)
    assert path[:, 0].min() > robot[0] - 0.06 and np.diff(path[:, 0]).min() > -0.02
    assert abs(np.interp(1.40, path[:, 0], path[:, 1]) - 0.935) < 0.015       # beside the handle it is on the line


@pytest.mark.parametrize("where", [(0.98, 1.06, -10.0), (0.95, 1.02, 5.0), (1.05, 1.10, 0.0), (0.85, 0.75, 12.0)])
def test_beside_the_line_past_a_handle_it_goes_onto_it_wherever_the_route_swings_round_the_leaf(where):
    """1 m in front of the wall and 13 cm beside the line that leads past the handle. As soon as the planner's route kept more than 30 cm
    away from the leaf, the way began with a hook, 17 cm back to where the line begins, and else at once. The controllers look 20 and 30 cm
    ahead and never drove the hook: the robot turned to and fro there until the mission gave up (whole software on GitHub, 2026-12-26)."""

    scan, handle = with_a_leaf(0.68, -1)
    robot, begins = (*where[:2], math.radians(where[2])), []
    for swings in (0.0, 0.20, 0.28, 0.31, 0.34, 0.38):
        doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
        doors.set_path(resample([robot[:2], (1.30, 1.0 - swings), (1.70, 1.0 - swings), (2.0, 1.0), (4.0, 1.0)], 0.05), robot, scan)
        for _ in range(4):
            doors.look(robot, scan)
            doors.look_beside(robot, handle, scan)
            path = doors.result(robot, scan)
        [p] = doors.passages
        assert doors.waiting == "" and p.fitted and p.used.join > 1.0 and p.used.before == pytest.approx(-0.074, abs=0.015), swings
        assert path[:, 0].min() > robot[0] - 0.03 and np.diff(path[:, 0]).min() > -0.01, swings
        begins.append(np.interp(np.arange(1.1, 2.0, 0.1), path[:, 0], path[:, 1]))
    assert np.ptp(begins, axis=0).max() < 0.012                             # the same way each time


@pytest.mark.parametrize("search", [False, True])
def test_a_way_back_that_is_shorter_than_the_controllers_look_ahead_is_none(search):
    """The rule for doors alone. With the search for the true outline there is no way back to the beginning of the line at all."""

    rng, back = np.random.default_rng(2), []
    for _ in range(120):
        scan = scan_of(WALL_X, 1.0, width=NARROW, noise=0.004)
        robot = (rng.uniform(0.7, 1.6), 1.0 + rng.uniform(-0.45, 0.45), rng.uniform(-3.1, 3.1))
        thing = np.array(robot[:2]) + rng.uniform(-0.8, 0.8, 2) + rng.normal(0.0, 0.02, (6, 2))
        if clearance(np.array([robot[:2]]), np.vstack([scan, thing])) < 0.36:
            continue
        doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
        if not search:
            doors._as_it_really_is = lambda *_, **__: None
        doors.set_path(resample([robot[:2], (1.5, 1.0 + rng.uniform(-0.2, 0.2)), (2.0, 1.0), (4.0, 1.0)], 0.05), robot, np.vstack([scan, thing]))
        for _ in range(3):
            doors.look(robot, np.vstack([scan, thing]))
            path = doors.result(robot, np.vstack([scan, thing]))
        ahead = path[int(np.hypot(*(path - robot[:2]).T).argmin()):]
        # On a way of its own it is told one piece after the other, and stops in between (test_true_shape.py).
        if doors.way is None and not doors.waiting and doors.passages[0].fitted and ahead[:, 0].min() < robot[0] - 0.03:
            back.append(float(np.hypot(*(ahead[ahead[:, 0].argmin()] - robot[:2]))))
    assert not back if search else len(back) > 2 and min(back) > 0.33


def test_where_a_path_doubles_back():
    straight, robot = resample([(0.0, 0.0), (2.0, 0.0)], 0.05), (0.0, 0.0, 0.0)
    assert doubles_back(straight, robot) is None
    for turn, sharp in ((60.0, False), (95.0, False), (125.0, True), (170.0, True)):
        to = (0.3 + math.cos(math.radians(turn)), math.sin(math.radians(turn)))
        path = resample([(0.0, 0.0), (0.3, 0.0), to], 0.05)
        corner = doubles_back(path, robot)
        assert (corner is not None) is sharp and (not sharp or math.dist(path[corner], (0.3, 0.0)) < 0.08)
        assert doubles_back(path, (-0.5, 0.0, 0.0)) is None                 # so far away it is not yet its business
        assert doubles_back(path, (*(path[-4]), 0.0)) is None               # and behind it no more


@pytest.mark.parametrize("where", [(-1.12, -0.40, 132.0), (-1.05, -0.36, 34.0), (-0.95, -0.55, 132.0), (-1.00, -0.45, 0.0), (-0.91, -0.61, 11.0)])
def test_to_the_line_past_a_handle_it_does_not_turn_to_and_fro(where):
    """The handle on the leaf in front of the wall stood 22 cm beside the middle, and the line past it began 1.2 m in front of the wall. That was a hand's
    breadth behind the robot: the path led back there, and then on along the line. Its controllers look 20 to 30 cm ahead. As soon as that corner was
    nearer they looked round it, and it turned to and fro for two minutes with 23 cm free all round (home w3_1, whole software, GitHub, 2026-12-30)."""

    rng = np.random.default_rng(1)
    away, half = np.arange(0.06, 0.78, 0.01), 0.38
    leaf = np.stack([WALL_X - away, np.full(len(away), 1.0 + half)], axis=1)
    handle = np.stack([WALL_X - np.linspace(0.51, 0.74, 8), 1.0 + np.linspace(0.22, 0.32, 8)], axis=1)
    x, y, yaw, turned = WALL_X + where[0], 1.0 + where[1], math.radians(where[2]), 0.0
    scan = np.vstack([scan_of(WALL_X, 1.0, width=2 * half), leaf])
    doors, planned = DoorPath(wall(WALL_X, 1.0, width=2 * half - 0.03), HALF_CELL), resample([(x, y), (1.5, 1.0 + where[1] / 2), (2.0, 1.0), (4.0, 1.0)], 0.05)
    for answers in range(40):                                               # one every second and a half, as a simple controller follows them
        robot, seen, beside = (x, y, yaw), scan + rng.normal(0.0, 0.004, scan.shape), handle + rng.normal(0.0, 0.012, handle.shape)
        if x > WALL_X - 0.35:
            break
        doors.set_path(planned, robot, seen)
        doors.look(robot, seen)
        doors.look_beside(robot, beside, seen)
        path = doors.result(robot, seen)
        ahead = path[int(np.hypot(*(path - robot[:2]).T).argmin()):]
        far = np.hypot(*(ahead - robot[:2]).T)
        if far.max() < 0.22:
            continue                                                        # it stands and looks
        to = ahead[int((far >= 0.22).argmax())] - robot[:2]
        turn = math.remainder(math.atan2(to[1], to[0]) - yaw, 2.0 * math.pi)
        step, turn = (0.0, math.copysign(0.30, turn)) if abs(turn) > 0.30 else (0.07, turn)
        yaw, turned = yaw + turn, turned + abs(turn)
        x, y = x + step * math.cos(yaw), y + step * math.sin(yaw)
    assert x > WALL_X - 0.35 and answers < 27 and math.degrees(turned) < 240.0             # before: up to 34 answers and 381 degrees


def test_only_the_corner_where_the_line_begins_is_left_out():
    """Behind a wide door the path led sharply round the post. The search, asked again with each answer, held the robot there for 45 s (calculated drive,
    home 32, 2026-12-30)."""

    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    door = Door(WALL_X, 1.0, 0.0, 0.68)
    doors.passages[0].seen, doors.passages[0].fitted, doors.passages[0].used, doors.passages[0].start = door, True, Lane(door), -1.25
    begins = (WALL_X - 1.25, 1.0)
    back = resample([(1.05, 0.75), begins, (WALL_X, 1.0), (3.0, 1.0)], 0.05)
    assert math.dist(back[doors._back_to_the_line(back, (1.05, 0.75, 2.0))], begins) < 0.08
    elsewhere = resample([(1.30, 1.0), (1.60, 1.0), (1.20, 1.3)], 0.05)
    assert doubles_back(elsewhere, (1.30, 1.0, 0.0)) is not None and doors._back_to_the_line(elsewhere, (1.30, 1.0, 0.0)) is None
    doors.passages[0].passed = True
    assert doors._back_to_the_line(back, (1.05, 0.75, 2.0)) is None


def test_joining_the_line_tries_every_way_only_once_and_still_finds_the_same():
    """Four times over, against every point of the scan, an answer took up to 0.44 s, and one second on a slow computer."""

    def before(path, to, yaw, obstacles, limits):
        way, here = to - path, np.gradient(path, axis=0)
        length, course = np.hypot(way[:, 0], way[:, 1]), np.arctan2(here[:, 1], here[:, 0])
        wayward = np.where(length < 0.02, yaw, np.arctan2(way[:, 1], way[:, 0]))
        cost = np.abs(np.angle(np.exp(1j * (yaw - wayward)))) + np.abs(np.angle(np.exp(1j * (wayward - course))))
        cost += 0.5 * (np.r_[0.0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))] + length)
        for room in (0.41, 0.36, 0.34, 0.31):
            for i in np.argsort(cost)[:: max(1, len(cost) // 12)][:12]:
                line = resample([path[i], to], limits.step) if length[i] > limits.step else to[None]
                if clearance(line, obstacles) > room:
                    return float(cost[i]) + 6.0 * (0.41 - room), np.vstack([path[:i + 1], line])
        return None

    rng, found = np.random.default_rng(9), 0
    for _ in range(200):
        path = resample(np.cumsum(rng.uniform(-0.6, 0.6, (4, 2)), axis=0), 0.05)
        to, yaw, points = path[-1] + rng.uniform(-0.8, 0.8, 2), rng.uniform(-3.0, 3.0), rng.uniform(-2.5, 2.5, (int(rng.integers(0, 14)), 2))
        old, new = before(path, to, yaw, points, Limits()), join(path, to, yaw, points, Limits(), False)
        assert (old is None) == (new is None)
        if old is not None:
            found += 1
            assert new[0] == pytest.approx(old[0]) and np.array_equal(new[1], old[1])
    assert 50 < found < 195


def test_a_leaf_that_the_l2_reports_as_a_whole_does_not_make_the_handle_longer():
    """When the filter of the L2 misses the odometry or a fresh scan, it cannot tell the leaf from what stands out of it. The
    handle grew from 13 to 44 cm, almost to the wall, and the door counted as blocked (whole software, 2026-12-24)."""

    scan, handle = with_a_leaf(0.68, 1)
    robot = (0.92, 1.0, 0.0)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    away = RNG.uniform(0.10, 0.76, 60)
    leaf = np.stack([WALL_X + away, 1.0 + 0.34 + RNG.normal(0.0, 0.007, 60)], axis=1)
    doors.look(robot, scan)
    [p] = doors.passages
    for shown in (handle, handle, *[np.vstack([handle, leaf])] * 8):
        doors.look_beside(robot, shown, scan)
        doors.result(robot, scan)
    jut = p.beside(doors.limits)[1, 1]
    assert 0.60 < jut.begin < 0.68 and 0.74 < jut.end < 0.80 and jut.tip == pytest.approx(0.285, abs=0.012)      # from the front face
    assert doors.waiting == "" and p.used.behind < -0.05
    without = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    without.set_path(STRAIGHT)
    without.look(robot, scan)
    for _ in range(4):
        without.look_beside(robot, leaf, scan)                          # and a leaf without a handle has none
    assert not without.passages[0].out


def test_a_leaf_that_was_seen_from_in_front_of_the_door_is_no_handle_between_the_posts_either():
    """From there the small LiDAR looks along the leaf and hardly hits it. The L2 reported the whole leaf again, and with nothing
    to compare it with, the handle grew towards the wall (calculated drive, 2026-12-24)."""

    scan, handle = with_a_leaf(0.68, 1)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    [p] = doors.passages
    for x in (0.90, 1.10, 1.30, 1.45):
        doors.look((x, 1.0), scan)
        doors.look_beside((x, 1.0, 0.0), handle, scan)
        doors.result((x, 1.0, 0.0), scan)
    away = RNG.uniform(0.10, 0.76, 60)
    leaf = np.stack([WALL_X + away, 1.0 + 0.34 + RNG.normal(0.0, 0.007, 60)], axis=1)
    on_the_leaf = (scan[:, 0] > WALL_X + 0.08) & (scan[:, 1] > 1.25)
    hardly = np.vstack([scan[~on_the_leaf], scan[on_the_leaf][::9]])
    for x in np.linspace(WALL_X - 0.10, WALL_X + 0.10, 10):
        doors.look((x, 1.0), hardly)
        doors.look_beside((x, 1.0, 0.0), np.vstack([handle, leaf]), hardly)
        doors.result((x, 1.0, 0.0), hardly)
    jut = p.beside(doors.limits)[1, 1]
    assert 0.60 < jut.begin < 0.68 and 0.74 < jut.end < 0.84 and jut.tip == pytest.approx(0.285, abs=0.012)     # the leaf ends at 0.83


def test_two_views_in_ten_that_show_a_longer_handle_do_not_move_its_beginning():
    """A mean moved it 9 cm towards the wall. The robot evaded too early, its arms still in the frame, and came within 1 mm of a post
    (calculated drive, 2026-12-24). A handle that has really become longer counts after a few views."""

    scan, handle = with_a_leaf(0.68, 1)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    robot = (1.2, 1.0, 0.0)
    doors.look(robot, scan)
    [p] = doors.passages
    longer = np.vstack([handle, handle - (0.40, 0.0)])
    for shown in (handle, handle, handle, handle, longer, handle, longer, handle):
        doors.look_beside(robot, shown, scan)
        assert p.out[1, 1].begin == pytest.approx(handle[:, 0].min() - WALL_X + 0.05, abs=0.015)
    for _ in range(5):
        doors.look_beside(robot, longer, scan)
    assert p.out[1, 1].begin == pytest.approx(handle[:, 0].min() - WALL_X + 0.05 - 0.40, abs=0.015)


def test_noise_seen_once_beside_a_leaf_is_forgotten():
    """The leaf keeps only what was seen twice. Two single points minutes apart are no handle."""

    scan, handle = with_a_leaf(0.68, 1)
    robot, nothing = (0.92, 1.0, 0.0), np.empty((0, 2))
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    doors.look(robot, scan)
    [p] = doors.passages
    for _ in range(3):
        doors.look_beside(robot, handle, scan)
        doors.look_beside(robot, nothing, scan)
        assert not p.out
    doors.look_beside(robot, handle, scan), doors.look_beside(robot, handle, scan)
    for _ in range(9):
        doors.look_beside(robot, nothing, scan)
    assert p.beside(doors.limits)


def test_while_the_casters_may_be_on_a_threshold_it_does_not_steer():
    """Steering against the jolt of the first caster jams the second one."""

    scan, handle = with_a_leaf(0.68, 1)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    for _ in range(2):
        doors.look((0.92, 1.0), scan)
        doors.look_beside((0.92, 1.0), handle)
        doors.result((0.92, 1.0, 0.0), scan)
    [p] = doors.passages
    face = 1.95                                                         # the front of the wall, 0.10 m thick
    assert p.seen.x == pytest.approx(face, abs=0.015) and p.far() == pytest.approx(0.10)

    def steers(behind, aside=0.0, yaw=-0.05):
        x, y = p.used.point(behind) + (0.0, aside)
        path = doors.result((x, y, yaw), scan)
        until = max(1, int((0.33 - behind) / 0.05) + 1)                 # when it steers there, its casters leave the threshold
        ahead = np.array((x, y)) + np.arange(until)[:, None] * 0.05 * np.array((math.cos(yaw), math.sin(yaw)))
        straight = behind < 0.33 and np.allclose(path[:until], ahead)
        if doors.over:                                                  # and behind it the way past the handle is on the path already
            assert straight and p.seen.local(path)[:, 1].min() < -0.04
        assert doors.inside
        return not doors.over

    assert [steers(s) for s in (0.10, 0.16, 0.22, 0.30, 0.34, 0.42)] == [True, True, False, False, True, True]
    assert steers(0.30, aside=0.25)                                     # beside the line it is somewhere else


def test_wheels_that_slip_do_not_carry_the_robot_through_the_door():
    """How deep it is, the LiDAR sees at the back of the wall."""

    scan, handle = with_a_leaf(0.68, 1)
    back = np.stack([np.full(60, 2.05), np.r_[np.linspace(-0.5, 0.6, 30), np.linspace(1.45, 2.4, 30)]], axis=1) + RNG.normal(0.0, 0.004, (60, 2))
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    for _ in range(3):
        doors.look((0.92, 1.0), scan)
        doors.look_beside((0.92, 1.0), handle)
        doors.result((0.92, 1.0, 0.0), scan)
    [p] = doors.passages
    from_behind = np.vstack([scan[(np.abs(scan[:, 0] - 1.95) > 0.03) | (np.abs(scan[:, 1] - 1.0) < 0.36)], back])
    for x in (2.00, 2.05, 2.10, 2.15, 2.19):
        doors.look((x, 1.0), from_behind)
    assert p.far() == pytest.approx(2.05 - p.seen.x, abs=0.015)
    deep = p.seen.local([(2.19, 1.0)])[0, 0]
    for by in (0.05, 0.10, 0.12):                                       # for the position the robot has moved on, the scan with it
        doors.look((2.19 + by, 1.0), from_behind + (by, 0.0))
        assert p.seen.local([(2.19 + by, 1.0)])[0, 0] == pytest.approx(deep, abs=0.02)


def kitchen():
    """What the LiDAR sees from between the posts: two walls of the room behind the door, and through the door the wall of the hall."""

    line = lambda a, b, n: np.stack([np.linspace(a[0], b[0], n), np.linspace(a[1], b[1], n)], axis=1)       # noqa: E731
    walls = np.vstack([line((1.90, -1.10), (1.90, 1.00), 160), line((0.60, -1.10), (1.85, -1.10), 90), line((-0.95, -0.28), (-0.95, 0.28), 50)])
    return walls + RNG.normal(0.0, 0.006, walls.shape)


def test_two_scans_tell_how_far_the_wheels_have_slipped():
    then = kitchen()
    for slip in (-0.03, 0.0, 0.02, 0.056, 0.08):
        assert slipped(then, kitchen() + (slip, 0.0)) == pytest.approx(slip, abs=0.006)
    legs = np.vstack([RNG.normal((x, y), 0.03, (40, 2)) for x, y in ((1.0, -0.4), (1.1, -0.2))])          # somebody has come in
    assert slipped(then, np.vstack([kitchen(), legs]) + (0.05, 0.0)) == pytest.approx(0.05, abs=0.006)
    hall = lambda: np.stack([RNG.uniform(-2.0, 2.0, 400), np.r_[np.full(200, -0.5), np.full(200, 0.5)] + RNG.normal(0.0, 0.006, 400)], axis=1)     # noqa: E731
    assert slipped(hall(), hall() + (0.05, 0.0)) is None                                                    # two bare walls beside the way
    assert slipped(then, then[:40]) is None and slipped(then, kitchen() + (0.30, 0.0)) is None           # too little, too far


def test_wheels_that_slip_do_not_carry_the_robot_through_the_door_where_furniture_hides_the_back_of_the_wall():
    """It believed itself 5 cm further than it was after the threshold, the handle so much nearer, and went back seven times (whole software,
    lab apartment, 2026-12-25)."""

    scan, handle = with_a_leaf(0.68, 1)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    for _ in range(3):
        doors.look((0.92, 1.0), scan)
        doors.look_beside((0.92, 1.0), handle)
        doors.result((0.92, 1.0, 0.0), scan)
    [p] = doors.passages
    door = scan[(np.abs(scan[:, 0] - 1.95) > 0.03) | (np.abs(scan[:, 1] - 1.0) < 0.36)]                  # posts and leaf; the robot is past the wall
    inside = lambda: np.vstack([door, kitchen() + (WALL_X, 1.0)])       # noqa: E731
    for x in (2.00, 2.05, 2.10):
        doors.look((x, 1.0), inside())
    assert p.fresh and p.back is None and p.scene is not None
    deep, handles = p.seen.local([(2.10, 1.0)])[0, 0], {key: (jut.begin, jut.end) for key, jut in p.beside(doors.limits).items()}
    for by in (0.0, 0.05, 0.09, 0.09, 0.14):                            # for the position the robot has moved on, the scan with it
        doors.look((2.10 + by, 1.0), inside() + (by, 0.0))
        assert p.fresh and p.seen.local([(2.10 + by, 1.0)])[0, 0] == pytest.approx(deep, abs=0.012)
    assert handles and handles == {key: (jut.begin, jut.end) for key, jut in p.beside(doors.limits).items()}


def test_of_many_points_on_a_handle_one_alone_does_not_count():
    """One of 13 stood out 2.5 cm further than the others, and the robot went back (whole software, lab apartment, 2026-12-25). Of a few all count."""

    door = Door(WALL_X, 1.0, 0.0, 0.68, True)
    points = lambda n: np.stack([np.linspace(WALL_X + 0.62, WALL_X + 0.72, n), np.full(n, 1.0 + 0.34 - 0.055)], axis=1)            # noqa: E731
    out = np.array([[WALL_X + 0.67, 1.0 + 0.34 - 0.078]])
    for n, tip in ((12, 0.285), (4, 0.262)):
        jut = juts(door, np.vstack([points(n), out]), Limits())[1, 1]
        assert (jut.tip, jut.begin, jut.end) == (pytest.approx(tip), pytest.approx(0.62), pytest.approx(0.72))


@pytest.mark.parametrize("seen, tip", [((0.330, 0.315, 0.325), 0.285), ((0.290, 0.320), 0.285), ((0.270, 0.320), 0.270)])
def test_a_handle_stands_out_as_far_as_handles_do_even_if_no_point_shows_its_tip(seen, tip):
    """From above most points of a handle lie somewhere on it. In one of three doors it seemed up to 2.5 cm shorter than it is, and the line past it was so
    close to it that the L2 held the robot there (long drive "motor", GitHub, 2027-01-01). What stands out further still counts as it is."""

    door = Door(WALL_X, 1.0, 0.0, 0.68, True)
    points = np.stack([WALL_X + np.linspace(0.62, 0.72, len(seen)), 1.0 + np.array(seen)], axis=1)
    leaf = np.stack([WALL_X + np.arange(0.12, 0.83, 0.01), np.full(71, 1.34)], axis=1)
    assert juts(door, points, Limits(), leaf)[1, 1].tip == pytest.approx(tip)
    assert juts(door, points, Limits())[1, 1].tip == pytest.approx(min(seen))           # without a leaf in view only what the L2 shows


@pytest.mark.parametrize("away, beside, counts", [
    (1.00, 0.67, False), (1.00, -0.67, False), (2.20, 0.67, False), (0.45, 0.45, False),       # a post hides the handle on that side
    (1.00, 0.30, True), (0.45, -0.30, True), (2.20, 0.0, True)])
def test_a_look_counts_only_from_where_it_shows_the_handles(away, beside, counts):
    """From the far end of the hall one point on the leaf, off by 8 cm, passed for the handle. Those looks counted, so the robot did not stop to look in
    front of the door, saw the handle 8 cm before the wall, and was 15 degrees askew between the posts when it moved over (whole software, GitHub,
    2027-01-02)."""

    scan, robot = scan_of(WALL_X, 1.0, width=NARROW), (WALL_X - away, 1.0 + beside, 0.0)
    doors = DoorPath(wall(WALL_X, 1.0, width=NARROW - 0.03), HALF_CELL)
    doors.with_l2 = True
    doors.set_path(STRAIGHT)
    doors.look((1.1, 1.0), scan)
    for _ in range(6):
        doors.look_beside(robot, np.array([(WALL_X + 0.30, 1.0 - 0.24)]))
    [p] = doors.passages
    assert p.beside(doors.limits) and p.handle_unknown(doors.limits) is not counts
    near = (WALL_X - 0.47, 1.24, math.radians(-50.0))
    path = doors.result(near, scan)
    assert (doors.waiting == "not looked beside") is not counts
    if not counts:                                                                      # first to the place in front of the middle
        assert abs(path[-1, 1] - 1.0) < 0.12 and np.abs(path[:, 0] - near[0]).max() < 0.10
        p.holds = True                                                                  # no room there: it looks from where it is, and goes on
        for _ in range(3):
            doors.look_beside(robot, np.empty((0, 2)))
        assert not p.handle_unknown(doors.limits)


@pytest.mark.parametrize("glances", [0, 4])
def test_where_it_cannot_turn_in_front_of_the_middle_looks_from_beside_it_are_enough(glances):
    """In a small bathroom the leaf stood open 32 cm beside the axis of the door, so there was no room to turn in front of it. HomeMY stopped half a metre
    beside it to look, and stood there for good: from there no line led through (calculated drive, home 40, 2027-01-02)."""

    leaf = np.stack([WALL_X - np.arange(0.06, 0.78, 0.01), np.full(72, 1.0 - 0.32)], axis=1)
    scan, robot = np.vstack([scan_of(WALL_X, 1.0, width=NARROW), leaf]), (WALL_X - 1.05, 1.52, 0.0)
    doors = DoorPath(wall(WALL_X, 1.0, width=NARROW - 0.03), HALF_CELL)
    doors.with_l2 = True
    doors.set_path(resample([robot[:2], (WALL_X - 0.60, 1.05), (WALL_X, 1.0), (5.5, 1.0)], 0.05))
    doors.look((1.1, 1.0), scan)
    for _ in range(glances):
        doors.look_beside(robot, np.empty((0, 2)), scan)
    [p] = doors.passages
    assert p.looked == 0 and p.glanced == glances and p.handle_unknown(doors.limits)
    doors.result(robot, scan)
    assert p.holds is (glances == 0) and (doors.waiting == "not looked beside") is (glances == 0)


@pytest.mark.parametrize("width, waits", [(0.68, True), (0.78, True), (0.90, False)])
def test_before_a_door_in_which_a_handle_could_be_in_the_way_the_l2_must_have_looked(width, waits):
    """Turning into a door from the hall, the robot had no good view of the L2 and met the handle unprepared."""

    scan = scan_of(WALL_X, 1.0, width=width)
    nothing = np.empty((0, 2))

    def doors(with_l2=True):
        found = DoorPath(wall(WALL_X, 1.0, width=width - 0.03), HALF_CELL)
        found.with_l2 = with_l2
        found.set_path(STRAIGHT)
        found.look((1.1, 1.0), scan)
        return found

    here, away = (1.1, 1.0, 0.0), (1.1, 1.0, math.pi / 2)
    one = doors()
    one.look_beside(away, nothing), one.look_beside(away, nothing)      # it looks along the hall: that does not count
    for looks in range(Limits().looks):
        path = one.result(here, scan)
        assert one.waiting == ("not looked beside" if waits else "") and bool(path[-1, 0] < WALL_X - 0.25) is waits
        assert not waits or path == pytest.approx(np.array([(1.1, 1.0), (1.12, 1.0)]), abs=1e-3)       # stands here, facing the door
        one.look_beside(here, nothing)
    assert one.result(here, scan)[-1, 0] > WALL_X + 1.0 and not one.waiting
    one.set_path(STRAIGHT[:-1])                                         # planned anew on the way: known already
    one.result(here, scan)
    assert not one.waiting
    without = doors(with_l2=False)
    without.result(here, scan)
    assert not without.waiting
    late = doors()                                                      # already between the posts it does not stop
    late.result((1.8, 1.0, 0.0), scan)
    assert not late.waiting


def test_over_the_threshold_the_path_goes_on_ahead_wherever_the_route_began():
    """From the bedroom to the kitchen, two rooms behind the same wall: over the threshold the path leapt back to where the
    route began, 4 m to the left, and the robot turned by 10 degrees towards the leaf and stood fast (simulation, 2026-12-24)."""

    scan, handle = with_a_leaf(0.68, 1)
    for start in ([(3.2, 5.6), (0.6, 5.6), (0.6, 1.0)], [(3.2, -3.6), (0.6, -3.6), (0.6, 1.0)], [(0.0, 1.0)]):
        doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
        doors.set_path(resample([*start, (3.4, 1.0), (4.0, 1.6)], 0.05), (0.92, 1.0))
        for _ in range(2):
            doors.look((0.92, 1.0), scan)
            doors.look_beside((0.92, 1.0), handle)
            doors.result((0.92, 1.0, 0.0), scan)
        p = next(p for p in doors.passages if not p.passed)
        for behind, aside in ((0.10, 0.0), (0.22, 0.0), (0.28, 0.0), (0.34, 0.0), (0.45, 0.02), (0.60, 0.06)):
            robot = np.array(p.seen.world(behind, -aside))
            path = doors.result((*map(float, robot), p.seen.yaw), scan)
            ahead = path[int(np.hypot(*(path - robot).T).argmin()):]
            assert np.hypot(*np.diff(ahead, axis=0).T).max() < 0.12 and path[-1] == pytest.approx((4.0, 1.6)), behind
            assert np.abs(ahead[ahead[:, 0] < 3.0, 1] - 1.0).max() < 0.12, behind


def test_the_way_to_the_next_room_behind_the_same_wall_is_not_bent_before_the_robot_is_there():
    """From the kitchen to the bathroom. Seen from the door of the bathroom, the robot in the kitchen is behind it, 2.4 m to
    the side. The way through both doors was bent for that, and the robot turned to and fro in the kitchen (2026-12-24)."""

    other = 3.4                                                         # the middle of the second door, 2.4 m beside the first
    ys = np.arange(-1.5, 5.5, 0.05)
    ys = ys[(np.abs(ys - 1.0) > 0.35) & (np.abs(ys - other) > 0.35)]
    walls = np.array([(WALL_X + dx, y) for y in ys for dx in (-0.05, 0.0, 0.05)])
    scan, handle = with_a_leaf(0.68, 1)
    beyond = scan + (0.0, other - 1.0)
    here = np.vstack([scan[scan[:, 1] < 2.2], beyond[beyond[:, 1] > 2.2]])
    doors = DoorPath(walls, HALF_CELL)
    doors.set_path(resample([(0.9, other), (3.4, other)], 0.05))        # it has been in the bathroom before and knows the handle there
    for _ in range(2):
        doors.look((0.92, other), here)
        doors.look_beside((0.92, other), handle + (0.0, other - 1.0))
        doors.result((0.92, other, 0.0), here)
    for x in (3.10, 2.95, 2.80, 2.65):                                  # 1.15 to 0.70 m behind the wall
        route = resample([(x, 1.0), (1.0, 1.0), (0.8, 1.3), (0.8, other - 0.3), (1.0, other), (3.4, other)], 0.05)
        doors.set_path(route, (x, 1.0))
        assert len(doors.passages) == 2
        doors.look((x, 1.0), here)
        path = doors.result((x, 1.0, math.pi), here)
        assert np.hypot(*np.diff(path, axis=0).T).max() < 0.12 and path[-1] == pytest.approx(route[-1]), x
        for middle in (1.0, other):                                     # straight through both doors, at most 3 cm beside the middle
            inside = path[(np.abs(path[:, 0] - WALL_X) < 0.10) & (np.abs(path[:, 1] - middle) < 0.6)]
            assert len(inside) > 2 and np.abs(inside[:, 1] - middle).max() < 0.03, (x, middle)
        assert not any(p.passed for p in doors.passages)


def passing(way, tip=0.285, begin=0.65, end=0.78, leaf=0.34):
    """(arm to handle, arm to leaf) in m for a robot that drives along ``way``, seen from the door, both on its left."""

    way = resample(way, 0.01)
    yaw = np.arctan2(*np.gradient(way, axis=0).T[::-1])[:, None]
    edge = np.array([(-a, 0.31) for a in np.linspace(0.04, 0.14, 11)] + [(-0.04, b) for b in np.linspace(0.18, 0.31, 8)])
    x = way[:, :1] + np.cos(yaw) * edge[:, 0] - np.sin(yaw) * edge[:, 1]
    y = way[:, 1:] + np.sin(yaw) * edge[:, 0] + np.cos(yaw) * edge[:, 1]
    handle = np.hypot(np.maximum(np.maximum(begin - x, x - end), 0.0), np.maximum(tip - y, 0.0))
    return float(handle.min()), float((leaf - y[x > 0.10]).min())


def test_behind_the_threshold_it_moves_over_the_quickest_way_and_carries_on_with_it():
    """The robot had turned by 28 degrees within 3 s there and stood fast between leaf and handle. Then an S that began afresh
    every second never got to its steep part, and one that was held fast made up for nothing (simulation, 2026-12-23/24)."""

    doors, p, scan = through_the_door()                                 # the leaf stands to the left, its handle 0.60 m behind the wall

    def path(along, across, turned=0.0):
        x, y = p.seen.world(along, across)
        way = p.seen.local(doors.result((x, y, p.seen.yaw + math.radians(turned)), scan))
        way = way[(way[:, 0] > along - 0.04) & (way[:, 0] < p.after)]
        return np.vstack([(along, across), way[way[:, 0] > along + 0.01]])

    over = path(0.28, -0.01)                                            # over the threshold: straight on, and then to the side
    assert doors.over and np.abs(over[over[:, 0] < 0.33, 1] + 0.01).max() < 0.003 and over[:, 1].min() < -0.05
    way = path(0.34, -0.01)
    slope = np.degrees(np.arctan2(*np.diff(way, axis=0).T[::-1]))
    assert np.abs(slope).max() < 22.5 and -0.08 < way[-1, 1] < -0.06
    handle, leaf = passing(way)
    assert handle > 0.04 and leaf > 0.012
    # From any place on it the next path goes on along it: no new beginning.
    for along in (0.40, 0.46, 0.52, 0.58):
        across = float(np.interp(along, *way.T))
        turned = math.degrees(math.atan2(float(np.interp(along + 0.02, *way.T)) - float(np.interp(along - 0.02, *way.T)), 0.04))
        then = path(along, across, turned)
        assert np.abs(then[:, 1] - np.interp(then[:, 0], *way.T)).max() < 0.008, along
    # The robot fell behind, and still gets past the handle; nearer to the leaf it turns less, or the rear of its arm swings into it.
    behind = path(0.46, -0.015, -6.0)
    assert passing(behind)[0] > 0.02 and not doors.waiting
    assert passing(path(0.34, 0.005))[1] > 0.008
    # Turned as far as it may there, it still has the released margin, or it stands fast because of its own rule. A late
    # answer made it 24 degrees, and with a limit of 20 it stood fast beside the leaf (simulation, 2026-12-24).
    x, y = map(float, p.seen.world(0.52, -0.03))
    assert all(doors.side_margin((x, y, p.seen.yaw + math.radians(turned))) == 0.005 for turned in (-18.0, -24.0))
    assert all(doors.side_margin((x, y, p.seen.yaw + math.radians(turned))) is None for turned in (-36.0, 22.0))
    # Back on its own way it needs no more room than it had there, however askew it is.
    assert doors.side_margin((x, y, p.seen.yaw - math.radians(31.0)), back=True) == 0.005
    # A threshold turns it straight 0.24 m behind the front of the wall, where the arms leave the posts: 3 cm are left there.
    assert abs(float(p.used.across(0.24))) < 0.015


def test_the_way_past_a_handle_leaves_the_rest_of_a_path_alone_that_turns_back_behind_the_door():
    """Behind the door the way led to the right, and a little back towards the wall. Past the handle that rest was drawn onto the way beside
    the leaf as well: more than a metre of the path became a line of 14 cm straight to the side. The robot turned after it, stood 5 cm beside a
    bed, and could neither turn nor go back (calculated drive, home 40, 2026-12-29)."""

    doors, p, _ = through_the_door()
    for along in (0.60, 0.90, 1.04):                                    # it is on its way past the handle, and the corner of the path is right ahead
        robot = (*p.seen.world(along, -0.08), p.seen.yaw - 0.3)
        path = resample([robot[:2], p.seen.world(along + 0.04, -0.12), p.seen.world(along - 0.15, -1.6)], 0.05)
        moved, _ = to_the_side(path, p.used, robot, p.after, doors.limits, p.passes())
        assert np.hypot(*np.diff(moved, axis=0).T).max() < 0.12 and np.allclose(moved[4:], path[4:]), along


def through_the_door():
    """A 0.68 m door, its leaf to the left with a handle, seen twice from in front of it."""

    scan, handle = with_a_leaf(0.68, 1)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    for _ in range(2):
        doors.look((0.92, 1.0), scan)
        doors.look_beside((0.92, 1.0), handle)
        doors.result((0.92, 1.0, 0.0), scan)
    p = doors.passages[0]
    doors.result((*p.seen.world(0.28), 0.0), scan)
    assert doors.over                                                   # its casters are on the threshold
    return doors, p, scan


@pytest.mark.parametrize("leap", [(0.024, 0.064, 0.0), (-0.03, -0.09, 0.03), (0.0, 0.07, -0.04)])
@pytest.mark.parametrize("along", [0.0, 0.10, 0.20])
def test_when_the_position_leaps_between_the_posts_the_door_goes_along(leap, along):
    """The localization put the robot 6.4 cm to the side while it was between the posts. The door was never found again:
    usual margins beside the robot, so the L2 stopped it for the posts; no way back; and a new path was blocked (2026-12-24)."""

    scan, handle = with_a_leaf(0.68, 1)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    for way in (-1.03, -1.03, -0.60, -0.30, -0.10, along):
        here = (WALL_X - 0.05 + way, 1.0, 0.0)
        doors.look(here, scan)
        doors.look_beside(here, handle)
        before = doors.result(here, scan)
    [p] = doors.passages
    assert doors.side_margin(here) == Limits().side_tight and not doors.waiting
    says = (here[0] + leap[0], here[1] + leap[1], here[2] + leap[2])
    seen_now = carried(scan, here, says)
    assert doors.put_right(here, says)
    doors.look(says, seen_now)
    path = doors.result(says, seen_now)
    assert p.fresh and not doors.waiting and doors.side_margin(says) == Limits().side_tight
    assert p.seen.local([says[:2]])[0] == pytest.approx((along, 0.0), abs=0.015)
    for way, robot in ((before, here), (path, says)):                   # as before, straight on to the end of the leaf, or round the handle
        q = Door(*robot, 0.0).local(way)
        assert np.abs(q[(q[:, 0] > 0.0) & (q[:, 0] < 0.20), 1]).max() < 0.03
    doors.set_path(resample([says[:2], (3.0, 1.0), (5.5, 1.0)], 0.05), says)            # a new mission from between the posts
    doors.look(says, seen_now)
    doors.result(says, seen_now)
    assert not doors.waiting and doors.side_margin(says) == Limits().side_tight


def test_after_a_leap_the_way_beyond_the_door_is_that_of_the_map_again():
    """The way through the door goes along with the robot, but the goal stays where it is on the map."""

    doors, p, scan = through_the_door()
    here = (*map(float, p.seen.world(0.10)), p.seen.yaw)
    for _ in range(4):                                                  # small ones add up as well
        says = (here[0], here[1] + 0.02, here[2])
        doors.put_right(here, says)
        scan, here = carried(scan, here, says), says
        doors.look(here, scan)
        path = doors.result(here, scan)
        assert path[-1] == pytest.approx(STRAIGHT[-1], abs=0.008)


def test_a_false_view_between_the_posts_does_not_lock_the_robot_in():
    """The L2 had no odometry for a moment and remembered a point of the right post 16 cm too far on. No way led on past the
    handle on the left, and between the posts nothing is ever forgotten. The robot must still get back out: with the usual
    margins beside it, the L2 guarded the posts and held it there. From in front of the door it then sees that nothing is there."""

    scan, handle = with_a_leaf(0.68, 1)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)

    def look(way, points):
        here = (WALL_X - 0.05 + way, 1.0, 0.0)
        doors.look(here, scan)
        doors.look_beside(here, points)
        return here, doors.result(here, scan)

    for way in (-1.03, -1.03, -0.60, -0.30, 0.02):
        look(way, handle)
    assert not doors.waiting
    false = np.array([(WALL_X - 0.05 + 0.27, 1.0 - 0.342), (WALL_X - 0.05 + 0.26, 1.0 - 0.342)])
    for _ in range(4):
        look(0.02, np.vstack([handle, false]))
    assert not doors.waiting                                            # it keeps its way
    doors.start_again()                                                 # it had gone back 4 cm, to here
    here, path = look(0.02, handle)
    [p] = doors.passages
    q = p.seen.local(path)
    assert not doors.waiting                                            # there is a way past both, and it is found now ...
    assert np.interp(0.27, *q.T) > -0.015 and np.interp(0.70, *q.T) < -0.05
    for _ in range(4):
        look(0.02, np.vstack([handle, false + (0.0, 0.05)]))            # ... but not past one 5 cm further in the way
    doors.start_again()                                                 # stuck again, it no longer trusts what it remembers ...
    for _ in range(2):
        look(0.02, np.vstack([handle, false + (0.0, 0.05)]))            # ... but the L2 still shows it
    doors.start_again()
    here, _ = look(0.02, handle)
    assert doors.waiting == "blocked" and doors.spot(here).in_a_door
    assert doors.side_margin(here) == doors.side_margin(here, back=True) == Limits().side_tight
    for beside in ((here[0], here[1] + 0.05, 0.0), (here[0], here[1], 0.38), (here[0] + 0.40, here[1], 0.0)):
        assert doors.side_margin(beside) is None                        # only in the middle, about straight, between the posts
    doors.start_again()
    for _ in range(6):
        here, path = look(-0.28, handle)
    assert not doors.waiting and path[-1] == pytest.approx(STRAIGHT[-1])


@pytest.mark.parametrize("begin, free", [(0.255, True), (0.50, False)])
def test_what_lies_behind_the_arms_does_not_bar_the_way_on(begin, free):
    """The same false point, seen when the robot was already beside the leaf: its arms had passed the place, but the way past
    the handle counted as blocked. Something to the right of the way ahead does bar it: there is no room to move over."""

    doors, p, scan = through_the_door()
    false = np.array([(WALL_X - 0.05 + begin + d, 1.0 - 0.342) for d in (0.0, 0.01, 0.02)])
    along = 0.48
    here = (*map(float, p.seen.world(along, -0.03)), -0.03)
    for _ in range(4):
        doors.look(here, scan)
        doors.look_beside(here, false)
    assert len(p.beside(Limits())) == 2                                 # the handle, and what is not there
    doors.start_again()
    path = doors.result(here, scan)
    # Or the search for the true outline finds a way between the two, with all the room that it wants (true_shape.py).
    around = doors.way is not None and bool(doors.things[0].parts(doors.way[np.hypot(*(doors.way[:, :2] - here[:2]).T) > 0.15]).min() > 0.037)
    assert (doors.waiting == "") is (free or around)
    if free and not around:
        q = p.seen.local(path)
        beside = q[(q[:, 0] > 0.60) & (q[:, 0] < 0.75), 1]
        assert len(beside) and beside.max() < -0.05                     # past the handle, as without the false point


def test_who_was_somewhere_else_than_it_thought_has_measured_no_door_there():
    doors, p, _ = through_the_door()
    before = p.seen
    assert not doors.put_right((2.0, 1.0, 0.0), (2.5, 1.0, 0.0)) and not doors.put_right((2.0, 1.0, 0.0), (2.0, 1.0, 0.5))
    assert p.seen is before


def test_the_way_back_out_of_a_door_goes_along_with_the_door():
    back = WayBack()
    for i, along in enumerate(np.arange(-0.30, 0.06, 0.05)):
        back.drive(float(i), 2.0 + along, 1.0, 0.0)
        back.ask(float(i), at(float(along)))
    track, door = list(back.track), back.door
    said = (*THERE.world(0.05), THERE.yaw)
    says = (said[0], said[1] + 0.06, said[2])
    back.put_right(said, says)
    assert back.track == track and np.allclose(back.door.world(0.1), door.world(0.1) + (0.0, 0.06))
    back.ask(9.0, on_the_floor(says))                                   # it has left the door: the same way, on the map as it is now
    assert np.allclose(back.track[0][1:3], door.world(*track[0][1:3]) + (0.0, 0.06))


def test_moving_over_does_not_begin_anew_when_the_position_drifts(monkeypatch):
    """The localization drifts to the right by 1 cm a second, so the robot seems to be further on its way to the side than it
    is, and there is a new path every second. The S began afresh each time, and what was missing stayed missing: 2.0 to 3.8 cm
    to the side in 40 tries, now 3.3 to 4.5. The handle asks for 2.5 and some room (simulation, 2026-12-24)."""

    def goes(seed):
        monkeypatch.setitem(globals(), "RNG", np.random.default_rng(seed))
        doors, p, scan = through_the_door()
        x, y = map(float, p.seen.world(0.37))
        yaw, drift = 0.0, 0.0
        while x - WALL_X < 0.59:
            shift = np.array([0.0, drift])
            doors.look((x, y + drift), scan + shift + RNG.normal(0.0, 0.003, scan.shape))
            path = doors.result((x, y + drift, yaw), scan + shift)
            for _ in range(50):                                         # one second at 0.05 m/s, looking 0.14 m ahead
                drift -= 0.01 * 0.02
                ahead = path[np.hypot(path[:, 0] - x, path[:, 1] - y - drift).argmin():]
                tx, ty = next((q for q in ahead if math.hypot(q[0] - x, q[1] - y - drift) >= 0.14), ahead[-1])
                aside = -(tx - x) * math.sin(yaw) + (ty - y - drift) * math.cos(yaw)
                yaw += max(-0.25, min(0.25, 0.05 * 2.0 * aside / 0.14 ** 2)) * 0.02
                x, y = x + 0.001 * math.cos(yaw), y + 0.001 * math.sin(yaw)
        return 1.0 - y

    assert min(goes(seed) for seed in range(8)) > 0.030


def test_too_late_to_move_over_it_goes_back_at_once():
    doors, p, scan = through_the_door()
    x, y = p.seen.world(0.47, 0.01)
    path = doors.result((x, y, 0.0), scan)
    assert doors.waiting == "blocked" and doors.too_late
    assert len(path) == 2 and math.dist(path[-1], (x, y)) < 0.03        # it stands
    assert doors.spot((x, y, 0.0)).in_a_door                            # and may go back
    x, y = p.seen.world(0.38, -0.02)
    assert len(doors.result((x, y, 0.0), scan)) > 10 and not doors.waiting and not doors.too_late


def out_and_in_again(slips):
    """(doors, scan): out through the door of ``through_the_door``, and with a new order back in. In front of it the wheels slip so often a little, and the
    localization puts that right: each time what has been measured goes along with the robot."""

    from_within, handle = with_a_leaf(0.68, 1, seen_from=1.0)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.feels = True
    doors.set_path(STRAIGHT[::-1])
    for x in (3.1, 3.0, 2.9):
        doors.look((x, 1.0, math.pi), from_within)
        doors.look_beside((x, 1.0, math.pi), handle)
        doors.result((x, 1.0, math.pi), from_within)
    scan, _ = with_a_leaf(0.68, 1)
    doors.set_path(STRAIGHT)
    for x in (0.70, 0.80, 0.90):
        for _ in range(slips):
            doors.put_right((x - 0.02, 1.0, -0.02), (x, 1.0, 0.0))
        doors.look((x, 1.0, 0.0), scan)
        doors.look_beside((x, 1.0, 0.0), handle)
        doors.result((x, 1.0, 0.0), scan)
    return doors, scan


def test_of_a_door_only_the_last_measurement_counts():
    """It had come out of the bathroom and drove in again. What it had measured on its way out was still there. Nobody looked at that any more, but with
    every correction of the position it moved on, 12 cm and 5 degrees while the robot turned (long drive "tueren_probe_3", GitHub, 2027-01-01)."""

    for slips in (0, 2):
        doors, _ = out_and_in_again(slips)
        [p] = doors.passages
        assert p.seen is not None and doors.behind == []
        assert list(p.beside(doors.limits)) == [(1, 1)]                     # the handle it knows from both sides


@pytest.mark.parametrize("slips", [0, 2])
def test_round_the_handle_it_does_not_turn_square_to_a_threshold_that_is_behind_it(slips):
    """By the door as it had been measured on the way out, the casters were still on the threshold 46 cm behind it. So the robot turned square to that
    door, which was 6 degrees askew by now, towards the handle. 13 times it got to there and went back, until the order failed."""

    doors, scan = out_and_in_again(slips)
    [p] = doors.passages
    doors.feel((2.0, 1.0, 0.0), [(p.seen.x, 1.0 + side, 0.0) for side in (0.2, -0.2)])
    for along, across, askew in ((0.24, 0.0, 0.0), (0.34, 0.0, 0.0), (0.40, -0.010, -6.0), (0.46, -0.025, -8.0)):
        robot = (*map(float, p.seen.world(along, across)), p.seen.yaw + math.radians(askew))
        doors.look(robot, scan)
        path = doors.result(robot, scan)
        assert doors.over is (along < 0.30), along
        ahead = path[int(np.hypot(*(path - robot[:2]).T).argmin()):]
        assert along < 0.30 or looks_along(ahead, robot, 0.20) < -5.0, along               # further to the right, away from the leaf


def beside_the_handle(p):
    """Where the L2 held it twice: half round the handle of the leaf to its left, 2.6 cm beside the middle and 17 degrees askew."""

    return (*map(float, p.seen.world(0.46, -0.026)), p.seen.yaw - math.radians(17.0))


def looks_along(path, robot, far):
    """(degrees from where the robot looks to the point of the path so far ahead)"""

    on = path[int((np.hypot(*(path - robot[:2]).T) >= far).argmax())] - robot[:2]
    return math.degrees(math.remainder(math.atan2(on[1], on[0]) - robot[2], 2.0 * math.pi))


def test_held_beside_a_leaf_it_first_rolls_straight_on():
    """Turning there, its rear swings towards the leaf, and the L2 held it. It went back instead, from 3.5 cm to 2, four times, until the order failed
    (long drives "motor" and "andere_wohnung", GitHub, 2026-12-31 and 2027-01-01)."""

    doors, p, scan = through_the_door()
    here = beside_the_handle(p)
    doors.result(here, scan)
    assert not doors.rolls and doors.way is None                        # it has only just come there
    doors.stood_for = 1.0
    path = doors.result(here, scan)
    assert doors.rolls and doors.inside and doors.clear and not doors.waiting and not doors.wedged and doors.way_room(here) >= 0.02
    assert abs(looks_along(path, here, 0.05)) < 1.0 and abs(looks_along(path, here, 0.13)) < 4.0
    way = doors.way
    for doors.stood_for in (1.0, 2.0):                                  # the latch of the L2 needs 2.5 s to open: it is told the same as long as it stands
        doors.result(here, scan)
        assert not doors.rolls and doors.way is way
    doors.stood_for = 0.0
    x, y, yaw = here
    on = x + 0.08 * math.cos(yaw), y + 0.08 * math.sin(yaw), yaw
    path = doors.result(on, scan)                                       # it rolls: on that way, back into the direction of the door
    assert not doors.rolls and doors.way is way and looks_along(path, on, 0.25) > 3.0


def test_where_something_stands_in_the_direction_of_the_door_it_rolls_straight_on_all_the_way(monkeypatch):
    """Behind the door of a small study stood a desk, and its way bent to the left right away. It stood beside the handle for 80 s, told that nothing leads
    on, with 4 cm to spare straight ahead (calculated drive, home 32, 2027-01-01)."""

    doors, p, scan = through_the_door()
    monkeypatch.setattr(doors, "_look_ahead", lambda *_, **__: Ahead())         # as there, the search finds nothing
    here = (*map(float, p.seen.world(0.46, -0.05)), p.seen.yaw - math.radians(36.0))
    desk = np.array([p.seen.world(1.10, across) for across in np.arange(-0.10, 0.50, 0.01)])
    scan, doors.stood_for = np.vstack([scan, desk]), 1.0
    path = doors.result(here, scan)
    assert doors.rolls and np.ptp(doors.way[:, 2]) < 1e-6 and abs(looks_along(path, here, 0.30)) < 1.0


def test_held_on_another_way_it_rolls_on_as_well_but_looks_for_a_better_one_first():
    doors, p, scan = through_the_door()
    here = beside_the_handle(p)
    doors.result(here, scan)
    c, s = math.cos(here[2]), math.sin(here[2])
    bend = np.array([(here[0] + c * r, here[1] + s * r, here[2] - 0.6 * r) for r in np.arange(0.0, 0.40, 0.02)])
    rolls = []
    for doors.stood_for in (1.0, 2.0, 3.0, 4.0):
        doors.way, doors.way_at, doors.way_keeps = (bend, 0, 0.02) if not any(rolls) else (doors.way, doors.way_at, doors.way_keeps)
        doors.result(here, scan)
        rolls.append(doors.rolls)
    assert rolls == [False, False, True, False]                         # and not once more on the way that it has just begun


@pytest.mark.parametrize("where", ["passed", "behind"])
def test_it_rolls_on_as_well_if_that_door_counts_as_passed(where):
    """On a way of its own it does from 50 cm behind the door on. Beside the handle, 51 cm behind it, the L2 held the robot, and it went back with 3.9 cm
    straight ahead (long drive "runde", GitHub, 2027-01-01)."""

    doors, p, scan = through_the_door()
    here = beside_the_handle(p)
    doors.result(here, scan)
    p.passed = True
    if where == "behind":                                               # a new path, on which that door does not lie any more
        doors.passages, doors.behind = [], [p]
    doors.stood_for = 1.0
    doors.result(here, scan)
    assert doors.rolls and doors.way_room(here) >= 0.02


@pytest.mark.parametrize("why", ["something ahead", "on the threshold", "waits for data", "waits for the next door", "twice before", "between the posts"])
def test_it_does_not_roll_on_straight(why, monkeypatch):
    doors, p, scan = through_the_door()
    here = beside_the_handle(p)
    if why == "something ahead":                                        # somebody's foot: for them it waits
        c, s = math.cos(here[2]), math.sin(here[2])
        scan = np.vstack([scan, np.array(here[:2]) + 0.30 * np.array([c, s]) + np.array([(0.0, 0.0), (0.01, 0.0), (0.0, 0.01)])])
    if why == "twice before":
        doors.rolled_on = [here[:2], here[:2]]
    if why == "on the threshold":
        here = (*map(float, p.seen.world(0.28)), p.seen.yaw)
    if why == "between the posts":
        here = (*map(float, p.seen.world(0.12)), p.seen.yaw)
    doors.waits_for_data = why == "waits for data"
    if why == "waits for the next door":
        through = doors._through_the_doors

        def and_waits(*args):
            path = through(*args)
            doors.waiting = "not looked beside"
            return path
        monkeypatch.setattr(doors, "_through_the_doors", and_waits)
    for doors.stood_for in (1.0, 2.0, 3.0):
        doors.result(here, scan)
        assert not doors.rolls


def test_for_another_way_it_gets_as_long_as_for_the_first():
    """Held for 4 s where it has room, it goes back. The latch of the L2 takes 2.5 s to open for the other way (DoorPath.rolls)."""

    robot = Drive().comes()

    def asks(seconds):
        for _ in range(seconds):
            robot.now += 1.0
            robot.way.drive(robot.now, *robot.wheels)
            if robot.way.ask(robot.now, at(*robot.true), clear=True) is not None:
                return True
        return False

    assert not asks(3) and robot.way.stood_for(robot.now) >= 2.0
    robot.way.has_another_way(robot.now)
    assert robot.way.stood_for(robot.now) == 0.0 and not asks(3) and asks(3)


def test_while_it_moves_it_is_not_held():
    """It had just turned onto its path by itself, beside the handle, and was rolling again (long drive "nothalt", GitHub, 2027-01-01)."""

    robot, held = Drive().comes(), []

    def goes(seconds, speed=0.0, turn=0.0):
        for _ in range(round(seconds / 0.05)):
            robot.now += 0.05
            robot.wheels += np.array([speed * math.cos(robot.wheels[2]), speed * math.sin(robot.wheels[2]), turn]) * 0.05
            robot.way.drive(robot.now, *robot.wheels)
            held.append(robot.way.stood_for(robot.now))

    goes(2.5, turn=-0.05)
    goes(0.9, speed=0.05)
    assert not any(held)
    goes(2.0)                                                           # and now something holds it
    assert 0.4 <= 0.05 * next(k for k, seconds in enumerate(held[-40:]) if seconds) <= 0.8 and held[-1] >= 2.0


def test_it_is_not_too_late_if_the_true_outline_finds_a_way_on(monkeypatch):
    """It drove on that way for a second or two, went back 20 cm, and began again, four times (calculated drive, home 40, 2026-12-30)."""

    doors, p, scan = through_the_door()
    x, y = p.seen.world(0.47, 0.01)

    def finds(*_, **__):
        doors.waiting = ""
        return resample([(x, y), (x + 0.4, y - 0.05)], 0.05)

    monkeypatch.setattr(doors, "_as_it_really_is", finds)
    assert len(doors.result((x, y, 0.0), scan)) > 5 and not doors.waiting and not doors.too_late


def test_in_front_of_a_door_without_a_line_it_goes_on_facing_it():
    """It was sent back to the path along the hall, turned away from the door and back again for a minute, and while it turns no look counts. The line
    was missing by 2 mm (calculated drive, home 40, 2026-12-30)."""

    scan, handle = with_a_leaf(0.655, 1, right=0.36)
    doors, at_the_door = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), WALL_X - 0.60
    doors.set_path(resample([(at_the_door, -1.5), (at_the_door, 1.0), (WALL_X + 1.0, 1.0)], 0.05))          # along a hall, and round the corner
    for robot in ((at_the_door, 1.05, 0.2), (at_the_door, 1.05, 0.2), (at_the_door, 1.05, 0.0)):
        doors.look(robot, scan)
        doors.look_beside(robot, handle)
        path = doors.result(robot, scan)
    [p] = doors.passages
    assert doors.waiting == "blocked" and len(path) == 2 and math.dist(path[0], robot[:2]) < 0.001
    assert math.atan2(*(path[1] - path[0])[::-1]) == pytest.approx(p.seen.yaw, abs=0.01)
    assert doors.faced == ((at_the_door, 1.05), 2)                      # and counts the looks in vain from there
    doors.result((at_the_door, 0.2, math.pi / 2), scan)                 # further back in the hall, looking along it: on to the door
    assert not doors._stands_before(p, (at_the_door, 0.2, math.pi / 2)) and doors.faced is None


def test_blocked_between_leaf_and_handle_it_stands_and_does_not_follow_the_planner():
    """A new mission began between the posts of a door where a wall on the right leaves no way round the handle on the left. The
    planner's path knows neither leaf nor handle; before, the robot followed it, and only the stop zone of the L2 held it.

    Behind the posts as well: with 1.5 cm on each side the rear of its arm has no room to swing out. Only back leads on."""

    scan, handle = with_a_leaf(0.655, 1, right=0.36)
    doors = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL)
    doors.set_path(STRAIGHT)
    for _ in range(2):
        doors.look((0.92, 1.0), scan)
        doors.look_beside((0.92, 1.0), handle)
        doors.result((0.92, 1.0, 0.0), scan)
    [p] = doors.passages
    assert doors.waiting == "blocked" and not doors.spot((*p.seen.world(-0.7), 0.0))    # in front of it: it waits there
    assert not doors.inside
    x, y = map(float, p.seen.world(0.15))
    path = doors.result((x, y, 0.0), scan)
    assert doors.waiting == "blocked" and not doors.too_late and doors.inside           # so the planner is not asked here
    doors.look((x, y, 0.0), scan)
    assert doors.side_margin((x, y, 0.0)) == Limits().side_tight                         # and so it may go back
    assert len(path) == 2 and math.dist(path[-1], (x, y)) < 0.03 and doors.spot((x, y, 0.0)).in_a_door
    x, y = map(float, p.seen.world(0.36))
    path = doors.result((x, y, 0.0), scan)
    assert doors.waiting == "blocked" and doors.too_late and len(path) == 2 and math.dist(path[-1], (x, y)) < 0.03
    for along in (1.05, 1.13, 1.20, 1.30, 1.45):                        # out of it: on to the goal
        x, y = map(float, p.seen.world(along))
        doors.look((x, y), scan)
        assert len(doors.result((x, y, 0.4), scan)) > 10 and not doors.waiting, along
    assert p.passed


def test_a_goal_right_behind_the_door_stays_where_it_is():
    """The controller called the goal reached, the mission did not, and the robot stood 5 cm before it."""

    scan, handle = with_a_leaf(0.68, 1)
    doors, goal = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), (WALL_X + 1.02, 1.0)
    doors.set_path(resample([(0.0, 1.0), goal], 0.05))
    for _ in range(3):
        doors.look((0.92, 1.0), scan)
        doors.look_beside((0.92, 1.0), handle)
        doors.result((0.92, 1.0, 0.0), scan)
    [p] = doors.passages
    assert p.fitted
    for behind, aside in ((0.30, 0.01), (0.42, 0.02), (0.55, 0.055), (0.68, 0.07)):
        path = doors.result((*map(float, p.seen.world(behind, -aside)), 0.0), scan)
        assert not doors.waiting and path[-1] == pytest.approx(goal)
    assert not doors.over


END_OF_A_HALL = (                       # cells of 3 cm that the robot mapped at the study of Zuhause 3; 0.75 m of free rows between the blocks
"""
# # # ####     #
######################
#######################
                    ###
                    #####
                     ######## #### ## ################
                      ################################
                         #############################
""", """
                     #####
                    ######
                    ### ##
                    ######
                    ######
                    ######
###################### #################################
########################################################
""")


def test_where_the_map_shows_hardly_any_wall_beside_the_door_the_walls_around_give_its_direction():
    """Beside this door at the end of a hall of 1.10 m only 6 and 15 cm of its wall are left. On a line 12 degrees askew lie more
    points: the robot came to stand askew between the posts, and on the way in the door was not found at all (2026-12-25)."""

    above, below = (picture.strip("\n").split("\n") for picture in END_OF_A_HALL)
    rows = above + [""] * 24 + below
    walls = np.array([(0.03 * j, -0.03 * i) for i, row in enumerate(rows) for j, cell in enumerate(row) if cell == "#"])
    middle = -0.03 * (len(above) + 12)
    for ends, yaw in (([(1.85, middle), (0.65, middle + 0.25), (-0.6, middle)], math.pi), ([(1.85, middle), (-0.6, middle)], math.pi),
                      ([(-0.6, middle), (1.85, middle)], 0.0), ([(-0.6, middle + 0.1), (0.7, middle - 0.1), (1.85, middle)], 0.0)):
        [door] = doors_on(resample(ends, 0.05), walls, 0.015)
        assert abs(math.degrees(math.remainder(door.yaw - yaw, 2 * math.pi))) < 4.0 and abs(door.x - 0.69) < 0.12


def test_it_leaves_one_door_before_it_turns_so_that_the_l2_sees_the_next():
    """With its casters still at the edge of the first threshold it turned towards the next door, round the corner in the same hall.
    The wheels slipped, and it went back three times and gave up (calculated drive, 2026-12-24)."""

    next_x, next_y = WALL_X + 1.10, 1.9
    scan = np.vstack([scan_of(WALL_X, 1.0, width=0.68), scan_of(next_x, next_y, width=0.68)])
    doors = DoorPath(np.vstack([wall(WALL_X, 1.0, width=0.65), wall(next_x, next_y, width=0.65)]), HALF_CELL)
    doors.with_l2 = True
    doors.set_path(resample([(0.0, 1.0), (WALL_X + 0.35, 1.0), (next_x - 0.45, next_y), (next_x + 2.0, next_y)], 0.05))
    first, second = doors.passages                                      # and not the hall between them
    nothing = np.empty((0, 2))
    for _ in range(3):
        doors.look((1.1, 1.0), scan)
        doors.look_beside((1.1, 1.0, 0.0), nothing)
        doors.result((1.1, 1.0, 0.0), scan)
    second.looked = 0                                                   # through the first door it has not seen it well
    for x in (WALL_X - 0.05 + 0.10, WALL_X - 0.05 + 0.26, WALL_X - 0.05 + 0.31):
        doors.look((x, 1.0), scan)
        path = doors.result((x, 1.0, 0.0), scan)
        assert doors.inside and doors.over is (x > WALL_X + 0.15)       # straight on, and no steering on the threshold
        assert len(path) > 5 and np.abs(path[path[:, 0] < x + 0.30, 1] - 1.0).max() < 0.03
    # Arms and casters out of the first: now it goes in front of the next, and not on to the end of its straight run.
    x, y = WALL_X + 0.45, 1.0
    doors.look((x, y), scan)
    path = doors.result((x, y, 0.0), scan)
    assert not first.passed and doors.waiting == "not looked beside" and path[-1, 0] < next_x and path[-1, 1] > 1.3


def test_a_hall_hardly_wider_than_a_metre_is_no_door():
    """With a line of its own there the robot turned to and fro, was led along the hall when it only had to cross it, and back to the middle
    beside shoes that the L2 no longer saw from close by (whole software, Zuhause 3, 2026-12-25). A real door is narrower than what follows."""

    west, y = np.linspace(-3.0, 4.5, 300), 1.0
    hall = np.stack([np.full(300, WALL_X - 0.05 - 1.02), west], axis=1)
    walls = np.vstack([wall(WALL_X, y, width=0.78, y0=-3.0, y1=4.5), hall])                 # one door in the wall of the hall
    middle = WALL_X - 0.05 - 1.02 / 2
    into = resample([(middle, -1.5), (middle, 0.75), (WALL_X - 0.25, y), (4.0, y)], 0.05)
    assert [round(d.width, 1) for d in doors_on(into, walls, HALF_CELL)] == [0.8]
    assert doors_on(resample([(middle, -2.5), (middle, 4.0)], 0.05), walls, HALF_CELL) == []                    # past the door, along the hall
    # At the end of the hall stands a wall with a door of 0.88 m: that one counts, though it is hardly narrower.
    end = np.array([(x, 4.5 + dy) for x in np.arange(WALL_X - 1.12, WALL_X, 0.025) for dy in (0.0, 0.05, 0.10) if abs(x - middle) > 0.44])
    [last] = doors_on(resample([(middle, 1.8), (middle, 6.0)], 0.05), np.vstack([walls, end]), HALF_CELL)
    assert last.y == pytest.approx(4.55, abs=0.08) and 0.80 < last.width < 0.90


@pytest.mark.parametrize("hall, gap, doors", [(1.02, 0.98, 0), (1.10, 0.90, 1)])
def test_between_two_doors_beside_it_a_hall_is_no_door_where_the_map_draws_it_a_little_narrower(hall, gap, doors):
    """1.05 m wide, on the map 0.98 m in one place and 1.02 m beside it: that was a door, just where the robot stood and had to turn round
    (calculated drive, Zuhause 3, 2026-12-25). Where something really juts out by 20 cm it still is one."""

    along, walls = np.arange(-2.5, 3.5, 0.05), []
    for side, (begin, end) in ((1.0, (1.35, 2.15)), (-1.0, (-0.75, -0.05))):        # the doors in the walls of the hall
        for deep in (0.0, 0.05, 0.10):
            face = np.full(len(along), hall / 2 + HALF_CELL + deep)
            face[(np.abs(along - 0.7) < 0.11) & (deep == 0.0) & (side > 0)] -= hall - gap
            walls.append(np.stack([along, side * face], axis=1)[(along < begin) | (along > end)])
    found = doors_on(resample([(-2.0, 0.0), (3.0, 0.0)], 0.05), np.vstack(walls), HALF_CELL)
    assert len(found) == doors


@pytest.mark.parametrize("width, yaw, turns", [(0.96, 0.0, True), (0.96, math.pi, False), (0.70, 0.0, False)])
def test_between_posts_it_turns_on_the_spot_only_with_room_and_a_way_that_leads_back(width, yaw, turns):
    """It stood in a wide gap beside a handle, and the way led back. Not allowed to turn on the spot it drove a curve to the wall, and stood there
    for good (calculated drive, 2026-12-25)."""

    doors = DoorPath(wall(WALL_X, 1.0, width=width), HALF_CELL)
    doors.set_path(resample([(WALL_X + 0.12, 1.0), (0.4, 1.0)], 0.05))
    robot, scan = (WALL_X + 0.12, 1.0, yaw), scan_of(WALL_X, 1.0, width=width, seen_from=1.0)
    leaf = np.stack([WALL_X - np.arange(0.08, 0.80, 0.01), np.full(72, 1.0 + 0.41)], axis=1)
    handle = np.stack([WALL_X - RNG.uniform(0.60, 0.73, 6), 1.0 + 0.41 - RNG.uniform(0.045, 0.06, 6)], axis=1)
    for _ in range(3):
        doors.look(robot, np.vstack([scan, leaf]))
        doors.look_beside(robot, handle, np.vstack([scan, leaf]))
    doors.result(robot, np.vstack([scan, leaf]))
    [p] = doors.passages
    assert p.exact(Limits()) and p.beside(Limits())
    assert doors.inside is not turns


@pytest.mark.parametrize("drawn, room", [(0.55, 1.15), (0.55, 0.95), (0.62, 0.95)])
def test_a_door_beside_the_hall_that_the_map_draws_far_too_narrow_is_measured_from_in_front_of_it(drawn, room):
    """The map drew a door 13 cm too narrow, and only right in front of it is the robot believed so much more. It never got there: in
    a hall it is always nearer to the wall than the 0.60 m where it was to wait, and stopped where it was (calculated drives, 2026-12-24)."""

    hall = np.stack([np.full(110, WALL_X - 0.05 - room), np.linspace(-2.0, 3.5, 110)], axis=1)
    scan = np.vstack([scan_of(WALL_X, 1.0, width=0.68, noise=0.004), hall])
    doors = DoorPath(np.vstack([wall(WALL_X, 1.0, width=drawn, y0=-2.5), hall]), HALF_CELL)
    doors.with_l2 = True
    middle = WALL_X - 0.05 - room / 2
    doors.set_path(resample([(middle, -1.0), (middle, 0.75), (WALL_X - 0.25, 1.0), (4.0, 1.0)], 0.05))
    [door] = doors.passages
    x, y, yaw, said = middle, -0.4, math.pi / 2, []
    for _ in range(90):
        doors.look((x, y), scan)
        path = doors.result((x, y, yaw), scan)
        doors.look_beside((x, y, yaw), np.empty((0, 2)))
        said.append(doors.waiting)
        if not doors.waiting and door.seen is not None and path[-1, 0] > 3.5:       # now it leads through
            break
        way = path[int(np.hypot(path[:, 0] - x, path[:, 1] - y).argmin()):]
        at = way[min(len(way) - 1, 3)]
        yaw = math.atan2(at[1] - y, at[0] - x) if math.dist(at, (x, y)) > 0.01 else yaw
        if math.dist(way[-1], (x, y)) > 0.06:
            x, y = x + 0.05 * math.cos(yaw), y + 0.05 * math.sin(yaw)
    assert ("not measured" in said) is (drawn < 0.60) and said[-1] == ""
    assert door.seen.width == pytest.approx(0.68, abs=0.015) and abs(y - 1.0) < 0.13 and path[-1, 0] > 3.5


def test_from_the_hall_it_first_goes_in_front_of_the_middle_of_the_door_and_faces_it():
    """A hall of 1.15 m in front of the wall with the door. The robot comes along it, nearer to its other side."""

    hall = np.stack([np.full(90, WALL_X - 0.05 - 1.15), np.linspace(-1.0, 3.5, 90)], axis=1)
    scan, handle = with_a_leaf(0.78, 1)
    scan = np.vstack([scan, hall])
    doors = DoorPath(np.vstack([wall(WALL_X, 1.0, width=0.75), hall]), HALF_CELL)
    doors.with_l2 = True
    doors.set_path(resample([(1.2, -0.8), (1.2, 0.6), (1.6, 1.0), (4.0, 1.0)], 0.05))
    x, y, yaw, places = 1.20, 0.10, math.pi / 2, []
    for _ in range(40):
        doors.look((x, y), scan)
        path = doors.result((x, y, yaw), scan)
        if doors.passages[0].holds:
            break
        assert doors.waiting == "not looked beside"
        places.append(doors.passages[0].place)
        way = path[int(np.hypot(path[:, 0] - x, path[:, 1] - y).argmin()):]
        at = way[min(len(way) - 1, 3)]
        yaw = math.atan2(at[1] - y, at[0] - x)
        x, y = x + 0.05 * math.cos(yaw), y + 0.05 * math.sin(yaw)
    assert abs(y - 1.0) < 0.11 and x == pytest.approx(1.95 - 0.575, abs=0.08)       # in the middle of door and hall
    assert len({p for p in places if p is not None}) == 1
    for _ in range(2):
        assert doors.result((x, y, yaw), scan) == pytest.approx(np.array([(x, y), (x + 0.02, y)]), abs=2e-3)
        doors.look_beside((x, y, 0.0), handle)
    path = doors.result((x, y, 0.0), scan)
    assert not doors.waiting and doors.passages[0].beside(doors.limits) and path[-1, 0] > 3.5


def test_looking_first_it_decides_only_once_between_the_middle_and_where_it_stands():
    """The way to the middle was just as wide as needed. The noise of the LiDAR opened and shut it every few seconds, the robot turned to and
    fro, and while it turns no look counts: the order ended after 300 s in front of the bathroom door (calculated, invented home 12)."""

    scan, _ = with_a_leaf(0.68, 1)
    doors, robot = DoorPath(wall(WALL_X, 1.0, width=0.65), HALF_CELL), (1.05, 0.62, 0.0)
    doors.set_path(resample([robot[:2], (1.35, 1.0), (5.5, 1.0)], 0.05))
    for _ in range(3):
        doors.look(robot, scan)
    [p], needs = doors.passages, doors.limits.half_width + doors.limits.margin
    goes = lambda behind: np.ptp(doors._look_first(p, robot, np.array([(robot[0] - behind, robot[1])])), axis=0).max() > 0.2      # noqa: E731
    assert goes(needs + 0.01) and goes(needs + 0.01)
    assert not goes(needs - 0.01) and not goes(needs + 0.01) and not goes(0.60)
