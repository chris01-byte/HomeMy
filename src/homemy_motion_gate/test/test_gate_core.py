"""Tests of the motion gate decision logic (no ROS)."""

import math
from dataclasses import replace

import pytest

from homemy_motion_gate.gate_core import (
    AFTER_ESTOP,
    AFTER_MOTOR_FAULT,
    AFTER_POWER_LOSS,
    APP,
    CONTROLLER,
    EVERYTHING,
    MODE_CONFLICT,
    MODE_MAPPING,
    MODE_MISSION,
    MODE_OFF,
    WHEELS,
    GateConfig,
    GateInputs,
    ModeLimits,
    MotionGate,
    PowerCut,
    Stamped,
    hands_ahead,
    wheels_have_power,
)

NOW = 100.0
CONFIG = GateConfig(
    mapping_limits=ModeLimits(0.20, 0.70),
    mission_limits=ModeLimits(0.25, 0.60),
    clear_time_s=0.5,
)


def clear(v, w):
    return True, "clear"


def blocked(v, w):
    return False, "obstacle"


def mapping_inputs(command=(0.12, 0.0), now=NOW):
    return GateInputs(
        mapping_active=Stamped(True, now - 0.2),
        mission_drive_active=Stamped(False, now - 0.2),
        lifecycle_state=Stamped("READY", now - 0.5),
        estop_pressed=Stamped(False, now - 0.1),
        teleop_command=Stamped(command, now - 0.05),
        scan_received_at=now - 0.1,
    )


def mission_inputs(command=(0.2, 0.1), now=NOW):
    return GateInputs(
        mapping_active=Stamped(False, now - 0.2),
        mission_drive_active=Stamped(True, now - 0.2),
        lifecycle_state=Stamped("OPERATING", now - 0.5),
        estop_pressed=Stamped(False, now - 0.1),
        localization_ready=Stamped(True, now - 0.2),
        nav_command=Stamped(command, now - 0.05),
        scan_received_at=now - 0.1,
    )


def step(inputs, protection=clear, gate=None, now=NOW):
    gate = gate or MotionGate(CONFIG)
    return gate.step(inputs, now, protection)


def test_mapping_mode_passes_controller_commands():
    decision = step(mapping_inputs())
    assert decision.mode == MODE_MAPPING
    assert decision.open
    assert decision.command == (0.12, 0.0)


def test_mission_mode_passes_navigation_commands():
    decision = step(mission_inputs())
    assert decision.mode == MODE_MISSION
    assert decision.open
    assert decision.command == (0.2, 0.1)


def test_nothing_known_means_closed():
    decision = step(GateInputs())
    assert not decision.open
    assert decision.command == (0.0, 0.0)
    assert "mode_off" in decision.reasons
    assert "lifecycle_missing" in decision.reasons
    assert "estop_missing" in decision.reasons
    assert "scan_stale" in decision.reasons


def test_both_modes_active_is_a_conflict():
    inputs = mapping_inputs()
    inputs.mission_drive_active = Stamped(True, NOW - 0.1)
    decision = step(inputs)
    assert decision.mode == MODE_CONFLICT
    assert not decision.open


def test_stale_mode_signal_closes():
    inputs = mapping_inputs()
    inputs.mapping_active = Stamped(True, NOW - 5.0)
    decision = step(inputs)
    assert decision.mode == MODE_OFF
    assert not decision.open


def test_mapping_ignores_navigation_commands():
    inputs = mapping_inputs()
    inputs.teleop_command = None
    inputs.nav_command = Stamped((0.2, 0.0), NOW - 0.01)
    decision = step(inputs)
    assert not decision.open
    assert "command_stale" in decision.reasons


def test_mission_ignores_controller_commands():
    inputs = mission_inputs()
    inputs.nav_command = None
    inputs.teleop_command = Stamped((0.2, 0.0), NOW - 0.01)
    decision = step(inputs)
    assert not decision.open
    assert "command_stale" in decision.reasons


