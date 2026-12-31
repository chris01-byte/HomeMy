"""ROS 2 node pmu_bridge: connects the robot software with the PMU service (contracts/ros/pmu-linux.md).

In:  /homemy/lifecycle/state (std_msgs/String, e.g. "READY"), /homemy/motion_flags (std_msgs/UInt8: bit 0 motion idle,
     bit 1 arms parked, bit 2 drives off). Forwarded every 0.1 s while fresh; a lifecycle state older than
     lifecycle_timeout_s becomes SILENT, before the first one BOOTING (or fixed_lifecycle_state while no lifecycle
     manager exists). arms_free_topics (std_msgs/Bool, 10 Hz and on change): one topic per arm, /arm/frei for the one arm so
     far; forwarded at once, true only if every arm is free (contracts/hardware/pmu-arms-hold.md).
     If the manager or this node falls silent while motion is enabled, the service has the arms laid down
     and then reports FAULT to the PMU.
     Only while the service says that the PMU is the dummy (docs/runbooks/pmu-dummy.md): /homemy/drivebase/state_json, because
     nobody else notices the emergency-stop switch then.
Out: /pmu/battery (sensor_msgs/BatteryState, 5 Hz), /pmu/status (diagnostic_msgs/DiagnosticStatus, 5 Hz and when
     drive_power or hold changes),
     /diagnostics (1 Hz), /pmu/events (DiagnosticStatus per PMU event), /homemy/safety/estop (std_msgs/Bool, 5 Hz: the
     emergency-stop loop at J22 is open, that is pressed or broken). Without the PMU nobody knows: then nothing is sent, and
     the motion gate closes (contracts/ros/motion-gate.md).
Services (std_srvs/Trigger): /pmu/motion_enable, /pmu/motion_stop_planned, /pmu/motion_stop_now, /pmu/drive_stop_now (only
     wheels and lift), /pmu/fault_acknowledge, /pmu/shutdown.
"""
import json
import queue
import sys
import threading
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup, ReentrantCallbackGroup
from rclpy.clock import Clock, ClockType
from rclpy.event_handler import SubscriptionEventCallbacks
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import BatteryState
from std_msgs.msg import Bool, String, UInt8
from std_srvs.srv import Trigger

from . import convert
from .api_client import ApiClient

STATES = ("BOOTING", "SELF_TEST", "READY", "READY_LIMITED", "OPERATING", "FAULT", "SHUTTING_DOWN")
# Subscriptions without their own warnings about the connection (wrong QoS; the sender still logs one): ROS wakes up for both
# together, and with several threads its waiting loop then turned 4000 times a second until some thread had fetched the message.
# Meanwhile hardly any thread got to run, and everything came up to 1.2 s late (2026-12-24, contracts/ros/pmu-linux.md).
QUIET = SubscriptionEventCallbacks(use_default_callbacks=False)
SNAPSHOT_MAX_AGE_S = 1.0                # the service sends a status every 0.2 s; an old one is none
UNHEARD = "unheard"                     # the drive has said nothing yet
FLAG_NAMES = ((1, "MOTION_IDLE"), (2, "ARMS_PARKED"), (4, "DRIVES_OFF"))
SERVICES = (("motion_enable", "MOTION_ENABLE"), ("motion_stop_planned", "MOTION_STOP_PLANNED"),
            ("motion_stop_now", "MOTION_STOP_NOW"), ("drive_stop_now", "DRIVE_STOP_NOW"), ("fault_acknowledge", "FAULT_ACKNOWLEDGE"),
            ("shutdown", "SHUTDOWN_REQUEST"))


def status_msg(level, name, message, values, hardware_id="pmu"):
    return DiagnosticStatus(level=bytes([level]), name=name, message=message, hardware_id=hardware_id,
                            values=[KeyValue(key=k, value=v) for k, v in values])


