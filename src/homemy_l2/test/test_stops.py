"""Stage D4, first part: the way of a made-up drive after its zero command, and what follows from it."""

import math

import numpy as np
import pytest

from homemy_l2.faults import Person
from homemy_l2.stops import APPROACHES, Approach, Course, Halt, Listener, Track, braking_result, report, way_after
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


# ---- part 2: towards obstacles ---------------------------------------------------------------------------------------

class Toy(Track):
    """A robot in front of an obstacle. holds: so far before it the protection stops, None: never. off: what the L2 measures too much."""

    def __init__(self, holds=(0.055, 0.17), off=0.0, starts=True):
        self.now, self.gap, self.obstacle_at, self.off, self.holds, self.starts = 0.0, 3.0, None, off, holds, starts
        self.pad, self.speed, self.shut, self.was, self.next_cloud, self.how = 0, 0.0, False, 0, 0.0, None
        self.person = None

    @property
    def pressed(self):
        return self.pad > 0

    def path(self, speed, gently, straight):
        self.how = speed, gently

    def said(self):
        return ("closed: stopped: stop_zone; needs a person",)

    def step(self):
        self.now = round(self.now + 0.02, 6)
        self.person.acts()
        speed, gently = self.how
        if self.pad > 0 and self.was <= 0:
            self.shut = False                                   # every new press opens the latch
        self.was = self.pad
        if self.pad > 0 and self.holds and self.gap <= self.holds[gently and speed > 0.05]:
            self.shut = True
        self.output = speed if self.pad > 0 and self.starts and not self.shut else 0.0
        wanted = self.output if self.pad >= 0 else -0.12
        self.speed += max(-0.016, min(0.016, wanted - self.speed))
        self.gap -= self.speed * 0.02
        if self.now >= self.next_cloud:
            self.next_cloud, self.cloud_at, self.nearest = self.now + 0.1, self.now, self.gap + self.off


class Driver(Person):
    """Does what it is told, 0.3 s later. careful: lets go so far before the obstacle, whatever happens. lets_go: at these presses at once."""

    def __init__(self, toy, answers=(), careful=0.012, lets_go=(), hears=0.3):
        self.toy, self.answers, self.careful, self.lets_go, self.hears = toy, list(answers), careful, set(lets_go), hears
        self.told, self.asked, self.presses, self.next, self.answer = [], [], 0, None, None
        toy.person = self

    def tell(self, text):
        self.told.append(text)
        if " von " in text:
            self.toy.pad = 0

    def call(self, text):
        self.told.append(text)
        self.next = self.toy.now + self.hears, text

    def ask(self, text):
        self.asked.append(text)
        self.toy.pad = 0
        self.answer = self.answers.pop(0) if self.answers else ""

    def typed(self):
        answer, self.answer = self.answer, None
        return answer

    def acts(self):
        toy = self.toy
        if toy.pad > 0 and (toy.gap < self.careful or self.presses in self.lets_go and toy.speed > 0.02):
            toy.pad = 0
        if self.next and toy.now >= self.next[0]:
            text, self.next = self.next[1], None
            if text.startswith("Hindernis"):
                toy.gap = 0.60
            elif "rückwärts" in text:
                toy.pad = -1
            elif text.startswith(("Weit genug", "Bis zum Hindernis", "Loslassen.")):
                toy.pad = 0
            elif text.startswith("Steuerkreuz nach vorn"):
                toy.pad, self.presses = 1, self.presses + 1


def lead(approach, toy=None, **person):
    toy = toy or Toy()
    driver = Driver(toy, **person)
    return Course(toy, driver).run(approach), driver, toy


@pytest.mark.parametrize("speed, gently, rest", [(0.05, False, 0.053), (0.12, False, 0.045), (0.12, True, 0.16)])
def test_leads_five_times_to_the_obstacle_and_back(speed, gently, rest):
    result, driver, toy = lead(Approach("Karton", speed, gently))
    assert result.good and result.name.startswith(f"Karton, {speed:.2f} m/s".replace(".", ",")) and driver.presses == 5
    assert result.values["abstand"] == pytest.approx([rest] * 5, abs=0.008) and result.values["zollstock"] is None
    assert toy.how == (speed, gently) and len(driver.asked) == 1 and "davor" in result.lines[0][1]
    assert sum("rückwärts" in text for text in driver.told) == 4            # not after the last one


