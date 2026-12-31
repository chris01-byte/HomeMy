"""An arm that a program moves: the simulated robot has its shape and its weight in every pose (arms.py). Needs roboterarm_description."""

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

try:
    import mujoco
    from homemy_simulation import arms, carried, mujoco_world as mw
except ImportError:
    mw = None

# Not pytest.importorskip, see test_mujoco_world.py.
pytestmark = pytest.mark.skipif(mw is None, reason="needs MuJoCo and homemy_l2, see requirements-mujoco.txt")

PACKAGES = Path(__file__).resolve().parents[2]
FILES = (str(PACKAGES / "homemy_simulation" / "worlds" / "zuhause_2.json"), str(PACKAGES / "homemy_description" / "config" / "geometry.yaml"),
         str(PACKAGES / "homemy_simulation" / "config" / "mass_model.yaml"))
GEOMETRY = yaml.safe_load(Path(FILES[1]).read_text())
OVER_THE_TABLE = np.radians([-69, 41, 76, 108, 134, -22])           # a mug just lifted (arm repository, roboterarm_auftrag/attrappe.py)


@pytest.fixture(scope="module")
def poses():
    try:
        return arms.ArmPoses(arms.description())
    except Exception as error:                                      # noqa: BLE001 - no arm built here
        pytest.skip(f"roboterarm_description is missing: {error}")


@pytest.fixture()
def world():
    return mw.load(*FILES)


def test_in_the_pose_for_driving_both_descriptions_agree(poses):
    """carried.py was measured on the model of the arm, this comes from its description."""

    pose = np.radians(GEOMETRY["arm_poses"]["carrying"]["told"])
    for side in carried.SIDES:
        arm = poses.reaching(side, pose, "mug")
        [told] = carried.masses({side: "mug"})
        assert arm.holds[0]["kg"] == told["kg"] and arm.holds[0]["at"] == pytest.approx(told["at"], abs=0.005)
        assert arm.ahead[0] / 3.4 == pytest.approx(carried.ARM_AHEAD, abs=0.005)
        front = max(s.centre[0] + s.reach for s in arm.shapes)
        assert 0.24 < front < 0.40


def test_an_arm_over_the_table_moves_the_centre_of_mass_and_can_touch(world, poses):
    kg, centre, _ = mw.mass_properties(world.mass_model)
    arm = poses.reaching("left", OVER_THE_TABLE, "mug")
    more, ahead, _ = mw.mass_properties(world.mass_model, {}, {"left": arm})
    assert more == pytest.approx(kg + 0.6) and 0.005 < ahead[0] - centre[0] < 0.03 and ahead[2] > centre[2]
    before = world.pose.copy()
    world.carry("", {"left": arm})
    assert np.allclose(world.pose, before, atol=1e-3) and not any(name.startswith("arm_0_l_") for name in names(world))
    geoms = [name for name in names(world) if name.startswith("arm_") and name.endswith("_l")]
    assert len(geoms) == len(arm.shapes)
    for name, shape in zip(geoms, arm.shapes):                      # where it is said to be, seen from the robot
        at = world.model.geom(name).pos
        assert at == pytest.approx(shape.centre, abs=1e-4)
    solid = [world.model.geom(name).contype[0] for name in geoms]
    world.carry("", {"left": arm._replace(solid=False)})
    assert all(solid) and not any(world.model.geom(name).contype[0] for name in geoms)
    world.carry("left:mug")
    assert not world.reaching and world.carries == {"left": "mug"}


def names(world):
    return [mujoco.mj_id2name(world.model, mujoco.mjtObj.mjOBJ_GEOM, i) or "" for i in range(world.model.ngeom)]


def test_the_robot_goes_on_as_it_did_when_a_hand_takes_something(world):
    for _ in range(20):
        world.integrate_span((0.2, 0.0), 0.05)
    speed, at, wheels = world.velocity[0], world.pose.copy(), world.wheel_angles.copy()
    world.carry("right:can")
    assert world.velocity[0] == pytest.approx(speed, abs=1e-6) and np.allclose(world.pose, at, atol=1e-3) and np.allclose(world.wheel_angles, wheels)
    world.integrate_span((0.2, 0.0), 0.5)
    assert world.pose[0] - at[0] == pytest.approx(0.1, abs=0.01) and not world.touched


def test_the_world_follows_what_the_program_of_the_arm_says(poses):
    pytest.importorskip("rclpy")
    told, node = [], SimpleNamespace(create_subscription=lambda *_: None, create_timer=lambda *_: None)
    follower = arms.ArmFollower(node, "left:mug", GEOMETRY, lambda *what: told.append(what), poses)

    def stands(angles, holds, busy=None):
        follower._on_joints("left", SimpleNamespace(name=[f"arm_j{i}" for i in range(1, 7)], position=list(angles)))
        follower._on_order("left", SimpleNamespace(data=json.dumps({"in_der_hand": holds, "laeuft": busy})))
        follower.look()
        return told[-1]

    assert stands(np.zeros(6), False) == ("", {})
    count = len(told)
    stands(np.full(6, np.nan), False)                               # what the arm's own software reports before a person has released it
    assert len(told) == count
    carries, reaching = stands(OVER_THE_TABLE, True, busy="holen")
    assert carries == "" and reaching["left"].holds[0]["kg"] == 0.6 and not reaching["left"].solid
    count = len(told)
    stands(OVER_THE_TABLE + 0.002, True, busy="holen")
    assert len(told) == count                                       # not for every tenth of a degree
    assert stands(OVER_THE_TABLE, True)[1]["left"].solid            # its order is done, the robot drives back: now it is as hard as the rest
    assert stands(np.radians(GEOMETRY["arm_poses"]["carrying"]["told"]), True) == ("left:mug", {})
    assert stands(np.zeros(6), False) == ("", {})