@pytest.mark.parametrize("state", ["BOOTING", "SELF_TEST", "FAULT", "SHUTTING_DOWN", "OFF", "nonsense"])
def test_lifecycle_states_that_close(state):
    inputs = mapping_inputs()
    inputs.lifecycle_state = Stamped(state, NOW - 0.1)
    decision = step(inputs)
    assert not decision.open
    assert "lifecycle_not_ready" in decision.reasons


@pytest.mark.parametrize("state", ["READY", "READY_LIMITED", "OPERATING"])
def test_lifecycle_states_that_allow(state):
    inputs = mapping_inputs()
    inputs.lifecycle_state = Stamped(state, NOW - 0.1)
    assert step(inputs).open


def test_stale_lifecycle_closes():
    inputs = mapping_inputs()
    inputs.lifecycle_state = Stamped("READY", NOW - 3.5)
    assert "lifecycle_stale" in step(inputs).reasons


def test_emergency_stop_pressed_missing_or_stale_closes():
    for estop, reason in (
        (Stamped(True, NOW - 0.1), "estop_pressed"),
        (None, "estop_missing"),
        (Stamped(False, NOW - 2.0), "estop_stale"),
    ):
        inputs = mapping_inputs()
        inputs.estop_pressed = estop
        decision = step(inputs)
        assert not decision.open
        assert reason in decision.reasons


def test_released_direction_pad_stops():
    # Released: teleop sends zero, and the gate passes the zero.
    decision = step(mapping_inputs((0.0, 0.0)))
    assert decision.open
    assert decision.command == (0.0, 0.0)


def test_silent_controller_stops():
    # No controller messages at all: the last command goes stale.
    inputs = mapping_inputs((0.2, 0.0))
    inputs.teleop_command = Stamped((0.2, 0.0), NOW - 0.3)
    decision = step(inputs)
    assert not decision.open
    assert decision.command == (0.0, 0.0)
    assert "command_stale" in decision.reasons


HEARD = replace(CONFIG, with_controller_link=True)


@pytest.mark.parametrize("link", [None, Stamped(False, NOW - 0.05), Stamped(True, NOW - 0.25), Stamped(True, NOW + 1.0)],
                         ids=["never heard", "lost", "the watchdog is silent", "from the future"])
def test_a_controller_that_is_not_heard_stops_whatever_its_driver_repeats(link):
    """After a silent radio loss joy_node goes on with the last direction for up to 20 s, always fresh (owner decision 2026-12-25)."""

    inputs = replace(mapping_inputs((0.2, 0.0)), controller_link=link)
    decision = step(inputs, gate=MotionGate(HEARD))
    assert not decision.open and decision.command == (0.0, 0.0) and decision.reasons == ("controller_link_lost",)
    assert step(inputs).open                                            # without a watchdog nobody asks


def test_a_controller_that_is_heard_drives_and_so_does_one_that_comes_back():
    gate = MotionGate(HEARD)
    heard = replace(mapping_inputs(), controller_link=Stamped(True, NOW - 0.05))
    assert step(heard, gate=gate).command == (0.12, 0.0)
    assert not step(replace(heard, controller_link=Stamped(False, NOW)), gate=gate).open
    assert step(heard, gate=gate).command == (0.12, 0.0)


def test_a_mission_does_not_need_the_controller():
    assert step(mission_inputs(), gate=MotionGate(HEARD)).open


def app_inputs(command=(0.12, 0.0), heard=True, **more):
    """Somebody drives with the pad in the app, and no controller has ever been heard. In a gap the last command is what was pressed."""

    said = dict(app_pad=Stamped(command, NOW - 0.05), app_pad_link=Stamped(heard, NOW - 0.05), teleop_command=None)
    return replace(mapping_inputs(), **{**said, **more})


