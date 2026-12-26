import os
import socket
import sys
import threading
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# A ROS domain of its own, so that two test runs on one computer do not hear each other. Below 75, for other packages always use
# some from there on, and one of their tests heard another package's READY (GitHub, 2026-12-26). UDP as on the robot: the
# shared memory of Fast DDS stays blocked after a killed test run. LOCALHOST would silently switch it back on.
os.environ.pop("ROS_AUTOMATIC_DISCOVERY_RANGE", None)
os.environ.update(FASTDDS_BUILTIN_TRANSPORTS="UDPv4?sockets_size=4MB", ROS_DOMAIN_ID=str(10 + os.getpid() % 65))

import pytest  # noqa: E402

from homemy_l2.server import serve  # noqa: E402


def free_address():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()


@pytest.fixture
def on_network():
    """on_network(sensor) runs it in real time and gives (address of the L2, address of the host)."""

    @contextmanager
    def running(sensor):
        lidar, host = free_address(), free_address()
        done = threading.Event()
        thread = threading.Thread(target=serve, args=(sensor, lidar, host), kwargs={"stop": done.is_set})
        thread.start()
        try:
            yield lidar, host
        finally:
            done.set()
            thread.join()

    return running


# A small arm of two links: hangs down along -z, 0.3 m each, elbow turns forward like the real one.
ARM_URDF = """<robot name="test">
  <link name="base"><collision><geometry><cylinder radius="0.04" length="0.05"/></geometry></collision></link>
  <link name="upper"><collision><origin xyz="0 0 -0.15"/><geometry><box size="0.08 0.08 0.3"/></geometry></collision></link>
  <link name="lower"><collision><origin xyz="0 0 -0.15"/><geometry><cylinder radius="0.03" length="0.3"/></geometry></collision></link>
  <link name="tip"/>
  <joint name="shoulder" type="revolute"><parent link="base"/><child link="upper"/><axis xyz="0 -1 0"/></joint>
  <joint name="elbow" type="revolute"><origin xyz="0 0 -0.3"/><parent link="upper"/><child link="lower"/><axis xyz="0 -1 0"/></joint>
  <joint name="end" type="fixed"><origin xyz="0 0 -0.3"/><parent link="lower"/><child link="tip"/></joint>
</robot>"""
BODY_MODEL = Path(__file__).resolve().parents[3] / "hardware" / "arm-body-model" / "homemy.yaml"
