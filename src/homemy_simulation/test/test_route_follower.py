"""Tests of the simulated operator's direction-pad decisions."""

import json
import math

import numpy as np
import pytest

from homemy_simulation.sim_controller_node import LineFollower, RouteFollower, load_follower


def test_turns_first_then_drives_straight():
    follower = RouteFollower([(2.0, 2.0)])
    assert follower.press((0.0, 0.0, 0.0)) == (1.0, 0.0)  # target to the left: turn left
    assert follower.press((0.0, 0.0, math.radians(40.0))) == (1.0, 0.0)  # 5 degrees off
    assert follower.press((0.0, 0.0, math.radians(42.0))) == (0.0, 1.0)  # 3 degrees off


def test_turns_right_for_targets_on_the_right():
    follower = RouteFollower([(1.0, -1.0)])
    assert follower.press((0.0, 0.0, 0.0)) == (-1.0, 0.0)


def test_corrects_only_beyond_the_start_threshold():
    follower = RouteFollower([(5.0, 0.0)])
    assert follower.press((0.0, 0.0, 0.0)) == (0.0, 1.0)
    assert follower.press((0.0, 0.0, math.radians(8.0))) == (0.0, 1.0)  # within 12 degrees
    assert follower.press((0.0, 0.0, math.radians(15.0))) == (-1.0, 0.0)


def test_advances_through_waypoints_and_stops_at_the_end():
    follower = RouteFollower([(1.0, 0.0), (1.0, 1.0)], tolerance_m=0.1)
    follower.press((0.95, 0.0, 0.0))
    assert follower.index == 1
    assert follower.press((1.0, 0.95, math.pi / 2)) == (0.0, 0.0)
    assert follower.done


def farthest_beside(person, line, late, before_x):
    """How far the axle gets from the line, in metres. Commands arrive so many cycles late, the drive takes over a new one only every
    0.1 s, and the motors have their ramps.

    Only before x: where it turns round, it rolls on over the end for as long as the command is late.
    """

    x, y, yaw, wheels, orders, worst = *line[0], 0.0, np.zeros(2), [(0.0, 0.0)] * late, 0.0
    a, b = np.array(line[:-1], dtype=float), np.array(line[1:], dtype=float)
    leg = b - a
    turn = forward = 0.0
    for tick in range(20 * 240):
        if person.done:
            return worst
        orders.append(person.press((x, y, yaw)))
        arrived = orders.pop(0)
        if tick % 2:
            turn, forward = arrived
        goal = np.array([0.12 * forward - 0.4 * turn * 0.2, 0.12 * forward + 0.4 * turn * 0.2])
        for _ in range(5):
            wheels += np.clip(goal - wheels, -0.02, 0.02)
            yaw += (wheels[1] - wheels[0]) / 0.4 * 0.01
            x, y = x + wheels.mean() * math.cos(yaw) * 0.01, y + wheels.mean() * math.sin(yaw) * 0.01
        at = np.clip(((np.array([x, y]) - a) * leg).sum(axis=1) / (leg ** 2).sum(axis=1), 0.0, 1.0)
        if x < before_x:
            worst = max(worst, float(np.hypot(*(a + at[:, None] * leg - (x, y)).T).min()))
    raise AssertionError(f"not done, on the way to point {person.index}")


@pytest.mark.parametrize("late", [2, 5])
def test_a_practised_person_keeps_to_a_curved_line_and_comes_back(late):
    """Through a door of 68 cm HomeMy has 3 cm on each side."""

    curve = [(round(0.06 * i, 3), round(0.12 * (math.cos(math.pi * 0.06 * i / 1.2) - 1), 4)) for i in range(28)]
    line = curve + [(2.2, -0.6)] + curve[::-1]
    person = LineFollower(line)
    assert farthest_beside(person, line, late, before_x=1.3) < 0.005
    assert person.done and person.press((0.0, 0.0, 0.0)) == (0.0, 0.0)