def test_the_pad_of_the_app_drives_without_a_controller():
    decision = step(app_inputs(), gate=MotionGate(HEARD))
    assert decision.open and decision.command == (0.12, 0.0) and decision.steered_by == APP
    assert step(app_inputs((9.0, 9.0))).command == (0.20, 0.70), "clamped like everything"
    assert step(app_inputs((math.nan, 0.0))).reasons == ("command_invalid",)


@pytest.mark.parametrize("silent", [
    dict(heard=False), dict(app_pad_link=None), dict(app_pad_link=Stamped(True, NOW - 0.25)), dict(app_pad=Stamped((0.12, 0.0), NOW - 0.25)),
], ids=["the phone", "never heard", "the program behind the pad", "no command"])
def test_a_phone_that_is_not_heard_drives_nothing_whatever_was_pressed_last(silent):
    decision = step(app_inputs(**silent), gate=MotionGate(HEARD))
    assert not decision.open and decision.command == (0.0, 0.0)
    assert decision.reasons == ("controller_link_lost", "command_stale") and decision.steered_by is None


@pytest.mark.parametrize("controller, app, drives, command", [
    ((0.20, 0.0), (0.0, 0.40), CONTROLLER, (0.20, 0.0)),        # both press
    ((0.0, 0.0), (0.0, 0.40), APP, (0.0, 0.40)),                # the controller lies on the table
    ((0.20, 0.0), (0.0, 0.0), CONTROLLER, (0.20, 0.0)),         # the app shows its pad, and nobody presses it
])
def test_the_controller_goes_first(controller, app, drives, command):
    heard = replace(app_inputs(app), teleop_command=Stamped(controller, NOW - 0.05), controller_link=Stamped(True, NOW - 0.05))
    decision = step(heard, gate=MotionGate(HEARD))
    assert (decision.open, decision.steered_by, decision.command) == (True, drives, command)


def test_a_controller_that_is_lost_while_it_presses_does_not_go_first():
    lost = replace(app_inputs((0.0, 0.40)), teleop_command=Stamped((0.20, 0.0), NOW - 0.05), controller_link=Stamped(False, NOW - 0.05))
    assert step(lost, gate=MotionGate(HEARD)).command == (0.0, 0.40)


def test_the_pad_of_the_app_moves_nothing_without_the_mode_and_in_a_mission():
    off = replace(app_inputs(), mapping_active=Stamped(False, NOW - 0.2))
    assert not step(off).open
    mission = replace(mission_inputs(), app_pad=Stamped((0.12, 0.0), NOW - 0.05), app_pad_link=Stamped(True, NOW - 0.05))
    assert step(mission).command == (0.2, 0.1) and step(mission).steered_by is None


def test_after_an_emergency_stop_a_phone_in_a_gap_has_not_let_go():
    gate = MotionGate(CONFIG)
    assert step(app_inputs(estop_pressed=Stamped(True, NOW)), gate=gate).reasons == ("estop_pressed",)
    in_a_gap, pressed_again, let_go = app_inputs(heard=False), app_inputs(), app_inputs((0.0, 0.0))
    for inputs in (in_a_gap, pressed_again, let_go):            # the zero is heard, told once, and counts from then on
        decision = step(inputs, gate=gate)
        assert not decision.open and AFTER_ESTOP in decision.reasons
    assert step(app_inputs(), gate=gate).open


@pytest.mark.parametrize("controller, app", [((0.0, 0.0), (0.12, 0.0)), ((0.12, 0.0), (0.0, 0.0))])
def test_whoever_still_presses_after_an_emergency_stop_learns_why_nothing_moves(controller, app):
    """The other one lies on the table and could drive at once: open, with a zero, and no word to the one who presses."""

    both = replace(app_inputs(app), teleop_command=Stamped(controller, NOW - 0.05))
    gate = MotionGate(CONFIG)
    gate.stopped(AFTER_ESTOP)
    for _ in range(3):
        decision = step(both, gate=gate)
        assert (decision.open, decision.reasons) == (False, (AFTER_ESTOP,))


