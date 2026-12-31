"""The filter against the synthetic L2 on HomeMy's body model."""

import math
from itertools import product

import numpy as np
import pytest
from conftest import ARM_URDF, BODY_MODEL
from eyes import Robot

from homemy_l2 import protocol as p
from homemy_l2.frames import SCAN_HEIGHT, rpy
from homemy_l2.drive import Scanner, VirtualRobot, _rolled
from homemy_l2.obstacles import (LOOK_AHEAD, LOOK_ROUND, OUT_AROUND, SEEN_THROUGH, FilterLimits, ObstacleFilter, _apart, _around, _ends,
                                 _rear_edge, _scatter, _seen_through, _spread_turned, arms_free, back_free, beyond_the_outline, cells, condense, fit_floor,
                                 halves_together, seen_turns, standing_out, surfaces_of, thin, turns_behind, without_strays)
from homemy_l2.robot_model import ArmModel, HeldObject, RobotModel, load_body, rounded
from homemy_l2.scene import Boxes, Pose, narrow_door, outline_at, room, table
from homemy_l2.shapes import Shape, Solids
from homemy_l2.sim import SimulatedL2
from homemy_l2.stream import Limits, Stream
from homemy_l2.zones import ARMS_END, AXLE, FRONT, REAR, SWING, zones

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
        yield sensor.pose.to_base(np.vstack([p.points(d, Limits().apart)[0] for d in found]))


def out_of_the_shadow(points, boxes, beside=0.03, back=0.0):
    """The points without those in the shadow of the boxes, seen from the L2, and right beside it. A beam that hits an edge with one part
    may end there. Nobody can see what is there, and the robot does not go there without going round the edge first.

    back: m, so far behind the L2 was when it saw them."""
    eye = Pose.mounted().to_base([0.0, 0.0, 0.0445]) - [back, 0.0, 0.0]
    way, far = points - eye, np.linalg.norm(points - eye, axis=1)
    larger = Boxes([(tuple(np.array(low) - beside), tuple(np.array(high) + beside)) for low, high in boxes])
    at = np.min([np.linalg.norm(np.maximum(np.maximum(low - points, points - high), 0), axis=1) for low, high in map(np.array, boxes)], axis=0)
    return points[(at <= beside) | (larger.cast(np.broadcast_to(eye, way.shape), way / far[:, None]) >= far)]


def run(scene, angles=FORWARD, robot=ROBOT, limits=None, **options):
    f = ObstacleFilter(robot, limits)
    return [f.process(c, angles, 0.0) for c in clouds(scene, **options)]


def test_empty_floor_gives_no_obstacle():
    for r in run(Boxes()):
        assert len(r.obstacles) == 0 and r.floor_seen
        assert r.counts["body"] > 200 and r.counts["arms"] > 100


def test_arms_are_obstacles_without_the_arm_filter():
    assert all(len(r.obstacles) >= 15 for r in run(Boxes(), robot=RobotModel(ROBOT.body, None)))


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
        r = f.process(sensor.pose.to_base(np.vstack([p.points(d, Limits().apart)[0] for d in found])), CARRY, 0.0, holding, i * 0.115)
        assert (len(r.obstacles) == 0) == (holding == ("rechts",))


@pytest.mark.parametrize("pointed_down", [20, 40])
def test_a_bottle_gripped_from_above_is_no_obstacle(pointed_down):
    """It stands upright when the gripper closes, and leans in the gripper from then on. The filter took its top for an obstacle right in
    front of the robot, and in an empty room the latch did not let it go (calculated, 2026-12-29)."""
    def pose(down):
        return {name: {"shoulder": 0.0, "elbow": math.pi / 2 - math.radians(down)} for name in ROBOT.arms}
    body, now = [Shape("box", s.rotation, s.centre, s.size - 0.01) for s in ROBOT.fixed() if not np.allclose(s.size, [0.1, 0.09, 0.1])], 0.0
    f, up = ObstacleFilter(CARRYING), CARRYING.up_in_the_gripper(pose(pointed_down)["rechts"])
    for down in (pointed_down, pointed_down / 2, 0):                    # the hand levels out, and the bottle tilts with it
        [room] = [s for s in CARRYING.moving(pose(down), 0.0, {"rechts": up}) if s.size[0] == pytest.approx(0.33)]
        bottle = Shape("cylinder", room.rotation @ rpy(0, math.pi / 2, 0), room.centre, np.array([0.042, 0.30]))
        sensor = SimulatedL2(Solids(body + ROBOT.moving(pose(down), 0.0) + [bottle], Boxes()), Pose.mounted(), seed=4)
        for i in range(2):
            now += 0.115
            found = [d for _, g in sensor.advance((i + 1) * 0.115) for kind, d in p.unpack(g)[0] if kind == p.POINTS]
            points = sensor.pose.to_base(np.vstack([p.points(d, Limits().apart)[0] for d in found]))
            assert not len(f.process(points, pose(down), 0.0, ("rechts",), now).obstacles)
        if down == pointed_down:                                        # started again meanwhile: the arm carries it upright
            assert not len(ObstacleFilter(CARRYING).process(points, pose(down), 0.0, ("rechts",), now).obstacles)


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


def test_the_rear_swings_out_to_the_other_side():
    """The robot turns around its wheel axle: turning left, its right rear corner comes out up to 0.344 m."""
    def wall(y):
        return np.array([[x, y, z] for x in np.arange(-0.4, 0.5, 0.02) for z in (0.1, 0.4)])

    def turns(y):
        return arms_free(wall(y), [], CARRYING.outline())[1:]

    assert turns(-0.39) == (LOOK_ROUND, LOOK_ROUND)             # 4 cm of margin around the real corner
    left, right = turns(-0.36)
    assert math.radians(20) < left < math.radians(40)
    assert turns(0.36) == (right, left)
    free = [turns(-y)[0] for y in (0.29, 0.32, 0.34, 0.36, 0.38)]
    assert free == sorted(free) and free[0] < math.radians(9)


def test_the_outline_encloses_the_body_but_for_its_round_corners():
    shapes = CARRYING.outline()
    corner = max(np.hypot(s.centre[0] - AXLE, s.centre[1]) + s.size[0] for s in shapes if s.kind == "cylinder")
    assert SWING < corner < SWING + 0.01            # the body model has 5 mm of margin
    for box in (b for b in ROBOT.body.boxes if b.size[1] > 0.3):
        ends = box.centre + np.array([[x, 0, 0] for x in (-1, 1)] + [[0, y, 0] for y in (-1, 1)]) * box.size / 2
        assert np.any([s.inside(ends, 1e-6) for s in shapes], axis=0).all()


def test_look_ahead_agrees_with_a_simple_search():
    rng, axle = np.random.default_rng(3), np.array([AXLE, 0, 0])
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
                assert not touches((points - axle) @ rpy(0, 0, side * a) + axle)


def test_free_angles_are_those_that_trying_out_gives():
    """The filter looks only at obstacles that a part can meet, in steps of 2 degrees and then of half a one. Trying every half degree with all
    of them must give the same: the angle at which something comes closer than 4 cm, the owner's limit, or closer than it is already.
    Around a hand ahead of the hanging arms it is 1 cm more, for the hand hides a part of what is beside it."""
    rng, axle, body = np.random.default_rng(6), np.array([AXLE, 0, 0]), ROBOT.outline()
    for i in range(24):
        moving = ROBOT.moving(HANGING if i % 2 else {n: dict(zip(("shoulder", "elbow"), rng.uniform(-1, 2, 2))) for n in ROBOT.arms}, 0.0)
        points = np.repeat(rng.uniform([-0.6, -0.9, 0.05], [1.0, 0.9, 1.4], (int(rng.integers(1, 40)), 3)), 2, axis=0)
        found, angles = arms_free(points, moving, body)[1:], np.arange(0.5, 76.1, 0.5)
        for side, free in zip((1, -1), found):
            seen = np.concatenate([(points - axle) @ rpy(0, 0, side * math.radians(a)) + axle for a in angles])
            near = [(s.distance(seen).reshape(len(angles), -1) - (0.01 if i < len(moving) and s.centre[0] > ARMS_END else 0.0),
                     s.distance(points) - 1e-3 - (0.01 if i < len(moving) and s.centre[0] > ARMS_END else 0.0)) for i, s in enumerate(moving + body)]
            # What comes closer for less than 2 degrees passes between two steps, 2 mm nearer at most.
            least, most = (angles[np.argmax(hit)] - 0.5 if hit.any() else 76.0 for hit in (
                np.any([(d < np.minimum(0.04, now) - less).any(axis=1) for d, now in near], axis=0) for less in (0.0, 0.002)))
            assert least - 0.01 <= math.degrees(free) <= most + 0.01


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
    longer = RobotModel(ROBOT.body, CARRYING.arm, HeldObject(link="tip", width=0.2))
    left, right = seen_turns(fixed, longer.moving(one, 0.0, ["rechts"]), pose)
    assert left == LOOK_ROUND                       # turning left the right arm moves into the open view ahead
    assert 0 < right < math.radians(45)
    both = seen_turns(fixed, longer.moving(CARRY, 0.0, ["rechts", "links"]), pose)
    assert max(both) < math.radians(45)             # the view of one arm does not excuse the other


