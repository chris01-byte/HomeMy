"""What the mission manager makes of a robot that cannot go on. Needs a sourced ROS 2 environment."""

import json
import time
from dataclasses import replace
from types import SimpleNamespace

import pytest

rclpy = pytest.importorskip("rclpy")

from action_msgs.msg import GoalStatus                               # noqa: E402
from std_msgs.msg import String                                      # noqa: E402

from homemy_mission.mission_core import DRIVE, Mission, MissionPolicy        # noqa: E402
from homemy_mission.mission_node import MissionManager               # noqa: E402


@pytest.fixture()
def node():
    rclpy.init()
    node = MissionManager()
    node.said = []
    node.status_pub.publish = lambda message: node.said.append(json.loads(message.data))
    node.mission = Mission("kueche", "Küche", (1.0, 2.0, 0.0), MissionPolicy(3, 3.0, 30.0), time.monotonic(), step=DRIVE)
    node.mission.driving(time.monotonic())
    yield node
    node.destroy_node()
    rclpy.shutdown()


def door_path(node, waiting):
    node._on_door_path(String(data=json.dumps({"doors": [], "waiting": waiting})))
    node._publish(force=True)
    return node.said[-1]


def test_while_it_waits_in_front_of_a_door_the_status_says_why(node):
    said = door_path(node, "blocked")
    assert said["message"] == "Auftrag läuft. In einer Tür steht etwas im Weg." and said["mission"]["state"] == "running"
    assert door_path(node, "")["message"] == "Auftrag läuft."
    assert door_path(node, "something new")["message"] == "Auftrag läuft."


def test_spinning_wheels_end_the_mission_with_that_reason(node):
    said = door_path(node, "wheels spin")
    assert said["mission"]["state"] == "failed" and said["mission"]["result"] == "wheels_spin"
    assert said["message"].startswith("Auftrag nicht erfüllt. Die Räder drehen durch")


def test_too_close_to_a_wall_without_a_way_back_only_a_person_can_help(node):
    """The planner finds no way from there. Without that word the mission waited for two minutes and said that perhaps somebody was in the way."""

    gives_up(node, 208)
    said = door_path(node, "too close")
    assert said["mission"]["state"] == "failed" and said["mission"]["result"] == "too_close"
    assert said["message"].startswith("Auftrag nicht erfüllt. HomeMY steht zu dicht an etwas")
    assert "„Von Hand fahren“" in said["message"]                       # the button in the app
    node.mission = Mission("kueche", "Küche", (1.0, 2.0, 0.0), MissionPolicy(3, 3.0, 30.0), time.monotonic(), step=DRIVE)
    node.hindered = ""
    node.mission.driving(time.monotonic())                              # the next order, somebody has moved it
    node._publish(force=True)
    assert node.said[-1]["message"] == "Auftrag läuft."


def test_a_place_that_it_has_given_up_ends_the_order_at_once(node):
    """Closed is closed, however long it waits. It said for two minutes that perhaps somebody was in the way."""

    gives_up(node, 208)
    said = door_path(node, "gave up")
    assert said["mission"]["state"] == "failed" and said["mission"]["result"] == "too_tight"
    assert said["message"].startswith("Auftrag nicht erfüllt. HomeMY kommt an einer engen Stelle nicht hindurch")


def test_a_broken_message_changes_nothing(node):
    for data in ("{", "[]", json.dumps({"waiting": 3})):
        node._on_door_path(String(data=data))
    node._publish(force=True)
    assert node.said[-1]["message"] == "Auftrag läuft."


def gives_up(node, code, status=GoalStatus.STATUS_ABORTED):
    """Nav2 ends the present attempt with this error."""

    node.goal_epoch += 1
    result = SimpleNamespace(status=status, result=SimpleNamespace(error_code=code))
    node._on_result(node.goal_epoch, SimpleNamespace(result=lambda: result))
    return node.said[-1]


def test_there_but_not_turned_is_tried_again_and_said_at_last(node):
    """Within 18 cm of the goal Nav2 calls it a success even if the controller gave up: the robot stood up to 73 degrees askew
    (simulation, found by the L2 session, 2026-12-24)."""

    for attempt in (2, 3):
        said = gives_up(node, 105, GoalStatus.STATUS_SUCCEEDED)
        assert (said["mission"]["state"], said["mission"]["attempt"]) == ("running", attempt)
    said = gives_up(node, 105, GoalStatus.STATUS_SUCCEEDED)
    assert (said["mission"]["state"], said["mission"]["result"]) == ("succeeded", "arrived")
    assert said["message"] == "Ziel erreicht. HomeMY konnte sich dort aber nicht so drehen wie gewünscht."


