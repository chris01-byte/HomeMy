"""Driver and obstacle filter for the L2.

sim:=true uses the synthetic L2 on this computer instead of the device.
arms:=false runs the filter without arms, only while none is mounted.
filter:=false starts the driver alone.
"""

from pathlib import Path

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction
from launch.substitutions import Command, EnvironmentVariable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def start(context):
    def is_true(name):
        return LaunchConfiguration(name).perform(context).lower() == "true"

    config = str(Path(get_package_share_directory("homemy_l2")) / "config" / "l2.yaml")
    actions, local = [], {}
    if is_true("sim"):
        synthetic = str(Path(get_package_prefix("homemy_l2")) / "lib" / "homemy_l2" / "homemy_l2")
        actions.append(ExecuteProcess(cmd=[synthetic, "kuenstlich"], output="screen"))
        local = {"lidar_ip": "127.0.0.1", "host_ip": "127.0.0.1"}
    actions.append(Node(package="homemy_l2", executable="l2_driver", name="l2_driver", output="screen",
                        parameters=[config, local]))
    if is_true("filter"):
        robot = {"body_model": LaunchConfiguration("body_model"), "with_arms": is_true("arms")}
        if is_true("arms"):
            urdf = Path(get_package_share_directory("roboterarm_description")) / "urdf" / "roboterarm.urdf.xacro"
            robot["arm_description"] = ParameterValue(Command(["xacro ", str(urdf)]), value_type=str)
        else:
            robot["lift.topic"] = ""
        actions.append(Node(package="homemy_l2", executable="l2_filter", name="l2_filter", output="screen",
                            parameters=[config, robot]))
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("sim", default_value="false"),
        DeclareLaunchArgument("arms", default_value="true"),
        DeclareLaunchArgument("filter", default_value="true"),
        DeclareLaunchArgument("body_model", default_value=EnvironmentVariable("ROBOTERARM_KOERPER", default_value=""),
                              description="hardware/arm-body-model/homemy.yaml"),
        OpaqueFunction(function=start),
    ])
