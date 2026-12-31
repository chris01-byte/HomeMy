"""The way to a table and back, with an ideal robot and a measured edge. The whole chain runs in tools/lidar_study."""

import math
from dataclasses import replace

import numpy as np
import pytest
from conftest import ARM_URDF, BODY_MODEL

from homemy_l2 import approach
from homemy_l2.approach import OUTWARD, ApproachLimits, TableApproach, wrap
from homemy_l2.approach import SHOULDER as J1_BESIDE
from homemy_l2.drive import VirtualRobot, _rolled
from homemy_l2.edge import Edge, EdgeFinder
from homemy_l2.robot_model import ArmModel, HeldObject, RobotModel, load_body
from homemy_l2.scene import Boxes, room, table
from homemy_l2.space import WIDE

STEP = 0.05
SHOULDER = J1_BESIDE + OUTWARD          # m, there the robot's centre stands beside the object


def arm_rule(height, depth, away=None):
    """As that of the arm (roboterarm_planning/standplatz.py): the higher the surface, the further away, and less deep."""
    if away is not None:                    # further away it reaches less deep
        return away if 0.04 <= depth <= 0.28 - (away - 0.28) else None
    reach = np.interp(height, (0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.91, 0.95), (0.16, 0.20, 0.24, 0.28, 0.28, 0.28, 0.24, 0.20, 0.20))
    away = 0.28 if height <= 0.755 else 0.31 if height <= 0.805 else 0.40 if height <= 0.855 else 0.43
    return None if not 0.04 <= depth <= reach else away - 0.03 * (depth >= 0.16 and away >= 0.40)


def rule_to_put_down(height, depth, away=None):
    """As that of the arm (abstellen in the same file): one distance for every height, and only the first centimetres behind the edge."""
    return 0.42 if not away and 0.60 <= height <= 0.95 and 0.05 <= depth <= 0.14 else None


class World:
    """The edge lies at x = 0, the table behind it. The robot follows every command after a short delay."""

    def __init__(self, x, y=0.0, yaw_deg=0.0, height=0.75, noise=0.004, seed=0, arm="rechts", object_at=(0.15, 0.0), rule=None, puts_down=False):
        self.at, self.now, self.height, self.noise = (x, y, math.radians(yaw_deg)), 0.0, height, noise
        self.rng, self.seen, self.waiting = np.random.default_rng(seed), True, [(0.0, 0.0)] * 4
        self.approach, self.blocked, self.way_back = TableApproach(object_at, arm, rule=rule, puts_down=puts_down), False, 9.0
        self.fastest, self.sees_deg, self.clouds, self.sees_top, self.bent = 0.0, 180.0, True, 9.0, 0.0
        self.table, self.wrong = None, 0.0  # (x, y, radius) of a round one instead; share of the clouds that take it for the other kind
        self.chairs = []                    # points (x, y) in front of a round one
        self.came = None                    # (rad, m): it had come straight on so far, and then turned so far on the spot

    def edge(self, view):
        """From further away than sees_top only the front of the worktop, a little less exactly."""
        x, y, yaw = view
        wrong = self.wrong > 0 and self.rng.random() < self.wrong
        if wrong != (self.table is not None):
            cx, cy, radius = self.table or (0.75, y, 0.75)
            ahead, across = math.cos(yaw) * (cx - x) + math.sin(yaw) * (cy - y), math.cos(yaw) * (cy - y) - math.sin(yaw) * (cx - x)
            smaller, noise = self.rng.uniform(0.0, 0.05), self.rng.normal(0, self.noise, 2)     # its middle and its radius are wrong together
            return Edge(ahead - radius + noise[0], 0.0, self.height, 0.6, -0.6, 0.004, 0.01, 0.002, True, radius - smaller, across + 2 * noise[1],
                        not any(self.in_front(chair, view, ahead - radius) for chair in self.chairs))
        if self.table:                      # single clouds show a round one straight, each in another direction
            return Edge(self.before() + 0.02, self.rng.uniform(-0.3, 0.3), self.height, 0.6, -0.6, 0.004, 0.01, 0.002)
        top = -x < self.sees_top
        yaw += self.bent * (-x > 0.6)
        return Edge(-x / math.cos(yaw) + self.rng.normal(0, self.noise) + 0.01 * (not top), -yaw + self.rng.normal(0, math.radians(0.7)),
                    self.height, 0.6, -0.6, 0.004, 0.01, 0.002, top)

    @staticmethod
    def in_front(chair, view, edge):
        """Does it stand in the way of the robot, as the edge finder sees it? More than 12 cm in front of the edge."""
        (x, y, yaw), (cx, cy) = view, chair
        c, s = math.cos(yaw), math.sin(yaw)
        return 0.25 < c * (cx - x) + s * (cy - y) < edge - 0.12 and abs(c * (cy - y) - s * (cx - x)) < 0.40

    def before(self):
        """m from the robot's centre to the edge, at a round table to its nearest point."""
        return math.dist(self.at[:2], self.table[:2]) - self.table[2] if self.table else -self.at[0]

    def stands(self):
        """(m to the edge of a round table, m that the object lies behind it, and beside the robot's centre): square to the robot."""
        (x, y, yaw), (cx, cy, radius), (ox, oy) = self.at, self.table, self.approach.object_at
        c, s = math.cos(yaw), math.sin(yaw)
        edge = c * (cx - x) + s * (cy - y) - radius
        return edge, c * (ox - x) + s * (oy - y) - edge, c * (oy - y) - s * (ox - x)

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
            if self.came and v < 0:         # the latch takes its own way back: first it turns
                (turned, way), step = self.came, 0.2 * STEP
                v, w = (0.0, -math.copysign(min(0.2, abs(turned) / STEP), turned)) if turned else (v if way > 0 else 0.0, 0.0)
                self.came = turned - math.copysign(min(step, abs(turned)), turned), way + v * STEP
            self.way_back += v * STEP
            self.fastest = max(self.fastest, abs(v))
            self.at = _rolled(self.at, v * STEP, w * STEP)
            assert self.before() > 0.24, "too close"
            if until(self.approach):
                break
        return self.approach.state


def test_a_table_is_straight_although_some_clouds_show_it_round():
    for seed in range(4):
        world = World(-1.3, SHOULDER, seed=seed)
        world.wrong = 0.3
        assert world.run(90) == "stands at the table" and not world.approach.is_round, world.approach.history
        assert -world.at[0] == pytest.approx(0.28, abs=0.015) and abs(math.degrees(world.at[2])) < 2


