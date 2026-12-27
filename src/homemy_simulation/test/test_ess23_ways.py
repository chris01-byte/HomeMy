"""The simulated ESS23-RS on its way to a position, as homemy_drivebase drives it with motion_mode "steps"."""

import pytest

from homemy_simulation import ess23_sim as sim

PER_S = 1000.0 / 60.0               # counts per second at 1 rpm


@pytest.fixture
def clock(monkeypatch):
    class Clock:
        now = 100.0

        def monotonic(self):
            return self.now
    monkeypatch.setattr(sim, "time", Clock())
    return sim.time


def motor(high_word_first=True, ramp_ms=99, at=0):
    m = sim.Ess23Motor(1, high_word_first=high_word_first, position_counts=at)
    for register in (sim.REG_WAY_ACCEL, sim.REG_WAY_DECEL, sim.REG_ACCEL, sim.REG_DECEL):
        m.write(register, ramp_ms)
    return m


def go(m, target, rpm):
    words = (target >> 16 & 0xFFFF, target & 0xFFFF)
    for register, value in zip((sim.REG_WAY_SPEED, sim.REG_TARGET, sim.REG_TARGET + 1), (rpm, *(words if m.high_word_first else words[::-1]))):
        assert m.write(register, value)
    assert m.write(sim.REG_COMMAND, sim.COMMAND_GO_TO)


def run(m, clock, seconds, step=0.01):
    """The wheel turns as the motor does. [(time, speed, counts)]"""

    path, exact, began = [], float(m.position_counts), clock.now
    for i in range(1, round(seconds / step) + 1):
        clock.now = began + i * step
        speed = m.advance(clock.now)
        exact += speed * PER_S * step
        m.position_counts = round(exact)
        path.append((i * step, speed, m.position_counts))
    return path


@pytest.mark.parametrize("high_word_first", [True, False])
@pytest.mark.parametrize("target", [900, -900, 70000])
def test_it_goes_to_the_target_and_stays_there(clock, target, high_word_first):
    m = motor(high_word_first, at=target - 700 if target > 0 else target + 700)
    m.advance(clock.now)
    go(m, target, 120)
    assert m.target_rpm() == (120.0 if target > 0 else -120.0)
    path = run(m, clock, 1.5)
    # 700 counts at 2000 a second: it hears it after 0.09 s, speeds up and brakes within 0.1 s each
    assert next(t for t, speed, _ in path if t > 0.3 and speed == 0.0) == pytest.approx(0.09 + 0.35 + 0.1, abs=0.03)
    assert abs(path[-1][2] - target) <= 25                      # 25 counts are 1.2 mm of the wheel
    assert path[-1][1] == 0.0 and m.target_rpm() == 0.0


def test_new_targets_replace_each_other_and_it_turns_evenly(clock):
    m, path = motor(), []
    for _ in range(20):
        go(m, m.position_counts + 700, 120)
        path += run(m, clock, 0.12)
    assert {speed for _, speed, _ in path[30:]} == {120.0}
    last = m.position_counts
    end = run(m, clock, 1.0)
    assert end[-1][1] == 0.0 and end[-1][2] - last == pytest.approx(700 - 0.12 * 2000, abs=30)


def test_a_new_speed_and_a_stop_take_one_ramp_and_a_target_behind_it_turns_it_round(clock):
    m = motor()
    go(m, 100000, 120)
    run(m, clock, 0.5)
    go(m, 100000, 30)
    path = run(m, clock, 0.3)
    assert path[8][1] == 120.0 and path[20][1] == 30.0
    go(m, m.position_counts - 1000, 60)
    path = run(m, clock, 0.3)
    assert path[8][1] == 30.0 and path[20][1] == -60.0
    m.write(sim.REG_COMMAND, sim.COMMAND_STOP)
    assert m.target_rpm() == 0.0
    path = run(m, clock, 0.3)
    assert path[8][1] == -60.0 and path[20][1] == 0.0


def test_a_target_closer_than_it_can_brake_is_passed_and_it_comes_back(clock):
    """So the driver may never ask for one (homemy_drivebase/position_steps.py)."""

    m = motor()
    go(m, 100000, 150)
    run(m, clock, 0.5)
    target = m.position_counts + 20
    go(m, target, 150)
    path = run(m, clock, 1.5)
    assert max(at for _, _, at in path) > target + 200 and abs(path[-1][2] - target) <= 30


def test_it_always_comes_to_an_end(clock):
    """The first version could stand still for ever between two instants, and the simulation with it."""

    for rpm in (1, 7, 60, 125, 250):
        for way in (1, 5, 6, 37, 350, 729, 1458):
            for step in (0.001, 0.0137, 0.05):
                m = motor(at=-way)
                m.advance(clock.now)
                go(m, 0, rpm)
                path = run(m, clock, 0.09 + way / rpm / PER_S + 0.4, step)
                assert path[-1][1] == 0.0 and abs(path[-1][2]) <= 2 + rpm * PER_S * step, (rpm, way, step)


def test_an_alarm_and_a_loss_of_power_end_the_way(clock):
    bus = sim.Ess23Bus([motor()])
    m = bus.motors[1]
    go(m, 100000, 120)
    assert run(m, clock, 0.5)[-1][1] == 120.0
    bus.set_fault(1, sim.ALARM)
    assert run(m, clock, 0.1)[-1][1] == 0.0
    go(m, 100000, 120)                                          # it takes the command and stands still
    assert run(m, clock, 0.5)[-1][1] == 0.0 and m.target_rpm() == 0.0
    bus.set_power(False)
    bus.set_power(True)
    assert (m.stored[sim.REG_WAY_SPEED], m.stored[sim.REG_WAY_ACCEL]) == (60, 100)
    m.position_counts = 0
    go(m, 100000, 120)
    assert run(m, clock, 0.5)[-1][1] == 120.0


def test_several_registers_in_one_telegram():
    def block(address, *values):
        data = b"".join(value.to_bytes(2, "big") for value in values)
        return sim.with_crc(bytes((1, 0x10)) + address.to_bytes(2, "big") + len(values).to_bytes(2, "big") + bytes((len(data),)) + data)

    bus = sim.Ess23Bus([sim.Ess23Motor(1), sim.Ess23Motor(2)])
    telegram = block(sim.REG_WAY_SPEED, 120, 1, 5)
    assert bus.feed(telegram[:9]) == b""                        # it comes in pieces
    assert bus.feed(telegram[9:]) == sim.with_crc(telegram[:6])
    stored = bus.motors[1].stored
    assert [stored[register] for register in (sim.REG_WAY_SPEED, sim.REG_TARGET, sim.REG_TARGET + 1)] == [120, 1, 5]
    # There is no 0x0026 (manual V1.0, PDF p. 70), so 0x0023 to 0x0027 is refused as a whole.
    assert bus.feed(block(sim.REG_WAY_SPEED, 60, 0, 9, 0, sim.COMMAND_GO_TO))[1] == 0x90
    assert stored[sim.REG_WAY_SPEED] == 120 and bus.motors[1].way is None
    assert bus.feed(block(sim.REG_WAY_SPEED, 60)[:-1] + b"\x00") == b"" and bus.crc_errors
