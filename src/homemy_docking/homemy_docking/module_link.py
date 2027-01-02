"""The charge module at the battery: a small controller on USB (hardware/charging-station/firmware/ladebaustein). No ROS.

It says five times per second whether the station supplies the robot and how warm the battery is, and takes two wishes: STOP (the station
switches off) and HOLD (no charging). It forgets both when nobody repeats them for 2 s, so a dead computer never holds up the charging.
Lines of text, both ways: ``state supplied=1 stop=0 hold=0 ntc=23.4`` and ``want stop=0 hold=1``.
"""

import os
import select
import threading
import time
import tty
from typing import NamedTuple, Optional

SILENT = 1.0                    # s without a word of the module: it is not heard
EVERY = 0.3                     # s between two wishes


class ModuleState(NamedTuple):
    supplied: bool = False
    stop: bool = False
    hold: bool = False
    celsius: Optional[float] = None


def read_line(line):
    """A ModuleState, or None if this is no state."""
    words = line.split()
    if not words or words[0] != "state":
        return None
    try:
        told = dict(w.split("=", 1) for w in words[1:])
        celsius = told.get("ntc", "none")
        return ModuleState(told["supplied"] == "1", told["stop"] == "1", told["hold"] == "1", None if celsius == "none" else float(celsius))
    except (KeyError, ValueError):
        return None


def wish_line(stop, hold):
    return f"want stop={int(stop)} hold={int(hold)}\n"


class SerialModule:
    """Keeps the connection in a thread of its own and opens it again after every loss."""

    def __init__(self, port, log=print, clock=time.monotonic):
        self.port, self.log, self.clock = port, log, clock
        self.last, self.heard_at, self.wish, self.ends = ModuleState(), -1e9, (False, False), threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def want(self, stop, hold):
        self.wish = (bool(stop), bool(hold))

    @property
    def heard(self):
        return self.clock() - self.heard_at < SILENT

    @property
    def state(self):
        return self.last if self.heard else ModuleState()

    def close(self):
        self.ends.set()
        self.thread.join(timeout=2.0)

    def _run(self):
        trouble = None
        while not self.ends.is_set():
            line = None
            try:
                line = os.open(self.port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
                tty.setraw(line)                                    # a USB port: it has no speed to be set
                self.log(f"charge module on {self.port}")
                trouble = None
                self._talk(line)
            except OSError as error:
                if str(error) != trouble:
                    self.log(f"no charge module on {self.port}: {error}")
                trouble = str(error)
            finally:
                if line is not None:
                    os.close(line)
            self.ends.wait(1.0)

    def _talk(self, line):
        told, sent, rest = None, -1e9, b""
        while not self.ends.is_set():
            if self.clock() - sent > EVERY or self.wish != told:
                sent, told = self.clock(), self.wish
                os.write(line, wish_line(*told).encode())
            if not select.select([line], [], [], 0.02)[0]:
                continue
            heard = os.read(line, 256)
            if not heard:
                raise OSError("unplugged")
            *lines, rest = (rest + heard).split(b"\n")
            rest = rest[-256:]
            for text in lines:
                state = read_line(text.decode("ascii", "replace"))
                if state:
                    self.last, self.heard_at = state, self.clock()


class NoModule:
    """A robot without the charge module: it can never be docked."""
    heard, state = False, ModuleState()

    def want(self, stop, hold):
        pass

    def close(self):
        pass
