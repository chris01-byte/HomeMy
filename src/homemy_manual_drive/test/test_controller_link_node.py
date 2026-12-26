"""The radio-link watchdog as a ROS node. A FIFO stands in for /dev/input/eventN: reports in it keep the link up."""

import contextlib
import os
import shutil
import time

import pytest
import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.parameter import Parameter
from std_msgs.msg import Bool

from homemy_manual_drive.controller_link import EV_SYN, SYN_REPORT, encode_event
from homemy_manual_drive.controller_link_node import ControllerLinkNode

REPORT = encode_event(0x04, 0x05, 1) + encode_event(EV_SYN, SYN_REPORT, 0)


class Bench:
    def __init__(self, root):
        self.root = root
        self.context = rclpy.Context()
        rclpy.init(context=self.context, domain_id=int(os.environ.get("ROS_DOMAIN_ID", "77")) % 10 * 10 + 5)
        (root / "sys").mkdir()
        (root / "dev").mkdir()
        settings = dict(sys_class_input=str(root / "sys"), dev_input=str(root / "dev"), rescan_period_s=0.1, link_topic="/test/link")
        self.node = ControllerLinkNode(context=self.context, parameter_overrides=[Parameter(k, value=v) for k, v in settings.items()])
        self.listener = rclpy.create_node("link_listener", context=self.context)
        self.heard = []
        self.listener.create_subscription(Bool, "/test/link", lambda m: self.heard.append((time.monotonic(), m.data)), 50)
        self.executor = SingleThreadedExecutor(context=self.context)
        self.executor.add_node(self.node)
        self.executor.add_node(self.listener)
        self.writers = {}

    def appears(self, name):
        (self.root / "sys" / name / "device").mkdir(parents=True)
        os.mkfifo(self.root / "dev" / name)
        (self.root / "sys" / name / "device" / "name").write_text("Wireless Controller Motion Sensors\n")

    def connect(self, name):
        self.appears(name)
        end = time.monotonic() + 5.0
        while name not in self.writers:                                 # the kernel writes, whether anybody reads or not
            assert time.monotonic() < end, "nobody listens"
            try:
                self.writers[name] = os.open(self.root / "dev" / name, os.O_WRONLY | os.O_NONBLOCK)
            except OSError:
                self.spin(0.02)

    def spin(self, seconds, reporting=()):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            for name in reporting:
                with contextlib.suppress(BrokenPipeError):              # nobody listens just now
                    os.write(self.writers[name], REPORT)
            self.executor.spin_once(timeout_sec=0.004)

    def close(self):
        for writer in self.writers.values():
            os.close(writer)
        self.executor.shutdown()
        self.node.destroy_node()
        self.listener.destroy_node()
        rclpy.shutdown(context=self.context)


@pytest.fixture
def bench(tmp_path):
    made = Bench(tmp_path)
    yield made
    made.close()


def test_the_link_follows_the_controller(bench):
    bench.spin(0.3)
    assert bench.heard and not any(up for _, up in bench.heard)         # it says so, and is not merely silent

    bench.connect("event7")
    bench.spin(0.6, reporting=["event7"])
    assert bench.heard[-1][1] is True

    silent = time.monotonic()                                           # out of range: the device stays, the reports do not
    bench.spin(0.5)
    lost = next(at for at, up in bench.heard if at > silent and not up)
    assert 0.12 < lost - silent < 0.25 and bench.heard[-1][1] is False
    gaps = [b - a for (a, _), (b, _) in zip(bench.heard[5:], bench.heard[6:])]
    assert max(gaps) < 0.2                                              # the motion gate waits no longer for the next word

    bench.spin(0.4, reporting=["event7"])
    assert bench.heard[-1][1] is True                                   # back in range, it heals by itself

    os.close(bench.writers.pop("event7"))                               # switched off, and Linux has removed it
    bench.spin(0.3)
    assert bench.heard[-1][1] is False


def test_with_two_controllers_nobody_can_tell_which_one_steers(bench):
    bench.connect("event7")
    bench.spin(0.4, reporting=["event7"])
    assert bench.heard[-1][1] is True

    bench.appears("event8")                                             # the first one goes on reporting
    bench.spin(0.5, reporting=["event7"])
    seen = time.monotonic()
    bench.spin(0.5, reporting=["event7"])
    assert not any(up for at, up in bench.heard if at > seen) and "More than one" in bench.node.trouble

    shutil.rmtree(bench.root / "sys" / "event8")                        # switched off again
    bench.spin(0.6, reporting=["event7"])
    assert bench.heard[-1][1] is True and bench.node.trouble == ""
