"""Keeps the robot stopped after a protection stop and lets it help itself. No ROS here.

Nav2's collision monitor lets the robot continue the moment the zone is clear. This latch sits
behind the monitor until HomeMy has its movement gate. It passes commands on or replaces them by zero.

After a stop or a fault the robot releases itself once all inputs are healthy and the monitor has let
its command through for some seconds without a break. Only after the start a person has to release it
(docs/decisions/2026-12-22-self-healing.md).

It moves the robot by itself in one case only: something may be hidden because it is too close. Then,
while somebody asks for motion, it goes back a few centimetres on the way it has just come, to look again.

Back means: on the way it came. While the scanner of the base sees the rear, that way stays open for longer
and without a time limit, and the robot waits if something is behind it.

It knows that way from its own commands and drives them backwards. A command counts only if the wheels turn: the
motion gate behind this program may be shut. If somebody drives the robot by hand, which does not pass this program,
the wheels tell the way: where it has just been there is room, whoever drove it there. Wheels that spin make the way
wrong all the same: at the edge of a carpet that turned the robot by 31 degrees, against an open door (simulation,
2026-12-23). While door_path has measured the way with the LiDAR and steers along it, the command steers, 30 cm at most
(owner, 2026-12-23).
"""

import math
from collections import deque
from dataclasses import dataclass

from .obstacles import back_free
from .zones import (BRAKING, DRIVE, MIN_POINTS, TURN_BRAKING, body_ahead, stopping_angle, stopping_distance, with_room,
                    zones)

STILL = 1e-3                    # m/s or rad/s

# The filter hides everything within 5 cm of an arm and 3 cm of the body. What came closer than this is
# about to vanish: a clear way afterwards proves nothing until the robot has looked from further away.
ARM_MARGIN = 0.03               # m; keeps the stop in front of an arm outside of that range
ARM_CLOSE, ARM_CLOSE_ANGLE = 0.04, math.radians(2)          # free way of the arms, m and rad
BODY_CLOSE = 0.045              # m
SPARE_ANGLE = math.radians(1)   # so much less than a turn needs to stop must be free, half a centimetre at an arm: the governor stops it gently
                                # 2 degrees before that, and one uneasy cloud need not stop it hard

WAY_BACK, WAY_BACK_ANGLE = 0.60, math.radians(200)          # how much of its way the robot remembers
UNSEEN_BACK, UNSEEN_BACK_ANGLE = 0.30, math.radians(60)     # how much of that it goes while nobody sees the rear
UNSEEN_BACK_AGE = 60.0          # s; afterwards somebody may stand behind it
TURN_FREE = math.radians(2)     # so much room a turn on its way back needs
SMALL_TURN = math.radians(4)    # but not one that is smaller within TURNS_WITHIN
ARM_OUT = 0.34                  # m from the axle to the outer edge of a hanging arm
# So much further away something may seem to be than it should, and still be there. The angle is that large because the free angle jumps where
# something passes an arm with hardly more room than 4 cm: from 1 to 16 degrees while the robot turned away by 5 (virtual drive, 2026-12-30).
STILL_THERE, STILL_THERE_ANGLE = 0.05, math.radians(20)
TURNS_WITHIN = 0.05             # m of the way back over which a turn has to be that large before it needs room
STEERED_BACK = 0.30             # m along a way that door_path has measured, in a door or at the edge of a carpet
STEERED = 0.5                   # s so long the word holds that the way back is measured
ASKEW = math.radians(3)         # so much further it may have turned on the way back than on the way here; more, and its own way leads elsewhere
SLIGHT = math.radians(4) / 0.10     # rad per m; so much it may steer there right beside something that only the L2 sees: straight back
                                # the arms leave it behind, and on the way past it they swing out by 1 cm
WHEELS_FRESH = 0.2              # s; without a present odometry every command counts
WHEELS_STAND, WHEELS_STAND_TURN = 0.005, 0.02               # m/s and rad/s
FOLLOWS = 0.3                   # s until the wheels turn after a command (assumed 0.1 s), and a little more
PUSHED, PUSHED_ANGLE = 0.03, math.radians(5)                # so far it rolls without a command from here before that counts
BACK_SPEED, BACK_TURN = 0.05, 0.2                           # m/s and rad/s
LOOK_AGAIN, LOOK_AGAIN_ANGLE = 0.12, math.radians(15)       # how far it goes back
LOOK_AGAIN_LEAST = 0.3          # share of that which is still worth something
FORGET, FORGET_ANGLE = 0.25, math.radians(25)               # after that much motion it is somewhere else
LONGEST_WAIT = 30.0             # s; the wait doubles each time a release did not help
ASKED = 0.18                    # s a request counts as present: commands at 20 Hz may be late, but less than hold_time
SETTLED = 10.0                  # s of driving after which a release counts as a success, or this much of a way:
PROGRESS, PROGRESS_ANGLE = 0.10, math.radians(10)
PAUSE = 1.0                     # s without a command to move, after which the waiting for a clear way begins anew


