"""Away from a wall beside which there is no room to turn (way_off.py), and where door_path.py uses it. All places are invented."""

import math
import pathlib

import numpy as np
import pytest
import yaml

from homemy_navigation.true_shape import Things
from homemy_navigation import door_path
from homemy_navigation import way_off as w
from homemy_navigation.door_path import EYE, Door, DoorPath, Limits, Spot, WayBack, on_the_floor, resample

SRC = pathlib.Path(__file__).resolve().parents[2]
SHAPE = yaml.safe_load((SRC / "homemy_description" / "config" / "geometry.yaml").read_text())
GATE = 0.030                            # m, what the motion gate keeps free (homemy_motion_gate/config)


def wall(a, b, step=0.006):
    a, b = np.array(a, dtype=float), np.array(b, dtype=float)
    return a + np.linspace(0.0, 1.0, round(float(np.hypot(*(b - a))) / step))[:, None] * (b - a)


def from_the_outline(points):
    """Distance of points in base_link from the robot as geometry.yaml describes it: the round base and the hanging arms."""

    def box(x_min, x_max, half, radius):
        q = np.abs(points - ((x_max + x_min) / 2, 0.0)) - ((x_max - x_min) / 2 - radius, half - radius)
        return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(q.max(axis=1), 0.0) - radius

    base, arms = SHAPE["base_outline"], SHAPE["hanging_arms"]
    return np.minimum(box(base["x_min"], base["x_max"], base["y_half"], base["corner_radius"]), box(arms["x_min"], arms["x_max"], arms["y_outer"], 0.0))


def least_room(poses, points):
    found = []
    for x, y, yaw in poses:
        c, s, q = math.cos(yaw), math.sin(yaw), points - (x, y)
        found.append(from_the_outline(np.stack([c * q[:, 0] + s * q[:, 1], -s * q[:, 0] + c * q[:, 1]], axis=1)).min())
    return np.array(found)


# A wall along y = 0, the robot beside it, and a way that leads away from it into the room.
WALL = np.vstack([wall((-3.0, 0.0), (3.0, 0.0)), wall((-3.0, 0.0), (-3.0, 4.0)), wall((3.0, 0.0), (3.0, 4.0))])


def into_the_room(robot, to=(0.0, 2.5)):
    return resample([robot[:2], to], 0.05)


def test_the_outline_is_that_of_the_model():
    assert np.abs(from_the_outline(w.EDGE)).max() < 0.0005
    assert (EYE, 0.0) == (SHAPE["lidar"]["x"], SHAPE["lidar"]["y"])
    arms, housing = SHAPE["hanging_arms"], SHAPE["upper_body"]
    assert w.HOUSING == (housing["x_min"], housing["x_max"], housing["y_half"]) and w.ARMS == (arms["x_min"], arms["x_max"], arms["y_outer"])
    assert np.abs(from_the_outline(w.UP_THERE[np.abs(w.UP_THERE[:, 1]) > 0.2])).max() < 0.0005
    turned = max(np.hypot(*w.EDGE.T))
    assert turned <= w.SWEEP < turned + 0.002
    assert w.ROOMS[-1][0] > GATE and w.SWEEP + GATE < Limits().turning_radius + Limits().margin + 0.001


def test_the_circles_cover_the_rim_of_the_stop_zone_at_creeping_speed():
    """homemy_l2/zones.py: ahead of the base 5 cm, ahead of the arms 5.5 cm, 2 cm beside them. The frame there is the middle of the robot."""

    source = (SRC / "homemy_l2" / "homemy_l2" / "zones.py").read_text()
    axle, front, side = 0.0906, 0.200, 0.31
    assert "AXLE = 0.0906 " in source and "FRONT, REAR = 0.200," in source and "SIDE = 0.31 " in source and "TAIL = 0.28 " in source
    stops = math.ceil(100 * (front + 0.05 * 0.30 + 0.05 ** 2 + 0.03) - 1e-6) / 100
    assert w.AHEAD[1] == pytest.approx(stops - axle, abs=0.002) and w.AHEAD[2] == 0.28 and w.BESIDE == pytest.approx(side + 0.02)
    room = w.Room(np.array([[0.150, 0.10]]), 0.0, 0.0)
    assert room.held(np.array([[0.0, 0.0, 0.0]]))[0] and not room.held(np.array([[-0.03, 0.0, 0.0]]))[0]


def test_distances_are_exact_although_the_map_of_them_is_coarse():
    points = np.vstack([wall((-1.0, 0.35), (1.0, 0.38)), wall((0.4, -1.0), (0.45, 1.0)), [(-0.3, -0.4), (-0.31, -0.4), (0.0, -0.5)]])
    points = points + np.random.default_rng(1).normal(0.0, 0.004, points.shape)
    poses = np.column_stack([np.random.default_rng(2).uniform(-0.5, 0.5, (40, 2)), np.random.default_rng(3).uniform(-3.0, 3.0, 40)])
    told = w.Room(points, 0.0, 0.0).at(poses, w.EDGE)
    c, s = np.cos(poses[:, 2:3]), np.sin(poses[:, 2:3])
    at = np.stack([poses[:, :1] + c * w.EDGE[:, 0] - s * w.EDGE[:, 1], poses[:, 1:2] + s * w.EDGE[:, 0] + c * w.EDGE[:, 1]], axis=-1)
    true = np.sqrt(((at[:, :, None] - points) ** 2).sum(-1)).min(axis=2)
    assert (told >= true - 1e-6).all() and np.quantile(told - true, 0.95) < 0.004 and (told - true).max() < 0.010


