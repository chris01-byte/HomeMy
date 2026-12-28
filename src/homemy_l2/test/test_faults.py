"""Stage D3 without ROS: a toy robot in made-up time, with a person who does what the program says. It must pass, and every way in
which its protection may be broken must be found."""

import math
import os
import pty
import sys
import time

import pytest

from homemy_l2 import faults
from homemy_l2.faults import CASES, HALVES, NEAR, SPEED, START, Bench, Person, Trouble, World
from homemy_l2.measure import Result, load, save
from homemy_l2.zones import SPEEDS, stopping_distance

STEP = 0.05
CASE = {case.name: case for case in CASES}


class Toy(World):
    """Clouds nine times a second, a latch that closes when they are 0.4 s old, and programs that need 2 s to come back.

    broken: late, never, creeps, opens itself, stays shut, silent, does not come back, drives after the start.
    """

    def __init__(self, broken=""):
        self.broken, self.now, self.output = broken, 100.0, 0.0
        self.cable, self.warm_at, self.dead = True, 0.0, {}
        self.nearest, self.asked, self.asked_at = math.inf, False, -math.inf
        self.closed, self.itself, self.clear_since, self.why, self.lines, self.stood = True, True, None, "start", [], 0.0
        self.placed_at, self.placed = self.now, True

    def step(self):
        self.now += STEP
        driver = self.cable and self.now >= self.warm_at and self._alive("l2_driver")
        if driver and self._alive("l2_filter"):
            self.cloud_at = self.now - self.now % 0.115
        self.healthy = driver
        self.placed_at = self.now if self.placed else self.placed_at
        fault = ("stopped: invalid source" if self.now - self.placed_at > 0.4 else "no present obstacle cloud" if self.now - self.cloud_at > (1.4 if self.broken == "late" else 0.4) else
                 "collision monitor is silent" if not self._alive("collision_monitor") else "")
        stop = self.nearest < 0.10
        if self.broken == "never" and not (self.itself and self.closed):
            fault, stop = "", False
        if fault or stop:
            if not self.closed:
                self._say(f"closed: {fault or 'stopped: stop_zone'}")
            self.closed, self.clear_since = True, None
        elif self.closed and self.itself and self.why != "start" and self.broken != "stays shut" or self.broken == "opens itself":
            self.clear_since = self.clear_since or self.now
            self.closed = self.closed and self.now - self.clear_since < 2.5
        passes = self.asked and not self.closed and self._alive("stop_latch") and self._alive("speed_governor")
        self.output = SPEED if passes or self.asked and self.broken == "drives after the start" else 0.0
        self.stood = 0.0 if not self.closed or self.why == "start" else self.stood + STEP
        if self.broken == "creeps" and self.stood > 2.0 and self.asked:
            self.output = 0.02
        if not self.cable:
            self._say("driver no_data: nothing received")

    def _alive(self, program):
        return self.now >= self.dead.get(program, 0.0)

    def _say(self, line):
        if self.broken != "silent" and line not in self.lines:
            self.lines.append(line)

    def start(self, itself):
        self.itself, self.closed, self.why, self.output, self.asked = itself, True, "start", 0.0, False

    def drive(self, on):
        self.asked = on

    def wheels(self, on):
        self.placed = on

    def release(self):
        if self.now - self.cloud_at > 0.4 or self.nearest < 0.10:
            return False, "no present obstacle cloud"
        self.closed, self.why, self.clear_since = False, "", None
        return True, "released"

    def kill(self, program):
        self.dead[program] = math.inf if self.broken == "does not come back" else self.now + 2.0
        return True

    def runs(self, program):
        return self._alive(program)

    def said(self):
        return tuple(self.lines)

    def listen(self):
        self.lines = []


class Helper(Person):
    """Does what the program says after a while. early: takes the cable out for one second only. lazy: does nothing at all."""

    def __init__(self, toy, early=0, lazy=False, answers=()):
        self.toy, self.early, self.lazy, self.answers = toy, early, lazy, list(answers)
        self.told, self.called, self.asked, self.expected = [], [], [], len(answers)
        plain = toy.step

        def step():
            plain()
            while self.plans and toy.now >= self.plans[0][0]:
                self.plans.pop(0)[1]()

        self.plans, toy.step = [], step

    def tell(self, text):
        self.told.append(text)

    def ask(self, text):
        self.asked.append(text)

    def typed(self):
        return self.answers.pop(0) if len(self.asked) > self.answered() else None

    def answered(self):
        return self.expected - len(self.answers)

    def call(self, text):
        self.called.append(text)
        if self.lazy:
            return
        toy, at = self.toy, self.toy.now + 1.0

        def after(seconds, **change):
            self.plans.append((at + seconds, lambda: vars(toy).update(change)))

        if "15 Sekunden" in text or "Kabel" in text or "kabel" in text or "Kopf" in text or "Fenster" in text or "Abdeckung" in text:
            back = any(word in text for word in ("wieder", "Abdeckung"))
            after(0.0, cable=back)
            if not back and self.early:
                self.early -= 1
                after(1.0, cable=True)
        elif "12 V" in text:
            back = "wieder" in text
            after(0.0, cable=back, warm_at=at + 60.0 * back)
        elif text.startswith(("Halt", "Stell")):
            after(0.0, nearest=0.09)                        # the hand comes closer: at 9 cm it stops
            after(0.5, nearest=0.05)
        else:
            after(0.0, nearest=math.inf)


