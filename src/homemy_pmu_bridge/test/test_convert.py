"""Conversions from the PMU service status to ROS message contents (no ROS needed)."""
import math

from homemy_pmu_bridge import convert


def snap(**over):
    s = {"connected": True,
         "status": {"led_name": "READY", "led_text": "bereit", "pmu_state_text": "läuft", "motion_text": "gesperrt",
                    "inhibit": [], "requests": [], "uv_stage": 0, "temp_stage": 0, "current_stage": 0,
                    "ov_warning": False, "unsaved": False},
         "meas": {"batt_v": 39.5, "batt_a": 4.0, "charge_a": 0.0, "soc_pct": 81.2},
         "linux": {"state": "READY"}, "last_motion_enable": {"source": "ros"}}
    s.update(over)
    return s


def test_battery_sign_and_charging():
    b = convert.battery(snap())
    assert b["voltage"] == 39.5 and b["current"] == -4.0 and math.isclose(b["percentage"], 0.812)
    assert b["power_supply_status"] == convert.STATUS_DISCHARGING and b["present"]
    s = snap(meas={"batt_v": 41.0, "batt_a": 1.5, "charge_a": 3.0, "soc_pct": None})
    s["status"]["requests"] = ["Laden"]
    b = convert.battery(s)
    assert b["current"] == 1.5 and math.isnan(b["percentage"]) and b["power_supply_status"] == convert.STATUS_CHARGING
    s = snap(meas={"batt_v": 41.1, "batt_a": 0.015, "charge_a": 0.0, "soc_pct": 95.0})       # waiting at the charging station
    s["status"]["request_codes"] = ["STATION_SUPPLY"]
    assert convert.battery(s)["power_supply_status"] == convert.STATUS_NOT_CHARGING
    b = convert.battery({})
    assert math.isnan(b["voltage"]) and math.isnan(b["current"]) and not b["present"]


def test_diagnostic_levels():
    assert convert.diagnostic(snap())[0] == convert.OK
    s = snap()
    s["status"]["inhibit"] = ["Linux nicht bereit"]
    level, message, values = convert.diagnostic(s)
    assert level == convert.WARN and ("Sperrgründe", "Linux nicht bereit") in values
    s["status"]["led_name"] = "FAULT"
    assert convert.diagnostic(s)[0] == convert.ERROR
    assert convert.diagnostic({"connected": False})[0] == convert.STALE


def test_emergency_stop_is_never_guessed():
    s = snap()
    s["status"]["inhibit_bits"] = [1, 10]
    assert convert.emergency_stop(s) is False
    s["status"]["inhibit_bits"] = [5]
    assert convert.emergency_stop(s) is True
    for nobody_knows in ({}, snap(connected=False, status=s["status"]), snap(status=None), snap()):
        assert convert.emergency_stop(nobody_knows) is None


def test_number_of_the_last_emergency_stop():
    seq = lambda s: dict(convert.diagnostic(s)[2]).get("estop_seq")  # noqa: E731
    assert seq(snap(estop_seq=17)) == "17" and seq(snap(estop_seq=0)) == "0"
    assert seq(snap(estop_seq=None)) == "" and seq(snap()) == ""            # not known yet: wait
    assert seq(snap(estop_seq=17, connected=False)) is None                  # without the PMU nobody knows either


def test_nobody_mistakes_the_dummy_for_a_pmu():
    dummy, real = snap(dummy=True), snap()
    for s, says, text in ((dummy, "true", "PMU-Dummy, schaltet nichts"), (real, "false", "")):
        _, message, values = convert.diagnostic(s)
        assert dict(values)["dummy"] == says and message.startswith(text) and ("Dummy" in message) == (says == "true")
    assert convert.battery(dummy)["location"] == "dummy, not measured" and convert.battery(real)["location"] == "main"


def test_every_arm_has_to_be_free():
    assert convert.arms_free([(True, 9.6)], 10.0) and convert.arms_free([(True, 9.6), (True, 10.0)], 10.0)
    for other in ((False, 10.0), (True, 9.4), (False, float("-inf"))):                # not free, silent, never heard of
        assert not convert.arms_free([(True, 10.0), other], 10.0)


def test_power_of_wheels_and_arms():
    power = lambda s: [dict(convert.diagnostic(s)[2]).get(key) for key in ("drive_power", "hold")]  # noqa: E731
    assert power(snap(drive_power="on", hold="covered")) == ["on", "covered"]
    assert power(snap(drive_power="", hold="")) == ["", ""] and power(snap()) == ["", ""]           # not known
    assert power(snap(drive_power="on", hold="none", connected=False)) == [None, None]


def test_event():
    level, name, message, values = convert.event({"code": 0x0406, "name": "PERMIT_LOOP_OPEN", "severity": 2,
                                                  "text": "Not-Halt-Schleife offen", "value": 0, "severity_text": "Stopp"})
    assert level == convert.ERROR and name == "PMU 0x0406 PERMIT_LOOP_OPEN" and message == "Not-Halt-Schleife offen"
