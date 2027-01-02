"""The last metre to the charging station and the first one away from it. Pure Python; no ROS.

The robot comes forwards and looks at the place, turns round on the spot, and goes back the last 30 cm to the contacts (owner, 2027-01-02).
So its hands are free of the wall, it sees the room while it charges, and it leaves forwards.

Both classes are asked every 50 ms with what is known at that moment and answer with the speeds they want. Whether the robot may move is
decided behind them: smoother, governor, stop latch and motion gate.
"""

import math
from collections import deque
from dataclasses import dataclass
from typing import NamedTuple, Optional

from .station import AXLE, BACK, TAIL, ahead, seen_from, then, turn

NOT_VALID, NO_STATION, NOT_ARRIVED, NO_SUPPLY = 902, 904, 905, 906      # as in nav2_msgs/action/DockRobot, 906 with a meaning of its own
NOT_FREE, NO_WAY_OUT, WHEELS_STAND = 908, 909, 910                      # its own, contracts/hardware/charging-station.md
STAND = (0.0, 0.0)
TURNS = ("turns round", "turns to the middle", "looks behind itself", "waits until the place is free", "goes away to try again")      # it may not see the station


@dataclass
class DockingLimits:
    straight_m: float = 0.30            # where it turns round: so far it then goes back, 25 to 35 cm are allowed (owner, 2027-01-02)
    off_m: float = 0.05                 # so much more or less will do
    speed: float = 0.10                 # m/s, forwards
    back_speed: float = 0.05            # m/s, backwards never faster: behind it only the small LiDAR sees, and only 16 cm above the floor
    back_turning: float = 0.10          # rad/s, and up to this turning, and
    last_m: float = 0.03                # in the last centimetres
    last_speed: float = 0.02            # so slow
    looked_s: float = 40.0              # so long ago it may have looked at the place from in front, with the L2, when it goes back
    turning: float = 0.25               # rad/s
    bend_m: float = 0.14                # m of way in which an error shrinks to a third
    sure: int = 5                       # measurements that agree, before it moves
    agree_m: float = 0.02
    agree_deg: float = 2.0
    look_s: float = 10.0                # so long it looks for the station
    blind_s: float = 0.5                # without a measurement it stands, except in the last 5 cm
    patience_s: float = 60.0            # so long it waits for whoever stands in the way, for the scan, for the position
    aside_m: float = 0.025              # with more error than this, 10 cm in front, it goes back and tries again
    askew_deg: float = 4.0
    tries: int = 3
    wrong_m: float = 0.016              # the distance that the LiDAR tells may be wrong by so much until it has docked once (15 mm, data sheet)
    touch_m: float = 0.014              # so far before the contact plane the last of the spring contacts touches
    step_m: float = 0.004               # until it has docked once it feels its way in such steps
    more_m: float = 0.006               # further than the contact plane, if the station does not answer
    surely_m: float = 0.008             # so far before the contact plane all contacts are pressed: no need to push any further
    answer_s: float = 2.0               # after contact the station supplies it within 1.5 s
    lag_s: float = 0.35                 # from a command here until the wheels do it: smoother, motion gate, drive (simulated, 2027-01-02)
    lost_m: float = 0.006               # so far behind what it was told, in the last centimetres, it has run against something
    away_m: float = 0.60                # so far out before somebody else steers it
    off_s: float = 5.0                  # so long the converter on the robot may take to empty its capacitors after STOP
    stop_before_m: float = 0.05         # 0: to the contacts. Until the protection knows the station it stops in front of it


class Now(NamedTuple):
    """What is known at this moment."""
    time: float                         # s, a clock that never jumps
    base: Optional[tuple]               # the robot in odom, None: not known
    supplied: bool = False              # the charge module says that the station feeds the robot
    held: str = ""                      # why the motion gate lets nothing through, "" if it does
    in_the_way: bool = False            # the protection says that something is, on the way it wants to go
    free: Optional[bool] = None         # the L2 has just looked at the place in front of the station: nothing there. None: it has not


class Result(NamedTuple):
    success: bool
    code: int
    text: str


