"""The search as a compiled program (homemy_way_search) and in numpy: the same rules, so the same room everywhere, and ways that cost the same."""

import math
import subprocess
from pathlib import Path

import numpy as np
import pytest

from homemy_navigation import compiled_search, true_shape
from homemy_navigation.true_shape import (ASKEW, CELL, FELT_ASKEW, FIRST_STRAIGHT, LONG, NARROW, NEAR, RUN_UP, STEPS, TIGHT, TURN, TURNS, Ground, Sill, Things,
                                          search)
from homemy_navigation.way_off import KEEPS, SIDES

SOURCE = Path(__file__).resolve().parents[2] / "homemy_way_search" / "src" / "way_search.cpp"


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    path = tmp_path_factory.mktemp("way_search") / "way_search.so"
    subprocess.run(["c++", "-std=c++17", "-O2", "-shared", "-fPIC", "-o", str(path), str(SOURCE)], check=True)
    return compiled_search.Compiled(path)


def between_two_things(seed: int, hands: bool) -> tuple:
    """(what stands there, where the robot stands, where it wants to go): a gap a little wider than its arms, and it stands askew in front of it."""

    rng = np.random.default_rng(seed)
    half, x, long = 0.31 + rng.uniform(0.031, 0.075), rng.uniform(0.75, 0.95), rng.uniform(0.05, 0.45)
    along = np.arange(0.0, long + 0.01, 0.01)
    edges = [np.column_stack([x + along, np.full(len(along), side * half)]) for side in (1, -1)]
    ends = [np.column_stack([np.full(60, x + a), side * (half + np.arange(60) * 0.01)]) for side in (1, -1) for a in (0.0, long)]
    goal = np.array([[x + long + rng.uniform(0.4, 0.6), rng.uniform(-0.05, 0.05), 0.0]])
    return np.vstack([*edges, *ends]), (0.0, rng.uniform(-0.12, 0.12), rng.uniform(-0.6, 0.6)), goal, hands


def cost(ground: Ground, way: np.ndarray, tight: float, strict: bool = False) -> int:
    """What a way costs by the rules of the search, which are written down here once more. Every step must be one that it may take.

    strict: nowhere closer to anything, not even where the robot stands."""

    usual, nodes = round(1000.0 * tight), [ground.node(pose) for pose in way]
    _, at, across = nodes[0]
    near, far = true_shape._price(usual if strict else min(int(ground.room[nodes[0]]) - 3, usual)), true_shape._price(usual)
    total = 0
    for (n, i, j), (m, u, v) in zip(nodes, nodes[1:]):
        price = near if math.hypot(i - at, j - across) * CELL < NEAR else far
        if (u, v) == (i, j):
            there = int(price[ground.room[m, i, j]])
            total += there
        else:
            assert (u - i, v - j) == tuple(STEPS[m])
            there = int(price[min(ground.room[(m, *(np.array([i, j]) + np.rint(part * STEPS[m]).astype(int)))] for part in (0.25, 0.5, 0.75, 1.0))])
            total += there * int(LONG[m])
        assert there > 0
        if ground.sill is not None:
            on_it = [(m, *(np.array([i, j]) + np.rint(part * STEPS[m]).astype(int))) for part in (0.0, 0.25, 0.5, 0.75, 1.0)]
            rules = [int(ground.sill[node]) for node in on_it] * ((u, v) != (i, j))
            total += FELT_ASKEW if any(rule & 8 for rule in rules) else ASKEW if any(rule & 4 for rule in rules) else 0
            assert n == m or not int(ground.sill[n, i, j]) & (1 if (m - n) % TURNS == 1 else 2)     # there it does not turn away from square
        if n != m:
            assert (m - n) % TURNS in (1, TURNS - 1)
            soon = any(usual <= ground.room[(m, *(np.array([i, j]) + k * STEPS[m]))] < round(1000.0 * KEEPS) for k in (1, 2, 3))
            total += TURN + (FIRST_STRAIGHT * there if there >= NARROW else RUN_UP * soon)
    return total


