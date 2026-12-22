"""Keeps the robot stopped after a protection stop. No ROS here.

Nav2's collision monitor lets the robot continue the moment the zone is clear. This latch sits
behind the monitor until HomeMy has its movement gate. It never moves the robot: it only passes on
commands or replaces them by zero.

After a stop for an obstacle the robot releases itself once the monitor has let its command through
for some seconds without a break. After the start and after a fault only a person can release it
(docs/decisions/2026-12-22-self-release-after-stop.md).
"""

from dataclasses import dataclass

from .zones import stopping_angle, stopping_distance

STILL = 1e-3                    # m/s or rad/s


@dataclass
class LatchLimits:
    command_timeout: float = 0.3        # s without a command from the monitor
    hold_time: float = 0.2              # s of a held command before the latch closes
    obstacle_timeout: float = 0.5       # s, age of the obstacle cloud
    quiet_time: float = 0.5             # s without a request to move before a person's release
    self_release_after: float = 5.0     # s of a clear way after a stop for an obstacle; 0: only a person
    allow_reverse: bool = False         # only with a commissioned sensor to the rear
    check_arms: bool = True             # false only while no arm is mounted


class Latch:
    """Closed at the start. Times are seconds of one monotonic clock."""

    def __init__(self, limits=None):
        self.limits = limits or LatchLimits()
        self.closed, self.reason = True, "start"
        self.needs_person = True
        self.clear_since = None
        self.command, self.commanded_at = (0.0, 0.0), None
        self.requested_at = None                    # last request to move
        self.held_since = None
        self.obstacles_at, self.blocked = None, False
        self.arms_at, self.arms_free = None, (0.0, 0.0, 0.0)

    def close(self, reason, needs_person=True):
        if not self.closed or (needs_person and not self.needs_person):
            self.closed, self.reason, self.needs_person = True, reason, needs_person

    def _open(self):
        self.closed, self.reason, self.held_since, self.clear_since = False, "", None, None

    def on_stop(self, zone):
        """The collision monitor reports a stop."""
        self.clear_since = None
        self.close(f"stopped: {zone}", needs_person=False)

    def on_obstacles(self, at, blocked):
        """New obstacle cloud measured at this time. blocked: something is in the closest zone."""
        self.obstacles_at, self.blocked = at, blocked

    def on_arms(self, at, forward, left, right):
        """How far the robot may drive (m) or turn (rad) before an arm or a held object touches something."""
        self.arms_at, self.arms_free = at, (forward, left, right)

    def _arms_stop(self, linear, turning):
        forward, left, right = self.arms_free
        return self.limits.check_arms and (
            (linear > STILL and forward < stopping_distance(linear))
            or (abs(turning) > STILL and (left if turning > 0 else right) < stopping_angle(turning)))

    def on_request(self, linear, turning, now):
        """Command that goes into the collision monitor."""
        if abs(linear) > STILL or abs(turning) > STILL:
            self.requested_at = now

    def on_command(self, linear, turning, now):
        """Command that comes out of the collision monitor."""
        self.command, self.commanded_at = (linear, turning), now

    def _requested(self, now, within):
        return self.requested_at is not None and now - self.requested_at <= within

    def output(self, now):
        """Command for the drive at this moment."""
        limits = self.limits
        if self.obstacles_at is None or now - self.obstacles_at > limits.obstacle_timeout:
            self.close("no present obstacle cloud")
        elif limits.check_arms and (self.arms_at is None or now - self.arms_at > limits.obstacle_timeout):
            self.close("position of the arms unknown")
        fresh = self.commanded_at is not None and now - self.commanded_at <= limits.command_timeout
        linear, turning = self.command if fresh else (0.0, 0.0)
        still = abs(linear) <= STILL and abs(turning) <= STILL
        arms_stop = self._arms_stop(linear, turning)
        if arms_stop:
            self.close("an arm or the object in the gripper would touch something", needs_person=False)
        if self._requested(now, 0.1) and still:
            self.held_since = now if self.held_since is None else self.held_since
            if now - self.held_since > limits.hold_time:
                if fresh:
                    self.close("collision monitor holds the robot", needs_person=False)
                else:
                    self.close("collision monitor is silent")
        else:
            self.held_since = None
        self._release_itself(now, clear=self._requested(now, 0.1) and not still and not self.blocked
                             and not arms_stop)
        if self.closed or (linear < -STILL and not limits.allow_reverse):
            return 0.0, 0.0
        return linear, turning

    def _release_itself(self, now, clear):
        """clear: there is a command to move and the monitor lets it through."""
        if not clear or not self.closed or self.needs_person or not self.limits.self_release_after:
            self.clear_since = None
        elif self.clear_since is None:
            self.clear_since = now
        elif now - self.clear_since >= self.limits.self_release_after:
            self._open()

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
        return True, "released"
