"""The filter against the synthetic L2 on HomeMy's body model."""

import math

import numpy as np
import pytest
from conftest import ARM_URDF, BODY_MODEL

from homemy_l2 import protocol as p
from homemy_l2.frames import rpy
from homemy_l2.drive import VirtualRobot
from homemy_l2.obstacles import LOOK_AHEAD, LOOK_ROUND, FilterLimits, ObstacleFilter, arms_free, fit_floor, seen_turns, thin
from homemy_l2.robot_model import ArmModel, HeldObject, RobotModel, load_body
from homemy_l2.scene import Boxes, Pose, room, table
from homemy_l2.shapes import Shape, Solids
from homemy_l2.sim import SimulatedL2

ROBOT = RobotModel(load_body(BODY_MODEL), ArmModel(ARM_URDF))
FORWARD = {name: {"shoulder": 0.3, "elbow": 1.3} for name in ROBOT.arms}        # lower arms in view


CARRY = {name: {"shoulder": 0.0, "elbow": math.pi / 2} for name in ROBOT.arms}     # lower arms level, forward
CARRYING = RobotModel(ROBOT.body, ArmModel(ARM_URDF), HeldObject(link="tip"))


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


def grasp_points():
    """Position of the test arm's fingertips in the pose CARRY; x of the tip points up there."""
    [box] = [s for s in CARRYING.moving(CARRY, 0.0, ["rechts"]) if s.kind == "box" and s.size[0] == pytest.approx(0.33)]
    return box


def test_room_for_a_held_object_stands_upright_at_the_grasp_point():
    box = grasp_points()
    assert abs(box.rotation[2, 0]) == pytest.approx(1.0)
    assert box.centre[:2] == pytest.approx([0.3, -0.26])
    assert len(CARRYING.moving(CARRY, 0.0)) == len(CARRYING.moving(CARRY, 0.0, ["rechts"])) - 1


@pytest.mark.parametrize("holding", [(), ("links",), ("rechts",)])
def test_held_bottle_is_hidden_only_while_that_arm_holds_it(holding):
    box = grasp_points()
    bottle = Shape("cylinder", np.eye(3), box.centre, np.array([0.042, 0.30]))         # 0.30 m of the room's 0.33 m
    body = [Shape("box", s.rotation, s.centre, s.size - 0.01) for s in ROBOT.fixed()
            if not np.allclose(s.size, [0.1, 0.09, 0.1])]
    sensor = SimulatedL2(Solids(body + ROBOT.moving(CARRY, 0.0) + [bottle], Boxes()), Pose.mounted(), seed=4)
    f = ObstacleFilter(CARRYING)
    for i in range(3):
        found = [d for _, g in sensor.advance((i + 1) * 0.115) for kind, d in p.unpack(g)[0] if kind == p.POINTS]
        r = f.process(sensor.pose.to_base(np.vstack([p.points(d)[0] for d in found])), CARRY, 0.0, holding)
        assert (len(r.obstacles) == 0) == (holding == ("rechts",))


def reach(points, angles=CARRY, holding=("rechts",)):
    return arms_free(np.repeat(np.array(points, float), 2, axis=0), CARRYING.moving(angles, 0.0, holding))


def test_one_point_alone_does_not_stop_an_arm():
    moving = CARRYING.moving(CARRY, 0.0, ("rechts",))
    assert arms_free(np.array([[0.60, -0.26, 0.757]]), moving)[0] == LOOK_AHEAD
    assert arms_free(np.array([[0.60, -0.26, 0.757], [0.65, -0.26, 0.757]]), moving)[0] == pytest.approx(0.275, abs=0.002)


def test_way_ahead_of_arm_and_object():
    # the object reaches x = 0.3 + 0.045 m, plus 0.03 m margin
    assert reach([[0.60, -0.26, 0.757]]) == pytest.approx((0.225, LOOK_ROUND, LOOK_ROUND), abs=0.002)
    assert reach([[0.60, -0.26, 0.90]])[0] == pytest.approx(0.225, abs=0.002)       # at the height of the object
    assert reach([[0.60, -0.26, 0.90]], holding=())[0] == pytest.approx(0.53, abs=0.002)    # only the upper arm
    assert reach([[0.60, -0.26, 0.40]])[0] == LOOK_AHEAD                            # a low table below it
    assert reach([[0.60, 0.0, 0.757]])[0] == LOOK_AHEAD                             # between the arms
    assert reach([[0.36, -0.26, 0.757]])[0] == 0.0                                  # already within the margin
    assert reach(np.empty((0, 3))) == (LOOK_AHEAD, LOOK_ROUND, LOOK_ROUND)


def test_way_around_while_turning():
    post = [[0.05, -0.41, 0.757]]                       # to the right of the right hand
    forward, left, right = reach(post)
    assert forward == LOOK_AHEAD and left == LOOK_ROUND
    assert math.radians(20) < right < math.radians(45)


