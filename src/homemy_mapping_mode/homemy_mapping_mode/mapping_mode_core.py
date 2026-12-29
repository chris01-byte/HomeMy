"""ROS-free core of the HomeMy mapping-mode manager.

The behavior follows ``contracts/api/app-bridge.md``:

* mapping mode is ``off`` after every start;
* ``enable`` begins a new map, ``drive`` lets a person drive by hand and keeps the map;
* both are accepted only while the lifecycle state allows it, and only from ``off``;
* ``disable`` ends the mode normally;
* ``stop`` is accepted in every state and is idempotent;
* the mode ends by itself after a period in which nobody pressed anything, neither on the controller nor in the app;
* a lifecycle fault or shutdown ends the mode at once.

Switching mapping mode on never moves the robot. This module does not know
about motors; it only decides the mode and describes it for the app.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import re
from typing import Any, Optional, Sequence

SCHEMA_VERSION = 1
MAXIMUM_COMMAND_BYTES = 4096
COMMAND_KINDS = ("enable", "drive", "disable", "stop")
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$")

STATE_OFF = "off"
STATE_ACTIVE = "active"             # somebody drives by hand, and a new map is made of it
STATE_DRIVING = "driving"           # somebody drives by hand, the map stays

NAMES = {STATE_ACTIVE: "Kartiermodus", STATE_DRIVING: "Fahren von Hand"}
ON = {STATE_ACTIVE: "Kartiermodus ist aktiv.", STATE_DRIVING: "Fahren von Hand ist an. Die Karte bleibt."}

END_APP_DISABLE = "app_disable"
END_APP_STOP = "app_stop"
END_INACTIVITY = "inactivity_timeout"
END_FAULT = "fault"
END_SHUTDOWN = "shutdown"
END_MAP_LOST = "map_lost"           # slam_toolbox has crashed, and its map is gone

BLOCK_NOT_READY = "not_ready"
BLOCK_FAULT = "fault"
BLOCK_SHUTTING_DOWN = "shutting_down"

LIFECYCLE_ACCEPTING = frozenset({"READY", "READY_LIMITED"})
LIFECYCLE_FAULT = "FAULT"
LIFECYCLE_SHUTTING_DOWN = "SHUTTING_DOWN"


class CommandError(ValueError):
    """A command was malformed. ``request_id`` is kept when it was valid."""

    def __init__(self, message: str, request_id: Optional[str] = None) -> None:
        super().__init__(message)
        self.request_id = request_id


@dataclass(frozen=True)
class Command:
    kind: str
    request_id: str


def valid_request_id(value: Any) -> bool:
    return isinstance(value, str) and REQUEST_ID_PATTERN.fullmatch(value) is not None


def parse_command(text: str) -> Command:
    """Parse one command JSON object strictly; unknown fields are refused."""

    if not isinstance(text, str):
        raise CommandError("Befehl ist kein Text.")
    if len(text.encode("utf-8", errors="replace")) > MAXIMUM_COMMAND_BYTES:
        raise CommandError("Befehl ist zu groß.")
    try:
        payload = json.loads(text)
    except (ValueError, RecursionError):
        raise CommandError("Befehl ist kein gültiges JSON.") from None
    if not isinstance(payload, dict):
        raise CommandError("Befehl muss ein JSON-Objekt sein.")

    request_id = payload.get("request_id")
    kept_id = request_id if valid_request_id(request_id) else None
    if set(payload) != {"command", "request_id"}:
        raise CommandError("Befehl enthält fehlende oder unbekannte Felder.", kept_id)
    if kept_id is None:
        raise CommandError("request_id ist ungültig.")
    kind = payload.get("command")
    if kind not in COMMAND_KINDS:
        raise CommandError("Unbekannter Befehl.", kept_id)
    return Command(kind=kind, request_id=kept_id)


def block_reason_for_lifecycle(state: Optional[str]) -> Optional[str]:
    """Why ``enable`` would be refused in this lifecycle state, or None."""

    if state in LIFECYCLE_ACCEPTING:
        return None
    if state == LIFECYCLE_FAULT:
        return BLOCK_FAULT
    if state == LIFECYCLE_SHUTTING_DOWN:
        return BLOCK_SHUTTING_DOWN
    return BLOCK_NOT_READY


def end_reason_for_lifecycle(state: Optional[str]) -> Optional[str]:
    """Lifecycle states that end an active mapping mode at once."""

    if state == LIFECYCLE_FAULT:
        return END_FAULT
    if state == LIFECYCLE_SHUTTING_DOWN:
        return END_SHUTDOWN
    return None


class ControllerTracker:
    """Connection and activity of the wireless controller.

    The controller counts as connected while Joy messages keep arriving and,
    ``with_link``, while it is itself heard (``/homemy/controller/link``).
    The joystick driver alone proves nothing: after a silent radio loss it
    repeats the last state until Linux removes the controller.

    Any axis beyond the dead zone or any pressed button counts as input and
    keeps mapping mode from ending, but not what the driver only repeats.
    """

    def __init__(self, timeout_s: float, deadzone: float, with_link: bool = False) -> None:
        if not math.isfinite(timeout_s) or timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        if not math.isfinite(deadzone) or not 0 <= deadzone < 1:
            raise ValueError("deadzone must be in [0, 1)")
        self.timeout_s = timeout_s
        self.deadzone = deadzone
        self.with_link = with_link
        self.heard_at: Optional[float] = None
        self.last_message_at: Optional[float] = None
        self.last_input_at: Optional[float] = None

    def update_link(self, up: bool, now: float) -> None:
        """What the radio-link watchdog says."""

        self.heard_at = now if up else None

    def _heard(self, now: float) -> bool:
        return not self.with_link or self.heard_at is not None and 0 <= now - self.heard_at <= self.timeout_s

    def update(self, axes: Sequence[float], buttons: Sequence[int], now: float) -> bool:
        """Record one Joy message. Returns True when it carried any input."""

        self.last_message_at = now
        active = any(
            math.isfinite(value) and abs(value) > self.deadzone for value in axes
        ) or any(button != 0 for button in buttons)
        active = active and self._heard(now)
        if active:
            self.last_input_at = now
        return active

    def connected(self, now: float) -> bool:
        return (
            self.last_message_at is not None
            and 0 <= now - self.last_message_at <= self.timeout_s
            and self._heard(now)
        )


class MappingMode:
    """The mapping-mode state machine. Times are monotonic seconds."""

    def __init__(self, auto_end_timeout_s: float) -> None:
        if not math.isfinite(auto_end_timeout_s) or auto_end_timeout_s <= 0:
            raise ValueError("auto_end_timeout_s must be positive")
        self.auto_end_timeout_s = float(auto_end_timeout_s)
        self.state = STATE_OFF
        self.last_end_reason: Optional[str] = None
        self.last_activity_at: Optional[float] = None

    @property
    def active(self) -> bool:
        """Somebody may drive by hand, with or without a new map."""

        return self.state != STATE_OFF

    @property
    def new_map(self) -> bool:
        return self.state == STATE_ACTIVE

    def handle(
        self,
        command: Command,
        now: float,
        block_reason: Optional[str],
    ) -> tuple[bool, str]:
        """Apply a command. Returns (ok, message) for the result event."""

        if command.kind == "stop":
            if self.active:
                name = NAMES[self.state]
                self._end(END_APP_STOP)
                return True, f"Stopp ausgeführt. {name} ist aus."
            return True, "Stopp ausgeführt. Kartiermodus war bereits aus."

        if command.kind in ("enable", "drive"):
            wanted = STATE_ACTIVE if command.kind == "enable" else STATE_DRIVING
            if self.state == wanted:
                return True, "Kartiermodus ist bereits aktiv." if self.new_map else "Fahren von Hand ist bereits an."
            if self.active:             # a run that somebody has begun is never thrown away by a button for something else
                return False, f"Erst beenden: {NAMES[self.state]}."
            if block_reason is not None:
                return False, f"{NAMES[wanted]} nicht möglich: {block_reason}"
            self.state = wanted
            self.last_end_reason = None
            self.last_activity_at = now
            return True, ON[wanted]

        if not self.active:
            return True, "Kartiermodus ist bereits aus."
        name = NAMES[self.state]
        self._end(END_APP_DISABLE)
        return True, f"{name} beendet."

    def note_input(self, now: float) -> None:
        if self.active:
            self.last_activity_at = now

    def tick(self, now: float, lifecycle_state: Optional[str]) -> Optional[str]:
        """End the mode when required. Returns the end reason, if any."""

        if not self.active:
            return None
        reason = end_reason_for_lifecycle(lifecycle_state)
        if reason is not None:
            self._end(reason)
            return reason
        if self.remaining(now) <= 0:
            self._end(END_INACTIVITY)
            return END_INACTIVITY
        return None

    def map_lost(self) -> bool:
        """Returns whether that ended the mode. Who only drives by hand makes no map."""

        if self.new_map:
            self._end(END_MAP_LOST)
            return True
        return False

    def remaining(self, now: float) -> Optional[float]:
        if not self.active or self.last_activity_at is None:
            return None
        left = self.auto_end_timeout_s - (now - self.last_activity_at)
        return min(self.auto_end_timeout_s, max(0.0, left))

    def _end(self, reason: str) -> None:
        self.state = STATE_OFF
        self.last_end_reason = reason
        self.last_activity_at = None


# What the motion gate gives as its reasons (contracts/ros/motion-gate.md), for somebody who presses and sees nothing move. That nobody
# is heard is none of them: then nobody presses.
HINTS = {
    "estop_pressed": "Der Not-Halt ist gedrückt.",
    "wheel_cannot_be_stopped": "Ein Motor antwortet nicht auf den Halt. Drücke den Not-Halt am Roboter.",
    "drive_not_ready": "Der Antrieb antwortet nicht.",
    "pmu_not_enabled": "Die Motoren sind nicht freigegeben.",
    "lifecycle_missing": "Der Roboter ist noch nicht bereit.",
    "lifecycle_stale": "Der Roboter ist noch nicht bereit.",
    "lifecycle_not_ready": "Der Roboter ist noch nicht bereit.",
    "mode_conflict": "Erst muss der Auftrag enden.",
    "after_estop": "Nach dem Not-Halt: Lass das Steuerkreuz einmal los.",
    "after_motor_power_loss": "Die Motoren waren ohne Strom. Lass das Steuerkreuz einmal los.",
    "after_motor_fault": "Ein Motor hat nicht mitgedreht. Lass das Steuerkreuz einmal los.",
}


def hint_for(reasons: Any) -> Optional[str]:
    """Why the robot stands, although somebody may drive by hand. The most important one only."""

    if not isinstance(reasons, list):
        return None
    return next((text for reason, text in HINTS.items() if reason in reasons), None)


def build_status(
    mode: MappingMode,
    *,
    now: float,
    wall_time: float,
    controller_connected: bool,
    block_reason: Optional[str],
    event: str = "status",
    ok: bool = True,
    request_id: Optional[str] = None,
    message: Optional[str] = None,
    hint: Optional[str] = None,
) -> dict[str, Any]:
    """Describe the mode exactly as the app bridge contract requires."""

    if message is None:
        message = ON.get(mode.state, "Kartiermodus ist aus.")
    return {
        "schema_version": SCHEMA_VERSION,
        "event": event,
        "ok": bool(ok),
        "request_id": request_id,
        "message": message,
        "mapping_mode": {
            "state": mode.state,
            "controller_connected": bool(controller_connected),
            "auto_end_timeout_s": mode.auto_end_timeout_s,
            "auto_end_remaining_s": mode.remaining(now),
            "last_end_reason": mode.last_end_reason,
            "enable_block_reason": None if mode.active else block_reason,
            "hint": hint if mode.active else None,
        },
        "time": wall_time,
    }


def encode_status(status: dict[str, Any]) -> str:
    return json.dumps(status, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
