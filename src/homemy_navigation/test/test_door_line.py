"""The line with the most room through a narrow door (door_line.py), and where door_path.py uses it. All doors are invented."""

import dataclasses
import math
import pathlib

import numpy as np
import pytest
import yaml

from homemy_navigation import door_line
from homemy_navigation.door_line import STEEPEST, TURN, room_along, roomiest
from homemy_navigation.door_path import (Door, DoorPath, Lane, Limits, back_of_the_wall, depth_of_the_frame, follow, juts, measure, resample,
                                          sides, straighten)

L = Limits()
GEOMETRY = pathlib.Path(__file__).resolve().parents[2] / "homemy_description" / "config" / "geometry.yaml"
FRONT, WIDE = 2.0, 0.68                 # the face of the wall, and the clear width of the door around y = 1
STRAIGHT = resample([(0.0, 1.0), (5.5, 1.0)], 0.05)


def line(a, b, step=0.006):
    a, b = np.array(a, dtype=float), np.array(b, dtype=float)
    return a + np.linspace(0.0, 1.0, max(2, round(float(np.hypot(*(b - a))) / step)))[:, None] * (b - a)


def a_deep_frame(open_to=85.0, depth=0.16, right=0.50, noise=0.004, seed=1, wide=WIDE):
    """(scan, handle, the same without noise): the frame is deeper than usual, the leaf on the left does not stand open quite
    far enough, and to the right a wall runs along the way behind the door."""

    half, away = wide / 2, math.radians(90.0 - open_to)
    leaf = lambda s, out=0.0: (FRONT + 0.06 + s * math.cos(away) - out * math.sin(away), 1.0 + half - s * math.sin(away) - out * math.cos(away))   # noqa: E731
    points = np.vstack([line((FRONT, 1.0 + half), (FRONT, 2.5)), line((FRONT, 1.0 - half), (FRONT, -0.5)),              # the face
                        line((FRONT, 1.0 + half), (FRONT + 0.06, 1.0 + half)), line((FRONT, 1.0 - half), (FRONT + depth, 1.0 - half)),
                        line((FRONT + depth, 1.0 - half), (FRONT + depth, 1.0 - right)), line((FRONT + depth, 1.0 - right), (FRONT + 0.62, 1.0 - right)),
                        line(leaf(0.0), leaf(0.80))])
    handle = np.array([leaf(s, out) for s in np.linspace(0.66, 0.78, 5) for out in (0.040, 0.055)])
    return points + np.random.default_rng(seed).normal(0.0, noise, points.shape), handle, points


def replace_views(jut, views):
    return dataclasses.replace(jut, views=views)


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


def test_behind_a_wide_door_it_keeps_away_from_a_leaf_that_leans_into_the_way():
    """The usual line left 2.4 cm beside the leaf, and the motion gate, which asks for 3, held the robot there until the mission gave
    up (calculated drive, 2026-12-24)."""

    scan, _, truth = a_deep_frame(open_to=82.0, depth=0.10, right=1.2, wide=0.80)
    doors = DoorPath(np.vstack([line((FRONT + d, 1.0 + side * 0.40), (FRONT + d, 1.0 + side * 1.6), 0.05) for d in (0.02, 0.07) for side in (1, -1)]), 0.025)
    doors.set_path(resample([(0.0, 1.03), (FRONT + 0.70, 1.03), (FRONT + 1.10, 0.7), (FRONT + 1.8, 0.4)], 0.05))
    robot, poses = (FRONT - 0.95, 1.0, 0.0), []
    for _ in range(60):
        doors.look(robot, scan)
        path = doors.result(robot, scan)
        ahead = path[int(np.hypot(*(path - robot[:2]).T).argmin()):][:4]
        run = np.r_[0.0, np.cumsum(np.hypot(*np.diff(ahead, axis=0).T))]
        x, y = (float(np.interp(0.04, run, column)) for column in ahead.T)
        turn = math.remainder(math.atan2(y - robot[1], x - robot[0]) - robot[2], 2.0 * math.pi)
        if abs(turn) > 0.35:                                            # so far askew the controllers turn on the spot
            x, y, turn = robot[0], robot[1], math.copysign(0.10, turn)
        robot = (x, y, robot[2] + turn)
        poses.append((x - FRONT, y - 1.0, robot[2]))
        if x > FRONT + 1.05:
            break
    poses = np.array(poses)
    assert poses[-1, 0] > 1.0 and room_along(poses, in_the_door(truth), L.arms, L.half_width) > L.margin + 0.003
    assert doors.side_margin((FRONT + 0.1, 1.0, 0.0)) is None           # the usual margin stays


