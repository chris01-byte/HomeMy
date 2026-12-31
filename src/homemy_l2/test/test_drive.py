import math

import numpy as np
import pytest
from conftest import ARM_URDF, BODY_MODEL

from homemy_l2.drive import Drivetrain, Monitor, VirtualRobot, _rolled, bottle, start_gap, surface
from homemy_l2.frames import rpy
from homemy_l2.robot_model import ArmModel, HeldObject, RobotModel, load_body
from homemy_l2.scene import Boxes, narrow_door, table
from homemy_l2.shapes import Shape, Solids
from homemy_l2.sim import Faults
from homemy_l2.zones import AXLE, FRONT

BODY = load_body(BODY_MODEL)
BARE = RobotModel(BODY, None)
ARMED = RobotModel(BODY, ArmModel(ARM_URDF), HeldObject(link="tip"))
FORWARD = {name: {"shoulder": 0.0, "elbow": math.pi / 2} for name in ARMED.arms}
POST = [((0.0, -0.2725, 0), (0.025, -0.2475, 1.1))]


def without_arms(boxes, speed, **more):
    return VirtualRobot(BARE, boxes, Boxes(boxes), {}, x=-FRONT - start_gap(speed), **more)


def with_bottle(boxes, x, **more):
    return VirtualRobot(ARMED, boxes, Boxes(boxes), FORWARD, x=x, holding=("rechts",), **more)


def test_drivetrain_waits_and_brakes():
    d = Drivetrain(delay=0.1, braking=0.5, acceleration=1.0)
    d.command(0.3, 0.0, 0.0)
    speeds = [d.step(0.01 * i, 0.01)[0] for i in range(1, 61)]
    assert speeds[8] == 0 and speeds[-1] == pytest.approx(0.3)
    d.command(0.0, 0.0, 0.6)
    way = sum(d.step(0.6 + 0.01 * i, 0.01)[0] * 0.01 for i in range(1, 100))
    assert way == pytest.approx(0.3 * 0.1 + 0.3 ** 2 / 2 / 0.5, abs=0.005) and d.linear == 0


def test_gap_is_the_real_distance():
    wall = [((0.0, -1, 0), (0.1, 1, 2))]
    robot = without_arms(wall, 0.3)
    robot.x = -0.505
    assert robot.gap() == pytest.approx(0.30, abs=0.002)
    robot = with_bottle(wall, -0.5)
    assert robot.gap() == pytest.approx(0.5 - 0.3 - 0.042, abs=0.002)       # the bottle at the test arm's tip


def test_distance_agrees_with_inside():
    rng = np.random.default_rng(1)
    points = rng.uniform(-1, 1, (3000, 3))
    for shape in (Shape("box", np.eye(3), np.zeros(3), np.array([0.6, 0.8, 1.0])), bottle(0.3, 0.8, 0.4)):
        d = shape.distance(points)
        assert ((d <= 0) == shape.inside(points)).all()
    assert Shape("box", np.eye(3), np.zeros(3), np.ones(3)).distance(np.array([[0.8, 0.9, 0.0]])) == pytest.approx(0.5)


