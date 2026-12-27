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
        self.arms_held = False
        self.bus_v = 0.0
        self.mission_ok = True
        self.actions = []

    def run(self, seconds, dt=0.1):
        for _ in range(int(round(seconds / dt))):
            self.t += dt
            inp = Inputs(checks=[core.pmu_check({"pmu_fault_active": "false" if self.pmu_ok else "true"}, self.connected),
                                 Check("Auftragsebene", True, self.mission_ok),
                                 Check("Fernrechner", False, self.optional_ok)],
                         pmu_connected=self.connected, pmu_requests=self.requests, motion_locked=self.motion_locked,
                         motion_bus_v=self.bus_v, arms_held=self.arms_held)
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
    w.motion_locked, w.bus_v = True, 38.0
    w.run(1.5)
    assert "poweroff" not in w.actions                  # locked, but the drives still run from the bus capacitors
    w.bus_v = 9.0
    w.run(0.2)
    assert w.actions == ["stop_motion", "poweroff"]
    w.requests = ()
    assert w.run(5) == SHUTTING_DOWN and w.actions == ["stop_motion", "poweroff"]   # once, and final


def test_shutdown_goes_before_a_pmu_fault():
    """Empty battery: the PMU asks for the shutdown and reports the fault. FAULT would lock motion at once."""
    w = World()
    w.run(3)
    w.motion_locked = False
    w.pmu_ok, w.requests = False, ("SHUTDOWN_PENDING",)
    assert w.run(5) == SHUTTING_DOWN and w.actions == ["stop_motion"] and not w.lc.take_faults()


def test_shutdown_timeout_records_fault():
    w = World()
    w.run(3)
    w.motion_locked = False
    assert w.lc.request_shutdown("ROS", w.t)[0]
    w.run(31.8)
    assert "poweroff" not in w.actions
    w.run(0.4)
    assert w.actions[-1] == "poweroff" and [f.code for f in w.lc.take_faults()] == ["E-SAFE-002"]


def test_bus_that_does_not_empty_delays_the_poweroff_only_briefly():
    w = World()
    w.run(3)
    w.bus_v = 38.0
    w.lc.request_shutdown("ROS", w.t)
    w.run(1.9)
    assert "poweroff" not in w.actions
    w.run(0.4)
    assert w.actions[-1] == "poweroff" and not w.lc.take_faults()


def test_failed_check_lays_down_the_arms_first():
    w = World()
    w.run(3)
    w.lc.request_operation(True, w.t)
    w.run(0.5)
    w.motion_locked = False
    w.mission_ok = False                                # the mission layer has crashed, PMU and joints are fine
    assert w.run(0.1) != FAULT and w.actions == ["stop_motion"]
    assert w.run(6) != FAULT and w.actions == ["stop_motion"]
    w.motion_locked = True                              # arms parked, motion locked
    assert w.run(0.1) == FAULT and [f.code for f in w.lc.take_faults()] == ["E-SYS-001"]

    for broken in ("time", "pmu", "motion"):
        w = World()
        w.lc.cfg.motion_control = "Auftragsebene" if broken == "motion" else ""
        w.run(3)
        w.motion_locked = False
        if broken == "pmu":
            w.pmu_ok = False
        else:
            w.mission_ok = False
        w.run(0.1)
        if broken == "time":                            # nobody parks the arms: not longer than 32 s
            assert w.lc.state != FAULT
            w.run(31.5)
            assert w.lc.state != FAULT
            w.run(0.7)
        assert w.lc.state == FAULT


def test_arms_that_the_pmu_holds_go_down_first():
    """The computer was gone while the base was locked (contracts/hardware/pmu-arms-hold.md)."""
    w = World()
    w.motion_locked, w.arms_held = False, True
    assert w.run(100) == SELF_TEST and not w.actions and "Arme" in w.lc.reason    # not READY, and the 60 s do not count
    w.motion_locked, w.arms_held = True, False
    assert w.run(1.0) == READY and not w.lc.take_faults()

    w = World()                                         # it has kept running and only stood still for a moment
    w.run(3)
    w.motion_locked, w.arms_held = False, True
    assert w.run(1.0) == READY
    w.mission_ok = False                                # a planned stop would give the arms only 20 s
    assert w.run(0.1) == FAULT and not w.actions


def test_pmu_event_fault():
    f = core.pmu_event_fault("PMU 0x0406 PERMIT_LOOP_OPEN", 2, "Not-Halt-Schleife offen", "0", 1.0, "0.1.0")
    assert f.code == "E-PWR-0406" and f.component == "PMU" and "Not-Halt" in f.message