def test_the_result_reports_what_is_seen_and_follows_the_arms():
    f = ObstacleFilter(RobotModel(ROBOT.body, CARRYING.arm, HeldObject(link="tip", width=0.2)))
    out = f.process(np.empty((0, 3)), CARRY, 0.0, ["rechts"]).turns_seen[1]
    hanging = {name: {"shoulder": 0.0, "elbow": 0.0} for name in ROBOT.arms}
    assert out < LOOK_ROUND == min(f.process(np.empty((0, 3)), hanging, 0.0).turns_seen)


LEG = [((0.40, -0.0125, 0), (0.425, 0.0125, 0.45))]


def drive_past(boxes, memory, speed=0.0, seconds=6.0):
    """Clouds of a robot without arms that drives at this speed; (x of the robot, obstacles near its way) of each."""
    robot = VirtualRobot(RobotModel(ROBOT.body, None), boxes, Boxes(boxes), {}, x=-speed * seconds, seed=3, scanner=False)
    robot.filter = ObstacleFilter(robot.robot, FilterLimits(memory=memory))
    robot.drivetrain.linear, robot.drivetrain.target, robot.latch.output = speed, (speed, 0.0), lambda now: (speed, 0.0)
    found, last = [], None
    while robot.now < seconds:
        robot.step(speed, 0.0)
        if robot.monitor.seen and robot.monitor.seen[0] != last:
            last, points = robot.monitor.seen
            found.append((robot._where(last)[0], points[np.abs(points[:, 1]) < 0.3]))
    return found


def test_thin_leg_is_remembered_between_the_clouds():
    without = [len(points) >= 2 for _, points in drive_past(LEG, 0.0)][5:]
    kept = [len(points) >= 2 for _, points in drive_past(LEG, 1.5)][15:]
    assert np.mean(without) < 0.8 and np.mean(kept) > 0.95


def test_remembered_obstacles_stay_in_place_while_the_robot_drives():
    for x, points in drive_past(LEG, 1.5, speed=0.2)[15:]:
        assert len(points) and points[:, 0].min() + x == pytest.approx(0.40, abs=0.06)      # one cell and the noise


def remember(f, points, stamp, where, lost=False):
    return f._remember(points, np.ones(len(points)), stamp, where, lost)[0]


def test_memory_follows_a_turning_robot_and_ends():
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    remember(f, np.array([[1.0, 0.0, 0.5]]), 10.0, (0.0, 0.0, 0.0))
    turned = remember(f, np.empty((0, 3)), 10.5, (0.2, 0.0, math.pi / 2))
    assert turned == pytest.approx(np.array([[0.0, -0.8, 0.5]]))
    assert len(remember(f, np.empty((0, 3)), 12.6, (0.2, 0.0, math.pi / 2))) == 0
    remember(f, np.array([[1.0, 0.0, 0.5]]), 13.0, None)
    assert len(remember(f, np.empty((0, 3)), 5.0, None)) == 0           # the clock went back


def test_low_platform_does_not_become_the_floor():
    found = drive_past([((0.35, -1, 0), (1.4, 1, 0.04))], 1.5, speed=0.1, seconds=5.0)
    assert np.mean([len(points) > 20 for _, points in found[10:]]) > 0.95


def floor_points(tilt_deg=0.0, n=4000):
    """Floor ahead of a robot that is pitched by this angle (positive: it looks up from the floor)."""
    rng = np.random.default_rng(5)
    xy = np.column_stack([rng.uniform(0.25, 2.0, n), rng.uniform(-1.2, 1.2, n)])
    return np.column_stack([xy, math.tan(math.radians(tilt_deg)) * xy[:, 0] + rng.normal(0, 0.005, n)])


def standing_there(points, count=30, **limits):
    """What the filter still reports above the floor when it has seen these points in every cloud."""
    f = ObstacleFilter(ROBOT, FilterLimits(**limits))
    for i in range(count):
        found = f.process(np.vstack([floor_points(n=1500), points]), HANGING, 0.0, stamp=0.115 * i, where=(0.0, 0.0, 0.0)).obstacles
    return found[found[:, 2] > 0.10]


def test_a_ray_right_beside_the_robots_own_outline_does_not_count():
    """Half of its beam hits the tower, the other half the post of a door: two such points stopped the robot in a narrow door."""
    eye = Pose.mounted().to_base([0.0, 0.0, 0.0445])
    edge = np.array([0.140, 0.175, 0.85])                   # of the tower front, 9 to 14 cm behind it on a ray that passes it by 3 mm
    past = np.repeat(eye + (edge + [0.0, 0.003, 0.0] - eye) * np.array([[1.5], [1.65], [1.8]]), 2, axis=0)
    assert not len(standing_there(past)) and len(standing_there(past, beside_body=0.0))
    post = np.repeat([[0.30, 0.34, 0.60], [0.30, 0.34, 0.63], [0.30, 0.34, 0.66]], 2, axis=0)               # 17 cm further ahead
    assert len(standing_there(post))


def test_what_is_half_hidden_by_the_robot_is_not_forgotten():
    """A cell counts as seen only if all of it is. The middle of a post behind a held bottle was in view, the post itself was not."""
    f, moving = ObstacleFilter(ROBOT), ROBOT.moving(HANGING, 0.0)
    places = np.column_stack([np.linspace(-0.10, 0.60, 141), np.full(141, 0.45), np.full(141, 0.50)])       # beside the left arm
    seen, middle = f._can_see(places, moving), f._past_the_robot(places, moving)
    assert seen.any() and not seen.all() and (middle | ~seen).all() and 3 <= (middle & ~seen).sum() <= 14   # a few cm at the edge
    assert (f._can_see(places[::-1], moving) == seen[::-1]).all()                                           # asked already
    raised = ROBOT.moving({name: {"shoulder": 0.0, "elbow": 1.5} for name in ROBOT.arms}, 0.0)
    assert (f._can_see(places, raised) == ObstacleFilter(ROBOT)._can_see(places, raised)).all() and (f._can_see(places, raised) != seen).any()


def test_rays_through_a_place_are_counted_like_one_by_one():
    rng = np.random.default_rng(8)
    rays = rng.normal(size=(3000, 3))
    rays *= rng.uniform(0.2, 3.0, (3000, 1)) / np.linalg.norm(rays, axis=1)[:, None]
    places = np.vstack([rng.uniform(-0.7, 0.7, (150, 3)), 0.6 * rays[:40], rays[:40], [[0.001, 0.0, 0.0]]])     # some are met for certain
    for place, count in zip(places, _seen_through(rays, places, 0.045)):
        r = np.linalg.norm(rays, axis=1)
        along = rays @ place / r
        meets = (along > 0) & (np.linalg.norm(place - along[:, None] * rays / r[:, None], axis=1) < SEEN_THROUGH)
        further = r[meets] - along[meets]
        assert count == (further > 0.045).sum() - 3 * (np.abs(further) <= 0.045).sum()


