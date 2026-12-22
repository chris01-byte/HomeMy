"""Keeps the robot stopped after a protection stop until somebody releases it. No ROS here.

Nav2's collision monitor lets the robot continue by itself as soon as the zone is clear. HomeMy's
obstacle-protection contract forbids that. This latch sits behind the monitor until HomeMy has its
movement gate. It never moves the robot: it only passes on commands or replaces them by zero.
"""

from dataclasses import dataclass

STILL = 1e-3                    # m/s or rad/s


@dataclass
class LatchLimits:
    command_timeout: float = 0.3        # s without a command from the monitor
    hold_time: float = 0.2              # s of a held command before the latch closes
    obstacle_timeout: float = 0.5       # s, age of the obstacle cloud
    quiet_time: float = 0.5             # s without a request to move before a release
    allow_reverse: bool = False         # only with a commissioned sensor to the rear


class Latch:
    """Closed at the start. Times are seconds of one monotonic clock."""

    def __init__(self, limits=None):
        self.limits = limits or LatchLimits()
        self.closed, self.reason = True, "start"
        self.command, self.commanded_at = (0.0, 0.0), None
        self.requested_at = None                    # last request to move
        self.held_since = None
        self.obstacles_at, self.blocked = None, False

    def close(self, reason):
        if not self.closed:
            self.closed, self.reason = True, reason

    def on_stop(self, zone):
        """The collision monitor reports a stop."""
        self.close(f"stopped: {zone}")

    def on_obstacles(self, at, blocked):
        """New obstacle cloud measured at this time. blocked: something is in the closest zone."""
        self.obstacles_at, self.blocked = at, blocked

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
        fresh = self.commanded_at is not None and now - self.commanded_at <= limits.command_timeout
        linear, turning = self.command if fresh else (0.0, 0.0)
        still = abs(linear) <= STILL and abs(turning) <= STILL
        if self._requested(now, 0.1) and still:
            self.held_since = now if self.held_since is None else self.held_since
            if now - self.held_since > limits.hold_time:
                self.close("collision monitor holds the robot" if fresh else "collision monitor is silent")
        else:
            self.held_since = None
        if self.closed or (linear < -STILL and not limits.allow_reverse):
            return 0.0, 0.0
        return linear, turning

    def release(self, now):
        """Open the latch. Returns (done, why)."""
        self.output(now)
        if self.obstacles_at is None or now - self.obstacles_at > self.limits.obstacle_timeout:
            return False, "no present obstacle cloud"
        if self.blocked:
            return False, "an obstacle is right in front of the robot"
        if self._requested(now, self.limits.quiet_time):
            return False, "a command to move is still active: stop it first"
        self.closed, self.reason, self.held_since = False, "", None
        return True, "released"