def round_world(x, y, yaw, radius, beside, rim=0.12, arm="rechts", rule=arm_rule, **kwargs):
    """The nearest point of the table lies at (0, 0). The object lies rim behind the edge, so many degrees beside the way there."""
    away, beside = radius - rim, math.radians(beside)
    object_at = radius - away * math.cos(beside), away * math.sin(beside)
    world = World(x, y + object_at[1] + (SHOULDER if arm == "rechts" else -SHOULDER), yaw, object_at=object_at, arm=arm, rule=rule, **kwargs)
    world.table = radius, 0.0, radius
    return world


def axle(world):
    x, y, yaw = world.at
    return x + approach.AXLE * math.cos(yaw), y + approach.AXLE * math.sin(yaw)


@pytest.mark.parametrize("radius", [0.30, 0.50, 0.75])
@pytest.mark.parametrize("x, y, yaw, beside", [(-1.3, 0.0, 0, 0), (-1.5, 0.2, 15, 20), (-1.0, -0.2, -15, -20), (-0.9, 0.05, 50, 0), (-0.75, 0.2, 0, 10)])
@pytest.mark.parametrize("arm", ["rechts", "links"])
def test_only_turns_and_goes_straight_on_to_a_round_table(radius, x, y, yaw, beside, arm):
    """Its edge is square to every direction, so the robot takes that in which it need not go sideways."""
    world, way = round_world(x, y, yaw, radius, beside, arm=arm), []
    (x0, y0), shoulder = axle(world), -SHOULDER if arm == "rechts" else SHOULDER
    assert world.run(90, until=lambda a: a.done or way.append((world.before(), world.at[2]))) == "stands at the table", world.approach.history
    edge, deep, across = world.stands()
    assert edge == pytest.approx(0.28, abs=0.015) and across == pytest.approx(shoulder, abs=0.06) and 0.04 < deep < 0.28
    assert world.approach.tries == 0 and last_turn(way) > 0.66 and world.fastest <= 0.12
    (x1, y1), turned = axle(world), world.at[2]
    assert [why for _, state, why in world.approach.history if state == "drives to the table"][0].startswith("it is round, ")
    assert abs(math.cos(turned) * (y1 - y0) - math.sin(turned) * (x1 - x0)) < 0.06          # all the way on one line
    world.approach.leave(world.now)
    assert world.run(30) == "is away" and world.stands()[0] == pytest.approx(0.68, abs=0.02)


def middle_beside(world):
    """deg that the middle of the round table lies to the left of the object, seen as the robot stands."""
    (cx, cy, _), (ox, oy) = world.table, world.approach.object_at
    return math.degrees(wrap(math.atan2(cy - oy, cx - ox) - world.at[2]))


@pytest.mark.parametrize("beside", [-35, 35])
def test_goes_around_a_round_table_as_far_as_the_arm_reaches(beside):
    """Straight ahead of where it begins the object lies 32 cm behind the edge, and the arm reaches 28 cm."""
    world = round_world(-1.3, 0.0, 0, 0.75, beside, rim=0.23)
    assert world.approach.object_at[0] == pytest.approx(0.324, abs=0.001)
    assert world.run(120) == "stands at the table" and world.approach.tries == 0, world.approach.history
    edge, deep, across = world.stands()
    assert edge == pytest.approx(0.28, abs=0.015) and across == pytest.approx(-SHOULDER, abs=0.05) and 0.23 < deep < 0.27


@pytest.mark.parametrize("arm, beside, off", [("rechts", 60, -25), ("rechts", -60, 40), ("links", -60, 25), ("links", 60, -40),
                                              ("rechts", 20, -20), ("links", 35, -35)])
def test_goes_around_a_round_table_until_the_arm_sees_where_its_hand_passes(arm, beside, off):
    """Outward of the object the edge may go back less than inward: the hand comes from inside. If it is well as it is, it goes straight on."""
    world = round_world(-1.3, 0.0, 0, 0.5, beside, arm=arm)
    assert world.run(120) == "stands at the table" and world.approach.tries == 0, world.approach.history
    assert middle_beside(world) == pytest.approx(off, abs=6) and world.stands()[0] == pytest.approx(0.28, abs=0.015)


@pytest.mark.parametrize("x", [-0.70, -0.62])
@pytest.mark.parametrize("arm, beside", [("rechts", -75), ("links", 75)])
def test_goes_back_first_if_it_is_too_close_to_go_around(x, arm, beside):
    world = round_world(x, 0.0, 0, 0.5, beside, arm=arm)
    assert world.run(60) == "stands at the table" and world.approach.tries == 1, world.approach.history
    assert [why for _, state, why in world.approach.history if state == "goes back to try again"] == ["too close to go around the table"]
    assert middle_beside(world) == pytest.approx(math.copysign(40, -beside), abs=7)


@pytest.mark.parametrize("x, beside", [(-0.70, -75), (-0.62, -50)])
def test_does_without_more_room_if_it_cannot_go_back(x, beside):
    """Nothing is free behind it. It goes around as far as it can, and does not wait for long."""
    world = round_world(x, 0.0, 0, 0.5, beside)
    world.way_back = 0.0
    assert world.run(90) == "stands at the table" and world.now < 60, world.approach.history
    assert world.stands()[0] == pytest.approx(0.28, abs=0.015) and world.stands()[1] < 0.30


@pytest.mark.parametrize("arm", ["rechts", "links"])
@pytest.mark.parametrize("radius, beside", [(0.30, 25), (0.50, -30), (0.50, 38), (0.75, 20), (0.75, -38)])
def test_goes_towards_the_middle_if_the_arm_did_not_get_the_object(arm, radius, beside):
    """The next order comes 0.68 m before the edge. From there it goes further back, and around the table."""
    world = round_world(-1.3, 0.0, 0, radius, beside, arm=arm)
    assert world.run(90) == "stands at the table", world.approach.history
    world.approach.leave(world.now)
    assert world.run(30) == "is away" and world.stands()[0] == pytest.approx(0.68, abs=0.02)
    world.approach = TableApproach(world.approach.object_at, arm, rule=arm_rule)
    world.approach.again = True
    assert world.run(90) == "stands at the table" and world.approach.tries <= 1, world.approach.history
    edge, deep, across = world.stands()
    assert abs(middle_beside(world)) < 12 and edge == pytest.approx(0.28, abs=0.015) and 0.09 < deep < 0.16
    assert across == pytest.approx(-SHOULDER if arm == "rechts" else SHOULDER, abs=0.06)