class PmuBridgeNode(Node):
    def __init__(self):
        super().__init__("pmu_bridge")
        self.socket_path = self.declare_parameter("socket_path", "/run/homemy/pmu.sock").value
        lifecycle_topic = self.declare_parameter("lifecycle_topic", "/homemy/lifecycle/state").value
        flags_topic = self.declare_parameter("flags_topic", "/homemy/motion_flags").value
        self.arms = {topic: (False, float("-inf")) for topic in self.declare_parameter("arms_free_topics", ["/arm/frei"]).value}
        self.fixed_state = self.declare_parameter("fixed_lifecycle_state", "").value
        self.timeout = self.declare_parameter("lifecycle_timeout_s", 0.5).value
        self.take_over_shutdown = self.declare_parameter("take_over_shutdown", False).value
        self.drive_topic = self.declare_parameter("drive_state_topic", "/homemy/drivebase/state_json").value
        self.drive, self.motors_on_since = None, UNHEARD
        if self.fixed_state and self.fixed_state not in STATES:
            raise ValueError(f"fixed_lifecycle_state {self.fixed_state} unknown")
        self.state, self.state_time, self.flags = None, 0.0, 0
        self.snapshot, self.snapshot_time, self.started = {}, 0.0, time.monotonic()
        self.events, self.status_lock, self.closed = queue.Queue(), threading.Lock(), False
        self.api = ApiClient(self.socket_path, self._on_api)
        self.pub_battery = self.create_publisher(BatteryState, "/pmu/battery", 10)
        self.pub_status = self.create_publisher(DiagnosticStatus, "/pmu/status", 10)
        self.pub_diag = self.create_publisher(DiagnosticArray, "/diagnostics", 10)
        self.pub_events = self.create_publisher(DiagnosticStatus, "/pmu/events", 50)
        self.pub_estop = self.create_publisher(Bool, "/homemy/safety/estop", 10)
        self.create_subscription(String, lifecycle_topic, self._on_state, 10, event_callbacks=QUIET)     # not latched: an old state is no state
        self.create_subscription(UInt8, flags_topic, self._on_flags, 10, event_callbacks=QUIET)
        for topic in self.arms:
            self.create_subscription(Bool, topic, lambda msg, topic=topic: self._on_arm(topic, msg.data), 10, event_callbacks=QUIET)
        lifecycle_group = MutuallyExclusiveCallbackGroup()            # never blocked by a waiting service call
        # Timers of ROS follow the wall clock and stand still when it is set back; 0.5 s later the PMU would lock motion.
        steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.create_timer(0.1, self._forward_lifecycle, callback_group=lifecycle_group, clock=steady)
        self.create_timer(0.2, self._publish, callback_group=MutuallyExclusiveCallbackGroup(), clock=steady)
        self.create_timer(1.0, self._publish_diagnostics, callback_group=MutuallyExclusiveCallbackGroup(), clock=steady)
        services = ReentrantCallbackGroup()
        for srv, command in SERVICES:
            self.create_service(Trigger, f"/pmu/{srv}", self._service(command), callback_group=services)
        self.api.start()                                       # last: its thread publishes as soon as it is connected
        self.get_logger().info(f"PMU-Dienst: {self.socket_path}")

    # ---- in ------------------------------------------------------------------------------------------------------
    def _on_state(self, msg):
        if msg.data in STATES:
            self.state, self.state_time = msg.data, time.monotonic()
        else:
            self.get_logger().warning(f"unbekannter Lebenszyklus-Zustand {msg.data!r}")

    def _on_flags(self, msg):
        self.flags = msg.data & 7

    def _on_arm(self, topic, free):
        now = time.monotonic()
        self.arms[topic] = free, now
        self.api.arms_free(convert.arms_free(self.arms.values(), now))

    def _on_drive(self, msg):
        """With the dummy the emergency-stop switch takes the power from the motors, and nobody is told. The drive notices it once they
        have power again, as the motion gate does without a PMU (contracts/ros/motion-gate.md, rule 6): the first value heard may be
        an old one."""
        try:
            since = json.loads(msg.data).get("motors_on_since")
        except (ValueError, AttributeError):
            return
        before = self.motors_on_since
        if since is not None or before == UNHEARD:
            self.motors_on_since = since
        if since is not None and before not in (UNHEARD, since):
            self.get_logger().warning("Die Motoren waren ohne Strom: zählt als Not-Halt, bitte neu freigeben")
            self.api.motors_had_no_power()

    def _lifecycle(self):
        if self.fixed_state:
            return self.fixed_state
        if self.state is None:
            return "BOOTING"
        return self.state if time.monotonic() - self.state_time <= self.timeout else "SILENT"

    def _forward_lifecycle(self):
        flags = [name for bit, name in FLAG_NAMES if self.flags & bit]
        self.api.lifecycle(self._lifecycle(), flags)
        # Only while the lifecycle manager is alive: otherwise the PMU service has to power Linux off itself.
        alive = self.state is not None and time.monotonic() - self.state_time <= self.timeout
        if self.take_over_shutdown and alive:
            self.api.shutdown_takeover()

    def _on_api(self, msg):                                    # reader thread of the API client
        if msg.get("op") == "status":
            news = any(msg.get(key) != self.snapshot.get(key) for key in ("drive_power", "hold"))
            self.snapshot, self.snapshot_time = msg, time.monotonic()
            if news:                                           # whoever drives wants to know at once
                self._publish_status()
        elif msg.get("op") == "event":
            self.events.put(msg)

    # ---- out -----------------------------------------------------------------------------------------------------
    def _snapshot(self):
        """Status of the PMU, or {} when its service is gone or hangs: the last "not pressed" must not live on."""
        fresh = time.monotonic() - self.snapshot_time <= SNAPSHOT_MAX_AGE_S
        return self.snapshot if self.api.connected and fresh else {}

    def _nothing_heard_yet(self):
        """Just started: that is not "the PMU does not answer", which would make the lifecycle manager report FAULT."""
        return not self.snapshot_time and time.monotonic() - self.started <= SNAPSHOT_MAX_AGE_S

    def _publish(self):
        if self._nothing_heard_yet():
            return
        self._publish_status()
        snap = self._snapshot()
        if self.drive is None and snap.get("dummy"):
            self.drive = self.create_subscription(String, self.drive_topic, self._on_drive, 10, event_callbacks=QUIET)
        b = BatteryState(**convert.battery(snap))
        b.header.stamp = self.get_clock().now().to_msg()
        self.pub_battery.publish(b)
        pressed = convert.emergency_stop(snap)
        if pressed is not None:
            self.pub_estop.publish(Bool(data=pressed))
        while not self.events.empty():
            level, name, message, values = convert.event(self.events.get_nowait())
            self.pub_events.publish(status_msg(level, name, message, values))

    def _publish_status(self):
        with self.status_lock:                                 # from two threads: an older one must not come last
            if self.closed:
                return
            level, message, values = convert.diagnostic(self._snapshot())
            self.pub_status.publish(status_msg(level, "PMU", message, values))

    def _publish_diagnostics(self):
        if self._nothing_heard_yet():
            return
        level, message, values = convert.diagnostic(self._snapshot())
        arr = DiagnosticArray(status=[status_msg(level, "homemy: PMU", message, values)])
        arr.header.stamp = self.get_clock().now().to_msg()
        self.pub_diag.publish(arr)

    def _service(self, command):
        def call(request, response):
            try:
                r = self.api.command(command, source="ros")
                if r.get("ok"):
                    res = r["result"]
                    response.success = res["result"] in (0, 1)
                    response.message = res["result_text"] + (f": {res['reason_text']}" if res.get("reason_text") else "")
                else:
                    response.success, response.message = False, r.get("error", "Fehler")
            except TimeoutError as e:
                response.success, response.message = False, str(e)
            return response
        return call

    def destroy_node(self):
        self.api.close()
        with self.status_lock:
            self.closed = True
        super().destroy_node()


def main(args=None):
    # No log file by ROS: writing it stops the whole program while the disk is busy. stderr goes to the journal of systemd.
    rclpy.init(args=[*(sys.argv if args is None else args), "--ros-args", "--disable-external-lib-logs"])
    node = PmuBridgeNode()
    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
