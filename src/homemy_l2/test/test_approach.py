"""The way to a table and back, with an ideal robot and a measured edge. The whole chain runs in tools/lidar_study."""

import math

import numpy as np
import pytest
from conftest import BODY_MODEL

from homemy_l2.approach import OUTWARD, ApproachLimits, TableApproach, wrap
from homemy_l2.approach import SHOULDER as J1_BESIDE
from homemy_l2.drive import VirtualRobot, _rolled
from homemy_l2.edge import Edge, EdgeFinder
from homemy_l2.robot_model import RobotModel, load_body
from homemy_l2.scene import Boxes, table

STEP = 0.05
SHOULDER = J1_BESIDE + OUTWARD          # m, there the robot's centre stands beside the object


class World:
    """The edge lies at x = 0, the table behind it. The robot follows every command after a short delay."""

    def __init__(self, x, y=0.0, yaw_deg=0.0, height=0.75, noise=0.004, seed=0, arm="rechts", object_at=(0.15, 0.0)):
        self.at, self.now, self.height, self.noise = (x, y, math.radians(yaw_deg)), 0.0, height, noise
        self.rng, self.seen, self.waiting = np.random.default_rng(seed), True, [(0.0, 0.0)] * 4
        self.approach, self.blocked, self.way_back = TableApproach(object_at, arm), False, 9.0
        self.fastest, self.sees_deg, self.clouds = 0.0, 180.0, True

    def edge(self, view):
        x, _, yaw = view
        return Edge(-x / math.cos(yaw) + self.rng.normal(0, self.noise), -yaw + self.rng.normal(0, math.radians(0.7)), self.height,
                    0.6, -0.6, 0.004, 0.01, 0.002)

    def run(self, seconds, until=lambda a: a.done):
        for i in range(round(seconds / STEP)):
            self.now += STEP
            if i % 2 == 0 and self.clouds:
                view = self.approach.view(self.at)
                seen = self.seen and abs(math.degrees(wrap(self.at[2]))) < self.sees_deg
                self.approach.on_edge(self.now - 0.1, view, *((self.edge(view), "") if seen else (None, "nothing there")))
            self.waiting.append(self.approach.update(self.now, self.at))
            v, w = self.waiting.pop(0)
            if self.blocked or (v < 0 and self.way_back <= 0):
                v = w = 0.0
            self.way_back += v * STEP
            self.fastest = max(self.fastest, abs(v))
            self.at = _rolled(self.at, v * STEP, w * STEP)
            assert -self.at[0] > 0.24, "too close"
            if until(self.approach):
                break
        return self.approach.state


@pytest.mark.parametrize("x, y, yaw", [(-1.3, 0.0, 0), (-1.6, 0.2, 15), (-1.0, -0.2, -15), (-1.2, 0.1, 45), (-0.75, 0.2, 0),
                                       (-0.65, -0.15, 10), (-1.5, -0.5, 0), (-0.9, 0.0, -60)])
@pytest.mark.parametrize("arm, shoulder", [("rechts", -SHOULDER), ("links", SHOULDER)])
def test_stands_square_at_the_right_place(x, y, yaw, arm, shoulder):
    world = World(x, y - shoulder, yaw, arm=arm)
    assert world.run(90) == "stands at the table", world.approach.history
    x, y, yaw = world.at
    assert -x == pytest.approx(0.28, abs=0.015) and abs(math.degrees(yaw)) < 2
    assert y + shoulder == pytest.approx(0.0, abs=0.05)             # the object is in the middle of the grasp region
    assert world.fastest <= 0.12                                    # the chain behind it lets no more through


@pytest.mark.parametrize("yaw", [72, -100, 180])
def test_turns_to_the_table_first_if_it_was_left_standing_askew(yaw):
    """Navigation reported its arrival up to 73 degrees askew (whole simulation, 2026-12-24): from there the edge cannot be seen."""
    world = World(-1.0, SHOULDER + 0.1, yaw)
    world.sees_deg = 45.0
    assert world.run(90) == "stands at the table", world.approach.history
    assert -world.at[0] == pytest.approx(0.28, abs=0.015) and world.approach.tries == 0
    world = World(-1.0, SHOULDER + 0.1, yaw)
    world.sees_deg, world.blocked = 45.0, True
    assert world.run(90) == "gave up" and "turn" in world.approach.why and not world.approach.unseen