@pytest.mark.parametrize("arm, chair", [("rechts", 50), ("links", -50), ("rechts", 35)])
def test_comes_to_a_round_table_beside_a_chair(arm, chair):
    """In the first direction its back stands in front of the edge. Around a round table there are others."""
    world = round_world(-1.3, 0.0, 0, 0.5, 0, arm=arm)
    middle = 0.5 - 0.85 * math.cos(math.radians(chair)), 0.85 * math.sin(math.radians(chair))
    world.chairs = [(middle[0] + 0.21 * along * math.sin(math.radians(chair)), middle[1] + 0.21 * along * math.cos(math.radians(chair)))
                    for along in (-1, -0.5, 0, 0.5, 1)]
    view = *world.at[:2], 0.0
    assert any(world.in_front(point, view, 1.3) for point in world.chairs)
    assert world.run(60) == "stands at the table" and world.approach.tries == 0, world.approach.history
    edge, deep, across = world.stands()
    assert not any(world.in_front(point, world.at, edge) for point in world.chairs) and 0.04 < deep < 0.28
    assert edge == pytest.approx(0.28, abs=0.015) and across == pytest.approx(-SHOULDER if arm == "rechts" else SHOULDER, abs=0.06)
    assert 5 < abs(math.degrees(world.at[2])) < 50


def test_goes_straight_on_if_somebody_stands_in_front_of_all_other_sides():
    """The same order again does not always mean that the arm failed: some minutes later somebody may want another cup from there. The other
    sides are better for the arm, but a chair stands there, and here it has just stood."""
    world = round_world(-0.68, 0.0, 0, 0.75, 31, rim=0.17, height=0.65)
    world.approach.again, world.chairs = True, [(0.0, 0.92), (-0.09, 0.90), (-0.25, 1.02), (-0.40, 1.10), (-0.55, 1.20), (-0.70, 1.30)]
    assert world.run(60) == "stands at the table", world.approach.history
    assert world.now > 3 and abs(math.degrees(world.at[2])) < 3 and world.stands()[0] == pytest.approx(0.28, abs=0.015)


def test_waits_until_somebody_has_gone_from_a_round_table_but_not_for_long():
    for goes, ends in ((5.0, "stands at the table"), (99.0, "gave up")):
        world = round_world(-1.3, 0.0, 0, 0.5, 0)
        world.chairs = [(-0.5, 0.1 * y) for y in range(-20, 21)]            # nobody comes past there
        world.run(goes, until=lambda a, world=world: a.done)
        world.chairs, before = [], world.at
        assert world.run(60) == ends
        assert goes < 9 or (world.at == before and world.approach.unseen and world.approach.why == "something stands in front of the edge")


@pytest.mark.parametrize("x", [-0.68, -1.3])
def test_goes_around_a_round_table_only_as_far_as_it_has_room(x):
    """0.68 m before the edge is where /table_leave ends. The object lies on the far side: it says so at the first stop and tries nothing else."""
    world, way = round_world(x, 0.0, 0, 0.5, 150), []
    assert world.run(120, until=lambda a: a.done or way.append((world.before(), world.at[2]))) == "gave up", world.approach.history
    assert world.approach.out_of_reach and world.approach.tries == 0 and 45 < abs(math.degrees(world.at[2])) < 75
    assert last_turn(way) > 0.60                    # closer to the table it does not turn


def test_says_at_a_round_table_that_the_arm_does_not_reach_its_middle():
    world = round_world(-1.3, 0.0, 0, 0.6, 0, rim=0.6)
    assert world.run(60) == "gave up" and world.approach.out_of_reach and "60 cm behind the edge, the arm reaches 28 cm" in world.approach.why
    assert world.stands()[0] == pytest.approx(0.50, abs=0.02)


@pytest.mark.parametrize("seed", range(6))
def test_a_table_is_round_although_some_clouds_show_it_straight(seed):
    """Each in another direction. Four of those were enough to set off, and it wandered about in front of the table for minutes
    (calculated, 2026-12-28)."""
    world = round_world(-1.3, 0.0, 0, 0.5, 10, seed=seed)
    world.wrong = 0.3
    assert world.run(90) == "stands at the table" and world.approach.is_round, world.approach.history
    assert world.stands()[0] == pytest.approx(0.28, abs=0.015) and world.approach.tries == 0


@pytest.mark.parametrize("is_round", [True, False])
def test_looks_again_if_it_has_taken_the_table_for_the_other_kind(is_round):
    """The first clouds were wrong, all of them."""
    world = round_world(-1.3, 0.0, 0, 0.5, 10) if is_round else World(-1.3, SHOULDER)
    world.wrong = 1.0
    assert world.run(9, until=lambda a: a.state == "drives to the table") == "drives to the table" and world.approach.is_round != is_round
    world.wrong = 0.0
    assert world.run(90) == "stands at the table" and world.approach.is_round == is_round, world.approach.history
    assert (world.stands()[0] if is_round else world.before()) == pytest.approx(0.28, abs=0.015) and world.approach.tries == 0


@pytest.mark.parametrize("yaw", [0, 12])
def test_leaves_a_round_table_that_it_does_not_know(yaw):
    """After a restart: straight back, whatever its direction is. And it remembers the line in front of it as any other edge."""
    world = World(-0.28, 0.25, yaw)
    world.table = 0.5, 0.0, 0.5
    world.approach = TableApproach.at_unknown_place(world.at)
    begun = world.stands()[0]
    assert world.run(3, lambda a: a.done or a.state == "goes back") == "goes back" and world.now < 0.6
    assert world.approach.edge()[0] == pytest.approx(math.radians(yaw)) and world.approach.errors(world.at)[0] == pytest.approx(begun, abs=0.01)
    assert world.run(30) == "is away" and world.stands()[0] == pytest.approx(0.68, abs=0.02) and world.at[2] == pytest.approx(math.radians(yaw), abs=0.01)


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


@pytest.mark.parametrize("height, depth, away", [
    (0.55, 0.10, 0.28), (0.75, 0.10, 0.28), (0.79, 0.12, 0.31), (0.85, 0.10, 0.40), (0.85, 0.18, 0.37), (0.92, 0.10, 0.43), (0.92, 0.18, 0.40)])
