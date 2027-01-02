"""A narrow place is left alone if another way leads to the goal (another_way.py, and where door_path.py asks it). All places are invented."""

import math
from dataclasses import replace

import numpy as np
import pytest

from homemy_navigation.another_way import Floor, ShorterWay, length_of_the_way
from homemy_navigation.door_path import SHUT_FROM, DoorPath, Limits, from_a_line, resample

CELL = 0.05


def box(x0, y0, x1, y1):
    """The edge of a box as cells of the map."""

    a, b = np.arange(x0, x1 + 1e-6, CELL), np.arange(y0, y1 + 1e-6, CELL)
    return np.vstack([*(np.stack([a, np.full_like(a, y)], axis=1) for y in (y0, y1)), *(np.stack([np.full_like(b, x), b], axis=1) for x in (x0, x1))])


def room(gap=0.60, around=True, below=1.2):
    """A room of 4 m by 5 m with a table in the way: a narrow place above it, and below it 1.2 m of room, or none. (walls, floor)"""

    table = (2.2, below if around else 0.0, 3.0, 4.0 - gap)
    x, y = np.meshgrid(-1.0 + (np.arange(140) + 0.5) * CELL, -1.0 + (np.arange(120) + 0.5) * CELL, indexing="ij")
    inside = lambda b: (x > b[0]) & (x < b[2]) & (y > b[1]) & (y < b[3])                                              # noqa: E731
    return np.vstack([box(0.0, 0.0, 5.0, 4.0), box(*table)]), Floor(inside((0.0, 0.0, 5.0, 4.0)) & ~inside(table), (-1.0, -1.0), CELL)


HERE, GOAL, GAP = (1.0, 3.5), (4.2, 3.5), ((2.6, 3.30), (2.6, 4.10))


def test_how_much_longer_the_way_round_the_table_is():
    length = lambda closed, **which: length_of_the_way(room(**which)[1], HERE, GOAL, closed)                         # noqa: E731
    assert length([]) == pytest.approx(3.3, abs=0.3)
    assert length([GAP]) == pytest.approx(6.7, abs=0.6)                     # below the table
    assert length([], around=False) < 3.7 and length([GAP], around=False) == math.inf


def test_a_way_that_is_narrower_than_a_door_is_none():
    assert length_of_the_way(room(below=0.45)[1], HERE, GOAL, [GAP]) == math.inf


def test_no_way_leads_where_the_map_knows_nothing():
    """Round the outside of the home: the robot left the only door of the kitchen alone, and there was no way (whole software, 2026-12-29)."""

    floor = room(around=False)[1]
    assert length_of_the_way(floor, HERE, GOAL, [GAP]) == math.inf
    assert length_of_the_way(floor._replace(free=np.pad(floor.free[20:-20, 20:-20], 20, constant_values=True)), HERE, GOAL, [GAP]) < 12.0


def beside_the_table(width, around=True, below=1.2, seen=True):
    """The robot in front of the narrow place above the table, and what the LiDAR sees of it, 1 cm off here and there. seen: of the table as well."""

    top = 4.0 - width
    walls, floor = room(gap=0.60, around=around, below=below)
    fine = lambda a, b: np.array(a) + np.linspace(0, 1, max(2, int(math.dist(a, b) / 0.01)))[:, None] * (np.array(b) - a)              # noqa: E731
    scan = np.vstack([fine((0.02, 4.0), (5.0, 4.0)), fine((2.2, 1.2), (2.2, top)), fine((2.2, top), (3.0, top)), fine((0.0, 0.0), (0.0, 4.0))])
    scan = scan if seen else scan[(scan[:, 1] > 3.9) | (scan[:, 0] < 0.1)]
    doors = DoorPath(walls, CELL / 2)
    doors.floor = floor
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
    assert not doors.leaves_alone(robot) and doors.passages[0].detour == (math.inf, math.inf) and doors.shut == []


