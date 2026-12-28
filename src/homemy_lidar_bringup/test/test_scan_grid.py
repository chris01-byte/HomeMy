"""Tests of the fixed angle grid (no ROS).

The first group follows Amadeus ``test_scan_gitter.py`` (Roboter_ws 05439c7);
the rest covers HomeMy's robot-aligned output grid and yaw offset.
"""

import math
import pathlib

import numpy as np
import pytest
import yaml

from homemy_lidar_bringup.scan_grid import FULL_TURN, drop_points_in_the_air, grid_angles, grid_indices, to_grid

PACKAGE = pathlib.Path(__file__).resolve().parents[1]
BEAMS = 2160


def driver_increment(count):
    """The vendor driver: (N - 1) * increment is exactly 360 degrees."""

    return FULL_TURN / (count - 1)


def angle_error(a, b):
    return np.abs((a - b + math.pi) % FULL_TURN - math.pi)


@pytest.mark.parametrize("count_in", [2146, 2159, 2160, 2172, 2176])
def test_every_output_beam_gets_the_nearest_input_beam(count_in):
    increment = driver_increment(count_in)
    index, valid = grid_indices(count_in, 0.0, increment, BEAMS)
    assert valid.all()
    assert index.min() >= 0 and index.max() < count_in
    error = angle_error(grid_angles(BEAMS), index * increment)
    assert float(error.max()) <= increment / 2.0 + 1e-9


def test_output_grid_is_fixed_and_has_no_duplicate_direction():
    angles = grid_angles(BEAMS)
    assert len(angles) == BEAMS
    assert angles[0] == pytest.approx(-math.pi)
    assert angles[-1] + FULL_TURN / BEAMS == pytest.approx(math.pi)


def test_no_interpolation_only_existing_values():
    count_in = 2176
    values = np.arange(count_in, dtype=np.float32)
    index, valid = grid_indices(count_in, 0.0, driver_increment(count_in), BEAMS)
    assert np.all(np.isin(to_grid(values, index, valid), values))


def test_nan_from_the_driver_never_becomes_a_measurement():
    count_in = 2172
    values = np.full(count_in, 2.5, dtype=np.float32)
    degrees_per_beam = 360.0 / (count_in - 1)
    values[int(236.0 / degrees_per_beam): int(304.0 / degrees_per_beam) + 1] = np.nan
    index, valid = grid_indices(count_in, 0.0, driver_increment(count_in), BEAMS)
    out = to_grid(values, index, valid)
    assert float(np.isnan(out).mean()) == pytest.approx(float(np.isnan(values).mean()), abs=0.005)
    # The device's 236..304 degrees are -124..-56 degrees on the output grid.
    blind = np.degrees(grid_angles(BEAMS)[np.isnan(out)])
    assert blind.min() == pytest.approx(-124.0, abs=0.3)
    assert blind.max() == pytest.approx(-56.0, abs=0.3)


@pytest.mark.parametrize("yaw_deg", [0.0, 90.0, -90.0, 37.04, 180.0])
def test_yaw_offset_turns_the_scan_into_the_robot_frame(yaw_deg):
    """An object at device bearing b appears at robot bearing b + yaw."""

    count_in = 2163
    increment = driver_increment(count_in)
    device_bearing = math.radians(20.0)
    values = np.full(count_in, 5.0, dtype=np.float32)
    values[int(round(device_bearing / increment))] = 1.0
    index, valid = grid_indices(count_in, 0.0, increment, BEAMS, math.radians(yaw_deg))
    out = to_grid(values, index, valid)
    seen = grid_angles(BEAMS)[int(np.argmin(out))]
    assert math.degrees(float(angle_error(seen, device_bearing + math.radians(yaw_deg)))) < 0.2


def test_counter_clockwise_stays_counter_clockwise():
    """Rising input index means rising output angle: the rotation sense is kept."""

    count_in = 2150
    values = np.arange(count_in, dtype=np.float32)
    index, valid = grid_indices(count_in, 0.0, driver_increment(count_in), BEAMS, math.radians(90.0))
    out = to_grid(values, index, valid)
    steps = np.diff(out)
    assert (steps >= 0).sum() >= BEAMS - 2  # one wrap at the seam