CLOSEST = zones()[0]
WITH_ROOM = with_room(CLOSEST)


def in_the_way(points):
    """Is something in the closest zone, and is something in it or a little further ahead?"""
    return tuple(bool(zone.holds(points[:, 0], points[:, 1]).sum() >= MIN_POINTS) for zone in (CLOSEST, WITH_ROOM))


def close_by(points):
    """Is something ahead or beside the body so close that the filter is about to hide it?"""
    return body_ahead(points) < BODY_CLOSE


def _directions(linear, turning):
    found = {"ahead"} if linear > STILL else {"back"} if linear < -STILL else set()
    return found | ({"left"} if turning > STILL else {"right"} if turning < -STILL else set())


@dataclass
class LatchLimits:
    command_timeout: float = 0.3        # s without a command from the monitor
    hold_time: float = 0.2              # s of a held command before the latch closes
    obstacle_timeout: float = 0.5       # s, age of the obstacle cloud
    quiet_time: float = 0.5             # s without a request to move before a person's release
    self_release_after: float = 2.5     # s of healthy inputs and a clear way; 0: only a person, no self-help
    allow_reverse: bool = False         # anywhere behind, while the rear is seen; else only the way it came
    step_back: float = 0.0              # m; so far straight back to look again without a known way, if the rear is seen
    steered_back: float = STEERED_BACK  # m; so far back along a way that door_path has measured. The owner allows 0.30; more only for trials
                                        # in the simulation, and only while the rear is seen
    straight_back: float = 0.0          # m; so far straight back from a table right ahead without a known way, if the rear is seen

    def __post_init__(self):
        if not 0.0 <= self.steered_back <= 1.5:
            raise ValueError("steered_back must be between 0 and 1.5 m")


