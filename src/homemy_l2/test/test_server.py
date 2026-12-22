import time

import pytest

from homemy_l2 import protocol as p
from homemy_l2.cli import main
from homemy_l2.link import Link
from homemy_l2.scene import Boxes, Pose
from homemy_l2.sim import SimulatedL2


def test_streams_in_real_time_and_answers_commands(on_network):
    with on_network(SimulatedL2(Boxes(), Pose.mounted())) as (lidar, host):
        link = Link(lidar, host)
        assert link.receive(2.0)                # the synthetic L2 is up and listens
        kinds, start = [], time.monotonic()
        link.send(p.command(p.CMD_CONFIG_GET, 0))
        while time.monotonic() - start < 1.0:
            datagram, arrival = link.receive(1.0)
            assert abs(time.time() - arrival) < 0.1
            kinds += [kind for kind, _ in p.unpack(datagram)[0]]
        link.close()
    assert kinds.count(p.POINTS) > 190
    assert kinds.count(p.IMU) > 220
    assert kinds.count(p.WORK_MODE_REPORT) == kinds.count(p.ACK) == 1


def test_other_senders_are_ignored(on_network):
    with on_network(SimulatedL2(Boxes(), Pose.mounted())) as (lidar, host):
        link = Link(("127.0.0.2", lidar[1]), host)
        assert all(link.receive(0.1) is None for _ in range(5))
        link.close()


def test_silence_ends_the_waiting():
    link = Link(("127.0.0.1", 9), ("127.0.0.1", 0))
    assert link.receive(0.05) is None
    assert link.read_mode(0.2) is None
    link.close()


@pytest.mark.parametrize("answer, result, stored", [("ja", 0, 1), ("nein", 1, 0)])
def test_mode_command_asks_before_changing(on_network, monkeypatch, capsys, answer, result, stored):
    monkeypatch.setattr("builtins.input", lambda _: answer)
    sensor = SimulatedL2(Boxes(), Pose.mounted(), mode=0, boot=0.3)
    with on_network(sensor) as (lidar, host):
        time.sleep(0.4)
        address = ["--lidar", lidar[0], "--lidar-port", str(lidar[1]),
                   "--host", host[0], "--host-port", str(host[1])]
        assert main(["modus", *address]) == 0
        assert main(["modus", "--weitwinkel", *address]) == result
    assert sensor.mode == stored
    assert "180 Grad" in capsys.readouterr().out
