"""A motor that hears nothing more stops at its last target. As long as the next one comes in time it turns evenly."""

import math

import pytest

from homemy_drivebase.follow_watch import FollowWatch
from homemy_drivebase.position_steps import WheelSteps

LEAD_S, REACT_S, RAMP_S, PER_S = 0.35, 0.1, 0.099, 1000.0 / 60.0


class Motor:
    """It hears an order ``react_s`` later, gets to a new speed within its ramp, and brakes with its ramp so that it stands at its target.
    Past the target it turns round."""

    def __init__(self, react_s):
        self.react_s, self.at, self.rpm, self.orders, self.order, self.rate = react_s, 0.0, 0.0, [], None, 0.0

    def go(self, now, rpm, target):
        self.orders.append((now + self.react_s, abs(rpm), target))

    def run(self, now, dt):
        while self.orders and self.orders[0][0] <= now:
            _, top, target = self.orders.pop(0)
            goal = math.copysign(top, target - self.at)
            self.order, self.rate = (top, target), max(abs(goal - self.rpm), 1e-9) / RAMP_S
        if self.order is None:
            return
        top, target = self.order
        rest, brakes = target - self.at, top / RAMP_S
        allowed = math.sqrt(2.0 * brakes * abs(rest) / PER_S)
        goal, change = math.copysign(min(top, allowed), rest), max(self.rate, brakes) * dt
        if self.rpm * rest > 0.0 and allowed <= abs(self.rpm) <= top or abs(goal - self.rpm) <= change:
            self.rpm = goal
        else:
            self.rpm += math.copysign(change, goal - self.rpm)
        if abs(rest) <= 0.5 and abs(self.rpm) <= brakes * 0.003:
            self.at, self.rpm, self.order = target, 0.0, None
        self.at += self.rpm * PER_S * dt


def drive(speeds, until, react_s=0.09, every_s=0.12, silent=(math.inf, math.inf)):
    """speeds: time -> rpm. Returns (time, rpm, counts) every ms."""

    motor, steps, path, next_order, dt = Motor(react_s), WheelSteps(1000.0, LEAD_S, REACT_S, RAMP_S), [], 0.0, 0.001
    for i in range(int(until / dt)):
        now = i * dt
        if now >= next_order and not silent[0] <= now < silent[1]:
            next_order, rpm = now + every_s, float(speeds(now))
            motor.go(now, rpm, steps.target(now, round(motor.at), now, rpm))
            steps.told(now, rpm)
        motor.run(now, dt)
        path.append((now, motor.rpm, motor.at))
    return path


@pytest.mark.parametrize("react_s", [0.01, 0.09])
@pytest.mark.parametrize("rpm", [2, 10, 125, 250, -125])
def test_it_turns_evenly_and_stands_soon_after_the_last_target(rpm, react_s):
    path = drive(lambda now: rpm, 3.0, react_s, silent=(1.93, math.inf))
    last = max(i * 0.12 for i in range(17) if i * 0.12 < 1.93)
    evenly = [speed for now, speed, _ in path if 0.3 < now < last]
    assert min(evenly) == pytest.approx(max(evenly), abs=0.01 * abs(rpm)) == pytest.approx(rpm, rel=0.01)
    stands = next(now for now, _, at in path if now > last and abs(at - path[-1][2]) < 0.5)
    way = abs(path[-1][2] - next(at for now, _, at in path if now >= last))
    assert stands - last < 0.45                                             # 0.5 s are allowed (contracts/ros/motion-control.md)
    assert way <= abs(rpm) * PER_S * (LEAD_S + 0.01) + 1.5                  # at 125 rpm, 0.1 m/s, that is 3.5 cm


@pytest.mark.parametrize("react_s", [0.01, 0.09])
@pytest.mark.parametrize("before, after", [(150, 10), (150, 2), (250, 30), (-150, -10)])
def test_when_it_shall_get_much_slower_it_never_runs_past_its_target(before, after, react_s):
    """The next target lay closer than the motor can brake: it ran past it and came back (simulation, 2026-12-26)."""

    for change in (1.0, 1.03, 1.06, 1.09):
        path = drive(lambda now, change=change: before if now < change else after, 2.5, react_s)
        slowest = min(math.copysign(speed, before * speed) for now, speed, _ in path if now > 0.5)
        assert slowest == pytest.approx(abs(after), rel=0.02)


