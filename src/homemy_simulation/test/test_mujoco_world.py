"""HomeMy with weight, casters and both motors in a virtual home. Needs MuJoCo; skipped without it."""

import math
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("mujoco")
from homemy_simulation import mujoco_world as mw  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FILES = (str(ROOT / "worlds" / "zuhause_1.json"), str(ROOT.parent / "homemy_description" / "config" / "geometry.yaml"),
         str(ROOT / "config" / "mass_model.yaml"))
HALL = [5.9, 2.95, 0.0]


def drive(world, command, seconds, dt=0.01):
    turned, last = 0.0, world.pose[2]
    for _ in range(round(seconds / dt)):
        world.integrate_span(command, dt)
        yaw = world.pose[2]
        turned += math.atan2(math.sin(yaw - last), math.cos(yaw - last))
        last = yaw
    return turned


def test_stands_still_and_level():
    world = mw.load(*FILES)
    before = world.pose
    drive(world, (0.0, 0.0), 2.0)
    assert np.abs(world.pose - before).max() < 1e-3
    assert max(abs(a) for a in world.tilt) < math.radians(0.3) and abs(world.centre[2]) < 0.002


def test_drives_straight_as_far_as_its_wheels_turn():
    world = mw.load(*FILES)
    x, y, _ = world.pose
    drive(world, (0.1, 0.0), 10.0)
    assert world.pose[0] - x == pytest.approx(1.0, abs=0.01) and abs(world.pose[1] - y) < 0.01
    assert world.wheel_angles == pytest.approx([1.0, 1.0], abs=0.005)
    assert world.velocity == pytest.approx([0.1, 0.0], abs=0.003)


def test_turns_about_the_axle_and_not_about_its_centre():
    world = mw.load(*FILES, start=HALL)
    axle, centre = world.pose[:2].copy(), world.centre[:2].copy()
    turned = drive(world, (0.0, 0.4), math.pi / 0.4)
    assert turned == pytest.approx(math.pi, rel=0.05)
    assert np.linalg.norm(world.pose[:2] - axle) < 0.02
    assert np.linalg.norm(world.centre[:2] - centre) == pytest.approx(2 * 0.0906, abs=0.02)


def test_hard_stop_keeps_the_casters_down_at_amadeus_speed():
    """0.12 m/s to zero in 0.1 s. At 0.5 m/s the same stop would tip HomeMy forward by about 3 degrees."""

    def nose_down(speed):
        world = mw.load(*FILES)
        for i in range(150):
            world.integrate_span((min(speed, i * 0.005), 0.0), 0.01)
        worst = 0.0
        for i in range(60):
            world.integrate_span((max(0.0, speed * (1 - i / 10)), 0.0), 0.01)
            worst = max(worst, world.tilt[0])
        return math.degrees(worst)

    assert nose_down(0.12) < 0.3
    assert nose_down(0.50) > 1.0


def test_touching_a_wall_is_noticed_and_the_wheels_spin():
    world = mw.load(*FILES, start=[4.3, 1.9, 0.0])
    drive(world, (0.1, 0.0), 9.0)
    assert world.collision and world.touched.startswith("home_")
    assert world.minimum_clearance < 0.002 and world.pose[0] < 5.0 - 0.10
    assert world.wheel_angles.min() > world.travel + 0.1          # 18 Nm are more than the floor holds


def test_blind_sectors_of_the_slotted_ring():
    """The record of 2026-11-16: six blind sectors, about 90 % free."""

    world = mw.load(*FILES, start=HALL)
    angles, ranges = world.laser(angles=np.radians(np.arange(-180, 180, 0.05)))
    blind = np.degrees(angles)[ranges < 0.4]
    sectors = [(s[0], s[-1]) for s in np.split(blind, np.flatnonzero(np.diff(blind) > 0.2) + 1)]
    expected = [(-160.1, -157.2), (-137.9, -126.9), (-76.1, -72.9), (72.9, 76.1), (126.9, 137.9), (157.2, 160.1)]
    assert np.array(sectors) == pytest.approx(np.array(expected), abs=0.8)
    assert (ranges > 0.4).mean() == pytest.approx(0.904, abs=0.01)


