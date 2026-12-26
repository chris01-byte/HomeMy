"""The start file of the STL-27L: a vendor driver that hears nothing is ended, so that launch starts it anew."""

import importlib.util
import pathlib
import signal
from types import SimpleNamespace

from launch.actions import EmitEvent, LogInfo

PACKAGE = pathlib.Path(__file__).resolve().parents[1]


def launch_file():
    spec = importlib.util.spec_from_file_location("stl27l_launch", PACKAGE / "launch" / "stl27l.launch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def said(text):
    return SimpleNamespace(text=text)


def test_a_driver_that_hears_nothing_is_ended_once():
    now = [100.0]
    start_anew = launch_file().StartAnew(driver="the driver", clock=lambda: now[0])
    deaf = said(b"[ERROR] [homemy_stl27l]: get ldlidar data is time out, please check your lidar device.\n")
    ended_at = []
    for _ in range(30):                                     # ten lines a second, as it writes them
        if (actions := start_anew(deaf)) is not None:
            ended_at.append(now[0])
            assert [type(action) for action in actions] == [LogInfo, EmitEvent]
            assert actions[1].event.signal == signal.SIGKILL
        now[0] += 0.1
    assert len(ended_at) == 1 and 101.9 < ended_at[0] < 102.3


def test_a_short_pause_and_other_words_end_nothing():
    now = [100.0]
    start_anew = launch_file().StartAnew(driver="the driver", clock=lambda: now[0])
    deaf = said(b"get ldlidar data is time out")
    for _ in range(40):
        for _ in range(10):                                 # it misses a second of data every five seconds
            assert start_anew(deaf) is None
            now[0] += 0.1
        assert start_anew(said(b"ldlidar communication is normal.")) is None
        now[0] += 4.0


def test_the_vendor_driver_still_says_what_the_start_file_listens_for():
    """If the pinned driver is built here, its words are looked up in the program itself."""

    from ament_index_python.packages import PackageNotFoundError, get_package_prefix
    try:
        program = pathlib.Path(get_package_prefix("ldlidar_stl_ros2")) / "lib" / "ldlidar_stl_ros2" / "ldlidar_stl_ros2_node"
    except PackageNotFoundError:
        return
    assert launch_file().DEAF in program.read_bytes()
