"""Stop zones around the robot for Nav2's collision monitor, computed from speed and braking.

The zone in config/nav2_l2.yaml must match this file; test_zones.py compares them. All values marked
"assumed" wait for measurements of the drivebase and stay provisional.
"""

import math
from dataclasses import dataclass

import numpy as np

FRONT, REAR = 0.200, -0.204     # m, docs/knowledge/robot-geometry.md
SIDE = 0.31                     # m, with both arms hanging
HANDS = 0.305, 0.165            # m, so far ahead, and from there on outward, reaches a hand that carries something, bent forward from a hanging
                                # arm (docs/decisions/2026-12-29-carrying-pose.md). It is no wider than the arm
AXLE = 0.0906                   # m, the robot turns around the middle of its wheel axle, ahead of the centre (CAD)
SWING = 0.344                   # m from there to the rear corners of the base, the outermost part of a turn (CAD)

DATA_AGE = 0.15                 # s, oldest point of an obstacle cloud on arrival (measured, synthetic L2)
MONITOR = 0.05                  # s until the monitor sees the next command at 20 Hz; it also waits for the wheels, see left_over
DRIVE = 0.10                    # s until the drive reacts (assumed)
BRAKING = 0.5                   # m/s^2 (assumed)
MARGIN = 0.03                   # m in the direction of travel
SIDE_MARGINS = {"creep": 0.02, "slow": 0.03, "normal": 0.05, "fast": 0.05}      # m; slowly through a narrow door
SIDE_MARGIN = SIDE_MARGINS["normal"]
MIN_POINTS = 2

SPEEDS = (0.05, 0.15, 0.30, 0.50)       # m/s, upper ends of the forward bands
MISSIONS = 0.12                 # m/s, faster no mission drives (homemy_motion_gate)
TURN_BRAKING = 1.0              # rad/s^2 (assumed)

TURNING = 0.3                   # rad/s; faster turns need the round zone
FASTEST_TURN = 1.0


# Boxes around base, tower and L2, as in the body model: (low corner, high corner)
BODY = [((REAR, -0.25, 0.0), (0.205, 0.25, 0.53)), ((-0.145, -0.18, 0.53), (0.14, 0.18, 1.30)),
        ((0.13, -0.045, 0.915), (0.23, 0.045, 1.015))]


def stopping_distance(speed, age=DATA_AGE):
    """age: s since the obstacles were measured."""
    return abs(speed) * (age + MONITOR + DRIVE) + speed ** 2 / (2 * BRAKING) + MARGIN


def left_over(speed, reaction, way=None):
    """m that stay in front of something that appears all at once at the edge of the stop zone.

    What stands there all the time is seen long before, and more stays.
    reaction: s from its measurement to the zero command, 0.33 with a real monitor and the reports of the wheels as rare as
    they are (2026-12-27). way: m that the robot still rolls after it; None: as assumed above.
    """
    ahead = up(stopping_distance(next(top for top in SPEEDS if top >= speed)))
    return ahead - speed * reaction - (speed * DRIVE + speed ** 2 / (2 * BRAKING) if way is None else way)


def stopping_angle(rate, age=DATA_AGE):
    return abs(rate) * (age + MONITOR + DRIVE) + rate ** 2 / (2 * TURN_BRAKING) + math.radians(8)


def body_distance(points):
    """Distance of every point (x, y, z) to base, tower and L2."""
    return np.min([np.linalg.norm(np.maximum(np.maximum(np.array(lo) - points, points - np.array(hi)), 0), axis=1)
                   for lo, hi in BODY], axis=0)


def body_ahead(points):
    """m from base, tower or L2 to what is nearest ahead or beside; one point alone may be noise."""
    way = body_distance(points[points[:, 0] > 0]) if len(points) else points
    return float(np.partition(way, MIN_POINTS - 1)[MIN_POINTS - 1]) if len(way) >= MIN_POINTS else math.inf


@dataclass
class Zone:
    name: str
    points: list                # corners (x, y) in base_footprint
    linear: tuple               # m/s
    turning: tuple              # rad/s

    def holds(self, x, y):
        """Is the point inside, or which of many points are? As Nav2 decides it: how often does a ray from there to the
        front cross the outline? All points at once: one by one a cloud took 60 ms, and the latch missed commands."""
        x, y = np.asarray(x), np.asarray(y)
        inside = np.zeros(np.broadcast(x, y).shape, bool)
        for (ax, ay), (bx, by) in zip(self.points, self.points[1:] + self.points[:1]):
            if ay != by:
                inside = inside ^ (((ay > y) != (by > y)) & (x < ax + (y - ay) * (bx - ax) / (by - ay)))
        return inside

    def reach(self, y):
        """How far ahead the zone reaches at these distances from the middle, m; -inf beside it."""
        far = np.full(np.shape(y), -math.inf)
        for (ax, ay), (bx, by) in zip(self.points, self.points[1:] + self.points[:1]):
            if ay != by:
                far = np.where((ay > y) != (by > y), np.maximum(far, ax + (y - ay) * (bx - ax) / (by - ay)), far)
        return far


