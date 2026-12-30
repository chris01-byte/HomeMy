"""Brings the robot to a table by its measured edge, square and at the right distance, and away again. No ROS here.

It only asks for speeds; governor, collision monitor and stop latch behind it decide what the robot does.
The way in (docs/knowledge/table-approach.md, arm repository docs/masterplan.md D3):

    look for the edge -> drive onto the line through the standing place -> turn square 0.72 m before the edge ->
    straight on, stop at 0.50 m and check -> creep to the standing place -> stand -> (the arm works) -> straight back

Everything is measured in the odometry frame. The edge gives the direction and the distance, the place along the
edge comes from the object. Distances to the edge are those of the J1 axes, which stand level with the robot's centre.

How far from the edge it stands is the business of the arm: the higher the surface, the further away, 0.28 m from a table
and 0.43 m from a worktop. The arm's own rule says so (rule, integration/arm), for the height and the depth that were
measured at the first stop. There the robot also says no if the object lies clearly out of the arm's reach. To put something down
it stands 0.42 m from every edge (rule_to_put_down): the arm carries it ahead of the robot and has to lift it in front of the edge.

The latch goes back exactly the way that the robot has come. The arm keeps still meanwhile and may hold something over the
surface until the robot stands 0.68 m from the edge. So it does not turn on the last 0.7 m: with a turn of 20 degrees at
0.50 m the object moved up to 17 cm aside, among what else stands there (calculated, 2026-12-26).

A round table has an edge as well: the straight line that touches it square in front of the robot. The whole table lies behind
that line, and that is all the arm needs (arm session, 2026-12-29). Every direction has one, so the robot chooses the direction.
"""

import math
from collections import deque
from dataclasses import dataclass, replace
from typing import NamedTuple

import numpy as np

from .space import SpaceBeside
from .zones import AXLE, FRONT, SWING

SHOULDER = 0.26                 # m, the J1 axes beside the robot's centre
OUTWARD = 0.05                  # m, middle of the grasp region beside the shoulder: 22 cm outward to 12 cm inward
# Where an open cupboard door, a wall, or a fridge stands beside the arm, the object may lie up to so many m further outward, so that the
# robot stands further away from it: with 35 cm beside its shoulder the arm grasps as anywhere else, below 25 cm it stays. 20 cm outward
# all of 57 grasps beside a door worked, 15 cm outward 52 of 58, and further out the arm often does not reach (arm repository,
# contracts/flaeche.md, d613528). On its other side the robot itself needs so much beside its centre.
FURTHER_OUT, ROOM, INWARD = 0.15, 0.35 + 0.02, 0.36
# To put something down it has to look past what it holds, from the side. On full surfaces beside a wall it found a place in 21 of 21 calculated
# cases with 40 cm beside its shoulder, with 35 cm in 18 of 23, with 30 cm in 1 of 8 (arm repository, contracts/auftrag.md, d70ad26).
ROOM_TO_PUT_DOWN = 0.40 + 0.02
GLANCE = 12                     # clouds that are enough to see such a thing. All of them took 0.3 s, and it rolled 5 cm too far meanwhile


@dataclass
class ApproachLimits:
    stand: float = 0.28             # m from the edge where the arm has no rule of its own
    closer: float = 0.03            # m, allowed closer than that and further away
    further: float = 0.02
    straight: float = 0.72          # m, from here on only straight ahead, and so straight back until away
    stop: float = 0.50              # m, first stop
    away: float = 0.68              # m, from here on it can turn with an object in the gripper; 0.58 m is just enough
    away_least: float = 0.60
    lowest: float = 0.55            # m, table tops that the arm can work at with the lift at the top
    highest: float = 0.93           # m; as far as the L2 sees the top, 0.92 m, and the error of the measurement
    highest_without_rule: float = 0.79      # m, up to there the arm works from stand
    too_far: float = 0.09           # m that the object may lie beyond the arm's reach: its place is known to about 5 cm
    in_front: float = 0.20          # m that it may lie in front of the edge: the arm looks for it itself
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
ASIDE = 0.65                    # m before the edge there is room to come onto its line along it and to turn square after that
FOR_ROOM, WORTH = 0.60, math.radians(5)         # m that it goes back at most for that, before a round table that it has to go around, and
                                # rad that it has to gain by it
