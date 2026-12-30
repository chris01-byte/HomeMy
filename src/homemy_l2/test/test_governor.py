import math

import numpy as np
import pytest

from homemy_l2.governor import CREEP, Governor
from homemy_l2.zones import BRAKING, DRIVE, FRONT, MONITOR, zones

FREE = (0.8, 1.3, 1.3, 1.3, 1.3)


def governor(ahead=None, y=0.0, arms=None, at=10.0):
    g = Governor()
    g.on_obstacles(at, np.empty((0, 3)) if ahead is None else np.array([[FRONT + ahead, y, 0.5]] * 3))
    g.on_arms(at, *(arms or FREE))
    return g


def test_a_free_way_changes_nothing():
    assert governor(arms=FREE).limit(0.5, 0.2, 10.1) == (0.5, 0.2)
    assert governor(2.0).limit(0.5, 0.0, 10.1) == (0.5, 0.0)
    assert governor(0.2, y=0.5).limit(0.5, 0.0, 10.1) == (0.5, 0.0)         # beside its way


def test_slower_the_closer_and_a_gentle_stop_in_the_end():
    speeds = [governor(d).limit(0.5, 0.0, 10.1)[0] for d in (1.5, 0.6, 0.45, 0.35, 0.26, 0.2, 0.12, 0.07)]
    assert speeds == sorted(speeds, reverse=True) and speeds[0] == 0.5 and speeds[-1] == 0.0
    assert len(set(speeds)) >= 4


def test_keeps_out_of_the_stop_zones_of_the_monitor():
    bands = [z for z in zones() if z.name in ("creep", "slow", "normal", "fast")]
    for ahead in np.arange(0.10, 1.0, 0.01):
        v, _ = governor(ahead).limit(0.5, 0.0, 10.1)
        zone = next(z for z in bands if z.linear[0] <= v <= z.linear[1])
        assert not zone.holds(FRONT + ahead - 0.03, 0.0), (ahead, v)


@pytest.mark.parametrize("speed", [0.15, 0.3, 0.5])
def test_the_brakes_can_follow_it(speed):
    """Speed and place of a robot that follows with delay and brakes no harder than BRAKING."""
    g, x, v, waiting = Governor(), -1.2, speed, []
    g.speed = speed
    for i in range(600):
        now = 0.02 * i
        if i % 6 == 0:
            g.on_obstacles(now - 0.15, np.array([[FRONT - x + 0.15 * v, 0.0, 0.5]] * 3))
            g.on_arms(now - 0.15, *FREE)
        waiting.append((now + MONITOR + DRIVE, g.limit(speed, 0.0, now)[0]))
        while waiting[0][0] <= now:
            target = waiting.pop(0)[1]
            v = max(target, v - BRAKING * 0.02) if target < v else min(target, v + 0.01)
        x += v * 0.02
    assert v == 0 and 0.05 < -x < 0.12


def test_who_asks_for_creeping_may_get_close():
    assert governor(0.05).limit(CREEP, 0.0, 10.1) == (CREEP, 0.0)
    assert governor(0.05).limit(-0.1, 0.0, 10.1) == (-0.1, 0.0)


def test_arm_and_object_slow_it_down_as_well():
    assert governor(arms=(0.5, *FREE[1:])).limit(0.5, 0.0, 10.1)[0] == pytest.approx(0.4, abs=0.1)
    assert governor(arms=(0.1, *FREE[1:])).limit(0.5, 0.0, 10.1) == (0.0, 0.0)


def test_turns_only_as_fast_as_the_way_of_the_arm_is_seen():
    g = governor(arms=(0.8, 1.3, 1.3, 1.3, math.radians(24)))
    assert g.limit(0.0, 0.9, 10.1)[1] == pytest.approx(0.9, abs=0.03)
    assert -0.45 < g.limit(0.0, -0.9, 10.1)[1] < -0.15
    assert governor(arms=(0.8, 1.3, 1.3, 1.3, 0.0)).limit(0.0, -0.9, 10.1) == (0.0, 0.0)


def test_same_curve_when_slower():
    v, w = governor(0.3).limit(0.5, 0.25, 10.1)
    assert 0 < v <= 0.3 and w / v == pytest.approx(0.5)


def test_stops_gently_before_something_behind_it():
    g = governor()
    assert g.limit(-0.1, 0.0, 10.1) == (-0.1, 0.0)                      # nobody sees the rear: the latch decides
    for back, speed in ((0.8, 0.1), (0.15, 0.05), (0.09, 0.05), (0.08, 0.0), (0.02, 0.0)):
        g.on_arms(10.0, *FREE, back)
        assert g.limit(-0.1, 0.0, 10.1)[0] == pytest.approx(-speed)
        assert g.limit(-0.05, 0.0, 10.1)[0] == pytest.approx(-min(speed, 0.05))     # it creeps out of a door