def test_the_shapes_of_the_arms_stay_while_they_stand_still():
    f, up = ObstacleFilter(CARRYING), CARRYING.up_in_the_gripper(CARRY["links"])
    shapes = f._arms(CARRY, 0.0, {})
    assert f._arms({n: {"shoulder": 0.0005, "elbow": math.pi / 2} for n in ROBOT.arms}, 0.0005, {}) is shapes
    moved = f._arms({n: {"shoulder": 0.002, "elbow": math.pi / 2} for n in ROBOT.arms}, 0.0, {})
    assert moved is not shapes and not np.allclose(moved[-1].centre, shapes[-1].centre, atol=1e-5)
    assert len(f._arms(CARRY, 0.0, {"links": up})) == len(shapes) + 1       # something in the gripper
    assert f._arms(CARRY, 0.1, {"links": up})[0].centre[2] == pytest.approx(shapes[0].centre[2] - 0.1)      # the lift


def test_a_few_points_far_from_all_others_are_no_obstacle():
    lonely = np.array([[1.2, 0.3, 0.7]])
    assert not len(standing_there(lonely, count=4)) and len(standing_there(lonely, count=4, lonely=0))
    assert len(standing_there(lonely, count=8))             # but what is still there after a second is one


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


def test_a_cloud_without_odometry_counts_but_is_not_remembered():
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    chair, nothing = np.array([[1.0, 0.0, 0.5]]), np.empty((0, 3))
    remember(f, chair, 10.0, (0.0, 0.0, 0.0))
    assert len(remember(f, chair, 10.1, (0.0, 0.0, 0.0), lost=True)) == 2
    turned = remember(f, nothing, 10.2, (0.0, 0.0, math.pi / 2))
    assert turned == pytest.approx(np.array([[0.0, -1.0, 0.5]]))


def test_nothing_ends_up_in_the_wrong_place_while_the_odometry_is_missing():
    """The robot passes a post at 0.2 m/s, and for 1 s nobody tells the filter where it is."""
    post = [((-0.03, 0.42, 0), (0.0, 0.45, 1.2))]
    f = ObstacleFilter(ROBOT)
    for i in range(45):
        now = 0.115 * i
        x = -0.6 + 0.2 * now
        boxes = [((lo[0] - x, *lo[1:]), (hi[0] - x, *hi[1:])) for lo, hi in post]
        cloud = next(clouds(Boxes(boxes), 1, HANGING))
        found = f.process(cloud, HANGING, 0.0, stamp=now, where=None if 1.5 < now < 2.5 else (x, 0.0, 0.0)).near
        if now >= 2.5:
            lo, hi = (np.array(corner) - 0.04 * sign for corner, sign in zip(boxes[0], (1, -1)))
            for back in np.arange(0.0, 0.2 * now, 0.05):    # wherever it was when it measured that: beside the arms it remembers
                found = out_of_the_shadow(found, boxes, back=back)
            assert ((found > lo) & (found < hi)).all(), (now, found)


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


@pytest.mark.parametrize("before", [(), ("rechts",)], ids=["just gripped", "report missing for a second"])
@pytest.mark.parametrize("in_a_door", [False, True])
def test_a_gripped_object_does_not_hold_the_robot_in_a_door(before, in_a_door):
    """There every point that stands out is remembered on its own. This memory was not cleaned, and the robot stood for 60 s."""
    box, now = grasp_points(), 10.0
    bottle = box.centre + np.random.default_rng(2).uniform([-0.04, -0.04, -0.12], [0.04, 0.04, 0.16], (60, 3))
    wall, f = np.array([(2.0, y) for y in np.arange(-1.0, 1.0, 0.02)]), ObstacleFilter(CARRYING)
    for holding, count in ((before, 9), ((), 9), (("rechts",), 1)):
        for _ in range(count):
            now += 0.115
            result = f.process(np.vstack([bottle, floor_points()]), CARRY, 0.0, holding, now, (0.0, 0.0, 0.0), wall, in_a_door)
        assert (result.arms_free[0] < 0.3) == (not holding)
    assert result.arms_free == (LOOK_AHEAD, pytest.approx(LOOK_ROUND, abs=0.1), pytest.approx(LOOK_ROUND, abs=0.1))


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


def standing(boxes, noise, seconds=4.0, angles=None, seed=3):
    """The last result of the filter for a standing robot in front of these boxes."""
    robot = VirtualRobot(CARRYING if angles else RobotModel(ROBOT.body, None), boxes, Boxes(boxes), angles or {},
                         holding=("rechts",) if angles else (), noise=noise, seed=seed)
    results, process = [], robot.filter.process
    robot.filter.process = lambda *a: results.append(process(*a)) or results[-1]
    robot.wait(seconds)
    return robot, results


@pytest.mark.parametrize("noise", [0.005, 0.02])
@pytest.mark.parametrize("carpet", [0.0, 0.018])
def test_noise_makes_no_ghosts_on_the_floor_or_the_robot(noise, carpet):
    boxes = [((0.6, -2, 0), (1.4, 2, carpet))] if carpet else []
    for angles in (None, CARRY):
        robot, results = standing(boxes, noise, angles=angles)
        assert sum(len(r.obstacles) for r in results[8:]) <= 1
        # a carpet lifts the plane a little, which looks like noise
        assert 0.75 * noise < robot.filter.noise < max(1.25 * noise, 0.010)


CUBE, PLATFORM = [((0.60, -0.025, 0), (0.65, 0.025, 0.05))], [((0.60, -1, 0), (1.6, 1, 0.04))]


@pytest.mark.parametrize("boxes", [CUBE, PLATFORM])
def test_low_things_are_found_with_the_noise_unitree_allows(boxes):
    robot, results = standing(boxes, 0.02, 6.0)
    found = [(np.abs(r.obstacles[:, 0] - 0.62) < 0.09).sum() >= 2 for r in results[22:]]
    assert np.mean(found) > 0.9
    assert robot.filter.noise == pytest.approx(0.02, abs=0.004)              # the platform is not taken for noise


def test_strays_of_a_wall_do_not_come_closer_but_a_post_in_front_of_it_stays():
    rng = np.random.default_rng(1)
    wall = np.column_stack([1.02 + rng.normal(0, 0.015, 4000), rng.uniform(-0.5, 0.5, 4000), rng.uniform(0.2, 1.2, 4000)])
    post = np.column_stack([rng.uniform(0.80, 0.82, 12), np.full(12, 0.01), np.linspace(0.3, 1.1, 12)])
    points, weights = without_strays(*condense(np.vstack([wall, post]), np.ones(4012), 0.05), 0.05)
    ahead = points[points[:, 0] < 0.9]
    assert len(ahead) >= 10 and points[points[:, 0] > 0.9][:, 0].min() > 0.975


@pytest.mark.parametrize("away", [0.25, 0.6])
def test_what_the_l2_sees_right_beside_an_arm_counts(away):
    """With a margin there, posts behind the hanging arm and the edge of a board beside a raised one were missing. The bottle in the hand
    touched both while the robot turned (virtual drives, 2026-12-28)."""
    f = ObstacleFilter(ROBOT)
    arm = Shape("cylinder", np.eye(3), f.horizon.eye + [away, 0.0, 0.0], np.array([0.03, 0.4]))
    aside = math.asin(0.03 / away) + np.radians([-0.6, 0.3, 1.0])
    behind = f.horizon.eye + np.column_stack([np.cos(aside), np.sin(aside), np.zeros(3)])
    assert f._past_the_robot(behind, [arm]).tolist() == [False, True, True]


def means_of(points):
    """What the filter makes of many points of one thing: (points, weights, for how many points each counts)."""
    means, weights = halves_together(*condense(points, np.column_stack([np.ones(len(points)), np.zeros(len(points))]), 0.05), 0.05)
    means, weights = without_strays(means, weights, 0.05)
    return means, weights, 1 + weights[:, 1].astype(int)


@pytest.mark.parametrize("border", np.arange(0.0, 0.05, 0.005))
def test_a_wall_is_as_far_away_as_it_is_wherever_the_borders_of_the_cells_lie(border):
    """Right on a border the nearer half held only what was measured too near: 0.8 cm on average."""
    rng = np.random.default_rng(5)
    wall = np.column_stack([rng.uniform(0, 1, 20000), 0.40 + border + rng.normal(0, 0.01, 20000), rng.uniform(0.5, 1.0, 20000)])
    means, _, twice = means_of(wall)
    assert np.sort(means[:, 1])[1] > 0.40 + border - 0.006 and twice.sum() >= 200