ALONG = 1.0                     # m beside its place, along the edge, the robot still counts as standing at this table
LOOKS, AT_LEAST, LOOKED = 4, 2, 3.0     # clouds that tell whether it stands at a table, how many must say so, and s at most
# m to each side of its middle: an edge that comes no nearer lies beside the robot, which does not stand at it. Nor does it if the edge begins
# behind its own front: that was the corner of a kitchen table beside it, taken for a round one (homes of others, 2026-12-29).
BESIDE = 0.25
MOVED_ON = 0.03, math.radians(5)        # since it looked whether it stands at a table: then it looks again
SUSPECTED = 20.0                # s that it waits there for whoever stands behind it. Who gives no max_undocking_time gives it 30 s
# Clouds of the last 3 s, and so many of them that call the edge the other kind, round or straight: then it is, after all. It decides
# while it stands, with six clouds together. On the way there are only two, and between chairs they often show a round table straight: with
# 18 it changed its mind five times (calculated, 2026-12-29).
KIND = 26, 24
IN_FRONT, ASKANCE = "something stands in front of the edge", range(8, 49, 8)      # and so many degrees further aside it looks for a free way
# m that the object shall lie nearer than the arm reaches, before a round table: its place is known to 5 cm. What is to be put down may lie so
# much deeper: the arm takes the best free place within 15 cm of the one that was named (arm repository, contracts/auftrag.md).
REACHED, NEAR_ENOUGH = 0.03, 0.05
# So far inward and outward of the object the middle of a round table may lie, seen in the direction in which the robot goes there. Further
# outward the edge goes back just where the hand has to pass. The wrist camera sees nothing but the far floor there, and the arm does not
# move: between 30 and 50 degrees 18 of 29 grasps worked, up to 25 all but one of 43, inward up to 40 all of 70 (arm session, 2026-12-29).
INWARD_MOST, OUTWARD_MOST = math.radians(40), math.radians(25)
TOWARDS_THE_MIDDLE = math.radians(5)            # the same if the arm did not get the object from where the robot stood last
CENTRAL = 0.10                  # m from the middle of the table every direction is as good
TURNS = AXLE + SWING + 0.03     # m before an edge the base can turn, the arms hanging
SPARE = 0.02                    # m that the object may lie nearer or further than reported, and the arm still reaches it
HOLD = math.radians(1.0)        # so far askew it goes on without steering: every turn comes again on the way back
RESTS = math.radians(0.3)       # it turned less than this since the last command: it does not turn any more
FAR_AWAY = ("looks for the edge", "turns to the table", "drives to the table", "turns square", "goes straight on")
LOOKING = (*FAR_AWAY, "checks the place", "creeps to the table")        # not whether it stands at a table at all: then 3 s must be
                                                                        # enough. FAR_AWAY: a front without a top is enough


def on_the_edge(direction, distance, along, *_):
    """(x, y) of the place on an edge (TableApproach.edge()) before which the robot stands."""
    c, s = math.cos(direction), math.sin(direction)
    return distance * c - along * s, distance * s + along * c


def wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


def _hold(turned):
    """rad/s that keep it square."""
    return 0.0 if abs(turned) < HOLD else max(-0.08, min(0.08, -turned))


def arm_rule():
    """(height, depth behind the edge) -> m from the shoulder to the edge, None where the arm does not reach. With a third number,
    m from the shoulder to the edge: that one, if the arm reaches it from there as well, else None.

    Its own rule, bound in with the arm (integration/arm). Without the package this raises ImportError. At the end of its reach
    the arm also names places from which it reaches that one depth and none beside it. The place of the object is known to
    about 5 cm, so those do not count.
    """
    from roboterarm_planning.standplatz import bester, spielraum

    def rule(height, depth, away=None):
        away = bester(height, depth) if away is None else away
        ways = [] if away is None else [spielraum(height, away, depth, hand) for hand in ("waagrecht", "geneigt")]
        return away if any(room is not None and room >= SPARE - 1e-9 for room in ways) else None

    rule(0.75, 0.12)                # with its table, not only the program
    return rule


def rule_to_put_down():
    """The same for what the arm shall put down: one distance for every height. From any other the rule does not say what the arm reaches.

    The older versions of its package cannot put anything down. That raises ImportError as well.
    """
    from roboterarm_planning.standplatz import abstellen

    def rule(height, depth, away=None):
        found = None if away else abstellen(height)
        return found[0] if found and found[1][0] <= depth <= found[1][1] else None

    abstellen(0.75)
    return rule


def reach(rule, height):
    """m behind the edge that the arm reaches at most, None: it cannot work at this height."""
    return max((at / 100 for at in range(61) if rule(height, at / 100) is not None), default=None)


def heights(rule, limits):
    """(lowest, highest) surface in m above the floor at which the arm works, as far as the L2 sees one."""
    if rule is None:
        return limits.lowest, limits.highest_without_rule
    there = [at / 100 for at in range(round(100 * limits.lowest), round(100 * limits.highest) + 1)]
    return (next((at for at in there if reach(rule, at) is not None), math.inf),
            next((at for at in reversed(there) if reach(rule, at) is not None), -math.inf))