@pytest.mark.parametrize("heading, away", [(0.0, 0.365), (180.0, 0.365), (20.0, 0.365), (200.0, 0.375), (-15.0, 0.37)])
def test_beside_a_wall_it_comes_away_with_turns_and_curves_that_the_motion_gate_lets_pass(heading, away):
    """The mission gave up there: the arms were 4 cm from the wall, and the controller only tried to turn on the spot."""

    robot = (0.0, away, math.radians(heading))
    path = into_the_room(robot)
    here = np.array([robot])
    room = w.Room(WALL, *robot[:2])
    assert not w.can_turn(room, here, w.towards(here, path, 0.30), np.full((1, len(w.STARTS)), w.KEEPS))[0]
    way = w.way_off(robot, path, WALL)
    assert way is not None and np.allclose(way[0], robot)
    steps = np.hypot(*np.diff(way[:, :2], axis=0).T)
    assert ((steps < 1e-9) | (np.abs(steps - w.STEP) < 0.002)).all() and np.abs(np.diff(way[:, 2])).max() < w.TURN + 0.001
    ahead = np.diff(way[:, 0]) * np.cos(way[:-1, 2]) + np.diff(way[:, 1]) * np.sin(way[:-1, 2])
    assert (ahead > -1e-9).all()                                            # never backwards: there it sees least
    assert (least_room(way, WALL) > min(GATE, least_room(way[:1], WALL)[0]) - 0.001).all()
    turns = np.linspace(0.0, w.towards(way[-1:], path, 0.30)[0], 20)        # and from there it can turn towards its way
    assert least_room([(*way[-1, :2], way[-1, 2] + turn) for turn in turns], WALL).min() > GATE


def test_it_takes_the_way_with_more_room_if_there_is_one():
    way = w.way_off((0.0, 0.375, 0.0), into_the_room((0.0, 0.375)), WALL)
    assert least_room(way, WALL).min() > 0.04


def test_it_does_not_turn_all_the_way_round_where_a_short_curve_will_do():
    """With the nose past the wall there was room for that beside a door post: 300 degrees and 29 s, where a short curve did as well
    (whole software, 2026-12-25)."""

    way = w.way_off((0.0, 0.365, 0.0), into_the_room((0.0, 0.365), (-0.5, 2.5)), WALL)
    assert abs(way[-1, 2] - way[0, 2]) < math.pi and len(way) < 25


@pytest.mark.parametrize("robot, why", [((0.0, 0.335, math.radians(-12.0)), "an arm 3 cm from the wall, and the nose towards it"),
                                        ((0.0, 0.270, math.radians(-90.0)), "the nose 5 cm in front of the wall: the L2 holds it")])
def test_where_only_backwards_leads_out_it_says_so(robot, why):
    assert w.way_off(robot, into_the_room(robot), WALL) is None, why


def test_it_reckons_with_the_gate_that_looks_a_second_ahead_and_not_at_the_plan():
    """At the end of a turn the gate still sees the arms 11 degrees further on. The robot needed 8 degrees, there was room for those, the gate
    stopped it again and again, and the mission gave up (whole software, 2026-12-25)."""

    here, turn = np.array([[0.0, 0.0, math.radians(8.0)]]), np.array([math.radians(-8.0)])          # after that it looks along a wall to its left
    for away, free in ((0.361, False), (0.385, True)):
        room = w.Room(wall((-2.0, away), (2.0, away)), 0.0, 0.0)
        assert room.parts(np.array([[0.0, 0.0, 0.0]])).min() > w.KEEPS                      # there is room at the end of the turn
        assert w.can_turn(room, here, turn, np.full((1, len(w.STARTS)), w.KEEPS))[0] == free


def test_it_is_quick_enough_for_an_answer_every_second():
    """Also where nothing leads out, and everything has been tried."""

    import time
    points, took = np.vstack([WALL, wall((-0.8, 0.95), (0.9, 0.95)), wall((0.9, 0.0), (0.9, 0.95))]), []
    for robot in ((0.0, 0.365, 0.0), (0.3, 0.36, math.pi), (0.0, 0.345, -0.15)):
        began = time.process_time()
        w.way_off(robot, into_the_room(robot), points)
        took.append(time.process_time() - began)
    assert max(took) < 1.0                                                  # 0.15 s on the development computer


# In door_path.py

def in_a_room():
    return DoorPath(np.array([[-9.0, -9.0]]), 0.025)


def drive_out(robot, path, points, seconds=60):
    """The robot does what every answer says, once a second: turns 0.2 rad/s, or 5 cm on the path. (its poses, what it was told)"""

    doors, poses, told = in_a_room(), [tuple(robot)], []
    doors.set_path(path, robot[:2])
    for _ in range(seconds):
        way = doors.result(poses[-1], points)
        x, y, yaw = poses[-1]
        look = 0.14 if doors.inside else 0.20 if doors.precise else 0.30
        turn = float(w.towards(np.array([poses[-1]]), way, look)[0])
        told.append((doors.precise, doors.inside, doors.wedged, turn))
        if doors.wedged:
            break
        if not doors.inside and abs(turn) > (0.10 if doors.precise else 0.35):
            poses.append((x, y, yaw + math.copysign(min(0.2, abs(turn)), turn)))
        else:
            poses.append(tuple(w.moved(np.array([poses[-1]]), 0.0, 0.05, 2.0 * math.sin(turn) / look)[0]))
        if math.dist(poses[-1][:2], robot[:2]) > 0.8:
            break
    return np.array(poses), told


@pytest.mark.parametrize("heading, away", [(0.0, 0.365), (20.0, 0.365), (180.0, 0.365), (200.0, 0.375)])
def test_the_door_rule_leads_it_away_from_the_wall_and_then_lets_it_drive(heading, away):
    robot = (0.0, away, math.radians(heading))
    poses, told = drive_out(robot, into_the_room(robot), WALL)
    assert math.dist(poses[-1][:2], robot[:2]) > 0.8 and poses[-1][1] > 0.9 and len(poses) < 45
    assert told[0][0] and not told[-1][0]                                   # at first exactly, at the end as always
    room = least_room(poses, WALL)
    assert room.min() > min(GATE, room[0]) - 0.002


def test_with_room_around_it_nothing_changes():
    doors, robot = in_a_room(), (0.0, 0.60, 0.0)
    path = into_the_room(robot)
    doors.set_path(path, robot[:2])
    assert np.array_equal(doors.result(robot, WALL), path) and not (doors.precise or doors.inside or doors.wedged)


