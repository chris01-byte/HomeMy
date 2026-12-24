"""For the tests of the whole PMU chain, here and in homemy_boot_manager: a place of its own for every chain, and a note when
the wall clock of the computer jumps."""
import fcntl
import random
import socket
import tempfile
import threading
import time
import warnings
from contextlib import contextmanager
from pathlib import Path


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


@contextmanager
def clock_watch():
    """Warns when the wall clock jumped meanwhile. ROS timers follow it unless they are told otherwise: set back by 0.8 s,
    they stood still for 0.8 s, and the PMU locked motion at once (2026-12-24)."""
    jumps, end = [], threading.Event()

    def watch():
        last = time.time() - time.monotonic()
        while not end.wait(0.05):
            now = time.time() - time.monotonic()
            if abs(now - last) > 0.05:
                jumps.append(f"{now - last:+.2f} s")
            last = now
    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    try:
        yield
    finally:
        end.set()
        thread.join()
        if jumps:
            warnings.warn(f"the wall clock of this computer jumped: {', '.join(jumps)}")
