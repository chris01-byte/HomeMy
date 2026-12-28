"""The program behind the direction pad in the app, as a ROS node."""

import json
import os
import time

import pytest
import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import SingleThreadedExecutor
from std_msgs.msg import Bool, String

from homemy_manual_drive.app_pad_node import AppPadNode


class Bench:
    def __init__(self):
        self.context = rclpy.Context()
        rclpy.init(context=self.context, domain_id=int(os.environ.get("ROS_DOMAIN_ID", "77")) % 10 * 10 + 4)
        self.node = AppPadNode(context=self.context)
        self.app = rclpy.create_node("app_stand_in", context=self.context)
        self.told = []                                          # (when, m/s, rad/s)
        self.app.create_subscription(
            Twist, "/homemy/cmd_vel/app_pad", lambda m: self.told.append((time.monotonic(), m.linear.x, m.angular.z)), 50)
        self.link = []                                          # (when, is the phone heard)
        self.app.create_subscription(Bool, "/homemy/app_pad/link", lambda m: self.link.append((time.monotonic(), m.data)), 50)
        self.pressed = self.app.create_publisher(String, "/homemy/app_pad/pressed_json", 10)
        self.executor = SingleThreadedExecutor(context=self.context)
        self.executor.add_node(self.node)
        self.executor.add_node(self.app)
        end = time.monotonic() + 5.0
        while not (self.pressed.get_subscription_count() and self.node.commands.get_subscription_count()):
            assert time.monotonic() < end, "the two never found each other"
            self.executor.spin_once(timeout_sec=0.05)

    def send(self, drive=0, turn=0, **more):
        self.pressed.publish(String(data=json.dumps({"session": "test", "at": time.monotonic(), "drive": drive, "turn": turn, **more})))

    def spin(self, seconds, **press):
        """The app, for so long: with ``press`` it says every 0.05 s what lies under the finger, without it says nothing."""

        end, following = time.monotonic() + seconds, 0.0
        while time.monotonic() < end:
            if press and time.monotonic() >= following:
                self.send(**press)
                following = time.monotonic() + 0.05
            self.executor.spin_once(timeout_sec=0.005)
        return self.told[-1][1:] if self.told else None

    def close(self):
        self.executor.shutdown()
        self.node.destroy_node()
        self.app.destroy_node()
        self.context.try_shutdown()


@pytest.fixture
def bench():
    bench = Bench()
    yield bench
    bench.close()


def test_what_is_pressed_reaches_the_gate_and_letting_go_too(bench):
    assert bench.spin(0.3) is None and {heard for _, heard in bench.link} == {False}, "no phone is there"
    assert bench.spin(0.2, drive=0) == (0.0, 0.0)
    assert bench.spin(0.4, drive=1) == (0.12, 0.0)
    assert bench.spin(0.3, turn=-1) == (0.0, -0.40)
    bench.send()
    let_go = time.monotonic()
    assert bench.spin(0.2) == (0.0, 0.0)
    assert next(at for at, v, w in bench.told if at > let_go and (v, w) == (0.0, 0.0)) - let_go < 0.05


def test_when_the_phone_falls_silent_it_says_so_at_once_and_goes_on_when_it_is_back(bench):
    bench.spin(0.2, drive=0)
    bench.spin(0.4, drive=1)
    silent = time.monotonic()
    bench.spin(0.8)
    assert bench.told[-1][1] == 0.12, "not a zero: nobody has let go"
    not_heard = [at for at, heard in bench.link if at > silent and not heard]
    assert 0.15 < not_heard[0] - silent < 0.31 and max(b - a for a, b in zip(not_heard, not_heard[1:])) < 0.1
    assert bench.spin(0.3, drive=1) == (0.12, 0.0) and bench.link[-1][1]


def test_nonsense_moves_nothing_and_does_not_end_the_program(bench):
    bench.spin(0.2, drive=0)
    for bad in ({"drive": 5}, {"speed": 3}, {"turn": 0.3}):
        for _ in range(3):
            bench.send(**bad)
        assert bench.spin(0.1) == (0.0, 0.0)
    assert bench.spin(0.2, drive=1) == (0.12, 0.0)
