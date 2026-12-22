"""Stop zones around the robot for Nav2's collision monitor, computed from speed and braking.

The zone in config/nav2_l2.yaml must match this file; test_zones.py compares them. All values marked
"assumed" wait for measurements of the drivebase and stay provisional.
"""

import math
from dataclasses import dataclass

FRONT, REAR = 0.200, -0.204     # m, docs/knowledge/robot-geometry.md
SIDE = 0.31                     # m, with both arms hanging

DATA_AGE = 0.15                 # s, oldest point of an obstacle cloud on arrival (measured, synthetic L2)
MONITOR = 0.05                  # s until the monitor sees the next command at 20 Hz
DRIVE = 0.10                    # s until the drive reacts (assumed)
BRAKING = 0.5                   # m/s^2 (assumed)
MARGIN = 0.02                   # m in the direction of travel
SIDE_MARGIN = 0.05              # m
MIN_POINTS = 2

SPEEDS = (0.05, 0.15, 0.30, 0.50)       # m/s, upper ends of the forward bands
TURN_BRAKING = 1.0              # rad/s^2 (assumed)

TURNING = 0.3                   # rad/s; faster turns need the round zone
FASTEST_TURN = 1.0


def stopping_distance(speed):
    return abs(speed) * (DATA_AGE + MONITOR + DRIVE) + speed ** 2 / (2 * BRAKING) + MARGIN


def stopping_angle(rate):
    return abs(rate) * (DATA_AGE + MONITOR + DRIVE) + rate ** 2 / (2 * TURN_BRAKING) + math.radians(4)


@dataclass
class Zone:
    name: str
    points: list                # corners (x, y) in base_footprint
    linear: tuple               # m/s
    turning: tuple              # rad/s

    def holds(self, x, y):
        """Is the point inside? The zones are convex and listed anticlockwise."""
        corners = zip(self.points, self.points[1:] + self.points[:1])
        return all((bx - ax) * (y - ay) - (by - ay) * (x - ax) >= 0 for (ax, ay), (bx, by) in corners)


def rectangle(front, rear, side=SIDE + SIDE_MARGIN):
    return [(front, -side), (front, side), (rear, side), (rear, -side)]


def up(value):
    return math.ceil(value * 100 - 1e-6) / 100          # whole centimetres, to the safe side


def zones():
    """In the order the monitor checks them; the last one covers every other speed."""
    turn = (-TURNING, TURNING)
    found, slower = [], 0.0
    for name, speed in zip(("creep", "slow", "normal", "fast"), SPEEDS):
        found.append(Zone(name, rectangle(up(FRONT + stopping_distance(speed)), -up(-REAR + MARGIN)),
                          (slower, speed), turn))
        slower = speed
    radius = up(math.hypot(REAR, SIDE) + SIDE_MARGIN) / math.cos(math.pi / 8)
    octagon = [(round(radius * math.cos(a), 2), round(radius * math.sin(a), 2))
               for a in (math.radians(22.5 + 45 * k) for k in range(-4, 4))]
    found.append(Zone("turn", octagon, (-SPEEDS[0], SPEEDS[1]), (-FASTEST_TURN, FASTEST_TURN)))
    found.append(Zone("back", rectangle(up(FRONT + MARGIN), -up(-REAR + stopping_distance(SPEEDS[1]))),
                      (-SPEEDS[1], 0.0), turn))
    far = up(stopping_distance(2 * SPEEDS[-1]))
    found.append(Zone("other", rectangle(up(FRONT + far), -up(-REAR + far), up(SIDE + far)), (-10.0, 10.0), (-10.0, 10.0)))
    return found
