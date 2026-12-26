"""Brings the robot to a table by its measured edge, square and at the right distance, and away again. No ROS here.

It only asks for speeds; governor, collision monitor and stop latch behind it decide what the robot does.
The way in (docs/knowledge/table-approach.md, arm repository docs/masterplan.md D3):

    look for the edge -> drive onto the line through the standing place -> stop 0.50 m before the edge and
    check -> creep to 0.28 m -> stand -> (the arm works) -> straight back

Everything is measured in the odometry frame. The edge gives the direction and the distance, the place along the
edge comes from the object. Distances to the edge are those of the J1 axes, which stand level with the robot's centre.
"""

import math
from collections import deque
from dataclasses import dataclass, replace

import numpy as np

from .zones import AXLE, SWING

SHOULDER = 0.26                 # m, the J1 axes beside the robot's centre
OUTWARD = 0.05                  # m, middle of the grasp region beside the shoulder: 22 cm outward to 12 cm inward


@dataclass
class ApproachLimits:
    stand: float = 0.28             # m from the edge; the arm works from 0.25 to 0.30 m
    stand_least: float = 0.25
    stand_most: float = 0.30
    stop: float = 0.50              # m, first stop: from here on only straight ahead
    away: float = 0.68              # m, from here on it can turn with an object in the gripper; 0.58 m is just enough
    away_least: float = 0.60
    lowest: float = 0.55            # m, table tops that the arm can work at with the lift at the top
    highest: float = 0.79
    beside: float = 0.08            # m, allowed beside the line at the first stop; the arm reaches 17 cm to each side of it
    turned_deg: float = 3.0         # allowed against the edge at the first stop and at the table
    speed: float = 0.12             # m/s; the velocity smoother and the motion gate let no more through
    turning: float = 0.25           # rad/s, the same
    creep: float = 0.05             # m/s; the governor lets this through right up to the stop zone
    back: float = 0.05              # m/s, the most that the smoother lets through
    tries: int = 3
    patience: float = 60.0          # s without any progress, such as somebody in the way, before it gives up
    silence: float = 180.0          # s without the L2; it restarts itself after 10 s and may need 120 s to warm up


BRAKE, LAG = 0.25, 0.30         # m/s^2 of the last metre and s from the measurement to the wheels, both on the safe side
OVERRUN = 0.012                 # m it still rolls after creeping
CONVERGE = 0.25                 # m of way in which the distance to the line falls to 37 %, less if there is less room
FRESH = 0.6                     # s an edge counts as present
UNSEEN, UNSEEN_ASIDE = 1.0, 8.0         # s it drives on without one, and while it is turned away; then it waits
CLOSE_ENOUGH = 0.12             # m on odometry alone, if the edge is lost right in front of the table
WINDOW = 1.5                    # s of edges that are averaged
SURE = 4                        # edges needed before it drives, and after every stop
LOOK = 10.0                     # s it looks for an edge, while clouds come
SILENT = 1.0                    # s without a cloud or a position after which its clocks stand still
SLIPPED = math.radians(15)      # one edge turned further than this is an outlier, SURE of them in a row are none
ASKEW, FACING = math.radians(35), math.radians(10)      # turned away further than this from the place it first turns to it
HELD = 3.0                      # s without progress at the table: the stop zone holds it, close enough or not
AGAIN = 0.45                    # m it goes back for another try
ALONG = 1.0                     # m beside its place, along the edge, the robot still counts as standing at this table
LOOKS, AT_LEAST, LOOKED = 4, 2, 3.0     # clouds that tell whether it stands at a table, how many must say so, and s at most
TURNS = AXLE + SWING + 0.03     # m before an edge the base can turn, the arms hanging
LOOKING = ("looks for the edge", "turns to the table", "drives to the table", "checks the place", "turns square",
           "creeps to the table")       # not whether it stands at a table at all: then 3 s must be enough


def wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


