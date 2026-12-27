"""Somebody steps beside the robot after it has come to a table: the small LiDAR sees his legs, 16 cm above the floor."""

import math

import numpy as np
import pytest
from test_approach import World

from homemy_l2.approach import OUTWARD, SHOULDER
from homemy_l2.drive import Scanner
from homemy_l2.scan import HOLD, Newcomers
from homemy_l2.scene import Boxes, shelf, table
from homemy_l2.space import BACK, WIDE, Space

STAND = 0.28
FREE = Space(WIDE, WIDE, STAND, BACK)
REAL = {"edges": 0.5, "lost": 0.05}     # every second ray right beside an edge ends in the air behind it, one of 20 brings nothing back.
                                        # Assumed, the real scanner is not measured yet


def person(x, y, facing=0.0):
    """Both legs of a grown-up as square columns; facing: degrees, 0 along x. Sizes as in homemy_simulation/people.py."""
    c, s = math.cos(math.radians(facing)), math.sin(math.radians(facing))
    return [((x - s * aside - 0.055, y + c * aside - 0.055, 0.0), (x - s * aside + 0.055, y + c * aside + 0.055, 0.84)) for aside in (0.10, -0.10)]


def scan(boxes, x, stamp, scanner=Scanner(seed=3, **REAL)):
    """What the scanner sees from there. The edge of the table lies at x = 0."""
    return scanner.scan(Boxes([((a[0] - x, *a[1:]), (b[0] - x, *b[1:])) for a, b in boxes]), stamp)


def come(boxes, start=1.15, drift=0.0, edge=(5.0, 2.0)):
    """Up to the edge at x = 0. edge: where that is in the odometry frame; drift: share by which the wheels count too much."""
    newcomers, stamp = Newcomers(), 0.0
    for x in np.arange(-start, -STAND, 0.012):
        newcomers.on_way(scan(boxes, x, stamp), (edge[0] + x * (1 + drift), edge[1], 0.0))
        stamp += 0.1
    newcomers.stand((edge[0] - STAND * (1 + drift), edge[1], 0.0))
    return newcomers


def look(newcomers, boxes, stamp=100.0):
    return newcomers.look(scan(boxes, -STAND, stamp))


def test_the_simulated_scanner_is_as_rough_on_both_sides_of_an_edge():
    """Nearly all points in the air lay on one side, and every number from it was too good (found by the driving session, 2026-12-27)."""
    boxes = Boxes([((-0.6, 0.9, 0.0), (-0.3, 1.0, 1.0)), ((-3.0, 2.0, 0.0), (3.0, 2.1, 2.5))])          # a box, and a wall behind it
    true, rough = Scanner(noise=0.0).scan(boxes, 0.0).ranges, Scanner(noise=0.0, edges=0.5)
    edge = np.flatnonzero(true < 1.3)[0]                    # the first ray that ends on the box, the one before on the wall
    there = slice(edge - 4, edge + 4)
    in_the_air = np.mean([np.abs(rough.scan(boxes, 0.0).ranges[there] - true[there]) > 0.03 for _ in range(400)], axis=0)
    assert in_the_air == pytest.approx([0, 0, 0.5, 0.5, 0.5, 0.5, 0, 0], abs=0.1)


FURNITURE = {
    "a table": [], "a wall": [((-3.0, 0.55, 0.0), (0.7, 0.65, 2.5))], "an open door": [((-0.55, -0.57, 0.10), (0.0, -0.55, 2.0))],
    "a chair": [((x, y, 0.0), (x + 0.03, y + 0.03, 0.43)) for x in (-0.5, -0.15) for y in (0.45, 0.80)],
    "a fridge": [((-0.12, -1.2, 0.0), (0.55, -0.6, 1.8))], "a low box": [((-0.4, 0.5, 0.0), (-0.1, 0.8, 0.30))]}


@pytest.mark.parametrize("beside", FURNITURE)
@pytest.mark.parametrize("drift", [0.0, 0.03, -0.03])
def test_what_stood_there_all_the_time_is_nobody(beside, drift):
    """Nor are the rays that end in the air behind its edges: they were somebody in 3 of 100 scans until RAYS counted (2026-12-27)."""
    boxes = table(0.0) + FURNITURE[beside]
    newcomers = come(boxes, drift=drift)
    assert not any(len(look(newcomers, boxes, 100.0 + i / 10)) for i in range(20))


