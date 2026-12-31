"""Local interface for the robot software (contracts/ros/pmu-linux.md) against the simulated PMU."""
import json
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from homemy_pmu_service import bridge as bridge_module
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

    stop.set()                                                     # the robot software falls silent for good
    t0 = time.monotonic()
    s = wait_status(bridge, lambda s: s["motion_text"] == "stoppt geordnet", timeout=3)
    assert time.monotonic() - t0 < 1.5 and "Arme ablegen" in s["requests"]
    assert bridge.snapshot()["linux"]["state"] == "OPERATING" and "schweigt" in bridge.snapshot()["linux"]["note"]
    wait_status(bridge, lambda s: s["led_name"] == "FAULT" and s["motion_text"] == "gesperrt", timeout=6)
    assert 3.5 < time.monotonic() - t0 < 5.0                       # nobody can lay down the arms: not the full 10 s
    assert bridge.snapshot()["linux"]["state"] == "FAULT" and not bridge.snapshot()["linux"]["note"]
    c.close()


class Robot:
    """Stands in for pmu_bridge: reports state and flags every 0.1 s, and lays down the arms when the PMU asks for it.
    free: what the arms say about themselves, None: nothing."""

    def __init__(self, path, bridge, state="READY", park_s=0.8):
        self.c, self.bridge, self.state, self.park_s, self.asked = Client(path), bridge, state, park_s, None
        self.stop, self.free = threading.Event(), None
        threading.Thread(target=self._report, daemon=True).start()

    def _report(self):
        while not self.stop.wait(0.1):
            st = self.bridge.snapshot()["status"]
            self.asked = (self.asked or time.monotonic()) if st and "PARK_ARMS" in st["request_codes"] else None
            parked = self.asked and self.park_s is not None and time.monotonic() - self.asked > self.park_s
            try:
                self.c.send(op="lifecycle", state=self.state, flags=["MOTION_IDLE", "ARMS_PARKED"] if parked else [])
                if self.free is not None:
                    self.c.send(op="arms_free", free=self.free)
            except (OSError, ValueError):
                return

    def dies(self):
        self.stop.set()
        self.c.s.shutdown(socket.SHUT_RDWR)


def enable(bridge):
    """More than once: after a stop the PMU makes everybody wait, and the first status after it may not show that yet."""
    end = time.monotonic() + 20
    while bridge.command("MOTION_ENABLE")["result_text"] != "angenommen":
        assert time.monotonic() < end, bridge.snapshot()["status"]
        wait_status(bridge, lambda s: not s["inhibit"], timeout=15)
    wait_status(bridge, lambda s: s["motion_text"] == "freigegeben")


def how_it_stopped(bridge, timeout):
    """(states of the heartbeat until motion was locked, seconds, value of MOTION_STOPPED_PLANNED: 0 arms down, 1 time limit)"""
    t0, states = time.monotonic(), []
    while time.monotonic() - t0 < timeout:
        s = bridge.snapshot()
        if s["status"]["motion_text"] == "gesperrt":
            planned = [e["value"] for e in s["events"] if e["name"] == "MOTION_STOPPED_PLANNED" and time.time() - e["time"] < timeout]
            return states, time.monotonic() - t0, planned[0] if planned else None
        if s["linux"]["state"] not in states:
            states.append(s["linux"]["state"])
        time.sleep(0.02)
    raise AssertionError(f"not locked after {timeout} s: {s['status']}")


