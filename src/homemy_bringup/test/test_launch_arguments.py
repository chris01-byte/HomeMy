"""Launch arguments are global across included launch files.

Two included files that declare the same argument name share one value: the
first declaration wins, and the second file silently gets the wrong
parameters. This happened once with "params_file" (motion gate and Nav2
received the LiDAR mask's file). Every HomeMy launch file therefore uses
argument names that no other HomeMy launch file declares, except for the
shared names listed below that mean the same thing everywhere.
"""

import pathlib
import re
import xml.etree.ElementTree as ET
from collections import defaultdict

import pytest
import yaml
from launch import LaunchContext
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription, OpaqueFunction, SetEnvironmentVariable
from launch.launch_description_sources import get_launch_description_from_python_launch_file
from launch.utilities import normalize_to_list_of_substitutions, perform_substitutions
from launch_ros.actions import Node
from launch_ros.utilities import evaluate_parameters

SRC = pathlib.Path(__file__).resolve().parents[2]
SHARED = {
    "bridge_address", "bridge_port", "storage_root", "auto_end_timeout_s",
    "use_sim_time", "oak_tilt_deg", "world_file", "sim_id", "operator_route",
    # One decision for the whole composition: the drive driver and the IMU
    # launch must agree on who owns /odom.
    "use_imu_fusion",
    # The same for the L2: planner, protection, and simulation must agree.
    "use_l2", "l2_sim", "l2_arms", "l2_lidar_port", "l2_host_port",
    # And for the arms: the motion gate and the simulated ones.
    "arms_report",
}


def test_no_two_launch_files_declare_the_same_argument():
    declared = defaultdict(set)
    for path in SRC.glob("homemy_*/launch/*.launch.py"):
        for name in re.findall(r'DeclareLaunchArgument\(\s*"([^"]+)"', path.read_text()):
            declared[name].add(path.relative_to(SRC).as_posix())
    clashes = {name: sorted(files) for name, files in declared.items() if len(files) > 1 and name not in SHARED}
    assert clashes == {}


@pytest.mark.parametrize("named, used", [(None, "homemy_bringup/config/fastdds.xml"), ("/etc/homemy/fastdds.xml", "/etc/homemy/fastdds.xml")])
def test_a_robot_started_by_hand_finds_a_program_that_starts_anew_as_soon_as_one_started_by_its_services(monkeypatch, named, used):
    """It hears the others within 1 s instead of 3 s. Only the services of the robot had set that, not whoever types the command."""

    name = "FASTRTPS_DEFAULT_PROFILES_FILE"
    monkeypatch.setenv(name, named) if named else monkeypatch.delenv(name, raising=False)
    profile, context = get_launch_description_from_python_launch_file(str(SRC / "homemy_bringup" / "launch" / "robot.launch.py")), LaunchContext()
    setting, = (e for e in profile.entities if isinstance(e, SetEnvironmentVariable) and perform_substitutions(context, e.name) == name)
    setting.execute(context)
    assert context.environment[name].endswith(used)
    ours, theirs = (ET.canonicalize(from_file=str(p), strip_text=True) for p in
                    (SRC / "homemy_bringup" / "config" / "fastdds.xml", SRC.parent / "deployment" / "systemd" / "fastdds.xml"))
    assert ours == theirs


def pmu_topic_of_the_motion_gate(profile, context):
    [value] = [dict(e.launch_arguments)["pmu_status_topic"] for e in profile.entities
               if "pmu_status_topic" in dict(getattr(e, "launch_arguments", ()))]
    return perform_substitutions(context, normalize_to_list_of_substitutions(value))


def test_a_robot_with_a_pmu_starts_without_the_bridge_that_only_says_fixed_values():
    profile = get_launch_description_from_python_launch_file(str(SRC / "homemy_bringup" / "launch" / "robot.launch.py"))
    bridge, = (e for e in profile.entities if getattr(e, "node_executable", None) == "lifecycle_bridge")
    argument, = (e for e in profile.entities if getattr(e, "name", None) == "use_lifecycle_bridge")
    context = LaunchContext()
    argument.execute(context)
    assert bridge.condition.evaluate(context) is True           # as delivered: the prototype has no PMU
    assert pmu_topic_of_the_motion_gate(profile, context) == ""
    context.launch_configurations["use_lifecycle_bridge"] = "false"
    assert bridge.condition.evaluate(context) is False
    assert pmu_topic_of_the_motion_gate(profile, context) == "/pmu/status"      # nothing moves unless the PMU has enabled motion