def test_looks_behind_itself_along_the_curve_on_which_it_goes_back():
    """The handle of a pram, 5 cm behind an arm, held it for good, though it was steered past it (home w2_4, 2026-12-30)."""
    g = governor()
    g.on_arms(10.0, *FREE, 0.05)
    g.on_obstacles(10.0, np.array([[-0.11, 0.335, 0.95]] * 2))
    assert g.limit(-0.05, 0.0, 10.1) == (0.0, 0.0) and g.held == "back, 0.05 m free"
    assert g.limit(-0.05, -0.05, 10.1) == (0.0, 0.0)
    assert g.limit(-0.05, 0.1, 10.1) == (-0.05, 0.1) and not g.held


def test_a_door_handle_holds_it_in_front_of_an_arm_not_in_front_of_the_base():
    """The slowest zone is as wide as the arms only 5 cm ahead of them."""
    for ahead_of_the_centre, speed in ((0.35, CREEP), (0.20, CREEP), (0.17, 0.0), (0.0, 0.0), (-0.10, 0.5)):
        assert governor(ahead_of_the_centre - FRONT, y=0.32).limit(0.5, 0.0, 10.1)[0] == pytest.approx(speed), ahead_of_the_centre
    assert governor(0.13, y=0.27).limit(0.5, 0.0, 10.1)[0] == pytest.approx(CREEP)                  # the base itself
    assert governor(0.11, y=0.27).limit(0.5, 0.0, 10.1)[0] == 0.0


def test_turns_slowly_when_something_is_around():
    g = governor()
    g.on_obstacles(10.0, np.array([[0.0, 0.40, 0.5]] * 2))
    assert g.limit(0.0, 1.0, 10.1) == (0.0, pytest.approx(0.3))
    g.on_obstacles(10.0, np.array([[0.1, 0.45, 0.5]] * 2))              # before the round zone (0.40 m) stops it
    assert g.limit(0.0, 1.0, 10.1) == (0.0, pytest.approx(0.3))
    g.on_obstacles(10.0, np.array([[0.1, 0.52, 0.5]] * 2))
    assert g.limit(0.0, 1.0, 10.1)[1] > 0.9


def test_stops_gently_without_present_data():
    speeds = [governor().limit(0.05, 0.02, 10.0 + age)[0] for age in (0.3, 0.37, 0.42, 0.47, 0.51)]
    assert speeds[0] == 0.05 and speeds == sorted(speeds, reverse=True) and speeds[1] > 0.04 and speeds[-1] == 0.0
    assert Governor().limit(0.3, 0.0, 0.0) == (0.0, 0.0)
    g = governor(arms=FREE)
    g.on_obstacles(11.0, np.empty((0, 3)))
    assert g.limit(0.3, 0.0, 11.1) == (0.0, 0.0)                    # the arms are old


@pytest.mark.parametrize("command, held", [
    ((0.1, 0.0), "ahead, 0.05 m free"), ((-0.05, 0.0), "back, 0.04 m free"), ((0.0, 0.2), "turn left, 12 degrees free"), ((0.0, -0.2), ""),
    ((0.05, 0.002), ""), ((0.0, 0.0), "")])
def test_says_what_it_does_not_let_through(command, held):
    """It held the robot in front of a door for 18 s, and nobody knew who did (home w1_4, whole software, 2026-12-30)."""
    g = governor(arms=(0.05, math.radians(12), 1.3, math.inf, math.inf, 0.04))
    g.limit(*command, 10.1)
    assert g.held == held
    g.on_arms(10.2, *FREE, 0.8)
    g.on_obstacles(10.2, np.empty((0, 3)))
    assert g.limit(*command, 10.3) == pytest.approx(command) and g.held == ""
    g.limit(0.1, 0.0, 12.0)
    assert g.held == "old data"


@pytest.mark.parametrize("command, passes", [
    ((0.05, -0.003), (0.05, 0.0)), ((0.05, -0.05), (0.0, 0.0)), ((0.0, -0.003), (0.0, 0.0)), ((0.05, 0.003), (0.05, 0.003)),
    ((-0.05, -0.02), (-0.05, -0.02)), ((-0.05, -0.2), (-0.05, -0.2))])      # backwards the latch and the motion gate decide
def test_where_it_must_not_turn_a_slight_curve_becomes_a_straight_line(command, passes):
    """Something is 8 degrees beside the right arm. The way ahead and behind is free."""
    g = governor(arms=(0.8, 1.3, math.radians(8), math.inf, math.inf, 2.0))
    assert g.limit(*command, 10.1) == pytest.approx(passes)
