"""Tests of the lifecycle bridge."""

import sys
import time
from pathlib import Path

import pytest
import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool, String

from homemy_boot_manager.lifecycle_bridge_node import LifecycleBridge
from homemy_boot_manager.lifecycle_states import BRIDGE_STATES, LIFECYCLE_STATES, normalise_state

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "homemy_pmu_bridge" / "test"))
from chain_support import own_place  # noqa: E402

LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)


def test_states_follow_the_lifecycle_contract():
    assert set(BRIDGE_STATES) < set(LIFECYCLE_STATES)
    assert normalise_state(" ready ") == "READY"
    for bad in ("OFF", "BOOTING", "", "ok", None, 3):
        with pytest.raises(ValueError):
            normalise_state(bad)


@pytest.fixture
def harness():
    context = rclpy.Context()
    domain, _, lock = own_place()
    rclpy.init(context=context, domain_id=domain)
    nodes = []
    executor = SingleThreadedExecutor(context=context)

    def start(**overrides):
        bridge = LifecycleBridge(
            context=context,
            parameter_overrides=[Parameter(name, value=value) for name, value in overrides.items()],
        )
        listener = rclpy.create_node("bridge_listener", context=context)
        seen = {"state": [], "estop": []}
        listener.create_subscription(String, "/homemy/lifecycle/state", lambda m: seen["state"].append(m.data), LATCHED)
        listener.create_subscription(Bool, "/homemy/safety/estop", lambda m: seen["estop"].append(m.data), 10)
        for node in (bridge, listener):
            executor.add_node(node)
            nodes.append(node)

        def spin(seconds):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                executor.spin_once(timeout_sec=0.02)

        return bridge, seen, spin

    def real_source():
        """Stand-in for the PMU chain: sends the true emergency-stop signal, which is pressed."""
        node = rclpy.create_node("pmu_bridge", context=context)
        publisher = node.create_publisher(Bool, "/homemy/safety/estop", 10)
        node.create_timer(0.1, lambda: publisher.publish(Bool(data=True)))
        executor.add_node(node)
        nodes.append(node)
        return node

    start.real_source, start.nodes = real_source, nodes
    yield start
    executor.shutdown()
    for node in nodes:
        node.destroy_node()
    rclpy.shutdown(context=context)
    lock.close()


def test_bridge_reports_ready_and_a_released_emergency_stop(harness):
    _bridge, seen, spin = harness()
    spin(1.6)
    assert seen["state"] and set(seen["state"]) == {"READY"}
    assert len(seen["estop"]) >= 3 and set(seen["estop"]) == {False}


def test_values_can_be_set_by_hand_and_invalid_ones_are_refused(harness):
    bridge, seen, spin = harness()
    spin(0.5)
    results = bridge.set_parameters([Parameter("state", value="fault")])
    assert results[0].successful
    results = bridge.set_parameters([Parameter("estop_pressed", value=True)])
    assert results[0].successful
    spin(0.6)
    assert seen["state"][-1] == "FAULT"
    assert seen["estop"][-1] is True

    refused = bridge.set_parameters([Parameter("state", value="GO")])
    assert not refused[0].successful
    spin(0.3)
    assert seen["state"][-1] == "FAULT"


def test_bridge_says_nothing_when_the_real_source_is_there(harness):
    """robot.launch.py always starts the bridge. Beside the PMU chain its fixed "not pressed" and "READY" took turns with
    the truth on the same topics (measured 2026-12-24: 25 of 50 messages while the emergency stop was pressed)."""
    harness.real_source()
    _bridge, seen, spin = harness()
    spin(2.0)
    assert seen["state"] == [] and set(seen["estop"]) == {True}


def test_bridge_falls_silent_for_good_when_the_real_source_comes_later(harness):
    bridge, seen, spin = harness()
    spin(1.2)
    assert set(seen["estop"]) == {False}
    real = harness.real_source()
    spin(1.0)
    seen["state"].clear()
    seen["estop"].clear()
    spin(1.5)
    assert seen["state"] == [] and set(seen["estop"]) == {True}
    assert bridge.count_publishers("/homemy/lifecycle/state") == 0        # nor does a latched READY wait for latecomers
    refused = bridge.set_parameters([Parameter("state", value="READY")])
    assert not refused[0].successful
    harness.nodes.remove(real)
    real.destroy_node()                                                   # the PMU chain dies: nobody knows, nobody speaks
    spin(0.5)                                                             # its last message may still be on its way
    seen["estop"].clear()
    spin(1.5)
    assert seen == {"state": [], "estop": []}


def test_bridge_does_not_depend_on_the_wall_clock(harness):
    """Set back by an hour, it would have silenced the bridge for an hour. Here it stands still: nobody sends /clock."""
    _bridge, seen, spin = harness(use_sim_time=True)
    spin(1.6)
    assert seen["state"] and len(seen["estop"]) >= 3


def test_bridge_is_not_silenced_by_its_own_predecessor(harness):
    """After a crash the dead process stays listed for a while under the same name."""
    harness()
    _bridge, seen, spin = harness()
    spin(1.0)
    seen["state"].clear()
    seen["estop"].clear()
    spin(1.5)
    assert seen["state"] and seen["estop"]


def test_bridge_refuses_to_start_with_an_unknown_state(harness):
    with pytest.raises(ValueError):
        harness(state="RUNNING")
