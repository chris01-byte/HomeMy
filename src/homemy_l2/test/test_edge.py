import math

import numpy as np
import pytest
from conftest import BODY_MODEL

from homemy_l2 import edge as edges
from homemy_l2.edge import EYE, MOST, EdgeFinder, EdgeLimits, find_edge, is_known
from homemy_l2.obstacles import ObstacleFilter
from homemy_l2.robot_model import RobotModel, load_body
from homemy_l2.scene import Boxes, Pose, room, round_table, shelf, table
from homemy_l2.sim import SimulatedL2
from homemy_l2.stream import Stream

ROBOT = RobotModel(load_body(BODY_MODEL), None)


def clouds(boxes, seed=0, number=2):
    """Clouds of a standing robot after the filter."""
    sensor, stream, f = SimulatedL2(Boxes(list(boxes) + room()), Pose.mounted(), seed=seed), Stream(), ObstacleFilter(ROBOT)
    found = [c for t, g in sensor.advance(0.4 + 0.12 * number) for c in stream.feed(g, 1e9 + t)[0]][:number]
    return [f.process(sensor.pose.to_base(c.points), {}, 0.0).surroundings for c in found]


def surroundings(boxes, seed=0, number=2):
    return np.vstack(clouds(boxes, seed, number))


def turned(points, angle, about_x):
    """The same scene with the table turned to the left around its edge on the robot's centre line."""
    c, s = math.cos(angle), math.sin(angle)
    return (points - [about_x, 0, 0]) @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + [about_x, 0, 0]


@pytest.mark.parametrize("height", [0.60, 0.75, 0.90])
@pytest.mark.parametrize("distance", [0.26, 0.30, 0.50])
def test_edge_while_standing_at_the_table(height, distance):
    for seed in range(4):
        edge, why = find_edge(surroundings(table(distance, height), seed))
        assert edge, why
        assert edge.distance == pytest.approx(distance, abs=0.010)
        assert math.degrees(edge.angle) == pytest.approx(0, abs=1.5)
        assert edge.height == pytest.approx(height, abs=0.004)
        assert 0.004 <= edge.distance_error < 0.010 and edge.left > 0.3 > -0.3 > edge.right and not edge.radius


@pytest.mark.parametrize("degrees", [-25, 10])
def test_direction_and_its_sign(degrees):
    points = turned(surroundings(table(0.9)), math.radians(degrees), 0.9)
    edge, why = find_edge(points)
    assert edge, why
    assert math.degrees(edge.angle) == pytest.approx(degrees, abs=1.5)
    assert edge.distance == pytest.approx(0.9, abs=0.012)


def worktop(x, height=0.92):
    return [((x, -1.0, height - 0.04), (x + 0.61, 1.0, height)), ((x + 0.04, -1.0, 0.10), (x + 0.61, 1.0, height - 0.04)),
            ((x + 0.09, -1.0, 0.0), (x + 0.61, 1.0, 0.10)), ((x + 0.61, -1.4, 0.0), (x + 0.71, 1.4, 2.4))]


@pytest.mark.parametrize("distance, top", [(1.30, False), (1.0, False), (0.85, False), (0.50, True), (0.43, True)])
def test_a_worktop_of_092_m_is_found_from_afar_by_its_front(distance, top):
    """From 1 m away the L2 looks along it at less than 2 degrees: hardly a point behind the edge."""
    points = surroundings(worktop(distance))
    edge, why = find_edge(points, from_afar=True)
    assert edge and edge.top == top, why
    assert edge.distance == pytest.approx(distance, abs=0.012)                       # not that of the doors, 4 cm behind it
    assert edge.height == pytest.approx(0.92, abs=0.004 if top else 0.012) and abs(math.degrees(edge.angle)) < 1.5
    assert (find_edge(points)[0] is not None) == top                                # the arm measures only with the top in view