def test_the_ruler_counts_and_shows_how_far_the_l2_was_off():
    toy = Toy(off=0.02)                                                     # it sees the obstacle 2 cm too far away
    result, driver, _ = lead(Approach("Stuhl", 0.05), toy, answers=["sechs", "2,9 cm"])
    assert any("nur eine Zahl" in text for text in driver.told)
    assert result.values["abstand"] == pytest.approx([0.029] * 5, abs=0.005) and result.values["l2"][0] == pytest.approx(0.073, abs=0.006)
    assert result.good and "nachgemessen" in result.lines[0][1]
    result, *_ = lead(Approach("Stuhl", 0.05), Toy(off=0.02), answers=["1,5"])
    assert not result.good and "nötig sind 2 cm" in result.lines[0][1]


def test_a_protection_that_does_not_stop_has_failed():
    result, driver, toy = lead(Approach("Regalbrett", 0.12), Toy(holds=None), answers=["ja"])
    assert not result.good and "nicht angehalten" in result.lines[0][1] and driver.presses == 1 and toy.pad == 0


def test_letting_go_too_early_does_not_count():
    result, driver, _ = lead(Approach("Karton", 0.12), lets_go={1, 3})
    assert result.good and driver.presses == 7 and len(result.values["abstand"]) == 5
    assert sum("zu früh losgelassen" in text for text in driver.told) == 2


def test_a_robot_that_does_not_start_is_tried_again_once_the_pad_is_let_go():
    toy = Toy(starts=False)
    toy.said = lambda: setattr(toy, "starts", True) or ("closed: collision monitor is silent; needs a person",)
    result, driver, _ = lead(Approach("Karton", 0.05, times=1), toy)
    assert result.good and driver.presses == 2 and "        zählt nicht: er fährt nicht los (der Kollisionswächter schweigt)" in driver.told
    assert "Loslassen." in driver.told


def test_a_stop_far_before_the_obstacle_has_another_reason():
    """A busy computer: the clouds came late, and the monitor stopped 51 cm before the carton (rehearsal, 2026-12-27)."""
    toy = Toy(holds=(0.35, 0.35))
    driver = Driver(toy)
    toy.gap = 0.6
    said = Course(toy, driver)._one(Approach("Karton", 0.12))
    assert said.startswith("er steht schon 3") and "etwas steht zu nah" in said


def test_an_l2_that_falls_silent_at_the_stop_does_not_count():
    toy = Toy()
    driver = Driver(toy)
    toy.gap = 0.6
    step = toy.step
    toy.step = lambda: (step(), setattr(toy, "next_cloud", 1e9) if toy.shut else None)
    said = Course(toy, driver)._one(Approach("Karton", 0.12))
    assert said.startswith("der L2 misst nichts mehr (")


def test_says_why_it_does_not_start():
    toy = Toy(starts=False)
    driver = Driver(toy)
    course = Course(toy, driver)
    toy.gap = 0.6
    said = course._one(Approach("Karton", 0.05))
    assert said == "er fährt nicht los (etwas steht zu nah)", said


def test_one_word_skips_an_obstacle():
    toy = Toy()
    driver = Driver(toy, hears=1e9)                                         # somebody who does nothing but type
    driver.answer = "s"
    assert Course(toy, driver).run(Approach("Karton", 0.05)) is None


def test_the_report_names_what_is_left():
    text = report([])
    assert "noch nicht gemessen" in text and "Es fehlen noch 15 von 15 Reihen." in text and text.count("fehlt noch") == 15
    done = [dict(was="hindernis", name=approach.name, ok=approach.speed < 0.1, text=["steht 3,1 cm davor"], werte={}) for approach in APPROACHES]
    text = report([dict(was="bremse", name="", ok=True, text=["Halteweg 1,8 cm."], werte={}), *done])
    assert "Bremse: Halteweg 1,8 cm." in text and "Es fehlen noch 10 von 15 Reihen." in text and text.count("NICHT ok") == 10
