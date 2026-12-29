"""The direction pad in the HomeMy app. Pure logic; no ROS.

The app says again and again what lies under the finger, never how fast the
robot shall go. The robot keeps to that only while it hears the phone
(contracts/hardware/manual-drive.md):

- A press counts for ``timeout_s`` from the moment it was sent. A wireless
  network has gaps, a phone rings, somebody opens another app. And after a
  gap everything arrives at once that was pressed long ago.
- After a short gap the robot goes on with what is still pressed. After
  ``forget_s`` the finger has to be lifted first: nothing starts to move by
  itself when the network comes back.
- A press the robot has not heard from its beginning never counts. So of two
  phones the first one has the pad until it lets go.

What it tells the motion gate: a command while somebody presses, "standing"
while a phone is there and nobody does, and in a short gap only that the phone
is not heard. The gate then stops and knows that nobody has let go, which
matters after an emergency stop.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

MAXIMUM_BYTES = 512
MAXIMUM_PHONES = 8
SESSION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$")
FIELDS = {"session", "at", "drive", "turn"}
RELEASED = (0, 0)
STANDING = (0.0, 0.0)
SAYS_FOR_S = 1.0        # so long after the last word of a phone it still says "standing"
DRIFT = 0.0002          # so far two clocks part at the most, seconds per second


@dataclass(frozen=True)
class Press:
    session: str            # one connection of one app
    at: float               # s, when it was sent, by the clock of the phone
    drive: int              # 1 ahead, -1 back
    turn: int               # 1 left, -1 right


def parse_press(text: str) -> Press:
    """Strictly; ValueError says what is wrong. There is no field for a speed: the robot alone decides that."""

    if not isinstance(text, str) or len(text.encode("utf-8", errors="replace")) > MAXIMUM_BYTES:
        raise ValueError("not a short text")
    try:
        said = json.loads(text)
    except (ValueError, RecursionError):
        raise ValueError("no valid JSON") from None
    if not isinstance(said, dict) or set(said) != FIELDS:
        raise ValueError("missing or unknown fields")
    session, at, drive, turn = said["session"], said["at"], said["drive"], said["turn"]
    if not isinstance(session, str) or SESSION_PATTERN.fullmatch(session) is None:
        raise ValueError("invalid session")
    if isinstance(at, bool) or not isinstance(at, (int, float)) or not 0 <= at < 1e9:
        raise ValueError("invalid time")
    for direction in (drive, turn):
        if isinstance(direction, bool) or not isinstance(direction, int) or direction not in (-1, 0, 1):
            raise ValueError("invalid direction")
    return Press(session, float(at), drive, turn)


@dataclass
class Phone:
    last_at: float = -math.inf          # by its own clock
    heard_at: float = -math.inf
    quickest: float = math.inf          # what the way took at its best, and how far the two clocks are apart
    may_press: bool = False             # it has let go, and nothing has gone wrong since


class AppPad:
    """Times are seconds of a clock of the robot that nobody sets."""

    def __init__(self, linear_mps: float, angular_rps: float, timeout_s: float, forget_s: float) -> None:
        for name, value in (("linear_mps", linear_mps), ("angular_rps", angular_rps), ("timeout_s", timeout_s), ("forget_s", forget_s)):
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be positive and finite")
        if forget_s < timeout_s:
            raise ValueError("forget_s must not be shorter than timeout_s")
        self.linear_mps, self.angular_rps = linear_mps, angular_rps
        self.timeout_s, self.forget_s = timeout_s, forget_s
        self.phones: Dict[str, Phone] = {}
        self.holder: Optional[str] = None
        self.pressed = RELEASED
        self.sent_at = -math.inf                    # when the holder said so last, by the clock of the robot
        self.says_until = -math.inf

    def heard(self, press: Press, now: float) -> None:
        self._forget(now)
        phone = self.phones.get(press.session)
        if phone is None:
            if len(self.phones) >= MAXIMUM_PHONES:
                del self.phones[min((name for name in self.phones if name != self.holder), key=lambda name: self.phones[name].heard_at)]
            phone = self.phones[press.session] = Phone()
        if press.at <= phone.last_at:
            return
        took = now - press.at
        phone.quickest = min(took, phone.quickest + DRIFT * (now - phone.heard_at))
        phone.last_at, phone.heard_at, self.says_until = press.at, now, now + SAYS_FOR_S
        wanted = (press.drive, press.turn)
        if wanted == RELEASED:
            phone.may_press = True
            if self.holder == press.session:
                self.holder = None
        elif self.holder not in (None, press.session):
            phone.may_press = False
        elif phone.may_press:
            self.holder, self.pressed, self.sent_at = press.session, wanted, press.at + phone.quickest

    def _forget(self, now: float) -> None:
        if self.holder is not None and now - self.sent_at > self.forget_s:
            self.phones[self.holder].may_press = False
            self.holder, self.says_until = None, now + SAYS_FOR_S

    def in_a_gap(self, now: float) -> bool:
        """Somebody has not let go, and is not heard at the moment."""

        self._forget(now)
        return self.holder is not None and now - self.sent_at > self.timeout_s

    def command(self, now: float) -> Optional[Tuple[float, float]]:
        """What the motion gate is told, metres and radians per second. None: no phone is heard."""

        if self.in_a_gap(now):
            return None
        if self.holder is None:
            return STANDING if now <= self.says_until else None
        drive, turn = self.pressed
        return drive * self.linear_mps, turn * self.angular_rps
