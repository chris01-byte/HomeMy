"""An arm whose hand carries something: the same in the simulation as in the outline that driving counts with."""

import math
import pathlib

import numpy as np
import pytest
import yaml

from homemy_simulation import carried

ROOT = pathlib.Path(__file__).resolve().parents[1]
GEOMETRY = ROOT.parent / "homemy_description" / "config" / "geometry.yaml"
SHAPE = yaml.safe_load(GEOMETRY.read_text())


def corners(part):
    """Points around a slice with its rounded corners, base_footprint."""

    _, _, x0, x1, y0, y1, r = part
    turn = np.linspace(0, 2 * math.pi, 73)
    return np.array([(x + r * math.cos(a), y + r * math.sin(a)) for x in (x0 + r, x1 - r) for y in (y0 + r, y1 - r) for a in turn])


def test_understands_what_the_hands_hold():
    assert carried.parse("") == {} and carried.parse("right:mug, left:can") == {"right": "mug", "left": "can"}
    assert carried.parse("both:bottle") == {"left": "bottle", "right": "bottle"}
    for wrong in ("mug", "right:piano", "middle:mug", "both:can,left:mug"):
        with pytest.raises(ValueError):
            carried.parse(wrong)


@pytest.mark.parametrize("name", carried.THINGS)
def test_hand_and_thing_stay_inside_the_outline_that_driving_counts_with(name):
    hands, ahead = SHAPE["carrying_hands"], SHAPE["design_to_base_link_x"]
    outline = np.array(hands["outline"]) + (ahead, 0.0)
    edges = np.roll(outline, -1, axis=0) - outline
    for part in (*carried.ARM[1:], carried.thing_part(carried.THINGS[name])):
        points = corners(part)
        points = points[points[:, 0] > ahead - 0.0416]                      # further back is the hanging arm
        side = edges[:, 0] * (points[:, None, 1] - outline[:, 1]) - edges[:, 1] * (points[:, None, 0] - outline[:, 0])
        assert (side <= 0.002 * np.hypot(*edges.T)).all(), part              # 2 mm: slices are a little coarser than the arm
        assert hands["z_bottom"] <= part[0] and part[1] <= hands["z_top"]


def test_the_angles_are_those_that_driving_knows():
    for name, pose in SHAPE["arm_poses"].items():
        assert all(low <= told <= high for low, told, high in zip(pose["lowest"], pose["told"], pose["highest"])), name
    told = carried.angles(SHAPE, {"left": "mug"})
    assert told["right"] == [0.0] * 6 and told["left"][4] == pytest.approx(math.radians(90))
