"""ROS node: says whether the controller is still heard (controller_link.py).

Publishes ``/homemy/controller/link`` (std_msgs/Bool), at least every
``publish_period_s`` and at once when it changes. The motion gate lets nobody
drive by hand without a fresh "true" (contracts/hardware/manual-drive.md).

Needs read access to /dev/input/event* (group ``input``), like joy_node.
"""

from __future__ import annotations

import os
import select
import signal
import threading
import time
from typing import Optional

import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from std_msgs.msg import Bool

from homemy_manual_drive.controller_link import EventDecoder, LinkMonitor, MOTION_SENSORS, list_input_devices, motion_sensors, read_available

LOOK_S = 0.02           # so often it looks whether anything has changed


class ControllerLinkNode(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("controller_link", **node_options)
        declare = self.declare_parameter
        declare("link_topic", "/homemy/controller/link")
        declare("device_name_pattern", MOTION_SENSORS)
        declare("link_timeout_s", 0.15)
        declare("link_steady_s", 0.1)
        declare("publish_period_s", 0.05)
        declare("rescan_period_s", 1.0)
        declare("sys_class_input", "/sys/class/input")
        declare("dev_input", "/dev/input")

        def value(name):
            return self.get_parameter(name).value

        self.pattern = str(value("device_name_pattern"))
        self.sys_class_input, self.dev_input = str(value("sys_class_input")), str(value("dev_input"))
        self.rescan_period_s, self.publish_period_s = float(value("rescan_period_s")), float(value("publish_period_s"))
        self.monitor = LinkMonitor(float(value("link_timeout_s")), float(value("link_steady_s")))
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.told: Optional[bool] = None
        self.told_at = self.lost_at = 0.0
        self.trouble = ""

        self.publisher = self.create_publisher(Bool, str(value("link_topic")), 10)
        self.create_timer(LOOK_S, self._look, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.reader = threading.Thread(target=self._read_loop, daemon=True)
        self.reader.start()

    def _say_once(self, trouble: str) -> None:
        """Not again every second."""

        if trouble and trouble != self.trouble:
            self.get_logger().warning(trouble + " Nobody can drive by hand.")
        self.trouble = trouble

    def _sensors(self) -> list:
        return motion_sensors(list_input_devices(self.sys_class_input, self.dev_input), self.pattern)

    def _read_loop(self) -> None:
        while not self.stop_event.is_set():
            found = self._sensors()
            if len(found) == 1:
                self._follow(found[0].event_path)
            else:
                self._say_once("More than one controller is connected, and nobody can tell which one steers." if found else
                               "No controller with motion sensors is connected.")
            self.stop_event.wait(self.rescan_period_s)

    def _follow(self, path: str) -> None:
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        except OSError as error:
            self._say_once(f"Cannot read the motion sensors of the controller ({error}).")
            return
        self._say_once("")
        self.get_logger().info(f"Listens to the motion sensors of the controller on {path}.")
        decoder = EventDecoder()
        looked_at = time.monotonic()
        try:
            while not self.stop_event.is_set():
                if time.monotonic() - looked_at > self.rescan_period_s:
                    looked_at = time.monotonic()
                    if len(self._sensors()) > 1:    # joy_node takes the other one, should it start again
                        return
                if not select.select([fd], [], [], 0.05)[0]:
                    continue
                for data in read_available(fd):
                    with self.lock:
                        self.monitor.note_reports(decoder.feed(data), time.monotonic())
        except OSError as error:
            self.get_logger().info(f"The controller is gone ({error}).")
        finally:
            os.close(fd)
            with self.lock:
                self.monitor.device_lost()

    def _look(self) -> None:
        now = time.monotonic()
        with self.lock:
            up = self.monitor.link_up(now)
        if up == self.told and now - self.told_at < self.publish_period_s - LOOK_S / 2:
            return
        self.publisher.publish(Bool(data=up))
        if up and self.told is False and self.lost_at:
            self.get_logger().info(f"The controller is heard again after {now - self.lost_at:.1f} s.")
        elif up and not self.told:
            self.get_logger().info("The controller is heard.")
        elif self.told and not up:
            self.lost_at = now
            self.get_logger().warning("The controller is not heard any more: the robot stops.")
        self.told, self.told_at = up, now

    def destroy_node(self):
        self.stop_event.set()
        self.reader.join(timeout=1.0)
        return super().destroy_node()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = ControllerLinkNode()
    try:
        rclpy.spin(node, EventsExecutor())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        signal.alarm(10)            # not gone by then? Linux ends it, so that it starts anew (docs/decisions/2026-12-27-cheaper-waiting.md)


if __name__ == "__main__":
    main()
