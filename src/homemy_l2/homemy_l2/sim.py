"""Synthetic Unitree L2: the same UDP packets as the device, in virtual time, with faults.

Timing and calibration values come from a public recording of one real L2 (fixture of the
openl2 driver): mirror 216.6 Hz, head 4.36 Hz (Unitree specifies 5.55 Hz), 300 samples per
sweep in wide-angle mode, IMU 250 Hz, internal clock at half speed. Not modelled: glass,
mirrors, black surfaces, crosstalk, temperature drift and the small gap on the axis.
"""

import math
from dataclasses import dataclass

import numpy as np

from . import protocol as p
from .frames import quaternion_wxyz
from .protocol import MIRROR_PERIOD

TIME_STEP = 8.2e-6
IMU_PERIOD = 0.004
BLIND, REACH = 0.05, 30.0
GRAVITY = 9.81
CALIBRATION = dict(a_axis_dist=0.0445, b_axis_dist=0.006586, theta_bias=2.0769, alpha_bias=0.031198,
                   beta=-0.019417, xi=0.003491, range_bias=-324.375, range_scale=0.000981)


@dataclass
class Faults:
    """Time windows are (start, end) in seconds since the simulation started."""
    drop: float = 0.0               # share of datagrams lost on the way
    corrupt: float = 0.0            # share of datagrams with one damaged byte
    no_echo: float = 0.0            # share of samples without echo: dirty or covered window
    unplugged: tuple = ()           # nothing arrives, in either direction
    head_held: tuple = ()           # head blocked by force: every sweep looks the same way
    no_points: tuple = ()           # only IMU packets arrive, as while warming up
    clock_jumps: tuple = ()         # (time, seconds) added to the internal clock


def _inside(windows, t):
    return any(start <= t < end for start, end in windows)


