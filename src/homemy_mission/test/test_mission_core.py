"""Tests of the mission logic (no ROS)."""

import json
import re
from pathlib import Path

import pytest

from homemy_mission.mission_core import (
    ENDING,
    NO_PROGRESS_S,
    PHASE_WAITING_RETRY,
    STATE_CANCELED,
    STATE_FAILED,
    STATE_RUNNING,
    STATE_SUCCEEDED,
    STOPPED_HINTS,
    TABLE_RESULTS,
    CommandError,
    Mission,
    MissionPolicy,
    Preconditions,
    ended_by,
    latch_waits_for,
    parse_command,
    start_block_reason,
)

FP = "a" * 64


def text(**payload):
    return json.dumps(payload)


def test_parse_go_to_room_by_id_or_name():
    command = parse_command(text(command="go_to_room", request_id="ios-1", room_id="room-1"))
    assert (command.command, command.room_id, command.room_name) == ("go_to_room", "room-1", None)
    command = parse_command(text(command="go_to_room", request_id="ios-2", room="Küche"))
    assert command.room_name == "Küche"


def test_parse_cancel():
    assert parse_command(text(command="cancel", request_id="ios-3")).command == "cancel"


@pytest.mark.parametrize(
    "payload",
    [
        "not json",
        "[]",
        text(command="go_to_room", room_id="r"),
        text(command="go_to_room", request_id="bad id!", room_id="r"),
        text(command="go_to_room", request_id="ios-1"),
        text(command="go_to_room", request_id="ios-1", room_id=""),
        text(command="go_to_room", request_id="ios-1", room_id=3),
        text(command="go_to_room", request_id="ios-1", room_id="r", speed=2),
        text(command="cancel", request_id="ios-1", room_id="r"),
        text(command="explore", request_id="ios-1"),
        "x" * 5000,
    ],
)
def test_invalid_commands_are_refused(payload):
    with pytest.raises(CommandError):
        parse_command(payload)


def test_refusal_keeps_the_request_id_when_known():
    with pytest.raises(CommandError) as error:
        parse_command(text(command="explore", request_id="ios-9"))
    assert error.value.request_id == "ios-9"


def ready(**changes):
    values = dict(mapping_active=False, emergency_stop=False, drive_ready=True, lifecycle_ready=True, localization_ready=True,
                  localization_map_fingerprint=FP, rooms_map_fingerprint=FP, navigation_available=True)
    values.update(changes)
    return Preconditions(**values)


def test_start_needs_every_precondition():
    assert start_block_reason(False, ready()) is None
    assert start_block_reason(True, ready()) == "busy"
    assert start_block_reason(False, ready(mapping_active=True)) == "mapping_active"
    assert start_block_reason(False, ready(emergency_stop=True, drive_ready=False)) == "emergency_stop"
    assert start_block_reason(False, ready(drive_ready=False, lifecycle_ready=False)) == "drive_not_ready"
    assert start_block_reason(False, ready(lifecycle_ready=False)) == "not_ready"
    assert start_block_reason(False, ready(localization_map_fingerprint=None)) == "no_map"
    assert start_block_reason(False, ready(rooms_map_fingerprint="b" * 64)) == "rooms_not_bound"
    assert start_block_reason(False, ready(rooms_map_fingerprint=None)) == "rooms_not_bound"
    assert start_block_reason(False, ready(localization_ready=False)) == "not_localized"
    assert start_block_reason(False, ready(navigation_available=False)) == "navigation_unavailable"


def mission(**policy):
    return Mission("room-1", "Küche", (1.0, 2.0, 0.0), MissionPolicy(**policy), started_at=100.0)


def test_successful_drive():
    m = mission()
    m.driving(101.0)
    m.arrived(130.0)
    assert m.state == STATE_SUCCEEDED and not m.running


def test_failed_drive_waits_and_retries_then_ends():
    m = mission(max_attempts=2, retry_wait_s=3.0)
    m.driving(101.0)
    m.drive_failed(120.0, "aborted")
    assert m.state == STATE_RUNNING and m.attempt == 2
    assert not m.goal_due(122.0)
    assert m.goal_due(123.0)
    m.driving(123.0)
    m.drive_failed(140.0, "aborted")
    assert m.state == STATE_FAILED and m.result == "aborted"


