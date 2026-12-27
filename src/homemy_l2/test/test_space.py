"""How much room is beside the robot in front of a table, from what the L2 has seen on the way there and sees now."""

import math

import numpy as np
import pytest
from test_edge import clouds

from homemy_l2.edge import EYE
from homemy_l2.scene import shelf, table
from homemy_l2.space import BACK, OLD, WIDE, SpaceBeside

STAND = 0.28
CEILING = ((-9.0, -9.0, 2.5), (9.0, 9.0, 2.6))      # without one the rays upwards never return, and nobody knows what they passed


def beside(kind, y, side):
    """Something that stands y m beside the robot's centre in front of a table whose edge is at x = 0."""
    width = dict(door=0.018, wall=0.10, fridge=0.60, chair=0.42)[kind]
    a, b = sorted((side * y, side * (y + width)))
    return {"door": [((-0.55, a, 0.10), (0.0, b, 2.0))], "wall": [((-3.0, a, 0.0), (0.7, b, 2.5))],
            "fridge": [((-0.12, a, 0.0), (0.55, b, 1.8))],
            "chair": [((-0.50, a, 0.43), (-0.12, b, 0.46)), ((-0.50, a, 0.46), (-0.47, b, 0.90))]}[kind]


def at(x, boxes):
    """The scene as the robot sees it from x."""
    return [((a[0] - x, *a[1:]), (b[0] - x, *b[1:])) for a, b in [*boxes, CEILING]]


def come(boxes, start=1.15, gone=(), edge=(5.0, 2.0), before=None, when=0.0):
    """Drives straight up to the edge at x = 0. gone: boxes that stood there while the robot was further away than 1.0 m.

    edge: where that is in the odometry frame. before: what it has seen on an earlier way.
    """
    space = before or SpaceBeside()
    for i, x in enumerate(np.arange(-start, -STAND, 0.03)):
        there = list(boxes) + (list(gone) if x < -1.0 else [])
        space.on_way(clouds(at(x, there), seed=i, number=1)[0], (edge[0] + x, edge[1], 0.0), when)
    return space


def room(boxes, now=None, **way):
    seen = come(boxes, **way).look((5.0 - STAND, 2.0, 0.0), STAND)
    for points in clouds(at(-STAND, boxes if now is None else now), number=4):
        seen.add(points, np.array(EYE))
    return seen.space()


def test_nothing_beside_a_table():
    space, why = room(table(0.0))
    assert space and (space.left, space.right, space.front) == (WIDE, WIDE, STAND) and space.back >= BACK - 0.03, why


@pytest.mark.parametrize("kind, y, side", [("door", 0.45, -1), ("door", 0.61, 1), ("wall", 0.50, 1), ("fridge", 0.55, -1), ("chair", 0.48, 1)])
def test_what_stands_beside_the_robot(kind, y, side):
    """An open cupboard door, a wall, a fridge that stands out by 12 cm, a chair: always a little less than there is, never more."""
    space, why = room(table(0.0) + beside(kind, y, side))
    assert space, why
    there, other = (space.left, space.right) if side > 0 else (space.right, space.left)
    assert y - 0.03 < there <= y and other == WIDE


def test_the_door_next_to_it_may_be_closed():
    """Closed doors and their handles stand 2 to 7 cm in front of the board, the arm swings past them. The open one counts."""
    space, why = room(shelf(0.0, 0.75, -0.55, 0.0, door=0.55, shut=[(0.02, 0.5), (0.5, 1.0)], handles=True, recessed=0.01))
    assert space and space.left == WIDE and 0.52 < space.right <= 0.55, why


def test_where_nobody_has_looked_nobody_says_that_it_is_free():
    """At the table the L2 sees nothing beside the shoulders and behind them."""
    assert room(table(0.0), start=0.30) == (None, "nobody has looked beside the robot")
    space, _ = room(table(0.0), start=0.75)         # from there it has not seen all of what lies behind the shoulders
    assert space and 0.10 < space.back < BACK - 0.05


def test_what_it_saw_more_than_five_minutes_ago_counts_no_more():
    """Somebody may have come since then."""
    way, place = come(table(0.0), when=1000.0), (5.0 - STAND, 2.0, 0.0)
    assert way.look(place, STAND, now=1000.0 + OLD - 1).space()[0]
    assert way.look(place, STAND, now=1000.0 + OLD + 1).space() == (None, "nobody has looked beside the robot")


def test_a_second_way_from_close_by_knows_what_the_first_has_shown():
    """The arm did not reach, the robot went back 0.4 m and comes again: from there alone it sees too little, every time."""
    boxes = table(0.0) + beside("door", 0.55, -1)
    space, _ = room(boxes, start=0.68)
    assert space and space.back < 0.25
    space, why = room(boxes, start=0.68, before=come(boxes))
    assert space and space.back >= BACK - 0.03 and 0.51 < space.right <= 0.55 and space.left == WIDE, why


def test_who_has_gone_does_not_count_and_who_has_come_does():
    person = [((-0.55, 0.45, 0.0), (-0.25, 0.85, 1.7))]
    space, why = room(table(0.0), gone=person)
    assert space and space.left == WIDE, why
    arm = [((-0.10, 0.50, 0.70), (0.30, 0.60, 1.10))]                   # somebody reaches onto the table, ahead of the shoulder
    space, why = room(table(0.0), now=table(0.0) + arm)
    assert space and 0.46 < space.left <= 0.50 and space.right == WIDE, why


def test_a_glance_at_a_dozen_clouds_shows_the_door_as_well():
    """While the robot drives it has no time for all of them."""
    way = come(table(0.0) + beside("door", 0.55, -1))
    place = 5.0 - STAND, 2.0, 0.0
    (left, _), (right, _) = way.look(place, STAND, 12).beside_it()
    assert left == WIDE and 0.51 < right <= 0.55
    assert SpaceBeside().look(place, STAND, 12).beside_it() == [(WIDE, None)] * 2


def test_keeps_one_cloud_for_every_piece_of_the_way():
    space, cloud = SpaceBeside(), np.zeros((3, 3))
    for _ in range(20):
        space.on_way(cloud, (0.0, 0.0, 0.0))        # where it stands at the beginning it may look all around
    assert len(space.way) == 4
    for i in range(1, 100):
        space.on_way(cloud, (0.006 * i, 0.0, 0.0))  # it creeps, 5 cm/s
    assert len(space.way) == 4 + 24 and space.way[-1][0][0] > 0.57
    space.on_way(cloud, (0.594, 0.0, math.radians(5)))
    assert len(space.way) == 4 + 25
    space.forget()
    assert not space.way
