"""What the Unitree L2 sees in a home in three dimensions, through the packets of the device and the real decoder."""

import math
from pathlib import Path

import numpy as np
import pytest

try:
    from homemy_l2.frames import Pose, rpy
    from homemy_l2.protocol import MIRROR_PERIOD
    from homemy_l2.stream import Limits, Stream

    from homemy_simulation import mujoco_world as mw
    from homemy_simulation.sim_l2_node import HomeView, InRealTime, L2OnTheRobot
except ImportError:
    mw = None

pytestmark = pytest.mark.skipif(mw is None, reason="needs MuJoCo, see requirements-mujoco.txt")

ROOT = Path(__file__).resolve().parents[1]
FILES = (str(ROOT / "worlds" / "zuhause_1.json"), str(ROOT.parent / "homemy_description" / "config" / "geometry.yaml"),
         str(ROOT / "config" / "mass_model.yaml"))
BEFORE_THE_TABLE = [4.1, 2.3, -math.pi / 2]             # the pose of the axle, as everywhere in this package
TABLE = (3.4, 4.8, 0.35, 1.15, 0.72, 0.75)


def look(view, seconds=1.0):
    """(points in base_footprint, IMU messages) of the real decoder."""

    sensor, stream, points, imus = L2OnTheRobot(view, Pose.mounted(), noise=0.0, edges=0.0), Stream(Limits()), [], []
    for t, datagram in sensor.advance(seconds):
        clouds, found = stream.feed(datagram, 1e9 + t)
        points += [Pose.mounted().to_base(c.points) for c in clouds]
        imus += found
    assert stream.status(1e9 + seconds).usable
    return np.vstack(points), imus


def in_the_home(points, state):
    turn = rpy(state["roll"], state["pitch"], state["yaw"])
    return points @ turn.T + [state["x"], state["y"], state["height"]]


def inside(points, box, margin):
    low, high = np.array(box[::2]) - margin, np.array(box[1::2]) + margin
    return ((points > low) & (points < high)).all(axis=1)


def test_sees_the_table_top_that_the_small_lidar_cannot_see():
    world = mw.load(*FILES, start=BEFORE_THE_TABLE)
    view = HomeView(world)
    points, _ = look(view)
    seen = in_the_home(points, view.state)
    assert inside(seen, TABLE, 0.02).sum() > 200
    legs = [box for box in world.home.slice(0.164) if inside(np.array([[(box[0] + box[1]) / 2, (box[2] + box[3]) / 2, 0.735]]), TABLE, 0.0)[0]]
    assert legs and max(max(b[1] - b[0], b[3] - b[2]) for b in legs) < 0.1


def test_every_point_lies_on_a_surface_of_the_home_or_of_the_robot():
    world = mw.load(*FILES, start=BEFORE_THE_TABLE)
    view = HomeView(world)
    points, _ = look(view)
    robot = np.hypot(points[:, 0], points[:, 1]) < 0.4
    seen = in_the_home(points[~robot], view.state)
    ceiling = (-9, 19, -9, 19, world.home.wall_height, world.home.wall_height + 1.0)
    ground = [(-9, 19, -9, 19, -1.0, 0.0), ceiling, *(box for part in world.home.parts if part.kind == "floor" for box in part.boxes)]
    solid = np.vstack([world.solid, ground])
    gap = np.min([np.linalg.norm(np.maximum(np.maximum(box[::2] - seen, seen - box[1::2]), 0.0), axis=1) for box in solid], axis=0)
    assert np.percentile(gap, 99) < 0.015 and gap.max() < 0.05      # the ranges of the device are whole millimetres, its angles steps


def test_the_l2_sees_a_ceiling_where_the_walls_end():
    """The simulator shows the rooms from above, without a ceiling. The L2 looks up to 90 degrees upwards, and what does not come back
    erases nothing from the costmaps: a person stayed there as a ghost after leaving (2026-12-26)."""

    world = mw.load(*FILES, start=BEFORE_THE_TABLE)
    view = HomeView(world)
    seen = in_the_home(look(view)[0], view.state)
    height = world.home.wall_height
    assert seen[:, 2].max() == pytest.approx(height, abs=0.02)
    at_the_top = seen[np.abs(seen[:, 2] - height) < 0.02]
    assert len(at_the_top) > 0.05 * len(seen) and np.ptp(at_the_top[:, :2], axis=0).min() > 2.0
    up = np.array([[0.0, 0.0, 1.0], [0.6, 0.0, 0.8], [0.0, 1.0, 0.0]])
    found = view.cast(np.array([[0.0, 0.0, 1.8]] * 3), up)                  # above its own tower
    assert found[0] == pytest.approx(height - 1.8, abs=0.02) and found[1] == pytest.approx(found[0] / 0.8, abs=0.03)
    assert found[2] == pytest.approx(5.0 - BEFORE_THE_TABLE[0], abs=0.02)   # level, it ends at the wall as before


