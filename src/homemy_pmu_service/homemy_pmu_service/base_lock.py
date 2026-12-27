"""The computer's side of the base lock (contracts/hardware/pmu-arms-hold.md). Pure logic, no I/O.

The drive driver reports that nothing moves the base ("locked"), or asks for the release. While it is locked, the heartbeat
carries BASE_LOCKED, and the PMU may leave the power on when the computer fails: the arms hold. The base may move again only
once the PMU has worked through a heartbeat that was sent without the flag after the request. It echoes their numbers, because
a mere "free" could be an old frame. The numbers begin at random with every start of the service.
"""
from . import protocol as P

FRESH_S = 1.0               # HOLD_STATUS comes every 0.1 s


class BaseLock:
    def __init__(self):
        self.locked, self.seq = False, None         # last request of the driver; without a new one it stays, whatever has crashed
        self.sent = []                              # numbers of the heartbeats without the flag since the request for the release
        self.released = False
        self.hold, self.heard_at = None, float("-inf")

    def ask(self, locked, seq):
        """A report of the driver. True if it is news: then the next heartbeat goes out at once."""
        if (locked, seq) == (self.locked, self.seq):
            return False
        self.locked, self.seq, self.sent, self.released = locked, seq, [], False
        return True

    def sending(self, number):
        """The next heartbeat has this number, and the flag if the base is locked."""
        if self.seq is not None and not self.locked:
            self.sent = (self.sent + [number])[-100:]

    def heard(self, status, now):
        self.hold, self.heard_at = status["hold"], now
        if self.hold == P.HOLD_FREE and status["number"] in self.sent:
            self.released = True

    def covered(self, now):
        """The PMU keeps the power on when the computer fails now, or does so already."""
        return self.hold in (P.HOLD_COVERED, P.HOLD_HOLDING) and now - self.heard_at <= FRESH_S

    def word(self, now):
        """base_lock of /pmu/status; empty: not known, or the release is not confirmed yet."""
        if self.hold is None or now - self.heard_at > FRESH_S:
            return ""
        if self.hold != P.HOLD_FREE:
            return P.HOLD_STATE[self.hold]
        return "free" if self.released else "locked" if self.locked else ""