def test_past_a_corner_that_leaves_just_enough_room_it_goes_on_and_does_not_wait_in_front_of_the_door():
    """An open leaf on the right and the corner of a cupboard on the left, 0.9 m in front of the door. The usual line keeps 3 cm from
    everything there. It was joined 7 mm beside that corner, or not at all, and then the robot waited in front of a door that it
    fits through (random doors, 2026-12-24)."""

    half = WIDE / 2
    corner = np.array([FRONT - 0.91, 1.0 + 0.336])
    truth = np.vstack([line((FRONT, 1.0 + side * half), (FRONT + 0.09, 1.0 + side * half)) for side in (1, -1)]
                      + [line((FRONT, 1.0 + half), (FRONT, 2.4)), line((FRONT, 1.0 - half), (FRONT - 0.70, 1.0 - half - 0.04)),
                         line(corner, corner + (0.23, 0.19)), line(corner, corner + (-0.19, 0.23))])
    handle = np.array([(FRONT - along, 1.0 - 0.32 - out) for along in (0.55, 0.60, 0.65) for out in (0.0, 0.02)])
    scan = truth + np.random.default_rng(1).normal(0.0, 0.004, truth.shape)
    doors = DoorPath(np.vstack([line((FRONT + d, 1.0 + side * 0.33), (FRONT + d, 1.0 + side * 1.0), 0.05) for d in (0.02, 0.07) for side in (1, -1)]), 0.025)
    doors.set_path(STRAIGHT)
    robot = (FRONT - 1.5, 1.0, 0.0)
    for _ in range(3):
        doors.look(robot, scan)
        doors.look_beside(robot, handle, scan)
        path = doors.result(robot, scan)
    assert (-1, -1) in doors.passages[0].beside(L) and doors.waiting == ""
    q = in_the_door(path)
    q = np.column_stack([q, np.unwrap(np.arctan2(*np.gradient(q, axis=0).T[::-1]))])[(q[:, 0] > -1.3) & (q[:, 0] < 0.3)]
    assert room_along(q, in_the_door(truth), L.arms, L.half_width) > 0.010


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


def test_what_was_seen_beside_a_door_that_was_thought_to_be_somewhere_else_is_forgotten():
    """Measured from beside it the door was askew. Walls near its axis became handles on both sides, and the robot waited in front of
    an open door until the mission gave up (calculated drive, 2026-12-24)."""

    door = Door(FRONT, 1.0, 0.0, 0.80, True)
    wall_across = line((FRONT - 0.70, 0.85), (FRONT - 0.30, 0.85))
    assert not juts(door, np.array([(FRONT - 0.50, 0.89), (FRONT - 0.52, 0.90)]), L, wall_across)
    scan, handle, _ = a_deep_frame(open_to=90.0, depth=0.10, wide=0.80)
    doors = DoorPath(np.vstack([line((FRONT + d, 1.0 + side * 0.40), (FRONT + d, 1.0 + side * 1.6), 0.05) for d in (0.02, 0.07) for side in (1, -1)]), 0.025)
    doors.set_path(STRAIGHT)
    robot, [p] = (FRONT - 1.1, 1.0, 0.0), doors.passages
    c, s = math.cos(math.radians(7.0)), math.sin(math.radians(7.0))
    askew = (scan - (FRONT, 1.0)) @ np.array([[c, s], [-s, c]]) + (FRONT, 1.0)
    doors.look(robot, askew[askew[:, 0] < FRONT + 0.12])                # without the leaf: nothing to follow it by
    p.out[-1, 1] = p.out[-1, -1] = replace_views(juts(Door(FRONT, 1.0, 0.0, 0.80), handle, L, scan)[1, 1], 3)
    doors.look(robot, scan)
    assert abs(math.degrees(p.seen.yaw)) < 1.5 and not p.beside(L)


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


