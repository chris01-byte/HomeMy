"""The line with the most room through a narrow door (door_line.py), and where door_path.py uses it. All doors are invented."""

import math

import numpy as np
import pytest

from homemy_navigation.door_line import STEEPEST, TURN, room_along, roomiest
from homemy_navigation.door_path import (Door, DoorPath, Lane, Limits, back_of_the_wall, depth_of_the_frame, follow, juts, measure, resample,
                                          sides)

L = Limits()
FRONT, WIDE = 2.0, 0.68                 # the face of the wall, and the clear width of the door around y = 1
STRAIGHT = resample([(0.0, 1.0), (5.5, 1.0)], 0.05)


def line(a, b, step=0.006):
    a, b = np.array(a, dtype=float), np.array(b, dtype=float)
    return a + np.linspace(0.0, 1.0, max(2, round(float(np.hypot(*(b - a))) / step)))[:, None] * (b - a)


def a_deep_frame(open_to=85.0, depth=0.16, right=0.50, noise=0.004, seed=1):
    """(scan, handle, the same without noise): the frame is deeper than usual, the leaf on the left does not stand open quite
    far enough, and to the right a wall runs along the way behind the door."""

    half, away = WIDE / 2, math.radians(90.0 - open_to)
    leaf = lambda s, out=0.0: (FRONT + 0.06 + s * math.cos(away) - out * math.sin(away), 1.0 + half - s * math.sin(away) - out * math.cos(away))   # noqa: E731
    points = np.vstack([line((FRONT, 1.0 + half), (FRONT, 2.5)), line((FRONT, 1.0 - half), (FRONT, -0.5)),              # the face
                        line((FRONT, 1.0 + half), (FRONT + 0.06, 1.0 + half)), line((FRONT, 1.0 - half), (FRONT + depth, 1.0 - half)),
                        line((FRONT + depth, 1.0 - half), (FRONT + depth, 1.0 - right)), line((FRONT + depth, 1.0 - right), (FRONT + 0.62, 1.0 - right)),
                        line(leaf(0.0), leaf(0.80))])
    handle = np.array([leaf(s, out) for s in np.linspace(0.66, 0.78, 5) for out in (0.040, 0.055)])
    return points + np.random.default_rng(seed).normal(0.0, noise, points.shape), handle, points


def in_the_door(points):
    return points - (FRONT, 1.0)


def drive_through(scan, handle, truth, steps=60):
    """The robot goes 4 cm along every answer, exactly on it. (its poses relative to the door, the least real room)"""

    doors = DoorPath(np.vstack([line((FRONT + d, 1.33), (FRONT + d, 2.6), 0.05) for d in (0.02, 0.07)]
                               + [line((FRONT + d, 0.67), (FRONT + d, -0.6), 0.05) for d in (0.02, 0.07)]), 0.025)
    doors.set_path(STRAIGHT)
    robot, poses = (FRONT - 0.95, 1.0, 0.0), []
    for _ in range(3):
        doors.look(robot, scan)
        doors.look_beside(robot, handle, scan)
        doors.result(robot, scan)
    for _ in range(steps):
        doors.look(robot, scan)
        doors.look_beside(robot, handle, scan)
        path = doors.result(robot, scan)
        assert doors.waiting == "", (doors.waiting, robot)
        here = int(np.hypot(*(path - robot[:2]).T).argmin())
        ahead = path[here:here + 4]
        run = np.r_[0.0, np.cumsum(np.hypot(*np.diff(ahead, axis=0).T))]
        x, y = (float(np.interp(0.04, run, v)) for v in ahead.T)
        robot = (x, y, math.atan2(y - robot[1], x - robot[0]))
        poses.append((x - FRONT, y - 1.0, robot[2]))
        if doors.passages and doors.passages[0].passed or x > FRONT + 1.0:
            break
    poses = np.array(poses)
    way = poses[poses[:, 0] < 0.95]
    walls = room_along(way, in_the_door(truth), L.arms, L.half_width)
    return doors, poses, walls, room_along(way, in_the_door(handle), L.arms, L.half_width)


