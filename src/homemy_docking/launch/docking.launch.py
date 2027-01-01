"""Docking at the charging station. On the robot started with the rest of its software; module_port belongs to its local values."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def start(context):
    own = Path(LaunchConfiguration("robot_params_file").perform(context)).expanduser()
    values = [str(Path(get_package_share_directory("homemy_docking")) / "config" / "docking.yaml"), *([str(own)] if own.is_file() else [])]
    return [Node(package="homemy_docking", executable="docking", name="docking", parameters=values, output="screen", respawn=True, respawn_delay=1.0)]


def generate_launch_description():
    return LaunchDescription([DeclareLaunchArgument("robot_params_file", default_value="~/.config/homemy/robot_local.yaml"),
                              OpaqueFunction(function=start)])