def test_there_but_not_turned_because_of_something_ahead_it_looks_again(node):
    """Somebody had stood there and gone, and was still on the costmap: it stayed 48 degrees askew (simulation, 2026-12-25)."""

    asked = []
    node.look_again_pub.publish = asked.append
    for attempt in (2, 3):
        said = gives_up(node, 104, GoalStatus.STATUS_SUCCEEDED)
        assert said["mission"]["attempt"] == attempt and said["mission"]["phase"] == "waiting_retry"
    assert gives_up(node, 104, GoalStatus.STATUS_SUCCEEDED)["mission"]["state"] == "succeeded"
    assert [message.data for message in asked] == ["ahead"] * 2


def test_the_second_attempt_can_arrive_like_any_other(node):
    gives_up(node, 105, GoalStatus.STATUS_SUCCEEDED)
    said = gives_up(node, 0, GoalStatus.STATUS_SUCCEEDED)
    assert said["mission"]["state"] == "succeeded" and said["message"] == "Ziel erreicht."


def answer(node, epoch, canceled):
    """Nav2 accepts the goal of this attempt."""

    handle = SimpleNamespace(accepted=True, cancel_goal_async=lambda: canceled.append(epoch),
                             get_result_async=lambda: SimpleNamespace(add_done_callback=lambda _: None))
    node._on_goal_response(epoch, SimpleNamespace(result=lambda: handle))


@pytest.mark.parametrize("ending", ["app_cancel", "motor_power_lost"])
def test_the_order_after_one_that_ended_between_two_attempts_is_driven(node, ending):
    """No goal was out then. The note to cancel stayed, the next goal was canceled at once, and the order ran for ever without
    driving (simulation, 2026-12-24, found by the L2 session)."""

    gives_up(node, 207)
    assert node.mission.phase == "waiting_retry"
    node._cancel(ending)
    node._tick()
    node.mission = Mission("bad", "Bad", (1.0, 2.0, 0.0), MissionPolicy(3, 3.0, 30.0), time.monotonic(), step=DRIVE)
    node.goal_epoch, canceled = node.goal_epoch + 1, []                 # as _send_goal does
    answer(node, node.goal_epoch, canceled)
    assert not canceled and node.mission.phase == "driving"


def test_a_goal_that_nav2_accepts_after_the_cancel_is_canceled(node):
    canceled, epoch = [], node.goal_epoch
    node.goal_handle = None                                             # sent, but not yet answered
    node._cancel("app_cancel")
    answer(node, epoch, canceled)
    assert canceled == [epoch]


def test_without_a_way_it_looks_again_where_it_is_before_the_next_attempt(node):
    """Not when something else went wrong, and not after the last attempt: then nobody plans any more."""

    asked = []
    node.look_again_pub.publish = asked.append
    node.waits_for = "not looked beside"                                # it stood in front of a door before
    assert gives_up(node, 105)["message"].endswith("ob an einer Tür etwas vorsteht.") and not asked
    for times, code in enumerate((208, 205, 206, 208, 208), start=1):
        said = gives_up(node, code)
        assert [message.data for message in asked] == ["no way"] * times and said["mission"]["phase"] == "waiting_retry"
        assert said["message"] == ("Auftrag läuft. Dorthin ist gerade kein freier Weg zu finden. "
                                   "HomeMY wartet, vielleicht steht nur jemand im Weg.")
    node.mission.shut_at -= 121.0                                       # two minutes later
    said = gives_up(node, 205)
    assert len(asked) == 5 and said["mission"]["state"] == "failed"
    assert said["message"] == "Auftrag nicht erfüllt. Dorthin ist gerade kein freier Weg zu finden."