def test_through_a_deep_frame_with_a_leaf_not_quite_open_it_takes_the_line_with_the_most_room():
    """With fixed arcs, made for walls of 0.10 m and leaves at 90 degrees, the robot turned towards the handle's far side while its
    arms were still between the posts and stood there with 1 cm beside it (whole software, 2026-12-24)."""

    scan, handle, truth = a_deep_frame()
    doors, poses, walls, beside_the_handle = drive_through(scan, handle, truth)
    assert poses[-1, 0] > 0.90 and walls > 0.012 and beside_the_handle > 0.028
    assert np.degrees(np.abs(poses[:, 2])).max() < 23.0
    on_the_threshold = poses[(poses[:, 0] > L.over_from) & (poses[:, 0] < 0.16 + L.arms_behind), 2]
    assert np.degrees(np.abs(on_the_threshold)).max() < 7.0             # its edge would turn the robot square to it anyway

    # The usual line would have had less room, and that is why another one was searched for.
    assert any(p.used is not None and p.used.course is not None for p in doors.passages)
    door, [handles] = Door(FRONT, 1.0, 0.0, WIDE, True), [juts(Door(FRONT, 1.0, 0.0, WIDE), handle, L, scan)]
    usual = Lane.through(door, truth, L, handles)
    assert usual is None or usual.room(truth, L, handles, -0.30, 0.16) < walls - 0.003


def test_through_an_ordinary_door_the_usual_line_stays():
    scan, handle, truth = a_deep_frame(open_to=90.0, depth=0.10)
    doors, poses, walls, beside_the_handle = drive_through(scan, handle, truth)
    assert poses[-1, 0] > 0.90 and all(p.used is None or p.used.course is None for p in doors.passages)
    assert walls > 0.012 and beside_the_handle > 0.028


def test_the_handle_of_a_leaf_that_comes_towards_the_way_is_a_handle():
    scan, handle, _ = a_deep_frame()
    door = Door(FRONT, 1.0, 0.0, WIDE, True)
    assert not juts(door, handle, L)                                    # so far in the way it would be an obstacle ...
    [(key, jut)] = juts(door, handle, L, scan).items()                  # ... but it stands out of the leaf no further than others
    assert key == (1, 1) and 0.19 < jut.tip < 0.24
    somebody = np.array([(FRONT + 0.7, 1.05), (FRONT + 0.72, 1.12)])
    assert not juts(door, somebody, L, scan)


def test_a_post_that_the_l2_shows_for_a_moment_does_not_become_a_handle():
    """Now and then the L2 shows a whole wall. Points of a post 1 cm in front of it stayed as a handle, and from that the robot kept
    2.8 cm away: 2 cm beside the middle of a door in which it has 3 cm on each side (2026-12-24)."""

    scan, handle, _ = a_deep_frame(open_to=90.0, depth=0.24)
    doors = DoorPath(np.vstack([line((FRONT + d, 1.33), (FRONT + d, 2.6), 0.05) for d in (0.02, 0.07)]
                               + [line((FRONT + d, 0.67), (FRONT + d, -0.6), 0.05) for d in (0.02, 0.07)]), 0.025)
    doors.set_path(STRAIGHT)
    robot, [p] = (FRONT - 0.95, 1.0, 0.0), doors.passages
    post = np.array([(FRONT + 0.19, 1.0 - 0.332), (FRONT + 0.21, 1.0 - 0.329), (FRONT + 0.20, 1.0 - 0.331)])
    nothing_there = scan[~((np.abs(scan[:, 0] - FRONT - 0.20) < 0.06) & (scan[:, 1] < 1.0))]          # hidden just now
    for _ in range(3):
        doors.look(robot, scan)
        doors.look_beside(robot, handle, scan)
    assert set(p.beside(L)) == {(1, 1)}
    for _ in range(3):
        doors.look_beside(robot, np.vstack([handle, post]), nothing_there)
    assert set(p.beside(L)) == {(1, 1)}                                 # the handle stays, the post is none
    doors.result(robot, scan)
    assert abs(float(p.used.across(0.10))) < 0.012