def test_scan_without_duplicate_direction_wraps_to_its_first_beam():
    """The test stand's simple scan: N beams from -pi, N * increment = 360 degrees."""

    count_in = 720
    increment = FULL_TURN / count_in
    index, valid = grid_indices(count_in, -math.pi, increment, BEAMS)
    assert valid.all()
    assert index.min() == 0 and index.max() == count_in - 1
    error = angle_error(grid_angles(BEAMS), -math.pi + index * increment)
    assert float(error.max()) <= increment / 2.0 + 1e-9


def test_partial_scan_leaves_the_rest_invalid():
    count_in = 181  # 0..180 degrees in 1 degree steps
    index, valid = grid_indices(count_in, 0.0, math.radians(1.0), BEAMS)
    out = to_grid(np.full(count_in, 2.0, dtype=np.float32), index, valid)
    degrees = np.degrees(grid_angles(BEAMS))
    assert np.isnan(out[(degrees < -1.0) & (degrees > -179.0)]).all()
    assert np.isfinite(out[(degrees > 1.0) & (degrees < 179.0)]).all()


def test_same_input_layout_gives_the_same_mapping():
    a = grid_indices(2160, 0.0, driver_increment(2160), BEAMS)
    b = grid_indices(2160, 0.0, driver_increment(2160), BEAMS)
    np.testing.assert_array_equal(a[0], b[0])


@pytest.mark.parametrize(
    "arguments",
    [
        (0, 0.0, 0.001, BEAMS),
        (1, 0.0, 0.001, BEAMS),
        (2160, 0.0, 0.0, BEAMS),
        (2160, 0.0, -0.003, BEAMS),
        (2160, 0.0, float("nan"), BEAMS),
        (2160, float("inf"), 0.003, BEAMS),
        (2160, 0.0, 0.003, 1),
    ],
)
def test_unusable_input_is_rejected(arguments):
    with pytest.raises(ValueError):
        grid_indices(*arguments)


def test_empty_values_give_only_fill():
    index, valid = grid_indices(100, 0.0, driver_increment(100), 50)
    assert np.isnan(to_grid([], index, valid)).all()


def test_delivered_configuration_is_locked_and_unmeasured():
    config = yaml.safe_load((PACKAGE / "config" / "stl27l.yaml").read_text())
    driver = config["homemy_stl27l"]["ros__parameters"]
    normalize = config["scan_normalize"]["ros__parameters"]
    assert normalize["alignment_confirmed"] is False
    assert normalize["yaw_offset_deg"] == 0.0
    assert normalize["beams"] == BEAMS
    assert normalize["input_topic"] == "/" + driver["topic_name"]
    assert normalize["output_frame"] == "lidar_link"
    # The raw scan must not be placed in space by the robot model.
    assert driver["frame_id"] != "lidar_link"
    assert driver["port_name"] == "/dev/homemy_lidar"
    assert "ttyUSB" not in (PACKAGE / "launch" / "stl27l.launch.py").read_text().replace("never /dev/ttyUSB0", "")
    assert driver["enable_angle_crop_func"] is False
    assert driver["laser_scan_dir"] is True


def test_vendor_driver_is_pinned_to_a_full_commit():
    repos = yaml.safe_load((PACKAGE / "vendor" / "ldlidar_stl_ros2.repos").read_text())
    version = repos["repositories"]["ldlidar_stl_ros2"]["version"]
    assert len(version) == 40 and all(c in "0123456789abcdef" for c in version)


def test_near_noise_shrinks_but_edges_and_far_points_stay():
    from homemy_lidar_bringup.scan_grid import smooth_near

    rng = np.random.default_rng(5)
    noise = rng.normal(0.0, 0.01, 2160)
    wall = np.full(2160, 0.40) + noise
    assert smooth_near(wall).std() < 0.55 * wall.std()
    far = np.full(2160, 3.0) + noise
    assert np.array_equal(smooth_near(far), far)

    edge = np.where(np.arange(2160) < 1000, 0.40, 0.60)              # a door frame in front of a wall
    assert np.allclose(smooth_near(edge), edge)
    leg = np.full(2160, 2.0)
    leg[500:503] = 0.8                                                # a thin chair leg stays as wide as it is
    assert np.flatnonzero(smooth_near(leg) < 1.5).tolist() == [500, 501, 502]