def test_through_sensor_filter_and_protection_to_the_table_and_back():
    """Every part is the real one but for sensors and drive; far more cases: tools/lidar_study/tischanfahrt.py."""
    robot = VirtualRobot(RobotModel(load_body(BODY_MODEL), None), table(0.0), Boxes(table(0.0)), {}, x=-1.0, drift=(0.02, -0.02))
    a, finder = TableApproach((0.15, 0.1), arm=None), EdgeFinder()

    def on_surroundings(stamp, points, where):
        view = a.view(where)
        a.on_edge(stamp, view, *finder.add(stamp, points, where, view))

    robot.on_surroundings = on_surroundings
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]

    def run(seconds):
        end = robot.now + seconds
        while not a.done and robot.now < end:
            v, w = a.update(robot.now, robot.believed)
            for _ in range(10):
                robot.step(v, w)
            assert robot.gap(coarse=True) > 0.03
        return a.state

    assert run(30) == "stands at the table", a.history
    assert -robot.x == pytest.approx(0.28, abs=0.015) and abs(math.degrees(robot.yaw)) < 2
    assert robot.y == pytest.approx(0.1, abs=0.05) and not robot.latch.closed
    a.leave(robot.now)
    assert run(15) == "is away" and -robot.x == pytest.approx(0.68, abs=0.03)


def test_goes_back_until_it_can_turn():
    world = World(-1.2, SHOULDER)
    world.run(60)
    world.approach.leave(world.now)
    assert world.run(30) == "is away" and -world.at[0] == pytest.approx(0.68, abs=0.02)
    world = World(-1.2, SHOULDER)
    world.run(60)
    world.way_back = 0.34                                           # that is all it may go back
    world.approach.leave(world.now)
    assert world.run(30) == "is away" and -world.at[0] == pytest.approx(0.62, abs=0.02)
    world = World(-1.2, SHOULDER)
    world.run(60)
    world.way_back = 0.10
    world.approach.leave(world.now)
    assert world.run(90) == "gave up" and "way back" in world.approach.why


@pytest.mark.parametrize("away", [0.0, 6.0])
def test_leaves_a_table_that_it_only_remembers(away):
    """The program was restarted while the robot stood at the table. away: m along the edge from there to the origin of the
    odometry. From the hall it was so far that the robot did not know its table any more (whole simulation, 2026-12-24)."""
    world = World(-1.2, SHOULDER + away, object_at=(0.15, away))
    assert not world.approach.too_close_to_turn(world.at)           # no edge seen yet
    world.run(60)
    assert world.approach.too_close_to_turn(world.at)
    world.approach = TableApproach.at_known_edge(*world.approach.edge())
    assert world.approach.too_close_to_turn(world.at)
    world.approach.leave(world.now)
    assert world.run(30) == "is away" and -world.at[0] == pytest.approx(0.68, abs=0.02)
    assert not world.approach.too_close_to_turn(world.at)


@pytest.mark.parametrize("x, yaw, height, there", [
    (-0.28, 0, 0.75, True), (-0.45, 20, 0.75, True), (-0.28, 0, 0.90, True), (-0.55, 0, 0.75, False), (-0.28, 0, None, False)])
def test_looks_whether_it_stands_at_a_table(x, yaw, height, there):
    """After a restart nobody knows. A worktop counts as well. From 0.50 m on it can turn. height None: nothing is ahead."""
    world = World(x, 0.0, yaw, height=height)
    world.seen, world.approach = height is not None, TableApproach.at_unknown_place(world.at)
    world.run(3, lambda a: a.done or a.state == "goes back")
    assert world.approach.state == ("goes back" if there else "is away") and world.now < 0.6
    if there:
        assert world.approach.edge()[0] == pytest.approx(0.0, abs=0.02)
        assert world.run(30) == "is away" and -world.at[0] == pytest.approx(0.68, abs=0.02)


