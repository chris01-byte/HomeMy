"""The poses of the arms that driving knows, and the outline with a hand that carries something (no ROS)."""

import math
import pathlib

import numpy as np
import pytest
import yaml

from homemy_motion_gate.arms_core import CARRYING, HANGING, JOINTS, REACHING_OUT, ArmPoses
from homemy_motion_gate.motion_gate_node import load_outline
from homemy_motion_gate.protection_core import FootprintGuard, Outline

GEOMETRY = pathlib.Path(__file__).resolve().parents[2] / "homemy_description" / "config" / "geometry.yaml"
TABLE = yaml.safe_load(GEOMETRY.read_text())


def pose(*degrees, names=JOINTS):
    return ArmPoses(TABLE["arm_poses"]).name(names, [math.radians(v) for v in degrees])


@pytest.mark.parametrize("degrees, name", [
    ((0, 0, 0, 0, 0, 0), HANGING), ((1, 2, -4, 3, -4, 2), HANGING),
    ((0, 0, 5, 25, 90, 65), CARRYING), ((1, -1, 4, 30, 89, 40), CARRYING), ((0, 0, 5, 35, 90, 15), CARRYING),    # gripped with it 20 and 40 degrees down
    ((0, 0, 0, 90, 90, 0), REACHING_OUT),           # "tragen" of the arm repository: 9 cm more in front, and further around in a turn
    ((0, 0, 0, 50, 90, 0), REACHING_OUT), ((-55, 88, 134, 107, 161, 41), REACHING_OUT), ((0, 0, 5, 25, 90, 72), REACHING_OUT), ((0, 0, 9, 25, 90, 65), REACHING_OUT),
])
def test_names_what_the_arm_does(degrees, name):
    assert pose(*degrees) == name


def test_a_message_without_all_joints_says_nothing():
    assert pose(0, 0, 0, 0, 0, names=JOINTS[:5]) is None
    assert pose(0, 0, 0, 0, 0, math.nan) is None
    assert pose(65, 90, 25, 5, 0, 0, names=JOINTS[::-1]) == CARRYING            # in any order


def test_refuses_a_table_that_names_no_range():
    broken = {name: dict(TABLE["arm_poses"][name]) for name in (HANGING, CARRYING)}
    broken[CARRYING]["highest"] = broken[CARRYING]["lowest"]
    with pytest.raises(ValueError):
        ArmPoses(broken)


def test_a_carrying_hand_reaches_ahead_but_not_aside_and_not_out_of_the_turn():
    hanging, carrying = load_outline(str(GEOMETRY)), load_outline(str(GEOMETRY), carrying=True)
    ahead, beside = np.array([[0.20, 0.24], [0.20, -0.24]]), np.array([[-0.09, 0.33], [0.10, -0.33]])
    assert (hanging.signed_distance(ahead) > 0.05).all() and (carrying.signed_distance(ahead) < 0.0).all()
    assert carrying.signed_distance(beside) == pytest.approx([0.02, 0.019], abs=1e-3)
    assert carrying.signed_distance(np.array([[0.20, 0.0]]))[0] > 0.08          # between the hands it is free
    turning = np.linspace(0, 2 * math.pi, 360)
    around = 0.35 * np.stack([np.cos(turning), np.sin(turning)], axis=1)
    assert carrying.max_radius() < 0.348 and (carrying.signed_distance(around) > 0.0).all()


def test_the_distance_to_a_hand_is_exact():
    square = Outline(-0.1, 0.1, 0.1, 0.0, hands=((0.2, 0.2), (0.3, 0.2), (0.3, 0.3), (0.2, 0.3)))
    points = np.array([[0.25, 0.25], [0.35, 0.25], [0.34, 0.33], [0.25, -0.35], [0.25, -0.21]])
    assert square.signed_distance(points) == pytest.approx([-0.05, 0.05, 0.05, 0.05, -0.01])
    grown = square.grown(0.05, 0.02)
    assert grown.signed_distance(np.array([[0.36, 0.25], [0.25, 0.33]])) == pytest.approx([0.01, 0.01])
    for wrong in (((0.0, 0.1), (0.1, 0.1)), ((0.0, -0.1), (0.1, 0.1), (0.0, 0.2)), ((0, 0.1), (0.1, 0.1), (0.02, 0.12), (0, 0.2))):
        with pytest.raises(ValueError):
            Outline(-0.1, 0.1, 0.1, 0.0, hands=wrong)


def test_the_guard_stops_before_the_hand_touches():
    post = np.array([[0.30, 0.24], [0.30, 0.245]])
    guard = FootprintGuard(load_outline(str(GEOMETRY)), margin_m=0.03, horizon_s=1.0)
    assert guard.check(0.10, 0.0, post).allowed
    guard.outline = load_outline(str(GEOMETRY), carrying=True)
    assert not guard.check(0.10, 0.0, post).allowed and guard.check(-0.05, 0.0, post).allowed
