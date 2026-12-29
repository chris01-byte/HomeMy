import math

import numpy as np
import pytest
from conftest import ARM_URDF, BODY_MODEL

from homemy_l2 import robot_model
from homemy_l2.frames import Pose, quaternion_wxyz, rpy
from homemy_l2.robot_model import ArmModel, HeldObject, RobotModel, load_body
from homemy_l2.shapes import Shape

HANGING = {"shoulder": 0.0, "elbow": 0.0}


@pytest.mark.parametrize("kind, size", [("box", [0.2, 0.4, 0.6]), ("cylinder", [0.2, 0.5])])
def test_inside_and_cast_agree(kind, size):
    shape = Shape(kind, rpy(0.4, -0.7, 1.1), np.array([1.0, 0.2, 0.5]), np.array(size))
    rng = np.random.default_rng(0)
    d = rng.normal(size=(4000, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    d[:3] = np.eye(3)                                       # rays along the axes as well
    o = shape.centre - 2.0 * d + rng.normal(0, 0.2, d.shape)
    t = shape.cast(o, d)
    hit = np.isfinite(t)
    assert 200 < hit.sum() < 3800
    at = o[hit] + d[hit] * t[hit, None]
    assert shape.inside(at, 1e-6).all() and not shape.inside(at, -1e-6).any()
    steps = o[~hit][:, None] + d[~hit][:, None] * np.linspace(0, 4, 400)[None, :, None]
    assert not shape.inside(steps.reshape(-1, 3), -0.01).any()


def test_margin_grows_the_shape():
    shape = Shape("box", np.eye(3), np.zeros(3), np.ones(3))
    assert shape.inside(np.array([[0.52, 0, 0]]), 0.03).all()
    assert not shape.inside(np.array([[0.54, 0, 0]]), 0.03).any()


def test_arm_follows_its_joints():
    arm = ArmModel(ARM_URDF)
    assert arm.names == ["shoulder", "elbow"] and arm.root == "base"
    foot = np.array([0.0, -0.26, 1.0])
    _, upper, lower = arm.at(HANGING, foot)
    assert lower.centre == pytest.approx([0, -0.26, 0.55])
    _, upper, lower = arm.at({"shoulder": 0.0, "elbow": math.pi / 2}, foot)
    assert lower.centre == pytest.approx([0.15, -0.26, 0.7])        # positive angles lift it forward


def test_mirrored_arm_is_the_mirror_image():
    arm = ArmModel(ARM_URDF.replace('<axis xyz="0 -1 0"/></joint>', '<axis xyz="1 0 0"/></joint>', 1))
    angles = {"shoulder": 0.5, "elbow": 0.3}
    points = np.random.default_rng(1).uniform(-0.7, 0.7, (5000, 3))
    for one, other in zip(arm.at(angles, np.zeros(3)), arm.at(angles, np.zeros(3), mirrored=True)):
        assert np.linalg.det(other.rotation) == pytest.approx(1.0)
        assert (one.inside(points) == other.inside(points * [1, -1, 1])).all()


@pytest.mark.parametrize("pointed_down", [0, 20, 40, 90])
def test_an_object_gripped_from_above_leans_in_the_gripper_and_is_carried_upright(pointed_down):
    """x of the grasp point points up while the gripper is level. The elbow of the test arm stands for the wrist."""
    robot = RobotModel(load_body(BODY_MODEL), ArmModel(ARM_URDF), HeldObject(link="tip"))
    gripped, level = ({"shoulder": 0.0, "elbow": math.pi / 2 - math.radians(down)} for down in (pointed_down, 0))
    up = robot.up_in_the_gripper(gripped)
    assert math.degrees(math.acos(min(1.0, up[0]))) == pytest.approx(pointed_down, abs=0.01)

    def room(angles, holding):
        [box] = [s for s in robot.moving({name: angles for name in robot.arms}, 0.0, holding) if s.size[0] == pytest.approx(0.33)]
        return box

    for name in robot.arms:
        there = room(gripped, {name: up})
        assert abs(there.rotation[2, 0]) == pytest.approx(1.0) and np.linalg.det(there.rotation) == pytest.approx(1.0)
        foot = robot.arm.at(gripped, robot.body.arms[name].foot)[-1]                        # the lower arm; the tip is 0.15 m further
        tip = foot.centre - 0.15 * foot.rotation[:, 2]
        assert there.centre == pytest.approx(tip + [0, 0, 0.085])                           # 8 cm below the grasp point to 25 above
        assert abs(room(level, {name: up}).rotation[2, 0]) == pytest.approx(math.cos(math.radians(pointed_down)))      # it tilts with the hand
    assert room(gripped, ["rechts"]).rotation[:, 0] == pytest.approx(room(gripped, {"rechts": (1.0, 0.0, 0.0)}).rotation[:, 0])


def test_unsupported_urdf_is_refused():
    with pytest.raises(ValueError, match="only boxes and cylinders"):
        ArmModel(ARM_URDF.replace('<box size="0.08 0.08 0.3"/>', '<mesh filename="a.stl"/>'))
    with pytest.raises(ValueError, match="planar"):
        ArmModel(ARM_URDF.replace('type="fixed"', 'type="planar"'))


def test_body_model_of_homemy():
    body = load_body(BODY_MODEL)
    assert len(body.boxes) == 33 and not body.lifted            # arms at rest are left out
    assert not body.arms["rechts"].mirrored and body.arms["links"].mirrored
    robot = RobotModel(body, ArmModel(ARM_URDF))
    angles = {name: HANGING for name in robot.arms}
    top, low = robot.moving(angles, 0.0), robot.moving(angles, 0.2)
    assert len(top) == 6 and all(a.centre[2] - b.centre[2] == pytest.approx(0.2) for a, b in zip(top, low))
    with pytest.raises(ValueError, match="lift position"):
        robot.moving(angles, 0.3)
    assert RobotModel(body, None).moving({}, 0.0) == []


def test_body_model_is_found_by_itself_or_must_be_given_and_known(tmp_path, monkeypatch):
    assert robot_model.find_body() == BODY_MODEL.resolve() and len(load_body("").boxes) == len(load_body(BODY_MODEL).boxes)
    installed = tmp_path / "install" / "homemy_l2" / "lib" / "homemy_l2" / "robot_model.py"
    monkeypatch.setattr(robot_model, "__file__", str(installed))
    with pytest.raises(ValueError, match="no body model"):
        load_body("")
    (tmp_path / robot_model.BODY_MODEL).parent.mkdir(parents=True)              # the clone in which colcon has built it
    (tmp_path / robot_model.BODY_MODEL).write_text(BODY_MODEL.read_text())
    assert len(load_body("").boxes) == 33
    path = tmp_path / "body.yaml"
    path.write_text("format: 2\n")
    with pytest.raises(ValueError, match="format 1"):
        load_body(path)


def test_mount_corrections():
    straight = Pose.mounted()
    left = Pose.mounted(yaw_deg=2.0)
    assert math.degrees(math.atan2(left.rotation[1, 2], left.rotation[0, 2])) == pytest.approx(2.0)
    turned = Pose.mounted(roll_deg=3.0)
    assert turned.rotation[:, 2] == pytest.approx(straight.rotation[:, 2])
    for pose in (straight, left, turned):
        assert pose.to_base([0, 0, 0.0445]) == pytest.approx([0.155, 0, 0.95])
        w, x, y, z = quaternion_wxyz(pose.rotation)
        assert [2 * (x * z + w * y), 2 * (y * z - w * x)] == pytest.approx(pose.rotation[:2, 2])
