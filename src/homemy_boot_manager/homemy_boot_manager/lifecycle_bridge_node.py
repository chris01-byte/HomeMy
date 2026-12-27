"""Bridge for the lifecycle state while the PMU does not exist.

Owner decision of 2026-11-19: until the power management unit is built, the
program that determines the robot's overall state is bridged. This node
publishes two fixed values that the rest of the software waits for:

- ``/homemy/lifecycle/state`` (std_msgs/String, latched, once per second):
  ``READY`` unless set otherwise;
- ``/homemy/safety/estop`` (std_msgs/Bool, five times per second): ``false``,
  "emergency stop not pressed", because without the PMU the software
  receives no emergency-stop signal.

It checks nothing: no self-test, no battery, no hardware. The stop at the
robot must therefore work without software. If the bridge stops, the motion
gate closes by itself, because both values go stale.

It never speaks beside the real source (boot_manager and pmu_bridge): it
listens first, and as soon as any other node sends one of the two values it
falls silent until it is started again. robot.launch.py always starts it.

Both values can be changed by hand while it runs, for example to block all
motion or to test a fault:

    ros2 param set /lifecycle_bridge state FAULT
    ros2 param set /lifecycle_bridge estop_pressed true

The same node serves the simulation and the laboratory robot.
"""

from __future__ import annotations

import rclpy
from rcl_interfaces.msg import SetParametersResult
from rclpy.clock import Clock, ClockType
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool, String

from homemy_boot_manager.lifecycle_states import normalise_state

LATCHED = QoSProfile(
    history=HistoryPolicy.KEEP_LAST,
    depth=1,
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
)
LISTEN_FIRST_S = 0.5            # programs on the same computer find each other within a fraction of that
NAME_NOT_YET_KNOWN = "_NODE_NAME_UNKNOWN_"      # what ROS says until the other node has introduced itself


class LifecycleBridge(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("lifecycle_bridge", **node_options)
        self.declare_parameter("state_topic", "/homemy/lifecycle/state")
        self.declare_parameter("estop_topic", "/homemy/safety/estop")
        self.declare_parameter("state", "READY")
        self.declare_parameter("estop_pressed", False)
        self.declare_parameter("state_period_s", 1.0)
        self.declare_parameter("estop_period_s", 0.2)

        self.state = normalise_state(self.get_parameter("state").value)
        self.estop_pressed = bool(self.get_parameter("estop_pressed").value)
        self.state_publisher = self.create_publisher(
            String, str(self.get_parameter("state_topic").value), LATCHED
        )
        self.estop_publisher = self.create_publisher(
            Bool, str(self.get_parameter("estop_topic").value), 10
        )
        self.silent = False
        self.add_on_set_parameters_callback(self._on_parameters)
        self.steady = Clock(clock_type=ClockType.STEADY_TIME)      # the wall clock may be set back, and its timers wait
        self.listen_timer = self.create_timer(LISTEN_FIRST_S, self._start, clock=self.steady)
        self.get_logger().warning(
            "ÜBERBRÜCKUNG: Roboterzustand und Not-Halt-Signal sind feste Werte, "
            "die PMU ist nicht angeschlossen. Nichts wird geprüft. "
            "Der Halt am Roboter muss ohne Software wirken."
        )

    def _start(self) -> None:
        self.listen_timer.cancel()
        self.create_timer(float(self.get_parameter("state_period_s").value), self._publish_state, clock=self.steady)
        self.create_timer(float(self.get_parameter("estop_period_s").value), self._publish_estop, clock=self.steady)
        self._publish_state()
        self._publish_estop()

    def _may_speak(self) -> bool:
        """False for good once another node sends one of the two values. A bridge of the same name does not count: after a
        crash the dead one stays listed for a while."""
        if self.silent:
            return False
        for publisher in (self.state_publisher, self.estop_publisher):
            for other in self.get_publishers_info_by_topic(publisher.topic_name):
                if other.node_name not in (self.get_name(), NAME_NOT_YET_KNOWN):
                    self.silent = True
                    self.get_logger().error(
                        f"{other.node_name} meldet {publisher.topic_name}: Die Überbrückung schweigt "
                        "ab jetzt, bis sie neu gestartet wird. Mit der PMU gehört sie nicht gestartet."
                    )
                    # Not only stop sending: a latched READY would still reach whoever starts later.
                    self.destroy_publisher(self.state_publisher)
                    self.destroy_publisher(self.estop_publisher)
                    return False
        return True

    def _on_parameters(self, parameters) -> SetParametersResult:
        if self.silent and any(p.name in ("state", "estop_pressed") for p in parameters):
            return SetParametersResult(successful=False, reason="another node sends the real values, the bridge is silent")
        state, estop = self.state, self.estop_pressed
        for parameter in parameters:
            if parameter.name == "state":
                try:
                    state = normalise_state(parameter.value)
                except ValueError as error:
                    return SetParametersResult(successful=False, reason=str(error))
            elif parameter.name == "estop_pressed":
                if not isinstance(parameter.value, bool):
                    return SetParametersResult(successful=False, reason="estop_pressed must be true or false")
                estop = parameter.value
        if (state, estop) != (self.state, self.estop_pressed):
            self.state, self.estop_pressed = state, estop
            self.get_logger().warning(
                f"Überbrückung von Hand gesetzt: Zustand {state}, "
                f"Not-Halt {'gedrückt' if estop else 'nicht gedrückt'}."
            )
            self._publish_state()
            self._publish_estop()
        return SetParametersResult(successful=True)

    def _publish_state(self) -> None:
        if self._may_speak():
            self.state_publisher.publish(String(data=self.state))

    def _publish_estop(self) -> None:
        if self._may_speak():
            self.estop_publisher.publish(Bool(data=self.estop_pressed))


def main(args=None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = LifecycleBridge()
        rclpy.spin(node, EventsExecutor())
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