def test_stands_as_far_from_every_surface_as_its_arm_wants(height, depth, away):
    """From a worktop it is only 15 cm down from the shoulder, and what stands close would be at the elbow."""
    world = World(-1.2, SHOULDER + 0.1, 10, height=height, object_at=(depth, 0.0), rule=arm_rule)
    assert world.run(90) == "stands at the table", world.approach.history
    assert -world.at[0] == pytest.approx(away, abs=0.015) and abs(math.degrees(world.at[2])) < 2
    assert f"{100 * height:.0f} cm high" in world.approach.why
    assert f"shall stand {100 * away:.0f} cm from it" in [why for _, state, why in world.approach.history if state == "creeps to the table"]
    world.approach.leave(world.now)
    assert world.run(30) == "is away" and -world.at[0] == pytest.approx(0.68, abs=0.02)


@pytest.mark.parametrize("x, y, yaw", [(-1.2, 0.0, 0), (-0.85, 0.2, 15), (-1.0, -0.2, -15), (-1.3, 0.25, -30), (-0.9, 0.05, 70), (-0.75, -0.1, 5)])
def test_does_not_turn_on_the_last_70_cm(x, y, yaw):
    """The latch goes back the same way, and until 0.68 m the arm may hold something still over the surface. The robot turned square
    only at 0.50 m, by up to 24 degrees, and on the way back the object moved up to 17 cm aside (calculated, 2026-12-26)."""
    for seed in range(3):
        world, way = World(x, SHOULDER + y, yaw, height=0.92, seed=seed, object_at=(0.12, 0.0), rule=arm_rule), []
        world.sees_top = 0.70
        assert world.run(90, until=lambda a: a.done or way.append((-world.at[0], world.at[2]))) == "stands at the table"
        askew = [0] + [i for i, (_, yaw) in enumerate(way) if abs(wrap(yaw - world.at[2])) > math.radians(2)]
        assert way[askew[-1] + 1][0] > 0.68, world.approach.history         # the last turn was further away than it goes back
        assert abs(world.at[1] - SHOULDER) < 0.06


@pytest.mark.parametrize("bent", [-12, -6, 6, 12])
def test_an_edge_that_looks_askew_from_afar_is_reached_at_the_second_try(bent):
    """What it has measured close to the edge counts more than what it sees when it has gone back. Without that it saw the same
    again and turned square 0.50 m before the edge at last: the arm had only made sure of a straight way back (2026-12-26)."""
    world, way = World(-1.2, SHOULDER), []
    world.bent = math.radians(bent)
    assert world.run(120, until=lambda a: a.done or way.append((-world.at[0], world.at[2]))) == "stands at the table"
    assert world.approach.tries == 1 and abs(math.degrees(world.at[2])) < 2, world.approach.history
    assert last_turn(way) > 0.68


def last_turn(way):
    """m to the edge where the robot last stood turned by more than 2 degrees against the direction in which it stands now."""
    return next((away for away, yaw in reversed(way) if abs(wrap(yaw - way[-1][1])) > math.radians(2)), math.inf)


class Stands:
    """What the L2 has seen beside the place: things at these y in the odometry frame, None: nothing. The edge is at x = 0."""

    def __init__(self, left=None, right=None):
        self.left, self.right, self.asked = left, right, 0

    def on_way(self, *_):
        pass

    def look(self, place, front, most):
        assert most < 20                    # it drives meanwhile
        assert -place[0] == pytest.approx(front, abs=0.03) and abs(place[2]) < 0.05
        self.asked, self.place = self.asked + 1, place
        return self

    def is_enough(self, *_):
        return True

    def beside_it(self):
        y = self.place[1]
        return [(0.80 if self.left is None else self.left - y, None), (0.80 if self.right is None else y - self.right, None)]


@pytest.mark.parametrize("arm, side", [("rechts", 1), ("links", -1)])
@pytest.mark.parametrize("door, inner, aside", [
    (None, None, 0.0), (0.40, None, 0.0), (0.25, None, 0.07), (0.13, None, 0.15),       # m outward of the object
    (0.13, 0.31 + 0.41, 0.05), (0.13, 0.31 + 0.30, 0.0)])                               # and what stands on the robot's other side
def test_stands_further_away_from_an_open_door_beside_the_arm(arm, side, door, inner, aside):
    """The arm needs 35 cm beside its shoulder. The robot needs room on its other side, too: before two open doors it does not fit."""
    walls = [door and -side * door, inner and side * inner]
    for x, y in ((-1.2, 0.1), (-0.9, -0.15)):
        world, way = World(x, side * SHOULDER + y, 5, arm=arm), []
        world.approach.space = Stands(*(walls if side < 0 else walls[::-1]))
        assert world.run(90, until=lambda a: a.done or way.append((-world.at[0], world.at[2]))) == "stands at the table"
        assert side * world.at[1] - SHOULDER == pytest.approx(aside, abs=0.05), world.approach.history
        assert world.approach.tries == 0 and last_turn(way) > 0.68 and abs(math.degrees(world.at[2])) < 2


@pytest.mark.parametrize("arm, side", [("rechts", 1), ("links", -1)])
@pytest.mark.parametrize("door, aside", [(0.40, 0.0), (0.30, 0.07), (0.25, 0.12), (0.13, 0.15)])
def test_stands_even_further_away_from_it_to_put_something_down(arm, side, door, aside):
    """The arm has to look past what it holds. With 35 cm beside its shoulder it often found no place, with 40 cm always (arm session, 2026-12-30)."""
    world = World(-1.2, side * SHOULDER + 0.05, 5, arm=arm, rule=rule_to_put_down, puts_down=True)
    world.approach.space = Stands(*((-side * door, None) if side < 0 else (None, -side * door)))
    assert world.run(90) == "stands at the table" and -world.at[0] == pytest.approx(0.42, abs=0.02), world.approach.history
    assert world.approach.more_out == pytest.approx(aside, abs=0.011) and side * world.at[1] - SHOULDER == pytest.approx(aside, abs=0.05)


@pytest.mark.parametrize("x, y, yaw, seed", [(-1.12, 0.16, 15, 3), (-1.12, -0.13, -10, 5), (-1.12, 0.16, 0, 4)])
def test_sets_off_only_when_it_has_stopped_turning(x, y, yaw, seed):
    """In the whole software the wheels follow 0.3 s later than here. It came past square while it still turned and set off: 5 to 7
    degrees askew, and square again only 0.56 to 0.62 m before the edge. So far it has to go straight back later (2026-12-27)."""
    world, way = World(x, SHOULDER + y, yaw, seed=seed), []
    world.waiting = [(0.0, 0.0)] * 9
    assert world.run(90, until=lambda a: a.done or way.append((-world.at[0], world.at[2]))) == "stands at the table"
    assert last_turn(way) > 0.66 and world.approach.tries == 0


