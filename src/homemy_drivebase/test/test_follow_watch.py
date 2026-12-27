"""A motor that answers but does not turn is found soon; one that only takes its time is not blamed."""

import math
import random

import pytest

from homemy_drivebase.follow_watch import FollowWatch

RPM_PER_MPS = 60.0 / (2.0 * math.pi * 0.0762) * 10.0        # speed of the robot -> speed of the motor
SETTLE_S = 0.35


class Motor:
    """It starts late and spreads every change over its ramp, like the real one (homemy_simulation/ess23_sim.py)."""

    def __init__(self, latency_s=0.13, ramp_s=0.1):
        self.latency_s, self.ramp_s = latency_s, ramp_s
        self.orders, self.goal, self.rate, self.rpm, self.turns, self.dead = [], 0.0, 0.0, 0.0, 0.0, False

    def tell(self, now, rpm):
        self.orders.append((now + self.latency_s, rpm))

    def run(self, now, dt):
        while self.orders and self.orders[0][0] <= now:
            goal = self.orders.pop(0)[1]
            self.rate, self.goal = abs(goal - self.goal) / self.ramp_s, goal
        gap = self.goal - self.rpm
        self.rpm = 0.0 if self.dead else self.rpm + math.copysign(min(abs(gap), self.rate * dt), gap)
        self.turns += self.rpm / 60.0 * dt


def drive(speeds, dies_at=None, dead=(1,), until=None, noise=None, latency_s=0.13):
    """Commands at 10 Hz and answers at 20 Hz, like the driver. ``speeds``: time -> (left, right) in m/s of the wheels.
    Returns (time, which motor), or None if nobody is blamed."""

    motors, watch, dt = (Motor(latency_s), Motor(latency_s)), FollowWatch(SETTLE_S), 0.005
    sent, next_order, next_answer, last_time = (0.0, 0.0), 0.0, 0.02, until or 10.0
    watch.told(0.0, 0.0, 0.0)
    for step in range(1, int(last_time / dt)):
        now = step * dt
        for index, motor in enumerate(motors):
            motor.dead = motor.dead or (dies_at is not None and now >= dies_at and index in dead)
            motor.run(now, dt)
        if now >= next_order:
            next_order = now + 0.1
            wanted = tuple(float(round(v * RPM_PER_MPS)) for v in speeds(now))
            if wanted != sent:
                sent = wanted
                for motor, rpm in zip(motors, wanted):
                    motor.tell(now, rpm)
                watch.told(now, *wanted)
        if now >= next_answer:
            next_answer = now + 0.05 + (noise.uniform(0.0, 0.2) if noise and noise.random() < 0.1 else 0.0)
            which = watch.measured(now, *(round(motor.turns, 3) for motor in motors))
            if which is not None:
                return now, which
    return None


@pytest.mark.parametrize("speed", [0.2, 0.12, 0.05, 0.02, 0.01, -0.05, -0.12])
def test_a_healthy_pair_is_never_blamed(speed):
    assert drive(lambda t: (speed, speed) if 1.0 < t < 5.0 else (0.0, 0.0)) is None
    assert drive(lambda t: (speed, -speed) if t % 1.0 < 0.6 else (0.0, 0.0)) is None        # turning in short steps


def test_a_driver_who_changes_his_mind_all_the_time_blames_nobody():
    for seed in range(20):
        dice = random.Random(seed)
        plan = [(dice.uniform(-0.2, 0.2), dice.uniform(-0.2, 0.2)) for _ in range(200)]
        every = dice.choice((0.1, 0.3, 0.7, 1.5))
        assert drive(lambda t: plan[int(t / every)], noise=dice, latency_s=dice.uniform(0.05, 0.16)) is None, (seed, every)


def test_speeding_up_and_slowing_down_blames_nobody():
    assert drive(lambda t: (0.12 * math.sin(t), 0.12 * math.sin(t + 0.4)), until=20.0) is None


def test_a_motor_that_only_creeps_towards_its_speed_is_not_blamed():
    """The orders of the drive that stopped by itself (GitHub, "geschoben", 2026-12-25): driving back, 50 ms of standing, then turning
    with small steps. The next speed came before the wheel stood, and it closed the rest of the gap only at the pace of those steps."""

    motor, watch, dt, now = Motor(), FollowWatch(SETTLE_S), 0.005, 0.0
    orders = [(0.0, -0.0714), (2.0, 0.0), (2.05, 0.003), (2.15, 0.006), (2.25, 0.0116), (2.35, 0.0178), (2.45, 0.0212), (2.55, 0.024),
              (2.65, 0.0318), (2.75, 0.0372), (2.85, 0.038), (2.95, 0.0388)]
    watch.told(0.0, 0.0, 0.0)
    slowest = 1.0
    while now < 9.0:                                                        # it takes 4 s, the last step was that small
        now += dt
        motor.run(now, dt)
        if orders and now >= orders[0][0]:
            rpm = orders.pop(0)[1] * RPM_PER_MPS
            motor.tell(now, rpm)
            watch.told(now, rpm, rpm)
        if round(now / dt) % 10 == 0:                                       # both motors alike, 20 answers per second
            assert watch.measured(now, motor.turns, motor.turns) is None, now
            slowest = min(slowest, motor.rpm / motor.goal) if now > 3.4 else slowest
    assert slowest < 0.5 and motor.rpm > 0.95 * motor.goal                  # it was slow indeed, and it got there

    motor.dead = True                                                       # and this one is found at once
    found = None
    while found is None:
        now += dt
        motor.run(now, dt)
        if round(now / dt) % 10 == 0:
            found = watch.measured(now, motor.turns, motor.turns)
    assert found == "both" and now < 9.5


