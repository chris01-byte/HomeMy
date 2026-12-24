import math

import pytest

from homemy_l2.latch import Latch, LatchLimits


class Drive:
    """Feeds the latch at 20 Hz like the collision monitor and the filter do."""

    def __init__(self, **limits):
        self.latch, self.now, self.arms = Latch(LatchLimits(**limits)), 100.0, (0.8, 1.0, 1.0)

    def run(self, seconds, request=(0.0, 0.0), command=None, clouds=True, monitor=True, blocked=False):
        out = []
        for _ in range(round(seconds / 0.05)):
            self.latch.on_arms(self.now - 0.1, *self.arms)
            self.now += 0.05
            if clouds:
                self.latch.on_obstacles(self.now - 0.15, blocked)
            if request is not None:
                self.latch.on_request(*request, self.now)
                if monitor:
                    self.latch.on_command(*(request if command is None else command), self.now)
            out.append(self.latch.output(self.now))
        return out


@pytest.fixture
def moving():
    d = Drive()
    d.run(1.0)
    assert d.latch.release(d.now) == (True, "released")
    assert d.run(0.5, (0.2, 0.1))[-1] == (0.2, 0.1)
    return d


def test_closed_at_the_start_and_only_opened_on_request():
    d = Drive()
    assert set(d.run(3.0, (0.2, 0.0))) == {(0.0, 0.0)}
    assert d.latch.closed
    ok, why = d.latch.release(d.now)
    assert not ok and "still active" in why
    d.run(1.0)
    assert d.latch.release(d.now)[0]
    assert d.run(0.2, (0.2, 0.0))[-1] == (0.2, 0.0)


HELD = dict(request=(0.2, 0.0), command=(0.0, 0.0))