class Seen(NamedTuple):
    """One measured edge in the odometry frame."""
    at: float                       # s
    direction: float                # rad, into the table
    on: tuple                       # (x, y) of a point on it
    height: float                   # m
    top: bool = True                # False: only its front, which may lie some centimetres behind the edge


class SeenRound(NamedTuple):
    """One measured round table in the odometry frame."""
    at: float                       # s
    middle: tuple                   # (x, y)
    radius: float                   # m
    height: float                   # m
    view: float                     # rad, looked at in this direction
    free: bool                      # nothing stood in front of it, seen so
    top: bool = True


class EdgeTrack:
    """The edge in the odometry frame: direction into the table and distance along it, from several measurements."""

    def __init__(self):
        self.seen = deque()                     # of Seen or SeenRound
        self.close = None                       # its direction as measured close to it, for the next try
        self.refused = deque()                  # the same, those that did not fit, since the last one that did

    def add(self, at, where, edge):
        x, y, yaw = where
        direction = yaw + edge.angle
        on = x + edge.distance * math.cos(yaw), y + edge.distance * math.sin(yaw)          # on the robot's centre line
        new = Seen(at, direction, on, edge.height, edge.top)
        if len(self.seen) >= SURE and abs(wrap(direction - self.value()[1])) > SLIPPED:
            # One outlier does not move the table. Several in a row are none: the wheels have slipped, and by the odometry the
            # table lies somewhere else now. It refused every edge from then on and gave up in front of it (2026-12-26).
            self.refused.append(new)
            if len(self.refused) < SURE:
                return
            self.seen = deque(self.refused)
        else:
            self.seen.append(new)
        self.refused.clear()
        self._forget()

    def _forget(self):
        """In front of a full shelf seconds may pass without an edge. It must not forget the direction then: it looked askew at the
        shelf from there on, and gave up (calculated, 2026-12-27)."""
        while self.seen[-1].at - self.seen[0].at > WINDOW and len(self.seen) > SURE:
            self.seen.popleft()

    def fresh(self, now):
        return bool(self.seen) and now - self.seen[-1].at <= FRESH

    def _counted(self):
        """A front counts until the top was seen often enough."""
        tops = [edge for edge in self.seen if edge.top]
        return tops if len(tops) >= SURE else self.seen

    def value(self):
        """(time of the last one, direction, distance, height): the medians."""
        seen = self._counted()
        first = seen[0].direction
        direction = first + float(np.median([wrap(edge.direction - first) for edge in seen]))
        if self.close is not None and abs(wrap(direction - self.close)) < SLIPPED:
            direction = self.close              # from further away it may look askew, every time anew
        c, s = math.cos(direction), math.sin(direction)
        return (self.seen[-1].at, direction, float(np.median([c * edge.on[0] + s * edge.on[1] for edge in seen])),
                float(np.median([edge.height for edge in seen])))


class RoundTrack(EdgeTrack):
    """The same at a round table. into: the direction in which the robot goes to it."""

    def __init__(self):
        super().__init__()
        self.into = 0.0

    def add(self, at, where, edge):
        x, y, yaw = where
        c, s, ahead = math.cos(yaw), math.sin(yaw), edge.distance + edge.radius
        middle = x + ahead * c - edge.across * s, y + ahead * s + edge.across * c
        self.seen.append(SeenRound(at, middle, edge.radius, edge.height, yaw, edge.free, edge.top))
        self._forget()

    def circle(self):
        """(x and y of its middle, radius): the medians."""
        return tuple(float(np.median(values)) for values in zip(*((*table.middle, table.radius) for table in self._counted())))

    def value(self):
        # Its nearest point is known to millimetres, its middle and its radius only to centimetres, and both are wrong together.
        c, s, seen = math.cos(self.into), math.sin(self.into), self._counted()
        return (self.seen[-1].at, self.into, float(np.median([c * table.middle[0] + s * table.middle[1] - table.radius for table in seen])),
                float(np.median([table.height for table in seen])))