def test_every_program_of_the_robot_comes_back_after_a_crash():
    """The owner's requirement of 2026-12-22 (docs/decisions/2026-12-22-self-healing.md). Only those of the L2 did, the small LiDAR
    and the watchdog of the controller. Without the driver the motors kept their last speed (2026-12-26). The L2 has its own test."""

    robot = SRC / "homemy_bringup" / "launch" / "robot.launch.py"
    text = robot.read_text()
    files = {robot, *(SRC / package / "launch" / name for package, name in
                      re.findall(r'(?:include|share)\(\s*"(homemy_\w+)",(?:\s*"launch",)?\s*"(\w+\.launch\.py)"', text))}
    assert {path.name for path in files} >= {"app_backend.launch.py", "navigation.launch.py", "motion_gate.launch.py", "mission.launch.py",
                                             "stl27l.launch.py", "scan_mask.launch.py", "imu.launch.py", "manual_drive.launch.py"}
    nodes = [entity for path in files if path.name != "l2.launch.py"
             for entity in get_launch_description_from_python_launch_file(str(path)).entities if isinstance(entity, Node)]
    assert len(nodes) >= 25
    assert [node.node_executable for node in nodes if not node._ExecuteLocal__respawn] == []


def programs_that_read(file, entities, context):
    """The names of the programs that get this parameter file, down through the included launch files."""

    names = set()
    for entity in entities:
        if isinstance(entity, DeclareLaunchArgument):
            entity.execute(context)
        elif isinstance(entity, Node):
            if file in evaluate_parameters(context, entity._Node__parameters):
                names.add(entity._Node__node_name)
        elif isinstance(entity, (GroupAction, OpaqueFunction)):                       # the L2 is in one of each
            inside = entity.get_sub_entities() if isinstance(entity, GroupAction) else entity.execute(context)
            names |= programs_that_read(file, inside or [], context)
        elif isinstance(entity, IncludeLaunchDescription):
            inside = LaunchContext()
            inside.launch_configurations.update(context.launch_configurations)
            for name, value in entity.launch_arguments:
                inside.launch_configurations[name] = perform_substitutions(context, normalize_to_list_of_substitutions(value))
            names |= programs_that_read(file, entity.launch_description_source.get_launch_description(inside).entities, inside)
    return names


def test_every_section_of_the_local_file_reaches_its_program(tmp_path):
    """The check of the controller proposes a limit for the local file, and the program with that limit never read it (first-start
    rehearsal, 2026-12-26)."""

    template = SRC / "homemy_bringup" / "config" / "robot_local.example.yaml"
    file = tmp_path / "robot_local.yaml"
    file.write_text(template.read_text())
    context = LaunchContext()
    context.launch_configurations.update(robot_params_file=str(file), use_l2="true", l2_arms="false")
    profile = get_launch_description_from_python_launch_file(str(SRC / "homemy_bringup" / "launch" / "robot.launch.py"))
    readers = programs_that_read(file, profile.entities, context)
    assert set(yaml.safe_load(template.read_text())) - {"homemy_robot_local"} <= readers, readers


@pytest.mark.parametrize("told, waits", [({}, False), ({"use_l2": "true"}, True), ({"use_l2": "true", "l2_arms": "false"}, False), ({"arms_report": "true"}, True)])
def test_the_motion_gate_knows_of_the_arms_whenever_the_l2_does(told, waits):
    context = LaunchContext()
    context.launch_configurations.update(told)
    profile = get_launch_description_from_python_launch_file(str(SRC / "homemy_bringup" / "launch" / "robot.launch.py"))
    for entity in profile.entities:
        if isinstance(entity, DeclareLaunchArgument):
            entity.execute(context)
    said = context.launch_configurations["arms_report"]
    gate = get_launch_description_from_python_launch_file(str(SRC / "homemy_motion_gate" / "launch" / "motion_gate.launch.py"))
    node = next(entity for entity in gate.entities if isinstance(entity, Node))
    context.launch_configurations.update(arms_report=said, pmu_status_topic="", motion_gate_params_file="/dev/null")
    topics = [value for block in evaluate_parameters(context, node._Node__parameters) if isinstance(block, dict)
              for name, value in block.items() if name == "arm_joint_topics"]
    assert [list(found) for found in topics] == [["/arm_rechts/joint_states", "/arm_links/joint_states"] if waits else [""]]