def test_many_shapes_at_once_are_hit_like_one_by_one():
    rng = np.random.default_rng(2)
    shapes = ARMED.fixed() + ARMED.moving(FORWARD, 0.0)
    o, d = rng.uniform(-1, 1, (500, 3)), rng.normal(size=(500, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    assert Solids(shapes).cast(o, d) == pytest.approx(np.min([s.cast(o, d) for s in shapes], axis=0))
    for margin in (0.0, 0.05):
        assert (Solids(shapes).holds(o, margin) == np.any([s.inside(o, margin) for s in shapes], axis=0)).all()


def test_surface_covers_the_box():
    points = surface([((0, 0, 0), (0.1, 0.2, 0.02))], 0.01)
    assert points.min(axis=0) == pytest.approx([0, 0, 0]) and points.max(axis=0) == pytest.approx([0.1, 0.2, 0.02])


def test_monitor_needs_two_points():
    at = [0.35, 0.0, 0.5]
    assert Monitor().stops(0.3, 0.0, np.array([at])) is None
    assert Monitor().stops(0.3, 0.0, np.array([at, at])) == "normal"
    assert Monitor().stops(0.1, 0.0, np.array([at, at])) is None


@pytest.mark.parametrize("speed", [0.05, 0.3, 0.5])
def test_stops_in_front_of_a_table(speed):
    outcome = without_arms(table(0.0), speed, governor=False).drive(speed)
    assert outcome.stopped and outcome.gap > 0.03
    assert outcome.fastest == pytest.approx(speed, abs=0.01)


def test_bottle_in_the_hand_does_not_touch():
    outcome = with_bottle(POST, -FRONT - 0.65, governor=False).drive(0.3)
    assert outcome.stopped and outcome.gap > 0.05
    assert "gripper" in outcome.reason


def test_bottle_does_not_touch_while_turning():
    a = math.radians(-100)
    post = [((0.4 * math.cos(a), 0.4 * math.sin(a), 0), (0.4 * math.cos(a) + 0.025, 0.4 * math.sin(a) + 0.025, 1.1))]
    outcome = with_bottle(post, 0.0, governor=False).drive(0.0, -0.8, limit=4.0)
    assert outcome.stopped and outcome.gap > 0.02


@pytest.mark.parametrize("elbow", [0.9, 1.4, 1.8])
@pytest.mark.parametrize("side", [1, -1])
def test_turns_to_both_sides_with_raised_arms_where_nothing_stands(elbow, side):
    """With a margin beside the arms the L2 seemed to see nothing of their way, and the governor let the robot turn to one side only. No
    test noticed, for it touched nothing (random drives with the real arm, 2026-12-28)."""
    raised = {name: {"shoulder": 0.0, "elbow": elbow} for name in ARMED.arms}
    robot = VirtualRobot(ARMED, [], Boxes([]), raised, x=0.0, holding=("rechts",))
    assert side * robot.drive(0.0, side * 0.4, limit=6.0).turned > 1.5


@pytest.mark.parametrize("edges", [0.0, 0.5])
def test_weak_brakes_and_a_hidden_obstacle(edges):
    """The bottle ends so close to the post that the filter hides it. The robot goes back and sees it again. With points in the air it
    goes back further, tries once more, comes as close, and calls for a person: with such brakes and no governor that is right."""
    robot = with_bottle(POST, -FRONT - 0.45, governor=False, drivetrain=Drivetrain(braking=0.095), edges=edges)
    closest = robot.drive(0.15).gap
    assert 0 < closest < 0.05
    for _ in range(round(6.0 / 0.005)):
        robot.step(0.15, 0.0)
        assert robot.gap(coarse=True) > 0
    assert robot.gap() > (0.02 if edges else 0.06) and (edges or not robot.latch.needs_person)


@pytest.mark.parametrize("beside, turned", [(0.42, 1.2), (0.36, 0.0)])
def test_the_rear_does_not_touch_a_wall_while_the_robot_turns_away(beside, turned):
    """It turns left around its wheel axle, and the rear swings to the right, towards the wall."""
    wall = [((-3, -beside - 0.1, 0), (3, -beside, 1.1))]
    robot = VirtualRobot(BARE, wall, Boxes(wall), {}, x=0.0, governor=False)
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    for _ in range(round(6.0 / 0.05)):
        for _ in range(10):
            robot.step(0.0, 0.3)
        assert robot.gap(coarse=True) > 0.01
    assert robot.yaw >= turned


def test_the_robot_turns_around_its_wheel_axle():
    robot = VirtualRobot(BARE, [], Boxes([]), {}, x=0.0)
    robot.drivetrain.step = lambda now, dt: (0.0, 1.0)
    for _ in range(round(math.pi / 0.005)):
        robot.step(0.0, 0.0)
    assert (robot.x, robot.y) == pytest.approx((2 * AXLE, 0.0), abs=0.001)


def test_goes_back_the_way_it_came_although_the_drive_lags():
    robot = VirtualRobot(BARE, [], Boxes([]), {}, x=0.0)
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    for _ in range(200):
        robot.step(0.0, 0.6)
    robot.latch.close("test", robot.now)
    robot.latch.hidden = True
    furthest = 0.0
    while robot.latch.hidden or robot.drivetrain.turning:
        robot.step(0.0, 0.6)
        furthest = max(furthest, robot.yaw)
    known = sum(turning * seconds for _, turning, seconds in robot.latch.way)
    assert furthest - robot.yaw == pytest.approx(math.radians(15), abs=math.radians(2))
    assert robot.yaw == pytest.approx(known, abs=math.radians(2))


@pytest.mark.parametrize("mute", [{}, {"odometry": ((10.0, 11.5),)}])
def test_passes_a_narrow_door_on_the_measured_line(mute):
    """68 cm, 3 cm beside the arms. A gap of 1.5 s in the odometry left a ghost of the post beside an arm for 60 s."""
    door = narrow_door(ahead=0.0, handle=False)
    robot = VirtualRobot(BARE, door, Boxes(door), {}, x=-0.7, door=(-1.2, 1.0), mute=mute)
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    start = robot.now
    while robot.x < 0.45 and robot.now - start < 25:
        for _ in range(10):
            robot.step(0.05, 0.0)
        assert not robot.latch.closed and robot.gap(coarse=True) > 0.015
    assert robot.x >= 0.45


def test_gaps_in_the_word_of_door_path_do_not_send_it_back():
    """0.4 s without it, the posts right beside the arms. They were there for the latch and then gone again: it went 8 to 12 cm
    back each time and did not get through the door (GitHub, 2026-12-26)."""
    door, hanging = narrow_door(ahead=0.0, handle=False), {name: {"shoulder": 0.0, "elbow": 0.0} for name in ARMED.arms}
    robot = VirtualRobot(ARMED, door, Boxes(door), hanging, x=-0.12, door=(-1.2, 1.0), mute={"door": [(2.5, 2.9)]})
    robot.y = 0.012
    robot.believed = robot.x, robot.y, robot.yaw
    robot.track = [(0.0, *robot.believed)]
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    furthest, stopped = robot.x, False
    while robot.now < 7.0:
        robot.step(0.05, 0.03 * math.sin(3 * robot.now))
        furthest, stopped = max(furthest, robot.x), stopped or robot.latch.closed
        assert robot.x > furthest - 0.005
    assert stopped and robot.x > 0.0 and robot.gap() > 0.015        # it stops for them, and goes on after 2.5 s


def test_can_go_back_after_standing_in_a_narrow_door():
    """A strut hides a part of the post from the small LiDAR. After 3 s of standing it seemed to be something else, right
    behind an arm, and the robot could not go back (simulation, 2026-12-24)."""
    door = narrow_door(ahead=0.0, handle=False)
    robot = VirtualRobot(BARE, door, Boxes(door), {}, x=-0.3, door=(-1.2, 1.0))
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    while robot.x < 0.285:
        robot.step(0.05, 0.0)
    for _ in range(6):
        robot.wait(1.0)
        assert robot.latch.back > 0.5
    stood = robot.x
    for _ in range(1200):
        robot.step(-0.05, 0.0)
    assert stood - robot.x == pytest.approx(0.29, abs=0.02) and robot.gap() > 0.015


@pytest.mark.parametrize("side, begin, end, speed", [(1, -0.1, 0.4, 0.1), (-1, -0.05, 0.02, 0.05)])
def test_does_not_turn_an_arm_against_a_board_that_it_has_driven_past(side, begin, end, speed):
    """Beside the arm the L2 sees nothing. While the robot drove past slowly, it forgot the hidden part of the edge bit by bit, turned,
    and the arm passed the edge by 8 mm. In a home from others an arm touched a clothes horse like that (whole software, 2026-12-29)."""
    y = sorted((side * 0.335, side * 0.9))                              # 3.5 cm beside the arm, whose rear swings out by 2.7 cm
    board = [((begin, y[0], 1.01), (end, y[1], 1.04))]
    robot = VirtualRobot(ARMED, board, Boxes(board), {name: {"shoulder": 0.0, "elbow": 0.0} for name in ARMED.arms}, x=-1.0)
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    while robot.x < 0.0 and robot.now < 30:
        robot.step(speed, 0.0)
    assert robot.x >= 0.0                                               # it may drive past
    assert robot.drive(0.0, -side * 0.2, limit=4.0, insist=4.0).gap > 0.03
    for _ in range(400):
        robot.step(speed, 0.0)
    assert robot.x > 0.05 and not robot.latch.needs_person              # and on


@pytest.mark.parametrize("side", [1, -1])
def test_no_raised_arm_swings_against_the_side_of_a_thing_that_it_has_seen_only_from_the_front(side):
    """A thick post right ahead, between both arms. One of them touched its side in 2 of 320 random drives (2026-12-30)."""
    robot = with_bottle([((0.31, -0.08, 0.0), (0.47, 0.08, 1.2))], x=0.0)
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    for _ in range(100):
        for _ in range(10):
            robot.step(0.0, side * 0.4)
        assert robot.gap(coarse=True) > 0.04


@pytest.mark.parametrize("beside", [[((-2.0, 0.36, 0.0), (2.0, 0.46, 1.4))], [((0.10, 0.34, 1.01), (0.7, 0.9, 1.04))],
                                    [((0.13, 0.345, 1.04), (0.26, 0.40, 1.06)), ((-0.6, 0.40, 0.0), (0.3, 0.44, 1.6))]],
                         ids=["a wall", "the corner of a board", "the end of a handle"])
def test_turns_on_slowly_until_4_cm_are_left(beside):
    """The owner's limit (2026-12-30). An arm came as close as 2.5 cm to such an end, for the filter took the mean of the last 5 cm for it. And
    beside a wall it did not turn at all as long as 17 degrees were not free."""
    robot = VirtualRobot(ARMED, beside, Boxes(beside), {name: {"shoulder": 0.0, "elbow": 0.0} for name in ARMED.arms}, x=-0.45)
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    while robot.x < 0.0 and robot.now < 9:
        robot.step(0.12, 0.0)
    robot.wait(0.5)
    possible = next(a for a in range(90) if robot.gap(_rolled((robot.x, robot.y, robot.yaw), 0.0, -math.radians(a + 1))) < 0.04)
    for _ in range(1200):
        robot.step(0.0, -0.4)
    assert robot.gap() >= 0.039 and possible - 5 <= -math.degrees(robot.yaw) <= possible + 1
    for _ in range(600):
        robot.step(0.0, 0.4)
    assert robot.yaw > math.radians(20) and not robot.latch.needs_person         # and away from there


def test_a_door_handle_shows_up_before_the_robot_is_at_the_door():
    """Half a metre away the averages of handle and leaf stood out in every other cloud only, and door_path learned of the
    handle when it was right beside the arm (simulation, 2026-12-24). The place is the one of that drive."""
    leaf, handle = ((-0.055, -0.3975, 0.01), (0.68, -0.3575, 1.99)), ((0.0, -0.3575, 1.04), (0.13, -0.3025, 1.06))
    door = [leaf, ((0.68, -1.5, 0), (0.78, -0.3275, 2.5)), ((0.68, 0.3225, 0), (0.78, 1.5, 2.5)), handle]
    robot = VirtualRobot(BARE, door, Boxes(door), {}, x=-0.567)
    robot.y, robot.yaw = -0.07, math.radians(-11)
    robot.believed = robot.x, robot.y, robot.yaw
    robot.track = [(0.0, *robot.believed)]
    process, seen = robot.filter.process, []

    def watched(*args):
        result = process(*args)
        world = result.alone @ rpy(0, 0, robot.yaw).T + [robot.x, robot.y, 0]
        seen.append(((world > np.array(handle[0]) - 0.03) & (world < np.array(handle[1]) + 0.03)).all(axis=1).sum())
        return result
    robot.filter.process = watched
    robot.wait(7.0)
    settled = seen[25:]                                 # the last 2.5 s count together
    assert len(settled) > 20 and np.mean(np.array(settled) >= 2) > 0.9


def test_does_not_go_on_against_a_handle_that_an_arm_just_grazes():
    """An arm would touch its end by 8 mm, and the robot comes at a slant. The mean of what the L2 saw of the handle lay just
    outside the zone: the robot went on after 2.5 s and touched it (simulation, 2026-12-24)."""
    half, end = 0.3575, 0.68                            # the leaf ends 5.5 cm before the handle, the wall is behind them
    door = [((end, half + 0.03, 0), (end + 0.1, 1.5, 2.5)), ((end, -1.5, 0), (end + 0.1, half - 0.68, 2.5)),
            ((-0.055, half, 0.01), (end, half + 0.04, 1.99)), ((0.0, half - 0.055, 1.04), (0.13, half, 1.06))]
    robot = VirtualRobot(BARE, door, Boxes(door), {}, x=-0.3, door=(-9.0, 9.0))
    robot.y, robot.yaw = -0.0126, math.radians(3)
    robot.believed = robot.x, robot.y, robot.yaw
    robot.track = [(0.0, *robot.believed)]
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    for _ in range(3000):
        robot.step(0.05, 0.0)
    assert robot.latch.closed and -0.055 - robot.x > 0.025, "to the front edge of the hanging arm"


def go_on(robot, speed, seconds, change=()):
    """x of the robot every 0.05 s while the command goes on; change: {time: function} for the surroundings."""
    start, places, change = robot.now, [], dict(change)
    while robot.now - start < seconds:
        for at in [at for at in change if robot.now - start >= at]:
            change.pop(at)()
        for _ in range(10):
            robot.step(speed, 0.0)
        assert robot.gap(coarse=True) > 0
        places.append(robot.x)
    return places


def released(**more):
    robot = VirtualRobot(BARE, [], Boxes([]), {}, x=-1.5, **more)
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    return robot


def test_somebody_walks_past_and_the_robot_goes_on():
    robot, person = released(), [((-0.65, -0.2, 0), (-0.35, 0.2, 1.7))]
    x = go_on(robot, 0.3, 11.0, {1.0: lambda: robot.place(person, Boxes(person)), 4.0: lambda: robot.place([], Boxes([]))})
    assert x[75] < -0.85 - 0.05                              # held its distance after 3.75 s
    assert x[-1] > 0.0 and not robot.latch.closed           # goes on by itself, without a hard stop
    assert x[150] > x[79]                                   # at the latest 3.5 s after the way got clear


@pytest.mark.parametrize("trouble", [
    dict(mute={"clouds": ((2.0, 4.0),)}), dict(mute={"monitor": ((2.0, 4.0),)}),
    dict(faults=Faults(unplugged=((2.0, 4.0),))), dict(faults=Faults(no_points=((2.0, 6.0),)))])
def test_heals_after_a_fault_without_anybody(trouble):
    robot = released(**trouble)
    x = go_on(robot, 0.2, 11.5)
    assert max(np.diff(x[40:58])) < 1e-9                     # stands during the fault
    assert x[-1] > x[60] + 0.2 and not robot.latch.closed
