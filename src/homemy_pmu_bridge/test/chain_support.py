"""For the tests of the whole PMU chain, here and in homemy_boot_manager: a place of its own for every chain, and what to do
when the computer pauses."""
import fcntl
import random
import socket
import tempfile
import time
import warnings
from pathlib import Path

from diagnostic_msgs.msg import DiagnosticStatus
from std_msgs.msg import String


def own_place():
    """(ROS domain, first of three UDP ports, lock) that no other test on this computer uses; the lock is an open file.
    Domains 220 to 232 lie outside the ports that Linux hands out, and the other tests end at 219. Drawn at random, two
    chains met once and one heard the other's lifecycle state (2026-12-24)."""
    for domain in random.sample(range(220, 233), 13):
        lock, base = open(Path(tempfile.gettempdir()) / f"homemy_ros_domain_{domain}", "w"), 48000 + 10 * (domain - 220)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            for port in range(base, base + 3):
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.bind(("127.0.0.1", port))
            return domain, base, lock
        except OSError:
            lock.close()
    raise RuntimeError("no free ROS domain")


def free_tcp_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Pulse:
    """Notices when a program of the chain pauses: a gap in its messages, or the PMU misses the heartbeat."""

    def __init__(self, node):
        self.last, self.gap, self.lost = {}, 0.0, False
        node.create_subscription(String, "/homemy/lifecycle/state", lambda m: self._beat("state"), 10)
        node.create_subscription(DiagnosticStatus, "/pmu/status", lambda m: self._beat("status"), 10)
        node.create_subscription(DiagnosticStatus, "/pmu/events", self._event, 50)

    def _beat(self, name):
        now = time.monotonic()
        self.gap, self.last[name] = max(self.gap, now - self.last.get(name, now)), now

    def _event(self, message):
        self.lost = self.lost or "HEARTBEAT_LOST" in message.name

    def missed(self):
        time.sleep(0.5)                                  # what explains the failure may still be on its way
        return self.lost or self.gap > 0.4


def steady(running_chain):
    """For a test of the whole chain: a new chain and another try, but only if a program paused while it failed.

    When a program of the chain is silent for half a second, the PMU locks motion at once. That is meant so, but then
    nothing holds that a test says about an orderly stop, and a busy computer pauses that long now and then: GitHub's did in
    one of three runs (2026-12-24). Without a pause a failure counts at once, and after the third try in any case."""
    def decorate(test):
        def run(tmp_path):
            for attempt in (1, 2, 3):
                place = tmp_path / str(attempt)
                place.mkdir()
                with running_chain(place) as chain:
                    pulse = Pulse(chain[0])
                    try:
                        return test(chain)
                    except AssertionError as error:
                        if attempt == 3 or not pulse.missed():
                            raise
                        warnings.warn(f"{test.__name__}: a program paused ({pulse.gap:.2f} s, heartbeat lost: {pulse.lost}), "
                                      f"try {attempt} does not count: {str(error)[:300]}")
        run.__name__, run.__doc__ = test.__name__, test.__doc__
        return run
    return decorate