def test_halves_lie_together_and_whole_surfaces_stay():
    rng = np.random.default_rng(6)
    knob = np.array([0.40, 0.35, 0.90]) + rng.uniform(-0.01, 0.01, (4000, 3))           # on the corner of eight cells
    means, weights, twice = means_of(knob)
    assert means == pytest.approx(np.array([[0.40, 0.35, 0.90]]), abs=0.001) and weights[0, 0] == 4000 and twice[0] == 2
    for edge in np.arange(0.30, 0.35, 0.004):                                           # a board that begins anywhere in a cell
        board = np.column_stack([rng.uniform(edge, edge + 0.3, 9000), rng.uniform(0, 0.3, 9000), np.full(9000, 0.72)])
        means, _, twice = means_of(board)
        assert means == pytest.approx(without_strays(*condense(board, np.ones(9000), 0.05), 0.05)[0]) and twice.max() == 1
    assert halves_together(np.empty((0, 3)), np.empty((0, 2)), 0.05)[0].shape == (0, 3)


def test_stray_points_in_front_of_an_edge_go_although_its_halves_become_one():
    """The top of a table at 75 cm lies on the border of two cells. Its halves became one below it, and nothing at the height of the stray
    points in front of its edge told that they were none (2026-12-30)."""
    rng = np.random.default_rng(9)
    top = np.column_stack([rng.uniform(0.282, 0.60, 30000), rng.uniform(-0.3, 0.3, 30000), 0.746 + rng.normal(0, 0.006, 30000)])
    stray = np.column_stack([rng.uniform(0.23, 0.249, 40), rng.uniform(-0.3, 0.3, 40), rng.uniform(0.751, 0.76, 40)])
    means, _, _ = means_of(np.vstack([top, stray]))
    assert means[:, 0].min() > 0.27 and len(means) > 60


@pytest.mark.parametrize("gap", (0.085, 0.09))
def test_sees_nothing_in_front_of_a_table_before_which_it_has_braked(gap):
    """While it drove, the points of a cloud were up to 3 cm nearer than the table. For 2.5 s they are remembered. The stop zone ends 5 cm
    ahead, and it stopped hard in 10 of 18 drives with the real monitor (2026-12-30)."""
    robot, f, stream, zone, went = Robot(), ObstacleFilter(RobotModel(ROBOT.body, None)), Stream(), zones()[0], []
    robot.scene = Boxes(table(1.2) + room(3.0, 3.0, 3.0))
    sensor, brake = SimulatedL2(robot, Pose.mounted()), 0.86

    def where(t):
        """At 0.3 m/s, and from 1.6 s on it brakes."""
        s = min(max(t - 1.6, 0.0), brake)
        return 1.2 - FRONT - gap - 0.3 * brake / 2 + 0.3 * min(t - 1.6, 0.0) + 0.3 * s - 0.3 / brake * s * s / 2, 0.0, 0.0

    for i in range(1000):
        t = 0.005 * (i + 1)
        robot.at, robot.time = (t, where(t)[0], 0.0, 0.0, 0.0, 0.0), t
        for at, datagram in sensor.advance(t):
            for cloud in stream.feed(datagram, at)[0]:
                near = f.process(Pose.mounted().to_base(cloud.points), {}, 0.0, (), cloud.stamp, where(cloud.stamp)).near
                went += [zone.holds(near[:, 0], near[:, 1]).sum()] if t > 2.5 else []
    assert len(went) > 15 and max(went) < 2


@pytest.mark.parametrize("away", (0.345, 0.35, 0.355))
def test_a_wall_beside_the_robot_is_not_taken_for_nearer(away):
    """The borders of the cells lie 35 cm from the middle, 4 cm beside the arms."""
    f, walls = ObstacleFilter(ROBOT), Boxes([((-1.0, away, 0.0), (2.0, away + 0.1, 2.0)), ((-1.0, -1.6, 0.0), (2.0, -1.5, 2.0))])
    for i, c in enumerate(clouds(walls, 30, HANGING)):
        near = f.process(c, HANGING, 0.0, (), 0.115 * i, (0.0, 0.0, 0.0)).near
        if i >= 15:
            assert np.sort(near[(np.abs(near[:, 1] - away) < 0.05) & (near[:, 2] > 0.3) & (near[:, 0] > 0.0), 1])[1] > away - 0.005


@pytest.mark.parametrize("least", (0, 5))
def test_the_quick_way_to_find_strays_is_the_same_as_going_from_cell_to_cell(least):
    """Every cell of a dense block has neighbours on both sides, and one of them alone may decide about it."""
    rng = np.random.default_rng(3)
    cells = np.unique(rng.integers(-5, 5, (600, 3)), axis=0)
    points, weights = (cells + 0.5) * 0.05, np.ceil(rng.exponential(12.0, len(cells)))
    known = {tuple(cell): weight for cell, weight in zip(cells.tolist(), weights)}

    def stays(cell, weight):
        around = {(x, y, z): known.get((cell[0] + x, cell[1] + y, cell[2] + z), 0.0) for x, y, z in product((-1, 0, 1), repeat=3)}
        beside = max(n for (x, y, z), n in around.items() if z == 0 or x == y == 0)
        return weight >= 0.2 * beside and sum(around.values()) >= least
    expected = np.array([stays(cell, weight) for cell, weight in zip(cells.tolist(), weights)])
    assert 0.1 < expected.mean() < 0.9
    assert np.array_equal(without_strays(points, weights, 0.05, least)[0], points[expected])


def test_noise_that_leaves_the_robots_outline_is_not_an_obstacle():
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    eye = f.pose.position + 0.0445 * f.pose.rotation[:, 2]
    f.noise = 0.02
    spot = np.array([0.10, 0.1755, 0.90])                               # on the side of the tower front
    noisy = eye + (spot - eye) * 1.3                                    # measured 5 cm too far
    behind = eye + (spot - eye) * 1.9                                   # 16 cm: the ray has passed the tower
    beside = np.array([[0.30, 0.215, 0.9]])                             # really beside the tower, ahead of the L2
    f.noise = 0.01
    keep = f._not_own(np.vstack([noisy[None], behind[None], beside]), ROBOT.body.boxes, 0.03)
    assert keep.tolist() == [False, True, True]


@pytest.mark.parametrize("gap", [0.035, 0.05, 0.08])
@pytest.mark.parametrize("height", [0.10, 0.30, 0.95])
def test_things_right_in_front_of_the_robot_are_not_taken_for_itself(gap, height):
    x = (0.205 if height < 0.5 else 0.23) + gap                         # the base, or the box of the L2
    _, results = standing([((x, -0.3, height - 0.05), (x + 0.02, 0.3, height + 0.05))], 0.01, 3.0)
    assert np.mean([len(r.obstacles) >= 2 for r in results[8:]]) > 0.95


def test_the_table_above_does_not_vouch_for_a_noisy_floor_point():
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    rng = np.random.default_rng(3)
    top = np.column_stack([rng.uniform(0.5, 0.9, 500), rng.uniform(-0.4, 0.4, 500), np.full(500, 0.74)])
    one, three = np.array([[0.62, 0.02, 0.045]]), np.array([[0.62, 0.02, 0.045], [0.63, 0.03, 0.05], [0.64, 0.04, 0.05]])
    for low, found in ((one, False), (three, True)):
        o = f.process(np.vstack([floor_points(n=3000) * [1, 1, 0], top, low]), {}, 0.0).obstacles
        assert (o[:, 2] < 0.3).any() == found


HANGING = {name: {"shoulder": 0.0, "elbow": 0.0} for name in ROBOT.arms}


def bottle_on_a_table():
    """Points of a bottle where the right hand grips in the pose CARRY."""
    box, rng = grasp_points(), np.random.default_rng(2)
    return box.centre + rng.uniform([-0.02, -0.04, -0.12], [0.04, 0.04, 0.16], (300, 3))


