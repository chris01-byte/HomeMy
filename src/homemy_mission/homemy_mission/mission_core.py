"""Mission logic of HomeMy without ROS: commands, preconditions, and the run.

V1 knows two missions, "drive to a room" and "drive to a table", and
"cancel". Rules (contracts/api/app-bridge.md, section Missions):

- one mission at a time;
- a mission starts only when nobody drives by hand, with or without a new map,
  and with a ready lifecycle state, a trusted position, rooms bound to the
  loaded map, and navigation available;
- a failed drive is a pause, not the end: wait, then try again, up to a
  fixed number of attempts (healing ladder; owner decision 2026-11-17);
- a way that is shut, or something ahead, is a longer pause: whoever stands
  there may go again;
- a lost position stops the robot through the motion gate; the mission
  waits a bounded time for it to come back;
- so does a missing input of the obstacle protection, through the stop latch of
  the L2; an attempt that ends because of it is not counted;
- and so does a drive that does not answer, through the motion gate;
- an emergency stop ends the mission: the robot stands until a person gives a
  new order (owner decision 2026-12-24);
- a robot that stands at a table goes away from it before anything else, for
  turning there would touch it (contracts/ros/table-approach.md, rule 4);
- cancel is always accepted and idempotent; somebody who begins to drive by
  hand cancels too.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Optional

MAX_COMMAND_BYTES = 4096
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$")
ROOM_REF_MAX = 128

STATE_IDLE = "idle"
STATE_RUNNING = "running"
STATE_SUCCEEDED = "succeeded"
STATE_FAILED = "failed"
STATE_CANCELED = "canceled"

PHASE_STARTING = "starting"
PHASE_DRIVING = "driving"
PHASE_WAITING_RETRY = "waiting_retry"
PHASE_WAITING_LOCALIZATION = "waiting_localization"
PHASE_CANCELING = "canceling"

# The steps of a mission, in this order. What the robot does during them, for the status.
LEAVE, DRIVE, APPROACH = "leaving_table", PHASE_DRIVING, "approaching_table"
ARMS = ("rechts", "links")


class CommandError(ValueError):
    def __init__(self, message: str, request_id: Optional[str] = None) -> None:
        super().__init__(message)
        self.request_id = request_id


@dataclass(frozen=True)
class MissionCommand:
    command: str
    request_id: str
    room_id: Optional[str] = None
    room_name: Optional[str] = None
    table: Optional[tuple] = None       # x, y on the table in the map frame, how high its surface is (0: nobody knows), and the arm, "" for none
    start: Optional[tuple] = None       # x, y, yaw from where it goes to the table, None: the goal of the room


def parse_numbers(payload: dict, field_name: str, names: tuple, request_id: str, optional: tuple = ()) -> tuple:
    numbers = payload.get(field_name)
    if not isinstance(numbers, dict) or not set(names) <= set(numbers) <= {*names, *optional}:
        raise CommandError(f"{field_name} needs {', '.join(names)}" + "".join(f", perhaps {name}" for name in optional), request_id)
    for value in numbers.values():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise CommandError(f"{field_name} must have finite numbers", request_id)
    return tuple(float(numbers.get(name, 0.0)) for name in (*names, *optional))


def parse_command(text: str) -> MissionCommand:
    if len(text.encode("utf-8")) > MAX_COMMAND_BYTES:
        raise CommandError("command too large")
    try:
        payload = json.loads(text)
    except ValueError as error:
        raise CommandError(f"not JSON: {error}") from None
    if not isinstance(payload, dict):
        raise CommandError("command must be a JSON object")
    request_id = payload.get("request_id")
    if not isinstance(request_id, str) or not REQUEST_ID_PATTERN.match(request_id):
        raise CommandError("request_id missing or invalid")
    command = payload.get("command")
    if command == "cancel":
        if set(payload) - {"command", "request_id"}:
            raise CommandError("cancel takes no further fields", request_id)
        return MissionCommand("cancel", request_id)
    if command in ("go_to_room", "go_to_table"):
        known = {"command", "request_id", "room_id", "room"} | ({"table", "arm", "start"} if command == "go_to_table" else set())
        if set(payload) - known:
            raise CommandError(f"unknown fields in {command}", request_id)
        room_id, room = payload.get("room_id"), payload.get("room")
        for value in (room_id, room):
            if value is not None and (not isinstance(value, str) or not value.strip() or len(value) > ROOM_REF_MAX):
                raise CommandError("room_id and room must be non-empty strings", request_id)
        if room_id is None and room is None:
            raise CommandError(f"{command} needs room_id or room", request_id)
        table = start = None
        if command == "go_to_table":
            arm = payload.get("arm", "")
            if arm not in ("", *ARMS):
                raise CommandError("arm must be rechts or links", request_id)
            table = (*parse_numbers(payload, "table", ("x", "y"), request_id, optional=("z",)), arm)
            if "start" in payload:
                start = parse_numbers(payload, "start", ("x", "y", "yaw"), request_id)
        return MissionCommand(command, request_id, room_id=room_id, room_name=room, table=table, start=start)
    raise CommandError("unknown command", request_id)


@dataclass(frozen=True)
class Preconditions:
    mapping_active: bool
    emergency_stop: bool
    drive_ready: bool
    lifecycle_ready: bool
    localization_ready: bool
    localization_map_fingerprint: Optional[str]
    rooms_map_fingerprint: Optional[str]
    navigation_available: bool


def start_block_reason(running: bool, pre: Preconditions) -> Optional[str]:
    """Why go_to_room would be refused now; None when it may start."""

    if running:
        return "busy"
    if pre.mapping_active:
        return "mapping_active"
    if pre.emergency_stop:
        return "emergency_stop"
    if not pre.drive_ready:
        return "drive_not_ready"
    if not pre.lifecycle_ready:
        return "not_ready"
    if pre.localization_map_fingerprint is None:
        return "no_map"
    if pre.rooms_map_fingerprint is None or pre.rooms_map_fingerprint != pre.localization_map_fingerprint:
        return "rooms_not_bound"
    if not pre.localization_ready:
        return "not_localized"
    if not pre.navigation_available:
        return "navigation_unavailable"
    return None


@dataclass(frozen=True)
class MissionPolicy:
    max_attempts: int = 3               # at one place
    retry_wait_s: float = 3.0
    # Long enough for a search of the whole map: two searches on different
    # scans, then the scan check.
    localization_grace_s: float = 30.0
    # After a fault the driver restarts the L2, which then needs up to 120 s to warm up.
    protection_grace_s: float = 180.0
    # So often at most an attempt is not counted, because the protection lacked an input. Else an L2 that comes and goes
    # would keep the robot in the same place for ever.
    max_pauses: int = 10
    # Somebody stood in the kitchen door for 25 s, and the mission had used up its attempts after 14 (simulation, 2026-12-25).
    shut_grace_s: float = 120.0
    closer_m: float = 1.0               # it is another place when so much less is left to drive
    max_failures: int = 9               # wherever

    def __post_init__(self) -> None:
        if not 1 <= self.max_attempts <= self.max_failures:
            raise ValueError("max_attempts must be at least 1 and not above max_failures")
        if not self.closer_m > 0.0:
            raise ValueError("closer_m must be positive")
        if self.max_pauses < 0:
            raise ValueError("max_pauses must not be negative")
        for value in (self.retry_wait_s, self.localization_grace_s, self.protection_grace_s, self.shut_grace_s):
            if not (math.isfinite(value) and value >= 0):
                raise ValueError("waiting times must be finite and not negative")


def latch_waits_for(state: str) -> tuple:
    """(input that is missing or "", whether a person is needed, whether something is in the way) from ``/stop_latch/state``
    (homemy_l2, PROTECTION.md)."""

    doing = state.rsplit("; ", 1)[-1] if state.startswith("closed: ") else ""
    missing = doing.removeprefix("waits for: ") if doing.startswith("waits for: ") else ""
    return missing, doing == "needs a person", doing in ("waits for a clear way", "goes back to look again")


def ended_by(gate_reasons) -> Optional[str]:
    """The result of a mission that the motion gate ends, None: it goes on (contracts/ros/motion-gate.md, rule 6)."""

    if {"estop_pressed", "after_estop"} & set(gate_reasons):
        return "emergency_stop"
    if "after_motor_fault" in gate_reasons:
        return "motor_fault"
    return "motor_power_lost" if "after_motor_power_loss" in gate_reasons else None


SAME_FAULT_S = 3.0      # a drive that ends so soon after a gap ended because of it: Nav2 notices it later than the latch
SAME_SHUT_S = 15.0      # a way that is found shut again so soon was so in between; else the robot has driven meanwhile


@dataclass
class Mission:
    """One go_to_room or go_to_table run. Times are monotonic seconds."""

    room_id: str
    room_name: str
    goal: tuple  # x, y, yaw in the map frame
    policy: MissionPolicy
    started_at: float
    table: Optional[tuple] = None       # see MissionCommand
    step: str = LEAVE
    state: str = STATE_RUNNING
    phase: str = PHASE_STARTING
    attempt: int = 1
    distance_remaining_m: Optional[float] = None
    result: Optional[str] = None
    retry_at: Optional[float] = None
    localization_lost_at: Optional[float] = None
    protection_lost_at: Optional[float] = None
    protection_missed_at: Optional[float] = None    # last time at which an input was missing
    pauses: int = 0
    shut_at: Optional[float] = None                 # since when there is no way
    shut_seen_at: float = -math.inf                 # last time at which there was none
    askew: bool = False                 # it is there, but it could not turn as it should
    started_over: bool = False          # the approach to the table has broken off once
    failures: int = 0                   # all of this order
    counted_from_m: Optional[float] = None      # what was left to drive at the first failure of the present count
    history: list = field(default_factory=list)

    @property
    def running(self) -> bool:
        return self.state == STATE_RUNNING

    def note(self, now: float, event: str) -> None:
        self.history.append((round(now - self.started_at, 2), event))
        del self.history[:-20]

    def driving(self, now: float) -> None:
        self.phase = self.step
        self.note(now, f"attempt {self.attempt} accepted: {self.step}")

    def step_done(self, now: float, broke_off: str = "") -> bool:
        """The present step has succeeded; returns True when another one follows.

        ``broke_off``: Nav2 counts a robot within 20 cm of the goal as arrived even if the drive broke off there, and then it may still
        look anywhere. At a table the approach turns it. In a room it tries again, and in the end being there is enough.
        """

        if broke_off and self.step == DRIVE and self.table is None:
            if self.attempt < self.policy.max_attempts:
                self.drive_failed(now, broke_off)
                return False
            self.askew = True
        steps = [LEAVE, DRIVE] + [APPROACH] * (self.table is not None)
        if self.step == steps[-1]:
            self.arrived(now)
            return False
        self.step = steps[steps.index(self.step) + 1]
        self.phase, self.attempt, self.retry_at = PHASE_STARTING, 1, now
        self.distance_remaining_m = self.counted_from_m = None
        return True

    def arrived(self, now: float) -> None:
        self.state, self.phase, self.result = STATE_SUCCEEDED, "arrived", "arrived"
        self.distance_remaining_m = 0.0
        self.note(now, "arrived")

    def drive_failed(self, now: float, reason: str, shut: bool = False, held_up_for: float = 0.0) -> None:
        """Nav2 gave up. Retry after a pause, or end the mission: after three attempts at one place, or nine altogether.

        ``shut``: no way leads there now, or something is ahead. That costs no attempt but time, ``shut_grace_s`` each time.
        ``held_up_for``: so long it had stood still already when Nav2 gave up.
        """

        self.note(now, f"attempt {self.attempt} failed: {reason}")
        if shut and self._waits_for_a_way(now, reason, now - held_up_for):
            return
        if self._was_missing_something(now):
            self.phase, self.retry_at = PHASE_WAITING_RETRY, now + self.policy.retry_wait_s
            return
        # The attempts count for one place. On a way of 9 m two harmless failures, 5 m apart, had left only one more for the rest
        # (whole software, simulation, 2026-12-25).
        left = self.distance_remaining_m
        if left is not None and self.counted_from_m is not None and self.counted_from_m - left > self.policy.closer_m:
            self.attempt, self.counted_from_m = 1, left
        elif self.counted_from_m is None:
            self.counted_from_m = left
        self.failures += 1
        if self.attempt >= self.policy.max_attempts or self.failures >= self.policy.max_failures:
            self.state, self.phase, self.result = STATE_FAILED, "failed", reason
            return
        self.attempt += 1
        self.phase = PHASE_WAITING_RETRY
        self.retry_at = now + self.policy.retry_wait_s

    def in_a_gap(self, now: float) -> bool:
        """An input of the obstacle protection is missing, or was until just now."""

        gap = self.protection_missed_at is not None and now - self.protection_missed_at < SAME_FAULT_S
        return self.protection_lost_at is not None or gap

    def _was_missing_something(self, now: float) -> bool:
        """What ended just now does not count: it is a pause. Only ``max_pauses`` times."""

        if not self.in_a_gap(now) or self.pauses >= self.policy.max_pauses:
            return False
        self.pauses += 1
        self.note(now, "not counted: something was missing")
        return True

    def start_over(self, now: float, reason: str) -> None:
        """The approach to the table broke off for something that passes: away from the table, to where the approach starts, and once
        more. Only once, except while an input of the protection was missing: what comes twice does not pass."""

        self.note(now, f"approach broke off: {reason}")
        if not self._was_missing_something(now):
            if self.started_over:
                self.fail(now, reason)
                return
            self.started_over = True
        self.step, self.attempt = LEAVE, 1
        self.phase, self.retry_at = PHASE_WAITING_RETRY, now + self.policy.retry_wait_s
        self.distance_remaining_m = self.counted_from_m = None

    def _waits_for_a_way(self, now: float, reason: str, since: float) -> bool:
        """False: it happened too often, now it counts like any other failure. So it always does without ``shut_grace_s``."""

        if since - self.shut_seen_at > SAME_SHUT_S:
            if self.pauses >= self.policy.max_pauses or not self.policy.shut_grace_s:
                return False
            self.shut_at, self.pauses = since, self.pauses + 1
        self.shut_seen_at = now
        if now - self.shut_at < self.policy.shut_grace_s:
            self.phase, self.retry_at = PHASE_WAITING_RETRY, now + self.policy.retry_wait_s
        else:
            self.fail(now, reason)
        return True

    def goal_due(self, now: float) -> bool:
        """The goal of the present step is to be sent, for the first time or once more.

        The pause is over, the position is trusted, for without it there is nothing to plan from, and nothing is missing: without
        its inputs the protection lets nothing move, and the costmaps are too old. Away from a table no position is needed.
        """

        return (self.running and self.phase in (PHASE_STARTING, PHASE_WAITING_RETRY)
                and self.retry_at is not None and now >= self.retry_at
                and (self.localization_lost_at is None or self.step == LEAVE) and self.protection_lost_at is None)

    def localization(self, ready: bool, now: float, by_the_edge: bool = False) -> bool:
        """Track the position; returns True when the grace time is used up. While it steers ``by_the_edge`` of a table none is needed,
        and that time does not count."""

        if ready:
            if self.localization_lost_at is not None:
                self.note(now, "position trusted again")
            self.localization_lost_at = None
            return False
        if self.localization_lost_at is None:
            self.localization_lost_at = now
            self.note(now, "position not trusted" + "; robot stops" * (not by_the_edge))
        elif by_the_edge:
            self.localization_lost_at = now
        return now - self.localization_lost_at > self.policy.localization_grace_s

    def protection(self, missing: str, now: float) -> bool:
        """Track what is missing, an input of the obstacle protection or the drive, or ""; returns True when the grace time is used
        up."""

        if not missing:
            if self.protection_lost_at is not None:
                self.note(now, "nothing is missing any more")
            self.protection_lost_at = None
            return False
        self.protection_missed_at = now
        if self.protection_lost_at is None:
            self.protection_lost_at = now
            self.note(now, f"robot stops, waits for: {missing}")
        return now - self.protection_lost_at > self.policy.protection_grace_s

    def cancel(self, now: float, reason: str) -> None:
        self.state, self.phase, self.result = STATE_CANCELED, "canceled", reason
        self.note(now, f"canceled: {reason}")

    def fail(self, now: float, reason: str) -> None:
        self.state, self.phase, self.result = STATE_FAILED, "failed", reason
        self.note(now, f"failed: {reason}")

    def as_dict(self) -> dict:
        return {
            "state": self.state,
            "command": "go_to_room" if self.table is None else "go_to_table",
            "room_id": self.room_id,
            "room_name": self.room_name,
            "phase": self.phase,
            "attempt": self.attempt,
            "max_attempts": self.policy.max_attempts,
            "distance_remaining_m": None if self.distance_remaining_m is None
            else round(self.distance_remaining_m, 2),
            "result": self.result,
        }


# What door_path waits for, for people. The robot asks again by itself, except for ENDING.
HINTS = {
    "blocked": "In einer Tür steht etwas im Weg.",
    "not measured": "Der Laser hat eine Tür noch nicht vermessen.",
    "not looked beside": "Der L2 sieht noch nach, ob an einer Tür etwas vorsteht.",
    "too narrow": "Eine Tür ist zu schmal.",
    "wheels spin": "Die Räder drehen durch, zum Beispiel an einer Teppichkante.",
    "turns behind": "In der Tür ist kein Platz zum Umdrehen. HomeMY fährt erst hindurch und dreht dahinter.",
    "too close": "HomeMY steht zu dicht an etwas und weiß nicht, auf welchem Weg er dorthin kam. Fahr ihn bitte mit „Von Hand fahren“ ein Stück davon weg.",
}
# Errors of nav2_msgs/action/ComputePathToPose: the start or the goal counts as occupied, or no way leads from one to the other.
NO_WAY = {205, 206, 208}
NO_WAY_HINT = "Dorthin ist gerade kein freier Weg zu finden."
WAITS_FOR_A_WAY_HINT = NO_WAY_HINT + " HomeMY wartet, vielleicht steht nur jemand im Weg."
# Errors of nav2_msgs/action/FollowPath: the controller sees something ahead on its costmap, or the robot does not get on. The
# latter has many reasons; it was something in the way if the stop latch of the L2 or the motion gate said so just before.
AHEAD, NO_PROGRESS = {104, 106}, 105
NO_PROGRESS_S = 20.0            # so long it stands still before that: movement_time_allowance in homemy_navigation/config/nav2.yaml
BLOCKED = {"obstacle", "obstacle_clear_wait"}       # reasons of the motion gate: driving on would bring something too close
AHEAD_HINT = "Etwas steht im Weg oder zu dicht neben HomeMY."
WAITS_FOR_IT_HINT = AHEAD_HINT + " HomeMY wartet, bis der Weg frei ist."
STILL_AHEAD_HINT = AHEAD_HINT + " Räum es weg oder fahr HomeMY von Hand ein Stück davon weg."
MISSING_INPUT_HINT = "Dem Kollisionsschutz fehlen Daten vom L2, HomeMY wartet darauf."
MISSED_TOO_LONG_HINT = "Dem Kollisionsschutz fehlten zu lange Daten vom L2."
PERSON_HINT = "Der Kollisionsschutz braucht eine Freigabe."
DRIVE_HINT = "Der Antrieb antwortet nicht, HomeMY wartet darauf."
# A reason of the motion gate: a motor does not answer the stop. Either it has no power, as while the switch of the prototype is
# pressed, or it hears nothing any more and keeps its speed.
CANNOT_STOP = "wheel_cannot_be_stopped"
CANNOT_STOP_HINT = "Der Antrieb antwortet nicht. Dreht sich noch ein Rad, drück sofort den Not-Halt!"
PMU_NOT_ENABLED = "pmu_not_enabled"        # a reason of the motion gate on a robot with a PMU: a pause, like a drive that does not answer
PMU_HINT = "Die PMU hat die Motoren nicht freigegeben, HomeMY wartet darauf."
DRIVE_TOO_LONG_HINT = "Der Antrieb hat zu lange nicht geantwortet."
# Reasons of the motion gate on a robot with arms (rule 9 there): a pause as well. The arm may be on its way into the pose for driving.
ARM_REACHES_OUT, ARMS_SILENT = "arm_reaches_out", "arms_silent"
ARM_HINTS = {ARMS_SILENT: "Von einem Arm kommt keine Meldung, HomeMY wartet darauf.",
             ARM_REACHES_OUT: "Ein Arm steht zu weit draußen. HomeMY wartet, bis er hängt oder nah am Körper trägt."}
# What the mission ended with, for people: it had to wait too long for one of them, or somebody has to help.
FAILED_HINTS = {"protection_lost": MISSED_TOO_LONG_HINT, "drive_lost": DRIVE_TOO_LONG_HINT,
                "arms_lost": "Ein Arm stand zu lange draußen oder hat sich nicht gemeldet.",
                "table_blocked": "Vor dem Tisch steht etwas im Weg, zum Beispiel ein Stuhl. Rück es bitte weg."}
ASKEW_HINT = "HomeMY konnte sich dort aber nicht so drehen wie gewünscht."
STOPPED_HINTS = {
    "emergency_stop": "Der Not-Halt wurde gedrückt. HomeMY fährt erst mit einem neuen Auftrag weiter.",
    "motor_power_lost": "Die Motoren waren ohne Strom, zum Beispiel durch den Not-Halt. HomeMY fährt erst mit einem neuen Auftrag weiter.",
    "motor_fault": "Ein Fahrmotor dreht nicht mit, vielleicht klemmt ein Rad. Drück einmal den Not-Halt und löse ihn wieder. "
                   "HomeMY fährt erst mit einem neuen Auftrag weiter.",
}
# What the table approach reports (contracts/ros/table-approach.md): its error code -> the result of the mission.
TABLE_RESULTS = {902: "table_invalid", 904: "table_no_edge", 906: "table_out_of_reach", 907: "table_blocked"}
TABLE_NOT_REACHED, TABLE_LEAVE_FAILED = "table_not_reached", "table_leave_failed"
TABLE_NEVER_AGAIN = {902, 906}          # neither a wrong order nor the reach of the arm changes by itself
TABLE_PASSES = {905, 907}               # broke off, or something stands in front of the edge: tries once more, for it may only have passed by
# Nobody takes on the goal of a step any more, neither the program that did nor a new one.
NOBODY = {LEAVE: TABLE_LEAVE_FAILED, DRIVE: "goal_rejected", APPROACH: TABLE_NOT_REACHED}
PROGRAM_HINT = "Ein Programm antwortet gerade nicht, HomeMY wartet darauf."
REJECTED_HINT = "Die Navigation nimmt keinen Auftrag an. Versuch es gleich noch einmal; hilft das nicht, starte die Software von HomeMY neu."
DOOR_PATH_SILENT = "door_path_silent"      # a reason of the motion gate: the program that leads through a narrow door has crashed in the middle of it
ORDER_LOST_HINT = "HomeMY hat den Auftrag vergessen, weil unterwegs ein Programm abgestürzt ist. Gib ihn bitte noch einmal."
# The mission ends at once with this result: driving on would only polish the floor, and out of a place too close to a wall only a person helps.
ENDING = {"wheels spin": "wheels_spin", "too close": "too_close"}


def idle_dict() -> dict:
    return {
        "state": STATE_IDLE,
        "command": None,
        "room_id": None,
        "room_name": None,
        "phase": None,
        "attempt": 0,
        "max_attempts": 0,
        "distance_remaining_m": None,
        "result": None,
    }