def test_how_deep_the_posts_are_is_seen_from_in_front_of_the_door():
    door = Door(FRONT, 1.0, 0.0, WIDE, True)
    for depth in (0.10, 0.16, 0.24):
        assert depth_of_the_frame(door, a_deep_frame(depth=depth)[0]) == pytest.approx(depth, abs=0.02)     # the leaf goes on, the other post ends
    assert depth_of_the_frame(door, np.zeros((0, 2))) is None


def from_the_side_of_the_leaf(open_to, seed=1):
    """What the small LiDAR sees of a door whose leaf stands in front of the wall on the left and hides the wall there."""

    away = math.radians(90.0 - open_to)
    points = np.vstack([line((0.0, 0.34), (-0.80 * math.cos(away), 0.34 - 0.80 * math.sin(away))),                      # the leaf
                        line((0.0, 0.34), (0.12, 0.34)), line((0.0, -0.34), (0.12, -0.34)), line((0.0, -0.34), (0.0, -0.74))])
    return points + np.random.default_rng(seed).normal(0.0, 0.004, points.shape)


@pytest.mark.parametrize("open_to", [82.0, 85.0, 90.0, 97.0])
def test_a_leaf_that_does_not_stand_square_does_not_turn_the_door(open_to):
    """All leaves of the invented homes stood at exactly 90 degrees. One at 85 turned the whole measurement by 6 degrees, and the
    robot went through askew with 3 mm beside its arm, sure that it went straight (2026-12-24)."""

    seen = [measure(Door(0.0, 0.0, math.radians(1.0), 0.66), from_the_side_of_the_leaf(open_to, seed)) for seed in range(8)]
    assert all(door is not None and abs(math.degrees(door.yaw)) < 2.0 and abs(door.y - door.x * math.tan(door.yaw)) < 0.015 for door in seen)
    assert abs(np.mean([math.degrees(door.yaw) for door in seen])) < 1.0


@pytest.mark.parametrize("open_to", [82.0, 90.0, 97.0])
def test_from_between_the_posts_the_leaf_tells_the_direction_at_whatever_angle_it_stands(open_to):
    """There the wall is hardly seen any more. The leaf stands to the door as it did before, also when the position has turned."""

    door, points = Door(0.0, 0.0, 0.0, 0.68, True), from_the_side_of_the_leaf(open_to)
    picture = sides(door, points)
    without_the_wall = from_the_side_of_the_leaf(open_to, seed=2)
    without_the_wall = without_the_wall[~((np.abs(without_the_wall[:, 0]) < 0.02) & (without_the_wall[:, 1] < -0.35))]
    for turn, aside in ((0.0, 0.0), (5.0, 0.03), (-4.0, -0.02)):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        seen = follow(door, picture, without_the_wall @ np.array([[c, s], [-s, c]]) + (0.0, aside))
        assert seen is not None and math.degrees(seen.yaw) == pytest.approx(turn, abs=0.8)
        assert seen.y - seen.x * math.tan(seen.yaw) == pytest.approx(aside, abs=0.006)


def test_a_wall_further_on_does_not_make_the_door_deeper_than_its_posts():
    scan, _, _ = a_deep_frame(depth=0.14)
    beyond = np.vstack([scan, line((FRONT + 0.33, 0.45), (FRONT + 0.33, 0.05))])
    doors = DoorPath(np.vstack([line((FRONT + d, 1.33), (FRONT + d, 2.6), 0.05) for d in (0.02, 0.07)]
                               + [line((FRONT + d, 0.67), (FRONT + d, -0.6), 0.05) for d in (0.02, 0.07)]), 0.025)
    doors.set_path(STRAIGHT)
    for along in (-0.95, -0.80, -0.60, -0.40, -0.20, 0.0, 0.08, 0.14):
        doors.look((FRONT + along, 1.0), beyond)
    assert doors.passages[0].far() == pytest.approx(0.14, abs=0.025)