def test_what_the_arm_hides_stays_and_what_could_be_seen_goes():
    f, bottle = ObstacleFilter(CARRYING), bottle_on_a_table()
    open_place = np.array([[0.40, y, z] for y in (0.0, 0.05) for z in (0.40, 0.45, 0.50)])
    for i in range(5):                                                  # seen with hanging arms
        seen = f.process(np.vstack([bottle, open_place, floor_points()]), HANGING, 0.0, (), 0.1 * i).obstacles
    for i in range(40):                                                 # now the hand is there, nothing is seen
        later = f.process(floor_points(), CARRY, 0.0, (), 0.5 + 0.1 * i).obstacles

    def at(points, place):
        return (np.linalg.norm(points - place, axis=1) < 0.2).sum()

    assert at(seen, [0.40, 0.0, 0.45]) >= 2 and at(later, [0.40, 0.0, 0.45]) == 0
    assert at(seen, bottle.mean(axis=0)) >= 2 and at(later, bottle.mean(axis=0)) >= 2
    for i in range(3):                                                  # the arm is gone, the place is empty
        after = f.process(floor_points(), HANGING, 0.0, (), 4.6 + 0.1 * i).obstacles
    assert at(after, bottle.mean(axis=0)) == 0


@pytest.mark.parametrize("turned", (0.0, 0.7, 2.0))
def test_of_all_views_of_an_edge_its_ends_stay_and_across_it_their_mean(turned):
    """Those that lay furthest out to every side were the ones measured nearest to the robot, and a wall held it more often."""
    rng = np.random.default_rng(8)
    seen = np.column_stack([rng.uniform(-0.02, 0.02, 60), rng.normal(0.0, 0.003, 60), np.full(60, 0.9)])
    counts, middle = np.full(60, 100.0), seen[:, 1].mean()
    seen, counts = np.vstack([seen, [0.024, 0.02, 0.9]]), np.append(counts, 20.0)            # one of them is hardly more than noise
    which, found = _ends(seen @ rpy(0, 0, turned).T + [0.4, 0.3, 0.0], counts, np.zeros(61, int), 0.2)
    along, across, _ = ((found - [0.4, 0.3, 0.0]) @ rpy(0, 0, turned)).T
    assert along.min() == pytest.approx(seen[:60, 0].min(), abs=0.001) and along.max() == pytest.approx(seen[:60, 0].max(), abs=0.001)
    assert np.abs(across - middle).max() < 0.0015 and 60 not in which and len(which) <= 3


def test_of_an_edge_that_goes_on_one_view_of_every_place_is_enough():
    """Three of each made 4000 points out of 1700 in a crowded room. The filter took half as long again, and its data came too late (whole
    software, home w2_4, 2026-12-30)."""
    rng = np.random.default_rng(3)
    seen = np.column_stack([rng.uniform(0.40, 0.90, 2000), rng.normal(0.32, 0.003, 2000), np.full(2000, 0.92)])
    which, found = _ends(seen, rng.uniform(50, 100, 2000), cells(seen, 0.05)[0], 0.05)
    assert len(which) <= 10 + 2 and found[:, 0].min() < 0.402 and found[:, 0].max() > 0.898


@pytest.mark.parametrize("seed", range(3))
def test_the_corner_of_a_plate_stays_where_it_is_while_an_arm_hides_more_and_more_of_it(seed):
    """The robot stands beside a plate at the height of the L2 and turns against it. One mean of all views went away from the corner, and the
    arm came as close as 6 mm (virtual drive, 2026-12-30)."""
    rng, f, moving = np.random.default_rng(seed), ObstacleFilter(ROBOT), ROBOT.moving(HANGING, 0.0)
    eye, way = f.pose.position + SCAN_HEIGHT * f.pose.rotation[:, 2], [(0.0075 * i - 0.30, 0.0, 0.0) for i in range(56)]
    way += [(way[-1][0] + AXLE * (1 - math.cos(a)), -AXLE * math.sin(a), a) for a in 0.018 * np.arange(30)]
    for i, (x, y, yaw) in enumerate(way):
        def seen(points):
            return (points - [x, y, 0.0]) @ rpy(0, 0, yaw)
        edge = seen(np.column_stack([rng.uniform(0.30, 0.90, 500), np.full(500, -0.335), rng.uniform(0.925, 0.955, 500)]))
        ray = edge - eye
        edge += ray / np.linalg.norm(ray, axis=1)[:, None] * rng.normal(0, 0.01, 500)[:, None]
        result = f.process(np.vstack([floor_points(n=1500), edge[f._can_see(edge, moving)]]), HANGING, 0.0, (), 0.115 * i, (x, y, yaw))
        if yaw > math.radians(11):
            corner = seen(np.array([0.30, -0.335, 0.94]))
            assert (np.linalg.norm(result.near - corner, axis=1) < 0.025).sum() >= 2 and result.arms_free[1] < math.radians(30)


@pytest.mark.parametrize("moves, seconds, known", [(0.0, 200, True), (0.0, 320, False), (0.01, 50, True), (0.01, 70, False)])
def test_what_the_arm_hides_is_remembered_longer_while_the_robot_stands(moves, seconds, known):
    """It had stood in a door for more than a minute, and the table top beside its arm was forgotten. In motion wheels slip."""
    f, bottle = ObstacleFilter(CARRYING), bottle_on_a_table()
    for i in range(5):
        f.process(np.vstack([bottle, floor_points()]), HANGING, 0.0, (), 0.1 * i, (0.0, 0.0, 0.0))
    for i in range(2 * seconds):
        result = f.process(floor_points(n=500), CARRY, 0.0, (), 0.5 + 0.5 * i, (moves * (i % 2), 0.0, 0.0))
    assert (result.arms_free[0] < 0.25) == known


def test_the_position_may_come_after_the_first_clouds_and_be_missing_again():
    """At the start the L2 may be faster than the wheels. The filter ended there with an error."""
    f, bottle = ObstacleFilter(CARRYING), bottle_on_a_table()
    for i, where in enumerate([None, None, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), None, (0.01, 0.0, 0.0), (0.01, 0.0, 0.0)]):
        found = f.process(np.vstack([bottle, floor_points()]), HANGING, 0.0, (), 0.1 * i, where).obstacles
        assert len(found) >= 2


def test_forgets_what_the_arm_hides_when_the_robot_has_been_moved():
    f, bottle = ObstacleFilter(CARRYING), bottle_on_a_table()
    for i in range(5):
        f.process(np.vstack([bottle, floor_points()]), HANGING, 0.0, (), 0.1 * i)
    f.scan.update(Scanner().scan(Boxes([((-0.7, -0.1, 0), (-0.6, 0.1, 1.0))]), 0.5))
    assert f.process(floor_points(), CARRY, 0.0, (), 0.5).arms_free[0] < 0.25 and len(f.scan.places(0.5))
    f.forget()
    assert f.process(floor_points(), CARRY, 0.0, (), 0.6).arms_free[0] == LOOK_AHEAD and not len(f.scan.places(0.6))


def test_gripped_object_is_forgotten_after_a_long_approach_too():
    f, bottle = ObstacleFilter(CARRYING), bottle_on_a_table()
    for i in range(5):
        f.process(np.vstack([bottle, floor_points()]), HANGING, 0.0, (), 0.1 * i)
    for i in range(40):
        before = f.process(floor_points(), CARRY, 0.0, (), 0.5 + 0.1 * i)
    assert before.arms_free[0] < 0.25
    assert f.process(floor_points(), CARRY, 0.0, ("rechts",), 4.6).arms_free[0] == LOOK_AHEAD


HANGING = {name: {"shoulder": 0.0, "elbow": 0.0} for name in ROBOT.arms}


def in_front_of_the_door(surfaces, in_a_door=True, count=10):
    f, scene = ObstacleFilter(RobotModel(ROBOT.body, None)), Boxes(narrow_door())
    return [f.process(c, {}, 0.0, stamp=0.115 * i, where=(0.0, 0.0, 0.0), surfaces=surfaces, in_a_door=in_a_door)
            for i, c in enumerate(clouds(scene, count, HANGING))][-1]


