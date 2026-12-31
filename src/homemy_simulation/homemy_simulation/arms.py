"""The arms of the simulated robot while a program moves them (``arm_programs`` in robot_sim.launch.py). Simulation only.

Driving knows two poses, and carried.py has their shape as measured on the model of the arm. On the way between them, over a table,
an arm has here the shapes of its own description (roboterarm_description, bound in by integration/arm). The filter of the L2 takes
the arm out of its view by the same description, so what it leaves over is no test of that.

An arm at work is seen, but touches nothing: the stand-in of the arm repository turns its joints straight from pose to pose, right
through the edge of a table. The real one plans its way around, and that is proved in the simulation of the arm. Without an order it
is as solid as the rest of the robot, and so it always is while the robot drives.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
from functools import partial
from pathlib import Path
from typing import Dict, List, NamedTuple, Sequence, Tuple

import numpy as np

from homemy_simulation.carried import ARM_OF, LOWEST, SIDES, THINGS, parse

ARM_KG = 2.5                    # what moves with J1 and all joints after it, weighed by the owner
NEAR = math.radians(3.0)        # so close to one of the two poses for driving it is that pose
STEP = math.radians(1.0)        # the shape follows in steps of this size
MIRROR = np.diag([1.0, -1.0, 1.0])
GRASP_LINK = "arm_grasp_point"


class Reaching(NamedTuple):
    """An arm in some pose, in base_footprint."""

    shapes: Tuple                       # homemy_l2.shapes.Shape, with what the hand holds
    ahead: np.ndarray                   # kg m: how far its weight has moved against hanging
    holds: Tuple[dict, ...] = ()        # {"kg", "at"} of what the hand holds
    solid: bool = True                  # False: it is at work


def description() -> str:
    """The URDF of the arm, as the launch file of the L2 loads it."""

    from ament_index_python.packages import get_package_share_directory

    path = Path(get_package_share_directory("roboterarm_description")) / "urdf" / "roboterarm.urdf.xacro"
    return subprocess.run(["xacro", str(path)], check=True, capture_output=True, text=True).stdout


class ArmPoses:
    def __init__(self, urdf: str) -> None:
        from homemy_l2.robot_model import ArmModel, load_body

        body = load_body(os.environ.get("ROBOTERARM_KOERPER", ""))                  # as the L2 and the motion gate find it
        self.model, self.mounts = ArmModel(urdf), {side: body.arms[ARM_OF[side]] for side in SIDES}
        self.hanging = {side: self._weight(self._shapes(side, [0.0] * 6)) for side in SIDES}

    def _shapes(self, side: str, angles: Sequence[float]) -> List:
        mount = self.mounts[side]
        return self.model.at(dict(zip(self.model.names, angles)), mount.foot, mount.mirrored)

    @staticmethod
    def _weight(shapes: List) -> np.ndarray:
        """kg m. The description has no weights: the weight of the arm spread evenly over its shapes. In the carrying
        pose that puts it 2.7 cm ahead instead of the 2.6 that its weighed parts give (tools/fahrsimulation/tragehaltung.py)."""

        volume = np.array([np.prod(s.size) if s.kind == "box" else math.pi * s.size[0] ** 2 * s.size[1] for s in shapes])
        return ARM_KG * volume @ np.array([s.centre for s in shapes]) / volume.sum()

    def reaching(self, side: str, angles: Sequence[float], thing: str = "") -> Reaching:
        from homemy_l2.shapes import Shape

        shapes, holds = self._shapes(side, angles), ()
        ahead = self._weight(shapes) - self.hanging[side]
        if thing:
            mount, what = self.mounts[side], THINGS[thing]
            point = self.model.frames(dict(zip(self.model.names, angles)))[GRASP_LINK][1]
            at = (MIRROR @ point if mount.mirrored else point) + mount.foot
            at = at + [0.0, 0.0, what.height / 2 - max(0.03, min(LOWEST, what.height - 0.025))]         # it stands upright, as in carried.bottom
            shapes.append(Shape("box", np.eye(3), at, np.array([what.edge, what.edge, what.height])) if what.edge
                          else Shape("cylinder", np.eye(3), at, np.array([what.radius, what.height])))
            holds = ({"kg": what.kg, "at": list(at)},)
        return Reaching(tuple(shapes), ahead, holds)


class ArmFollower:
    """Listens to the programs that move arms and tells the world: what the hands carry (carried.py), and which arms reach out."""

    def __init__(self, node, programs: str, geometry: dict, tell, poses: ArmPoses = None) -> None:
        """programs: which arm a program moves, and what stands where it will grip, like ``carries``: "left:mug"."""

        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
        from sensor_msgs.msg import JointState
        from std_msgs.msg import String

        self.things, self.tell, self.poses = parse(programs), tell, poses or ArmPoses(description())
        self.known = {name: np.radians(pose["told"]) for name, pose in geometry["arm_poses"].items()}
        self.angles, self.holds = {side: np.zeros(6) for side in self.things}, dict.fromkeys(self.things, False)
        self.busy, self.told = dict.fromkeys(self.things, False), None
        latched = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        for side in self.things:
            node.create_subscription(JointState, f"/arm_{ARM_OF[side]}/joint_states", partial(self._on_joints, side), 10)
            node.create_subscription(String, f"/arm_{ARM_OF[side]}/arm/auftrag", partial(self._on_order, side), latched)
        if self.things:
            node.create_timer(0.1, self.look)

    def _on_joints(self, side: str, message) -> None:
        angles = dict(zip(message.name, message.position))
        found = np.array([angles.get(f"arm_j{i}", 0.0) for i in range(1, 7)])
        if np.isfinite(found).all():        # until a person has released it, the arm's own software reports "not a number" for each joint
            self.angles[side] = found

    def _on_order(self, side: str, message) -> None:
        state = json.loads(message.data)
        self.holds[side], self.busy[side] = state.get("in_der_hand") is True, bool(state.get("laeuft"))

    def _pose(self, side: str) -> str:
        found = "carrying" if self.holds[side] else "hanging"
        return found if np.abs(self.angles[side] - self.known[found]).max() < NEAR else ""

    def look(self) -> None:
        now = {side: self._pose(side) or (*np.round(self.angles[side] / STEP).astype(int), self.holds[side], self.busy[side]) for side in self.things}
        if now == self.told:
            return
        self.told = now
        carries: Dict[str, str] = {side: thing for side, thing in self.things.items() if now[side] == "carrying"}
        self.tell(",".join(f"{side}:{thing}" for side, thing in carries.items()),
                  {side: self.poses.reaching(side, self.angles[side], self.things[side] if self.holds[side] else "")
                   ._replace(solid=not self.busy[side])
                   for side in self.things if not isinstance(now[side], str)})