def test_without_any_cloud_it_does_not_look_for_long():
    a, here = TableApproach.at_unknown_place((0.0, 0.0, 0.0)), (0.0, 0.0, 0.0)
    for i in range(30):
        a.on_edge(0.1 * i, here, None, "waiting for clouds and odometry")
        assert a.update(0.1 * i, here) == (0.0, 0.0) and not a.done
    a.update(3.1, here)
    assert a.state == "is away"


@pytest.mark.parametrize("x, way_back, ends", [(-0.28, 0.0, "gave up"), (-0.28, 0.25, "is away"), (-0.48, 0.0, "is away")])
def test_tries_to_turn_if_it_cannot_go_far_back_from_a_table_it_did_not_know(x, way_back, ends):
    """The latch lets it go back only on its own way, and forgets that in a restart. With hanging arms 0.47 m are enough."""
    world = World(x)
    world.way_back, world.approach = way_back, TableApproach.at_unknown_place(world.at)
    assert world.run(90) == ends


@pytest.mark.parametrize("at, close", [
    ((-0.28, 0.0, 0), True), ((-0.55, 0.3, 40), True), ((-0.65, 0.0, 0), False), ((-0.3, 2.0, 0), False),
    ((-0.3, 0.0, 180), False), ((0.9, 0.0, 180), False)])
def test_knows_whether_turning_would_touch_the_table(at, close):
    x, y, yaw = at
    assert TableApproach.at_known_edge(0.0, 0.0, 0.0).too_close_to_turn((x, y, math.radians(yaw))) == close
    assert TableApproach.at_known_edge(0.0, 0.0, 7.0).too_close_to_turn((x, y + 7.0, math.radians(yaw))) == close


@pytest.mark.parametrize("change, why", [
    (dict(seen=False), "nothing there"), (dict(height=0.90), "0.90 m high"), (dict(height=0.45), "0.45 m high")])
def test_gives_up_without_an_edge_that_it_can_use(change, why):
    world = World(-1.2, SHOULDER)
    vars(world).update(change)
    assert world.run(30) == "gave up" and why in world.approach.why and world.approach.unseen
    assert world.at[:2] == (-1.2, SHOULDER)                         # it has not moved


def test_waits_while_the_edge_or_the_way_is_missing_and_goes_on():
    for trouble in (dict(seen=False), dict(blocked=True)):
        world = World(-1.3, SHOULDER)
        world.run(4)
        vars(world).update(trouble)
        world.run(40)
        assert world.approach.state == "drives to the table"
        before = world.at[0]
        world.run(1)
        assert world.at[0] == pytest.approx(before, abs=0.001)
        world.seen, world.blocked = True, False
        assert world.run(60) == "stands at the table"


@pytest.mark.parametrize("state", ["looks for the edge", "drives to the table", "checks the place", "creeps to the table"])
def test_waits_while_the_l2_or_the_position_is_missing_in_every_state(state):
    """The L2 restarts itself when its head is blocked, and may need two minutes to warm up. After 10 s the order was over with
    "no edge", though the robot stood right in front of the table (2026-12-26)."""
    for missing in ("clouds", "position"):
        world = World(-1.2, SHOULDER)
        world.run(60, until=lambda a: a.state == state)
        if state == "creeps to the table":
            world.run(1)
        if missing == "clouds":
            world.clouds = False
            world.run(150, until=lambda a: world.approach.done)
            world.clouds = True
        else:
            world.now += 50.0                           # the node asks nothing then
        assert not world.approach.done and world.run(60) == "stands at the table", (missing, world.approach.history)


def test_gives_up_when_the_l2_does_not_come_back():
    world = World(-1.2, SHOULDER)
    world.run(3)
    world.clouds = False
    assert world.run(170) == "drives to the table" and world.run(15) == "gave up"
    assert world.approach.why == "the L2 is missing" and not world.approach.unseen


def test_gives_up_when_something_stays_in_the_way():
    world = World(-1.3, SHOULDER)
    world.run(4)
    world.blocked = True
    assert world.run(90) == "gave up" and "in the way" in world.approach.why and not world.approach.unseen


