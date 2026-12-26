"""Start the motion gate with the robot outline from homemy_description."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    params = PathJoinSubstitution([FindPackageShare("homemy_motion_gate"), "config", "motion_gate.yaml"])
    geometry = PathJoinSubstitution([FindPackageShare("homemy_description"), "config", "geometry.yaml"])
    return LaunchDescription(
        [
            DeclareLaunchArgument("motion_gate_params_file", default_value=params),
            DeclareLaunchArgument("pmu_status_topic", default_value="", description="/pmu/status on a robot with a PMU"),
            Node(
                package="homemy_motion_gate",
                executable="motion_gate",
                name="motion_gate",
                respawn=True,
                respawn_delay=1.0,
                parameters=[
                    LaunchConfiguration("motion_gate_params_file"),
                    {"geometry_file": geometry,
                     "pmu_status_topic": ParameterValue(LaunchConfiguration("pmu_status_topic"), value_type=str)},
                ],
                output="screen",
            ),
        ]
    )