def test_who_never_lets_go_after_an_emergency_stop_does_not_lock_the_other_one():
    dead_controller = Stamped((0.12, 0.0), NOW - 60.0)          # its battery went flat while somebody pressed
    dead_phone = Stamped((0.12, 0.0), NOW - 60.0)
    gate = MotionGate(CONFIG)
    gate.stopped(AFTER_ESTOP)
    step(replace(app_inputs((0.0, 0.0)), teleop_command=dead_controller), gate=gate)
    assert step(replace(app_inputs(), teleop_command=dead_controller), gate=gate).steered_by == APP
    gate = MotionGate(CONFIG)
    gate.stopped(AFTER_ESTOP)
    step(replace(mapping_inputs((0.0, 0.0)), app_pad=dead_phone), gate=gate)
    assert step(replace(mapping_inputs(), app_pad=dead_phone), gate=gate).steered_by == CONTROLLER


def test_stale_command_closes():
    inputs = mapping_inputs()
    inputs.teleop_command = Stamped((0.1, 0.0), NOW - 0.3)
    assert "command_stale" in step(inputs).reasons


def test_mission_needs_localization():
    inputs = mission_inputs()
    inputs.localization_ready = Stamped(False, NOW - 0.1)
    assert "localization_not_ready" in step(inputs).reasons
    inputs.localization_ready = None
    assert "localization_not_ready" in step(inputs).reasons


def test_while_it_steers_by_the_edge_of_a_table_a_mission_needs_no_localization():
    inputs = mission_inputs()
    inputs.localization_ready = Stamped(False, NOW - 0.1)
    for says, open_ in ((Stamped(True, NOW - 0.29), True), (Stamped(True, NOW - 0.31), False), (Stamped(False, NOW), False)):
        inputs.steers_by_edge = says
        decision = step(inputs)
        assert decision.open is open_ and decision.reasons == (() if open_ else ("localization_not_ready",))
    inputs.steers_by_edge, inputs.scan_received_at = Stamped(True, NOW), NOW - 0.5
    assert step(inputs).reasons == ("scan_stale",)                      # everything else counts as always


def test_mapping_does_not_need_localization():
    inputs = mapping_inputs()
    inputs.localization_ready = None
    assert step(inputs).open


def test_stale_scan_closes():
    inputs = mapping_inputs()
    inputs.scan_received_at = NOW - 0.5
    assert "scan_stale" in step(inputs).reasons


def test_commands_are_clamped_to_the_mode_limits():
    decision = step(mapping_inputs((1.0, -3.0)))
    assert decision.command == (0.20, -0.70)
    decision = step(mission_inputs((-1.0, 3.0)))
    assert decision.command == (-0.25, 0.60)


@pytest.mark.parametrize("bad", [(math.nan, 0.0), (0.0, math.inf)])
def test_non_finite_commands_close(bad):
    decision = step(mapping_inputs(bad))
    assert not decision.open
    assert "command_invalid" in decision.reasons


def test_protection_sees_the_clamped_command():
    seen = []

    def protection(v, w):
        seen.append((v, w))
        return True, "clear"

    step(mapping_inputs((5.0, 0.0)), protection=protection)
    assert seen == [(0.20, 0.0)]


def test_obstacle_blocks_and_heals_after_the_clear_time():
    gate = MotionGate(CONFIG)
    inputs = mapping_inputs((0.12, 0.0), now=NOW)
    assert step(inputs, blocked, gate, NOW).reasons == ("obstacle",)

    later = NOW + 0.2
    inputs = mapping_inputs((0.12, 0.0), now=later)
    decision = step(inputs, clear, gate, later)
    assert not decision.open
    assert decision.reasons == ("obstacle_clear_wait",)

    healed = NOW + 0.6
    inputs = mapping_inputs((0.12, 0.0), now=healed)
    decision = step(inputs, clear, gate, healed)
    assert decision.open
    assert decision.command == (0.12, 0.0)


