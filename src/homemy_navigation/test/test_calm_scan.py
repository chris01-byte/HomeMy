"""Less noise in the scan, and nothing else changed."""

import math

import numpy as np
import pytest

from homemy_navigation.calm_scan import LIKE, calm, with_neighbours

STEP, BEAMS = math.radians(0.5), 720
ANGLES = -math.pi + np.arange(BEAMS) * STEP


def room(pose, post=None):
    """What a LiDAR there sees in a room of 4 by 3 m with a post 6 cm thick in it."""

    x, y, yaw = pose
    a = ANGLES + yaw
    with np.errstate(divide="ignore", invalid="ignore"):
        walls = [np.where((d := (w - x) / np.cos(a)) > 0, d, np.inf) for w in (0.0, 4.0)] + [np.where((d := (w - y) / np.sin(a)) > 0, d, np.inf) for w in (0.0, 3.0)]
    ranges = np.minimum.reduce(walls)
    if post is not None:
        off = np.asarray(post) - (x, y)
        along, across = off[0] * np.cos(a) + off[1] * np.sin(a), off[1] * np.cos(a) - off[0] * np.sin(a)
        ranges = np.where((along > 0) & (np.abs(across) < 0.03), np.minimum(ranges, along - 0.03), ranges)
    return ranges


def seen_from(now, then):
    c, s = math.cos(now[2]), math.sin(now[2])
    dx, dy = then[0] - now[0], then[1] - now[1]
    return c * dx + s * dy, -s * dx + c * dy, then[2] - now[2]


@pytest.mark.parametrize("speed, turning", [(0.0, 0.0), (0.05, 0.0), (0.05, 0.2)])
def test_eight_scans_leave_a_third_of_the_noise_also_while_the_robot_creeps(speed, turning):
    rng, now = np.random.default_rng(3), (1.2, 1.1, 0.4)
    poses = [(now[0] - speed * t * math.cos(0.4), now[1] - speed * t * math.sin(0.4), now[2] - turning * t) for t in np.arange(0.1, 0.8, 0.1)]
    truth, noise = room(now), lambda r: r + rng.normal(0.0, 0.01, BEAMS)                        # noqa: E731
    better = calm(noise(truth), [(seen_from(now, p), noise(room(p))) for p in poses], -math.pi, STEP)
    off = better - truth
    assert np.std(off) < 0.0050 and abs(off.mean()) < 0.001
    assert np.quantile(np.abs(off), 0.99) < 0.014                                               # one scan alone: 0.026


def test_with_its_neighbours_a_wall_does_not_seem_nearer_than_it_is():
    """The nearest of the points along 1 m of a wall, 35 cm beside the LiDAR: that decides whether there is room for the arm. It was 1 cm too near, on
    both sides of a gap that leaves 4 cm beside each arm (whole software, 2026-12-30)."""

    rng, step, alone, nearest = np.random.default_rng(5), math.radians(1.0 / 6.0), [], []
    angles = np.arange(-900, 900) * step
    truth = np.where(np.abs(angles) < math.radians(55.0), 0.35 / np.maximum(np.cos(angles), 0.1), np.nan)
    for _ in range(20):
        scans = [truth + rng.normal(0.0, 0.01, len(truth)) for _ in range(8)]
        better = calm(scans[0], [((0.0, 0.0, 0.0), scan) for scan in scans[1:]], angles[0], step)
        alone.append(np.nanmin(better * np.cos(angles)))
        nearest.append(np.nanmin(with_neighbours(better, step) * np.cos(angles)))
    assert np.mean(alone) < 0.3405 and 0.343 < np.mean(nearest) < 0.350


def test_neighbours_that_see_something_else_do_not_count():
    here = room((1.2, 1.1, 0.0), post=(1.9, 1.1))
    here[100:140] = np.nan
    better = with_neighbours(here, STEP)
    assert np.nanmax(np.abs(better - here)) < LIKE and np.array_equal(np.isnan(better), np.isnan(here))


def test_who_steps_in_front_of_it_counts_at_once_and_who_has_left_does_not():
    now, before = (1.2, 1.1, 0.0), room((1.2, 1.1, 0.0))
    here = room(now, post=(1.9, 1.1))
    assert np.allclose(calm(here, [((0.0, 0.0, 0.0), before)] * 7, -math.pi, STEP), here)
    assert np.allclose(calm(before, [((0.0, 0.0, 0.0), here)] * 7, -math.pi, STEP), before)


def test_where_nothing_was_seen_nothing_is_invented():
    now = room((1.2, 1.1, 0.0))
    now[100:140] = np.nan
    better = calm(now, [((0.0, 0.0, 0.0), room((1.2, 1.1, 0.0)))] * 3, -math.pi, STEP)
    assert np.isnan(better[100:140]).all() and np.isfinite(better[:100]).all()
    assert np.allclose(calm(now, [], -math.pi, STEP), now, equal_nan=True)
    part = now[:500]                                            # a scan that does not go all the way round
    assert len(calm(part, [((0.0, 0.0, 0.0), part)], -math.pi, STEP)) == 500