def test_with_something_ahead_it_waits_and_looks_again(node):
    """Somebody stood where the robot was to stand. It gave up after three attempts in 9 s, when nobody was there any more: the place
    was still occupied on the costmap (whole software, simulation, 2026-12-25)."""

    asked, waits = [], "closed: stopped: stop_zone; waits for a clear way"
    node.look_again_pub.publish = asked.append
    for code, latch in ((104, "open"), (106, "open"), (105, waits), (105, "open")):
        node._on_stop_latch(String(data=latch))                         # the last time it has only just opened
        said = gives_up(node, code)
        assert said["mission"]["attempt"] == 1 and said["mission"]["phase"] == "waiting_retry"
        assert said["message"] == "Auftrag läuft. Etwas steht im Weg oder zu dicht neben HomeMY. HomeMY wartet, bis der Weg frei ist."
    assert [message.data for message in asked] == ["ahead"] * 4
    node.in_the_way_at -= 4.0
    assert gives_up(node, 105)["mission"]["attempt"] == 2 and len(asked) == 4       # it did not get on for another reason
    node.mission.shut_at -= 121.0
    assert gives_up(node, 104)["message"] == ("Auftrag nicht erfüllt. Etwas steht im Weg oder zu dicht neben HomeMY. "
                                             "Räum es weg oder fahr HomeMY von Hand ein Stück davon weg.")


@pytest.mark.parametrize("reason, waits", [("obstacle", True), ("obstacle_clear_wait", True), ("scan_stale", False)])
def test_what_the_motion_gate_stopped_for_is_in_the_way_as_well(node, reason, waits):
    """It stood askew between the posts, 5 cm from one. The gate let it turn neither way, and after three attempts the order was over
    without a word why (whole software, Zuhause 3, 2026-12-25)."""

    node._on_motion_gate(String(data=json.dumps(dict(reasons=[reason]))))
    node._on_motion_gate(String(data=json.dumps(dict(reasons=[]))))                     # open again just now
    said = gives_up(node, 105)
    assert (said["mission"]["attempt"], "zu dicht neben HomeMY" in said["message"]) == ((1, True) if waits else (2, False))


def test_while_the_l2_is_missing_the_mission_waits_and_then_goes_on_by_itself(node, monkeypatch):
    """Missing for 15 s, it had cost all three attempts after 11, and a person had to order the drive again (simulation,
    2026-12-24)."""

    sent, clock = [], [1000.0]
    monkeypatch.setattr("homemy_mission.mission_node.time.monotonic", lambda: clock[0])
    monkeypatch.setattr(node, "_send_goal", lambda: sent.append(clock[0]))

    def later(seconds):
        for _ in range(round(10 * seconds)):
            clock[0] += 0.1
            node.ready, node.ready_at = True, clock[0]
            node._tick()

    later(1.0)
    node._on_stop_latch(String(data="closed: stopped: invalid source; waits for: no present obstacle cloud"))
    later(0.6)
    said = gives_up(node, 207)
    assert said["mission"]["attempt"] == 1 and said["mission"]["phase"] == "waiting_retry"
    assert said["message"] == "Auftrag läuft. Dem Kollisionsschutz fehlen Daten vom L2, HomeMY wartet darauf."
    later(15.0)
    assert not sent and node.mission.running
    node._on_stop_latch(String(data="closed: stopped: invalid source; waits for a clear way"))
    later(2.0)
    assert len(sent) == 1                                               # not ten times a second until Nav2 answers
    later(2.0)
    assert len(sent) == 2                                               # it never did: perhaps it has only just come back

    node._on_stop_latch(String(data="closed: stopped: invalid source; waits for: no present obstacle cloud"))
    later(179.0)
    assert node.mission.running
    later(2.0)
    node._publish(force=True)
    assert node.said[-1]["mission"]["result"] == "protection_lost"
    assert node.said[-1]["message"] == "Auftrag nicht erfüllt. Dem Kollisionsschutz fehlten zu lange Daten vom L2."


def test_a_program_that_answers_slowly_gets_the_time_for_it(node, monkeypatch):
    """Asked again every 0.3 s, a program on a slow computer answered every goal after the next one had been sent. Each answer came too
    late, and the order never began (GitHub, 2026-12-29)."""

    sent, clock = [], [1000.0]
    monkeypatch.setattr("homemy_mission.mission_node.time.monotonic", lambda: clock[0])
    monkeypatch.setattr(node, "_send_goal", lambda: sent.append(clock[0]))
    node.policy = replace(node.policy, retry_wait_s=0.3)
    gives_up(node, 207)
    for _ in range(280):
        clock[0] += 0.1
        node.ready, node.ready_at = True, clock[0]
        node._tick()
    waits = [b - a for a, b in zip(sent, sent[1:])]
    assert node.mission.running and waits == pytest.approx([3.0, 3.0, 6.0, 12.0], abs=0.15)