def test_near_smoothing_keeps_missing_beams_missing_and_can_be_off():
    from homemy_lidar_bringup.scan_grid import smooth_near

    scan = np.array([np.nan, 0.40, 0.41, np.nan, 0.42, np.inf], dtype=np.float32)
    done = smooth_near(scan)
    assert np.isnan(done[[0, 3]]).all() and np.isinf(done[5]) and np.isfinite(done[[1, 2, 4]]).all()
    assert np.array_equal(smooth_near(scan, near_m=0.0), scan, equal_nan=True)


def room_with_a_door(seed=0, air=0.0, lost=0.0, noise=0.01, leg=None):
    """Seen from 1.5 m in front of a wall with an opening of 0.7 m, the next wall 1.2 m behind it. leg: distance and width of something
    thin in the opening. The two beams on either side of an edge end in the air with ``air``. Returns the scan and which beams do."""

    angles, rng = grid_angles(BEAMS), np.random.default_rng(seed)
    front = np.where(np.cos(angles) > 0.05, 1.5 / np.maximum(np.cos(angles), 0.05), 6.0)
    behind = np.where(np.cos(angles) > 0.05, 2.7 / np.maximum(np.cos(angles), 0.05), 6.0)
    true = np.minimum(np.where(np.abs(front * np.sin(angles)) < 0.35, behind, front), 2.0 / np.maximum(np.abs(np.sin(angles)), 1e-6))
    true = np.minimum(true, 6.0)
    if leg:
        true = np.where((np.abs(leg[0] * np.sin(angles)) < leg[1] / 2) & (np.cos(angles) > 0), leg[0], true)
    beside = np.stack([np.roll(true, k) for k in (-2, -1, 1, 2)]) - true
    other = np.take_along_axis(beside, np.abs(beside).argmax(axis=0)[None], axis=0)[0]
    scan = np.where(rng.random(BEAMS) < air, true + rng.uniform(0.0, 1.0, BEAMS) * other, true)
    wrong = np.minimum(np.abs(scan - true), np.abs(scan - true - other)) > 0.15
    scan = scan + rng.normal(0.0, noise, BEAMS)
    return np.where(rng.random(BEAMS) < lost, np.nan, scan), wrong


def test_points_in_the_air_beside_an_edge_are_dropped_and_surfaces_stay():
    dropped = stayed = wrong_ones = right_ones = 0
    for seed in range(60):
        scan, wrong = room_with_a_door(seed, air=0.5, lost=0.05)
        seen = np.isfinite(scan)
        left = np.isfinite(drop_points_in_the_air(scan, FULL_TURN / BEAMS))
        assert not (left & ~seen).any()                                     # nothing is invented
        dropped, wrong_ones = dropped + int((wrong & seen & ~left).sum()), wrong_ones + int((wrong & seen).sum())
        stayed, right_ones = stayed + int((~wrong & left).sum()), right_ones + int((~wrong & seen).sum())
    assert wrong_ones > 150 and dropped / wrong_ones > 0.9
    assert stayed / right_ones > 0.98


@pytest.mark.parametrize("distance, width", [(0.5, 0.01), (1.0, 0.01), (1.0, 0.02), (2.0, 0.03), (2.6, 0.03)])
def test_a_chair_leg_or_a_rod_stays(distance, width):
    for seed in range(20):
        scan, _ = room_with_a_door(seed, leg=(distance, width))
        on_it = np.abs(scan - distance) < 0.05
        assert on_it.sum() >= 3 and np.isfinite(drop_points_in_the_air(scan, FULL_TURN / BEAMS))[on_it].mean() > 0.6


def test_a_lone_beam_and_an_empty_scan():
    scan = np.full(BEAMS, 3.0)
    scan[700] = 1.0                                     # one beam alone is no surface
    left = drop_points_in_the_air(scan, FULL_TURN / BEAMS)
    assert np.flatnonzero(np.isnan(left)).tolist() == [700]
    for nothing in (np.full(BEAMS, np.nan), [], [1.0, 2.0]):
        assert not np.isfinite(drop_points_in_the_air(nothing, 0.003)).any()
