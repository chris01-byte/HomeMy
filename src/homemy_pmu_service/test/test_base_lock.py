"""The computer's side of the base lock (contracts/hardware/pmu-arms-hold.md) against lost and late frames, without the simulated PMU."""
import random
import time

import pytest

from homemy_pmu_service import protocol as P
from homemy_pmu_service.base_lock import FRESH_S, BaseLock
from homemy_pmu_service.bridge import PmuBridge

READY, SELF_TEST = P.LIFECYCLE.index("READY"), P.LIFECYCLE.index("SELF_TEST")


def test_free_needs_the_echo_of_a_heartbeat_sent_after_the_request():
    b, hold = BaseLock(), lambda state, number: {"hold": state, "number": number}  # noqa: E731
    assert b.word(0.0) == "" and not b.locked
    b.heard(hold(P.HOLD_FREE, 7), 0.0)
    assert b.word(0.0) == ""                                       # nobody has asked for anything
    assert b.ask(True, 1) and not b.ask(True, 1) and b.word(0.0) == "locked"
    b.sending(8)
    b.heard(hold(P.HOLD_FREE, 8), 0.05)                            # the PMU knows, but does not cover it (yet)
    assert b.word(0.05) == "locked"
    b.heard(hold(P.HOLD_COVERED, 8), 0.1)
    assert b.word(0.1) == "covered" and b.covered(0.1)
    assert b.ask(False, 2) and not b.locked
    b.heard(hold(P.HOLD_FREE, 7), 0.2)                             # an old frame that was still on its way
    assert b.word(0.2) == ""
    b.sending(9)
    b.heard(hold(P.HOLD_COVERED, 8), 0.3)
    assert b.word(0.3) == "covered"
    b.heard(hold(P.HOLD_FREE, 9), 0.4)
    assert b.word(0.4) == "free" and not b.covered(0.4)
    assert b.word(0.4 + FRESH_S + 0.01) == ""                      # the PMU has fallen silent
    b.heard(hold(P.HOLD_FREE, 10), 2.0)
    assert b.word(2.0) == "free"                                   # one confirmation is enough for this request
    assert b.ask(False, 3) and b.word(2.0) == ""                   # a new request needs a new one
    b.heard(hold(P.HOLD_HOLDING, 10), 2.1)
    assert b.word(2.1) == "holding" and b.covered(2.1)


def test_the_status_frame():
    s = P.decode_hold_status(bytes([2, 17, 0x34, 0x12, 88, 2, 0, 0]))
    assert s == {"hold": P.HOLD_HOLDING, "flags": 17, "number": 0x1234, "left_s": 600}
    assert P.decode_hold_status(bytes([0, 1, 0, 0, 255, 255, 0, 0]))["left_s"] is None
    assert P.encode_heartbeat(258, READY, 16, 0x1234) == bytes([2, READY, 16, 0, 0x34, 0x12, 0, 0])


class NoBus:
    sim_control_target = None

    def send(self, can_id, data):
        pass


class Pmu:
    """The rules of the contract for the PMU, enabled all the time."""
    def __init__(self):
        self.row, self.covered, self.number = 0, False, random.randrange(1 << 16)

    def hears(self, frame):
        state, flags, self.number = frame[1], frame[2], frame[4] | frame[5] << 8
        if state != READY:
            self.row = 0
            return
        self.row = min(3, self.row + 1) if flags & P.HB_FLAGS["BASE_LOCKED"] else 0
        self.covered = self.row == 3 or (self.covered and self.row > 0)

    def says(self):
        return {"hold": P.HOLD_COVERED if self.covered else P.HOLD_FREE, "number": self.number, "flags": 0, "left_s": None}


LATE = 20                   # so many frames may wait on the way: 2 s


@pytest.mark.parametrize("seed", range(6))
def test_nothing_moves_while_the_pmu_takes_the_base_for_locked(seed, monkeypatch):
    """The real service with its real numbers, a driver that keeps to the contract, frames that get lost and come late, and
    crashes of the service: the driver never moves while the PMU would leave the power on."""
    random.seed(seed)
    tables = P.load_tables()
    monkeypatch.setattr(P, "load_tables", lambda: tables)          # every start of the service would read them again
    service, pmu, up, down = PmuBridge(NoBus(), linux_source="api"), Pmu(), [], []
    driver, seq, moves, covers = "locked", 100, 0, 0
    for _ in range(200000):
        what = random.random()
        if what < 0.30 and len(up) < LATE:
            service.api_lifecycle("READY")
            up.append(service._next_heartbeat())
        elif what < 0.55 and up:
            pmu.hears(up.pop(0))
        elif what < 0.75 and len(down) < LATE:
            down.append(pmu.says())
        elif what < 0.90 and down:
            with service.lock:
                service._hold_status(down.pop(0))
        elif what < 0.93 and up + down:
            (up or down).pop(0)
        elif what < 0.97:
            service.api_base_lock(driver == "locked", seq)         # it repeats its report all the time
        elif what < 0.98 and driver != "moves":
            driver, seq = ("asks", seq + 1) if driver == "locked" else (driver, seq)
        elif what < 0.985 and driver == "moves":
            driver, seq = "locked", seq + 1
        elif what < 0.9855:
            service = PmuBridge(NoBus(), linux_source="api")       # crashed and started again; the frames on their way stay
        if driver == "asks" and (service.base.word(time.monotonic()), service.base.seq) == ("free", seq):
            driver, moves = "moves", moves + 1
        covers += pmu.covered
        assert not (driver == "moves" and pmu.covered)
    assert moves > 250 and covers > 20000                            # it did move, and it was covered
