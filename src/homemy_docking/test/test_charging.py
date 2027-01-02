"""When charging ends, begins again, and when the robot may switch itself off."""

import pytest

from homemy_docking.charging import Battery, Charging, ChargingLimits


def run(charging, seconds, battery, start=0.0, **how):
    """One call per second. Returns the time afterwards and how often the station was to begin anew."""
    pulses, time = 0, start
    while time < start + seconds:
        charging.step(time, battery, **how)
        pulses += charging.anew
        time += 1.0
    return time, pulses


def test_charges_until_the_voltage_has_been_there_for_a_minute():
    charging = Charging()
    time, pulses = run(charging, 3600, Battery(40.9, True, 80.0, 21.0))
    assert not charging.hold and not pulses and charging.problem is None
    time, _ = run(charging, 50, Battery(41.35, True, 94.0, 21.0), time)
    assert not charging.hold
    time, _ = run(charging, 5, Battery(41.2, True, 94.0, 21.0), time)             # a short dip: the minute begins anew
    time, _ = run(charging, 50, Battery(41.35, True, 94.0, 21.0), time)
    assert not charging.hold
    time, pulses = run(charging, 15, Battery(41.35, True, 95.0, 21.0), time)
    assert charging.hold and not pulses


def test_begins_again_when_the_battery_has_become_low():
    charging = Charging()
    time, _ = run(charging, 70, Battery(41.4, True, 95.0))
    time, pulses = run(charging, 86400, Battery(40.9, False, 90.0), time)
    assert charging.hold and not pulses                                     # a whole day at the station does not touch the battery
    charging.step(time, Battery(40.4, False, 84.9))
    assert not charging.hold and charging.anew
    charging.step(time + 1, Battery(40.4, False, 84.9))
    assert not charging.hold and not charging.anew


def test_without_a_percentage_the_voltage_at_rest_counts():
    charging = Charging()
    time, _ = run(charging, 70, Battery(41.4, True))
    time, pulses = run(charging, 100, Battery(39.0, False), time)
    assert charging.hold and not pulses                                     # not yet at rest
    run(charging, 60, Battery(39.9, False), time)
    assert not charging.hold


@pytest.mark.parametrize("celsius, word", [(1.0, "zu kalt"), (44.0, "zu warm")])
def test_holds_outside_zero_to_45_degrees(celsius, word):
    charging = Charging()
    charging.step(0.0, Battery(40.0, True, 70.0, 20.0))
    charging.step(1.0, Battery(40.0, True, 70.0, celsius))
    assert charging.hold and word in charging.problem
    back = 3.0 if celsius < 10 else 42.0
    charging.step(2.0, Battery(40.0, False, 70.0, back))
    assert charging.hold                                                    # not to and fro at the limit
    charging.step(3.0, Battery(40.0, False, 70.0, 20.0))
    assert not charging.hold and charging.anew and charging.problem is None


def test_a_sensor_that_says_nothing_does_not_stop_it():
    """The station measures the temperature as well, and without it nothing is switched on at all."""
    charging = Charging()
    charging.step(0.0, Battery(40.0, True, 70.0, None))
    assert not charging.hold


def test_the_second_sensor_is_missed():
    charging = Charging()
    time, _ = run(charging, 60, Battery(40.0, True, 70.0))
    assert charging.problem is None
    time, _ = run(charging, 5, Battery(40.0, True, 70.0), time)
    assert "zweite Temperaturfühler" in charging.problem and not charging.hold and not charging.stop
    charging.step(time, Battery(40.0, True, 70.0, 21.0))
    assert charging.problem is None


@pytest.mark.parametrize("why", ["full", "warm"])
def test_a_relay_that_sticks(why):
    """HOLD has to end the charging. Nobody else would notice before it matters."""
    charging, battery = Charging(), Battery(41.4 if why == "full" else 40.0, True, 80.0, 21.0 if why == "full" else 44.0)
    time, _ = run(charging, 62 if why == "full" else 2, battery)
    assert charging.hold and not charging.stop
    time, _ = run(charging, 14, battery, time)
    assert not charging.stop                                                # the current may take a moment
    run(charging, 4, battery, time)
    assert charging.stop and "nicht abschalten" in charging.problem
    charging.gone()
    assert not charging.stop and not charging.hold


def test_nothing_flows():
    charging = Charging()
    time, pulses = run(charging, 15, Battery(38.0, False, 60.0, 21.0))
    assert charging.problem is None and not pulses
    time, pulses = run(charging, 595, Battery(38.0, False, 60.0, 21.0), time)
    assert "kein Strom" in charging.problem and pulses == 2 and not charging.hold
    run(charging, 2, Battery(38.2, True, 60.0, 21.0), time)
    assert charging.problem is None


def test_nothing_flows_because_the_battery_is_full():
    """The station has ended it, or the robot has come back after a short way."""
    charging = Charging()
    _, pulses = run(charging, 60, Battery(40.9, False, 96.0))
    assert charging.hold and not pulses and charging.problem is None


def test_switches_off_only_if_told_and_if_there_is_something_to_charge():
    low, high = Battery(38.0, True, 60.0), Battery(40.8, True, 90.0)
    for battery, stay_on, expected in ((low, True, False), (low, False, True), (high, False, False)):
        charging = Charging()
        run(charging, 20, battery, stay_on=stay_on)
        assert not charging.may_switch_off                                  # not before it really charges
        run(charging, 20, battery, 20.0, stay_on=stay_on)
        assert charging.may_switch_off == expected
    charging = Charging()
    run(charging, 300, low._replace(charging=False), stay_on=False)
    assert not charging.may_switch_off


def test_gone_forgets_everything():
    charging = Charging()
    run(charging, 70, Battery(41.4, True, 95.0))
    charging.gone()
    assert not charging.hold and charging.problem is None and not charging.may_switch_off


def test_time_left():
    """2 A into 17.5 Ah: 1 % takes 5.25 minutes."""
    charging = Charging(ChargingLimits())
    assert charging.minutes_left(Battery(38.0, True, 55.0)) == 210
    assert charging.minutes_left(Battery(38.0, True, 97.0)) == 0
    assert charging.minutes_left(Battery(38.0, False, 55.0)) is None and charging.minutes_left(Battery(38.0, True)) is None