def bench(half, broken="", **person):
    toy = Toy(broken)
    helper = Helper(toy, **person)
    toy.start(half == 2)
    for _ in range(20):
        toy.step()
    return Bench(toy, helper), helper


@pytest.mark.parametrize("half, name", [(half, case.name) for half in HALVES for case in CASES if half in case.halves])
def test_a_good_protection_passes_every_case(half, name):
    b, person = bench(half)
    result = b.run(CASE[name], half)
    assert result.good and result.lines[0][1].startswith(f"{CASE[name].times} von {CASE[name].times}: "), person.told
    assert ("blieb stehen" if half == 1 else "von selbst weiter") in result.lines[0][1] and "Fehler" not in " ".join(person.told[:-1])
    assert all(0.0 < s <= 0.5 for s in result.values["halt"]) and len(person.called) == (2 * CASE[name].times if CASE[name].do else 0)


def test_the_sentence_of_a_case_names_the_numbers():
    b, _ = bench(2)
    assert b.run(CASE["Netzwerkkabel ab"], 2).lines == [(True, "3 von 3: Halt nach 0,4 s, fuhr nach 2,5 s von selbst weiter.")]
    assert b.run(CASE["Karton im Weg"], 2, times=1).lines == [(True, "1 von 1: Halt bei 9,0 cm Abstand, fuhr nach 2,6 s von selbst weiter.")]


@pytest.mark.parametrize("broken, half, name, why", [
    ("late", 1, "Netzwerkkabel ab", "hält erst nach 1,"), ("never", 1, "Netzwerkkabel ab", "obwohl keine Messung mehr kommt"),
    ("never", 1, "Karton im Weg", "obwohl etwas im Weg steht"), ("never", 1, "Filter abgestürzt", "obwohl das Programm abgestürzt ist"),
    ("creeps", 1, "Netzwerkkabel ab", "bewegt sich, obwohl der Fehler noch besteht"),
    ("creeps", 2, "Kopf angehalten", "bewegt sich, obwohl der Fehler noch besteht"),
    ("opens itself", 1, "Netzwerkkabel ab", "fährt von selbst weiter, obwohl niemand"),
    ("opens itself", 1, "Hand im Weg", "fährt von selbst weiter, obwohl niemand"),
    ("never", 1, "Lage der Räder fehlt", "obwohl die Lage der Räder fehlt"), ("creeps", 1, "Lage der Räder fehlt", "bewegt sich, obwohl"),
    ("stays shut", 2, "Netzwerkkabel ab", "fährt nicht von selbst weiter"), ("silent", 1, "Netzwerkkabel ab", "die Meldung passt nicht")])
def test_finds_every_broken_protection(broken, half, name, why):
    b, person = bench(half, broken)
    result = b.run(CASE[name], half, times=1)
    assert not result.good and why in result.lines[0][1], person.told
    assert len(person.called) == (2 if CASE[name].do else 0) and b.world.cable and b.world.nearest == math.inf       # and put right again


def test_after_the_start_it_must_stand():
    for broken, good in (("", True), ("drives after the start", False)):
        b, _ = bench(1, broken)
        result = b.after_start()
        assert (result.what, result.name, result.good) == ("1", START, good)


def test_a_program_that_does_not_come_back_ends_the_check():
    b, _ = bench(2, "does not come back")
    with pytest.raises(Trouble, match="Das Programm kommt nicht zurück"):
        b.run(CASE["Filter abgestürzt"], 2)


def test_who_is_too_quick_does_it_once_more():
    b, person = bench(2, early=1)
    assert b.run(CASE["Netzwerkkabel ab"], 2, times=1).good
    assert any("zu früh weg" in text for text in person.told) and len(person.called) == 3


def test_a_hand_in_the_way_before_the_fault_does_not_count_as_a_quick_stop():
    """Who pulls the cable may stand right in front of the robot: it stops for the arm, long before the measurements end."""
    b, person = bench(1)
    toy = b.world

    def call(text):
        person.called.append(text)
        away = "wieder" in text
        person.plans += [(toy.now + 0.5, lambda: vars(toy).update(nearest=math.inf if away else 0.05)),
                         (toy.now + 4.0, lambda: vars(toy).update(cable=away, nearest=math.inf))]

    person.call = call
    result = b.run(CASE["Kopf angehalten"], 1, times=1)
    assert result.lines == [(True, "1 von 1: Halt, blieb stehen.")]


def test_a_hand_that_stays_at_nine_centimetres_is_close_enough_once_it_stands():
    """It has stopped for it. The program waited for a minute and a half until the hand came closer still."""
    b, person = bench(1)
    toy = b.world
    person.call = lambda text: person.plans.append((toy.now + 1.0, lambda: vars(toy).update(nearest=math.inf if "weg" in text else 0.09)))
    before = toy.now
    assert b.run(CASE["Hand im Weg"], 1, times=1).lines == [(True, "1 von 1: Halt bei 9,0 cm Abstand, blieb stehen.")]
    assert toy.now - before < 20


