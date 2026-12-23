"""Spinning wheels: the odometry says that the robot drives, the LiDAR sees the same picture."""

import math

import numpy as np
import pytest

from homemy_navigation.spin_watch import SpinWatch

ANGLES = -math.pi + np.arange(1080) * 2 * math.pi / 1080
LIDAR_X = 0.0694


def room(x, y, yaw, rng, walls=(-1.0, 3.2, -1.4, 1.9), noise=0.01, seen=1.0):
    """Ranges in a rectangular room, with the blind sectors of the slotted ring."""

    lx, ly = x + LIDAR_X * math.cos(yaw), y + LIDAR_X * math.sin(yaw)
    c, s = np.cos(ANGLES + yaw), np.sin(ANGLES + yaw)
    with np.errstate(divide="ignore"):
        r = np.minimum(np.where(c > 0, (walls[1] - lx) / c, (walls[0] - lx) / c), np.where(s > 0, (walls[3] - ly) / s, (walls[2] - ly) / s))
    r = r + rng.normal(0.0, noise, len(r))
    degrees = np.abs(np.degrees(ANGLES))
    r[((degrees > 125) & (degrees < 140)) | (rng.random(len(r)) > seen)] = np.nan
    return r


def drive(watch, spins, seconds=12.0, v=0.05, w=0.0, seed=1, **scene):
    """Ten scans a second. spins: the wheels turn, the robot does not. Returns when it was noticed, or None."""

    rng, odometry, truth = np.random.default_rng(seed), np.zeros(3), np.zeros(3)
    for i in range(int(seconds * 10)):
        for pose, moves in ((odometry, True), (truth, not spins)):
            if moves:
                pose += (v * 0.1 * math.cos(pose[2]), v * 0.1 * math.sin(pose[2]), w * 0.1)
        if watch.look(*odometry, ANGLES, room(*truth, rng, **scene), LIDAR_X):
            return (i + 1) / 10
    return None


@pytest.mark.parametrize("v, w", [(0.05, 0.0), (0.10, 0.0), (0.05, 0.1), (-0.05, 0.0), (0.0, 0.2)])
def test_spinning_wheels_are_noticed_within_fifteen_centimetres(v, w):
    for seed in range(5):
        found = drive(SpinWatch(), True, v=v, w=w, seed=seed)
        assert found is not None and (abs(v) * found < 0.16 or abs(w) * found < math.radians(15.0))
        assert drive(SpinWatch(), False, v=v, w=w, seed=seed, seconds=15.0) is None


def test_after_the_wheels_grip_again_it_is_over_and_it_knows_where_it_began():
    watch, rng = SpinWatch(), np.random.default_rng(3)
    for i in range(60):
        watch.look(0.005 * i, 0.0, 0.0, ANGLES, room(0.0, 0.0, 0.0, rng), LIDAR_X)
    assert watch.spinning and watch.since[0] < 0.08
    for i in range(40):
        watch.look(0.30 + 0.005 * i, 0.0, 0.0, ANGLES, room(0.005 * i, 0.0, 0.0, rng), LIDAR_X)
    assert not watch.spinning and watch.since is None


def test_one_look_is_enough_when_the_position_is_trusted_no_longer():
    rng = np.random.default_rng(3)

    def sees(x, yaw, truth):
        return x, 0.0, yaw, ANGLES, room(*truth, rng)

    for turned in (0.0, math.radians(4.0)):                             # straight on, or it says that it turns on the spot
        watch = SpinWatch()
        watch.look(*sees(0.0, 0.0, (0.0, 0.0, 0.0)), lidar_x=LIDAR_X)
        watch.look(*sees(0.07, 0.0, (0.07, 0.0, 0.0)), lidar_x=LIDAR_X)
        assert not watch.lost(*sees(0.12, 0.0, (0.12, 0.0, 0.0)), lidar_x=LIDAR_X)              # it has moved: another trouble
        x = 0.12 if turned else 0.17
        assert not watch.look(*sees(x, turned, (0.12, 0.0, 0.0)), lidar_x=LIDAR_X)              # too little for the usual look
        assert watch.lost(*sees(x, turned, (0.12, 0.0, 0.0)), lidar_x=LIDAR_X)
        assert watch.spinning and watch.since[0] == pytest.approx(0.12)


def test_with_too_little_to_see_it_says_nothing():
    assert drive(SpinWatch(), True, seen=0.04) is None                  # a handful of beams
    along = dict(walls=(-50.0, 50.0, -0.6, 0.6))                        # a corridor without an end in sight
    assert drive(SpinWatch(), False, **along) is None and drive(SpinWatch(), True, **along) is None
