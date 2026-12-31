"""What the saved map still shows and is not there any more."""

import math

import numpy as np
import pytest

from homemy_navigation.gone import Config, Gone

CELL, ORIGIN, BEAMS = 0.03, (-0.5, -0.5), 1080
HALL = [(0.0, 0.0, 0.0, 6.0), (1.2, 0.0, 1.2, 6.0), (0.0, 0.0, 1.2, 0.0), (0.0, 6.0, 1.2, 6.0)]        # x0, y0, x1, y1
BOX = (0.80, 3.0, 1.20, 3.4)                # x0, y0, x1, y1: at the right-hand wall


def around(x0, y0, x1, y1):
    return [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]


def drawn(lines, bent=0.0):
    """The map of these lines. bent: the walls wave by so many metres on it."""

    grid = np.zeros((240, 80), dtype=np.int8)
    for x0, y0, x1, y1 in lines:
        s = np.linspace(0.0, 1.0, 1 + int(200 * math.dist((x0, y0), (x1, y1))))
        x, y = x0 + s * (x1 - x0), y0 + s * (y1 - y0)
        x, y = x + bent * np.sin(1.3 * y), y + bent * np.sin(1.7 * x + 1.0)
        grid[((y - ORIGIN[1]) / CELL).astype(int), ((x - ORIGIN[0]) / CELL).astype(int)] = 100
    return grid


def seen(lines, x, y, yaw, rng=None):
    """The ranges of a LiDAR there."""

    angles = yaw - math.pi + np.arange(BEAMS) * 2 * math.pi / BEAMS
    c, s, nearest = np.cos(angles), np.sin(angles), np.full(BEAMS, np.nan)
    for x0, y0, x1, y1 in lines:
        dx, dy = x1 - x0, y1 - y0
        with np.errstate(divide="ignore", invalid="ignore"):
            across = c * dy - s * dx
            far, along = ((x0 - x) * dy - (y0 - y) * dx) / across, ((x0 - x) * s - (y0 - y) * c) / across
        nearest = np.fmin(nearest, np.where((far > 0.0) & (along >= 0.0) & (along <= 1.0), far, np.nan))
    return nearest if rng is None else nearest + rng.normal(0.0, 0.01, BEAMS)


def looks(gone, lines, x, y, yaw=math.pi / 2, believed=None, times=1, rng=None):
    told = False
    for _ in range(times):
        a, b, g = believed or (x, y, yaw)
        told |= gone.look((a, b), g - math.pi, 2 * math.pi / BEAMS, seen(lines, x, y, yaw, rng))
    return told


def of_the_box(gone):
    x, y = gone.cells.T
    return (x > BOX[0] - 0.02) & (x < BOX[2] - 0.05) & (y > BOX[1] - 0.02) & (y < BOX[3] + 0.02)


@pytest.fixture
def gone():
    grid = drawn(HALL + around(*BOX))
    return Gone(grid, grid.shape[1], grid.shape[0], CELL, ORIGIN)


def test_a_box_that_stood_there_only_while_the_map_was_made_goes_and_the_walls_stay(gone):
    for y in np.arange(0.8, 5.0, 0.1):
        looks(gone, HALL, 0.55, float(y))
    box = of_the_box(gone)
    assert box.sum() > 30 and gone.gone[box].all() and not gone.gone[~box & (gone.cells[:, 0] < 1.10)].any()
    left, top, piece = gone.update()
    x, y = ORIGIN[0] + (left + 0.5) * CELL, ORIGIN[1] + (top + 0.5) * CELL
    assert x == pytest.approx(BOX[0], abs=0.03) and y == pytest.approx(BOX[1], abs=0.03)
    assert (piece[:, : int(0.30 / CELL)] == 0).all()                        # and no hole in the wall behind it
    assert (gone.grid >= 65).sum() == len(gone.cells)                       # the map itself stays as it is


def test_from_one_place_it_takes_a_little_longer(gone):
    assert not looks(gone, HALL, 0.55, 2.2, times=14) and gone.update() is None
    assert looks(gone, HALL, 0.55, 2.2)
    front = of_the_box(gone) & (gone.cells[:, 1] < BOX[1] + 0.02)
    assert gone.gone[front].mean() > 0.8                                    # with what stood right in front of the wall


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_bent_map_and_a_position_that_is_not_exact_make_no_holes_in_the_walls(seed):
    rng, cupboard = np.random.default_rng(seed), around(0.0, 2.0, 0.35, 2.8)
    grid = drawn(HALL + cupboard, bent=0.03)
    gone = Gone(grid, grid.shape[1], grid.shape[0], CELL, ORIGIN)
    for y in np.arange(0.6, 5.4, 0.1):
        off = rng.normal(0.0, 1.0, 3) * (0.02, 0.02, math.radians(0.6))
        looks(gone, HALL + cupboard, 0.8, float(y), believed=(0.8 + off[0], float(y) + off[1], math.pi / 2 + off[2]), rng=rng)
    assert gone.gone.sum() <= 0.004 * len(gone.cells)