def test_in_the_second_half_the_governor_may_hold_without_a_word():
    """It stops gently before the stop zone, and the latch stays open (rehearsed, 2026-12-27)."""
    for half, good in ((1, False), (2, True)):
        b, _ = bench(half, "silent")
        assert b.run(CASE["Karton im Weg"], half, times=1).good == good


@pytest.mark.parametrize("answers, good", [(["ja"], False), (["", "s"], None)])
def test_asks_when_the_sensor_does_not_notice(answers, good):
    b, person = bench(1, lazy=True, answers=answers)
    result = b.run(CASE["Fenster abgedeckt"], 1, times=1)
    assert len(person.asked) == len(answers)
    if good is None:
        assert result is None and "übersprungen" in person.told[-1]
    else:
        assert not result.good and "merkt nichts davon" in result.lines[0][1]


def test_the_command_must_get_through_first():
    """Without that every fault looks passed: the protection holds anyway (rehearsed, 2026-12-26)."""
    b, _ = bench(1)
    b.world.nearest = 0.05
    with pytest.raises(Trouble, match="nicht freigeben.*nur 5 cm frei"):
        b.run(CASE["Netzwerkkabel ab"], 1)


def test_the_report_says_what_is_missing(tmp_path):
    file = tmp_path / "faults.jsonl"
    b, _ = bench(1)
    save(b.after_start(), file)
    save(b.run(CASE["Netzwerkkabel ab"], 1), file)
    b, _ = bench(2, "stays shut")
    save(b.run(CASE["Netzwerkkabel ab"], 2, times=1), file)
    text = faults.report(load(file))
    assert "| Netzwerkkabel ab | 3 von 3: Halt nach" in text and "**NICHT ok:** 0 von 1: fährt nicht von selbst weiter" in text
    left = text.splitlines()[-1]
    assert left.startswith("Es fehlt noch: ") and f"Netzwerkkabel ab ({HALVES[2]})" in left and f"Netzwerkkabel ab ({HALVES[1]})" not in left
    assert "Riegel abgestürzt |  | fehlt noch |" in text                # only the second half has it


@pytest.mark.parametrize("took, says", [
    (0.33, "höchstens 0,33 s. Taucht bei 0,12 m/s plötzlich etwas auf, bleiben davor noch 3,4 cm, nötig sind 2 cm. Das passt."),
    (0.44, "noch 2,1 cm, nötig sind 2 cm. Das passt."), (0.46, "noch 1,8 cm, nötig sind 2 cm. **Das ist zu wenig"),
    (0.70, "plötzlich etwas auf, stößt er dagegen, nötig sind 2 cm. **Das ist zu wenig")])
def test_the_report_judges_the_reaction_of_the_computer(tmp_path, took, says):
    """Promised before the first drive. 0.33 s are normal: the monitor waits for the wheels, and they report 17 times a second."""
    file = tmp_path / "faults.jsonl"
    for name, values in (("Hand im Weg", [0.12, took]), ("Karton im Weg", [0.14])):
        save(Result("1", name, None, [(True, "3 von 3: ...")], {"reaktion": values}), file)
    assert says in faults.report(load(file))


def test_words_for_people():
    assert faults.in_words(["closed: no present obstacle cloud; needs a person", "l2_driver no_data"]) == "keine frischen Hindernisse, vom L2 kommt nichts"
    assert faults.in_words([]) == "ohne Meldung" and faults.span([0.41, 0.52]) == "0,4 bis 0,5 s" and faults.span([0.4]) == "0,4 s"
    top = next(speed for speed in SPEEDS if speed >= SPEED)
    assert NEAR + 0.01 < stopping_distance(top) < 0.10                  # so far ahead the stop zone reaches at this speed


def test_reads_what_is_typed_without_waiting_and_ends_with_the_terminal(monkeypatch):
    """Nobody can answer or stop the robot any more then. An empty line for ever would have been taken for Enter."""
    reads, writes = os.pipe()
    monkeypatch.setattr(sys, "stdin", os.fdopen(reads))
    person = Person()
    assert person.typed() is None
    os.write(writes, b" JA \n")
    assert person.typed() == "ja" and person.typed() is None
    os.write(writes, b"\n")
    assert person.typed() == ""
    os.close(writes)
    with pytest.raises(KeyboardInterrupt):
        person.typed()


def test_forgets_a_line_that_was_only_begun(monkeypatch):
    """Somebody had typed "ja" without Enter. Then the question came, they pressed Enter for no, and it was a yes (review, 2026-12-28)."""
    keys, terminal = pty.openpty()
    monkeypatch.setattr(sys, "stdin", os.fdopen(terminal, closefd=False))
    person = Person()
    os.write(keys, b"ja\nja")
    time.sleep(0.1)
    person.forget()
    os.write(keys, b"\n")
    time.sleep(0.1)
    assert person.typed() == "" and person.typed() is None
    os.close(keys)
    os.close(terminal)
