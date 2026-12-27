import re
import weakref

import pytest

from homemy_l2.check import Port, Stream, check_ports, ports, run
from homemy_l2.cli import main
from homemy_l2.scene import Boxes, Pose, room
from homemy_l2.sim import Faults, SimulatedL2

L2_PORT = Port("enp3s0", "192.168.1.2", "255.255.255.0", True)
WLAN = Port("wlp2s0", "192.168.178.40", "255.255.255.0", True)
HERE = [Port("lo", "127.0.0.1", "255.0.0.0", True)]


def failures(found):
    return [text for good, text in check_ports(found, "192.168.1.2", "192.168.1.62") if not good]


def test_good_connection():
    assert failures([L2_PORT, WLAN, Port("enp4s0", "", "", False)]) == []


@pytest.mark.parametrize("found, hint", [
    ([WLAN], "Kein Anschluss hat die Adresse"),
    ([Port("enp3s0", "192.168.1.2", "255.255.255.0", False), WLAN], "kein Gerät zu sehen"),
    ([L2_PORT, Port("wlp2s0", "192.168.1.40", "255.255.255.0", True)], "wlp2s0 benutzt dasselbe Netz"),
    ([Port("enp3s0", "192.168.1.2", "255.255.255.240", True)], "Netzmaske")])
def test_what_is_wrong_and_what_helps(found, hint):
    [text] = failures(found)
    assert hint in text and "Abhilfe" in text


def test_ports_of_this_computer():
    assert any(port.address == "127.0.0.1" and port.plugged for port in ports())


def check(on_network, capsys, **options):
    faults = options.pop("faults", None)
    sensor = SimulatedL2(Boxes(room()), Pose.mounted(), faults=faults, **options)
    with on_network(sensor) as (lidar, host):
        good = run(lidar, host, 2.0, 1.5, HERE)
    return good, capsys.readouterr().out


def test_healthy_sensor(on_network, capsys):
    good, out = check(on_network, capsys, warmup=0.5)
    assert good and "FEHLER" not in out
    turns, view = re.search(r"Kopf: ([\d.]+) Umdrehungen/s", out), re.search(r"Blickwinkel: (\d+) Grad", out)
    # Measured by when the packets arrive, and the lowest value counts: on a busy computer it is not exactly that of the synthetic L2.
    assert float(turns[1]) == pytest.approx(4.36, abs=0.3) and int(view[1]) == pytest.approx(192, abs=1)


@pytest.mark.parametrize("options, hint", [
    (dict(mode=0), "modus --weitwinkel"), (dict(warmup=60.0), "keine Punkte"),
    (dict(faults=Faults(unplugged=((0, 99),))), "kam nichts an"), (dict(faults=Faults(drop=0.1)), "Verlust"),
    (dict(faults=Faults(unplugged=((1.0, 99),))), "abgerissen")])
def test_faults_are_named(on_network, capsys, options, hint):
    good, out = check(on_network, capsys, **options)
    assert not good
    assert any(hint in line for line in out.splitlines() if line.startswith("FEHLER"))


def test_driver_still_running(on_network, capsys):
    from homemy_l2.link import Link
    with on_network(SimulatedL2(Boxes(), Pose.mounted())) as (lidar, host):
        driver = Link(lidar, host)
        assert not run(lidar, host, 1.0, 0.5, HERE)
        driver.close()
    assert "Treiber beenden" in capsys.readouterr().out


def test_a_long_measurement_keeps_no_clouds(on_network, capsys, monkeypatch):
    """"messen dauer" goes on for an hour. With every cloud in memory it needed 1.9 MB more each second, 7 GB in the end."""
    clouds, feed = [], Stream.feed

    def watched(stream, *datagram):
        found, imus = feed(stream, *datagram)
        clouds.extend(map(weakref.ref, found))
        assert sum(cloud() is not None for cloud in clouds) < 4
        return found, imus

    monkeypatch.setattr(Stream, "feed", watched)
    good, out = check(on_network, capsys)
    assert good and len(clouds) >= 5 and "Punkte je ganzer Umdrehung: 1" in out


def test_command_line_without_an_l2(capsys):
    assert main(["pruefen", "--host", "192.0.2.77", "--lidar", "192.0.2.78"]) == 1
    assert "Kein Anschluss" in capsys.readouterr().out


@pytest.mark.parametrize("faults, hint", [
    (Faults(head_held=((0.9, 99),)), "Kopf"), (Faults(no_points=((1.0, 99),)), "IMU"),
    (Faults(unplugged=((0.6, 0.9),)), "Verlust")])
def test_faults_in_the_middle_of_the_measurement(on_network, capsys, faults, hint):
    with on_network(SimulatedL2(Boxes(room()), Pose.mounted(), faults=faults)) as (lidar, host):
        assert not run(lidar, host, 2.0, 2.5, HERE)
    out = capsys.readouterr().out
    assert any(hint in line for line in out.splitlines() if line.startswith("FEHLER")), out