@pytest.mark.parametrize("boxes", [
    [((0.9, -1.5, 0.0), (1.0, 1.5, 2.4))], [((0.9, -0.3, 0.0), (1.5, 0.3, 1.8)), ((1.2, -1.5, 0.0), (1.3, 1.5, 2.4))],      # a wall, a fridge
    [((0.6, -0.5, 0.98), (0.85, 0.5, 1.0))], []])                                                                           # a shelf above the L2, nothing
def test_from_afar_a_wall_or_a_fridge_is_no_table_either(boxes):
    assert find_edge(surroundings(boxes), from_afar=True)[0] is None


def test_a_front_that_ends_at_two_heights_still_has_a_distance():
    """Half of it ends low, half of it high, and in the middle between them lies no point. The distance was not a number then, and
    the approach drove on with it for 1.5 s (calculated, 2 cm of noise, 2026-12-26)."""
    y, z = (a.ravel() for a in np.meshgrid(np.arange(-0.395, 0.4, 0.01), np.arange(0.55, 0.905, 0.01)))
    points = np.column_stack([np.where(z < 0.70, 0.89, 0.90), y, z])[(z < 0.70) | (z > 0.87) & (y > 0)]
    edge, why = find_edge(points, from_afar=True)
    assert edge and edge.distance == pytest.approx(0.9, abs=0.005) and edge.height == pytest.approx(0.9, abs=0.01) and not edge.top, why


@pytest.mark.parametrize("boxes, reason", [
    ([], "too few points"),                                                             # an empty room
    ([((0.8, -1.5, 0), (0.9, 1.5, 2.4))], "no table top behind"),                       # a wall
    ([((0.6, -0.5, 0.98), (0.85, 0.5, 1.0))], "too few points"),                        # shelf board above the L2
    ([((0.6, -0.21, 0.42), (1.0, 0.21, 0.45))], "too few points"),                      # seat of a chair
    (table(0.9) + [((0.6, -0.2, 0.42), (0.88, 0.2, 0.45))], "in front of the edge"),    # chair at the table
    (table(0.9) + [((0.5, 0.1, 0.60), (0.9, 0.35, 0.70))], "in front of the edge")])    # narrow open drawer
def test_no_edge_and_why(boxes, reason):
    edge, why = find_edge(surroundings(boxes))
    assert edge is None and reason in why


def test_wide_drawer_is_the_edge_itself():
    edge, why = find_edge(surroundings(table(0.9) + [((0.5, -0.25, 0.60), (0.9, 0.25, 0.70))]))
    assert edge is None or edge.distance == pytest.approx(0.5, abs=0.012), why


def test_no_points():
    assert find_edge(np.empty((0, 3)))[0] is None


def test_kitchen_worktop_with_its_front():
    edge, why = find_edge(surroundings([((0.5, -0.8, 0.86), (1.13, 0.8, 0.90)), ((0.53, -0.8, 0), (1.1, 0.8, 0.86))]))
    assert edge, why
    assert edge.distance == pytest.approx(0.5, abs=0.012) and edge.height == pytest.approx(0.9, abs=0.004)


@pytest.mark.parametrize("distance", [0.28, 0.50, 0.90, 1.20])
@pytest.mark.parametrize("beside, gap", [(0.31, 0.49), (0.0, 0.49), (0.31, 0.10)])
def test_a_kitchen_table_between_wall_and_fridge(distance, beside, gap):
    """A wall right behind it and a fridge beside it, its front in line with the edge, are no table top. With them the height
    was never clear, and the robot gave up in front of the table (whole simulation, 2026-12-24)."""
    shift = np.array([0, beside, 0])
    boxes = [tuple(tuple(np.array(corner) + shift) for corner in box) for box in table(distance, width=0.8, depth=0.6)]
    boxes += [((distance + 0.68, -2, 0), (distance + 0.78, 2, 2.4)), ((distance, beside - 1.04 - gap, 0), (distance + 0.66, beside - 0.4 - gap, 1.85))]
    edge, why = find_edge(surroundings(boxes))
    assert edge, why
    assert edge.distance == pytest.approx(distance, abs=0.012) and edge.height == pytest.approx(0.75, abs=0.004)
    assert abs(math.degrees(edge.angle)) < 1.5
    assert gap < 0.25 or edge.right == pytest.approx(max(-0.6, beside - 0.4), abs=0.07 if distance < 1.0 else 0.09)