def test_a_wall_along_the_way_is_not_the_back_of_the_wall():
    """Of it the points beside the robot are most. They went along with it, and the door seemed to move by 15 cm (2026-12-24)."""

    door = Door(FRONT, 1.0, 0.0, WIDE, True)
    along = line((FRONT + 0.10, 0.52), (FRONT + 0.50, 0.52))
    assert back_of_the_wall(door, along) is None
    back = line((FRONT + 0.16, 0.55), (FRONT + 0.16, 0.10))
    assert back_of_the_wall(door, np.vstack([along, back])) == pytest.approx(0.16, abs=0.01)


def test_a_foot_in_the_middle_of_the_door_bars_the_way():
    """Only the edge of the robot was looked at once: the foot lay between its corners, and the way led over it."""

    posts = np.vstack([line((0.0, side * 0.34), (0.10, side * 0.34)) for side in (1, -1)])
    free = roomiest(posts, np.zeros((0, 2)), L.arms, L.half_width, -0.8, 1.0, (0.19, 0.27, 0.33))
    assert free[:, 3].min() == pytest.approx(0.03, abs=0.004) and np.abs(free[:, 1]).max() < 0.02
    for across in (-0.2, -0.05, 0.0, 0.06, 0.15):
        foot = across + np.array([(0.05, 0.0), (0.05, 0.02), (0.07, 0.01)]) * (1, 1) - (across, 0.0)
        found = roomiest(np.vstack([posts, foot]), np.zeros((0, 2)), L.arms, L.half_width, -0.8, 1.0, (0.19, 0.27, 0.33))
        assert found is None or found[:, 3].min() < L.side_tight, across


def test_it_crosses_the_threshold_squarely_even_if_askew_there_were_more_room():
    """At 0.05 m/s the casters straighten the robot at a threshold of 5 mm: 9 degrees askew into it are 9 degrees turned there, and
    then the arms are somewhere else than planned (whole physics, 2026-12-24)."""

    posts = np.vstack([line((0.0, side * 0.34), (0.15, side * 0.34)) for side in (1, -1)])
    handle = np.array([(x, 0.20) for x in (0.52, 0.56, 0.60, 0.64)])
    found = roomiest(posts, handle, L.arms, L.half_width, -0.8, 1.0, (0.19, 0.32, 0.38), None, 0.023)
    crossing = found[(found[:, 0] > 0.18) & (found[:, 0] < 0.39)]
    assert np.degrees(np.abs(crossing[:, 2])).max() < 4.5
    assert found[:, 3].min() > 0.012


def test_the_line_goes_on_from_where_the_robot_is_and_does_not_steer_on_the_threshold():
    scan, handle, truth = a_deep_frame(noise=0.0)
    start = (-0.012, math.radians(-6.0))
    found = roomiest(in_the_door(scan), in_the_door(handle), L.arms, L.half_width, 0.02, 1.0, (0.19, 0.33, 0.39), start, 0.023)
    assert tuple(found[0, :3]) == pytest.approx((0.02, *start))
    crossing = found[(found[:, 0] > 0.195) & (found[:, 0] < 0.34), 2]
    assert np.ptp(crossing) < 1e-9
    assert np.abs(np.diff(found[:, 2])).max() < 2 * TURN + 1e-9 and np.abs(found[:, 2]).max() < (STEEPEST + 0.5) * TURN
    assert np.allclose(np.diff(found[:, 1]), 0.025 * np.tan((found[1:, 2] + found[:-1, 2]) / 2))              # it can be rolled
    real = min(room_along(found, in_the_door(truth), L.arms, L.half_width), room_along(found, in_the_door(handle), L.arms, L.half_width) - 0.023)
    assert found[:, 3].min() == pytest.approx(real, abs=0.005)
    assert roomiest(in_the_door(scan), in_the_door(handle), L.arms, L.half_width, 0.02, 1.0, (0.19, 0.33, 0.39), (0.0, 0.6)) is None      # wedged in
