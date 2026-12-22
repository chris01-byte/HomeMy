import os
import socket
import sys
import threading
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.update(ROS_AUTOMATIC_DISCOVERY_RANGE="LOCALHOST", ROS_DOMAIN_ID="87")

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