def test_looks_again_for_the_door_before_it_goes_straight():
    """From where it began it did not see it. It still comes onto the other line 0.72 m before the edge, and square."""
    world, way = World(-1.0, SHOULDER), []
    world.approach.space = space = Stands()
    world.run(90, until=lambda a: a.state == "drives to the table")
    space.right = -0.12
    assert world.run(90, until=lambda a: a.done or way.append((-world.at[0], world.at[2]))) == "stands at the table"
    assert space.asked == 2 and world.at[1] == pytest.approx(SHOULDER + 0.15, abs=0.05) and last_turn(way) > 0.66


def test_rather_no_table_than_a_way_back_with_a_turn():
    """However often it tries, the edge is never square: what it sees right before it is wrong."""
    world, way = World(-1.2, SHOULDER), []
    seen = world.edge
    world.edge = lambda view: replace(seen(view), angle=wrap(world.at[2] + math.radians(5) - view[2])) if -view[0] < 0.6 else seen(view)
    assert world.run(200, until=lambda a: a.done or way.append((-world.at[0], world.at[2]))) == "gave up"
    assert world.approach.why == "not square to the edge" and not world.approach.unseen, world.approach.history
    assert min(away for away, _ in way) > 0.48 and world.approach.tries == 3


@pytest.mark.parametrize("height, depth, why", [
    (0.75, 0.42, "42 cm behind the edge, the arm reaches 28 cm"), (0.92, 0.32, "32 cm behind"), (0.55, 0.30, "30 cm behind"), (0.75, -0.25, "25 cm in front")])
def test_says_at_the_first_stop_that_the_arm_does_not_reach_there(height, depth, why):
    """It used to creep to the edge, and only the arm noticed. A few centimetres it lets pass: the place is known to 5 cm only."""
    world = World(-1.2, SHOULDER, height=height, object_at=(depth, 0.0), rule=arm_rule)
    assert world.run(60) == "gave up" and why in world.approach.why, world.approach.history
    assert world.approach.out_of_reach and not world.approach.unseen and -world.at[0] == pytest.approx(0.50, abs=0.02)
    for nearly in (0.35, -0.10):                    # a little too far, a little in front
        assert World(-1.2, SHOULDER, object_at=(nearly, 0.0), rule=arm_rule).run(60) == "stands at the table"
    world = World(-1.2, 0.0, height=height, object_at=(depth, 0.0), arm=None, rule=arm_rule)
    assert world.run(60) == "stands at the table"   # nobody shall grasp there


def test_the_real_rule_of_the_arm_fits():
    """Only where the arm is bound in (integration/arm). The robot stops 0.50 m before the edge and only goes on from there."""
    pytest.importorskip("roboterarm_planning.standplatz")
    rule = approach.arm_rule()
    for height in np.arange(0.55, 0.931, 0.01):
        there = [rule(float(height), depth / 100) for depth in range(4, 29)]
        assert there[0] and all(0.27 < away < 0.47 for away in there if away), height
    assert (rule(0.91, 0.10), rule(0.91, 0.18), rule(0.91, 0.24)) == (0.43, 0.40, None)     # 24 cm it reaches from 0.31 m, but no more than that
    for depth, away in ((0.10, 0.43), (0.24, 0.40)):
        world = World(-1.2, SHOULDER, height=0.91, object_at=(depth, 0.0), rule=rule)
        assert world.run(90) == "stands at the table" and -world.at[0] == pytest.approx(away, abs=0.015)


@pytest.mark.parametrize("height, depth, arm", [(0.62, 0.05, "rechts"), (0.75, 0.10, "links"), (0.92, 0.14, "rechts"), (0.75, 0.60, "rechts"),
                                                (0.75, -0.10, "links")])
def test_stands_further_away_to_put_something_down(height, depth, arm):
    """However deep the place lies: the arm decides whether another one near it will do. Nobody stands there with a full hand and says no."""
    side = SHOULDER if arm == "rechts" else -SHOULDER
    world, way = World(-1.2, side + 0.1, 10, height=height, object_at=(depth, 0.0), arm=arm, rule=rule_to_put_down, puts_down=True), []
    assert world.run(90, until=lambda a: a.done or way.append((-world.at[0], world.at[2]))) == "stands at the table", world.approach.history
    assert -world.at[0] == pytest.approx(0.42, abs=0.015) and world.at[1] == pytest.approx(side, abs=0.05) and world.approach.tries == 0
    assert last_turn(way) > 0.66 and world.approach.rule(height, 0.10) == world.approach.stand == 0.42
    world.approach.leave(world.now)
    assert world.run(30) == "is away" and -world.at[0] == pytest.approx(0.68, abs=0.02)


@pytest.mark.parametrize("height, depth, why", [(0.57, 0.10, "cannot work at 0.57 m"), (0.75, -0.25, "25 cm in front of the edge")])
def test_says_at_the_first_stop_that_nothing_can_be_put_down_there(height, depth, why):
    world = World(-1.2, SHOULDER, height=height, object_at=(depth, 0.0), rule=rule_to_put_down, puts_down=True)
    assert world.run(60) == "gave up" and why in world.approach.why and world.approach.out_of_reach, world.approach.history
    assert -world.at[0] == pytest.approx(0.50, abs=0.02)


@pytest.mark.parametrize("held_at, stands", [(0.435, True), (0.46, False)])
def test_from_further_away_it_puts_nothing_down(held_at, stands):
    """The arm's rule holds for 39 to 44 cm."""
    world = World(-1.0, SHOULDER, object_at=(0.10, 0.0), rule=rule_to_put_down, puts_down=True)
    world.run(60, until=lambda a: -world.at[0] < held_at)
    world.blocked = True
    assert world.run(90) == ("stands at the table" if stands else "gave up"), world.approach.history
    assert stands or world.approach.why == "something is in the way"


@pytest.mark.parametrize("why, stands", [("no table top behind the edge", True), (approach.IN_FRONT, False)])
def test_what_it_carries_may_hide_the_edge_where_it_stands(why, stands):
    """Beside an open cupboard door the hand hides most of the board at the standing place, but not from half a metre (calculated, 2026-12-29)."""
    world = World(-1.0, SHOULDER, object_at=(0.10, 0.0), rule=rule_to_put_down, puts_down=True)
    world.run(60, until=lambda a: -world.at[0] < 0.46)
    world.edge = lambda view: None
    seen = world.approach.on_edge
    world.approach.on_edge = lambda at, view, edge, _: seen(at, view, None, why)
    assert world.run(30) == ("stands at the table" if stands else "gave up"), world.approach.history
    assert -world.at[0] == pytest.approx(0.42, abs=0.02) and world.approach.tries == 0