class SimulatedL2:
    """advance(t) gives the datagrams sent up to t, receive(datagram) the answers to a command."""

    def __init__(self, scene, pose, mode=p.MODE_WIDE, head_hz=4.36, noise=0.01, clock_rate=0.5,
                 boot=0.0, warmup=0.0, faults=None, seed=0, edges=0.5):
        """edges: how often each of the two rays beside an edge ends in the air. The maker says nothing about it, and nobody has measured
        it yet: this is as bad as it can be, with a beam as wide as two rays are apart."""
        self.scene, self.pose = scene, pose
        self.mode = self.stored_mode = mode
        self.head_hz, self.noise, self.clock_rate, self.edges = head_hz, noise, clock_rate, edges
        self.boot, self.warmup = boot, warmup
        self.faults = faults or Faults()
        self.rng = np.random.default_rng(seed)
        self.now = 0.0
        self.turning = np.zeros(3)      # rad/s of the robot in base_footprint, as its IMU feels it
        self.standby = False
        self.head_angle = float(self.rng.uniform(0, 2 * math.pi))
        self._power_on(0.0)

    def _power_on(self, t):
        self.powered_at = t
        self.mode = self.stored_mode
        self.standby = bool(self.mode & p.MODE_WAIT)
        self.point_seq = self.imu_seq = 0
        self._spin_up(t + self.boot)

    def _spin_up(self, t):
        self.next_imu = t + IMU_PERIOD
        self.next_sweep = t + self.warmup + MIRROR_PERIOD       # a sweep is sent once complete

    def _info(self, record, t, seq):
        clock = (t - self.powered_at) * self.clock_rate
        clock += sum(step for at, step in self.faults.clock_jumps if t >= at)
        record["seq"], record["payload"] = seq, record.nbytes
        record["sec"], record["nsec"] = int(clock), int(clock % 1 * 1e9)

    def _sweep(self, end):
        start = end - MIRROR_PERIOD
        held = _inside(self.faults.head_held, start)
        speed = 0.0 if held else 2 * math.pi * self.head_hz
        d = np.zeros((), p.POINT_DATA)
        self._info(d, start, self.point_seq)
        self.point_seq += 1
        d["mirror_period_us"] = round(MIRROR_PERIOD * 1e6)
        d["head_period_us"] = 0 if held else round(1e6 / self.head_hz)
        d["apd_temperature"], d["apd_voltage"], d["laser_voltage"], d["imu_temperature"] = 45, 159, 50, 60
        for name, value in CALIBRATION.items():
            d[name] = value
        wide = bool(self.mode & p.MODE_WIDE)
        d["count"] = 300 if wide else 281
        d["angle_min"], d["angle_step"] = math.radians(-5.84 if wide else 0.0), math.radians(0.64)
        d["head_angle"], d["head_step"] = self.head_angle, speed * TIME_STEP
        d["scan_period"], d["time_step"], d["range_max"] = MIRROR_PERIOD, TIME_STEP, 40.0
        self.head_angle = (self.head_angle + speed * MIRROR_PERIOD) % (2 * math.pi)

        n = int(d["count"])
        origins, directions = p.beams(d)
        r = np.asarray(self.scene.cast(self.pose.to_base(origins), directions @ self.pose.rotation.T),
                       float)
        if self.edges:
            r = self._in_the_air(r)
        echo = (r >= BLIND) & (r <= REACH) & (self.rng.random(n) >= self.faults.no_echo)
        r = np.where(echo, r, 0.0) + self.rng.normal(0, self.noise, n)
        raw = np.round(r / CALIBRATION["range_scale"] - CALIBRATION["range_bias"])
        d["ranges"][:n] = np.where(echo, np.clip(raw, 1, 65535), 0)
        d["intensities"][:n] = np.where(echo, 100, 0)
        d["dirty_index"] = 100.0 * self.faults.no_echo
        return p.pack(p.POINTS, d)

    def _in_the_air(self, r):
        """A beam that hits an edge with one part and what stands behind it with the other may measure something in between.

        r: of one turn of the mirror, ray beside ray. Along a wall that they graze every step is large, but one is like the next: no edge.
        """
        r = np.where(np.isfinite(r), r, np.nan)
        step = np.diff(r)
        before, after = np.append(np.nan, step[:-1]), np.append(step[1:], np.nan)
        edge = (np.abs(step) > 0.03) & ~(np.abs(step - before) < 0.03) & ~(np.abs(step - after) < 0.03)
        back, on = np.append(0.0, np.where(edge, -step, 0.0)), np.append(np.where(edge, step, 0.0), 0.0)
        across = np.where(np.abs(back) > np.abs(on), back, on)              # m to what lies on the other side of the edge
        return r + np.where(self.rng.random(len(r)) < self.edges, self.rng.random(len(r)), 0.0) * across

    def _imu(self, t):
        d = np.zeros((), p.IMU_DATA)
        self._info(d, t, self.imu_seq)
        self.imu_seq += 1
        d["quaternion"] = quaternion_wxyz(self.pose.rotation)
        d["angular_velocity"] = self.pose.rotation.T @ self.turning + self.rng.normal(0, 0.01, 3)
        d["linear_acceleration"] = self.pose.rotation.T @ [0, 0, GRAVITY] + self.rng.normal(0, 0.05, 3)
        return p.pack(p.IMU, d)

    def advance(self, until):
        """[(time of arrival, datagram)] since the last call, in order of time."""
        sent = []
        while not self.standby:
            t = min(self.next_imu, self.next_sweep)
            if t > until:
                break
            if t == self.next_sweep:
                datagram = self._sweep(t)
                if _inside(self.faults.no_points, t):
                    datagram = None
                self.next_sweep += MIRROR_PERIOD
            else:
                datagram = None if self.mode & p.MODE_IMU_OFF else self._imu(t)
                self.next_imu += IMU_PERIOD
            if datagram is None or _inside(self.faults.unplugged, t) \
                    or self.rng.random() < self.faults.drop:
                continue
            if self.rng.random() < self.faults.corrupt:
                broken = bytearray(datagram)
                broken[self.rng.integers(len(broken))] ^= 0xFF
                datagram = bytes(broken)
            sent.append((t, datagram))
        self.now = max(self.now, until)
        return sent

    def receive(self, datagram):
        """Carry out commands and return the answers as datagrams."""
        if _inside(self.faults.unplugged, self.now) or self.now < self.powered_at + self.boot:
            return []
        packets, bad = p.unpack(datagram)
        answers = [self._ack(0, 0, 0, p.ACK_CRC_ERROR)] * bad
        for kind, data in packets:
            if kind == p.WORK_MODE_SET:
                self.stored_mode = int(data["mode"])
                answers.append(self._ack(kind, 0, self.stored_mode))
            elif kind == p.USER_CMD:
                cmd, value = int(data["cmd"]), int(data["value"])
                ack = self._ack(kind, cmd, value)
                if cmd == p.CMD_CONFIG_GET:
                    ack = p.pack(p.WORK_MODE_REPORT, np.array((self.stored_mode,), p.MODE_DATA)) + ack
                elif cmd == p.CMD_STANDBY:
                    if self.standby and not value:
                        self._spin_up(self.now)
                    self.standby = bool(value)
                elif cmd == p.CMD_RESET:
                    self._power_on(self.now)
                answers.append(ack)
        return answers

    @staticmethod
    def _ack(kind, cmd, value, status=p.ACK_SUCCESS):
        return p.pack(p.ACK, np.array((kind, cmd, value, status), p.ACK_DATA))
