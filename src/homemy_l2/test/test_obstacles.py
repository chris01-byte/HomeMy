"""The filter against the synthetic L2 on HomeMy's body model."""

import math

import numpy as np
import pytest
from conftest import ARM_URDF, BODY_MODEL

from homemy_l2 import protocol as p
from homemy_l2.frames import rpy
from homemy_l2.obstacles import FilterLimits, ObstacleFilter, fit_floor, thin
from homemy_l2.robot_model import ArmModel, RobotModel, load_body
from homemy_l2.scene import Boxes, Pose, room, table
from homemy_l2.shapes import Shape, Solids
from homemy_l2.sim import SimulatedL2

ROBOT = RobotModel(load_body(BODY_MODEL), ArmModel(ARM_URDF))
FORWARD = {name: {"shoulder": 0.3, "elbow": 1.3} for name in ROBOT.arms}        # lower arms in view


class Tilted:
    """The robot stands tilted on a scene: seen from the robot, the scene is tilted."""

    def __init__(self, scene, pitch=0.0, roll=0.0, height=0.0):
        self.scene, self.height = scene, np.array([0, 0, height])
        self.rotation = rpy(math.radians(roll), math.radians(pitch), 0)

    def cast(self, o, d):
        return self.scene.cast((o - self.height) @ self.rotation, d @ self.rotation)


def clouds(scene, count=4, angles=FORWARD, **options):
    """Clouds of the L2 on the robot, in base_footprint. The real body is a little smaller than its boxes."""
    body = [Shape("box", s.rotation, s.centre, s.size - 0.01) for s in ROBOT.fixed()
            if not np.allclose(s.size, [0.1, 0.09, 0.1])]                       # the box of the L2 itself
    sensor = SimulatedL2(Solids(body + ROBOT.moving(angles, 0.0), scene), Pose.mounted(), seed=4, **options)
    for i in range(count):
        found = [d for _, g in sensor.advance((i + 1) * 0.115) for kind, d in p.unpack(g)[0] if kind == p.POINTS]
        yield sensor.pose.to_base(np.vstack([p.points(d)[0] for d in found]))


def run(scene, angles=FORWARD, robot=ROBOT, limits=None, **options):
    f = ObstacleFilter(robot, limits)
    return [f.process(c, angles, 0.0) for c in clouds(scene, **options)]


def test_empty_floor_gives_no_obstacle():
    for r in run(Boxes()):
        assert len(r.obstacles) == 0 and r.floor_seen
        assert r.counts["body"] > 200 and r.counts["arms"] > 100


def test_arms_are_obstacles_without_the_arm_filter():
    assert all(len(r.obstacles) > 20 for r in run(Boxes(), robot=RobotModel(ROBOT.body, None)))


def test_arms_moving_within_the_tolerance_stay_hidden():
    late = {name: {joint: a + 0.05 for joint, a in q.items()} for name, q in FORWARD.items()}
    f = ObstacleFilter(ROBOT)
    assert all(len(f.process(c, late, 0.0).obstacles) == 0 for c in clouds(Boxes()))


@pytest.mark.parametrize("pitch, roll, height", [(4, 0, 0), (-4, 0, 0), (0, 3, 0), (3, -2, -0.02)])
def test_floor_is_found_when_the_robot_tilts(pitch, roll, height):
    for r in run(Tilted(Boxes(), pitch, roll, height)):
        assert len(r.obstacles) == 0
        assert r.floor == pytest.approx((-pitch, roll, height), abs=0.6)


def test_table_edge_is_kept_at_its_height_also_while_tilting():
    for scene in (Boxes(table(0.9)), Tilted(Boxes(table(0.9)), 3)):
        for r in run(scene):
            top = r.obstacles[(np.abs(r.obstacles[:, 1]) < 0.5) & (r.obstacles[:, 2] > 0.6)]
            assert top[:, 0].min() == pytest.approx(0.9, abs=0.07)
            assert np.median(top[:, 2]) == pytest.approx(0.75, abs=0.02)


@pytest.mark.parametrize("height", [0.04, 0.05, 0.08])
def test_edge_of_a_low_platform_is_not_taken_for_a_tilted_floor(height):
    for r in run(Boxes([((0.8, -2, 0), (4, 2, height))])):
        assert abs(r.floor[0]) < 0.5
        assert len(r.obstacles) > 50 and r.obstacles[:, 0].min() == pytest.approx(0.8, abs=0.06)


def test_small_sill_is_floor():
    assert all(len(r.obstacles) == 0 for r in run(Boxes([((0.8, -2, 0), (0.9, 2, 0.015))])))


def test_shoe_close_to_the_base():
    for r in run(Boxes([((0.25, -0.05, 0), (0.53, 0.05, 0.1))])):
        assert ((np.abs(r.obstacles[:, 1]) < 0.1) & (r.obstacles[:, 0] < 0.6)).sum() >= 3


WALL = ((0.24, -2, 0), (0.4, 2, 2))


def test_floor_beside_the_robot_is_enough_in_front_of_a_wall():
    for r in run(Boxes([WALL])):
        assert r.floor == pytest.approx((0, 0, 0), abs=1.5) and len(r.obstacles) > 100


def test_foot_of_a_wall_is_not_taken_for_the_floor():
    narrow = [WALL, ((-1, 0.26, 0), (0.3, 0.4, 2)), ((-1, -0.4, 0), (0.3, -0.26, 2))]
    for r in run(Boxes(narrow)):
        assert not r.floor_seen and r.floor == (0, 0, 0)
        assert len(r.obstacles) > 100


def test_clearing_cloud_holds_floor_and_obstacles_but_not_the_robot():
    for r in run(Boxes(room())):
        assert (r.clearing[:, 2] < 0.02).sum() > 200 and (r.clearing[:, 2] > 1.0).sum() > 100
        assert not any(s.inside(r.clearing).any() for s in ROBOT.fixed())


def test_height_band_and_range():
    limits = FilterLimits(max_range=1.5)
    for r in run(Boxes([((1.0, -1, 1.5), (1.2, 1, 1.6)), ((2.0, -1, 0), (2.2, 1, 1))]), limits=limits):
        assert len(r.obstacles) == 0
        assert np.hypot(r.clearing[:, 0], r.clearing[:, 1]).max() > 3       # rays that go further still clear


def test_thin_keeps_the_nearest_point_of_a_cell():
    points = np.array([[1.04, 0.01, 0.51], [1.01, 0.01, 0.52], [1.21, 0.01, 0.51]])
    assert thin(points, 0.05).tolist() == points[1:].tolist()
    assert len(thin(np.empty((0, 3)), 0.05)) == 0


def test_no_floor_in_an_empty_cloud():
    assert fit_floor(np.empty((0, 3)), FilterLimits(), np.random.default_rng(0)) is None
    r = ObstacleFilter(ROBOT).process(np.empty((0, 3)), FORWARD, 0.0)
    assert len(r.obstacles) == len(r.clearing) == 0 and not r.floor_seen
