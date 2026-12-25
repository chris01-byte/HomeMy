"""People in the virtual home: they walk as told, both LiDARs see them, and nobody walks into the robot."""

import glob
import json
import math
from pathlib import Path

import numpy as np
import pytest

from homemy_simulation.people import FOOT, KEEPS_AWAY, SQUEEZES_BY, Person

try:
    from homemy_simulation.mujoco_world import HOME, HULL, cast, load
except ImportError:
    load = None

needs_mujoco = pytest.mark.skipif(load is None, reason="needs MuJoCo, see requirements-mujoco.txt")

SRC = Path(__file__).resolve().parents[2]
GEOMETRY = str(SRC / "homemy_description" / "config" / "geometry.yaml")
MASS = glob.glob(str(SRC / "homemy_*" / "config" / "*mass*.yaml"))[0]


@pytest.fixture
def world(tmp_path):
    """An empty room of 6 by 4 m. The robot looks along x, Anna stands 1.5 m in front of its axle."""

    home = dict(format=2, name="Probe", start=[1.0, 2.0, 0.0], rooms={"zimmer": {"box": [0.0, 6.0, 0.0, 4.0]}}, doors=[],
                walls=dict(height=2.5, thickness=0.1), bodies=[], people=[dict(name="Anna", at=[2.5, 2.0, math.pi / 2])])
    (tmp_path / "home.json").write_text(json.dumps(home))
    return load(str(tmp_path / "home.json"), GEOMETRY, MASS)


def test_somebody_walks_along_a_way_and_stands_again():
    anna = Person("Anna", 0.0, 0.0, 0.0)
    anna.go([(1.0, 0.0), (1.0, 2.0)], speed=0.5, face=math.pi)
    for _ in range(30):
        anna.advance(0.1)
    assert (anna.x, anna.y) == pytest.approx((1.0, 0.5)) and anna.yaw == pytest.approx(math.pi / 2) and anna.walking
    legs = anna.places()[1:]
    assert math.dist(legs[0][:2], legs[1][:2]) >= 0.2
    for _ in range(40):
        anna.advance(0.1)
    assert (anna.x, anna.y) == pytest.approx((1.0, 2.0)) and anna.yaw == math.pi and anna.walked == pytest.approx(3.0) and not anna.walking
    assert math.dist(*(leg[:2] for leg in anna.places()[1:])) == pytest.approx(0.2)            # feet beside each other


def test_one_foot_stays_where_it_is_while_the_other_goes_on():
    """With legs like a pendulum somebody 14 cm in front of the standing robot kicked it when turning to go away (build server, 2026-12-25)."""

    ben = Person("Ben", 0.0, 0.0, math.pi)                                                  # looks at the robot behind him
    ben.go([(2.0, 0.0)], speed=0.5)
    feet = []
    for _ in range(100):                                                                    # half a metre, a little less than a step
        ben.advance(0.01)
        feet.append([place[0] for place in ben.places()[1:]])
    feet = np.array(feet)
    assert feet.min() > -0.001 and feet.max() > ben.x + 0.04                                # no foot goes back from where he stood
    still = np.abs(np.diff(feet, axis=0)) < 1e-9
    assert (still.sum(axis=1) == 1).mean() > 0.95                                           # always one of the two


@needs_mujoco
def test_nobody_walks_into_the_robot(world):
    [anna] = world.people
    anna.go([(0.2, 2.0)])
    for _ in range(100):
        world.integrate_span((0.0, 0.0), 0.05)
    assert KEEPS_AWAY < anna.x - world.centre[0] < 0.33 + KEEPS_AWAY + 0.05 and not world.collision
    for _ in range(40):
        world.integrate_span((-0.1, 0.0), 0.05)                                             # it drives back: she follows
    assert not anna.walking or anna.x < 1.9
    beside = anna.x
    anna.go([(beside, 3.5)])
    world.integrate_span((0.0, 0.0), 1.0)
    assert anna.walking and anna.y > 2.7                                                    # past it and away from it she may go


def test_nobody_squeezes_past_the_robot_where_there_is_no_room():
    """At the corner of a hall somebody who walked behind the robot cut the corner and pushed it (simulation, 2026-12-25)."""

    ben, robot = Person("Ben", 0.0, 0.0, 0.0), [1.5, 0.5, 0.33]             # half a metre beside his way
    ben.go([(3.0, 0.0)])
    nearest = math.inf
    for step in range(200):
        ben.advance(0.05, robot)
        nearest = min(nearest, math.dist((ben.x, ben.y), robot[:2]))
        robot[0] += 0.02 if step > 100 else 0.0                             # after 5 s it drives on
        if step == 100:
            assert not ben.walking and 0.9 < ben.x < 1.2                    # he waits
    assert nearest >= 0.33 + SQUEEZES_BY - 1e-6 and ben.x > 2.0             # and goes on behind it

    ben, robot = Person("Ben", 0.0, 0.0, 0.0), (1.5, 0.65, 0.33)            # 15 cm more are enough
    ben.go([(3.0, 0.0)])
    for _ in range(100):
        ben.advance(0.05, robot)
    assert ben.x == pytest.approx(3.0)


