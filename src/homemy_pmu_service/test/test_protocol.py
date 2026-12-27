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


def test_hold_status_decoding():
    assert P.decode_hold_status(bytes([2, 1, 0xD2, 0x04, 0x56, 0x02, 0, 0])) == {
        "hold": P.HOLD_HOLDING, "drive_power": "off", "drive_v": pytest.approx(1.234), "left_s": 598}
    assert P.decode_hold_status(bytes([0, 0, 255, 255, 255, 255, 0, 0])) == {"hold": P.HOLD_NONE, "drive_power": "", "drive_v": None, "left_s": None}
    assert P.decode_hold_status(bytes([9, 9, 0, 0, 0, 0, 0, 0]))["drive_power"] == ""          # a newer PMU: not known


def test_param_request_and_reply():
    f = P.encode_param_request(P.PARAM_OPS["WRITE"], 18, 0x0301, -5)
    assert f[0] == 0x22 and f[2:4] == b"\x01\x03" and struct.unpack("<i", f[4:])[0] == -5
    params, _, _ = P.load_tables()
    r = P.decode_param_reply(bytes([0x22, 4, 0x01, 0x03]) + struct.pack("<i", 600), params)
    assert r == {"op": 2, "seq": 2, "status": 4, "id": 0x0301, "value": 600}
    u = P.decode_param_reply(bytes([0x12, 0, 0x02, 0x00]) + struct.pack("<I", 0xFFFFFFF0), params)
    assert u["value"] == 0xFFFFFFF0                       # table CRC is u32, not negative


def test_settings_message_after_update():
    from homemy_pmu_service.bridge import PmuBridge
    b = PmuBridge.__new__(PmuBridge)
    b.params, _, _ = P.load_tables()
    assert b.settings_message({0x0101: 33500}, {0x0101: 33500, 0x0A01: 2}) == "Alle Einstellungen sind unverändert."
    text = b.settings_message({0x0101: 34000, 0x0203: 40000}, {0x0101: 33500, 0x0203: 40000})
    assert "Unterspannung Stufe 1: Warnung: 34000 → 33500 mV" in text and "Stopp über" not in text


def test_busy_reply_is_repeated():
    from homemy_pmu_service.bridge import PmuBridge
    import threading
    b = PmuBridge.__new__(PmuBridge)
    b.params, _, _ = P.load_tables()
    b.req_lock, b.param_seq, sent = threading.RLock(), 0, []

    def request(req_id, reply_id, frame, match, timeout, retries):
        sent.append(bytes(frame))
        return bytes([frame[0], P.PS_BUSY if len(sent) < 3 else 0, 0, 0, 7, 0, 0, 0])
    b._request = request
    r = b.param("SAVE_ALL")
    assert r["status"] == 0 and r["value"] == 7 and len(sent) == 3 and len({f[0] for f in sent}) == 3


def test_status_decoding():
    inhibit = (1 << 5) | (1 << 14)
    d = bytes([7, 0x62, 3, 0b10]) + struct.pack("<H", inhibit) + bytes([0b1001_0110, 2])
    s = P.decode_status(d)
    assert s["pmu_state"] == 2 and s["led_state"] == 6 and s["motion_state"] == 3
    assert s["requests"] == ["Antriebe abschalten"] and s["request_codes"] == ["DRIVES_OFF"]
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


def _recording(fast, slow, trig_fast=2, trig_slow=1, code=0x0406, fmt=2):
    """Image after contracts/hardware/pmu-recorder.md: header, fast block, slow block."""
    import zlib
    data = b"".join(fast + slow)
    size = 64 + len(data)
    h = bytearray(64)
    struct.pack_into("<IHHIHBBIIHHHHHHIIII", h, 0, 0x52554D50, fmt, 24 if fmt == 1 else 26, 7, code, 2, 0, 1797681000, 12345,
                     len(fast), 10, len(slow), 100, trig_fast, trig_slow, 0x000102, 0xA47470CB, size,
                     zlib.crc32(data) & 0xFFFFFFFF)
    struct.pack_into("<I", h, 60, zlib.crc32(bytes(h[:60])) & 0xFFFFFFFF)
    return bytes(h) + data