def test_after_a_stop_the_robot_continues_once_the_way_was_clear_long_enough(moving):
    moving.latch.on_stop("stop_zone")
    assert set(moving.run(10.0, **HELD)) == {(0.0, 0.0)}
    assert moving.latch.reason == "stopped: stop_zone"
    assert set(moving.run(2.4, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_every_interruption_starts_the_waiting_again(moving):
    for interruption in (HELD, dict(request=(0.2, 0.0), blocked=True), dict(request=(0.0, 0.0))):
        moving.latch.on_stop("stop_zone")
        moving.run(2.0, (0.2, 0.0))
        moving.run(0.1, **interruption)
        assert set(moving.run(2.0, (0.2, 0.0))) == {(0.0, 0.0)}


def test_without_a_command_it_stays_closed(moving):
    moving.latch.on_stop("stop_zone")
    moving.run(20.0)
    assert moving.latch.closed


def test_only_a_person_after_the_start():
    d = Drive()
    assert set(d.run(20.0, (0.2, 0.0))) == {(0.0, 0.0)}
    assert d.latch.closed and d.latch.needs_person and d.latch.doing == "needs a person"


@pytest.mark.parametrize("fault, reason", [
    (dict(clouds=False), "no present obstacle cloud"), (dict(monitor=False), "collision monitor is silent")])
def test_heals_by_itself_after_a_fault_but_not_during_it(moving, fault, reason):
    moving.run(1.0, (0.2, 0.0), **fault)
    assert moving.latch.reason == reason and not moving.latch.needs_person
    assert set(moving.run(30.0, (0.2, 0.0), **fault)) == {(0.0, 0.0)}
    assert reason in moving.latch.doing
    assert set(moving.run(2.4, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_a_fault_during_a_stop_heals_as_well(moving):
    moving.latch.on_stop("stop_zone")
    assert set(moving.run(5.0, clouds=False, **HELD)) == {(0.0, 0.0)}
    assert set(moving.run(2.3, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.4, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_a_flapping_fault_makes_it_wait_longer_each_time(moving):
    waits = []
    for _ in range(6):
        moving.run(1.0, (0.2, 0.0), clouds=False)
        start = moving.now
        while moving.latch.closed:
            moving.run(0.05, (0.2, 0.0))
        waits.append(round(moving.now - start, 1))
    assert waits == pytest.approx([2.6, 5.1, 10.1, 20.1, 30.1, 30.1], abs=0.2)
    moving.run(11.0, (0.2, 0.0))
    moving.run(1.0, (0.2, 0.0), clouds=False)
    assert moving.latch.patience == 2.5


def test_restart_of_the_program_is_a_fault_and_not_a_start():
    d = Drive()
    d.latch.restarted()
    assert set(d.run(2.4, (0.2, 0.0))) == {(0.0, 0.0)}
    assert d.run(0.4, (0.2, 0.0))[-1] == (0.2, 0.0)
    d = Drive(self_release_after=0.0)
    d.latch.restarted()
    assert d.latch.needs_person


def test_self_release_can_be_switched_off():
    d = Drive(self_release_after=0.0)
    d.run(1.0)
    d.latch.release(d.now)
    d.latch.on_stop("stop_zone")
    assert set(d.run(20.0, (0.2, 0.0))) == {(0.0, 0.0)}


def test_a_stop_that_was_not_reported_is_noticed(moving):
    out = moving.run(0.5, **HELD)
    assert out[0] == (0.0, 0.0) and moving.latch.closed and not moving.latch.needs_person
    assert set(moving.run(1.0, (0.2, 0.0))) == {(0.0, 0.0)}


def test_lost_clouds_close_the_latch(moving):
    out = moving.run(1.0, (0.2, 0.0), clouds=False)
    assert out[2] == (0.2, 0.0) and out[-1] == (0.0, 0.0)
    assert moving.latch.reason == "no present obstacle cloud"
    assert set(moving.run(1.0, (0.2, 0.0))) == {(0.0, 0.0)}


def test_silent_monitor_closes_the_latch(moving):
    out = moving.run(1.0, (0.2, 0.0), monitor=False)
    assert out[-1] == (0.0, 0.0) and moving.latch.reason == "collision monitor is silent"


def test_normal_end_of_a_drive_keeps_the_latch_open(moving):
    moving.run(1.0)
    assert moving.run(2.0, None)[-1] == (0.0, 0.0)
    assert not moving.latch.closed
    assert moving.run(0.2, (0.1, 0.0))[-1] == (0.1, 0.0)


def test_no_release_with_an_obstacle_in_front_or_without_clouds(moving):
    moving.latch.on_stop("stop_zone")
    moving.run(1.0, blocked=True)
    assert "right in front" in moving.latch.release(moving.now)[1]
    moving.run(1.0, clouds=False)
    assert "obstacle cloud" in moving.latch.release(moving.now)[1]
    moving.run(1.0)
    assert moving.latch.release(moving.now)[0]


def way(outputs):
    """(m, rad) that these commands move the robot."""
    return sum(v for v, _ in outputs) * 0.05, sum(w for _, w in outputs) * 0.05


def test_reverse_only_on_the_way_it_has_just_come(moving):
    forward = way(moving.run(1.0, (0.2, 0.1)))              # 0.10 m from the fixture and 0.20 m now
    back = moving.run(20.0, (-0.1, 0.0))
    assert way(back)[0] == pytest.approx(-0.3, abs=0.02) and way(back)[1] < -0.9 * forward[1]
    assert min(back) >= (-0.1, -0.2) and back[-1] == (0.0, 0.0)
    assert not moving.latch.closed


def test_along_a_measured_way_the_command_steers_but_it_goes_no_further(moving):
    """At the edge of a carpet the wheels had spun: driving the last commands backwards turned the robot by 31 degrees."""

    def steered(seconds, command):
        out = []
        for _ in range(round(seconds / 0.05)):
            moving.latch.on_steered_back(moving.now)
            out += moving.run(0.05, command)
        return out

    moving.run(1.0, (0.2, 0.1))                             # 0.10 m from the fixture and 0.20 m now
    moving.run(2.0, (0.0, 0.2))                             # it turned on the spot, or its wheels only spun
    back = steered(3.0, (-0.05, 0.03))
    assert back[-1] == (-0.05, 0.03) and set(back) == {(0.0, 0.0), (-0.05, 0.03)}       # first it comes to rest
    back += steered(8.0, (-0.05, 0.03))
    assert way(back)[0] == pytest.approx(-0.3, abs=0.01) and back[-1] == (0.0, 0.0) and not moving.latch.closed
    assert set(moving.run(2.0, (-0.05, 0.0))) == {(0.0, 0.0)}                           # that way is used up, for its own commands as well
    moving.run(1.0, (0.2, 0.0))
    back = steered(3.0, (-0.3, 0.6))
    assert min(back) == (-0.1, 0.2) and way(back)[0] == pytest.approx(-0.2, abs=0.01)   # slowly, and only what it has just come


def test_only_what_the_wheels_have_rolled_counts(moving):
    """The motion gate behind the latch was still shut, and the way back was used up before the robot moved."""

    def steered(seconds, rolls):
        for _ in range(round(seconds / 0.05)):
            moving.latch.on_steered_back(moving.now)
            moving.latch.on_wheels(rolls, 0.0, moving.now)
            out = moving.run(0.05, (-0.05, 0.0))
        return out[-1]

    moving.run(1.0, (0.2, 0.0))
    assert steered(9.0, 0.0) == (-0.05, 0.0)
    assert steered(5.8, -0.05) == (-0.05, 0.0) and steered(0.4, -0.05) == (0.0, 0.0)


def test_without_the_word_for_half_a_second_it_drives_its_commands_backwards_again(moving):
    moving.run(1.0, (0.2, 0.1))
    moving.run(0.6)
    moving.latch.on_steered_back(moving.now)
    assert moving.run(0.4, (-0.05, 0.0))[-1] == (-0.05, 0.0)
    moving.run(0.2, (-0.05, 0.0))
    linear, turning = moving.run(0.2, (-0.05, 0.0))[-1]
    assert linear == -0.05 and turning == pytest.approx(-0.025)                         # 0.5 rad/m, as it came
    moving.run(61.0)
    moving.latch.on_steered_back(moving.now)
    assert set(moving.run(0.4, (-0.05, 0.0))) == {(0.0, 0.0)}                           # somebody may stand there now


def test_no_way_back_after_a_long_stand_or_a_release(moving):
    moving.run(61.0)
    assert set(moving.run(1.0, (-0.1, 0.0))) == {(0.0, 0.0)}
    moving.run(1.0, (0.2, 0.0))
    moving.latch.on_stop("stop_zone")
    moving.run(1.0)
    assert moving.latch.release(moving.now)[0]
    assert set(moving.run(1.0, (-0.1, 0.0))) == {(0.0, 0.0)}


def test_reverse_with_a_sensor_to_the_rear():
    d = Drive(allow_reverse=True)
    d.run(1.0)
    d.latch.release(d.now)
    assert d.run(0.2, (-0.1, 0.0))[-1] == (-0.1, 0.0)


@pytest.mark.parametrize("arms, request_, stops", [
    ((0.17, 1.0, 1.0), (0.2, 0.0), False), ((0.09, 1.0, 1.0), (0.2, 0.0), True), ((0.09, 1.0, 1.0), (0.05, 0.0), False),
    ((0.8, 0.2, 1.0), (0.0, 0.5), True), ((0.8, 0.2, 1.0), (0.0, -0.5), False), ((0.8, 1.0, 0.2), (0.0, -0.5), True),
    ((0.0, 0.0, 0.0), (0.0, 0.0), False)])
def test_arm_or_object_would_touch(moving, arms, request_, stops):
    moving.arms = arms
    out = moving.run(0.3, request_)
    assert moving.latch.closed == stops and (out[-1] == ((0.0, 0.0) if stops else request_))


def test_way_in_front_of_the_arm_must_stay_clear_before_it_continues(moving):
    moving.arms = (0.05, 1.0, 1.0)
    assert set(moving.run(10.0, (0.2, 0.0))) == {(0.0, 0.0)}
    assert "arm" in moving.latch.reason and not moving.latch.needs_person
    moving.arms = (0.8, 1.0, 1.0)
    assert set(moving.run(2.4, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_arms_unknown_or_absent():
    d = Drive()
    d.latch.on_arms = lambda *_: None
    d.run(1.0)
    d.latch.closed = False
    d.run(0.2)
    assert d.latch.closed and "position of the arms unknown" in d.latch.doing


def test_arms_need_more_room_the_older_the_measurement(moving):
    moving.arms = (0.19, 1.3, 1.3)
    moving.run(0.2, (0.3, 0.0))
    assert moving.latch.closed                      # 0.3 m/s: 0.1 s old, 0.215 m needed
    d = moving
    d.arms = (0.8, 1.3, 1.3)
    d.run(5.5, (0.3, 0.0))
    assert not d.latch.closed
    d.latch.on_arms(d.now, 0.24, 1.3, 1.3)
    assert not d.latch._arms_stop(0.3, 0.0, d.now) and d.latch._arms_stop(0.3, 0.0, d.now + 0.2)


@pytest.mark.parametrize("arms", [(0.03, 1.3, 1.3), (0.8, 0.0, 1.3)])
def test_goes_back_to_look_again_when_something_next_to_an_arm_may_vanish(moving, arms):
    moving.run(1.0, (0.2, 0.0))
    moving.arms = arms
    out = moving.run(0.45, (0.2, 0.1))
    assert out[-1] == (0.0, 0.0)                    # comes to rest first, or it would leave its way
    out += moving.run(0.5, (0.2, 0.1))
    assert moving.latch.doing == "goes back to look again" and out[-1][0] == pytest.approx(-0.05)
    moving.arms = (0.8, 1.3, 1.3)                   # out of sight, not out of the way
    out += moving.run(2.2, (0.2, 0.1))
    assert way(out)[0] == pytest.approx(-0.12, abs=0.01) and out[-1] == (0.0, 0.0)
    assert moving.run(2.6, (0.2, 0.1))[-1] == (0.2, 0.1)


def test_after_turning_it_turns_back_to_look_again(moving):
    moving.run(62.0)
    moving.run(1.5, (0.0, 0.4))
    moving.arms = (0.8, 0.0, 1.3)
    out = moving.run(0.5, (0.0, 0.4))
    moving.arms = (0.8, 1.3, 1.3)
    linear, turning = way(out + moving.run(2.0, (0.0, 0.4)))
    assert linear == 0 and turning == pytest.approx(-0.26, abs=0.03)        # 15 degrees


def test_looks_again_only_while_somebody_asks_for_motion(moving):
    moving.latch.on_stop("creep")
    moving.latch.on_obstacles(moving.now, False, close_by=True)
    moving.latch.output(moving.now)
    assert moving.latch.hidden
    moving.run(1.0)
    assert set(moving.run(5.0)) == {(0.0, 0.0)}


def test_a_shut_gate_does_not_use_up_the_way_back(moving):
    """In a narrow door the motion gate was shut while the latch wanted to look again. It used up its way without moving and
    asked for a person (simulation, 2026-12-24)."""

    def wheels(seconds, follow):
        out = [(0.0, 0.0)]
        for _ in range(round(seconds / 0.05)):
            moving.latch.on_wheels(*(out[-1] if follow else (0.0, 0.0)), moving.now)
            out += moving.run(0.05, (0.2, 0.1))
        return out

    moving.run(1.0, (0.2, 0.0))
    moving.arms = (0.03, 1.3, 1.3)
    assert wheels(9.0, follow=False)[-1] == (-0.05, 0.0) and moving.latch.doing == "goes back to look again"
    moving.arms = (0.8, 1.3, 1.3)
    assert way(wheels(3.0, follow=True))[0] == pytest.approx(-0.12, abs=0.01) and not moving.latch.needs_person
    assert moving.run(2.6, (0.2, 0.1))[-1] == (0.2, 0.1)


def test_a_measured_way_back_is_as_good_as_its_own_but_replaces_nobody_at_the_start(moving):
    def steered(drive, seconds):
        for _ in range(round(seconds / 0.05)):
            drive.latch.on_steered_back(drive.now)
            out = drive.run(0.05, (-0.05, 0.0))
        return out[-1]

    moving.run(1.0, (0.2, 0.0))
    moving.latch.way.clear()                                            # it knows none itself
    moving.arms = (0.03, 1.3, 1.3)
    moving.run(2.0, (0.2, 0.0))
    assert moving.latch.needs_person and set(moving.run(1.0, (-0.05, 0.0))) == {(0.0, 0.0)}
    assert steered(moving, 0.5) == (-0.05, 0.0) and moving.latch.needs_person
    moving.arms = (0.8, 1.3, 1.3)
    steered(moving, 1.0)                                                # 7 cm: it could look again
    assert moving.latch.closed and not moving.latch.needs_person
    assert set(moving.run(2.4, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)
    started = Drive()
    started.run(1.0)
    started.latch.came = 0.3
    assert steered(started, 2.0) == (0.0, 0.0) and started.latch.needs_person


def test_does_not_go_back_while_it_is_blind(moving):
    moving.run(1.0, (0.2, 0.0))
    moving.arms = (0.03, 1.3, 1.3)
    moving.run(0.2, (0.2, 0.0))
    assert set(moving.run(2.0, (0.2, 0.0), clouds=False)[12:]) == {(0.0, 0.0)}


def test_without_a_way_back_a_person_has_to_look(moving):
    moving.run(62.0)
    moving.arms = (0.03, 1.3, 1.3)
    assert set(moving.run(5.0, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.latch.needs_person and "no way back" in moving.latch.reason


@pytest.mark.parametrize("rate, stops", [(0.3, False), (-0.3, False), (0.5, False), (-0.5, True)])
def test_turning_only_as_fast_as_the_way_of_the_arm_is_seen(moving, rate, stops):
    on_arms = moving.latch.on_arms
    moving.latch.on_arms = lambda at, *free: on_arms(at, *free, 1.3, 0.35)      # 20 degrees to the right
    moving.arms = (0.8, 1.3, 1.3)
    moving.run(0.3, (0.0, rate))
    assert moving.latch.closed == stops and not (stops and moving.latch.needs_person)
    assert ("sees" in moving.latch.reason) == stops


def test_a_command_the_latch_refuses_does_not_prove_a_clear_way(moving):
    moving.latch.on_stop("stop_zone")
    moving.run(7.0, (-0.1, 0.0))
    assert moving.latch.closed
    assert set(moving.run(2.3, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.4, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_another_direction_starts_the_waiting_again(moving):
    moving.latch.on_stop("turn")
    moving.run(2.0, (0.0, 0.3))
    assert set(moving.run(2.3, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.4, (0.2, -0.05))[-1] == (0.2, -0.05)


def test_steering_corrections_do_not_start_the_waiting_again(moving):
    moving.latch.on_stop("stop_zone")
    for i in range(14):
        out = moving.run(0.2, (0.2, 0.05 * (-1) ** i))
    assert out[-1] == (0.2, -0.05)


def test_looks_again_when_something_vanishes_beside_a_gently_held_robot(moving):
    """The governor held the robot, so the latch never closed. The filter then hid what was too close."""
    moving.run(1.0, (0.0, 0.3))
    moving.arms = (0.8, math.radians(4), 1.3)
    assert set(moving.run(3.0)) == {(0.0, 0.0)} and not moving.latch.closed
    moving.arms = (0.8, 1.3, 1.3)
    out = moving.run(2.0, (0.0, 0.3))
    assert "out of sight" in moving.latch.reason and max(w for _, w in out) <= 0 and way(out)[1] < -0.15
    assert moving.run(3.0, (0.0, 0.3))[-1] == (0.0, 0.3)


def test_a_door_post_beside_the_arms_does_not_send_it_back(moving):
    moving.arms = (0.8, 0.0, 0.0)
    assert set(moving.run(2.0, (0.2, 0.0))) == {(0.2, 0.0)}
    moving.arms = (0.8, 1.3, 1.3)
    assert set(moving.run(2.0, (0.2, 0.0))) == {(0.2, 0.0)}
    assert set(moving.run(1.0, (0.0, 0.3))) == {(0.0, 0.3)}         # 0.4 m further on
