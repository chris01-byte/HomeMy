"""The scan of the STL-27L in the base: what it sees, what it remembers in its blind sectors."""

import math

import numpy as np
import pytest
from conftest import ARM_URDF, BODY_MODEL

from homemy_l2.drive import SCANNER, Scanner, VirtualRobot
from homemy_l2.frames import rpy
from homemy_l2.obstacles import LOOK_AHEAD, ObstacleFilter, back_free
from homemy_l2.robot_model import ArmModel, HeldObject, RobotModel, load_body
from homemy_l2.scan import PlaneMemory, Scan
from homemy_l2.scene import Boxes, narrow_door, outline_at, room
from homemy_l2.zones import MIN_POINTS, REAR

ROBOT = RobotModel(load_body(BODY_MODEL), ArmModel(ARM_URDF), HeldObject(link="tip"))
BARE = RobotModel(ROBOT.body, None)
HANGING = {name: {"shoulder": 0.0, "elbow": 0.0} for name in ROBOT.arms}


def leg(x, y, size=0.03, height=1.0):
    return (x - size / 2, y - size / 2, 0), (x + size / 2, y + size / 2, height)


def look(view, boxes, stamp, where=None, scanner=Scanner(noise=0.005)):
    view.update(scanner.scan(Boxes(boxes), stamp), where)
    return view.obstacles(stamp, where)


def at(points, x, y, near=0.06):
    return int((np.hypot(points[:, 0] - x, points[:, 1] - y) < near).sum())


@pytest.fixture
def view():
    return ObstacleFilter(BARE).scan


@pytest.mark.parametrize("x, y", [(-0.6, 0.0), (-0.4, 0.2), (0.6, 0.3), (0.0, -0.5)])
def test_sees_a_chair_leg_all_around(view, x, y):
    points = look(view, [leg(x, y)], 0.0)
    assert at(points, x, y) >= MIN_POINTS and at(points, x, y) == len(points)


def behind_the_strut():
    """A place beside the rear corner that the left strut hides, 132 degrees to the left of the scanner."""
    a = math.radians(132.4)
    return SCANNER[0] + 0.52 * math.cos(a), 0.52 * math.sin(a)


def test_remembers_what_enters_a_blind_sector(view):
    x, y = behind_the_strut()
    assert not len(look(view, [leg(x, y)], 0.0))                        # never seen: it cannot know
    for i in range(1, 21):                                              # the robot drives past it, 2 cm a scan
        ahead = 0.4 - 0.02 * i
        points = look(view, [leg(x + ahead, y)], 0.1 * i, (-ahead, 0.0, 0.0))
    assert at(points, x, y) >= MIN_POINTS
    assert at(look(view, [leg(x, y)], 50.0, (0.0, 0.0, 0.0)), x, y) >= MIN_POINTS       # still there after 48 s
    assert not at(look(view, [leg(x, y)], 63.0, (0.0, 0.0, 0.0)), x, y)


def test_wheels_that_slip_do_not_put_a_chair_leg_into_the_robot(view):
    """The leg stood in a blind sector, 4 cm beside the base, and was taken away. By the odometry it then lay inside the base,
    where no ray can clear it: the robot could not turn for 60 s."""
    x, y = -0.14, 0.29
    for i in range(1, 21):
        ahead = 0.3 - 0.015 * i
        look(view, [leg(x + ahead, y)], 0.1 * i, (-ahead, 0.0, 0.0))
    assert len(view.points)
    for i in range(1, 60):
        slipped = min(1.0, i / 20)
        look(view, [], 2.0 + 0.1 * i, (-0.05 * slipped, 0.07 * slipped, math.radians(5) * slipped))
        assert not any(shape.inside(view.points).any() for shape in view.body)
    assert not len(view.points)


def test_forgets_what_has_left_once_it_sees_the_place(view):
    assert len(look(view, [leg(-0.6, 0.0)], 0.0))
    assert not len(look(view, [], 0.1))


def test_a_hidden_place_behind_another_obstacle_stays(view):
    both = [leg(-0.9, 0.0), leg(-0.5, 0.0, 0.10)]
    look(view, both[:1], 0.0)
    assert at(look(view, both, 0.1), -0.9, 0.0) >= MIN_POINTS


def test_moves_with_the_robot(view):
    look(view, [leg(-0.6, 0.1)], 0.0, (1.0, 2.0, 0.0))
    points = view.obstacles(0.2, (1.0, 2.0, math.pi / 2))               # turned to the left
    assert at(points, 0.1, 0.6) == len(points) > 0


