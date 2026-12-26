"""One of Nav2's programs crashes, and all of them start anew together. Here with programs that only sleep; needs ``launch``."""

import asyncio
import importlib.util
import os
import signal
import sys
import time
from pathlib import Path

import pytest
from launch import LaunchDescription, LaunchService
from launch.actions import ExecuteProcess


@pytest.fixture()
def navigation(monkeypatch):
    spec = importlib.util.spec_from_file_location("navigation_launch", Path(__file__).parents[1] / "launch" / "navigation.launch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "PATIENCE_S", 1.0)
    return module


@pytest.mark.parametrize("deaf", [False, True])
def test_after_a_crash_all_of_them_are_new_even_if_one_does_not_listen(navigation, tmp_path, deaf):
    """The manager waits for each of them. With one that hangs at its end the robot would have stood still for good."""

    starts = tmp_path / "starts"

    def program(name, listens=True):
        code = ("import os, signal, time\n" + ("" if listens else "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n")
                + f"open({str(starts)!r}, 'a').write('{name} %d\\n' % os.getpid())\ntime.sleep(60)\n")
        return ExecuteProcess(cmd=[sys.executable, "-c", code], respawn=True, respawn_delay=0.2)

    def started():
        pids = {}
        for line in starts.read_text().splitlines() if starts.exists() else []:
            name, pid = line.split()
            pids.setdefault(name, []).append(int(pid))
        return pids

    async def until(condition, within):
        end = time.monotonic() + within
        while not condition():
            assert time.monotonic() < end, started()
            await asyncio.sleep(0.05)

    async def story():
        nodes = [program("planner"), program("controller", listens=not deaf), program("manager")]
        service = LaunchService()
        service.include_launch_description(LaunchDescription([*nodes, *navigation.start_anew_together(nodes)]))
        running = asyncio.create_task(service.run_async())
        try:
            await until(lambda: len(started()) == 3, 10)
            os.kill(started()["planner"][0], signal.SIGKILL)
            rounds = 3 if deaf else 2                           # the second one still without the deaf one
            await until(lambda: len(started()["manager"]) == rounds and len(started()["planner"]) == rounds, 10)
            await until(lambda: len(started()["controller"]) == 2, 5)
            await asyncio.sleep(1.5)                            # longer than the patience: nobody is stopped any more
            now = started()
            assert [len(now[name]) for name in ("planner", "controller", "manager")] == [rounds, 2, rounds]
            for pids in now.values():
                os.kill(pids[-1], 0)                            # and all of them run
        finally:
            await service.shutdown()
            await running

    asyncio.run(story())