def test_by_hand_nothing_looks_out_for_obstacles_but_everything_else_stays():
    """Owner decision 2026-12-23. A mission keeps its protection, whatever the switch says."""

    config = replace(CONFIG, protect_manual_driving=False)
    by_hand = mapping_inputs((1.0, 0.0))
    by_hand.scan_received_at = None
    decision = step(by_hand, blocked, MotionGate(config))
    assert decision.open and decision.command == (0.20, 0.0)             # still not faster than allowed
    for change, reason in ((dict(estop_pressed=Stamped(True, NOW)), "estop_pressed"),
                           (dict(estop_pressed=None), "estop_missing"),
                           (dict(lifecycle_state=Stamped("FAULT", NOW)), "lifecycle_not_ready"),
                           (dict(teleop_command=Stamped((0.1, 0.0), NOW - 0.3)), "command_stale"),
                           (dict(mission_drive_active=Stamped(True, NOW)), "mode_conflict")):
        decision = step(replace(by_hand, **change), clear, MotionGate(config))
        assert not decision.open and reason in decision.reasons, reason
    assert step(mission_inputs(), blocked, MotionGate(config)).reasons == ("obstacle",)
    blind = mission_inputs()
    blind.scan_received_at = None
    assert step(blind, clear, MotionGate(config)).reasons == ("scan_stale",)


def test_standstill_during_clear_time_is_open_with_zero():
    gate = MotionGate(CONFIG)
    step(mapping_inputs((0.12, 0.0)), blocked, gate, NOW)
    later = NOW + 0.1
    decision = step(mapping_inputs((0.0, 0.0), now=later), clear, gate, later)
    assert decision.open
    assert decision.command == (0.0, 0.0)


def test_closed_gate_never_latches():
    gate = MotionGate(CONFIG)
    inputs = mapping_inputs()
    inputs.lifecycle_state = Stamped("FAULT", NOW - 0.1)
    assert not step(inputs, clear, gate, NOW).open
    later = NOW + 1.0
    assert step(mapping_inputs(now=later), clear, gate, later).open


def with_estop(inputs, pressed):
    return replace(inputs, estop_pressed=Stamped(pressed, NOW))


@pytest.mark.parametrize("inputs, let_go", [
    (mission_inputs(), {"mission_drive_active": Stamped(False, NOW)}),          # the mission has ended
    (mapping_inputs(), {"teleop_command": Stamped((0.0, 0.0), NOW)}),           # the direction pad has been let go
])
def test_after_an_emergency_stop_the_robot_waits_for_a_new_order(inputs, let_go):
    gate = MotionGate(CONFIG)
    assert step(inputs, gate=gate).open
    assert step(with_estop(inputs, True), gate=gate).reasons == ("estop_pressed",)
    for _ in range(3):          # released, and what asked for motion goes on asking
        decision = step(with_estop(inputs, False), gate=gate)
        assert decision.command == (0.0, 0.0) and decision.reasons == (AFTER_ESTOP,)
    assert step(replace(inputs, **let_go), gate=gate).command == (0.0, 0.0)
    decision = step(inputs, gate=gate)
    assert decision.open and decision.command != (0.0, 0.0)


def test_what_ends_while_the_button_is_pressed_has_ended():
    gate = MotionGate(CONFIG)
    step(with_estop(mission_inputs(), True), gate=gate)
    step(replace(with_estop(mission_inputs(), True), mission_drive_active=Stamped(False, NOW)), gate=gate)
    step(replace(mission_inputs(), mission_drive_active=Stamped(False, NOW)), gate=gate)
    assert step(mission_inputs(), gate=gate).open


def test_an_emergency_stop_between_two_cycles_counts():
    for why in (AFTER_ESTOP, AFTER_POWER_LOSS):
        gate = MotionGate(CONFIG)
        assert step(mission_inputs(), gate=gate).open
        gate.stopped(why)
        assert step(mission_inputs(), gate=gate).reasons == (why,)


