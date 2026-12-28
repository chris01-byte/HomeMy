"""What the LiDAR check tool tells the person at the robot."""

import math
import pathlib

import numpy as np
import pytest
from sensor_msgs.msg import LaserScan

from homemy_lidar_bringup.lidar_check import load_mask, print_sectors, print_stats
from homemy_lidar_bringup.scan_grid import grid_angles

PACKAGE = pathlib.Path(__file__).resolve().parents[1]
DELIVERED = PACKAGE / "config" / "scan_mask.yaml"
TEMPLATE = PACKAGE.parent / "homemy_bringup" / "config" / "robot_local.example.yaml"


def scans(turned_deg, beside=(), count=12):
    """Scans of a LiDAR whose zero direction points ``turned_deg`` to the left, with the struts and webs of the robot in them."""

    angles = np.degrees(grid_angles(2160))
    rng, out = np.random.default_rng(3), []
    for _ in range(count):
        ranges = 2.5 + rng.normal(0.0, 0.05, len(angles))
        for start, end, distance in [(s + 1.5, e - 1.5, 0.25) for s, e in load_mask(DELIVERED)] + list(beside):
            seen = (angles + turned_deg - start) % 360.0 <= end - start
            ranges[seen] = distance + rng.normal(0.0, 0.001, int(seen.sum()))
        scan = LaserScan(angle_min=-math.pi, angle_increment=2 * math.pi / 2160, range_min=0.02, range_max=25.0)
        scan.ranges = ranges.tolist()
        out.append(scan)
    return out


def test_it_says_how_the_lidar_is_mounted(capsys):
    assert print_sectors(scans(92.0), [DELIVERED], yaw_offset=lambda: 0.0) == 0
    assert "yaw_offset_deg: 92.0\n" in capsys.readouterr().out
    assert print_sectors(scans(-3.0), [DELIVERED], yaw_offset=lambda: 92.0) == 0        # entered roughly at first
    assert "yaw_offset_deg: 89.0\n" in capsys.readouterr().out
    assert print_sectors(scans(-8.0), [DELIVERED], yaw_offset=lambda: -178.0) == 0
    assert "yaw_offset_deg: 174.0\n" in capsys.readouterr().out
    assert print_sectors(scans(92.0), [DELIVERED]) == 0                                 # scan_normalize does not answer
    assert "bisheriger Wert + 92.0" in capsys.readouterr().out


def test_with_the_right_direction_every_part_lies_in_the_mask(capsys):
    assert print_sectors(scans(0.0), [DELIVERED], yaw_offset=lambda: 92.0) == 0
    said = capsys.readouterr().out
    assert "jeder Maskensektor ist bestätigt" in said and "yaw_offset_deg" not in said
    assert print_sectors(scans(0.0, beside=[(5.0, 20.0, 0.4)]), [DELIVERED], yaw_offset=lambda: 92.0) == 1
    assert "Wegräumen" in capsys.readouterr().out


def test_the_local_file_is_laid_over_the_delivered_mask(tmp_path):
    if TEMPLATE.is_file():
        assert load_mask(DELIVERED, TEMPLATE) == load_mask(DELIVERED)
    local = tmp_path / "robot_local.yaml"
    local.write_text("scan_mask:\n  ros__parameters:\n    margin_deg: 2.0\n")
    assert load_mask(DELIVERED, local)[0] == pytest.approx((70.9, 78.1))
    local.write_text("drivebase:\n  ros__parameters:\n    dry_run: false\n")
    assert load_mask(DELIVERED, local) == load_mask(DELIVERED)


def test_it_counts_beams_that_get_lost_whatever_number_of_beams_a_scan_has(capsys):
    rng, out = np.random.default_rng(6), []
    for beams in (2146, 2160, 2176, 2151, 2169, 2160):
        ranges = np.where(np.arange(beams) < beams // 2, 1.0, 3.0)
        ranges[rng.random(beams) < 0.1] = np.nan
        scan = LaserScan(angle_min=0.0, angle_max=2 * math.pi, angle_increment=2 * math.pi / (beams - 1), range_min=0.02, range_max=25.0)
        scan.ranges = ranges.tolist()
        out.append(scan)
    print_stats(out, [0.01] * len(out))
    said = capsys.readouterr().out
    lost = float(said.split("verlorene Strahlen      : ")[1].split(" %")[0].replace(",", "."))
    assert lost == pytest.approx(10.0, abs=1.5) and "0 % der Strahlen neben 2 Kanten" in said
