from pathlib import Path

import numpy as np
import pytest
import yaml
from conftest import BODY_MODEL

from homemy_l2.robot_model import load_body
from homemy_l2.zones import (AXLE, BODY, FRONT, MIN_POINTS, REAR, ROOM, SIDE, SWING, body_distance, stopping_distance,
                             with_room, zones)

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


@pytest.mark.parametrize("speed, distance", [(0.0, 0.03), (0.05, 0.0475), (0.3, 0.21), (0.5, 0.43)])
def test_stopping_distance(speed, distance):
    assert stopping_distance(speed) == pytest.approx(distance)


def test_every_zone_holds_the_robot_and_the_distance_to_stop():
    front, rear = [(FRONT, 0.25), (FRONT, -0.25)], [(REAR, 0.25), (REAR, -0.25)]
    arms = [(x, y) for x in (0.055, -0.055) for y in (0.314, -0.314)]       # hanging, hardware/arm-body-model/homemy.yaml
    *forward, creep_back, turn, back, other = zones()
    for z in forward:
        assert all(z.holds(*c) for c in front + arms), z.name
        assert z.holds(FRONT + stopping_distance(z.linear[1]) - 1e-9, 0)
        assert not any(z.holds(*c) for c in rear + [(REAR - 0.01, 0)])      # its back to a wall it can still leave
    assert all(turn.holds(*c) and other.holds(*c) for c in front + rear + arms)
    assert all(back.holds(*c) for c in rear + arms) and not any(back.holds(*c) for c in front)
    assert back.holds(REAR - stopping_distance(0.15) + 1e-9, 0) and creep_back.holds(REAR - stopping_distance(0.05) + 1e-9, 0)


def test_reach_is_the_front_of_every_zone():
    creep = zones()[0]
    assert creep.reach(np.array([0.0, 0.27, -0.27, 0.32, -0.32, 0.34])).tolist() == [0.25, 0.25, 0.25, 0.11, 0.11, -np.inf]
    for z in zones()[1:4]:
        assert z.reach(np.array([0.0, 0.32])).tolist() == [z.points[0][0]] * 2


def test_the_slowest_zone_is_as_wide_as_the_arms_only_as_far_as_they_come():
    """A door handle beside the way, 0.32 m from the middle: the robot must stop for it in front of an arm, not in front of the base."""

    creep, slow = zones()[:2]
    ahead = 0.055 + stopping_distance(creep.linear[1])                  # the front edge of the hanging arms
    assert all(creep.holds(x, y) for x in np.arange(-0.05, ahead, 0.01) for y in (0.32, -0.32))
    assert not any(creep.holds(x, y) for x in np.arange(ahead + 0.01, 0.4, 0.01) for y in (0.32, -0.32))
    assert creep.holds(FRONT + 0.04, 0.27) and slow.holds(FRONT + 0.04, 0.32)       # the base, and faster drives


def test_more_room_only_ahead():
    creep = zones()[0]
    wide = with_room(creep)
    assert wide.reach(np.array([0.0, 0.32, 0.34])).tolist() == pytest.approx([0.25 + ROOM, 0.11 + ROOM, -np.inf])
    assert min(x for x, _ in wide.points) == min(x for x, _ in creep.points)


def test_many_points_at_once_are_judged_like_one_by_one():
    x, y = np.meshgrid(np.arange(-0.605, 0.7, 0.03), np.arange(-0.5, 0.5, 0.0301))
    for z in zones():
        found = z.holds(x, y)
        assert found.shape == x.shape and found.any()
        assert found.ravel().tolist() == [bool(z.holds(a, b)) for a, b in zip(x.ravel(), y.ravel())], z.name
    assert z.holds(np.empty(0), np.empty(0)).sum() == 0


def test_creeping_back_looks_only_behind_the_arms():
    """A door handle 2 cm beside or in front of an arm must not hold the robot there."""
    [zone] = [z for z in zones() if z.name == "creep_back"]
    assert not any(zone.holds(x, y) for x in np.arange(-0.049, 0.3, 0.01) for y in np.arange(-0.4, 0.41, 0.01))
    behind = REAR - stopping_distance(0.05)
    assert zone.holds(behind + 1e-9, 0) and zone.holds(-0.07, 0.315) and zone.holds(-0.07, -0.315)
    assert not zone.holds(behind - 0.02, 0) and not zone.holds(-0.20, 0.31)     # a door post beside the rear
    assert zone.linear == (-0.05, 0.0) and [z.name for z in zones()].index("creep_back") < [z.name for z in zones()].index("turn")


def test_the_round_zone_holds_the_whole_turn_around_the_axle():
    [zone] = [z for z in zones() if z.name == "turn"]
    for a in np.radians(np.arange(0, 360, 5)):
        assert zone.holds(AXLE + (SWING + 0.04) * np.cos(a), (SWING + 0.04) * np.sin(a))
    assert not zone.holds(AXLE - SWING - 0.09, 0) and not zone.holds(AXLE, SWING + 0.09)


def test_the_robot_can_creep_to_a_table():
    # the J1 axis stands 0.25 to 0.30 m from the edge, docs/knowledge/table-approach.md
    assert not zones()[0].holds(0.251, 0)


def test_three_boxes_stand_for_the_body():
    for part in load_body(BODY_MODEL).boxes:
        low, high = part.centre - part.size / 2, part.centre + part.size / 2
        assert any((low >= np.array(lo) - 0.01).all() and (high <= np.array(hi) + 0.01).all() for lo, hi in BODY), part
    assert body_distance(np.array([[0.305, 0, 0.1], [0.24, 0, 0.8], [0.0, 0.0, 0.2]])) == pytest.approx([0.1, 0.1, 0.0])


def test_older_measurements_need_more_room():
    assert stopping_distance(0.4, 0.25) - stopping_distance(0.4, 0.15) == pytest.approx(0.04)


def test_the_l2_itself_belongs_to_the_body():
    """The filter hides what is within 3 cm of its box, so something there must count as close."""
    assert body_distance(np.array([[0.27, 0.0, 0.95]])) == pytest.approx([0.04])