@pytest.mark.parametrize("speed, within_s", [(0.2, 0.2), (0.12, 0.2), (-0.12, 0.2), (0.05, 0.25), (0.02, 0.45), (0.01, 0.8)])
def test_a_motor_that_dies_while_driving_is_found(speed, within_s):
    for index, name in ((0, "left"), (1, "right")):
        for dies_at in (3.0, 3.01, 3.02, 3.03, 3.04):
            at, which = drive(lambda t: (speed, speed), dies_at=dies_at, dead=(index,))
            assert which == name and 0.0 < at - dies_at <= within_s, (dies_at, at)


def test_a_motor_that_is_dead_from_the_start_is_found():
    at, which = drive(lambda t: (0.12, 0.12) if t > 2.0 else (0.0, 0.0), dies_at=0.0)
    assert which == "right" and at < 2.7
    at, which = drive(lambda t: (0.12, 0.12) if t > 2.0 else (0.0, 0.0), dies_at=0.0, dead=(0, 1))
    assert which == "both" and at < 2.7


@pytest.mark.parametrize("name, index", [("left", 0), ("right", 1)])
def test_a_busy_computer_between_two_answers_is_no_motor_in_alarm(name, index):
    """Both turned at 125 rpm as told, and the order ended because "a motor does not follow" (GitHub, 2026-12-26). One round of questions
    had taken so long that one counter was much older than the time in the middle of it."""

    def rounds(slow, knows, dies_at=math.inf):
        """The first blame. slow: so long takes the round at 2.0 s, and so much older is the counter that was read first."""
        watch, begins, turned = FollowWatch(SETTLE_S), 1.0, lambda t: 125.0 / 60.0 * t
        watch.told(0.0, 125.0, 125.0)
        while begins < 4.0:
            took = slow if abs(begins - 2.0) < 0.03 else 0.01
            read = [begins + took, begins + took]
            read[index] = begins
            counters = [turned(t) for t in read]
            counters[index] = min(counters[index], turned(dies_at))
            if found := watch.measured(begins + took / 2.0, *counters, *([took] if knows else [])):
                return begins + took, found
            begins += took + 0.05
        return None

    assert rounds(0.2, knows=False) == (pytest.approx(2.2, abs=0.03), name)              # as it was
    assert all(rounds(slow, knows=True) is None for slow in (0.01, 0.05, 0.1, 0.2, 0.4))
    at, found = rounds(0.01, knows=True, dies_at=3.0)
    assert found == name and at < 3.25                                      # and one that really stands is found as soon as before


def test_a_motor_that_turns_the_wrong_way_is_found():
    watch = FollowWatch(SETTLE_S)
    watch.told(0.0, 60.0, 60.0)
    found = [watch.measured(t / 20.0, t / 20.0, -t / 20.0) for t in range(1, 40)]
    assert set(found[:7]) == {None} and "right" in found and "left" not in found


def test_both_stand_when_two_answers_after_the_stop_show_no_turn():
    watch, seen = FollowWatch(SETTLE_S), []
    assert not watch.stands(0.0)                                            # nobody knows
    for t, left, right in ((1.00, 3.0, 5.0), (1.05, 3.0, 5.04), (1.10, 3.0, 5.05), (1.15, 3.0, 5.052), (1.20, 3.0, 5.052)):
        watch.measured(t, left, right)                                      # the right one rolls out: 48, 12, 2, 0 rpm
        seen.append(watch.stands(1.0))
    assert seen == [False, False, False, True, True]
    assert watch.stands(1.15) and not watch.stands(1.16)                    # an answer from before the stop took effect tells nothing
    watch.forget()
    assert not watch.stands(1.0)


def test_new_counters_and_unknown_speeds_blame_nobody():
    watch = FollowWatch(SETTLE_S)
    assert [watch.measured(t / 20.0, 0.0, 0.0) for t in range(1, 40)] == [None] * 39        # nobody has told them anything
    watch.told(2.0, 60.0, 60.0)
    assert [watch.measured(2.0 + t / 20.0, t / 20.0, t / 20.0) for t in range(1, 40)] == [None] * 39
    watch.forget()                                      # they were switched off and on, and count from zero
    assert [watch.measured(4.0 + t / 20.0, t / 20.0, t / 20.0) for t in range(1, 40)] == [None] * 39
    assert watch.measured(5.0, 0.0, 0.0) is None        # an answer from the past


@pytest.mark.parametrize("bad", [dict(settle_s=0.0), dict(turns=-1.0), dict(share=1.0), dict(span_s=math.nan)])
def test_nonsense_is_refused(bad):
    with pytest.raises(ValueError):
        FollowWatch(**{"settle_s": SETTLE_S, **bad})
