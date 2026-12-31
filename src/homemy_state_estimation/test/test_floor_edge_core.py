"""What the gyro feels when a wheel climbs an edge. Rolling over it is calculated here from where the wheels stand; the tilt comes from that."""

import math

import numpy as np
import pytest

from homemy_state_estimation.floor_edge_core import FloorEdgeConfig, FloorEdges, axes_of

HALF, BEHIND = FloorEdgeConfig().wheel_separation_m / 2, FloorEdgeConfig().casters_behind_m


def drives(floor, speed=0.05, metres=1.2, slant=0.0, bias=(0.004, -0.003), noise=0.002, stands=3.0, feels=None):
    """Straight on over ``floor`` (x -> m high), ``slant`` rad askew to its edges, with a gyro that has an offset and noise: (time, axle, edge) for
    everything that was told."""

    rng, feels, told, dt = np.random.default_rng(1), feels or FloorEdges(), [], 0.01
    x, before = 0.0, (0.0, 0.0)
    for k in range(round((stands + metres / abs(speed)) / dt)):
        now = k * dt
        v = speed if now > stands else 0.0
        x += v * dt
        left, right = (np.mean([floor((x + a) * math.cos(slant) - side * HALF * math.sin(slant)) for a in np.linspace(-0.012, 0.012, 9)]) for side in (1, -1))
        casters = np.mean([floor((x - BEHIND + a) * math.cos(slant) - side * 0.17 * math.sin(slant)) for a in np.linspace(-0.006, 0.006, 5) for side in (1, -1)])
        # On four feet it hardly tilts forwards or backwards while only one wheel stands higher.
        both, one = min(left, right, key=abs) if left * right > 0 else 0.0, abs(left - right)
        tilt = (left - right) / (2 * HALF), -(both + 0.2 * math.copysign(one, left + right) - casters) / BEHIND
        rates = [(b - a) / dt + o + rng.normal(0.0, noise) for a, b, o in zip(before, tilt, bias)]
        before = tilt
        feels.on_wheel(now, v, 0.0)
        told += [(now, x, edge) for edge in feels.on_imu(now, *rates)]
    return told


def threshold(begin, end, high):
    return lambda x: high if begin < x < end else 0.0


@pytest.mark.parametrize("speed", (0.05, 0.12))
@pytest.mark.parametrize("slant", (0.0, 20.0, -35.0))
def test_both_wheels_tell_the_threshold_before_the_casters_get_there(speed, slant):
    told = drives(threshold(0.50, 0.65, 0.005), speed, 1.3, math.radians(slant))
    if abs(slant) > 30.0:                           # the first one is down again and the casters are up when the second one gets there: one is enough
        assert [edge.wheel for _, _, edge in told][:1] == [1]
    else:
        assert sorted(edge.wheel for _, _, edge in told) == [-1, 1]
    for _, axle, edge in told:
        there = 0.50 / math.cos(math.radians(slant)) + edge.wheel * HALF * math.tan(math.radians(slant))
        assert 0.0 < axle - there < 0.05 + 0.4 * speed                          # at once, long before the casters
        assert edge.height_m == pytest.approx(0.005, abs=0.0015)


def test_what_only_goes_down_and_what_is_too_low_is_not_told():
    assert drives(lambda x: 0.008 if x < 0.5 else 0.0) == []                    # it comes down from a carpet
    assert drives(threshold(0.50, 0.65, 0.0015)) == []                          # a cable, a joint between tiles


def test_backwards_it_tells_nothing():
    """There the casters come first."""

    assert drives(threshold(-0.65, -0.50, 0.005), speed=-0.05) == []


def test_again_and_again_over_carpet_and_threshold():
    """The gyro drifts, and in a home there are many edges."""

    edges = [(0.5, 0.6, 0.005), (1.3, 3.0, 0.008), (3.6, 3.7, 0.004), (4.4, 4.5, 0.005), (5.2, 7.0, 0.006)]
    told = drives(lambda x: next((h for a, b, h in edges if a < x < b), 0.0), metres=7.5, slant=math.radians(4.0), bias=(0.006, 0.008))
    assert [edge.wheel for _, _, edge in told].count(1) == [edge.wheel for _, _, edge in told].count(-1) == len(edges)
    assert all(any(abs(axle - a) < 0.07 for a, *_ in edges) for _, axle, _ in told)


def test_without_the_zero_of_the_gyro_or_after_a_gap_it_does_not_claim_to_feel():
    feels = FloorEdges()
    assert not feels.feels(0.0)
    for k in range(50):
        feels.on_wheel(k * 0.01, 0.1, 0.0)
        feels.on_imu(k * 0.01, 0.002, 0.001)
    assert not feels.feels(0.5) and feels.bias is None                          # it has not stood yet
    for k in range(50, 250):
        feels.on_wheel(k * 0.01, 0.0, 0.0)
        feels.on_imu(k * 0.01, 0.002, 0.001)
    assert feels.feels(2.5) and feels.bias == pytest.approx((0.002, 0.001)) and not feels.feels(3.5)
    assert feels.on_imu(4.0, 0.5, 0.5) == [] and feels.level is None            # who knows how it has tilted meanwhile
    assert feels.on_imu(4.01, math.nan, 0.0) == []


def test_how_the_sensor_sits():
    assert axes_of("z", 1.0, "x", 1.0) == ((1, 0, 0), (0, 1, 0))
    assert axes_of("z", -1.0, "x", 1.0) == ((1, 0, 0), (0, -1, 0))              # upside down, turned about its x axis, as in the simulation
    assert axes_of("z", 1.0, "y", -1.0) == ((0, -1, 0), (1, 0, 0))              # turned by a quarter to the left
    for wrong in (("z", 1.0, "z", 1.0), ("z", 1.0, "w", 1.0), ("z", 1.0, "x", 0.5)):
        with pytest.raises(ValueError):
            axes_of(*wrong)


def test_a_wrong_setting_is_refused():
    with pytest.raises(ValueError):
        FloorEdges(FloorEdgeConfig(settled_s=0.0))