@pytest.fixture
def without_search(monkeypatch):
    """The rule for one place alone. Mostly the search for the true outline finds a way first (test_true_shape.py)."""

    monkeypatch.setattr(door_path, "way_through", lambda *what: door_path.Ahead(fits=True))


def test_right_beside_a_wall_it_creeps_although_the_way_on_is_free(without_search):
    """At its usual speed the L2 wants 3 cm beside the arms and 10 cm ahead of the whole front. It held the robot 5 cm from a wall for
    two minutes (whole software, 2026-12-25)."""

    ahead = lambda robot: resample([robot[:2], (2.5, robot[1] + 0.2)], 0.05)                # noqa: E731
    for away, creeps in ((0.358, True), (0.380, False)):
        doors, robot = in_a_room(), (0.0, away, 0.0)
        doors.set_path(ahead(robot), robot[:2])
        told = doors.result(robot, WALL)
        assert (told[:, 1] >= ahead(robot)[:len(told), 1] - 1e-9).all() and np.allclose(told[-1], ahead(robot)[-1])          # rather further away
        assert doors.precise is creeps and not doors.inside
        assert doors.side_margin(robot) is None and doors.margin_to_tell(robot) == (0.03 if creeps else None)
        assert doors.margin_to_tell(robot, back=True) == 0.03               # 0.05 m/s as well


def test_beside_a_door_post_it_turns_a_little_while_it_drives():
    """It had waited for somebody beside a post. The way on was 6 degrees to the right: turning on the spot an arm would have come
    too near, the motion gate held it, and it stood there for 23 s (GitHub, 2026-12-25)."""

    post = wall((-0.104, -0.353), (-0.104, -0.90))                          # its corner: 5 cm from the arm before the turn and after it
    robot, path = (0.0, 0.0, math.radians(14.0)), resample([(0.0, 0.0), (0.8, 0.0), (1.4, -0.6)], 0.05)
    here, room = np.array([robot]), w.Room(post, 0.0, 0.0)
    turn = w.towards(here, path, 0.20)
    assert not w.can_turn(room, here, turn, np.full((1, len(w.STARTS)), w.KEEPS))[0]
    doors = in_a_room()
    doors.set_path(path, robot[:2])
    doors.precise = True
    way = doors._out_of_here(path, robot, post)
    assert doors.inside and doors.precise and not doors.wedged              # the controller that only drives curves
    assert abs(w.towards(here, way, 0.14)[0]) < math.radians(25.0) and np.hypot(*way[-1]) > 0.30


def test_somebody_in_front_of_it_is_waited_for():
    """Only what stands beside it makes it look for a way out. In front of it somebody may stand, and leave again."""

    robot = (0.0, 0.0, 0.0)
    feet = np.vstack([wall((0.19, -0.15), (0.19, 0.15), 0.01)])
    doors, path = in_a_room(), resample([(0.0, 0.0), (2.0, 0.0)], 0.05)
    doors.set_path(path, robot[:2])
    assert np.array_equal(doors.result(robot, feet), path) and not (doors.wedged or doors.inside) and doors.off is None
    assert not doors.clear                                                  # so it does not go back for that person either
    assert np.array_equal(doors.result(robot, feet + (1.0, 0.0)), path) and not doors.clear             # nothing beside it at all
    beside = wall((-0.5, 0.355), (0.5, 0.355))
    assert np.allclose(doors.result(robot, beside)[:6], path[:6], atol=0.004) and doors.clear and doors.creeps
    assert np.array_equal(doors.result(robot, np.vstack([beside, feet])), path) and not doors.clear and doors.creeps


@pytest.mark.parametrize("search", [False, True])
def test_the_top_of_a_table_over_its_leg_is_known_where_the_robot_turns(search, request):
    """The small LiDAR shows the leg, 0.40 m from the axle, and there it could turn as it likes. The L2 shows the top, and its corner is 5 cm
    nearer. The robot turned towards it until its own L2 held it, and stood there for good (calculated drive, home 6, 2026-12-29)."""

    if not search:
        request.getfixturevalue("without_search")
    robot, path = (0.0, 0.0, 0.0), resample([(0.0, 0.0), (-0.6, 0.9), (-1.5, 1.5)], 0.05)
    leg = np.vstack([wall((-0.16, -0.38), (-0.11, -0.38), 0.01), wall((-0.11, -0.38), (-0.11, -0.43), 0.01)])
    top = np.vstack([wall((-0.90, -0.345), (-0.07, -0.345), 0.01), wall((-0.07, -0.345), (-0.07, -0.90), 0.01)])
    doors = in_a_room()
    doors.set_path(path, robot[:2])
    assert np.array_equal(doors.result(robot, leg), path) and doors.off is None
    doors.look_near(robot, np.vstack([top, leg + 0.01]), leg)
    assert len(doors.edges) > 50 and np.hypot(*(doors.edges[:, None] - leg[None]).T).min() > 0.029          # not the leg itself
    doors.result(robot, leg)
    way = doors.way if search else doors.off
    assert way is not None and not doors.wedged and doors.creeps
    least = w.Room(top, *robot[:2]).parts(way[np.hypot(*way[:, :2].T) < 0.4])
    assert least.min() > 0.025 and np.hypot(*way[-1, :2]) > 0.05                # first away from the table, and there it turns


def test_when_the_path_becomes_another_one_the_way_out_does_as_well():
    robot = (0.0, 0.365, 0.0)
    doors = in_a_room()
    doors.set_path(into_the_room(robot, (-1.5, 2.0)), robot[:2])
    doors._out_of_here(into_the_room(robot, (-1.5, 2.0)), robot, WALL)
    assert abs(doors.off[-1, 2]) > math.radians(125.0)
    doors._out_of_here(into_the_room(robot, (0.8, 2.0)), robot, WALL)
    assert abs(doors.off[-1, 2]) < math.radians(105.0)
    ahead = into_the_room(robot, (2.5, 0.50))
    assert np.array_equal(doors._out_of_here(ahead, robot, WALL), ahead) and doors.off is None              # it can simply go


