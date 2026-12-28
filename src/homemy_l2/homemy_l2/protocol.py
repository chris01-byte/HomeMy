"""Wire protocol of the Unitree L2: packet layouts, checksums and the range-to-point formula.

Layouts and formula follow Unitree's unilidar_sdk2 2.0.10 (commit 0e3c51f), BSD 3-Clause,
Copyright (c) 2024 Unitree Robotics; the notice is in LICENSE.unilidar_sdk2. No ROS here.

Three points differ from the comments in that SDK. A public recording of a real L2 confirms the
first two, the open drivers openl2 and l2lidar_node the third:

- a point packet has 1044 bytes, not 1036;
- the CRC covers the data only, not the header;
- the work mode is set with packet type 2002; type 107 only reports it.
"""

import math
import zlib

import numpy as np

HEAD = b"\x55\xaa\x05\x0a"
TAIL = b"\x00\xff"

USER_CMD = 100
ACK = 101
POINTS = 102
POINTS_2D = 103
IMU = 104
VERSION = 105
WORK_MODE_REPORT = 107
WORK_MODE_SET = 2002

CMD_RESET = 1
CMD_STANDBY = 2             # value 1: standby, 0: start
CMD_CONFIG_GET = 6

ACK_SUCCESS = 1
ACK_CRC_ERROR = 2

MODE_WIDE = 1 << 0          # 192 instead of 180 degrees per mirror sweep
MODE_2D = 1 << 1
MODE_IMU_OFF = 1 << 2
MODE_SERIAL = 1 << 3        # leaves Ethernet; there is no way back over the network
MODE_WAIT = 1 << 4          # stands still after power-on until told to start

LIDAR_IP, LIDAR_PORT = "192.168.1.62", 6101
HOST_IP, HOST_PORT = "192.168.1.2", 6201

_u4, _f4 = "<u4", "<f4"
HEADER = np.dtype([("head", "S4"), ("type", _u4), ("size", _u4)])
TRAILER = np.dtype([("crc", _u4), ("check", _u4), ("reserve", "V2"), ("tail", "V2")])
INFO = [("seq", _u4), ("payload", _u4), ("sec", _u4), ("nsec", _u4)]
STATE = [("mirror_period_us", _u4), ("head_period_us", _u4), ("dirty_index", _f4),
         ("lost_up", _f4), ("lost_down", _f4), ("apd_temperature", _f4), ("apd_voltage", _f4),
         ("laser_voltage", _f4), ("imu_temperature", _f4)]
CALIBRATION = [("a_axis_dist", _f4), ("b_axis_dist", _f4), ("theta_bias", _f4),
               ("alpha_bias", _f4), ("beta", _f4), ("xi", _f4), ("range_bias", _f4),
               ("range_scale", _f4)]
LINE = [("head_angle", _f4), ("head_step", _f4), ("scan_period", _f4), ("range_min", _f4),
        ("range_max", _f4), ("angle_min", _f4), ("angle_step", _f4), ("time_step", _f4),
        ("count", _u4)]
MAX_POINTS = 300
MIRROR_PERIOD = 0.004616         # s between two sweeps, from a recorded device
POINT_DATA = np.dtype(INFO + STATE + CALIBRATION + LINE
                      + [("ranges", "<u2", MAX_POINTS), ("intensities", "u1", MAX_POINTS)])
IMU_DATA = np.dtype(INFO + [("quaternion", _f4, 4),              # w, x, y, z
                            ("angular_velocity", _f4, 3),        # rad/s
                            ("linear_acceleration", _f4, 3)])    # m/s^2
ACK_DATA = np.dtype([("packet_type", _u4), ("cmd", _u4), ("value", _u4), ("status", _u4)])
CMD_DATA = np.dtype([("cmd", _u4), ("value", _u4)])
MODE_DATA = np.dtype([("mode", _u4)])

DATA = {POINTS: POINT_DATA, IMU: IMU_DATA, ACK: ACK_DATA, USER_CMD: CMD_DATA,
        WORK_MODE_REPORT: MODE_DATA, WORK_MODE_SET: MODE_DATA}
OVERHEAD = HEADER.itemsize + TRAILER.itemsize
MAX_DATAGRAM = 65535


def pack(packet_type, data):
    """One complete packet. data: a record of the matching dtype."""
    body = data.tobytes()
    size = np.array([packet_type, len(body) + OVERHEAD], _u4).tobytes()
    return HEAD + size + body + np.array([zlib.crc32(body), 0], _u4).tobytes() + b"\0\0" + TAIL


def command(cmd, value):
    return pack(USER_CMD, np.array((cmd, value), CMD_DATA))