@pytest.mark.parametrize("x, y", [(-0.28, 0.65), (-0.10, -0.60), (-0.45, 0.45), (-0.75, 0.55), (-0.80, 0.0), (-0.95, -0.50), (-0.30, 0.95)])
@pytest.mark.parametrize("facing", [0, 90, 200])
def test_sees_who_steps_beside_it(x, y, facing):
    """The robot stands at x = -0.28, its shoulders 0.26 m to each side."""
    boxes = table(0.0) + FURNITURE["a chair"] * (y < 0) + FURNITURE["a wall"] * (y == 0)
    newcomers = come(boxes)
    found = look(newcomers, boxes + person(x, y, facing))
    away = [np.hypot(points[:, 0] - (x + STAND), points[:, 1] - y).max() for points in (newcomers.seen, found)]
    assert away[0] < 0.25 and away[1] < 0.50                # it is he, perhaps with a leg that nobody sees, and nothing else


def test_its_own_hanging_hands_are_nobody():
    """With the lift 17 cm down they hang as low as the small LiDAR looks, and on the way there nothing stood in their place."""
    newcomers = come(table(0.0))
    hands = [((-STAND - 0.055, y, 0.15), (-STAND + 0.055, y + 0.10, 0.40)) for y in (-0.31, 0.21)]
    assert not len(look(newcomers, table(0.0) + hands))


def walk(newcomers, boxes, way, stamp, facing=0.0):
    """Somebody walks there, 8 cm between two scans. What it says at every step."""
    said = []
    for a, b in zip(way, way[1:]):
        steps = max(1, round(math.dist(a, b) / 0.08))
        for i in range(steps):
            x, y = (p + (q - p) * i / steps for p, q in zip(a, b))
            said.append(look(newcomers, boxes + person(x, y, facing), stamp + 0.1 * len(said)))
    return said, stamp + 0.1 * len(said)


def test_a_strut_hides_nobody_who_was_seen_going_there():
    """Behind the shoulders a strut of the base can hide both legs of somebody, from 0.65 m beside the robot's middle on."""
    boxes, there = table(0.0), (-0.83, 0.75, 42)
    newcomers = come(boxes)
    assert not len(look(newcomers, boxes + person(*there)))         # whom it has never seen it cannot know
    said, stamp = walk(newcomers, boxes, [(-1.9, 0.75), there[:2]], 100.0, 42)
    for i in range(50):
        said.append(look(newcomers, boxes + person(*there), stamp + i / 10))
    assert all(FREE.without(found) != FREE for found in said[-50:])
    said, stamp = walk(newcomers, boxes, [there[:2], (-0.83, 1.9), (-1.9, 1.9)], stamp + 5, 42)
    assert FREE.without(look(newcomers, boxes, stamp + 0.2)) == FREE        # it has seen him go, 1.9 m away
    walk(newcomers, boxes, [(-1.9, 0.75), there[:2]], stamp + 1, 42)
    assert FREE.without(look(newcomers, boxes + person(*there), stamp + 10)) != FREE
    assert not len(look(newcomers, boxes + person(*there), stamp + 10 + HOLD))      # and does not wait for ever


@pytest.mark.parametrize("x, y, left, right, back", [
    (-0.05, 0.70, 0.445, WIDE, BACK), (0.10, -0.62, WIDE, 0.365, BACK), (-0.10, 0.45, 0.30, WIDE, BACK),    # beside the robot
    (-0.45, 0.60, WIDE, WIDE, 0.195), (-0.60, 0.0, WIDE, WIDE, 0.345),                                      # behind it
    (-0.27, -0.70, WIDE, 0.445, BACK), (-0.45, 0.90, 0.645, WIDE, BACK),                                    # and just not
    (-0.90, 0.50, WIDE, WIDE, BACK), (0.0, 1.15, 0.80, WIDE, BACK), (0.50, 0.5, WIDE, WIDE, BACK)])         # too far away, under the table