def test_silence_lays_down_the_arms_before_it_locks(setup):
    """Owner decision 2026-12-24 (contracts/ros/pmu-linux.md, liveness chain). FAULT in the heartbeat would lock at once."""
    bridge, api, path, _, _ = setup
    wait_status(bridge, lambda s: True)
    bridge.param("SAVE_ALL")
    bridge.command("FAULT_ACKNOWLEDGE")
    robot = Robot(path, bridge)

    enable(bridge)
    robot.state = "SILENT"                                         # the lifecycle manager is gone, pmu_bridge lives
    states, seconds, planned = how_it_stopped(bridge, 5)
    assert states == ["READY"] and 0.6 < seconds < 2.5 and planned == 0
    wait_status(bridge, lambda s: s["led_name"] == "FAULT")        # only now, and no new enable
    assert bridge.command("MOTION_ENABLE")["result_text"] == "abgelehnt"

    robot.state = "READY"
    enable(bridge)
    robot.dies()                                                   # pmu_bridge crashes, systemd starts it again
    time.sleep(1.5)
    robot = Robot(path, bridge, state="BOOTING")                   # it has not heard the lifecycle manager yet
    states, seconds, planned = how_it_stopped(bridge, 5)
    assert states == ["READY"] and planned == 0
    wait_status(bridge, lambda s: s["led_name"] == "BOOTING")

    robot.state = "READY"
    enable(bridge)
    robot.state = "FAULT"                                          # said by the manager itself: at once, as before
    states, seconds, planned = how_it_stopped(bridge, 2)
    assert seconds < 0.5 and planned is None


def test_silence_waits_no_longer_than_it_may(setup, monkeypatch):
    bridge, api, path, _, _ = setup
    wait_status(bridge, lambda s: True)
    bridge.param("SAVE_ALL")
    bridge.command("FAULT_ACKNOWLEDGE")
    robot = Robot(path, bridge, park_s=None)                       # nobody lays down the arms
    assert bridge_module.ARMS_FIRST_S * 1000 > bridge.params[0x0405]["max"]        # the PMU ends the stop, not the service
    monkeypatch.setattr(bridge_module, "ARMS_FIRST_S", 1.5)
    enable(bridge)
    robot.state = "SILENT"
    states, seconds, planned = how_it_stopped(bridge, 5)
    assert 1.2 < seconds < 2.5 and planned is None                 # FAULT ends it, even if the PMU went on waiting

    robot.state = "READY"
    wait_status(bridge, lambda s: not s["inhibit"], timeout=15)
    assert bridge.command("MOTION_ENABLE")["result_text"] == "angenommen"
    wait_status(bridge, lambda s: s["motion_text"] not in ("gesperrt", "freigegeben"))
    robot.state = "SILENT"                                         # still starting, no power yet: nothing to lay down
    states, seconds, planned = how_it_stopped(bridge, 2)
    assert seconds < 0.6 and planned is None


def wait_for(cond, timeout, what):
    end = time.monotonic() + timeout
    while not cond():
        assert time.monotonic() < end, what()
        time.sleep(0.01)


def commissioned(setup, hold_min=10):
    bridge, _, path, _, _ = setup
    wait_status(bridge, lambda s: True)
    bridge.param("SAVE_ALL")
    bridge.command("FAULT_ACKNOWLEDGE")
    bridge.write_param(0x0413, hold_min)
    return bridge, path