@pytest.mark.parametrize("hands", (False, True))
@pytest.mark.parametrize("seed", range(4))
def test_the_compiled_search_finds_what_numpy_finds_and_no_dearer_way(monkeypatch, library, seed, hands):
    points, robot, goals, hands = between_two_things(seed, hands)
    grounds, ways = [], []
    for fast in (None, library):
        monkeypatch.setattr(true_shape, "compiled", lambda: fast)       # noqa: B023 - asked at once
        grounds.append(Ground(points, (-0.8, -0.9), (2.0, 0.9), hands))
        ways.append(search(grounds[-1], robot, goals))
    assert np.array_equal(grounds[0].room, grounds[1].room)
    assert (ways[0] is None) == (ways[1] is None)
    if ways[0] is None:
        return
    slow, fast = ways
    assert Things(points, hands).parts(fast.poses).min() >= TIGHT - 0.005       # the lattice is as fine as that
    assert np.array_equal(fast.poses[0], slow.poses[0]) and np.hypot(*(fast.poses[-1] - goals[0])[:2]) < 0.05
    assert [cost(grounds[0], way.poses, TIGHT) for way in ways] == [slow.costs, fast.costs] and fast.costs <= slow.costs
    # From further back as well, and that costs what it costs to get there. For no more than that there is none.
    starts = tuple((np.array([robot[0] - back, robot[1], 0.0]), 100 + round(1000 * back)) for back in (0.1, 0.2, 0.3))
    for ground, only in zip(grounds, (None, library)):
        monkeypatch.setattr(true_shape, "compiled", lambda: only)       # noqa: B023 - asked at once
        way = search(ground, robot, goals, TIGHT, starts)
        assert np.hypot(*(way.poses[0] - starts[way.begins][0])[:2]) < 0.008
        assert way.costs == starts[way.begins][1] + cost(ground, way.poses, TIGHT, strict=True)
        assert search(ground, robot, goals, TIGHT, starts, way.costs // 2) is None


def test_beside_what_only_the_l2_sees_it_turns_where_the_l2_lets_it(monkeypatch, library):
    """The handle on an open leaf stood beside its right arm. The way began with a turn of 21 degrees to the left. That kept 4.6 cm, but the governor of
    the L2 wanted 18 degrees more than that to be free, and let it do nothing for 11 s, twice (home w4_3, whole software, 2026-12-30). Since that day
    the L2 lets it turn until 4 cm are left (owner). Here the handle is 4 mm nearer, and the cheapest way would leave 3.7."""

    handle, robot, goals = np.array([(0.09, -0.333), (0.09, -0.343), (0.09, -0.353)]), (0.0, 0.0, 0.0), np.array([[0.16, 0.22, 1.0]])
    poses = {}
    for alone in (None, handle):
        for fast in (None, library):
            monkeypatch.setattr(true_shape, "compiled", lambda: fast)   # noqa: B023 - asked at once
            ground = Ground(handle, (-0.8, -0.9), (1.2, 1.1), False, TIGHT, alone)
            poses[alone is not None, fast is not None] = way = search(ground, robot, goals, TIGHT)
            assert way.costs == cost(ground, way.poses, TIGHT)
    for (told, _), way in poses.items():
        turns = [k for k, (a, b) in enumerate(zip(way.poses, way.poses[1:])) if math.remainder(b[2] - a[2], 2.0 * math.pi) > 0.01]
        further = [(*way.poses[k, :2], way.poses[k, 2] + math.radians(3.0 * more)) for k in turns for more in (1, 2)]
        room = Things(handle).parts(np.array(further))[:, SIDES].min()
        assert (room > 0.041) == told
    assert poses[False, True].costs < poses[True, True].costs <= poses[True, False].costs


@pytest.mark.parametrize("back", (False, True))
def test_over_a_threshold_it_goes_square(monkeypatch, library, back):
    """A door of 95 cm in a wall 15 cm deep, and it comes at a slant of 35 degrees. A caster that meets 5 mm like that turns the robot, or jams."""

    wall = [np.column_stack([np.full(120, x), side * (0.475 + 0.01 * np.arange(120))]) for side in (1, -1) for x in (0.0, 0.15)]
    posts = [np.column_stack([np.arange(0.0, 0.16, 0.01), np.full(16, side * 0.475)]) for side in (1, -1)]
    yaw = math.radians(35.0) + math.pi * back
    robot, goals = (*((1.05, 0.60) if back else (-0.90, -0.60)), yaw), np.array([[*((-0.90, -0.60) if back else (1.05, 0.60)), yaw]])
    slants = []
    for sills in ((), (Sill(0.0, 0.0, 0.0, 0.15, 0.95),), (Sill(0.15 * back, 0.0, 0.0, 0.0, 0.95, True),)):       # nobody has felt it, or its front edge
        ways = []
        for fast in (None, library):
            monkeypatch.setattr(true_shape, "compiled", lambda: fast)   # noqa: B023 - asked at once
            ground = Ground(np.vstack([*wall, *posts]), (-1.5, -1.2), (1.6, 1.2), False, TIGHT, None, sills)
            ways.append(search(ground, robot, goals))
            assert ways[-1].costs == cost(ground, ways[-1].poses, TIGHT)
        assert ways[1].costs <= ways[0].costs
        for way in ways:
            x, turned = way.poses[:, 0], np.unwrap(way.poses[:, 2])
            casters = [x - 0.2406 * np.cos(turned) - side * 0.17 * np.sin(turned) for side in (1, -1)]
            begin, end = (sills[0].x - 0.03, sills[0].x + sills[0].deep + 0.04) if sills else (-0.03, 0.19)
            fine = [np.interp(np.arange(0.0, len(x) - 1.0, 0.1), np.arange(len(x)), c) for c in (*casters, turned)]
            on = np.any([(c > begin) & (c < end) for c in fine[:2]], axis=0)
            slants.append(np.degrees(np.abs(np.angle(np.exp(2j * fine[2][on])) / 2.0)).max())
    assert min(slants[:2]) > 15.0 and max(slants[2:]) < 6.1


def test_behind_a_gap_that_is_too_narrow_both_find_nothing(monkeypatch, library):
    points, robot, goals, _ = between_two_things(1, False)
    points[:, 1] -= np.sign(points[:, 1]) * 0.07
    for fast in (None, library):
        monkeypatch.setattr(true_shape, "compiled", lambda: fast)       # noqa: B023 - asked at once
        assert search(Ground(points, (-0.8, -0.9), (2.0, 0.9), False), robot, goals) is None


def test_where_it_is_not_built_or_another_version_numpy_does_it(monkeypatch, library):
    now = compiled_search.VERSION
    try:
        for said, version, there in (("numpy", now, False), ("/there/is/no/such.so", now, False), (str(library.path), now, True), (str(library.path), now + 1, False)):
            monkeypatch.setattr(compiled_search, "VERSION", version)
            monkeypatch.setenv("HOMEMY_WAY_SEARCH", said)
            compiled_search.compiled.cache_clear()
            assert (compiled_search.compiled() is not None) == there
    finally:
        compiled_search.compiled.cache_clear()