def gate(node, *reasons):
    node._on_motion_gate(String(data=json.dumps({"open": not reasons, "reasons": reasons})))
    node._publish(force=True)
    return node.said[-1]


@pytest.mark.parametrize("reasons, result, message", [
    (("estop_pressed", "command_stale"), "emergency_stop", "Auftrag abgebrochen. Der Not-Halt wurde gedrückt."),
    (("after_estop",), "emergency_stop", "Auftrag abgebrochen. Der Not-Halt wurde gedrückt."),      # over before anybody noticed
    (("after_motor_power_loss",), "motor_power_lost", "Auftrag abgebrochen. Die Motoren waren ohne Strom"),
    (("after_motor_fault",), "motor_fault", "Auftrag abgebrochen. Ein Fahrmotor dreht nicht mit"),
])
def test_an_emergency_stop_ends_the_mission_with_all_its_attempts(node, monkeypatch, reasons, result, message):
    canceled, sent = [], []
    node.goal_handle = SimpleNamespace(cancel_goal_async=lambda: canceled.append(True))
    monkeypatch.setattr(node, "_send_goal", lambda: sent.append(True))
    said = gate(node, *reasons)
    assert said["mission"]["state"] == "canceled" and said["mission"]["result"] == result
    assert said["message"].startswith(message) and said["message"].endswith("erst mit einem neuen Auftrag weiter.")
    assert canceled == [True]
    gate(node, "mode_off")                                              # released
    node.mission.retry_at = 0.0
    for _ in range(5):
        node._tick()
    assert not sent and node.said[-1]["mission"]["state"] == "canceled"


def test_other_reasons_of_a_closed_gate_leave_the_mission_alone(node):
    for reasons in (("scan_stale",), ("estop_stale",), ("obstacle",), ()):
        assert gate(node, *reasons)["mission"]["state"] == "running"
    for broken in ("{", "[]", json.dumps({"reasons": 3}), "{}"):
        node._on_motion_gate(String(data=broken))
    assert node.mission.running


def test_a_new_order_is_taken_as_soon_as_the_button_is_released_and_not_without_the_motion_gate(node, monkeypatch):
    now, sent = time.monotonic(), []
    node.mission = None
    node.mapping_active, node.mapping_at = False, now
    node.lifecycle, node.lifecycle_at = "READY", now
    node.ready, node.ready_at, node.localization_fp, node.localization_at = True, now, "f", now
    monkeypatch.setattr(node, "_snapshot", lambda: (SimpleNamespace(fingerprint="f"), None))
    monkeypatch.setattr(node.nav, "server_is_ready", lambda: True)
    monkeypatch.setattr(node, "_send_goal", lambda: sent.append(True))
    room = SimpleNamespace(room_id="bad", room_name="Bad", x=0.0, y=0.0, yaw=0.0)
    monkeypatch.setattr("homemy_mission.mission_node.resolve_room_goal", lambda *_a, **_k: (room, None))

    def order():
        node._on_command(String(data=json.dumps({"command": "go_to_room", "room_id": "bad", "request_id": "r"})))
        said = node.said[-1]
        return said["ok"], said["start_block_reason"]

    assert order() == (False, "not_ready")                              # without the gate nothing drives
    gate(node, "mode_off", "estop_pressed")
    assert order() == (False, "emergency_stop") and not sent
    gate(node, "mode_off", "drive_not_ready")                           # the switch of the prototype is pressed
    assert order() == (False, "drive_not_ready") and not sent
    gate(node, "mode_off")
    assert order()[0] is True
    node._tick()
    assert len(sent) == 1