def test_in_a_measured_door_only_what_stands_out_is_guarded_by_the_l2():
    boxes = narrow_door()
    plane = outline_at(boxes, 0.164)
    (x0, y0, z0), (x1, y1, z1) = boxes[-1]
    alone, beside = in_front_of_the_door(None), in_front_of_the_door(plane)
    assert alone.floor_seen is True and beside.floor_seen is True
    assert np.array_equal(alone.near, alone.obstacles) and np.array_equal(alone.obstacles, beside.obstacles)
    assert (np.abs(alone.obstacles[:, 1] - 0.34) < 0.02).sum() > 50                 # posts and leaf are obstacles as before
    left = out_of_the_shadow(beside.near[(np.abs(beside.near[:, 1]) < 0.60) & (beside.near[:, 0] < 1.25)], boxes)
    assert len(left) >= 2                                                           # enough for the stop zone, however few cells it fills
    assert ((left > (x0 - 0.04, y0 - 0.02, z0 - 0.04)) & (left < (x1 + 0.04, y1, z1 + 0.04))).all()          # the handle, and nothing else


@pytest.mark.parametrize("beside", [0.0, 0.01, 0.02, 0.025, 0.03, 0.04])
def test_a_handle_is_guarded_wherever_the_cells_of_the_filter_lie(beside):
    """Its tip lies 28.5 cm and more beside the robot, the arm reaches 31 cm. When the handle filled a cell from 30 to 35 cm,
    their mean lay 3 cm in front of the leaf, and the handle was taken for the leaf."""

    boxes = [((x0, y0 + beside, z0), (x1, y1 + beside, z1)) for (x0, y0, z0), (x1, y1, z1) in narrow_door(ahead=-0.35)]
    f = ObstacleFilter(RobotModel(ROBOT.body, None))
    for i, c in enumerate(clouds(Boxes(boxes), 14, HANGING)):
        found = f.process(c, {}, 0.0, stamp=0.115 * i, where=(0.0, 0.0, 0.0), surfaces=outline_at(boxes, 0.164), in_a_door=True).near
    (x0, y0, z0), (x1, y1, z1) = boxes[-1]
    near = out_of_the_shadow(found[np.hypot(found[:, 0], found[:, 1]) < 0.7], boxes)
    assert len(near) >= 2 and ((near > (x0 - 0.04, y0 - 0.02, z0 - 0.04)) & (near < (x1 + 0.04, y1, z1 + 0.04))).all()
    assert near[:, 1].min() < y0 + 0.02                                             # where it really begins, for the stop zone


def beside_a_wall(*more, count=24):
    """Every result after 1.4 s in front of a wall on the right whose surfaces the small LiDAR sees, standing, in door mode."""
    boxes = [((-0.4, -0.45, 0.0), (1.2, -0.34, 2.0)), *more]
    f, plane = ObstacleFilter(ROBOT), outline_at([*boxes, ((-0.4, 0.40, 0.0), (1.2, 0.45, 1.0))], 0.164)
    found = [f.process(c, HANGING, 0.0, (), 0.115 * i, (0.0, 0.0, 0.0), plane, True) for i, c in enumerate(clouds(Boxes(boxes), count, HANGING))]
    return found[12:]


EYE = Pose.mounted().to_base([0.0, 0.0, 0.0445])
LEAF = np.array([(x, 0.47) for x in np.arange(-0.5, 1.0, 0.02)])            # of a door, as the small LiDAR sees it


def behind_the_hand(past=0.005):
    """Points 6 cm in front of the leaf, on rays that pass so many m above the left lower arm in the pose CARRY."""
    [arm] = [s for s in ROBOT.moving(CARRY, 0.0) if s.size[-1] == 0.3 and s.kind == "cylinder" and s.centre[1] > 0]
    over = np.array([[x, arm.centre[1], arm.centre[2] + arm.size[0] + past] for x in (0.20, 0.21, 0.22)]) - EYE
    return EYE + over * ((0.41 - EYE[1]) / over[:, 1])[:, None]


def in_the_door(way, points, count=20, hands=True, narrow=True, **limits):
    """What is guarded beside the left arm in a door while the robot is at these x and sees these points (or None of them).

    narrow: door_path says that it is on the measured line.
    """
    f, found = ObstacleFilter(ROBOT, FilterLimits(**limits)), []
    for i in range(count):
        x = float(way(i))
        seen = points(i, x)
        result = f.process(np.vstack([floor_points(n=1500), *([] if seen is None else [np.repeat(seen, 2, axis=0)])]), CARRY, 0.0, (), 0.115 * i,
                           (x, 0.0, 0.0), LEAF, narrow, hands=hands)
        near = result.near
        found.append(near[(near[:, 1] > 0.30) & (near[:, 1] < 0.45) & (near[:, 2] > 0.3) & (near[:, 0] > 0.0)])
    return found


def test_a_beam_that_grazes_a_hand_and_hits_the_leaf_behind_it_does_not_hold_the_robot_in_a_door():
    """With a mug in the hand that was 5 to 8 cm in front of the leaf, where nothing is. Through a door of 68 cm the robot needed up to
    246 instead of 49 s (whole software, 2026-12-29)."""
    air = behind_the_hand()
    found = in_the_door(lambda i: 0.0, lambda i, x: air)
    assert not any(map(len, found))
    assert len(in_the_door(lambda i: 0.0, lambda i, x: air, beside_arms=0.0)[-1]) >= 2                      # as it was before
    assert len(in_the_door(lambda i: 0.0, lambda i, x: behind_the_hand(past=0.04))[-1]) >= 2                # clear of the hand it counts


@pytest.mark.parametrize("known", [True, False])
def test_outside_a_door_such_points_count_only_beside_a_hand_that_the_motion_gate_does_not_know(known):
    """In a door of 81 cm, which nobody calls narrow, they held the robot for up to a minute (whole software, 2026-12-29). Beside an arm that
    reaches further they may be the edge of a table that nobody else guards. For planning they never count: they block a way that is free."""
    def there(points):
        return ((points[:, 1] > 0.30) & (points[:, 1] < 0.45) & (points[:, 2] > 0.3)).sum() >= 2
    for past, clear in ((0.005, False), (0.04, True)):
        f, thing = ObstacleFilter(ROBOT), np.repeat(behind_the_hand(past), 2, axis=0)
        for i in range(3):
            r = f.process(np.vstack([floor_points(n=1500), thing]), CARRY, 0.0, (), 0.115 * i, (0.0, 0.0, 0.0), LEAF, hands=known)
        assert [there(part) for part in (r.near, r.obstacles, r.alone)] == [clear or not known, clear, clear]


@pytest.mark.parametrize("before, stays", [("HANGING", True), ("CARRY", False)])
def test_points_in_the_air_beside_the_own_hand_are_soon_forgotten(before, stays):
    """A beam that meets the rim of a hand with one part and what stands behind it with the other ends somewhere between them. The filter
    took three of those for something that the hand hides, and with a bottle in the hand 3 of 18 turns did not begin (virtual drives,
    2026-12-30). What a ray has seen that passes the hand stays."""
    f, thing = ObstacleFilter(ROBOT), np.repeat(behind_the_hand(), 2, axis=0)
    higher = {name: {"shoulder": now["shoulder"] + 0.1, "elbow": now["elbow"]} for name, now in CARRY.items()}
    for i in range(45):                                                 # half a second there, then the arm hides it for 4.5 s
        arms = higher if i >= 5 else HANGING if before == "HANGING" else CARRY
        near = f.process(np.vstack([floor_points(n=1500), *[thing] * (i < 5)]), arms, 0.0, (), 0.115 * i, (0.0, 0.0, 0.0)).near
        if i == 4:
            assert (np.linalg.norm(near - thing.mean(axis=0), axis=1) < 0.05).sum() >= 2
    assert ((np.linalg.norm(near - thing.mean(axis=0), axis=1) < 0.05).sum() >= 2) == stays


def test_in_a_door_the_l2_guards_everything_as_long_as_the_motion_gate_does_not_know_the_hand():
    """Nobody else would. And a hand that reaches further than the gate thinks counts like one that it does not know."""
    air = behind_the_hand()
    assert len(in_the_door(lambda i: 0.0, lambda i, x: air, hands=False)[-1])
    higher = {n: {"shoulder": 0.3, "elbow": 1.3} for n in ROBOT.arms}
    assert beyond_the_outline(ROBOT.moving(CARRY, 0.0)) and not beyond_the_outline(ROBOT.moving(CARRY, 0.0), hands=True)
    assert beyond_the_outline(ROBOT.moving(higher, 0.0), hands=True) and not beyond_the_outline(ROBOT.moving(HANGING, 0.0))
    inside = {n: Shape("box", np.eye(3), np.array([0.25, side * 0.10, 0.6]), np.full(3, 0.05)) for n, side in (("links", 1), ("rechts", -1))}
    assert all(beyond_the_outline([box], hands=True) for box in inside.values())        # in front of the base no hand is known