@pytest.mark.parametrize("turned", [14.0, -16.0, 20.0, -22.0])
def test_a_threshold_that_turns_the_robot_far_does_not_lose_the_door(turned):
    """It came to the edge 14 degrees askew, was square to it a second later, and still believed in the 14 degrees. The door was looked
    for within 12, was never found again, and everything the robot did behind it was turned by that much (2026-12-24)."""

    door, points = Door(0.0, 0.0, 0.0, 0.68, True), in_the_door(a_deep_frame()[0])
    picture = sides(door, points)
    robot = np.array([0.32, -0.04])
    c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned))
    believed = (in_the_door(a_deep_frame(seed=3)[0]) - robot) @ np.array([[c, s], [-s, c]]) + robot
    seen = follow(door, picture, believed, robot=robot)
    assert seen is not None and math.degrees(seen.yaw) == pytest.approx(turned, abs=1.0)
    assert seen.local([robot])[0, 1] == pytest.approx(robot[1], abs=0.008)                       # and where it is between the posts
    somewhere_else = np.random.default_rng(2).uniform((-0.9, -0.6), (0.9, 0.6), (400, 2))
    assert follow(door, picture, somewhere_else, robot=robot) is None


def test_with_the_casters_on_the_threshold_it_does_not_steer_towards_the_next_door_yet():
    """On a searched line the path went on to the next door, round the corner in the same hall, while the casters were still on the
    threshold. Looking 0.7 m ahead the robot steered 19 degrees askew, the wheels slipped, and it stuck (calculated drive, 2026-12-24)."""

    scan, _, _ = a_deep_frame()
    keep = ~((scan[:, 0] > FRONT + 0.17) & (scan[:, 1] < 0.80))         # behind the door is a hall, 0.74 m wide
    scan = np.vstack([scan[keep], line((FRONT + 0.16, 0.67), (FRONT + 0.16, -2.0)), line((FRONT + 0.90, 1.2), (FRONT + 0.90, -2.0))])
    doors = DoorPath(np.vstack([line((FRONT + d, 1.33), (FRONT + d, 2.6), 0.05) for d in (0.02, 0.07)]
                               + [line((FRONT + d, 0.67), (FRONT + d, -0.6), 0.05) for d in (0.02, 0.07)]), 0.025)
    doors.set_path(np.vstack([line((0.0, 1.0), (FRONT + 0.53, 1.0), 0.05), line((FRONT + 0.53, 0.95), (FRONT + 0.53, -2.0), 0.05)]))
    for along in (-0.95, -0.95, -0.95, -0.6, -0.3, 0.0, 0.10):
        robot = (FRONT + along, 1.0, 0.0)
        doors.look(robot, scan)
        doors.look_beside(robot, np.empty((0, 2)), scan)
        doors.result(robot, scan)
    [p] = doors.passages
    assert p.used.course is not None and not p.used.handle_behind
    for along in (0.21, 0.26, 0.31):
        robot = (FRONT + along, 1.0 + float(p.used.across(along)), 0.0)
        doors.look(robot, scan)
        path = doors.result(robot, scan)
        assert doors.over and p.after < 0.60
        assert math.dist(path[-1], robot[:2]) == pytest.approx(0.70, abs=0.06) and np.abs(path[:, 1] - robot[1]).max() < 0.12
    robot = (FRONT + 0.48, robot[1], 0.0)                               # off the threshold: now it turns
    doors.look(robot, scan)
    path = doors.result(robot, scan)
    assert not doors.over and path[-1, 1] < 0.0


