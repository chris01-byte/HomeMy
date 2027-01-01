"""Decision logic of the motion gate. Pure Python; no ROS.

The gate is the one place on HomeMy that lets drive commands reach the
drive. Every cycle it decides afresh from the latest inputs. Only two things
latch here: after an emergency stop and after the failure of a drive motor
the robot waits for a new order (docs/decisions/
2026-12-24-after-an-emergency-stop.md). Other hardware faults latch in
hardware and in the lifecycle state, not in this module.

Rules (contracts/ros/motion-gate.md):

- Exactly one operating mode may drive: mapping (a person drives by hand,
  with or without a new map) or a drive mission (commands from navigation).
  Neither or both active means closed.
- Every input must be fresh. Missing, stale, malformed, or non-finite input
  closes the gate; it never opens it.
- The lifecycle state must be READY, READY_LIMITED, or OPERATING, and the
  emergency stop must be reported released.
- In mapping mode pressed drives and released stops, but only while the
  controller itself is heard: after a silent radio loss its driver repeats
  a held direction for up to 20 s (owner decision 2026-12-25).
- By hand means with the wireless controller or with the direction pad in the
  app (owner decision 2026-12-28). What the controller presses goes first.
  The program behind the pad says whether it hears the phone.
- After an emergency stop each stays shut out until what it asked for has
  ended once: the mission, the pressed direction pad of the controller, the
  one in the app. The new order is the reset. The same after a loss of motor
  power, which is the emergency stop of the prototype, and after a motor did
  not turn as told.
- On a robot with a PMU the PMU must report that it has enabled motion. It
  gives the motors their power, and while it lays the arms down before it
  cuts that, nothing else may move. When a wheel may go on turning that no
  command reaches any more, the PMU is asked to cut the power at once.
- In a drive mission the localization must be reported ready, except while the
  table approach steers: it goes by the edge of the table and by the wheels.
- While ``door_path`` leads the robot through a narrow door, it must be
  heard. Without it the robot followed its last path for six more seconds,
  cut off the bend round the handle, and stuck (2026-12-26).
- The command is clamped to the mode's speed limits.
- The reactive protection may block the command; after a block the command
  passes again only when the protection has been clear for ``clear_time_s``.
- While a person drives by hand there is no collision protection, unless
  ``protect_manual_driving`` is set (owner decision 2026-12-23). Then the
  scan is not needed either.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Container, Dict, Generic, List, Optional, Tuple, TypeVar

from homemy_motion_gate.arms_core import HANGING, REACHING_OUT

T = TypeVar("T")

MODE_OFF = "off"
MODE_MAPPING = "mapping"
MODE_MISSION = "mission"
MODE_CONFLICT = "conflict"

CONTROLLER, APP = "controller", "app"                       # with what a person drives by hand
STANDING = (0.0, 0.0)

AFTER_ESTOP = "after_estop"
AFTER_POWER_LOSS = "after_motor_power_loss"
AFTER_MOTOR_FAULT = "after_motor_fault"

WHEELS, EVERYTHING = "wheels", "everything"                 # from what the PMU is to take the power

ALLOWED_LIFECYCLE_STATES = frozenset({"READY", "READY_LIMITED", "OPERATING"})


@dataclass(frozen=True)
class Stamped(Generic[T]):
    value: T
    received_at: float  # monotonic seconds


@dataclass(frozen=True)
class ModeLimits:
    max_linear_mps: float
    max_angular_rps: float

    def __post_init__(self) -> None:
        for value in (self.max_linear_mps, self.max_angular_rps):
            if not (math.isfinite(value) and value > 0):
                raise ValueError("limits must be positive and finite")


@dataclass(frozen=True)
class GateConfig:
    mapping_limits: ModeLimits
    mission_limits: ModeLimits
    mode_timeout_s: float = 1.5
    lifecycle_timeout_s: float = 3.0
    estop_timeout_s: float = 1.0
    command_timeout_s: float = 0.25
    app_pad_timeout_s: float = 0.2
    controller_link_timeout_s: float = 0.2
    localization_timeout_s: float = 1.0
    steers_by_edge_timeout_s: float = 0.3
    scan_timeout_s: float = 0.3
    door_path_timeout_s: float = 1.0
    drive_timeout_s: float = 1.0
    clear_time_s: float = 0.5
    protect_manual_driving: bool = True
    with_controller_link: bool = False
    with_pmu: bool = False
    pmu_timeout_s: float = 1.0
    with_arms: bool = False
    arms_timeout_s: float = 0.5

    def __post_init__(self) -> None:
        for name in (
            "mode_timeout_s",
            "lifecycle_timeout_s",
            "estop_timeout_s",
            "command_timeout_s",
            "app_pad_timeout_s",
            "controller_link_timeout_s",
            "localization_timeout_s",
            "steers_by_edge_timeout_s",
            "scan_timeout_s",
            "door_path_timeout_s",
            "drive_timeout_s",
            "pmu_timeout_s",
            "arms_timeout_s",
        ):
            value = getattr(self, name)
            if not (math.isfinite(value) and value > 0):
                raise ValueError(f"{name} must be positive and finite")
        if not (math.isfinite(self.clear_time_s) and self.clear_time_s >= 0):
            raise ValueError("clear_time_s must not be negative")


@dataclass
class GateInputs:
    mapping_active: Optional[Stamped[bool]] = None
    mission_drive_active: Optional[Stamped[bool]] = None
    lifecycle_state: Optional[Stamped[str]] = None
    estop_pressed: Optional[Stamped[bool]] = None
    localization_ready: Optional[Stamped[bool]] = None
    steers_by_edge: Optional[Stamped[bool]] = None      # the table approach, on its way there and back
    teleop_command: Optional[Stamped[Tuple[float, float]]] = None
    controller_link: Optional[Stamped[bool]] = None
    app_pad: Optional[Stamped[Tuple[float, float]]] = None      # what somebody presses in the app, None: nobody ever has
    app_pad_link: Optional[Stamped[bool]] = None
    nav_command: Optional[Stamped[Tuple[float, float]]] = None
    door_path_leads: Optional[Stamped[bool]] = None     # through a narrow door, in this mission
    drive_ready: Optional[Stamped[bool]] = None
    drive_cannot_stop: bool = False     # a motor may go on turning, because it does not answer the stop
    pmu_enabled: Optional[Stamped[bool]] = None
    scan_received_at: Optional[float] = None
    arms: Dict[str, Optional[Stamped[str]]] = field(default_factory=dict)       # arm -> its pose as in arms_core, None: never heard
    arms_go_down: Dict[str, bool] = field(default_factory=dict)                 # those that said last that they lay themselves down


@dataclass(frozen=True)
class GateDecision:
    mode: str
    open: bool
    command: Tuple[float, float]  # (linear m/s, angular rad/s) sent to the drive
    reasons: Tuple[str, ...]
    requested: Optional[Tuple[float, float]] = None
    steered_by: Optional[str] = None                        # CONTROLLER or APP


def fresh(stamped: Optional[Stamped], now: float, timeout_s: float) -> bool:
    return stamped is not None and 0 <= now - stamped.received_at <= timeout_s


def select_mode(inputs: GateInputs, now: float, config: GateConfig) -> str:
    mapping = fresh(inputs.mapping_active, now, config.mode_timeout_s) and bool(
        inputs.mapping_active.value
    )
    mission = fresh(inputs.mission_drive_active, now, config.mode_timeout_s) and bool(
        inputs.mission_drive_active.value
    )
    if mapping and mission:
        return MODE_CONFLICT
    if mapping:
        return MODE_MAPPING
    if mission:
        return MODE_MISSION
    return MODE_OFF


def controller_reasons(inputs: GateInputs, now: float, config: GateConfig) -> List[str]:
    """Why the controller cannot drive now."""

    reasons: List[str] = []
    if config.with_controller_link and not (
            fresh(inputs.controller_link, now, config.controller_link_timeout_s) and inputs.controller_link.value):
        reasons.append("controller_link_lost")
    if not fresh(inputs.teleop_command, now, config.command_timeout_s):
        reasons.append("command_stale")
    return reasons


def by_hand(inputs: GateInputs, now: float, config: GateConfig, waiting: Container[str] = ()) -> Optional[str]:
    """With what a person drives now, or could if nobody presses. The controller goes first, but only while it presses. None: whoever
    presses has to let go first, or nobody is heard."""

    heard = []
    if not controller_reasons(inputs, now, config):
        heard.append((CONTROLLER, inputs.teleop_command.value))
    link, pad = inputs.app_pad_link, inputs.app_pad
    if all(fresh(said, now, config.app_pad_timeout_s) for said in (link, pad)) and link.value:
        heard.append((APP, pad.value))
    pressing = [who for who, command in heard if command != STANDING]
    return next((who for who in pressing or [who for who, _ in heard] if who not in waiting), None)


def protected(mode: str, config: GateConfig) -> bool:
    """Does the collision protection watch over this mode?"""

    return mode != MODE_MAPPING or config.protect_manual_driving


def clamp(command: Tuple[float, float], limits: ModeLimits) -> Tuple[float, float]:
    v, w = command
    return (
        max(-limits.max_linear_mps, min(limits.max_linear_mps, v)),
        max(-limits.max_angular_rps, min(limits.max_angular_rps, w)),
    )


def precondition_reasons(
    inputs: GateInputs, now: float, config: GateConfig, mode: str, steered_by: Optional[str] = None
) -> List[str]:
    """Everything that keeps the gate closed before the obstacle check."""

    reasons: List[str] = []
    if mode == MODE_OFF:
        reasons.append("mode_off")
    elif mode == MODE_CONFLICT:
        reasons.append("mode_conflict")

    state = inputs.lifecycle_state
    if state is None:
        reasons.append("lifecycle_missing")
    elif not fresh(state, now, config.lifecycle_timeout_s):
        reasons.append("lifecycle_stale")
    elif state.value not in ALLOWED_LIFECYCLE_STATES:
        reasons.append("lifecycle_not_ready")

    if inputs.estop_pressed is None:
        reasons.append("estop_missing")
    elif not fresh(inputs.estop_pressed, now, config.estop_timeout_s):
        reasons.append("estop_stale")
    elif inputs.estop_pressed.value:
        reasons.append("estop_pressed")

    if config.with_pmu and not (fresh(inputs.pmu_enabled, now, config.pmu_timeout_s) and inputs.pmu_enabled.value):
        reasons.append("pmu_not_enabled")

    # The drive stops by itself when it cannot go on. This tells the others why nothing moves. A simulation without the drive
    # program never says anything here.
    if inputs.drive_ready is not None and not (
            fresh(inputs.drive_ready, now, config.drive_timeout_s) and inputs.drive_ready.value):
        reasons.append("drive_not_ready")
    if inputs.drive_cannot_stop:
        reasons.append("wheel_cannot_be_stopped")

    if protected(mode, config) and (
        inputs.scan_received_at is None
        or not 0 <= now - inputs.scan_received_at <= config.scan_timeout_s
    ):
        reasons.append("scan_stale")

    if mode == MODE_MAPPING and steered_by is None:
        reasons += controller_reasons(inputs, now, config)
    elif mode == MODE_MISSION:
        # In front of an open cupboard the scan may fit so little that nobody trusts the position. The robot could not even go back then
        # (found by the L2 session, simulation, 2026-12-27).
        by_edge = fresh(inputs.steers_by_edge, now, config.steers_by_edge_timeout_s) and inputs.steers_by_edge.value
        if not (fresh(inputs.localization_ready, now, config.localization_timeout_s) and inputs.localization_ready.value or by_edge):
            reasons.append("localization_not_ready")
        if config.with_arms:
            poses = [pose.value if fresh(pose, now, config.arms_timeout_s) else None for pose in inputs.arms.values()]
            if not poses or None in poses:
                reasons.append("arms_silent")
            elif REACHING_OUT in poses and not by_edge:
                reasons.append("arm_reaches_out")
        if any(inputs.arms_go_down.values()):
            reasons.append("arm_goes_down")             # nobody has checked what is below it
        leads = inputs.door_path_leads
        if leads is not None and leads.value and not fresh(leads, now, config.door_path_timeout_s):
            reasons.append("door_path_silent")
        if not fresh(inputs.nav_command, now, config.command_timeout_s):
            reasons.append("command_stale")
    return reasons


def hands_ahead(inputs: GateInputs, now: float, config: GateConfig) -> bool:
    """Whoever looks for room has to count hands ahead of the arms: one carries something, or nobody knows that both arms hang."""

    return config.with_arms and any(not fresh(pose, now, config.arms_timeout_s) or pose.value != HANGING for pose in inputs.arms.values())


def finite_command(command: Tuple[float, float]) -> bool:
    return all(math.isfinite(value) for value in command)


ProtectionCheck = Callable[[float, float], Tuple[bool, str]]


@dataclass
class MotionGate:
    """Stateful wrapper: the time of the last obstacle block, and who waits for a new order."""

    config: GateConfig
    last_block_at: Optional[float] = field(default=None)
    waiting: Dict[str, str] = field(default_factory=dict)       # MODE_MISSION, CONTROLLER, APP -> why

    def stopped(self, why: str) -> None:
        """An emergency stop. To be called as soon as it is heard of: a short one may be over before the next step."""

        self.waiting = dict.fromkeys((MODE_MISSION, CONTROLLER, APP), why)

    def _forget_ended_orders(self, inputs: GateInputs) -> None:
        """What was heard last counts, however long ago: a silent mission manager, controller, or phone has let go of nothing."""

        if inputs.mission_drive_active is None or not inputs.mission_drive_active.value:
            self.waiting.pop(MODE_MISSION, None)
        for who, said in ((CONTROLLER, inputs.teleop_command), (APP, inputs.app_pad)):
            if said is None or said.value == STANDING:
                self.waiting.pop(who, None)

    def step(self, inputs: GateInputs, now: float, protection: ProtectionCheck) -> GateDecision:
        mode = select_mode(inputs, now, self.config)
        if mode != MODE_MISSION:
            inputs.door_path_leads = None               # it leads nobody any more, and the next mission begins without a word from it
        hand = by_hand(inputs, now, self.config, self.waiting) if mode == MODE_MAPPING else None
        reasons = precondition_reasons(inputs, now, self.config, mode, hand)
        if inputs.estop_pressed is not None and inputs.estop_pressed.value:
            self.stopped(AFTER_ESTOP)
        elif self.waiting:
            # Without a mode as well: so every stop is told at least once, and others can look after the robot.
            if mode != MODE_MAPPING:
                why = self.waiting.get(MODE_MISSION)
            else:
                why = None if hand else self.waiting.get(CONTROLLER) or self.waiting.get(APP)
            if why is not None:
                reasons.append(why)
            self._forget_ended_orders(inputs)
        requested: Optional[Tuple[float, float]] = None
        if hand == APP:
            requested = inputs.app_pad.value
        elif mode == MODE_MAPPING and inputs.teleop_command is not None:
            requested = inputs.teleop_command.value
        elif mode == MODE_MISSION and inputs.nav_command is not None:
            requested = inputs.nav_command.value

        if requested is not None and not finite_command(requested):
            reasons.append("command_invalid")
        if reasons:
            return GateDecision(mode, False, (0.0, 0.0), tuple(reasons), requested, hand)

        limits = self.config.mapping_limits if mode == MODE_MAPPING else self.config.mission_limits
        command = clamp(requested, limits)
        if not protected(mode, self.config):
            return GateDecision(mode, True, command, (), requested, hand)
        allowed, _detail = protection(*command)
        if not allowed:
            self.last_block_at = now
            return GateDecision(mode, False, (0.0, 0.0), ("obstacle",), requested, hand)
        if command != (0.0, 0.0) and self.last_block_at is not None:
            if 0 <= now - self.last_block_at < self.config.clear_time_s:
                return GateDecision(mode, False, (0.0, 0.0), ("obstacle_clear_wait",), requested, hand)
        return GateDecision(mode, True, command, (), requested, hand)


def wheels_have_power(motion_state: Optional[str], drive_power: Optional[str]) -> Optional[bool]:
    """Wheels and lift have a switch of their own (contracts/hardware/pmu-arms-hold.md). The motion state follows the order for it at
    once, but in a planned stop it says nothing about them, and their voltage may be gone only a minute later. None: not known."""

    if motion_state == "STOPPING_PLANNED":
        return False if drive_power == "off" else None
    return motion_state == "ENABLED"


@dataclass
class PowerCut:
    """When to ask the PMU to take the power from the wheels at once.

    Without a new command a motor keeps its speed (contracts/hardware/drivebase-commissioning.md, "Known Gap"). If it does not
    answer the stop either, or the drive program has died while the wheels turned and nobody knows that they stand, nothing but the
    power stops it (contracts/ros/motion-control.md, "Supervision"). First only WHEELS and lift lose it, and raised arms keep theirs.
    If the PMU does not take that order, EVERYTHING has to go: the arms drop, but the wheel stands. Asked again until the power is
    off or the drive reaches the motors.
    """

    drive_timeout_s: float = 1.0
    again_s: float = 0.3
    all_after_s: float = 0.5
    needed: bool = False
    asking: bool = False
    taken: bool = False
    since: float = -math.inf
    asked_at: float = -math.inf

    def answered(self, taken: bool) -> None:
        """What the PMU has said to the order for the wheels alone."""

        self.taken = taken
        if not taken:
            self.since = self.asked_at = -math.inf

    def step(self, now: float, cannot_stop: bool, turning: bool, drive_heard_at: Optional[float], power: Optional[bool]) -> str:
        """``turning``: a motor was told to turn and has not confirmed a stop since. ``power``: do the wheels have it, None: not known.
        Returns what is to lose its power now: WHEELS, EVERYTHING, or "" for nothing."""

        silent = drive_heard_at is not None and now - drive_heard_at > self.drive_timeout_s
        needed = cannot_stop or (turning and silent)
        # Only what begins now counts. After the power has been off, the motors do not answer at once either: an emergency stop is
        # over, somebody has enabled motion again, and the drive is still looking for its motors.
        if needed and not self.needed:
            self.asking, self.taken, self.since = True, False, now
        self.needed = needed
        if not needed or power is False or (self.taken and power is None):
            self.asking = False
        late = now - self.since >= self.all_after_s             # it has taken the order, and its state still says otherwise: do not trust it
        if not self.asking or now - self.asked_at < self.again_s or (self.taken and not late):
            return ""
        self.asked_at = now
        return EVERYTHING if late else WHEELS
