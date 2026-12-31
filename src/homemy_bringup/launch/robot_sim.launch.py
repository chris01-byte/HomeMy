#!/usr/bin/env python3
"""The real robot profile against simulated devices. Simulation only.

robot.launch.py runs unchanged. Only the three devices and the person with
the controller are simulated: ESS23-RS motors, an STL-27L, and an HWT601,
each on its own pseudo-terminal, where the real drive driver, the unchanged
vendor LiDAR driver, and the real IMU reader find them.

    ros2 launch homemy_bringup robot_sim.launch.py
    ros2 launch homemy_bringup robot_sim.launch.py commissioned:=true

Without commissioned:=true the robot profile has its delivered, locked
configuration. With it, the simulated robot's local values are used
(homemy_simulation/config/sim_robot_local.yaml).

Needs the vendor LiDAR driver built and sourced.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def share(package, *parts):
    return os.path.join(get_package_share_directory(package), *parts)


def generate_launch_description():
    sim_id = LaunchConfiguration("sim_id")
    drive_port = ["/tmp/homemy_sim_drive_", sim_id]
    lidar_port = ["/tmp/homemy_sim_lidar_", sim_id]
    imu_port = ["/tmp/homemy_sim_imu_", sim_id]
    local = PythonExpression([
        "'", LaunchConfiguration("simulated_params_file"), "' if '",
        LaunchConfiguration("commissioned"), "'.lower() == 'true' else '",
        LaunchConfiguration("locked_params_file"), "'",
    ])
    return LaunchDescription(
        [
            DeclareLaunchArgument("sim_id", default_value="0"),
            DeclareLaunchArgument("bridge_address", default_value="127.0.0.1"),
            DeclareLaunchArgument("bridge_port", default_value="9090"),
            DeclareLaunchArgument("storage_root", default_value="~/.local/share/homemy-sim"),
            DeclareLaunchArgument("use_imu_fusion", default_value="false"),
            DeclareLaunchArgument(
                "commissioned",
                default_value="false",
                description="true: use the simulated robot's local values, which unlock drive and LiDAR.",
            ),
            DeclareLaunchArgument(
                "locked_params_file",
                default_value=share("homemy_bringup", "config", "robot_overlay_none.yaml"),
                description="The local file used while commissioned is false.",
            ),
            DeclareLaunchArgument(
                "world_file", default_value=share("homemy_simulation", "worlds", "testwohnung.json")
            ),
            DeclareLaunchArgument(
                "operator_drives",
                default_value="true",
                description="The simulated person holds the direction pad forward.",
            ),
            DeclareLaunchArgument(
                "operator_route",
                default_value="false",
                description="The simulated person drives the mapping route of the world file instead.",
            ),
            DeclareLaunchArgument("operator_turbo", default_value="true", description="On straights the person holds R1."),
            # Only for homes in three dimensions (world files of format 2), see home_sim.launch.py.
            DeclareLaunchArgument("motor_ramps", default_value="false", description="The motors follow their ramp registers."),
            DeclareLaunchArgument("motor_power", default_value="true", description="false: switched on with the emergency stop pressed."),
            DeclareLaunchArgument("total_kg", default_value="0.0", description="Weight of the robot; 0: as in the mass table."),
            DeclareLaunchArgument("casters_mm", default_value="", description="Diameter and trail of the casters, e.g. 30,8; empty: those of the robot."),
            DeclareLaunchArgument("carries", default_value="", description="What the hands hold: right:mug, left:can, both:bottle, box; "
                                  "empty: both arms hang. See homemy_simulation/carried.py."),
            DeclareLaunchArgument("arm_programs", default_value="", description="An arm that the stand-in of the arm repository moves "
                                  "(roboterarm_auftrag), and what it finds where it grips: left:mug. See homemy_simulation/arms.py."),
            DeclareLaunchArgument("arm_stand_in", default_value="true", description="false: another program moves that arm, such as the arm's own "
                                  "software in its own simulation (tools/fahrsimulation/arm_bruecke.py)."),
            DeclareLaunchArgument("arm_tempo", default_value="5.0", description="So much faster than the real arm that stand-in works."),
            DeclareLaunchArgument("arm_outcomes", default_value="['']", description="What becomes of its first orders, \"\" for success: "
                                  "\"['zugestellt', 'leer']\" (contracts/auftrag.md in the arm repository)."),
            DeclareLaunchArgument("use_l2", default_value="false", description="The Unitree L2 looks into the home and protects."),
            DeclareLaunchArgument("l2_arms", default_value="false", description="true: the L2 hides the arms and what they hold. "
                                  "Needs roboterarm_description (integration/arm)."),
            DeclareLaunchArgument("arms_report", default_value=PythonExpression(["'false' if '", LaunchConfiguration("carries"), "' == '' and '",
                                                                                 LaunchConfiguration("l2_arms"), "'.lower() != 'true' else 'true'"]),
                                  description="true: simulated arms report their joints, as when a hand carries something or the L2 knows them."),
            DeclareLaunchArgument("l2_lidar_port", default_value="6101", description="UDP port of the simulated L2"),
            DeclareLaunchArgument("l2_edges", default_value="0.5", description="How often a ray of the L2 beside an edge ends in the air; "
                                  "0.5 is as bad as it can be, nobody has measured it."),
            DeclareLaunchArgument("l2_host_port", default_value="6201", description="UDP port of its driver"),
            DeclareLaunchArgument(
                "simulated_params_file",
                default_value=share("homemy_simulation", "config", "sim_robot_local.yaml"),
                description="Local values used with commissioned:=true.",
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(share("homemy_bringup", "launch", "robot.launch.py")),
                launch_arguments={
                    "bridge_address": LaunchConfiguration("bridge_address"),
                    "bridge_port": LaunchConfiguration("bridge_port"),
                    "storage_root": LaunchConfiguration("storage_root"),
                    "use_imu_fusion": LaunchConfiguration("use_imu_fusion"),
                    "use_l2": LaunchConfiguration("use_l2"),
                    "l2_arms": LaunchConfiguration("l2_arms"),
                    "arms_report": LaunchConfiguration("arms_report"),
                    "l2_sim": "home",
                    "robot_params_file": local,
                    "drive_port": drive_port,
                    "lidar_port": lidar_port,
                    "imu_port": imu_port,
                    # The joystick driver is the one part replaced on the robot's side.
                    "start_joy_driver": "false",
                }.items(),
            ),
            Node(
                package="homemy_simulation",
                executable="sim_base",
                name="homemy_sim_base",
                output="screen",
                parameters=[
                    share("homemy_simulation", "config", "sim_lidar.yaml"),
                    share("homemy_simulation", "config", "sim_imu.yaml"),
                    {
                        "world_file": LaunchConfiguration("world_file"),
                        "geometry_file": share("homemy_description", "config", "geometry.yaml"),
                        "drive_interface": "modbus",
                        "modbus_port_link": drive_port,
                        "lidar_interface": "serial",
                        "lidar_port_link": lidar_port,
                        "imu_interface": "modbus",
                        "imu_port_link": imu_port,
                        "mass_file": share("homemy_simulation", "config", "mass_model.yaml"),
                        "motor_ramps": ParameterValue(LaunchConfiguration("motor_ramps"), value_type=bool),
                        "motor_power": ParameterValue(LaunchConfiguration("motor_power"), value_type=bool),
                        "total_kg": ParameterValue(LaunchConfiguration("total_kg"), value_type=float),
                        "casters_mm": ParameterValue(LaunchConfiguration("casters_mm"), value_type=str),
                        "carries": ParameterValue(LaunchConfiguration("carries"), value_type=str),
                        "arm_programs": ParameterValue(LaunchConfiguration("arm_programs"), value_type=str),
                    },
                ],
            ),
            Node(
                package="homemy_simulation",
                executable="sim_l2",
                name="homemy_sim_l2",
                output="screen",
                condition=IfCondition(LaunchConfiguration("use_l2")),
                parameters=[{
                    "world_file": LaunchConfiguration("world_file"),
                    "geometry_file": share("homemy_description", "config", "geometry.yaml"),
                    "mass_file": share("homemy_simulation", "config", "mass_model.yaml"),
                    "lidar_port": ParameterValue(LaunchConfiguration("l2_lidar_port"), value_type=int),
                    "host_port": ParameterValue(LaunchConfiguration("l2_host_port"), value_type=int),
                    "carries": ParameterValue(LaunchConfiguration("carries"), value_type=str),
                    "arm_programs": ParameterValue(LaunchConfiguration("arm_programs"), value_type=str),
                    "edges": ParameterValue(LaunchConfiguration("l2_edges"), value_type=float),
                }],
            ),
            Node(
                package="homemy_simulation",
                executable="sim_arms",
                name="homemy_sim_arms",
                output="screen",
                condition=IfCondition(LaunchConfiguration("arms_report")),
                parameters=[{
                    "geometry_file": share("homemy_description", "config", "geometry.yaml"),
                    "carries": ParameterValue(LaunchConfiguration("carries"), value_type=str),
                    "arm_programs": ParameterValue(LaunchConfiguration("arm_programs"), value_type=str),
                }],
            ),
            Node(
                package="roboterarm_auftrag",
                executable="attrappe",
                name="arm_attrappe",
                namespace=PythonExpression(["'arm_links' if '", LaunchConfiguration("arm_programs"), "'.startswith('left') else 'arm_rechts'"]),
                output="screen",
                condition=IfCondition(PythonExpression(["'", LaunchConfiguration("arm_programs"), "' != '' and '", LaunchConfiguration("arm_stand_in"),
                                                        "'.lower() == 'true'"])),
                parameters=[{
                    "tempo": ParameterValue(LaunchConfiguration("arm_tempo"), value_type=float),
                    "ausgaenge": ParameterValue(LaunchConfiguration("arm_outcomes")),
                }],
            ),
            # The simulated person holds the direction pad forward or drives the mapping route.
            Node(
                package="homemy_simulation",
                executable="sim_controller",
                name="homemy_sim_controller",
                output="screen",
                parameters=[{
                    "driving": ParameterValue(LaunchConfiguration("operator_drives"), value_type=bool),
                    "follow_route": ParameterValue(LaunchConfiguration("operator_route"), value_type=bool),
                    "world_file": LaunchConfiguration("world_file"),
                    "turbo_on_straights": ParameterValue(LaunchConfiguration("operator_turbo"), value_type=bool),
                }],
            ),
        ]
    )