def test_an_old_scan_does_not_count(view):
    look(view, [leg(-0.6, 0.0)], 0.0)
    assert view.fresh(0.4) and not view.fresh(0.6) and not len(view.obstacles(0.6))


def test_rays_that_end_inside_the_robot_are_reported_not_used(view):
    ranges = np.full(720, np.inf)
    ranges[90:130] = 0.25                                               # a strut beside a wrong mask
    view.update(Scan(0.0, ranges, -math.pi, 2 * math.pi / 720, SCANNER))
    assert view.inside == 40 and not len(view.obstacles(0.0))


def test_one_ray_alone_is_only_one_point(view):
    ranges = np.full(2160, np.inf)
    ranges[5] = 0.8
    view.update(Scan(0.0, ranges, -math.pi, 2 * math.pi / 2160, SCANNER))
    assert len(view.obstacles(0.0)) == 1


def test_noise_of_a_wall_beside_it_does_not_reach_the_robot(view):
    wall = [((-3, -0.46, 0), (3, -0.36, 2.0))]
    nearest = [np.sort(look(view, wall, 0.1 * i, scanner=Scanner(noise=0.01, seed=i))[:, 1])[-MIN_POINTS] for i in range(50)]
    assert max(nearest) < -0.33 and np.median(nearest) > -0.36


def test_turned_and_displaced_scanner(view):
    ranges = np.full(2160, np.inf)
    ranges[1078:1083] = 1.0                                             # straight ahead of a scanner that looks to the left
    view.update(Scan(0.0, ranges, -math.pi, 2 * math.pi / 2160, (0.1, 0.0, 0.16), math.pi / 2))
    points = view.obstacles(0.0)
    assert at(points, 0.1, 1.0, 0.02) == len(points) > 0


def test_way_back_ends_at_the_nearest_thing_behind():
    def points(*places):
        return np.repeat(np.array(places, float), MIN_POINTS, axis=0)

    assert back_free(np.empty((0, 3))) == LOOK_AHEAD
    assert back_free(points((-0.5, 0.0, 0.16), (-0.4, 0.4, 0.16))) == pytest.approx(REAR + 0.5)
    assert back_free(points((-0.5, 0.32, 0.16))) == LOOK_AHEAD                  # beside the base
    assert back_free(points((-0.5, 0.32, 0.9))) == pytest.approx(0.5 - 0.06)    # but in the way of an arm, which ends further ahead
    assert back_free(points((-0.10, 0.32, 0.9), (-0.5, 0.0, 0.9))) == pytest.approx(0.04)


def test_in_a_measured_door_the_motion_gate_guards_the_posts_but_what_is_right_behind_counts():
    """With the posts of a 68 cm door as obstacles the robot, 3 cm beside them, would not get through."""
    door, somebody = narrow_door(ahead=-0.05, handle=False), leg(-0.40, 0.05, 0.10)

    def near(in_a_door, boxes=door):
        f = ObstacleFilter(BARE)
        f.scan.update(Scanner(noise=0.005).scan(Boxes(boxes), 0.0), (0.0, 0.0, 0.0))
        return f.process(np.empty((0, 3)), {}, 0.0, (), 0.0, (0.0, 0.0, 0.0), outline_at(boxes, SCANNER[2]), in_a_door)

    assert (np.abs(np.abs(near(False).near[:, 1]) - 0.34) < 0.03).sum() >= 20
    assert not len(near(True).near) and near(True).back == LOOK_AHEAD
    behind = near(True, door + [somebody])
    assert MIN_POINTS <= at(behind.near, -0.35, 0.05) == len(behind.near) and behind.back == pytest.approx(0.35 + REAR, abs=0.02)


def test_the_plane_memory_keeps_what_a_strut_hides_for_some_seconds():
    x, y = behind_the_strut()
    plane, scanner = PlaneMemory(), Scanner(noise=0.005)
    for i in range(41):                                                 # past it at 0.05 m/s, and then it stands there
        ahead = max(0.0, 0.15 - 0.005 * i)
        plane.update(scanner.scan(Boxes([leg(x + ahead, y)]), 0.1 * i), (-ahead, 0.0, 0.0))
    assert at(plane.around((0.0, 0.0, 0.0), 4.0), x, y) >= MIN_POINTS
    assert at(plane.around((0.0, 0.0, math.pi / 2), 4.0), y, -x) >= MIN_POINTS          # as seen after turning to the left
    assert plane.around(None, 4.0) is None and plane.around((0.0, 0.0, 0.0), 4.9) is None          # no odometry, no fresh scan
    plane.update(scanner.scan(Boxes([leg(x, y)]), 9.0), (0.0, 0.0, 0.0))
    assert not at(plane.around((0.0, 0.0, 0.0), 9.0), x, y)


