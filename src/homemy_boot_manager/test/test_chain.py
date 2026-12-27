"""Whole chain with the lifecycle manager: simulated PMU -> PMU service -> pmu_bridge -> boot_manager -> motion gate.

Needs ROS 2 (rclpy) and the simulator; skipped otherwise.
"""
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import pytest

rclpy = pytest.importorskip("rclpy")
from ament_index_python.packages import PackageNotFoundError, get_package_share_directory  # noqa: E402
from diagnostic_msgs.msg import DiagnosticStatus  # noqa: E402
from geometry_msgs.msg import Twist  # noqa: E402
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue  # noqa: E402
from rcl_interfaces.srv import SetParameters  # noqa: E402
from rclpy.executors import SingleThreadedExecutor  # noqa: E402
from rclpy.qos import DurabilityPolicy, QoSProfile  # noqa: E402
from std_msgs.msg import Bool, String, UInt8  # noqa: E402
from std_srvs.srv import SetBool, Trigger  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
SIM = REPO / "firmware" / "pmu-esp32" / "build" / "sim" / "pmu_sim"
SERVICE = REPO / "src" / "homemy_pmu_service"
BRIDGE = REPO / "src" / "homemy_pmu_bridge"
MANAGER = REPO / "src" / "homemy_boot_manager"
sys.path.insert(0, str(BRIDGE / "test"))
from chain_support import clock_watch, free_tcp_port, own_place, robot_network, silence_watch  # noqa: E402


@contextmanager
def running_chain(tmp_path, *node_parameters):
    if not SIM.is_file():
        pytest.skip("simulator not built")
    sys.path.insert(0, str(SERVICE))
    from homemy_pmu_service import web
    pw = tmp_path / "pw"
    pw.write_text(web.hash_password("nur-fuer-den-test-1", iterations=1000))
    domain, base, lock = own_place()
    sock, http = str(tmp_path / "pmu.sock"), free_tcp_port()
    env = dict(robot_network(domain), ROS_LOG_DIR=str(tmp_path / "ros_log"),
               PYTHONPATH=os.pathsep.join([str(MANAGER), str(BRIDGE), str(SERVICE), os.environ.get("PYTHONPATH", "")]))
    marker, faults = tmp_path / "poweroff", tmp_path / "faults.jsonl"
    said = [open(tmp_path / f"{name}.log", "w", encoding="utf-8") for name in ("PMU service", "pmu_bridge", "boot_manager")]
    procs = [subprocess.Popen([str(SIM), "--port", str(base), "--peer-port", str(base + 1), "--state", str(tmp_path)],
                              stdout=subprocess.DEVNULL),
             subprocess.Popen([sys.executable, "-m", "homemy_pmu_service", "--sim", "--sim-port", str(base),
                               "--local-port", str(base + 1), "--linux-source", "api", "--api-socket", sock,
                               "--http", f"127.0.0.1:{http}", "--password-file", str(pw),
                               "--bridge-back-s", "20"], env=env, cwd=SERVICE,       # starting it again takes long on a busy computer
                              stdout=said[0], stderr=said[0])]
    for _ in range(50):
        if os.path.exists(sock):
            break
        time.sleep(0.1)
    procs.append(subprocess.Popen([sys.executable, "-m", "homemy_pmu_bridge.node", "--ros-args", "-p",
                                   f"socket_path:={sock}", "-p", "take_over_shutdown:=true", *node_parameters], env=env,
                                  stdout=said[1], stderr=said[1]))
    procs.append(subprocess.Popen([sys.executable, "-m", "homemy_boot_manager.node", "--ros-args",
                                   "-p", f"poweroff_command:=touch {marker}", "-p", f"fault_log_path:={faults}",
                                   "-p", "self_test_timeout_s:=4.0", "-p", "settle_s:=1.0", "-p", "pmu_status_timeout_s:=22.0", *node_parameters], env=env,
                                  stdout=said[2], stderr=said[2]))
    rclpy.init()
    node = rclpy.create_node("test_mission")
    ex = SingleThreadedExecutor()
    ex.add_node(node)
    threading.Thread(target=ex.spin, daemon=True).start()
    try:
        with clock_watch(), silence_watch(node, dict(zip(("pmu_sim", "PMU service", "pmu_bridge", "boot_manager"), procs))):
            yield node, f"http://127.0.0.1:{http}", base, marker, faults, procs
    finally:
        ex.shutdown()
        node.destroy_node()
        rclpy.shutdown()
        for p in reversed(procs):
            p.send_signal(signal.SIGCONT)                            # a test may have stopped it
            p.terminate()
            p.wait(10)
        lock.close()
        for log in said:                                             # pytest shows this when the test has failed
            log.close()
            print(f"--- {Path(log.name).stem}\n" + "".join(open(log.name, encoding="utf-8").readlines()[-30:]))


