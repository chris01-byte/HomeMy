"""HomeMy with weight, casters and both motors in a virtual home. Needs MuJoCo; skipped without it."""

import json
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

try:
    from homemy_simulation import mujoco_world as mw
except ImportError:
    mw = None

# Not pytest.importorskip: a module that skips itself while it is imported makes the launch_testing plugin of ROS
# drop every other test of the folder without a word (homemy_bringup/test/test_nothing_is_skipped_silently.py).
pytestmark = pytest.mark.skipif(mw is None, reason="needs MuJoCo, see requirements-mujoco.txt")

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


def test_a_hard_stop_from_top_speed_is_a_nod_and_far_from_falling():
    """0.12 m/s to zero in 0.1 s: the casters lose their load for a moment and lift by about 1 mm.

    HomeMy falls forward when its centre of mass passes over the axle. The limit is 5 percent of that angle, so it
    moves with the mass model: battery and PC higher or further forward make it stricter.
    """

    _, centre, _ = mw.mass_properties(yaml.safe_load(Path(FILES[2]).read_text()))
    falling = math.degrees(math.atan2(0.0906 - centre[0], centre[2]))
    assert 9.0 < falling < 13.0

    def nose_down(speed):
        world = mw.load(*FILES)
        for i in range(150):
            world.integrate_span((min(speed, i * 0.005), 0.0), 0.01)
        worst = 0.0
        for i in range(60):
            world.integrate_span((max(0.0, speed * (1 - i / 10)), 0.0), 0.01)
            worst = max(worst, world.tilt[0])
        return math.degrees(worst)

    assert nose_down(0.12) < 0.05 * falling
    assert nose_down(0.50) > 0.10 * falling


def rolls_through_a_door(folder, patch, casters=None):
    """At 0.05 m/s straight through the kitchen door of the second home, with this patch of floor in it."""

    home = json.loads((ROOT / "worlds" / "zuhause_2.json").read_text())
    [door] = [d["box"] for d in home["doors"] if d["name"] == "Küchentür"]
    home["floor_patches"], home["bodies"] = [{"name": "threshold", "box": door, "farbe": "#888888", **patch}], []
    (folder / "home.json").write_text(json.dumps(home))
    mass_model = yaml.safe_load(open(FILES[2], encoding="utf-8"))
    (folder / "mass.yaml").write_text(yaml.safe_dump(dict(mass_model, casters_mm=casters or mass_model["casters_mm"])))
    wall, middle = (door[0] + door[1]) / 2, (door[2] + door[3]) / 2
    world = mw.load(str(folder / "home.json"), FILES[1], str(folder / "mass.yaml"), start=[wall - 0.30, middle, 0.0])
    drive(world, (0.05, 0.0), 14.0)
    return world, wall


@pytest.mark.parametrize("height, over", [(0.004, True), (0.008, False)])
def test_casters_with_a_short_trail_climb_only_low_thresholds(tmp_path, height, over):
    """30 mm with 8 mm of trail, as drawn in the CAD: 5 mm at most. Then they stop at the edge and the wheels spin."""

    world, wall = rolls_through_a_door(tmp_path, {"height": height}, [30.0, 8.0])
    assert not world.collision, world.touched
    assert world.pose[0] - wall == pytest.approx(0.40 if over else 0.19, abs=0.02)          # stuck: casters at the edge
    assert over or world.wheel_angles.min() > world.travel + 0.15


@pytest.mark.parametrize("patch", [{"height": 0.005}, {"height": 0.010, "weich": True}])
def test_the_casters_of_the_robot_climb_thresholds_and_carpets(tmp_path, patch):
    """An edge of height h meets a wheel of radius r sqrt(2 r h - h^2) ahead of its axle. Only when the swivel axis lies
    still further ahead does the edge push the caster straight; otherwise it turns it across, and the caster jams."""

    diameter, trail = yaml.safe_load(open(FILES[2], encoding="utf-8"))["casters_mm"]
    assert 8.0 < math.sqrt(diameter * 5.0 - 5.0 ** 2) < trail and math.sqrt(diameter * 10.0 - 10.0 ** 2) < trail
    world, wall = rolls_through_a_door(tmp_path, patch)
    assert not world.collision, world.touched
    assert world.pose[0] - wall == pytest.approx(0.40, abs=0.02)