def test_look_ahead_agrees_with_a_simple_search():
    rng = np.random.default_rng(3)
    for _ in range(20):
        moving = CARRYING.moving({n: dict(zip(("shoulder", "elbow"), rng.uniform(0, 2, 2))) for n in ROBOT.arms}, 0.0, ["links"])
        points = rng.uniform([-0.5, -0.9, 0.3], [1.2, 0.9, 1.3], (30, 3))
        points = points[~np.any([s.inside(points, 0.06) for s in moving], axis=0)]
        forward, left, right = arms_free(np.repeat(points, 2, axis=0), moving)

        def touches(moved):
            return any(s.inside(moved, 0.015).any() for s in moving)

        for d in np.arange(0, forward - 0.02, 0.01):
            assert not touches(points - [d, 0, 0])
        for free, side in ((left, 1), (right, -1)):
            for a in np.arange(0, free + 1e-6, math.radians(4)):
                assert not touches(points @ rpy(0, 0, side * a))


def test_object_can_be_brought_to_a_table():
    """The arm carries the grasp point 14 cm above the table top; the object must not stop the robot there."""
    top = [[x, y, 0.757 - 0.14] for x in np.arange(0.25, 0.8, 0.05) for y in np.arange(-0.5, 0.5, 0.05)]
    assert reach(top)[0] == LOOK_AHEAD
    higher = [[x, y, z + 0.06] for x, y, z in top]
    assert reach(higher)[0] < 0.01


def test_the_robot_hides_the_way_of_an_arm_in_front_of_it():
    hanging = {name: {"shoulder": 0.0, "elbow": 0.0} for name in ROBOT.arms}
    fixed, pose = CARRYING.fixed(), Pose.mounted()
    assert seen_turns(fixed, CARRYING.moving(hanging, 0.0), pose) == (LOOK_ROUND, LOOK_ROUND)     # nothing reaches out
    one = {**hanging, "rechts": CARRY["rechts"]}
    left, right = seen_turns(fixed, CARRYING.moving(one, 0.0, ["rechts"]), pose)
    assert left == LOOK_ROUND                       # turning left the right arm moves into the open view ahead
    assert 0 < right < math.radians(45)
    longer = RobotModel(ROBOT.body, CARRYING.arm, HeldObject(link="tip", width=0.2))
    both = seen_turns(fixed, longer.moving(CARRY, 0.0, ["rechts", "links"]), pose)
    assert max(both) < math.radians(45)             # the view of one arm does not excuse the other


def test_the_result_reports_what_is_seen_and_follows_the_arms():
    f = ObstacleFilter(CARRYING)
    out = f.process(np.empty((0, 3)), CARRY, 0.0, ["rechts"]).turns_seen[1]
    hanging = {name: {"shoulder": 0.0, "elbow": 0.0} for name in ROBOT.arms}
    assert out < LOOK_ROUND == min(f.process(np.empty((0, 3)), hanging, 0.0).turns_seen)


LEG = [((0.40, -0.0125, 0), (0.425, 0.0125, 0.45))]


def drive_past(boxes, memory, speed=0.0, seconds=6.0):
    """Clouds of a robot without arms that drives at this speed; (x of the robot, obstacles near its way) of each."""
    robot = VirtualRobot(RobotModel(ROBOT.body, None), boxes, Boxes(boxes), {}, x=-speed * seconds, seed=3)
    robot.filter = ObstacleFilter(robot.robot, FilterLimits(memory=memory))
    robot.drivetrain.linear, robot.drivetrain.target, robot.latch.output = speed, (speed, 0.0), lambda now: (speed, 0.0)
    found, last = [], None
    while robot.now < seconds:
        robot.step(speed, 0.0)
        if robot.seen and robot.seen[0] != last:
            last = robot.seen[0]
            points = robot.seen[1]
            found.append((robot._where(last)[0], points[np.abs(points[:, 1]) < 0.3]))
    return found


def test_thin_leg_is_remembered_between_the_clouds():
    without = [len(points) >= 2 for _, points in drive_past(LEG, 0.0)][5:]
    kept = [len(points) >= 2 for _, points in drive_past(LEG, 1.5)][15:]
    assert np.mean(without) < 0.8 and np.mean(kept) > 0.95


def test_remembered_obstacles_stay_in_place_while_the_robot_drives():
    for x, points in drive_past(LEG, 1.5, speed=0.2)[15:]:
        assert len(points) and points[:, 0].min() + x == pytest.approx(0.40, abs=0.06)      # one cell and the noise


def test_memory_follows_a_turning_robot_and_ends():
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    f._remember(np.array([[1.0, 0.0, 0.5]]), 10.0, (0.0, 0.0, 0.0))
    turned = f._remember(np.empty((0, 3)), 10.5, (0.2, 0.0, math.pi / 2))
    assert turned == pytest.approx(np.array([[0.0, -0.8, 0.5]]))
    assert len(f._remember(np.empty((0, 3)), 12.6, (0.2, 0.0, math.pi / 2))) == 0
    f._remember(np.array([[1.0, 0.0, 0.5]]), 13.0, None)
    assert len(f._remember(np.empty((0, 3)), 5.0, None)) == 0           # the clock went back