@pytest.mark.parametrize("narrow", [True, False])
def test_what_was_seen_before_the_hand_came_close_goes_on_counting(narrow):
    """Something 6 cm in front of the leaf: the robot drives up to it and stands there, and only rays that graze the hand still meet it."""
    thing = behind_the_hand().mean(axis=0) + np.array([[0, 0, z] for z in (-0.01, 0.0, 0.01)])
    found = in_the_door(lambda i: min(0.0, -0.60 + 0.03 * i), lambda i, x: thing - [x, 0.0, 0.0] if x < 0 or i % 2 else None, count=100,
                        narrow=narrow)
    assert all(len(near) >= 2 for near in found[25:])


@pytest.mark.parametrize("left", [[], [((-0.4, 0.33, 0.85), (1.2, 0.9, 1.3)), ((-0.4, 0.40, 0.0), (1.2, 0.9, 0.85))]], ids=["", "cabinet"])
def test_something_large_on_one_side_does_not_hide_a_handle_on_the_other(left):
    """The points of both were compared, whatever lay between them. The handle was gone, and the arm touched it (calculated
    drive, 2026-12-26)."""
    low, high = np.array((0.35, -0.34, 1.04)), np.array((0.48, -0.30, 1.055))
    for result in beside_a_wall((low, high), *left):
        assert ((result.near > low - 0.04) & (result.near < high + (0.04, 0.02, 0.04))).all(axis=1).sum() >= 2


def test_the_noise_of_a_whole_wall_does_not_add_up_to_something_that_stands_out():
    """219 points before. Around its axis the L2 measures so densely that a few remain, 4 to 8 cm in front of the wall, and one low
    down where the rays pass the edge of the base."""
    wall = ((0.60, -1.0, 0.0), (0.7, 1.0, 2.0))
    f, plane = ObstacleFilter(ROBOT), outline_at([wall], 0.164)
    found = np.vstack([f.process(c, HANGING, 0.0, (), 0.115 * i, (0.0, 0.0, 0.0), plane, True).near
                       for i, c in enumerate(clouds(Boxes([wall]), 24, HANGING))])
    found = out_of_the_shadow(found, [wall])
    assert ((np.abs(found[:, 1]) > 0.1) | (np.abs(found[:, 2] - 0.79) > 0.1)).sum() < 20


def test_a_handle_beside_an_arm_is_remembered_where_the_l2_cannot_look():
    """The robot drives up to it and stops 3 cm in front of it with one arm, for 7 s. Then it goes back, and the handle is gone."""

    def seen_from(x, handle=True):
        boxes = [((x0 - x, y0 + 0.02, z0), (x1 - x, y1 + 0.02, z1)) for (x0, y0, z0), (x1, y1, z1) in narrow_door(ahead=-0.55, handle=handle)]
        return next(clouds(Boxes(boxes), 1, HANGING)), outline_at(boxes, 0.164)

    f, handle, now = ObstacleFilter(RobotModel(ROBOT.body, None)), 0.10, 0.0
    way = [*np.arange(-0.20, 0.02, 0.05 * 0.23), *[0.02] * 30, *np.arange(0.02, -0.20, -0.05 * 0.23), *[-0.20] * 12]
    held, there = {}, seen_from(0.02)
    for i, x in enumerate(way):
        now += 0.23
        cloud, plane = there if x == 0.02 else seen_from(x, handle=i < 60)
        guarded = f.process(cloud, {}, 0.0, stamp=now, where=(x, 0.0, 0.0), surfaces=plane, in_a_door=True).near
        held[i] = int(((guarded[:, 0] > handle - x - 0.03) & (guarded[:, 0] < handle - x + 0.16) & (np.abs(guarded[:, 1] - 0.33) < 0.04)).sum())
    standing = [i for i, x in enumerate(way) if x == 0.02]
    assert all(held[i] >= 2 for i in standing)
    assert held[len(way) - 1] == 0


class Turned:
    """A door around a robot that has turned and slipped a little, without its wheels noticing."""

    def __init__(self, boxes, x, y, yaw):
        self.scene, self.at, self.turn = Boxes(boxes), np.array([x, y, 0.0]), rpy(0, 0, yaw)

    def cast(self, o, d):
        return self.scene.cast(o @ self.turn.T + self.at, d @ self.turn.T)


@pytest.mark.parametrize("turned_deg, slipped", [(6, 0.0), (-5, 0.02)])
def test_posts_leave_no_ghosts_when_the_robot_turns_in_a_door_and_nobody_notices(turned_deg, slipped):
    """On the threshold of a 68 cm door. The posts, remembered where the odometry puts them, held it for 60 s."""
    boxes, f, now = narrow_door(ahead=-0.05, handle=False), ObstacleFilter(ROBOT), 0.0
    outline, yaw = outline_at(boxes, 0.164), math.radians(turned_deg)

    def seen(x, y, yaw):
        c, s = math.cos(yaw), math.sin(yaw)
        return next(clouds(Turned(boxes, x, y, yaw), 1, HANGING)), (outline - [x, y]) @ np.array([[c, -s], [s, c]])

    for x in np.arange(-0.60, 0.0, 0.0115):
        now += 0.23
        cloud, surfaces = seen(x, 0.0, 0.0)
        f.process(cloud, HANGING, 0.0, (), now, (x, 0.0, 0.0), surfaces, True)
    cloud, surfaces = seen(AXLE * (1 - math.cos(yaw)), slipped - AXLE * math.sin(yaw), yaw)
    for _ in range(25):
        now += 0.23
        ahead, left, right = f.process(cloud, HANGING, 0.0, (), now, (0.0, 0.0, 0.0), surfaces, True).arms_free
        assert ahead == LOOK_AHEAD and min(left, right) > math.radians(70)


def test_counting_row_for_row_gives_the_same_as_all_pairs():
    rng = np.random.default_rng(6)
    found, counts = rng.uniform((-0.9, -0.9, 0.0), (0.9, 0.9, 1.35), (700, 3)), rng.integers(1, 80, 700)
    beside = (np.abs(found[:, None] - found[None]) < OUT_AROUND).all(axis=2)
    total, most = _around(found, counts, *OUT_AROUND)
    assert np.array_equal(total, beside @ counts) and np.array_equal(most, (beside * counts).max(axis=1))


def test_costmaps_get_only_what_stands_out_and_the_stop_zones_everything_until_the_door_is_measured():
    boxes = narrow_door()
    before = in_front_of_the_door(outline_at(boxes, 0.164), in_a_door=False)
    assert np.array_equal(before.near, before.obstacles)
    beside = out_of_the_shadow(before.alone[(np.abs(before.alone[:, 1]) < 0.60) & (before.alone[:, 0] < 1.25)], boxes)
    assert 1 <= len(beside) < 10 and (np.abs(beside[:, 2] - 1.05) < 0.06).all()     # the handle
    assert np.array_equal(in_front_of_the_door(None).alone, before.obstacles)       # without the small LiDAR all of it


def test_way_back_ends_where_the_base_would_touch():
    """Its rear corners are round. A chair leg beside one of them, 5 mm ahead of the rear edge, counted as free, and the base
    touched it after 4 to 58 mm."""
    base = rounded(np.array((REAR, -0.25, 0.0)), np.array((0.20, 0.25, 0.30)), 0.10)
    for y in (0.0, 0.14, 0.17, 0.20, 0.22, 0.24, 0.249, -0.22, -0.245):
        touches = min(s.cast(np.array([(-0.5, y, 0.16)]), np.array([(1.0, 0.0, 0.0)]))[0] for s in base) - 0.5
        for way in (0.004, 0.05, 0.30):
            found = back_free(np.array([(touches - way, y, 0.16)] * 2))
            assert found == pytest.approx(way, abs=0.001)
    assert back_free(np.array([(-0.10, 0.26, 0.16)] * 2)) == LOOK_AHEAD         # beside the base, not behind it
    assert back_free(np.array([(-0.15, 0.27, 0.16)] * 2)) < 0.05                # 2 cm beside a corner


