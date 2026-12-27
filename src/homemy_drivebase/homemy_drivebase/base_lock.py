"""Locks the wheels while the robot stands, so that raised arms keep their power when the computer fails. Pure Python; no ROS, no Modbus.

An ESS23-RS keeps its last speed without a signal. So the PMU cuts the power of all drives as soon as the computer falls silent, and
raised arms drop. But a motor that has carried out its stop does not start again by itself: while no program can start a wheel, and
the PMU knows it, the power may stay on (contracts/hardware/pmu-arms-hold.md, with the yes of the owner, 2026-12-27).

Only the driver starts a wheel, so no command can overtake this lock. Its promise: after "locked" no wheel starts until the PMU has
confirmed the release. Whatever is missing or old means "may move", and then the power goes at once, as without this lock.
"""

from __future__ import annotations

import json
import math
import random
from typing import Optional

RESTS_S = 3.0           # without a command, then it locks: also while the robot waits for somebody with something in its hands
REPEATS_S = 0.1
ANSWER_S = 1.0          # so old may an answer of the PMU be, and so long may the release take before the driver says that it waits
OFF_WAITS_S = 1.0       # switched off it starts no motor so long: a lock of an earlier run has to be withdrawn first

OFF, SILENT, LOCKED, ASKING, FREE = 'off', 'silent', 'locked', 'asking', 'free'


class BaseLock:
    """``step`` says in every cycle whether a motor may be started now, ``word`` what the PMU has to know.

    ``off``     it only says "not locked", or the PMU would go on relying on a lock of an earlier run;
    ``silent``  after the start of the driver, until both motors have confirmed their stop. The PMU service lets the word of the driver
                before stand, so a driver that crashes at the table does not end the protection of the arms;
    ``locked``  no motor may start;
    ``asking``  a command has come, and the PMU has not confirmed the release yet;
    ``free``    as without this lock.
    """

    def __init__(self, on: bool, seq: Optional[int] = None) -> None:
        self.state = SILENT if on else OFF
        self.seq = random.getrandbits(40) if seq is None else seq       # never a number of an earlier run
        self.rests_since: Optional[float] = None
        self.began: Optional[float] = None
        self.asked_at = self.next_word = -math.inf
        self.answer = (-math.inf, '', None, '')                         # when, base_lock, its number, motion_state

    def heard(self, now: float, base_lock: str, seq: str, motion_state: str) -> None:
        """What /pmu/status says. An empty number means: not known."""

        self.answer = now, base_lock, int(seq) if seq.isdecimal() else None, motion_state

    def step(self, now: float, wanted: bool, stands: bool) -> bool:
        """``wanted``: somebody wants the robot to move. ``stands``: both motors have confirmed their stop and have not turned since."""

        if self.state == OFF:
            self.began = now if self.began is None else self.began
            return now - self.began >= OFF_WAITS_S
        if wanted or not stands:
            self.rests_since = None
        elif self.rests_since is None:
            self.rests_since = now
        if self.state in (SILENT, LOCKED) and wanted:
            self._say(ASKING, now)
        elif self.state == SILENT and stands or self.state in (ASKING, FREE) and self._rests(now):
            self._say(LOCKED, now)
        elif self.state == ASKING and self._released(now):
            self.state = FREE
        return self.state == FREE

    def word(self, now: float) -> Optional[str]:
        """For /homemy/base_lock: at once when it changes, otherwise ten times a second."""

        if self.state == SILENT or now < self.next_word:
            return None
        self.next_word = now + REPEATS_S
        return json.dumps({'locked': self.state == LOCKED, 'seq': self.seq})

    def overdue(self, now: float) -> bool:
        return self.state == ASKING and now - self.asked_at > ANSWER_S

    def _say(self, state: str, now: float) -> None:
        self.state, self.seq, self.rests_since = state, self.seq + 1, None
        self.asked_at = self.next_word = now

    def _rests(self, now: float) -> bool:
        return self.rests_since is not None and now - self.rests_since >= RESTS_S

    def _released(self, now: float) -> bool:
        """An old "free" proves nothing: only the answer to this very request does."""

        at, base_lock, seq, motion_state = self.answer
        return base_lock == 'free' and seq == self.seq and motion_state == 'ENABLED' and now - at <= ANSWER_S
