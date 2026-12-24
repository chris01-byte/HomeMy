"""Keeps the robot stopped after a protection stop and lets it help itself. No ROS here.

Nav2's collision monitor lets the robot continue the moment the zone is clear. This latch sits
behind the monitor until HomeMy has its movement gate. It passes commands on or replaces them by zero.

After a stop or a fault the robot releases itself once all inputs are healthy and the monitor has let
its command through for some seconds without a break. Only after the start a person has to release it
(docs/decisions/2026-12-22-self-healing.md).

It moves the robot by itself in one case only: something may be hidden because it is too close. Then,
while somebody asks for motion, it goes back a few centimetres on the way it has just come, to look again.

Backwards it goes only on the way it has just come. It knows that way from its own commands and drives them backwards.
Wheels that have spun make that wrong: at the edge of a carpet it turned the robot by 31 degrees, against an open door
(simulation, 2026-12-23). While door_path has measured the way with the LiDAR and steers along it, the command steers.
"""

import math
from collections import deque
from dataclasses import dataclass

from .zones import BRAKING, DRIVE, TURN_BRAKING, stopping_angle, stopping_distance

STILL = 1e-3                    # m/s or rad/s

# The filter hides everything within 5 cm of an arm and 3 cm of the body. What came closer than this is
# about to vanish: a clear way afterwards proves nothing until the robot has looked from further away.
ARM_MARGIN = 0.03               # m; keeps the stop in front of an arm outside of that range
ARM_CLOSE, ARM_CLOSE_ANGLE = 0.04, math.radians(4.5)        # free way of the arms, m and rad
BODY_CLOSE = 0.045              # m

WAY_BACK, WAY_BACK_ANGLE = 0.30, math.radians(60)           # how much of its way the robot remembers
WAY_BACK_AGE = 60.0             # s; afterwards somebody may stand behind it
STEERED = 0.5                   # s so long the word holds that the way back is measured
BACK_SPEED, BACK_TURN = 0.05, 0.2                           # m/s and rad/s
LOOK_AGAIN, LOOK_AGAIN_ANGLE = 0.12, math.radians(15)       # how far it goes back
LOOK_AGAIN_LEAST = 0.3          # share of that which is still worth something
FORGET, FORGET_ANGLE = 0.25, math.radians(25)               # after that much motion it is somewhere else
LONGEST_WAIT = 30.0             # s; the wait doubles each time a release did not help
SETTLED = 10.0                  # s of driving after which a release counts as a success


@dataclass
class LatchLimits:
    command_timeout: float = 0.3        # s without a command from the monitor
    hold_time: float = 0.2              # s of a held command before the latch closes
    obstacle_timeout: float = 0.5       # s, age of the obstacle cloud
    quiet_time: float = 0.5             # s without a request to move before a person's release
    self_release_after: float = 2.5     # s of healthy inputs and a clear way; 0: only a person, no self-help
    allow_reverse: bool = False         # only with a commissioned sensor to the rear; else only the way it came


