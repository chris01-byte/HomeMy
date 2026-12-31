"""Something from one table to another: the order, and what follows on each word of the arm (arm repository, contracts/auftrag.md)."""

import json

import pytest

from homemy_mission.mission_core import (
    APPROACH, DRIVE, EVERYWHERE, GO_ON, LEAVE, ONCE_MORE, PERSON, POSE, PUT, STAND, STAND_ELSEWHERE, STRAIGHT_BACK, TAKE,
    CommandError, Mission, MissionPolicy, Place, parse_command,
)

KITCHEN = Place("k", "Küche", (1.0, 2.0, 0.0), (1.5, 2.0, 0.75, "rechts"))
LIVING = Place("w", "Wohnzimmer", (4.0, 1.0, 1.0), (4.5, 1.2, 0.0, "rechts"))
ORDER = {"command": "bring", "request_id": "r1", "arm": "rechts", "object": {"name": "Tasse", "form": "becher"},
         "from": {"room_id": "k", "table": {"x": 1.5, "y": 2.0, "z": 0.75}},
         "to": {"room": "Wohnzimmer", "table": {"x": 4.5, "y": 1.2}, "start": {"x": 4.0, "y": 1.0, "yaw": 1.0}}}


def bring(**changes):
    return parse_command(json.dumps({**ORDER, **changes}))


def mission(**policy):
    return Mission(*KITCHEN[:3], MissionPolicy(**policy), 0.0, KITCHEN.table, thing=("Tasse", "becher"), then=LIVING, arm="rechts")


def up_to(m, step, times=1, now=1.0):
    """Everything goes well until it stands before this step for the so many-th time."""

    while True:
        if m.step == step:
            times -= 1
            if times == 0:
                return m
        if m.step == TAKE:
            m.arm_done(now, True, "gegriffen", "", GO_ON, STRAIGHT_BACK)
        elif m.step == PUT:
            m.arm_done(now, True, "abgestellt", "", GO_ON, EVERYWHERE)
        else:
            m.step_done(now)
        assert m.running


def test_the_order_names_what_from_where_and_where_to():
    order = bring()
    assert (order.command, order.thing, order.room_id, order.table) == ("bring", ("Tasse", "becher"), "k", (1.5, 2.0, 0.75, "rechts"))
    assert order.to.room_name == "Wohnzimmer" and order.to.table == (4.5, 1.2, 0.0, "rechts") and order.to.start == (4.0, 1.0, 1.0)
    assert bring(object={"form": "dose"}).thing == ("", "dose")


@pytest.mark.parametrize("changes", [
    {"arm": ""}, {"arm": None}, {"object": {"name": "Tasse"}}, {"object": {"form": "kugel"}}, {"object": {"form": "dose", "x": 1}}, {"more": 1},
    {"object": {"name": 5, "form": "dose"}}, {"to": None}, {"from": {"room_id": "k", "table": {"x": 1.5, "y": 2.0}}},
    {"to": {"room_id": "w"}}, {"to": {"table": {"x": 1, "y": 2}}}, {"to": {"room_id": "w", "table": {"x": 1, "y": 2}, "arm": "links"}}])
def test_an_order_that_leaves_something_open_is_refused(changes):
    with pytest.raises(CommandError):
        bring(**changes)


def test_it_goes_from_table_to_table_and_the_second_half_is_about_the_second_one():
    m, seen = mission(), []
    for _ in range(9):
        seen.append((m.step, m.room_name, m.as_dict()["carries"]))
        up_to(m, m.step)
        if m.step == TAKE:
            m.arm_done(1.0, True, "gegriffen", "", GO_ON, STRAIGHT_BACK)
        elif m.step == PUT:
            m.arm_done(1.0, True, "abgestellt", "", GO_ON, EVERYWHERE)
        else:
            m.step_done(1.0)
    assert [s for s, _, _ in seen] == [LEAVE, DRIVE, APPROACH, TAKE, LEAVE, DRIVE, APPROACH, PUT, LEAVE]
    assert [r for _, r, _ in seen] == ["Küche"] * 5 + ["Wohnzimmer"] * 4
    assert [c for _, _, c in seen] == [False] * 4 + [True] * 4 + [False]
    assert m.state == "succeeded" and m.as_dict() == {**m.as_dict(), "result": "brought", "command": "bring", "object": "Tasse", "to_room_name": "Wohnzimmer"}


def test_with_the_thing_lifted_it_goes_straight_back_and_then_the_arm_takes_its_driving_pose():
    m = up_to(mission(), LEAVE, times=2)
    assert m.drives == STRAIGHT_BACK and not m.needs_the_arm()                                  # straight back it may
    m.step_done(2.0)
    assert m.step == DRIVE and m.needs_the_arm() and m.step == POSE and m.needs_the_arm()       # asked twice it stays with that
    m.arm_done(3.0, True, "eingenommen", "", GO_ON, EVERYWHERE)
    assert m.step == DRIVE and not m.needs_the_arm() and m.goal == LIVING.goal and m.goal_due(3.0)


def test_with_the_arm_in_the_way_nothing_drives():
    m = up_to(mission(), TAKE)
    m.arm_done(2.0, False, "zugestellt", "Da steht etwas davor.", STAND_ELSEWHERE, STAND)
    assert m.step == LEAVE and m.at == 0 and m.arm_says == "Da steht etwas davor." and m.needs_the_arm() and m.step == POSE
    m.arm_done(3.0, False, "zu_nah", "", STAND_ELSEWHERE, STRAIGHT_BACK)                         # no room for that here
    assert m.step == LEAVE and not m.needs_the_arm()
    m.step_done(4.0)
    assert m.step == DRIVE and m.needs_the_arm()
    m.arm_done(5.0, False, "zu_nah", "", STAND_ELSEWHERE, STRAIGHT_BACK)                         # away from the table there has to be
    assert m.state == "failed" and m.result == "arm_zu_nah"