def _sample(batt_mv, motion_mv, motion_10ma, drive_mv=0xFFFF):
    return P.SAMPLE.pack(batt_mv, 300, batt_mv - 5, motion_mv, motion_10ma, 0x7FFF, 321, 330, 0x7FFF,
                         0b11110111111, 0x32, 0x13, 0x04, 0b1010101) + struct.pack("<H", drive_mv)


def test_recording_decode_and_csv():
    _, events, _ = P.load_tables()
    fast = [_sample(40000, 39000, 2600, 38900), _sample(39900, 38000, 2600), _sample(39950, 0, 0), _sample(40000, 0, 0)]
    slow = [_sample(40000, 0, 0), _sample(39800, 39000, 1800)]
    img = _recording(fast, slow)
    rec = P.decode_recording(img, events)
    assert rec["header_ok"] and rec["data_ok"] and rec["text"] == "Not-Halt-Schleife offen"
    assert rec["firmware_version"] == "0.1.2" and rec["unix_s"] == 1797681000
    f = rec["fast"]
    assert f["samples"] == 4 and f["columns"]["t"] == [-0.02, -0.01, 0.0, 0.01]
    assert f["columns"]["motion_v"][1] == 38.0 and f["columns"]["motion_a"][0] == 26.0
    assert f["columns"]["charge_a"][0] is None and f["columns"]["j15_c"][0] is None     # invalid stays empty
    assert f["columns"]["th20_c"][0] == pytest.approx(32.1)
    assert f["columns"]["pmu_state"][0] == 2 and f["columns"]["led_state"][0] == 3
    assert f["columns"]["motion_state"][0] == 3 and f["columns"]["uv_stage"][0] == 1
    assert f["columns"]["current_stage"][0] == 1 and f["columns"]["outputs"][0] == 0b10101
    assert f["columns"]["drive_v"][:2] == [38.9, None]
    old = P.decode_recording(_recording([s[:24] for s in fast], [s[:24] for s in slow], fmt=1), events)      # firmware 0.1
    assert old["data_ok"] and old["fast"]["columns"]["motion_v"] == f["columns"]["motion_v"] and set(old["slow"]["columns"]["drive_v"]) == {None}
    assert rec["slow"]["columns"]["t"] == [-0.1, 0.0]
    csv = P.recording_csv(rec).splitlines()
    assert len(csv) == 2 + 4 + 2 and csv[0].startswith("# Aufzeichnung 7") and "in Ordnung" in csv[0]
    assert csv[2].startswith("fein;-0,02;40,0;3,0;") and csv[-1].startswith("grob;0,0;39,8")
    bad = bytearray(img)
    bad[70] ^= 1                                          # one bit of data flipped
    assert not P.decode_recording(bytes(bad), events)["data_ok"]
    bad = bytearray(img)
    bad[0] ^= 1
    with pytest.raises(ValueError):
        P.decode_recording(bytes(bad), events)


def test_trend_entry():
    d = P.TREND.pack(5, 1797681000, 60, 39500, 39800, 2500, 800, 0xFFFF, 0x7FFF, 412, 280, 0, 0x32, 0x13)
    e = P.decode_trend_entry(d)
    assert e["seq"] == 5 and e["batt_min_v"] == 39.5 and e["batt_max_a"] == 25.0 and e["board_max_c"] == 41.2
    assert e["motion_mean_v"] is None and e["motion_max_a"] is None and e["uv_stage"] == 1


def test_log_and_trend_are_read_past_lost_numbers():
    """The PMU skips numbers that were lost in a power failure; every entry carries its own."""
    from homemy_pmu_service.bridge import PmuBridge
    there = [n for n in range(1, 301) if n not in (7, 120, 121, 241)]

    class Pmu:
        events_table = {}

        def bulk(self, q, timeout=1.0):
            if q[0] in (0x02, 0x06):
                return bytes([q[0], 0]) + struct.pack("<II", 1, 300) + struct.pack("<H" if q[0] == 0x02 else "<IH", *(
                    [2048] if q[0] == 0x02 else [2048, 10]))
            first, want = struct.unpack("<IB", q[1:6])
            got = [n for n in there if n >= first][:want]
            return bytes([q[0], 0, len(got)]) + b"".join(struct.pack("<I", n) + bytes(28) for n in got)
    assert [e["seq"] for e in PmuBridge.read_log(Pmu(), 300)] == there
    assert [e["seq"] for e in PmuBridge.read_trend(Pmu(), 300)["entries"]] == there