def rectangle(front, rear, side=SIDE + SIDE_MARGIN):
    return [(front, -side), (front, side), (rear, side), (rear, -side)]


TAIL = 0.28                     # m, half width of the zones where only the base is: it is narrower than the hanging arms
ARMS_FRONT = 0.055              # m, front edge of the hanging arms, hardware/arm-body-model/homemy.yaml
ARMS_END = 0.06                 # m, the hanging arms with a little room, ahead and back
CUT = 0.08                      # m cut off the rear corners: those of the base are round, radius 0.10 m


def forward_zone(front, side, arms=None):
    """Ends behind the arms: what is beside or behind the rear is out of the way.

    A robot with its back to a wall must be able to leave. The free angles (obstacles.py) watch the rear in turns.
    arms: so far ahead the zone is as wide as the hanging arms, in front of that only as the base (TAIL). Without it, a
    door handle stopped the robot while its arms were still 20 cm away from it and it was about to move aside.
    """
    left = [(front, side)] if arms is None else [(front, TAIL), (arms, TAIL), (arms, side)]
    left.append((-ARMS_END, side))
    return [(left[0][0], -left[0][1]), *left, *((x, -y) for x, y in reversed(left[1:]))]


def backward_zone(rear, side):
    """The same the other way round, and narrower behind the arms."""
    return [(ARMS_END, -side), (ARMS_END, side), (-ARMS_END, side), (rear, TAIL), (rear, -TAIL), (-ARMS_END, -side)]


def rear_zone(rear, side):
    """Only what is behind the arms: for creeping back on the way the robot has just come (the latch allows no other).

    What is beside or in front of an arm is where the arm has just been, and going back leaves it behind. A robot that
    had stopped 2 cm beside a door handle could not get away from it otherwise.
    """
    left = [(-ARMS_END, side), (round(rear + CUT, 2), TAIL), (rear, round(TAIL - CUT, 2))]
    return [(-ARMS_END, -side), *left, *((x, -y) for x, y in reversed(left[1:]))]


ROOM = 0.03                     # m; so much more must be free ahead before the robot goes on after a stop


def with_room(zone, more=ROOM):
    """The same zone, reaching further ahead.

    A thing right at its edge is now inside and now outside. The robot went on after 2.5 s outside and touched a door
    handle (simulation, 2026-12-24).
    """
    return Zone(zone.name, [(x + more if x > 0 else x, y) for x, y in zone.points], zone.linear, zone.turning)


def up(value):
    return math.ceil(value * 100 - 1e-6) / 100          # whole centimetres, to the safe side


def zones():
    """In the order the monitor checks them; the last one covers every other speed."""
    turn = (-TURNING, TURNING)
    found, slower = [], 0.0
    for name, speed in zip(("creep", "slow", "normal", "fast"), SPEEDS):
        found.append(Zone(name, forward_zone(up(FRONT + stopping_distance(speed)), up(SIDE + SIDE_MARGINS[name]),
                                             up(ARMS_FRONT + stopping_distance(speed)) if name == "creep" else None),
                          (slower, speed), turn))
        slower = speed
    found.append(Zone("creep_back", rear_zone(-up(-REAR + stopping_distance(SPEEDS[0])), up(SIDE + SIDE_MARGINS["creep"])),
                      (-SPEEDS[0], 0.0), turn))
    radius = up(SWING + SIDE_MARGIN) / math.cos(math.pi / 8)
    octagon = [(round(AXLE + radius * math.cos(a), 2), round(radius * math.sin(a), 2))
               for a in (math.radians(22.5 + 45 * k) for k in range(-4, 4))]
    found.append(Zone("turn", octagon, (-SPEEDS[0], SPEEDS[1]), (-FASTEST_TURN, FASTEST_TURN)))
    found.append(Zone("back", backward_zone(-up(-REAR + stopping_distance(SPEEDS[1])), up(SIDE + SIDE_MARGINS["slow"])),
                      (-SPEEDS[1], 0.0), turn))
    far = up(stopping_distance(2 * SPEEDS[-1]))
    found.append(Zone("other", rectangle(up(FRONT + far), -up(-REAR + far), up(SIDE + far)), (-10.0, 10.0), (-10.0, 10.0)))
    return found