class _Progress:
    """Does the robot move when it is told to?"""

    def __init__(self, least_m=0.004, least_rad=0.02):
        self.least, self.turned, self.since, self.at = least_m, least_rad, None, None

    def stuck_for(self, now, command):
        if now.base is None or command == STAND:
            self.since = None
            return 0.0
        if self.since is None or math.hypot(now.base[0] - self.at[0], now.base[1] - self.at[1]) > self.least or abs(turn(now.base[2] - self.at[2])) > self.turned:
            self.since, self.at = now.time, now.base
        return now.time - self.since


class Place:
    """Where the station stands in odom: the mean of what was measured lately, for the station does not move."""

    def __init__(self, limits):
        self.limits, self.seen, self.pose, self.at = limits, deque(maxlen=12), None, -math.inf

    def measured(self, pose, time):
        self.seen.append((pose, time))
        self.at = time
        recent = [p for p, t in self.seen if time - t < 1.5]
        first = recent[-1]
        self.pose = (sum(p[0] for p in recent) / len(recent), sum(p[1] for p in recent) / len(recent),
                     turn(first[2] + sum(turn(p[2] - first[2]) for p in recent) / len(recent)))

    def sure(self, time):
        recent = [p for p, t in self.seen if time - t < 1.5]
        if len(recent) < self.limits.sure:
            return False
        return all(math.hypot(p[0] - self.pose[0], p[1] - self.pose[1]) < self.limits.agree_m and
                   abs(turn(p[2] - self.pose[2])) < math.radians(self.limits.agree_deg) for p in recent)