def test_who_falls_silent_has_not_let_go():
    """The order may still run in a mission manager that hangs, and the pad may still be held when the radio link comes back."""

    gate = MotionGate(CONFIG)
    gate.stopped(AFTER_ESTOP)
    silent = replace(mission_inputs(), mission_drive_active=Stamped(True, NOW - 60.0))
    assert not step(silent, gate=gate).open
    assert step(mission_inputs(), gate=gate).reasons == (AFTER_ESTOP,)

    gate.stopped(AFTER_ESTOP)
    silent = replace(mapping_inputs(), teleop_command=Stamped((0.12, 0.0), NOW - 60.0))
    assert set(step(silent, gate=gate).reasons) == {AFTER_ESTOP, "command_stale"}
    assert step(mapping_inputs(), gate=gate).reasons == (AFTER_ESTOP,)


def test_a_controller_switched_off_with_the_pad_pressed_does_not_lock_the_missions():
    gate = MotionGate(CONFIG)
    held = Stamped((0.12, 0.0), NOW - 600.0)
    idle = replace(mission_inputs(), mission_drive_active=Stamped(False, NOW), teleop_command=held)
    gate.stopped(AFTER_ESTOP)
    step(idle, gate=gate)
    assert step(idle, gate=gate).reasons == ("mode_off",)
    assert step(replace(mission_inputs(), teleop_command=held), gate=gate).open


def test_a_mission_manager_that_never_comes_back_does_not_lock_the_direction_pad():
    gate = MotionGate(CONFIG)
    gate.stopped(AFTER_ESTOP)
    by_hand = replace(mapping_inputs(), mission_drive_active=Stamped(True, NOW - 60.0))
    assert not step(by_hand, gate=gate).open
    step(replace(by_hand, teleop_command=Stamped((0.0, 0.0), NOW)), gate=gate)
    assert step(by_hand, gate=gate).open


def test_a_drive_that_cannot_go_on_or_falls_silent_closes_until_it_is_back():
    gate = MotionGate(CONFIG)
    for ready, open_ in ((None, True), (Stamped(True, NOW), True), (Stamped(False, NOW), False), (Stamped(True, NOW - 1.5), False),
                         (Stamped(True, NOW), True)):
        for inputs in (mission_inputs(), mapping_inputs()):
            decision = step(replace(inputs, drive_ready=ready), gate=gate)
            assert decision.open is open_ and decision.reasons == (() if open_ else ("drive_not_ready",))


def test_who_leads_through_a_narrow_door_must_be_heard():
    """door_path had crashed in the 68 cm door. The robot followed its last path for six more seconds, cut off the bend round the handle, and
    from there only the way back led on, which nobody knew any more (whole software, 2026-12-26)."""

    gate, at = MotionGate(CONFIG), lambda inputs, leads, ago: replace(inputs, door_path_leads=Stamped(leads, NOW - ago))     # noqa: E731
    assert step(mission_inputs(), gate=gate).open                           # nobody has ever led: an older door_path, or none
    assert step(at(mission_inputs(), True, 0.9), gate=gate).open
    decision = step(at(mission_inputs(), True, 1.1), gate=gate)
    assert not decision.open and decision.reasons == ("door_path_silent",)
    assert step(at(mission_inputs(), True, 0.1), gate=gate).open            # it is back
    assert step(at(mission_inputs(), False, 60.0), gate=gate).open          # crashed away from every door
    assert step(at(mapping_inputs(), True, 60.0), gate=gate).open           # by hand
    over = at(replace(mission_inputs(), mission_drive_active=Stamped(False, NOW)), True, 60.0)
    step(over, gate=gate)
    assert step(replace(over, mission_drive_active=Stamped(True, NOW)), gate=gate).open       # the next order begins without a word from it


