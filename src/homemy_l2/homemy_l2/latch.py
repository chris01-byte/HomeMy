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
"""

import math
from collections import deque
from dataclasses import dataclass

from .zones import BRAKING, DRIVE, MIN_POINTS, TURN_BRAKING, body_distance, stopping_angle, stopping_distance

STILL = 1e-3                    # m/s or rad/s

# The filter hides everything within 5 cm of an arm and 3 cm of the body. What came closer than this is
# about to vanish: a clear way afterwards proves nothing until the robot has looked from further away.
ARM_MARGIN = 0.03               # m; keeps the stop in front of an arm outside of that range
ARM_CLOSE, ARM_CLOSE_ANGLE = 0.04, math.radians(4.5)        # free way of the arms, m and rad
BODY_CLOSE = 0.045              # m

WAY_BACK, WAY_BACK_ANGLE = 0.60, math.radians(200)          # how much of its way the robot remembers
UNSEEN_BACK, UNSEEN_BACK_ANGLE = 0.30, math.radians(60)     # how much of that it goes while nobody sees the rear
UNSEEN_BACK_AGE = 60.0          # s; afterwards somebody may stand behind it
TURN_FREE = math.radians(4)     # the smallest free angle that the filter tells from none
BACK_SPEED, BACK_TURN = 0.05, 0.2                           # m/s and rad/s
LOOK_AGAIN, LOOK_AGAIN_ANGLE = 0.12, math.radians(15)       # how far it goes back
LOOK_AGAIN_LEAST = 0.3          # share of that which is still worth something
FORGET, FORGET_ANGLE = 0.25, math.radians(25)               # after that much motion it is somewhere else
LONGEST_WAIT = 30.0             # s; the wait doubles each time a release did not help
ASKED = 0.18                    # s a request counts as present: commands at 20 Hz may be late, but less than hold_time
SETTLED = 10.0                  # s of driving after which a release counts as a success


def close_by(points):
    """Is something ahead or beside the body so close that the filter is about to hide it?"""
    return bool((body_distance(points[points[:, 0] > 0]) < BODY_CLOSE).sum() >= MIN_POINTS) if len(points) else False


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


class Latch:
    """Closed at the start. Times are seconds of one monotonic clock."""

    def __init__(self, limits=None):
        self.limits = limits or LatchLimits()
        self.closed, self.reason = True, "start"
        self.needs_person = True
        self.fault = ""                             # what is missing right now
        self.clear_since = self.clear_for = None    # since when and for which kind of command
        self.command, self.commanded_at = (0.0, 0.0), None
        self.request, self.requested_at = (0.0, 0.0), None          # last request to move
        self.held_since = None
        self.obstacles_at, self.blocked, self.close_by = None, False, False
        self.arms_at, self.arms_free, self.turns_seen = None, (0.0, 0.0, 0.0), (0.0, 0.0)
        self.back = math.nan                        # m free behind the base, NaN: nobody sees it
        self.way, self.last_output = deque(), None  # (linear, turning, seconds) the robot has just driven
        self.way_at = None
        self.backed = 0.0, 0.0                      # m and rad it has gone back since it last came forward
        self.behind = False                         # something is in its way back
        self.stepping = False                       # goes back without a known way
        self.stands_at = 0.0                        # when the drive will have come to rest
        self.hidden, self.gone_back = False, 0.0    # something may be hidden; share of the way back done
        self.near = {}                              # direction -> (m, rad) driven when something was very close there
        self.driven = 0.0, 0.0                      # m and rad of all commands so far, back counts negative
        self.opened_at, self.failed = None, 0       # last release by itself, and how many did not help

    def restarted(self):
        """The program was restarted while the robot was in use: heal like after any other fault."""
        if self.limits.self_release_after:
            self.reason, self.needs_person = "restart of the stop latch", False

    def close(self, reason, now=None):
        if self.closed:
            return
        self.closed, self.reason, self.clear_since = True, reason, None
        self.needs_person = not self.limits.self_release_after
        self.hidden, self.gone_back, self.stepping = False, 0.0, False
        if self.opened_at is not None and now is not None:
            self.failed = self.failed + 1 if now - self.opened_at < SETTLED else 0
            self.opened_at = None

    def _open(self):
        self.closed, self.reason, self.held_since, self.clear_since = False, "", None, None

    @property
    def patience(self):
        """s of a clear way until the robot releases itself."""
        return min(LONGEST_WAIT, self.limits.self_release_after * 2 ** self.failed)

    def on_stop(self, zone, now=None):
        """The collision monitor reports a stop."""
        self.clear_since = None
        self.close(f"stopped: {zone}", now)

    def on_obstacles(self, at, blocked, close_by=False):
        """New obstacle cloud measured at this time.

        blocked: something is in the closest zone. close_by: something is within BODY_CLOSE of the body.
        """
        self.obstacles_at, self.blocked, self.close_by = at, blocked, close_by

    def on_arms(self, at, forward, left, right, left_seen=math.inf, right_seen=math.inf, back=math.nan):
        """How far the robot may drive (m) or turn (rad) before an arm, a held object or its rear touches something.

        left_seen, right_seen: how far the L2 sees the way of the arms at all (rad).
        back: m free behind the base, NaN while nobody sees the rear.
        """
        self.back = back
        self.arms_at, self.arms_free, self.turns_seen = at, (forward, left, right), (left_seen, right_seen)

    def _arms_stop(self, linear, turning, now):
        """Why arms or rear forbid this command, or an empty string."""
        if self.arms_at is None:
            return ""
        (forward, *free), age, side = self.arms_free, now - self.arms_at, 0 if turning > 0 else 1
        needed = stopping_angle(turning, age) if abs(turning) > STILL else 0.0
        if (linear > STILL and forward < stopping_distance(linear, age) + ARM_MARGIN) or free[side] < needed:
            return "an arm, the object in the gripper or the rear would touch something"
        if self.turns_seen[side] < needed:
            return "turning faster than the L2 sees beside the arm"
        return ""

    def _too_close(self):
        """Directions in which something is about to vanish from sight."""
        forward, left, right = self.arms_free
        arms = self.arms_at is not None
        found = {"ahead"} if self.close_by or (arms and forward < ARM_CLOSE) else set()
        return found | {side for side, free in (("left", left), ("right", right)) if arms and free < ARM_CLOSE_ANGLE}

    def _out_of_sight(self, kind, close):
        """Was something very close in this direction, and is gone although the robot has hardly moved?"""
        self.near.update(dict.fromkeys(close, self.driven))
        self.near = {side: at for side, at in self.near.items()
                     if abs(self.driven[0] - at[0]) < FORGET and abs(self.driven[1] - at[1]) < FORGET_ANGLE}
        return kind in self.near and kind not in close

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
        limits = self.limits
        dt = 0.0 if self.last_output is None else min(0.1, now - self.last_output)
        self.last_output = now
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
            self.close(self.fault, now)
            self.clear_since = None
        elif self.held_since is not None and now - self.held_since > limits.hold_time:
            self.close("collision monitor holds the robot", now)
        arms_stop = self._arms_stop(linear, turning, now)
        if arms_stop:
            self.close(arms_stop, now)
        back = linear < -STILL and not (limits.allow_reverse and self.rear_seen)
        kind = "ahead" if linear > STILL else "back" if linear < -STILL else "left" if turning > 0 else "right"
        close = self._too_close()
        if self._out_of_sight(kind, close) and asked and not still and not self.closed:
            self.close("something very close went out of sight", now)
            close = {kind}
        elif self.closed and asked:                 # what is close beside the robot does not matter ahead
            wanted = _directions(*self.request)
            close = {side for side in wanted if side in close or self._out_of_sight(side, close)}
        else:
            close = set()
        if self.closed and close:
            self.hidden, self.gone_back = True, 0.0 if not self.hidden else self.gone_back

        if kind != self.clear_for:                  # a clear way to one side says nothing about another
            self.clear_since, self.clear_for = None, kind
        if self.needs_person or self.fault:
            return 0.0, 0.0
        if self.closed and self.hidden and self._requested(now, limits.quiet_time):
            return self._look_again(now, dt)
        if back:
            return self._go_back(now, dt, -linear)
        self._release_itself(now, clear=asked and not still and not self.blocked and not arms_stop and not self.hidden)
        if self.closed:
            return 0.0, 0.0
        self._remember_way(linear, turning, now, dt)
        return linear, turning

    def _release_itself(self, now, clear):
        """clear: there is a command to move and the monitor lets it through."""
        if not clear or not self.closed:
            self.clear_since = None
        elif self.clear_since is None:
            self.clear_since = now
        elif now - self.clear_since >= self.patience:
            self._open()
            self.opened_at = now

    def _remember_way(self, linear, turning, now, dt):
        if abs(linear) <= STILL and abs(turning) <= STILL or dt <= 0:
            return
        if self.way_at is not None and now - self.way_at > UNSEEN_BACK_AGE and not self.rear_seen:
            self.way.clear()
        self.way_at, self.backed = now, (0.0, 0.0)
        self.stands_at = now + DRIVE + max(abs(linear) / BRAKING, abs(turning) / TURN_BRAKING)
        self.driven = self.driven[0] + linear * dt, self.driven[1] + turning * dt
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

    def _free_behind(self, linear, turning, now):
        """Is there room for this step back, as far as the rear is seen?"""
        if not self.rear_seen:
            return True
        return ((linear >= -STILL or self.back > stopping_distance(linear, now - self.arms_at))
                and (abs(turning) <= STILL or self.arms_free[1 if turning > 0 else 2] >= TURN_FREE))

    def _go_back(self, now, dt, speed=BACK_SPEED):
        """One step back on the way the robot has just come, slowly. Zero where that way ends or is blocked."""
        self.behind = False
        if not self.way or not self._way_open(now) or now < self.stands_at:     # while rolling it would leave its way
            return 0.0, 0.0
        linear, turning, seconds = self.way[-1]
        slower = min(1.0, min(speed, 2 * BACK_SPEED) / max(abs(linear), 1e-9), BACK_TURN / max(abs(turning), 1e-9))
        back = -linear * slower, -turning * slower
        self.behind = not self._free_behind(*back, now)
        if self.behind:
            return 0.0, 0.0
        self.way.pop()
        done = min(seconds, slower * dt)
        if seconds - done > 1e-6:
            self.way.append((linear, turning, seconds - done))
        self.backed = self.backed[0] + abs(linear) * done, self.backed[1] + abs(turning) * done
        self.driven = self.driven[0] - linear * done, self.driven[1] - turning * done
        self.gone_back += max(abs(linear) * done / LOOK_AGAIN, abs(turning) * done / LOOK_AGAIN_ANGLE)
        return back

    def _step_back(self, now, dt):
        """Without a known way: straight back a little, where the scanner sees that it is free."""
        if not self.rear_seen or self.gone_back * LOOK_AGAIN >= self.limits.step_back:
            return 0.0, 0.0
        self.behind = not self._free_behind(-BACK_SPEED, 0.0, now)
        if self.behind:
            return 0.0, 0.0
        self.gone_back += BACK_SPEED * dt / LOOK_AGAIN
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
                self.reason, self.needs_person = f"{self.reason}; too close to see, and no way back to look again", True
            self.hidden, self.gone_back, self.clear_since, self.near, self.stepping = False, 0.0, None, {}, False
        return step

    @property
    def doing(self):
        """What happens next, for people."""
        if not self.closed:
            return "drives"
        if self.needs_person:
            return "needs a person"
        if self.fault:
            return f"waits for: {self.fault}"
        if self.hidden:
            return "waits: something is behind it" if self.behind else "goes back to look again"
        return "waits for a clear way"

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
        self.needs_person, self.failed, self.opened_at = False, 0, None
        self.way.clear()                            # somebody stands beside the robot
        self.near = {}
        return True, "released"