def test_only_the_arms_keep_their_power(setup):
    """Owner decision 2026-12-27 (contracts/hardware/pmu-arms-hold.md). Off as delivered; then "free" and not free, a computer that
    falls silent, and one that comes back and lays down the arms."""
    bridge, path = commissioned(setup, hold_min=0)
    robot = Robot(path, bridge, park_s=None)                       # nobody lays down the arms
    robot.c.send(op="subscribe")
    snap = bridge.snapshot
    word = lambda: (snap()["hold"], snap()["drive_power"])  # noqa: E731

    def report(free, expected, timeout):
        """What the robot software would see, and how long it has to wait for it."""
        t0 = time.monotonic()
        robot.free = free
        while (snap()["hold"], snap()["drive_power"]) != expected:
            assert time.monotonic() - t0 < timeout, word()
            time.sleep(0.01)
        robot.c.wait(lambda m: m.get("op") == "status" and (m["hold"], m["drive_power"]) == expected, 1.0)
        return time.monotonic() - t0

    wait_for(lambda: word() == ("none", "off"), 2.0, word)
    enable(bridge)
    assert word() == ("none", "on")
    wait_for(lambda: snap()["meas"]["drive_v"] > 38, 0.3, snap)    # the voltage itself comes every 0.1 s
    robot.free = True
    time.sleep(0.8)
    assert word() == ("none", "on") and "ARMS_FREE" in snap()["linux"]["flags"]       # parameter 0: off
    bridge.write_param(0x0413, 10)
    report(True, ("covered", "on"), 1.0)
    assert report(False, ("none", "on"), 0.4) < 0.4                # not free: at once, not with the next heartbeat but one
    report(True, ("covered", "on"), 1.0)
    robot.free = None                                              # the program of the arms has crashed, everything else lives
    time.sleep(0.3)
    assert word()[0] == "covered"
    report(None, ("none", "on"), 0.8)
    report(True, ("covered", "on"), 1.0)

    bridge.send_heartbeat = False                                  # the whole computer is gone, only the test still listens
    wait_status(bridge, lambda s: s["motion_name"] == "HOLDING", 2)
    wait_for(lambda: word() == ("holding", "off"), 1.5, word)
    s = snap()
    assert "PARK_ARMS" in s["status"]["request_codes"] and 595 <= s["hold_left_s"] <= 600 and s["meas"]["drive_v"] < 15 < s["meas"]["motion_v"]
    assert "ARMS_HELD" in [e["name"] for e in s["events"]]
    robot.state = "BOOTING"
    bridge.send_heartbeat = True
    time.sleep(1.0)
    robot.state, robot.free = "READY", False
    time.sleep(1.0)
    assert snap()["status"]["motion_name"] == "HOLDING" and word() == ("holding", "off")
    robot.park_s = 0.5
    states, seconds, planned = how_it_stopped(bridge, 3)
    assert states == ["READY"] and planned == 0

    enable(bridge)                                                 # not free: everything goes off at once, as before
    bridge.send_heartbeat = False
    states, seconds, planned = how_it_stopped(bridge, 2)
    assert seconds < 1.0 and planned is None
    bridge.send_heartbeat = True


def test_the_arms_hold_when_a_part_of_the_software_fails(setup):
    """pmu_bridge crashes, and with it everything that reports. It stays away for longer than its 4 s."""
    bridge, path = commissioned(setup)
    robot = Robot(path, bridge)
    robot.free = True
    enable(bridge)
    wait_for(lambda: bridge.snapshot()["hold"] == "covered", 1.0, bridge.snapshot)
    robot.dies()
    wait_status(bridge, lambda s: s["motion_name"] == "HOLDING", 0.5)
    time.sleep(bridge.bridge_back_s + 1.0)
    s = bridge.snapshot()
    assert s["status"]["motion_name"] == "HOLDING" and s["linux"]["state"] == "FAULT" and s["drive_power"] == "off"
    Robot(path, bridge, state="BOOTING")                           # back: hears "lay down the arms"
    states, seconds, planned = how_it_stopped(bridge, 4)
    assert planned == 0


def test_only_wheels_and_lift_off(setup):
    """DRIVE_STOP_NOW, for example for a wheel that cannot be stopped: the arms work on, and it takes a new enable."""
    bridge, path = commissioned(setup, hold_min=0)
    robot = Robot(path, bridge)
    robot.c.send(op="subscribe")
    enable(bridge)
    robot.c.send(op="command", id=1, command="DRIVE_STOP_NOW", source="ros")
    assert robot.c.wait(lambda m: m.get("op") == "reply" and m["id"] == 1)["result"]["result_text"] == "erledigt"
    wait_status(bridge, lambda s: s["motion_name"] == "ARMS_ONLY", 0.5)
    wait_for(lambda: bridge.snapshot()["drive_power"] == "off", 1.5, bridge.snapshot)
    time.sleep(0.5)
    s = bridge.snapshot()
    assert s["status"]["motion_name"] == "ARMS_ONLY" and s["meas"]["motion_v"] > 38 and not s["status"]["requests"]
    assert bridge.command("MOTION_ENABLE")["result_text"] == "angenommen"
    wait_status(bridge, lambda s: s["motion_name"] == "ENABLED", 4)
    assert bridge.snapshot()["drive_power"] == "on"
    bridge.command("DRIVE_STOP_NOW")
    robot.state = "SILENT"                                         # the arms go down first here as well
    states, seconds, planned = how_it_stopped(bridge, 4)
    assert planned == 0 and 0.7 < seconds < 2.5


