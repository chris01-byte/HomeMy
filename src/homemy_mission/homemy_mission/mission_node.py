"""ROS node of the mission manager: drive to a room, or on to a table there, on command from the app.

Inputs: ``/homemy/mission/command_json`` (app), the room overlay status, the
localization status and ready signal, mapping mode, the lifecycle state, and
the status of the motion gate, which ends a mission after an emergency stop.
Outputs: ``/homemy/mission/status_json`` (latched) for the app and
``/homemy/mission/drive_active`` (latched Bool) for the motion gate. Drive
goals go to Nav2 (``navigate_to_pose``) with the recovery-free tree, and near
a table to ``table_leave`` and ``table_approach`` of homemy_l2; the motion gate
decides whether their commands reach the drive.
"""

from __future__ import annotations

import json
import math
import signal
import time
from typing import Optional

import rclpy
from action_msgs.msg import GoalStatus
from action_msgs.srv import CancelGoal
from nav2_msgs.action import DockRobot, NavigateToPose, UndockRobot
from rclpy.action import ActionClient
from rclpy.clock import Clock, ClockType
from rclpy.experimental import EventsExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool, String

from homemy_mission.mission_core import (
    AHEAD,
    APPROACH,
    ARM_HINTS,
    ASKEW_HINT,
    BLOCKED,
    CANNOT_STOP,
    CANNOT_STOP_HINT,
    DOOR_PATH_SILENT,
    DRIVE,
    DRIVE_HINT,
    ENDING,
    FAILED_HINTS,
    HINTS,
    LEAVE,
    MISSING_INPUT_HINT,
    NOBODY,
    NO_PROGRESS,
    NO_PROGRESS_S,
    NO_WAY,
    NO_WAY_HINT,
    PERSON_HINT,
    PHASE_WAITING_RETRY,
    PMU_HINT,
    PMU_NOT_ENABLED,
    ORDER_LOST_HINT,
    PROGRAM_HINT,
    REJECTED_HINT,
    SAME_FAULT_S,
    STATE_CANCELED,
    STATE_SUCCEEDED,
    STILL_AHEAD_HINT,
    STOPPED_HINTS,
    TABLE_NEVER_AGAIN,
    TABLE_LEAVE_FAILED,
    TABLE_NOT_REACHED,
    TABLE_PASSES,
    TABLE_RESULTS,
    WAITS_FOR_A_WAY_HINT,
    WAITS_FOR_IT_HINT,
    CommandError,
    Mission,
    MissionPolicy,
    Preconditions,
    ended_by,
    idle_dict,
    latch_waits_for,
    parse_command,
    start_block_reason,
)
from homemy_mission.room_goal import decode_semantic_map_status, resolve_room_goal, semantic_snapshot_is_fresh

LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
COMMANDS = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
READY_STATES = {"READY", "READY_LIMITED"}  # to start; a running mission ends only on FAULT or SHUTTING_DOWN
ORDER_KNOWN_S = 0.3         # until everybody has heard that an order is active: the table actions refuse goals before
PUT_RIGHT_S = 5.0           # so long after the last trusted position an order is still accepted, and waits: it is just being put right
PROGRAM_S = 30.0            # so long a program may take to come back after a crash. That of the tables still knows then whether the
                            # robot stands at one
ANSWER_S = 3.0              # so long it may take at first to say whether it takes on a goal, and then each time as long as it has not answered
                            # so far. Asked again sooner than it can answer, a slow computer was always one answer behind, and the order
                            # never began (GitHub, 2026-12-29)
LEAVE_S = 90.0              # it waits so long for somebody behind the robot
ASK_AGAIN_S = 5.0           # after so long without a word from the program that has the goal, it is asked for the result once more
SILENT_S = LEAVE_S + 30.0   # after so long the goal counts as lost; on the way from a table nothing is said before the result


