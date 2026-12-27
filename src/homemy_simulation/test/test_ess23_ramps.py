"""The ramps of the ESS23-RS as measured on Amadeus (roboter_ws, tools/kartierung/antriebsmodell.py)."""

import pytest

from homemy_simulation import ess23_sim as sim


def motor(accel_ms, decel_ms=400):
    m = sim.Ess23Motor(1, latency_s=0.09)
    m.write(sim.REG_ACCEL, accel_ms)
    m.write(sim.REG_DECEL, decel_ms)
    m.write(sim.REG_COMMAND, sim.COMMAND_START)
    m._pending.clear()
    return m


def follow(m, commands, seconds, step=0.01):
    """commands: {time: rpm}. Speed after every step."""
    todo, found = dict(commands), []
    m.advance(0.0)
    for i in range(round(seconds / step)):
        now = i * step
        for at in [t for t in todo if t <= now + 1e-9]:
            m.setpoint_rpm = todo.pop(at)
            m._pending.append((now, m.target_rpm(), False))
        found.append(m.advance(now))
    return found


def test_a_step_takes_the_ramp_time():
    speeds = follow(motor(2000), {0.0: 153}, 3.0)
    assert speeds[8] == 0.0
    assert speeds[109] == pytest.approx(153 / 2, abs=2) and speeds[-1] == 153


def test_small_steps_with_a_long_ramp_creep():
    """Amadeus K-6c: the planner raises the speed 20 times a second, and the last small step decides."""

    ramp = {0.05 * i: min(153, 9 * (i + 1)) for i in range(40)}
    assert follow(motor(2000), ramp, 6.0)[-1] < 0.35 * 153
    assert follow(motor(100), ramp, 6.0)[-1] == 153


def test_braking_uses_its_own_ramp():
    m = motor(100, 400)
    follow(m, {0.0: 100}, 1.0)
    m.setpoint_rpm = 0
    m._pending.append((1.0, 0.0, False))
    assert m.advance(1.0 + 0.09 + 0.2) == pytest.approx(50, abs=1)
    assert m.advance(1.0 + 0.09 + 0.41) == 0.0


def test_from_turning_to_driving_the_inner_wheel_keeps_turning_the_wrong_way():
    """The reason HomeMy swayed with 2000 ms: the wheel needs a third of the ramp just to stop."""

    m = motor(2000)
    follow(m, {0.0: -100}, 3.0)
    m.setpoint_rpm = 250
    m._pending.append((3.0, 250.0, False))
    assert m.advance(3.0 + 0.09 + 0.5) < 0 < m.advance(3.0 + 0.09 + 0.7)


def test_a_motor_keeps_up_only_if_a_ramp_ends_before_the_next_setpoint():
    """The driver writes a new setpoint every 100 ms, not every 50 ms: the ramps take 100 ms."""

    def reached(period):
        commands = {round(period * i, 3): min(125, round(125 * period * (i + 1))) for i in range(int(1.0 / period) + 1)}
        return follow(motor(100, 100), commands, 1.3)[-1]

    assert reached(0.10) == 125
    assert reached(0.05) < 0.75 * 125
