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
    assert set(moving.run(4.9, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_every_interruption_starts_the_waiting_again(moving):
    for interruption in (HELD, dict(request=(0.2, 0.0), blocked=True), dict(request=(0.0, 0.0))):
        moving.latch.on_stop("stop_zone")
        moving.run(4.0, (0.2, 0.0))
        moving.run(0.1, **interruption)
        assert set(moving.run(4.0, (0.2, 0.0))) == {(0.0, 0.0)}
    moving.latch.on_stop("stop_zone")
    assert set(moving.run(4.9, (0.2, 0.0))) == {(0.0, 0.0)}


def test_without_a_command_it_stays_closed(moving):
    moving.latch.on_stop("stop_zone")
    moving.run(20.0)
    assert moving.latch.closed


def test_only_a_person_after_start_and_faults(moving):
    d = Drive()
    d.run(20.0, (0.2, 0.0))
    assert d.latch.closed and d.latch.needs_person
    for fault in (dict(clouds=False), dict(monitor=False)):
        moving.run(1.0, (0.2, 0.0), **fault)
        assert set(moving.run(20.0, (0.2, 0.0))) == {(0.0, 0.0)}
        moving.run(1.0)
        assert moving.latch.release(moving.now)[0]


def test_a_fault_during_a_stop_needs_a_person(moving):
    moving.latch.on_stop("stop_zone")
    moving.run(1.0, clouds=False, **HELD)
    assert moving.latch.reason == "no present obstacle cloud" and moving.latch.needs_person
    assert set(moving.run(20.0, (0.2, 0.0))) == {(0.0, 0.0)}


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


def test_reverse_only_where_allowed(moving):
    assert moving.run(0.2, (-0.1, 0.0))[-1] == (0.0, 0.0)
    assert not moving.latch.closed
    d = Drive(allow_reverse=True)
    d.run(1.0)
    d.latch.release(d.now)
    assert d.run(0.2, (-0.1, 0.0))[-1] == (-0.1, 0.0)


@pytest.mark.parametrize("arms, request_, stops", [
    ((0.15, 1.0, 1.0), (0.2, 0.0), False), ((0.09, 1.0, 1.0), (0.2, 0.0), True), ((0.09, 1.0, 1.0), (0.05, 0.0), False),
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
    assert set(moving.run(4.9, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_arms_unknown_or_absent():
    d = Drive()
    d.latch.on_arms = lambda *_: None
    d.run(1.0)
    d.latch.closed = False
    d.run(0.2)
    assert d.latch.reason == "position of the arms unknown" and d.latch.needs_person
    d = Drive(check_arms=False)
    d.latch.on_arms = lambda *_: None
    d.run(1.0)
    assert d.latch.release(d.now)[0] and d.run(0.2, (0.2, 0.0))[-1] == (0.2, 0.0)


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


@pytest.mark.parametrize("arms, person", [((0.05, 1.3, 1.3), False), ((0.03, 1.3, 1.3), True), ((0.8, 0.0, 1.3), True)])
def test_something_next_to_an_arm_may_vanish_and_needs_a_person(moving, arms, person):
    moving.arms = arms
    moving.run(0.3, (0.2, 0.5))
    assert moving.latch.closed and moving.latch.needs_person == person
    moving.arms = (0.8, 1.3, 1.3)                   # hidden by the filter, or really gone
    moving.run(6.0, (0.2, 0.5))
    assert moving.latch.closed == person
    assert ("too close" in moving.latch.reason) == person


def test_something_next_to_the_body_needs_a_person(moving):
    moving.latch.on_stop("creep")
    moving.latch.on_obstacles(moving.now, False, close_by=True)
    moving.latch.output(moving.now)
    assert moving.latch.closed and moving.latch.needs_person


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
    assert set(moving.run(4.8, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.4, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_another_direction_starts_the_waiting_again(moving):
    moving.latch.on_stop("turn")
    moving.run(4.0, (0.0, 0.3))
    assert set(moving.run(4.8, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.4, (0.2, -0.05))[-1] == (0.2, -0.05)


def test_steering_corrections_do_not_start_the_waiting_again(moving):
    moving.latch.on_stop("stop_zone")
    for i in range(26):
        out = moving.run(0.2, (0.2, 0.05 * (-1) ** i))
    assert out[-1] == (0.2, -0.05)
