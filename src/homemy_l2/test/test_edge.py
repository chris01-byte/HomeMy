import math

import numpy as np
import pytest
from conftest import BODY_MODEL

from homemy_l2.edge import EdgeFinder, EdgeLimits, find_edge
from homemy_l2.obstacles import ObstacleFilter
from homemy_l2.robot_model import RobotModel, load_body
from homemy_l2.scene import Boxes, Pose, room, table
from homemy_l2.sim import SimulatedL2
from homemy_l2.stream import Stream

ROBOT = RobotModel(load_body(BODY_MODEL), None)


def surroundings(boxes, seed=0):
    """Two clouds of a standing robot after the filter."""
    sensor, stream, f = SimulatedL2(Boxes(list(boxes) + room()), Pose.mounted(), seed=seed), Stream(), ObstacleFilter(ROBOT)
    clouds = [c for t, g in sensor.advance(0.6) for c in stream.feed(g, 1e9 + t)[0]][:2]
    return np.vstack([f.process(sensor.pose.to_base(c.points), {}, 0.0).surroundings for c in clouds])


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
        assert 0.004 <= edge.distance_error < 0.010 and edge.left > 0.3 > -0.3 > edge.right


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
    assert gap < 0.25 or edge.right == pytest.approx(max(-0.6, beside - 0.4), abs=0.07)


def test_partly_hidden_edge():
    points = surroundings(table(0.5))
    hidden = (points[:, 1] > 0.05) & (points[:, 1] < 0.35) & (points[:, 0] < 0.6)       # an arm in front of it
    edge, why = find_edge(points[~hidden])
    assert edge, why
    assert edge.distance == pytest.approx(0.5, abs=0.012)
    short, _ = find_edge(points[np.abs(points[:, 1]) < 0.10], EdgeLimits(min_strips=6))
    assert short is None


@pytest.mark.parametrize("radius", [0.4, 0.6, 0.9])
def test_round_table_is_not_taken_for_a_straight_edge(radius):
    strips = np.arange(-radius + 0.02, radius - 0.01, 0.02)
    front = 0.8 + radius - np.sqrt(radius ** 2 - np.maximum(np.abs(strips), np.abs(strips + 0.02)).clip(max=radius) ** 2)
    boxes = [((x, y, 0.72), (1.6 + 2 * radius - x, y + 0.02, 0.75)) for x, y in zip(front, strips)]
    edge, why = find_edge(surroundings(boxes))
    assert edge is None and why == "the edge is round"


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