class Latch:
    """Closed at the start. Times are seconds of one monotonic clock."""

    def __init__(self, limits=None):
        self.limits = limits or LatchLimits()
        self.closed, self.reason = True, "start"
        self.needs_person = True
        self.fault = ""                             # what is missing right now
        self.clear_since = self.clear_for = None    # since when and for which kind of command
        self.command, self.commanded_at = (0.0, 0.0), None
        self.requested_at = None                    # last request to move
        self.held_since = None
        self.obstacles_at, self.blocked, self.close_by = None, False, False
        self.arms_at, self.arms_free, self.turns_seen = None, (0.0, 0.0, 0.0), (0.0, 0.0)
        self.way, self.last_output = deque(), None  # (linear, turning, seconds) the robot has just driven
        self.way_at = None
        self.came, self.steered_at = 0.0, None      # m it has just come, WAY_BACK at most; last word that this way is measured
        self.wheels, self.wheels_at = (0.0, 0.0), None              # last odometry
        self.stands_at = 0.0                        # when the drive will have come to rest
        self.hidden, self.gone_back = False, 0.0    # something may be hidden; share of the way back done
        self.no_way_back = False                    # therefore it needs a person: it could not go back to look again
        self.near = {}                              # direction -> (m, rad) driven when something was very close there
        self.driven = 0.0, 0.0                      # m and rad of all commands so far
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
        self.hidden, self.gone_back = False, 0.0
        if self.opened_at is not None and now is not None:
            self.failed = self.failed + 1 if now - self.opened_at < SETTLED else 0
            self.opened_at = None

    def _open(self):
        self.closed, self.reason, self.held_since, self.clear_since, self.no_way_back = False, "", None, None, False

    @property
    def patience(self):
        """s of a clear way until the robot releases itself."""
        return min(LONGEST_WAIT, self.limits.self_release_after * 2 ** self.failed)

    def on_stop(self, zone, now=None):
        """The collision monitor reports a stop."""
        self.clear_since = None
        self.close(f"stopped: {zone}", now)

    def on_steered_back(self, now):
        """Somebody has measured the way that the robot has come, and steers back along it."""
        self.steered_at = now

    def on_wheels(self, linear, turning, now):
        """Speed from the odometry. The motion gate behind this program may be shut: then the robot stands."""
        if self.wheels_at is not None and linear < -STILL and self._steered(now):
            self._undo(-linear * min(0.1, now - self.wheels_at))
        self.wheels, self.wheels_at = (linear, turning), now

    def _carried_out(self, linear, turning, now):
        """Which share of this command the wheels turn, as far as the odometry says."""
        if self.wheels_at is None or now - self.wheels_at > 0.2:
            return 1.0
        share = self.wheels[0] / linear if abs(linear) > STILL else self.wheels[1] / turning
        return min(1.0, max(0.0, share))

    def _steered(self, now):
        return self.steered_at is not None and now - self.steered_at <= STEERED

    def on_obstacles(self, at, blocked, close_by=False):
        """New obstacle cloud measured at this time.

        blocked: something is in the closest zone. close_by: something is within BODY_CLOSE of the body.
        """
        self.obstacles_at, self.blocked, self.close_by = at, blocked, close_by

    def on_arms(self, at, forward, left, right, left_seen=math.inf, right_seen=math.inf):
        """How far the robot may drive (m) or turn (rad) before an arm, a held object or its rear touches something.

        left_seen, right_seen: how far the L2 sees the way of the arms at all (rad).
        """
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
            self.requested_at = now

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
        asked = self._requested(now, 0.1)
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
        back = linear < -STILL and not limits.allow_reverse
        kind = "ahead" if linear > STILL else "back" if linear < -STILL else "left" if turning > 0 else "right"
        close = self._too_close()
        if self._out_of_sight(kind, close) and asked and not still and not self.closed:
            self.close("something very close went out of sight", now)
            close = {kind}
        if self.closed and close:
            self.hidden, self.gone_back = True, 0.0 if not self.hidden else self.gone_back

        if kind != self.clear_for:                  # a clear way to one side says nothing about another
            self.clear_since, self.clear_for = None, kind
        steered = back and self._steered(now)
        if self.fault or self.needs_person and not (steered and self.no_way_back):
            return 0.0, 0.0
        if steered:
            return self._steered_back(now, dt, -linear, turning)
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
        if self.way_at is not None and now - self.way_at > WAY_BACK_AGE:
            self.way.clear()
            self.came = 0.0
        self.way_at, self.came = now, min(WAY_BACK, self.came + abs(linear) * dt)
        self.stands_at = now + DRIVE + max(abs(linear) / BRAKING, abs(turning) / TURN_BRAKING)
        self.driven = self.driven[0] + linear * dt, self.driven[1] + turning * dt
        if self.way and self.way[-1][:2] == (linear, turning):
            self.way[-1] = linear, turning, self.way[-1][2] + dt
        else:
            self.way.append((linear, turning, dt))
        while len(self.way) > 1 and (sum(abs(v) * s for v, _, s in list(self.way)[1:]) > WAY_BACK
                                     or sum(abs(w) * s for _, w, s in list(self.way)[1:]) > WAY_BACK_ANGLE):
            self.way.popleft()

    def _go_back(self, now, dt, speed=BACK_SPEED):
        """One step back on the way the robot has just come, slowly. Zero where that way ends."""
        if self.way_at is None or now - self.way_at > WAY_BACK_AGE:
            self.way.clear()
        if not self.way or now < self.stands_at:    # turned around while rolling, it would leave its way
            return 0.0, 0.0
        linear, turning, seconds = self.way.pop()
        slower = min(1.0, min(speed, 2 * BACK_SPEED) / max(abs(linear), 1e-9), BACK_TURN / max(abs(turning), 1e-9))
        done = min(seconds, slower * dt * self._carried_out(-linear * slower, -turning * slower, now))
        if seconds - done > 1e-6:
            self.way.append((linear, turning, seconds - done))
        self.gone_back += max(abs(linear) * done / LOOK_AGAIN, abs(turning) * done / LOOK_AGAIN_ANGLE)
        self.came -= abs(linear) * done
        return -linear * slower, -turning * slower

    def _steered_back(self, now, dt, speed, turning):
        """Backwards as the command steers, slowly, and no further than the robot has just come."""
        if self.way_at is None or now - self.way_at > WAY_BACK_AGE:
            self.came = 0.0
        if self.came <= 0.0 or now < self.stands_at:
            return 0.0, 0.0
        speed = min(speed, 2 * BACK_SPEED)
        if self.wheels_at is None or now - self.wheels_at > 0.2:        # no odometry: what is commanded counts
            self._undo(speed * dt)
        return -speed, max(-BACK_TURN, min(BACK_TURN, turning))

    def _undo(self, distance):
        """So far the robot has gone back: the commands that led here are undone, and it can look again."""
        self.came -= distance
        self.gone_back += distance / LOOK_AGAIN
        if (self.hidden or self.no_way_back) and self.gone_back >= LOOK_AGAIN_LEAST:
            self._looked_again()
            self.needs_person = self.no_way_back = False
        while self.way and distance > 1e-9:
            linear, turning, seconds = self.way.pop()
            done = min(seconds, distance / max(abs(linear), 1e-9))
            distance -= abs(linear) * done
            if seconds - done > 1e-6 and abs(linear) > STILL:
                self.way.append((linear, turning, seconds - done))

    def _look_again(self, now, dt):
        if self.way and now < self.stands_at:
            return 0.0, 0.0
        step = self._go_back(now, dt) if self.gone_back < 1.0 else (0.0, 0.0)
        if step == (0.0, 0.0):
            if self.gone_back < LOOK_AGAIN_LEAST:
                self.reason = f"{self.reason}; too close to see, and no way back to look again"
                self.needs_person = self.no_way_back = True
            self._looked_again()
        return step

    def _looked_again(self):
        self.hidden, self.gone_back, self.clear_since, self.near = False, 0.0, None, {}

    @property
    def doing(self):
        """What happens next, for people."""
        if not self.closed:
            return "drives"
        if self.needs_person:
            return "needs a person"
        if self.fault:
            return f"waits for: {self.fault}"
        return "goes back to look again" if self.hidden else "waits for a clear way"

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
        self.came = 0.0
        self.near = {}
        return True, "released"
