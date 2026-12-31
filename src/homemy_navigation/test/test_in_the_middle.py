"""A path moves away from what stands beside it where there is room on the other side (in_the_middle.py). All places are invented."""

import numpy as np
import pytest

from homemy_navigation import door_path
from homemy_navigation.door_path import DoorPath, resample
from homemy_navigation.in_the_middle import STEEPEST, WANTED, to_the_middle

RNG = np.random.default_rng(1)


def line(a, b, step=0.02):
    a, b = np.array(a, dtype=float), np.array(b, dtype=float)
    return a + np.linspace(0.0, 1.0, max(2, round(float(np.hypot(*(b - a))) / step)))[:, None] * (b - a)


def room(path, things):
    return np.hypot(path[:, None, 0] - things[None, :, 0], path[:, None, 1] - things[None, :, 1]).min(axis=1)


STRAIGHT = resample([(0.0, 0.0), (3.0, 0.0)], 0.05)
NOTHING = np.zeros(len(STRAIGHT), dtype=bool)
LEAF = np.vstack([line((1.5, 0.30), (1.5, 1.0)), line((1.54, 0.30), (1.54, 1.0))])         # its end stands 30 cm beside the path


def test_past_the_end_of_a_door_leaf_it_keeps_the_room_that_there_is():
    moved = to_the_middle(STRAIGHT, LEAF, NOTHING)
    assert room(STRAIGHT, LEAF).min() == pytest.approx(0.30, abs=0.001)
    assert room(moved, LEAF).min() > WANTED - 0.015 and moved[0] == pytest.approx([0.0, 0.0], abs=0.02)
    slope = np.abs(np.diff(moved[:, 1])) / 0.05
    assert slope.max() <= STEEPEST * 0.01 / 0.05 + 0.02                     # in a gentle curve


@pytest.mark.parametrize("wide, off", [(0.70, 0.05), (0.76, 0.06), (0.74, -0.04)])
def test_between_two_things_it_goes_through_the_middle(wide, off):
    posts = np.vstack([line((1.5, side * wide / 2 + off), (1.5, side * (wide / 2 + 0.6) + off)) for side in (1, -1)])
    moved = to_the_middle(STRAIGHT, posts + RNG.normal(0.0, 0.004, posts.shape), NOTHING)
    assert room(moved, posts).min() == pytest.approx(wide / 2, abs=0.015)


def test_with_enough_room_it_stays_the_very_same_path():
    assert to_the_middle(STRAIGHT, line((0.0, 0.45), (3.0, 0.45)), NOTHING) is STRAIGHT
    assert to_the_middle(STRAIGHT, line((0.0, WANTED - 0.005), (3.0, WANTED - 0.005)), NOTHING) is STRAIGHT      # half a centimetre is not worth it
    assert to_the_middle(STRAIGHT, np.empty((0, 2)), NOTHING) is STRAIGHT


def test_what_one_view_alone_shows_moves_no_path_and_hardly_any_nearer_to_it():
    assert to_the_middle(STRAIGHT, line((0.0, 2.0), (3.0, 2.0)), NOTHING, LEAF) is STRAIGHT
    table = line((1.0, -0.33), (2.0, -0.33))                                # on the other side, seen by the L2 alone
    assert room(to_the_middle(STRAIGHT, LEAF, NOTHING), table).min() < 0.25
    moved = to_the_middle(STRAIGHT, LEAF, NOTHING, table)
    assert room(moved, table).min() > 0.315 and room(moved, LEAF).min() >= 0.30


def test_what_stands_right_in_the_way_is_no_reason_to_move():
    """It may be somebody, and then the robot waits. If not, the planner knows another way."""

    feet = line((1.5, -0.10), (1.5, 0.10))
    assert to_the_middle(STRAIGHT, np.vstack([LEAF, feet]), NOTHING) is STRAIGHT


def test_it_goes_on_from_where_the_robot_is():
    """It follows the path as told a second ago, 5 cm beside the planner's. Told to come back first, it would never get past the leaf in the middle."""

    moved = to_the_middle(STRAIGHT[20:], LEAF, NOTHING[20:], start=-0.05, straight=3)
    assert moved[:3, 1] == pytest.approx([-0.05] * 3, abs=0.004) and room(moved, LEAF).min() > WANTED - 0.03


def test_beside_a_wall_the_path_bends_away_only_further_on(monkeypatch):
    monkeypatch.setattr(door_path, "way_through", lambda *what: door_path.Ahead(fits=True))        # else the search for the true outline does it
    beside, robot = line((-1.0, 0.355), (3.0, 0.355)), (0.0, 0.0, 0.0)
    doors = DoorPath(np.vstack([line((-1.0, 3.0), (4.0, 3.0), 0.05), line((-1.0, -2.0), (4.0, -2.0), 0.05)]), 0.025)
    doors.set_path(STRAIGHT)
    told = doors.result(robot, beside)
    assert np.abs(told[:6, 1]).max() < 0.004 and told[:, 1].min() < -0.02 and doors.creeps and doors.off is None


def test_between_a_leaf_and_the_edge_of_a_table_the_path_goes_through_the_middle():
    """The L2 shows the edge of the top, 4 cm in front of the legs. As long as it only kept paths from coming nearer, the path stayed 32 cm beside
    the end of a leaf, and with something in its hands the robot did not get past it (GitHub, home 84, 2026-12-29)."""

    leg, top = line((1.0, -0.53), (1.05, -0.53)), line((0.96, -0.49), (2.0, -0.49))
    doors = DoorPath(np.vstack([line((-1.0, 3.0), (4.0, 3.0), 0.05), line((-1.0, -2.0), (4.0, -2.0), 0.05)]), 0.025)
    doors.set_path(STRAIGHT)
    scan = np.vstack([LEAF, leg])
    doors.look_near((0.0, 0.0, 0.0), top, scan)
    told = doors.result((0.0, 0.0, 0.0), scan)
    assert room(told, LEAF).min() > 0.375 and room(told, top).min() > 0.375


def test_what_must_stay_stays():
    fixed = STRAIGHT[:, 0] < 1.55
    assert to_the_middle(STRAIGHT, LEAF, fixed) is STRAIGHT or np.allclose(to_the_middle(STRAIGHT, LEAF, fixed)[fixed], STRAIGHT[fixed])


def test_the_robot_is_led_round_the_leaf_with_the_room_that_there_is_and_ends_where_it_was_sent():
    """32 cm beside the end of a leaf its arm was too near, and it stood there until the order ended (calculated, invented home 84)."""

    path = resample([(0.0, 0.0), (1.2, 0.0), (1.7, 0.10), (2.4, 0.9)], 0.05)
    leaf = np.vstack([line((1.45, 0.33), (1.45, 1.2), 0.01), line((1.49, 0.33), (1.49, 1.2), 0.01)])
    doors = DoorPath(np.vstack([line((-1.0, 3.0), (4.0, 3.0), 0.05), line((-1.0, -2.0), (4.0, -2.0), 0.05)]), 0.025)
    doors.set_path(path)
    told = doors.result((0.6, 0.0, 0.0), leaf)
    assert room(path, leaf).min() < 0.335 and room(told, leaf).min() > 0.37
    assert told[-1] == pytest.approx(path[-1])