def test_askew_in_front_of_a_gap_it_takes_a_curve_onto_the_path():
    """The path fits, but there is no room to turn to it on the spot: 4 cm beside the right arm stands a coat rack, and a chest begins ahead on the
    left. It went back, three times, and gave up (home w6_4, whole software, 2026-12-29)."""

    grid = lambda x0, x1, y0, y1: np.array([(x, y) for x in np.arange(x0, x1, 0.01) for y in np.arange(y0, y1, 0.01)])                  # noqa: E731
    points = np.vstack([grid(-0.08, -0.03, -0.55, -0.345), grid(0.04, 1.00, 0.36, 0.40), grid(0.34, 0.50, -0.55, -0.465)])
    robot = (0.0, 0.0, -0.146)
    path = np.array([(0.0, 0.0), (0.30, -0.09), (0.60, -0.09), (0.88, -0.10), (1.18, -0.10), (2.00, -0.10)])
    path = np.column_stack([np.interp(np.arange(0.0, 2.0, 0.05), path[:, 0], path[:, i]) for i in (0, 1)])
    poses, told = drive_out(robot, path, points, 40)
    assert not any(wedged for _, _, wedged, _ in told[:3]) and poses[-1][0] > 0.80
    assert min(Things(points).parts(np.array([pose])).min() for pose in poses) >= 0.030


def test_the_position_put_right_moves_the_way_out_along(without_search):
    robot = (0.0, 0.365, 0.0)
    doors = in_a_room()
    doors.set_path(into_the_room(robot), robot[:2])
    doors.result(robot, WALL)
    before = doors.off.copy()
    assert doors.put_right(robot, (0.03, 0.375, 0.02))
    assert np.allclose(doors.off[0], (0.03, 0.375, 0.02)) and np.allclose(np.diff(doors.off[:, 2]), np.diff(before[:, 2]))


def test_the_position_put_right_moves_its_own_way_along():
    """Else it lies beside what it was found between. In a half-open door the map came 3 cm aside and back again within 3 s (home w3_4, 2026-12-29)."""

    doors = in_a_room()
    way = np.array([(0.0, 0.50, 0.0), (0.06, 0.50, 0.05), (0.12, 0.503, 0.05)])
    doors.way, doors.was_on = way.copy(), None
    doors.was_on = doors.way, 0.042
    robot, says = (0.0, 0.50, 0.0), (0.03, 0.51, 0.02)
    same = doors.way
    assert doors.put_right(robot, says) and doors.way is same is doors.was_on[0]        # moved once, and the node still knows it as the same way
    assert doors.way[0] == pytest.approx(says) and np.allclose(np.diff(doors.way[:, 2]), np.diff(way[:, 2]))
    assert math.dist(doors.way[-1, :2], says[:2]) == pytest.approx(math.dist(way[-1, :2], robot[:2]))
    doors.way = None
    assert doors.put_right(says, robot) and doors.was_on[0][0] == pytest.approx(robot)


def test_between_two_poses_of_its_way_it_is_still_on_it():
    doors = in_a_room()
    path = np.array([(x, 2.0) for x in np.arange(0.0, 2.0, 0.05)])
    way = np.array([(x, 2.0, yaw % (2.0 * math.pi)) for x, yaw in ((0.0, -0.05), (0.06, 0.0), (0.12, 0.05), (0.18, 0.0), (0.60, 0.0))])
    doors.way_at, doors.way_keeps = 0, 0.042
    post = np.array([(0.45, 2.352), (0.45, 1.648)])                                     # 4.2 cm beside each arm: the path itself is no way for the others
    assert doors._still_on(way, path, (0.09, 2.036, 0.0), post) in (1, 2) and not doors.lost
    assert doors._still_on(way, path, (0.09, 2.050, 0.0), post) is None and doors.lost          # and now it is beside it


def test_a_way_lost_in_the_middle_is_replaced_at_once():
    """One scan shows the post 2 cm nearer. Then the other rules took over, which only know straight lines (home w6_4, 2026-12-29)."""

    doors, robot = in_a_room(), (0.0, 0.0, -0.146)
    path = np.array([(x, 0.0) for x in np.arange(0.0, 2.0, 0.05)])
    beside = np.array([(x, side * 0.40) for x in np.arange(0.20, 0.90, 0.01) for side in (1, -1)])                  # 9 cm beside each arm
    post = np.array([(0.50, -0.33 - 0.005 * i) for i in range(12)])                     # and there the path itself does not fit
    doors.set_path(path, robot[:2])
    doors.waiting = "blocked"
    points = np.vstack([beside, post])
    assert doors._as_it_really_is(path, robot, points) is not None
    first, doors.waiting = doors.way, ""
    assert doors._as_it_really_is(path, robot, points) is not None and doors.way is first                          # the same scan, the same way
    nearer = np.vstack([points, post + (0.0, 0.030)])                                                               # 4 cm are left on each side
    assert doors._as_it_really_is(path, robot, nearer) is not None and doors.way is not first
    assert Things(nearer).parts(doors.way).min() >= 0.030


# Back on its own way

def driven(by_hand, turns=0.0, pushed=0.0):
    """A robot that has come 0.8 m forwards to (0, 0), heading 0.3 rad in the odometry, and then has turned a little on the spot."""

    back = WayBack()
    for i in range(81):
        run = -0.8 + 0.01 * i
        back.drive(-100.0 + 0.1 * i, run * math.cos(0.3), run * math.sin(0.3), 0.3)
    if pushed:
        back.drive(-50.0, 0.0, pushed, 0.3)
    back.drive(-40.0, 0.0, pushed, 0.3 + turns)
    return back


def asks(back, seconds, on_map=(1.0, 2.0, -0.3), wedged=lambda t: True, robot=(1.0, 2.0, 0.0), **more):
    for t in range(seconds):
        way = back.ask(float(t), on_the_floor(robot), wedged=wedged(t), on_map=on_map, **more)
        if way is not None:
            return t, way
    return None, None


