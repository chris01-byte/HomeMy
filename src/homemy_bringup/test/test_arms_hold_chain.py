"""The whole computer dies. Do raised arms keep their power while HomeMY stands, and does no wheel ever turn on with it?

The real drive driver with simulated motors, the motion gate, the lifecycle manager, pmu_bridge and the PMU service against the
firmware of the PMU in simulation (contracts/hardware/pmu-arms-hold.md). Whatever is the computer here ends at once, like a PC without
power: also the launch, which would start programs again, and the guard of the motors. The PMU, the motors and this test live on.

The motors run on from the capacitors of their bus until it is down to 12 V. The simulated PMU lets it fall by 20 V per second, more
slowly than motors at work would. So a robot on its way stops 2 s after the computer has died, today as well as with this function.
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
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from geometry_msgs.msg import PoseStamped
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from std_msgs.msg import String

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src" / "homemy_boot_manager" / "test"))
from test_chain import motion_gate, post, running_chain  # noqa: E402

ARMS_HOLD_MAX_MIN = 0x0413      # parameter of the PMU, delivered as 0: off
CUT_AFTER = 0.7                 # s: the PMU waits 0.5 s for a sign of life
MOTORS_RUN_ABOVE = 12.0         # V
LIVE_ON = (b"pmu_sim", b"sim_base")


class MotorPower:
    """The bus of the PMU feeds the wheel motors. This test asks for its voltage itself, for the computer may be dead."""

    def __init__(self, node, base):
        self.on, self.volts, self.ends = None, [], False                # (time, V)
        self.asks = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.asks.settimeout(0.5)
        self.asks.connect(("127.0.0.1", base + 2))
        self.motors = node.create_client(SetParameters, "/homemy_sim_base/set_parameters")
        self.thread = threading.Thread(target=self._watch)
        self.thread.start()

    def _watch(self):
        while not self.ends:
            self.asks.send(b"status")
            self.volts.append((time.monotonic(), json.loads(self.asks.recv(512))["bus"]))
            on = self.volts[-1][1] > MOTORS_RUN_ABOVE
            if on != self.on and self.motors.service_is_ready():
                self.on = on
                value = ParameterValue(type=ParameterType.PARAMETER_BOOL, bool_value=on)
                self.motors.call_async(SetParameters.Request(parameters=[Parameter(name="motor_power", value=value)]))
            time.sleep(0.02)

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
def robot(tmp_path):
    """HomeMY at the table: motion is enabled, the arms are not parked, and it has stood long enough to lock its wheels."""

    with running_chain(tmp_path) as (node, page, base, _, _, _), motion_gate(node, page) as gate:
        launch = subprocess.Popen(["ros2", "launch", "homemy_bringup", "drivebase_sim.launch.py", "unlocked:=true", "base_lock:=true",
                                   f"sim_id:=hold{os.getpid()}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        drive, places, power = {}, [], MotorPower(node, base)
        node.create_subscription(String, "/homemy/drivebase/state_json", lambda m: drive.update(json.loads(m.data)), 10)
        node.create_subscription(PoseStamped, "/homemy/sim/ground_truth",
                                 lambda m: places.append((time.monotonic(), m.pose.position.x, m.pose.position.y)), 10)
        try:
            gate.wait(lambda: gate.says.get("reasons") and places, 30.0)
            post(page, "/api/login", {"password": "nur-fuer-den-test-1"})
            assert post(page, "/api/param", {"id": ARMS_HOLD_MAX_MIN, "value": 10})["status"] == 0
            gate.commission()
            gate.enable()
            gate.wait(lambda: drive.get("ready") and gate.pmu.get("base_lock") == "covered", 20.0)
            yield SimpleNamespace(gate=gate, drive=drive, places=places, power=power, computer=computer(launch))
        finally:
            power.close()
            os.killpg(launch.pid, signal.SIGCONT)
            os.killpg(launch.pid, signal.SIGINT)
            try:
                launch.wait(15)
            finally:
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


def dies(pids):
    for how in (signal.SIGSTOP, signal.SIGKILL):                        # nobody has the time to react to the end of another
        for pid in pids:
            os.kill(pid, how)
    return time.monotonic()


@pytest.mark.parametrize("moment", ["locked", "driving", 0.08, 0.14, 0.2, 0.3])
def test_the_computer_dies(tmp_path, moment):
    """``moment``: locked, on the way, or so many seconds after the first command, while the wheels are being released."""

    with robot(tmp_path) as r:
        if moment != "locked":
            r.gate.ahead.linear.x = 0.1
        if moment == "driving":
            r.gate.wait(lambda: r.drive["turning"] == "both", 5.0)
        time.sleep(moment if isinstance(moment, float) else 1.0)
        died = dies(r.computer)
        time.sleep(3.0)

        def way(since, until):
            there = [place for place in r.places if died + since <= place[0] <= died + until]
            return math.dist(there[0][1:], there[-1][1:])
        full = [volts for at, volts in r.power.volts if at <= died][-1]
        cut = next((at - died for at, volts in r.power.volts if at > died and volts < full - 1.0), None)
        rolled = way(0.0, 3.0)
        print(f"RESULT the computer dies, {moment}: the PMU " + ("leaves the power on" if cut is None else f"cuts the power after {cut:.2f} s")
              + f", the robot rolls {100 * rolled:.1f} cm")
        assert way(2.5, 3.0) < 0.001                                    # whatever happened, it stands now
        if moment == "locked":
            assert cut is None and rolled < 0.001
        elif moment == "driving" or rolled > 0.001:
            assert cut is not None and cut < CUT_AFTER
