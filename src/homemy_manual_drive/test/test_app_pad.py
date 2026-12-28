"""The direction pad in the app: what counts as pressed. No ROS; the phone and its network are lists of messages."""

import json

import pytest

from homemy_manual_drive.app_pad import MAXIMUM_PHONES, STANDING, AppPad, Press, parse_press

AHEAD, LEFT = (0.12, 0.0), (0.0, 0.40)
ROBOT = 5000.0          # its clock when the phone's shows 0


def pad():
    return AppPad(linear_mps=0.12, angular_rps=0.40, timeout_s=0.3, forget_s=2.0)


def say(robot, at, drive=0, turn=0, way_s=0.01, session="phone"):
    """Sent at ``at`` by the clock of the phone, there ``way_s`` later. Returns the time of the robot then."""

    now = ROBOT + at + way_s
    robot.heard(Press(session, at, drive, turn), now)
    return now


def test_the_robot_moves_while_the_finger_is_on_the_pad_and_stands_when_it_is_lifted():
    robot = pad()
    say(robot, 0.0)
    assert robot.command(say(robot, 1.0, drive=1)) == AHEAD
    assert robot.command(say(robot, 1.05, turn=1)) == LEFT
    assert robot.command(say(robot, 1.10, drive=-1, turn=-1)) == (-0.12, -0.40)
    assert robot.command(say(robot, 1.15)) == STANDING


def test_it_says_standing_while_a_phone_is_there_and_nothing_when_nobody_is():
    robot = pad()
    assert robot.command(ROBOT) is None
    now = say(robot, 0.0)
    assert robot.command(now + 0.9) == STANDING and robot.command(now + 1.1) is None


def test_in_a_gap_it_says_nothing_and_then_goes_on_with_what_is_still_pressed():
    robot = pad()
    say(robot, 0.0)
    now = say(robot, 1.0, drive=1)
    assert robot.command(now + 0.29) == AHEAD
    assert robot.command(now + 0.31) is None and robot.in_a_gap(now + 0.31), "not 'standing': nobody has let go"
    assert robot.command(say(robot, 2.5, drive=1)) == AHEAD


def test_after_a_long_gap_nothing_moves_until_the_finger_was_lifted():
    robot = pad()
    say(robot, 0.0)
    now = say(robot, 1.0, drive=1)
    assert robot.command(now + 2.1) == STANDING                 # this press is over for good, so it may say so
    assert robot.command(say(robot, 3.5, drive=1)) == STANDING
    say(robot, 3.6)
    assert robot.command(say(robot, 3.7, drive=1)) == AHEAD


def test_what_was_pressed_long_ago_moves_nothing_when_it_arrives_all_at_once():
    """The network stalls, the finger is lifted meanwhile, and then everything comes in the order in which it was sent."""

    robot = pad()
    for tick in range(20):
        say(robot, tick * 0.5)                                  # nobody presses
    stalled = [(10.0 + 0.05 * n, 1) for n in range(20)] + [(11.0, 0)]
    for at, drive in stalled:
        robot.heard(Press("phone", at, drive, 0), ROBOT + 11.5)
        assert robot.command(ROBOT + 11.5) != AHEAD
    assert robot.command(ROBOT + 11.5) == STANDING
    assert robot.command(say(robot, 11.6, drive=1)) == AHEAD


def test_a_press_counts_from_when_it_was_sent():
    robot = pad()
    say(robot, 0.0)
    now = say(robot, 1.0, drive=1, way_s=0.21)
    assert robot.command(now + 0.09) == AHEAD and robot.command(now + 0.11) is None
    assert robot.command(say(robot, 1.05, drive=1, way_s=0.40)) is None


def test_a_press_the_robot_has_not_heard_from_its_beginning_does_not_count():
    robot = pad()
    assert robot.command(say(robot, 0.0, drive=1)) == STANDING, "a program that has just started, a finger that was there before"
    say(robot, 0.1)
    assert robot.command(say(robot, 0.2, drive=1)) == AHEAD