def test_partly_hidden_edge():
    points = surroundings(table(0.5))
    hidden = (points[:, 1] > 0.05) & (points[:, 1] < 0.35) & (points[:, 0] < 0.6)       # an arm in front of it
    edge, why = find_edge(points[~hidden])
    assert edge, why
    assert edge.distance == pytest.approx(0.5, abs=0.012)
    short, _ = find_edge(points[np.abs(points[:, 1]) < 0.10], EdgeLimits(min_strips=6))
    assert short is None


# ---- round tables: the straight line that touches them square in front of the robot ----------------------------------


@pytest.mark.parametrize("radius", [0.30, 0.45, 0.60, 0.75])
@pytest.mark.parametrize("distance, aside", [(1.20, 0.0), (0.72, 0.31), (0.50, -0.31), (0.28, 0.31)])
@pytest.mark.parametrize("named", [False, True])
def test_a_round_table_is_measured_where_it_is_nearest(radius, distance, aside, named):
    """With the clouds of a robot that stands. The arm needs a line behind which the whole table lies, to a centimetre."""
    points = surroundings(round_table(distance, radius, aside=aside), 1, MOST)
    edge, why = find_edge(points, from_afar=distance > 0.6, height=0.78 if named else None, clouds=MOST)
    assert edge and edge.radius, why
    assert edge.distance == pytest.approx(distance, abs=0.008) and edge.across == pytest.approx(aside, abs=0.02) and edge.angle == 0
    assert edge.radius == pytest.approx(radius, abs=0.07) and edge.height == pytest.approx(0.75, abs=0.004) and edge.top
    assert 0.004 <= edge.distance_error < 0.010 and edge.angle_error > 0 and edge.left > aside > edge.right


@pytest.mark.parametrize("radius", [0.30, 0.60])
@pytest.mark.parametrize("distance", [1.20, 0.72, 0.28])
def test_two_clouds_are_enough_to_see_that_a_table_is_round(radius, distance):
    """So many there are while the robot drives. Of every ten one may be wrong."""
    edges = [find_edge(surroundings(round_table(distance, radius, aside=0.31), seed), from_afar=distance > 0.6)[0] for seed in range(5)]
    assert sum(edge is not None and edge.radius > 0 for edge in edges) >= 4
    assert np.median([edge.distance for edge in edges if edge and edge.radius]) == pytest.approx(distance, abs=0.012)


def test_the_top_of_a_small_round_table_shows_to_two_clouds():
    """15 cm behind its edge only 30 cm of it are left. With twice the noise the robot did not find one between chairs (calculated, 2026-12-29)."""
    for distance, height in ((1.0, 0.75), (1.2, 0.72)):
        for seed in range(5):
            edge, why = find_edge(surroundings(round_table(distance, 0.30, height, 0.31), seed), from_afar=True)
            assert edge and edge.radius and edge.top, why


@pytest.mark.parametrize("width", [0.6, 1.0, 1.6])
@pytest.mark.parametrize("distance, degrees", [(1.0, 0), (1.0, 25), (0.72, -40), (0.30, 0)])
def test_a_straight_edge_is_not_taken_for_a_round_one(width, distance, degrees):
    """Seen askew a table shows two of its sides."""
    for seed in range(2):
        points = turned(surroundings(table(distance, width=width), seed), math.radians(degrees), distance)
        edge, _ = find_edge(points, from_afar=distance > 0.6)
        assert edge is None or not edge.radius


