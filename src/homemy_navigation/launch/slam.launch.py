"""slam_toolbox for the manual mapping run.

slam_toolbox is a lifecycle node under Jazzy. Only its process is started here.
The localization manager alone configures, activates, and deactivates it, as
map_server and AMCL (homemy_navigation/localization_manager_node.py).

This file used to activate it as well. On a busy computer that came after the
manager had found it inactive and gone on to drive on the saved map. Then both
ran: slam_toolbox sent a map of its own that began where the robot stood, and
the robot looked for itself in that one, without end (build server, 2026-12-24).
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import LifecycleNode
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    params = PathJoinSubstitution([FindPackageShare("homemy_navigation"), "config", "slam_toolbox.yaml"])
    return LaunchDescription(
        [
            DeclareLaunchArgument("slam_params_file", default_value=params),
            LifecycleNode(
                package="slam_toolbox",
                executable="async_slam_toolbox_node",
                name="slam_toolbox",
                respawn=True,
                respawn_delay=1.0,
                namespace="",
                output="screen",
                parameters=[LaunchConfiguration("slam_params_file"), {"use_lifecycle_manager": False}],
            ),
        ]
    )
