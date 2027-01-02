"""A robot and a charging station that exist only here: scan, wheels, contacts. For the tests of this package."""

import math
from collections import deque

import numpy as np

from homemy_docking.docking import Now
from homemy_docking.notch import points_of
from homemy_docking.station import AXLE, BACK, CORNERS, DOCKED, SCANNER, ahead, seen_from, then, turn

BEAMS = 2160
WALL = -0.100
STRUTS = (73, 76), (127, 138), (157, 160)           # degrees to both sides of straight ahead: here the base hides what is behind it (CAD)
STATION = [(CORNERS[i], CORNERS[i + 1]) for i in range(4)] + [(np.array([WALL, -0.2]), CORNERS[0]), (CORNERS[-1], np.array([WALL, 0.2]))]


def box(x0, x1, y0, y1):
    c = [np.array(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return [(c[i], c[(i + 1) % 4]) for i in range(4)]


def room(with_station=True):
    beside = [(np.array([WALL, -2.0]), np.array([WALL, -0.2])), (np.array([WALL, 0.2]), np.array([WALL, 2.0]))]
    wall = beside + STATION if with_station else [(np.array([WALL, -2.0]), np.array([WALL, 2.0]))]
    return wall + [(np.array([3.0, -2.0]), np.array([3.0, 2.0])), (np.array([WALL, 2.0]), np.array([3.0, 2.0])), (np.array([WALL, -2.0]), np.array([3.0, -2.0]))]


def scan(things, robot, rng, noise=0.005, nearer=0.0, lost=0.03):
    """(ranges, first angle, step) of one turn of the small LiDAR of a robot that stands at `robot` in the frame of the station."""
    eye = ahead(robot, SCANNER)
    angles = -math.pi + np.arange(BEAMS) * 2 * math.pi / BEAMS
    dx, dy = np.cos(angles + robot[2]), np.sin(angles + robot[2])
    best = np.full(BEAMS, np.inf)
    for a, b in things:
        ex, ey = b - a
        cross = dx * ey - dy * ex
        with np.errstate(divide="ignore", invalid="ignore"):
            t = ((a[0] - eye[0]) * ey - (a[1] - eye[1]) * ex) / cross
            s = ((a[0] - eye[0]) * dy - (a[1] - eye[1]) * dx) / cross
        best = np.where((t > 0.03) & (s >= 0) & (s <= 1) & (t < best), t, best)
    best = best + rng.normal(0.0, noise, BEAMS) - nearer
    best[rng.random(BEAMS) < lost] = np.inf
    for a, b in STRUTS:
        best[(np.abs(np.degrees(angles)) > a) & (np.abs(np.degrees(angles)) < b)] = np.inf
    return best, angles[0], 2 * math.pi / BEAMS


class Virtual:
    """Truth in the frame of the station, odometry with the small errors of real wheels."""

    def __init__(self, robot, rng, nearer=0.0, works=True, things=None, lag=0.33):
        self.true, self.rng, self.nearer, self.works = robot, rng, nearer, works
        self.things = things if things is not None else room()
        self.odom = (rng.uniform(-3, 3), rng.uniform(-3, 3), rng.uniform(-3, 3))
        self.uneven, self.slow, self.turns = rng.normal(0, 0.005), 1 + rng.normal(0, 0.01), 1 + rng.normal(0, 0.006)
        self.time, self.speed, self.waiting, self.target = 100.0, [0.0, 0.0], deque(), (0.0, 0.0)
        self.lag = lag                                              # s from a command until the wheels begin with it
        self.contact, self.supplied, self.stop, self.blocked, self.held = None, False, False, False, ""
        self.with_pmu, self.charges_since, self.locked, self.off_since = True, None, False, None
        self.hardest = 0.0                                          # m, how far the springs were pressed
        # When it changes its direction the casters swing round within some 4 cm and turn it a little. The wheels do not notice
        self.casters, self.swung, self.kick = 1.0, 0.04, 0.0
        self.backwards, self.fastest_back = 0.0, 0.0                # m and m/s: how far and how fast it has gone back
        self.free = None                                            # what the L2 says about the place in front of the station

    def tail(self):
        """Its contacts in the frame of the station."""
        return ahead(self.true, BACK)

    def on_the_contacts(self):
        x, y, a = self.tail()
        return x < 0.014 and abs(y) < 0.042 and abs(turn(a)) < math.radians(5)

    def step(self, command, dt=0.05):
        self.waiting.append((self.time + self.lag, command))
        while self.waiting and self.waiting[0][0] <= self.time:
            self.target = self.waiting.popleft()[1]
        for i, most in enumerate((0.3 * dt, 1.5 * dt)):
            self.speed[i] += max(-most, min(most, self.target[i] - self.speed[i]))
        v, w = (0.0, 0.0) if self.blocked or self.locked else self.speed
        before = self.true
        if v and math.copysign(1.0, v) != self.casters:
            self.casters, self.swung, self.kick = math.copysign(1.0, v), 0.0, self.rng.uniform(-1, 1) * math.radians(1.5)
        swings = min(abs(v) * dt, 0.04 - self.swung)
        self.swung += swings
        moved = then(then(before, (AXLE, 0.0, 0.0)), (v * dt, 0.0, w * dt + v * dt * self.uneven / 0.4))
        rolled = then(moved, (-AXLE, 0.0, 0.0))                     # what the wheels tell
        true = then(then(moved, (0.0, 0.0, self.kick * swings / 0.04)), (-AXLE, 0.0, 0.0))
        if ahead(true, BACK)[0] < -0.012 and v < 0:                 # the box of the station: no further
            true = rolled = before
        self.backwards, self.fastest_back = self.backwards + max(0.0, -v * dt), max(self.fastest_back, -v)
        step = seen_from(before, rolled)
        self.true = true
        self.odom = then(self.odom, (step[0] * self.slow, step[1], step[2] * self.turns))
        self.time += dt
        x = self.tail()[0]
        self.hardest = max(self.hardest, 0.016 - x)
        self.contact = (self.contact or self.time) if self.on_the_contacts() else None
        was = self.supplied
        self.contact = None if self.stop else self.contact          # STOP hides the robot from the station: afterwards it checks everything anew
        self.supplied = bool(self.works and self.contact and self.time - self.contact > 1.2)
        self._pmu(was)

    def _pmu(self, was):
        """Half a second after the charge current begins it locks the wheels, and it frees them some time after the station has switched off."""
        if not self.with_pmu:
            return
        if self.supplied:
            self.charges_since = self.charges_since if was else self.time + 0.35
            self.off_since = None
            self.locked |= self.time - self.charges_since > 0.5
        else:
            self.off_since = self.off_since or self.time
            self.locked &= self.time - self.off_since < 1.0         # 5 s on the real one

    def now(self, **more):
        return Now(**{"time": self.time, "base": self.odom, "supplied": self.supplied, "held": self.held or ("pmu_not_enabled" if self.locked else ""), "free": self.free, **more})

    def scan(self, **more):
        return points_of(*scan(self.things, self.true, self.rng, nearer=self.nearer, **more))

    def station_in_odom(self):
        """Where the station really stands, for comparison."""
        return then(self.odom, seen_from(self.true, (0.0, 0.0, 0.0)))


def start(rng, far=(0.85, 1.15), aside=0.15, askew=5.0):
    """Where Nav2 leaves it: so far from the contact plane to the middle of the robot, with its face to the station."""
    return rng.uniform(*far), rng.uniform(-aside, aside), turn(math.pi + math.radians(rng.uniform(-askew, askew)))


__all__ = ["DOCKED", "Virtual", "box", "points_of", "room", "scan", "start"]
