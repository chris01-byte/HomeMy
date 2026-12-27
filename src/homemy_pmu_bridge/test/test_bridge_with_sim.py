"""Whole chain: simulated PMU -> PMU service (local interface) -> pmu_bridge node -> ROS participant.

Needs ROS 2 (rclpy) and the simulator (firmware/pmu-esp32/build/sim/pmu_sim); skipped otherwise.
"""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pytest

rclpy = pytest.importorskip("rclpy")
from diagnostic_msgs.msg import DiagnosticStatus  # noqa: E402
from rclpy.executors import SingleThreadedExecutor  # noqa: E402
from sensor_msgs.msg import BatteryState  # noqa: E402
from std_msgs.msg import Bool, String  # noqa: E402
from std_srvs.srv import Trigger  # noqa: E402

from chain_support import clock_watch, free_tcp_port, own_place, robot_network  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
SIM = REPO / "firmware" / "pmu-esp32" / "build" / "sim" / "pmu_sim"
SERVICE = REPO / "src" / "homemy_pmu_service"
BRIDGE = REPO / "src" / "homemy_pmu_bridge"
ARMS = "/left/arm/frei", "/right/arm/frei"


@pytest.fixture()
def chain(tmp_path):
    if not SIM.is_file():
        pytest.skip("simulator not built")
    sys.path.insert(0, str(SERVICE))
    from homemy_pmu_service import web
    pw = tmp_path / "pw"
    pw.write_text(web.hash_password("nur-fuer-den-test-1", iterations=1000))
    domain, base, lock = own_place()
    sock, http = str(tmp_path / "pmu.sock"), free_tcp_port()
    env = dict(robot_network(domain),
               PYTHONPATH=os.pathsep.join([str(BRIDGE), str(SERVICE), os.environ.get("PYTHONPATH", "")]))
    procs = [subprocess.Popen([str(SIM), "--port", str(base), "--peer-port", str(base + 1), "--state", str(tmp_path)],
                              stdout=subprocess.DEVNULL),
             subprocess.Popen([sys.executable, "-m", "homemy_pmu_service", "--sim", "--sim-port", str(base),
                               "--local-port", str(base + 1), "--linux-source", "api", "--api-socket", sock,
                               "--http", f"127.0.0.1:{http}", "--password-file", str(pw)], env=env, cwd=SERVICE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)]
    for _ in range(50):
        if os.path.exists(sock):
            break
        time.sleep(0.1)
    bridge = subprocess.Popen([sys.executable, "-m", "homemy_pmu_bridge.node", "--ros-args", "-p", f"socket_path:={sock}",
                               "-p", f"arms_free_topics:={list(ARMS)}"],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    procs.append(bridge)
    rclpy.init()
    node = rclpy.create_node("test_participant")
    ex = SingleThreadedExecutor()
    ex.add_node(node)
    threading.Thread(target=ex.spin, daemon=True).start()
    with clock_watch():
        yield node, bridge, f"http://127.0.0.1:{http}"
    ex.shutdown()
    node.destroy_node()
    rclpy.shutdown()
    for p in reversed(procs):
        p.terminate()
        p.wait(10)
    lock.close()


def value(status, key):
    return next((kv.value for kv in status.values if kv.key == key), None)


def call(node, name, timeout=5.0):
    cli = node.create_client(Trigger, name)
    assert cli.wait_for_service(timeout_sec=10.0), name
    fut = cli.call_async(Trigger.Request())
    end = time.monotonic() + timeout
    while not fut.done() and time.monotonic() < end:
        time.sleep(0.05)
    assert fut.done(), name
    return fut.result()


def page(base):
    """Service page API with login (to save the parameter set, which the robot software cannot do)."""
    cookie = {}

    def post(path, body):
        req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "X-PMU-Request": "1",
                                              **({"Cookie": cookie["c"]} if cookie else {})})
        with urllib.request.urlopen(req, timeout=10) as r:
            if r.headers.get("Set-Cookie"):
                cookie["c"] = r.headers["Set-Cookie"].split(";")[0]
            return json.loads(r.read())
    post("/api/login", {"password": "nur-fuer-den-test-1"})
    return post