def test_the_low_lidar_sees_table_legs_but_no_table_top():
    world = mw.load(*FILES, start=[3.9, 1.9, -math.pi / 2])        # in front of the dining table
    _, ranges = world.laser(angles=np.radians(np.linspace(-8, 8, 33)))
    assert np.median(ranges) > 1.8 and ranges.min() < 0.9             # under the table to the wall; a chair leg
    distance, what = world.clearance()
    assert what.startswith(("Stuhl", "Esstisch")) and distance < 0.7


def test_clearance_counts_heights():
    """The base meets the cupboards at 0.58 m. The worktop reaches 4 cm further, but only the narrow tower is as high,
    and the wall cupboards hang above HomeMy."""

    world = mw.load(*FILES, start=[7.6, 1.0, -math.pi / 2])
    distance, what = world.clearance()
    assert what == "Küchenzeile" and distance == pytest.approx(1.0 - 0.1094 - 0.58, abs=0.01)


def test_weight_and_centre_of_mass():
    import yaml
    model = yaml.safe_load(open(FILES[2], encoding="utf-8"))
    kg, centre, _ = mw.mass_properties(model)
    assert kg == pytest.approx(35.0)
    assert -0.03 < centre[0] < 0.03 and abs(centre[1]) < 0.01 and 0.35 < centre[2] < 0.55
    assert mw.mass_properties(dict(model, total_kg=40.0))[1] == pytest.approx(centre)


def test_imu_feels_gravity_and_turning():
    world = mw.load(*FILES, start=HALL)
    drive(world, (0.0, 0.3), 2.0)
    force, rate = world.imu()
    assert force[2] == pytest.approx(9.81, abs=0.2) and rate[2] == pytest.approx(0.3, abs=0.02)


def test_a_person_drives_the_whole_mapping_route():
    """The simulated person, both motors with their ramps and the motion gate, faster than real time."""

    from homemy_motion_gate.motion_gate_node import load_outline
    from homemy_motion_gate.protection_core import FootprintGuard
    from homemy_simulation.sim_controller_node import load_follower

    world, person = mw.load(*FILES), load_follower(FILES[0])
    guard = FootprintGuard(load_outline(FILES[1]), margin_m=0.05, horizon_s=1.0)
    half, wheels, held, rooms = world.wheel_separation / 2, np.zeros(2), 0, set()
    beams = np.radians(np.arange(-180, 180, 1.0))
    for tick in range(20 * 420):                    # 20 Hz, seven minutes at most
        if person.done:
            break
        turn, forward = person.press(tuple(world.pose))
        v, w = 0.12 * forward, 0.4 * turn
        if tick % 2 == 0:
            _, ranges = world.laser(angles=beams)
            seen = (ranges > 0.4) & (ranges < 3.0)
            points = np.stack((0.0694 + ranges * np.cos(beams), ranges * np.sin(beams)), axis=1)[seen]
        if not guard.check(v, w, points).allowed:
            held = 10                               # the gate opens again after 0.5 s
        if held:
            held, v, w = held - 1, 0.0, 0.0
        goal = np.array([v - w * half, v + w * half])
        for _ in range(5):
            wheels += np.clip(goal - wheels, -0.02, 0.02)       # a ramp of about 0.1 s
            world.integrate_span(((wheels[0] + wheels[1]) / 2, (wheels[1] - wheels[0]) / (2 * half)), 0.01)
        rooms.add(world.room_of(world.centre))
    assert person.done, (person.index, world.pose, world.clearance())
    assert not world.collision and world.minimum_clearance > 0.03
    assert rooms >= set(world.home.rooms)