@pytest.mark.parametrize("beside, rim, deep", [(0, 0.12, 0.12), (0, 0.18, 0.18), (45, 0.12, 0.15), (-45, 0.12, 0.19), (0, 0.50, 0.50)])
def test_goes_straight_on_to_a_round_table_to_put_something_down(beside, rim, deep):
    """What lies up to 5 cm deeper than the arm reaches is near enough. In the middle of the table every direction is as good. Where the arm
    does not see enough outward of the place, it goes around as it does to take something."""
    world = round_world(-1.3, 0.0, 0, 0.5, beside, rim, rule=rule_to_put_down, puts_down=True)
    assert world.run(120) == "stands at the table" and world.approach.tries == 0, world.approach.history
    edge, behind, across = world.stands()
    assert edge == pytest.approx(0.42, abs=0.015) and behind == pytest.approx(deep, abs=0.02) and across == pytest.approx(-SHOULDER, abs=0.06)


def test_the_real_rule_to_put_something_down_fits():
    """Older versions of the arm's package do not know it yet."""
    if not hasattr(pytest.importorskip("roboterarm_planning.standplatz"), "abstellen"):
        with pytest.raises(ImportError):
            approach.rule_to_put_down()
        pytest.skip("the arm that is bound in cannot put anything down")
    rule, limits = approach.rule_to_put_down(), ApproachLimits()
    lowest, highest = approach.heights(rule, limits)
    assert lowest == pytest.approx(0.60, abs=0.02) and highest == limits.highest
    for height in np.arange(lowest, highest, 0.01):
        there = [rule(float(height), depth / 100) for depth in range(61)]
        assert set(there) == {0.42, None} and 0.05 <= approach.reach(rule, float(height)) <= 0.20, height
    assert rule(0.75, 0.10, 0.45) is None


@pytest.mark.parametrize("rule, there", [(None, (0.55, 0.79)), (arm_rule, (0.55, 0.93)), (rule_to_put_down, (0.60, 0.93)), (lambda *_: None, (math.inf, -math.inf))])
def test_knows_at_which_heights_the_arm_works(rule, there):
    assert approach.heights(rule, ApproachLimits()) == there


def test_from_afar_the_front_of_a_worktop_is_enough():
    """From where the approach begins the L2 sees nothing of a top of 0.92 m, half a metre before it all of it."""
    world = World(-1.25, SHOULDER, height=0.92, rule=arm_rule)
    world.sees_top = 0.75
    assert world.run(90) == "stands at the table", world.approach.history
    assert -world.at[0] == pytest.approx(0.43, abs=0.015) and world.approach.tries == 0
    world = World(-1.25, SHOULDER, height=0.92, rule=arm_rule)
    world.sees_top = 0.0                            # a front, but there is nothing on it
    assert world.run(90) == "gave up" and "no table top" in world.approach.why and world.approach.unseen
    assert -world.at[0] == pytest.approx(0.49, abs=0.02)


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


def test_through_sensor_filter_and_protection_to_a_worktop_and_back():
    """0.92 m high, with things on it, as in the kitchens of the driving simulation. Where the robot begins it sees only the
    front."""
    worktop = [((0.0, -1.0, 0.88), (0.61, 1.0, 0.92)), ((0.04, -1.0, 0.10), (0.61, 1.0, 0.88)), ((0.09, -1.0, 0.0), (0.61, 1.0, 0.10)),
               ((0.61, -1.4, 0.0), (0.71, 1.4, 2.4)), ((0.08, -0.45, 0.92), (0.25, -0.25, 1.15)), ((0.12, -0.03, 0.92), (0.19, 0.04, 1.13))]
    robot = VirtualRobot(RobotModel(load_body(BODY_MODEL), None), worktop, Boxes(worktop), {}, x=-1.2, drift=(0.02, -0.02))
    a, finder, fronts = TableApproach((0.15, 0.0), arm=None, rule=arm_rule), EdgeFinder(from_afar=True), []

    def on_surroundings(stamp, points, where):
        view = a.view(where)
        edge, why = finder.add(stamp, points, where, view)
        fronts.append(edge is not None and not edge.top)
        a.on_edge(stamp, view, edge, why)

    robot.on_surroundings = on_surroundings
    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    for limit, ends, x in ((40, "stands at the table", 0.43), (15, "is away", 0.68)):
        end = robot.now + limit
        while not a.done and robot.now < end:
            v, w = a.update(robot.now, robot.believed)
            for _ in range(10):
                robot.step(v, w)
            assert robot.gap(coarse=True) > 0.03
        assert a.state == ends and -robot.x == pytest.approx(x, abs=0.03), a.history
        assert abs(math.degrees(robot.yaw)) < 3 and not robot.latch.closed
        a.leave(robot.now)
    assert any(fronts[:20])


def with_a_bottle(arm, seed, x=-1.05, beside=()):
    """(robot, approach, its line moved so many m aside, what it does until it stands at the table). The hand is 27 cm ahead, as it carries
    from room to room."""
    side, moved, world = -1 if arm == "rechts" else 1, [], table(0.0) + list(beside) + room(4.0, ceiling=True)
    angles = {name: {"shoulder": 0.0, "elbow": math.radians(50 if name == arm else 0)} for name in ("rechts", "links")}
    robot = VirtualRobot(RobotModel(load_body(BODY_MODEL), ArmModel(ARM_URDF), HeldObject(link="tip")), world, Boxes(world), angles, x=x,
                         holding=(arm,), hands=True, seed=seed, drift=(0.02, -0.02))
    robot.y = -side * SHOULDER
    robot.believed, robot.track = (robot.x, robot.y, robot.yaw), [(0.0, robot.x, robot.y, robot.yaw)]
    a, finder = TableApproach((0.10, 0.0), arm, rule=rule_to_put_down, puts_down=True), EdgeFinder(from_afar=True)

    def on_surroundings(stamp, points, where):
        a.space.on_way(points, where)
        a.on_edge(stamp, a.view(where), *finder.add(stamp, points, where, a.view(where)))
        moved.append(a.more_out)

    def come():
        robot.on_surroundings, end = on_surroundings, robot.now + 60
        while not a.done and robot.now < end:
            v, w = a.update(robot.now, robot.believed)
            for _ in range(10):
                robot.step(v, w)
            assert robot.gap(coarse=True) > 0.03
        assert a.state == "stands at the table" and not robot.latch.closed and -robot.x == pytest.approx(0.42, abs=0.02), a.history
        (left, right, _, back), _ = a.space.look(robot.believed, a.errors(robot.believed)[0]).space()
        return (right, left, back) if side < 0 else (left, right, back)

    robot.wait(0.9)
    assert robot.latch.release(robot.now)[0]
    return robot, a, moved, come


