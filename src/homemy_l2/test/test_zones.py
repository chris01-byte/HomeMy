from pathlib import Path

import pytest
import yaml

from homemy_l2.zones import FRONT, MIN_POINTS, REAR, SIDE, stopping_distance, zones

CONFIG = Path(__file__).resolve().parents[1] / "config" / "nav2_l2.yaml"


def test_configuration_matches_the_calculation():
    zone = yaml.safe_load(CONFIG.read_text())["collision_monitor"]["ros__parameters"]["stop_zone"]
    assert zone["velocity_polygons"] == [z.name for z in zones()]
    assert zone["min_points"] == MIN_POINTS
    for z in zones():
        given = zone[z.name]
        assert yaml.safe_load(given["points"]) == [pytest.approx(list(p)) for p in z.points], z.name
        assert (given["linear_min"], given["linear_max"]) == z.linear
        assert (given["theta_min"], given["theta_max"]) == z.turning


@pytest.mark.parametrize("speed, distance", [(0.0, 0.02), (0.05, 0.0375), (0.3, 0.2), (0.5, 0.42)])
def test_stopping_distance(speed, distance):
    assert stopping_distance(speed) == pytest.approx(distance)


def test_every_zone_holds_the_robot_and_the_distance_to_stop():
    corners = [(x, y) for x in (FRONT, REAR) for y in (SIDE, -SIDE)]
    for z in zones():
        assert all(z.holds(*c) for c in corners), z.name
        assert not z.holds(FRONT + 5, 0)
    for z in zones()[:4]:
        assert z.holds(FRONT + stopping_distance(z.linear[1]) - 1e-9, 0)


def test_the_robot_can_creep_to_a_table():
    # the J1 axis stands 0.25 to 0.30 m from the edge, docs/knowledge/table-approach.md
    assert not zones()[0].holds(0.25, 0)
