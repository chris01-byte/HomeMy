"""ROS-level tests of the mapping-mode node: topics, QoS, and timing.

They run the real node in this process with a helper node and need a ROS 2
installation. Each test locks a ROS domain of its own (own_place), so that runs at
the same time do not see each other. Drawn from the process number it once met the
domain of the motion gate's tests, heard their READY, and mapping mode counted as
enabled without anybody having asked for it (GitHub, 2026-12-26).
"""

import json
import sys
import time
from pathlib import Path

import pytest
import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Joy
from std_msgs.msg import Bool, Empty, String

from homemy_mapping_mode.mapping_mode_node import MappingModeManager

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "homemy_pmu_bridge" / "test"))
from chain_support import own_place  # noqa: E402

LATCHED = QoSProfile(
    history=HistoryPolicy.KEEP_LAST,
    depth=1,
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
)
COMMANDS = QoSProfile(
    history=HistoryPolicy.KEEP_LAST,
    depth=10,
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.VOLATILE,
)


class Harness:
    def __init__(self, overrides):
        domain, _, self.lock = own_place()
        self.context = rclpy.Context()
        rclpy.init(context=self.context, domain_id=domain)
        parameters = [Parameter(name, value=value) for name, value in overrides.items()]
        self.node = MappingModeManager(context=self.context, parameter_overrides=parameters)
        self.helper = Node("mapping_mode_test_helper", context=self.context)
        self.statuses = []
        self.active = []
        self.helper.create_subscription(
            String, "/homemy/mapping_mode/status_json",
            lambda m: self.statuses.append(json.loads(m.data)), LATCHED)
        self.helper.create_subscription(
            Bool, "/homemy/mapping_mode/active", lambda m: self.active.append(m.data), LATCHED)
        self.new_map = []
        self.helper.create_subscription(
            Bool, "/homemy/mapping_mode/new_map", lambda m: self.new_map.append(m.data), LATCHED)
        self.commands = self.helper.create_publisher(
            String, "/homemy/mapping_mode/command_json", COMMANDS)
        self.lifecycle = self.helper.create_publisher(String, "/homemy/lifecycle/state", LATCHED)
        self.joy = self.helper.create_publisher(Joy, "/joy", 10)
        self.link = self.helper.create_publisher(Bool, "/homemy/controller/link", 10)
        self.app_pad = self.helper.create_publisher(Twist, "/homemy/cmd_vel/app_pad", 10)
        self.gate = self.helper.create_publisher(String, "/homemy/motion_gate/status_json", LATCHED)
        self.map_lost = self.helper.create_publisher(Empty, "/homemy/localization/map_lost", 10)
        self.executor = SingleThreadedExecutor(context=self.context)
        self.executor.add_node(self.node)
        self.executor.add_node(self.helper)

    def spin(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.executor.spin_once(timeout_sec=0.02)

    def spin_until(self, predicate, timeout=5.0, feed=None):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if feed is not None:
                feed()
            self.executor.spin_once(timeout_sec=0.02)
            found = predicate()
            if found:
                return found
        raise AssertionError("condition not reached in time")

    def send(self, kind, request_id):
        self.commands.publish(String(data=json.dumps({"command": kind, "request_id": request_id})))

    def result(self, request_id, feed=None, timeout=5.0):
        return self.spin_until(
            lambda: next((s for s in self.statuses if s["request_id"] == request_id), None),
            timeout=timeout,
            feed=feed,
        )

    def ready(self, state="READY"):
        self.lifecycle.publish(String(data=state))

    def joy_message(self, pressed=False, link=None):
        if link is not None:
            self.link.publish(Bool(data=link))
        message = Joy()
        message.axes = [0.0] * 8
        message.buttons = [0] * 13
        if pressed:
            message.axes[7] = 1.0
        self.joy.publish(message)

    def app(self, drive=0.0):
        message = Twist()
        message.linear.x = drive
        self.app_pad.publish(message)

    def close(self):
        self.executor.shutdown()
        self.node.destroy_node()
        self.helper.destroy_node()
        rclpy.shutdown(context=self.context)
        self.lock.close()


@pytest.fixture
def harness():
    created = []

    def make(**overrides):
        instance = Harness(overrides)
        created.append(instance)
        return instance

    yield make
    for instance in created:
        instance.close()


def test_latched_status_reports_off_and_no_controller(harness):
    h = harness()
    first = h.spin_until(lambda: h.statuses[-1] if h.statuses else None)
    assert first["mapping_mode"]["state"] == "off"
    assert first["mapping_mode"]["controller_connected"] is False
    assert first["mapping_mode"]["enable_block_reason"] == "not_ready"
    assert h.spin_until(lambda: h.active) == [False] or h.active[-1] is False


def test_enable_requires_ready_lifecycle(harness):
    h = harness()
    h.spin(0.3)
    h.send("enable", "ios-mode-1")
    refused = h.result("ios-mode-1")
    assert refused["ok"] is False
    assert refused["mapping_mode"]["state"] == "off"

    h.ready()
    h.spin_until(lambda: h.statuses and h.statuses[-1]["mapping_mode"]["enable_block_reason"] is None)
    h.send("enable", "ios-mode-2")
    accepted = h.result("ios-mode-2")
    assert accepted["ok"] is True
    assert accepted["event"] == "enable_result"
    assert accepted["mapping_mode"]["state"] == "active"
    assert h.spin_until(lambda: h.active and h.active[-1] is True and h.new_map[-1] is True)


def test_who_only_drives_by_hand_gets_no_new_map(harness):
    h = harness()
    h.ready()
    h.spin_until(lambda: h.statuses and h.statuses[-1]["mapping_mode"]["enable_block_reason"] is None)
    h.send("drive", "ios-mode-1")
    on = h.result("ios-mode-1")
    assert on["ok"] is True and on["event"] == "drive_result" and on["mapping_mode"]["state"] == "driving"
    h.spin_until(lambda: h.active and h.active[-1] is True)
    h.spin(1.2)                                                                     # it says so again and again
    assert h.active[-1] is True and h.new_map and not any(h.new_map)
    h.map_lost.publish(Empty())                                                     # not its business
    h.spin(0.3)
    assert h.statuses[-1]["mapping_mode"]["state"] == "driving"
    h.send("disable", "ios-mode-2")
    assert h.result("ios-mode-2")["mapping_mode"]["last_end_reason"] == "app_disable"
    h.spin_until(lambda: h.active[-1] is False)


def test_controller_connection_and_input(harness):
    h = harness(controller_timeout_s=0.3)
    h.ready()
    h.spin_until(
        lambda: h.statuses and h.statuses[-1]["mapping_mode"]["controller_connected"],
        feed=h.joy_message,
    )
    # No more Joy messages: the controller counts as disconnected again.
    h.spin_until(lambda: h.statuses and not h.statuses[-1]["mapping_mode"]["controller_connected"])


def test_a_controller_out_of_range_is_not_connected_although_its_driver_goes_on(harness):
    h = harness(controller_timeout_s=0.3, controller_link_topic="/homemy/controller/link")
    h.ready()
    connected = lambda: h.statuses and h.statuses[-1]["mapping_mode"]["controller_connected"]       # noqa: E731
    h.spin_until(connected, feed=lambda: h.joy_message(link=True))
    h.spin_until(lambda: not connected(), feed=lambda: h.joy_message(pressed=True, link=False))


def test_stop_ends_mapping_mode_from_any_state(harness):
    h = harness()
    h.ready()
    h.spin(0.3)
    h.send("enable", "ios-mode-1")
    assert h.result("ios-mode-1")["mapping_mode"]["state"] == "active"
    h.send("stop", "ios-stop-1")
    stopped = h.result("ios-stop-1")
    assert stopped["ok"] is True
    assert stopped["event"] == "stop_result"
    assert stopped["mapping_mode"]["state"] == "off"
    assert stopped["mapping_mode"]["last_end_reason"] == "app_stop"
    assert h.spin_until(lambda: h.active and h.active[-1] is False)


def test_mode_ends_by_itself_and_input_keeps_it_alive(harness):
    h = harness(auto_end_timeout_s=1.0)
    h.ready()
    h.spin(0.3)
    h.send("enable", "ios-mode-1")
    assert h.result("ios-mode-1")["mapping_mode"]["state"] == "active"
    mark = len(h.statuses)

    # Driving keeps the mode alive well past its timeout.
    end = time.monotonic() + 1.6
    while time.monotonic() < end:
        h.joy_message(pressed=True)
        h.spin(0.05)
    assert all(s["mapping_mode"]["state"] == "active" for s in h.statuses[mark:])
    assert len(h.statuses[mark:]) >= 2

    ended = h.spin_until(
        lambda: next((s for s in h.statuses[mark:]
                      if s["mapping_mode"]["state"] == "off"), None),
        timeout=3.0,
        feed=h.joy_message,
    )
    assert ended["mapping_mode"]["last_end_reason"] == "inactivity_timeout"


def test_who_drives_with_the_app_keeps_it_alive_and_an_open_app_does_not(harness):
    h = harness(auto_end_timeout_s=1.0, app_pad_topic="/homemy/cmd_vel/app_pad")
    h.ready()
    h.spin(0.3)
    h.send("drive", "ios-mode-1")
    assert h.result("ios-mode-1")["mapping_mode"]["state"] == "driving"
    mark, end = len(h.statuses), time.monotonic() + 1.6
    while time.monotonic() < end:
        h.app(drive=0.12)
        h.spin(0.05)
    assert all(s["mapping_mode"]["state"] == "driving" for s in h.statuses[mark:])
    ended = h.spin_until(
        lambda: next((s for s in h.statuses[mark:] if s["mapping_mode"]["state"] == "off"), None), timeout=3.0, feed=h.app)
    assert ended["mapping_mode"]["last_end_reason"] == "inactivity_timeout"


def test_the_status_says_why_the_robot_stands_as_long_as_the_gate_says_so(harness):
    h = harness(gate_timeout_s=0.6)
    h.ready()
    h.spin(0.3)
    h.send("drive", "ios-mode-1")
    h.result("ios-mode-1")

    def latest():
        return h.statuses[-1]["mapping_mode"]["hint"]

    h.gate.publish(String(data=json.dumps({"reasons": ["estop_pressed"]})))
    h.spin_until(lambda: latest() == "Der Not-Halt ist gedrückt.")
    h.gate.publish(String(data=json.dumps({"reasons": []})))
    h.spin_until(lambda: latest() is None)
    h.gate.publish(String(data=json.dumps({"reasons": ["drive_not_ready"]})))
    h.spin_until(lambda: latest() == "Der Antrieb antwortet nicht.")
    for nonsense in ("", "[]", "{", '{"reasons": 3}'):
        h.gate.publish(String(data=nonsense))
    h.spin_until(lambda: latest() is None, timeout=2.0)         # the gate is silent: nobody knows why any more


def test_fault_ends_mapping_mode(harness):
    h = harness()
    h.ready()
    h.spin(0.3)
    h.send("enable", "ios-mode-1")
    assert h.result("ios-mode-1")["mapping_mode"]["state"] == "active"
    h.ready("FAULT")
    ended = h.spin_until(
        lambda: next((s for s in reversed(h.statuses)
                      if s["mapping_mode"]["last_end_reason"] == "fault"), None))
    assert ended["mapping_mode"]["state"] == "off"
    assert ended["mapping_mode"]["enable_block_reason"] == "fault"


def test_a_crash_of_the_mapping_program_ends_mapping_mode_and_says_why(harness):
    """It came back with an empty map, and the person drove on without knowing that the rooms before were missing."""

    h = harness()
    h.spin_until(lambda: h.statuses and h.map_lost.get_subscription_count())
    h.map_lost.publish(Empty())
    h.spin(0.3)
    assert h.statuses[-1]["mapping_mode"]["last_end_reason"] is None                # nobody was mapping
    ready = lambda: h.lifecycle.publish(String(data="READY"))  # noqa: E731
    h.spin_until(lambda: h.statuses[-1]["mapping_mode"]["enable_block_reason"] is None, feed=ready)
    h.send("enable", "on")
    h.spin_until(lambda: h.active[-1])
    h.map_lost.publish(Empty())
    h.spin_until(lambda: not h.active[-1] and h.statuses[-1]["mapping_mode"]["last_end_reason"] == "map_lost")


def test_malformed_command_is_refused(harness):
    h = harness()
    h.spin(0.3)
    count = len(h.statuses)
    h.commands.publish(String(data="{kaputt"))
    refused = h.spin_until(
        lambda: next((s for s in h.statuses[count:] if s["ok"] is False), None))
    assert refused["event"] == "status"
    assert refused["mapping_mode"]["state"] == "off"


def test_status_is_published_periodically(harness):
    h = harness(status_period_s=0.2)
    h.spin(1.2)
    assert len(h.statuses) >= 4
