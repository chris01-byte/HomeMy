"""The way to the contacts and back, against a virtual robot and a virtual station. Calculated, nothing of it is measured."""

import math

import numpy as np
import pytest
from virtual import Virtual, box, room, start

from homemy_docking.docking import (NO_STATION, NO_SUPPLY, NO_WAY_OUT, NOT_ARRIVED, NOT_FREE, WHEELS_STAND, Approach, DockingLimits,
                                    Leave)
from homemy_docking.notch import Watch
from homemy_docking.station import AXLE, DOCKED, ahead, seen_from, then, turn

TO_THE_CONTACTS = DockingLimits(stop_before_m=0.0)


def let_through(robot, command):
    """Backwards only as the owner has allowed it, and on the last 15 cm as the motion gate passes the station by (2027-01-02)."""
    x, y, a = robot.tail()
    if command[0] < 0:
        assert command[0] >= -0.05 and abs(command[1]) <= 0.10, command
        assert abs(turn(a)) > math.radians(90) or x < 0.36, (x, y, a)       # with its back to the station from 35 cm on, not from further away
    if x < 0.15 and command[0] < 0:
        assert abs(y) < 0.06 and abs(math.degrees(turn(a))) < 8.0, (x, y, a, command)
    if command[1] and not command[0]:
        assert ahead(robot.true, AXLE)[0] > 0.45                            # it turns round its axle: 34.5 cm with its arms


def approach(robot, nearer=None, limits=TO_THE_CONTACTS, seconds=240.0, sees=lambda robot: True, each=lambda robot, run: None):
    """Runs until it ends. nearer: what it knows about its LiDAR."""
    run, watch, count, doing = Approach(limits, nearer), Watch(), 0, []
    end = robot.time + seconds
    while run.result is None:
        assert robot.time < end, run.doing
        each(robot, run)
        robot.stop = run.stop
        if count % 2 == 0 and run.touched is None and sees(robot):
            last = run.place.pose
            seen = watch.look(robot.time, robot.scan(), (1.0, 0.0, math.pi), last and seen_from(robot.odom, last))
            if seen:
                run.measured(then(robot.odom, seen.pose), robot.time)
        command = run.step(robot.now())
        let_through(robot, command)
        robot.step(command)
        count += 1
        if doing[-1:] != [run.doing]:
            doing.append(run.doing)
    for _ in range(20):                                             # until the wheels have done what they were told
        robot.step((0.0, 0.0))
    return run, doing


def leave(robot, limits=TO_THE_CONTACTS, docked=True, each=lambda robot, run: None, **more):
    run, end = Leave(limits, docked), robot.time + 120.0
    while run.result is None:
        assert robot.time < end, run.doing
        each(robot, run)
        robot.stop = run.stop
        robot.step(run.step(robot.now(**more)))
    return run


def robots(number, askew=5.0, first=0, **how):
    for seed in range(first, first + number):
        rng = np.random.default_rng(seed)
        yield seed, Virtual(start(rng, askew=askew), rng, nearer=rng.uniform(-0.015, 0.015), **how)


@pytest.mark.parametrize("known, askew", [(True, 5.0), (True, 20.0), (False, 5.0)])
def test_arrives_from_every_start(known, askew):
    """Known: what the LiDAR measures wrong, since the last docking. Not known: the first time, it feels for the contacts."""
    for seed, robot in robots(12, askew):
        run, _ = approach(robot, robot.nearer if known else None)
        x, y, a = robot.tail()
        assert run.result.success and robot.supplied, (seed, run.result)
        assert abs(y) < 0.005 and abs(math.degrees(turn(a))) < 1.0, seed
        assert 0.010 < robot.hardest < 0.022, (seed, robot.hardest)         # of 28 mm up to the stop
        assert robot.time - 100.0 < (42.0 if known else 62.0), seed
        assert robot.backwards < 0.36 and robot.fastest_back < 0.051, (seed, robot.backwards)     # the owner allows 25 to 35 cm
        assert run.learned() == (None if known else pytest.approx(robot.nearer, abs=0.006)), seed