@pytest.fixture()
def chain(tmp_path):
    with running_chain(tmp_path) as parts:
        yield parts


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
    node, page, base, marker, faults, _ = chain
    seen, latest = [], {}
    node.create_subscription(String, "/homemy/lifecycle/state",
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
    assert seen in (["BOOTING", "SELF_TEST", "FAULT"], ["SELF_TEST", "FAULT"])   # BOOTING may end before we listen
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


IDLE, PARKED = 1, 2


class MotionController:
    """Stand-in for the motion controller (contracts/ros/motion-control.md): flags from "measured" positions."""
    def __init__(self, node, park_s):
        self.park_s, self.flags, self.asked = park_s, 0, None
        self.pub = node.create_publisher(UInt8, "/homemy/motion_flags", 10)
        node.create_subscription(DiagnosticStatus, "/pmu/status", self.on_status, 10)
        node.create_timer(0.05, self.step)

    def on_status(self, msg):
        codes = next((kv.value for kv in msg.values if kv.key == "request_codes"), "").split(",")
        if "PARK_ARMS" not in codes:
            self.asked = None
        elif self.asked is None:
            self.asked, self.flags = time.monotonic(), 0

    def step(self):
        if self.asked and time.monotonic() - self.asked >= self.park_s:
            self.flags = IDLE | PARKED
        self.pub.publish(UInt8(data=self.flags))


def test_arms_are_laid_down_before_anything_locks(chain):
    """Broken temperature sensor, then an empty battery, both with motion enabled. The lifecycle manager must neither
    report FAULT nor power off before the arms are down: FAULT in the heartbeat locks motion at once."""
    node, page, base, marker, faults, _ = chain
    log = []                                                         # (time, lifecycle state or motion state)

    def on_state(m):
        if not any(k == "life" for _, k, _ in log) or [v for _, k, v in log if k == "life"][-1] != m.data:
            log.append((time.monotonic(), "life", m.data))

    def on_pmu(m):
        v = next((kv.value for kv in m.values if kv.key == "motion_state"), "")
        if not any(k == "motion" for _, k, _ in log) or [x for _, k, x in log if k == "motion"][-1] != v:
            log.append((time.monotonic(), "motion", v))
        latest["pmu"] = m
    latest = {}
    node.create_subscription(String, "/homemy/lifecycle/state", on_state, 50)
    node.create_subscription(DiagnosticStatus, "/pmu/status", on_pmu, 50)
    node.create_subscription(DiagnosticStatus, "/pmu/events", lambda m: log.append((time.monotonic(), "event", m.name)), 50)
    arms = MotionController(node, park_s=1.5)

    def last(kind):
        return next((v for _, k, v in reversed(log) if k == kind), None)

    def wait(cond, timeout=20.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if cond():
                return
            time.sleep(0.05)
        raise AssertionError(f"not reached; {log[-12:]}")

    def enable():
        def ready():
            v = {kv.key: kv.value for kv in latest["pmu"].values} if "pmu" in latest else {}
            return last("life") == "READY" and v.get("inhibit_bits") == ""
        wait(ready)
        assert call(node, Trigger, "/pmu/motion_enable", Trigger.Request()).success
        wait(lambda: last("motion") == "ENABLED")

    def stopped(cmd):
        """Breaks something; returns the lifecycle states reported until motion was locked, and that time."""
        n, arms.flags = len(log), 0
        sim(base, cmd)
        wait(lambda: last("motion") == "LOCKED")
        part = log[n:]
        states = [v for _, k, v in part if k == "motion"]
        assert states == ["STOPPING_PLANNED", "LOCKED"], part
        t = {v: at for at, k, v in part if k == "motion"}
        assert 1.4 < t["LOCKED"] - t["STOPPING_PLANNED"] < 3.0, part
        return [v for at, k, v in part if k == "life" and at < t["LOCKED"]], t["LOCKED"]

    wait(lambda: last("life") == "FAULT")                            # a new PMU: commissioning first
    post(page, "/api/login", {"password": "nur-fuer-den-test-1"})
    assert post(page, "/api/params/save", {})["status"] == 0
    assert call(node, Trigger, "/pmu/fault_acknowledge", Trigger.Request()).success

    enable()
    before, _ = stopped("ntc 0")
    assert before == []
    wait(lambda: last("life") == "FAULT")                            # only now
    sim(base, "ntc 1")

    enable()
    before, locked = stopped("battery 32.9")
    assert before == ["SHUTTING_DOWN"] and not marker.exists(), log[-20:]
    wait(marker.exists)
    assert 0.5 < marker.stat().st_mtime - (time.time() - (time.monotonic() - locked)) < 4.0   # bus empty first


def start_bridge_again(procs):
    """As systemd does after a crash of pmu_bridge."""
    procs[2].wait(5)
    procs[2] = subprocess.Popen(procs[2].args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(
        os.environ, PYTHONPATH=os.pathsep.join([str(BRIDGE), str(SERVICE), os.environ.get("PYTHONPATH", "")])))


def test_a_crash_lays_down_the_arms_before_anything_locks(chain):
    """Owner decision 2026-12-24: when the robot software falls silent, the PMU service has the arms laid down first. Killed while
    motion is enabled: pmu_bridge, which systemd starts again after half a second, then the lifecycle manager, which stays away."""
    node, page, _, _, _, procs = chain
    now, stops = {}, []
    node.create_subscription(DiagnosticStatus, "/pmu/status", lambda m: now.update({kv.key: kv.value for kv in m.values}), 50)
    node.create_subscription(DiagnosticStatus, "/pmu/events", lambda m: stops.append(m.values[0].value)
                             if "MOTION_STOPPED_PLANNED" in m.name else None, 50)
    arms = MotionController(node, park_s=1.0)

    def wait(cond, timeout=20.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if cond():
                return
            time.sleep(0.05)
        raise AssertionError(f"not reached; {now}, planned stops {stops}")

    def enable():
        arms.flags = 0
        wait(lambda: (now.get("motion_state"), now.get("inhibit_bits"), now.get("Linux-Zustand an die PMU")) == ("LOCKED", "", "READY"))
        # Over the service page: for 20 s ROS still lists the service of the killed pmu_bridge, and a call may go there. More
        # than once: after a stop the PMU makes everybody wait, and the first status after it may not show that yet.
        wait(lambda: post(page, "/api/command", {"command": "MOTION_ENABLE"})["result_text"] == "angenommen")
        wait(lambda: now["motion_state"] == "ENABLED")
        stops.clear()

    wait(lambda: now.get("Linux-Zustand an die PMU") == "FAULT")     # a new PMU: commissioning first
    post(page, "/api/login", {"password": "nur-fuer-den-test-1"})
    assert post(page, "/api/params/save", {})["status"] == 0
    assert call(node, Trigger, "/pmu/fault_acknowledge", Trigger.Request()).success

    enable()
    procs[2].kill()
    time.sleep(0.5)
    start_bridge_again(procs)
    wait(lambda: stops)
    assert stops == ["0"]                                            # 0: the arms are down; 1: the time was over

    enable()
    procs[3].kill()
    procs[3].wait(5)
    wait(lambda: stops, timeout=6)
    assert stops == ["0"]
    wait(lambda: now["Linux-Zustand an die PMU"] == "FAULT" and now["motion_state"] == "LOCKED", timeout=2)


class DriveDriver:
    """Stand-in for the drive driver as the lock (contracts/hardware/pmu-arms-hold.md): locked, or asks for the release and then
    may move. ``answers``: what /pmu/status said to it, and when."""
    def __init__(self, node):
        self.locked, self.seq, self.answers, self.pub = True, 1000, [], node.create_publisher(String, "/homemy/base_lock", 10)
        node.create_subscription(DiagnosticStatus, "/pmu/status", self.on_status, 50)
        node.create_timer(0.1, self.report)

    def on_status(self, msg):
        values = {kv.key: kv.value for kv in msg.values}
        said = (values.get("base_lock"), values.get("base_lock_seq"))
        if not self.answers or self.answers[-1][1] != said:
            self.answers.append((time.monotonic(), said))

    def report(self):
        self.pub.publish(String(data=json.dumps({"locked": self.locked, "seq": self.seq})))

    def ask(self, locked):
        self.locked, self.seq = locked, self.seq + 1
        self.report()
        return time.monotonic()

    def said(self, word):
        return next((t for t, answer in self.answers if answer == (word, str(self.seq))), None)


def on_the_bus(base, seconds):
    """Listens in place of the dead computer: [(motion state, HOLD_STATUS byte 0)] of the PMU, without repetitions."""
    from homemy_pmu_service import protocol as P
    s, seen, motion = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), [], None
    s.bind(("127.0.0.1", base + 1))
    s.settimeout(0.5)
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        data = s.recv(64)
        can_id, frame = data[0] | data[1] << 8, data[-8:]
        if can_id == P.ID_STATUS:
            motion = P.MOTION_STATE[P.decode_status(frame)["motion_state"]]
        elif can_id == P.ID_HOLD_STATUS and motion and (not seen or seen[-1] != (motion, frame[0])):
            seen.append((motion, frame[0]))
    s.close()
    return seen


@pytest.mark.parametrize("moment", ["locked", "moves"])
def test_the_whole_computer_dies(chain, moment):
    """Owner decision 2026-12-27: while the base is locked the power stays on, the arms hold, and they are laid down once the
    computer is back. When the base may move, the power goes at once, as before."""
    node, page, base, _, _, procs = chain
    now, seen, stops = {}, [], []

    def on_status(m):
        now.update({kv.key: kv.value for kv in m.values})
        if now.get("motion_state") and (not seen or seen[-1] != now["motion_state"]):
            seen.append(now["motion_state"])
    node.create_subscription(DiagnosticStatus, "/pmu/status", on_status, 50)
    node.create_subscription(DiagnosticStatus, "/pmu/events", lambda m: stops.append(m.values[0].value)
                             if "MOTION_STOPPED_PLANNED" in m.name else None, 50)
    life = []
    node.create_subscription(String, "/homemy/lifecycle/state", lambda m: life.append((time.monotonic(), m.data)), 50)

    def wait(cond, timeout=20.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if cond():
                return
            time.sleep(0.02)
        raise AssertionError(f"not reached; {now}, {seen}")

    wait(lambda: now.get("Linux-Zustand an die PMU") == "FAULT")     # a new PMU: commissioning first
    post(page, "/api/login", {"password": "nur-fuer-den-test-1"})
    assert post(page, "/api/param", {"id": 0x0413, "value": 10})["status"] == 0
    assert post(page, "/api/params/save", {})["status"] == 0
    assert call(node, Trigger, "/pmu/fault_acknowledge", Trigger.Request()).success
    driver = DriveDriver(node)
    wait(lambda: (now.get("motion_state"), now.get("inhibit_bits"), now.get("Linux-Zustand an die PMU")) == ("LOCKED", "", "READY"))
    wait(lambda: post(page, "/api/command", {"command": "MOTION_ENABLE"})["result_text"] == "angenommen")
    wait(lambda: driver.said("covered"))
    for _ in range(5):                                               # there and back again: how long does the driver wait?
        asked = driver.ask(False)
        wait(lambda: driver.said("free"), 2.0)
        assert driver.said("free") - asked < 0.6                     # 0.3 s by contract; this computer may be busy
        driver.ask(True)
        wait(lambda: driver.said("covered"), 2.0)
    if moment == "moves":
        driver.ask(False)
        wait(lambda: driver.said("free"), 2.0)
    assert seen[-1] == "ENABLED"

    for p in procs[1:]:                                              # service, bridge and manager at once: the computer is gone
        p.kill()
    for p in procs[1:]:
        p.wait(5)
    heard = on_the_bus(base, 4.0)
    if moment == "moves":
        assert heard[-1] == ("LOCKED", 0) and "HOLDING" not in [motion for motion, _ in heard]
        return
    assert heard[-1] == ("HOLDING", 2) and "LOCKED" not in [motion for motion, _ in heard]

    now.clear(), seen.clear(), life.clear()
    arms = MotionController(node, park_s=2.0)                        # can lay down the arms once it is asked to
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(MANAGER), str(BRIDGE), str(SERVICE), os.environ.get("PYTHONPATH", "")]))
    procs[1:] = [subprocess.Popen(p.args, env=env, cwd=SERVICE if p is procs[1] else None, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL) for p in procs[1:]]
    wait(lambda: "LOCKED" in seen, 25.0)
    locked_at = time.monotonic()
    wait(lambda: stops, 2.0)                                         # the event comes with the next round of pmu_bridge
    assert seen == ["HOLDING", "LOCKED"] and stops == ["0"] and arms.flags == IDLE | PARKED       # 0: the arms are down
    wait(lambda: life and life[-1][1] == "READY", 15.0)
    assert not [state for t, state in life if t < locked_at - 0.3 and state == "READY"]            # not ready before


