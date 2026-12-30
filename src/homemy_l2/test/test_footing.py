"""Where the robot really stands: the scan of the small LiDAR puts the wheels right."""

import math

import numpy as np
import pytest
from conftest import BODY_MODEL

from homemy_l2.drive import Scanner, VirtualRobot, _rolled
from homemy_l2.footing import Footing, onward, seen_from
from homemy_l2.frames import rpy
from homemy_l2.robot_model import RobotModel, load_body
from homemy_l2.scene import Boxes

BARE = RobotModel(load_body(BODY_MODEL), None)
AIR = dict(noise=0.01, edges=1.0, lost=0.05)            # every edge makes points in the air, and one ray in twenty gets lost
WALLS = [((-3.1, -2.1, 0), (-3.0, 2.1, 2.5)), ((3.0, -2.1, 0), (3.1, 2.1, 2.5)), ((-3, 2.0, 0), (3, 2.1, 2.5)), ((-3, -2.1, 0), (3, -2.0, 2.5))]
ROOM = [*WALLS, ((0.6, 1.2, 0), (1.4, 2.0, 0.9)), ((-1.6, -2.0, 0), (-1.0, -1.5, 0.8)), ((1.8, -0.9, 0), (1.83, -0.87, 0.7))]
HALL = [((-20, 0.6, 0), (20, 0.7, 2.5)), ((-20, -0.7, 0), (20, -0.6, 2.5))]             # its ends are out of reach


def somebody(x, y):
    return [((x - 0.06, y + side - 0.06, 0), (x + 0.06, y + side + 0.06, 0.8)) for side in (-0.1, 0.1)]


def sees(scanner, boxes, stamp, where):
    """The scan of a robot that stands there."""
    turned, at, scene = rpy(0, 0, where[2]), [where[0], where[1], 0], Boxes(boxes)

    class World:
        @staticmethod
        def cast(origins, directions):
            return scene.cast(origins @ turned.T + at, directions @ turned.T)
    return scanner.scan(World, stamp)


def drive(boxes, way, seconds, seed=0, begins=(0.0, 0.0, 0.0), others=lambda t: [], **scanner):
    """way(t): m/s and rad/s of the robot, and of its wheels. Returns (footing, where it is, where it is by its wheels, errors in between)."""
    footing, scanner, robot, wheels, errors = Footing(late=0.0), Scanner(seed=seed, **scanner), begins, begins, []
    for i in range(round(10 * seconds) + 1):
        t = i / 10
        footing.update(sees(scanner, boxes + others(t), t, robot), wheels)
        errors.append(off(footing.where(t, wheels), robot))
        ahead, turns, counted, turned = way(t)
        robot, wheels, last = _rolled(robot, ahead / 10, turns / 10), _rolled(wheels, counted / 10, turned / 10), (robot, wheels)
    return footing, *last, np.array(errors)


def off(a, b):
    """m and degrees between two poses."""
    return math.hypot(a[0] - b[0], a[1] - b[1]), abs(math.degrees(math.remainder(a[2] - b[2], math.tau)))


def test_poses_follow_each_other():
    a, b = (1.0, 2.0, math.pi / 2), (0.5, 0.1, 0.3)
    assert onward(a, b) == pytest.approx((0.9, 2.5, math.pi / 2 + 0.3))
    assert seen_from(a, onward(a, b)) == pytest.approx(b)
    assert onward(onward(a, b), seen_from(b, (0.0, 0.0, 0.0))) == pytest.approx(a)


def threshold(t):
    """0.05 m/s. From the second to the fifth second it turns the robot by 26 degrees, holds it back, and the wheels count 6 the other way."""
    return (0.02, math.radians(26) / 3, 0.05, -math.radians(6) / 3) if 2 <= t < 5 else (0.05, 0.0, 0.05, 0.0)


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize("scanner", [{}, AIR])
def test_a_threshold_that_the_wheels_do_not_notice(scanner, seed):
    footing, robot, wheels, errors = drive(ROOM, threshold, 9, seed, begins=(-0.4, 0.2, 0.3), **scanner)
    assert off(wheels, robot)[0] > 0.08 and off(wheels, robot)[1] > 30
    assert errors[:, 0].max() < 0.01 and errors[:, 1].max() < 0.5


