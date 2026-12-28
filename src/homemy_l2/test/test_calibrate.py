import numpy as np
import pytest
import yaml
from conftest import BODY_MODEL

from homemy_l2 import robot_model
from homemy_l2 import calibrate as c
from homemy_l2.cli import main
from homemy_l2.robot_model import load_body
from homemy_l2.scene import Boxes
from homemy_l2.shapes import Shape, Solids
from homemy_l2.sim import SimulatedL2
from homemy_l2.stream import Stream

BODY = load_body(BODY_MODEL).boxes
ROBOT = [Shape("box", s.rotation, s.centre, s.size - 0.01) for s in BODY
         if not np.allclose(s.size, [0.1, 0.09, 0.1])]          # without the box of the L2 itself
SHIFTED = c.Mount((0.158, 0.0, 0.946), 21.3, -0.8, 0.5)


def scene(wall, *others):
    x = 0.2 + wall
    return Boxes([((x, -3, 0), (x + 0.2, 3, 2.5)), ((-3, 2.0, 0), (3, 2.1, 2.5)), *others])


def points(surroundings, mount, seconds=1.5):
    sensor, stream = SimulatedL2(Solids(ROBOT, surroundings), mount.pose()), Stream()
    return np.vstack([cloud.points for t, g in sensor.advance(seconds) for cloud in stream.feed(g, 1e9 + t)[0]])


def test_mount_survives_the_way_to_a_pose_and_back():
    pose = SHIFTED.pose()
    assert c.Mount.of(pose.rotation, pose.position).values() == pytest.approx(SHIFTED.values(), abs=1e-9)


@pytest.mark.parametrize("mount", [c.PLAN, SHIFTED, c.Mount((0.150, 0.0, 0.955), 18.5, 1.5, -1.2)])
@pytest.mark.parametrize("wall", [0.5, 1.2])
def test_finds_the_real_mount(mount, wall):
    found = c.measure(points(scene(wall), mount), wall, BODY)
    x, z, *angles = found.values().values()
    true_x, true_z, *true_angles = mount.values().values()
    assert (x, z) == pytest.approx((true_x, true_z), abs=0.001)
    assert angles == pytest.approx(true_angles, abs=0.10)          # degrees


@pytest.mark.parametrize("surroundings, wall, hint", [
    (scene(0.8), 1.4, "keine Wand"),
    (scene(0.8, ((0.90, -0.3, 0.8), (1.0, 0.3, 1.6))), 0.8, "keine ebene Wand"),        # a cupboard on the wall
    (Boxes([((0.24, -3, 0), (3, 3, 0.3)), ((-3, 0.26, 0), (0.3, 3, 0.3)), ((-3, -3, 0), (0.3, -0.26, 0.3)),
            ((1.0, -3, 0), (1.2, 3, 2.5))]), 0.8, "freier Boden")])                     # the floor is full of things
def test_unsuitable_place_is_refused(surroundings, wall, hint):
    with pytest.raises(c.CalibrationError, match=hint):
        c.measure(points(surroundings, c.PLAN), wall, BODY)


def test_report_compares_with_plan_and_repetition():
    assert c.report(SHIFTED, SHIFTED)[2]
    far = c.Mount((0.155, 0.0, 0.95), 23.0, 0.0, 0.0)
    _, lines, good = c.report(far, far)
    assert not good and any("zu weit vom Plan" in line and "Neigung" in line for line in lines)
    _, lines, good = c.report(c.PLAN, c.Mount((0.155, 0.0, 0.95), 20.5, 0.0, 0.0))
    assert not good and any("still stehen" in line for line in lines)


def test_command_saves_only_when_asked(on_network, tmp_path, capsys):
    path = tmp_path / "homemy" / "l2_einbau.yaml"
    with on_network(SimulatedL2(Solids(ROBOT, scene(0.8)), SHIFTED.pose())) as (lidar, host):
        address = ["--lidar", lidar[0], "--lidar-port", str(lidar[1]), "--host", host[0], "--host-port", str(host[1])]
        command = ["einmessen", "--wand", "0.8", "--dauer", "2", "--koerper", str(BODY_MODEL), "--datei", str(path)]
        assert main([*command, *address]) == 0
        assert not path.exists()
        for _ in range(2):
            assert main([*command, "--speichern", *address]) == 0
        assert main([*command, "--wand", "1.5", "--speichern", *address]) == 1
    saved = yaml.safe_load(path.read_text())["l2_filter"]["ros__parameters"]["mount"]
    assert saved["tilt_deg"] == pytest.approx(21.3, abs=0.05) and saved["scan_point"][2] == pytest.approx(0.946, abs=0.001)
    assert path.with_suffix(".vorher.yaml").exists()
    assert "keine Wand" in capsys.readouterr().out


def test_command_without_body_model(capsys, monkeypatch):
    monkeypatch.delenv("ROBOTERARM_KOERPER", raising=False)
    monkeypatch.setattr(robot_model, "find_body", lambda: None)
    assert main(["einmessen", "--wand", "0.8"]) == 1
    assert "Geht nicht" in capsys.readouterr().out