def assert_nobody_pauses(node, seconds=2.0):
    """When the lifecycle state is late for 0.5 s, the PMU locks motion at once and raised arms drop."""
    states, reports = [], []
    node.create_subscription(String, "/homemy/lifecycle/state", lambda m: states.append((time.monotonic(), m.data)), 10)
    node.create_subscription(DiagnosticStatus, "/pmu/status", lambda m: reports.append(time.monotonic()), 10)
    end = time.monotonic() + 15.0
    while time.monotonic() < end and not (states and states[-1][1] == "FAULT"):      # a new PMU; the first fault record is due
        time.sleep(0.05)
    assert states and states[-1][1] == "FAULT"
    states.clear()
    reports.clear()
    time.sleep(seconds)
    assert len(states) >= 9 * seconds and len(reports) >= 4.5 * seconds               # 10 and 5 per second
    assert max(b[0] - a[0] for a, b in zip(states, states[1:])) < 0.3


def test_the_chain_does_not_depend_on_the_wall_clock(tmp_path):
    """A computer sets its clock after the start, also back. Timers of ROS follow it unless they are told otherwise: set back
    by 0.8 s, both nodes fell silent for 0.8 s (2026-12-24). Here it stands still: use_sim_time, and nobody sends /clock."""
    with running_chain(tmp_path, "-p", "use_sim_time:=true") as parts:
        assert_nobody_pauses(parts[0])