class EdgeTrack:
    """The edge in the odometry frame: direction into the table and distance along it, from several measurements."""

    def __init__(self):
        self.seen = deque()                     # (time, direction, distance of the line from the origin, height)
        self.refused = deque()                  # the same, those that did not fit, since the last one that did

    def add(self, at, where, edge):
        x, y, yaw = where
        direction = yaw + edge.angle
        on = x + edge.distance * math.cos(yaw), y + edge.distance * math.sin(yaw)          # on the robot's centre line
        if len(self.seen) >= SURE and abs(wrap(direction - self.value()[1])) > SLIPPED:
            # One outlier does not move the table. Several in a row are none: the wheels have slipped, and by the odometry the
            # table lies somewhere else now. It refused every edge from then on and gave up in front of it (2026-12-26).
            self.refused.append((at, direction, on, edge.height))
            if len(self.refused) < SURE:
                return
            self.seen = deque(self.refused)
        else:
            self.seen.append((at, direction, on, edge.height))
        self.refused.clear()
        while at - self.seen[0][0] > WINDOW:
            self.seen.popleft()

    def fresh(self, now):
        return bool(self.seen) and now - self.seen[-1][0] <= FRESH

    def value(self):
        """(time of the last one, direction, distance, height): the medians."""
        first = self.seen[0][1]
        direction = first + float(np.median([wrap(d - first) for _, d, *_ in self.seen]))
        c, s = math.cos(direction), math.sin(direction)
        return (self.seen[-1][0], direction, float(np.median([c * x + s * y for _, _, (x, y), _ in self.seen])),
                float(np.median([h for *_, h in self.seen])))