def test_says_how_far_the_wheels_were_wrong():
    slipped = {}
    for seconds in (1.9, 5, 9):
        footing, *_ = drive(ROOM, threshold, seconds, begins=(-0.4, 0.2, 0.3))
        slipped[seconds] = footing.slipped
    assert slipped[1.9] == pytest.approx((0.0, 0.0), abs=0.005) and slipped[9] == pytest.approx((0.0, 0.0), abs=0.005)
    assert 0.05 < slipped[5][0] < 0.15 and slipped[5][1] == pytest.approx(math.radians(31), abs=0.04)
    assert Footing().slipped == (0.0, 0.0)


def test_a_long_way_through_a_room_does_not_add_up():
    """Three times round, with wheels that count 3 % too much, as they do in the whole simulation."""
    footing, robot, wheels, errors = drive(ROOM, lambda t: (0.15, 0.25, 0.1545, 0.2575), 75, begins=(0.0, -0.9, 0.0))
    assert off(wheels, robot)[1] > 30
    assert errors[:, 0].max() < 0.03 and errors[:, 1].max() < 1.0


def test_along_a_smooth_hall_only_the_wheels_count():
    """Nothing there tells how far it has come. How far from the walls, and how askew, the scan still tells."""
    footing, robot, wheels, _ = drive(HALL, lambda t: (0.1, 0.0, 0.1, 0.01), 8, begins=(0.0, 0.1, 0.0))
    found = footing.where(8.0, wheels)
    assert wheels[1] - robot[1] > 0.02 and wheels[2] - robot[2] > 0.07
    assert found[1] == pytest.approx(robot[1], abs=0.005) and found[2] == pytest.approx(robot[2], abs=0.005)
    assert found[0] == pytest.approx(robot[0], abs=0.01)


@pytest.mark.parametrize("speed", [-0.1, 0.05, 0.1, 0.15, 0.3, 1.0])
def test_who_walks_along_a_smooth_hall_does_not_take_it_along(speed):
    """The only thing there that tells how far it has come is a person, never nearer than 0.8 m."""
    ahead = 1.0 + 8 * max(0.0, 0.1 - speed)
    *_, errors = drive(HALL, lambda t: (0.1, 0.0, 0.1, 0.0), 8, others=lambda t: somebody(ahead + speed * t, 0.15))
    assert errors[:, 0].max() < 0.03


def test_people_all_around_do_not_matter():
    def others(t):
        return [box for i in range(4) for box in somebody(1.1 * math.cos(0.5 * t + 1.57 * i), 1.0 * math.sin(0.5 * t + 1.57 * i))]
    *_, errors = drive(ROOM, threshold, 9, others=others)
    assert errors[:, 0].max() < 0.01 and errors[:, 1].max() < 0.5


def test_while_it_stands_nothing_moves():
    """What the filter remembers grows old slowly only while the robot stands, to the millimetre. Somebody walks past it here."""
    footing, scanner = Footing(late=0.0), Scanner()
    for i in range(20):
        footing.update(sees(scanner, ROOM, i / 10, (0.01 * i, 0.0, 0.0)), (0.0103 * i, 0.0, 0.0))
    stands, offs = (0.19, 0.0, 0.0), set()
    for i in range(20, 60):
        footing.update(sees(scanner, ROOM + somebody(0.8, 0.1 * (i - 40)), i / 10, stands), (0.0103 * 19, 0.0, 0.0))
        offs.add(footing.off)
    assert len(offs) == 1 and footing.off != (0.0, 0.0, 0.0)
    assert off(footing.where(5.0, (0.0103 * 19, 0.0, 0.0)), stands)[0] < 0.005


def test_between_two_scans_it_was_in_between():
    footing = Footing()
    footing.lately.extend([(1.0, (0.0, 0.0, 0.0)), (1.1, (0.02, 0.0, 0.1)), (1.2, (0.04, 0.0, 0.1))])
    footing.off = 0.04, 0.0, 0.1
    assert footing.where(1.05, (0.0, 0.0, 0.0)) == pytest.approx((0.01, 0.0, 0.05))
    assert footing.where(1.3, (0.0, 0.0, 0.0)) == pytest.approx((0.04, 0.0, 0.1))
    assert footing.where(1.05, None) is None


@pytest.mark.parametrize("known", [0.06, 0.0])
def test_a_scan_is_older_than_its_stamp(known):
    """The scanner needs 0.1 s for a turn, and the stamp comes at its end. Who does not know that takes a robot that drives and turns for one that
    lags behind its wheels, and remembers in the wrong place what the L2 sees meanwhile."""
    footing, scanner, robot, errors, late = Footing(late=known), Scanner(), [(-0.8, -0.3, 0.0)], [], 6
    for i in range(400):                                                # 4 s in steps of 10 ms, 0.15 m/s and 0.3 rad/s after the first second
        robot.append(_rolled(robot[-1], *((0.0015, 0.003) if i >= 100 else (0.0, 0.0))))
        if i % 10 == 0 and i >= late:
            seen = footing.update(sees(scanner, ROOM, i / 100, robot[i - late]), robot[i])
            errors.append((*off(footing.where(i / 100, robot[i]), robot[i]), *off(seen, robot[i - late])))
    errors = np.array(errors)
    assert (errors[:, 0].max() < 0.006 and errors[:, 1].max() < 0.5) == bool(known)
    assert errors[:, 2].max() < 0.006 and errors[:, 3].max() < 0.5      # where it stood when it saw that it knows either way