@pytest.mark.parametrize("arm, seed", [("rechts", 1), ("links", 2)])
def test_what_it_holds_is_nothing_that_stands_beside_it(arm, seed):
    """Rays that graze a bottle in the hand end in the air beside the robot. It took that for an open door, and went 11 cm aside for nothing
    (virtual drive, 2026-12-29)."""
    robot, a, moved, come = with_a_bottle(arm, seed)
    outer, inner, back = come()
    assert (outer, inner, a.tries) == (WIDE, WIDE, 0) and back > 0.15 and set(moved) == {0.0}
    assert abs(robot.y) == pytest.approx(SHOULDER, abs=0.05)


def test_sees_a_door_beside_it_past_what_it_holds():
    """0.14 m outward of the place it stands open. So the robot stands 15 cm further away from it, as it does to take something."""
    robot, a, _, come = with_a_bottle("rechts", 3, beside=[((-0.50, -0.158, 0.10), (0.0, -0.14, 2.0))])
    outer, inner, _ = come()
    assert a.tries == 0 and robot.y == pytest.approx(SHOULDER + 0.15, abs=0.05) and inner == WIDE and outer == pytest.approx(0.14 + robot.y, abs=0.03)


def test_comes_again_from_further_away_if_it_has_seen_too_little_beside_it():
    """From 0.70 m the bottle hides too much. Nothing would be said about the room, and the arm would not move. The robot has come from
    1.05 m, so its way back is known."""
    robot, a, _, come = with_a_bottle("rechts", 4)
    while robot.x < -0.72:
        robot.step(0.12, 0.0)
    robot.wait(0.5)
    outer, inner, back = come()
    assert [why for _, state, why in a.history if state == "goes back to try again"] == ["has seen too little of what is beside it"]
    assert (outer, inner) == (WIDE, WIDE) and back > 0.05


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


def test_is_away_where_its_way_begins_to_turn():
    """The latch drives its way back as it came. If that began with a turn 0.64 m before the edge, the arm would swing there with it."""
    world = World(-0.64, SHOULDER + 0.02, 25)
    assert world.run(60) == "stands at the table" and world.approach.tries == 0
    world.approach.leave(world.now)

    def turns(approach):
        x, y, yaw = world.at
        world.at = x, y, yaw + (math.radians(1) if -x > 0.63 else 0.0)
        return approach.done

    assert world.run(30, until=turns) == "is away" and world.approach.why == "its way turns here"
    assert 0.60 < -world.at[0] < 0.65 and abs(math.degrees(world.at[2])) < 6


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


@pytest.mark.parametrize("x, way_back, seconds", [(-0.28, 0.0, (20, 24)), (-0.28, 0.12, (20, 30)), (-0.28, 0.25, (5, 12)), (-0.48, 0.0, (3, 5))])
def test_tries_to_turn_if_it_cannot_go_far_back_from_a_table_it_did_not_know(x, way_back, seconds):
    """The latch lets it go back only on its own way, and forgets that in a restart. With hanging arms 0.47 m are enough. Closer it waits
    20 s for whoever may stand behind it. But it has not driven to this table, so for good it does not hold up the navigation."""
    world = World(x)
    world.way_back, world.approach = way_back, TableApproach.at_unknown_place(world.at)
    assert world.run(90) == "is away" and world.approach.why.startswith("can go back no further")
    assert seconds[0] < world.now < seconds[1], world.approach.history


@pytest.mark.parametrize("distance, turned, left, right, radius, there", [
    (0.247, -15.6, 0.57, 0.29, 0.0, False), (0.109, 0.0, -0.14, -0.79, 0.54, False), (0.133, -0.4, -0.29, -0.86, 0.0, False),
    (0.28, 0.0, -0.02, -0.64, 0.0, True), (0.42, 0.0, -0.20, -0.51, 0.0, True), (0.30, 0.0, 0.05, -0.80, 0.50, True)])
def test_what_only_lies_beside_it_is_no_table_at_which_it_stands(distance, turned, left, right, radius, there):
    """Boxes with nappies 29 cm beside its middle, and the corner of a kitchen table beside which it had turned, that looked like a round
    one 11 cm ahead of its middle, behind its own front. It took both for a table right ahead, waited three times for a minute, and the
    order failed (measured in homes of others, w2_4 and w5_4, 2026-12-29). In front of a shelf or cupboard the board may begin 20 cm
    beside its middle, and of a round table it may see only one side. There it does stand."""
    a, here = TableApproach.at_unknown_place((0.0, 0.0, 0.0)), (0.0, 0.0, 0.0)
    edge = Edge(distance, math.radians(turned), 0.75, left, right, 0.004, 0.01, 0.002, True, radius, (left + right) / 2 if radius else 0.0)
    for i in range(6):
        if not a.done and a.state != "goes back":
            a.on_edge(0.115 * i, a.view(here), edge)
            a.update(0.115 * i, here)
    assert (a.state, a.why) == (("goes back", "a table that it did not know") if there else ("is away", "stands at no table"))


@pytest.mark.parametrize("turned", [90, -90, 170])
def test_looks_again_if_its_way_back_leads_along_the_edge(turned):
    """It had come along a worktop and turned to it on the spot. Going back it turned away again, went on along the worktop, as far from it
    as before, and waited there for good."""
    world = World(-0.35, 0.0, 0.0)
    world.came, world.sees_deg, world.approach = (math.radians(turned), 0.6), 45, TableApproach.at_unknown_place(world.at)
    assert world.run(90) == "is away" and world.approach.why == "stands at no table", world.approach.history
    assert world.now < 12 and 40 < abs(math.degrees(world.at[2])) < 95 and world.came[1] > 0.4
    assert [state for _, state, _ in world.approach.history].count("looks whether it stands at a table") in (2, 3)


def test_goes_on_back_when_it_has_looked_again():
    """Somebody stood behind it for a while, and the table is a table."""
    world = World(-0.28)
    world.approach, world.way_back = TableApproach.at_unknown_place(world.at), 0.10
    assert world.run(15) == "goes back" and -world.at[0] == pytest.approx(0.38, abs=0.01)
    world.way_back = 9.0
    assert world.run(20) == "is away" and -world.at[0] == pytest.approx(0.68, abs=0.02) and world.approach.why == ""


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


