"""End-to-end test: simulated PMU (real firmware core, firmware/pmu-esp32/sim) + bridge + service page API.

Needs the simulator binary:  cmake -S firmware/pmu-esp32/sim -B firmware/pmu-esp32/build/sim && cmake --build ...
Skipped when it is missing. Uses only loopback UDP/HTTP on free ports and a temporary state directory.
"""
import fcntl
import hashlib
import json
import os
import random
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from homemy_pmu_service import protocol as P
from homemy_pmu_service import web
from homemy_pmu_service.bridge import PmuBridge, UdpTransport

SIM = P.REPO / "firmware" / "pmu-esp32" / "build" / "sim" / "pmu_sim"
PASSWORD = "nur-fuer-den-test-1"


PLACES = []                                         # locks of the last places that this process took


def free_udp_ports(n):
    """n consecutive free UDP ports starting at an even port (simulator uses port and port + 2). A lock file keeps other test
    processes off them: two had found the same ports free and then talked to each other's simulator (2026-12-26). Below 7400, see
    own_place in homemy_pmu_bridge/test/chain_support.py."""
    first = os.getpid() % 90
    for base in (5800 + (first + i) % 90 * 10 for i in range(90)):
        lock, socks = open(Path(tempfile.gettempdir()) / f"homemy_udp_{base}", "w"), []
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            for p in range(base, base + n):
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.bind(("127.0.0.1", p))
                socks.append(s)
            PLACES[:] = PLACES[-2:] + [lock]        # a test needs two at most
            return base
        except OSError:
            lock.close()
        finally:
            for s in socks:
                s.close()
    raise RuntimeError("no free ports")


