"""Stop zones around the robot for Nav2's collision monitor, computed from speed and braking.

The zone in config/nav2_l2.yaml must match this file; test_zones.py compares them. All values marked
"assumed" wait for measurements of the drivebase and stay provisional.
"""

import math
from dataclasses import dataclass

import numpy as np

FRONT, REAR = 0.200, -0.204     # m, docs/knowledge/robot-geometry.md
SIDE = 0.31                     # m, with both arms hanging
AXLE = 0.0906                   # m, the robot turns around the middle of its wheel axle, ahead of the centre (CAD)
SWING = 0.344                   # m from there to the rear corners of the base, the outermost part of a turn (CAD)

DATA_AGE = 0.15                 # s, oldest point of an obstacle cloud on arrival (measured, synthetic L2)
MONITOR = 0.05                  # s until the monitor sees the next command at 20 Hz
DRIVE = 0.10                    # s until the drive reacts (assumed)
BRAKING = 0.5                   # m/s^2 (assumed)
MARGIN = 0.03                   # m in the direction of travel
SIDE_MARGINS = {"creep": 0.02, "slow": 0.03, "normal": 0.05, "fast": 0.05}      # m; slowly through a narrow door
SIDE_MARGIN = SIDE_MARGINS["normal"]
MIN_POINTS = 2

SPEEDS = (0.05, 0.15, 0.30, 0.50)       # m/s, upper ends of the forward bands
TURN_BRAKING = 1.0              # rad/s^2 (assumed)

TURNING = 0.3                   # rad/s; faster turns need the round zone
FASTEST_TURN = 1.0


# Boxes around base, tower and L2, as in the body model: (low corner, high corner)
BODY = [((REAR, -0.25, 0.0), (0.205, 0.25, 0.53)), ((-0.145, -0.18, 0.53), (0.14, 0.18, 1.30)),
        ((0.13, -0.045, 0.915), (0.23, 0.045, 1.015))]


def stopping_distance(speed, age=DATA_AGE):
    """age: s since the obstacles were measured."""
    return abs(speed) * (age + MONITOR + DRIVE) + speed ** 2 / (2 * BRAKING) + MARGIN


def stopping_angle(rate, age=DATA_AGE):
    return abs(rate) * (age + MONITOR + DRIVE) + rate ** 2 / (2 * TURN_BRAKING) + math.radians(8)


def body_distance(points):
    """Distance of every point (x, y, z) to base, tower and L2."""
    return np.min([np.linalg.norm(np.maximum(np.maximum(np.array(lo) - points, points - np.array(hi)), 0), axis=1)
                   for lo, hi in BODY], axis=0)


@dataclass
class Zone:
    name: str
    points: list                # corners (x, y) in base_footprint
    linear: tuple               # m/s
    turning: tuple              # rad/s

    def holds(self, x, y):
        """Is the point inside, or which of many are? The zones are convex and listed anticlockwise.

        All points at once: one by one a large cloud took 60 ms, and the latch missed commands.
        """
        x, y = np.asarray(x), np.asarray(y)
        inside = np.ones(np.broadcast(x, y).shape, bool)
        for (ax, ay), (bx, by) in zip(self.points, self.points[1:] + self.points[:1]):
            inside &= (bx - ax) * (y - ay) - (by - ay) * (x - ax) >= 0
        return inside


def rectangle(front, rear, side=SIDE + SIDE_MARGIN):
    return [(front, -side), (front, side), (rear, side), (rear, -side)]


TAIL = 0.28                     # m, half width at the rear: the base is narrower than the hanging arms
ARMS_END = 0.06                 # m, the hanging arms reach so far ahead and back


def forward_zone(front, side):
    """Ends behind the arms: what is beside or behind the rear is out of the way.

    A robot with its back to a wall must be able to leave. The free angles (obstacles.py) watch the rear in turns.
    """
    return [(front, -side), (front, side), (-ARMS_END, side), (-ARMS_END, -side)]


def backward_zone(rear, side):
    """The same the other way round, and narrower behind the arms."""
    return [(ARMS_END, -side), (ARMS_END, side), (-ARMS_END, side), (rear, TAIL), (rear, -TAIL), (-ARMS_END, -side)]


def up(value):
    return math.ceil(value * 100 - 1e-6) / 100          # whole centimetres, to the safe side


def zones():
    """In the order the monitor checks them; the last one covers every other speed."""
    turn = (-TURNING, TURNING)
    found, slower = [], 0.0
    for name, speed in zip(("creep", "slow", "normal", "fast"), SPEEDS):
        found.append(Zone(name, forward_zone(up(FRONT + stopping_distance(speed)), up(SIDE + SIDE_MARGINS[name])),
                          (slower, speed), turn))
        slower = speed
    radius = up(SWING + SIDE_MARGIN) / math.cos(math.pi / 8)
    octagon = [(round(AXLE + radius * math.cos(a), 2), round(radius * math.sin(a), 2))
               for a in (math.radians(22.5 + 45 * k) for k in range(-4, 4))]
    found.append(Zone("turn", octagon, (-SPEEDS[0], SPEEDS[1]), (-FASTEST_TURN, FASTEST_TURN)))
    found.append(Zone("back", backward_zone(-up(-REAR + stopping_distance(SPEEDS[1])), up(SIDE + SIDE_MARGINS["slow"])),
                      (-SPEEDS[1], 0.0), turn))
    far = up(stopping_distance(2 * SPEEDS[-1]))
    found.append(Zone("other", rectangle(up(FRONT + far), -up(-REAR + far), up(SIDE + far)), (-10.0, 10.0), (-10.0, 10.0)))
    return found
