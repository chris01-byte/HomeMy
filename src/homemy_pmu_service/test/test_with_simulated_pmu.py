"""End-to-end test: simulated PMU (real firmware core, firmware/pmu-esp32/sim) + bridge + service page API.

Needs the simulator binary:  cmake -S firmware/pmu-esp32/sim -B firmware/pmu-esp32/build/sim && cmake --build ...
Skipped when it is missing. Uses only loopback UDP/HTTP on free ports and a temporary state directory.
"""
import json
import socket
import subprocess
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


def free_udp_ports(n):
    """n consecutive free UDP ports starting at an even port (simulator uses port and port + 2)."""
    for base in range(47100, 48000, 10):
        socks = []
        try:
            for p in range(base, base + n):
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.bind(("127.0.0.1", p))
                socks.append(s)
            return base
        except OSError:
            continue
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
        return json.loads(data or b"{}") if "json" in r.headers.get("Content-Type", "") else data.decode()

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


def test_charging_locks_and_releases(world):
    c, _, _ = world
    c.call("/api/login", {"password": PASSWORD})
    c.wait(lambda s: s["connected"])
    c.call("/api/params/save", {})
    c.call("/api/command", {"command": "FAULT_ACKNOWLEDGE"})
    c.wait(lambda s: s["status"]["led_name"] == "READY" and not s["status"]["inhibit"])
    assert c.call("/api/sim", {"cmd": "charger 2"})[1]["reply"] == "ok"           # robot on the station
    s = c.wait(lambda s: "Laden" in s["status"]["requests"] and "Laden" in s["status"]["inhibit"])
    assert s["meas"]["charge_a"] == pytest.approx(2.0, abs=0.05)
    assert any(e["name"] == "CHARGING_START" for e in s["events"])
    r = c.call("/api/command", {"command": "MOTION_ENABLE"})[1]
    assert r["result_text"] == "abgelehnt" and r["reason_text"] == "Laden"
    c.call("/api/sim", {"cmd": "charger 0"})                                      # station switches off
    s = c.wait(lambda s: "Laden" not in s["status"]["inhibit"], timeout=8)
    assert s["status"]["motion_text"] == "gesperrt" and any(e["name"] == "CHARGING_END" for e in s["events"])
    c.call("/api/sim", {"cmd": "hall 0"})                                         # sensor cable pulled
    s = c.wait(lambda s: "Fehler aktiv" in s["status"]["inhibit"])
    assert any(e["name"] == "HALL_SIGNAL_INVALID" for e in s["events"])