def test_an_idle_robot_takes_the_next_order_right_after_the_release():
    gate, idle = MotionGate(CONFIG), replace(mission_inputs(), mission_drive_active=Stamped(False, NOW))
    step(with_estop(idle, True), gate=gate)
    assert step(idle, gate=gate).reasons == ("mode_off", AFTER_ESTOP)       # told once
    assert step(idle, gate=gate).reasons == ("mode_off",)
    assert step(mission_inputs(), gate=gate).open


def test_invalid_configuration_is_refused():
    with pytest.raises(ValueError):
        GateConfig(mapping_limits=ModeLimits(0.2, 0.7), mission_limits=ModeLimits(0.2, 0.7), command_timeout_s=0.0)
    with pytest.raises(ValueError):
        ModeLimits(-0.1, 0.5)


def test_the_power_goes_from_the_wheels_when_nothing_else_stops_them_and_from_the_arms_only_if_that_fails():
    def asked(steps, cut=None):
        """steps: (seconds, cannot_stop, turning, is the drive heard, do the wheels have power). Returns when it asked for what."""

        cut, now, heard, times = cut or PowerCut(drive_timeout_s=1.0, again_s=0.3, all_after_s=0.5), 0.0, 0.0, []
        for seconds, cannot_stop, turning, is_heard, power in steps:
            for _ in range(round(seconds / 0.05)):
                now += 0.05
                heard = now if is_heard else heard
                if what := cut.step(now, cannot_stop, turning, heard, power):
                    times.append((round(now, 2), what))
        return times

    drives, stands = (1.0, False, True, True, True), (1.0, False, False, True, True)
    one, nobody = [(1.05, WHEELS)], [(1.05, WHEELS), (1.35, WHEELS), (1.65, EVERYTHING)]
    assert asked([stands, drives, stands]) == []
    assert asked([drives, (0.1, True, True, True, True), (1.0, True, True, True, False)]) == one        # the wire of a motor breaks
    assert asked([drives, (0.7, True, True, True, True), stands]) == nobody             # nobody cuts it, and then the drive stops it
    assert asked([drives, (0.7, True, True, True, None), stands]) == nobody             # nothing is known of the PMU
    assert asked([drives, (1.2, False, True, False, True)]) == [(pytest.approx(2.0, abs=0.06), WHEELS)]     # the drive program has died
    assert asked([stands, (3.0, False, False, False, True)]) == []                      # while the wheels stood
    # An emergency stop on the way: the power goes first, and when it comes back the motors take a while to answer.
    assert asked([drives, (0.3, False, True, True, False), (3.0, True, True, True, False), (2.0, True, True, True, True), stands]) == []
    # And later it happens in earnest.
    cut = PowerCut(drive_timeout_s=1.0, again_s=0.3)
    assert asked([drives, (0.1, True, True, True, True), (1.0, True, True, True, False), stands, drives, (0.1, True, True, True, True)],
                 cut) == [(1.05, WHEELS), (4.15, WHEELS)]


@pytest.mark.parametrize("takes, power, everything_after_s", [
    (True, None, None),                     # in a planned stop: the state does not say that the wheels are off, but the arms are on their way down
    (True, False, None),
    (True, True, 0.5),                      # it says so, and motion stays enabled: that cannot be
    (False, True, 0.05),                    # it refuses, for example an older power board
])
def test_the_arms_keep_their_power_if_the_pmu_takes_the_order_for_the_wheels(takes, power, everything_after_s):
    cut, asked = PowerCut(drive_timeout_s=1.0, again_s=0.3, all_after_s=0.5), []
    assert cut.step(10.0, True, True, 10.0, True) == WHEELS
    cut.answered(takes)
    for i in range(1, 19):
        if what := cut.step(10.0 + 0.05 * i, True, True, 10.0, power):
            asked.append((round(0.05 * i, 2), what))
    assert (asked[0] if asked else None) == (everything_after_s and (everything_after_s, EVERYTHING)) and WHEELS not in dict(asked).values()


