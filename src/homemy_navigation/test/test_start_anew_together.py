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
def navigation():
    spec = importlib.util.spec_from_file_location("navigation_launch", Path(__file__).parents[1] / "launch" / "navigation.launch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


AT_THE_END = {"": "", "slow": "signal.signal(signal.SIGTERM, lambda *_: (time.sleep(1.0), sys.exit()))\n",
              "deaf": "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"}
# Each program notes its name, its number, and who of the earlier ones still runs.
STORY = """starts = open(sys.argv[1], 'a+')
starts.seek(0)
earlier = [line.split()[1] for line in starts]
runs = [pid for pid in earlier if os.path.exists(f'/proc/{pid}') and open(f'/proc/{pid}/cmdline').read()]
print(sys.argv[2], os.getpid(), *runs, file=starts, flush=True)
time.sleep(60)
"""


@pytest.mark.parametrize("odd, how", [("", ""), ("controller", "slow"), ("controller", "deaf"), ("manager", "deaf")])
def test_after_a_crash_all_of_them_are_new_before_the_manager_asks_for_them(navigation, tmp_path, odd, how):
    """The manager waits for each of them. When an old one was still there, or it did not listen itself, the robot stood still for good
    (2026-12-26)."""

    starts = tmp_path / "starts"

    def program(name):
        code = "import os, signal, sys, time\n" + AT_THE_END[how if name == odd else ""] + STORY
        return ExecuteProcess(cmd=[sys.executable, "-c", code, str(starts), name], respawn=True, respawn_delay=0.3)

    def started():
        lines = [line.split() for line in starts.read_text().splitlines()] if starts.exists() else []
        return {name: [line[1:] for line in lines if line[0] == name] for name in ("planner", "controller", "manager")}

    async def until(condition, within):
        end = time.monotonic() + within
        while not condition():
            assert time.monotonic() < end, started()
            await asyncio.sleep(0.05)

    async def story():
        nodes = [program("planner"), program("controller"), program("manager")]
        service = LaunchService()
        service.include_launch_description(LaunchDescription([*nodes, *navigation.start_anew_together(nodes)]))
        running = asyncio.create_task(service.run_async())
        try:
            await until(lambda: all(len(all_of_one) == 1 for all_of_one in started().values()), 10)
            first = {pid for all_of_one in started().values() for pid, *_ in all_of_one}
            os.kill(int(started()["planner"][0][0]), signal.SIGKILL)
            await until(lambda: all(len(all_of_one) >= 2 for all_of_one in started().values()), 10)
            assert first.isdisjoint(started()["manager"][1][1:]), "the new manager still finds an old program"
            await asyncio.sleep(1.5)                            # nobody is stopped any more
            now = started()
            assert [len(all_of_one) for all_of_one in now.values()] == [2, 2, 2]
            for all_of_one in now.values():
                os.kill(int(all_of_one[-1][0]), 0)              # and all of them run
        finally:
            await service.shutdown()
            await running

    asyncio.run(story())
