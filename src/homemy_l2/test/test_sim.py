import numpy as np
import pytest

from homemy_l2 import protocol as p
from homemy_l2.scene import Boxes, Pose, room, table
from homemy_l2.sim import Faults, SimulatedL2


def decode(sent):
    records = {}
    for t, datagram in sent:
        packets, bad = p.unpack(datagram)
        assert not bad
        for kind, data in packets:
            records.setdefault(kind, []).append((t, data))
    return records


def cloud(sensor, seconds):
    found = decode(sensor.advance(sensor.now + seconds))[p.POINTS]
    return sensor.pose.to_base(np.vstack([p.points(d)[0] for _, d in found]))


def test_mount_matches_the_decision():
    pose = Pose.mounted()
    assert np.linalg.det(pose.rotation) == pytest.approx(1.0)
    assert pose.position == pytest.approx([0.1132, 0, 0.9652], abs=1e-4)     # centre of the mounting face
    assert pose.to_base([0, 0, 0.0445]) == pytest.approx([0.155, 0, 0.95])
    assert pose.rotation[:, 0][2] > 0.9                                     # cable outlet points down


def test_scene_distances():
    scene = Boxes([((1, -1, 0), (2, 1, 1))])
    rays = np.array([[1, 0, 0], [0, 0, -1], [0, 0, 1], [-1, 0, 0], [1, 0, 1]], float)
    hits = scene.cast(np.tile([0, 0, 0.5], (5, 1)), rays)
    assert hits.tolist() == [1.0, 0.5, np.inf, np.inf, np.inf]


def test_rates_match_the_recorded_device():
    records = decode(SimulatedL2(Boxes(), Pose.mounted()).advance(1.0))
    assert len(records[p.POINTS]) == pytest.approx(216, abs=2)
    assert len(records[p.IMU]) == pytest.approx(250, abs=2)
    seq = [int(d["seq"]) for _, d in records[p.POINTS]]
    assert seq == list(range(len(seq)))
    stamps = [float(d["sec"]) + float(d["nsec"]) * 1e-9 for _, d in records[p.POINTS]]
    assert np.diff(stamps) == pytest.approx(0.002308, abs=1e-5)             # half of real time


def test_cloud_shows_floor_table_and_walls_where_they_are():
    sensor = SimulatedL2(Boxes(table(0.6) + room()), Pose.mounted())
    xyz = cloud(sensor, 0.25)
    floor = xyz[(xyz[:, 0] > 0.25) & (xyz[:, 0] < 0.55) & (np.abs(xyz[:, 1]) < 0.4)]
    assert len(floor) > 100 and abs(np.median(floor[:, 2])) < 0.005
    top = xyz[(xyz[:, 0] > 0.65) & (xyz[:, 0] < 1.3) & (np.abs(xyz[:, 1]) < 0.5) & (xyz[:, 2] > 0.6)]
    assert len(top) > 500 and np.median(top[:, 2]) == pytest.approx(0.75, abs=0.005)
    wall = xyz[(xyz[:, 0] > 2.3) & (xyz[:, 2] > 1.0) & (np.abs(xyz[:, 1]) < 1.0)]
    assert np.median(wall[:, 0]) == pytest.approx(2.5, abs=0.01)


def in_the_air(boxes, edges):
    """Share of the points that lie more than 3 cm from every surface, and those points."""
    points = cloud(SimulatedL2(Boxes(boxes), Pose.mounted(), noise=0.0, edges=edges), 0.5)
    away = np.abs(points[:, 2])
    for low, high in boxes:
        away = np.minimum(away, np.linalg.norm(np.maximum(np.maximum(np.array(low) - points, points - np.array(high)), 0), axis=1))
    return float((away > 0.03).mean()), points[away > 0.03]


def test_some_rays_beside_an_edge_end_in_the_air():
    """Behind the edge, as far as to what stands there. In an empty room there is no edge, however flat a ray grazes a wall."""
    post = [((1.0, -0.2, 0.0), (1.1, 0.2, 2.6))]
    assert in_the_air(room() + post, 0.0)[0] == 0.0 and in_the_air(room(), 1.0)[0] < 1e-3
    half, points = in_the_air(room() + post, 0.5)
    assert 0.4 < half / in_the_air(room() + post, 1.0)[0] < 0.6
    assert points[:, 0].min() > 1.0 and np.abs(points[:, 1]).min() > 0.19