@pytest.mark.parametrize("reason, hint", [
    ("drive_not_ready", "Der Antrieb antwortet nicht, HomeMY wartet darauf."),
    ("pmu_not_enabled", "Die PMU hat die Motoren nicht freigegeben, HomeMY wartet darauf."),      # a pause as well, no emergency stop
])
def test_while_the_drive_cannot_move_the_mission_waits_and_then_goes_on_by_itself(node, monkeypatch, reason, hint):
    """A pulled USB cable had cost all three attempts after 11 s (simulation, 2026-12-24)."""

    sent, clock = [], [1000.0]
    monkeypatch.setattr("homemy_mission.mission_node.time.monotonic", lambda: clock[0])
    monkeypatch.setattr(node, "_send_goal", lambda: sent.append(clock[0]))

    def later(seconds, localized):
        for _ in range(round(10 * seconds)):
            clock[0] += 0.1
            node.ready, node.ready_at = localized, clock[0]
            node._tick()

    later(1.0, True)
    assert gate(node, reason, "command_stale")["message"] == "Auftrag läuft. " + hint
    later(9.0, False)                       # without wheels there is no odometry, and the position is trusted no longer
    assert gives_up(node, 105)["mission"]["attempt"] == 1
    later(60.0, False)
    assert not sent and node.mission.running
    gate(node)                              # plugged in again
    later(2.0, False)
    assert not sent                         # first it has to find itself again
    later(1.0, True)
    assert len(sent) == 1 and node.mission.attempt == 1

    gate(node, "drive_not_ready")
    later(181.0, False)
    node._publish(force=True)
    assert node.said[-1]["mission"]["result"] == "drive_lost"
    assert node.said[-1]["message"] == "Auftrag nicht erfüllt. Der Antrieb hat zu lange nicht geantwortet."


@pytest.mark.parametrize("reason, hint", [
    ("arm_reaches_out", "Ein Arm steht zu weit draußen. HomeMY wartet, bis er hängt oder nah am Körper trägt."),
    ("arms_silent", "Von einem Arm kommt keine Meldung, HomeMY wartet darauf."),
])
def test_the_mission_waits_for_an_arm_that_reaches_out_and_goes_on_by_itself(node, monkeypatch, reason, hint):
    sent, clock = [], [1000.0]
    monkeypatch.setattr("homemy_mission.mission_node.time.monotonic", lambda: clock[0])
    monkeypatch.setattr(node, "_send_goal", lambda: sent.append(clock[0]))

    def later(seconds):
        for _ in range(round(10 * seconds)):
            clock[0] += 0.1
            node.ready, node.ready_at = True, clock[0]
            node._tick()

    later(1.0)
    assert gate(node, reason)["message"] == "Auftrag läuft. " + hint
    later(9.0)
    assert gives_up(node, 105)["mission"]["attempt"] == 1       # an attempt that ends because of it does not count
    later(60.0)
    assert not sent and node.mission.running
    gate(node)                                                  # the arm has come in
    later(3.0)
    assert len(sent) == 1 and node.mission.attempt == 1
    gate(node, reason)
    later(181.0)
    node._publish(force=True)
    assert node.said[-1]["mission"]["result"] == "arms_lost"
    assert node.said[-1]["message"] == "Auftrag nicht erfüllt. Ein Arm stand zu lange draußen oder hat sich nicht gemeldet."


def test_when_the_program_that_leads_through_a_door_has_crashed_the_status_says_that_the_robot_waits_for_it(node):
    assert gate(node, "door_path_silent")["message"] == "Auftrag läuft. Ein Programm antwortet gerade nicht, HomeMY wartet darauf."
    assert gate(node)["message"] == "Auftrag läuft."


def test_when_a_wheel_cannot_be_stopped_the_status_asks_for_the_emergency_stop(node):
    """Without a PMU nothing else helps: the motor hears nothing any more and keeps its speed."""

    said = gate(node, "drive_not_ready", "wheel_cannot_be_stopped", "command_stale")
    assert said["mission"]["state"] == "running"
    assert said["message"] == "Auftrag läuft. Der Antrieb antwortet nicht. Dreht sich noch ein Rad, drück sofort den Not-Halt!"


def test_when_the_stop_latch_needs_a_person_the_status_says_so(node):
    node._on_stop_latch(String(data="closed: start; needs a person"))
    node._publish(force=True)
    assert node.said[-1]["message"] == "Auftrag läuft. Der Kollisionsschutz braucht eine Freigabe."
    node._on_stop_latch(String(data="open"))
    node._publish(force=True)
    assert node.said[-1]["message"] == "Auftrag läuft."


def test_without_the_l2_a_failed_drive_counts_as_ever(node):
    """Nobody publishes /stop_latch/state then."""

    for attempt in (2, 3):
        assert gives_up(node, 207)["mission"]["attempt"] == attempt
    assert gives_up(node, 207)["mission"]["state"] == "failed"