def test_a_round_table_keeps_its_place_when_a_chair_stands_beside_it():
    """Its back hides a part of the edge, 12 cm in front of it, and what lies behind the table is as high as the table."""
    beside = [((0.52, 0.50, 0.45), (0.55, 0.90, 0.95)), ((1.9, -1.5, 0.0), (2.0, 1.5, 0.80))]
    edge, why = find_edge(surroundings(round_table(0.50, 0.5) + beside, 0, MOST), clouds=MOST)
    assert edge and edge.radius, why
    assert edge.distance == pytest.approx(0.50, abs=0.008) and edge.across == pytest.approx(0.0, abs=0.02)
    for in_the_way in (((0.27, -0.20, 0.43), (0.67, 0.20, 0.46)), ((0.30, -0.20, 0.45), (0.33, 0.20, 0.95))):       # its seat, its back
        assert find_edge(surroundings(round_table(0.50, 0.5) + [in_the_way], 0, MOST), clouds=MOST)[0] is None


def chair(edge_x, radius, degrees, away):
    """At a round table, so many degrees beside its front, the back so far in front of the edge: five upright bars, a seat, and four legs."""
    a, found = math.radians(180 - degrees), []

    def add(out, across, thick, bottom, top):
        out += radius + away
        found.append((edge_x + radius + out * math.cos(a) - across * math.sin(a), out * math.sin(a) + across * math.cos(a), thick, bottom, top))
    add(-0.21, 0.0, 0.21, 0.43, 0.46)
    for across in (-0.18, -0.09, 0.0, 0.09, 0.18):
        add(0.0, across, 0.015, 0.46, 0.92)
    for out, across in ((0.0, -0.18), (0.0, 0.18), (-0.36, -0.15), (-0.36, 0.15)):
        add(out, across, 0.015, 0.0, 0.46)
    return found


@pytest.mark.parametrize("named", [False, True])
@pytest.mark.parametrize("distance, radius, away", [(1.2, 0.5, 0.08), (1.2, 0.4, 0.30), (0.7, 0.5, 0.20), (0.5, 0.6, 0.10)])
def test_a_round_table_between_two_chairs(distance, radius, away, named):
    """Their backs are as high as the table, and it shows behind them. They looked like its edge, a straight one, and the robot wandered
    about in front of it for minutes (calculated, 2026-12-29)."""
    boxes = round_table(distance, radius) + chair(distance, radius, 65, away) + chair(distance, radius, -65, away)
    for seed in range(2):
        edge, why = find_edge(surroundings(boxes, seed, MOST), from_afar=True, height=0.78 if named else None, clouds=MOST)
        assert edge and edge.radius and edge.top, why
        assert edge.distance == pytest.approx(distance, abs=0.012) and edge.across == pytest.approx(0.0, abs=0.03)


def test_a_round_table_that_is_known_is_followed_although_little_of_it_shows():
    """Beside it stand chairs, and its middle lies 0.75 m beside the robot. Of its own a cloud shows it straight there, or not at all."""
    boxes = [(x, y - 0.75, *more) for x, y, *more in round_table(0.6, 0.5) + chair(0.6, 0.5, 60, 0.10)]
    before, after, here = clouds([(x, y + 0.5, *more) for x, y, *more in boxes], 0, 2), clouds(boxes, 1, 6), (0.0, 0.0, 0.0)
    finder, alone = EdgeFinder(from_afar=True), EdgeFinder(from_afar=True)
    for i, points in enumerate(before):
        edge, _ = finder.add(10 + 0.115 * i, points, (0.0, -0.5, 0.0))              # from half a metre further aside it was seen well
    assert edge.radius
    seen = {finder: 0, alone: 0}
    for i, points in enumerate(after):
        for one in seen:
            edge, _ = one.add(11 + 0.115 * i, points, here)
            if edge and edge.radius and abs(edge.distance - 0.6) < 0.02 and abs(edge.across + 0.75) < 0.05:
                seen[one] += 1
    assert seen[finder] >= 5 > seen[alone]
    assert finder.table[1:] == pytest.approx((1.1, -0.75, 0.5), abs=0.06)
    finder.forget()
    assert finder.table is None and not finder.clouds


