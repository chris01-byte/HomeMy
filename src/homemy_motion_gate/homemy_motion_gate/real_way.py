"""How far the robot has really come, although its wheels slip. No ROS here.

At a threshold the small casters jam, and the wheels slip on: the position ran 10 to 45 cm ahead within 15 s, right between the posts of a door. Then
everything lay in the wrong place that anybody remembered in the frame of the wheels: a corner beside an arm, a handle, the door itself. The
localization manager notices it by two scans and tells where the robot stands as if they had not slipped (``/homemy/localization/real_way``,
contracts/ros/localization.md). Whoever remembers where something stood keeps it there.
"""

from __future__ import annotations

import math
from typing import Tuple

Pose = Tuple[float, float, float]
NOWHERE = 0.0, 0.0, 0.0


def onward(a: Pose, b: Pose) -> Pose:
    """The pose b, as seen from a, in the frame in which a is given."""

    c, s = math.cos(a[2]), math.sin(a[2])
    return a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], math.remainder(a[2] + b[2], 2.0 * math.pi)


def seen_from(a: Pose, b: Pose) -> Pose:
    """The pose b as seen from a."""

    c, s, x, y = math.cos(a[2]), math.sin(a[2]), b[0] - a[0], b[1] - a[1]
    return c * x + s * y, c * y - s * x, math.remainder(b[2] - a[2], 2.0 * math.pi)


class RealWay:
    FRESH_S = 3.0                               # it is told once a second, and at once when the wheels have slipped

    def __init__(self) -> None:
        self.before: Pose = NOWHERE             # what that program had put right before it began anew
        self.off: Pose = NOWHERE                # and since then
        self.told_at = -math.inf

    def put_right(self, really: Pose, wheels: Pose) -> None:
        """Really it stands there, while its wheels tell that."""

        self.off = onward(seen_from(self.before, really), seen_from(wheels, NOWHERE))

    def told(self, now: float, really: Pose, wheels: Pose) -> None:
        """Both at the same time."""

        off = onward(really, seen_from(wheels, NOWHERE))
        if _nothing(off) and not _nothing(self.off):        # it begins with nothing put right. The robot has not leapt for that
            self.before = onward(self.before, self.off)
        self.off, self.told_at = off, now

    def fresh(self, now: float) -> bool:
        return now - self.told_at <= self.FRESH_S

    def really(self, wheels: Pose) -> Pose:
        """Where the robot really stands, if it stands there by its wheels. It never leaps: if nobody tells it any more, the wheels count on from there."""

        return onward(onward(self.before, self.off), wheels)


def _nothing(pose: Pose) -> bool:
    return max(map(abs, pose)) < 1e-6
