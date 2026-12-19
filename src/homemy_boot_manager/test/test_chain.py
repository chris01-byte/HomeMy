"""Whole chain with the lifecycle manager: simulated PMU -> PMU service -> pmu_bridge -> boot_manager.

Needs ROS 2 (rclpy) and the simulator; skipped otherwise.
"""
import json
import os
import random
import socket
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
from std_msgs.msg import String  # noqa: E402
from std_srvs.srv import SetBool, Trigger  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
SIM = REPO / "firmware" / "pmu-esp32" / "build" / "sim" / "pmu_sim"
SERVICE = REPO / "src" / "homemy_pmu_service"
BRIDGE = REPO / "src" / "homemy_pmu_bridge"
MANAGER = REPO / "src" / "homemy_boot_manager"


def free_tcp_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def free_udp_base():
    for base in range(47500, 48000, 10):
        socks = []
        try:
            for p in range(base, base + 3):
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


@pytest.fixture()
def chain(tmp_path):
    if not SIM.is_file():
        pytest.skip("simulator not built")
    sys.path.insert(0, str(SERVICE))
    from homemy_pmu_service import web
    pw = tmp_path / "pw"
    pw.write_text(web.hash_password("nur-fuer-den-test-1", iterations=1000))
    base, sock, http = free_udp_base(), str(tmp_path / "pmu.sock"), free_tcp_port()
    env = dict(os.environ, ROS_DOMAIN_ID=str(random.randint(100, 200)), ROS_AUTOMATIC_DISCOVERY_RANGE="LOCALHOST",
               PYTHONPATH=os.pathsep.join([str(MANAGER), str(BRIDGE), str(SERVICE), os.environ.get("PYTHONPATH", "")]))
    os.environ.update(ROS_DOMAIN_ID=env["ROS_DOMAIN_ID"], ROS_AUTOMATIC_DISCOVERY_RANGE="LOCALHOST")
    marker, faults = tmp_path / "poweroff", tmp_path / "faults.jsonl"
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
    procs.append(subprocess.Popen([sys.executable, "-m", "homemy_pmu_bridge.node", "--ros-args", "-p",
                                   f"socket_path:={sock}", "-p", "take_over_shutdown:=true"], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    procs.append(subprocess.Popen([sys.executable, "-m", "homemy_boot_manager.node", "--ros-args",
                                   "-p", f"poweroff_command:=touch {marker}", "-p", f"fault_log_path:={faults}",
                                   "-p", "self_test_timeout_s:=4.0", "-p", "settle_s:=1.0"], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    rclpy.init()
    node = rclpy.create_node("test_mission")
    ex = SingleThreadedExecutor()
    ex.add_node(node)
    threading.Thread(target=ex.spin, daemon=True).start()
    yield node, f"http://127.0.0.1:{http}", base, marker, faults
    ex.shutdown()
    node.destroy_node()
    rclpy.shutdown()
    for p in reversed(procs):
        p.terminate()
        p.wait(10)


def call(node, srv_type, name, request, timeout=5.0):
    cli = node.create_client(srv_type, name)
    assert cli.wait_for_service(timeout_sec=10.0), name
    fut = cli.call_async(request)
    end = time.monotonic() + timeout
    while not fut.done() and time.monotonic() < end:
        time.sleep(0.05)
    assert fut.done(), name
    return fut.result()


def post(base, path, body, cookie={}):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-PMU-Request": "1",
                                          **({"Cookie": cookie["c"]} if cookie else {})})
    with urllib.request.urlopen(req, timeout=10) as r:
        if r.headers.get("Set-Cookie"):
            cookie["c"] = r.headers["Set-Cookie"].split(";")[0]
        return json.loads(r.read())


def sim(base, cmd):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(1.0)
    s.sendto(cmd.encode(), ("127.0.0.1", base + 2))
    s.recv(512)
    s.close()


def test_lifecycle_chain(chain):
    node, page, base, marker, faults = chain
    seen, latest = [], {}
    node.create_subscription(String, "/homemy/lifecycle_state",
                             lambda m: seen.append(m.data) if not seen or seen[-1] != m.data else None, 10)
    node.create_subscription(DiagnosticStatus, "/pmu/status", lambda m: latest.__setitem__("pmu", m), 10)

    def pmu(key):
        s = latest.get("pmu")
        return next((kv.value for kv in s.values if kv.key == key), None) if s else None

    def wait(cond, timeout=20.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if cond():
                return
            time.sleep(0.1)
        raise AssertionError(f"not reached; states {seen}, PMU LED {pmu('LED')}")

    # A new PMU has no parameter set: self-test fails after the (shortened) timeout.
    wait(lambda: seen and seen[-1] == "FAULT")
    assert seen[:3] == ["BOOTING", "SELF_TEST", "FAULT"]
    wait(lambda: faults.exists() and "E-SYS-002" in faults.read_text())
    assert not call(node, SetBool, "/homemy/operation", SetBool.Request(data=True)).success
    # Commissioning: save the parameter set (service page), acknowledge: the manager tests again and becomes READY.
    post(page, "/api/login", {"password": "nur-fuer-den-test-1"})
    assert post(page, "/api/params/save", {})["status"] == 0
    assert call(node, Trigger, "/pmu/fault_acknowledge", Trigger.Request()).success
    wait(lambda: seen[-1] == "READY")
    assert seen[-2] == "SELF_TEST"                                  # recovery always through the self-test
    wait(lambda: pmu("LED") == "bereit")                            # the PMU shows what the manager decides
    assert pmu("Antriebe") == "gesperrt"                            # READY never enables motion by itself
    r = call(node, SetBool, "/homemy/operation", SetBool.Request(data=True))
    assert r.success and r.message == "angenommen"
    wait(lambda: pmu("LED") == "in Betrieb")
    # Short press of the power button: the PMU asks Linux to shut down; the manager runs the shutdown.
    sim(base, "button")
    wait(lambda: seen[-1] == "SHUTTING_DOWN")
    wait(lambda: marker.exists(), timeout=10)                       # poweroff requested (here: a marker file)
    wait(lambda: pmu("LED") == "fährt herunter")