def test_a_tilted_robot_sees_a_tilted_floor_and_its_imu_feels_it():
    view = HomeView(mw.load(*FILES, start=BEFORE_THE_TABLE))
    pitch = math.radians(3.0)                                       # nose down
    view.follow(dict(view.state, pitch=pitch, w=0.2))
    points, imus = look(view)
    ahead = (abs(points[:, 1]) < 0.3) & (points[:, 0] > 0.45) & (points[:, 0] < 0.8) & (points[:, 2] < 0.2)    # before the chairs
    slope = np.polyfit(points[ahead][:, 0], points[ahead][:, 2], 1)[0]
    assert slope == pytest.approx(math.tan(pitch), abs=0.004)
    up = Pose.mounted().up(*imus[-1]["quaternion"])
    assert math.degrees(math.asin(-up[0])) == pytest.approx(3.0, abs=0.05)
    turning = np.mean([Pose.mounted().rotation @ i["angular_velocity"] for i in imus], axis=0)
    assert np.linalg.norm(turning) == pytest.approx(0.2, abs=0.01)


@pytest.mark.parametrize("load", [0.9, 1.3])
def test_a_busy_computer_makes_the_simulated_l2_slower_but_never_silent(load):
    """load: how long the computer needs for a sweep, in sweeps. Before, it was away for two seconds, as while everything starts."""

    clock = [0.0]

    class Slow:
        turning = 0.0
        rotation = np.eye(3)
        cost = [2.0]                                                # s for the first sweep

        def cast(self, origins, directions):
            clock[0] += self.cost.pop() if self.cost else load * MIRROR_PERIOD
            return np.full(len(directions), 2.0)

    sensor, stream, arrivals, turned = InRealTime(L2OnTheRobot(Slow(), Pose.mounted())), Stream(Limits()), [], []
    while clock[0] < 6.0:
        for _, datagram in sensor.advance(clock[0]):                # as serve does it: sent when the loop gets it
            arrivals.append(clock[0])
            stream.feed(datagram, 1e9 + clock[0])
            turned.append(sensor.head_angle)
        clock[0] += 0.0005
    pauses = np.diff([a for a in arrivals if a > 2.0])
    assert pauses.max() < 0.02
    status = stream.status(1e9 + clock[0])
    assert status.usable, status.text
    assert status.values["head_hz"] == pytest.approx(4.36 / max(1.0, load), rel=0.05)       # it never catches up by turning faster
    assert np.abs(np.angle(np.exp(1j * np.diff(turned)))).max() < 0.13                      # and never jumps


def test_the_view_follows_the_robot_between_two_reports():
    """The state comes 25 times per second; at 0.12 m/s and 0.25 rad/s the robot must not jump in between."""

    world = mw.load(*FILES, start=BEFORE_THE_TABLE)
    view = HomeView(world)
    state = dict(view.state, v=0.12, w=0.25)
    view.follow(state)
    view.place(state["time"] + 0.1)
    q = view.world.data.qpos
    yaw = 2 * math.atan2(q[6], q[3])
    assert math.remainder(yaw - state["yaw"], 2 * math.pi) == pytest.approx(0.025, abs=1e-6)
    axle = np.array([q[0] + view.shift * math.cos(yaw), q[1] + view.shift * math.sin(yaw)])
    assert np.linalg.norm(axle - BEFORE_THE_TABLE[:2]) == pytest.approx(0.012, abs=2e-4)     # the axle drives, the centre swings
    view.place(state["time"] + 5.0)                                 # reports stopped: it does not run away
    assert np.linalg.norm([view.world.data.qpos[0] - q[0], view.world.data.qpos[1] - q[1]]) < 0.03
