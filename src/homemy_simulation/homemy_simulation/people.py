"""People in the virtual home: they stand, walk along a way and stand again. Simulation only.

Both LiDARs see them, the small one two shins at 16 cm, the L2 also body and head. Their sizes are those of a grown-up, assumed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

SPEED = 0.8                     # m/s, an easy walk at home
STRIDE = 0.55                   # m from one foot to the other
KEEPS_AWAY = 0.35               # m: nobody walks into the robot; who walks towards it waits there
SQUEEZES_BY = 0.28              # m: nor past it where there is no room, half a pair of shoulders and 4 cm
HIP = 0.10                      # m from the middle of the body to the middle of a leg
SHIN, FOOT = 0.06, (-0.07, 0.19, -0.045, 0.045, 0.0, 0.08)
TOES_AWAY = 0.05                # m between the toes and the robot
LEG_TOP, SHOULDER, HEAD_AT, HEAD = 0.84, 1.42, 1.60, 0.11
TRUNK = ((-0.13, 0.11), (0.0, 0.13), (0.13, 0.11))         # upright cylinders beside each other: place to the side, radius
PARTS = 3                       # bodies that move by themselves: the trunk with the head, the left leg, the right leg

Place = Tuple[float, float, float]              # x, y, yaw


@dataclass
class Person:
    name: str
    x: float
    y: float
    yaw: float
    speed: float = SPEED
    way: List[Tuple[float, float]] = field(default_factory=list)
    face: Optional[float] = None                # where the person looks once arrived
    walked: float = 0.0
    walking: bool = False                       # at this moment
    room: float = math.inf                      # for a foot ahead of the other: who follows the robot closely takes short steps

    def go(self, way: Sequence[Sequence[float]], speed: float = SPEED, face: Optional[float] = None) -> None:
        way = [(float(x), float(y)) for x, y in way]
        if not (0.0 < speed <= 3.0 and all(math.isfinite(v) for point in way for v in point)):
            raise ValueError("a way needs points and a speed up to 3 m/s")
        self.way, self.speed, self.face = way, float(speed), face
        self.walked = 0.0 if not self.walking else self.walked              # from standing, everybody starts with the legs together

    def advance(self, span: float, robot: Optional[Sequence[float]] = None) -> None:
        """``robot``: (x, y, reach) of the robot, nearer to which nobody walks."""

        left, self.walking, self.room = self.speed * span, False, math.inf
        if robot is not None:
            self.room = max(0.0, math.hypot(robot[0] - self.x, robot[1] - self.y) - robot[2] - FOOT[1] - TOES_AWAY)
        while self.way and left > 0.0:
            x, y = self.way[0]
            far = math.hypot(x - self.x, y - self.y)
            if far < 1e-6:
                self.way.pop(0)
                continue
            step = min(left, far)
            there = self.x + step * (x - self.x) / far, self.y + step * (y - self.y) / far
            if robot is not None:
                away, before = (math.hypot(robot[0] - at[0], robot[1] - at[1]) for at in (there, (self.x, self.y)))
                towards = ((robot[0] - self.x) * (x - self.x) + (robot[1] - self.y) * (y - self.y)) / far / max(away, 1e-6)
                if towards > 0.5 and away < robot[2] + KEEPS_AWAY:          # within 60 degrees of straight at it
                    return
                if away < min(before, robot[2] + SQUEEZES_BY):              # past it: somebody pushed the robot in a hall (2026-12-25)
                    return
            self.yaw = math.atan2(y - self.y, x - self.x)
            self.x, self.y = there
            self.walked, self.walking, left = self.walked + step, True, left - step
        if not self.way and self.face is not None:
            self.yaw, self.face = self.face, None

    def places(self) -> List[Place]:
        """Trunk, left leg, right leg: where they are now. One foot stays on the floor while the other goes on.

        With legs that swung like a pendulum somebody who went away from the robot kicked it: the foot behind came 27 cm nearer
        in the first moment (build server, 2026-12-25). And with full steps so did somebody who followed it 35 cm behind.
        """

        swing = STRIDE / math.pi * math.asin(math.sin(math.pi * self.walked / STRIDE)) if self.walking else 0.0
        swing = max(-self.room, min(self.room, swing))
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        legs = [(self.x + c * ahead - s * aside, self.y + s * ahead + c * aside, self.yaw) for ahead, aside in ((swing, HIP), (-swing, -HIP))]
        return [(self.x, self.y, self.yaw), *legs]

    def boxes(self) -> List[Tuple[float, float, float, float, float, float]]:
        """Upright boxes around the parts, for the distance to the robot."""

        trunk, *legs = self.places()
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        round_ones = [(x, y, SHIN, 0.0, LEG_TOP) for x, y, _ in legs]
        round_ones += [(trunk[0] - s * aside, trunk[1] + c * aside, radius, LEG_TOP, SHOULDER) for aside, radius in TRUNK]
        return [(x - r, x + r, y - r, y + r, z0, z1) for x, y, r, z0, z1 in round_ones]

    def state(self) -> list:
        room = round(self.room, 3) if math.isfinite(self.room) else None
        return [round(self.x, 3), round(self.y, 3), round(self.yaw, 3), round(self.walked, 3), self.walking, room]

    def follow(self, state: Sequence) -> None:
        self.x, self.y, self.yaw, self.walked, self.walking, room = state
        self.room = math.inf if room is None else room


def bodies_xml(index: int, person: Person, group: int) -> str:
    """The three bodies of a person for MuJoCo. They are moved from outside and nothing moves them."""

    upright = lambda name, x, y, r, z0, z1: (f'<geom name="person_{index}_{name}" type="cylinder" group="{group}" class="home" '  # noqa: E731
                                             f'pos="{x} {y} {(z0 + z1) / 2:.3f}" size="{r} {(z1 - z0) / 2:.3f}"/>')
    x0, x1, y0, y1, z0, z1 = FOOT
    trunk = [upright(f"trunk{i}", 0.0, aside, radius, LEG_TOP, SHOULDER) for i, (aside, radius) in enumerate(TRUNK)]
    trunk.append(f'<geom name="person_{index}_head" type="sphere" group="{group}" class="home" pos="0 0 {HEAD_AT}" size="{HEAD}"/>')
    legs = [[upright(f"leg{side}", 0.0, 0.0, SHIN, z1, LEG_TOP),
             f'<geom name="person_{index}_foot{side}" type="box" group="{group}" class="home" pos="{(x0 + x1) / 2:.3f} {(y0 + y1) / 2:.3f} '
             f'{(z0 + z1) / 2:.3f}" size="{(x1 - x0) / 2:.3f} {(y1 - y0) / 2:.3f} {(z1 - z0) / 2:.3f}"/>'] for side in (0, 1)]
    return "".join(f'<body name="person_{index}_{k}" mocap="true" pos="{x:.4f} {y:.4f} 0" euler="0 0 {math.degrees(yaw):.4f}">{"".join(geoms)}</body>'
                   for k, (geoms, (x, y, yaw)) in enumerate(zip([trunk, *legs], person.places())))