@pytest.mark.parametrize("around, moves, leaves", [(True, False, True), (False, False, False), (True, True, False)])
@pytest.mark.parametrize("why", ["not measured", "blocked"])
def test_where_it_waits_in_vain_it_takes_another_way_after_ten_answers(why, around, moves, leaves):
    """Of a coffee table the LiDAR saw one leg at most, or the L2 its top. The robot waited beside it until the order failed, with more than a metre of room
    on the other side (3 of 597 calculated drives, home 1, 2027-01-02). While it still comes nearer, it may see more in a moment."""

    doors, robot = beside_the_table(0.70, seen=why == "blocked")
    assert (doors.passages[0].seen is None) == (why == "not measured") and doors.waiting in (why, "")
    doors.floor, doors.waiting = room(around=around)[1], why
    doors.limits = replace(doors.limits, roundabout=2.0)                    # the way round is longer than it would choose
    told = [doors.leaves_alone((robot[0] + 0.02 * moves * k, *robot[1:])) for k in range(12)]
    assert told == [False] * 10 + [leaves, False] and len(doors.shut) == leaves


def test_it_goes_on_waiting_there_if_no_other_way_led_there_after_all():
    doors, robot = beside_the_table(0.645, seen=False)
    assert any(doors.leaves_alone(robot) for _ in range(11))
    doors.opens_again()
    assert doors.shut == [] and not any(doors.leaves_alone(robot) for _ in range(30))


def test_through_a_place_as_wide_as_a_door_it_drives_if_the_way_round_is_long_until_it_was_stuck_twice():
    doors, robot = beside_the_table(0.70)
    doors.limits = replace(doors.limits, roundabout=2.0)                    # the way round the table is 3 m longer
    for stuck in (0, 1, 2):
        assert doors.leaves_alone(robot) == (stuck == 2), stuck
        doors.start_again()


def test_a_short_way_round_it_takes_at_once():
    doors, robot = beside_the_table(0.70)
    doors.limits = replace(doors.limits, roundabout=4.0)
    assert doors.leaves_alone(robot) and all(2.0 < longer < 4.0 for longer in doors.passages[0].detour)
    doors, robot = beside_the_table(0.735)                                  # with 5 cm on each side it goes through, until it was stuck twice
    doors.limits = replace(doors.limits, roundabout=4.0)
    for stuck in (0, 1, 2):
        assert doors.leaves_alone(robot) == (stuck == 2), stuck
        doors.start_again()


def test_it_does_not_leave_one_narrow_place_alone_for_another():
    """Of the orders in which it did 7 of 36 arrived, of the others 505 of 551. It went to and fro between the two (counter-check, rounds 5 and 6)."""

    doors, robot = beside_the_table(0.70, below=0.66)                       # on the other side of the table there is no more room
    doors.limits = replace(doors.limits, roundabout=6.0)
    for stuck in (0, 1, 2):
        assert doors.leaves_alone(robot) == (stuck == 2), stuck             # stuck in it twice, it tries the other one
        doors.start_again()
    assert 4.0 < doors.passages[0].detour[0] < 6.0 and doors.passages[0].detour[1] == math.inf


def test_if_no_other_way_led_there_after_all_it_goes_through_it_and_does_not_leave_it_alone_again():
    """A door of 74 cm it left alone, and the way round was barred. Then all was open again, and it left the door alone once more: to and fro for 20
    minutes, four orders long (home w4_4, whole software, 2026-12-30)."""

    doors, robot = beside_the_table(0.70)
    doors.limits = replace(doors.limits, roundabout=4.0)
    assert doors.leaves_alone(robot)
    barred = (5.0, 1.0), (5.6, 1.0)
    doors.shut.append(barred)                                               # round the table its outline does not fit (_no_way_there)
    doors.opens_again()
    assert doors.shut == [barred] and not doors.leaves_alone(robot)         # so it goes through here after all
    doors.start_again()
    doors.start_again()
    assert doors.leaves_alone(robot)                                        # unless it gets stuck in it twice
    doors.opens_again()
    assert doors.shut == []
    doors.passages[0].tried = 0
    assert not doors.leaves_alone(robot)
    doors.set_path(np.vstack([doors.path, (GOAL[0], GOAL[1] + 1.0)]))
    assert doors.needed == []                                               # to another goal another way may do


def test_not_while_it_stands_right_in_front_of_it():
    """Whoever plans the way could not begin there: the closed place is a wall."""

    doors, robot = beside_the_table(0.645)
    near = (doors.passages[0].seen.x - 0.20, robot[1], 0.0)
    assert not doors.leaves_alone(near) and doors.leaves_alone(robot)
    assert Limits().no_door < 0.68


def way(*corners):
    corners = np.array(corners, dtype=float)
    far = np.r_[0.0, np.cumsum(np.hypot(*np.diff(corners, axis=0).T))]
    at = np.arange(0.0, far[-1] + 1e-9, 0.03)
    return np.stack([np.interp(at, far, corners[:, 0]), np.interp(at, far, corners[:, 1])], axis=1)