def test_after_a_late_target_it_goes_on_at_once():
    path = drive(lambda now: 125, 3.0, silent=(1.0, 1.3))                   # the last one at 0.96 s, 0.34 s before the next
    around = {round(now, 3): speed for now, speed, _ in path if 0.5 < now < 2.5}
    assert min(around.values()) == 0.0 and around[1.25] == 125
    assert all(speed == pytest.approx(125) for now, speed in around.items() if now > 1.3 + 0.09 + RAMP_S + 0.02)


def test_it_says_when_it_brakes_and_when_it_stands_at_the_latest():
    steps = WheelSteps(1000.0, LEAD_S, REACT_S, RAMP_S)
    assert steps.brakes_after_s() == pytest.approx(0.3005)
    assert steps.stands_after_s(5.0, 125.0) == pytest.approx(0.449)
    steps.told(5.0, 150.0)
    assert steps.way(5.1, 10.0) == pytest.approx(10 * PER_S * LEAD_S + 140 * PER_S * (REACT_S + RAMP_S / 2.0))
    assert steps.stands_after_s(5.1, 10.0) > 2.0                            # it creeps to a target that lies further than it needs
    steps.told(5.1, 10.0)
    assert steps.way(5.2, 10.0) > 300.0                                     # the change may not have arrived yet
    assert steps.way(5.4, 10.0) == pytest.approx(10 * PER_S * LEAD_S)
    steps.told(5.4, 0.0)
    assert (steps.rpm, steps.since) == (0.0, 5.4)
    assert steps.way(5.7, -20.0) == pytest.approx(20 * PER_S * LEAD_S)


def test_the_target_lies_ahead_of_where_the_wheel_is_now_not_of_where_it_was_read():
    steps = WheelSteps(1000.0, LEAD_S, REACT_S, RAMP_S)
    assert steps.target(1.0, 0, 0.9, 60.0) == 350                           # it stood
    steps.told(1.0, 60.0)
    assert steps.target(1.5, 0, 1.45, 60.0) == 400
    assert steps.target(1.5, 0, 1.45, -60.0) == -350
    assert steps.target(1.5, -5, 1.5, 1.0) == -5 + round(1.0 * PER_S * LEAD_S + 59.0 * PER_S * (REACT_S + RAMP_S / 2.0))
    assert steps.target(9.0, 0, 1.5, 60.0) == 700                           # an answer from long ago says no more than that


@pytest.mark.parametrize("wrong", [dict(counts_per_turn=0.0), dict(lead_s=math.nan), dict(react_s=-0.1), dict(ramp_s=0.0)])
def test_nonsense_is_refused(wrong):
    with pytest.raises(ValueError):
        WheelSteps(**{**dict(counts_per_turn=1000.0, lead_s=0.35, react_s=0.1, ramp_s=0.1), **wrong})


def test_a_motor_that_brakes_because_the_next_target_came_late_is_no_motor_in_alarm():
    """But one that stands although its targets come in time is one."""

    def first_blame(pause_s, knows=True, dies_at=math.inf):
        watch, turned, valid, told_at = FollowWatch(0.35), 0.0, 0.0, None
        for i in range(1, 160):
            now = i * 0.05
            if told_at is None or now - told_at >= (pause_s if 2.9 < told_at < 3.0 else 0.09):
                told_at, valid = now, now + 0.3
                watch.told(now, 60.0, 60.0, *([valid] if knows else []))
            turned += 0.05 if now <= valid + 0.05 and now < dies_at else 0.0        # at 60 rpm, until the target
            if (which := watch.measured(now, turned, turned)) is not None:
                return now, which
        return None

    assert first_blame(0.1) is None and first_blame(1.5) is None
    assert first_blame(1.5, knows=False) is not None                        # as it was with speeds
    at, which = first_blame(0.1, dies_at=5.0)
    assert which == "both" and at <= 5.5
