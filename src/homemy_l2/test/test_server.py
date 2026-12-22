import socket
import threading
import time

from homemy_l2 import protocol as p
from homemy_l2.scene import Boxes, Pose
from homemy_l2.server import serve
from homemy_l2.sim import SimulatedL2


def test_streams_in_real_time_and_answers_commands():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as host, \
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        host.bind(("127.0.0.1", 0))
        host.settimeout(1.0)
        probe.bind(("127.0.0.1", 0))
        address = probe.getsockname()
        probe.close()
        done = threading.Event()
        thread = threading.Thread(target=serve, args=(SimulatedL2(Boxes(), Pose.mounted()), address,
                                                      host.getsockname()), kwargs={"stop": done.is_set})
        thread.start()
        try:
            kinds, asked, start = [], False, time.monotonic()
            while time.monotonic() - start < 1.0:
                datagram, sender = host.recvfrom(p.MAX_DATAGRAM)
                assert sender == address
                kinds += [kind for kind, _ in p.unpack(datagram)[0]]
                if not asked:
                    host.sendto(p.command(p.CMD_CONFIG_GET, 0), address)
                    asked = True
        finally:
            done.set()
            thread.join()
    assert kinds.count(p.POINTS) > 190
    assert kinds.count(p.IMU) > 220
    assert kinds.count(p.WORK_MODE_REPORT) == kinds.count(p.ACK) == 1
