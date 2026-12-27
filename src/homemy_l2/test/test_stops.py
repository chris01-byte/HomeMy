"""Stage D4, first part: the way of a made-up drive after its zero command, and what follows from it."""

import math

import numpy as np
import pytest

from homemy_l2.stops import Halt, Listener, braking_result, way_after
from homemy_l2.zones import BRAKING, DRIVE


def drive(speed=0.20, reaction=0.09, braking=0.8, steady=2.0, turning=0.0, yaw=0.6, rate=16.7, tick=0.0004, again=None, seed=0):
    """What the listener hears of one stop: commands 20 times a second, wheels as often as rate, in steps of the encoder (tick)."""
    rng, listener, found = np.random.default_rng(seed), Listener(), []
    events = [(k / 20, "command") for k in range(round((steady + 3.0) * 20))]
    events += [(k / rate + rng.uniform(0, 0.004), "wheels") for k in range(round((steady + 3.0) * rate))]
    zero = 0.5 + steady

    def way(t):
        t -= 0.5 + reaction                     # it also starts late
        end = zero - 0.5
        if t < end:
            return speed * max(0.0, t)
        slow = min(t - end, speed / braking)
        return speed * end + speed * slow - braking * slow ** 2 / 2

    for t, kind in sorted(events):
        if kind == "wheels":
            place = round(way(t) / tick) * tick
            listener.on_wheels(t, 3.0 + place * math.cos(yaw), -1.0 + place * math.sin(yaw), yaw)
        else:
            moves = 0.5 <= t < zero or again is not None and t > zero + again
            halt = listener.on_command(t, speed if moves else 0.0, turning if moves else 0.0)
            found += [halt] if halt else []
    return found


@pytest.mark.parametrize("speed, reaction, braking", [(0.20, 0.09, 0.8), (0.12, 0.09, 0.8), (0.20, 0.10, 0.5), (0.20, 0.02, 1.5), (0.20, 0.25, 0.3)])
@pytest.mark.parametrize("rate", [30, 16.7])
def test_finds_way_reaction_and_brake(speed, reaction, braking, rate):
    for seed in range(5):
        [halt] = drive(speed, reaction, braking, rate=rate, seed=seed)
        assert halt.speed == pytest.approx(speed, rel=0.03)
        # The zero command comes with the 50 ms beat of the commands: so much later than its drive began to brake at most.
        assert halt.way == pytest.approx(way_after(speed, reaction, braking), abs=0.002)
        assert way_after(halt.speed, halt.reaction, halt.braking) == pytest.approx(halt.way, abs=1e-6)
        assert halt.reaction == pytest.approx(reaction, abs=0.05)


def test_backwards_and_in_any_direction_it_is_the_same():
    [ahead] = drive(yaw=0.0)
    for yaw in (2.0, -3.1):
        [halt] = drive(yaw=yaw)
        assert halt.way == pytest.approx(ahead.way, abs=0.001)
    [back] = drive(speed=-0.20, braking=-0.8)
    assert back.way == pytest.approx(ahead.way, abs=0.001)


@pytest.mark.parametrize("change, why", [
    (dict(steady=0.4), "zu kurz gleichmäßig"), (dict(turning=0.2), "nicht geradeaus"), (dict(speed=0.05), "zu langsam")])
def test_says_why_a_stop_does_not_count(change, why):
    [said] = drive(**change)
    assert why in said


def test_who_drives_on_before_it_stands_has_not_stopped():
    assert not drive(again=0.1)


def test_the_verdict_names_the_way_and_what_is_left():
    result = braking_result([Halt(0.20, 0.030, 0.09, 1.7), Halt(0.20, 0.034, 0.10, 1.4)], 0.31)
    assert result.good and [text for _, text in result.lines] == [
        "Halteweg 3,4 cm bei 0,20 m/s, die Schutzzonen rechnen mit 6,0 cm.",
        "Taucht bei 0,12 m/s plötzlich etwas auf, bleiben davor noch 4,6 cm, nötig sind 2 cm.",
        "Antrieb: Reaktion 0,09 bis 0,10 s, Bremse 1,40 bis 1,70 m/s², 2 Halte."]


def test_the_worst_stop_counts_and_what_d3_has_measured():
    good, weak = Halt(0.20, 0.030, 0.09, 1.7), Halt(0.20, way_after(0.20, 0.10, 0.30), 0.10, 0.30)
    result = braking_result([good, weak], 0.33)
    assert not result.good and [ok for ok, _ in result.lines] == [False, True, None] and "noch 2,4 cm" in result.lines[1][1]
    assert not braking_result([good, weak], 0.40).lines[1][0]
    assert "stößt er dagegen" in braking_result([Halt(0.20, 0.4, 0.3, 0.05)], 0.33).lines[1][1]


def test_without_d3_it_says_that_the_reaction_of_the_computer_is_assumed():
    halts = [Halt(0.20, way_after(0.20, DRIVE, BRAKING), DRIVE, BRAKING)]
    said = braking_result(halts).lines[1]
    assert said[0] and "noch 3,4 cm" in said[1] and "Stufe D3 fehlt" in said[1]
    assert "Stufe D3 fehlt" not in braking_result(halts, 0.2).lines[1][1]