def test_behind_a_thing_nothing_is_free_for_a_hand():
    """Of a post ahead the L2 sees the front. Hands ahead of the hanging arms do not come behind it, whatever it is like there."""
    eye, front = np.array([0.2, 0.0, 0.96]), np.array([[0.32, y, z] for y in np.arange(-0.075, 0.08, 0.05) for z in np.arange(0.5, 1.1, 0.05)])
    carrying = CARRYING.moving(CARRY, 0.0, ("rechts",))
    left, right = turns_behind(front, carrying, eye)
    assert max(left, right) < math.radians(20) and turns_behind(front * [1, -1, 1], carrying, eye) == pytest.approx((left, right), abs=0.08)
    for places, arms in ((front, ROBOT.moving(HANGING, 0.0)), (front + [0.6, 0, 0], carrying), (front[:1], carrying), (front[:0], carrying)):
        assert turns_behind(places, arms, eye) == (LOOK_ROUND, LOOK_ROUND)


@pytest.mark.parametrize("turned", [0.0, 0.5, -1.2])
def test_knows_how_far_the_surface_in_a_cell_goes_on(turned):
    """The end of an edge to 1 cm, and a wall no nearer than it is, also after the robot has turned and with a surface measured in two halves."""
    rng, eye = np.random.default_rng(3), np.array([0.2, 0.0, 0.96])

    def cell(x, y, more):
        points = np.column_stack([rng.uniform(*x, 400), rng.uniform(*y, 400), rng.uniform(0.95, 0.98, 400)]) + more
        way = points - eye
        way /= np.linalg.norm(way, axis=1)[:, None]
        points += way * rng.normal(0, 0.01, 400)[:, None]               # as the L2 measures it
        columns = np.column_stack([np.ones((400, 3)), _apart(np.full(400, -0.01 ** 2), way), np.zeros(400)])
        point, weights = halves_together(*condense(points, columns, 0.05), 0.05)
        assert len(point) == 1
        spots = (point[:, None, :2] + surfaces_of(_scatter(_spread_turned(weights, turned), 0.01)) @ rpy(0, 0, turned)[:2, :2])[0]
        return spots.min(axis=0), spots.max(axis=0)

    low, high = cell((0.12, 0.15), (0.31, 0.35), 0.0)                   # the corner of a board
    assert low == pytest.approx([0.12, 0.31], abs=0.0105) and high == pytest.approx([0.15, 0.35], abs=0.0105)
    for more in (0.0, [0.0, 0.025, 0.0]):                               # a wall, in one cell and on the border of two
        low, high = cell((0.10, 0.15), (0.325, 0.325), more)
        assert high[1] - low[1] < 0.012 and high[0] - low[0] == pytest.approx(0.05, abs=0.005)


@pytest.mark.parametrize("away, towards_it", [(0.025, 0.5), (0.035, 0.5), (0.045, 5.0), (0.05, 8.5), (0.06, 76.0)])
def test_turns_away_from_what_is_nearer_than_4_cm_already(away, towards_it):
    """Beside a wall. Turned to the left the arm at the left leaves it, turned to the right its rear corner comes nearer."""
    arms, wall = ROBOT.moving(HANGING, 0.0), np.array([[x, 0.0, z] for x in np.arange(-0.6, 0.8, 0.05) for z in (0.5, 0.8, 1.1)])
    outer = max(s.centre[1] + (s.size[1] / 2 if s.kind == "box" else s.size[0]) for s in arms)
    wall[:, 1] = outer + away
    _, left, right = arms_free(wall, arms, ROBOT.outline())
    assert left == LOOK_ROUND and math.degrees(right) == pytest.approx(towards_it, abs=0.6)


def test_the_free_way_back_on_a_curve_is_the_one_that_the_robot_rolls():
    """Moved bit by bit with drive._rolled against a post at arm height: the arms with 3 cm on each side, and the base."""
    rng, found = np.random.default_rng(4), 0
    for _ in range(60):
        post, bend = np.array([rng.uniform(-0.35, -0.08), rng.choice([-1, 1]) * rng.uniform(0.29, 0.42)]), rng.uniform(-4, 4)
        where, way = (0.0, 0.0, 0.0), 0.0
        while way < 0.35:
            x, y = (post - where[:2]) @ rpy(0, 0, where[2])[:2, :2]
            if _rear_edge(abs(y)) < x < 0.06 and abs(y) < 0.34:
                break
            where, way = _rolled(where, -0.001, 0.001 * bend), way + 0.001
        else:
            continue
        found += 1
        assert back_free(np.array([[*post, 0.9]] * 2), bend) == pytest.approx(way, abs=0.012), (post, bend)
    assert found > 20
    assert back_free(np.array([[-0.10, 0.33, 0.9]] * 2), 100.0) == back_free(np.array([[-0.10, 0.33, 0.9]] * 2), 4.0)


def test_says_what_may_go_out_of_sight():
    """Only what the small LiDAR does not see: not posts and leaf, whether or not door_path has measured the door, but the edge
    of a table right in front of a hanging arm."""
    def seen(boxes, angles=HANGING, surfaces=True, count=24, **more):
        f, plane = ObstacleFilter(ROBOT), outline_at(boxes, 0.164) if surfaces else None
        return [f.process(c, angles, 0.0, (), 0.115 * i, (0.0, 0.0, 0.0), plane, **more)
                for i, c in enumerate(clouds(Boxes(boxes), count, angles))][-1]

    door = narrow_door(ahead=0.05, handle=False)
    for in_a_door in (True, False):
        result = seen(door, in_a_door=in_a_door)
        ahead, left, right, body = result.may_vanish
        assert ahead == LOOK_AHEAD and min(left, right) > math.radians(70) and body > 0.3
        assert (min(result.arms_free[1:]) < math.radians(25)) == (not in_a_door)
    assert min(seen(door, surfaces=False).may_vanish[1:3]) < math.radians(25)               # nobody else sees the posts
    edge = [((0.10, -0.6, 0.72), (0.9, -0.24, 0.75)), ((0.8, -0.5, 0.0), (0.85, -0.45, 0.72))]     # over the base, before the right arm
    result = seen(edge)
    assert result.arms_free[0] < 0.08 and result.may_vanish[0] < 0.08
    lower_arms_level = {name: {"shoulder": 0.0, "elbow": math.pi / 2} for name in ROBOT.arms}
    wall = [((0.60, -1.0, 0.0), (0.7, 1.0, 2.0))]                           # the motion gate does not know that they reach so far
    result = seen(wall, lower_arms_level)
    assert result.may_vanish[0] == result.arms_free[0] < 0.4 and seen(wall).may_vanish[0] > 0.45


def test_for_a_moment_nobody_may_know_what_goes_out_of_sight():
    f, boxes = ObstacleFilter(ROBOT), narrow_door(ahead=0.05, handle=False)
    plane, told = outline_at(boxes, 0.164), []
    for i, cloud in enumerate(clouds(Boxes(boxes), 24, HANGING)):
        there = i < 9                                                       # then position and scan are missing
        told.append(f.process(cloud, HANGING, 0.0, (), 0.115 * i, (0.0, 0.0, 0.0) if there else None, plane if there else None).may_vanish)
    known = [not math.isnan(ahead) for ahead, *_ in told]
    assert all(known[:9]) and not any(known[9:16]) and all(known[18:])
    assert min(told[8][1:3]) > math.radians(70) and min(told[-1][1:3]) < math.radians(25)    # after a second it counts all


def test_standing_out_needs_something_to_stand_out_from():
    points = np.array([(0.0, 0.0, 1.0), (0.0, 0.02, 1.0), (0.0, 0.05, 1.0)])
    assert standing_out(points, np.empty((0, 2))).all()
    assert standing_out(points, np.array([(0.0, 0.0)])).tolist() == [False, False, True]
    assert standing_out(np.empty((0, 3)), np.array([(0.0, 0.0)])).shape == (0,)