def test_presses_the_contacts_before_the_wheels_are_locked():
    """The PMU locks them half a second after the charge current begins. Until then the robot gets 6 to 10 mm further, not always the 12 mm
    that it needs."""
    for seed, robot in robots(6):
        charged = []

        def each(robot, run):
            if robot.supplied and run.doing != "waits for the station" and not run.pressed:
                charged.append(robot.time - robot.charges_since)
        run, doing = approach(robot, each=each)
        assert run.result.success and "lets the station switch off" in doing and robot.hardest > 0.010, seed
        assert not charged or max(charged) < 0.0                            # it never charges before they are pressed


def test_the_place_of_the_contacts_does_not_wander_from_visit_to_visit():
    nearer, pressed = None, []
    for seed in range(25):
        rng = np.random.default_rng(seed)
        robot = Virtual(start(rng), rng, nearer=0.009)                      # always the same LiDAR
        run, _ = approach(robot, nearer)
        assert run.result.success
        nearer = run.learned() if nearer is None else nearer
        assert seed == 0 or run.learned() is None
        pressed.append(robot.hardest)
    assert max(pressed) - min(pressed) < 0.005, pressed


@pytest.mark.parametrize("lag", [0.10, 0.45])
def test_rolls_on_for_longer_or_shorter_than_it_expects(lag):
    """It expects 0.35 s from its command until the wheels do it. In the simulation of the whole robot it had expected too little, and the
    second docking ran against the box of the station (session for driving, 2027-01-02). That is 28 mm behind the first touch."""
    for seed in range(4):
        nearer, rng = None, np.random.default_rng(seed)
        bias = rng.uniform(-0.015, 0.015)
        for _ in range(3):
            robot = Virtual(start(rng), rng, nearer=bias, lag=lag)
            run, _ = approach(robot, nearer)
            assert run.result.success and 0.008 < robot.hardest < 0.024, (seed, nearer, robot.hardest)
            nearer = run.learned() if nearer is None else nearer


def test_what_it_learns_does_not_depend_on_how_far_it_gets():
    """Something stops it as soon as the contacts touch. Still it knows afterwards where they are, and the next visit presses them fully."""
    for seed, robot in robots(6):

        def each(robot, run):
            robot.blocked = run.touched is not None
        run, _ = approach(robot, each=each)
        assert run.result.success and robot.hardest < 0.010 and run.learned() == pytest.approx(robot.nearer, abs=0.006), seed
        again = Virtual(start(np.random.default_rng(seed)), np.random.default_rng(seed), nearer=robot.nearer)
        assert approach(again, run.learned())[0].result.success and again.hardest > 0.010, seed


@pytest.mark.parametrize("protection, least, word", [(True, 55.0, "protection"), (False, 0.0, "between")])
def test_does_not_get_to_the_contacts(protection, least, word):
    """The stop zone of the L2 held it 4.5 cm in front of them, and it blamed the station (session for driving, 2027-01-02)."""
    rng, since = np.random.default_rng(1), []
    robot = Virtual(start(rng), rng, nearer=0.014)              # its LiDAR has the station 14 mm too near: it believes that it is almost there

    def each(robot, run):
        if robot.tail()[0] < 0.045:
            robot.blocked, robot.held = True, "obstacle" if protection else ""
            since.append(robot.time)
    run, doing = approach(robot, each=each)
    assert "feels for the contacts" in doing and run.result.code == NOT_ARRIVED and word in run.result.text
    assert not run.stop and least <= robot.time - since[0] < least + 25.0


def test_a_station_that_does_not_switch_off_when_told_to():
    """Then the robot stays as it stands, with the contacts touching."""
    _, robot = next(robots(1))
    end, run, watch, count = robot.time + 200.0, Approach(TO_THE_CONTACTS), Watch(), 0
    while run.result is None:
        assert robot.time < end
        if count % 2 == 0 and run.touched is None:
            last = run.place.pose
            seen = watch.look(robot.time, robot.scan(), (1.0, 0.0, math.pi), last and seen_from(robot.odom, last))
            if seen:
                run.measured(then(robot.odom, seen.pose), robot.time)
        robot.step(run.step(robot.now()))
        count += 1
    assert run.result.success and "does not switch off" in run.result.text and robot.supplied and not run.stop


