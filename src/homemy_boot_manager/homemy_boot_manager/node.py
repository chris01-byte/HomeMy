"""ROS 2 node boot_manager: decides the lifecycle state of HomeMy (contracts/ros/lifecycle-manager.md).

In:  /pmu/status and /pmu/events (homemy_pmu_bridge), /diagnostics (mandatory and optional checks by status name).
Out: /homemy/lifecycle/state (std_msgs/String, latched, 10 Hz; homemy_pmu_bridge forwards it to the PMU, the motion gate,
     the mapping mode and the missions wait for it),
     /homemy/lifecycle (diagnostic_msgs/DiagnosticStatus, 1 Hz: state, reason, checks),
     /homemy/faults (diagnostic_msgs/DiagnosticStatus per fault record), fault records also as JSON lines on disk.
Services: /homemy/shutdown (std_srvs/Trigger), /homemy/operation (std_srvs/SetBool: start or end an operation).
"""
import json
import os
import queue
import shlex
import subprocess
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
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import String
from std_srvs.srv import SetBool, Trigger

from . import core

LEVEL_ERROR, LEVEL_STALE = 2, 3
MAX_LOG_LINES = 2000
QUIET = SubscriptionEventCallbacks(use_default_callbacks=False)      # why: homemy_pmu_bridge/node.py