class Approach:
    """From about 1 m in front of the station, with its face to it, to the contacts, with its back to them."""

    def __init__(self, limits, nearer_m=None):
        """nearer_m: by how much the LiDAR measures the station too near, known since the last docking; None: not known yet."""
        self.limits, self.place, self.progress = limits, Place(limits), _Progress()
        self.known = nearer_m is not None
        self.nearer = nearer_m or 0.0
        self.doing, self.result, self.tried, self.began, self.since = "looks for the station", None, 1, None, None
        self.aim, self.touched, self.waits, self.pressed = None, None, None, False
        self.stop = False                                           # wanted from the charge module as long as this is true
        self.told, self.told_at, self.way = 0.0, None, deque()      # m/s, since when, and what it has not done of it yet: (time, m)
        self.coming, self.done_m, self.from_base = 0.0, 0.0, None
        self.before, self.stuck_at = None, None                     # where the last little step began, and since when none moves it
        self.looked_at, self.occupied = None, False                 # when the L2 saw the place free, and whether something lies there
        self.spot, self.side = None, 0.0                            # where it turns round, and to which side

    # What the node tells
    def measured(self, pose, time):
        self.place.measured(pose, time)

    def distance(self, base):
        """From the contacts of the robot, at its back, to those of the station, along the way of the robot, as the LiDAR says."""
        return seen_from(self.place.pose, ahead(base, BACK))[0]

    def learned(self):
        """After docking: by how much the LiDAR has the station too near. None: nothing new.

        Only the first time it has felt where the contacts are, and what counts is where they touched, not where it stands in the end: it may
        not have got any further. Later it drives by what it knows. Taken over from the place where it then stands, it pressed them 2 mm
        harder at every visit, until it ran against the stop (calculated, 2027-01-02)."""
        return None if self.known or self.touched is None or self.aim is None else -self.aim

    # Steps
    def _to(self, doing, time):
        if doing != self.doing:
            self.doing, self.since, self.done_m, self.from_base = doing, time, 0.0, None

    def _end(self, success, code, text):
        self.result, self.stop = Result(success, code, text), False
        return STAND

    def _book(self, time):
        """coming: so far it rolls on if it is told to stand now. done_m: so far it should have got since it began what it is doing."""
        if self.told_at is not None:
            self.way.append((time, self.told * (time - self.told_at)))
        while self.way and self.way[0][0] <= time - self.limits.lag_s:
            self.done_m += self.way.popleft()[1]
        self.coming = sum(m for _, m in self.way)

    def _against_something(self, base):
        """Told to go back slowly, and the wheels do not turn."""
        self.from_base = self.from_base or base
        return self.done_m - math.hypot(base[0] - self.from_base[0], base[1] - self.from_base[1]) > self.limits.lost_m

    def _turn_to(self, angle, base):
        left = turn(angle - base[2])
        return 0.0 if abs(left) < math.radians(1.0) else math.copysign(min(self.limits.turning, max(0.06, 1.5 * abs(left))), left)

    def step(self, now):
        self._book(now.time)
        command = self._decide(now)
        self.told, self.told_at = abs(command[0]), now.time         # it never changes its direction without turning in between
        return command

    def _decide(self, now):
        limits = self.limits
        if self.result:
            return STAND
        if self.began is None:
            self.began = self.since = now.time
        if now.supplied and self.doing != "lets the station switch off":
            return self._at_the_contacts(now)
        if now.base is None:
            return self._wait(now, "waits for its position", "the wheels and the position stay away")
        if self.doing == "looks for the station":
            if self.place.sure(now.time):
                self._to("turns to the middle", now.time)
            elif now.time - self.since > limits.look_s:
                return self._end(False, NO_STATION, "no station to be seen from here")
            return STAND
        self._looks_at_the_place(now)
        left = self.distance(now.base)
        # While it turns round, the struts of the base hide the station from the LiDAR now and then. It turns by its wheels meanwhile
        if self.touched is None and now.time - self.place.at > limits.blind_s and left > 0.05 and self.doing not in TURNS:
            return self._wait(now, self.doing, "it does not see the station any more", standing=True)
        command = self._drive(now, left)
        if command != STAND and self.touched is None and self.doing != "feels for the contacts":
            if self.progress.stuck_for(now, command) > limits.patience_s:
                return self._end(False, NOT_ARRIVED, "something stays in the way" + (f" ({now.held})" if now.held else ""))
        elif command == STAND:
            self.progress.stuck_for(now, STAND)
        self.waits = None if self.doing != "waits until the place is free" else self.waits
        return command

    def _looks_at_the_place(self, now):
        """Only with its face to the station the L2 sees what lies in front of it. Lower than 16 cm nothing else sees it, and behind it nobody."""
        facing = abs(turn(now.base[2] - self.place.pose[2] - math.pi)) < math.radians(40.0)
        if facing and now.free is not None:
            self.occupied = not now.free
            self.looked_at = now.time if now.free else self.looked_at

    def _at_the_contacts(self, now):
        """The station supplies it: these are the contacts, wherever it thought it was.

        It may have stopped right where they touch, 14 mm before they are pressed as they should be. Half a second after the charge current
        begins the PMU locks the wheels (charge_detect_ms). So the station first switches off once more, before it charges at all."""
        self.touched = self.touched or now.time
        if self.pressed or now.base is None or self.doing not in ("goes back to the contacts", "waits for the station", "feels for the contacts", "presses the contacts"):
            return self._end(True, 0, "the station supplies the robot")         # the last of them: it has stood there from the beginning
        left = self.distance(now.base)
        self.aim = -self.nearer if self.known else left - self.limits.touch_m + self.limits.step_m / 2
        if left - self.coming <= self.aim + 0.005:
            return self._end(True, 0, "the station supplies the robot")
        self.stop = True
        self._to("lets the station switch off", now.time)
        return STAND

    def _wait(self, now, doing, why, standing=False):
        self.waits = self.waits or now.time
        if now.time - self.waits > self.limits.patience_s:
            return self._end(False, NOT_ARRIVED, why)
        return STAND

    def _turning_place(self):
        """Where the axle stands when the robot turns round: in front of the middle, so that its back is straight_m from the contacts then."""
        return ahead(self.place.pose, self.limits.straight_m + TAIL)

    def _drive(self, now, left):
        limits, station = self.limits, self.place.pose
        axle = ahead(now.base, AXLE)
        own = seen_from(station, axle)                              # the axle in the frame of the station, 0 degrees: its back to the station
        way = own[0] - TAIL                                         # so far it would have to go back from here
        if self.doing == "turns to the middle":
            self.spot = self._turning_place()
            dx, dy = self.spot[0] - axle[0], self.spot[1] - axle[1]
            if math.hypot(dx, dy) < 0.04 or abs(own[1]) < 0.03 and abs(way - limits.straight_m) < limits.off_m:
                self._to("waits until the place is free", now.time)         # it stands in front of the middle already
            elif way < limits.straight_m + 0.02:
                self._to("goes away for more room", now.time)
            else:
                w = self._turn_to(math.atan2(dy, dx), now.base)
                if w:
                    return 0.0, w
                self._to("drives in front of the middle", now.time)
        if self.doing == "drives in front of the middle":
            dx, dy = self.spot[0] - axle[0], self.spot[1] - axle[1]
            heading = now.base[2]
            still = dx * math.cos(heading) + dy * math.sin(heading) - self.coming
            if still < 0.005:
                self._to("waits until the place is free", now.time)
            else:
                off = turn(math.atan2(dy, dx) - heading) if still > 0.04 else 0.0
                return min(limits.speed, max(0.03, still)), max(-limits.turning, min(limits.turning, 2.0 * off))
        if self.doing == "waits until the place is free":
            if self.occupied:
                return self._wait(now, self.doing, "something lies in front of the station")
            self._to("turns round", now.time)
            self.side = math.copysign(limits.turning, turn(station[2] - now.base[2]))
        if self.doing == "turns round":
            if abs(turn(station[2] - now.base[2])) > math.pi / 2:   # half a turn is as far to the left as to the right: once to one side, and it stays with it
                return 0.0, self.side
            w = self._turn_to(station[2], now.base)
            if w:
                return 0.0, w
            self._to("looks behind itself", now.time)
        if self.doing == "looks behind itself":                     # through the gap between base and bell, before it moves that way
            if now.time - self.since > 0.6 and self.place.at > self.since and self.place.sure(now.time):
                self._to("goes back to the contacts", now.time)
            elif now.time - self.since > limits.look_s:
                return self._end(False, NO_STATION, "it does not see the station behind itself")
            return STAND
        if self.doing in ("goes away for more room", "goes away to try again"):
            if way > limits.straight_m + 0.12:
                self._to("turns to the middle", now.time)
                return STAND
            away = abs(turn(own[2])) < math.pi / 2                  # with its back to the station it goes ahead, with its face to it back
            askew = turn(own[2] - (0.0 if away else math.pi))
            return limits.back_speed if away else -limits.back_speed, max(-0.1, min(0.1, -1.0 * askew))
        if self.doing == "goes back to the contacts":
            real = left + (self.nearer if self.known else 0.0)
            aside, askew = seen_from(station, ahead(now.base, BACK))[1], turn(own[2])
            late = self.looked_at is not None and now.time - self.looked_at > limits.looked_s and real > 0.10
            if late or 0.05 < real < 0.10 and (abs(aside) > limits.aside_m or abs(askew) > math.radians(limits.askew_deg)):
                if self.tried >= limits.tries:
                    return self._end(False, NOT_ARRIVED, "it waited too long to go back blindly" if late else "it does not get straight in front of the contacts")
                self.tried += 1
                self._to("goes away to try again", now.time)
                return STAND
            real -= self.coming                                     # where it stands if it is told to stand now
            if 0.0 < limits.stop_before_m and real <= limits.stop_before_m:
                return self._end(True, 0, f"stands {100 * real:.0f} cm in front of the contacts, as told (stop_before_m)")
            if real <= (0.0 if self.known else limits.touch_m + limits.wrong_m):
                self._to("waits for the station", now.time)
                return STAND
            v = limits.back_speed if real > limits.last_m + (0.0 if self.known else limits.wrong_m) else limits.last_speed
            return -v, self._straight(own[1], askew, v, limits.back_turning)
        if self.doing == "waits for the station":
            if now.time - self.since > limits.answer_s:
                return self._one_step_further(now, left)
            return STAND
        if self.doing == "feels for the contacts":
            if left - self.coming > self.aim:
                return -limits.last_speed, 0.0
            self._to("waits for the station", now.time)
        if self.doing == "lets the station switch off":
            if not now.supplied:
                self._to("presses the contacts", now.time)
            elif now.time - self.since > limits.off_s:              # it does not let go: then the robot stays as it stands
                return self._end(True, 0, "the station supplies the robot, but does not switch off when told to")
            return STAND
        if self.doing == "presses the contacts":
            if left - self.coming > self.aim and not self._against_something(now.base):
                return -limits.last_speed, 0.0
            self.pressed, self.stop = True, False                   # from now on it may supply and charge
            self._to("waits for the station", now.time)
        return STAND

    def _one_step_further(self, now, left):
        """Nothing has answered yet. left: from here to the contacts, as the LiDAR says; the robot stands."""
        limits, real = self.limits, left + (self.nearer if self.known else 0.0)
        if self.before is not None and self.before - left < 0.3 * limits.step_m:            # the last step did not move it
            self.stuck_at = self.stuck_at or now.time
            guarded = now.held or now.in_the_way
            if real <= limits.step_m and not guarded:
                return self._end(False, NO_SUPPLY, "it stands at the contacts and gets no further, but the station does not supply it")
            if not guarded:
                return self._end(False, NOT_ARRIVED, "it gets no further: something is between it and the contacts")
            if now.time - self.stuck_at > limits.patience_s:
                return self._end(False, NOT_ARRIVED, f"the protection holds it in front of the contacts {now.held}".strip())
        elif real <= (-limits.more_m if self.known else limits.surely_m - limits.wrong_m):
            return self._end(False, NO_SUPPLY, "it stands at the contacts, but the station does not supply it: no mains, a fault, or dirty contacts")
        else:
            self.stuck_at = None
        self.before, self.aim = left, left - limits.step_m
        self._to("feels for the contacts", now.time)
        return STAND

    def _straight(self, aside, askew, v, most):
        """Onto the line in front of the station and along it, backwards at v. aside: y of the axle in the frame of the station."""
        bend = self.limits.bend_m
        w = v * (-2.0 / bend * askew + aside / bend ** 2)
        return max(-most, min(most, w))


