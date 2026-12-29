"""For the tests of the whole PMU chain, here and in homemy_boot_manager: a place of its own for every chain, the network
settings of the robot, and notes for the case that a program of the chain falls silent."""
import collections
import fcntl
import os
import random
import socket
import tempfile
import threading
import time
import warnings
from contextlib import contextmanager
from pathlib import Path

from diagnostic_msgs.msg import DiagnosticStatus
from std_msgs.msg import String


def robot_network(domain):
    """Settings for the programs of a chain, and for this one, from deployment/systemd/ros.env. UDP only: in the shared memory
    of Fast DDS programs can block each other, and ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST silently switches it back on."""
    place = Path(__file__).resolve().parents[3] / "deployment" / "systemd"
    settings = dict(line.split("=", 1) for line in (place / "ros.env").read_text().splitlines() if line and not line.startswith("#"))
    settings["FASTRTPS_DEFAULT_PROFILES_FILE"] = str(place / Path(settings["FASTRTPS_DEFAULT_PROFILES_FILE"]).name)
    os.environ.pop("ROS_AUTOMATIC_DISCOVERY_RANGE", None)
    os.environ.update(settings, ROS_DOMAIN_ID=str(domain))
    return dict(os.environ)


def own_place(patience_s=300.0):
    """(ROS domain, first of three UDP ports, lock) that no other test on this computer uses; the lock is an open file.
    Domains 220 to 232 lie outside the ports that Linux hands out, and the other tests end at 219. Drawn at random, two
    chains met once and one heard the other's lifecycle state (2026-12-24). With all 13 taken it waits for the next free one.
    The UDP ports lie below 7400: ROS hands out those from there on, Linux those from 32768 on. In between another program may take
    the port first, and the PMU never comes up; most likely that is what happened once on GitHub (2026-12-29)."""
    end = time.monotonic() + patience_s
    while time.monotonic() < end:
        for domain in random.sample(range(220, 233), 13):
            lock, base = open(Path(tempfile.gettempdir()) / f"homemy_ros_domain_{domain}", "w"), 6800 + 10 * (domain - 220)
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                for port in range(base, base + 3):
                    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                        s.bind(("127.0.0.1", port))
                return domain, base, lock
            except OSError:
                lock.close()
        time.sleep(0.5)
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


CALLS = {0: "read", 1: "write", 7: "poll", 44: "sendto", 45: "recvfrom", 46: "sendmsg", 47: "recvmsg", 74: "fsync", 202: "futex",
         230: "nanosleep", 232: "epoll_wait", 257: "openat", 270: "select", 271: "ppoll", 281: "epoll_pwait"}


def waits(pid):
    """What the threads of a program are waiting for, for example "4x S futex in /dev/shm/fastrtps_port62410"."""
    seen = collections.Counter()
    try:
        maps = [line.split(None, 5) for line in Path(f"/proc/{pid}/maps").read_text().splitlines()]
        for task in Path(f"/proc/{pid}/task").iterdir():
            state = (task / "stat").read_text().rsplit(")", 1)[1].split()[0]
            call = (task / "syscall").read_text().split()
            what = CALLS.get(int(call[0]), call[0]) if call[0].lstrip("-").isdigit() else call[0]
            if what == "futex":
                at = int(call[1], 16)
                where = next((m[5] for m in maps if len(m) > 5 and int(m[0].split("-")[0], 16) <= at < int(m[0].split("-")[1], 16)), "")
                what += f" in {where}" if where.startswith("/dev/shm") else ""
            seen[f"{state} {what}" + (f" ({(task / 'wchan').read_text()})" if state == "D" else "")] += 1
    except (OSError, ValueError, IndexError) as e:
        seen[f"? {type(e).__name__}"] += 1
    return ", ".join(f"{n}x {k}" for k, n in seen.most_common())


def computed(pid):
    """Computing time of a program so far, in seconds."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
    except OSError:
        return 0.0


@contextmanager
def silence_watch(node, programs):
    """Warns when lifecycle state or PMU status stay away for 0.4 s, and says for how long the programs {name: process} have been
    computing meanwhile and where they wait. Red runs on GitHub were explained wrongly twice before this showed the cause: a program
    that waited at full speed (2026-12-24, contracts/ros/pmu-linux.md)."""
    last, notes, end = {}, [], threading.Event()

    def heard(topic):
        now = time.monotonic()
        if now - last.get(topic, now) > 0.4:
            notes.append(f"{now:.2f} {topic} is back after {now - last[topic]:.2f} s")
        last[topic] = now
    node.create_subscription(String, "/homemy/lifecycle/state", lambda m: heard("lifecycle state"), 10)
    node.create_subscription(DiagnosticStatus, "/pmu/status", lambda m: heard("PMU status"), 10)

    def watch():
        told, spent, tick = {}, {}, time.monotonic()
        while not end.wait(0.05):
            now = time.monotonic()
            if now - tick > 0.3:
                notes.append(f"{now:.2f} this test itself stood still for {now - tick:.2f} s")
            tick = now
            for topic, at in list(last.items()):
                if spent.get(topic, (0, 0))[0] != at:
                    spent[topic] = (at, {n: computed(p.pid) for n, p in programs.items()})
                elif now - at > 0.4 and told.get(topic) != at:
                    told[topic] = at
                    notes.append(f"{now:.2f} no {topic} for 0.4 s; " + "; ".join(
                        f"{n} computed {computed(p.pid) - spent[topic][1][n]:.2f} s: {waits(p.pid)}" for n, p in programs.items()))
    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    try:
        yield
    finally:
        end.set()
        thread.join()
        if notes:
            warnings.warn("a program of the chain fell silent:\n" + "\n".join(notes[:12]))
