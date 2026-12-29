"""A narrow place is left alone if another way leads to the goal (another_way.py, and where door_path.py asks it). All places are invented."""

import math
from dataclasses import replace

import numpy as np
import pytest

from homemy_navigation.another_way import length_of_the_way
from homemy_navigation.door_path import DoorPath, Limits, resample

CELL = 0.05


def box(x0, y0, x1, y1):
    """The edge of a box as cells of the map."""

    a, b = np.arange(x0, x1 + 1e-6, CELL), np.arange(y0, y1 + 1e-6, CELL)
    return np.vstack([*(np.stack([a, np.full_like(a, y)], axis=1) for y in (y0, y1)), *(np.stack([np.full_like(b, x), b], axis=1) for x in (x0, x1))])


def room(gap=0.60, around=True):
    """A room of 4 m by 5 m with a table in the way: a narrow place above it, and below it 1.2 m of room, or none."""

    top = 4.0 - gap
    return np.vstack([box(0.0, 0.0, 5.0, 4.0), box(2.2, 1.2 if around else 0.0, 3.0, top)])


HERE, GOAL = (1.0, 3.5), (4.2, 3.5)


def test_how_much_longer_the_way_round_the_table_is():
    gap, length = ((2.6, 3.30), (2.6, 4.10)), lambda *a: length_of_the_way(*a)
    assert length(room(), CELL, HERE, GOAL, []) == pytest.approx(3.3, abs=0.3)
    assert length(room(), CELL, HERE, GOAL, [gap]) == pytest.approx(6.7, abs=0.6)           # below the table
    assert length(room(around=False), CELL, HERE, GOAL, []) < 3.7 and length(room(around=False), CELL, HERE, GOAL, [gap]) == math.inf


def test_a_way_that_is_narrower_than_a_door_is_none():
    walls = np.vstack([room(), box(2.2, 0.0, 3.0, 0.75)])                    # below the table are now 0.45 m
    assert length_of_the_way(walls, CELL, HERE, GOAL, [((2.6, 3.30), (2.6, 4.10))]) == math.inf


def beside_the_table(width, around=True):
    """The robot in front of the narrow place above the table, and what the LiDAR sees of it, 1 cm off here and there."""

    top = 4.0 - width
    walls = room(gap=0.60, around=around)
    fine = lambda a, b: np.array(a) + np.linspace(0, 1, max(2, int(math.dist(a, b) / 0.01)))[:, None] * (np.array(b) - a)              # noqa: E731
    scan = np.vstack([fine((0.02, 4.0), (5.0, 4.0)), fine((2.2, 1.2), (2.2, top)), fine((2.2, top), (3.0, top)), fine((0.0, 0.0), (0.0, 4.0))])
    doors = DoorPath(walls, CELL / 2)
    doors.set_path(resample([HERE, (1.6, (4.0 + top) / 2), (3.6, (4.0 + top) / 2), GOAL], 0.05))
    robot = (1.1, (4.0 + top) / 2 - 0.20, 0.15)                             # further from the wall, where it has room to turn
    for _ in range(4):
        doors.look(robot, scan)
        doors.result(robot, scan)
    return doors, robot


def test_leaves_a_place_alone_that_is_narrower_than_any_door():
    doors, robot = beside_the_table(0.645)
    assert doors.passages[0].seen.width == pytest.approx(0.645, abs=0.01)
    assert doors.leaves_alone(robot) and not doors.leaves_alone(robot)               # it says so once
    [(a, b)] = doors.shut
    assert a[0] == pytest.approx(b[0], abs=0.02) and max(a[1], b[1]) > 4.0 and min(a[1], b[1]) < 4.0 - 0.645


def test_but_not_when_no_other_way_leads_there():
    doors, robot = beside_the_table(0.645, around=False)
    assert not doors.leaves_alone(robot) and doors.passages[0].detour == math.inf and doors.shut == []


def test_through_a_place_as_wide_as_a_door_it_drives_if_the_way_round_is_long_until_it_was_stuck_twice():
    doors, robot = beside_the_table(0.70)
    doors.limits = replace(doors.limits, roundabout=2.0)                    # the way round the table is 3 m longer
    for stuck in (0, 1, 2):
        assert doors.leaves_alone(robot) == (stuck == 2), stuck
        doors.start_again()


def test_a_short_way_round_it_takes_at_once():
    doors, robot = beside_the_table(0.70)
    doors.limits = replace(doors.limits, roundabout=4.0)
    assert doors.leaves_alone(robot) and 2.0 < doors.passages[0].detour < 4.0


def test_not_while_it_stands_right_in_front_of_it():
    """Whoever plans the way could not begin there: the closed place is a wall."""

    doors, robot = beside_the_table(0.645)
    near = (doors.passages[0].seen.x - 0.20, robot[1], 0.0)
    assert not doors.leaves_alone(near) and doors.leaves_alone(robot)
    assert Limits().no_door < 0.68
