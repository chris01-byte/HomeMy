"""What robot_check tells the person at the robot, line by line."""

import re
from pathlib import Path

from homemy_bringup.robot_check import CLOSED, GATE, IMU, L2_PROGRAMS, LATCH, ORDERS, SIDES, per_second, report

SRC = Path(__file__).resolve().parents[2]
LOCKED = {
    "drive": {"dry_run": True, "ready": True, "x": 0.0, "y": 0.0, "longest_gap_s": None, "encoder_position_left_i32": None,
              "encoder_position_right_i32": None},
    "imu": {"ready": True, "state": "bereit", "reason": "gueltige_rohdaten"},
    "yaw": {"ready": True, "reason": "ok", "bias_radps": -0.004, "gyro_yaw_deg": -0.2, "wheel_yaw_deg": 0.0},
    "gate": {"open": False, "reasons": ["mode_off", "scan_stale"]},
    "mapping": {"mapping_mode": {"state": "off"}},
    "mission": {"start_block_reason": "no_map"},
}


def lines(seen, rates=None, link=None):
    return dict(re.split(r"\s{2,}|(?<=^Weg der Räder)\s", line, maxsplit=1) for line in report(seen, rates or {}, link) if line)


def test_a_robot_as_delivered():
    said = lines(LOCKED, {"/scan": 0.0, "/scan_unconfirmed": 9.97}, True)
    assert said["Antrieb"].startswith("GESPERRT")
    assert said["LiDAR"] == "10,0 Hz, GESPERRT (alignment_confirmed)"
    assert said["Lagesensor"] == "bereit, Nullpunkt −0,0040 rad/s"
    assert said["Controller"] == "wird gehört" and said["Kartiermodus"] == "aus"
    assert said["Freigabe"] == "zu: weder Kartiermodus noch Auftrag, kein Scan vom LiDAR"
    assert said["Aufträge"] == "noch keine gespeicherte Karte"


def test_a_robot_that_drives_shows_the_numbers_for_the_calibration():
    seen = dict(LOCKED, drive={"dry_run": False, "ready": True, "x": 2.5343, "y": -0.0012, "longest_gap_s": 0.0216,
                               "encoder_position_left_i32": 50040, "encoder_position_right_i32": -50045},
                yaw=dict(LOCKED["yaw"], wheel_yaw_deg=1845.66, gyro_yaw_deg=1800.57),
                gate={"open": True, "reasons": []}, mapping={"mapping_mode": {"state": "active"}})
    said = lines(seen, {"/scan": 10.02, "/scan_unconfirmed": 0.0}, True)
    assert said["Antrieb"] == "bereit" and said["LiDAR"] == "10,0 Hz, freigegeben" and said["Freigabe"] == "OFFEN"
    assert said["Weg der Räder"] == "x +2,534 m   y −0,001 m"
    assert said["Drehung"] == "Räder +1845,7°   Lagesensor +1800,6°"
    assert said["Encoder"] == "links 50040   rechts −50045"
    assert said["Längste Pause"].startswith("0,022 s")


def test_the_rate_of_the_scans():
    assert round(per_second([100.0 + 0.1 * i for i in range(30)]), 6) == 10.0
    assert per_second([]) == per_second([100.0, 100.1]) == per_second([100.0, 100.0, 100.0]) == 0.0


def test_zero_has_no_minus():
    said = lines(dict(LOCKED, yaw=dict(LOCKED["yaw"], gyro_yaw_deg=-0.02, wheel_yaw_deg=-0.0)))
    assert said["Drehung"] == "Räder +0,0°   Lagesensor +0,0°"


def test_what_is_wrong_is_said_in_words():
    assert all("meldet sich nicht" in said or "?" in said or said == "kein Scan" for said in lines({}).values())
    drive = {"dry_run": False, "ready": False}
    assert "Not-Halt gedrückt" in lines({"drive": drive})["Antrieb"]
    assert "Not-Halt gedrückt" in lines({"drive": dict(drive, cannot_stop="both")})["Antrieb"]        # as while the switch is pressed
    assert "Der linke Motor antwortet nicht auf den Halt" in lines({"drive": dict(drive, cannot_stop="left")})["Antrieb"]
    assert "Der rechte Motor hat nicht mitgedreht" in lines({"drive": dict(drive, ready=True, motor_fault="right")})["Antrieb"]
    assert "Beide Motoren haben nicht mitgedreht" in lines({"drive": dict(drive, ready=True, motor_fault="both")})["Antrieb"]
    assert "losgelassen" in lines({"drive": dict(drive, ready=True, wait_for_zero=True)})["Antrieb"]
    assert lines({"drive": dict(drive, ready=True, motion_mode="steps")})["Antrieb"] == "bereit, fährt in kurzen Schritten"
    assert lines({"drive": dict(drive, ready=True, motion_mode="speed")})["Antrieb"] == "bereit"
    assert "Nullpunkt" in lines({"imu": {"ready": True}, "yaw": {"ready": False, "reason": "learning_bias"}})["Lagesensor"]
    assert lines({}, link=False)["Controller"] == "wird NICHT gehört"


def test_the_l2_has_a_line_only_when_it_is_switched_on():
    """Its latch was closed until a person opens it, and the table named only the mapping mode and the scan (L2 session, 2026-12-26)."""

    def said(latch, **programs):
        table = [line for line in report(LOCKED, {}, True, latch, programs) if line.startswith("L2")]
        return table[0][15:] if table else None

    assert said(None) is None
    well = dict(l2_driver=(True, "ok"), l2_filter=(True, "obstacles without robot and floor"))
    assert said("open", **well) == "Riegel offen, Treiber in Ordnung, Filter in Ordnung"
    assert said("closed: start; needs a person", **well).startswith("Riegel zu (seit dem Start, ein Mensch muss ihn öffnen), Treiber")
    assert said("closed: something new; waits for: a word", l2_driver=(False, "no packets")) == (
        "Riegel zu (something new, waits for: a word), Treiber no packets, Filter meldet sich nicht")


def test_it_knows_every_reason_that_the_programs_give():
    """A word that nobody has translated is shown as it is; the common ones must not be."""

    gate = (SRC / "homemy_motion_gate" / "homemy_motion_gate" / "gate_core.py").read_text()
    assert {key for key in GATE if f'"{key}"' not in gate} == set()
    mission = (SRC / "homemy_mission" / "homemy_mission" / "mission_core.py").read_text()
    assert {key for key in ORDERS if key and f'"{key}"' not in mission} == set()
    drive = (SRC / "homemy_drivebase" / "homemy_drivebase" / "drivebase_node.py").read_text()
    assert {key for key in SIDES if f"'{key}'" not in drive} == set()
    yaw = "".join(path.read_text() for path in (SRC / "homemy_state_estimation" / "homemy_state_estimation").glob("*.py"))
    assert {key for key in IMU if f'"{key}"' not in yaw} == set()
    l2 = {path.name: path.read_text() for path in (SRC / "homemy_l2" / "homemy_l2").glob("*.py")}
    assert f'"{LATCH[1:]}"' in l2["latch_node.py"] and all(f'"{name}: ' in l2[name.removeprefix("l2_") + "_node.py"] for name in L2_PROGRAMS)
    assert {key for key in CLOSED if key.rpartition(": ")[2] not in l2["latch.py"] + l2["latch_node.py"]} <= {"stopped: stop_zone"}
