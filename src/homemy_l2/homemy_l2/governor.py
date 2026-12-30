"""Slows the robot down in front of obstacles, so that the hard stop behind it is rarely needed. No ROS here.

It only ever reduces a command and is not part of the protection: the collision monitor and the stop
latch check its output as if it did not exist. Without present data it stops the robot gently.
"""

import math

import numpy as np

from .obstacles import back_free
from .zones import (ARMS_END, AXLE, DATA_AGE, DRIVE, FASTEST_TURN, FRONT, MIN_POINTS, MONITOR, REAR, SPEEDS, TURNING,
                    stopping_angle, stopping_distance, zones)

COMFORT = 0.3                   # m/s^2, gentler than the brakes can do
KEEP = 0.07                     # m left between the obstacle and the stop zone, also with late data
KEEP_BACK = 0.03                # m, the same when it creeps back
KEEP_ARMS = 0.08                # m, and so is the distance to an arm or a held object
KEEP_TURN = math.radians(1)     # so much stays free when it stops, or the latch would stop it hard
SLOWEST_TURN = 0.05             # rad/s: 1 cm/s at the wheels, which hardly turn any slower
CLOSE_IN = 1.0                  # s in which it would be there if it went on like that: the closer, the slower it turns
KEEP_ROUND = 0.85               # turns slowly before something enters the round zone: 7 cm outside of it
STRAIGHT = 2.0                  # m, radius from which on a curve is as good as straight ahead
CREEP = SPEEDS[0]               # who asks for this or less wants to get close, such as to a table
STALE, LOST = 0.35, 0.50        # s; older data slow the robot down, until the latch closes at 0.5 s
STILL = 1e-3


def speed_for(way):
    """Speed from which the robot stops comfortably within this way (m)."""
    delay = MONITOR + DRIVE
    return COMFORT * (math.sqrt(delay ** 2 + 2 * max(0.0, way) / COMFORT) - delay)


class Governor:
    def __init__(self):
        self.obstacles_at, self.arms_at = None, None
        self.speed = 0.0                            # last command, m/s
        self.around = False
        self.held = ""                              # what the last command wanted and did not get at all, and why
        self.arms, self.seen, self.back = (math.inf,) * 3, (math.inf,) * 2, math.nan
        self.points = np.empty((0, 3))
        found = {zone.name: zone for zone in zones()}
        self.turn_zone = found["turn"]
        self.back_zone, self.creep_back_zone = (REAR - min(x for x, _ in found[name].points)        # length behind the base
                                                for name in ("back", "creep_back"))
        # (highest speed, length of the zone, zone), the fastest first
        self.bands = [(top, max(x for x, _ in found[name].points) - FRONT, found[name])
                      for name, top in zip(("fast", "normal", "slow", "creep"), reversed(SPEEDS))]
        self.ahead = [math.inf] * len(self.bands)

    def on_obstacles(self, at, points):
        """points: (n, 3) in base_footprint."""
        self.obstacles_at, self.points = at, points
        self.ahead = []
        before = points[points[:, 0] > -ARMS_END]
        for _, length, zone in self.bands:
            way = before[:, 0] - zone.reach(before[:, 1])           # until the zone reaches the point
            self.ahead.append(length + float(np.partition(way, MIN_POINTS - 1)[MIN_POINTS - 1])
                              if len(way) >= MIN_POINTS else math.inf)
        inwards = AXLE + (points[:, 0] - AXLE) * KEEP_ROUND, points[:, 1] * KEEP_ROUND
        self.around = self.turn_zone.holds(*inwards).sum() >= MIN_POINTS

    def on_arms(self, at, forward, left, right, left_seen, right_seen, back=math.nan):
        self.arms_at, self.arms, self.seen, self.back = at, (forward, left, right), (left_seen, right_seen), back

    def _backward(self, wanted, turning):
        """The latch lets the robot go back only the way it came; here it just stops gently before the zones behind it.

        What is straight behind it does not hold it on a curve that leads past it. What it would only swing into is left to the latch.
        """
        if math.isnan(self.back):
            return wanted, math.inf
        back = self.back if abs(turning) <= STILL else max(self.back, back_free(self.points, turning / wanted))
        if back > self.back_zone + KEEP:
            return min(wanted, speed_for(back - KEEP)), back
        return min(wanted, CREEP) if back > self.creep_back_zone + KEEP_BACK else 0.0, back

    def _forward(self, wanted, now):
        if wanted <= CREEP:
            return wanted
        allowed = 0.0
        for (top, zone, _), ahead in zip(self.bands, self.ahead):
            ahead -= (now - self.obstacles_at) * self.speed                 # it has driven on since then
            if ahead > zone + KEEP:
                allowed = min(top, speed_for(ahead - KEEP))
                break
        ahead = self.arms[0] - (now - self.arms_at) * self.speed
        allowed = min(allowed, speed_for(ahead - KEEP_ARMS) if ahead > stopping_distance(CREEP) + KEEP_ARMS else 0.0)
        return min(wanted, max(allowed, CREEP if allowed > 0 else 0.0))

    def _turn(self, wanted, now):
        speed = min(abs(wanted), FASTEST_TURN)
        if self.around:
            speed = min(speed, TURNING)
        side = 0 if wanted > 0 else 1
        free = min(self.arms[1 + side], self.seen[side]) - KEEP_TURN
        age = max(DATA_AGE, now - self.arms_at)
        speed = min(speed, max(SLOWEST_TURN, free / CLOSE_IN))
        return speed if stopping_angle(speed, age) <= free else 0.0

    def limit(self, linear, turning, now):
        """The command, slower if necessary, on the same curve. Where it must not turn, a slight curve becomes a straight line."""
        self.held = ""
        linear, turning = self._limit(linear, turning, now)
        self.speed = max(0.0, linear)
        return linear, turning

    def _limit(self, linear, turning, now):
        if abs(linear) <= STILL and abs(turning) <= STILL:
            return 0.0, 0.0
        if self.obstacles_at is None or self.arms_at is None:
            self.held = "no data"
            return 0.0, 0.0
        # Not at once: on a busy computer the data were too old for one command now and then. Each of these stops began the
        # waiting of the latch anew, and it stayed closed in a door for 66 s (simulation, 2026-12-24).
        share = min(1.0, (LOST - (now - min(self.obstacles_at, self.arms_at))) / (LOST - STALE))
        if share <= 0.0:
            self.held = "old data"
            return 0.0, 0.0
        if linear > STILL:
            share = min(share, self._forward(linear, now) / linear)
            self.held = "" if share else f"ahead, {self.arms[0]:.2f} m free"
        elif linear < -STILL:
            allowed, back = self._backward(-linear, turning)
            share = min(share, allowed / -linear)
            self.held = "" if share else f"back, {back:.2f} m free"
        # Backwards the latch decides: it drives its own way, or lets door_path steer along the measured one. Both know better
        # than the free angle beside an arm. With 15 degrees of room a turn of 2 degrees a second stopped the whole way back.
        if abs(turning) > STILL and linear >= -STILL:
            allowed = self._turn(turning, now)
            if allowed == 0.0 and STRAIGHT * abs(turning) < abs(linear):
                turning = 0.0           # a curve of 17 m radius held it in a door for 50 s, though the way ahead was free (2026-12-24)
            else:
                share = min(share, allowed / abs(turning))
                if not allowed and not self.held:
                    side = 0 if turning > 0 else 1
                    self.held = f"turn {('left', 'right')[side]}, {math.degrees(min(self.arms[1 + side], self.seen[side])):.0f} degrees free"
        return linear * share, turning * share