def test_the_line_that_is_kept_goes_along_with_the_door():
    """A threshold had turned the robot by 10 degrees, and from there no new line led past the handle. It kept the last one where the
    door had seemed to be before, and drove 10 degrees beside it (calculated drive, 2026-12-24)."""

    scan, handle, _ = a_deep_frame()
    doors = DoorPath(np.vstack([line((FRONT + d, 1.33), (FRONT + d, 2.6), 0.05) for d in (0.02, 0.07)]
                               + [line((FRONT + d, 0.67), (FRONT + d, -0.6), 0.05) for d in (0.02, 0.07)]), 0.025)
    doors.set_path(STRAIGHT)
    for along in (-0.95, -0.95, -0.95, -0.6, -0.3, 0.0, 0.10):
        robot = (FRONT + along, 1.0, 0.0)
        doors.look(robot, scan)
        doors.look_beside(robot, handle, scan)
        doors.result(robot, scan)
    [p] = doors.passages
    before, x, y = p.used, FRONT + 0.46, 1.0 - 0.005                    # not to the side at all yet: too late to get past the handle
    c, s = math.cos(math.radians(10.0)), math.sin(math.radians(10.0))
    turned = lambda points: (points - (x, y)) @ np.array([[c, s], [-s, c]]) + (x, y)               # noqa: E731
    doors.look((x, y), turned(scan))
    path = doors.result((x, y, math.radians(10.0)), turned(scan))
    assert math.degrees(p.seen.yaw) == pytest.approx(10.0, abs=1.0) and p.used.door.yaw == pytest.approx(p.seen.yaw, abs=0.01)
    q = p.seen.local(path)
    ahead = q[(q[:, 0] > 0.46) & (q[:, 0] < 0.75)]
    assert np.abs(ahead[:, 1] - before.across(ahead[:, 0])).max() < 0.02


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


@pytest.mark.parametrize("depth, handle_at, start", [(0.20, 0.50, (-0.45, 0.009, -5.0)), (0.20, 0.50, (-0.20, -0.002, 1.0)),
                                                     (0.16, 0.56, (-0.45, 0.005, -5.0))])
def test_a_place_that_leads_against_the_wall_does_not_spoil_the_one_beside_it(depth, handle_at, start):
    """Places 1 cm apart, and between two of them the mean. With a tenth of the price of a wall in it, a way with 20 mm of room seemed
    impossible, and the robot took one with 5 mm instead: at 64 of 432 invented doors more than 5 mm were given away (2026-12-24)."""

    wide = 0.68
    half, away = wide / 2, math.radians(2.0)            # the leaf stands open to 88 degrees
    leaf = lambda s, out=0.0: (depth + s * math.cos(away) - out * math.sin(away), half - s * math.sin(away) - out * math.cos(away))   # noqa: E731
    points = np.vstack([line((0.0, half), (0.0, 1.2)), line((0.0, -half), (0.0, -1.2)), line((0.0, half), (depth, half)),
                        line((0.0, -half), (depth, -half)), line(leaf(0.0), leaf(wide + 0.03))])
    handle = np.array([leaf(s, 0.06) for s in np.arange(handle_at, handle_at + 0.12, 0.01)])
    found = roomiest(points, handle, L.arms, L.half_width, start[0], 1.2, (0.19, depth + 0.17, depth + 0.23),
                     (start[1], math.radians(start[2])), 0.023)
    coming = found[(found[:, 0] > max(-0.3, start[0] + 0.05)) & (found[:, 0] < 0.95)]
    assert coming[:, 3].min() > 0.018                   # 11 mm before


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