def test_when_the_box_is_back_so_it_is_on_the_map(gone):
    for y in np.arange(0.8, 5.0, 0.1):
        looks(gone, HALL, 0.55, float(y))
    was = gone.update()
    front = of_the_box(gone) & (gone.cells[:, 1] < BOX[1] + 0.02)
    assert not looks(gone, HALL + around(*BOX), 0.55, 2.2, times=2) and gone.gone[front].all()        # somebody who walks past is no box
    assert looks(gone, HALL + around(*BOX), 0.55, 2.2)
    assert not gone.gone[front].any()
    left, top, piece = gone.update()
    assert (left, top, piece.shape) == (was[0], was[1], was[2].shape) and (piece[0] == 100).sum() > 8      # who was told that it is free hears it
    assert not looks(gone, HALL, 0.55, 2.2, times=59) and not gone.gone[front].any()                 # like glass, seen from some places only
    assert looks(gone, HALL, 0.55, 2.2)


@pytest.mark.parametrize("why", ["no beam", "something stands in front of it"])
def test_what_it_cannot_see_is_not_gone(gone, why):
    in_front = around(0.60, 2.6, 1.20, 2.7)
    for y in np.arange(0.8, 2.3, 0.1):
        ranges = seen(HALL if why == "no beam" else HALL + in_front, 0.55, float(y), math.pi / 2)
        if why == "no beam":
            ranges[540 - 200:540] = np.nan                                  # the right-hand side ahead
        for _ in range(3):
            gone.look((0.55, float(y)), -math.pi / 2, 2 * math.pi / BEAMS, ranges)
    assert not gone.gone.any()


def test_far_away_it_says_nothing(gone):
    looks(gone, HALL, 0.55, BOX[1] - Config.far - 0.1, times=30)
    assert not gone.gone.any()


GLOBE, CHEST = (0.56, 3.6, 0.64, 3.68), (0.30, 1.0, 0.90, 1.7)


def test_without_a_way_small_things_that_nobody_has_seen_lately_may_have_been_carried_away():
    grid = drawn(HALL + around(*GLOBE) + around(*CHEST) + around(1.12, 5.0, 1.2, 5.1))
    gone = Gone(grid, grid.shape[1], grid.shape[0], CELL, ORIGIN)
    x, y = gone.cells.T
    globe = (x > GLOBE[0] - 0.02) & (x < GLOBE[2] + 0.02) & (y > GLOBE[1] - 0.02) & (y < GLOBE[3] + 0.02)
    assert globe.sum() >= 8 and gone.update() is None
    assert gone.doubt_small() and (gone.doubted == globe).all()             # not the chest, and not what is one with the wall
    assert not gone.doubt_small() and len(gone.walls()) == len(gone.cells) - globe.sum()
    left, top, piece = gone.update()
    assert gone.told and (piece == 0).all() and piece.size >= globe.sum() and gone.free()[left:left + piece.shape[1], top:top + piece.shape[0]].all()

    there = HALL + around(*GLOBE)
    assert not looks(gone, there, 0.55, GLOBE[1] - Config.far - 0.2) and gone.doubted.any()          # too far away
    assert looks(gone, there, 0.55, 2.0)                                    # it goes there and sees it: the side in front of it is back at once
    front = globe & (y < GLOBE[1] + 0.02)
    assert not gone.doubted[front].any() and (gone.update()[2][0] == 100).any()
    looks(gone, there, 0.55, 2.0, times=Config.lately - 1)
    assert not gone.doubted[front].any() and not (gone.doubt_small() and gone.doubted[front].any())
    looks(gone, there, 0.55, 5.9, times=Config.lately)                      # ten minutes somewhere else, where the other side is seen
    assert gone.doubt_small() and gone.doubted[front].any()


def test_what_was_doubted_and_is_not_there_is_gone():
    grid = drawn(HALL + around(*GLOBE))
    gone = Gone(grid, grid.shape[1], grid.shape[0], CELL, ORIGIN)
    assert gone.doubt_small()
    looks(gone, HALL, 0.45, 2.4, times=Config.looks_from_one + 1)
    globe = gone.doubted.copy()
    assert gone.gone[globe].mean() > 0.8 and (gone.update()[2] == 0).all()


def test_a_narrow_place_that_is_left_alone_counts_as_a_wall_until_it_is_open_again(gone):
    before = gone.grid.copy()
    assert gone.update() is None and not gone.told
    line = ((1.0, 1.0), (1.0, 1.6))
    assert gone.close([line]) and not gone.close([line]) and gone.told
    column, row, cells = gone.update()
    at = lambda x, y: tuple(np.floor((np.array([y, x]) - gone.origin[::-1]) / gone.resolution).astype(int) - (row, column))          # noqa: E731
    assert all(cells[at(1.0, y)] == 100 for y in (1.02, 1.3, 1.58)) and len(gone.walls()) >= len(gone.cells) + 12
    assert gone.close([])
    column, row, cells = gone.update()                                      # told once more, for the others still have it closed
    assert (cells == before[row:row + cells.shape[0], column:column + cells.shape[1]]).all() and len(gone.walls()) == len(gone.cells)