class TableApproach:
    """object_at: (x, y) of the object in the odometry frame. arm: 'rechts', 'links' or None (the object straight ahead)."""

    def __init__(self, object_at, arm="rechts", limits=None):
        self.limits, self.object_at = limits or ApproachLimits(), object_at
        self.shoulder = {"rechts": -SHOULDER - OUTWARD, "links": SHOULDER + OUTWARD, None: 0.0}[arm]
        self.track, self.no_edge = EdgeTrack(), ""
        self.state, self.why, self.since = "looks for the edge", "", None
        self.cloud_at = self.updated_at = None      # when the last cloud was measured, and when it was asked last
        self.best, self.best_at = None, None
        self.tries, self.away, self.at_table, self.then = 0, 0.0, False, ""
        self.unseen = False                     # gave up because there was no edge to work at
        self.ahead = None                       # was there an edge right ahead, cloud for cloud; None: it does not look for that
        self.history = []                       # (time, state, why) for people and reports

    @classmethod
    def at_known_edge(cls, direction, distance, along, limits=None):
        """At a table that is known from before (edge()), only to leave it."""
        c, s = math.cos(direction), math.sin(direction)
        on = distance * c - along * s, distance * s + along * c
        approach = cls(on, None, limits)
        approach.track.seen.append((-math.inf, direction, on, math.nan))
        return approach

    @classmethod
    def at_unknown_place(cls, where, limits=None):
        """Does it stand at a table? Nobody knows after a restart, or when somebody has driven it there by hand. Only to leave it."""
        x, y, yaw = where
        approach = cls((x + math.cos(yaw), y + math.sin(yaw)), None, replace(limits or ApproachLimits(), lowest=0.0, highest=math.inf))
        approach.state, approach.ahead = "looks whether it stands at a table", []
        return approach

    def edge(self):
        """(direction into the table, distance of its edge from the origin, its own place along the edge) in the odometry
        frame, None before the edge was seen."""
        if not self.track.seen:
            return None
        _, direction, distance, _ = self.track.value()
        return direction, distance, self._along(direction)

    def too_close_to_turn(self, where):
        """Does the robot stand at this table, facing it, so close that turning would touch it?"""
        if not self.track.seen:
            return False
        distance, beside, turned = self.errors(where)
        return 0 < distance < self.limits.away_least and abs(beside) < ALONG and abs(turned) < math.pi / 2

    @property
    def done(self):
        return self.state in ("stands at the table", "is away", "gave up")

    def view(self, where):
        """(x, y, yaw) from where to look for the edge: straight at it, whatever the robot's own direction is.

        At first towards the object, later square to the edge and in front of the place where the robot will stand.
        """
        x, y, yaw = where
        if len(self.track.seen) < SURE:
            return x, y, math.atan2(self.object_at[1] - y, self.object_at[0] - x)
        direction, (_, beside, turned) = self.track.value()[1], self.errors(where)
        beside -= AXLE * math.sin(turned)
        return x + beside * math.sin(direction), y - beside * math.cos(direction), direction

    def on_edge(self, at, where, edge, why=""):
        """An edge measured at this time and seen from here (x, y, yaw), or None and the reason. Called for every cloud."""
        self.cloud_at = at
        if self.ahead is not None and (edge or not why.startswith("waiting")):
            self.ahead.append(edge is not None and edge.distance < self.limits.stop)       # further away it can turn
        if edge is None:
            self.no_edge = why
        elif self.limits.lowest <= edge.height <= self.limits.highest:
            self.track.add(at, where, edge)
        else:
            self.no_edge = f"the table is {edge.height:.2f} m high"

    def errors(self, where):
        """(m from the J1 axes to the edge, m of the axle to the left of its line, rad turned to the left of square)."""
        x, y, yaw = where
        _, direction, distance, _ = self.track.value()
        c, s = math.cos(direction), math.sin(direction)
        beside = -s * (x + AXLE * math.cos(yaw)) + c * (y + AXLE * math.sin(yaw)) - self._along(direction)
        return distance - (c * x + s * y), beside, wrap(yaw - direction)

    def _along(self, direction):
        """Where the robot shall stand along the edge."""
        return -math.sin(direction) * self.object_at[0] + math.cos(direction) * self.object_at[1] - self.shoulder

    def leave(self, now):
        """Back until the robot can turn, the arm still in its pose for carrying at a table."""
        self.away = self.limits.away
        self._go("goes back", now)

    def update(self, now, where):
        """Speeds (m/s, rad/s) to ask for at this moment."""
        if self.since is None:
            self._go(self.state, now)
        if not self._wait_for_the_l2(now):
            return self._give_up(now, "the L2 is missing")
        step = {"looks whether it stands at a table": self._look_ahead, "looks for the edge": self._look, "turns to the table": self._face, "drives to the table": self._drive, "checks the place": self._check,
                "turns square": self._turn, "creeps to the table": self._creep, "goes back": self._back,
                "goes back to try again": self._back}.get(self.state)
        return step(now, where) if step else (0.0, 0.0)

    def _wait_for_the_l2(self, now):
        """While no clouds come, or no position, it cannot look in vain: its clocks stand still. False: that lasts too long."""
        passed, self.updated_at = 0.0 if self.updated_at is None else now - self.updated_at, now
        if self.cloud_at is None or self.state not in LOOKING:
            self.cloud_at = now                     # going back it does not look
        if passed > SILENT or now - self.cloud_at > SILENT:
            self.since, self.best_at = self.since + passed, self.best_at + passed
        return now - self.cloud_at <= self.limits.silence

    def _go(self, state, now, why=""):
        self.state, self.why, self.since, self.best, self.best_at = state, why, now, None, now
        self.history.append((now, state, why))
        return 0.0, 0.0

    def _give_up(self, now, why, unseen=False):
        self.unseen = unseen
        return self._go("gave up", now, why)

    def _waited(self, now, left):
        """s since the last progress. left: something that shrinks while the robot gets on."""
        if self.best is None or left < self.best - 0.01:
            self.best, self.best_at = left, now
        return now - self.best_at

    def _look_ahead(self, now, where):
        if sum(self.ahead) >= AT_LEAST and self.too_close_to_turn(where):
            self.leave(now)
            self.why = "a table that it did not know"
        elif len(self.ahead) >= LOOKS or now - self.since > LOOKED:
            self._go("is away", now, "stands at no table")
        return 0.0, 0.0

    def _look(self, now, where):
        if self.track.fresh(now) and len(self.track.seen) >= SURE:
            return self._go("drives to the table", now)
        if abs(self._aside(where)) > ASKEW:
            return self._go("turns to the table", now)
        return self._give_up(now, self.no_edge or "no edge", True) if now - self.since > LOOK else (0.0, 0.0)

    def _aside(self, where):
        """rad that the place on the table lies to the left of its own direction."""
        x, y, yaw = where
        return wrap(math.atan2(self.object_at[1] - y, self.object_at[0] - x) - yaw)

    def _face(self, now, where):
        """Navigation may leave it askew, and from the side of its eye it sees too little of the edge."""
        off = self._aside(where)
        if abs(off) < FACING:
            return self._go("looks for the edge", now)
        if self._waited(now, abs(off)) > self.limits.patience:
            return self._give_up(now, "cannot turn to the table")
        return 0.0, math.copysign(max(0.04, min(self.limits.turning, 1.5 * abs(off))), off)

    def _drive(self, now, where):
        limits, (distance, beside, turned) = self.limits, self.errors(where)
        left = max(0.0, distance - limits.stop)
        # Far away it aims at the middle. Right in front of the table it does not turn aside for a few centimetres.
        off_line = abs(beside) > limits.beside * (0.9 if left < 0.15 else 0.2)
        if left <= 0.01 and not off_line:
            self.then = "checks the place"
            return self._go("turns square" if abs(turned) > math.radians(limits.turned_deg) else self.then, now)
        # Turned like this it comes onto its line in the room that is left: at last along the edge, right on it square.
        room = min(CONVERGE, left / math.log(8 * abs(beside) / limits.beside)) if off_line and left < 0.5 else CONVERGE
        off = wrap(-math.copysign(math.atan2(abs(beside), room), beside) - turned)
        left = math.hypot(left, beside)
        if self._waited(now, left + 0.3 * abs(off)) > limits.patience:
            fresh = self.track.fresh(now)
            return self._give_up(now, "something is in the way" if fresh else self.no_edge, not fresh)
        if now - self.track.seen[-1][0] > (UNSEEN if abs(turned) < math.radians(45) else UNSEEN_ASIDE):
            return 0.0, 0.0
        turning = max(-limits.turning, min(limits.turning, 1.5 * off))
        if abs(off) > math.radians(30):
            return 0.0, turning                                     # first turns on the spot
        speed = max(0.03, min(limits.speed, math.sqrt(2 * BRAKE * left + (BRAKE * LAG) ** 2) - BRAKE * LAG))
        return speed * math.cos(off), turning

    def _check(self, now, where):
        """Stands and measures anew before the next step."""
        new = sum(at > self.since + 0.5 for at, *_ in self.track.seen)
        if new < SURE:
            return self._give_up(now, self.no_edge or "no edge", True) if now - self.since > LOOK else (0.0, 0.0)
        limits, (distance, beside, turned) = self.limits, self.errors(where)
        beside -= AXLE * math.sin(turned)                           # that of the J1 axes
        square = abs(turned) <= math.radians(limits.turned_deg)
        if self.at_table:
            if square and limits.stand_least <= distance <= limits.stand_most:
                return self._go("stands at the table", now, f"{100 * distance:.1f} cm, {math.degrees(turned):.1f} deg")
            return self._again(now, distance, "not square to the edge" if not square else f"stands {distance:.2f} m from it")
        if abs(beside) > limits.beside:
            return self._again(now, distance, f"{100 * beside:.0f} cm beside the line")
        self.then = "creeps to the table"
        return self._go(self.then if abs(turned) < math.radians(1.0) else "turns square", now)

    def _turn(self, now, where):
        *_, turned = self.errors(where)
        if abs(turned) < math.radians(0.7):
            return self._go(self.then, now)
        if self._waited(now, abs(turned)) > self.limits.patience:
            return self._give_up(now, "cannot turn")
        return 0.0, -math.copysign(max(0.04, min(self.limits.turning, abs(turned))), turned)

    def _creep(self, now, where):
        limits, (distance, beside, turned) = self.limits, self.errors(where)
        left, waited = distance - limits.stand, self._waited(now, distance)
        if left <= OVERRUN or (waited > HELD and distance <= limits.stand_most):
            self.at_table = True
            return self._go("checks the place", now)
        if waited > limits.patience:
            return self._give_up(now, "something is in the way")
        if not self.track.fresh(now) and left > CLOSE_ENOUGH:
            return 0.0, 0.0
        # Small corrections to the side at first, square again on the last 10 cm.
        off = wrap(max(-0.07, min(0.07, -beside / 0.5)) * min(1.0, max(0.0, left - 0.03) / 0.10) - turned)
        return limits.creep, max(-0.08, min(0.08, off))

    def _again(self, now, distance, why):
        self.tries += 1
        if self.tries >= self.limits.tries:
            return self._give_up(now, why)
        self.away, self.at_table = distance + AGAIN, False
        return self._go("goes back to try again", now, why)

    def _back(self, now, where):
        """The latch lets it go back only the way it came, and only while the rear is free."""
        distance, trying = self.errors(where)[0], self.state == "goes back to try again"
        waited = self._waited(now, -distance)
        if distance >= self.away - OVERRUN:
            return self._go("looks for the edge" if trying else "is away", now)
        if waited > HELD and distance > (self.limits.stop - 0.02 if trying else self.limits.away_least):
            # Its known way ends here. Trying again it now goes sideways along the edge.
            return self._go("looks for the edge" if trying else "is away", now)
        if self.ahead and waited > HELD and distance > TURNS:       # better than to stand there for good
            return self._go("is away", now, "can go back no further, but turn with hanging arms")
        if waited > self.limits.patience:
            return self._give_up(now, "the way back is blocked")
        return -self.limits.back, 0.0
