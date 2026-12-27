"""The computer dies on the way, or a wheel cannot be stopped any more. Do the wheels stand soon, and do raised arms keep their power?

The real drive driver with simulated motors, the motion gate, the lifecycle manager, pmu_bridge and the PMU service against the
firmware of the PMU in simulation (contracts/hardware/pmu-arms-hold.md). When the computer dies, everything that runs on it ends at
once, like a PC without power: also the launch, which would start programs again, and the guard of the motors. The PMU, the motors
and this test live on. Wheels and lift have a switch of their own on board A5; what the motors get is what the PMU leaves them.
"""

import json
import math
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager, suppress
from pathlib import Path
from types import SimpleNamespace

import pytest
from geometry_msgs.msg import PoseStamped
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from std_msgs.msg import String

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src" / "homemy_boot_manager" / "test"))
from test_chain import Arms, motion_gate, post, running_chain  # noqa: E402

ARMS_HOLD_MAX_MIN = 0x0413      # parameter of the PMU, delivered as 0: off
CUT_AFTER = 0.7                 # s: the PMU waits 0.5 s for a sign of life
MOTORS_RUN_ABOVE = 12.0         # V
LIVE_ON = (b"pmu_sim", b"sim_base")


class Power:
    """What the PMU leaves the wheels and the arms, V. This test asks it itself, for the computer may be dead, and passes it on."""

    def __init__(self, node, base):
        self.on, self.seen, self.ends = None, [], False                 # (time, wheels and lift, arms)
        self.asks = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.asks.settimeout(0.5)
        self.asks.connect(("127.0.0.1", base + 2))
        self.motors = node.create_client(SetParameters, "/homemy_sim_base/set_parameters")
        self.thread = threading.Thread(target=self._watch)
        self.thread.start()

    def _watch(self):
        while not self.ends:
            self.asks.send(b"status")
            now = json.loads(self.asks.recv(512))
            self.seen.append((time.monotonic(), now["drive"], now["bus"]))
            on = now["drive"] > MOTORS_RUN_ABOVE
            if on != self.on and self.motors.service_is_ready():
                self.on = on
                self.set("motor_power", type=ParameterType.PARAMETER_BOOL, bool_value=on)
            time.sleep(0.02)

    def set(self, name, **value):
        self.motors.call_async(SetParameters.Request(parameters=[Parameter(name=name, value=ParameterValue(**value))]))

    def gone_after(self, which, since):
        """s until the wheels (1) or the arms (2) began to lose their voltage; None: they have kept it."""

        full = [seen[which] for seen in self.seen if seen[0] <= since][-1]
        return next((seen[0] - since for seen in self.seen if seen[0] > since and seen[which] < full - 1.0), None)

    def close(self):
        self.ends = True
        self.thread.join()
        self.asks.close()


@pytest.fixture(autouse=True)
def own_environment():
    """The chain sets the network of the robot in this process. The tests after this one have their own."""

    before = dict(os.environ)
    yield
    os.environ.clear()
    os.environ.update(before)


