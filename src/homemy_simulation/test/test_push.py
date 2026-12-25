"""Somebody moves the robot without motor power by hand, in the middle of a door. Needs MuJoCo and a sourced ROS 2 environment."""

import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

rclpy = pytest.importorskip("rclpy")

try:
    from homemy_simulation import mujoco_world as mw
except ImportError:
    mw = None
from homemy_simulation.sim_base_node import PUSHED_CLEAR_M, SimBase            # noqa: E402

pytestmark = pytest.mark.skipif(mw is None, reason="needs MuJoCo, see requirements-mujoco.txt")

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def base():
    """The two parts of the simulated base that matter here, with the robot on its way out of the bathroom of Zuhause 2."""

    world = mw.load(str(ROOT / "worlds" / "zuhause_2.json"), str(ROOT.parent / "homemy_description" / "config" / "geometry.yaml"),
                    str(ROOT / "config" / "mass_model.yaml"))
    world.place((4.908, 3.670, -3.119), in_a_door=True)
    return SimpleNamespace(bus=SimpleNamespace(power=False), lock=threading.Lock(), world=world)


def test_the_motors_hold_the_wheels_as_long_as_they_have_power(base):
    base.bus.power = True
    before = tuple(base.world.pose)
    assert SimBase._push(base, push_m=-0.30) and tuple(base.world.pose) == before


def test_it_goes_as_far_as_there_is_room_and_never_against_anything(base):
    """The simulation broke down over the leaf of the door, 45 cm behind the robot (build server, 2026-12-25)."""

    before = tuple(base.world.pose)
    assert "touches" in SimBase._push(base, push_m=-0.45)
    assert tuple(base.world.pose) == pytest.approx(before, abs=1e-4)
    assert SimBase._push(base, push_m=-0.30) == "" and base.world.pose[0] == pytest.approx(5.208, abs=0.005)
    assert "so close" in SimBase._push(base, push_deg=8.0)                 # 1.0 cm would be left
    assert SimBase._push(base, push_deg=12.0) == ""
    assert base.world.minimum_clearance >= PUSHED_CLEAR_M
