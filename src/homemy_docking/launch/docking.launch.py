"""Docking at the charging station.

Values of this robot, such as module_port, come from a file with a section "docking": docking_params_file, or without that the file with which
the whole robot was started (robot_params_file), or else ~/.config/homemy/robot_local.yaml.
"""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def start(context):
    named = LaunchConfiguration("docking_params_file").perform(context)
    own = Path(named or context.launch_configurations.get("robot_params_file") or "~/.config/homemy/robot_local.yaml").expanduser()
    values = [str(Path(get_package_share_directory("homemy_docking")) / "config" / "docking.yaml"), *([str(own)] if own.is_file() else [])]
    return [LogInfo(msg=f"docking: {'local values of this robot from ' + str(own) if own.is_file() else 'no local values: without module_port it can never be docked'}"),
            Node(package="homemy_docking", executable="docking", name="docking", parameters=values, output="screen", respawn=True, respawn_delay=1.0)]


def generate_launch_description():
    return LaunchDescription([DeclareLaunchArgument("docking_params_file", default_value=""), OpaqueFunction(function=start)])
