#!/usr/bin/env python3
"""ROS 2 node for the direction pad in the HomeMy app (contracts/hardware/manual-drive.md).

It turns what somebody presses in the app into the slow speed of the wireless
controller and hands that to the motion gate, never to the drive. The gate
lets it pass only while driving by hand is switched on and the controller
presses nothing itself. Like ``controller_link`` it also says whether the phone
is heard, at least every ``publish_period_s`` and at once when that changes. If
this program is gone, the gate stops the robot.
"""

from __future__ import annotations

import signal
import time
from typing import Optional

import rclpy
from geometry_msgs.msg import Twist
from rclpy.clock import Clock, ClockType
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from std_msgs.msg import Bool, String

from homemy_manual_drive.app_pad import AppPad, parse_press

LOOK_S = 0.02           # so often it looks whether the phone has fallen silent


def seconds() -> float:
    """Of a clock that nobody sets or trims: it is compared with the one of the phone."""

    return time.clock_gettime(time.CLOCK_MONOTONIC_RAW)


class AppPadNode(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("app_pad", **node_options)
        declare = self.declare_parameter
        declare("pressed_topic", "/homemy/app_pad/pressed_json")
        declare("command_topic", "/homemy/cmd_vel/app_pad")
        declare("link_topic", "/homemy/app_pad/link")
        declare("linear_mps", 0.12)
        declare("angular_rps", 0.40)
        declare("timeout_s", 0.25)
        declare("forget_s", 2.0)
        declare("publish_period_s", 0.05)

        def value(name):
            return self.get_parameter(name).value

        self.pad = AppPad(*(float(value(name)) for name in ("linear_mps", "angular_rps", "timeout_s", "forget_s")))
        self.period = float(value("publish_period_s"))
        self.said, self.said_at = None, -self.period            # nothing yet
        self.gap_since: Optional[float] = None
        self.refused: Optional[str] = None
        self.commands = self.create_publisher(Twist, str(value("command_topic")), 10)
        self.link = self.create_publisher(Bool, str(value("link_topic")), 10)
        self.create_subscription(String, str(value("pressed_topic")), self._on_pressed, 10)
        self.create_timer(LOOK_S, self._look, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def _on_pressed(self, message: String) -> None:
        now = seconds()
        try:
            press = parse_press(message.data)
        except ValueError as error:
            if str(error) != self.refused:          # once, not twenty times a second
                self.get_logger().warning(f"Refused from the app: {error}.")
            self.refused = str(error)
            return
        self.refused = None
        self.pad.heard(press, now)
        self._say(now)

    def _look(self) -> None:
        now = seconds()
        gap = self.pad.in_a_gap(now)
        if gap and self.gap_since is None:
            self.gap_since = self.pad.sent_at
            self.get_logger().warning("The phone is not heard any more while somebody presses: the robot stops.")
        elif not gap and self.gap_since is not None:
            lasted, self.gap_since = now - self.gap_since, None
            if lasted > self.pad.forget_s:
                self.get_logger().warning(f"Not heard for {lasted:.1f} s: before the robot moves again, the finger has to be lifted.")
            else:
                self.get_logger().info(f"After {lasted:.1f} s the phone is heard again.")
        self._say(now)

    def _say(self, now: float) -> None:
        """At once when it changes, above all when somebody lets go or the phone falls silent."""

        said = self.pad.command(now)
        if said == self.said and now - self.said_at < self.period:
            return
        self.said, self.said_at = said, now
        self.link.publish(Bool(data=said is not None))
        if said is not None:
            command = Twist()
            command.linear.x, command.angular.z = said
            self.commands.publish(command)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = AppPadNode()
        rclpy.spin(node, EventsExecutor())
    except KeyboardInterrupt:
        pass
    finally:
        signal.alarm(10)            # not gone by then? Linux ends it, so that it starts anew (docs/decisions/2026-12-27-cheaper-waiting.md)
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