def test_who_drives_to_a_round_table_hears_of_it_although_something_stands_in_front():
    """From another side it may go. At a straight edge that helps nobody, and whoever only measures wants the edge at which he can work."""
    stands = [((0.80, 0.10, 0.43), (1.20, 0.50, 0.46)), ((0.80, 0.10, 0.46), (0.83, 0.50, 0.90))]
    for boxes, is_round in ((round_table(1.10, 0.5), True), (table(1.10), False)):
        points = surroundings(boxes + stands, 0, MOST)
        edge, why = find_edge(points, from_afar=True, clouds=MOST)
        assert (edge.radius > 0 and not edge.free) if is_round else edge is None and why == "something stands in front of the edge"
        assert find_edge(points, clouds=MOST) == (None, "something stands in front of the edge")
        edge, _ = find_edge(surroundings(boxes, 0, MOST), from_afar=True, clouds=MOST)
        assert edge.free


def test_the_long_side_of_an_oval_table_counts_as_round():
    """1.8 m by 1.0 m. Where the robot looks at it, it is a circle of some 1.6 m."""
    y = np.arange(-0.9, 0.9, 0.01)
    front = 0.5 + 0.5 * (1 - np.sqrt(1 - ((y + 0.005) / 0.9) ** 2))
    oval = [((x, right, 0.72), (2.0 - x, right + 0.01, 0.75)) for x, right in zip(front, y)]
    edge, why = find_edge(surroundings(oval, 0, MOST), clouds=MOST)
    assert edge and edge.radius > 1.2, why
    assert edge.distance == pytest.approx(0.5, abs=0.01) and edge.across == pytest.approx(0.0, abs=0.04)


def test_edge_seen_from_another_direction():
    """The robot is turned away by 40 degrees: straight ahead there is no table, towards the object there is."""
    sensor, stream, f = SimulatedL2(Boxes(table(0.9) + room()), Pose.mounted()), Stream(), ObstacleFilter(ROBOT)
    clouds = [c for t, g in sensor.advance(0.6) for c in stream.feed(g, 1e9 + t)[0]][:2]
    turned_away, finder = (0.0, 0.0, math.radians(40)), EdgeFinder()
    for i, c in enumerate(clouds):
        points = f.process(sensor.pose.to_base(c.points), {}, 0.0).surroundings
        assert finder.add(0.2 * i, points, None)[1] == "waiting for clouds and odometry"
    finder = EdgeFinder()
    for i, c in enumerate(clouds):
        points = f.process(sensor.pose.to_base(c.points), {}, 0.0).surroundings
        edge, why = finder.add(0.2 * i, points, turned_away, (0.0, 0.0, turned_away[2] - math.radians(20)))
    assert edge, why
    assert math.degrees(edge.angle) == pytest.approx(20, abs=1.5) and edge.distance == pytest.approx(0.9 / math.cos(math.radians(20)), abs=0.015)


# ---- shelves and cupboards: somebody names the height of the board --------------------------------------------------


@pytest.mark.parametrize("height", [0.60, 0.72, 0.85, 0.90])
@pytest.mark.parametrize("distance, gap", [(1.25, 0.26), (1.0, 0.34), (0.72, 0.30), (0.50, 0.26), (0.43, 0.40), (0.30, 0.34)])
def test_the_board_of_a_shelf_that_was_named(height, distance, gap):
    """The camera knows its height to 5 cm. Without that it took another board in 34 of 420 cases, and just below the L2 often none:
    the back of the shelf counted as its surface (calculated, 2026-12-27)."""
    far = distance > 0.6
    for seed, wrong in enumerate((-0.05, 0.0, 0.05)):
        points = surroundings(shelf(distance, height, gap=gap), seed, 2 if far else MOST)
        edge, why = find_edge(points, from_afar=far, height=height + wrong, clouds=2 if far else MOST)
        assert edge, why
        assert edge.distance == pytest.approx(distance, abs=0.02 if far else 0.010) and abs(math.degrees(edge.angle)) < (2.5 if far else 1.5)
        assert edge.height == pytest.approx(height, abs=0.012 if far else 0.004) if edge.top else far and edge.height == pytest.approx(height, abs=0.051)


