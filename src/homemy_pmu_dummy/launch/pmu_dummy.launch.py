#!/usr/bin/env python3
"""The PMU side of a robot that has no PMU yet: the dummy, its service, pmu_bridge and the lifecycle manager.

    ros2 launch homemy_pmu_dummy pmu_dummy.launch.py

The rest of the robot runs beside it as with a real PMU (robot.launch.py use_lifecycle_bridge:=false). The dummy switches and
measures nothing: only the emergency-stop switch takes the power from the motors. How to use it: docs/runbooks/pmu-dummy.md.
"""

import os
import socket
import sys
from pathlib import Path

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

BACK = {"respawn": True, "respawn_delay": 0.5, "output": "screen"}          # as systemd does on a robot with a PMU
ONLY_SAY = "echo Der Rechner bleibt an. Mit poweroff:=true ginge er jetzt aus."


def programs(context):
    def value(name):
        return LaunchConfiguration(name).perform(context)

    repository = Path(get_package_share_directory("homemy_pmu_dummy"), "repository").read_text().strip()
    service = os.path.join(repository, "src", "homemy_pmu_service")
    if not os.path.isdir(service):
        raise RuntimeError(f"PMU-Dienst nicht gefunden: {service}. Wurde der Ordner verschoben, HomeMy dort neu bauen.")
    state = os.path.expanduser(value("state"))
    os.makedirs(state, mode=0o700, exist_ok=True)
    port = int(value("port"))
    for one in range(port, port + 3):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as free:
            try:
                free.bind(("127.0.0.1", one))
            except OSError:
                raise RuntimeError(f"Der PMU-Dummy läuft schon (Port {one} ist belegt). Beende ihn zuerst mit Strg+C in seinem Fenster.") from None
    talks = os.path.join(state, "pmu.sock")
    password = ["--password-file", value("password_file")] if value("password_file") else []
    return [
        ExecuteProcess(name="pmu_dummy", cmd=[os.path.join(get_package_prefix("homemy_pmu_dummy"), "lib", "homemy_pmu_dummy", "pmu_sim"),
                                              "--port", str(port), "--peer-port", str(port + 1), "--state", os.path.join(state, "pmu")], **BACK),
        ExecuteProcess(name="pmu_service", cwd=service,
                       cmd=[sys.executable, "-m", "homemy_pmu_service", "--dummy", "--sim-port", str(port), "--local-port", str(port + 1),
                            "--api-socket", talks, "--http", value("http"), *password], **BACK),
        Node(package="homemy_pmu_bridge", executable="pmu_bridge",
             parameters=[{"socket_path": talks, "take_over_shutdown": True}], **BACK),
        Node(package="homemy_boot_manager", executable="boot_manager",
             parameters=[{"poweroff_command": "systemctl poweroff" if value("poweroff").lower() == "true" else ONLY_SAY,
                          "fault_log_path": os.path.join(state, "faults.jsonl")}], **BACK),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("http", default_value="127.0.0.1:8080", description="Address and port of the PMU page."),
        DeclareLaunchArgument("poweroff", default_value="false",
                              description="true: the computer really goes off when the PMU or somebody on its page asks for it. The motors keep their power."),
        DeclareLaunchArgument("state", default_value="~/.local/state/homemy-pmu-dummy", description="Settings, log and faults."),
        DeclareLaunchArgument("password_file", default_value="", description="Password of the page; default ~/.config/homemy/pmu-service.pw."),
        DeclareLaunchArgument("port", default_value="5710",
                              description="First of three UDP ports of the dummy on this computer. Below 7400: ROS and Linux hand out those above."),
        OpaqueFunction(function=programs),
    ])
