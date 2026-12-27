"""Start the STL-27L: vendor driver and scan normalisation.

Sensor only. As delivered, the normalised scan goes to /scan_unconfirmed
and nothing on /scan (see config/stl27l.yaml), so no consumer uses it.
"""

import signal
import time

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, LogInfo, RegisterEventHandler
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessIO
from launch.events import matches_action
from launch.events.process import SignalProcess
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


DEAF = b"get ldlidar data is time out"           # what the vendor driver says ten times a second while it hears nothing
DEAF_FOR_S = 2.0


class StartAnew:
    """Ends the vendor driver when it has heard nothing for a while. Launch then starts it anew.

    It looks for its device only once, at its start. When the USB plug has been out for a moment, Linux gives the device back under a new
    number, but the driver goes on asking the old one, which is gone, takes a third of a processor for that, and never sends a scan again:
    the robot stood until somebody started its software anew (first-start rehearsal, 2026-12-26). Its source stays as it is.
    """

    def __init__(self, driver, clock=time.monotonic) -> None:
        self.driver, self.clock = driver, clock
        self.since = self.last = None

    def __call__(self, event):
        if DEAF not in event.text:
            return None
        now = self.clock()
        if self.last is None or now - self.last > 1.0:
            self.since = now
        self.last = now
        if now - self.since < DEAF_FOR_S:
            return None
        self.since = self.last = None
        return [LogInfo(msg="The LiDAR driver hears nothing. It starts anew."),
                EmitEvent(event=SignalProcess(signal_number=signal.SIGKILL, process_matcher=matches_action(self.driver)))]


def generate_launch_description():
    params = PathJoinSubstitution([FindPackageShare("homemy_lidar_bringup"), "config", "stl27l.yaml"])
    params_file = LaunchConfiguration("lidar_params_file")
    overlay = LaunchConfiguration("lidar_overlay_params_file")
    driver = Node(
        package="ldlidar_stl_ros2",
        executable="ldlidar_stl_ros2_node",
        name="homemy_stl27l",
        output="screen",
        parameters=[params_file, overlay, {"port_name": LaunchConfiguration("lidar_port")}],
        condition=IfCondition(LaunchConfiguration("start_lidar_driver")),
        # The driver ends itself if the device is missing at start;
        # start it again, so that a LiDAR plugged in late is found.
        respawn=True,
        respawn_delay=3.0,
    )
    start_anew = StartAnew(driver)
    return LaunchDescription(
        [
            DeclareLaunchArgument("lidar_params_file", default_value=params),
            DeclareLaunchArgument(
                "lidar_overlay_params_file",
                default_value=params,
                description="Optional second parameter file laid over the first one: the robot's local values.",
            ),
            DeclareLaunchArgument(
                "lidar_port",
                default_value="/dev/homemy_lidar",
                description="Serial device of the LiDAR; the stable udev alias, never /dev/ttyUSB0.",
            ),
            DeclareLaunchArgument(
                "start_lidar_driver",
                default_value="true",
                description="false starts only the normalisation, for replayed or simulated raw scans.",
            ),
            driver,
            RegisterEventHandler(OnProcessIO(target_action=driver, on_stdout=start_anew, on_stderr=start_anew)),
            Node(
                package="homemy_lidar_bringup",
                executable="scan_normalize",
                name="scan_normalize",
                output="screen",
                respawn=True,
                respawn_delay=1.0,
                parameters=[params_file, overlay],
            ),
        ]
    )
