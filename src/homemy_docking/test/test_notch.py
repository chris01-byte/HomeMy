"""The small LiDAR finds the notch of the station, and nothing else."""

import math

import numpy as np
import pytest
from virtual import box, points_of, room, scan, start

from homemy_docking.notch import find, follow, smooth
from homemy_docking.station import seen_from, then, turn

AHEAD = (1.0, 0.0, math.pi)
ORIGIN = (0.0, 0.0, 0.0)


def look(robot, rng, things=None, **how):
    return points_of(*scan(things if things is not None else room(), robot, rng, **how))


@pytest.mark.parametrize("noise", [0.005, 0.010])
def test_finds_it_from_every_start(noise):
    """Up to 15 cm beside the middle, turned up to 20 degrees. The data sheet says 5 mm of noise below 2 m; it stands twice as much."""
    for seed in range(60):
        rng = np.random.default_rng(seed)
        robot = start(rng, askew=20.0)
        seen = find(look(robot, rng, noise=noise), AHEAD)
        assert seen, seed
        x, y, askew = seen_from(seen_from(robot, ORIGIN), seen.pose)
        assert abs(x) < 0.008 and abs(y) < 0.014 and abs(math.degrees(askew)) < 1.5, seed


def test_a_scanner_that_measures_too_near_moves_it_only_towards_itself():
    for nearer in (-0.015, 0.015):
        rng = np.random.default_rng(1)
        robot = start(rng, aside=0.0, askew=0.0)
        x, y, askew = seen_from(seen_from(robot, ORIGIN), find(look(robot, rng, nearer=nearer), AHEAD).pose)
        assert x == pytest.approx(nearer, abs=0.004) and abs(y) < 0.005 and abs(math.degrees(askew)) < 1.0


def test_sees_no_station_where_none_is():
    """A bare wall, and a wall with up to six boxes in front of it: shoes, bins, the legs of a chair."""
    for seed in range(120):
        rng = np.random.default_rng(1000 + seed)
        things = room(with_station=False)
        for _ in range(rng.integers(0, 7)):
            x, y, wide = rng.uniform(-0.1, 0.2), rng.uniform(-0.5, 0.5), rng.uniform(0.02, 0.3)
            things += box(-0.1, x, y, y + wide)
        robot = start(rng, askew=20.0)
        assert find(look(robot, rng, things), AHEAD) is None, seed


def test_a_leg_in_front_of_it_hides_it_or_does_not_matter():
    """It never takes something else for the station because of it."""
    found = 0
    for seed in range(40):
        rng = np.random.default_rng(seed)
        y = rng.uniform(-0.25, 0.25)
        robot = start(rng, askew=5.0)
        seen = find(look(robot, rng, room() + box(0.10, 0.20, y, y + 0.10)), AHEAD)
        if seen:
            found += 1
            x, y, askew = seen_from(seen_from(robot, ORIGIN), seen.pose)
            assert abs(x) < 0.02 and abs(y) < 0.02 and abs(math.degrees(askew)) < 3.0, seed
    assert 0 < found < 40


def test_follows_it_down_to_the_contacts():
    """From 90 cm to 1 cm in front of the contacts, where the small LiDAR stands 6 cm before the cheeks."""
    rng = np.random.default_rng(3)
    robot = (1.1, 0.02, turn(math.pi + 0.03))
    last = find(look(robot, rng), AHEAD).pose
    while robot[0] > 0.215:
        step = (0.010, 0.0, 0.0)
        robot, last = then(robot, step), seen_from(step, last)
        seen = follow(look(robot, rng), last)
        assert seen, robot
        x, y, askew = seen_from(seen_from(robot, ORIGIN), seen.pose)
        assert abs(x) < 0.006 and abs(y) < 0.010 and abs(math.degrees(askew)) < 2.0, robot
        last = seen.pose


def test_something_that_jumps_is_not_the_station_any_more():
    rng = np.random.default_rng(4)
    robot = (0.8, 0.0, math.pi)
    seen = find(look(robot, rng), AHEAD)
    assert follow(look(robot, rng), then(seen.pose, (0.0, 0.07, 0.0))) is None


def test_smooth_keeps_edges_and_gaps():
    ranges = np.array([1.0, 1.01, 0.99, 1.0, 0.5, 0.5, 0.5, np.nan, 2.0])
    assert smooth(ranges)[3] == pytest.approx(1.0) and smooth(ranges)[4] == pytest.approx(0.5) and np.isnan(smooth(ranges)[7])
