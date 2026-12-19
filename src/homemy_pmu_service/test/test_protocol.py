"""Unit tests of the Linux-side CAN frame coding (contracts/hardware/pmu-can-interface.md). No hardware, no network."""
import struct

import pytest

from homemy_pmu_service import protocol as P
from homemy_pmu_service import web


def test_tables_from_contract():
    params, events, crc = P.load_tables()
    assert len(params) >= 70 and len(events) >= 50
    assert 0 < crc < 2**32
    assert all(e.get("bezeichnung") for e in events.values()), "every event needs a German label"
    assert all(p["min"] <= p["start"] <= p["max"] for p in params.values())
    assert params[0x0301]["name"] == "t_warn_dc" and params[0x0301]["einheit"] == "dC"


def test_heartbeat_and_command_encoding():
    hb = P.encode_heartbeat(257, P.LIFECYCLE.index("READY"), P.HB_FLAGS["MOTION_IDLE"] | P.HB_FLAGS["ARMS_PARKED"])
    assert hb == bytes([1, 3, 3, 0, 0, 0, 0, 0])
    assert P.encode_command(0x41, 300, b"\x03\x05") == bytes([0x41, 44, 3, 5, 0, 0, 0, 0])
    assert len(P.encode_command(0x01, 1, b"123456789")) == 8
    assert P.encode_time(0x0102030405) == bytes([5, 4, 3, 2, 1, 0, 0, 0])


def test_param_request_and_reply():
    f = P.encode_param_request(P.PARAM_OPS["WRITE"], 18, 0x0301, -5)
    assert f[0] == 0x22 and f[2:4] == b"\x01\x03" and struct.unpack("<i", f[4:])[0] == -5
    params, _, _ = P.load_tables()
    r = P.decode_param_reply(bytes([0x22, 4, 0x01, 0x03]) + struct.pack("<i", 600), params)
    assert r == {"op": 2, "seq": 2, "status": 4, "id": 0x0301, "value": 600}
    u = P.decode_param_reply(bytes([0x12, 0, 0x02, 0x00]) + struct.pack("<I", 0xFFFFFFF0), params)
    assert u["value"] == 0xFFFFFFF0                       # table CRC is u32, not negative


def test_status_decoding():
    inhibit = (1 << 5) | (1 << 14)
    d = bytes([7, 0x62, 3, 0b10]) + struct.pack("<H", inhibit) + bytes([0b1001_0110, 2])
    s = P.decode_status(d)
    assert s["pmu_state"] == 2 and s["led_state"] == 6 and s["motion_state"] == 3
    assert s["requests"] == ["Antriebe abschalten"]
    assert s["inhibit"] == ["Not-Halt-Schleife offen", "Fehler aktiv"]
    assert (s["uv_stage"], s["temp_stage"], s["current_stage"]) == (2, 1, 1)
    assert s["unsaved"] and not s["ov_warning"] and s["active_events"] == 2


def test_measurements_and_invalid_values():
    m = P.decode_meas_battery(struct.pack("<HhhH", 40123, -250, 0x7FFF, 0xFFFF))
    assert abs(m["batt_v"] - 40.123) < 1e-9 and abs(m["batt_a"] + 2.5) < 1e-9
    assert m["charge_a"] is None and m["soc_pct"] is None
    t = P.decode_meas_temperatures(struct.pack("<hhhh", 325, -12, 0x7FFF, 400))
    assert t == {"th20_c": pytest.approx(32.5), "th21_c": pytest.approx(-1.2), "j15_c": None, "ina_c": pytest.approx(40)}
    io = P.decode_meas_io(bytes([0b1000_0001, 0b100, 0b0011, 0, 10, 0, 2, 0]))
    assert io["inputs"]["MAIN_FAULT_ESP_N"] and io["inputs"]["MOTION_PERMIT_SENSE"]
    assert io["inputs"]["BUTTON_INT_N"] and not io["inputs"]["CHOP_ACTIVE_N"]
    assert io["outputs"]["ESP_MAIN_HOLD"] and io["outputs"]["ESP_MOTION_REQUEST"] and not io["outputs"]["ESP_WDI"]
    assert io["chop_on_ms"] == 10 and io["chop_switch_ons"] == 2


def test_event_and_command_reply():
    e = P.decode_event(bytes([0x02, 0x07, 0, 9]) + struct.pack("<i", 5))
    assert e == {"code": 0x0702, "severity": 0, "seq_low": 9, "value": 5}
    r = P.decode_command_reply(bytes([1, 7, 2, 6, 0, 0, 0, 0]))
    assert r["result"] == 2 and P.INHIBIT_DE[r["reason"] - 1] == "Not-Halt-Schleife offen"


def test_password_hash():
    h = web.hash_password("ein langes passwort", iterations=1000)
    assert h.startswith("pbkdf2_sha256$1000$")
    assert web.check_password("ein langes passwort", h)
    assert not web.check_password("falsch", h)
    assert not web.check_password("x", "kaputt")
    assert web.hash_password("a", 1000) != web.hash_password("a", 1000)     # salted