def test_do_the_wheels_have_power():
    """Their voltage may be gone only a minute after their switch has opened, so the state of the motion counts, except in a planned stop."""

    assert [wheels_have_power(state, "on") for state in ("ENABLED", "ARMS_ONLY", "HOLDING", "LOCKED", "CHECKING", "ARMING", None)] == [True] + 6 * [False]
    assert [wheels_have_power("STOPPING_PLANNED", power) for power in ("on", "", None, "off")] == [None, None, None, False]
    assert wheels_have_power("ENABLED", "") is True


def test_a_drive_that_was_never_heard_is_not_silent():
    assert not PowerCut().step(100.0, False, True, None, True)


def test_a_failed_motor_waits_for_a_new_order_like_an_emergency_stop():
    gate = MotionGate(CONFIG)
    gate.stopped(AFTER_MOTOR_FAULT)
    assert gate.waiting == dict.fromkeys((MODE_MISSION, CONTROLLER, APP), AFTER_MOTOR_FAULT)


def with_arms(**arms):
    """The inputs of a mission on a robot with arms; each arm: its pose, or None if it was never heard, or (pose, age in s)."""

    stamped = {arm: pose and Stamped(*((pose, NOW - 0.05) if isinstance(pose, str) else (pose[0], NOW - pose[1]))) for arm, pose in arms.items()}
    return replace(mission_inputs(), arms=stamped)


@pytest.mark.parametrize("arms, reason, ahead", [
    (dict(rechts="hanging", links="hanging"), None, False),
    (dict(rechts="carrying", links="hanging"), None, True),
    (dict(rechts="carrying", links="reaching_out"), "arm_reaches_out", True),
    (dict(rechts="hanging", links=None), "arms_silent", True),
    (dict(rechts=("hanging", 0.8), links="hanging"), "arms_silent", True),
])
def test_missions_drive_only_with_arms_that_hang_or_carry(arms, reason, ahead):
    config = replace(CONFIG, with_arms=True)
    decision = step(with_arms(**arms), gate=MotionGate(config))
    assert (list(decision.reasons), decision.open) == (([reason], False) if reason else ([], True))
    assert hands_ahead(with_arms(**arms), NOW, config) is ahead


def test_at_a_table_an_arm_may_reach_out_but_must_be_heard():
    gate = lambda: MotionGate(replace(CONFIG, with_arms=True))                      # noqa: E731
    there = replace(with_arms(rechts="reaching_out", links="hanging"), steers_by_edge=Stamped(True, NOW - 0.05))
    assert step(there, gate=gate()).open
    assert list(step(replace(there, arms={"rechts": None}), gate=gate()).reasons) == ["arms_silent"]


@pytest.mark.parametrize("by_edge", [False, True])
def test_while_an_arm_lays_itself_down_the_robot_stands_wherever_it_is(by_edge):
    """Nobody has checked what is below it (arm repository, contracts/zustaende.md). Whoever drives by hand sees that himself."""

    there = replace(with_arms(rechts="carrying", links="hanging"), arms_go_down={"rechts": True}, steers_by_edge=Stamped(by_edge, NOW - 0.05))
    gate = MotionGate(replace(CONFIG, with_arms=True))
    assert list(step(there, gate=gate).reasons) == ["arm_goes_down"]
    assert step(replace(there, arms_go_down={"rechts": False}), gate=gate).open


def test_without_arms_nobody_waits_for_them():
    assert step(with_arms(rechts=None)).open and not hands_ahead(with_arms(rechts=None), NOW, CONFIG)


def test_who_drives_by_hand_is_not_held_by_an_arm():
    inputs = replace(mapping_inputs(), arms=with_arms(rechts="reaching_out").arms)
    assert step(inputs, gate=MotionGate(replace(CONFIG, with_arms=True))).open