@pytest.mark.parametrize("aside, knows", [(0.0, 0.40), (0.02, 0.40), (0.15, 0.0)])
def test_going_back_and_on_again_does_not_make_it_forget_the_way_behind(aside, knows):
    """After three tries at a door it knew the last 4 cm of its way, "no way back", and stood there for good, for three orders, 2 cm beside the post (home
    w4_2, whole software, GitHub, 2026-12-30). aside: so far it gets beside its old way on the last 6 cm. With 15 cm that is another way."""

    back, t, x = WayBack(), 0.0, 0.0
    back.drive(t, x, 0.0, 0.0)
    for to in (0.60, 0.36, 0.60, 0.54, 0.60):
        while abs(to - x) > 0.005:
            x, t = x + math.copysign(0.01, to - x), t + 0.2
            back.drive(t, x, aside * (x - 0.54) / 0.06 if t > 22.9 else 0.0, 0.0)
    way, already = back._driven_there((0.0, 0.0, 0.0))
    long = sum(math.dist(a[1:3], b[1:3]) for a, b in zip(way, way[1:]))
    assert already == 0.0 and long == pytest.approx(knows, abs=0.04) and way[-1][1] == pytest.approx(0.60, abs=0.01)


@pytest.mark.parametrize("may, turns_at, gets", [(0.30, 0.70, 0.24), (1.50, 0.70, 0.72), (1.50, 9.0, 0.24), (1.00, 1.20, 0.24)])
def test_further_than_30_cm_it_goes_back_only_if_it_may_and_only_to_where_it_can_turn_round(may, turns_at, gets):
    """In 91 of 165 orders of the counter-check that ended wedged in, the next place where it can turn round lay further behind it than the 30 cm that the
    owner allows (rounds 6 to 8, 2026-12-30). Delivered it stays with 30 cm."""

    back, t, far = WayBack(Limits(back_to_turn=may)), 0.0, 0.0
    for i in range(251):
        run = -2.5 + 0.01 * i
        back.drive(-100.0 + 0.1 * i, run * math.cos(0.3), run * math.sin(0.3), 0.3)
    round_there = lambda poses: 1.0 - poses[:, 0] >= turns_at                                                             # noqa: E731
    t, way = asks(back, 20, turns_round=round_there)
    assert way is not None and np.allclose(way[:, 1:], (2.0, 0.0), atol=0.01)
    while way is not None and t < 90.0:
        for _ in range(5):
            t, far = t + 0.2, far + 0.01
            back.drive(t, -far * math.cos(0.3), -far * math.sin(0.3), 0.3)
        way = back.ask(t, on_the_floor((1.0 - far, 2.0, 0.0)), wedged=True, on_map=(1.0, 2.0, -0.3), turns_round=round_there)
    assert far == pytest.approx(gets, abs=0.06)


def test_wedged_in_beside_a_wall_it_goes_back_on_the_way_on_which_it_was_driven_there():
    """Somebody parks it at the wall with the controller. It has not navigated on that way, but its wheels have told it."""

    t, way = asks(driven(True, turns=0.04), 20)
    assert 4 <= t <= 5                                                      # somebody who stands in front of it may just be leaving
    assert np.allclose(way[0, :2], (1.0, 2.0)) and np.hypot(*(way[-1, :2] - way[0, :2])) == pytest.approx(0.30, abs=0.03)
    assert np.allclose(way[:, 1], 2.0, atol=0.02) and way[-1, 0] < 0.75     # straight back, where it came from


@pytest.mark.parametrize("turned, back", [(0.07, True), (0.25, False)])
def test_without_room_to_turn_onto_its_way_it_first_goes_straight_back(turned, back):
    """It had come 14 cm to the footrest of a wheelchair, and looked 4 degrees past its way in the end. Turning onto that, its hand would have come nearer
    to the footrest. So it stood for two minutes (home w4_3, whole software, GitHub, 2026-12-30). But straight back only where it has just come from."""

    looks = 0.0 + turned
    no_turn = lambda poses, in_a_door, came: bool(np.abs(poses[:, 2] - looks).max() < 0.02)                          # noqa: E731
    robot, way_back = (1.0, 2.0, looks), driven(True, turns=turned)
    t, way = asks(way_back, 20, robot=robot, free=no_turn)
    assert (way is not None) == back and way_back.straight == back
    if back:
        assert np.allclose(way[:, 2], looks) and np.hypot(*(way[-1, :2] - way[0, :2])) == pytest.approx(0.14, abs=0.02)
        assert abs((way[-1, 1] - 2.0) - math.tan(looks) * (way[-1, 0] - 1.0)) < 0.002 and way[-1, 0] < 0.88
        way = way_back.ask(t + 1.0, on_the_floor((0.95, 2.0 - 0.05 * math.tan(looks), looks)), wedged=True, on_map=(1.0, 2.0, -0.3), free=no_turn)
        assert np.allclose(way[:, 2], looks) and 0.05 < np.hypot(*(way[-1, :2] - way[0, :2])) < 0.12             # and it stays with that
    else:
        assert "closer" in way_back.why