@pytest.mark.parametrize("beside_furniture", [True, False])
def test_beside_furniture_it_goes_on_guarding_what_a_strut_hides(beside_furniture):
    """The motion gate remembers nothing: while the robot turns beside a chair, nobody else would know of the hidden leg."""
    x, y = behind_the_strut()
    f, scanner = ObstacleFilter(BARE), Scanner(noise=0.005)

    def near(ahead, stamp):
        legs, where = [leg(x + ahead, y), leg(x + ahead, -y - 0.25)], (-ahead, 0.0, 0.0)            # one of them stays in view
        f.scan.update(scanner.scan(Boxes(legs), stamp), where)
        return f.process(np.empty((0, 3)), {}, 0.0, (), stamp, where, outline_at(legs, SCANNER[2]), True, beside_furniture).near

    assert not len(near(0.15, 0.0))                                     # what it sees at this moment the motion gate sees as well
    points = near(0.0, 0.1)
    assert at(points, x, y) == len(points) >= MIN_POINTS * beside_furniture and bool(len(points)) == beside_furniture


def test_a_low_hand_is_not_an_obstacle():
    f = ObstacleFilter(ROBOT)
    hand = next(s for s in ROBOT.moving(HANGING, 0.0) if s.centre[1] < 0)
    a = math.atan2(hand.centre[1], hand.centre[0] - SCANNER[0])
    ranges = np.full(2160, np.inf)
    ranges[np.abs(-math.pi + np.arange(2160) * 2 * math.pi / 2160 - a) < 0.05] = math.hypot(hand.centre[0] - SCANNER[0], hand.centre[1])
    f.scan.update(Scan(0.0, ranges, -math.pi, 2 * math.pi / 2160, (*SCANNER[:2], float(hand.centre[2]))))
    assert len(f.scan.obstacles(0.0))
    assert not len(f.process(np.empty((0, 3)), HANGING, 0.0, (), 0.0).near)


def drive(robot, linear, turning, seconds):
    gaps = []
    for _ in range(round(seconds / 0.05)):
        for _ in range(10):
            robot.step(linear, turning)
        gaps.append(robot.gap(coarse=True))
    return min(gaps)


def released(boxes, **more):
    robot = VirtualRobot(BARE, boxes, Boxes(boxes), {}, x=0.0, **more)
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    return robot


@pytest.mark.parametrize("governor", [True, False])
def test_does_not_back_into_somebody_who_has_stepped_behind_it(governor):
    robot = released([], governor=governor)
    drive(robot, 0.2, 0.0, 3.0)
    drive(robot, 0.0, 0.0, 1.0)
    came = robot.x
    feet = [((0.0, -0.05, 0), (0.12, 0.05, 1.7))]
    robot.place(feet, Boxes(feet))
    assert drive(robot, -0.1, 0.0, 6.0) > 0.03
    assert 0.05 < came - robot.x < 0.3
    robot.place([], Boxes([]))                                          # they leave, it goes on by itself
    before = robot.x
    drive(robot, -0.1, 0.0, 6.0)
    assert before - robot.x > 0.05 and not robot.latch.needs_person


def test_leaves_a_wall_right_behind_it():
    robot = released([((-0.30, -1, 0), (-0.235, 1, 2.0))])              # 3 cm behind the base
    drive(robot, 0.2, 0.0, 3.0)
    assert robot.x > 0.3 and not robot.latch.closed


def test_without_a_scan_it_drives_on_and_the_old_rule_holds():
    robot = released([], mute={"scan": ((1.5, 99.0),)})
    drive(robot, 0.2, 0.0, 4.0)
    assert robot.x > 0.5 and not robot.latch.closed and math.isnan(robot.latch.back)
    drive(robot, 0.0, 0.0, 1.0)
    before = robot.x
    drive(robot, -0.1, 0.0, 8.0)
    assert before - robot.x == pytest.approx(0.30, abs=0.03)
