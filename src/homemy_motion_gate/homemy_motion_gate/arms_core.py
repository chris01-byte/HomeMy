"""What the arms do, as far as driving is concerned. No ROS here.

Driving knows two poses (``arm_poses`` in the geometry file of the robot model): both arms hang, or a hand is bent forward and carries
something. Then the robot is longer beside its middle, and whoever looks for room has to know it. Any other pose belongs to a robot
that stands, or to the way to and from a table (contracts/ros/table-approach.md, rule 5).
"""

from __future__ import annotations

import math
from typing import Mapping, Optional, Sequence

HANGING, CARRYING, REACHING_OUT = "hanging", "carrying", "reaching_out"
JOINTS = tuple(f"arm_j{i}" for i in range(1, 7))


class ArmPoses:
    """table: pose -> {"lowest": six angles in degrees, "highest": six angles}."""

    def __init__(self, table: Mapping) -> None:
        self.table = {}
        for name in (HANGING, CARRYING):
            lowest, highest = ([float(v) for v in table[name][end]] for end in ("lowest", "highest"))
            if len(lowest) != len(JOINTS) or len(highest) != len(JOINTS) or any(a >= b for a, b in zip(lowest, highest)):
                raise ValueError(f"arm_poses.{name} needs a lowest and a higher highest angle for each of {len(JOINTS)} joints")
            self.table[name] = [(math.radians(a), math.radians(b)) for a, b in zip(lowest, highest)]

    def name(self, joints: Sequence[str], angles: Sequence[float]) -> Optional[str]:
        """The pose of one arm; None: the message does not hold all of its joints."""

        at = dict(zip(joints, angles))
        if any(not math.isfinite(at.get(joint, math.nan)) for joint in JOINTS):
            return None
        return next((name for name, range_ in self.table.items() if all(a <= at[j] <= b for j, (a, b) in zip(JOINTS, range_))), REACHING_OUT)
