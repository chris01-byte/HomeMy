"""Two scans of a robot that was moved without its wheels knowing: how far?"""

import math
from pathlib import Path

import numpy as np
import pytest
from test_relocalization_in_apartment import geometry, sectors, world  # noqa: F401

from homemy_lidar_bringup.scan_mask_core import apply_mask
from homemy_navigation import scan_pair
from homemy_navigation.scan_pair import after_step, been_moved, step_between
from homemy_simulation.home import Home
from homemy_simulation.world import FloorPlanWorld

PLACES = [(6.2, 0.6, 0.3), (1.5, 1.5, -1.0), (6.3, 3.2, 2.2)]


@pytest.fixture
def scan(world, sectors):  # noqa: F811
    return scans_in(world, sectors)


def scans_in(world, sectors):  # noqa: F811
    rng = np.random.default_rng(3)
    angles = -math.pi + np.arange(1440) * 2 * math.pi / 1440

    def from_there(pose, people=()):
        world.pose[:] = pose
        _, ranges = world.laser(1440, 25.0, 0.01, rng)
        for x, y in people:             # two legs each, seen from the laser
            for x_leg in (x - 0.12, x + 0.12):
                ahead = x_leg * np.cos(angles) + y * np.sin(angles)
                hit = 0.07 ** 2 - (x_leg ** 2 + y ** 2 - ahead ** 2)
                ranges = np.where((hit > 0) & (ahead > 0), np.minimum(ranges, ahead - np.sqrt(np.maximum(hit, 0.0))), ranges)
        return apply_mask(ranges, -math.pi, 2 * math.pi / 1440, sectors)

    from_there.points = lambda r: np.c_[r * np.cos(angles), r * np.sin(angles)][np.isfinite(r) & (r > 0.1) & (r < 12.0)]
    return from_there


def step(scan, geometry, before, now, **how):  # noqa: F811
    return step_between(scan.points(before), scan.points(now), laser_translation_x=geometry.lidar_xy[0],
                        laser_translation_y=geometry.lidar_xy[1], laser_yaw_rad=0.0, **how)


@pytest.mark.parametrize("place", PLACES)
def test_it_finds_how_far_it_was_moved(scan, geometry, place):  # noqa: F811
    before = scan(place)
    for push in ((0.0, 0.0, 0.0), (-0.10, 0.0, math.radians(20.0)), (0.25, -0.15, math.radians(-12.0))):
        found = step(scan, geometry, before, scan(after_step(place, push)))
        assert math.dist(found[:2], push[:2]) < 0.03 and abs(math.degrees(found[2] - push[2])) < 1.5


@pytest.mark.parametrize("place", PLACES)
def test_around_what_its_wheels_tell_it_finds_how_far_they_have_slipped(scan, geometry, place):  # noqa: F811
    """It drives on meanwhile, and the search need not reach further than they can have slipped."""

    before, came, told = scan(place), (0.30, 0.02, math.radians(9.0)), (0.55, 0.02, math.radians(9.0))
    how = dict(near=told, reach_m=0.50, reach_deg=12.0, least=(0.60, 0.60))
    found = step(scan, geometry, before, scan(after_step(place, came)), **how)
    assert math.dist(found[:2], came[:2]) < 0.03 and abs(math.degrees(found[2] - came[2])) < 1.5
    assert step(scan, geometry, before, scan(after_step(place, came)), **{**how, "reach_m": 0.12}) is None          # it lies outside


def test_somebody_who_stands_beside_it_does_not_disturb(scan, geometry):  # noqa: F811
    before, push = scan(PLACES[0]), (-0.20, 0.05, math.radians(10.0))
    found = step(scan, geometry, before, scan(after_step(PLACES[0], push), people=[(-0.7, 0.3)]))
    assert math.dist(found[:2], push[:2]) < 0.03 and abs(math.degrees(found[2] - push[2])) < 1.5


def test_too_far_or_too_much_is_different_and_it_does_not_guess(scan, geometry):  # noqa: F811
    for place, other in ((PLACES[0], PLACES[1]), (PLACES[0], (6.2, 0.6, 0.3 + math.radians(90.0)))):
        assert step(scan, geometry, scan(place), scan(other)) is None
    assert step_between(np.empty((0, 2)), scan.points(scan(PLACES[0])), laser_translation_x=0.0, laser_translation_y=0.0,
                        laser_yaw_rad=0.0) is None


def test_scans_that_fit_only_one_way_round_are_not_of_the_same_place(geometry, sectors, monkeypatch):  # noqa: F811
    """From the hall through a door of 68 cm into the kitchen: what it sees there fits what it saw before, only not the other way round."""

    home = Home.from_file(str(Path(__file__).resolve().parents[2] / "homemy_simulation" / "worlds" / "zuhause_2.json"))
    plan = home.floor_plan(0.164)
    scan = scans_in(FloorPlanWorld(geometry, home.start, plan["rooms"], plan["doors"], plan["furniture"]), sectors)
    before, now = scan((4.288, 0.983, -0.592)), scan((5.24, 2.142, -2.163))
    assert step(scan, geometry, before, now) is None
    monkeypatch.setattr(scan_pair, "LEAST_RATIO_BACK", 0.0)
    assert step(scan, geometry, before, now) is not None                # and that would be wrong by 1.5 m


@pytest.mark.parametrize("place", PLACES)
def test_whether_it_was_moved_at_all(scan, place):
    before = scan(place)
    assert been_moved(before, scan(place)) is False
    assert been_moved(before, scan(place, people=[(-0.7, 0.3), (0.9, -0.4)])) is False
    assert been_moved(before, scan(after_step(place, (0.06, 0.0, 0.0)))) is True
    assert been_moved(before, scan(after_step(place, (0.0, 0.0, math.radians(6.0))))) is True


def test_scans_that_cannot_tell(scan):
    before = scan(PLACES[0])
    assert been_moved(before, before[:-1]) is None
    assert been_moved(before, np.full_like(before, np.nan)) is None and been_moved([], []) is None