def test_the_chain_does_not_wait_for_the_disk(tmp_path):
    """The lifecycle manager writes a record in the very moment of a fault, when the arms are to be laid down. Here the disk
    hangs: nobody reads the pipe that takes the records. A log file of ROS would stop the whole program, so there is none."""
    faults = tmp_path / "faults.jsonl"
    os.mkfifo(faults)
    with running_chain(tmp_path) as parts:
        assert_nobody_pauses(parts[0])
        with open(faults, encoding="utf-8") as records:                              # the disk is back: nothing is lost
            assert json.loads(records.readline())["code"] == "E-SYS-002"
        assert not list((tmp_path / "ros_log").glob("*"))


class Gate:
    """The real motion gate as robot.launch.py starts it on a robot with a PMU, and somebody who holds the direction pad."""
    def __init__(self, node, page):
        self.node, self.page, self.says, self.pmu, self.ahead = node, page, {}, {}, Twist()
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        node.create_subscription(String, "/homemy/motion_gate/status_json", lambda m: self.says.update(json.loads(m.data)), latched)
        node.create_subscription(DiagnosticStatus, "/pmu/status", lambda m: self.pmu.update({kv.key: kv.value for kv in m.values}), 10)
        self.mapping = node.create_publisher(Bool, "/homemy/mapping_mode/active", latched)
        self.pad = node.create_publisher(Twist, "/homemy/cmd_vel/teleop", 5)
        node.create_timer(0.05, self.drive_by_hand)

    def drive_by_hand(self):
        self.mapping.publish(Bool(data=True))
        self.pad.publish(self.ahead)

    def wait(self, cond, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if cond():
                return
            time.sleep(0.02)
        raise AssertionError(f"the motion gate says {self.says.get('reasons')}, the PMU {self.pmu.get('motion_state')} "
                             f"{self.pmu.get('inhibit_bits')}")

    def closed_by(self, reason, timeout=1.0):
        self.wait(lambda: not self.says["open"] and reason in self.says["reasons"], timeout)

    def commission(self):
        post(self.page, "/api/login", {"password": "nur-fuer-den-test-1"})
        assert post(self.page, "/api/params/save", {})["status"] == 0
        assert call(self.node, Trigger, "/pmu/fault_acknowledge", Trigger.Request()).success

    def enable(self):
        """Motion, once nothing speaks against it any more; after a stop the PMU makes everybody wait."""
        self.wait(lambda: (self.pmu.get("motion_state"), self.pmu.get("inhibit_bits")) == ("LOCKED", ""), 20.0)
        self.wait(lambda: post(self.page, "/api/command", {"command": "MOTION_ENABLE"})["result_text"] == "angenommen", 10.0)
        self.wait(lambda: self.pmu["motion_state"] == "ENABLED", 10.0)


@contextmanager
def motion_gate(node, page):
    path = os.environ.get("PYTHONPATH", "")
    programs = [subprocess.Popen([sys.executable, "-m", module, *parameters], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 env=dict(os.environ, PYTHONPATH=os.pathsep.join([str(package), path])))
                for package, module, parameters in (
                    (REPO / "src" / "homemy_motion_gate", "homemy_motion_gate.motion_gate_node",
                     ["--ros-args", "-p", "protect_manual_driving:=false", "-p", "pmu_status_topic:=/pmu/status",
                      "-p", f"geometry_file:={REPO / 'src' / 'homemy_description' / 'config' / 'geometry.yaml'}"]),
                    (MANAGER, "homemy_boot_manager.lifecycle_bridge_node", []))]
    try:
        yield Gate(node, page)
    finally:
        for p in programs:
            p.terminate()
            p.wait(10)


def test_the_motion_gate_hears_this_chain(chain):
    """The names, the durability, and the emergency stop that homemy_motion_gate waits for (contracts/ros/motion-gate.md).

    Both sides had all their own tests green and did not hear each other (2026-12-24). And if the PMU or its service falls
    silent, "not pressed" must not live on: the gate has to close, and open again when the PMU is back. The bridge with the
    fixed values runs beside it all the time, in case somebody starts it on a robot with a PMU. After an emergency stop the
    robot stands until a new order comes (docs/decisions/2026-12-24-after-an-emergency-stop.md)."""
    node, page, base, _, _, procs = chain
    with motion_gate(node, page) as gate:
        gate.wait(lambda: "lifecycle_not_ready" in gate.says.get("reasons", []), 15.0)    # it hears the chain: a new PMU is not ready
        gate.commission()
        gate.wait(lambda: gate.says["reasons"] == ["pmu_not_enabled"], 20.0)              # READY alone moves nothing
        gate.ahead.linear.x = 0.1
        gate.enable()
        gate.wait(lambda: gate.says["open"], 2.0)
        assert gate.says["command"]["linear_mps"] == pytest.approx(0.1)
        for silent in procs[:2]:                                                          # the PMU, then its service hangs
            silent.send_signal(signal.SIGSTOP)
            gate.closed_by("estop_stale", 4.0)
            silent.send_signal(signal.SIGCONT)
            time.sleep(1.5)
            if silent is procs[1]:                                                        # without a heartbeat the PMU has locked
                gate.enable()
            gate.wait(lambda: gate.says["open"], 5.0)
        sim(base, "permit 0")                                                             # emergency stop pressed
        gate.closed_by("estop_pressed")
        sim(base, "permit 1")                                                             # released, but the pad is still held:
        gate.enable()
        time.sleep(1.0)
        assert gate.says["reasons"] == ["after_estop"]                                    # it waits for a new order
        gate.ahead.linear.x = 0.0
        gate.wait(lambda: gate.says["open"], 5.0)
        gate.ahead.linear.x = 0.1
        gate.wait(lambda: gate.says["open"] and gate.says["command"]["linear_mps"] == pytest.approx(0.1), 5.0)


def test_the_wheels_stop_before_the_arms_go_down(chain):
    """During a planned stop the drives keep their power for up to 20 s. The robot drove on all that time (2026-12-25)."""
    node, page, base, _, _, _ = chain
    with motion_gate(node, page) as gate:
        gate.wait(lambda: gate.says.get("reasons"), 15.0)
        gate.commission()
        arms = MotionController(node, park_s=2.0)
        gate.ahead.linear.x = 0.1
        gate.enable()
        gate.wait(lambda: gate.says["open"], 2.0)
        sim(base, "ntc 0")                                                                # a broken sensor: arms first
        gate.wait(lambda: gate.pmu["motion_state"] == "STOPPING_PLANNED", 5.0)
        gate.closed_by("pmu_not_enabled", 0.5)
        assert gate.pmu["motion_state"] == "STOPPING_PLANNED" and gate.says["command"]["linear_mps"] == 0.0
        gate.wait(lambda: gate.pmu["motion_state"] == "LOCKED", 5.0)
        sim(base, "ntc 1")
        arms.flags = 0
        gate.enable()
        gate.wait(lambda: gate.says["open"], 2.0)                                         # a pause, not the end of the order


def test_an_emergency_stop_that_nobody_heard(chain):
    """Pressed and released while pmu_bridge is down: /homemy/safety/estop never says true. The PMU has logged it, and
    estop_seq in /pmu/status tells afterwards (contracts/ros/pmu-linux.md)."""
    node, page, base, _, _, procs = chain
    with motion_gate(node, page) as gate:
        heard = []
        node.create_subscription(Bool, "/homemy/safety/estop", lambda m: heard.append(m.data), 10)
        gate.wait(lambda: gate.says.get("reasons"), 15.0)
        gate.commission()
        gate.ahead.linear.x = 0.1
        gate.enable()
        gate.wait(lambda: gate.says["open"], 2.0)
        number = gate.pmu["estop_seq"]
        procs[2].kill()
        sim(base, "permit 0")
        time.sleep(1.0)
        sim(base, "permit 1")
        time.sleep(0.5)
        start_bridge_again(procs)
        gate.enable()
        time.sleep(1.0)
        assert gate.says["reasons"] == ["after_estop"] and gate.pmu["estop_seq"] != number and not any(heard)
        gate.ahead.linear.x = 0.0
        gate.wait(lambda: gate.says["open"], 5.0)


@pytest.mark.parametrize("ends", ["the wire of one motor breaks", "the drive program dies"])
def test_a_wheel_that_nobody_can_stop_loses_its_power(chain, ends):
    """A motor that hears nothing any more keeps its speed (contracts/ros/motion-control.md, "Supervision"). The motion gate asks
    for the power to be cut, and it must not do so again once somebody has enabled motion."""
    node, page, _, _, _, _ = chain
    with motion_gate(node, page) as gate:
        drive, says = node.create_publisher(String, "/homemy/drivebase/state_json", 10), {"ready": True, "turning": None, "cannot_stop": None}
        node.create_timer(0.05, lambda: says and drive.publish(String(data=json.dumps(says))))
        gate.wait(lambda: gate.says.get("reasons"), 15.0)
        gate.commission()
        gate.ahead.linear.x = 0.1
        gate.enable()
        gate.wait(lambda: gate.says["open"], 2.0)
        says["turning"] = "both"
        time.sleep(1.5)
        assert gate.pmu["motion_state"] == "ENABLED"
        still = {"ready": False, "turning": "left", "cannot_stop": "left"}
        if ends.startswith("the wire"):
            says.update(still)
        else:
            says.clear()
        gate.wait(lambda: gate.pmu["motion_state"] == "LOCKED", 3.0)
        says.update(still)
        gate.enable()
        time.sleep(2.0)
        assert gate.pmu["motion_state"] == "ENABLED"


@contextmanager
def wheels(node):
    """The real drive driver and its guard process against simulated motors, started again after a crash as on the robot."""
    launch = f"exec ros2 launch homemy_bringup drivebase_sim.launch.py unlocked:=true sim_id:=chain{os.getpid()}"
    try:
        get_package_share_directory("homemy_bringup")
    except PackageNotFoundError:                                    # colcon shows a package only those that it depends on
        if not (REPO / "install" / "setup.bash").is_file():
            pytest.skip("the launch files of the robot are not installed")
        launch = f"source {REPO}/install/setup.bash && {launch}"
    start = subprocess.Popen(["bash", "-c", launch], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    says = {}
    node.create_subscription(String, "/homemy/drivebase/state_json", lambda m: says.update(json.loads(m.data)), 10)

    def crash(how):
        [driver] = [int(p.name) for p in Path("/proc").glob("[0-9]*") if os.getpgid(int(p.name)) == start.pid
                    and any(part.endswith(b"/homemy_drivebase/drivebase") for part in (p / "cmdline").read_bytes().split(b"\0"))]
        if how == "crashes with a broken wire":
            os.kill(driver, signal.SIGSTOP)                         # so that it does not notice the wire itself
            fault = ParameterValue(type=ParameterType.PARAMETER_STRING, string_value="cut")
            call(node, SetParameters, "/homemy_sim_base/set_parameters",
                 SetParameters.Request(parameters=[Parameter(name="left_motor_fault", value=fault)]))
        os.kill(driver, signal.SIGSTOP if how == "hangs" else signal.SIGKILL)
    try:
        yield says, crash
    finally:
        os.killpg(start.pid, signal.SIGINT)
        start.wait(15)


@pytest.mark.parametrize("how", ["crashes", "hangs", "crashes with a broken wire"])
def test_the_drive_program_is_gone_while_the_wheels_turn(chain, how):
    """Its guard process stops both motors at once (docs/decisions/2026-12-26-every-program-comes-back.md). Then the power has to
    stay on, or raised arms drop for nothing. A motor that the guard does not reach has to lose its power, also when a new
    drive program is back that knows nothing of it (docs/decisions/2026-12-25-arms-go-down-first.md)."""
    node, page, _, _, _, _ = chain
    with motion_gate(node, page) as gate, wheels(node) as (drive, crash):
        gate.wait(lambda: gate.says.get("reasons") and drive.get("ready"), 40.0)
        gate.commission()
        gate.ahead.linear.x = 0.1
        gate.enable()
        gate.wait(lambda: drive["turning"] == "both", 5.0)
        time.sleep(1.5)
        crash(how)
        began = time.monotonic()
        if how == "crashes with a broken wire":
            gate.wait(lambda: gate.pmu["motion_state"] == "LOCKED", 5.0)
            print(f"RESULT the power is off {time.monotonic() - began:.1f} s after the crash")
        else:
            for _ in range(250):
                assert gate.pmu["motion_state"] == "ENABLED"
                time.sleep(0.02)


def test_nobody_waits_at_full_speed():
    """The cause of the pauses on GitHub: warnings about the connection of a subscription, see QUIET in homemy_pmu_bridge/node.py.
    How late everything came was luck, and worse on a fast computer; so this looks at the subscriptions themselves."""
    sys.path[:0] = [str(MANAGER), str(BRIDGE), str(SERVICE)]
    from homemy_boot_manager.node import BootManagerNode
    from homemy_pmu_bridge.node import PmuBridgeNode
    from homemy_pmu_service.bridge import BRIDGE_BACK_S
    domain, _, lock = own_place()
    robot_network(domain)
    rclpy.init()
    nodes = [PmuBridgeNode(), BootManagerNode()]
    try:
        for node in nodes:
            assert len(list(node.subscriptions)) >= 2
            assert not [s.topic_name for s in node.subscriptions if s.event_handlers]
        assert nodes[1].pmu_timeout >= BRIDGE_BACK_S + 1.5          # it hears a new pmu_bridge up to 1 s after the PMU service
    finally:
        for node in nodes:
            node.destroy_node()
        rclpy.shutdown()
        lock.close()