def test_what_is_left_for_the_arms(x, y, left, right, back):
    """20 cm from his legs on somebody may be. Beside the robot the room ends there, behind the shoulders it reaches back less far."""
    legs = np.array([(x + a, y + b) for a in (-0.055, 0.055) for b in (-0.055, 0.055)])
    assert FREE.without(legs) == pytest.approx((left, right, STAND, back))
    assert FREE.without(np.empty((0, 2))) == FREE


@pytest.mark.parametrize("facing", range(30, 180, 30))      # at 0 one leg hides the other, and it may be behind the strut
def test_the_other_leg_is_only_expected_where_it_is_not_seen(facing):
    """Two legs close beside each other were taken for one, and the arm heard of 30 instead of 43 cm (whole software, 2026-12-27)."""
    newcomers = come(table(0.0))
    found = look(newcomers, table(0.0) + person(-STAND - 0.05, 0.70, facing))
    assert FREE.without(found).left == pytest.approx(FREE.without(newcomers.seen).left, abs=0.01)


def test_the_other_leg_is_expected_behind_the_strut():
    """One leg stands beside the blind strip, the other one 14 cm nearer to the arm in it."""
    newcomers = come(table(0.0))
    found = look(newcomers, table(0.0) + person(-STAND - 0.28, 0.63, -45))
    assert newcomers.seen[:, 1].min() > 0.60                # only one of them is seen
    assert FREE.without(newcomers.seen).left > 0.40 and FREE.without(found).left < 0.31


def test_who_walks_round_the_robot_is_not_on_both_sides():
    boxes = table(0.0)
    newcomers = come(boxes)
    _, stamp = walk(newcomers, boxes, [(-0.6, 1.2), (-0.9, 0.6), (-0.95, 0.0), (-0.8, -0.6), (-0.5, -0.7)], 100.0, 90)
    found = look(newcomers, boxes + person(-0.5, -0.7, 90), stamp)
    assert len(found) and (found[:, 1] < -0.4).all()


def test_the_next_try_still_knows_where_nothing_stood():
    """The robot went back 0.4 m and comes again. Somebody has stepped beside it in the meantime, and stands there all the time."""
    boxes, newcomers = table(0.0), come(table(0.0))
    for i, x in enumerate(np.arange(-0.68, -STAND, 0.012)):
        newcomers.on_way(scan(boxes + person(-0.45, 0.60), x, 200.0 + i / 10), (5.0 + x, 2.0, 0.0))
    newcomers.stand((5.0 - STAND, 2.0, 0.0), since=0.0)
    assert len(look(newcomers, boxes + person(-0.45, 0.60), 210.0))
    newcomers.stand((5.0 - STAND, 2.0, 0.0), since=150.0)           # what the first way has shown is too old by now
    assert not len(look(newcomers, boxes + person(-0.45, 0.60), 210.0))


# ---- by chance: detours, wheels that count wrong, furniture, and somebody who comes from anywhere ---------------------------

TRUNK = ((-0.13, 0.11), (0.0, 0.13), (0.13, 0.11))          # m: to the side of his middle, radius; as in homemy_simulation/people.py


class From:
    """The scene as seen from a robot at (x, y, yaw)."""

    def __init__(self, boxes, where):
        self.boxes, self.where, (c, s) = Boxes(boxes), where, (math.cos(where[2]), math.sin(where[2]))
        self.turn = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])

    def cast(self, origins, directions):
        return self.boxes.cast(origins @ self.turn + [*self.where[:2], 0], directions @ self.turn)


def furniture(chance, line):
    """Chairs, boxes, and walls beside the line on which the robot comes, at least 0.6 m from it: it may start 0.2 m aside."""
    boxes = []
    for _ in range(chance.integers(0, 5)):
        chair, x, away, size = chance.random() < 0.5, chance.uniform(-1.8, -0.1), chance.uniform(0.6, 1.6), chance.uniform(0.1, 0.5)
        y = line + (away if chance.random() < 0.5 else -away - (0.41 if chair else size))
        boxes += [((x + a, y + b, 0), (x + a + 0.03, y + b + 0.03, 0.43)) for a in (0, 0.38) for b in (0, 0.38)] if chair else [
            ((x, y, 0), (x + size, y + size, chance.uniform(0.2, 2.0)))]
    return boxes + [((-3, line + 2.0, 0), (1, line + 2.1, 2.5))] * (chance.random() < 0.4)