class BootManagerNode(Node):
    def __init__(self):
        super().__init__("boot_manager")
        p = lambda name, default: self.declare_parameter(name, default).value  # noqa: E731
        self.mandatory = self.declare_parameter("mandatory_diagnostics", Parameter.Type.STRING_ARRAY).value or []
        self.optional = self.declare_parameter("optional_diagnostics", Parameter.Type.STRING_ARRAY).value or []
        self.diag_timeout = p("diagnostic_timeout_s", 5.0)
        # The PMU service waits 4 s for a crashed pmu_bridge, and this program hears the new one up to 1 s later. A FAULT before
        # that locks motion at once, and raised arms drop. How long the drives keep their power is up to the service.
        self.pmu_timeout = p("pmu_status_timeout_s", 6.0)
        self.poweroff_command = p("poweroff_command", "systemctl poweroff")
        self.fault_log = p("fault_log_path", "/var/lib/homemy/faults.jsonl")
        cfg = core.Config(boot_grace_s=p("boot_grace_s", 5.0), settle_s=p("settle_s", 2.0),
                          self_test_timeout_s=p("self_test_timeout_s", 60.0),
                          shutdown_motion_timeout_s=p("shutdown_motion_timeout_s", 32.0),
                          motion_control=p("motion_control_diagnostic", ""),
                          software_version=p("software_version", "0.1.0"))
        self.lc = core.Lifecycle(cfg, time.monotonic())
        self.pmu_values, self.pmu_time = {}, 0.0
        self.diag = {}                                   # status name -> (level, message, time)
        self.pub_state = self.create_publisher(String, "/homemy/lifecycle/state",      # latched: contracts/ros/motion-gate.md
                                               QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.pub_info = self.create_publisher(DiagnosticStatus, "/homemy/lifecycle", 10)
        self.pub_faults = self.create_publisher(DiagnosticStatus, "/homemy/faults", 50)
        self.create_subscription(DiagnosticStatus, "/pmu/status", self._on_pmu, 10, event_callbacks=QUIET)
        self.create_subscription(DiagnosticStatus, "/pmu/events", self._on_event, 50, event_callbacks=QUIET)
        self.create_subscription(DiagnosticArray, "/diagnostics", self._on_diagnostics, 50, event_callbacks=QUIET)
        self.stop_client = self.create_client(Trigger, "/pmu/motion_stop_planned",
                                              callback_group=ReentrantCallbackGroup())
        self.create_service(Trigger, "/homemy/shutdown", self._srv_shutdown)
        self.create_service(SetBool, "/homemy/operation", self._srv_operation)
        # Nothing may delay the state: 0.5 s late, and the PMU locks motion at once. Timers of ROS follow the wall clock
        # and stand still when it is set back; a write takes seconds while the disk is busy, so it has a thread of its own.
        self.records = queue.Queue()
        threading.Thread(target=self._write_records, daemon=True).start()
        steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.create_timer(0.1, self._step, callback_group=MutuallyExclusiveCallbackGroup(), clock=steady)
        self.create_timer(1.0, self._publish_info, callback_group=MutuallyExclusiveCallbackGroup(), clock=steady)
        self.last_state = None
        self.get_logger().info(f"Pflichtprüfungen: PMU {', '.join(self.mandatory)}; optional: {', '.join(self.optional) or '-'}")

    # ---- inputs --------------------------------------------------------------------------------------------------
    def _on_pmu(self, msg):
        if msg.level[0] == LEVEL_STALE:                   # nothing heard from the PMU: no status, and no reason to act at once
            return
        self.pmu_values, self.pmu_time = {kv.key: kv.value for kv in msg.values}, time.monotonic()

    def _on_event(self, msg):
        if msg.level[0] >= LEVEL_ERROR:
            values = {kv.key: kv.value for kv in msg.values}
            self._record(core.pmu_event_fault(msg.name, msg.level[0], msg.message, values.get("Wert", ""),
                                              time.time(), self.lc.cfg.software_version))

    def _on_diagnostics(self, msg):
        now = time.monotonic()
        for st in msg.status:
            self.diag[st.name] = (st.level[0], st.message, now)

    def _checks(self, now):
        connected = bool(self.pmu_values) and now - self.pmu_time <= self.pmu_timeout
        checks = [core.pmu_check(self.pmu_values, connected)]
        for names, mandatory in ((self.mandatory, True), (self.optional, False)):
            for name in names:
                level, message, t = self.diag.get(name, (None, "", 0.0))
                fresh = level is not None and now - t <= self.diag_timeout
                checks.append(core.Check(name, mandatory, (fresh and level < LEVEL_ERROR) if level is not None else None,
                                         message if fresh else "keine Meldung"))
        return checks, connected

    # ---- cycle ---------------------------------------------------------------------------------------------------
    def _step(self):
        now = time.monotonic()
        checks, connected = self._checks(now)
        requests = tuple(r for r in self.pmu_values.get("request_codes", "").split(",") if r) if connected else ()
        motion = self.pmu_values.get("motion_state") if connected else None
        bus = self.pmu_values.get("motion_bus_v", "") if connected else ""
        inp = core.Inputs(checks=checks, pmu_connected=connected, pmu_requests=requests,
                          motion_locked=None if motion is None else motion == "LOCKED", arms_held=motion == "HOLDING",
                          motion_bus_v=float(bus) if bus else None)
        for action in self.lc.step(inp, now):
            self._act(action)
        for f in self.lc.take_faults():
            f.time = time.time()
            self._record(f)
        self.pub_state.publish(String(data=self.lc.state))
        if self.lc.state != self.last_state:
            self.get_logger().info(f"Zustand {self.lc.state}: {self.lc.reason}")
            self.last_state = self.lc.state
        self.checks = checks

    def _act(self, action):
        if action == "stop_motion":
            if self.stop_client.service_is_ready():
                self.stop_client.call_async(Trigger.Request())
            self.get_logger().warning("Herunterfahren: Antriebe geordnet stoppen")
        elif action == "poweroff":
            self.get_logger().warning(f"Herunterfahren: {self.poweroff_command}")
            subprocess.Popen(shlex.split(self.poweroff_command))

    def _record(self, f):
        values = [("Code", f.code), ("Schwere", f.severity), ("Teil", f.component), ("Was tun", f.action),
                  ("Zeit", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(f.time))), ("Version", f.version)]
        level = LEVEL_ERROR if f.severity == core.SEVERITY_ERROR else 1
        self.pub_faults.publish(DiagnosticStatus(level=bytes([level]), name=f.code, message=f.message,
                                                 hardware_id=f.component, values=[KeyValue(key=k, value=v) for k, v in values]))
        self.get_logger().error(f"{f.code} {f.component}: {f.message}")
        self.records.put(json.dumps(f.__dict__, ensure_ascii=False) + "\n")

    def _write_records(self):
        while True:
            line = self.records.get()
            try:
                os.makedirs(os.path.dirname(self.fault_log) or ".", exist_ok=True)
                with open(self.fault_log, "a", encoding="utf-8") as fh:
                    fh.write(line)
                if os.path.isfile(self.fault_log):
                    with open(self.fault_log, encoding="utf-8") as fh:
                        lines = fh.readlines()
                    if len(lines) > MAX_LOG_LINES:
                        with open(self.fault_log, "w", encoding="utf-8") as fh:
                            fh.writelines(lines[-MAX_LOG_LINES:])
            except OSError as e:
                self.get_logger().error(f"Fehlerprotokoll nicht schreibbar: {e}")
            finally:
                self.records.task_done()

    def wait_for_records(self, timeout=2.0):
        """At the end: the last records are often the interesting ones."""
        end = time.monotonic() + timeout
        while self.records.unfinished_tasks and time.monotonic() < end:
            time.sleep(0.02)

    def _publish_info(self):
        checks = getattr(self, "checks", [])
        values = [("Zustand", self.lc.state), ("Grund", self.lc.reason),
                  ("seit (s)", f"{time.monotonic() - self.lc.since:.0f}")]
        values += [(f"Prüfung {c.name}", "in Ordnung" if c.ok else ("keine Antwort" if c.ok is None else c.message or "Fehler"))
                   for c in checks]
        level = LEVEL_ERROR if self.lc.state == core.FAULT else (1 if self.lc.state in (core.READY_LIMITED, core.SELF_TEST, core.BOOTING) else 0)
        self.pub_info.publish(DiagnosticStatus(level=bytes([level]), name="homemy: Lebenszyklus", message=self.lc.state,
                                               hardware_id="homemy", values=[KeyValue(key=k, value=v) for k, v in values]))

    # ---- services --------------------------------------------------------------------------------------------------
    def _srv_shutdown(self, request, response):
        response.success, response.message = self.lc.request_shutdown("Herunterfahren angefordert (ROS)", time.monotonic())
        return response

    def _srv_operation(self, request, response):
        response.success, response.message = self.lc.request_operation(request.data, time.monotonic())
        return response


def main(args=None):
    # No log file by ROS: writing it stops the whole program while the disk is busy. stderr goes to the journal of systemd.
    rclpy.init(args=[*(sys.argv if args is None else args), "--ros-args", "--disable-external-lib-logs"])
    node = BootManagerNode()
    executor = MultiThreadedExecutor(num_threads=3)
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.wait_for_records()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