def test_the_dummy_needs_no_setup_and_hears_of_the_switch(setup):
    """On a robot without a PMU (docs/runbooks/pmu-dummy.md): nobody has to save its settings first, and what the drive has noticed
    counts as an emergency stop. The real PMU sees that itself and takes no such word."""
    bridge, api, path, _, _ = setup
    c = Client(path)
    c.send(op="motors_had_no_power")
    assert "Dummy" in c.wait(lambda m: m.get("op") == "error")["error"] and bridge.snapshot()["dummy"] is False
    wait_status(bridge, lambda s: "Einstellungssatz ungültig" in s["inhibit"])

    bridge.dummy = True                                            # as with --dummy
    bridge.commission()
    bridge.follow_emergency_stops()
    stop = threading.Event()

    def report():
        while not stop.wait(0.1):
            c.send(op="lifecycle", state="READY", flags=[])
    threading.Thread(target=report, daemon=True).start()
    wait_status(bridge, lambda s: not s["inhibit"], 10.0)
    assert bridge.command("MOTION_ENABLE")["result"] in (0, 1)
    wait_status(bridge, lambda s: s["motion_name"] == "ENABLED")
    assert bridge.estop_seq == 0 and bridge.snapshot()["dummy"] is True
    c.send(op="motors_had_no_power")
    wait_status(bridge, lambda s: "Not-Halt-Schleife offen" in s["inhibit"] and s["motion_name"] == "LOCKED", 2.0)
    wait_status(bridge, lambda s: not s["inhibit"], 10.0)          # released by itself; motion waits for a person
    end = time.monotonic() + 3.0
    while not bridge.estop_seq and time.monotonic() < end:
        time.sleep(0.05)
    assert bridge.estop_seq and bridge.status["motion_state"] == bridge_module.LOCKED
    stop.set()
    c.close()


def test_reports_that_make_no_sense(setup):
    bridge, api, path, _, _ = setup
    c = Client(path)
    for n, msg in enumerate(({"free": 1}, {"free": "true"}, {"free": None}, {})):
        c.send(op="arms_free", id=n, **msg)
        c.wait(lambda m: m.get("op") == "error" and m["id"] == n)
    c.send(op="lifecycle", id=99, state="READY", flags=["ARMS_FREE"])            # it would never grow old
    c.wait(lambda m: m.get("op") == "error" and m["id"] == 99)
    assert "ARMS_FREE" not in bridge.snapshot()["linux"]["flags"]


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


def test_the_whole_time_counts_for_a_bridge_that_stays_away(setup):
    """It counted from 0.5 s before the crash. On a busy computer the new bridge came after 3.9 s: motion had locked at once, and
    raised arms would have dropped (GitHub, 2026-12-26)."""
    bridge, api, path, _, _ = setup
    assert bridge.bridge_back_s == bridge_module.BRIDGE_BACK_S == 4.0          # owner decision 2026-12-24
    bridge.bridge_back_s = 2.0
    wait_status(bridge, lambda s: True)
    bridge.param("SAVE_ALL")
    bridge.command("FAULT_ACKNOWLEDGE")
    robot = Robot(path, bridge)
    enable(bridge)
    robot.dies()
    states, seconds, planned = how_it_stopped(bridge, 5)
    assert states[0] == "READY" and 1.8 < seconds < 2.6 and planned is None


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