def visit(seed):
    """(scans in which it sees somebody although nobody has come, m beside the robot's middle at which somebody's trunk is inside the room
    that the arm hears of; inf: nowhere).

    2026-12-27, seeds 0 to 2999: in none of 90000 scans, and in 4 visits, there more than 0.60 m beside it."""
    chance = np.random.default_rng(seed)
    side = chance.choice([-1, 1])
    world = World(chance.uniform(-1.3, -0.9), side * (SHOULDER + OUTWARD) + chance.uniform(-0.2, 0.2), chance.uniform(-15, 15), seed=seed,
                  arm="rechts" if side > 0 else "links")
    boxes = (table(0.0) if chance.random() < 0.5 else shelf(0.0, 0.75, -0.5, 0.5, recessed=0.01, shut=[(0.52, 1.0)])) + furniture(chance, side * 0.31)
    way = []
    assert world.run(90, until=lambda a: a.done or way.append(world.at)) == "stands at the table"
    scanner, newcomers, drift, believed, last = Scanner(seed=seed, **REAL), Newcomers(), chance.uniform(-0.03, 0.03, 2), list(way[0]), way[0]
    for i, now in enumerate(way):                                   # the wheels count up to 3 % too much or too little
        c, s = math.cos(last[2]), math.sin(last[2])
        ahead, aside = c * (now[0] - last[0]) + s * (now[1] - last[1]), c * (now[1] - last[1]) - s * (now[0] - last[0])
        c, s = (1 + drift[0]) * math.cos(believed[2]), (1 + drift[0]) * math.sin(believed[2])
        believed = [believed[0] + c * ahead - s * aside, believed[1] + s * ahead + c * aside, believed[2] + (1 + drift[1]) * (now[2] - last[2])]
        last = now
        if i % 2 == 0:
            newcomers.on_way(scanner.scan(From(boxes, now), 0.05 * i), believed)
    newcomers.stand(believed)
    free, stamp = Space(WIDE, WIDE, -last[0], BACK), 100.0

    def room_left(people=()):
        nonlocal stamp
        stamp += 0.1
        return free.without(newcomers.look(scanner.scan(From(boxes + list(people), last), stamp)))

    alarms = sum(room_left() != free for _ in range(30))
    c, s = math.cos(last[2]), math.sin(last[2])
    while True:                                                     # a place beside or behind the robot, and a straight way there
        x, y, faces, comes = *chance.uniform((-0.95, -1.1), (0.15, 1.1)), *chance.uniform(0, 2 * math.pi, 2)
        steps = [(x + a * math.cos(comes), y + a * math.sin(comes)) for a in np.arange(1.4, -0.01, -0.08)]
        there = [(last[0] + c * a - s * b, last[1] + s * a + c * b) for a, b in steps]
        if not any(abs(b) < 0.55 and -0.52 < a < 0.45 for a, b in steps) and not any(
                a > -0.17 or any(low[0] - 0.25 < a < high[0] + 0.25 and low[1] - 0.25 < b < high[1] + 0.25 for low, high in boxes) for a, b in there):
            break
    for a, b in there:
        room_left(person(a, b, math.degrees(comes + last[2])))
    inside = [math.inf]
    for left in [room_left(person(*there[-1], math.degrees(faces + last[2]))) for _ in range(10)]:
        for beside, radius in TRUNK:
            a, b = x - math.sin(faces) * beside, abs(y + math.cos(faces) * beside)
            out = max(-left.back - a, a - left.front, 0)
            limit = left.left if y > 0 else left.right              # below 0.34 m there is only the robot itself
            if out < radius and b - math.sqrt(radius ** 2 - out ** 2) < limit > 0.34:
                inside.append(max(0.34, b - math.sqrt(radius ** 2 - out ** 2)))
    return alarms, round(min(inside), 3)


@pytest.mark.parametrize("seed", range(24))
def test_nobody_is_in_the_room_that_the_arm_hears_of(seed):
    """At most at its outermost corner. An arm seldom comes further out than 0.36 m beside the robot's middle, and never beyond 0.71."""
    alarms, inside = visit(seed)
    assert alarms == 0 and inside > 0.6