def test_it_comes_again_to_where_the_arm_has_seen_the_thing_but_only_twice():
    m = up_to(mission(), TAKE)
    for k in (1, 2):
        m.arm_done(2.0, False, "nicht_erreichbar", "", STAND_ELSEWHERE, EVERYWHERE, table=(1.6, 2.1, 0.75))
        assert m.running and m.step == LEAVE and m.table == (1.6, 2.1, 0.75, "rechts") and m.elsewhere == k and m.retry_at == 5.0
        up_to(m, TAKE)
    m.arm_done(2.0, False, "nicht_erreichbar", "Zu weit weg.", STAND_ELSEWHERE, EVERYWHERE)
    assert (m.state, m.result, m.arm_says) == ("failed", "arm_nicht_erreichbar", "Zu weit weg.")


def test_out_of_reach_on_the_second_table_it_first_asks_for_the_best_free_place():
    """From 42 cm the arm does not reach every place of a table. Where the thing goes is a wish (found by the L2 session, 2026-12-29)."""

    m = up_to(mission(), PUT)
    m.table = (*m.table[:2], 0.72, m.table[3])                                                   # somebody has said where on it, and how high it is
    m.arm_done(2.0, False, "nicht_erreichbar", "", STAND_ELSEWHERE, STAND)
    assert m.running and m.step == PUT and m.anywhere and m.elsewhere == 0 and m.retry_at == 5.0
    m.arm_done(6.0, False, "nicht_erreichbar", "", STAND_ELSEWHERE, EVERYWHERE)                  # not there either: from another place
    assert m.step == LEAVE and m.elsewhere == 1
    m = up_to(mission(), TAKE)
    m.arm_done(2.0, False, "nicht_erreichbar", "", STAND_ELSEWHERE, EVERYWHERE, table=(1.6, 2.1, 0.75))
    assert not m.anywhere and m.step == LEAVE                                                    # what it takes is where it is


def test_no_room_on_the_second_table_it_keeps_the_thing_and_comes_again():
    m = up_to(mission(), PUT)
    m.arm_done(2.0, False, "kein_platz", "", STAND_ELSEWHERE, EVERYWHERE, table=(9.0, 9.0, 0.7))
    assert m.running and m.step == LEAVE and m.brings and m.table == LIVING.table and m.elsewhere == 1       # what it saw there is no place for this
    assert up_to(m, APPROACH).room_name == "Wohnzimmer"


def test_the_same_once_more_costs_a_pause_and_a_person_ends_it():
    m = up_to(mission(), TAKE)
    for _ in range(2):
        m.arm_done(2.0, False, "leer", "", ONCE_MORE, EVERYWHERE)
        assert m.running and m.step == TAKE and not m.goal_due(4.9) and m.goal_due(5.0)
    m.arm_done(2.0, False, "leer", "", ONCE_MORE, EVERYWHERE)
    assert m.result == "arm_leer"
    m = up_to(mission(), TAKE)
    m.arm_done(2.0, False, "zu_schwer", "Das ist mir zu schwer.", PERSON, EVERYWHERE)
    assert m.result == "arm_zu_schwer" and m.as_dict()["carries"] is False


def test_numbers_that_nobody_knows_mean_stand_and_ask_a_person():
    m = up_to(mission(), TAKE)
    m.arm_done(2.0, False, "neu", "", 17, 9)
    assert m.state == "failed" and m.drives == STAND


def test_a_program_of_the_arm_that_falls_silent_is_asked_once_more():
    m = up_to(mission(), PUT)
    m.arm_silent(2.0, "says nothing any more")
    assert m.running and m.step == PUT and m.goal_due(5.0)
    m.arm_silent(6.0, "says nothing any more")
    m.arm_silent(9.0, "says nothing any more")
    assert m.result == "arm_silent"


def test_an_approach_that_breaks_off_at_the_second_table_does_not_lead_back_to_the_first():
    m = up_to(mission(), APPROACH, times=2)
    m.start_over(2.0, "table_blocked")
    assert m.running and m.step == LEAVE and m.at == 4 and m.table == LIVING.table
    up_to(m, APPROACH)
    m.start_over(9.0, "table_blocked")
    assert m.result == "table_blocked"


def test_an_arm_that_somebody_has_left_in_the_way_goes_into_its_pose_first():
    """Canceled while the arm was over the table: the next order, whatever it is, would wait in vain for the motion gate."""

    m = Mission(*KITCHEN[:3], MissionPolicy(), 0.0, arm="links", drives=STAND)
    assert m.step == LEAVE and m.needs_the_arm() and m.step == POSE
    m.arm_done(1.0, True, "eingenommen", "", GO_ON, EVERYWHERE)
    m.step_done(2.0)
    assert m.step == DRIVE and not m.needs_the_arm()


def test_rooms_and_tables_go_as_ever():
    for table, steps in ((None, [LEAVE, DRIVE]), (KITCHEN.table, [LEAVE, DRIVE, APPROACH])):
        m = Mission(*KITCHEN[:3], MissionPolicy(), 0.0, table)
        m.drives = STAND
        assert m.steps == steps and not m.needs_the_arm() and "object" not in m.as_dict()
        for _ in steps:
            m.step_done(1.0)
        assert m.result == "arrived"
