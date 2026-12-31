"""What the robot takes behind a strut of its LiDAR by its own motion stays known to the motion gate."""

import math
import pathlib

import numpy as np
import pytest
import yaml

from homemy_motion_gate.behind_the_struts import BehindTheStruts, blind_beams
from homemy_motion_gate.motion_gate_node import load_outline
from homemy_motion_gate.protection_core import FootprintGuard, SteadyScan, scan_to_points

SRC = pathlib.Path(__file__).resolve().parents[2]
OUTLINE = load_outline(str(SRC / "homemy_description" / "config" / "geometry.yaml"))
LIDAR = 0.0694, 0.0, 0.0
MASK = yaml.safe_load((SRC / "homemy_lidar_bringup" / "config" / "scan_mask.yaml").read_text())["scan_mask"]["ros__parameters"]
STEP = 2 * math.pi / 2160
BEAMS = -math.pi + STEP * np.arange(2160)
BLIND = np.any([(np.degrees(BEAMS) > a - MASK["margin_deg"]) & (np.degrees(BEAMS) < b + MASK["margin_deg"])
                for a, b in zip(MASK["sector_start_deg"], MASK["sector_end_deg"])], axis=0)
# As at the door of home w1_4, metres from the axle of the robot, which looks 9.5 degrees past it: the end of the wall behind its left arm.
CORNER = -0.523, -0.375, 0.223, 1.0


def scan(robot, boxes, rng=None):
    """Ranges of the masked scan from there. boxes: (x_min, x_max, y_min, y_max) of what stands there."""

    x, y, yaw = robot
    eye = np.array([x + LIDAR[0] * math.cos(yaw), y + LIDAR[0] * math.sin(yaw)])
    way = np.stack([np.cos(BEAMS + yaw), np.sin(BEAMS + yaw)], axis=1)
    far = np.full(len(BEAMS), 6.0)
    for x0, x1, y0, y1 in boxes:
        with np.errstate(divide="ignore"):
            a, b = (np.array([x0, y0]) - eye) / way, (np.array([x1, y1]) - eye) / way
        enters, leaves = np.minimum(a, b).max(axis=1), np.maximum(a, b).min(axis=1)
        far = np.where((enters <= leaves) & (enters > 0.0), np.minimum(far, enters), far)
    far = far if rng is None else far + rng.normal(0.0, 0.01, len(far))
    return np.where(BLIND, np.nan, far)


def points(ranges):
    return scan_to_points(ranges, -math.pi, STEP, 0.05, 12.0, LIDAR[:2], 0.0)


def look(memory, now, robot, boxes):
    ranges = scan(robot, boxes)
    return memory.look(now, robot, points(ranges), ranges, -math.pi, STEP, LIDAR)


def room(robot, box):
    """m between the outline of the robot there and the corner of the box next to it."""

    at = np.array([[box[1], y] for y in np.linspace(box[2], box[2] + 0.2, 400)] + [[x, box[2]] for x in np.linspace(box[0], box[1], 400)]) - robot[:2]
    c, s = math.cos(robot[2]), math.sin(robot[2])
    return float(OUTLINE.signed_distance(np.column_stack([c * at[:, 0] + s * at[:, 1], c * at[:, 1] - s * at[:, 0]])).min())