def test_stands_in_front_of_the_contacts_as_long_as_the_protection_does_not_know_the_station():
    for seed, robot in robots(8):
        run, _ = approach(robot, robot.nearer, DockingLimits())
        assert run.result.success and not robot.supplied and "stop_before_m" in run.result.text
        assert 0.035 < robot.tail()[0] < 0.052, seed


def test_no_station_there():
    for _, robot in robots(3, things=room(with_station=False)):
        before = robot.true
        run, _ = approach(robot)
        assert run.result.code == NO_STATION and math.dist(robot.true, before) < 1e-9 and robot.time - 100.0 < 12.0


def test_a_dead_station():
    """Without mains nothing answers. It presses no further than it has to and says what may be the reason."""
    for nearer_known in (True, False):
        for seed, robot in robots(4, works=False):
            run, _ = approach(robot, robot.nearer if nearer_known else None)
            assert run.result.code == NO_SUPPLY and robot.on_the_contacts(), (seed, run.result)
            assert robot.hardest < (0.026 if nearer_known else 0.029), (seed, robot.hardest)


def test_it_has_been_docked_all_the_time():
    """The program has started again while the robot stands in the station."""
    robot = Virtual(DOCKED, np.random.default_rng(0))
    for _ in range(50):
        robot.step((0.0, 0.0))
    run, _ = approach(robot, 0.0)
    assert run.result.success and robot.true == DOCKED


def test_somebody_stands_in_the_way_for_a_while():
    """The motion gate holds it. It waits and goes on; after a minute it gives up."""
    for seconds, arrives in ((20.0, True), (90.0, False)):
        _, robot = next(robots(1))

        def each(robot, _, until=robot.time + 8.0 + seconds):
            robot.blocked = robot.time > 108.0 and robot.time < until
            robot.held = "obstacle" if robot.blocked else ""
        run, _ = approach(robot, robot.nearer, each=each)
        assert run.result.success == arrives and (arrives or run.result.code == NOT_ARRIVED and "obstacle" in run.result.text)


def test_stands_while_it_does_not_see_the_station():
    """On its way back. While it turns round it may not see it."""
    for seconds, arrives in ((10.0, True), (70.0, False)):
        _, robot = next(robots(1))
        began, stood = [], []

        def each(robot, run):
            if run.doing == "goes back to the contacts" and robot.tail()[0] < 0.25 and not began:
                began.append(robot.time)
            if began and began[0] + 1.5 < robot.time < began[0] + seconds:
                stood.append(robot.true)
        run, _ = approach(robot, robot.nearer, sees=lambda robot: not began or robot.time > began[0] + seconds, each=each)
        assert run.result.success == arrives and (arrives or "see" in run.result.text), run.result
        assert stood and all(math.dist(s[:2], stood[0][:2]) < 1e-6 for s in stood[:int(20 * 30)])


def test_no_position():
    _, robot = next(robots(1))
    run = Approach(TO_THE_CONTACTS)
    while run.result is None:
        assert run.step(robot.now(base=None)) == (0.0, 0.0)
        robot.step((0.0, 0.0))
    assert run.result.code == NOT_ARRIVED and 59.0 < robot.time - 100.0 < 62.0


def test_goes_away_and_tries_again_when_it_comes_beside_the_contacts():
    """Somebody has pushed it aside on its last centimetres."""
    _, robot = next(robots(1))
    pushed = []

    def each(robot, run):
        if not pushed and run.doing == "goes back to the contacts" and robot.tail()[0] < 0.13:
            pushed.append(True)
            robot.true = (robot.true[0], robot.true[1] + 0.045, robot.true[2])
    run, doing = approach(robot, robot.nearer, each=each)
    assert run.result.success and "goes away to try again" in doing and run.tried == 2 and abs(robot.tail()[1]) < 0.005