def test_low_platform_does_not_become_the_floor():
    found = drive_past([((0.35, -1, 0), (1.4, 1, 0.04))], 1.5, speed=0.1, seconds=5.0)
    assert np.mean([len(points) > 20 for _, points in found[10:]]) > 0.95


def floor_points(tilt_deg=0.0, n=4000):
    """Floor ahead of a robot that is pitched by this angle (positive: it looks up from the floor)."""
    rng = np.random.default_rng(5)
    xy = np.column_stack([rng.uniform(0.25, 2.0, n), rng.uniform(-1.2, 1.2, n)])
    return np.column_stack([xy, math.tan(math.radians(tilt_deg)) * xy[:, 0] + rng.normal(0, 0.005, n)])


def feed(f, points, start, seconds, **more):
    for i in range(round(seconds / 0.115)):
        result = f.process(points, {}, 0.0, stamp=start + 0.115 * i, **more)
    return result


@pytest.mark.parametrize("tilt", [2.5, -2.5])
def test_lasting_tilt_is_reported_and_then_followed(tilt):
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    assert feed(f, floor_points(), 0.0, 3.0).floor_sure
    assert feed(f, floor_points(tilt), 3.0, 1.0).floor_sure          # a bump or a short look at a platform
    assert not feed(f, floor_points(tilt), 4.0, 3.0).floor_sure
    result = feed(f, floor_points(tilt), 7.0, 15.0)
    assert result.floor_sure and result.floor[0] == pytest.approx(tilt, abs=0.3) and len(result.obstacles) == 0


def test_unseen_floor_keeps_the_measured_one():
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    slope = math.tan(math.radians(-1.5))
    feed(f, floor_points(-1.5), 0.0, 2.0)
    rng = np.random.default_rng(1)
    box = np.column_stack([rng.uniform(0.80, 0.85, 40), rng.uniform(-0.1, 0.1, 40), np.full(40, 0.05 + 0.82 * slope)])
    result = f.process(box, {}, 0.0, stamp=2.1)
    assert not result.floor_seen and len(result.obstacles)


def test_a_cloud_without_odometry_does_not_travel_with_the_robot():
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    chair, nothing = np.array([[1.0, 0.0, 0.5]]), np.empty((0, 3))
    f._remember(chair, 10.0, (0.0, 0.0, 0.0))
    f._remember(chair, 10.1, None)
    turned = f._remember(nothing, 10.2, (0.0, 0.0, math.pi / 2))
    assert turned == pytest.approx(np.array([[0.0, -1.0, 0.5]]))


def test_gripped_object_is_forgotten_as_an_obstacle():
    box = grasp_points()
    rng = np.random.default_rng(2)
    bottle = box.centre + rng.uniform([-0.04, -0.04, -0.12], [0.04, 0.04, 0.16], (300, 3))
    table_edge = np.array([[0.7, y, 0.6] for y in np.arange(-0.5, 0.5, 0.02)])
    f = ObstacleFilter(CARRYING)
    seen = np.vstack([bottle, table_edge])
    before = f.process(seen, CARRY, 0.0, (), 10.0, (0.0, 0.0, 0.0))
    after = f.process(seen, CARRY, 0.0, ("rechts",), 10.1, (0.0, 0.0, 0.0))
    assert before.arms_free[0] < 0.25               # an obstacle in front of the open hand
    assert after.arms_free[0] == LOOK_AHEAD and len(after.obstacles) > 10       # the table stays


def test_switched_on_right_in_front_of_a_low_platform():
    found = drive_past([((0.28, -1, 0), (1.4, 1, 0.04))], 2.5, seconds=2.4)
    assert np.mean([len(points) > 20 for _, points in found]) > 0.95


def test_tilted_from_the_start_is_followed_after_a_while():
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    assert not feed(f, floor_points(5.0), 0.0, 5.0).floor_sure
    result = feed(f, floor_points(5.0), 5.0, 8.0)
    assert result.floor_sure and result.floor[0] == pytest.approx(5.0, abs=0.3) and len(result.obstacles) == 0


def up(tilt_deg):
    """What the IMU feels when the floor slopes by this angle in the robot's frame."""
    a = math.radians(tilt_deg)
    return np.array([-math.sin(a), 0.0, math.cos(a)])


def test_the_imu_tells_a_tilted_robot_from_a_platform():
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    f.on_gravity(up(0.0))
    feed(f, floor_points(), 0.0, 3.0)
    assert feed(f, floor_points(2.5), 3.0, 20.0).floor_sure             # looks tilted, but the robot stands level
    assert abs(f.floor[0]) < 0.01
    f.on_gravity(up(2.5), share=1.0)
    result = feed(f, floor_points(2.5), 23.0, 4.0)
    assert result.floor_sure and result.floor[0] == pytest.approx(2.5, abs=0.3) and len(result.obstacles) == 0

