"""Doors: found on the saved map, measured by the LiDAR, driven straight through the middle."""

import math

import numpy as np
import pytest

from homemy_navigation.door_path import Door, DoorPath, Limits, clearance, doors_on, measure, resample, straighten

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


def test_between_the_posts_a_lost_scan_changes_nothing_and_behind_the_door_it_is_done():
    doors, scan = DoorPath(wall(WALL_X, 1.0), HALF_CELL), scan_of(WALL_X, 1.0)
    doors.set_path(slanted())
    doors.look((1.5, 1.0), scan)
    straight = doors.result((1.5, 1.0), scan)
    crowd = np.vstack([scan, [(WALL_X, 1.1), (WALL_X, 1.12)]])          # someone steps into the door
    doors.look((WALL_X, 1.0), crowd)
    assert doors.result((WALL_X, 1.0), crowd) is straight               # the motion gate stops, the path does not jump
    behind = (WALL_X + Limits().after + 0.1, 1.2)
    doors.look(behind, scan)
    assert doors.passages[0].passed and doors.result(behind, scan) is doors.path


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
