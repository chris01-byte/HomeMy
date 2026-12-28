import math

import numpy as np
import pytest

from homemy_l2 import protocol as p


def point_record(**values):
    d = np.zeros((), p.POINT_DATA)
    d["count"], d["range_max"], d["range_scale"] = 3, 40.0, 0.001
    for name, value in values.items():
        d[name] = value
    return d


def test_packet_sizes_match_a_recorded_l2():
    assert len(p.pack(p.POINTS, point_record())) == 1044
    assert len(p.pack(p.IMU, np.zeros((), p.IMU_DATA))) == 80
    assert len(p.command(p.CMD_RESET, 1)) == 32
    assert len(p.work_mode(p.MODE_WIDE)) == 28


def test_work_mode_packet_is_byte_exact():
    # type 2002; CRC-32 of the four data bytes 01 00 00 00 is 0x99F8B879
    assert p.work_mode(1).hex() == ("55aa050a" "d2070000" "1c000000" "01000000" "79b8f899"
                                    "00000000" "0000" "00ff")


def test_serial_mode_is_refused():
    with pytest.raises(ValueError):
        p.work_mode(p.MODE_SERIAL)


def test_unpack_reads_several_packets_of_one_datagram():
    datagram = p.command(p.CMD_STANDBY, 1) + p.pack(p.POINTS, point_record(seq=7))
    packets, bad = p.unpack(datagram)
    assert bad == 0
    assert [kind for kind, _ in packets] == [p.USER_CMD, p.POINTS]
    assert packets[1][1]["seq"] == 7


@pytest.mark.parametrize("at", [0, 5, 9, 20, 600, 1033, 1043])
def test_any_damaged_byte_is_noticed(at):
    datagram = bytearray(p.pack(p.POINTS, point_record()))
    datagram[at] ^= 0x01
    packets, bad = p.unpack(bytes(datagram))
    assert bad == 1 or packets[0][1] is None       # a damaged type becomes an unknown type


def test_truncated_and_foreign_datagrams_do_not_raise():
    good = p.pack(p.IMU, np.zeros((), p.IMU_DATA))
    for datagram in (good[:-1], good[:3], b"hello", bytes(2000), good + b"\x55\xaa"):
        assert p.unpack(datagram)[1] == 1
    assert p.unpack(b"") == ([], 0)


def test_points_follow_the_axis_convention():
    # one mirror sweep from the side (0 deg) over the axis (90 deg) to the other side (180 deg)
    d = point_record(angle_step=math.pi / 2, a_axis_dist=0.0445)
    d["ranges"][:3] = 1000, 2000, 3000
    xyz, _, _ = p.points(d)
    assert xyz == pytest.approx(np.array([[0, 1, 0.0445], [0, 0, 2.0445], [0, -3, 0.0445]]), abs=1e-4)


def test_only_a_ray_that_another_one_confirms_counts():
    """A post before a wall, and points in the air between them. A wall or a worktop that the rays graze is a surface as well."""
    step = math.radians(0.64)
    ranges = np.array([2.0] * 20 + [1.5] + [1.0] * 6 + [1.7] + [2.0] * 20 + [1.4, np.nan, 2.0, 2.0])
    assert np.flatnonzero(~p.on_a_surface(ranges, step, 0.06)).tolist() == [20, 27, 48, 49]
    for flat in (60, 20, 8, 3):                             # degrees between ray and surface where the sweep begins
        angles = np.radians(flat) + step * np.arange(200)
        wall = 0.3 / np.sin(angles[angles < math.pi - np.radians(3.0)])
        noisy = wall + np.random.default_rng(flat).normal(0, 0.01, len(wall))
        assert p.on_a_surface(wall, step, 0.06).all() and p.on_a_surface(noisy, step, 0.06).mean() > 0.98
    assert p.on_a_surface(ranges, step, 100.0)[np.isfinite(ranges)].all()           # switched off


def test_samples_without_echo_or_out_of_range_are_left_out():
    d = point_record(range_bias=-324.0, time_step=1e-5)
    d["ranges"][:3] = 0, 1324, 60000                # no echo, 1.0 m, beyond 40 m
    d["intensities"][:3] = 1, 2, 3
    xyz, intensity, times = p.points(d)
    assert len(xyz) == 1 and intensity.tolist() == [2]
    assert times == pytest.approx([1e-5])
    assert np.isnan(p.distances(d)).tolist() == [True, False, True]