def test_goes_sideways_along_the_edge_if_it_cannot_go_back():
    world = World(-0.9, SHOULDER)
    world.run(60, until=lambda a: a.state == "checks the place")
    x, y, yaw = world.at
    world.at, world.way_back = (x, y + 0.15, yaw), 0.0              # it stands 15 cm beside its line
    assert world.run(120) == "stands at the table", world.approach.history
    assert world.approach.tries == 1 and world.at[1] - SHOULDER == pytest.approx(0.0, abs=0.08)


def test_the_last_centimetres_hold_the_stop_zone():
    """The monitor may hold it a little before the place: within the range of the arm that is good enough."""
    world = World(-1.0, SHOULDER)
    world.run(60, until=lambda a: a.state == "creeps to the table" and -world.at[0] < 0.292)
    world.blocked = True
    assert world.run(20) == "stands at the table" and 0.25 < -world.at[0] < 0.30


def test_one_wrong_edge_does_not_move_the_table():
    world = World(-1.2, SHOULDER)
    world.run(3)
    before = world.approach.errors(world.at)
    world.approach.on_edge(world.now, world.at, Edge(0.4, math.radians(30), 0.75, 0.6, -0.6, 0.004, 0.01, 0.002))
    world.approach.on_edge(world.now, world.at, Edge(0.9, 0.0, 0.75, 0.6, -0.6, 0.004, 0.01, 0.002))
    assert world.approach.errors(world.at) == pytest.approx(before, abs=0.01)


class Slipped(World):
    """From some moment on the odometry is turned by this angle against the truth, around the place where that happened."""

    def __init__(self, *args, turned_deg, **more):
        super().__init__(*args, **more)
        self.turned, self.around = math.radians(turned_deg), None

    def _moved(self, place, by):
        (x0, y0), (x, y, yaw), c, s = self.around, place, math.cos(by), math.sin(by)
        return x0 + c * (x - x0) - s * (y - y0), y0 + s * (x - x0) + c * (y - y0), yaw + by

    def run(self, seconds, until=lambda a: a.done):
        for i in range(round(seconds / STEP)):
            self.now += STEP
            here = self._moved(self.at, self.turned) if self.around else self.at
            if i % 2 == 0:
                view = self.approach.view(here)
                really = self._moved(view, -self.turned) if self.around else view
                sees = abs(math.degrees(really[2])) < 45
                self.approach.on_edge(self.now - 0.1, view, *((self.edge(really), "") if sees else (None, "nothing there")))
            v, w = self.approach.update(self.now, here)
            self.at = _rolled(self.at, v * STEP, w * STEP)
            if until(self.approach):
                break
        return self.approach.state


@pytest.mark.parametrize("turned", [20, -31])
@pytest.mark.parametrize("where", [-0.9, -0.38])
def test_sees_the_table_again_after_its_wheels_have_slipped(turned, where):
    """At the edge of a carpet the odometry turned by 31 degrees (simulation, 2026-12-23)."""
    world = Slipped(-1.3, SHOULDER, turned_deg=turned)
    world.run(60, until=lambda a: world.at[0] > where)
    world.around, since = world.at[:2], world.now
    world.run(3, until=lambda a: a.done or a.track.seen[-1][0] > since)
    assert world.now - since < 1.0
    world.run(60)
    # The place on the table came from the map, and by the odometry it lies somewhere else now. Square to the edge it is.
    assert world.approach.state == "stands at the table", world.approach.history
    assert -world.at[0] == pytest.approx(0.28, abs=0.02) and abs(math.degrees(world.at[2])) < 3


def test_looks_at_the_object_first_and_then_square_to_the_edge():
    a = TableApproach((0.15, 0.0), limits=ApproachLimits())
    assert a.view((-1.0, 1.15, 2.0)) == pytest.approx((-1.0, 1.15, -math.pi / 4))
    world = World(-1.2, SHOULDER + 0.3, 30)
    world.run(1)
    x, y, yaw = world.approach.view(world.at)
    assert x == pytest.approx(world.at[0], abs=0.02) and y == pytest.approx(SHOULDER, abs=0.02) and abs(wrap(yaw)) < 0.03