def test_the_first_of_two_phones_has_the_pad_until_it_lets_go():
    robot = pad()
    for name in "ab":
        say(robot, 0.0, session=name)
    say(robot, 1.0, drive=1, session="a")
    assert robot.command(say(robot, 1.01, turn=1, session="b")) == AHEAD
    assert robot.command(say(robot, 1.02, session="b")) == AHEAD, "the other one lets go of nothing"
    say(robot, 1.03, turn=1, session="b")
    assert robot.command(say(robot, 1.04, session="a")) == STANDING
    assert robot.command(say(robot, 1.05, turn=1, session="b")) == STANDING, "nothing starts because somebody else lets go"
    say(robot, 1.06, session="b")
    assert robot.command(say(robot, 1.07, turn=1, session="b")) == LEFT


def test_a_message_that_comes_twice_or_after_a_newer_one_changes_nothing():
    robot = pad()
    say(robot, 0.0)
    now = say(robot, 1.0)
    for at in (1.0, 0.9):
        robot.heard(Press("phone", at, 1, 0), now)
        assert robot.command(now) == STANDING


@pytest.mark.parametrize("ppm", [-100, 100])
def test_clocks_that_part_lock_nobody_out(ppm):
    robot = pad()
    for minute in range(120):                                   # nobody presses for two hours, and the app sends now and then
        at = minute * 60.0
        robot.heard(Press("phone", at * (1 + ppm * 1e-6), 0, 0), ROBOT + at + 0.01)
    at = 7200.0
    robot.heard(Press("phone", at * (1 + ppm * 1e-6), 1, 0), ROBOT + at + 0.01)
    assert robot.command(ROBOT + at + 0.2) == AHEAD


def test_it_remembers_only_a_few_phones_and_never_forgets_the_one_that_presses():
    robot = pad()
    say(robot, 0.0, session="first")
    for n in range(3 * MAXIMUM_PHONES):
        say(robot, 1.0 + 0.05 * n, drive=1, session="first")
        now = say(robot, 1.0 + 0.05 * n, session=f"phone-{n}")
    assert len(robot.phones) == MAXIMUM_PHONES and robot.command(now) == AHEAD


GOOD = {"session": "ios-1", "at": 12.5, "drive": 1, "turn": -1}


def test_a_message_of_the_app():
    """Exactly this text comes out of the test of the app (ios/HomeMy/HomeMyTests/DrivePadTests.swift)."""

    assert parse_press('{"at":12.5,"drive":1,"session":"ios-pad-1","turn":-1}') == Press("ios-pad-1", 12.5, 1, -1)


@pytest.mark.parametrize("text", [
    "", "drive", "[]", "null", "1", json.dumps(GOOD) + "x", "[" * 400, json.dumps({**GOOD, "session": "x" * 600}),
    *(json.dumps({**GOOD, name: value}) for name, value in [
        ("speed", 0.5), ("drive", 2), ("drive", 0.5), ("drive", 1.0), ("turn", True), ("turn", None), ("turn", "1"),
        ("at", -1.0), ("at", float("nan")), ("at", float("inf")), ("at", "12"), ("at", True), ("session", ""), ("session", 7), ("session", "a b")]),
    json.dumps({name: value for name, value in GOOD.items() if name != "turn"}),
])
def test_everything_else_is_refused(text):
    with pytest.raises(ValueError):
        parse_press(text)


@pytest.mark.parametrize("bad", [dict(linear_mps=0.0), dict(angular_rps=float("nan")), dict(timeout_s=-1.0), dict(forget_s=0.2)])
def test_settings_that_make_no_sense_are_refused(bad):
    with pytest.raises(ValueError):
        AppPad(**{**dict(linear_mps=0.12, angular_rps=0.4, timeout_s=0.3, forget_s=2.0), **bad})