class Client:
    def __init__(self, base):
        self.base = base
        self.cookie = None

    def call(self, path, body=None, header=True):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data)
        if body is not None:
            req.add_header("Content-Type", "application/json")
            if header:
                req.add_header("X-PMU-Request", "1")
        if self.cookie:
            req.add_header("Cookie", self.cookie)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                if r.headers.get("Set-Cookie"):
                    self.cookie = r.headers["Set-Cookie"].split(";")[0]
                return r.status, self._decode(r), r.headers
        except urllib.error.HTTPError as e:
            return e.code, self._decode(e), e.headers

    @staticmethod
    def _decode(r):
        data = r.read()
        ctype = r.headers.get("Content-Type", "")
        if "json" in ctype:
            return json.loads(data or b"{}")
        return data.decode("utf-8-sig") if ctype.startswith("text/") else data

    def upload(self, image, version=""):
        req = urllib.request.Request(self.base + "/api/update", data=image, method="POST")
        req.add_header("Content-Type", "application/octet-stream")
        req.add_header("X-PMU-Request", "1")
        req.add_header("X-PMU-Version", version)
        req.add_header("Cookie", self.cookie)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def state(self):
        return self.call("/api/state")[1]

    def wait(self, cond, timeout=5.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            s = self.state()
            if s.get("status") and cond(s):
                return s
            time.sleep(0.1)
        raise AssertionError(f"condition not reached, last state: {s.get('status')}")


@pytest.fixture()
def world(tmp_path):
    if not SIM.is_file():
        pytest.skip("simulator not built")
    base = free_udp_ports(3)                    # base: PMU rx, base+1: service rx, base+2: simulator control
    sim = subprocess.Popen([str(SIM), "--port", str(base), "--peer-port", str(base + 1), "--state", str(tmp_path)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    bridge = PmuBridge(UdpTransport(base, base + 1), linux_state="READY").start()
    server = web.ServiceServer(("127.0.0.1", 0), bridge, web.hash_password(PASSWORD, iterations=1000))
    server.allow_linux_override = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    client = Client(f"http://127.0.0.1:{server.server_address[1]}")
    yield client, server, bridge
    server.shutdown()
    bridge.stop()
    sim.terminate()
    sim.wait(5)


def test_login_and_request_protection(world):
    c, _, _ = world
    status, body, headers = c.call("/")
    assert status == 200 and "<title>PMU-Service</title>" in body and "default-src 'self'" in headers["Content-Security-Policy"]
    assert c.call("/static/../web.py")[0] == 404
    assert c.call("/api/state")[0] == 401
    assert c.call("/api/login", {"password": "falsch"})[0] == 401
    assert c.call("/api/login", {"password": PASSWORD}, header=False)[0] == 403
    assert c.call("/api/login", {"password": PASSWORD})[0] == 200
    assert c.call("/api/command", {"command": "LED_TEST"}, header=False)[0] == 403
    assert c.call("/api/command", {"command": "GIBT_ES_NICHT"})[0] == 400
    assert c.call("/api/state")[0] == 200


def test_expired_login_still_shows_and_stops(world):
    c, server, bridge = world
    ready(c)
    for token in server.sessions:
        server.sessions[token] = time.time() - 1                                    # eight hours without a request
    status, s, _ = c.call("/api/state")
    assert status == 200 and s["login"] is False and s["status"]
    for cmd in ("MOTION_STOP_NOW", "MOTION_STOP_PLANNED"):
        status, r, _ = c.call("/api/command", {"command": cmd})
        assert status == 200 and r["result"] in (0, 1)
    assert c.call("/api/command", {"command": "MOTION_ENABLE"})[0] == 401            # everything else needs the login
    assert c.call("/api/param", {"id": 0x0701, "value": 50})[0] == 401
    assert c.call("/api/params")[0] == 401
    c.cookie = "pmu_session=unbekannt"
    assert c.call("/api/state")[0] == 401 and c.call("/api/command", {"command": "MOTION_STOP_NOW"})[0] == 401


def test_other_table_allows_only_reading_and_stopping(world):
    c, server, bridge = world
    ready(c)
    bridge.table_crc ^= 1
    for path, body in (("/api/param", {"id": 0x0701, "value": 50}), ("/api/params/save", {}),
                       ("/api/command", {"command": "MOTION_ENABLE"}), ("/api/command", {"command": "SERVICE_CLEAR"})):
        status, r, _ = c.call(path, body)
        assert status == 409 and "passt nicht zum Vertrag" in r["error"]
    assert c.call("/api/command", {"command": "MOTION_STOP_NOW"})[0] == 200


def test_new_pmu_save_enable_and_emergency_loop(world):
    c, server, bridge = world
    c.call("/api/login", {"password": PASSWORD})
    s = c.wait(lambda s: s["connected"])
    # A new PMU has no stored parameter set: fault, drives inhibited (FW-04).
    assert s["status"]["led_name"] == "FAULT" and "Einstellungssatz ungültig" in s["status"]["inhibit"]

    status, params, _ = c.call("/api/params")
    assert status == 200 and params["contract_crc"] == params["pmu_crc"] and len(params["params"]) == len(bridge.params)
    t_warn = next(p for p in params["params"] if p["name"] == "t_warn_dc")
    assert t_warn["active"] == t_warn["start"] == 600

    r = c.call("/api/param", {"id": t_warn["id"], "value": 550})[1]
    assert r["status"] == 0 and r["value"] == 550
    r = c.call("/api/param", {"id": t_warn["id"], "value": 900})[1]
    assert r["status_text"] == "über dem Höchstwert" and r["value"] == 550
    c.wait(lambda s: s["status"]["unsaved"])
    assert c.call("/api/params/save", {})[1]["status"] == 0
    c.wait(lambda s: not s["status"]["unsaved"] and any(e["name"] == "PARAM_SAVED" for e in s["events"]))

    assert c.call("/api/command", {"command": "FAULT_ACKNOWLEDGE"})[1]["result_text"] == "erledigt"
    c.wait(lambda s: s["status"]["led_name"] == "READY" and not s["status"]["inhibit"])
    assert c.call("/api/command", {"command": "MOTION_ENABLE"})[1]["result_text"] == "angenommen"
    c.wait(lambda s: s["status"]["motion_text"] == "freigegeben" and s["meas"]["motion_v"] > 35)

    # Emergency loop opens: hardware drops the bus, PMU locks and reports it.
    assert c.call("/api/sim", {"cmd": "permit 0"})[1]["reply"].startswith("ok")
    s = c.wait(lambda s: s["status"]["motion_text"] == "gesperrt" and "Not-Halt-Schleife offen" in s["status"]["inhibit"])
    r = c.call("/api/command", {"command": "MOTION_ENABLE"})[1]
    assert r["result_text"] == "abgelehnt" and r["reason_text"] == "Not-Halt-Schleife offen"

    # The stored value survives; the Linux state can only be overridden in the simulation.
    assert bridge.param("READ_STORED", t_warn["id"])["value"] == 550
    server.allow_linux_override = False
    assert c.call("/api/linux", {"state": "OPERATING"})[0] == 403


def test_heartbeat_loss_locks_motion(world):
    c, _, bridge = world
    c.call("/api/login", {"password": PASSWORD})
    c.wait(lambda s: s["connected"])
    c.call("/api/params/save", {})
    c.call("/api/command", {"command": "FAULT_ACKNOWLEDGE"})
    c.wait(lambda s: s["status"]["led_name"] == "READY" and not s["status"]["inhibit"])   # start delay over
    assert c.call("/api/command", {"command": "MOTION_ENABLE"})[1]["result_text"] == "angenommen"
    c.wait(lambda s: s["status"]["motion_text"] == "freigegeben")
    bridge.send_heartbeat = False
    s = c.wait(lambda s: s["status"]["motion_text"] == "gesperrt", timeout=3)
    assert "kein Lebenszeichen von Linux" in s["status"]["inhibit"]


def test_arms_first(world):
    """Failed battery measurement, then an empty battery: the PMU asks for parked arms and locks only afterwards."""
    c, _, bridge = world
    ready(c)
    bridge.sim_park_s = 1.0
    seen = []

    def enable_and_break(cmd):
        c.wait(lambda s: not s["status"]["inhibit"], timeout=15)
        assert c.call("/api/command", {"command": "MOTION_ENABLE"})[1]["result_text"] == "angenommen"
        c.wait(lambda s: s["status"]["motion_text"] == "freigegeben")
        assert c.call("/api/sim", {"cmd": cmd})[1]["reply"] == "ok"
        s = c.wait(lambda s: s["status"]["motion_text"] == "stoppt geordnet", timeout=8)
        t0 = time.monotonic()
        assert "Arme ablegen" in s["status"]["requests"] and "Fehler aktiv" not in s["status"]["inhibit"]
        assert "ARMS_PARKED" not in s["linux"]["flags"]
        s = c.wait(lambda s: s["status"]["motion_text"] == "gesperrt")
        assert 0.8 < time.monotonic() - t0 < 2.5 and "ARMS_PARKED" in s["linux"]["flags"]
        seen.extend(e["name"] for e in s["events"])
        assert next(e for e in s["events"] if e["name"] == "MOTION_STOPPED_PLANNED")["value"] == 0
        return s

    enable_and_break("ina 0")
    c.wait(lambda s: "Fehler aktiv" in s["status"]["inhibit"])
    c.call("/api/sim", {"cmd": "ina 1"})
    s = enable_and_break("battery 32.9")
    assert "Herunterfahren angefordert" in s["status"]["requests"]
    assert {"MEAS_INVALID", "UV_SHUTDOWN"} <= set(seen) and "DIP_STOP" not in seen


def test_switching_on_with_an_empty_battery_is_refused(world):
    c, _, _ = world
    ready(c)
    assert c.call("/api/param", {"id": 0x0404, "value": 1000})[1]["status"] == 0       # switches off 1 s after Linux
    for cmd in ("SHUTDOWN_REQUEST", "POWEROFF_READY"):
        assert c.call("/api/command", {"command": cmd})[1]["result"] in (0, 1)
    end = time.monotonic() + 8
    while c.state()["connected"] and time.monotonic() < end:
        time.sleep(0.2)
    c.call("/api/sim", {"cmd": "battery 33.3"})
    c.call("/api/sim", {"cmd": "button"})
    s = c.wait(lambda s: s["connected"] and s["status"]["led_name"] == "BATTERY_EMPTY")
    assert s["status"]["led_text"] == "Akku leer, zuerst laden"
    e = next(e for e in s["events"] if e["name"] == "START_REFUSED")
    assert abs(e["value"] - 33300) < 60 and "Akku zu schwach" in e["text"]
    end = time.monotonic() + 8
    while c.state()["connected"] and time.monotonic() < end:                           # the hardware switches off
        time.sleep(0.2)
    assert not c.state()["connected"]
    c.call("/api/sim", {"cmd": "battery 34"})                                          # charged a little
    c.call("/api/sim", {"cmd": "button"})
    time.sleep(1.5)
    assert c.state()["connected"] and c.state()["status"]["led_name"] != "BATTERY_EMPTY"


NO_CHARGE = "Laden oder Ladestromsensor ohne Signal"
STATION = "Ladestation versorgt den Roboter"


def test_warning_before_enable_and_button_held(world):
    c, _, bridge = world
    ready(c)
    bridge.sim_park_s = 1.0
    t0 = time.monotonic()
    assert c.call("/api/command", {"command": "MOTION_ENABLE"})[1]["result_text"] == "angenommen"
    s = c.wait(lambda s: s["status"]["led_name"] == "MOTION_WARNING")
    assert s["status"]["motion_text"] == "warnt und prüft" and s["meas"]["motion_v"] < 12
    c.wait(lambda s: s["status"]["motion_text"] == "freigegeben" and s["status"]["led_name"] == "READY")
    assert 2.0 < time.monotonic() - t0 < 3.5
    t0 = time.monotonic()
    c.call("/api/sim", {"cmd": "button 7"})                                            # held for 7 s
    c.wait(lambda s: s["status"]["motion_text"] == "gesperrt" and "Herunterfahren angefordert" in s["status"]["requests"])
    s = c.wait(lambda s: s["status"]["led_name"] == "BUTTON_HELD")
    assert 2.9 < time.monotonic() - t0 < 4.5 and s["status"]["led_text"].startswith("Taster gehalten")
    s = c.wait(lambda s: any(e["name"] == "BUTTON_FORCED_OFF" for e in s["events"]) and not s["connected"], timeout=8)
    assert next(e for e in s["events"] if e["name"] == "POWER_OFF")["value"] == 0x050B


def test_charging_locks_and_releases(world):
    c, _, _ = world
    c.call("/api/login", {"password": PASSWORD})
    c.wait(lambda s: s["connected"])
    c.call("/api/params/save", {})
    c.call("/api/command", {"command": "FAULT_ACKNOWLEDGE"})
    c.wait(lambda s: s["status"]["led_name"] == "READY" and not s["status"]["inhibit"])
    assert c.call("/api/sim", {"cmd": "charger 2"})[1]["reply"] == "ok"           # robot on the station
    s = c.wait(lambda s: "Laden" in s["status"]["requests"] and NO_CHARGE in s["status"]["inhibit"])
    assert s["meas"]["charge_a"] == pytest.approx(2.0, abs=0.05)
    assert any(e["name"] == "CHARGING_START" for e in s["events"])
    r = c.call("/api/command", {"command": "MOTION_ENABLE"})[1]
    assert r["result_text"] == "abgelehnt" and r["reason_text"] == NO_CHARGE
    c.call("/api/sim", {"cmd": "charger 0"})                                      # station switches off
    s = c.wait(lambda s: NO_CHARGE not in s["status"]["inhibit"], timeout=8)
    assert s["status"]["motion_text"] == "gesperrt" and any(e["name"] == "CHARGING_END" for e in s["events"])
    c.call("/api/sim", {"cmd": "load 0.015"})                                     # battery full: the station only supplies the computer
    s = c.wait(lambda s: STATION in s["status"]["inhibit"], timeout=8)
    assert s["status"]["request_codes"] == ["STATION_SUPPLY"] and any(e["name"] == "STATION_SUPPLY" for e in s["events"])
    r = c.call("/api/command", {"command": "MOTION_ENABLE"})[1]
    assert r["result_text"] == "abgelehnt" and r["reason_text"] == STATION
    c.call("/api/sim", {"cmd": "load 3"})                                         # the robot leaves, the battery takes over
    c.wait(lambda s: not s["status"]["inhibit"], timeout=8)
    c.call("/api/sim", {"cmd": "hall 0"})                                         # sensor cable pulled
    s = c.wait(lambda s: NO_CHARGE in s["status"]["inhibit"])
    assert any(e["name"] == "HALL_NO_SIGNAL" for e in s["events"])
    r = c.call("/api/param", {"id": 0x0508, "value": 0})[1]                       # set up without the sensor
    s = c.wait(lambda s: NO_CHARGE not in s["status"]["inhibit"] and any(e["name"] == "CHARGE_SENSOR_OFF" for e in s["events"]))
    assert r["status"] == 0 and s["meas"]["charge_a"] is None


def fake_image(version, size=30000):
    """Looks like an ESP-IDF app image: magic byte, app description with the version text."""
    img = bytearray(random.Random(version).randbytes(size))
    img[0] = 0xE9
    struct.pack_into("<I", img, 32, 0xABCD5432)
    img[48:80] = version.encode().ljust(32, b"\0")
    return bytes(img)


def ready(c):
    c.call("/api/login", {"password": PASSWORD})
    c.wait(lambda s: s["connected"])
    c.call("/api/params/save", {})
    c.call("/api/command", {"command": "FAULT_ACKNOWLEDGE"})
    c.wait(lambda s: s["status"]["led_name"] == "READY" and not s["status"]["inhibit"])


def wait_update(c, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        u = c.call("/api/update")[1]
        if u["update"]["state"] in ("done", "failed"):
            return u
        time.sleep(0.3)
    raise AssertionError("update did not finish")


def test_log_from_pmu_flash(world):
    c, _, _ = world
    ready(c)
    status, r, _ = c.call("/api/log?count=50")
    assert status == 200 and r["entries"] and r["entries"][0]["name"] == "POWER_ON"
    names = [e["name"] for e in r["entries"]]
    assert "PARAM_SAVED" in names and all(e["seq"] == i + 1 for i, e in enumerate(r["entries"]))


def known_estop(c, timeout=5.0):
    return c.wait(lambda s: s["estop_seq"] is not None, timeout)["estop_seq"]


def test_number_of_the_last_emergency_stop(world):
    """estop_seq tells the robot software afterwards whether an emergency stop came in between (contracts/ros/pmu-linux.md)."""
    c, _, bridge = world
    bridge.follow_emergency_stops()
    ready(c)
    assert known_estop(c) == 0                                                   # the log holds none

    def enable():
        c.wait(lambda s: not s["status"]["inhibit"])
        assert c.call("/api/command", {"command": "MOTION_ENABLE"})[1]["result_text"] == "angenommen"
        c.wait(lambda s: s["status"]["motion_text"] == "freigegeben")

    def locked():
        return c.wait(lambda s: s["status"]["motion_text"] == "gesperrt")
    enable()
    c.call("/api/sim", {"cmd": "permit 0"})
    assert "Not-Halt-Schleife offen" in locked()["status"]["inhibit"]
    bridge.send_heartbeat = False                                                # a second reason, later in the log
    c.wait(lambda s: "kein Lebenszeichen von Linux" in s["status"]["inhibit"])
    bridge.send_heartbeat = True
    c.call("/api/sim", {"cmd": "permit 1"})
    c.wait(lambda s: not s["status"]["inhibit"])
    first = known_estop(c)
    names = {e["seq"]: e["name"] for e in c.call("/api/log?count=50")[1]["entries"]}
    assert names[first] == "PERMIT_LOOP_OPEN" and "HEARTBEAT_LOST" in [n for seq, n in names.items() if seq > first]

    enable()                                                                     # another reason alone changes nothing
    c.call("/api/command", {"command": "MOTION_STOP_NOW"})
    locked()
    assert known_estop(c) == first

    enable()                                                                     # a tap on the button, and its message is lost
    receive = bridge.t.recv
    bridge.t.recv = lambda: (lambda f: None if f and f[0] == P.ID_EVENT else f)(receive())
    c.call("/api/sim", {"cmd": "permit 0"})
    time.sleep(0.03)
    c.call("/api/sim", {"cmd": "permit 1"})
    locked()
    assert known_estop(c) > first


def test_number_of_the_last_emergency_stop_outlives_restarts(tmp_path):
    """Service and PMU start again, the PMU without warning: the number comes from its log."""
    if not SIM.is_file():
        pytest.skip("simulator not built")
    base = free_udp_ports(3)

    def start():
        sim = subprocess.Popen([str(SIM), "--port", str(base), "--peer-port", str(base + 1), "--state", str(tmp_path)],
                               stdout=subprocess.DEVNULL)
        bridge = PmuBridge(UdpTransport(base, base + 1), linux_state="READY").start()
        bridge.follow_emergency_stops()
        return sim, bridge

    def number(bridge, not_this=None):
        end = time.monotonic() + 8
        while time.monotonic() < end:
            if bridge.snapshot()["estop_seq"] not in (None, not_this):
                return bridge.snapshot()["estop_seq"]
            time.sleep(0.05)
        raise AssertionError("no number")
    sim, bridge = start()
    try:
        assert number(bridge) == 0
        bridge.t.sim_control("permit 0")
        time.sleep(0.3)
        bridge.t.sim_control("permit 1")
        seq = number(bridge, not_this=0)
        sim.kill()
        sim.wait(5)
        assert bridge.snapshot()["estop_seq"] == seq
        sim2 = subprocess.Popen([str(SIM), "--port", str(base), "--peer-port", str(base + 1), "--state", str(tmp_path)],
                                stdout=subprocess.DEVNULL)                       # the PMU alone: its log may hold more now
        time.sleep(1.5)
        assert number(bridge) == seq
        sim2.kill()
        sim2.wait(5)
        bridge.stop()
        sim, bridge = start()
        assert number(bridge) == seq
    finally:
        bridge.stop()
        sim.kill()
        sim.wait(5)


def test_firmware_update_over_can(world):
    c, _, bridge = world
    ready(c)
    assert c.call("/api/update")[1]["firmware_version"] == "0.1.0"
    assert c.upload(b"\x00" * 100)[0] == 400                                 # not an ESP32 image
    assert c.upload(b"\xe9" + b"\x00" * 100)[0] == 400                       # no version in it, none given

    # Wrong checksum: the PMU refuses at the end and keeps the running firmware.
    r = bridge.bulk(bytes([0x10]) + struct.pack("<I", 10) + bytes(32) + struct.pack("<I", 0x000200), timeout=10)
    assert r[:2] == b"\x90\x00"
    assert bridge.bulk(bytes([0x11]) + struct.pack("<I", 0) + b"\xe9" * 10)[:2] == b"\x91\x00"
    assert bridge.bulk(b"\x12")[:2] == b"\x92\x05"

    image = fake_image("0.2.0")
    status, r = c.upload(image)
    assert status == 200 and r["version"] == "0.2.0"
    u = wait_update(c)
    assert u["update"]["state"] == "done", u
    assert u["firmware_version"] == "0.2.0" and "Alle Einstellungen sind unverändert" in u["update"]["message"]
    s = c.state()
    names = [e["name"] for e in s["events"]]
    assert {"UPDATE_STARTED", "UPDATE_INSTALLED", "UPDATE_CONFIRMED"} <= set(names)
    assert "Update läuft" not in s["status"]["inhibit"]


def test_update_without_confirmation_rolls_back(world):
    c, _, bridge = world
    ready(c)
    assert c.call("/api/param", {"id": 0x0804, "value": 30})[1]["status"] == 0      # update_confirm_s: 30 s
    c.call("/api/params/save", {})
    bridge.update_firmware(fake_image("0.3.0"), confirm=False)
    assert c.call("/api/update")[1]["firmware_version"] == "0.3.0"
    s = c.wait(lambda s: "Update läuft" in s["status"]["inhibit"])
    r = c.call("/api/command", {"command": "MOTION_ENABLE"})[1]
    assert r["result_text"] == "abgelehnt" and r["reason_text"] == "Update läuft"
    end = time.monotonic() + 45
    while time.monotonic() < end and c.call("/api/update")[1]["firmware_version"] != "0.1.0":
        time.sleep(1)
    assert c.call("/api/update")[1]["firmware_version"] == "0.1.0"
    rolled = [e for e in c.state()["events"] if e["name"] == "UPDATE_ROLLED_BACK"]
    assert rolled and rolled[0]["value"] == 0x000300


def test_update_command_line(tmp_path):
    """The bench tool: 'update' with and without confirmation, against its own simulated PMU."""
    if not SIM.is_file():
        pytest.skip("simulator not built")
    base = free_udp_ports(3)
    sim = subprocess.Popen([str(SIM), "--port", str(base), "--peer-port", str(base + 1), "--state", str(tmp_path)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        bridge = PmuBridge(UdpTransport(base, base + 1), linux_state="READY").start()
        time.sleep(0.5)
        assert bridge.param("SAVE_ALL")["status"] == 0                   # a commissioned PMU has a parameter set
        bridge.stop()
        image = tmp_path / "pmu.bin"
        image.write_bytes(fake_image("0.4.0"))
        cmd = [sys.executable, "-m", "homemy_pmu_service", "update", "--sim", "--sim-port", str(base),
               "--local-port", str(base + 1), "--file", str(image)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd=Path(__file__).resolve().parents[1])
        assert r.returncode == 0, r.stdout + r.stderr
        assert "Version 0.4.0 läuft und ist bestätigt" in r.stdout
        image.write_bytes(fake_image("0.5.0"))
        r = subprocess.run(cmd + ["--no-confirm"], capture_output=True, text=True, timeout=120,
                           cwd=Path(__file__).resolve().parents[1])
        assert r.returncode == 0 and "nicht bestätigt" in r.stdout, r.stdout + r.stderr
        r = subprocess.run(cmd[:-2] + ["--file", str(tmp_path / "fehlt.bin")], capture_output=True, text=True)
        assert r.returncode != 0
    finally:
        sim.terminate()
        sim.wait(5)


def test_recordings_and_trend(world):
    c, _, bridge = world
    c.call("/api/login", {"password": PASSWORD})
    c.wait(lambda s: s["connected"])
    assert c.call("/api/param", {"id": 0x0A03, "value": 1})[1]["status"] == 0      # trend every second
    c.wait(lambda s: any(e["name"] == "RECORDING_SAVED" for e in s["events"]), timeout=10)
    status, r, _ = c.call("/api/recordings")
    assert status == 200 and r["recordings"][0]["name"] == "PARAM_SET_INVALID"    # a new PMU records its first fault
    slot = r["recordings"][0]["slot"]
    status, rec, _ = c.call(f"/api/recordings/{slot}")
    assert status == 200 and rec["header_ok"] and rec["data_ok"] and rec["fast"]["samples"] > 400
    assert rec["fast"]["columns"]["batt_v"][-1] == pytest.approx(39.76, abs=0.05)
    status, csv, headers = c.call(f"/api/recordings/{slot}.csv")
    assert status == 200 and "attachment" in headers["Content-Disposition"]
    status, _, headers = c.call(f"/api/recordings/{slot}.bin")
    assert status == 200 and int(headers["Content-Length"]) == rec["size"]
    assert c.call("/api/recordings/99")[0] == 504                                   # empty slot
    assert c.call("/api/recordings/x.csv")[0] == 400
    time.sleep(3)
    status, t, _ = c.call("/api/trend?count=50")
    assert status == 200 and t["period_s"] == 1 and len(t["entries"]) >= 3
    seqs = [e["seq"] for e in t["entries"]]
    assert seqs == sorted(seqs) and t["entries"][-1]["batt_mean_v"] == pytest.approx(39.76, abs=0.05)