@pytest.mark.parametrize("distance", [1.2, 0.8, 0.45])
@pytest.mark.parametrize("boxes", [
    lambda x: [((x, -1.5, 0.0), (x + 0.1, 1.5, 2.4))],                                                              # a wall
    lambda x: [((x, -0.3, 0.0), (x + 0.6, 0.3, 1.8)), ((x + 0.6, -1.5, 0.0), (x + 0.7, 1.5, 2.4))],                 # a fridge
    lambda x: shelf(x, 0.75, shut=[(-0.4, 0.0), (0.0, 0.4)], handles=True)])                                        # both doors closed
def test_where_everything_is_closed_there_is_no_board(boxes, distance):
    for seed in range(3):
        edge, why = find_edge(surroundings(boxes(distance), seed), from_afar=distance > 0.6, height=0.75)
        assert edge is None and why in ("no table top behind the edge", "the height is not clear"), edge


@pytest.mark.parametrize("right, left", [(-0.62, -0.26), (0.14, 0.50), (-0.18, 0.18), (0.25, 0.75)])
@pytest.mark.parametrize("distance, height", [(0.30, 0.70), (0.43, 0.88)])
def test_a_narrow_shelf_before_a_wide_wall(right, left, distance, height):
    """Of a shelf 36 cm wide the wall behind it shows more strips than the board. The robot often stands beside its middle."""
    edge, why = find_edge(surroundings(shelf(distance, height, right, left), 1, MOST), height=height, clouds=MOST)
    assert edge, why
    assert edge.distance - math.tan(edge.angle) * (right + left) / 2 == pytest.approx(distance, abs=0.010)
    assert edge.height == pytest.approx(height, abs=0.004) and abs(math.degrees(edge.angle)) < 3
    assert edge.right > right - 0.06 and edge.left < left + 0.06
    assert find_edge(surroundings(shelf(1.0, height, right, left)), from_afar=True, height=height)[0]


@pytest.mark.parametrize("seed", range(4))
def test_closed_doors_beside_the_board_do_not_turn_its_edge(seed):
    """They stand 2 to 4 cm in front of it, their handles 7. A line through both was up to 17 degrees askew, and the arm plans with it."""
    height, recessed = (0.62, 0.70, 0.83, 0.88)[seed], 0.005 * seed
    distance = 0.28 if height < 0.77 else 0.41
    boxes = shelf(distance, height, 0.20, 0.62, door=0.42, side=1, recessed=recessed, shut=[(-0.42, 0.18), (0.66, 1.0)], handles=True)
    edge, why = find_edge(surroundings(boxes, seed, MOST), height=height, clouds=MOST)
    assert edge, why
    assert edge.distance - math.tan(edge.angle) * 0.41 == pytest.approx(distance, abs=0.010)        # where the arm works
    assert abs(math.degrees(edge.angle)) < 1.5 and edge.height == pytest.approx(height, abs=0.004)


def behind_a_hand(points, low=(0.205, -0.29, 0.40), high=(0.305, -0.19, 0.83)):
    """The same without what a hand hides that carries a bottle on the right (docs/decisions/2026-12-29-carrying-pose.md)."""
    way, far = points - EYE, np.linalg.norm(points - EYE, axis=1)
    return points[Boxes([(low, high)]).cast(np.broadcast_to(EYE, way.shape), way / far[:, None]) > far]