@pytest.mark.parametrize("straight_back, waits, most", [(False, 120.0, 0.30), (True, 120.0, 0.10), (True, 10.0, 0.30)])
def test_what_the_l2_remembers_wrongly_it_does_not_go_back_on(straight_back, waits, most):
    """It had come in 14 degrees further round, turned on the spot, and rolled on a little. Beside a wall it was steered 10 cm straight back and drove on
    again. Two minutes later nobody steers it any more: the L2 drives its own commands backwards, and of those the turn was missing. An arm came against
    the corner of a wall (home w1_4, whole software, GitHub, 2026-12-30). So only as far as it has come since; if this program steers, as far as usual."""

    back, t, pose = WayBack(), 0.0, [0.0, 0.0, 0.25]

    def rolls(far, turns=0.0):
        nonlocal t
        for _ in range(max(1, round(abs(far) / 0.005))):
            t, pose[2] = t + 0.1, pose[2] + turns
            pose[0], pose[1] = pose[0] + math.copysign(0.005, far) * math.cos(pose[2]) * (far != 0), pose[1] + math.copysign(0.005, far) * math.sin(pose[2]) * (far != 0)
            back.drive(t, *pose)

    def asked(free):
        return back.ask(t, on_the_floor(tuple(pose)), wedged=True, on_map=(0.0, 0.0, 0.0), free=free)

    rolls(0.50)
    for _ in range(10):
        rolls(0.0, -0.025)
    rolls(0.04)
    if straight_back:
        no_turn = lambda poses, in_a_door, came: bool(np.abs(poses[:, 2] - pose[2]).max() < 0.02)                    # noqa: E731
        began = pose[0]
        for _ in range(20):
            t, way = t + 1.0, asked(no_turn)
            if way is not None:
                assert back.straight and back.steered
                rolls(-0.02)
            elif pose[0] < began:
                break
        assert way is None and 0.05 < began - pose[0] < 0.15
        rolls(0.10)
    t, way = t + waits, None
    for _ in range(9):
        t, way = t + 1.0, asked(lambda poses, in_a_door, came: True) if way is None else way
    assert way is not None and back.steered == (waits < 50.0) and back.most == pytest.approx(most, abs=0.03)


@pytest.mark.parametrize("turned, in_vain, room, first", [(0.25, 0, True, True), (0.25, 1, True, False), (0.25, 0, False, False), (0.10, 0, True, False)])
def test_a_turn_that_it_has_just_made_it_takes_back_before_it_goes_back(turned, in_vain, room, first):
    """It had come past the handle of a pram and turned by 14 degrees. Then that stood 7 cm straight behind its arm, and the L2 did not let it roll
    (home w2_4, GitHub, 2026-12-30). If the turn does not help either, it steers back to its way at the next try, as before."""

    back = driven(True)
    for i in range(1, round(turned / 0.02) + 1):
        back.drive(-40.0 + 0.1 * i, 0.0, 0.0, 0.3 + 0.02 * i)
    looks, back.in_vain = 0.02 * round(turned / 0.02), in_vain
    free = lambda poses, in_a_door, came: room or np.ptp(poses[:, :2], axis=0).max() > 0.01                          # noqa: E731
    _, way = asks(back, 20, robot=(1.0, 2.0, looks), free=free)
    assert way is not None and (back.turn_to is not None) is first and (not first or back.turn_to == pytest.approx(0.0, abs=0.01))


def test_a_turn_on_the_spot_it_may_take_back_with_as_little_room_as_it_had():
    """Three centimetres from the post of the kitchen door it had turned by 24 degrees, and found no way on. Back again it was not allowed
    (home w1_4, whole software, 2026-12-30). But only through the same places, and only if it has turned here."""

    back, asked = driven(True), []
    for i in range(1, 22):
        back.drive(-40.0 + 0.1 * i, 0.001 * (i % 3), 0.0, 0.3 + 0.02 * i)
    assert back._has_just_turned(-0.42) and back._has_just_turned(-0.20) and not back._has_just_turned(0.20) and not back._has_just_turned(-0.90)
    spot, turn = on_the_floor((1.0, 2.0, 0.42)), np.array([(1.0, 2.0, 0.0)])
    back._free(turn, spot, lambda poses, in_a_door, came: asked.append((poses, came)) or True)
    [(poses, came)] = asked
    assert np.allclose(poses, came) and poses[0, 2] == pytest.approx(0.42) and poses[-1, 2] == pytest.approx(0.0)
    back.drive(-30.0, 0.10, 0.04, 0.72)                                     # 10 cm further on it has not turned
    assert not back._has_just_turned(-0.42)


def test_until_it_goes_back_it_stands_and_does_not_turn_away_from_its_way():
    """The controller turned it towards the path, 39 degrees in those four seconds, as far as the motion gate let it. So askew to its way it
    could not go back, and stood at the wall for good in 6 of 10 calculated drives (2026-12-25)."""

    back, stood = driven(True), []
    for t in range(7):
        way = back.ask(float(t), on_the_floor((1.0, 2.0, 0.0)), wedged=True, on_map=(1.0, 2.0, -0.3))
        stood.append((back.stands_by, way is not None))
    assert stood == [(True, False)] * 4 + [(False, True)] * 3
    for pushed, tries in ((0.2, 0), (0.0, 4)):                              # it knows no way, or has tried it four times: then it may as well turn
        back = driven(True, pushed=pushed)
        back.ask(-1.0, on_the_floor((1.0, 2.0, 0.0)), wedged=True, on_map=(1.0, 2.0, -0.3))
        back.tries = [((1.0, 2.0), None)] * tries
        assert asks(back, 9) == (None, None) and not back.stands_by


def test_while_it_gets_on_straight_ahead_it_neither_stops_nor_goes_back():
    """In a gap of 74 cm beside a shoe rack one answer saw too little room. It stopped there, stood for four seconds, and went back 26 cm,
    although nothing held it (GitHub, 2026-12-25)."""

    def drives(speed, turns):
        back, x = driven(True), 1.0
        for t in range(8):
            x += speed
            back.drive(float(t), (x - 1.0) * math.cos(0.3), (x - 1.0) * math.sin(0.3), 0.3)
            if back.ask(t + 0.1, on_the_floor((x, 2.0, 0.0)), wedged=t > 1, turns=turns, on_map=(1.0, 2.0, -0.3)) is not None or back.stands_by:
                return True
        return False

    assert not drives(0.05, turns=False)
    assert drives(0.0, turns=False) and drives(0.05, turns=True)            # it does not get on, or would turn beside the wall


