"""The lock of the wheels (contracts/hardware/pmu-arms-hold.md): each rule on its own, then in a made-up world in which messages come
late or never, and every program and the whole computer die at any time."""

import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from homemy_drivebase.base_lock import ANSWER_S, OFF_WAITS_S, RESTS_S, BaseLock  # noqa: E402


def locked_lock(seq=10):
    lock = BaseLock(True, seq)
    assert not lock.step(0.0, wanted=False, stands=True) and lock.state == 'locked'
    return lock


def says(lock, now):
    word = lock.word(now)
    return word and tuple(json.loads(word).values())


def test_switched_off_it_first_withdraws_what_an_earlier_run_said_and_then_changes_nothing():
    lock = BaseLock(False, 10)
    assert not lock.step(5.0, True, True) and says(lock, 5.0) == (False, 10)
    assert not lock.step(4.9 + OFF_WAITS_S, True, True)
    assert lock.step(5.0 + OFF_WAITS_S, True, True) and lock.step(99.0, True, False) and lock.state == 'off'


def test_after_its_start_it_says_nothing_until_both_motors_stand_and_then_locks_by_itself():
    lock = BaseLock(True, 10)
    assert not lock.step(0.0, False, False) and says(lock, 0.0) is None
    assert not lock.step(0.5, False, True) and says(lock, 0.5) == (True, 11)


def test_a_command_waits_for_the_answer_to_this_very_request():
    lock = locked_lock()
    assert not lock.step(1.0, True, True) and says(lock, 1.0) == (False, 12)
    for word in (('free', '11', 'ENABLED'), ('covered', '12', 'ENABLED'), ('free', '12', 'LOCKED'), ('free', '12', 'HOLDING'), ('', '', 'ENABLED')):
        lock.heard(1.1, *word)
        assert not lock.step(1.1, True, True), word
    lock.heard(1.2, 'free', '12', 'ENABLED')
    assert not lock.step(1.2 + ANSWER_S + 0.1, True, True)                  # too old by now
    lock.heard(2.5, 'free', '12', 'ENABLED')
    assert lock.step(2.5, True, True) and lock.step(9.9, True, False)       # from now on it may move


def test_it_locks_again_only_after_a_real_rest():
    lock = locked_lock()
    lock.step(1.0, True, True)
    lock.heard(1.1, 'free', '12', 'ENABLED')
    assert lock.step(1.1, True, True)
    for now, wanted, stands in ((2.0, False, False), (2.1, False, True), (4.0, True, True), (4.1, False, True), (4.1 + RESTS_S - 0.1, False, True)):
        assert lock.step(now, wanted, stands), now
    assert not lock.step(4.1 + RESTS_S, False, True) and says(lock, 7.2) == (True, 13)


def test_it_says_when_the_release_does_not_come_and_still_takes_a_late_one():
    lock = locked_lock()
    lock.step(1.0, True, True)
    assert not lock.overdue(1.0 + ANSWER_S) and lock.overdue(1.1 + ANSWER_S)
    lock.heard(3.0, 'free', '12', 'ENABLED')
    assert lock.step(3.0, False, True) and not lock.overdue(3.0)            # the gate has closed meanwhile; now it opens again


def test_it_repeats_itself_ten_times_a_second_but_says_a_change_at_once():
    lock = locked_lock()
    assert [says(lock, now) for now in (0.0, 0.05, 0.11)] == [(True, 11), None, (True, 11)]
    lock.step(0.12, True, True)
    assert says(lock, 0.12) == (False, 12)


def test_every_start_has_its_own_numbers():
    assert len({BaseLock(True).seq for _ in range(100)}) == 100 and max(BaseLock(True).seq for _ in range(100)) < 2 ** 53


# ---- the made-up world ----------------------------------------------------------------------------------------------------