SHORT = way((0.0, 0.0), (4.0, 0.0))
ROUND = way((1.0, 0.0), (1.0, 3.0), (4.0, 3.0), (4.0, 0.0))         # 9 m from there


def test_a_shorter_way_that_was_free_until_now_gets_some_seconds():
    """It mostly is free again at once: a point in the air behind the edge of a door, or somebody who passes (home w1_6, 2026-12-30)."""

    shorter = ShorterWay()
    assert not shorter.waits(SHORT, (0.5, 0.0), 10.0) and not shorter.waits(SHORT, (1.0, 0.0), 11.0)
    assert shorter.waits(ROUND, (1.0, 0.0), 12.0) and shorter.waits(ROUND, (1.0, 0.0), 13.0)
    assert not shorter.waits(SHORT, (1.0, 0.0), 14.0)                               # free again
    assert [shorter.waits(ROUND, (1.0, 0.0), 15.0 + k) for k in range(8)] == [True] * 6 + [False] * 2       # it stays closed: then round
    assert not shorter.waits(SHORT, (1.0, 0.5), 23.0) and shorter.waits(ROUND, (1.0, 0.5), 24.0)            # and so each time


def test_it_does_not_wait_when_nothing_was_free_or_the_way_round_is_wanted():
    shorter = ShorterWay()
    assert not shorter.waits(ROUND, (1.0, 0.0), 10.0)                               # the first way of a drive
    assert not shorter.waits(SHORT, (1.0, 0.0), 11.0)
    a_little = way((1.0, 0.0), (1.0, 0.8), (4.0, 0.8), (4.0, 0.0))
    assert not shorter.waits(a_little, (1.0, 0.0), 12.0)                            # round a chair
    assert not shorter.waits(SHORT, (1.0, 0.0), 13.0)
    line = ((2.0, -0.4), (2.0, 0.4))
    assert not shorter.waits(ROUND, (1.0, 0.0), 14.0, [line])                       # the door rule has closed the narrow place itself
    assert not shorter.waits(SHORT, (1.0, 0.0), 15.0)
    assert not shorter.waits(way((1.0, 0.0), (1.0, 8.0)), (1.0, 0.0), 16.0)         # to another goal
    assert not shorter.waits(SHORT, (1.0, 0.0), 17.0)
    assert not shorter.waits(ROUND, (1.0, 0.0), 30.0)                               # another drive, with the same goal


def test_where_it_does_not_get_through_it_first_takes_another_way_if_there_is_one():
    """It gave such a place up for good, and the order was over: 10 of 159 arrived. When it tried on, 13 of 46 (counter-check, 2026-12-30)."""

    walls, floor = room(gap=0.66)
    doors = DoorPath(walls, CELL / 2)
    doors.floor = floor
    doors.set_path(resample([(1.0, 3.6), (4.0, 3.6)], 0.05))                        # through the gap above the table, 66 cm wide
    robot = (1.70, 3.67, 0.0)
    assert not doors.goes_round(robot)                                              # it has not even looked
    doors.result(robot, walls[np.hypot(walls[:, 0] - 1.7, walls[:, 1] - 3.67) < 2.5])
    narrowest = np.mean(doors._where_it_fails(robot), axis=0)
    for before in (0.0, 0.20):                                                      # standing in it, it closes nothing: from there every way leads on
        there = (narrowest[0] - before, narrowest[1], 0.0)
        doors.result(there, walls[np.hypot(walls[:, 0] - there[0], walls[:, 1] - there[1]) < 2.5])
        assert from_a_line(np.array([there[:2]]), doors._where_it_fails(there))[0] < SHUT_FROM
        assert not doors.goes_round(there) and doors.shut == []
    doors.result(robot, walls[np.hypot(walls[:, 0] - 1.7, walls[:, 1] - 3.67) < 2.5])
    assert doors.goes_round(robot) and len(doors.shut) == 1 and not doors.given_up  # below the table there is room
    assert not doors.goes_round(robot)                                              # it is closed already
    [line] = doors.shut
    doors.opens_again()                                                             # whoever plans has found no other way after all
    assert doors.shut == [] and doors.needed == [line]
    doors.result(robot, walls[np.hypot(walls[:, 0] - 1.7, walls[:, 1] - 3.67) < 2.5])
    assert not doors.goes_round(robot) and doors.shut == []                         # so it tries on here, and does not send it round again
    assert doors.gives_up(robot) and len(doors.given_up) == 1                       # until it is enough
    doors.opens_again()
    assert len(doors.shut) == 1 and doors.another_goal() and doors.shut == []