def test_the_attempts_count_for_one_place():
    """On a way of 9 m two harmless failures, 5 m apart, had left only one more for the rest (whole software, 2026-12-25)."""

    m = mission(retry_wait_s=0.0)
    counts = []
    for left in (8.8, 8.7, 3.0, 2.9, 2.8):
        m.distance_remaining_m = left
        counts.append(m.attempt)
        m.drive_failed(110.0, "navigation_failed:105")
    assert counts == [1, 2, 3, 2, 3] and m.state == STATE_FAILED        # the third at the second place is the last


def test_it_does_not_go_on_failing_for_ever_however_far_it_gets():
    m = mission(retry_wait_s=0.0)
    for k in range(9):
        assert m.running
        m.distance_remaining_m = 20.0 - 1.5 * k
        m.drive_failed(110.0, "navigation_failed:105")
    assert m.state == STATE_FAILED


@pytest.mark.parametrize("left", [(None, None, None), (None, 5.0, 4.9), (5.0, 7.0, 6.5)])
def test_without_coming_closer_three_attempts_are_all(left):
    m = mission(retry_wait_s=0.0)
    for metres in left:
        m.distance_remaining_m = metres
        m.drive_failed(110.0, "navigation_failed:207")
    assert m.state == STATE_FAILED


def test_it_does_not_try_again_before_the_position_is_trusted():
    """While it looks again where it is, there is nothing to plan from."""

    m = mission(retry_wait_s=3.0)
    m.step_done(100.5)                      # away from the table, now it drives with Nav2
    m.driving(101.0)
    m.drive_failed(120.0, "navigation_failed:208")
    assert not m.localization(False, 120.5) and not m.goal_due(125.0)
    assert not m.localization(True, 126.0) and m.goal_due(126.0)


def no_way(m, now):
    m.driving(now - 0.5)
    m.drive_failed(now, "navigation_failed:208", shut=True)


def test_while_the_way_is_shut_it_waits_for_two_minutes():
    """Somebody stood in the kitchen door for 25 s, and the mission had used up its attempts after 14 (simulation, 2026-12-25)."""

    m = mission(retry_wait_s=3.0)
    no_way(m, 110.0)
    now = 110.0
    while now < 229.0:
        assert m.running and m.attempt == 1 and m.failures == 0 and m.phase == PHASE_WAITING_RETRY
        assert not m.goal_due(now + 2.9) and m.goal_due(now + 3.0)
        now += 4.0
        no_way(m, now)
    assert now == 230.0 and m.state == STATE_FAILED and m.result == "navigation_failed:208"


def test_every_time_that_the_way_is_shut_it_waits_anew_but_not_for_ever():
    m = mission(retry_wait_s=3.0, max_pauses=2)
    for since in (110.0, 260.0):
        for now in range(int(since), int(since) + 100, 5):
            no_way(m, float(now))
            assert m.running and m.attempt == 1
    for attempt in (1, 2, 3):                                           # the third time it counts like any other failure
        assert m.running and m.attempt == attempt
        no_way(m, 400.0 + 5.0 * attempt)
    assert m.state == STATE_FAILED


def test_standing_still_for_long_is_no_new_beginning():
    """Nav2 needs 20 s to notice that the robot does not get on. Each time the two minutes began anew (build server, 2026-12-25)."""

    m, now = mission(retry_wait_s=3.0), 110.0
    while m.running:
        m.driving(now)
        now += NO_PROGRESS_S + 0.4
        m.drive_failed(now, "navigation_failed:105", shut=True, held_up_for=NO_PROGRESS_S)
        now += 3.0
    assert 230.0 <= now <= 260.0 and m.pauses == 1 and m.failures == 0
    nav2 = Path(__file__).resolve().parents[2] / "homemy_navigation" / "config" / "nav2.yaml"
    assert f"movement_time_allowance: {NO_PROGRESS_S}" in nav2.read_text(encoding="utf-8")


def test_without_patience_a_shut_way_costs_attempts_as_it_did_before():
    m = mission(retry_wait_s=3.0, shut_grace_s=0.0)
    for attempt in (1, 2, 3):
        assert m.running and m.attempt == attempt
        no_way(m, 110.0 + 4.0 * attempt)
    assert m.state == STATE_FAILED


