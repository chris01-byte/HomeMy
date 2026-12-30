"""Driver, obstacle filter and table edge for the L2.

sim:=true uses the synthetic L2 on this computer instead of the device.
sim:=home listens to this computer as well, but another program plays the L2: sim_l2 of homemy_simulation.
arms:=false runs the filter without arms, only while none is mounted.
filter:=false starts the driver alone.
The measured mount (homemy_l2 einmessen) is used if its file exists, otherwise the planned one. So are the local values of this
robot, with sections for the programs here, such as stop_latch: the file with which the whole robot was started
(robot_params_file), or without that ~/.config/homemy/robot_local.yaml.
protection:=true adds Nav2's collision monitor and the stop latch; they need odom and cmd_vel_smoothed.
With it also comes table_approach, which drives to a table when it is asked to (table_approach:=false: without).
go_back_to_turn_m, an argument of homemy_navigation, holds for the stop latch as well (steered_back). More than 0.30 only for trials.
"""

import os
import signal
from pathlib import Path

import yaml
from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, EmitEvent, ExecuteProcess, LogInfo, OpaqueFunction,
                            RegisterEventHandler, SetEnvironmentVariable)
from launch.event_handlers import OnProcessExit
from launch.events import matches_action
from launch.events.process import SignalProcess
from launch.substitutions import Command, EnvironmentVariable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


HEAL = {"output": "screen", "respawn": True, "respawn_delay": 1.0}        # a crashed program comes back by itself


def anew(manager, context):
    """The lifecycle manager starts again together with the monitor.

    On its own it notices after 4 s that the monitor is gone, tells it to stop, and waits for the answer without a limit.
    If the monitor was not back by then, on a busy computer, both stood still for good. Asked to end (SIGTERM) it did not hear
    that while it waited for the answer of a monitor that crashed while it was being set up (2026-12-26). It has nothing to lose.
    """
    return [] if context.is_shutdown else [EmitEvent(event=SignalProcess(signal_number=signal.SIGKILL,
                                                                         process_matcher=matches_action(manager)))]


def start(context):
    def is_true(name):
        return LaunchConfiguration(name).perform(context).lower() == "true"

    config = str(Path(get_package_share_directory("homemy_l2")) / "config" / "l2.yaml")
    actions, local = [], {}
    if os.environ.get("ROS_AUTOMATIC_DISCOVERY_RANGE") == "LOCALHOST":
        actions.append(LogInfo(msg="WARNING: ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST switches the shared memory of "
                                   "Fast DDS back on. After a crash the robot may not heal itself."))
    simulated = is_true("sim") or LaunchConfiguration("sim").perform(context) == "home"
    if is_true("sim"):
        synthetic = str(Path(get_package_prefix("homemy_l2")) / "lib" / "homemy_l2" / "homemy_l2")
        actions.append(ExecuteProcess(cmd=[synthetic, "kuenstlich"], output="screen"))
    if simulated:
        local = {"lidar_ip": "127.0.0.1", "host_ip": "127.0.0.1"}
        for name in ("lidar_port", "host_port"):
            if LaunchConfiguration("l2_" + name).perform(context):
                local[name] = int(LaunchConfiguration("l2_" + name).perform(context))
    named = LaunchConfiguration("l2_params_file").perform(context)
    of_robot = Path(named or context.launch_configurations.get("robot_params_file") or "~/.config/homemy/robot_local.yaml").expanduser()
    own = [str(of_robot)] if of_robot.is_file() and (named or not simulated) else []       # a simulated L2 is not on this robot
    if own:
        actions.append(LogInfo(msg=f"L2: local values of this robot from {of_robot}"))
    actions.append(Node(package="homemy_l2", executable="l2_driver", name="l2_driver", **HEAL,
                        parameters=[config, local, *own]))
    if is_true("filter"):
        robot = {"body_model": LaunchConfiguration("body_model"), "with_arms": is_true("arms")}
        if is_true("arms"):
            urdf = Path(get_package_share_directory("roboterarm_description")) / "urdf" / "roboterarm.urdf.xacro"
            robot["arm_description"] = ParameterValue(Command(["xacro ", str(urdf)]), value_type=str)
        else:
            robot["lift.topic"] = ""
        mount = Path(LaunchConfiguration("mount_file").perform(context)).expanduser()
        measured = [str(mount)] if mount.is_file() and not simulated else []
        actions.append(LogInfo(msg=f"L2 mount: {'measured, ' + str(mount) if measured else 'planned, not measured'}"))
        actions.append(Node(package="homemy_l2", executable="l2_filter", name="l2_filter", **HEAL,
                            parameters=[config, *measured, robot, *own]))
        actions.append(Node(package="homemy_l2", executable="table_edge", name="table_edge", **HEAL,
                            parameters=[config, *own]))
    if is_true("protection"):
        nav2 = str(Path(get_package_share_directory("homemy_l2")) / "config" / "nav2_l2.yaml")
        back = context.launch_configurations.get("go_back_to_turn_m")
        further = [{"steered_back": float(back)}] if back else []
        monitor = Node(package="nav2_collision_monitor", executable="collision_monitor", name="collision_monitor",
                       parameters=[nav2, *own], **HEAL)
        manager = Node(package="nav2_lifecycle_manager", executable="lifecycle_manager", name="l2_lifecycle_manager",
                       parameters=[{"autostart": True, "node_names": ["collision_monitor"]}], **HEAL)
        actions += [
            monitor, manager,
            RegisterEventHandler(OnProcessExit(target_action=monitor, on_exit=lambda _, context: anew(manager, context))),
            Node(package="homemy_l2", executable="speed_governor", name="speed_governor", **HEAL),
            Node(package="homemy_l2", executable="stop_latch", name="stop_latch", parameters=[nav2, *own, *further], **HEAL)]
        if is_true("table_approach"):
            edge = yaml.safe_load(Path(config).read_text())["table_edge"]["ros__parameters"]       # the same edges as table_edge
            actions.append(Node(package="homemy_l2", executable="table_approach", name="table_approach",
                                parameters=[edge, config, *own], **HEAL))
    return actions


def generate_launch_description():
    return LaunchDescription([
        # Shared memory of Fast DDS stays blocked for the others when a program is killed: no healing then.
        # The same value as in the arm's launch files.
        SetEnvironmentVariable("FASTDDS_BUILTIN_TRANSPORTS", EnvironmentVariable(
            "FASTDDS_BUILTIN_TRANSPORTS", default_value="UDPv4?sockets_size=4MB")),
        DeclareLaunchArgument("sim", default_value="false", description="true, false, or home"),
        DeclareLaunchArgument("l2_lidar_port", default_value="", description="only simulated: UDP port of the L2"),
        DeclareLaunchArgument("l2_host_port", default_value="", description="only simulated: UDP port of the driver"),
        DeclareLaunchArgument("arms", default_value="true"),
        DeclareLaunchArgument("filter", default_value="true"),
        DeclareLaunchArgument("mount_file", default_value="~/.config/homemy/l2_einbau.yaml"),
        DeclareLaunchArgument("l2_params_file", default_value="",
                              description="local values, as in homemy_bringup/config/robot_local.example.yaml; empty: those of the robot"),
        DeclareLaunchArgument("protection", default_value="false"),
        DeclareLaunchArgument("table_approach", default_value="true"),
        DeclareLaunchArgument("body_model", default_value=EnvironmentVariable("ROBOTERARM_KOERPER", default_value=""),
                              description="hardware/arm-body-model/homemy.yaml; empty: that of this clone"),
        OpaqueFunction(function=start),
    ])
