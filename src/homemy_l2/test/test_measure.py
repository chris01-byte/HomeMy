import json
import math
import re

import numpy as np
import pytest
from conftest import BODY_MODEL

from homemy_l2 import measure as m
from homemy_l2.calibrate import PLAN, Mount, as_yaml, load
from homemy_l2.cli import main
from homemy_l2.robot_model import load_body
from homemy_l2.scene import Boxes, room, table
from homemy_l2.shapes import Shape, Solids
from homemy_l2.sim import SimulatedL2
from homemy_l2.stream import Limits, Stream
from homemy_l2.zones import FRONT

BODY = load_body(BODY_MODEL)
ROBOT = [Shape("box", s.rotation, s.centre, s.size - 0.01) for s in BODY.boxes if not np.allclose(s.size, [0.1, 0.09, 0.1])]
WALLS = room(4.5, 2.5, 2.5)


class Glass:
    """A pane that gives an echo for only a share of the rays; the others see what is behind it."""

    def __init__(self, box, share, behind):
        self.box, self.share, self.behind, self.rng = Boxes([box], floor=False), share, behind, np.random.default_rng(0)

    def cast(self, o, d):
        pane = np.where(self.rng.random(len(d)) < self.share, self.box.cast(o, d), np.inf)
        return np.minimum(pane, self.behind.cast(o, d))


def recording(scene, seconds=3.0, noise=0.01, **more):
    sensor = SimulatedL2(Solids(ROBOT, scene), PLAN.pose(), noise=noise, **more)
    streams, clouds = (Stream(), Stream(Limits(apart=math.inf))), ([], [])
    for t, datagram in sensor.advance(seconds):
        for stream, found in zip(streams, clouds):
            found += [(c.stamp, sensor.pose.to_base(c.points)) for c in stream.feed(datagram, 100 + t)[0]]
    return m.Recording(clouds[0], np.array([0.0, 0.0, 1.0]), clouds[1])


def ahead(*boxes, at):
    """Boxes whose front is at x = 0, moved in front of the base."""
    x = FRONT + at
    return [((lo[0] + x, *lo[1:]), (hi[0] + x, *hi[1:])) for lo, hi in boxes]


@pytest.mark.parametrize("wall", [0.5, 1.0, 4.0])
@pytest.mark.parametrize("sigma", [0.004, 0.015, 0.025])
def test_measures_the_noise_of_the_sensor(wall, sigma):
    scene = Boxes(ahead(((0, -3, 0), (0.1, 3, 2.5)), at=wall))
    result = m.noise(recording(scene, noise=sigma), wall, PLAN.pose(), BODY.boxes)
    assert result.values["sigma"] == pytest.approx(sigma, rel=0.12)
    assert abs(result.values["versatz"]) < 0.002
    assert result.good == (sigma < 0.02)


def test_noise_needs_a_plain_wall_at_that_distance():
    scene = Boxes(ahead(((0, -3, 0), (0.1, 3, 2.5)), at=1.0))
    with pytest.raises(m.MeasureError, match="keine Wand"):
        m.noise(recording(scene, 1.0), 2.0, PLAN.pose(), BODY.boxes)
    shelf = Boxes(ahead(((0.08, -3, 0), (0.2, 3, 2.5)), *[((0, y, 0), (0.08, y + 0.1, 2.5)) for y in np.arange(-0.5, 0.5, 0.2)], at=1.0))
    with pytest.raises(m.MeasureError, match="keine ebene Wand"):
        m.noise(recording(shelf, 1.0), 1.0, PLAN.pose(), BODY.boxes)


LEG = ((0, -0.0125, 0), (0.025, 0.0125, 0.45))
PANE = ((0, -0.4, 0), (0.01, 0.4, 2.0))


def test_a_chair_leg_is_reported_although_single_clouds_miss_it():
    result = m.see(recording(Boxes(ahead(LEG, at=0.2) + WALLS), 6.0), "Stuhlbein", 0.2, BODY)
    assert result.good and 0.2 < result.values["anteil"] < 0.9
    assert result.values["vorne"] == pytest.approx(0.2, abs=0.03)


@pytest.mark.parametrize("share, good", [(0.3, True), (0.0, False), (0.00003, False)])
def test_glass_is_reported_only_with_enough_echoes(share, good):
    scene = Glass(ahead(PANE, at=0.5)[0], share, Boxes(WALLS))
    result = m.see(recording(scene, 5.0), "Glas", 0.5, BODY)
    assert result.good == good
    assert ("NICHT" in result.lines[0][1]) != good


def test_free_floor_and_ghosts():
    assert m.floor(recording(Boxes(WALLS)), "Parkett", BODY).good
    ghost = m.floor(recording(Boxes(ahead(((0, -0.1, 0.05), (0.1, 0.1, 0.12)), at=0.8) + WALLS)), "Parkett", BODY)
    assert not ghost.good and ghost.values["geister"] > 0.8 and re.search("8[0-3] cm vor dem Sockel", ghost.lines[-1][1])