@pytest.mark.parametrize("remembers", [False, True])
def test_going_straight_back_the_arm_stops_in_front_of_the_corner_that_got_behind_a_strut(remembers):
    """Home w1_4, whole software, GitHub, 2026-12-30: the first touch in five rounds through the homes of others."""

    rng, yaw = np.random.default_rng(1), math.radians(9.5)
    guard, steady, memory = FootprintGuard(OUTLINE, 0.03, 1.0, min_points=2), SteadyScan(3, 0.02, 6, 0.01), BehindTheStruts()
    gone, holds = 0.0, []
    for i in range(120):
        robot = -gone * math.cos(yaw), -gone * math.sin(yaw), yaw
        ranges = steady.add(0.1 * i, scan(robot, [CORNER], rng))
        seen = points(ranges)
        hidden = memory.look(0.1 * i, robot, seen, ranges, -math.pi, STEP, LIDAR)
        holds.append(i >= 20 and not guard.check(-0.05, 0.0, np.vstack([seen, hidden]) if remembers else seen, 0.01).allowed)
        if holds[-4:-3] == [True]:                  # until the wheels stand it takes 0.3 s
            break
        gone += 0.005 if i >= 20 else 0.0           # it has stood there for a while
    # Recorded there: 0.3 cm after 18.5 cm.
    assert room(robot, CORNER) > 0.03 if remembers else room(robot, CORNER) < 0.005
    assert gone == pytest.approx(0.12 if remembers else 0.185, abs=0.01)


def test_what_it_can_look_at_again_counts_as_the_scan_shows_it():
    memory, back = BehindTheStruts(), lambda m: (-m, 0.0, 0.0)
    post = (-0.36, -0.33, 0.27, 0.30)
    assert len(look(memory, 0.0, back(0.0), [post])) == 0           # it is in view
    for i in range(1, 11):
        hidden = look(memory, 0.1 * i, back(0.01 * i), [post])
    assert len(hidden) > 5 and np.abs(hidden - (-0.33 + 0.10, 0.285)).max() < 0.035         # behind the strut, and it stands where it stood
    # Somebody takes it away. As long as nobody can look there, it may still be there. Back where it was in view, the robot sees that it has gone.
    assert len(look(memory, 1.1, back(0.10), [])) > 5
    assert len(look(memory, 1.2, back(0.0), [])) == 0
    assert len(look(memory, 1.3, back(0.10), [])) == 0


def test_what_comes_by_itself_while_the_robot_stands_is_not_remembered():
    """A foot beside it that walks on. Otherwise it would hold the robot for minutes, and nobody could see why."""

    memory = BehindTheStruts()
    for i in range(30):
        x = -0.55 + 0.02 * i
        hidden = look(memory, 0.1 * i, (0.0, 0.0, 0.0), [(x, x + 0.10, 0.40, 0.65)])
    assert len(hidden) == 0


def test_after_five_minutes_it_may_have_gone_and_without_the_wheels_nobody_knows_where_it_is():
    for forgets in (lambda m: look(m, 301.0, (-0.10, 0.0, 0.0), []), lambda m: (m.forget(), look(m, 1.0, (-0.10, 0.0, 0.0), []))[1]):
        memory = BehindTheStruts()
        look(memory, 0.0, (0.0, 0.0, 0.0), [(-0.36, -0.33, 0.27, 0.30)])
        assert len(look(memory, 0.1, (-0.10, 0.0, 0.0), [])) > 5
        assert len(forgets(memory)) == 0


def test_a_beam_or_two_without_an_echo_hide_nothing_but_a_sector_does_even_across_the_seam():
    ranges = np.full(2160, 2.0)
    ranges[[5, 6, 700, 1400, 1401, 1402]] = np.nan
    ranges[1000:1040] = np.nan
    ranges[2140:] = ranges[:3] = np.nan
    found = np.flatnonzero(blind_beams(ranges, STEP))
    assert found.tolist() == [0, 1, 2, *range(1000, 1040), *range(2140, 2160)]
    assert blind_beams(np.full(2160, np.nan), STEP).all() and not blind_beams(np.full(2160, 1.0), STEP).any()
    assert (blind_beams(np.where(BLIND, np.nan, 2.0), STEP) == BLIND).all()


def test_the_memory_stays_small():
    """It drives to and fro beside a wall for ten minutes."""

    memory = BehindTheStruts()
    for i in range(3000):
        hidden = look(memory, 0.2 * i, (0.30 * math.sin(0.02 * i), 0.0, 0.3 * math.sin(0.013 * i)), [(-3.0, 3.0, 0.36, 0.40)])
    assert len(hidden) < 400