def tight_door(half_right, half_left=0.34):
    """A narrow door whose right post seems to stand closer to its axis than it does: one noisy view from far away."""

    return np.vstack([line((FRONT, 1.0 + half_left), (FRONT, 2.5)), line((FRONT, 1.0 - half_right), (FRONT, -0.5)),
                      line((FRONT, 1.0 + half_left), (FRONT + 0.10, 1.0 + half_left)), line((FRONT, 1.0 - half_right), (FRONT + 0.10, 1.0 - half_right))])


def through(points, robot, last_line=None):
    path = resample([robot[:2], (1.75, 1.0), (5.5, 1.0)], 0.05)
    return straighten(path, Door(FRONT, 1.0, 0.0, WIDE), points, robot=robot, depth=0.10, last_line=last_line)


def test_from_far_away_a_little_less_room_on_the_usual_line_makes_it_search_no_other():
    """5 mm for a moment, where it had 3 cm: noise. The robot took a searched line and kept to such ones for 22 answers, which began now to
    the left and now to the right of the door, 20 s long (calculated drive, 2026-12-25)."""

    beside, before = (FRONT - 0.90, 0.40, 0.6), (FRONT - 0.30, 1.0, 0.0)
    usual = through(tight_door(0.34), beside)[3]
    assert usual.course is None
    noisy = tight_door(0.3155)
    assert through(noisy, beside, usual)[3].course is None                  # still a metre away, and the usual line was good a second ago
    searched = through(noisy, before, usual)[3]
    assert searched.course is not None                                      # right in front of it the view is exact: that counts
    assert through(tight_door(0.34), beside, searched)[3].course is None    # and from beside it the usual line again, as soon as it has room
    assert through(tight_door(0.34), before, searched)[3].course is not None                # on a searched line it stays on it


def test_the_searched_line_begins_on_the_side_from_which_the_robot_comes():
    walls = tight_door(0.345, 0.345) - (FRONT, 1.0)
    straight = (0.19, 0.27, 0.33)
    left, right = (roomiest(walls, np.empty((0, 2)), L.arms, L.half_width, -0.80, 1.0, straight, side=side) for side in (0.6, -0.6))
    assert left[0, 1] > 0.10 and right[0, 1] < -0.10
    assert np.abs(left[(left[:, 0] > -0.15) & (left[:, 0] < 0.30), 1]).max() < 0.03        # between the posts it is in the middle all the same


def test_the_circles_of_a_hand_that_carries_cover_it_and_not_much_more():
    corners = np.array(yaml.safe_load(GEOMETRY.read_text())["carrying_hands"]["outline"])
    x, y, radius = np.array(door_line.HANDS).T
    ahead = np.vstack([a + (b - a) * np.linspace(0, 1, 30)[:, None] for a, b in zip(corners[1:5], corners[2:6])])       # its outer edge from the arm to the tip
    apart = (np.hypot(ahead[:, 0:1] - x, ahead[:, 1:2] - y) - radius).min(axis=1)
    assert apart.max() < 0.004 and apart.min() > -0.004
    assert max(x + radius) == pytest.approx(corners[:, 0].max(), abs=0.001) and max(y + radius) == pytest.approx(corners[:, 1].max(), abs=0.001)


def test_a_hand_counts_for_posts_and_not_for_handles():
    course, arms = np.array([[0.0, 0.0, 0.0]]), (0.04, 0.14)
    post = np.array([[0.17, 0.32]])                                         # beside the left hand, ahead of the base and of the arms
    assert door_line.room_along(course, post, arms, 0.31) > 0.08
    assert door_line.room_along(course, post, arms, 0.31, True) == pytest.approx(0.0189, abs=0.002)
    assert len(door_line._shape(arms, 0.31, True)[0]) == len(door_line._shape(arms, 0.31)[0])       # what a handle at 1.05 m could meet
