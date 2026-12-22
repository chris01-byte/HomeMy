"""Driver for the L2. sim:=true uses the synthetic L2 on this computer instead of the device."""

from pathlib import Path

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    config = str(Path(get_package_share_directory("homemy_l2")) / "config" / "l2.yaml")
    synthetic = str(Path(get_package_prefix("homemy_l2")) / "lib" / "homemy_l2" / "homemy_l2")
    sim = LaunchConfiguration("sim")
    driver = dict(package="homemy_l2", executable="l2_driver", name="l2_driver", output="screen")
    local = {"lidar_ip": "127.0.0.1", "host_ip": "127.0.0.1"}
    return LaunchDescription([
        DeclareLaunchArgument("sim", default_value="false"),
        ExecuteProcess(cmd=[synthetic, "kuenstlich"], output="screen", condition=IfCondition(sim)),
        Node(**driver, parameters=[config, local], condition=IfCondition(sim)),
        Node(**driver, parameters=[config], condition=UnlessCondition(sim)),
    ])
