"""Driving by hand on the real robot: joystick driver, teleop, radio-link watchdog, and the direction pad in the app.

Their output goes to the motion gate (/homemy/cmd_vel/teleop and .../app_pad),
never to the drive. Without mapping mode, a controller or a phone that is
heard, and the other gate conditions, nothing moves. In simulation the
joystick driver and the watchdog are replaced (see homemy_simulation).
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    params = PathJoinSubstitution([FindPackageShare("homemy_manual_drive"), "config", "manual_drive.yaml"])
    files = [LaunchConfiguration("manual_drive_params_file"), LaunchConfiguration("manual_drive_overlay_params_file")]
    return LaunchDescription(
        [
            DeclareLaunchArgument("manual_drive_params_file", default_value=params),
            DeclareLaunchArgument(
                "manual_drive_overlay_params_file",
                default_value=params,
                description="Optional second parameter file laid over the first one: the robot's local values.",
            ),
            DeclareLaunchArgument(
                "start_joy_driver",
                default_value="true",
                description="false leaves out the joystick driver and the watchdog; the simulation replaces them.",
            ),
            Node(
                package="joy",
                executable="joy_node",
                name="joy_node",
                respawn=True,
                respawn_delay=1.0,
                parameters=files,
                condition=IfCondition(LaunchConfiguration("start_joy_driver")),
            ),
            Node(
                package="teleop_twist_joy",
                executable="teleop_node",
                name="teleop_twist_joy_node",
                respawn=True,
                respawn_delay=1.0,
                parameters=files,
                remappings=[("/cmd_vel", "/homemy/cmd_vel/teleop"), ("cmd_vel", "/homemy/cmd_vel/teleop")],
            ),
            Node(
                package="homemy_manual_drive",
                executable="app_pad",
                name="app_pad",
                output="screen",
                respawn=True,
                respawn_delay=1.0,
                parameters=files,
            ),
            Node(
                package="homemy_manual_drive",
                executable="controller_link",
                name="controller_link",
                output="screen",
                respawn=True,           # without it nobody drives by hand; back again, it has to hear the controller first
                respawn_delay=1.0,
                parameters=files,
                condition=IfCondition(LaunchConfiguration("start_joy_driver")),
            ),
        ]
    )