@pytest.mark.parametrize("seconds, arrives", [(20.0, True), (90.0, False)])
def test_something_lies_in_front_of_the_station(seconds, arrives):
    """A cat for example, lower than the small LiDAR looks. The L2 sees it, as long as the robot has its face to the station. It turns its back
    to it only when it has gone."""
    _, robot = next(robots(1))
    turned = []

    def each(robot, run):
        facing = abs(turn(robot.true[2])) > math.radians(120)
        robot.free = (robot.time > 100.0 + seconds) if facing else None
        if not facing and not turned:
            turned.append(robot.time)
    run, doing = approach(robot, robot.nearer, each=each)
    assert "waits until the place is free" in doing and run.result.success == arrives
    assert turned[0] > 100.0 + seconds if arrives else not turned and run.result.code == NOT_ARRIVED and "lies in front" in run.result.text


def test_looks_again_if_it_has_been_held_for_too_long():
    """Whoever held it may have left something behind. What it has seen is not true for ever, and behind it only the small LiDAR looks."""
    _, robot = next(robots(1))
    since, seen = [], []

    def each(robot, run):
        facing = abs(turn(robot.true[2])) > math.radians(120)
        robot.free = True if facing else None
        seen.append((robot.time, facing))
        if run.doing == "goes back to the contacts" and robot.tail()[0] < 0.20 and not since:
            since.append(robot.time)
        robot.blocked = bool(since) and robot.time < since[0] + 35.0
        robot.held = "obstacle" if robot.blocked else ""
    run, doing = approach(robot, robot.nearer, each=each)
    assert run.result.success and run.tried == 2 and doing.count("turns round") == 2
    assert max(t for t, facing in seen if facing) > since[0] + 35.0


def docked(seed=0, **how):
    robot = Virtual(DOCKED, np.random.default_rng(seed), **how)
    for _ in range(40):
        robot.step((0.0, 0.0))
    assert robot.supplied
    return robot


def test_leaves_without_current_at_the_contacts():
    for seed in range(8):
        robot, parted = docked(seed), []

        def each(robot, run):
            robot.held = "pmu_not_enabled" if robot.time < 110.0 else ""
            if robot.tail()[0] > 0.001:
                parted.append(robot.supplied)
        run = leave(robot, each=each)
        assert run.result.success and not any(parted) and parted
        x, y, a = robot.true
        assert 0.79 < x < 0.83 and abs(y) < 0.03 and abs(math.degrees(turn(a))) < 3.0, seed


def test_is_not_docked_at_all():
    robot = Virtual((1.0, 0.0, math.pi), np.random.default_rng(0))
    run = leave(robot, docked=False)
    assert run.result.success and not run.stop and robot.time == 100.0


def test_the_station_does_not_switch_off():
    robot = docked()

    def each(robot, run):
        robot.contact = robot.contact or 0.0
    run = Leave(TO_THE_CONTACTS, True)
    while run.result is None:
        assert run.step(robot.now(supplied=True)) == (0.0, 0.0)
        robot.step((0.0, 0.0))
    assert run.result.code == NOT_ARRIVED and robot.true == DOCKED


def test_the_wheels_are_not_given_free():
    robot = docked()
    robot.held = "pmu_not_enabled"
    run = leave(robot)
    assert run.result.code == NOT_FREE and "pmu_not_enabled" in run.result.text and robot.true == DOCKED


@pytest.mark.parametrize("in_the_way, code, least", [(True, NO_WAY_OUT, 55.0), (False, WHEELS_STAND, 4.0)])
def test_does_not_get_away(in_the_way, code, least):
    robot = docked()
    robot.blocked = True
    run = leave(robot, in_the_way=in_the_way)
    assert run.result.code == code and least < robot.time - 100.0 < least + 15.0 and not robot.supplied


def test_a_wall_of_boxes_beside_the_station_does_not_mislead_it():
    """Shoes and a bin stand closer to the station than they should, outside its free space."""
    for seed, robot in robots(6, things=room() + box(-0.1, 0.12, 0.42, 0.60) + box(-0.1, 0.05, -0.75, -0.45)):
        run, _ = approach(robot, robot.nearer)
        assert run.result.success and abs(robot.tail()[1]) < 0.005, seed
