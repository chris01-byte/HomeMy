"""Mission logic of HomeMy without ROS: commands, preconditions, and the run.

V1 knows three missions, "drive to a room", "drive to a table", and "bring",
which takes something from one table to another, and "cancel". Rules (contracts/api/app-bridge.md, section Missions):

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
- while an arm works, the robot stands, and it drives only as the arm allows
  (arm repository, contracts/auftrag.md): with the arm in the way not at all,
  with something lifted straight back, and everywhere in its driving pose;
- cancel is always accepted and idempotent; somebody who begins to drive by
  hand cancels too.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, replace
from typing import NamedTuple, Optional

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
TAKE, PUT, POSE = "taking", "putting_down", "arm_to_driving_pose"
ARM_STEPS = (TAKE, PUT, POSE)
ARMS = ("rechts", "links")
FORMS = ("dose", "becher", "schachtel")         # round and closed, round and open, square (arm repository, contracts/auftrag.md)
# How the robot may drive after an order to an arm, as Ergebnis.msg numbers it: not at all, straight back from the table, everywhere.
STAND, STRAIGHT_BACK, EVERYWHERE = 0, 1, 2
# And what it shall do next: go on, the same once more, drive away and come again, ask a person.
GO_ON, ONCE_MORE, STAND_ELSEWHERE, PERSON = 0, 1, 2, 3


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
    thing: Optional[tuple] = None       # what an arm shall take there: its name, "" for none, and one of FORMS
    to: Optional["MissionCommand"] = None       # and where to put it: a go_to_table


def parse_numbers(payload: dict, field_name: str, names: tuple, request_id: str, optional: tuple = ()) -> tuple:
    numbers = payload.get(field_name)
    if not isinstance(numbers, dict) or not set(names) <= set(numbers) <= {*names, *optional}:
        raise CommandError(f"{field_name} needs {', '.join(names)}" + "".join(f", perhaps {name}" for name in optional), request_id)
    for value in numbers.values():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise CommandError(f"{field_name} must have finite numbers", request_id)
    return tuple(float(numbers.get(name, 0.0)) for name in (*names, *optional))


def parse_place(payload: dict, command: str, request_id: str, others: set) -> MissionCommand:
    """A room, and for go_to_table a place on a table in it. others: fields that somebody else reads."""

    known = others | {"room_id", "room"} | ({"table", "arm", "start"} if command == "go_to_table" else set())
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


def parse_bring(payload: dict, request_id: str) -> MissionCommand:
    """Something from one table to another. ``from`` and ``to`` are what go_to_table takes, without the arm: it is the same all the way."""

    if set(payload) - {"command", "request_id", "object", "arm", "from", "to"}:
        raise CommandError("unknown fields in bring", request_id)
    thing, arm = payload.get("object"), payload.get("arm")
    if not isinstance(thing, dict) or set(thing) - {"name", "form"} or thing.get("form") not in FORMS:
        raise CommandError("object needs form: " + ", ".join(FORMS) + ", perhaps name", request_id)
    name = thing.get("name", "")
    if not isinstance(name, str) or len(name) > ROOM_REF_MAX:
        raise CommandError("the name of the object must be a string", request_id)
    if arm not in ARMS:
        raise CommandError("bring needs arm: rechts or links", request_id)
    places = []
    for which in ("from", "to"):
        place = payload.get(which)
        if not isinstance(place, dict) or "arm" in place:
            raise CommandError(f"{which} needs a room and a table, and no arm", request_id)
        places.append(parse_place({**place, "arm": arm}, "go_to_table", request_id, set()))
    if places[0].table[2] <= 0.0:
        raise CommandError("bring needs z of the table from which it takes the object", request_id)
    return replace(places[0], command="bring", thing=(name.strip(), thing["form"]), to=places[1])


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
        return parse_place(payload, command, request_id, {"command", "request_id"})
    if command == "bring":
        return parse_bring(payload, request_id)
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
    arm_tries: int = 2                  # so often at most the same once more, and so often from elsewhere (contracts/auftrag.md, rule 7)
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
SEES = math.radians(60.0)           # so far to each side the L2 surely sees what stands near the robot (homemy_navigation/seen_before.py)
LOOKS = 2                           # so often at most it turns to look there while no way leads there: the first time something may have held it
AT_HAND = 1.3                       # m: what the filter of the L2 remembers, 0.9 m from the robot at most (homemy_l2), can only bar a goal so near


class Place(NamedTuple):
    room_id: str
    room_name: str
    goal: tuple                         # x, y, yaw in the map frame
    table: Optional[tuple] = None       # see MissionCommand


@dataclass
class Mission:
    """One go_to_room, go_to_table, or bring run. Times are monotonic seconds."""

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
    looks_to: Optional[float] = None    # before the next attempt it turns and looks there (yaw on the map)
    looked: int = 0                     # so often it has done that since there is no way
    askew: bool = False                 # it is there, but it could not turn as it should
    started_over: bool = False          # the approach to the table has broken off once
    failures: int = 0                   # all of this order
    counted_from_m: Optional[float] = None      # what was left to drive at the first failure of the present count
    history: list = field(default_factory=list)
    thing: Optional[tuple] = None       # name and form of what it brings
    then: Optional[Place] = None        # where it brings it; None as soon as it is on the way there
    at: int = 0                         # which of ``steps`` it does
    arm: str = ""                       # the arm that works, or stands in the way; "": none
    drives: int = EVERYWHERE            # how it may drive as far as that arm is concerned
    on_the_side: bool = False           # it does POSE before the step that is due
    arm_says: str = ""                  # a sentence of the arm for the person
    once_more: int = 0                  # so often the arm has tried the present step again
    elsewhere: int = 0                  # and so often from another place
    anywhere: bool = False              # the arm did not reach the place that was said: it puts the thing down where there is room

    @property
    def running(self) -> bool:
        return self.state == STATE_RUNNING

    @property
    def steps(self) -> list:
        if self.thing is None:
            return [LEAVE, DRIVE] + [APPROACH] * (self.table is not None)
        return [LEAVE, DRIVE, APPROACH, TAKE, LEAVE, DRIVE, APPROACH, PUT, LEAVE]

    @property
    def brings(self) -> bool:
        """It is past the first table: it carries the thing, or has put it down."""

        return self.thing is not None and self.at > 3

    def _to_step(self, at: int, now: float) -> None:
        self.at, self.step, self.on_the_side, self.looks_to = at, self.steps[at], False, None
        self.phase, self.attempt, self.retry_at = PHASE_STARTING, 1, now
        self.distance_remaining_m = self.counted_from_m = None

    def may_not_drive(self, drives: int) -> bool:
        """The robot drives in this step, or is about to, and an arm that says ``drives`` does not stand as it has to for that."""

        return not self.on_the_side and drives < {LEAVE: STRAIGHT_BACK, DRIVE: EVERYWHERE, APPROACH: EVERYWHERE}.get(self.step, STAND)

    def needs_the_arm(self) -> bool:
        """Before the step that is due the arm has to go into its driving pose. True: that comes first now."""

        if self.arm and self.may_not_drive(self.drives):
            self.on_the_side, self.step = True, POSE
        return self.on_the_side

    def arm_has_moved(self, now: float, arm: str, drives: int) -> None:
        """On the way this arm has left the pose for driving: it lays itself down, for the battery is nearly empty or a motor too hot, a person has
        switched it off, or something has pushed it. The robot stands, and the arm shall take that pose again. If it cannot, it says why, and the
        order ends with its words. An approach to a table that has broken off begins with the way from the table, as always."""

        self.note(now, f"the arm {arm} has left its pose for driving")
        self.arm, self.drives = arm, drives
        self._to_step(self.at - 2 if self.step == APPROACH else self.at, now)
        self.needs_the_arm()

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
        if self.on_the_side:
            self._to_step(self.at, now)
            return True
        if self.step != self.steps[self.at]:                    # somebody has set it to a step, as tests do
            self.at = self.steps.index(self.step)
        if self.at == len(self.steps) - 1:
            self.arrived(now)
            return False
        self._to_step(self.at + 1, now)
        if self.then is not None and self.at == 5:              # away from the first table: from here on everything is about the second
            self.room_id, self.room_name, self.goal, self.table = self.then
            self.then, self.elsewhere, self.started_over = None, 0, False
        return True

    def arm_done(self, now: float, gone_well: bool, reason: str, says: str, what_next: int, drives: int, table: Optional[tuple] = None) -> None:
        """The arm has finished, or given up. table: x, y, z in the map frame where it has seen the thing, if not where it was said to be.

        What it says comes from outside: a number that nobody knows counts as "a person", and as "stand"."""

        self.drives = drives if drives in (STAND, STRAIGHT_BACK, EVERYWHERE) else STAND
        self.arm_says = says
        self.note(now, f"arm: {reason}")
        if gone_well:
            self.once_more = 0
            self.step_done(now)
        elif what_next == ONCE_MORE and self.once_more < self.policy.arm_tries:
            self.once_more += 1
            self.phase, self.retry_at = PHASE_WAITING_RETRY, now + self.policy.retry_wait_s
        elif what_next == STAND_ELSEWHERE and self.on_the_side and self.steps[self.at] == LEAVE and self.drives >= STRAIGHT_BACK:
            self._to_step(self.at, now)                         # no room for the driving pose at the table: straight back first
        elif what_next == STAND_ELSEWHERE and reason == "nicht_erreichbar" and self.step == PUT and self.table[2] > 0.0 and not self.anywhere:
            # Where it goes on the table is a wish. Before the robot drives away and comes again, the arm looks for the best free place in front of it.
            self.anywhere = True
            self.phase, self.retry_at = PHASE_WAITING_RETRY, now + self.policy.retry_wait_s
        elif what_next == STAND_ELSEWHERE and self.elsewhere < self.policy.arm_tries and not self.on_the_side:
            self.elsewhere, self.once_more = self.elsewhere + 1, 0
            if table is not None and self.step == TAKE:
                self.table = (*table, self.table[3])
            self._back_to_the_drive(now)
        else:
            self.fail(now, f"arm_{reason}")

    def arm_silent(self, now: float, why: str) -> None:
        """Its program has crashed or hangs. It comes back within 10 s, still knows what the gripper holds, and then is asked once more."""

        self.note(now, why)
        if self.once_more < self.policy.arm_tries:
            self.once_more += 1
            self.phase, self.retry_at = PHASE_WAITING_RETRY, now + self.policy.retry_wait_s
        else:
            self.fail(now, "arm_silent")

    def _back_to_the_drive(self, now: float) -> None:
        """Away from this table, and to it once more."""

        self._to_step(4 if self.brings else 0, now)
        self.phase, self.retry_at = PHASE_WAITING_RETRY, now + self.policy.retry_wait_s

    def arrived(self, now: float) -> None:
        self.state, self.phase, self.result = STATE_SUCCEEDED, "arrived", "arrived" if self.thing is None else "brought"
        self.distance_remaining_m = 0.0
        self.note(now, self.result)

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
        self._back_to_the_drive(now)

    def _waits_for_a_way(self, now: float, reason: str, since: float) -> bool:
        """False: it happened too often, now it counts like any other failure. So it always does without ``shut_grace_s``."""

        if since - self.shut_seen_at > SAME_SHUT_S:
            if self.pauses >= self.policy.max_pauses or not self.policy.shut_grace_s:
                return False
            self.shut_at, self.pauses, self.looked = since, self.pauses + 1, 0
        self.shut_seen_at = now
        if now - self.shut_at < self.policy.shut_grace_s:
            self.phase, self.retry_at = PHASE_WAITING_RETRY, now + self.policy.retry_wait_s
        else:
            self.fail(now, reason)
        return True

    def look_there(self, pose: tuple) -> None:
        """No way leads to a goal at hand, and the robot (x, y, yaw) looks elsewhere: before the next attempt it turns there, and keeps an eye on that
        place while it waits. Not to one further away: something else bars that way, perhaps the door at which it looks.

        What stood near the robot where the L2 cannot look now, its filter remembers for up to five minutes, as long as the robot stands. Without a way
        it stands, and without looking there it finds none. Somebody had stood at its goal for 20 s. It had turned away to go round them and looked 107
        degrees past that place when they left. Then it stood 0.6 m from its goal, in an empty room, for two minutes, and gave up (whole software,
        simulation, 2026-12-31)."""

        x, y, yaw = pose
        there = math.atan2(self.goal[1] - y, self.goal[0] - x)
        if self.looked < LOOKS and 0.10 < math.dist(self.goal[:2], (x, y)) < AT_HAND and abs(math.remainder(there - yaw, 2.0 * math.pi)) > SEES:
            self.looks_to = there

    def has_looked(self, now: float) -> None:
        """It has turned there, or could not. That was no attempt, and it has not driven meanwhile."""

        self.note(now, "has turned to look there")
        self.looks_to, self.looked, self.shut_seen_at = None, self.looked + 1, now
        self.phase, self.retry_at = PHASE_WAITING_RETRY, now + min(1.0, self.policy.retry_wait_s)       # the costmaps need a moment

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
            "command": "bring" if self.thing is not None else "go_to_room" if self.table is None else "go_to_table",
            "room_id": self.room_id,
            "room_name": self.room_name,
            "phase": self.phase,
            "attempt": self.attempt,
            "max_attempts": self.policy.max_attempts,
            "distance_remaining_m": None if self.distance_remaining_m is None
            else round(self.distance_remaining_m, 2),
            "result": self.result,
            **({} if self.thing is None else {"object": self.thing[0], "carries": self.brings and self.at < 8,
                                              "to_room_name": self.room_name if self.then is None else self.then.room_name}),
        }


# What door_path waits for, for people. The robot asks again by itself, except for ENDING.
HINTS = {
    "blocked": "In einer Tür steht etwas im Weg.",
    "not measured": "Der Laser hat eine Tür noch nicht vermessen.",
    "not looked beside": "Der L2 sieht noch nach, ob an einer Tür etwas vorsteht.",
    "too narrow": "Eine Tür ist zu schmal.",
    "wheels spin": "Die Räder drehen durch, zum Beispiel an einer Teppichkante.",
    "turns behind": "In der Tür ist kein Platz zum Umdrehen. HomeMY fährt erst hindurch und dreht dahinter.",
    "shorter way": "Auf dem kürzeren Weg steht gerade etwas. HomeMY wartet kurz, ob er wieder frei wird.",
    "gave up": "HomeMY kommt an einer engen Stelle nicht hindurch, auch nach vielen Versuchen. Räum dort bitte etwas zur Seite.",
    "too close": "HomeMY steht zu dicht an etwas und weiß nicht, auf welchem Weg er dorthin kam. Fahr ihn bitte mit „Von Hand fahren“ ein Stück davon weg.",
}
# Errors of nav2_msgs/action/ComputePathToPose: the start or the goal counts as occupied, or no way leads from one to the other.
NO_WAY = {205, 206, 208}
NO_WAY_HINT = "Dorthin ist gerade kein freier Weg zu finden."
WAITS_FOR_A_WAY_HINT = NO_WAY_HINT + " HomeMY wartet, vielleicht steht nur jemand im Weg."
LOOKS_HINT = NO_WAY_HINT + " HomeMY schaut nach, vielleicht ist er schon wieder frei."
BETWEEN_THE_POSTS = {"Through", "Over", "Back", "Aim"}       # controllers of door_path: there it cannot turn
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
# As the latch says it when something may be hidden beside the robot and it cannot go back to look again. Driven away by hand it opens by itself.
TOO_CLOSE_TO_SEE = "too close to see"
TOO_CLOSE_HINT = ("HomeMY steht so dicht an etwas, dass er es nicht mehr sieht. Fahr ihn bitte mit „Von Hand fahren“ etwa 30 cm davon weg "
                  "und gib den Auftrag danach noch einmal.")
DRIVE_HINT = "Der Antrieb antwortet nicht, HomeMY wartet darauf."
# A reason of the motion gate: a motor does not answer the stop. Either it has no power, as while the switch of the prototype is
# pressed, or it hears nothing any more and keeps its speed.
CANNOT_STOP = "wheel_cannot_be_stopped"
CANNOT_STOP_HINT = "Der Antrieb antwortet nicht. Dreht sich noch ein Rad, drück sofort den Not-Halt!"
PMU_NOT_ENABLED = "pmu_not_enabled"        # a reason of the motion gate on a robot with a PMU: a pause, like a drive that does not answer
PMU_HINT = "Die PMU hat die Motoren nicht freigegeben, HomeMY wartet darauf."
DRIVE_TOO_LONG_HINT = "Der Antrieb hat zu lange nicht geantwortet."
# Reasons of the motion gate on a robot with arms (rule 9 there): a pause as well. The arm may be on its way into the pose for driving.
ARM_REACHES_OUT, ARMS_SILENT, ARM_GOES_DOWN = "arm_reaches_out", "arms_silent", "arm_goes_down"
ARM_HINTS = {ARM_GOES_DOWN: "Ein Arm legt sich gerade ab. HomeMY wartet, bis er unten ist.",
             ARMS_SILENT: "Von einem Arm kommt keine Meldung, HomeMY wartet darauf.",
             ARM_REACHES_OUT: "Ein Arm steht zu weit draußen. HomeMY wartet, bis er hängt oder nah am Körper trägt."}
# What the mission ended with, for people: it had to wait too long for one of them, or somebody has to help.
FAILED_HINTS = {"protection_lost": MISSED_TOO_LONG_HINT, "drive_lost": DRIVE_TOO_LONG_HINT,
                "arms_lost": "Ein Arm stand zu lange draußen oder hat sich nicht gemeldet.",
                "table_blocked": "Vor dem Tisch steht etwas im Weg, zum Beispiel ein Stuhl. Rück es bitte weg.",
                "arm_unavailable": "Das Programm des Arms läuft nicht.",
                "arm_silent": "Das Programm des Arms antwortet nicht mehr. Schau bitte nach, ob der Arm etwas hält."}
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
NOBODY = {LEAVE: TABLE_LEAVE_FAILED, DRIVE: "goal_rejected", APPROACH: TABLE_NOT_REACHED, **dict.fromkeys(ARM_STEPS, "arm_unavailable")}
PROGRAM_HINT = "Ein Programm antwortet gerade nicht, HomeMY wartet darauf."
REJECTED_HINT = "Die Navigation nimmt keinen Auftrag an. Versuch es gleich noch einmal; hilft das nicht, starte die Software von HomeMY neu."
DOOR_PATH_SILENT = "door_path_silent"      # a reason of the motion gate: the program that leads through a narrow door has crashed in the middle of it
ORDER_LOST_HINT = "HomeMY hat den Auftrag vergessen, weil unterwegs ein Programm abgestürzt ist. Gib ihn bitte noch einmal."
# The mission ends at once with this result: driving on would only polish the floor, out of a place too close to a wall only a person helps, and what
# door_path has given up stays closed for this goal however long the mission waits.
ENDING = {"wheels spin": "wheels_spin", "too close": "too_close", "gave up": "too_tight"}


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
