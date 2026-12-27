"""Shared helpers of the end-to-end tests: an app-like WebSocket client,
launching a profile in its own ROS domain, and setting parameters.

Everything is simulated. No hardware is used.
"""

from __future__ import annotations

import base64
import json
import os
import random
import re
import signal
import socket
import struct
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import rclpy
from rcl_interfaces.msg import Parameter as ParameterMsg, ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node

# With HOMEMY_RECORD_FIXTURES=<dir> the tests write the frames they received
# to that directory (see test_app_bridge_e2e.py).
FIXTURE_DIR = os.environ.get("HOMEMY_RECORD_FIXTURES")


def record(name: str, frame: dict) -> None:
    if not FIXTURE_DIR:
        return
    os.makedirs(FIXTURE_DIR, exist_ok=True)
    with open(os.path.join(FIXTURE_DIR, f"{name}.json"), "w", encoding="utf-8") as target:
        json.dump(frame, target, ensure_ascii=False, sort_keys=True, indent=1)
        target.write("\n")


# --------------------------------------------------------------------- client


class WebSocketClient:
    """Minimal RFC 6455 text client, enough to act like the app."""

    def __init__(self, port: int) -> None:
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        self.sock.sendall(
            (
                "GET / HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\n"
                "Sec-WebSocket-Version: 13\r\n\r\n"
            ).encode("ascii")
        )
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = self.sock.recv(1024)
            if not chunk:
                raise AssertionError("handshake closed")
            response += chunk
        head, _, rest = response.partition(b"\r\n\r\n")
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise AssertionError(f"unexpected handshake: {head!r}")
        self.buffer = rest
        self.inbox: list[dict] = []
        self.sock.settimeout(None)
        self.closed = False
        self.sending = threading.Lock()
        self.news = threading.Condition()
        self.reader = threading.Thread(target=self._read_forever, daemon=True)
        self.reader.start()

    def _read_forever(self) -> None:
        """Read all the time, like the app: rosbridge closes a client that leaves its pings unanswered."""

        try:
            while True:
                opcode, payload = self._receive_frame()
                if opcode == 0x9:
                    self._send_frame(0xA, payload)
                elif opcode == 0x1:
                    message = json.loads(payload.decode("utf-8"))
                    with self.news:
                        self.inbox.append(message)
                        del self.inbox[:-200]
                        self.news.notify_all()
                elif opcode == 0x8:
                    break
        except (OSError, AssertionError):
            pass
        with self.news:
            self.closed = True
            self.news.notify_all()

    def send(self, payload: dict) -> None:
        self._send_frame(0x1, json.dumps(payload, separators=(",", ":")).encode("utf-8"))

    def _send_frame(self, opcode: int, data: bytes) -> None:
        mask = os.urandom(4)
        header = bytearray([0x80 | opcode])
        if len(data) < 126:
            header.append(0x80 | len(data))
        elif len(data) < 65536:
            header.append(0x80 | 126)
            header += struct.pack("!H", len(data))
        else:
            header.append(0x80 | 127)
            header += struct.pack("!Q", len(data))
        masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(data))
        with self.sending:
            self.sock.sendall(bytes(header) + mask + masked)

    def _read_exact(self, size: int) -> bytes:
        while len(self.buffer) < size:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise AssertionError("socket closed")
            self.buffer += chunk
        data, self.buffer = self.buffer[:size], self.buffer[size:]
        return data

    def _receive_frame(self) -> tuple[int, bytes]:
        first, second = self._read_exact(2)
        length = second & 0x7F
        if length == 126:
            length = struct.unpack("!H", self._read_exact(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", self._read_exact(8))[0]
        return first & 0x0F, self._read_exact(length)

    def wait_for(self, predicate, timeout: float = 15.0) -> dict:
        """Return the first message (old or new) that matches the predicate."""

        deadline = time.monotonic() + timeout
        with self.news:
            while True:
                for index, message in enumerate(self.inbox):
                    if predicate(message):
                        return self.inbox.pop(index)
                left = deadline - time.monotonic()
                if left <= 0 or self.closed:
                    break
                self.news.wait(left)
        if self.closed:
            raise AssertionError("socket closed")
        raise AssertionError("expected message not received")

    def wait_status(self, topic: str, predicate=lambda s: True, timeout: float = 15.0,
                    record_as: str | None = None, record_if=lambda s: True) -> dict:
        def matches(message):
            if message.get("op") != "publish" or message.get("topic") != topic:
                return False
            return predicate(json.loads(message["msg"]["data"]))

        frame = self.wait_for(matches, timeout)
        status = json.loads(frame["msg"]["data"])
        if record_as and record_if(status):
            record(record_as, frame)
        return status

    def drain(self) -> None:
        with self.news:
            self.inbox.clear()

    def close(self) -> None:
        try:
            self.sock.shutdown(socket.SHUT_RDWR)            # wakes the reader
        except OSError:
            pass
        self.sock.close()


def publish_json(client: WebSocketClient, topic: str, payload: dict) -> None:
    """The app's StringPublishFrame: JSON text inside std_msgs/String."""

    client.send({"op": "publish", "topic": topic, "msg": {"data": json.dumps(payload)}})




TELLS = re.compile(
    r"(controller_server|planner_server|bt_navigator|motion_gate|localization_manager|door_path|mission\w*|collision\w*|global_costmap"
    r"|l2_driver|l2_filter|homemy_sim_l2|speed_governor|stop_latch)")
CHATTER = re.compile(
    r"Passing new path|checker was specified|lifecycle|[Pp]lugin|Creating|Configuring|Activating|Deactivating|Cleaning|Destroying|connected with bond")


def story(log_path: str, lines: int = 90) -> str:
    """What navigation, protection, and localization said, with times and without repetitions.

    A failed drive on a machine nobody can look at must tell by itself why the robot stopped.
    """

    told, open_ones = [], {}
    for line in open(log_path, errors="replace"):
        found = re.search(r"\[(\d+\.\d+)\] \[([^\]]+)\]: (.*)", line)
        if "process has died" in line or "Traceback" in line:
            told.append([line.strip()[:200], 1, 0.0])
            continue
        if not found or not TELLS.search(found.group(2)) or CHATTER.search(found.group(3)):
            continue
        at = float(found.group(1)) % 10000
        key = (found.group(2), re.sub(r"[\d.]+|obstacle_clear_wait|obstacle", "", found.group(3))[:60])
        before = open_ones.get(key)
        if before and abs(at - before[2]) < 10.0:       # also when two that take turns repeat themselves every second
            before[1:] = before[1] + 1, at
            continue
        open_ones[key] = [f"{at:8.1f} {found.group(2)}: {found.group(3)[:170]}", 1, at]
        told.append(open_ones[key])
    return "\n".join(text + (f"  ({times} times until {until:.1f})" if times > 1 else "") for text, times, until in told[-lines:])


@contextmanager
def _telling(log_path: str):
    try:
        yield
    except BaseException:
        print(f"--- {log_path}\n{story(log_path)}\n---", flush=True)
        raise


def _environment(domain: int) -> dict:
    """A domain of its own, and the settings of the robot (deployment/systemd/ros.env, homemy_l2/PROTECTION.md).

    LOCALHOST finds no more than 32 programs and silently switches the shared memory back on, in which programs can block each
    other. So the tests without the L2 ran in another way than the robot does (found by the PMU session, 2026-12-24).
    """

    # In os.environ, because the probe in this process needs the same settings.
    os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "SUBNET"
    os.environ["FASTDDS_BUILTIN_TRANSPORTS"] = "UDPv4?sockets_size=4MB"
    os.environ["FASTRTPS_DEFAULT_PROFILES_FILE"] = str(Path(__file__).resolve().parents[1] / "config" / "fastdds.xml")
    env = dict(os.environ, ROS_DOMAIN_ID=str(domain))
    env.pop("ROS_LOCALHOST_ONLY", None)
    return env


_DOMAINS = random.sample(range(1, 102), 101)


def udp_ports_taken() -> set[int]:
    return {int(line.split()[1].split(":")[1], 16) for line in open("/proc/net/udp").read().splitlines()[1:]}


def own_domain() -> int:
    """A ROS domain that nobody on this computer uses. The robot has 0.

    Drawn by lot for each, two that ran side by side now and then had the same one, and the app got the map of the other
    robot (build server, 2026-12-24).

    The programs of a domain find each other through one port, 7400 + 250 x domain. Up to domain 101 it is theirs. Above, Linux gives
    it to any program that asks for some port, and one simulated robot asks a hundred times. If it is gone, they never hear each other
    (measured 2026-12-26).
    """

    taken = udp_ports_taken()
    for _ in _DOMAINS:
        _DOMAINS.insert(0, _DOMAINS.pop())
        if 7400 + 250 * _DOMAINS[0] not in taken:
            return _DOMAINS[0]
    raise RuntimeError("no free ROS domain below 102")


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def free_udp_ports(count: int) -> list[int]:
    """Ports for simulated devices, below the first one that ROS ever takes.

    Each ROS program takes one from 7000 on, whatever its domain, and more from 7400 + 250 x domain and from 32768 on. One of them
    was the port of the simulated L2: still free when it was chosen, taken when its driver started. No cloud ever came, and the stop
    latch stayed closed (one of about 80 starts, found by the L2 session, 2026-12-24).
    """

    found = []
    for port in random.sample(range(2000, 7000), 5000):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
        found.append(port)
        if len(found) == count:
            return found
    raise RuntimeError("no free UDP port below 7000")


@contextmanager
def launched(launch_file: str, arguments: list[str], ready_timeout: float = 40.0,
             storage_root: str | None = None):
    """Start ``ros2 launch homemy_bringup <launch_file>`` in its own domain.

    Yields a dict with the bridge port, a probe node in the same domain, its
    context, and the log path. Stops the whole process group afterwards.
    """

    domain = own_domain()
    port = _free_port()
    storage = None if storage_root else tempfile.TemporaryDirectory(prefix="homemy-e2e-")
    storage_path = storage_root or storage.name
    env = _environment(domain)
    log = tempfile.NamedTemporaryFile(prefix="homemy-e2e-launch-", suffix=".log", delete=False)
    process = subprocess.Popen(
        ["ros2", "launch", "homemy_bringup", launch_file,
         f"bridge_port:={port}", f"storage_root:={storage_path}", *arguments],
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    deadline = time.monotonic() + ready_timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            break
        except OSError:
            time.sleep(0.5)
    else:
        process.kill()
    if process.poll() is not None:
        log.seek(0)
        raise AssertionError("launch ended early:\n" + open(log.name).read()[-4000:])

    context = rclpy.Context()
    rclpy.init(context=context, domain_id=domain)
    node = Node("homemy_e2e_probe", context=context)
    try:
        with _telling(log.name):
            yield {"port": port, "node": node, "context": context, "log": log.name, "storage": storage_path}
    finally:
        node.destroy_node()
        rclpy.shutdown(context=context)
        os.killpg(process.pid, signal.SIGINT)
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        if storage is not None:
            storage.cleanup()


@contextmanager
def launched_plain(launch_file: str, arguments: list[str]):
    """Start a launch file without the app bridge, in its own ROS domain.

    Yields a dict with a probe node, its context, and the log path.
    """

    domain = own_domain()
    env = _environment(domain)
    log = tempfile.NamedTemporaryFile(prefix="homemy-e2e-launch-", suffix=".log", delete=False)
    process = subprocess.Popen(
        ["ros2", "launch", "homemy_bringup", launch_file, *arguments],
        env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
    )
    time.sleep(1.0)
    if process.poll() is not None:
        raise AssertionError("launch ended early:\n" + open(log.name).read()[-4000:])
    context = rclpy.Context()
    rclpy.init(context=context, domain_id=domain)
    node = Node("homemy_e2e_probe", context=context)
    try:
        with _telling(log.name):
            yield {"node": node, "context": context, "log": log.name}
    finally:
        node.destroy_node()
        rclpy.shutdown(context=context)
        os.killpg(process.pid, signal.SIGINT)
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def crash(stack, program: str, how: int = signal.SIGKILL) -> None:
    """End a program of this launch in the middle of its work, like a fault in it: kill -9. With SIGSTOP it hangs instead."""

    domain, killed = f"ROS_DOMAIN_ID={stack['context'].get_domain_id()}".encode(), 0
    for folder in Path("/proc").iterdir():
        try:
            if (folder.name.isdigit() and domain in (folder / "environ").read_bytes().split(b"\0")
                    and any(Path(part).name == program and "/lib/" in part for part in (folder / "cmdline").read_text().split("\0"))):
                os.kill(int(folder.name), how)
                killed += 1
        except OSError:
            continue
    assert killed, f"{program} does not run"


def set_parameter(stack, node_name: str, name: str, value) -> None:
    """Set one parameter of a running node.

    Uses its own short-lived node and executor, so that a probe node spun by
    the test keeps its executor.
    """

    node = Node(f"homemy_e2e_param_{random.randint(0, 10**9)}", context=stack["context"])
    executor = SingleThreadedExecutor(context=stack["context"])
    executor.add_node(node)
    try:
        client = node.create_client(SetParameters, f"/{node_name}/set_parameters")
        assert client.wait_for_service(timeout_sec=10), f"{node_name} has no parameter service"
        parameter_value = ParameterValue()
        if isinstance(value, bool):
            parameter_value.type = ParameterType.PARAMETER_BOOL
            parameter_value.bool_value = value
        elif isinstance(value, int):
            parameter_value.type = ParameterType.PARAMETER_INTEGER
            parameter_value.integer_value = value
        elif isinstance(value, float):
            parameter_value.type = ParameterType.PARAMETER_DOUBLE
            parameter_value.double_value = value
        else:
            parameter_value.type = ParameterType.PARAMETER_STRING
            parameter_value.string_value = str(value)
        request = SetParameters.Request(parameters=[ParameterMsg(name=name, value=parameter_value)])
        future = client.call_async(request)
        executor.spin_until_future_complete(future, timeout_sec=10)
        result = future.result()
        assert result is not None and all(item.successful for item in result.results)
    finally:
        executor.remove_node(node)
        executor.shutdown()
        node.destroy_node()