class MissionManager(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("mission_manager", **node_options)
        declare = self.declare_parameter
        declare("command_topic", "/homemy/mission/command_json")
        declare("status_topic", "/homemy/mission/status_json")
        declare("drive_active_topic", "/homemy/mission/drive_active")
        declare("room_status_topic", "/homemy/room_manager/status_json")
        declare("localization_status_topic", "/homemy/localization/status_json")
        declare("localization_ready_topic", "/homemy/localization/ready")
        declare("steers_by_edge_topic", "/table_approach/steers")
        declare("mapping_active_topic", "/homemy/mapping_mode/active")
        declare("door_path_status_topic", "/homemy/door_path/status_json")
        declare("lifecycle_state_topic", "/homemy/lifecycle/state")
        declare("motion_gate_status_topic", "/homemy/motion_gate/status_json")
        declare("stop_latch_state_topic", "/stop_latch/state")          # of the L2; without it nobody publishes there
        declare("navigate_action", "/navigate_to_pose")
        declare("table_approach_action", "/table_approach")             # of homemy_l2; without it there are no tables
        declare("table_leave_action", "/table_leave")
        declare("look_again_topic", "/homemy/localization/look_again")
        declare("bt_xml", "")
        declare("max_attempts", 3)
        declare("retry_wait_s", 3.0)
        declare("localization_grace_s", 30.0)
        declare("protection_grace_s", 180.0)
        declare("max_pauses", 10)
        declare("shut_grace_s", 120.0)
        declare("room_status_timeout_s", 6.0)
        declare("input_timeout_s", 3.0)
        declare("status_period_s", 0.5)

        def value(name):
            return self.get_parameter(name).value

        self.policy = MissionPolicy(int(value("max_attempts")), float(value("retry_wait_s")),
                                    float(value("localization_grace_s")), float(value("protection_grace_s")),
                                    int(value("max_pauses")), float(value("shut_grace_s")))
        self.bt_xml = str(value("bt_xml"))
        self.room_timeout = float(value("room_status_timeout_s"))
        self.input_timeout = float(value("input_timeout_s"))
        self.status_period = float(value("status_period_s"))

        self.mission: Optional[Mission] = None
        self.goal_handle = None
        self.goal_future = None
        self.goal_epoch = 0
        self.heard_at = self.asked_at = 0.0             # when the program that has the goal last said something, and was asked
        self.unanswered_since: Optional[float] = None   # since when nobody has answered to a goal
        self.room_status_raw: Optional[str] = None
        self.room_status_at: Optional[float] = None
        self.localization_fp: Optional[str] = None
        self.localization_at: Optional[float] = None
        self.steers_by_edge_at: Optional[float] = None
        self.trusted_at: Optional[float] = None                 # when the position was trusted last
        self.ready: Optional[bool] = None
        self.ready_at: Optional[float] = None
        self.mapping_active: Optional[bool] = None
        self.mapping_at: Optional[float] = None
        self.lifecycle: Optional[str] = None
        self.lifecycle_at: Optional[float] = None
        self.gate_reasons: list = []        # why the motion gate is closed
        self.gate_at: Optional[float] = None
        self.waits_for = ""                 # what keeps the robot from driving on, from door_path
        self.hindered = ""                  # what ended the last attempt: "no way" or "ahead"
        self.in_the_way = False             # whether the stop latch of the L2 waits for a clear way
        self.in_the_way_at = -math.inf      # when it last did, or the motion gate was closed because of something near
        self.missing, self.person_needed = "", False        # what the stop latch of the L2 waits for
        self.last_status = None
        self.last_status_at = 0.0

        self.nav = ActionClient(self, NavigateToPose, str(value("navigate_action")))
        self.leave = ActionClient(self, UndockRobot, str(value("table_leave_action")))
        self.approach = ActionClient(self, DockRobot, str(value("table_approach_action")))
        self.with_tables = False            # the table program has been there since the start of this one
        # If this program has crashed, its goals still run, and nobody else ends them. Nav2 would steer against the way from a table.
        self.leftovers = [self.create_client(CancelGoal, f"{str(value(name))}/_action/cancel_goal")
                          for name in ("navigate_action", "table_leave_action", "table_approach_action")]
        self.order_lost = False
        self.status_pub = self.create_publisher(String, str(value("status_topic")), LATCHED)
        self.active_pub = self.create_publisher(Bool, str(value("drive_active_topic")), LATCHED)
        self.look_again_pub = self.create_publisher(String, str(value("look_again_topic")), 10)
        self.create_subscription(String, str(value("command_topic")), self._on_command, COMMANDS)
        self.create_subscription(String, str(value("room_status_topic")), self._on_rooms, LATCHED)
        self.create_subscription(String, str(value("localization_status_topic")), self._on_localization, LATCHED)
        self.create_subscription(Bool, str(value("localization_ready_topic")), self._on_ready, 10)
        self.create_subscription(Bool, str(value("steers_by_edge_topic")), self._on_steers, 10)
        self.create_subscription(Bool, str(value("mapping_active_topic")), self._on_mapping, LATCHED)
        self.create_subscription(String, str(value("lifecycle_state_topic")), self._on_lifecycle, LATCHED)
        self.create_subscription(String, str(value("motion_gate_status_topic")), self._on_motion_gate, LATCHED)
        self.create_subscription(String, str(value("door_path_status_topic")), self._on_door_path, LATCHED)
        self.create_subscription(String, str(value("stop_latch_state_topic")), self._on_stop_latch, LATCHED)
        self.create_timer(0.1, self._tick, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self._publish(force=True)

    # ------------------------------------------------------------ inputs

    def _on_rooms(self, message: String) -> None:
        self.room_status_raw = message.data
        self.room_status_at = time.monotonic()

    def _on_localization(self, message: String) -> None:
        try:
            status = json.loads(message.data)
            fingerprint = (status.get("map") or {}).get("fingerprint") if status.get("mode") == "navigation" else None
            self.localization_fp = fingerprint if isinstance(fingerprint, str) else None
            self.localization_at = time.monotonic()
        except (ValueError, AttributeError):
            self.localization_fp = None

    def _on_ready(self, message: Bool) -> None:
        self.ready, self.ready_at = bool(message.data), time.monotonic()

    def _position_trusted(self) -> bool:
        if self.ready and self._fresh(self.ready_at, 1.0):
            self.trusted_at = self.ready_at
            return True
        return False

    def _on_steers(self, message: Bool) -> None:
        self.steers_by_edge_at = time.monotonic() if message.data else None

    def _at_a_table(self) -> bool:
        """The last order has brought it there, or nearly. Going away from it is always the first step, and that needs no position on the
        map: in front of an open cupboard it may be trusted no longer (found by the L2 session, simulation, 2026-12-27)."""

        return self.mission is not None and self.mission.step == APPROACH

    def _on_mapping(self, message: Bool) -> None:
        self.mapping_active, self.mapping_at = bool(message.data), time.monotonic()

    def _on_lifecycle(self, message: String) -> None:
        self.lifecycle, self.lifecycle_at = message.data.strip().upper(), time.monotonic()

    def _on_motion_gate(self, message: String) -> None:
        try:
            self.gate_reasons = [str(reason) for reason in json.loads(message.data)["reasons"]]
        except (ValueError, KeyError, TypeError):
            return
        self.gate_at = time.monotonic()
        if BLOCKED & set(self.gate_reasons):
            self.in_the_way_at = self.gate_at
        if (result := ended_by(self.gate_reasons)) is not None:
            self._cancel(result)

    def _drive_missing(self) -> bool:
        return any(reason in self.gate_reasons for reason in ("drive_not_ready", PMU_NOT_ENABLED))

    def _arm_missing(self) -> Optional[str]:
        return next((reason for reason in ARM_HINTS if reason in self.gate_reasons), None)

    def _on_door_path(self, message: String) -> None:
        try:
            waits_for = json.loads(message.data).get("waiting")
        except (ValueError, AttributeError):
            return
        self.waits_for = waits_for if isinstance(waits_for, str) else ""
        if self.waits_for in ENDING and self.mission is not None and self.mission.running:
            self._cancel(ENDING[self.waits_for], failed=True)

    def _on_stop_latch(self, message: String) -> None:
        if self.in_the_way:
            self.in_the_way_at = time.monotonic()
        self.missing, self.person_needed, self.in_the_way = latch_waits_for(message.data)
        if self.mission is not None and self.mission.running:
            self.mission.protection(self.missing, time.monotonic())     # at once: a short gap is over before the next tick

    def _fresh(self, at: Optional[float], timeout: Optional[float] = None) -> bool:
        return at is not None and 0 <= time.monotonic() - at <= (timeout or self.input_timeout)

    def _snapshot(self):
        if self.room_status_raw is None or not semantic_snapshot_is_fresh(
                self.room_status_at, time.monotonic(), self.room_timeout):
            return None, "room overlay status missing or stale"
        return decode_semantic_map_status(self.room_status_raw)

    def _preconditions(self) -> Preconditions:
        snapshot, _ = self._snapshot()
        return Preconditions(
            mapping_active=bool(self.mapping_active) or not self._fresh(self.mapping_at),
            emergency_stop=ended_by(self.gate_reasons) is not None,
            drive_ready=not self._drive_missing(),
            lifecycle_ready=(self._fresh(self.lifecycle_at) and self.lifecycle in READY_STATES
                             and self._fresh(self.gate_at)),        # without the gate nothing drives
            localization_ready=self._position_trusted() or self._fresh(self.trusted_at, PUT_RIGHT_S) or self._at_a_table(),
            localization_map_fingerprint=self.localization_fp if self._fresh(self.localization_at) else None,
            rooms_map_fingerprint=None if snapshot is None else snapshot.fingerprint,
            navigation_available=self.nav.server_is_ready(),
        )

    # ------------------------------------------------------------ commands

    def _on_command(self, message: String) -> None:
        try:
            command = parse_command(message.data)
        except CommandError as error:
            self._publish(force=True, event="command_result", ok=False, request_id=error.request_id,
                          message=f"Befehl abgelehnt: {error}")
            return
        if command.command == "cancel":
            self._cancel("app_cancel")
            self._publish(force=True, event="cancel_result", ok=True, request_id=command.request_id,
                          message="Auftrag abgebrochen." if self.mission is not None else "Kein Auftrag aktiv.")
            return
        running, result = self.mission is not None and self.mission.running, command.command + "_result"
        reason = start_block_reason(running, self._preconditions())
        if reason is None and command.table is not None and not self.approach.server_is_ready():
            reason = "table_unavailable"
        if reason is not None:
            self._publish(force=True, event=result, ok=False, request_id=command.request_id,
                          message=f"Fahrt nicht möglich: {reason}", block_reason=reason)
            return
        snapshot, error = self._snapshot()
        goal, error = (None, error) if snapshot is None else resolve_room_goal(
            snapshot, room_name=command.room_name, room_id=command.room_id)
        if goal is None:
            self._publish(force=True, event=result, ok=False, request_id=command.request_id,
                          message=f"Raum nicht anfahrbar: {error}", block_reason="room_invalid")
            return
        now = time.monotonic()
        self.mission = Mission(goal.room_id, goal.room_name, command.start or (goal.x, goal.y, goal.yaw), self.policy, now, command.table)
        self.mission.retry_at = now + ORDER_KNOWN_S * self.leave.server_is_ready()
        self.mission.note(now, f"{command.command} {goal.room_name}")
        self.unanswered_since = None
        self.active_pub.publish(Bool(data=True))            # at once: the table actions need to know it
        self._publish(force=True, event=result, ok=True, request_id=command.request_id,
                      message=f"Fahrt zu {goal.room_name} gestartet.")

    # ------------------------------------------------------------ Nav2 and the table

    def _on_map(self, pose, x: float, y: float, yaw: float = 0.0):
        pose.header.frame_id = "map"
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.pose.position.x, pose.pose.position.y = float(x), float(y)
        pose.pose.orientation.z, pose.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        return pose

    def _next_goal(self, now: float) -> None:
        mission = self.mission
        if self.unanswered_since is None:
            self.unanswered_since = now
        waited = now - self.unanswered_since
        if waited > PROGRAM_S:
            self._cancel(NOBODY[mission.step], failed=True)
            return
        once_more = now + max(ANSWER_S, self.policy.retry_wait_s, min(waited, PROGRAM_S - waited))
        mission.retry_at = once_more                            # only if nobody answers at all
        if mission.step == LEAVE and not self.leave.server_is_ready():
            if self.with_tables:                                # it may stand at one, and turning there would touch it
                mission.retry_at = now
                return
            mission.step_done(now)                              # nobody here has ever driven to a table
            mission.retry_at = once_more
        self._send_goal()

    def _send_goal(self) -> None:
        mission = self.mission
        if mission.step == LEAVE:
            client, goal = self.leave, UndockRobot.Goal(max_undocking_time=LEAVE_S)
        elif mission.step == APPROACH:
            x, y, height, arm = mission.table
            client, goal = self.approach, DockRobot.Goal(use_dock_id=False, navigate_to_staging_pose=False, dock_type=arm)
            self._on_map(goal.dock_pose, x, y)
            goal.dock_pose.pose.position.z = height         # in a shelf this says which board
        else:
            client, goal = self.nav, NavigateToPose.Goal(behavior_tree=self.bt_xml)
            self._on_map(goal.pose, *mission.goal)
        self.hindered = ""
        self.goal_epoch += 1
        epoch = self.goal_epoch
        self.goal_handle = None
        self.goal_future = client.send_goal_async(goal, feedback_callback=lambda f: self._on_feedback(epoch, f))
        self.goal_future.add_done_callback(lambda future: self._on_goal_response(epoch, future))

    def _on_goal_response(self, epoch: int, future) -> None:
        handle = future.result()
        if epoch != self.goal_epoch or self.mission is None:
            if handle is not None and handle.accepted:
                handle.cancel_goal_async()          # the order had ended before Nav2 answered
            return
        now = time.monotonic()
        self.unanswered_since = None
        if handle is None or not handle.accepted:
            if self.mission.running:
                self.mission.drive_failed(now, "goal_rejected")
            return
        self.goal_handle = handle
        if not self.mission.running:
            handle.cancel_goal_async()
            return
        self.mission.driving(now)
        self.heard_at = now
        self._ask(now)

    def _ask(self, now: float) -> None:
        epoch, self.asked_at = self.goal_epoch, now
        self.goal_handle.get_result_async().add_done_callback(lambda future: self._on_result(epoch, future))

    def _listen(self, now: float) -> None:
        """A program that crashed comes back without its goal, and nobody says so: an order to a table ran for ever then (found by
        the L2 session, 2026-12-26). Asked for the result once more, the new one answers that it does not know the goal."""

        if self.goal_handle is None:
            return
        if now - self.heard_at > SILENT_S:
            self._lost(now, "says nothing any more")
        elif now - max(self.heard_at, self.asked_at) > ASK_AGAIN_S:
            self._ask(now)

    def _lost(self, now: float, why: str) -> None:
        mission = self.mission
        if self.goal_handle is not None:
            self.goal_handle.cancel_goal_async()                # perhaps it only was too busy to answer
        self.goal_handle = None
        self.goal_epoch += 1
        mission.note(now, f"the program for {mission.step} {why}")
        if mission.step == APPROACH:
            mission.start_over(now, TABLE_NOT_REACHED)
        else:
            mission.drive_failed(now, NOBODY[mission.step])
        self._publish(force=True)

    def _on_feedback(self, epoch: int, feedback) -> None:
        if epoch == self.goal_epoch and self.mission is not None and self.mission.running:
            self.heard_at = time.monotonic()
            distance = getattr(feedback.feedback, "distance_remaining", math.nan)       # the table actions have none
            if math.isfinite(distance) and distance > 0.0:              # 0: Nav2 has no path yet
                self.mission.distance_remaining_m = float(distance)

    def _on_result(self, epoch: int, future) -> None:
        if epoch != self.goal_epoch or self.mission is None:
            return
        self.goal_handle = None
        self.goal_epoch += 1                                    # asked more than once it answers more than once
        result = future.result()
        now = time.monotonic()
        if not self.mission.running:
            return
        status = None if result is None else result.status
        if status == GoalStatus.STATUS_UNKNOWN:
            self._lost(now, "does not know the goal any more")
            return
        code = getattr(getattr(result, "result", None), "error_code", 0)
        ahead = code in AHEAD or code == NO_PROGRESS and (self.in_the_way or now - self.in_the_way_at < SAME_FAULT_S)
        if self.mission.step == DRIVE and status != GoalStatus.STATUS_CANCELED:
            self.hindered = "no way" if code in NO_WAY else "ahead" if ahead else ""
        if status == GoalStatus.STATUS_SUCCEEDED:
            self.mission.step_done(now, f"broke off at the goal:{code}" if code else "")
        elif status == GoalStatus.STATUS_CANCELED:
            self.mission.cancel(now, "navigation_canceled")
        elif self.mission.step == APPROACH:                     # it has tried three times by itself
            self.mission.note(now, getattr(result.result, "error_msg", ""))
            passes = code in TABLE_PASSES or code not in TABLE_NEVER_AGAIN and self.mission.in_a_gap(now)
            (self.mission.start_over if passes else self.mission.fail)(now, TABLE_RESULTS.get(code, TABLE_NOT_REACHED))
        elif self.mission.step == LEAVE:
            self.mission.drive_failed(now, TABLE_LEAVE_FAILED)
        else:
            self.mission.drive_failed(now, f"navigation_failed:{code}", shut=bool(self.hindered),
                                      held_up_for=NO_PROGRESS_S if code == NO_PROGRESS else 0.0)
        if self.hindered and self.mission.running and self.mission.phase == PHASE_WAITING_RETRY:
            # Perhaps nothing is there. The position had been corrected by 6 cm in a door of 68 cm: its posts were on the costmap
            # twice, 54 cm apart, and three attempts failed from a place where the robot could not see that (simulation,
            # 2026-12-24). So before the next attempt it looks where it is and what is really there. At the goal as well: there it
            # stayed 48 degrees askew because of somebody who had gone (2026-12-25).
            self.look_again_pub.publish(String(data=self.hindered))
            self.mission.note(now, self.hindered + ": looks again where it is and what is there")
        self._publish(force=True)

    def _cancel(self, reason: str, failed: bool = False) -> None:
        if self.mission is None or not self.mission.running:
            return
        if failed:
            self.mission.fail(time.monotonic(), reason)
        else:
            self.mission.cancel(time.monotonic(), reason)
        if self.goal_handle is not None:
            self.goal_handle.cancel_goal_async()
        self.goal_handle = None                                 # else the next order would ask it for its result
        self.goal_epoch += 1  # late callbacks of the old goal are ignored

    # ------------------------------------------------------------ loop

    def _tick(self) -> None:
        now = time.monotonic()
        mission = self.mission
        self.with_tables = self.with_tables or self.leave.server_is_ready()
        if self.goal_epoch:
            self.leftovers = []                                 # from now on the goals are its own
        for client in [client for client in self.leftovers if client.service_is_ready()]:
            client.call_async(CancelGoal.Request()).add_done_callback(self._on_leftovers)       # without an id: all of them
            self.leftovers.remove(client)
        if mission is not None and mission.running:
            if self.mapping_active:
                self._cancel("mapping_started")
            elif self._fresh(self.lifecycle_at) and self.lifecycle in {"FAULT", "SHUTTING_DOWN"}:
                self._cancel("lifecycle_" + self.lifecycle.lower(), failed=True)
            # Without the drive there is no odometry, and nobody can say where the robot is.
            elif not self._drive_missing() and mission.localization(
                    self._position_trusted(), now, self._fresh(self.steers_by_edge_at, 1.0)):
                self._cancel("localization_lost", failed=True)
            elif mission.protection("the drive" if self._drive_missing() else self.missing or self._arm_missing() or "", now):
                self._cancel("drive_lost" if self._drive_missing() else "protection_lost" if self.missing else "arms_lost", failed=True)
            elif mission.goal_due(now):
                self._next_goal(now)
            else:
                self._listen(now)
        self.active_pub.publish(Bool(data=bool(mission is not None and mission.running)))
        self._publish()

    def _on_leftovers(self, future) -> None:
        if future.result() is not None and future.result().goals_canceling:
            self.order_lost = True              # the app would only say that there is no order

    def _hint(self, running: bool) -> Optional[str]:
        """Why the robot does not get on, or did not, for people."""

        if self.mission is None:
            return ORDER_LOST_HINT if self.order_lost else None
        if self.mission.state == STATE_SUCCEEDED:
            return ASKEW_HINT if self.mission.askew else None
        if self.mission.state == STATE_CANCELED:
            return STOPPED_HINTS.get(self.mission.result)
        if not running and self.mission.result in FAILED_HINTS:
            return FAILED_HINTS[self.mission.result]
        if not running and self.mission.result == "goal_rejected":
            return REJECTED_HINT
        if running and self._drive_missing():
            if CANNOT_STOP in self.gate_reasons:
                return CANNOT_STOP_HINT
            return PMU_HINT if PMU_NOT_ENABLED in self.gate_reasons else DRIVE_HINT
        if running and self.missing:
            return MISSING_INPUT_HINT
        if running and (arm := self._arm_missing()):
            return ARM_HINTS[arm]
        if self.person_needed:
            return PERSON_HINT
        if running and (DOOR_PATH_SILENT in self.gate_reasons
                        or self.unanswered_since is not None and time.monotonic() - self.unanswered_since > self.policy.retry_wait_s):
            return PROGRAM_HINT
        if not running and self.mission.result in ENDING.values():
            return next(HINTS[why] for why, result in ENDING.items() if result == self.mission.result)
        if self.hindered:
            waiting, failed = {"no way": (WAITS_FOR_A_WAY_HINT, NO_WAY_HINT), "ahead": (WAITS_FOR_IT_HINT, STILL_AHEAD_HINT)}[self.hindered]
            return waiting if running else failed
        return None if running and self.waits_for in ENDING else HINTS.get(self.waits_for)          # that was the mission before

    def _publish(self, force: bool = False, event: str = "status", ok: bool = True,
                 request_id: Optional[str] = None, message: str = "", block_reason: Optional[str] = None) -> None:
        now = time.monotonic()
        mission = self.mission.as_dict() if self.mission is not None else idle_dict()
        running = self.mission is not None and self.mission.running
        current_block, hint = start_block_reason(running, self._preconditions()), self._hint(running)
        view = (json.dumps(mission, sort_keys=True), current_block, hint)
        if not force and view == self.last_status and now - self.last_status_at < self.status_period:
            return
        self.last_status, self.last_status_at = view, now
        if not message:
            message = {
                "idle": "Kein Auftrag.",
                "running": "Auftrag läuft.",
                "succeeded": "Ziel erreicht.",
                "failed": "Auftrag nicht erfüllt.",
                "canceled": "Auftrag abgebrochen.",
            }[mission["state"]]
            if hint:
                message += " " + hint
        payload = {
            "schema_version": 1,
            "event": event,
            "ok": ok,
            "request_id": request_id,
            "message": message,
            "hint": hint,
            "mission": mission,
            "start_block_reason": current_block if block_reason is None else block_reason,
            "time": time.time(),
        }
        self.status_pub.publish(String(data=json.dumps(payload, ensure_ascii=False, allow_nan=False)))


def main(args=None) -> None:
    rclpy.init(args=args)
    node = MissionManager()
    try:
        rclpy.spin(node, EventsExecutor())
    except KeyboardInterrupt:
        pass
    finally:
        signal.alarm(10)            # not gone by then? Linux ends it, so that it starts anew (docs/decisions/2026-12-27-cheaper-waiting.md)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