def test_without_another_way_it_tries_on():
    walls, floor = room(gap=0.66)
    doors = DoorPath(walls, CELL / 2)
    doors.floor = floor
    doors.set_path(resample([(1.0, 3.6), (4.0, 3.6)], 0.05))
    robot = (1.70, 3.67, 0.0)
    doors.result(robot, walls[np.hypot(walls[:, 0] - 1.7, walls[:, 1] - 3.67) < 2.5])
    barred = (2.6, -0.2), (2.6, 3.2)                                                # below the table something else stands across
    doors.shut = [barred]
    assert not doors.goes_round(robot) and doors.shut == [barred]
    doors.shut, doors.floor = [], None                                              # it has no map yet
    assert not doors.goes_round(robot) and doors.shut == []


def test_a_place_where_it_does_not_get_through_is_given_up_for_this_goal():

    walls, floor = room(gap=0.66)
    doors = DoorPath(walls, CELL / 2)
    doors.floor = floor
    path = resample([(1.0, 3.6), (4.0, 3.6)], 0.05)                                 # through the gap above the table, 66 cm wide
    robot, seen = (1.70, 3.67, 0.0), walls[np.hypot(walls[:, 0] - 1.7, walls[:, 1] - 3.67) < 2.5]
    doors.set_path(path)
    assert not doors.gives_up(robot)                                                # it has not even looked
    doors.result(robot, seen)
    assert doors.gives_up(robot)
    [((x, y), (u, v))] = doors.shut
    assert abs(x - u) < 0.3 and 2.1 < min(x, u) and max(x, u) < 3.3 and sorted((y, v)) == pytest.approx([3.34, 4.0], abs=0.10)
    assert doors.width_left == pytest.approx(0.66, abs=0.04) and not doors.gives_up(robot)       # it is closed already
    doors.opens_again()
    assert len(doors.shut) == 1 == len(doors.given_up)                              # also when there is no other way
    assert doors.another_goal() and doors.shut == [] and not doors.another_goal()


def test_its_own_line_across_a_place_that_it_gave_up_is_no_thing_and_no_way_begins_right_in_front_of_it():
    """It still stood in front of the place. The line went by 10 cm from its axle, and it said "too close to something", for this order and the next, with
    8 cm of room all round: 12 of 55 failures of the seventh round (homes w4_1, w4_4 and w6_3, whole software, GitHub, 2026-12-30)."""

    walls, floor = room(gap=0.66)
    doors = DoorPath(walls, CELL / 2)
    doors.floor = floor
    doors.set_path(resample([(1.0, 3.6), (4.0, 3.6)], 0.05))
    robot = (1.95, 3.67, 0.0)
    doors.result(robot, walls[np.hypot(walls[:, 0] - robot[0], walls[:, 1] - robot[1]) < 2.5])
    assert doors.gives_up(robot)
    [line] = doors.shut
    doors.drawn(doors.shut)
    across = np.asarray(line[0]) + np.linspace(0.0, 1.0, 30)[:, None] * np.subtract(line[1], line[0])
    doors.other_walls(np.vstack([walls, across]))                                   # so it comes back on the map
    assert len(doors.walls) < len(walls) + 10
    kept = {tuple(p) for p in np.round(doors.walls, 3)}
    assert sum(tuple(p) not in kept for p in np.round(walls, 3)) <= 1               # and everything else is still there
    middle = np.mean(line, axis=0)
    places = middle + np.array([(-0.60, 0.0), (-0.20, 0.0), (0.0, 0.0), (0.60, 0.0)])
    doors._on_the_floor = lambda places: np.ones(len(places), dtype=bool)
    assert doors._may_begin(places, (middle[0] - 0.40, middle[1], 0.0)).tolist() == [True, False, False, False]     # not behind it either
    assert doors._may_begin(places, (middle[0] + 0.40, middle[1], 0.0)).tolist() == [False, False, False, True]
    assert doors.near_a_line((middle[0] - 0.25, middle[1], 0.0)) and not doors.near_a_line((middle[0] - 0.40, middle[1], 0.0))
    assert doors.another_goal() and doors._may_begin(places, robot).all() and not doors.near_a_line(robot)          # for another goal it counts no more