def test_with_room_to_go_on_it_goes_back_all_the_same_when_it_does_not_get_on():
    """There was room for the next turn, 4.2 cm, but not in every scan of the motion gate. That held it, and it stood there for a minute
    (whole software, 2026-12-25)."""

    t, way = asks(driven(True), 20, wedged=lambda t: False, clear=True)
    assert 4 <= t <= 5 and way[-1, 0] < 0.75
    assert asks(driven(True), 20, wedged=lambda t: False, clear=False) == (None, None)              # somebody stands in front of it
    assert asks(driven(True), 20, wedged=lambda t: False, clear=True, held=True) == (None, None)    # the L2 waits for data
    back = driven(True)
    for t in range(20):                                                                             # it does get on, if slowly
        back.drive(float(t), 0.0, 0.0, 0.3 + 0.02 * t)
        assert back.ask(float(t), on_the_floor((1.0, 2.0, 0.02 * t)), clear=True, on_map=(1.0, 2.0, -0.3)) is None


def test_put_right_while_it_goes_back_it_has_not_left_its_way():
    """The position leapt by 4 cm. It stopped after 6 cm, because it seemed to have left its way, and knew no way any more (calculated
    drive, 2026-12-25). When its wheels have spun, the position is right and the wheels are not: then its way stays where it was."""

    back, here, says = driven(True), (1.0, 2.0, 0.0), (1.0, 2.04, 0.0)
    _, way = asks(back, 20)
    back.put_right(here, says)
    assert np.allclose(back.ask(5.0, on_the_floor(says), wedged=True, on_map=(1.0, 2.04, -0.3)), way + (0.0, 0.04, 0.0))
    back = driven(True)
    asks(back, 20, spinning=True)
    track = list(back.track)
    back.put_right(here, says)
    assert back.going and back.track == track


def test_it_knows_a_place_further_back_from_where_a_way_may_begin():
    """With its nose at a wall the planner finds no way from where it stands. 30 cm further back there is one."""

    there = driven(True, turns=0.04).further_back((1.0, 2.0, -0.3))
    assert there == pytest.approx((0.70, 2.0, 0.0), abs=0.03)
    assert driven(True, pushed=0.2).further_back((1.0, 2.0, -0.3)) is None
    back = WayBack()
    assert back.further_back((0.0, 0.0, 0.0)) is None                       # just switched on
    for i in range(9):
        back.drive(0.1 * i, 0.01 * i, 0.0, 0.0)
    assert back.further_back((0.0, 0.0, 0.0)) is None                       # 8 cm are not worth it
    back = driven(True)
    for i in range(1, 26):                                                  # it has gone back 25 cm: not further and further
        back.drive(-30.0 + i, -0.01 * i * math.cos(0.3), -0.01 * i * math.sin(0.3), 0.3)
    assert back.further_back((1.0, 2.0, -0.3)) is None


def rolls_back(back, now, far):
    for i in range(1, round(100 * far) + 1):
        back.drive(now + 0.2 * i, -0.01 * i * math.cos(0.3), -0.01 * i * math.sin(0.3), 0.3)


def test_after_a_few_centimetres_back_it_still_knows_the_rest_of_its_way():
    """It went back 3 cm beside a wall, something held it for a moment, and it had forgotten the other 27. From then on it stood there for good (home
    w4_2, whole software, GitHub, 2026-12-30). What it has gone back counts: never more than 30 cm from where it was stuck first."""

    for gone, ends in ((0.03, 0.70), (0.12, 0.70), (0.26, 0.70), (0.29, None)):
        back = driven(True)
        t, way = asks(back, 9)
        rolls_back(back, t, gone)
        found = [back.ask(t + 7.0 + k, on_the_floor((1.0 - gone, 2.0, 0.0)), wedged=True, on_map=(1.0, 2.0, -0.3)) for k in range(12)]
        assert found[0] is None or gone < 0.24                              # so far it has come at the first go
        first = next(k for k, way in enumerate(found) if way is None)
        again = next((way for way in found[first:] if way is not None), None)
        assert (again is None) is (ends is None), gone
        if ends is not None:
            assert again[0, 0] == pytest.approx(1.0 - gone) and again[-1, 0] == pytest.approx(ends, abs=0.025) and again[-1, 0] > ends - 0.012
            assert (np.diff(again[:, 0]) < 0.0).all()                       # and not first forwards to where it was stuck


def test_where_the_l2_bars_every_way_on_it_goes_back_at_once():
    assert asks(driven(True), 3, at_once=True)[0] == 0


def test_a_door_that_lies_behind_it_need_not_be_measured_afresh():
    """The edge of a table seemed to be a handle, and so the door to last until 1.4 m behind the wall. There the L2 held the robot beside the table. It
    waited for the door to be measured afresh, which it could not see from there, for this order and the next (home w3_3, GitHub, 2026-12-30)."""

    door = Door(0.4, 2.0, 0.0, 0.88)
    def answers(along, door):
        back = driven(True)
        back.track = [(-20.0 + i, along - 0.8 + 0.05 * i, 0.0, 0.0) for i in range(17)]
        back.place, back.door = (door.x, door.y), door
        spot = Spot((door.x, door.y), door, (along, 0.0, 0.0), fresh=False)
        return back, [back.ask(float(t), spot, on_map=(1.0, 2.0, -0.3)) for t in range(16)]

    back, found = answers(0.6, door)
    first = next(t for t, way in enumerate(found) if way is not None)
    assert 12 <= first <= 14 and found[first][-1, 0] == pytest.approx(0.70, abs=0.03) and np.allclose(found[first][:, 1], 2.0, atol=0.02)
    back, found = answers(0.2, Door(0.8, 2.0, 0.0, 0.70))                   # between its posts nothing else is exact enough
    assert found == [None] * 16 and back.why == "the door has not been measured afresh"