def test_touching_a_wall_is_noticed_and_the_wheels_spin():
    world = mw.load(*FILES, start=[4.3, 1.9, 0.0])
    drive(world, (0.1, 0.0), 9.0)
    assert world.collision and world.touched in {part.name for part in world.home.parts}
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


def test_clearance_looks_only_at_what_is_near_and_still_finds_the_nearest():
    """In a home of 1400 boxes it took 26 ms, twenty times a second, and the simulation fell behind."""

    world, rng, looked = mw.load(*FILES), np.random.default_rng(5), 0
    parts = [(z0, z1, m - a + r, m + a - r, -b + r, b - r, r) for z0, z1, a, b, r, m in mw.SLICES]
    parts += [(z0, z1, x0, x1, s * y0 if s > 0 else -y1, s * y1 if s > 0 else -y0, 0.0) for z0, z1, x0, x1, y0, y1 in mw.ARMS for s in (1, -1)]
    x0, x1, y0, y1 = np.array(list(world.home.rooms.values())).T
    while looked < 60:
        try:
            world.place((rng.uniform(x0.min(), x1.max()), rng.uniform(y0.min(), y1.max()), rng.uniform(-math.pi, math.pi)))
        except ValueError:
            continue                                                # in a wall or in the furniture
        looked += 1
        x, y, _ = world.centre
        every = [mw._rectangles(world.solid[level], (a, b, c, d), x, y, world.pose[2]).min() - r for z0, z1, a, b, c, d, r in parts
                 if (level := (world.solid[:, 4] < z1) & (world.solid[:, 5] > z0)).any()]
        assert world.clearance()[0] == pytest.approx(max(0.0, min(every)), abs=1e-12)


def test_a_robot_pushed_into_a_door_stands_in_no_room_and_is_put_there_all_the_same():
    """The simulation broke down over that, in the middle of a drive (build server, 2026-12-24)."""

    world = mw.load(str(ROOT / "worlds" / "zuhause_2.json"), *FILES[1:])
    x0, x1, y0, y1 = next(d for d in world.home.data["doors"] if d["name"] == "Badtür")["box"]
    pose = ((x0 + x1) / 2, (y0 + y1) / 2 + 0.035, math.pi)
    with pytest.raises(ValueError):
        world.place(pose)
    world.place(pose, in_a_door=True)
    assert math.dist(world.pose[:2], pose[:2]) < 0.01 and world.minimum_clearance > 0.0
    with pytest.raises(ValueError):
        world.place((x0, y0, math.pi), in_a_door=True)          # not into the post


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


def test_a_hand_that_carries_is_in_the_way_and_has_weight():
    hanging, carrying = mw.load(*FILES), mw.load(*FILES, carries="right:bottle")
    assert carrying.model.body_subtreemass[carrying.body] - hanging.model.body_subtreemass[hanging.body] == pytest.approx(0.85, abs=1e-3)
    box = np.array([[0.26 + hanging.centre[0], 0.27 + hanging.centre[0], -0.25 + hanging.centre[1], -0.24 + hanging.centre[1], 0.0, 0.0]])
    for low, high, near in ((0.70, 0.75, True), (0.90, 1.00, False)):           # at the height of the bottle, and above it
        box[0, 4:] = low, high
        assert (carrying._clearance(box, ["post"])[0] == 0.0) is near and hanging._clearance(box, ["post"])[0] > 0.10
    ahead = np.array([[1.0, 0.0, 0.0]])
    at = carrying.data.xpos[carrying.body] + (0.6, -0.238, 0.70)
    seen = [float(mw.cast(world.model, world.data, at, -ahead, (mw.HULL,), 5.0)[0]) for world in (hanging, carrying)]
    assert seen[1] == pytest.approx(0.6 - 0.295, abs=0.003) and seen[0] == pytest.approx(0.6 - 0.049, abs=0.003)


def test_with_two_bottles_ahead_it_still_stands_on_its_casters_and_drives_straight():
    world = mw.load(*FILES, carries="both:bottle")
    x, y, _ = world.pose
    drive(world, (0.12, 0.0), 4.0)
    drive(world, (0.0, 0.0), 1.0)
    assert world.pose[0] - x == pytest.approx(0.48, abs=0.02) and abs(world.pose[1] - y) < 0.01
    assert max(abs(a) for a in world.tilt) < math.radians(0.4)
