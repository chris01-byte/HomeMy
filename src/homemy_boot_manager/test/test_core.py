"""Lifecycle state machine (contracts/ros/system-lifecycle.md) with a simulated clock, no ROS."""
from homemy_boot_manager import core
from homemy_boot_manager.core import (BOOTING, FAULT, OPERATING, READY, READY_LIMITED, SELF_TEST, SHUTTING_DOWN,
                                      Check, Inputs)


class World:
    def __init__(self):
        self.t = 0.0
        self.lc = core.Lifecycle(core.Config(), self.t)
        self.pmu_ok = True
        self.connected = True
        self.optional_ok = True
        self.requests = ()
        self.motion_locked = True
        self.actions = []

    def run(self, seconds, dt=0.1):
        for _ in range(int(round(seconds / dt))):
            self.t += dt
            inp = Inputs(checks=[core.pmu_check({"pmu_fault_active": "false" if self.pmu_ok else "true"}, self.connected),
                                 Check("Fernrechner", False, self.optional_ok)],
                         pmu_connected=self.connected, pmu_requests=self.requests, motion_locked=self.motion_locked)
            self.actions += self.lc.step(inp, self.t)
        return self.lc.state


def test_start_ready_operating():
    w = World()
    assert w.lc.state == BOOTING
    assert w.run(0.1) == SELF_TEST                      # PMU answers: self-test
    assert w.run(1.5) == SELF_TEST                      # settle 2 s
    assert w.run(1.0) == READY
    assert w.lc.request_operation(True, w.t) == (True, "angenommen") and w.lc.state == OPERATING
    assert w.run(1.0) == OPERATING
    assert w.lc.request_operation(False, w.t)[0] and w.run(0.2) == READY
    w.optional_ok = False
    assert w.run(0.2) == READY_LIMITED                  # optional check missing: limited, not FAULT
    assert not w.lc.take_faults()


def test_boot_without_pmu_and_self_test_timeout():
    w = World()
    w.connected = False
    assert w.run(4.9) == BOOTING
    assert w.run(0.2) == SELF_TEST                      # boot_grace_s
    assert w.run(59.0) == SELF_TEST
    assert w.run(1.2) == FAULT
    f = w.lc.take_faults()
    assert [x.code for x in f] == ["E-SYS-002"] and "PMU" in f[0].message and f[0].version == "0.1.0"
    assert not w.lc.request_operation(True, w.t)[0]     # no operation in FAULT
    w.connected = True                                  # PMU back: self-test again, then READY
    assert w.run(0.1) == SELF_TEST
    assert w.run(2.1) == READY


def test_fault_and_recovery_never_skip_self_test():
    w = World()
    w.run(3)
    w.lc.request_operation(True, w.t)
    w.pmu_ok = False                                    # PMU reports a fault while operating
    assert w.run(0.1) == FAULT and not w.lc.operation   # operation aborted
    f = w.lc.take_faults()
    assert [x.code for x in f] == ["E-SYS-001"] and f[0].component == "PMU"
    assert w.run(5) == FAULT and not w.lc.take_faults()  # one record per loss, not one per cycle
    w.pmu_ok = True
    assert w.run(0.1) == SELF_TEST
    assert w.run(1.5) == SELF_TEST
    assert w.run(0.6) == READY and w.lc.state != OPERATING   # the operation is not resumed by itself


def test_led_fault_from_own_state_does_not_lock_in():
    """The PMU LED shows FAULT when this manager reports FAULT; only the PMU's own fault flag counts."""
    check = core.pmu_check({"LED": "Fehler", "pmu_fault_active": "false"}, True)
    assert check.ok
    assert not core.pmu_check({"pmu_fault_active": "true", "Sperrgründe": "Fehler aktiv"}, True).ok
    assert not core.pmu_check({}, False).ok


def test_shutdown_from_pmu():
    w = World()
    w.run(3)
    w.lc.request_operation(True, w.t)
    w.motion_locked = False
    w.requests = ("SHUTDOWN_PENDING",)
    assert w.run(0.1) == SHUTTING_DOWN and w.actions == ["stop_motion"]
    assert not w.lc.request_operation(True, w.t)[0]     # new work rejected
    w.run(5)
    assert "poweroff" not in w.actions                  # waits for locked motion
    w.motion_locked = True
    w.run(0.2)
    assert w.actions == ["stop_motion", "poweroff"]
    w.requests = ()
    assert w.run(5) == SHUTTING_DOWN and w.actions == ["stop_motion", "poweroff"]   # once, and final


def test_shutdown_timeout_records_fault():
    w = World()
    w.run(3)
    w.motion_locked = False
    assert w.lc.request_shutdown("ROS", w.t)[0]
    w.run(19.8)
    assert "poweroff" not in w.actions
    w.run(0.4)
    assert w.actions[-1] == "poweroff" and [f.code for f in w.lc.take_faults()] == ["E-SAFE-002"]


def test_pmu_event_fault():
    f = core.pmu_event_fault("PMU 0x0406 PERMIT_LOOP_OPEN", 2, "Not-Halt-Schleife offen", "0", 1.0, "0.1.0")
    assert f.code == "E-PWR-0406" and f.component == "PMU" and "Not-Halt" in f.message