def test_chain(chain):
    node, bridge, base = chain
    latest = {"events": []}
    node.create_subscription(BatteryState, "/pmu/battery", lambda m: latest.__setitem__("battery", m), 10)
    node.create_subscription(DiagnosticStatus, "/pmu/status", lambda m: latest.__setitem__("status", m), 10)
    node.create_subscription(DiagnosticStatus, "/pmu/events", lambda m: latest["events"].append(m), 50)
    pub = node.create_publisher(String, "/homemy/lifecycle/state", 10)
    state = {"on": True}

    def report():
        while state["on"]:
            pub.publish(String(data="OPERATING"))
            time.sleep(0.1)
    threading.Thread(target=report, daemon=True).start()

    def wait(cond, timeout=15.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            s = latest.get("status")
            if s is not None and cond(s):
                return s
            time.sleep(0.1)
        raise AssertionError(f"not reached; last: {latest.get('status')}")

    wait(lambda s: value(s, "Linux-Zustand an die PMU") == "OPERATING")
    b = latest["battery"]
    assert 39 < b.voltage < 41 and b.current < 0 and b.present        # ROS: negative while discharging
    r = call(node, "/pmu/motion_enable")
    assert not r.success and "Einstellungssatz ungültig" in r.message  # a new PMU: refused, with the reason
    assert page(base)("/api/params/save", {})["status"] == 0
    assert call(node, "/pmu/fault_acknowledge").success
    wait(lambda s: value(s, "Sperrgründe") == "keine")
    r = call(node, "/pmu/motion_enable")
    assert r.success and r.message == "angenommen"
    s = wait(lambda s: value(s, "Antriebe") == "freigegeben")
    assert value(s, "Zuletzt freigegeben von") == "ros" and s.level == DiagnosticStatus.OK
    assert any("PARAM_SAVED" in e.name for e in latest["events"])
    # Each arm says that it is free; only wheels and lift lose their power (contracts/hardware/pmu-arms-hold.md).
    assert page(base)("/api/param", {"id": 0x0413, "value": 10})["status"] == 0
    arms = [node.create_publisher(Bool, topic, 10) for topic in ARMS]
    for says, word in (((True, True), "covered"), ((True, False), "none"), ((True, True), "covered"), ((True, None), "none")):
        def told(s):
            for arm, free in zip(arms, says):
                if free is not None:                                   # None: its program is gone
                    arm.publish(Bool(data=free))
            return (value(s, "hold"), value(s, "drive_power")) == (word, "on")
        wait(told, timeout=3.0)
    assert call(node, "/pmu/drive_stop_now").success
    wait(lambda s: (value(s, "motion_state"), value(s, "drive_power")) == ("ARMS_ONLY", "off"), timeout=3.0)
    assert call(node, "/pmu/motion_stop_now").success
    wait(lambda s: value(s, "Antriebe") == "gesperrt")

    wait(lambda s: value(s, "estop_seq") == "0")                       # no emergency stop in the log so far
    for cmd in ("permit 0", "permit 1"):
        page(base)("/api/sim", {"cmd": cmd})
        s = wait(lambda s: (value(s, "inhibit_bits") or "").startswith("5") == (cmd == "permit 0"))
    s = wait(lambda s: value(s, "estop_seq") not in ("", "0", None))   # and it can still be told afterwards
    assert any("PERMIT_LOOP_OPEN" in e.name for e in latest["events"])

    state["on"] = False                                                # the lifecycle manager stops
    s = wait(lambda s: value(s, "Linux-Zustand an die PMU") == "FAULT", timeout=5)
    s = wait(lambda s: s.level == DiagnosticStatus.ERROR, timeout=5)
    bridge.terminate()                                                 # the bridge stops: the service stays at FAULT
    bridge.wait(10)
