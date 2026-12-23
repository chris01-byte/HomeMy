"""Slows the robot down in front of obstacles, so that the hard stop behind it is rarely needed. No ROS here.

It only ever reduces a command and is not part of the protection: the collision monitor and the stop
latch check its output as if it did not exist. Without present data it stops the robot gently.
"""

import math

import numpy as np

from .zones import (DATA_AGE, DRIVE, FASTEST_TURN, FRONT, MIN_POINTS, MONITOR, SPEEDS, TURNING, stopping_angle,
                    stopping_distance, zones)

COMFORT = 0.3                   # m/s^2, gentler than the brakes can do
KEEP = 0.05                     # m left between the obstacle and the stop zone
KEEP_ARMS = 0.08                # m, and so is the distance to an arm or a held object
KEEP_TURN = math.radians(9)     # so far from an arm that the filter does not hide the obstacle
CREEP = SPEEDS[0]               # who asks for this or less wants to get close, such as to a table
STALE = 0.35                    # s, before the latch closes at 0.5 s
STILL = 1e-3


def speed_for(way):
    """Speed from which the robot stops comfortably within this way (m)."""
    delay = MONITOR + DRIVE
    return COMFORT * (math.sqrt(delay ** 2 + 2 * max(0.0, way) / COMFORT) - delay)


class Governor:
    def __init__(self, check_arms=True):
        self.check_arms = check_arms
        self.obstacles_at, self.arms_at = None, None
        self.speed = 0.0                            # last command, m/s
        self.around = False
        self.arms, self.seen = (math.inf,) * 3, (math.inf,) * 2
        found = {zone.name: zone for zone in zones()}
        self.turn_zone = found["turn"]
        # (highest speed, length of the zone, zone), the fastest first
        self.bands = [(top, max(x for x, _ in found[name].points) - FRONT, found[name])
                      for name, top in zip(("fast", "normal", "slow", "creep"), reversed(SPEEDS))]
        self.ahead = [math.inf] * len(self.bands)

    def on_obstacles(self, at, points):
        """points: (n, 2 or more) in base_footprint."""
        self.obstacles_at = at
        self.ahead = []
        for *_, zone in self.bands:
            (_, side), (_, _), (rear, tail) = zone.points[1:4]
            width = np.where(points[:, 0] >= 0, side, side + (tail - side) * points[:, 0] / rear)
            x = points[(abs(points[:, 1]) < width) & (points[:, 0] > rear), 0]
            self.ahead.append(float(np.partition(x, MIN_POINTS - 1)[MIN_POINTS - 1]) - FRONT
                              if len(x) >= MIN_POINTS else math.inf)
        near = points[(abs(points[:, 0]) < 0.5) & (abs(points[:, 1]) < 0.5)]
        self.around = sum(self.turn_zone.holds(p[0], p[1]) for p in near) >= MIN_POINTS

    def on_arms(self, at, forward, left, right, left_seen, right_seen):
        self.arms_at, self.arms, self.seen = at, (forward, left, right), (left_seen, right_seen)

    def _forward(self, wanted, now):
        if wanted <= CREEP:
            return wanted
        allowed = 0.0
        for (top, zone, _), ahead in zip(self.bands, self.ahead):
            ahead -= (now - self.obstacles_at) * self.speed                 # it has driven on since then
            if ahead > zone + KEEP:
                allowed = min(top, speed_for(ahead - KEEP))
                break
        if self.check_arms:
            ahead = self.arms[0] - (now - self.arms_at) * self.speed
            allowed = min(allowed, speed_for(ahead - KEEP_ARMS) if ahead > stopping_distance(CREEP) + KEEP_ARMS else 0.0)
        return min(wanted, max(allowed, CREEP if allowed > 0 else 0.0))

    def _turn(self, wanted, now):
        speed = min(abs(wanted), FASTEST_TURN)
        if self.around:
            speed = min(speed, TURNING)
        if self.check_arms:
            side = 0 if wanted > 0 else 1
            free = min(self.arms[1 + side], self.seen[side]) - KEEP_TURN
            age = max(DATA_AGE, now - self.arms_at)
            while speed > 0.02 and stopping_angle(speed, age) > free:
                speed -= 0.02
            speed = speed if stopping_angle(speed, age) <= free else 0.0
        return speed

    def limit(self, linear, turning, now):
        """The command, slower if necessary, on the same curve."""
        linear, turning = self._limit(linear, turning, now)
        self.speed = max(0.0, linear)
        return linear, turning

    def _limit(self, linear, turning, now):
        if abs(linear) <= STILL and abs(turning) <= STILL:
            return 0.0, 0.0
        if self.obstacles_at is None or now - self.obstacles_at > STALE or (
                self.check_arms and (self.arms_at is None or now - self.arms_at > STALE)):
            return 0.0, 0.0
        share = 1.0
        if linear > STILL:
            share = min(share, self._forward(linear, now) / linear)
        if abs(turning) > STILL:
            share = min(share, self._turn(turning, now) / abs(turning))
        return linear * share, turning * share