class Leave:
    """Ends the charging and drives straight out into the room."""

    def __init__(self, limits, docked):
        self.limits, self.docked, self.progress = limits, docked, _Progress()
        self.doing, self.result, self.since, self.start, self.waits = "switches the station off", None, None, None, None
        self.stop = docked                                          # wanted from the charge module as long as this is true
        if not docked:
            self.result = Result(True, 0, "it is not docked")

    def _to(self, doing, time):
        self.doing, self.since = doing, time

    def _end(self, success, code, text):
        self.result, self.stop = Result(success, code, text), self.stop and not success
        return STAND

    def step(self, now):
        limits = self.limits
        if self.result:
            return STAND
        if self.since is None:
            self.since = now.time
        if self.doing == "switches the station off":
            if not now.supplied:
                self._to("waits for the wheels", now.time)
            elif now.time - self.since > limits.off_s:
                return self._end(False, NOT_ARRIVED, "the station does not switch off, or the charge module is not heard")
            return STAND
        if self.doing == "waits for the wheels":
            if not now.held:
                self._to("drives out", now.time)
            elif now.time - self.since > 30.0:
                return self._end(False, NOT_FREE, f"the wheels are not given free: {now.held}")
            return STAND
        if now.base is None:
            self.waits = self.waits or now.time
            return self._end(False, NOT_ARRIVED, "the wheels are not heard") if now.time - self.waits > 10.0 else STAND
        self.waits = None
        self.start = self.start or now.base
        own = seen_from(self.start, now.base)
        if own[0] >= limits.away_m:
            return self._end(True, 0, "it stands free in the room")
        # The first centimetres slowly: so long the contacts still touch
        command = (limits.back_speed if own[0] < 0.05 else limits.speed, max(-0.1, min(0.1, -1.0 * own[2] - 2.0 * own[1])))
        stuck = self.progress.stuck_for(now, command)
        if stuck > (limits.patience_s if now.in_the_way or now.held else 5.0):
            return self._end(False, NO_WAY_OUT if now.in_the_way or now.held else WHEELS_STAND,
                             f"something stays in front of it {now.held}".strip() if now.in_the_way or now.held else "the wheels do not turn as told")
        return command
