"""A program that has failed ends in any case, for only then does the launch file start it anew.

Whoever waits with the EventsExecutor lets Linux end it after 10 s if it is not gone by then. A recorder that waited with it had finished
its work and did not end for an hour (GitHub, 2026-12-27, docs/decisions/2026-12-27-cheaper-waiting.md).
"""

from __future__ import annotations

import ast
import os
import signal
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2]
HANGS = """
import ctypes, signal, rclpy
from homemy_state_estimation import yaw_rate_node

alarm = signal.alarm
signal.alarm = lambda seconds: alarm(1)                                  # so that this test need not wait the whole 10 s
def spin(*_): raise RuntimeError("a fault in a callback")
rclpy.spin = spin
rclpy.shutdown = lambda *_, **__: ctypes.PyDLL(None).sleep(60)           # a hang in which nothing written in Python moves any more
yaw_rate_node.main()
"""


def test_every_program_with_the_events_executor_has_ten_seconds_to_end():
    waiting, bounded = set(), set()
    for path in SRC.glob("homemy_*/homemy_*/**/*.py"):
        source, name = path.read_text(encoding="utf-8"), str(path.relative_to(SRC))
        if "EventsExecutor()" in source:
            waiting.add(name)
            ends = [node.finalbody for main in ast.parse(source).body if getattr(main, "name", "") == "main"
                    for node in ast.walk(main) if isinstance(node, ast.Try) and node.finalbody]
            if ends and all(ast.unparse(end[0]) == "signal.alarm(10)" for end in ends):
                bounded.add(name)
    assert len(waiting) >= 14 and waiting == bounded


def test_a_program_that_hangs_while_it_ends_is_ended():
    done = subprocess.run([sys.executable, "-c", HANGS], capture_output=True, text=True, timeout=40, env=dict(os.environ, ROS_DOMAIN_ID="96"))
    assert done.returncode == -signal.SIGALRM, done.stderr