def test_too_near_to_a_post_the_person_goes_back_a_little_and_tries_again():
    line = [(round(0.06 * i, 3), 0.0) for i in range(30)]
    person, x, backwards = LineFollower(line, back_m=0.30), 0.0, []
    for _ in range(2000):
        # At 0.9 m it comes too near every time, however it drives there. The fourth time it goes on.
        turn, drive = person.press((x, 0.0, 0.0), 0.006 if 0.9 < x < 0.96 else 0.03)
        if drive < 0.0 and (not backwards or backwards[-1][1] < x):
            backwards.append((x, x))
        elif drive < 0.0:
            backwards[-1] = backwards[-1][0], x
        x += 0.005 * drive
        if person.done:
            break
    assert person.done and len(backwards) == 3
    assert all(begun == pytest.approx(0.905, abs=0.011) and begun - ended == pytest.approx(0.295, abs=0.011) for begun, ended in backwards)


@pytest.mark.parametrize("aside, askew", [(0.03, 0.0), (-0.01, 8.0), (0.01, -8.0)])
def test_going_back_the_person_gets_straight_again(aside, askew):
    person = LineFollower([(round(0.06 * i, 3), 0.0) for i in range(30)])
    x, y, yaw = 1.2, aside, math.radians(askew)
    while person.press((x, 0.0, 0.0), 0.03) and person.index < 20:          # it has come so far
        pass
    person.turning = False
    assert person.press((x, y, yaw), 0.005)[1] == -1.0
    while person.back_from is not None:
        turn, drive = person.press((x, y, yaw), 0.03)
        yaw += 0.4 * 0.05 * turn
        x, y = x + 0.12 * 0.05 * drive * math.cos(yaw), y + 0.12 * 0.05 * drive * math.sin(yaw)
    assert 0.38 < 1.2 - x < 0.44 and abs(y) < 0.012 and abs(math.degrees(yaw)) < 3.5


@pytest.mark.parametrize("room, pressed", [(0.03, (-1.0, 1.0)), (0.10, (-1.0, 0.0))])
def test_between_posts_the_person_steers_in_a_bend_and_not_on_the_spot(room, pressed):
    person = LineFollower([(round(0.06 * i, 3), 0.0) for i in range(30)])
    person.turning = False
    assert person.press((0.9, 0.0, math.radians(14.0)), room) == pressed


@pytest.mark.parametrize("way", [1, -1])
def test_with_a_caster_at_a_threshold_the_person_only_drives_straight_on(way):
    """Turning there set the casters across, one wheel spun for half a minute, and an arm touched the open leaf (GitHub, 2026-12-26)."""

    person = LineFollower([(round(0.06 * i, 3), 0.0) for i in range(40)][::way], sills=[(1.0, 1.1, -0.35, 0.35)])
    pressed = {}
    for along in np.arange(-0.10, 0.20, 0.01) if way > 0 else np.arange(0.20, -0.10, -0.01):       # of the casters, from the sill
        x = 1.0 + along + 0.166 * way
        pressed[round(along, 2)] = person.press((x, 0.02, (0.0 if way > 0 else math.pi) + math.radians(14.0)), 0.10)
    assert {pressed[a] for a in pressed if -0.03 < a < 0.13} == {(0.0, 1.0)}
    # Askew by 14 degrees one caster is 4 cm ahead of the middle of both, and the other one 4 cm behind it.
    assert any(turn for a, (turn, _) in pressed.items() if a < -0.06) and any(turn for a, (turn, _) in pressed.items() if a > 0.16)


def test_the_world_says_who_steers(tmp_path):
    floor = [{"name": "Schwelle", "box": [0.5, 0.6, -0.4, 0.4], "height": 0.005}, {"name": "Teppich", "box": [1, 2, 0, 1], "height": 0.01, "weich": True}]
    for person, kind in (({}, RouteFollower), ({"taps": True}, RouteFollower), ({"line": True, "ahead_m": 0.2}, LineFollower)):
        (tmp_path / "home.json").write_text(json.dumps({"mapping_route": {"waypoints": [[0, 0], [1, 0]], "person": person}, "floor_patches": floor}))
        follower = load_follower(str(tmp_path / "home.json"))
        assert type(follower) is kind and follower.waypoints == [(0.0, 0.0), (1.0, 0.0)]
    assert follower.ahead == 0.2 and follower.sills == [[0.5, 0.6, -0.4, 0.4]]