def test_standard_mode_sees_nothing_behind_the_scan_plane():
    pose = Pose.mounted()
    for mode, opening, lowest in ((p.MODE_WIDE, 192, -5.5), (0, 180, 3.0)):
        records = decode(SimulatedL2(Boxes(room()), pose, mode=mode, noise=0).advance(0.3))
        d = [d for _, d in records[p.POINTS]]
        assert p.sweep_degrees(d[0]) == pytest.approx(opening, abs=0.5)
        elevation = np.degrees(np.arcsin(np.concatenate([p.beams(x)[1][:, 2] for x in d]).min()))
        assert (elevation < lowest) if mode else (elevation > -lowest)


def test_imu_shows_gravity_and_attitude():
    sensor = SimulatedL2(Boxes(), Pose.mounted())
    d = decode(sensor.advance(0.5))[p.IMU][0][1]
    up = sensor.pose.rotation @ d["linear_acceleration"]
    assert up == pytest.approx([0, 0, 9.81], abs=0.3)
    w, x, y, z = (float(v) for v in d["quaternion"])
    axis = [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)]
    assert axis == pytest.approx(sensor.pose.rotation[:, 2], abs=1e-5)


def test_warm_up_sends_imu_before_points():
    records = decode(SimulatedL2(Boxes(), Pose.mounted(), boot=1.0, warmup=2.0).advance(4.0))
    assert records[p.IMU][0][0] == pytest.approx(1.0, abs=0.01)
    assert records[p.POINTS][0][0] == pytest.approx(3.0, abs=0.01)


def test_faults():
    def run(**faults):
        return SimulatedL2(Boxes(), Pose.mounted(), faults=Faults(**faults)).advance(2.0)

    everything = len(run())
    assert len(run(drop=0.3)) == pytest.approx(0.7 * everything, rel=0.1)
    times = np.array([t for t, _ in run(unplugged=((0.5, 1.5),))])
    assert not ((times >= 0.5) & (times < 1.5)).any() and times[-1] > 1.9
    assert sum(p.unpack(d)[1] for _, d in run(corrupt=0.2)) > 0.1 * everything
    points = decode(run(no_echo=0.9))[p.POINTS]
    assert np.mean([len(p.points(d)[0]) for _, d in points]) < 30
    angles = [float(d["head_angle"]) for _, d in decode(run(head_held=((0.5, 2.1),)))[p.POINTS]]
    assert len(set(angles[-200:])) == 1
    jump = [int(d["sec"]) for _, d in decode(run(clock_jumps=((1.0, 100),)))[p.IMU]]
    assert max(np.diff(jump)) == 100


def test_work_mode_is_stored_and_applies_after_reset():
    sensor = SimulatedL2(Boxes(), Pose.mounted(), mode=0)
    sensor.advance(0.1)
    [ack] = sensor.receive(p.work_mode(p.MODE_WIDE))
    assert p.unpack(ack)[0][0][1]["status"] == p.ACK_SUCCESS
    assert sensor.mode == 0
    [answer] = sensor.receive(p.command(p.CMD_CONFIG_GET, 0))
    assert [kind for kind, _ in p.unpack(answer)[0]] == [p.WORK_MODE_REPORT, p.ACK]
    sensor.receive(p.command(p.CMD_RESET, 1))
    assert sensor.mode == p.MODE_WIDE


def test_standby_and_damaged_command():
    sensor = SimulatedL2(Boxes(), Pose.mounted())
    sensor.receive(p.command(p.CMD_STANDBY, 1))
    assert sensor.advance(1.0) == []
    broken = p.command(p.CMD_STANDBY, 0)[:-1] + b"\0"
    assert p.unpack(sensor.receive(broken)[0])[0][0][1]["status"] == p.ACK_CRC_ERROR
    assert sensor.advance(1.5) == []
    sensor.receive(p.command(p.CMD_STANDBY, 0))
    times = [t for t, _ in sensor.advance(2.0)]
    assert times[0] > 1.5