def test_other_failures_still_cost_attempts_while_the_way_is_shut():
    m = mission(retry_wait_s=3.0)
    no_way(m, 110.0)
    m.drive_failed(116.0, "navigation_failed:105")
    assert m.attempt == 2 and m.failures == 1


def test_while_the_protection_lacks_an_input_no_attempt_is_lost():
    """The L2 was missing for 15 s, and the mission had used up its three attempts after 11 (simulation, 2026-12-24)."""

    m = mission(retry_wait_s=3.0)
    m.driving(101.0)
    assert not m.protection("no present obstacle cloud", 110.0)
    m.drive_failed(110.6, "navigation_failed:207")                      # the costmap is too old
    assert m.running and m.attempt == 1 and m.phase == PHASE_WAITING_RETRY
    assert not m.protection("no present obstacle cloud", 124.9) and not m.goal_due(124.9)
    assert not m.protection("", 125.0) and m.goal_due(125.0)
    m.driving(125.1)
    m.drive_failed(140.0, "navigation_failed:105")                      # long after that something else is wrong
    assert m.attempt == 2


def test_a_short_gap_that_is_over_when_the_drive_ends_costs_no_attempt_either():
    m = mission(retry_wait_s=3.0)
    m.driving(101.0)
    m.protection("no present obstacle cloud", 110.0)
    m.protection("", 110.4)
    m.drive_failed(110.9, "navigation_failed:207")
    assert m.attempt == 1 and not m.goal_due(113.8) and m.goal_due(113.9)


def test_it_does_not_wait_for_the_protection_for_ever():
    m = mission(protection_grace_s=180.0, max_pauses=2, retry_wait_s=0.0)
    assert not m.protection("no present obstacle cloud", 110.0) and not m.protection("no present obstacle cloud", 289.0)
    assert m.protection("no present obstacle cloud", 291.0)
    m = mission(protection_grace_s=180.0, max_pauses=2, retry_wait_s=0.0)
    for t in (110.0, 120.0, 130.0, 140.0, 150.0):                       # it comes and goes, and the robot never gets on
        m.protection("no present obstacle cloud", t)
        m.drive_failed(t + 0.6, "navigation_failed:207")
        m.protection("", t + 1.0)
    assert m.state == STATE_FAILED and m.pauses == 2 and m.attempt == 3


@pytest.mark.parametrize("state, missing, person, in_the_way", [
    ("open", "", False, False),
    ("closed: stopped: invalid source; waits for: no present obstacle cloud", "no present obstacle cloud", False, False),
    ("closed: stopped: stop_zone; waits for a clear way", "", False, True),
    ("closed: stopped: stop_zone; goes back to look again", "", False, True),
    ("closed: start; needs a person", "", True, False),
    ("", "", False, False),
])
def test_what_the_stop_latch_waits_for(state, missing, person, in_the_way):
    assert latch_waits_for(state) == (missing, person, in_the_way)


def test_lost_position_waits_a_bounded_time():
    m = mission(localization_grace_s=10.0)
    assert not m.localization(False, 101.0)
    assert not m.localization(False, 110.0)
    assert not m.localization(True, 111.0)  # back in time: the run continues
    assert not m.localization(False, 112.0)
    assert m.localization(False, 122.5)


def test_away_from_a_table_no_position_is_needed_and_the_time_there_does_not_count():
    m = mission(localization_grace_s=10.0)
    m.retry_at = 100.0
    assert not m.localization(False, 101.0, by_the_edge=True) and m.goal_due(101.0)         # LEAVE is the first step
    m.driving(102.0)
    assert not m.localization(False, 130.0, by_the_edge=True)
    m.step_done(131.0)
    assert not m.localization(False, 139.9) and not m.goal_due(139.9)                       # but to plan a way one is
    assert m.localization(False, 140.1)


def test_cancel_ends_the_mission():
    m = mission()
    m.cancel(105.0, "app_cancel")
    assert m.state == STATE_CANCELED and m.result == "app_cancel"