def work_mode(mode):
    """Request to store a work mode. It applies after a reset."""
    if mode & MODE_SERIAL:
        raise ValueError("serial mode would cut the Ethernet connection")
    return pack(WORK_MODE_SET, np.array((mode,), MODE_DATA))


def unpack(datagram):
    """Split a datagram into [(type, record or None)] and the number of damaged packets.

    One datagram may hold several packets. A packet of an unknown type gives None as its record.
    After a damaged header the rest of the datagram is dropped: its boundaries are unknown.
    """
    packets, bad, at = [], 0, 0
    while at < len(datagram):
        left = len(datagram) - at
        if left < OVERHEAD or datagram[at:at + 4] != HEAD:
            return packets, bad + 1
        kind, size = (int(v) for v in np.frombuffer(datagram, _u4, 2, at + 4))
        if not OVERHEAD <= size <= left:
            return packets, bad + 1
        body = datagram[at + HEADER.itemsize:at + size - TRAILER.itemsize]
        crc = int(np.frombuffer(datagram, _u4, 1, at + size - TRAILER.itemsize)[0])
        layout = DATA.get(kind)
        if (datagram[at + size - 2:at + size] != TAIL or crc != zlib.crc32(body)
                or (layout is not None and layout.itemsize != len(body))):
            bad += 1
        else:
            packets.append((kind, None if layout is None else np.frombuffer(body, layout)[0]))
        at += size
    return packets, bad


def beams(data):
    """Origins and unit directions of all samples of a point packet, in the L2 frame.

    The L2 frame: origin in the centre of the mounting face, +z out of the face along the axis,
    +x away from the cable outlet.
    """
    i = np.arange(int(data["count"]), dtype=np.float64)
    alpha = float(data["angle_min"]) + float(data["alpha_bias"]) + i * float(data["angle_step"])
    theta = float(data["head_angle"]) + float(data["theta_bias"]) + i * float(data["head_step"])
    sb, cb = np.sin(float(data["beta"])), np.cos(float(data["beta"]))
    sx, cx = np.sin(float(data["xi"])), np.cos(float(data["xi"]))
    sa, ca, st, ct = np.sin(alpha), np.cos(alpha), np.sin(theta), np.cos(theta)
    a, b, c = sb * cx * sa - cb * sx, ca * cx, sb * sx + cb * cx * sa
    offset = float(data["b_axis_dist"])
    origins = np.column_stack([ct * offset, st * offset, np.full(len(i), float(data["a_axis_dist"]))])
    return origins, np.column_stack([ct * a - st * b, st * a + ct * b, c])


def distances(data):
    """Measured distances in metres; NaN where the L2 got no usable echo."""
    raw = data["ranges"][:int(data["count"])].astype(np.float64)
    r = float(data["range_scale"]) * (raw + float(data["range_bias"]))
    return np.where((raw < 1) | (r < data["range_min"]) | (r > data["range_max"]), np.nan, r)


FLATTEST = math.tan(math.radians(2.0))      # a ray that grazes a surface at less than this angle does not show it


def on_a_surface(r, step, apart):
    """Mask of the distances of one turn of the mirror that a ray beside them confirms. step: rad from one ray to the next.

    A beam that hits an edge with one part and what stands behind it with the other measures something in between: a point in the air. A
    surface shows in the next ray, too: no more than ``apart`` nearer or further, or where the rays graze it, the next two are in line.
    """
    beyond = np.full(2, np.nan)
    before2, before, after, after2 = (np.concatenate([beyond, r, beyond])[k:k + len(r)] for k in (0, 1, 3, 4))
    longest = r * step / FLATTEST

    def in_line(near, further):                             # where this ray meets the straight line through the ends of the next two
        return (np.abs(near - r) < longest) & (np.abs(1 / (2 * math.cos(step) / near - 1 / further) - r) < apart)

    with np.errstate(divide="ignore", invalid="ignore"):
        return (np.abs(before - r) < apart) | (np.abs(after - r) < apart) | in_line(after, after2) | in_line(before, before2)


def points(data, apart=math.inf):
    """(n, 3) points in the L2 frame, their intensities and times after the first sample (s). apart: see on_a_surface."""
    r = distances(data)
    ok = np.isfinite(r)
    if apart < math.inf:
        ok &= on_a_surface(r, float(data["angle_step"]), apart)
    origins, directions = beams(data)
    n = int(data["count"])
    times = np.arange(n) * float(data["time_step"])
    return (origins + directions * r[:, None])[ok], data["intensities"][:n][ok], times[ok]


def sweep_degrees(data):
    """Opening of one mirror sweep: 180 in standard mode, 192 in wide-angle mode."""
    return float(np.degrees(float(data["angle_step"]) * int(data["count"])))