def test_the_shadow_of_a_hand_does_not_turn_the_edge(monkeypatch):
    """Where it ends on the board, the board seemed to begin. The robot stands aside for an open door, and the board lies to its right."""
    seen = [[behind_a_hand(cloud) for cloud in clouds(shelf(0.42, 0.73, right=-0.66, left=-0.10, door=0.48), seed, MOST)] for seed in range(4)]

    def worst():
        """(deg, m) that the edge is askew, and wrong in the middle of what is seen of it"""
        found = []
        for points in seen:
            finder = EdgeFinder(height=0.73)
            finder.measured = 0.73
            edge, why = [finder.add(0.2 * i, cloud, (0.0, 0.0, 0.0)) for i, cloud in enumerate(points)][-1]
            assert edge, why
            found.append((abs(math.degrees(edge.angle)), abs(edge.at(edge.best[0]) - 0.42)))
        return tuple(map(max, zip(*found)))

    askew, wrong = worst()
    assert askew < 2 and wrong < 0.008
    monkeypatch.setattr(edges, "SHADOW", (0.05, math.inf, 0.0))
    assert worst()[0] > askew + 1.5


@pytest.mark.parametrize("right, left", [(-0.74, -0.28), (0.20, 0.62)])
def test_knows_the_edge_best_where_it_sees_it(right, left):
    """On the robot's centre line such a board is known to 2 cm only, and there the arm refused it. From more clouds it is known better."""
    found = []
    for number in (3, MOST):
        finder = EdgeFinder(height=0.70)
        found += [[finder.add(0.2 * i, cloud, (0.0, 0.0, 0.0)) for i, cloud in enumerate(clouds(shelf(0.42, 0.70, right, left), 2, number))][-1][0]]
    few, many = found
    assert right < many.best[0] < left and many.at(many.best[0]) == pytest.approx(0.42, abs=0.012)
    assert 0.004 <= many.best[1] < 0.007 < many.distance_error and many.angle_error < 0.8 * few.angle_error
    assert 2 * many.best[1] + 0.7 * many.angle_error < 0.030           # the most that the arm allows (its flaeche.py)


@pytest.mark.parametrize("askew, further, yaw, known", [(0, 0.0, 0, True), (4, 0.02, 90, True), (15, 0.0, 0, False), (0, 0.07, -120, False), (-8, 0.0, 30, False)])
def test_another_edge_than_the_one_at_which_it_stands(askew, further, yaw, known):
    edge = find_edge(turned(surroundings(table(0.42), 1), math.radians(askew), 0.42), clouds=2)[0]
    yaw, c, s = math.radians(yaw), math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    surface = 3.0 + (0.42 - further) * c, -1.0 + (0.42 - further) * s, 0.75, yaw
    assert is_known(edge, (3.0, -1.0, yaw), surface) == known


CUPBOARD = dict(right=0.26, left=0.66, door=0.40, side=1, shut=[(-0.2, 0.24), (0.68, 1.1)], handles=True, recessed=0.01)


@pytest.mark.parametrize("distance, height", [(0.28, 0.70), (0.31, 0.80), (0.43, 0.90)])
def test_right_before_a_cupboard_its_side_hides_the_board(distance, height):
    """The robot stands 41 cm beside the object there and sees 2 to 5 cm of the board. It gave up in 4 of 14 drives. But from half a
    metre it has measured the height, and the front that ends there is the edge (calculated, 2026-12-27)."""
    finder = EdgeFinder()
    finder.measured = height + 0.005
    for i, points in enumerate(clouds(shelf(distance, height, **CUPBOARD), 1, MOST)):
        edge, why = finder.add(10 + 0.115 * i, points, (0.0, 0.0, 0.0))
    assert edge and edge.top and edge.height == pytest.approx(height + 0.005), why
    assert edge.at(0.41) == pytest.approx(distance, abs=0.010) and abs(math.degrees(edge.angle)) < 2.5
    finder.measured = height + 0.10                 # there ends nothing
    assert finder.add(10 + 0.115 * MOST, points, (0.0, 0.0, 0.0))[0] is None or finder.height is None