class Latch:
    """Closed at the start. Times are seconds of one monotonic clock."""

    def __init__(self, limits=None):
        self.limits = limits or LatchLimits()
        self.closed, self.reason = True, "start"
        self.needs_person = True
        self.fault = ""                             # what is missing right now
        self.clear_since = self.clear_for = None    # since when and for which kind of command, without the pauses
        self.clear_at = 0.0                         # when a command passed the monitor last
        self.command, self.commanded_at = (0.0, 0.0), None
        self.request, self.requested_at = (0.0, 0.0), None          # last request to move
        self.held_since = None
        self.obstacles_at, self.blocked, self.close_by = None, False, False
        self.little_room, self.needs_room = False, False        # ahead; needed after a stop for something ahead
        self.arms_at, self.arms_free, self.turns_seen = None, (0.0, 0.0, 0.0), (0.0, 0.0)
        self.may_vanish = None                      # free way of arms and body from what only the L2 sees; None: it is like all
        self.back = math.nan                        # m free behind the base, NaN: nobody sees it
        self.points = None                          # (n, 3) what is near; None: nobody tells
        self.way, self.last_output = deque(), None  # (linear, turning, seconds) the robot has just driven
        self.way_at = None
        self.backed = 0.0, 0.0                      # m and rad it has gone back since it last came forward
        self.behind = False                         # something is in its way back
        self.stepping = False                       # goes back without a known way
        self.came, self.steered_at = 0.0, None      # m it has just come, limits.steered_back at most; last word that this way is measured
        self.askew = 0.0, 0.0                       # rad it has turned further on measured ways back than on the way here, and m driven then
        self.wheels_at, self.rolled_at = None, -math.inf            # last odometry, and the last in which the wheels turned
        self.told_since, self.rolls_until = None, -math.inf         # since when it tells the drive to move, without a break
        self.under_way = 0.0                        # s of commands that the drive has not followed yet, DRIVE at most
        self.pushed = 0.0, 0.0                      # m and rad that it has moved without being told
        self.stands_at = 0.0                        # when the drive will have come to rest
        self.table_at = -math.inf                   # last word that a table stands right ahead
        self.hidden, self.gone_back = False, 0.0    # something may be hidden; share of the way back done
        self.no_way_back = False                    # therefore it needs a person: it could not go back to look again
        self.led = 0.0, 0.0                         # m and rad that somebody has driven it by hand since something is hidden
        self.near = {}                              # direction -> (m, rad) driven when something was very close there
        self.driven = 0.0, 0.0                      # m and rad of all commands so far, back counts negative
        self.opened_at, self.failed = None, 0       # last release by itself, and how many did not help
        self.opened_here = 0.0, 0.0                 # what it had driven then
        self.only_data = False                      # closed because data were missing or late, not for an obstacle

    def restarted(self):
        """The program was restarted while the robot was in use: heal like after any other fault."""
        if self.limits.self_release_after:
            self.reason, self.needs_person, self.only_data = "restart of the stop latch", False, True

    def close(self, reason, now=None, only_data=False):
        if self.closed:
            self.only_data &= only_data
            return
        self.closed, self.reason, self.clear_since, self.only_data = True, reason, None, only_data
        self.needs_person = not self.limits.self_release_after
        self.hidden, self.gone_back, self.stepping = False, 0.0, False
        if self.opened_at is not None and now is not None:
            helped = (now - self.opened_at >= SETTLED or abs(self.driven[0] - self.opened_here[0]) >= PROGRESS
                      or abs(self.driven[1] - self.opened_here[1]) >= PROGRESS_ANGLE)
            self.failed = 0 if helped else self.failed + (not only_data)
            self.opened_at = None

    def _open(self):
        self.closed, self.reason, self.held_since, self.clear_since, self.no_way_back = False, "", None, None, False
        self.needs_room = self.only_data = False

    @property
    def patience(self):
        """s of a clear way until the robot releases itself. Longer if the last releases did not help against an obstacle.

        Late data have nothing to do with the last ones: on a slow computer they would add up until it never opens.
        """
        return min(LONGEST_WAIT, self.limits.self_release_after * (1 if self.only_data else 2 ** min(self.failed, 10)))

    def on_stop(self, zone, now=None):
        """The collision monitor reports a stop."""
        self.clear_since = None
        late = zone == "invalid source"
        self.needs_room |= not late and self.request[0] > STILL
        self.close(f"stopped: {zone}", now, only_data=late)

    def on_steered_back(self, now):
        """Somebody has measured the way that the robot has come, and steers back along it."""
        self.steered_at = now

    def on_table_ahead(self, now):
        """A table edge has been measured, too close ahead to turn. Whoever drove the robot here: it has come straight."""
        self.table_at = now

    def _steered(self, now):
        return self.steered_at is not None and now - self.steered_at <= STEERED

    def on_wheels(self, linear, turning, now):
        """Speed from the odometry."""
        seconds = 0.0 if self.wheels_at is None else min(0.1, now - self.wheels_at)
        self.wheels_at = now
        if abs(linear) <= WHEELS_STAND and abs(turning) <= WHEELS_STAND_TURN:
            return
        self.rolled_at = now
        if self.told_since is None and now > self.rolls_until:
            self._by_hand(linear * seconds, turning * seconds, now)
        elif linear < -WHEELS_STAND and self._steered(now):
            self._undo(-linear * seconds, turning * seconds)

    def _by_hand(self, distance, angle, now):
        """So far the wheels have turned without a command from here. Forwards that is its way as well, backwards it leaves it."""
        if self.hidden or self.no_way_back:         # somewhere else nothing is hidden: that is the help it may have needed
            self.led = self.led[0] + distance, self.led[1] + angle
            if abs(self.led[0]) >= FORGET or abs(self.led[1]) >= FORGET_ANGLE:
                self._helped()
        distance, angle = self.pushed = self.pushed[0] + distance, self.pushed[1] + angle
        if distance < -PUSHED:
            self._leave_way(distance, angle)
        elif distance > PUSHED or abs(angle) > PUSHED_ANGLE:
            ahead = max(distance, 0.0)
            seconds = max(ahead / BACK_SPEED, abs(angle) / BACK_TURN)
            self._remember_way(ahead / seconds, angle / seconds, now, seconds)
            self.pushed = distance - ahead, 0.0

    def on_moved(self, sure):
        """While its wheels did not count, somebody may have moved the robot: it has come here on none of the ways it knows.

        sure: somebody has. Then what was too close to be seen stayed behind, and that was the help it may have needed.
        """
        self._forget_way()
        if sure:
            self._helped()

    def _wheels_known(self, now):
        return self.wheels_at is not None and now - self.wheels_at <= WHEELS_FRESH

    def _stands(self, now):
        """Does the robot stand although it is told to move? The drive has not begun yet, or the motion gate behind is shut.

        In a narrow door the way back was used up like that before the robot had moved (simulation, 2026-12-24). And the
        beginning of every try at a shut gate counted as way: 15 of them made half a metre that nobody had driven.
        """
        return self._wheels_known(now) and (self.told_since is None or self.rolled_at < self.told_since
                                            or now - self.rolled_at > FOLLOWS)

    def on_obstacles(self, at, blocked, little_room=False, close_by=False, points=None):
        """New obstacle cloud measured at this time.

        blocked: something is in the closest zone. little_room: or a little further ahead (in_the_way).
        close_by: something is within BODY_CLOSE of the body. points: (n, 3) all of it, for the way back.
        """
        self.obstacles_at, self.blocked, self.little_room, self.close_by, self.points = at, blocked, little_room, close_by, points

    def on_arms(self, at, forward, left, right, left_seen=math.inf, right_seen=math.inf, back=math.nan, may_vanish=None):
        """How far the robot may drive (m) or turn (rad) before an arm, a held object or its rear touches something.

        left_seen, right_seen: how far the L2 sees the way of the arms at all (rad).
        back: m free behind the base, NaN while nobody sees the rear.
        may_vanish: (forward, left, right, m ahead of the body) only for what goes out of sight when it comes closer. NaN:
        nobody knows at the moment. None: that holds for everything.
        """
        if may_vanish is None or not any(map(math.isnan, may_vanish)):
            self.may_vanish = may_vanish
        self.back = back
        self.arms_at, self.arms_free, self.turns_seen = at, (forward, left, right), (left_seen, right_seen)

    def _arms_stop(self, linear, turning, now):
        """Why arms or rear forbid this command, or an empty string."""
        if self.arms_at is None:
            return ""
        (forward, *free), age, side = self.arms_free, now - self.arms_at, 0 if turning > 0 else 1
        needed = max(0.0, stopping_angle(turning, age) - SPARE_ANGLE) if abs(turning) > STILL else 0.0
        if (linear > STILL and forward < stopping_distance(linear, age) + ARM_MARGIN) or free[side] < needed:
            return "an arm, the object in the gripper or the rear would touch something"
        if self.turns_seen[side] < needed:
            return "turning faster than the L2 sees beside the arm"
        return ""

    def _too_close(self):
        """Directions in which something is about to vanish from sight."""
        if self.arms_at is None:
            return {"ahead"} if self.close_by else set()
        forward, left, right, body = self.may_vanish or (*self.arms_free, 0.0 if self.close_by else math.inf)
        found = {"ahead"} if body < BODY_CLOSE or forward < ARM_CLOSE else set()
        return found | {side for side, free in (("left", left), ("right", right)) if free < ARM_CLOSE_ANGLE}

    def _out_of_sight(self, kind, close):
        """Was something very close in this direction, and is gone although the robot has hardly moved?

        Not if it has gone back since then as far as it does to look again: it has done that. door_path had steered it 24 cm back out of a door,
        that way was used up then, and only a person could release it (7 times in 4 rounds of the counter-check, 2026-12-30). And not if it is
        as much further away as the robot has moved away from it: it often turns away from where it stopped 4 cm before something.
        """
        self.near.update({side: (*self.driven, self._free(side)) for side in close})
        self.near = {side: at for side, at in self.near.items()
                     if -LOOK_AGAIN < self.driven[0] - at[0] < FORGET and abs(self.driven[1] - at[1]) < FORGET_ANGLE}
        if kind not in self.near or kind in close:
            return False
        way, angle, free = self.near[kind]
        back, turned = way - self.driven[0], self.driven[1] - angle
        if kind == "ahead":
            return self._free(kind) > free + back + ARM_OUT * abs(turned) + STILL_THERE
        # A little way on it is no longer beside the arm, and further than 5 cm from it the L2 sees it again.
        return abs(back) <= PUSHED and self._free(kind) > free + (turned if kind == "right" else -turned) + STILL_THERE_ANGLE

    def _free(self, side):
        """How far it may go (m) or turn (rad) before something that may go out of sight comes too close."""
        forward, left, right, body = self.may_vanish or (*self.arms_free, 0.0 if self.close_by else math.inf)
        return {"left": left, "right": right, "ahead": min(forward, body)}[side]

    def on_request(self, linear, turning, now):
        """Command that goes into the collision monitor."""
        if abs(linear) > STILL or abs(turning) > STILL:
            self.request, self.requested_at = (linear, turning), now

    def on_command(self, linear, turning, now):
        """Command that comes out of the collision monitor."""
        self.command, self.commanded_at = (linear, turning), now

    def _requested(self, now, within):
        return self.requested_at is not None and now - self.requested_at <= within

    def _missing(self, now, fresh):
        limits = self.limits
        if self.obstacles_at is None or now - self.obstacles_at > limits.obstacle_timeout:
            return "no present obstacle cloud"
        if self.arms_at is None or now - self.arms_at > limits.obstacle_timeout:
            return "position of the arms unknown"
        if self.held_since is not None and not fresh and now - self.held_since > limits.hold_time:
            return "collision monitor is silent"
        return ""

    def output(self, now):
        """Command for the drive at this moment."""
        dt = 0.0 if self.last_output is None else min(0.1, now - self.last_output)
        if self.told_since is None:
            self.under_way = 0.0
        elif self._stands(now):
            self.under_way = min(DRIVE, self.under_way + dt)
        else:                                       # it follows with a lag: what it was told just before the wheels began counts
            dt, self.under_way = dt + self.under_way, 0.0
        self.last_output, self.behind = now, False
        linear, turning = self._decide(now, dt)
        if linear == 0.0 and turning == 0.0:
            self.told_since = None
        else:
            self.told_since = now if self.told_since is None else self.told_since
            self.rolls_until = now + FOLLOWS + max(abs(linear) / BRAKING, abs(turning) / TURN_BRAKING)
            self.pushed = 0.0, 0.0
        return linear, turning

    def _decide(self, now, dt):
        limits = self.limits
        fresh = self.commanded_at is not None and now - self.commanded_at <= limits.command_timeout
        linear, turning = self.command if fresh else (0.0, 0.0)
        still = abs(linear) <= STILL and abs(turning) <= STILL
        asked = self._requested(now, ASKED)
        if not (asked and still):
            self.held_since = None
        elif self.held_since is None:
            self.held_since = now
        self.fault = self._missing(now, fresh)
        if self.fault:
            self.close(self.fault, now, only_data=True)
            self.clear_since = None
        elif self.held_since is not None and now - self.held_since > limits.hold_time:
            self.close("collision monitor holds the robot", now, only_data=self.only_data)
        free_reverse = limits.allow_reverse and self.rear_seen
        back = linear < -STILL and not free_reverse
        # On its way back it does not turn as the command says, or door_path has measured that way, and beside it the motion
        # gate knows more exactly.
        arms_stop = self._arms_stop(linear, 0.0 if back else turning, now)
        if arms_stop:
            self.close(arms_stop, now)
        kind = "ahead" if linear > STILL else "back" if linear < -STILL else "left" if turning > 0 else "right"
        close = self._too_close()
        if self._out_of_sight(kind, close) and asked and not still and not self.closed:
            self.close("something very close went out of sight", now)
            close = {kind}
        elif self.closed and asked:                 # what is close beside the robot does not matter ahead
            wanted = _directions(self.request[0], 0.0 if self.request[0] < -STILL and not free_reverse else self.request[1])
            # Beside an arm only what has vanished sends it back: what the arm hides the filter remembers. Until 2026-12-30 whatever was
            # close there did, and in front of a wall, with raised arms and no way back, it asked for a person.
            close = {side for side in wanted if side == "ahead" and side in close or self._out_of_sight(side, close)}
        else:
            close = set()
        if self.closed and close and not self.hidden:
            self.hidden, self.gone_back, self.led = True, 0.0, (0.0, 0.0)

        if not still and kind != self.clear_for:    # a clear way to one side says nothing about another
            self.clear_since, self.clear_for = None, kind
        steered = back and self._steered(now)
        if self.no_way_back and self.way and self._way_open(now):       # the scan of the base is there again, for example
            self.needs_person = self.no_way_back = False
            self.hidden, self.gone_back = True, 0.0
        if self.fault or self.needs_person and not (self.no_way_back and (steered or back and self._from_a_table(now))):
            return 0.0, 0.0
        if steered:
            return self._steered_back(now, dt, -linear, turning)
        if self.closed and self.hidden and self._requested(now, limits.quiet_time):
            return self._look_again(now, dt)
        if back:
            return self._go_back(now, dt, -linear)
        held = self.held_since is not None and now - self.held_since > limits.hold_time
        too_near = self.blocked or self.needs_room and self.little_room and kind == "ahead"
        self._release_itself(now, dt, asked and not still, too_near or arms_stop or self.hidden or held)
        if self.closed:
            return 0.0, 0.0
        if self._stands(now):
            return linear, turning
        if linear < -STILL:                         # only with allow_reverse, and not on the way it has come
            self._leave_way(linear * dt, turning * dt)
        else:
            self._remember_way(linear, turning, now, dt)
        return linear, turning

    def _release_itself(self, now, dt, passes, hindered):
        """passes: there is a command to move and the monitor lets it through. hindered: something speaks against it.

        If only the command is missing for a moment, the waiting stands still. A stop of the monitor begins it anew (on_stop).
        """
        if not self.closed or hindered:
            self.clear_since = None
        elif passes:
            if self.clear_since is None or now - self.clear_at > PAUSE:
                self.clear_since = now
            self.clear_at = now
            if now - self.clear_since >= self.patience:
                self._open()
                self.opened_at, self.opened_here = now, self.driven
        elif self.clear_since is not None:
            self.clear_since += dt

    def _remember_way(self, linear, turning, now, dt):
        if abs(linear) <= STILL and abs(turning) <= STILL or dt <= 0:
            return
        if self.way_at is not None and now - self.way_at > UNSEEN_BACK_AGE and not self.rear_seen:
            self.came = 0.0
            self.way.clear()
        self.way_at, self.backed = now, (0.0, 0.0)
        self.came = min(self.limits.steered_back, self.came + abs(linear) * dt)
        self.stands_at = now + DRIVE + max(abs(linear) / BRAKING, abs(turning) / TURN_BRAKING)
        self.driven = self.driven[0] + linear * dt, self.driven[1] + turning * dt
        if self.driven[0] - self.askew[1] > WAY_BACK:                                   # all of its way is newer than that
            self.askew = 0.0, self.driven[0]
        if self.way and self.way[-1][:2] == (linear, turning):
            self.way[-1] = linear, turning, self.way[-1][2] + dt
        elif self.way and abs(linear) <= STILL and abs(self.way[-1][0]) <= STILL:       # to and fro on the spot
            _, rate, seconds = self.way.pop()
            angle = rate * seconds + turning * dt
            if abs(angle) > 1e-6:
                rate = math.copysign(max(abs(rate), abs(turning)), angle)
                self.way.append((0.0, rate, angle / rate))
        else:
            self.way.append((linear, turning, dt))
        while len(self.way) > 1 and (sum(abs(v) * s for v, _, s in list(self.way)[1:]) > WAY_BACK
                                     or sum(abs(w) * s for _, w, s in list(self.way)[1:]) > WAY_BACK_ANGLE):
            self.way.popleft()

    @property
    def rear_seen(self):
        return not math.isnan(self.back)

    def _way_open(self, now):
        """May the robot go on along its way back at this moment?"""
        if self.rear_seen:
            return self.backed[0] < WAY_BACK and self.backed[1] < WAY_BACK_ANGLE
        return (self.way_at is not None and now - self.way_at <= UNSEEN_BACK_AGE
                and self.backed[0] < UNSEEN_BACK and self.backed[1] < UNSEEN_BACK_ANGLE)

    def _free_behind(self, linear, bend, angle, now):
        """Is there room for this step back, as far as the rear is seen? bend: rad to the left on each metre of it, angle: rad that it is
        about to turn."""
        if not self.rear_seen:
            return True
        back = self.back if self.points is None else back_free(self.points, bend)
        return ((linear >= -STILL or back > stopping_distance(linear, now - self.arms_at))
                and (abs(angle) < SMALL_TURN or self.arms_free[1 if angle > 0 else 2] >= TURN_FREE))

    def _turns_back(self):
        """So far the robot turns on the next 5 cm of its way back, rad. 0 while it goes straight.

        Every way has small turns to and fro, driven by hand or not. Right beside a wall the filter finds no room to turn at
        all, and one degree in 40 cm held the robot there for good (simulation, 2026-12-25).
        """
        if abs(self.way[-1][1]) <= STILL:
            return 0.0
        angle, left = 0.0, TURNS_WITHIN
        for linear, turning, seconds in reversed(self.way):
            distance = abs(linear) * seconds
            angle -= turning * seconds * min(1.0, left / max(distance, 1e-9))
            left -= distance
            if left <= 0.0:
                break
        return angle

    def _go_back(self, now, dt, speed=BACK_SPEED):
        """One step back on the way the robot has just come, slowly. Zero where that way ends or is blocked."""
        straight = not self.way and self._from_a_table(now)                     # no way that it knows, so it is not kept
        if not (self.way or straight) or not self._way_open(now) or now < self.stands_at:       # rolling it would leave its way
            return 0.0, 0.0
        way = deque([(BACK_SPEED, 0.0, (self.limits.straight_back - self.backed[0]) / BACK_SPEED)]) if straight else self.way

        def pace(linear, turning):
            """So much faster than on the way here. The last bit before a stop was driven with 5 mm/s, and no wheel turns so slowly:
            with that speed the robot stood at the table for good (2026-12-26)."""
            return min(min(speed, 2 * BACK_SPEED) / max(abs(linear), 1e-9), BACK_TURN / max(abs(turning), 1e-9))

        linear, turning, _ = way[-1]
        back = -linear * pace(linear, turning), -turning * pace(linear, turning)
        turns = 0.0 if straight else self._turns_back()
        self.behind = not self._free_behind(back[0], turns / TURNS_WITHIN, turns, now)
        if self.behind:
            return 0.0, 0.0
        if self._stands(now) or dt <= 0.0:
            return back
        distance, angle, left, pieces = 0.0, 0.0, dt, 0
        while way and left > 1e-9:
            linear, turning, seconds = way.pop()
            pieces, share = pieces + 1, pace(linear, turning)
            done = min(seconds, share * left)
            left -= done / share
            distance, angle = distance + linear * done, angle + turning * done
            if seconds - done > 1e-6:
                way.append((linear, turning, seconds - done))
            self.backed = self.backed[0] + abs(linear) * done, self.backed[1] + abs(turning) * done
            self.gone_back += max(abs(linear) * done / LOOK_AGAIN, abs(turning) * done / LOOK_AGAIN_ANGLE)
        self.driven = self.driven[0] - distance, self.driven[1] - angle
        self.came = max(0.0, self.came - abs(distance))
        if self.no_way_back and self.gone_back >= LOOK_AGAIN_LEAST:
            self._helped()
        # A controller that steers makes a new piece every 50 ms. A whole cycle for the last bit of each led the robot up to
        # a quarter too far.
        return back if pieces == 1 and left <= 1e-9 else (-distance / dt, -angle / dt)

    def _from_a_table(self, now):
        """May it go straight back without a known way? A table is right ahead, and the scan shows the rear."""
        return self.rear_seen and now - self.table_at <= STEERED and self.limits.straight_back - self.backed[0] > 1e-6

    def _steered_back(self, now, dt, speed, turning):
        """Backwards as the command steers, slowly, no further than the robot has just come, and not against something."""
        if not self.rear_seen:                      # afterwards somebody may stand there
            known = self.way_at is not None and now - self.way_at <= UNSEEN_BACK_AGE
            self.came = min(self.came, STEERED_BACK if known else 0.0)
        if self.came <= 0.0 or now < self.stands_at:
            return 0.0, 0.0
        speed, turning = min(speed, 2 * BACK_SPEED), max(-BACK_TURN, min(BACK_TURN, turning))
        if not self._swings_clear(turning, now):
            turning = math.copysign(min(abs(turning), SLIGHT * speed), turning)
        self.behind = not self._free_behind(-speed, turning / speed, 0.0, now)
        if self.behind:
            return 0.0, 0.0
        if not self._wheels_known(now):
            self._undo(speed * dt, turning * dt)
        return -speed, turning

    def _swings_clear(self, turning, now):
        """Do the arms swing past what only the L2 sees? Posts and walls the motion gate knows more exactly.

        In every third of 396 ways back in 24 homes the robot turned by more than 10 degrees, and on each of these the back of an arm
        swings out by 2 mm (simulation, 2026-12-30). If there is no room it still steers a little: in a narrow door it has to.
        """
        if self.arms_at is None:
            return True
        _, left, right, _ = self.may_vanish or (*self.arms_free, math.inf)
        return (left if turning > 0 else right) >= max(TURN_FREE, abs(turning) * (now - self.arms_at + DRIVE)) - 1e-6

    def _undo(self, distance, angle):
        """So far the robot has gone back along a measured way: the commands that led here are undone, and it can look again.

        What lies more than limits.steered_back behind the place where it began is forgotten, for its own way back as well. All of it is if the
        robot has gone back straight where it had turned on the way here: 14 degrees on the spot fell out like that, and its own way led it
        3 cm beside the one it had come. An arm touched the post of a door (home w1_4, whole software, 2026-12-30).
        """
        self.came = max(0.0, self.came - distance)
        self.backed = self.backed[0] + distance, self.backed[1] + abs(angle)
        self.driven = self.driven[0] - distance, self.driven[1] + angle
        self.gone_back += distance / LOOK_AGAIN
        if (self.hidden or self.no_way_back) and self.gone_back >= LOOK_AGAIN_LEAST:
            self._helped()
        while self.way and distance > 1e-9:
            linear, turning, seconds = self.way.pop()
            done = min(seconds, distance / max(abs(linear), 1e-9))
            distance, angle = distance - abs(linear) * done, angle + turning * done
            if seconds - done > 1e-6 and abs(linear) > STILL:
                self.way.append((linear, turning, seconds - done))
        askew = self.askew[0] + angle
        if abs(askew) > ASKEW:
            self.way.clear()
        self.askew = askew if self.way else 0.0, self.driven[0]
        kept, room = deque(), self.came
        while self.way and room > 1e-9:
            linear, turning, seconds = self.way.pop()
            seconds = min(seconds, room / max(abs(linear), 1e-9))
            kept.appendleft((linear, turning, seconds))
            room -= abs(linear) * seconds
        self.way = kept

    def _forget_way(self):
        """The robot came to where it stands on none of the ways it knows. What was too close to be seen may still be there."""
        self.way.clear()
        self.came, self.askew, self.backed, self.pushed = 0.0, (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)

    def _leave_way(self, distance, angle):
        """Backwards, but not on the way it has come."""
        self._forget_way()
        self.driven = self.driven[0] + distance, self.driven[1] + angle

    def _step_back(self, now, dt):
        """Without a known way: straight back a little, where the scanner sees that it is free."""
        if not self.rear_seen or self.gone_back * LOOK_AGAIN >= self.limits.step_back:
            return 0.0, 0.0
        self.behind = not self._free_behind(-BACK_SPEED, 0.0, 0.0, now)
        if self.behind:
            return 0.0, 0.0
        self.gone_back += 0.0 if self._stands(now) else BACK_SPEED * dt / LOOK_AGAIN
        return -BACK_SPEED, 0.0

    def _look_again(self, now, dt):
        if now < self.stands_at:
            return 0.0, 0.0
        step = self._go_back(now, dt) if self.gone_back < 1.0 else (0.0, 0.0)
        if step == (0.0, 0.0) and not self.behind and (self.stepping or self.gone_back < LOOK_AGAIN_LEAST):
            step, self.stepping = self._step_back(now, dt), True
        if self.behind:                             # somebody stands there: it waits until they have left
            return 0.0, 0.0
        if step == (0.0, 0.0):
            if self.gone_back < LOOK_AGAIN_LEAST:
                self.reason = f"{self.reason}; too close to see, and no way back to look again"
                self.needs_person = self.no_way_back = True
                self.led = 0.0, 0.0
            self._looked_again()
        return step

    def _looked_again(self):
        self.hidden, self.gone_back, self.clear_since, self.near, self.stepping = False, 0.0, None, {}, False

    def _helped(self):
        """It has looked again, or somebody has driven it away. If it needed a person only for that, it no longer does."""
        self._looked_again()
        if self.no_way_back:
            self.needs_person = self.no_way_back = False

    @property
    def doing(self):
        """What happens next, for people. The mission knows these words, or the last part of them (PROTECTION.md)."""
        if self.closed and self.needs_person:
            return "needs a person"
        if self.fault:
            return f"waits for: {self.fault}"
        if self.behind:                             # with other words an order was over while somebody stood there for a minute
            return "something is behind it; waits for a clear way"
        if not self.closed:
            return "drives"
        return "goes back to look again" if self.hidden else "waits for a clear way"

    @property
    def state(self):
        """For /stop_latch/state."""
        if self.closed:
            return f"closed: {self.reason}; {self.doing}"
        return f"closed: {self.doing}" if self.behind else "open"

    def release(self, now):
        """A person opens the latch. Returns (done, why)."""
        self.output(now)
        if self.obstacles_at is None or now - self.obstacles_at > self.limits.obstacle_timeout:
            return False, "no present obstacle cloud"
        if self.blocked:
            return False, "an obstacle is right in front of the robot"
        if self._requested(now, self.limits.quiet_time):
            return False, "a command to move is still active: stop it first"
        self._open()
        self.needs_person, self.failed, self.opened_at, self.near = False, 0, None, {}
        self._forget_way()                          # somebody stands beside the robot
        return True, "released"