def test_keeps_the_direction_of_the_edge_while_it_sees_none():
    """In front of a full shelf seconds may pass without an edge. With the first one after that it looked at the object again, 35
    degrees askew, saw everything askew, and gave up (calculated, 2026-12-27)."""
    world = World(-1.2, SHOULDER)
    world.run(60, until=lambda a: a.state == "creeps to the table")
    world.seen = False
    world.run(2.5)
    world.seen = True
    world.run(0.1)
    assert len(world.approach.track.seen) >= approach.SURE and abs(math.degrees(wrap(world.approach.view(world.at)[2]))) < 2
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


@pytest.mark.parametrize("way_back, waits", [(0.0, 20), (0.05, 20), (0.20, 3)])
def test_goes_sideways_along_the_edge_if_it_cannot_go_far_back(way_back, waits):
    """With too little room for that it waits until the way behind it is free: whoever turns there has no straight way back."""
    world, way = World(-0.9, SHOULDER), []
    world.run(60, until=lambda a: a.state == "checks the place")
    x, y, yaw = world.at
    world.at, world.way_back = (x, y + 0.15, yaw), way_back         # it stands 15 cm beside its line
    world.run(25, until=lambda a: a.state == "drives to the table")
    assert (world.approach.state == "drives to the table") == (waits < 20), world.approach.history
    world.way_back = max(world.way_back, 9.0 * (waits == 20))
    assert world.run(120, until=lambda a: a.done or way.append((-world.at[0], world.at[2]))) == "stands at the table"
    assert world.approach.tries == 1 and world.at[1] - SHOULDER == pytest.approx(0.0, abs=0.08) and last_turn(way) > 0.60


def test_the_last_centimetres_hold_the_stop_zone():
    """The monitor may hold it a little before the place: within the range of the arm that is good enough."""
    world = World(-1.0, SHOULDER)
    world.run(60, until=lambda a: a.state == "creeps to the table" and -world.at[0] < 0.292)
    world.blocked = True
    assert world.run(20) == "stands at the table" and 0.25 < -world.at[0] < 0.30


@pytest.mark.parametrize("depth, held_at, there", [(0.10, 0.335, 0.335), (0.10, 0.44, 0.44), (0.15, 0.44, None), (0.26, 0.335, None)])
def test_what_holds_it_a_little_earlier_does_not_matter_if_the_arm_reaches(depth, held_at, there):
    """The handle of a closed door beside the board stands 7 cm in front of it, and the stop zone keeps 5 cm from that. Or a shoe."""
    world = World(-1.0, SHOULDER, object_at=(depth, 0.0), rule=arm_rule)
    world.run(60, until=lambda a: a.state == "creeps to the table" and -world.at[0] < held_at)
    world.blocked, began = True, world.now
    world.run(70)
    if there:
        assert world.approach.state == "stands at the table" and world.now - began < 6, world.approach.history
        assert -world.at[0] == pytest.approx(there, abs=0.01) and world.approach.stand == pytest.approx(there, abs=0.01)
    else:
        assert world.approach.state == "gave up" and "in the way" in world.approach.why


@pytest.mark.parametrize("depth, again", [(0.10, 0), (0.26, 1)])
def test_comes_again_only_if_the_arm_does_not_reach_from_there(depth, again):
    """The stop latch went back a centimetre from the handle of a closed door. At 30.3 instead of 30 cm the robot came again, up to
    three times, in 5 of 24 calculated approaches to one cupboard (2026-12-27)."""
    world = World(-1.0, SHOULDER, object_at=(depth, 0.0), rule=arm_rule)
    world.run(60, until=lambda a: a.at_table)
    world.at, world.blocked = (-0.312, *world.at[1:]), True
    world.run(20, until=lambda a: a.done or a.tries)
    assert world.approach.tries == again and (world.approach.state == "stands at the table") == (not again)
    assert world.approach.stand == pytest.approx(0.28 if again else 0.312, abs=0.01)


def test_somebody_in_front_of_the_table_is_no_place_to_stand():
    """The robot is held where the arm would reach the object as well, but it sees no edge: somebody stands in between."""
    world = World(-1.0, SHOULDER, object_at=(0.10, 0.0), rule=arm_rule)
    world.run(60, until=lambda a: a.state == "creeps to the table" and -world.at[0] < 0.34)
    world.blocked, world.seen = True, False
    world.run(20)
    assert world.approach.state == "creeps to the table"
    world.blocked, world.seen = False, True
    assert world.run(20) == "stands at the table" and -world.at[0] == pytest.approx(0.28, abs=0.015)


def test_an_edge_without_numbers_counts_as_none():
    a, here = TableApproach((0.15, 0.0), None), (-1.0, 0.0, 0.0)
    for wrong in (dict(distance=math.nan), dict(angle=math.nan), dict(distance=math.inf)):
        a.on_edge(0.0, here, replace(Edge(1.0, 0.0, 0.75, 0.6, -0.6, 0.004, 0.01, 0.002), **wrong))
    assert not a.track.seen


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
    world.run(3, until=lambda a: a.done or a.track.seen[-1].at > since)
    assert world.now - since < 1.0
    world.run(60)
    # The place on the table came from the map, and by the odometry it lies somewhere else now. Square to the edge it is.
    assert world.approach.state == "stands at the table", world.approach.history
    assert -world.at[0] == pytest.approx(0.28, abs=0.02) and abs(math.degrees(world.at[2])) < 3


def test_looks_at_the_object_first_and_then_square_to_the_edge():
    a = TableApproach((0.15, 0.0), arm=None, limits=ApproachLimits())
    assert a.view((-1.0, 1.15, 2.0)) == pytest.approx((-1.0, 1.15, -math.pi / 4))
    for arm, side in (("rechts", 1), ("links", -1)):        # from in front of the place where the robot will stand: 31 cm beside it
        x, y, yaw = TableApproach((0.15, 0.0), arm).view((-1.0, 0.0, 0.0))
        assert (x, y, yaw) == pytest.approx((-1.0, side * SHOULDER, 0.0))
    world = World(-1.2, SHOULDER + 0.3, 30)
    world.run(1)
    x, y, yaw = world.approach.view(world.at)
    assert x == pytest.approx(world.at[0], abs=0.02) and y == pytest.approx(SHOULDER, abs=0.02) and abs(wrap(yaw)) < 0.03
