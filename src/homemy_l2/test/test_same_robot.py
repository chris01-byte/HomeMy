"""This package and the rest of the robot's software must mean the same robot.

Dimensions, topics and limits that exist twice are compared here, so that nobody changes only one of them.
"""

import math
import sys
from pathlib import Path

import pytest
import yaml

from homemy_l2.approach import ApproachLimits
from homemy_l2.drive import BLIND, ODOMETRY, SCANNER
from homemy_l2.latch import STEERED_BACK, UNSEEN_BACK_AGE, LatchLimits
from homemy_l2.zones import ARMS_FRONT, AXLE, FRONT, HANDS, MISSIONS, REAR, SIDE, SWING

SRC = Path(__file__).resolve().parents[2]
OURS = Path(__file__).resolve().parents[1] / "config"


def read(path):
    path = SRC / path
    if not path.is_file():
        pytest.skip(f"{path.name} is not here")
    return path.read_text()


def parameters(path, node):
    return yaml.safe_load(read(path))[node]["ros__parameters"]


def test_dimensions():
    g = yaml.safe_load(read("homemy_description/config/geometry.yaml"))     # x from the axle, here from the robot's centre
    base, arms, lidar = g["base_outline"], g["hanging_arms"], g["lidar"]
    assert AXLE == g["design_to_base_link_x"]
    assert (FRONT, REAR) == (pytest.approx(base["x_max"] + AXLE), pytest.approx(base["x_min"] + AXLE, abs=0.005))
    assert SIDE == arms["y_outer"] and ARMS_FRONT >= max(arms["x_max"] + AXLE, -arms["x_min"] - AXLE)
    ahead, beside = zip(*g["carrying_hands"]["outline"])
    assert HANDS == (pytest.approx(max(ahead) + AXLE, abs=0.001), pytest.approx(min(beside))) and max(beside) <= SIDE + 0.001
    corner = math.hypot(-base["x_min"] - base["corner_radius"], base["y_half"] - base["corner_radius"]) + base["corner_radius"]
    assert SWING == pytest.approx(corner, abs=0.003)
    assert SCANNER == pytest.approx((lidar["x"] + AXLE, lidar["y"], lidar["z"]))


def test_blind_sectors_of_the_small_lidar():
    mask = parameters("homemy_lidar_bringup/config/scan_mask.yaml", "scan_mask")
    sectors = {(a, b) for a, b in zip(mask["sector_start_deg"], mask["sector_end_deg"])}
    assert sectors == {*BLIND, *((-b, -a) for a, b in BLIND)}
    assert mask["margin_deg"] == 1.5


def test_topics():
    ours = yaml.safe_load((OURS / "l2.yaml").read_text())["l2_filter"]["ros__parameters"]
    latch = yaml.safe_load((OURS / "nav2_l2.yaml").read_text())["stop_latch"]["ros__parameters"]
    door_path = read("homemy_navigation/homemy_navigation/door_path_node.py")
    assert f'"{ours["door_side_margin_topic"]}"' in door_path and f'"{latch["steered_back_topic"]}"' in door_path
    gate = parameters("homemy_motion_gate/config/motion_gate.yaml", "motion_gate")
    mask = parameters("homemy_lidar_bringup/config/scan_mask.yaml", "scan_mask")
    assert "/" + ours["scan_topic"].lstrip("/") == mask["output_topic"] == gate["scan_topic"]
    assert f'"hands_ahead_topic", "{ours["hands_ahead_topic"]}"' in read("homemy_motion_gate/homemy_motion_gate/motion_gate_node.py")
    table = yaml.safe_load((OURS / "l2.yaml").read_text())["table_approach"]["ros__parameters"]
    assert ours["moved_topic"] == latch["moved_topic"] == table["moved_topic"]
    assert f'"{ours["moved_topic"]}"' in read("homemy_navigation/homemy_navigation/localization_manager_node.py")


def test_the_latch_lets_it_go_back_from_a_table_as_far_as_the_table_program_wants_and_hardly_further():
    """Owner, 2026-12-25: 45 cm at most, also after a restart, when nobody knows how the robot has come."""
    limits, latch = ApproachLimits(), yaml.safe_load((OURS / "nav2_l2.yaml").read_text())["stop_latch"]["ros__parameters"]
    assert limits.away - (limits.stand - limits.closer) <= latch["straight_back"] <= 0.45


def test_the_latch_ends_the_way_back_where_door_path_does():
    """Owner, 2026-12-23: 30 cm at most, in a door and at the edge of a carpet. One argument sets both for trials with more."""
    read("homemy_navigation/homemy_navigation/door_path.py")
    latch = yaml.safe_load((OURS / "nav2_l2.yaml").read_text())["stop_latch"]["ros__parameters"]
    assert latch["steered_back"] == LatchLimits().steered_back == 0.30
    assert 'DeclareLaunchArgument("go_back_to_turn_m", default_value="0.30"' in read("homemy_navigation/launch/navigation.launch.py")
    assert '"go_back_to_turn_m"' in (OURS.parent / "launch" / "l2.launch.py").read_text()
    sys.path.insert(0, str(SRC / "homemy_navigation"))
    try:
        limits = pytest.importorskip("homemy_navigation.door_path").Limits()
    finally:
        sys.path.pop(0)
    assert limits.back == STEERED_BACK and limits.back_age <= UNSEEN_BACK_AGE


def test_missions_drive_as_fast_as_the_stop_is_judged():
    assert parameters("homemy_motion_gate/config/motion_gate.yaml", "motion_gate")["mission_max_linear_mps"] == MISSIONS


def test_the_odometry_comes_as_often_as_simulated():
    """The drive sends it after reading both encoders, not in every round. With the gyro mixed in, the EKF sends it instead."""
    drive = parameters("homemy_drivebase/config/homemy_drivebase.yaml", "drivebase")
    round_s, reading_s = 1 / drive["update_rate_hz"], drive["encoder_feedback_period_s"]
    assert math.ceil(reading_s / round_s - 1e-6) * round_s == pytest.approx(ODOMETRY)
    assert 1 / parameters("homemy_state_estimation/config/ekf_yaw_rate.yaml", "odometry_ekf")["frequency"] <= ODOMETRY