def test_who_follows_the_robot_closely_takes_short_steps():
    """Full steps at 35 cm distance kicked it from behind (simulation, 2026-12-25)."""

    ben, robot = Person("Ben", 0.0, 0.0, 0.0), [1.2, 0.0, 0.33]
    ben.go([(9.0, 0.0)])
    toes, behind = [], []
    for _ in range(2000):                                                   # 20 s; it drives at 0.1 m/s
        robot[0] += 0.001
        ben.advance(0.01, robot)
        toes.append(robot[0] - robot[2] - max(leg[0] for leg in ben.places()[1:]) - FOOT[1])
        behind.append(robot[0] - robot[2] - ben.x)
    assert ben.x > 2.0 and KEEPS_AWAY - 0.01 < min(behind[500:]) < max(behind[500:]) < KEEPS_AWAY + 0.02
    assert min(toes) > 0.04


@needs_mujoco
def test_both_lidars_see_somebody(world):
    [anna] = world.people
    anna.yaw = math.pi                                                                      # she looks at the robot
    world.show_people()
    world.integrate_span((0.0, 0.0), 0.05)
    angles, ranges = world.laser(1440, 12.0)
    near = (np.abs(angles) < 0.3) & (ranges < 1.6)
    ends = np.c_[ranges[near] * np.cos(angles[near]), ranges[near] * np.sin(angles[near])]
    for side in (1, -1):                                                                    # two shins, and a gap between them
        shin = ends[ends[:, 1] * side > 0]
        assert len(shin) > 8 and shin[:, 0].min() == pytest.approx(1.5 - 0.0694 - 0.06, abs=0.01)
        assert np.abs(shin[:, 1]).min() == pytest.approx(0.04, abs=0.01)
    eye, seen = np.array([1.0, 2.0, 1.2]), []
    for z in (0.3, 1.2, 1.6):
        there = np.array([[1.5, 0.0, z - 1.2]])
        seen.append(bool(cast(world.model, world.data, eye, there / np.linalg.norm(there), (HOME, HULL), 9.0)[0] < 1.8))
    assert seen == [False, True, True]                                                      # between the legs, body, head
    anna.go([(2.5, 3.5)], speed=3.0)
    world.integrate_span((0.0, 0.0), 1.0)
    assert (world.laser(1440, 12.0)[1][np.abs(angles) < 0.1] > 3.0).all()                    # she has gone


@needs_mujoco
def test_the_robot_that_drives_into_somebody_touches_her(world):
    gap, name = world.clearance_to_people()
    assert name == "Anna" and gap == pytest.approx(1.5 + 0.0906 - 0.2 - 0.16, abs=0.03)     # to her nearer foot
    for _ in range(300):
        world.integrate_span((0.15, 0.0), 0.05)
        if world.collision:
            break
    assert world.touched == "Anna" and world.nearest_to_a_person < 0.02


@needs_mujoco
def test_only_what_the_robot_does_counts_as_coming_near(world):
    [anna] = world.people
    anna.go([(1.7, 2.6), (1.0, 2.6)])                                                       # past it, not into it
    for _ in range(60):
        world.integrate_span((0.02, 0.0), 0.05)
        if anna.walking:
            assert world.clearance_to_people(standing=True) == (math.inf, "")
    assert world.nearest_to_a_person > 0.05 and not world.collision


@needs_mujoco
def test_the_l2_follows_where_people_are(world):
    from homemy_simulation.sim_l2_node import HomeView

    view = HomeView(world)
    before = view.cast(np.array([[0.2, 0.0, 1.0]]), np.array([[1.0, 0.0, 0.0]]))[0]
    state = dict(view.state, people=[[2.0, 2.0, math.pi / 2, 0.0, False, None]])
    view.follow(state)
    after = view.cast(np.array([[0.2, 0.0, 1.0]]), np.array([[1.0, 0.0, 0.0]]))[0]
    assert before - after == pytest.approx(0.5, abs=0.03)


@needs_mujoco
def test_a_home_without_people_is_as_before():
    world = load(str(SRC / "homemy_simulation" / "worlds" / "zuhause_2.json"), GEOMETRY, MASS)
    assert world.people == [] and world.model.nmocap == 0 and world.clearance_to_people() == (math.inf, "")


@pytest.mark.parametrize("wrong", [dict(way=[(1.0, math.nan)]), dict(way=[(1.0, 1.0)], speed=0.0), dict(way=[(1.0, 1.0)], speed=9.0)])
def test_ways_that_nobody_walks(wrong):
    with pytest.raises(ValueError):
        Person("Anna", 0.0, 0.0, 0.0).go(**wrong)
