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
    ARMS,
    ARM_HINTS,
    ARM_STEPS,
    ASKEW_HINT,
    BETWEEN_THE_POSTS,
    BLOCKED,
    CANNOT_STOP,
    CANNOT_STOP_HINT,
    DOOR_PATH_SILENT,
    DRIVE,
    DRIVE_HINT,
    ENDING,
    EVERYWHERE,
    FAILED_HINTS,
    GO_ON,
    HINTS,
    LEAVE,
    LOOKS_HINT,
    MISSING_INPUT_HINT,
    NOBODY,
    NO_PROGRESS,
    NO_PROGRESS_S,
    NO_WAY,
    NO_WAY_HINT,
    ORDER_LOST_HINT,
    PERSON_HINT,
    PHASE_WAITING_RETRY,
    PMU_HINT,
    PMU_NOT_ENABLED,
    POSE,
    PROGRAM_HINT,
    PUT,
    REJECTED_HINT,
    SAME_FAULT_S,
    STAND,
    STATE_CANCELED,
    STATE_SUCCEEDED,
    STILL_AHEAD_HINT,
    STOPPED_HINTS,
    STRAIGHT_BACK,
    TABLE_LEAVE_FAILED,
    TABLE_NEVER_AGAIN,
    TABLE_NOT_REACHED,
    TABLE_PASSES,
    TABLE_RESULTS,
    TAKE,
    TOO_CLOSE_HINT,
    TOO_CLOSE_TO_SEE,
    WAITS_FOR_A_WAY_HINT,
    WAITS_FOR_IT_HINT,
    CommandError,
    Mission,
    MissionPolicy,
    Place,
    Preconditions,
    ended_by,
    idle_dict,
    latch_waits_for,
    parse_command,
    start_block_reason,
)
from homemy_mission.room_goal import decode_semantic_map_status, resolve_room_goal, semantic_snapshot_is_fresh

try:
    from roboterarm_interfaces.action import Abstellen, Haltung, Holen
except ImportError:                     # no arm here (integration/arm): then this program knows rooms and tables
    Abstellen = Haltung = Holen = None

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
LOOK_S = 25.0               # so long it may take to turn and look somewhere: half a turn takes 16 s
ASK_AGAIN_S = 5.0           # after so long without a word from the program that has the goal, it is asked for the result once more
ARM_SILENT_S = 8.0          # an arm at work says something every second (arm repository, contracts/auftrag.md)
ARM_MOVED_S = 3.0           # and so long it has to say that the robot may not drive like this. It may just have begun to look what it does itself
ARM_DRIVES = {"stehen": STAND, "zurueck": STRAIGHT_BACK, "ueberall": EVERYWHERE}
ARM_SEES_M = 1.5            # across a table 1 m deep and 0.6 m to the side: further from the robot's middle the camera in the hand sees nothing
TO_PUT_DOWN = "{} abstellen"            # dock_type for /table_approach: 42 cm before the edge instead of 28, for what the hand holds has to go over it
SILENT_S = LEAVE_S + 30.0   # after so long the goal counts as lost; on the way from a table nothing is said before the result