def test_counts_the_points_in_the_air():
    """A room with a table, two chairs, and a cable of 1 cm that hangs free. With clean edges it counts none, not even the cable."""
    chairs = [((x + a, y + b, 0), (x + a + 0.03, y + b + 0.03, 0.45)) for x, y in ((0.7, 0.6), (1.2, -0.9)) for a in (0, 0.4) for b in (0, 0.4)]
    scene = Boxes(room() + table(0.9) + chairs + [((1.0, 0.30, 0.8), (1.01, 0.31, 2.5))])
    clean, rough = (m.air(recording(scene, 8.0, edges=edges), "", BODY, PLAN.pose()) for edges in (0.0, 0.5))
    assert clean.good and clean.values["roh"] < 3 and clean.values["falsch"] < 1
    assert rough.values["roh"] > 20 and rough.values["falsch"] < 20 and rough.good


@pytest.mark.parametrize("at", [0.10, 0.30, 0.80])
def test_table_edge_against_the_tape(at):
    r = recording(Boxes(table(FRONT + at) + WALLS), 4.0)
    result = m.edge(r, at, BODY)
    assert result.good and abs(result.values["fehler"]) < 0.01
    assert not m.edge(r, at + 0.03, BODY).good


def worktop(x, height):
    return [((x, -1.0, height - 0.04), (x + 0.61, 1.0, height)), ((x + 0.04, -1.0, 0.0), (x + 0.61, 1.0, height - 0.04)),
            ((x + 0.61, -1.5, 0.0), (x + 0.71, 1.5, 2.5))]


def test_edge_of_a_worktop():
    """From 1 m away only its front is seen, and that is enough there. At the first stop of the approach the top counts."""
    near = m.edge(recording(Boxes(worktop(FRONT + 0.30, 0.92)), 4.0), 0.30, BODY, 0.92)
    assert near.good and near.values["oberseite"] > 0.9 and near.name == "0.92 m hoch", near.lines
    far = recording(Boxes(worktop(FRONT + 0.80, 0.92)), 4.0)
    result = m.edge(far, 0.80, BODY, 0.92)
    assert result.good and result.values["oberseite"] < 0.1 and "Oberseite gesehen in" in result.lines[3][1], result.lines
    assert not m.edge(far, 0.80, BODY, 0.90).good                                   # 2 cm off the tape
    higher = m.edge(recording(Boxes(worktop(FRONT + 0.30, 0.94)), 4.0), 0.30, BODY, 0.94)
    assert not higher.good and higher.values["oberseite"] < 0.4                     # too high for the L2 at 0.95 m


def test_no_table_edge():
    assert not m.edge(recording(Boxes(WALLS), 2.0), 0.3, BODY).good


def test_report_keeps_the_latest_and_names_what_is_missing(tmp_path):
    file = tmp_path / "x" / "messungen.jsonl"
    assert "Es fehlt noch: rauschen 0.50 m" in m.report(m.load(file))
    for sigma in (0.02, 0.006):
        m.save(m.Result("rauschen", "", 0.5, [(sigma < 0.01, f"{sigma}")], dict(sigma=sigma)), file)
    m.save(m.Result("erkennen", "Spiegel", 0.5, [(False, "nein")], {}), file)
    text = m.report(m.load(file))
    assert "0.02" not in text and "--rauschen 0.0060" in text and "Nicht zuverlässig erkannt: Spiegel (0.50 m)" in text
    missing = text.splitlines()[-1]
    assert "rauschen 0.50" not in missing and "rauschen 1.00 m" in missing and "kante 0.10 m" in missing and "dauer" in missing
    assert "kante an der Küchenzeile 0.30 m" in missing
    for at in (0.30, 0.80):
        m.save(m.Result("kante", "0.91 m hoch", at, [(True, "")], dict(hoehe=0.914)), file)
    missing = m.report(m.load(file)).splitlines()[-1]
    assert "Küchenzeile" not in missing and "kante 0.30" not in missing and "kante 0.10 m" in missing


def test_mount_file_is_read_back(tmp_path):
    file = tmp_path / "einbau.yaml"
    assert load(file) is None
    mount = Mount((0.158, 0.0, 0.946), 21.3, -0.8, 0.5)
    file.write_text(as_yaml(mount))
    assert load(file).values() == pytest.approx(mount.values())


def test_command_line(on_network, tmp_path, capsys):
    file, scene = tmp_path / "messungen.jsonl", Boxes(ahead(((0, -3, 0), (0.1, 3, 2.5)), at=0.5))
    with on_network(SimulatedL2(Solids(ROBOT, scene), PLAN.pose(), noise=0.006)) as (lidar, host):
        address = ["--lidar", lidar[0], "--lidar-port", str(lidar[1]), "--host", host[0], "--host-port", str(host[1]),
                   "--koerper", str(BODY_MODEL), "--einbau", str(tmp_path / "keiner"), "--datei", str(file)]
        assert main(["messen", "rauschen", "--abstand", "0.5", "--dauer", "1.5", *address]) == 0
        assert main(["messen", "rauschen", "--abstand", "1.5", "--dauer", "1", *address]) == 1
        assert main(["messen", "luft", "--dauer", "3.2", "--lonely", "8", "--apart", "0.04", *address]) == 0
        assert main(["messen", "dauer", "--dauer", "1.5", *address]) == 0
    entries = [json.loads(line) for line in file.read_text().splitlines()]
    assert [e["was"] for e in entries] == ["rauschen", "luft", "dauer"] and max(len(line) for line in file.read_text().splitlines()) < 1500
    capsys.readouterr()
    assert main(["messen", "bericht", "--datei", str(file)]) == 0
    out = capsys.readouterr().out
    assert "| rauschen | 0.50 m | ok |" in out and "Höchste Temperaturen" in out and math.isfinite(entries[0]["werte"]["sigma"])
