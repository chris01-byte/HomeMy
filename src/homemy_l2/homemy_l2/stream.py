"""Turns the L2's datagrams into point clouds and judges whether they are usable. No ROS here.

Times are arrival times on this computer. The L2's own time stamps are ignored: its clock runs
at about half speed and jumps when it is set.
"""

import math
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from . import protocol as p

WINDOW = 1.0                    # seconds of packets behind every judgement
SETTLE = 0.5                    # seconds of packets needed for the first one


@dataclass
class Limits:
    """Provisional until commissioning stage D2 has measured the real sensor."""
    cloud_turn: float = 0.5     # head turns per cloud; half a turn covers every direction once
    silence: float = 0.3        # s without point packets
    max_cloud: float = 0.3      # s; a cloud that takes longer is dropped
    min_sweep_deg: float = 190.0
    min_head_hz: float = 3.0
    max_loss: float = 0.2       # share of missing or damaged point packets
    min_echo: float = 0.2       # share of samples with an echo
    apart: float = 0.06         # m; a point counts only if a ray beside it ends no further from it. A large number: every point counts


@dataclass
class Cloud:
    stamp: float                # arrival time base of the first point
    points: np.ndarray          # (n, 3) in the L2 frame at the time of the stamp
    intensity: np.ndarray
    offsets: np.ndarray         # s after stamp


@dataclass
class Status:
    state: str
    text: str
    usable: bool = False
    values: dict = field(default_factory=dict)


@dataclass
class _Packet:
    arrival: float
    lost: int                   # packets missing before this one
    turned: float               # head movement since the previous packet (rad)
    samples: int
    echoes: int


def unturn(points, times, rate):
    """Points measured at times (s) while the frame turned with rate (rad/s), seen from the frame at time 0."""
    speed = np.linalg.norm(rate)
    if speed < 1e-6:
        return points
    axis, angle = rate / speed, (speed * times)[:, None]
    return (points * np.cos(angle) + np.cross(axis, points) * np.sin(angle)
            + axis * (points @ axis)[:, None] * (1 - np.cos(angle)))


class Stream:
    def __init__(self, limits=None):
        self.limits = limits or Limits()
        self.window = deque()
        self.last_datagram = self.last_points = None
        self.silent_since = None            # start of the current phase with IMU but no points
        self.damaged = 0
        self.rates = deque()                # (arrival, turning rate) of the last second
        self.latest = None                  # latest point record, for its state values
        self._restart_cloud()

    def _restart_cloud(self):
        self._parts, self._turned = [], 0.0

    def feed(self, datagram, arrival):
        """Returns (finished clouds, IMU records) of one datagram."""
        if self.last_datagram is not None and arrival < self.last_datagram:
            self.window.clear()             # this computer's clock was set back
            self._restart_cloud()
            self.latest = self.last_points = None
        packets, bad = p.unpack(datagram)
        self.damaged += bad
        clouds, imus = [], []
        for kind, data in packets:
            self.last_datagram = arrival
            if kind == p.IMU:
                imus.append(data)
                self.rates.append((arrival, data["angular_velocity"].astype(float)))
                while not 0 <= arrival - self.rates[0][0] <= WINDOW:
                    self.rates.popleft()
            elif kind == p.POINTS:
                cloud = self._add(data, arrival)
                if cloud is not None:
                    clouds.append(cloud)
        return clouds, imus

    def _add(self, data, arrival):
        step = int(data["seq"]) - int(self.latest["seq"]) if self.latest is not None else 0
        gap = self.last_points is None or arrival - self.last_points > self.limits.silence
        if self.latest is not None and step == 0:
            return None                     # the same packet twice
        if gap or step < 0:                 # first packet, long pause, or the L2 has restarted
            self.window.clear()
            self._restart_cloud()
            lost, turned = 0, 0.0
        else:
            lost = step - 1
            turned = (float(data["head_angle"]) - float(self.latest["head_angle"])) % (2 * math.pi)
            turned = 0.0 if turned > math.pi else turned        # jitter around a standing head
        self.latest, self.last_points, self.silent_since = data, arrival, None

        points, intensity, times = p.points(data, self.limits.apart)
        echoes = int(np.isfinite(p.distances(data)).sum())
        self.window.append(_Packet(arrival, lost, turned, int(data["count"]), echoes))
        while self.window[0].arrival < arrival - WINDOW:
            self.window.popleft()

        start = arrival - float(data["scan_period"])
        self._turned += turned
        cloud = None
        if self._parts and (self._turned >= self.limits.cloud_turn * 2 * math.pi
                            or start - self._parts[0][0] > self.limits.max_cloud):
            if start - self._parts[0][0] <= self.limits.max_cloud:
                cloud = self._finish()
            self._restart_cloud()
        self._parts.append((start, points, intensity, times))
        return cloud

    def _finish(self):
        stamp, end = self._parts[0][0], self._parts[-1][0]
        points = np.vstack([points for _, points, _, _ in self._parts])
        offsets = np.concatenate([start - stamp + times for start, _, _, times in self._parts])
        rates = [rate for arrival, rate in self.rates if stamp <= arrival <= end + p.MIRROR_PERIOD]
        if rates:                           # without the IMU a turning robot smears its cloud
            points = unturn(points, offsets, np.mean(rates, axis=0))
        return Cloud(stamp, points, np.concatenate([intensity for _, _, intensity, _ in self._parts]), offsets)

    def status(self, now):
        """Judges the last second. Only a usable stream may protect the robot."""
        limits = self.limits
        if self.last_datagram is None or now - self.last_datagram > limits.silence:
            self.silent_since = None
            return Status("no_data", "nothing received: check supply, cable and addresses")
        if self.last_points is None or now - self.last_points > limits.silence:
            if self.silent_since is None:
                self.silent_since = now
            return Status("no_points", "IMU only: the L2 is warming up or its head is blocked",
                          values={"waiting_s": now - self.silent_since})
        packets = [q for q in self.window if q.arrival >= now - WINDOW]
        span = packets[-1].arrival - packets[0].arrival if packets else 0.0
        if span < SETTLE:
            return Status("starting", "first packets after a pause")
        lost = sum(q.lost for q in packets[1:])
        loss = lost / (lost + len(packets))
        head_hz = sum(q.turned for q in packets[1:]) / span / (2 * math.pi)
        echo = sum(q.echoes for q in packets) / max(1, sum(q.samples for q in packets))
        sweep = p.sweep_degrees(self.latest)
        values = {"packets_per_s": (len(packets) - 1) / span, "imu_per_s": sum(a >= now - WINDOW for a, _ in self.rates),
                  "loss": loss, "echo_share": echo,
                  "head_hz": head_hz, "sweep_deg": sweep, "damaged_total": self.damaged}
        values.update({name: float(self.latest[name]) for name in
                       ("dirty_index", "apd_temperature", "imu_temperature", "laser_voltage")})
        for state, broken, text in (
                ("narrow_view", sweep < limits.min_sweep_deg,
                 "the L2 is not in wide-angle mode: run 'python3 -m homemy_l2 modus --weitwinkel'"),
                ("head_stopped", head_hz < limits.min_head_hz, "the head does not turn as it should"),
                ("loss", loss > limits.max_loss, "too many point packets are missing"),
                ("sparse", echo < limits.min_echo, "too few echoes: window dirty or covered")):
            if broken:
                return Status(state, text, values=values)
        return Status("ok", "point cloud usable", True, values)