def test_without_scans_the_wheels_count_and_later_it_goes_on():
    """For two seconds nothing comes from the scanner. What the wheels count in that time stays, what comes later is right again."""
    footing, scanner, robot, wheels, missed = Footing(late=0.0), Scanner(), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 0.0
    for i in range(61):
        ahead = 0.05 if i < 20 or i >= 40 else 0.04                     # they slip while nobody looks
        if not 20 <= i < 40:
            footing.update(sees(scanner, ROOM, i / 10, robot), wheels)
        if i < 60:
            robot, wheels = _rolled(robot, ahead / 10, 0.0), _rolled(wheels, 0.05 / 10, 0.0)
            missed += 0.05 / 10 - ahead / 10
    error = off(footing.where(6.0, wheels), robot)[0]
    assert missed == pytest.approx(0.02) and error == pytest.approx(missed, abs=0.005)


def test_somewhere_else_it_begins_anew():
    """Somebody has carried it to the other end of the room. The first scans there fit nothing, and none of them is believed."""
    footing, scanner = Footing(), Scanner()
    for i in range(10):
        footing.update(sees(scanner, ROOM, i / 10, (0.01 * i, 0.0, 0.0)), (0.01 * i, 0.0, 0.0))
    before, picture = footing.off, footing.picture
    for i in range(10, 30):
        footing.update(sees(scanner, ROOM, i / 10, onward((-2.0, -1.0, 2.0), (0.01 * i, 0.0, 0.0))), (0.01 * i, 0.0, 0.0))
    assert footing.picture is not picture and off(footing.off, before)[0] < 0.02
    footing.forget()
    assert footing.picture is None and footing.off == (0.0, 0.0, 0.0)


PLATE = (-0.9, -0.65), (-0.08, -0.37)           # seen from above, 0.76 to 0.80 m high: beside the way, as high as the forearms


def past_the_plate(drives_on=0.0):
    """Past it, over a threshold that turns the robot by 25 degrees, and a little on. Returns (robot, what it remembers at that height, seen
    from above in the room)."""
    (x0, y0), (x1, y1) = PLATE
    plate = [((x0, y0, 0.76), (x1, y1, 0.80)), ((-0.14, -0.42, 0), (-0.11, -0.39, 0.76)), ((-0.87, -0.42, 0), (-0.84, -0.39, 0.76))]
    robot = VirtualRobot(BARE, WALLS + plate, Boxes(WALLS + plate), {}, x=-1.1, sills=((-0.18, -0.02, math.radians(25) / 0.16, 0.5),))
    robot.wait(0.9)
    robot.latch.release(robot.now)
    while robot.x < 0.02 + drives_on:
        robot.step(0.1, 0.0)
    robot.wait(1.0)
    assert math.degrees(robot.yaw) > 20 and abs(robot.believed[2]) < 0.01
    points, (c, s) = robot.filter.near[1], (math.cos(robot.yaw), math.sin(robot.yaw))
    high = (points[:, 2] > 0.7) & (points[:, 2] < 0.85)
    return robot, points[high, :2] @ np.array([[c, s], [-s, c]]) + [robot.x, robot.y]


@pytest.mark.parametrize("drives_on", [0.0, 0.3])
def test_what_it_drove_past_is_remembered_where_it_is(drives_on):
    """With the wheels alone the plate of a console was remembered beside the way back, and lay in it (home w6_3, 2026-12-29). And what was more
    than 25 cm behind an arm for a moment was forgotten: a door handle, which the robot then had behind its arm again (home w3_6)."""
    robot, there = past_the_plate(drives_on)
    assert len(there) >= 5
    beside = np.maximum(np.maximum(np.array(PLATE[0]) - there, there - PLATE[1]), 0.0)                  # m from the plate
    assert np.hypot(*beside.T).max() < 0.04
    nearest = there[np.argmax(there[:, 0])]                                                             # its corner, which the arm comes to
    assert nearest[0] > PLATE[1][0] - 0.08
