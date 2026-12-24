"""Local interface for the robot software (contracts/ros/pmu-linux.md) against the simulated PMU."""
import json
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from homemy_pmu_service import local_api
from homemy_pmu_service import protocol as P
from homemy_pmu_service.__main__ import poweroff_watch
from homemy_pmu_service.bridge import PmuBridge, UdpTransport
from test_with_simulated_pmu import SIM, free_udp_ports


class Client:
    def __init__(self, path):
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(path)
        self.f = self.s.makefile("rwb")
        self.lines = []
        self.lock = threading.Lock()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for raw in self.f:
            with self.lock:
                self.lines.append(json.loads(raw))

    def send(self, **msg):
        self.f.write((json.dumps(msg) + "\n").encode())
        self.f.flush()

    def raw(self, data):
        self.f.write(data)
        self.f.flush()

    def wait(self, cond, timeout=5.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            with self.lock:
                for m in self.lines:
                    if cond(m):
                        return m
            time.sleep(0.05)
        raise AssertionError("message not received")

    def close(self):
        self.s.close()


@pytest.fixture()
def setup(tmp_path):
    if not SIM.is_file():
        pytest.skip("simulator not built")
    base = free_udp_ports(3)
    sim = subprocess.Popen([str(SIM), "--port", str(base), "--peer-port", str(base + 1), "--state", str(tmp_path)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    bridge = PmuBridge(UdpTransport(base, base + 1), linux_source="api").start()
    path = str(tmp_path / "pmu.sock")
    api = local_api.ApiServer(path, bridge)
    threading.Thread(target=api.serve_forever, daemon=True).start()
    yield bridge, api, path, sim, base
    api.close()
    bridge.stop()
    sim.terminate()
    sim.wait(5)


def wait_status(bridge, cond, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        st = bridge.snapshot()["status"]
        if st and cond(st):
            return st
        time.sleep(0.05)
    raise AssertionError(f"status not reached: {bridge.snapshot()['status']}")


def test_lifecycle_commands_and_liveness(setup):
    bridge, api, path, _, _ = setup
    wait_status(bridge, lambda s: "Linux nicht bereit" in s["inhibit"])   # no robot software yet: SELF_TEST
    assert bridge.snapshot()["linux"]["state"] == "SELF_TEST"
    bridge.param("SAVE_ALL")
    c = Client(path)
    c.send(op="subscribe")
    stop = threading.Event()

    def report():
        while not stop.wait(0.1):
            c.send(op="lifecycle", state="OPERATING", flags=[])
    threading.Thread(target=report, daemon=True).start()
    c.send(op="command", id=1, command="FAULT_ACKNOWLEDGE", source="ros")
    assert c.wait(lambda m: m.get("op") == "reply" and m["id"] == 1)["ok"]
    wait_status(bridge, lambda s: s["led_name"] == "OPERATING" and not s["inhibit"])
    c.send(op="command", id=2, command="MOTION_ENABLE", source="ros")
    assert c.wait(lambda m: m.get("op") == "reply" and m["id"] == 2)["result"]["result_text"] == "angenommen"
    wait_status(bridge, lambda s: s["motion_text"] == "freigegeben")
    assert bridge.snapshot()["last_motion_enable"]["source"] == "ros"
    st = c.wait(lambda m: m.get("op") == "status" and m["status"]["motion_text"] == "freigegeben")
    assert st["linux"]["source"] == "api" and st["meas"]["batt_v"] > 30
    c.wait(lambda m: m.get("op") == "event")                       # events are pushed too

    c.send(op="command", id=3, command="PMU_RESTART")              # not allowed for robot software
    assert "nicht erlaubt" in c.wait(lambda m: m.get("op") == "error" and m.get("id") == 3)["error"]
    c.raw(b"kein json\n")
    c.wait(lambda m: m.get("op") == "error" and m.get("id") is None)
    c.send(op="lifecycle", id=4, state="TANZEN")
    c.wait(lambda m: m.get("op") == "error" and m.get("id") == 4)

    stop.set()                                                     # robot software stops reporting
    t0 = time.monotonic()
    s = wait_status(bridge, lambda s: s["led_name"] == "FAULT" and s["motion_text"] == "gesperrt", timeout=3)
    assert time.monotonic() - t0 < 1.5 and bridge.snapshot()["linux"]["state"] == "FAULT"
    c.close()


def test_poweroff_on_request(setup, tmp_path):
    bridge, api, path, sim, base = setup
    marker = tmp_path / "poweroff"
    args = type("A", (), {"poweroff_delay": 1.0, "poweroff_command": f"touch {marker}"})()
    threading.Thread(target=poweroff_watch, args=(bridge, api, args), daemon=True).start()
    bridge.param("SAVE_ALL")
    c = Client(path)
    c.send(op="lifecycle", state="READY", flags=[])
    wait_status(bridge, lambda s: s["led_name"] == "READY")
    c.send(op="shutdown_takeover")                                 # robot software handles it: no poweroff
    bridge.t.sim_control("button")
    wait_status(bridge, lambda s: "Herunterfahren angefordert" in s["requests"])
    time.sleep(2.0)
    assert not marker.exists()
    api.takeover_time = 0.0                                        # nobody takes over: the service powers off
    time.sleep(1.8)
    assert marker.exists()
    c.close()


def test_poweroff_ready_command(tmp_path):
    """The last step of a Linux poweroff makes the PMU switch off poweroff_after_ready_ms later."""
    if not SIM.is_file():
        pytest.skip("simulator not built")
    base = free_udp_ports(3)
    sim = subprocess.Popen([str(SIM), "--port", str(base), "--peer-port", str(base + 1), "--state", str(tmp_path)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        bridge = PmuBridge(UdpTransport(base, base + 1), linux_state="READY").start()
        wait_status(bridge, lambda s: True)
        bridge.stop()
        r = subprocess.run([sys.executable, "-m", "homemy_pmu_service", "poweroff-ready", "--sim", "--sim-port",
                            str(base), "--local-port", str(base + 1)], capture_output=True, text=True, timeout=30,
                           cwd=Path(__file__).resolve().parents[1])
        assert r.returncode == 0 and "POWEROFF_READY: angenommen" in r.stdout, r.stdout + r.stderr
        time.sleep(10.5)                                           # poweroff_after_ready_ms = 10 s
    finally:
        sim.terminate()
        out = sim.communicate(timeout=5)[0]
    assert "PMU aus" in out


def test_one_reporter_and_fault_after_it_is_gone(setup):
    bridge, api, path, sim, base = setup
    a, b = Client(path), Client(path)
    a.send(op="lifecycle", state="READY", flags=[])
    time.sleep(0.1)
    b.send(op="lifecycle", state="OPERATING", flags=[])
    assert "anderen Verbindung" in b.wait(lambda m: m["op"] == "error")["error"]
    assert bridge.snapshot()["linux"]["state"] == "READY"
    a.s.shutdown(socket.SHUT_RDWR)                           # the program ends: FAULT at once, not after 0.5 s
    time.sleep(0.15)
    assert bridge.snapshot()["linux"]["state"] == "FAULT"
    b.send(op="lifecycle", state="READY", flags=[])
    assert "ausgefallen" in b.wait(lambda m: "ausgefallen" in m.get("error", ""))["error"]
    time.sleep(1.0)
    b.send(op="lifecycle", state="READY", flags=[])
    time.sleep(0.1)
    assert bridge.snapshot()["linux"]["state"] == "READY"
    b.close()


def test_waiting_command_does_not_hold_up_the_state(setup):
    bridge, api, path, sim, base = setup
    c = Client(path)
    order = []

    def slow(name, args=b"", source=""):
        order.append(name)
        time.sleep(0.6)
        return {"result": 1, "result_text": "erledigt", "reason": 0}
    bridge.command = slow
    c.send(op="lifecycle", state="READY", flags=[])
    c.send(op="command", id=1, command="MOTION_ENABLE")
    c.send(op="command", id=2, command="MOTION_STOP_NOW")
    for _ in range(12):
        c.send(op="lifecycle", state="OPERATING", flags=[])
        time.sleep(0.1)
        assert bridge.snapshot()["linux"]["state"] == "OPERATING"        # no gap although both commands wait
    c.wait(lambda m: m.get("id") == 2)
    assert order == ["MOTION_ENABLE", "MOTION_STOP_NOW"]                 # in the order sent
    c.raw(b"[1, 2]\n")
    assert "JSON-Objekt" in c.wait(lambda m: "JSON-Objekt" in m.get("error", ""))["error"]
    c.close()


def test_second_service_on_the_same_socket(setup):
    bridge, api, path, sim, base = setup
    with pytest.raises(RuntimeError, match="antwortet schon"):
        local_api.ApiServer(path, bridge)
    c = Client(path)                                         # the running one is untouched
    c.send(op="subscribe")
    c.wait(lambda m: m["op"] == "status")
    c.close()


def test_sender_lock():
    from homemy_pmu_service.bridge import SenderLock
    a = SenderLock("test-can7")
    with pytest.raises(RuntimeError, match="schon ein anderes Programm"):
        SenderLock("test-can7")
    SenderLock("test-can8").close()
    a.close()
    SenderLock("test-can7").close()                          # free again after the first one has ended


def test_fixed_state_on_a_real_bus_reports_no_flags():
    """Without the robot software nobody knows whether the arms are parked, so the service must not claim it."""
    class Bus:
        sim_control_target = None

    class Simulated:
        sim_control_target = ("127.0.0.1", 1)
    state, flags = PmuBridge(Bus(), linux_state="READY")._heartbeat_content()
    assert P.LIFECYCLE[state] == "READY" and flags == 0
    b = PmuBridge(Bus(), linux_state="READY")
    b.status = {"request_codes": ["PARK_ARMS"]}
    assert b._heartbeat_content()[1] == 0 and b._heartbeat_content()[1] == 0
    assert PmuBridge(Simulated(), linux_state="READY")._heartbeat_content()[1] == 3


def test_send_errors_do_not_end_the_heartbeat(setup):
    bridge, api, path, sim, base = setup
    wait_status(bridge, lambda st: True)
    real, sent = bridge.t.send, []

    def broken(can_id, data):
        raise OSError(105, "No buffer space available")
    bridge.t.send = broken
    time.sleep(0.8)
    assert "Senden gestört" in bridge.snapshot()["link_error"] and bridge.dead is None
    with pytest.raises(TimeoutError, match="gestört"):
        bridge.command("MOTION_STOP_NOW")
    bridge.t.send = lambda i, d: (sent.append(i), real(i, d))
    time.sleep(0.5)
    n = len(sent)
    assert bridge.snapshot()["link_error"] is None and 3 <= n <= 8      # goes on, nothing is sent later in a burst
    assert bridge.command("MOTION_STOP_NOW")["result"] in (0, 1)
