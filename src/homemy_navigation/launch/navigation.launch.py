"""Localization and path planning for driving to rooms.

- map_server and AMCL are lifecycle nodes owned by the localization manager,
  which switches between mapping (slam_toolbox, see slam.launch.py) and
  navigation on the saved map;
- door_path measures doors with the LiDAR and puts the planner's path through
  their middle;
- planner, controller, velocity smoother, and bt_navigator run all the time
  under Nav2's lifecycle manager. Their commands leave through the smoother
  to the motion gate (/homemy/cmd_vel/nav), never to the drive.

use_l2:=true adds the layer of the Unitree L2 to both costmaps and sends the
commands to the protection of homemy_l2 (/cmd_vel_smoothed) instead; from there
they reach the motion gate.
"""

import signal

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, RegisterEventHandler
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit
from launch.events import matches_action
from launch.events.process import SignalProcess
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare

HEAL = {"output": "screen", "respawn": True, "respawn_delay": 1.0}        # a crashed program comes back by itself


def quiet(costmap):
    """While a costmap waits for its frame (config/nav2.yaml), it says so twice a second. Until the first map that is all day long, and
    nobody finds anything else on the screen."""
    return {"ros_arguments": ["--log-level", f"{costmap}.{costmap}:=warn"]}


def runs(node):
    """False before its start, and while it is gone and about to come back."""
    return node.process_details is not None and not node._subprocess_protocol.complete.done()


def start_anew_together(nodes):
    """If one of Nav2's programs crashes, the others and their lifecycle manager start anew with it.

    The manager notices after 4 s that one is gone, shuts the others down, and waits without a limit for the answer of the one that
    is not there (Nav2 1.3.14, see homemy_l2/launch/l2.launch.py). A manager that only starts anew gives up at once, because three of
    the four are active already.

    They are killed, not asked to end. Nothing is lost with them: the way is planned anew every second, and the costmaps fill themselves.
    Asked, each took its own time, and twice the robot stood still for good (whole software, 2026-12-26). Once the manager was waiting
    for the dead program and did not hear that it should end. Once bt_navigator needed 2 s to end, and the new manager, there after 1 s,
    asked the old one and waited for its answer.
    """
    leaving = set()             # killed from here; their exit is no crash

    def on_exit(gone):
        def end_the_others(_event, context):
            if context.is_shutdown or gone in leaving:
                leaving.discard(gone)
                return []
            others = [node for node in nodes if node is not gone and node not in leaving and runs(node)]
            leaving.update(others)
            return [EmitEvent(event=SignalProcess(signal_number=signal.SIGKILL, process_matcher=matches_action(node))) for node in others]
        return end_the_others

    return [RegisterEventHandler(OnProcessExit(target_action=node, on_exit=on_exit(node))) for node in nodes]


def generate_launch_description():
    share = FindPackageShare("homemy_navigation")
    params = LaunchConfiguration("nav2_params_file")
    storage_root = LaunchConfiguration("storage_root")
    use_l2 = LaunchConfiguration("use_l2")
    l2_layers = PathJoinSubstitution([share, "config", "nav2_with_l2.yaml"])
    smoothed = PythonExpression(["'/cmd_vel_smoothed' if '", use_l2, "'.lower() == 'true' else '/homemy/cmd_vel/nav'"])
    bt_xml = PathJoinSubstitution([share, "config", "navigate_to_pose_no_recovery.xml"])
    costmaps = ((UnlessCondition, [params]), (IfCondition, [params, l2_layers]))
    managed = ["controller_server", "planner_server", "velocity_smoother", "bt_navigator"]
    nav2 = [
        *(Node(package="nav2_planner", executable="planner_server", name="planner_server",
               parameters=files, condition=when(use_l2), **quiet("global_costmap"), **HEAL) for when, files in costmaps),
        *(Node(package="nav2_controller", executable="controller_server", name="controller_server",
               parameters=files, remappings=[("cmd_vel", "cmd_vel_nav_raw")], condition=when(use_l2), **quiet("local_costmap"), **HEAL)
          for when, files in costmaps),
        Node(package="nav2_velocity_smoother", executable="velocity_smoother", name="velocity_smoother", parameters=[params],
             remappings=[("cmd_vel", "cmd_vel_nav_raw"), ("cmd_vel_smoothed", smoothed)], **HEAL),
        Node(package="nav2_bt_navigator", executable="bt_navigator", name="bt_navigator",
             parameters=[params, {"default_nav_to_pose_bt_xml": bt_xml}], **HEAL),
        Node(package="nav2_lifecycle_manager", executable="lifecycle_manager", name="lifecycle_manager_navigation",
             parameters=[{"autostart": True, "node_names": managed, "bond_timeout": 4.0}], **HEAL),
    ]
    return LaunchDescription(
        [
            DeclareLaunchArgument("nav2_params_file", default_value=PathJoinSubstitution([share, "config", "nav2.yaml"])),
            DeclareLaunchArgument("storage_root", default_value="~/.local/share/homemy"),
            DeclareLaunchArgument("use_l2", default_value="false"),
            DeclareLaunchArgument("own_way_side_margin_m", default_value="0.03",
                                  description="so close may an arm come to furniture on a way that door_path has searched for the true outline; "
                                              "less than 0.03 only for trials in the simulation, until the owner decides otherwise"),
            DeclareLaunchArgument("go_back_to_turn_m", default_value="0.30",
                                  description="so far may the robot go back on the way it has just come, if only there it can turn round again; "
                                              "more than 0.30 only for trials in the simulation, until the owner decides otherwise"),
            Node(package="nav2_map_server", executable="map_server", name="map_server", parameters=[params], **HEAL),
            Node(package="nav2_amcl", executable="amcl", name="amcl", parameters=[params], **HEAL),
            *nav2,
            *start_anew_together(nav2),
            Node(package="homemy_navigation", executable="door_path", name="door_path",
                 parameters=[{name: ParameterValue(LaunchConfiguration(name), value_type=float) for name in ("own_way_side_margin_m", "go_back_to_turn_m")}],
                 **HEAL),
            Node(package="homemy_navigation", executable="localization_manager", name="localization_manager", **HEAL,
                 parameters=[{"maps_root": [storage_root, "/maps"],
                              "last_pose_file": [storage_root, "/localization/last_pose.json"]}]),
        ]
    )
