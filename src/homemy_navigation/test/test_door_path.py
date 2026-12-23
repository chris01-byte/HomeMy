"""Doors: found on the saved map, measured by the LiDAR, driven straight through the middle."""

import math

import numpy as np
import pytest

from homemy_navigation.door_path import (Door, DoorPath, Limits, clearance, doors_on, follow, measure, resample, seen_by_the_l2_alone,
                                         sides, straighten)

HALF_CELL = 0.025
WALL_X, NEXT_X = 2.0, 3.9               # two walls across the way, 1.9 m apart
RNG = np.random.default_rng(4)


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


def test_a_new_plan_through_the_same_door_keeps_the_measurement():
    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(slanted())
    doors.look((1.0, 0.6), scan)
    seen = doors.passages[0].seen
    doors.set_path(slanted(x0=1.0, y0=0.6))
    assert doors.passages[0].seen == seen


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
    for elsewhere in ((0.9, 1.0, 0.0), (1.7, 1.06, 0.0), (1.7, 1.0, 0.25), (WALL_X + 0.9, 1.0, 0.0)):
        assert doors.side_margin(elsewhere) is None, elsewhere           # far away, beside it, askew, behind it
    doors.look((WALL_X + 0.8, 1.0), scan)
    assert doors.side_margin((1.7, 1.0, 0.0)) is None                    # passed

    for width, margin in ((0.72, 0.01), (0.80, None)):
        doors, scan = narrow_door(width, width - 0.03)
        doors.set_path(slanted())
        doors.look((1.0, 0.7), scan)
        doors.result((1.0, 0.7, 0.0), scan)
        assert doors.side_margin((1.7, 1.0, 0.0)) == margin, width


def test_a_wide_door_never_makes_the_robot_wait():
    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(slanted())
    doors.result((1.0, 0.7), scan)
    assert doors.waiting == "" and not doors.precise


def test_somebody_in_a_narrow_door_stops_the_robot_in_front_of_it():
    doors, scan = narrow_door()
    doors.set_path(slanted())
    doors.look((0.6, 0.5), scan)
    foot = np.vstack([scan, [(WALL_X, 1.05), (WALL_X, 1.07), (WALL_X + 0.02, 1.06)]])
    path = doors.result((0.6, 0.5), foot)
    assert doors.waiting == "blocked" and ends(path, doors)[0] < -0.34
    path = doors.result((0.6, 0.5), scan)                                # gone again
    assert doors.waiting == "" and np.allclose(path[-1], slanted()[-1])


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


def test_the_path_always_comes_past_the_robot():
    """Worked out anew on the way, it once left the planner's path behind the robot, 1.1 m away, and the robot turned back."""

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