def test_status_shape():
    status = mission().as_dict()
    assert set(status) == {"state", "command", "room_id", "room_name", "phase", "attempt",
                           "max_attempts", "distance_remaining_m", "result"}


def test_invalid_policy_is_refused():
    with pytest.raises(ValueError):
        MissionPolicy(max_attempts=0)
    with pytest.raises(ValueError):
        MissionPolicy(retry_wait_s=float("nan"))


def test_only_an_emergency_stop_and_failed_motors_end_a_mission_at_the_motion_gate():
    assert ended_by(["mode_off"]) is ended_by([]) is None
    for heals in ("estop_missing", "estop_stale", "lifecycle_stale", "scan_stale", "localization_not_ready", "obstacle"):
        assert ended_by([heals, "command_stale"]) is None
    assert ended_by(["estop_pressed", "command_stale"]) == ended_by(["after_estop"]) == "emergency_stop"
    assert ended_by(["after_motor_power_loss"]) == "motor_power_lost"
    assert ended_by(["drive_not_ready", "after_motor_fault"]) == "motor_fault"


def test_an_order_to_a_table_names_a_place_on_it_and_perhaps_an_arm():
    def order(**more):
        return parse_command(json.dumps({"command": "go_to_table", "room_id": "a", "request_id": "r", **more}))

    assert order(table={"x": 1, "y": -2.5}).table == (1.0, -2.5, 0.0, "")               # 0: nobody knows how high it is
    assert order(table={"x": 1, "y": 2}, arm="rechts").table == (1.0, 2.0, 0.0, "rechts")
    assert order(table={"x": 1, "y": 2, "z": 0.62}).table == (1.0, 2.0, 0.62, "")       # a board in a shelf
    assert order(table={"x": 1, "y": 2}).start is None
    assert order(table={"x": 1, "y": 2}, start={"x": 0, "y": 1, "yaw": 1.5}).start == (0.0, 1.0, 1.5)
    for wrong in ({}, {"table": {"x": 1, "y": 2, "z": None}}, {"table": {"x": 1, "y": 2, "z": 0.7, "w": 1}}, {"table": {"x": 1, "z": 0.7}},
                  {"table": {"x": 1, "y": 2}, "start": {"x": 0, "y": 1, "yaw": 0, "z": 1}}, {"table": {"x": 1, "y": 2}, "start": {"x": 0, "y": 1}}, {"table": {"x": 1, "y": 2}, "start": None}, {"table": [1, 2]}, {"table": {"x": 1}}, {"table": {"x": 1, "y": "2"}}, {"table": {"x": 1, "y": True}},
                  {"table": {"x": 1, "y": 2}, "arm": "left"}, {"table": {"x": 1, "y": 2}, "speed": 1}):
        with pytest.raises(CommandError):
            order(**wrong)
    with pytest.raises(CommandError):
        parse_command('{"command": "go_to_room", "room_id": "a", "request_id": "r", "table": {"x": 1, "y": 2}}')
    with pytest.raises(CommandError):
        parse_command('{"command": "go_to_table", "room_id": "a", "request_id": "r", "table": {"x": NaN, "y": 2}}')


def test_the_contract_and_the_app_have_words_for_every_result():
    """The app showed a bare "too_close": the new result was in the contract, and nobody had told the app (found by the PMU session, 2026-12-25)."""

    repository = Path(__file__).resolve().parents[3]
    [row] = [line for line in (repository / "contracts" / "api" / "app-bridge.md").read_text(encoding="utf-8").splitlines()
             if line.startswith("| `mission.result` |")]
    promised = set(re.findall(r"`([a-z_]+)(?::<code>)?`", row.split("|")[2]))
    assert {*ENDING.values(), *TABLE_RESULTS.values(), *STOPPED_HINTS} <= promised
    swift = (repository / "ios" / "HomeMy" / "HomeMy" / "Models" / "MissionModels.swift").read_text(encoding="utf-8")
    words = swift[swift.index("static func result("):swift.index("static func blockReason(")]
    known = set(re.findall(r'"([a-z_]+)"', "".join(re.findall(r"case [^:]*:", words))))
    beginnings = tuple(re.findall(r'hasPrefix\("([a-z_]+)"\)', words))
    assert not {result for result in promised if result not in known and not result.startswith(beginnings)}
