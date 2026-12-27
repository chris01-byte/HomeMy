"""What the launch file gives to the programs. Nothing is started. Needs ROS 2."""

from pathlib import Path

import pytest

try:
    from launch import LaunchContext
    from launch.launch_description_sources import get_launch_description_from_python_launch_file
    from launch_ros.actions import Node
    from launch_ros.utilities import evaluate_parameters
except ImportError:
    pytest.skip("ROS 2 is not available", allow_module_level=True)

L2 = Path(__file__).resolve().parents[1] / "launch" / "l2.launch.py"


def read_by(tmp_path, monkeypatch, **arguments):
    """{program: the last file or the dictionaries that it gets}"""
    monkeypatch.setenv("HOME", str(tmp_path))
    context = LaunchContext()
    context.launch_configurations.update(arms="false", protection="true", **arguments)
    *declared, start = get_launch_description_from_python_launch_file(str(L2)).entities
    for argument in declared:
        argument.execute(context)
    nodes = [entity for entity in start.execute(context) if isinstance(entity, Node)]
    return {node._Node__node_name: evaluate_parameters(context, node._Node__parameters) for node in nodes}


@pytest.fixture
def local(tmp_path):
    file = tmp_path / ".config" / "homemy" / "robot_local.yaml"
    file.parent.mkdir(parents=True)
    file.write_text("stop_latch:\n  ros__parameters:\n    self_release_after: 0.0\n")
    return file


WITH_VALUES = {"l2_driver", "l2_filter", "table_edge", "collision_monitor", "stop_latch", "table_approach"}


def test_the_local_file_of_the_robot_comes_last_so_that_it_counts(tmp_path, monkeypatch, local):
    """In the stages D3 and D4 only a person may release the latch. That could be set in the source only (rehearsed, 2026-12-26)."""
    read = read_by(tmp_path, monkeypatch)
    assert {name for name, files in read.items() if files and files[-1] == local} == WITH_VALUES
    other = tmp_path / "other.yaml"
    other.write_text(local.read_text())
    assert read_by(tmp_path, monkeypatch, robot_params_file=str(other))["stop_latch"][-1] == other      # with that the whole robot was started
    assert read_by(tmp_path, monkeypatch, l2_params_file=str(other))["stop_latch"][-1] == other


def test_a_simulated_sensor_does_not_take_the_values_of_the_real_robot(tmp_path, monkeypatch, local):
    assert all(local not in files for files in read_by(tmp_path, monkeypatch, sim="true").values())
    assert read_by(tmp_path, monkeypatch, sim="home", l2_params_file=str(local))["stop_latch"][-1] == local     # unless it is named
    local.unlink()
    assert all(local not in files for files in read_by(tmp_path, monkeypatch).values())
