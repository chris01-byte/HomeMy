"""Lifecycle state machine of HomeMy (contracts/ros/system-lifecycle.md, contracts/ros/lifecycle-manager.md).

Plain Python without ROS: the node feeds inputs and time, executes the returned actions and publishes the state.

    BOOTING -> SELF_TEST -> READY | READY_LIMITED | FAULT
    READY / READY_LIMITED <-> OPERATING (operation requested by the mission layer)
    any loss of a mandatory check -> FAULT; all mandatory checks back -> SELF_TEST -> ...
        (while motion is enabled first a planned stop, because FAULT locks motion at once and the arms would drop;
        not if the motion controller itself or the PMU is the check that failed)
    shutdown request (PMU or /homemy/shutdown) -> SHUTTING_DOWN: stop motion as planned, wait until locked, poweroff

No state ever enables motion: READY only allows a later, separate MOTION_ENABLE.
"""
from dataclasses import dataclass, field

BOOTING, SELF_TEST, READY, READY_LIMITED, OPERATING, FAULT, SHUTTING_DOWN = (
    "BOOTING", "SELF_TEST", "READY", "READY_LIMITED", "OPERATING", "FAULT", "SHUTTING_DOWN")
SEVERITY_ERROR, SEVERITY_WARN = "fehler", "warnung"


@dataclass
class Config:
    boot_grace_s: float = 5.0             # BOOTING ends when the PMU answers, at the latest after this
    settle_s: float = 2.0                 # mandatory checks must hold this long before READY
    self_test_timeout_s: float = 60.0     # SELF_TEST -> FAULT if a mandatory check is still missing
    shutdown_motion_timeout_s: float = 32.0   # wait for locked motion: the PMU locks after arms_park_max_ms (20 s, at most 30 s)
    bus_empty_v: float = 12.0             # the drives stand still for lack of supply below this motion bus voltage
    bus_empty_wait_s: float = 2.0         # after "locked": wait this long for it before the poweroff
    motion_control: str = ""              # name of the diagnostic of the motion controller, the program that parks the arms
    software_version: str = "0.1.0"


@dataclass
class Check:
    """Result of one check: ok None = no answer yet."""
    name: str
    mandatory: bool
    ok: bool | None
    message: str = ""


@dataclass
class Fault:
    code: str
    severity: str
    component: str
    message: str
    action: str
    time: float
    version: str


@dataclass
class Inputs:
    checks: list = field(default_factory=list)    # list of Check, including the built-in PMU check
    pmu_connected: bool = False
    pmu_requests: tuple = ()                      # request codes, e.g. ("SHUTDOWN_PENDING",)
    motion_locked: bool | None = None             # None = unknown (no PMU)
    arms_held: bool = False                       # the PMU holds the arms, because the computer was gone (pmu-arms-hold.md)
    motion_bus_v: float | None = None


