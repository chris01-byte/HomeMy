"""The simulated person drives the mapping route of every world, faster than real time.

With both motors' ramps in rough form and the real obstacle protection of the motion gate, which knows
the hanging arms: a route that gets stuck in a door shows up here in seconds, not after ten minutes in
the end-to-end test.
"""

import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from homemy_motion_gate.motion_gate_node import load_outline
from homemy_motion_gate.protection_core import FootprintGuard
from homemy_simulation.sim_controller_node import load_follower
from homemy_simulation.world import FloorPlanWorld, RobotGeometry

ROOT = Path(__file__).resolve().parents[1]
GEOMETRY = ROOT.parent / "homemy_description" / "config" / "geometry.yaml"
GATE = yaml.safe_load((ROOT.parent / "homemy_motion_gate" / "config" / "motion_gate.yaml").read_text())["motion_gate"]["ros__parameters"]


def drive(world, person, fast, minutes):
    """Follow the route; returns the rooms seen."""

    guard = FootprintGuard(load_outline(str(GEOMETRY)), margin_m=GATE["protection_margin_m"], horizon_s=GATE["protection_horizon_s"],
                           min_lookahead_m=GATE["protection_min_lookahead_m"], min_points=GATE["protection_min_points"])
    half, wheels, held, rooms = 0.3994 / 2, np.zeros(2), 0, set()
    beams, rng = np.radians(np.arange(-180, 180, 1.0)), np.random.default_rng(3)
    for tick in range(round(20 * 60 * minutes)):
        if person.done:
            break
        turn, forward = person.press(tuple(world.pose))
        v, w = (fast if forward and not turn else 0.12) * forward, 0.4 * turn
        if tick % 2 == 0:
            _, ranges = world.laser(angles=beams, noise_m=0.01, rng=rng)
            seen = (ranges > 0.4) & (ranges < 2.0)
            points = np.stack((0.0694 + ranges * np.cos(beams), ranges * np.sin(beams)), axis=1)[seen]
        if not guard.check(v, w, points).allowed:
            held = 10                               # the gate opens again after 0.5 s
        if held:
            held, v, w = held - 1, 0.0, 0.0
        goal = np.array([v - w * half, v + w * half])
        for _ in range(5):
            wheels += np.clip(goal - wheels, -0.02, 0.02)       # a ramp of about 0.1 s
            world.integrate_span(((wheels[0] + wheels[1]) / 2, (wheels[1] - wheels[0]) / (2 * half)), 0.01)
        rooms.add(world.room_of(world.pose[:2]))
    assert person.done, (person.index, world.pose)
    assert not world.collision
    return rooms


def test_flat_test_apartment():
    path = str(ROOT / "worlds" / "testwohnung.json")
    world = FloorPlanWorld.from_file(path, RobotGeometry.from_yaml_dict(yaml.safe_load(GEOMETRY.read_text())))
    assert drive(world, load_follower(path), 0.20, 5) >= set(world.rooms)


def test_home_in_three_dimensions():
    pytest.importorskip("mujoco")
    from homemy_simulation import mujoco_world

    path = str(ROOT / "worlds" / "zuhause_1.json")
    world = mujoco_world.load(path, str(GEOMETRY), str(ROOT / "config" / "mass_model.yaml"))
    assert drive(world, load_follower(path), 0.12, 7) >= set(world.home.rooms)
    assert world.minimum_clearance > 0.03 and math.degrees(max(map(abs, world.tilt))) < 0.5
