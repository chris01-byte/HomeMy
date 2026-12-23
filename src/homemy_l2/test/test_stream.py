import numpy as np
import pytest

from homemy_l2 import protocol as p
from homemy_l2.frames import rpy
from homemy_l2.scene import Boxes, Pose, room, table
from homemy_l2.sim import Faults, SimulatedL2
from homemy_l2.stream import Limits, Stream

T0 = 1_800_000_000.0            # wall-clock time of the simulation start


def run(until, stream=None, step=0.05, sensor=None, **options):
    """Feeds the synthetic L2 into a stream; returns stream, clouds and [(time, status)]."""
    stream = stream or Stream()
    faults = Faults(**{k: options.pop(k) for k in list(options) if hasattr(Faults(), k)})
    sensor = sensor or SimulatedL2(Boxes(table(0.6) + room()), Pose.mounted(), faults=faults, **options)
    clouds, states = [], []
    for now in np.arange(sensor.now + step, until + step / 2, step):
        for t, datagram in sensor.advance(now):
            for cloud in stream.feed(datagram, T0 + t)[0]:
                clouds.append((t, cloud, stream.status(T0 + t).usable))
        states.append((now, stream.status(T0 + now)))
    return stream, clouds, states


def state_at(states, t):
    return min(states, key=lambda s: abs(s[0] - t))[1].state


def test_healthy_stream():
    _, clouds, states = run(3.0)
    assert states[-1][1].usable
    values = states[-1][1].values
    assert values["head_hz"] == pytest.approx(4.36, rel=0.02)
    assert values["packets_per_s"] == pytest.approx(216.6, rel=0.02)
    assert values["loss"] == 0 and values["sweep_deg"] == pytest.approx(192, abs=0.1)
    assert len(clouds) == pytest.approx(3.0 * 4.36 * 2, abs=2)              # two clouds per turn


def test_cloud_covers_all_directions_and_has_true_times():
    sensor = SimulatedL2(Boxes(room()), Pose.mounted())
    _, clouds, _ = run(1.0, sensor=sensor)
    t, cloud, _ = clouds[3]
    seen = np.degrees(np.arctan2(cloud.points[:, 1], cloud.points[:, 0]))
    assert (np.histogram(seen, bins=36, range=(-180, 180))[0] > 50).all()
    assert cloud.offsets[0] >= 0 and (np.diff(cloud.offsets) > 0).all()
    assert 0.10 < cloud.offsets[-1] < 0.13
    # the last point is at most two mirror periods older than the arrival that finished the cloud
    assert 0 < T0 + t - (cloud.stamp + cloud.offsets[-1]) < 0.0093


def test_full_turn_can_be_selected():
    _, clouds, _ = run(2.0, Stream(Limits(cloud_turn=1.0)))
    assert clouds[1][1].offsets[-1] == pytest.approx(1 / 4.36, abs=0.01)


def test_nothing_received():
    assert Stream().status(T0).state == "no_data"


def test_warm_up_is_not_usable():
    _, clouds, states = run(5.0, boot=1.0, warmup=2.0)
    assert state_at(states, 0.5) == "no_data"
    assert state_at(states, 2.5) == "no_points"
    assert states[int(2.5 / 0.05)][1].values["waiting_s"] == pytest.approx(1.5, abs=0.1)
    assert state_at(states, 3.3) == "starting"
    assert state_at(states, 4.0) == "ok"
    assert all(not usable for t, _, usable in clouds if t < 3.5)


def test_unplugged_cable_is_noticed_and_recovers():
    _, clouds, states = run(6.0, unplugged=((2.0, 4.0),))
    assert state_at(states, 1.9) == "ok"
    assert state_at(states, 2.4) == "no_data"
    assert state_at(states, 4.3) == "starting"
    assert state_at(states, 4.8) == "ok"
    assert max(cloud.offsets[-1] for _, cloud, _ in clouds) < 0.13          # none bridges the gap


@pytest.mark.parametrize("fault, state", [
    (dict(drop=0.4), "loss"), (dict(corrupt=0.4), "loss"), (dict(no_echo=0.9), "sparse"),
    (dict(head_held=((0.0, 9.0),)), "head_stopped"), (dict(mode=0), "narrow_view")])
def test_bad_streams_are_not_usable(fault, state):
    _, clouds, states = run(3.0, **fault)
    assert states[-1][1].state == state
    assert not any(usable for _, _, usable in clouds)


def test_small_loss_is_tolerated_and_reported():
    _, _, states = run(3.0, drop=0.03)
    assert states[-1][1].usable and 0 < states[-1][1].values["loss"] < 0.1


def test_wrong_and_jumping_device_clock_changes_nothing():
    good = run(2.0)[1]
    for options in (dict(clock_rate=1.0), dict(clock_jumps=((1.0, 1e6),))):
        other = run(2.0, **options)[1]
        assert [c.stamp for _, c, _ in other] == [c.stamp for _, c, _ in good]


def test_device_restart():
    sensor = SimulatedL2(Boxes(room()), Pose.mounted(), boot=0.05)
    stream, _, states = run(2.0, sensor=sensor)
    sensor.receive(p.command(p.CMD_RESET, 1))
    _, clouds, states = run(4.0, stream, sensor=sensor)
    assert states[0][1].state in ("ok", "starting") and states[-1][1].usable
    assert max(s.values.get("loss", 0) for _, s in states) == 0


def test_host_clock_set_back():
    sensor = SimulatedL2(Boxes(room()), Pose.mounted())
    stream, _, _ = run(1.0, sensor=sensor)
    for t, datagram in sensor.advance(2.5):
        stream.feed(datagram, T0 - 3600 + t)
    assert stream.status(T0 - 3600 + 2.5).usable


def test_repeated_packet_counts_once():
    stream = Stream()
    for t, datagram in SimulatedL2(Boxes(), Pose.mounted()).advance(1.0):
        for _ in range(2):
            stream.feed(datagram, T0 + t)
    values = stream.status(T0 + 1.0).values
    assert values["packets_per_s"] == pytest.approx(216.6, rel=0.02) and values["loss"] == 0


class Turning:
    """A room around a robot that turns on the spot; every sweep sees it a little further on."""

    def __init__(self, scene, rate):
        self.scene, self.rate, self.sensor = scene, rate, None

    def cast(self, o, d):
        turn = rpy(0, 0, self.rate * (self.sensor.next_sweep - p.MIRROR_PERIOD))
        return self.scene.cast(o @ turn.T, d @ turn.T)


@pytest.mark.parametrize("mode, straight", [(p.MODE_WIDE, True), (p.MODE_WIDE | p.MODE_IMU_OFF, False)])
def test_turning_robot_does_not_smear_the_cloud(mode, straight):
    world = Turning(Boxes(room(front=2.0)), 1.0)
    world.sensor = sensor = SimulatedL2(world, Pose.mounted(), mode=mode)
    sensor.turning = np.array([0, 0, 1.0])
    _, clouds, _ = run(1.0, sensor=sensor)
    errors = []
    for _, cloud, _ in clouds:
        turn = rpy(0, 0, cloud.stamp - T0)                          # where the robot looked at the stamp
        xyz = sensor.pose.to_base(cloud.points) @ turn.T
        wall = xyz[(np.abs(xyz[:, 1]) < 1.0) & (xyz[:, 0] > 1.6) & (xyz[:, 2] > 0.5)]
        errors.append(np.percentile(np.abs(wall[:, 0] - 2.0), 95))
    assert (max(errors) < 0.03) == straight