def test_it_counts_how_often_it_began_to_go_back_in_vain():
    """The L2, or the motion gate, holds it there as well. Beside a leaf it began 55 times and never rolled (home w1_4, GitHub, 2026-12-30)."""

    back = driven(True)
    began = [back.ask(float(t), on_the_floor((1.0, 2.0, 0.0)), wedged=True, on_map=(1.0, 2.0, -0.3)) is not None for t in range(41)]
    assert any(began[:6]) and back.in_vain >= 3 and not back.tries[1:]      # those are no tries: it may still go back
    back.drive(41.0, 0.05 * math.cos(0.3), 0.05 * math.sin(0.3), 0.3)
    back.stuck_at = None
    back.ask(41.0, on_the_floor((1.05, 2.0, 0.0)), on_map=(1.0, 2.0, -0.3))
    assert back.in_vain == 0


def test_a_few_centimetres_that_have_not_helped_it_does_not_try_again():
    """Of its 30 cm it had gone back 24. The controller calls the goal reached 15 cm before the end of the path, so it stood. Eight times it tried the rest,
    and in between it told the L2 to let it on only for a moment (home w6_3, whole software, GitHub, 2026-12-30)."""

    for far, again in ((0.06, False), (0.20, True)):
        back = WayBack()
        for k in range(1 + round(far / 0.02)):
            back.drive(0.1 * k, 1.0 - far + 0.02 * k, 2.0, 0.0)
        found = [back.ask(5.0 + t, on_the_floor((1.0, 2.0, 0.0)), wedged=True, on_map=(0.0, 0.0, 0.0)) is not None for t in range(41)]
        first = found.index(True)
        rest = found[first + 4:]
        assert back.in_vain == (1 if not again else back.in_vain) and any(rest) is again, far
        assert again or back.why == "what is left of its way back has not helped"


def test_not_when_it_was_pushed_there_nor_for_a_moment_nor_again_and_again():
    assert asks(driven(True, pushed=0.2), 20) == (None, None)
    assert asks(driven(True), 40, wedged=lambda t: t % 4 != 3) == (None, None)
    back = driven(True)
    back.ask(-1.0, on_the_floor((1.0, 2.0, 0.0)), wedged=True, on_map=(1.0, 2.0, -0.3))
    back.tries = [((1.0, 2.0), None)] * 4
    assert asks(back, 20) == (None, None)


def navigated(long=0.6, askew=0.0, beside=0.0):
    """A robot that has come straight along the x axis of the map to (0, 0), asked every 5 cm on the way, and then has turned a little."""

    back = WayBack()
    for i, x in enumerate(np.arange(-long, 0.001, 0.05)):
        back.drive(float(i), x, 0.0, 0.0)
        back.ask(float(i), on_the_floor((x, 0.0, 0.0)))
    back.drive(float(i) + 0.5, 0.0, 0.0, askew)
    return back, float(i) + 1.0, on_the_floor((0.0, beside, askew))


def test_for_a_straight_run_it_goes_back_at_once_and_only_as_far_as_it_takes():
    back, now, spot = navigated()
    came = back.behind(now, spot)
    assert np.allclose(came[:, 1:], 0.0) and came[0, 0] < 0.0 and came[-1, 0] == pytest.approx(-0.30, abs=0.021)     # from right behind it on
    assert not back.going and back.gone == 0.0                                                                      # it only asked
    way = back.ask(now, spot, free=lambda *_: True, run_up=0.16)
    assert way is not None and back.runs_up and back.steered and way[-1, 0] == pytest.approx(-0.20, abs=0.03)
    for x in np.arange(-0.01, -0.30, -0.01):                                # it has come there: 16 cm
        now += 0.2
        back.drive(now, x, 0.0, 0.0)
        if back.ask(now, on_the_floor((x, 0.0, 0.0)), free=lambda *_: True) is None:
            break
    assert x == pytest.approx(-0.16, abs=0.021) and not back.going


def test_it_knows_no_way_for_a_straight_run_where_it_may_not_go_back():
    for more in (dict(askew=math.radians(40.0)), dict(beside=0.06), dict(long=0.0)):                # it has left its way, or knows none
        back, now, spot = navigated(**more)
        assert len(back.behind(now, spot)) == 0
    back, now, spot = navigated()
    assert len(back.behind(now, spot, lambda *_: False)) == 0 and len(back.behind(now + 100.0, spot)) == 0          # something stands there, or may by now
    back.tries = [((0.1, 0.0), None)] * 3
    assert len(back.behind(now, spot)) == 0                                 # three times at one place; the fourth is for when it is stuck
    back.tries = [((2.0, 0.0), None)] * 3
    assert len(back.behind(now, spot)) > 5


def test_wedged_in_at_a_door_to_which_somebody_drove_it_it_goes_back_as_well():
    """It has not navigated there, so it knows no way relative to that door, only what its wheels have told."""

    back, door = driven(True), Door(1.8, 2.0, 0.0, 0.68)
    spot = Spot((1.8, 2.0), door, (-0.8, 0.0, 0.0))
    found = [back.ask(float(t), spot, wedged=True, on_map=(1.0, 2.0, -0.3)) for t in range(7)]
    way = next(way for way in found if way is not None)
    assert np.allclose(way[0, :2], (1.0, 2.0)) and way[-1, 0] == pytest.approx(0.70, abs=0.03)


def test_a_hand_that_carries_is_that_of_the_model():
    outline = [tuple(p) for p in SHAPE["carrying_hands"]["outline"]]
    assert set(w.HAND[3:]) <= set(outline) and max(x for x, _ in w.HAND) == max(x for x, _ in outline)
    assert len(w.CARRYING_STARTS) == len(w.STARTS)                      # the hand belongs to its arm, so ``least`` has the same parts
    assert max(np.hypot(*w.CARRYING.T)) + GATE < Limits().turning_radius + Limits().margin + 0.001


def test_with_a_hand_ahead_it_needs_more_room_in_front():
    here, wall_ahead = np.array([[0.0, 0.0, 0.0]]), wall((0.24, -1.0), (0.24, 1.0))
    room, longer = (w.Room(wall_ahead, 0.0, 0.0, hands) for hands in (False, True))
    assert room.parts(here).min() == pytest.approx(0.24 - 0.1094, abs=0.003) and longer.parts(here).min() == pytest.approx(0.24 - 0.214, abs=0.003)