@pytest.mark.parametrize("wrong", [-0.05, 0.05])
@pytest.mark.parametrize("distance, turned_by", [(0.50, 0), (0.95, 0), (0.95, 24)])
def test_a_cupboard_with_an_open_door_from_where_the_robot_comes(distance, turned_by, wrong):
    """Its other door is closed, 3 cm in front of the board. The rays go in slantwise and end behind another place of the front. At the
    first stop it measures the height to some millimetres, though hardly a strip shows three points of the board."""
    yaw, near = math.radians(turned_by), distance < 0.6
    view = (0.31 * math.sin(yaw), -0.31 * math.cos(yaw), yaw) if turned_by else (0.0, 0.0, 0.0)       # TableApproach.view()
    for seed in range(2):
        finder = EdgeFinder(from_afar=True, height=0.78 + wrong)
        for i, points in enumerate(clouds(shelf(distance, 0.78, **CUPBOARD), seed, MOST if near else 2)):
            edge, why = finder.add(10 + 0.115 * i, points, (0.0, 0.0, 0.0), view)
        assert edge, why
        assert math.degrees(edge.angle) == pytest.approx(-turned_by, abs=3 if near else 4)
        assert edge.distance == pytest.approx((distance - view[0]) / math.cos(yaw), abs=0.015 if near else 0.04)
        assert not near or edge.top and edge.height == pytest.approx(0.78, abs=0.004)


@pytest.mark.parametrize("wrong", [-0.05, 0.0, 0.05])
@pytest.mark.parametrize("distance, height", [(0.43, 0.86), (0.50, 0.86), (0.50, 0.92), (1.0, 0.92)])
def test_the_doors_below_a_worktop_are_not_its_top(distance, height, wrong):
    """They end 4 cm behind its edge and below it. Cut off by the 7 cm around the height that was named, they looked flat."""
    for seed in range(2):
        edge, why = find_edge(surroundings(worktop(distance, height), seed), from_afar=True, height=min(0.93, height + wrong))
        assert edge, why
        assert edge.distance == pytest.approx(distance, abs=0.02)
        assert edge.height == pytest.approx(height, abs=0.005 if edge.top else 0.051)


def test_the_lid_of_a_box_is_not_the_board():
    """It is flat, within the 7 cm, and shows more points than the board around it. But the board begins in front of it."""
    boxes = shelf(0.30, 0.70, -0.35, 0.35) + [((0.34, -0.33, 0.70), (0.58, 0.05, 0.755))]
    for seed in range(3):
        edge, why = find_edge(surroundings(boxes, seed, MOST), height=0.73, clouds=MOST)
        assert edge and edge.height == pytest.approx(0.70, abs=0.004) and edge.distance == pytest.approx(0.30, abs=0.010), why


@pytest.mark.parametrize("stands_out, blocks", [(0.075, False), (0.15, True)])
def test_a_handle_is_not_in_the_way_but_a_drawer_is(stands_out, blocks):
    boxes = [((0.43, -1.0, 0.88), (1.04, 1.0, 0.92)), ((0.44, -1.0, 0.1), (1.04, 1.0, 0.88)), ((0.43 - stands_out, -0.25, 0.70), (0.44, 0.25, 0.72))]
    edge, why = find_edge(surroundings(boxes, 0, MOST), clouds=MOST)
    assert (edge is None and "in front" in why) if blocks else edge.distance == pytest.approx(0.43, abs=0.012), why


def test_takes_more_clouds_together_while_the_robot_stands_or_creeps():
    f, since, cloud = EdgeFinder(), [], clouds(table(0.6), number=2 * MOST)
    for i, points in enumerate(cloud):
        x = 0.05 * min(i, 2) + 0.006 * min(max(0, i - 2), 3)            # it drives, creeps, and stands from the sixth cloud on
        edge, why = f.add(10 + 0.115 * i, points - [x, 0, 0], (x, 0.0, 0.0))
        if i:
            assert edge and edge.distance == pytest.approx(0.6 - x, abs=0.012), why
        since.append(f.since and round((f.since - 10) / 0.115))
    assert since == [None] * 6 + [None] * 4 + [5, 6]                    # the last six are all from the same place
    f.add(99.0, cloud[0], (x, 0.0, 0.0))
    assert f.add(99.115, cloud[1], (x, 0.0, 0.0))[0] and f.since == pytest.approx(99.0)      # nothing from before the gap