@contextmanager
def robot_on_its_way(tmp_path, arms_free):
    """HomeMY drives at 0.1 m/s with raised arms."""

    with running_chain(tmp_path) as (node, page, base, _, _, _), motion_gate(node, page) as gate:
        launch = subprocess.Popen(["ros2", "launch", "homemy_bringup", "drivebase_sim.launch.py", "unlocked:=true", f"sim_id:=hold{os.getpid()}"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        drive, places, power, _ = {}, [], Power(node, base), Arms(node, arms_free)
        node.create_subscription(String, "/homemy/drivebase/state_json", lambda m: drive.update(json.loads(m.data)), 10)
        node.create_subscription(PoseStamped, "/homemy/sim/ground_truth",
                                 lambda m: places.append((time.monotonic(), m.pose.position.x, m.pose.position.y)), 10)
        try:
            gate.wait(lambda: gate.says.get("reasons") and places, 30.0)
            post(page, "/api/login", {"password": "nur-fuer-den-test-1"})
            assert post(page, "/api/param", {"id": ARMS_HOLD_MAX_MIN, "value": 10})["status"] == 0
            gate.commission()
            gate.enable()
            gate.wait(lambda: drive.get("ready") and gate.pmu.get("hold") == ("covered" if arms_free else "none"), 20.0)
            gate.ahead.linear.x = 0.1
            gate.wait(lambda: drive["turning"] == "both", 5.0)
            time.sleep(1.0)

            def way(begins, ends):
                there = [place for place in places if begins <= place[0] <= ends]
                return math.dist(there[0][1:], there[-1][1:])
            assert way(time.monotonic() - 0.5, time.monotonic()) > 0.03
            yield SimpleNamespace(gate=gate, drive=drive, power=power, launch=launch, way=way)
        finally:
            power.close()
            os.killpg(launch.pid, signal.SIGCONT)
            os.killpg(launch.pid, signal.SIGINT)
            try:
                launch.wait(15)
            finally:
                with suppress(ProcessLookupError):                      # nobody of it is left
                    os.killpg(launch.pid, signal.SIGKILL)


def computer(launch):
    """Every program of this chain but the PMU and the motors."""

    domain, found = f"ROS_DOMAIN_ID={os.environ['ROS_DOMAIN_ID']}".encode(), []
    for folder in Path("/proc").glob("[0-9]*"):
        try:
            if domain in (folder / "environ").read_bytes().split(b"\0") and not any(name in (folder / "cmdline").read_bytes() for name in LIVE_ON):
                found.append(int(folder.name))
        except OSError:
            continue
    assert launch.pid in found
    return [pid for pid in found if pid != os.getpid()]


@pytest.mark.parametrize("arms_free", [True, False])
def test_the_computer_dies_on_the_way(tmp_path, arms_free):
    """Owner decision 2026-12-27. Arms that touch nothing hold; arms at work might press on something, so everything goes off."""

    with robot_on_its_way(tmp_path, arms_free) as r:
        pids = computer(r.launch)
        for how in (signal.SIGSTOP, signal.SIGKILL):                    # nobody has the time to react to the end of another
            for pid in pids:
                os.kill(pid, how)
        died = time.monotonic()
        time.sleep(3.0)
        wheels, arms, rolled = r.power.gone_after(1, died), r.power.gone_after(2, died), r.way(died, died + 3.0)
        print(f"RESULT the computer dies on the way, the arms are {'free' if arms_free else 'at work'}: wheels off after {wheels:.2f} s, the robot "
              f"rolls {100 * rolled:.0f} cm, the arms " + ("keep their power" if arms is None else f"lose theirs after {arms:.2f} s"))
        assert wheels < CUT_AFTER and rolled < 0.15 and r.way(died + 2.5, died + 3.0) < 0.001
        assert arms is None if arms_free else arms < CUT_AFTER


def test_a_wheel_that_cannot_be_stopped_costs_the_wheels_their_power_and_not_the_arms(tmp_path):
    """The wire of a motor breaks on the way: it keeps its speed. Afterwards somebody mends it and enables motion, and the robot drives on."""

    with robot_on_its_way(tmp_path, arms_free=False) as r:
        r.power.set("left_motor_fault", type=ParameterType.PARAMETER_STRING, string_value="cut")
        broke = time.monotonic()
        r.gate.wait(lambda: r.gate.pmu["motion_state"] == "ARMS_ONLY", 3.0)
        time.sleep(2.0)
        wheels = r.power.gone_after(1, broke)
        print(f"RESULT the wire of a motor breaks on the way: wheels off after {wheels:.2f} s, the robot moves {100 * r.way(broke, broke + 2.0):.0f} cm")
        assert r.power.gone_after(2, broke) is None and r.way(time.monotonic() - 0.5, time.monotonic()) < 0.001

        r.gate.ahead.linear.x = 0.0
        r.power.set("left_motor_fault", type=ParameterType.PARAMETER_STRING, string_value="")
        r.gate.enable()
        r.gate.wait(lambda: r.drive["ready"] and r.gate.says["open"], 20.0)
        r.gate.ahead.linear.x = 0.1
        time.sleep(3.0)
        assert r.way(time.monotonic() - 1.0, time.monotonic()) > 0.06 and r.gate.pmu["motion_state"] == "ENABLED"
