#!/usr/bin/env python3
"""HomeMy drives through a virtual home in three dimensions. Simulation only.

The real robot profile (robot.launch.py) runs unchanged against simulated
devices, as in robot_sim.launch.py. New is the world behind the devices: a
home with walls and furniture at their real height, and a robot with weight,
casters and motors that follow their ramps (homemy_simulation/mujoco_world.py).

    ros2 launch homemy_bringup home_sim.launch.py
    ros2 launch homemy_bringup home_sim.launch.py operator_route:=true total_kg:=40.0
    ros2 launch homemy_bringup home_sim.launch.py use_l2:=true

Needs MuJoCo (homemy_simulation/README.md) and the vendor LiDAR driver, built
and sourced. tools/fahrsimulation/fahrt.py runs whole drives and records them.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

ARGUMENTS = {
    "sim_id": "0",
    "bridge_address": "127.0.0.1",
    "bridge_port": "9090",
    "storage_root": "~/.local/share/homemy-sim",
    "use_imu_fusion": "false",
    "commissioned": "true",
    "operator_drives": "false",
    "operator_route": "false",
    "operator_turbo": "false",
    "motor_ramps": "true",
    "total_kg": "0.0",
    "casters_mm": "",
    "use_l2": "false",
    "l2_lidar_port": "6101",
    "l2_host_port": "6201",
    "l2_arms": "false",
    "l2_edges": "0.5",
    "carries": "",
    "arm_programs": "",
    "arm_stand_in": "true",
    "arm_tempo": "5.0",
    "arm_outcomes": "['']",
}


def share(package, *parts):
    return os.path.join(get_package_share_directory(package), *parts)


def generate_launch_description():
    arguments = dict(ARGUMENTS, world_file=share("homemy_simulation", "worlds", "zuhause_1.json"),
                     simulated_params_file=share("homemy_simulation", "config", "sim_robot_local.yaml"))
    return LaunchDescription(
        [DeclareLaunchArgument(name, default_value=value) for name, value in arguments.items()]
        + [IncludeLaunchDescription(
            PythonLaunchDescriptionSource(share("homemy_bringup", "launch", "robot_sim.launch.py")),
            launch_arguments={name: LaunchConfiguration(name) for name in arguments}.items(),
        )]
    )