class Lifecycle:
    def __init__(self, cfg, now):
        self.cfg = cfg
        self.state = BOOTING
        self.reason = "Start"
        self.since = now
        self.start = now
        self.ok_since = None
        self.operation = False
        self.shutdown_cause = None
        self.shutdown_step = 0
        self.locked_since = None
        self.parking_since = None       # a check has failed, the arms are being laid down before FAULT
        self.failed = set()             # mandatory checks already reported as faults
        self.faults = []                # new fault records since the last step (the node publishes and stores them)

    # ---- requests from outside -----------------------------------------------------------------------------
    def request_operation(self, active, now):
        """Mission layer starts or ends an operation. Returns (accepted, text)."""
        if not active:
            if self.state == OPERATING:
                self._go(READY, "Auftrag beendet", now)
            self.operation = False
            return True, "beendet"
        if self.state in (READY, READY_LIMITED, OPERATING):
            self.operation = True
            if self.state != OPERATING:
                self._go(OPERATING, "Auftrag läuft", now)
            return True, "angenommen"
        return False, f"nicht möglich im Zustand {self.state}"

    def request_shutdown(self, cause, now):
        if self.state != SHUTTING_DOWN:
            self.shutdown_cause = cause
            self.operation = False
            self._go(SHUTTING_DOWN, cause, now)
        return True, "Herunterfahren läuft"

    # ---- cycle -------------------------------------------------------------------------------------------------
    def step(self, inp, now):
        """Advance the state machine. Returns a list of actions: "stop_motion", "poweroff"."""
        actions = []
        if self.state != SHUTTING_DOWN and "SHUTDOWN_PENDING" in inp.pmu_requests:
            self.request_shutdown("PMU bittet um Herunterfahren", now)
        if self.state == SHUTTING_DOWN:
            return self._shutdown(inp, now)

        mandatory = [c for c in inp.checks if c.mandatory]
        optional = [c for c in inp.checks if not c.mandatory]
        all_ok = all(c.ok for c in mandatory)
        missing = [c for c in mandatory if c.ok is False or (c.ok is None and self.state != BOOTING)]
        self.ok_since = (self.ok_since or now) if all_ok else None

        if self.state == BOOTING:
            if inp.pmu_connected or now - self.start >= self.cfg.boot_grace_s:
                self._go(SELF_TEST, "Pflichtprüfungen laufen", now)
            return actions
        if self.state == SELF_TEST and inp.arms_held:             # first the arms go down; the time limit begins after that
            self.since, self.reason = now, "die PMU hält die Arme, sie werden erst abgelegt"
            return actions
        if self.state == SELF_TEST:
            if all_ok and now - self.ok_since >= self.cfg.settle_s:
                limited = [c.name for c in optional if not c.ok]
                self._go(READY_LIMITED if limited else READY,
                         "eingeschränkt: " + ", ".join(limited) if limited else "alle Prüfungen bestanden", now)
            elif now - self.since >= self.cfg.self_test_timeout_s:
                names = ", ".join(c.name for c in mandatory if not c.ok)
                self._fault("E-SYS-002", "Selbsttest", f"Pflichtprüfung nicht bestanden: {names}",
                            "Dienste und Verbindungen prüfen; Protokoll ansehen", now)
                self._go(FAULT, f"Selbsttest nicht bestanden: {names}", now)
            return actions
        if self.state in (READY, READY_LIMITED, OPERATING):
            if missing and self._park_first(inp, missing, now, actions):
                return actions
            if not missing:
                self.parking_since = None
            if missing:
                self.parking_since = None
                for c in missing:
                    if c.name not in self.failed:
                        self.failed.add(c.name)
                        self._fault("E-SYS-001", c.name, f"Pflichtprüfung ausgefallen: {c.message or c.name}",
                                    "Ursache beheben; der Roboter prüft danach selbst neu", now)
                self.operation = False
                self._go(FAULT, "ausgefallen: " + ", ".join(c.name for c in missing), now)
                return actions
            limited = [c.name for c in optional if not c.ok]
            target = OPERATING if self.operation else (READY_LIMITED if limited else READY)
            if target != self.state:
                self._go(target, "eingeschränkt: " + ", ".join(limited) if target == READY_LIMITED else
                         ("Auftrag läuft" if target == OPERATING else "alle Prüfungen bestanden"), now)
            return actions
        if self.state == FAULT and all_ok:
            self.failed.clear()
            self._go(SELF_TEST, "Pflichtprüfungen wieder erfüllt, neu prüfen", now)
            self.ok_since = now                                   # settle again from here
        return actions

    def _park_first(self, inp, missing, now, actions):
        """True while a planned stop still runs before the change to FAULT."""
        if inp.motion_locked is not False or not inp.pmu_connected:
            return False
        if inp.arms_held:                       # the PMU asks for parked arms already; a planned stop would give them only 20 s
            return False
        if any(c.name in ("PMU", self.cfg.motion_control) for c in missing):
            return False
        if self.parking_since is None:
            self.parking_since = now
            self.operation = False
            self.reason = "legt die Arme ab, ausgefallen: " + ", ".join(c.name for c in missing)
            actions.append("stop_motion")
        return now - self.parking_since < self.cfg.shutdown_motion_timeout_s

    def _shutdown(self, inp, now):
        actions = []
        if self.shutdown_step == 0:
            actions.append("stop_motion")                         # planned stop: the PMU asks for parked arms
            self.shutdown_step = 1
        elif self.shutdown_step == 1:
            locked = inp.motion_locked is not False or not inp.pmu_connected
            self.locked_since = (self.locked_since or now) if locked else None
            empty = inp.motion_bus_v is None or inp.motion_bus_v < self.cfg.bus_empty_v
            done = locked and (empty or now - self.locked_since >= self.cfg.bus_empty_wait_s)
            if done or now - self.since >= self.cfg.shutdown_motion_timeout_s:
                if not done:
                    self._fault("E-SAFE-002", "Antriebe", "Antriebe vor dem Herunterfahren nicht gesperrt",
                                "Protokoll der PMU ansehen", now)
                actions.append("poweroff")
                self.shutdown_step = 2
        return actions

    def _go(self, state, reason, now):
        self.state, self.reason, self.since = state, reason, now

    def _fault(self, code, component, message, action, now, severity=SEVERITY_ERROR):
        self.faults.append(Fault(code, severity, component, message, action, now, self.cfg.software_version))

    def take_faults(self):
        out, self.faults = self.faults, []
        return out


def pmu_check(status_values, connected):
    """Built-in mandatory check from /pmu/status. Uses the PMU's own fault flag, never the LED colour: the LED shows
    FAULT also when this manager reports FAULT, which must not keep the manager in FAULT."""
    if not connected:
        return Check("PMU", True, False, "PMU oder PMU-Dienst antwortet nicht")
    if status_values.get("pmu_fault_active") == "true":
        return Check("PMU", True, False, "PMU meldet einen Fehler: " + status_values.get("Sperrgründe", ""))
    return Check("PMU", True, True)


def pmu_event_fault(event_name, level, message, value, now, version):
    """Fault record for a PMU event of severity fehler or higher (code E-PWR-<event code>)."""
    code = event_name.split()[1] if event_name.startswith("PMU ") else event_name
    return Fault(f"E-PWR-{code[2:] if code.startswith('0x') else code}", SEVERITY_ERROR, "PMU",
                 f"{message} (Wert {value})", "Protokoll der PMU auf der Service-Seite ansehen", now, version)