class Arm:
    """The three actions of one arm, and what it says about itself (arm repository, contracts/auftrag.md)."""

    def __init__(self, node: Node, prefix: str) -> None:
        self.clients = {step: ActionClient(node, kind, f"{prefix}/arm/{name}")
                        for step, kind, name in ((TAKE, Holen, "holen"), (PUT, Abstellen, "abstellen"), (POSE, Haltung, "haltung")) if kind}
        self.state, self.heard_at, self.goes_down = {}, -math.inf, False
        node.create_subscription(String, f"{prefix}/arm/auftrag", self.on_state, LATCHED)
        node.create_subscription(String, f"{prefix}/arm/waechter", self.on_guard, LATCHED)

    def on_state(self, message: String) -> None:
        try:
            state = json.loads(message.data)
        except ValueError:
            state = None
        self.state, self.heard_at = (state, time.monotonic()) if isinstance(state, dict) else ({}, -math.inf)

    def on_guard(self, message: String) -> None:
        try:
            self.goes_down = json.loads(message.data).get("zustand") == "senkt"     # it lays itself down (arm repository, contracts/zustaende.md)
        except (ValueError, AttributeError):
            pass

    @property
    def present(self) -> bool:
        return bool(self.clients) and self.clients[TAKE].server_is_ready() and time.monotonic() - self.heard_at < ARM_SILENT_S

    @property
    def holds(self) -> bool:
        return self.state.get("in_der_hand") is True

    @property
    def drives(self) -> int:
        return ARM_DRIVES.get(self.state.get("fahren"), STAND)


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
        declare("arm_prefixes", ["/arm_rechts", "/arm_links"])          # in the order of ARMS
        declare("look_again_topic", "/homemy/localization/look_again")
        declare("to_a_table_topic", "/homemy/mission/to_a_table")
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
        self.with_l2 = False                # its stop latch has said something: then there is one
        self.between_the_posts = False      # of a narrow door, says door_path
        self.looks_since: Optional[float] = None    # the present goal is only to turn and look there
        self.arm_moved_at: Optional[float] = None   # since when an arm has left its pose for driving, on the way
        self.in_the_way = False             # whether the stop latch of the L2 waits for a clear way
        self.in_the_way_at = -math.inf      # when it last did, or the motion gate was closed because of something near
        self.missing, self.person_needed = "", False        # what the stop latch of the L2 waits for
        self.too_close = False              # and it needs that person because the robot stands too close to something to see it
        self.last_status = None
        self.last_status_at = 0.0

        self.nav = ActionClient(self, NavigateToPose, str(value("navigate_action")))
        self.leave = ActionClient(self, UndockRobot, str(value("table_leave_action")))
        self.approach = ActionClient(self, DockRobot, str(value("table_approach_action")))
        self.arms = {name: Arm(self, str(prefix).rstrip("/")) for name, prefix in zip(ARMS, value("arm_prefixes"))}
        self.pose: Optional[tuple] = None               # x, y, yaw on the map while the position is trusted
        self.with_tables = False            # the table program has been there since the start of this one
        # If this program has crashed, its goals still run, and nobody else ends them. Nav2 would steer against the way from a table.
        self.leftovers = [self.create_client(CancelGoal, f"{str(value(name))}/_action/cancel_goal")
                          for name in ("navigate_action", "table_leave_action", "table_approach_action")]
        self.order_lost = False
        self.status_pub = self.create_publisher(String, str(value("status_topic")), LATCHED)
        self.active_pub = self.create_publisher(Bool, str(value("drive_active_topic")), LATCHED)
        self.look_again_pub = self.create_publisher(String, str(value("look_again_topic")), 10)
        self.to_a_table_pub = self.create_publisher(Bool, str(value("to_a_table_topic")), LATCHED)         # door_path comes closer to such a goal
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
            pose = status.get("pose")
            self.pose = tuple(float(pose[name]) for name in ("x", "y", "yaw")) if isinstance(pose, dict) else None
        except (ValueError, AttributeError, KeyError, TypeError):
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
        """While an arm works it stands elsewhere, and with something just lifted the robot goes straight back from the table."""

        if self.mission is not None and self.mission.running and self.mission.arm and self.mission.step != DRIVE:
            return None
        return next((reason for reason in ARM_HINTS if reason in self.gate_reasons), None)

    def _on_door_path(self, message: String) -> None:
        try:
            said = json.loads(message.data)
            waits_for, controller = said.get("waiting"), said.get("controller")
        except (ValueError, AttributeError):
            return
        self.waits_for = waits_for if isinstance(waits_for, str) else ""
        self.between_the_posts = controller in BETWEEN_THE_POSTS
        if self.waits_for in ENDING and self.mission is not None and self.mission.running:
            self._cancel(ENDING[self.waits_for], failed=True)

    def _on_stop_latch(self, message: String) -> None:
        if self.in_the_way:
            self.in_the_way_at = time.monotonic()
        self.with_l2 = True
        self.missing, self.person_needed, self.in_the_way = latch_waits_for(message.data)
        self.too_close = TOO_CLOSE_TO_SEE in message.data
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
        if reason is None and command.thing is not None:
            arm = self.arms[command.table[3]]
            reason = "arm_unavailable" if not arm.present else "hand_full" if arm.holds else None
        if reason is not None:
            self._publish(force=True, event=result, ok=False, request_id=command.request_id,
                          message=f"Fahrt nicht möglich: {reason}", block_reason=reason)
            return
        snapshot, error = self._snapshot()
        goal, error = (None, error) if snapshot is None else resolve_room_goal(
            snapshot, room_name=command.room_name, room_id=command.room_id)
        then = None
        if goal is not None and command.to is not None:
            then, error = resolve_room_goal(snapshot, room_name=command.to.room_name, room_id=command.to.room_id)
            goal = goal if then is not None else None
        if goal is None:
            self._publish(force=True, event=result, ok=False, request_id=command.request_id,
                          message=f"Raum nicht anfahrbar: {error}", block_reason="room_invalid")
            return
        now = time.monotonic()
        self.mission = Mission(goal.room_id, goal.room_name, command.start or (goal.x, goal.y, goal.yaw), self.policy, now, command.table)
        if command.thing is not None:
            self.mission.thing, self.mission.arm = command.thing, command.table[3]
            self.mission.then = Place(then.room_id, then.room_name, command.to.start or (then.x, then.y, then.yaw), command.to.table)
        else:                                               # an arm that an order before has left in the way
            self.mission.arm = next((name for name, arm in self.arms.items() if arm.present and arm.drives < EVERYWHERE), "")
        if self.mission.arm:
            self.mission.drives = self.arms[self.mission.arm].drives
        self.mission.retry_at = now + ORDER_KNOWN_S * self.leave.server_is_ready()
        self.mission.note(now, f"{command.command} {goal.room_name}")
        self.unanswered_since = None
        self.active_pub.publish(Bool(data=True))            # at once: the table actions need to know it
        self._publish(force=True, event=result, ok=True, request_id=command.request_id,
                      message=f"Fahrt zu {goal.room_name} gestartet." if then is None else
                      f"HomeMY holt {command.thing[0] or 'etwas'} aus {goal.room_name} und bringt es nach {then.room_name}.")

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
        if mission.needs_the_arm() or mission.step in ARM_STEPS:
            arm = self.arms[mission.arm]
            # It has crashed in the middle of it, and what it was to do is done all the same. It says so itself as soon as it is back.
            if arm.present and mission.once_more and arm.drives > STAND and arm.holds is (mission.step == TAKE) and mission.step != POSE:
                mission.arm_done(now, True, "gegriffen" if mission.step == TAKE else "abgestellt", "", GO_ON, arm.drives)
                return
        elif mission.step == LEAVE and not self.leave.server_is_ready():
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
        elif mission.step in ARM_STEPS:
            client, goal = self.arms[mission.arm].clients[mission.step], self._arm_goal(mission)
        elif mission.step == APPROACH:
            x, y, height, arm = mission.table
            client, goal = self.approach, DockRobot.Goal(use_dock_id=False, navigate_to_staging_pose=False,
                                                         dock_type=TO_PUT_DOWN.format(arm) if mission.brings else arm)
            self._on_map(goal.dock_pose, x, y)
            goal.dock_pose.pose.position.z = height         # in a shelf this says which board
        else:
            client, goal = self.nav, NavigateToPose.Goal(behavior_tree=self.bt_xml)
            self.to_a_table_pub.publish(Bool(data=mission.table is not None))
            looks = mission.looks_to is not None and self.pose is not None
            self._on_map(goal.pose, *((*self.pose[:2], mission.looks_to) if looks else mission.goal))
            self.looks_since = time.monotonic() if looks else None
        if self.looks_since is None or mission.step != DRIVE:
            self.hindered, self.looks_since = "", None
        self.goal_epoch += 1
        epoch = self.goal_epoch
        self.goal_handle = None
        self.goal_future = client.send_goal_async(goal, feedback_callback=lambda f: self._on_feedback(epoch, f))
        self.goal_future.add_done_callback(lambda future: self._on_goal_response(epoch, future))

    def _arm_goal(self, mission: Mission):
        """TAKE: where the thing stands, on the map; the arm looks 5 cm around that. PUT: there if somebody has said how high that table is, or
        the best free place in front of the arm."""

        if mission.step == POSE:
            return Haltung.Goal(haltung="fahren")
        goal = Holen.Goal(gegenstand=mission.thing[0], form=mission.thing[1]) if mission.step == TAKE else Abstellen.Goal()
        x, y, height, _ = mission.table
        if height > 0.0 and not (mission.step == PUT and mission.anywhere):
            goal.ort.header.frame_id = "map"
            goal.ort.point.x, goal.ort.point.y, goal.ort.point.z = x, y, height
        return goal

    def _seen_at(self, place) -> Optional[tuple]:
        """x, y, z on the map of what the arm has measured from here (base_footprint), before the robot drives away."""

        if place.header.frame_id not in ("map", "base_footprint") or self.pose is None:
            return None
        x, y, yaw = self.pose
        seen = place.point.x, place.point.y
        if place.header.frame_id == "base_footprint":
            c, s = math.cos(yaw), math.sin(yaw)
            seen = x + c * seen[0] - s * seen[1], y + s * seen[0] + c * seen[1]
        if math.dist(seen, (x, y)) > ARM_SEES_M:
            # The arm's stand-in gave back a place on the map as one that it had measured from here. The robot then looked for the mug
            # 3.6 m behind the edge of the table, and the order was over (whole software, simulation, 2026-12-30).
            self.mission.note(time.monotonic(), "the arm cannot have seen the thing there: goes by the old place")
            return None
        return *seen, place.point.z

    def _on_goal_response(self, epoch: int, future) -> None:
        handle = future.result()
        if epoch != self.goal_epoch or self.mission is None:
            if handle is not None and handle.accepted:
                handle.cancel_goal_async()          # the order had ended before Nav2 answered
            return
        now = time.monotonic()
        self.unanswered_since = None
        if handle is None or not handle.accepted:
            if self.mission.running and self.looks_since is not None:
                self._has_looked(now)
            elif self.mission.running:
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
        if now - self.heard_at > (ARM_SILENT_S if self.mission.step in ARM_STEPS else SILENT_S):
            self._lost(now, "says nothing any more")
        elif now - max(self.heard_at, self.asked_at) > ASK_AGAIN_S:
            self._ask(now)

    def _arm_has_moved(self, now: float) -> Optional[str]:
        """The arm that says for some seconds that the robot may not drive as it does, or lays itself down with something in its hand; of an order with
        an arm only that one counts. An empty arm that hangs already is down in a moment, and then the robot drives on, perhaps to its charging station."""

        names = [name for name in ([self.mission.arm] if self.mission.arm else self.arms) if self.arms[name].present]
        down = next((name for name in names if self.arms[name].goes_down and self.arms[name].holds and self.mission.may_not_drive(STAND)), None)
        moved = next((name for name in names if self.mission.may_not_drive(self.arms[name].drives)), None)
        self.arm_moved_at = None if moved is None else now if self.arm_moved_at is None else self.arm_moved_at
        return down if down is not None else moved if moved is not None and now - self.arm_moved_at > ARM_MOVED_S else None

    def _end_goal(self) -> None:
        """The program that has the goal shall stop, and what it still says about it does not count."""

        if self.goal_handle is not None:
            self.goal_handle.cancel_goal_async()
        self.goal_handle, self.looks_since, self.mission.looks_to = None, None, None
        self.goal_epoch += 1

    def _lost(self, now: float, why: str) -> None:
        mission = self.mission
        self._end_goal()                                        # perhaps it only was too busy to answer
        mission.note(now, f"the program for {mission.step} {why}")
        if mission.step == APPROACH:
            mission.start_over(now, TABLE_NOT_REACHED)
        elif mission.step in ARM_STEPS:
            mission.arm_silent(now, "asks the arm once more")
        else:
            mission.drive_failed(now, NOBODY[mission.step])
        self._publish(force=True)

    def _on_feedback(self, epoch: int, feedback) -> None:
        if epoch == self.goal_epoch and self.mission is not None and self.mission.running:
            self.heard_at = time.monotonic()
            if self.looks_since is not None:
                return                                          # that is not what is left to drive
            self.mission.arm_says = getattr(feedback.feedback, "text", "")              # only an arm says something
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
        if self.looks_since is not None:
            self._has_looked(now)
            return
        if self.mission.step in ARM_STEPS and status != GoalStatus.STATUS_CANCELED:
            said = result.result.ergebnis
            self.mission.arm_done(now, status == GoalStatus.STATUS_SUCCEEDED and said.gelungen, said.grund, said.text, said.weiter, said.fahren,
                                  self._seen_at(said.ort))
            self._publish(force=True)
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
            if self.hindered == "no way" and self.with_l2 and not self.between_the_posts and self.pose is not None:
                self.mission.look_there(self.pose)
        self._publish(force=True)

    def _has_looked(self, now: float) -> None:
        """It has turned there, or gets no further with that: then the way is asked for again."""

        if self.goal_handle is not None:
            self.goal_handle.cancel_goal_async()
        self.goal_handle, self.looks_since = None, None
        self.goal_epoch += 1
        self.mission.has_looked(now)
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
        self.goal_handle, self.looks_since = None, None         # else the next order would ask it for its result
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
            elif (arm := self._arm_has_moved(now)) is not None:
                self._end_goal()
                mission.arm_has_moved(now, arm, STAND if self.arms[arm].goes_down else self.arms[arm].drives)
            elif self.looks_since is not None and now - self.looks_since > LOOK_S and mission.phase == DRIVE:
                self._has_looked(now)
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
        if not running and self.mission.result.startswith("arm_") or running and self.mission.step in ARM_STEPS and self.mission.arm_says:
            return self.mission.arm_says or None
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
            return TOO_CLOSE_HINT if self.too_close else PERSON_HINT
        if running and (DOOR_PATH_SILENT in self.gate_reasons
                        or self.unanswered_since is not None and time.monotonic() - self.unanswered_since > self.policy.retry_wait_s):
            return PROGRAM_HINT
        if not running and self.mission.result in ENDING.values():
            return next(HINTS[why] for why, result in ENDING.items() if result == self.mission.result)
        if running and self.mission.looks_to is not None:
            return LOOKS_HINT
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
                "succeeded": "Abgestellt." if mission["result"] == "brought" else "Ziel erreicht.",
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
