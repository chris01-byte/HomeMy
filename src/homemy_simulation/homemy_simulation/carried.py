"""What the simulated arms do: they hang, or a hand carries something in the pose for driving. Simulation only, no ROS here.

The pose comes from ``arm_poses`` in the geometry file, its shape from tools/fahrsimulation/tragehaltung.py, which measures the
model of the arm (docs/decisions/2026-12-29-carrying-pose.md). All in base_footprint, m, left side; the right one is its mirror image.
"""

from __future__ import annotations

import math
from typing import Dict, List, NamedTuple, Tuple

SIDES = ("left", "right")
ARM_OF = {"left": "links", "right": "rechts"}       # as the arm software calls them


class Thing(NamedTuple):
    """Stands upright in the gripper. Round unless ``edge`` is given: then a square of that size."""

    radius: float
    height: float
    kg: float
    edge: float = 0.0


THINGS: Dict[str, Thing] = {
    "mug": Thing(0.042, 0.095, 0.60),               # full
    "can": Thing(0.033, 0.115, 0.36),
    "bottle": Thing(0.040, 0.300, 0.85),            # the heaviest that the arm carries (contracts/griff.md in its repository)
    "box": Thing(0.0325, 0.100, 0.40, 0.065),
}
GRASP = (0.255, 0.238, 0.570)       # the point between the fingers
LOWEST = 0.060                      # m below it stands the bottom, less for something low
ARM_AHEAD = 0.026                   # m that the centre of mass of the arm itself comes forward
# z0, z1, x0, x1, y0, y1, corner radius. The arm hangs as far as the wrist, as wide as in mujoco_world.ARMS.
ARM = ((0.660, 1.119, -0.049, 0.049, 0.178, 0.310, 0.0),
       (0.540, 0.740, -0.020, 0.100, 0.225, 0.290, 0.0),            # wrist, bent forward
       (0.552, 0.645, 0.090, 0.200, 0.200, 0.288, 0.0),             # hand
       (0.555, 0.585, 0.175, 0.248, 0.176, 0.308, 0.020),           # gripper, fully open
       (0.555, 0.585, 0.200, 0.278, 0.195, 0.295, 0.015))           # its fingertips

Part = Tuple[float, float, float, float, float, float, float]


def parse(text: str) -> Dict[str, str]:
    """ "right:mug,left:can" or "both:bottle"; "" while both arms hang."""

    found: Dict[str, str] = {}
    for one in filter(None, (one.strip() for one in text.split(","))):
        side, _, thing = one.partition(":")
        if side not in (*SIDES, "both") or thing not in THINGS:
            raise ValueError(f"{one!r}: expected left, right, or both, a colon, and one of {', '.join(THINGS)}")
        for name in SIDES if side == "both" else (side,):
            if name in found:
                raise ValueError(f"the {name} hand carries only one thing")
            found[name] = thing
    return found


def bottom(thing: Thing) -> float:
    return GRASP[2] - max(0.03, min(LOWEST, thing.height - 0.025))


def thing_part(thing: Thing) -> Part:
    x, y, z = GRASP[0], GRASP[1], bottom(thing)
    half, radius = (thing.edge / 2, 0.0) if thing.edge else (thing.radius, thing.radius)
    return (z, z + thing.height, x - half, x + half, y - half, y + half, radius)


def on(side: str, part: Part) -> Part:
    z0, z1, x0, x1, y0, y1, radius = part
    return part if side == "left" else (z0, z1, x0, x1, -y1, -y0, radius)


def masses(carries: Dict[str, str]) -> List[dict]:
    """What the things add to the mass table, in the order of ``carries``."""

    return [{"kg": thing.kg, "at": [GRASP[0], GRASP[1] if side == "left" else -GRASP[1], bottom(thing) + thing.height / 2]}
            for side, thing in ((side, THINGS[name]) for side, name in carries.items())]


def angles(geometry: dict, carries: Dict[str, str]) -> Dict[str, List[float]]:
    """Arm -> its joint angles in rad."""

    poses = geometry["arm_poses"]
    return {side: [math.radians(v) for v in poses["carrying" if side in carries else "hanging"]["told"]] for side in SIDES}