class TableApproach:
    """object_at: (x, y) of the object in the odometry frame. arm: 'rechts', 'links' or None (the object straight ahead).

    rule: the arm's, (height, m behind the edge) -> m from the shoulder to the edge, or None where it cannot grasp.
    puts_down: the arm holds the object, and object_at is where it shall stand. The rule is then rule_to_put_down(). However deep behind
    the edge that lies, the robot stands in front of it, and the arm decides whether a place nearby will do.
    again: the arm did not get this object from where the robot stood last. Set from outside; only at a round table there is another way.
    """

    again = False

    def __init__(self, object_at, arm="rechts", limits=None, rule=None, puts_down=False):
        self.limits, self.object_at, self.arm, self.rule, self.puts_down = limits or ApproachLimits(), object_at, arm, rule, puts_down
        self.too_far = math.inf if puts_down else self.limits.too_far           # m beyond the arm's reach
        self.stand = self.limits.stand          # m from the edge, chosen at the first stop
        self.side, self.more_out = {"rechts": -1, "links": 1, None: 0}[arm], 0.0       # more_out: so much further away from a door, m
        self.looked_beside = False              # has it looked for one from 0.72 m before the edge?
        self.came_again = False                 # to see more of what is beside its place
        self.faced = None                       # its direction at the last command while it turned square
        self.straight, self.round, self.no_edge = EdgeTrack(), RoundTrack(), ""
        self.is_round, self.kinds = False, deque(maxlen=KIND[0])        # kinds: does the edge look round, cloud for cloud
        self.sides, self.looked = None, 0       # directions in which it may still go to a round table, the best first; clouds seen of that
        self.short = 0.0                        # m that it has to go back first to get around the table to where the arm sees and reaches
        self.state, self.why, self.since = "looks for the edge", "", None
        self.cloud_at = self.updated_at = None      # when the last cloud was measured, and when it was asked last
        self.top_at = -math.inf                 # when it last saw the top of the table, not only its front
        self.best, self.best_at = None, None
        self.tries, self.away, self.at_table = 0, 0.0, False
        self.askew = None                       # rad that it stood askew when it began to leave
        self.unseen = False                     # gave up because there was no edge to work at
        self.out_of_reach = False               # gave up because the arm cannot reach the object from here
        self.reached, self.height = None, None      # m behind the edge, there it shall grasp by its rule; m, measured at the first stop
        self.unseen_at = -math.inf              # when it last saw no edge while it crept
        self.ahead = None                       # was there an edge right ahead, cloud for cloud; None: it knows this table
        self.looked_from = None                 # (x, y, yaw) where it did so last
        self.space = SpaceBeside()              # what it has seen beside its place on the way
        self.history = []                       # (time, state, why) for people and reports

    @classmethod
    def at_known_edge(cls, direction, distance, along, height=0.0, limits=None):
        """At a table that is known from before (edge()), only to leave it."""
        on = on_the_edge(direction, distance, along)
        approach = cls(on, None, limits)
        approach.track.seen.append(Seen(-math.inf, direction, on, height))
        return approach

    @classmethod
    def at_unknown_place(cls, where, limits=None):
        """Does it stand at a table? Nobody knows after a restart, or when somebody has driven it there by hand. Only to leave it."""
        approach = cls(where[:2], None, replace(limits or ApproachLimits(), lowest=0.0, highest=math.inf, highest_without_rule=math.inf))
        approach.state = "looks whether it stands at a table"
        approach._forget_what_was_ahead(where)
        return approach

    def _forget_what_was_ahead(self, where):
        x, y, yaw = self.looked_from = where
        self.object_at, self.ahead = (x + math.cos(yaw), y + math.sin(yaw)), []
        self.straight, self.round = EdgeTrack(), RoundTrack()
        self.kinds.clear()

    @property
    def track(self):
        return self.round if self.is_round else self.straight

    def edge(self):
        """(direction into the table, distance of its edge from the origin, its own place along the edge, height) in the odometry
        frame, None before the edge was seen."""
        if not self.track.seen:
            return None
        _, direction, distance, height = self.track.value()
        return direction, distance, self._along(direction), height

    def too_close_to_turn(self, where):
        """Does the robot stand at this table, facing it, so close that turning would touch it?"""
        if not self.track.seen:
            return False
        distance, beside, turned = self.errors(where)
        return 0 < distance < self.limits.away_least and abs(beside) < ALONG and abs(turned) < math.pi / 2

    @property
    def done(self):
        return self.state in ("stands at the table", "is away", "gave up")

    @property
    def shoulder(self):
        """m, there the object shall lie beside the robot's centre, positive: to the left."""
        return self.side * (SHOULDER + OUTWARD + self.more_out)

    def view(self, where):
        """(x, y, yaw) from where to look for the edge: straight at it, whatever the robot's own direction is.

        At first in the direction of the object, later square to the edge, always in front of the place where the robot will stand:
        an open door right beside the object is not in its way.
        """
        x, y, yaw = where
        if self.ahead is not None:
            return where                        # does it stand at a table as it stands there?
        if len(self.track.seen) < SURE:
            yaw = math.atan2(self.object_at[1] - y, self.object_at[0] - x)
            return x + self.shoulder * math.sin(yaw), y - self.shoulder * math.cos(yaw), yaw
        direction, (_, beside, turned) = self.track.value()[1], self.errors(where)
        beside -= AXLE * math.sin(turned)
        return x + beside * math.sin(direction), y - beside * math.cos(direction), direction

    def on_edge(self, at, where, edge, why=""):
        """An edge measured at this time and seen from here (x, y, yaw), or None and the reason. Called for every cloud."""
        self.cloud_at, self.looked = at, self.looked + 1
        if edge is not None and not math.isfinite(edge.distance + edge.angle + edge.radius):
            edge, why = None, "the edge has no place"
        if edge is not None and not edge.free:
            self.no_edge = IN_FRONT
            if self.state != "looks for the edge":
                self.kinds.append(True)
                edge, why = None, IN_FRONT
        if edge is not None and not edge.top and (self.state not in FAR_AWAY or at - self.top_at < WINDOW):
            edge, why = None, "no table top behind the edge"        # closer it must see the top, and then it counts more
        elif edge is not None and edge.top:
            self.top_at = at
        if self.ahead is not None and (edge or not why.startswith("waiting")):         # further away it can turn
            self.ahead.append(edge is not None and FRONT < edge.distance < self.limits.stop and edge.right < BESIDE and edge.left > -BESIDE)
        if edge is None:
            self.no_edge = why
        elif self.limits.lowest <= edge.height <= (self.limits.highest if self.rule else self.limits.highest_without_rule):
            (self.round if edge.radius else self.straight).add(at, where, edge)
            if edge.top or at - self.top_at > LOOK:         # the backs of chairs look like a straight front beside a round table
                self.kinds.append(edge.radius > 0)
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

    def _make_room(self):
        """Something stands beside the arm in front of the edge? Then the robot will stand further away from it. True: its line has moved."""
        if not self.side:
            return False
        before, self.more_out = self.more_out, 0.0
        direction, distance, along, _ = self.edge()
        place = *on_the_edge(direction, distance - self.limits.stand, along), direction
        (left, _), (right, _) = self.space.look(place, self.limits.stand, GLANCE).beside_it()
        outer, inner = (left, right) if self.side > 0 else (right, left)
        self.more_out = max(0.0, min(SHOULDER + (ROOM_TO_PUT_DOWN if self.puts_down else ROOM) - outer, FURTHER_OUT, inner - INWARD))
        if abs(self.more_out - before) < 0.02:
            self.more_out = before
        return self.more_out != before

    def leave(self, now):
        """Back until the robot can turn, the arm still in its pose for carrying at a table."""
        self.away, self.askew = self.limits.away, None
        self._go("goes back", now)

    def update(self, now, where):
        """Speeds (m/s, rad/s) to ask for at this moment."""
        if self.since is None:
            self._go(self.state, now)
        if not self._wait_for_the_l2(now):
            return self._give_up(now, "the L2 is missing")
        if self.state in FAR_AWAY and sum(kind != self.is_round for kind in self.kinds) >= KIND[1]:
            self._go("looks for the edge", now)                 # it has set off by a few clouds that were wrong
        step = {"looks whether it stands at a table": self._look_ahead, "looks for the edge": self._look,
                "turns to the table": self._face, "drives to the table": self._drive, "turns square": self._turn,
                "goes straight on": self._go_on, "checks the place": self._check, "creeps to the table": self._creep,
                "goes back": self._back, "goes back to try again": self._back}.get(self.state)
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
        self.state, self.why, self.since, self.best, self.best_at, self.sides = state, why, now, None, now, None
        if state != "goes back to try again":
            self.short = 0.0
        self.history.append((now, state, why))
        return 0.0, 0.0

    def _give_up(self, now, why, unseen=False, out_of_reach=False):
        self.unseen, self.out_of_reach = unseen, out_of_reach
        return self._go("gave up", now, why)

    def _choose_the_place(self):
        """Sets the distance from the edge as the arm wants it. Returns why it cannot reach the object from there, or ""."""
        if self.rule is None:
            return ""
        _, direction, distance, height = self.track.value()
        x, y = self.object_at
        depth = math.cos(direction) * x + math.sin(direction) * y - distance            # m behind the edge
        places = [(abs(depth - at / 100), at / 100, self.rule(height, at / 100)) for at in range(61)]
        places = [place for place in places if place[2] is not None]
        if not places:
            return f"the arm cannot work at {height:.2f} m"
        _, reached, self.stand = min(places)                                            # the nearest that it can reach
        self.reached = reached
        if self.arm and depth > reached + self.too_far:
            return f"the place lies {100 * depth:.0f} cm behind the edge, the arm reaches {100 * reached:.0f} cm there"
        if self.arm and depth < -self.limits.in_front:
            return f"the place lies {-100 * depth:.0f} cm in front of the edge"
        return ""

    def _waited(self, now, left):
        """s since the last progress. left: something that shrinks while the robot gets on."""
        if self.best is None or left < self.best - 0.01:
            self.best, self.best_at = left, now
        return now - self.best_at

    def _look_ahead(self, now, where):
        self.is_round, self.round.into = 2 * sum(self.kinds) > len(self.kinds), where[2]        # it leaves the way that it stands
        if sum(self.ahead) >= AT_LEAST and self.too_close_to_turn(where):
            self.leave(now)
            self.why = "a table that it did not know"
        elif len(self.ahead) >= LOOKS or now - self.since > LOOKED:
            self._go("is away", now, "stands at no table")
        return 0.0, 0.0

    def _look(self, now, where):
        rounds = sum(self.kinds)
        self.is_round, least = 2 * rounds > len(self.kinds), min(rounds, len(self.kinds) - rounds)
        clear = 3 * least <= len(self.kinds) or len(self.kinds) == KIND[0]
        if clear and len(self.track.seen) >= SURE and self.track.fresh(now):
            found = not self.is_round or self._found_a_side(where)
            if self.short:
                return self._again(now, self.errors(where)[0], "too close to go around the table", self.short)
            if found:
                self._make_room()
                return self._go("drives to the table", now, f"it is round, {200 * self.round.circle()[2]:.0f} cm wide" if self.is_round else "")
        if abs(self._aside(where)) > ASKEW:
            return self._go("turns to the table", now)
        return self._give_up(now, self.no_edge or "no edge", True) if now - self.since > LOOK else (0.0, 0.0)

    def _found_a_side(self, where):
        """Does it know a direction to go to the round table in which nothing stands in front of it? It looks in one after the other."""
        if not self.sides:
            self.sides, self.looked = self._sides(where), 0         # all of them again: whoever stood there may have gone
        self.round.into = self.sides[0]
        seen = [table.free for table in self.round.seen if abs(wrap(table.view - self.round.into)) < 1e-6]
        if len(seen) >= SURE and 2 * sum(seen) > len(seen):
            return True
        if self.looked > SURE + 1:                  # the first cloud may have been seen in the direction before
            self.sides.pop(0)
            self.looked = 0
        return False

    def _sides(self, where):
        """[rad, ...], the directions in which it may go to a round table, the best first.

        Best is the one in which it only has to turn and then goes straight on: whoever has sent it there has seen to it that there is
        room, and beside that place chairs may stand. If the object then lies too far behind the edge for the arm, or the arm would not
        see where its hand has to pass, it goes around the table, no further than needed, and as long as it still stands far enough from
        the edge to get there. Is it too close for that, short says how far it has to go back first. The other directions are for the case
        that something stands in front of the edge there.
        """
        x, y, yaw = where
        (cx, cy, radius), (ox, oy), height = self.round.circle(), self.object_at, self.round.value()[3]
        axle = x + AXLE * math.cos(yaw), y + AXLE * math.sin(yaw)

        def before(into):                       # m from its centre to the edge
            return math.cos(into) * (cx - x) + math.sin(into) * (cy - y) - radius

        def deep(into):                         # m that the object lies behind the edge
            return radius - math.cos(into) * (cx - ox) - math.sin(into) * (cy - oy)

        aside = self.shoulder / max(math.dist(axle, self.object_at), abs(self.shoulder), 1e-9)
        into = math.atan2(oy - axle[1], ox - axle[0]) - math.asin(aside)
        # Where nobody shall grasp, or the arm cannot at all, it goes straight on.
        most = reach(self.rule, height) if self.rule and self.arm else None
        deepest = math.inf if most is None else most + NEAR_ENOUGH if self.puts_down else most - REACHED
        far = math.inf if most is None else most + self.too_far
        middle, central = math.atan2(cy - oy, cx - ox), math.dist((cx, cy), self.object_at) < CENTRAL
        inward, outward = (TOWARDS_THE_MIDDLE,) * 2 if self.again else (INWARD_MOST, OUTWARD_MOST)

        def suits(into):                        # the arm
            return deep(into) <= deepest and (central or -inward <= self.side * wrap(middle - into) <= outward)

        ways, turn = [into], math.copysign(math.radians(1.0), wrap(middle - into))
        while not suits(ways[-1]) and deep(ways[-1] + turn) < deep(ways[-1]):
            ways.append(ways[-1] + turn)
        into, best = next((way for way in reversed(ways) if before(way) > ASIDE), into), ways[-1]
        if abs(best - into) > WORTH and not self.tries and math.cos(best - yaw) > 0.5 and deep(best) <= far:
            short = (ASIDE + SPARE - before(best)) / math.cos(best - yaw)       # the robot goes back in its own direction
            self.short = short if short <= FOR_ROOM else 0.0
        others = [into + sign * math.radians(off) for off in ASKANCE for sign in (-1, 1)]
        others = [side for side in others if deep(side) <= max(deepest, deep(into)) and before(side) > ASIDE]
        if ways[0] != into and deep(ways[0]) <= far:
            others.append(ways[0])              # there it only has to turn, and if the same order comes again, there it stood already
        others.sort(key=lambda side: (not suits(side), round(abs(side - into), 6)))                 # what suits the arm less comes last
        return [wrap(side) for side in (into, *others)]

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
        # It turns around its axle, ahead of the shoulders: so far away it stands once it is square.
        if distance + AXLE * (1 - math.cos(turned)) < limits.away_least - 0.02 and (abs(turned) >= HOLD or abs(beside) > limits.beside):
            return self._again(now, distance, "too close to turn here")     # on its way back it would turn here again
        left = max(0.0, distance - limits.straight)
        # Far away it aims at the middle. Where the straight part begins it does not turn aside for a few centimetres, unless a door
        # stands beside the arm.
        off_line = abs(beside) > limits.beside * (0.6 if left < 0.15 and not self.more_out else 0.2)
        if left <= 0.01 and not off_line:
            # From here on it stays on its line, and by now it has seen all of what will be beside it.
            if not self.looked_beside:
                self.looked_beside = True
                if self._make_room():
                    return 0.0, 0.0
            self.faced = None
            return self._go("turns square", now)
        # Turned like this it comes onto its line in the room that is left: at last along the edge, right on it square.
        room = min(CONVERGE, left / math.log(8 * abs(beside) / limits.beside)) if off_line and left < 0.5 else CONVERGE
        off = wrap(-math.copysign(math.atan2(abs(beside), room), beside) - turned)
        left = math.hypot(left, beside)
        if self._waited(now, left + 0.3 * abs(off)) > limits.patience:
            fresh = self.track.fresh(now)
            return self._give_up(now, "something is in the way" if fresh else self.no_edge, not fresh)
        if now - self.track.seen[-1].at > (UNSEEN if abs(turned) < math.radians(45) else UNSEEN_ASIDE):
            return 0.0, 0.0
        turning = max(-limits.turning, min(limits.turning, 1.5 * off))
        if abs(off) > math.radians(30):
            return 0.0, turning                                     # first turns on the spot
        return self._speed(left) * math.cos(off), turning

    def _speed(self, left):
        """So fast that it stops there, m/s."""
        return max(0.03, min(self.limits.speed, math.sqrt(2 * BRAKE * left + (BRAKE * LAG) ** 2) - BRAKE * LAG))

    def _go_on(self, now, where):
        """Square, and straight ahead to the first stop."""
        distance, _, turned = self.errors(where)
        left, fresh = distance - self.limits.stop, self.track.fresh(now)
        if left <= 0.01:
            self.track.close = None                                 # it is close now
            return self._go("checks the place", now)
        if self._waited(now, left) > self.limits.patience:
            return self._give_up(now, "something is in the way" if fresh else self.no_edge, not fresh)
        return (self._speed(left), _hold(turned)) if fresh else (0.0, 0.0)

    def _check(self, now, where):
        """Stands and measures anew before the next step."""
        new = sum(edge.at > self.since + 0.5 for edge in self.track.seen)
        # What it carries may hide the edge just here. It has seen it from half a metre, and the wheels know the last 12 cm.
        by_the_wheels = self.at_table and now - self.since > HELD and self.no_edge != IN_FRONT
        if new < SURE and not by_the_wheels:
            return self._give_up(now, self.no_edge or "no edge", True) if now - self.since > LOOK else (0.0, 0.0)
        limits, (distance, beside, turned) = self.limits, self.errors(where)
        beside -= AXLE * math.sin(turned)                           # that of the J1 axes
        square = abs(turned) <= math.radians(limits.turned_deg)
        if self.at_table:
            if square and self._may_stand(distance):
                if self.side and not self.came_again and self.tries + 1 < limits.tries and not self.space.is_enough(where, distance):
                    self.came_again = True                          # from further away it sees more
                    return self._again(now, distance, "has seen too little of what is beside it")
                self.stand = distance if distance > self.stand + limits.further else self.stand
                return self._go("stands at the table", now, f"{100 * distance:.1f} cm, {math.degrees(turned):.1f} deg, "
                                                             f"{100 * self.track.value()[3]:.0f} cm high")
            return self._again(now, distance, "not square to the edge" if not square else f"stands {distance:.2f} m from it")
        self.height = self.track.value()[3]
        if why := self._choose_the_place():
            return self._give_up(now, why, out_of_reach=True)
        if abs(beside) > limits.beside:
            return self._again(now, distance, f"{100 * beside:.0f} cm beside the line")
        if not square:
            return self._again(now, distance, "not square to the edge")
        return self._go("creeps to the table", now, f"shall stand {100 * self.stand:.0f} cm from it")

    def _may_stand(self, distance):
        """Is it near enough to the edge? Also a little too far away if the arm reaches the object from there as well: a shoe on the
        floor or the handle of a closed door beside the board may hold it there."""
        limits, away = self.limits, distance - self.stand
        return -limits.closer <= away <= limits.further or (
            away > 0 and self.reached is not None and self.rule(self.track.value()[3], self.reached, distance) is not None)

    def _turn(self, now, where):
        # It has to stand still, too. In the whole software 0.3 s pass before the wheels follow: it set off while it still turned at
        # 14 degrees per second, was 5 degrees askew then, and came back to square only 0.60 m before the edge (2026-12-27).
        *_, turned = self.errors(where)
        rests, self.faced = self.faced is not None and abs(wrap(where[2] - self.faced)) < RESTS, where[2]
        if abs(turned) < math.radians(0.7) and rests:
            return self._go("goes straight on", now)
        if self._waited(now, abs(turned)) > self.limits.patience:
            return self._give_up(now, "cannot turn")
        return 0.0, -math.copysign(max(0.04, min(self.limits.turning, abs(turned))), turned)

    def _creep(self, now, where):
        limits, (distance, _, turned) = self.limits, self.errors(where)
        left, waited = distance - self.stand, self._waited(now, distance)
        if not self.track.fresh(now):
            self.unseen_at = now                                    # perhaps somebody stands in between, and goes again
        if min(waited, now - self.unseen_at) > HELD and left > limits.further and self._may_stand(distance):
            self.stand, left = distance, 0.0
        if left <= OVERRUN or (waited > HELD and left <= limits.further):
            self.at_table = True
            return self._go("checks the place", now)
        if waited > limits.patience:
            return self._give_up(now, "something is in the way")
        if not self.track.fresh(now) and left > CLOSE_ENOUGH:
            return 0.0, 0.0
        return limits.creep, _hold(turned)

    def _again(self, now, distance, why, back=AGAIN):
        self.tries += 1
        if self.tries >= self.limits.tries:
            return self._give_up(now, why)
        self.away, self.at_table, self.track.close = distance + back, False, self.track.value()[1]
        self.looked_beside, self.height = False, None
        return self._go("goes back to try again", now, why)

    def _back(self, now, where):
        """The latch lets it go back only the way it came, and only while the rear is free."""
        (distance, _, turned), trying = self.errors(where), self.state == "goes back to try again"
        waited = self._waited(now, -distance)
        if distance >= self.away - OVERRUN:
            return self._go("looks for the edge" if trying else "is away", now)
        self.askew = turned if self.askew is None else self.askew
        if not trying and distance > self.limits.away_least and abs(wrap(turned - self.askew)) > math.radians(self.limits.turned_deg):
            return self._go("is away", now, "its way turns here")       # what the arm holds may still be over the edge
        if waited > HELD and (self.short or distance > (ASIDE if trying else self.limits.away_least)):
            # Its known way ends here. Trying again it now goes sideways along the edge, and if it only wanted more room, it does without.
            return self._go("looks for the edge" if trying else "is away", now)
        if self.ahead is not None and waited > HELD:
            # It has not driven to this table, and perhaps it is none. All this is better than to stand there for good.
            if distance > TURNS:
                return self._go("is away", now, "can go back no further, but turn with hanging arms")
            if math.dist(where[:2], self.looked_from[:2]) > MOVED_ON[0] or abs(wrap(where[2] - self.looked_from[2])) > MOVED_ON[1]:
                # Where it had turned on the spot before, its way back leads along the edge or even past it, never away from it.
                self._forget_what_was_ahead(where)
                return self._go("looks whether it stands at a table", now)
            if waited > SUSPECTED:
                return self._go("is away", now, "can go back no further from what may be a table")
        if waited > self.limits.patience:
            return self._give_up(now, "the way back is blocked")
        return -self.limits.back, 0.0
