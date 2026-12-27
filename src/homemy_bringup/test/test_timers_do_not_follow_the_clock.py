"""No timer of the robot software follows the clock of the computer.

A computer sets its clock when it finds a network, and it may set it back. Timers of rclpy follow that clock unless they are
told otherwise, and then nobody calls them until the clock has caught up. With the clock 5 s back the drive driver did not stop
the wheels: 1.03 m without any command instead of 0.07 m (simulation, 2026-12-24).
"""

from __future__ import annotations

import ast
import time
from pathlib import Path

import pytest
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.executors import SingleThreadedExecutor
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter

SRC = Path(__file__).resolve().parents[2]
LEFT_OUT = {"homemy_simulation"}        # the simulated world never runs on the robot
PROGRAMS = sorted(p for p in SRC.glob("homemy_*/homemy_*/**/*.py") if p.relative_to(SRC).parts[0] not in LEFT_OUT)


def timers(source: str):
    """(line, does it name its clock) of every create_timer in this source."""

    return [(node.lineno, any(k.arg == "clock" for k in node.keywords)) for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "create_timer"]


def test_every_timer_names_a_clock_of_its_own():
    found = {f"{p.relative_to(SRC)}:{line}": named for p in PROGRAMS for line, named in timers(p.read_text(encoding="utf-8"))}
    assert len(found) >= 12, "the programs were not found"
    assert not [where for where, named in found.items() if not named]


@pytest.mark.parametrize("kind_of_executor", [SingleThreadedExecutor, EventsExecutor])
@pytest.mark.parametrize("clock, calls", [(None, 0), (Clock(clock_type=ClockType.STEADY_TIME), 5)])
def test_only_a_steady_timer_goes_on_while_the_clock_stands(clock, calls, kind_of_executor):
    """The reason for the rule: with simulated time and nobody who sends it, the clock stands as it does after a step back."""

    context = rclpy.Context()
    rclpy.init(context=context)
    node = Node("steady_or_not", context=context, parameter_overrides=[Parameter("use_sim_time", value=True)])
    executor, called = kind_of_executor(context=context), []
    executor.add_node(node)
    try:
        node.create_timer(0.05, lambda: called.append(1), clock=clock)
        end = time.monotonic() + 1.0
        while time.monotonic() < end and len(called) < 5:
            executor.spin_once(timeout_sec=0.05)
        assert len(called) >= calls if calls else not called
    finally:
        executor.shutdown()
        node.destroy_node()
        rclpy.shutdown(context=context)