class World:
    """Wheel, driver, PMU service and PMU as the contract has them, in steps of 20 ms. A message is lost or comes up to 0.3 s late,
    but never overtakes the one before. A wheel that is told to stop sometimes rolls on for 5 s, because the stop did not get through."""

    def __init__(self, seed, lock=BaseLock, bad=True):
        self.dice, self.kind, self.bad, self.now = random.Random(seed), lock, bad, 0.0
        self.lock, self.back_at, self.wanted, self.since = lock(True), 0.0, False, 0.0
        self.turns, self.stops_at, self.stood_at = False, None, 0.0
        self.service, self.service_back, self.beat_at, self.status_at = None, 0.0, 0.0, 0.0
        self.motion, self.covered, self.count, self.heard_at, self.echo, self.told = 'LOCKED', False, 0, 0.0, 0, None
        self.ways = {name: [] for name in ('request', 'beat', 'hold', 'status')}
        self.counter, self.waited = 0, []

    def send(self, way, message):
        if not self.bad or self.dice.random() > 0.05:
            last = self.ways[way][-1][0] if self.ways[way] else 0.0
            late = self.dice.choice((0.0, 0.0, 0.0, 0.02, 0.1, 0.3) if self.bad else (0.0, 0.02))
            self.ways[way].append((max(last, self.now + late), message))

    def arrived(self, way):
        while self.ways[way] and self.ways[way][0][0] <= self.now:
            yield self.ways[way].pop(0)[1]

    def happens(self, once_in_s, bad=True):
        return self.dice.random() < 0.02 / once_in_s and (self.bad or not bad)

    def stop(self):
        if self.turns and self.stops_at is None:
            self.stops_at = self.now + self.dice.choice((0.0, 0.1, 5.0) if self.bad else (0.1,))

    def step(self):
        self.now += 0.02
        if self.turns and self.stops_at is not None and self.now >= self.stops_at:
            self.turns, self.stops_at, self.stood_at = False, None, self.now
        self._driver()
        self._service()
        self._pmu()
        if self.happens(40):                                                # the whole computer dies, and comes back later
            self.lock = self.service = None                                 # a wheel that turns goes on turning
            self.ways['request'], self.ways['status'], self.ways['hold'] = [], [], []
            self.back_at = self.service_back = self.now + self.dice.choice((1.0, 5.0))
        assert not (self.turns and (self.covered or self.motion == 'HOLDING')), f'{self.now:.2f} s: a wheel turns, and the PMU keeps its power on'

    def _driver(self):
        if self.lock is None:
            if self.now >= self.back_at:
                self.lock, self.wanted, self.since = self.kind(True), False, self.now
            return
        if self.happens(10):                                                # it crashes, and its guard stops the wheels
            self.lock, self.back_at = None, self.now + self.dice.choice((0.1, 1.0))
            return self.stop()
        if self.happens(2, bad=False):
            self.wanted, self.since = not self.wanted, self.now
        for base_lock, seq, motion in self.arrived('status'):
            self.lock.heard(self.now, base_lock, str(seq), motion)
        may = self.lock.step(self.now, self.wanted, not self.turns and self.now - self.stood_at > 0.1)
        if not (may and self.wanted):
            self.stop()
        elif self.motion != 'LOCKED':
            self.waited += [] if self.turns else [self.now - self.since]
            self.turns, self.stops_at = True, None
        if word := self.lock.word(self.now):
            self.send('request', tuple(json.loads(word).values()))

    def _service(self):
        if self.service is None:
            if self.now >= self.service_back:                               # flag, number of the request, first heartbeat after it, ready
                self.counter += 100
                self.service = [False, None, None, False]
            return
        if self.happens(20):
            self.service, self.service_back = None, self.now + 1.0
            return
        flag, seq, first, ready = self.service
        changed = self.happens(1, bad=False) if not ready else self.happens(60)
        self.service[3] = ready ^ changed
        for locked, number in self.arrived('request'):
            if number != self.service[1]:
                self.service[:3], changed = [locked, number, self.counter + 1], True
        flag, seq, first, ready = self.service
        for hold, echo in self.arrived('hold'):
            word = hold if hold != 'free' else 'locked' if flag else 'free' if seq is not None and echo >= first else ''
            if (word, seq) != self.told or self.now >= self.status_at:
                self.told, self.status_at = (word, seq), self.now + 0.2
                self.send('status', (word, '' if seq is None else seq, self.motion))
        if changed or self.now >= self.beat_at:
            self.counter, self.beat_at = self.counter + 1, self.now + 0.1
            self.send('beat', (self.counter, flag, ready))
        if ready and self.motion == 'LOCKED' and self.happens(1, bad=False):
            self.motion, self.covered, self.count, self.heard_at, self.since = 'ENABLED', False, 0, self.now, self.now

    def _pmu(self):
        before = self.motion, self.covered, self.echo
        for self.echo, flag, ready in self.arrived('beat'):
            self.heard_at = self.now
            if self.motion == 'ENABLED' and ready:
                self.count = self.count + 1 if flag else 0
                self.covered = flag and (self.covered or self.count >= 3)
            elif self.motion == 'ENABLED':
                self._fails()
        if self.motion == 'ENABLED' and self.now - self.heard_at > 0.5:
            self._fails()
        if self.motion != 'LOCKED' and self.happens(15):                    # emergency stop, or the arms are down
            self.covered = False
            self._fails()
        if before != (self.motion, self.covered, self.echo):
            self.send('hold', ('holding' if self.motion == 'HOLDING' else 'covered' if self.covered else 'free', self.echo))

    def _fails(self):
        self.motion = 'HOLDING' if self.covered else 'LOCKED'
        self.covered, self.count = False, 0
        self.turns = self.turns and self.motion != 'LOCKED'                 # without power every wheel stands


def ride(seeds, **kind):
    worlds = [World(seed, **kind) for seed in seeds]
    for world in worlds:
        for _ in range(10000):                                              # 200 s each
            world.step()
    return sorted(wait for world in worlds for wait in world.waited)


def test_no_wheel_ever_turns_while_the_pmu_relies_on_the_lock():
    assert len(ride(range(20))) > 300                                       # and it does drive


def test_when_nothing_fails_the_robot_sets_off_after_a_moment():
    waited = ride(range(3), bad=False)
    print(f'RESULT {len(waited)} starts, the slowest after {waited[-1]:.2f} s')
    assert len(waited) > 50 and 0.0 < waited[-1] <= 0.3


class TakesAnyFree(BaseLock):
    def _released(self, now):
        return self.answer[1] == 'free' and self.answer[3] == 'ENABLED' and now - self.answer[0] <= ANSWER_S


class LocksWhileItRolls(BaseLock):
    def step(self, now, wanted, stands):
        return super().step(now, wanted, True)


class DoesNotAskAfterItsStart(BaseLock):
    def __init__(self, on, seq=None):
        super().__init__(on, seq)
        self.state = 'free'


@pytest.mark.parametrize('lock', [TakesAnyFree, LocksWhileItRolls, DoesNotAskAfterItsStart])
def test_the_made_up_world_finds_a_wrong_lock(lock):
    with pytest.raises(AssertionError, match='a wheel turns'):
        ride(range(20), lock=lock)
