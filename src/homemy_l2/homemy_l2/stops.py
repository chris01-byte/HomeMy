"""Stufe D4: misst, wie der Roboter anhält. Hier steht ohne ROS, was ein Halt ist und ob er zu den Schutzzonen passt.

Teil 1, die Bremse: Ein Mensch fährt mit dem Controller geradeaus und lässt los. Das Programm hört nur zu, es fährt nicht selbst.
"""

import math
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .measure import Result
from .zones import BRAKING, DRIVE

LOCAL = Path.home() / ".config" / "homemy" / "l2_fahrt.jsonl"

STOPS = 5
STEADY = 0.7                    # s gleichmäßige Fahrt vor dem Halt, sonst ist unklar, wie schnell er war
SLOWEST = 0.08                  # m/s; langsamer ist der Weg zu kurz zum Messen
STRAIGHT = 0.05                 # rad/s, die er dabei höchstens dreht
RESTS = 0.5                     # s, die er danach steht, dann zählt der Halt
KEEPS = 5.0                     # s, die davon gebraucht werden
INEXACT = 0.002                 # m, so genau ist der gemessene Weg
MISSIONS = 0.12                 # m/s, so schnell fahren Aufträge höchstens (homemy_motion_gate)

# Höchsttempo (m/s), wenn der Antrieb mindestens so bremst (m/s²) und höchstens so spät reagiert (s): aus den virtuellen Testfahrten
# (tools/lidar_study/results/testfahrten.md)
ALLOWED = ((0.50, 0.50, 0.25), (0.30, 0.35, 0.10), (0.15, 0.25, 0.10), (0.05, 0.15, 0.25))


def way_after(speed, reaction, braking):
    """m vom Nullbefehl bis zum Stillstand."""
    return speed * reaction + speed ** 2 / (2 * braking)


@dataclass(frozen=True)
class Halt:
    speed: float                # m/s vor dem Nullbefehl
    way: float                  # m danach
    reaction: float             # s, bis er langsamer wird
    braking: float              # m/s²

    @property
    def planned(self):
        """m, mit denen die Schutzzonen bei diesem Tempo rechnen."""
        return way_after(self.speed, DRIVE, BRAKING)

    @property
    def fits(self):
        return self.way <= self.planned + INEXACT

    @property
    def fastest(self):
        """m/s, die nach den Testfahrten erlaubt sind; 0.0, wenn keine Zeile passt."""
        return next((speed for speed, braking, reaction in ALLOWED
                     if way_after(speed, self.reaction, self.braking) <= way_after(speed, reaction, braking) + INEXACT), 0.0)


def measure(times, places, zero_at):
    """Ein Halt aus dem Weg der Räder. times: s, places: m entlang der Fahrt, zero_at: Ankunft des Nullbefehls."""
    times, places = np.asarray(times), np.asarray(places)
    here, before = np.interp([zero_at, zero_at - STEADY / 2], times, places)
    speed, way = abs(here - before) / (STEADY / 2), abs(places[-1] - here)
    if speed < SLOWEST:
        return None
    after = times >= zero_at
    t, x = times[after] - zero_at, np.abs(places[after] - here)
    # Erst fährt er gleich schnell weiter, dann bremst er gleichmäßig: Welche Reaktion passt bei diesem Weg am besten zu allen Punkten?
    best = None
    for reaction in np.arange(0.0, way / speed, 0.002):
        braking = speed ** 2 / (2 * (way - speed * reaction))
        slowing = np.clip(t - reaction, 0.0, speed / braking)
        error = float(np.sum((np.minimum(t, reaction + speed / braking) * speed - braking * slowing ** 2 / 2 - x) ** 2))
        if best is None or error < best[0]:
            best = error, reaction, braking
    return Halt(speed, way, float(best[1]), float(best[2])) if best else Halt(speed, way, 0.0, math.inf)


class Listener:
    """Hört Fahrbefehl und Räder und meldet jeden Halt."""

    def __init__(self):
        self.commands = deque()                 # (Zeit, m/s, rad/s)
        self.wheels = deque()                   # (Zeit, m entlang der Fahrt)
        self.at = None                          # (x, y, Richtung) der Räder zuletzt
        self.zero_at = None                     # seit wann ein Halt läuft
        self.why = ""                           # warum der laufende Halt nicht zählt

    def on_wheels(self, t, x, y, yaw):
        if self.at is not None:
            (x0, y0, yaw0), there = self.at, self.wheels[-1][1]
            middle = yaw0 + math.remainder(yaw - yaw0, 2 * math.pi) / 2
            self.wheels.append((t, there + (x - x0) * math.cos(middle) + (y - y0) * math.sin(middle)))
        else:
            self.wheels.append((t, 0.0))
        self.at = x, y, yaw
        while self.wheels[0][0] < t - KEEPS:
            self.wheels.popleft()

    def on_command(self, t, linear, turning):
        """Steht er nach einem Nullbefehl, gibt das einen Halt zurück, oder den Grund, warum er nicht zählt. Sonst None."""
        zero = abs(linear) < 1e-3 and abs(turning) < 1e-3
        if zero and self.zero_at is None and self.commands and abs(self.commands[-1][1]) >= 1e-3:
            self.zero_at, self.why = t, self._why_not(t)
        elif not zero and self.zero_at is not None:
            self.zero_at = None                 # wieder losgefahren, bevor er stand
        self.commands.append((t, linear, turning))
        while self.commands[0][0] < t - KEEPS:
            self.commands.popleft()
        if self.zero_at is None or not self._rests(t):
            return None
        zero_at, self.zero_at = self.zero_at, None
        return self.why or measure(*zip(*self.wheels), zero_at) or "zu langsam"

    def _why_not(self, t):
        """Warum dieser Halt nichts taugt; leer: Er zählt."""
        before = [(v, w) for at, v, w in self.commands if at > t - STEADY]
        first = next((at for at, v, _ in self.commands if abs(v) >= 1e-3), t)
        speeds = [v for v, _ in before]
        if t - first < STEADY or min(map(abs, speeds)) < 0.9 * max(map(abs, speeds)):
            return "zu kurz gleichmäßig gefahren"
        return "nicht geradeaus" if max(abs(w) for _, w in before) > STRAIGHT else ""

    def _rests(self, t):
        late = [place for at, place in self.wheels if at > t - RESTS]
        return t - self.zero_at > RESTS and len(late) > 3 and max(late) - min(late) < 5e-4


def cm(metres):
    return f"{100 * metres:.1f}".replace(".", ",")


def number(value):
    return f"{value:.2f}".replace(".", ",")


def braking_result(halts):
    """Das Urteil über mehrere Halte."""
    worst = max(halts, key=lambda halt: halt.way / halt.planned)
    fastest = min(halt.fastest for halt in halts)
    lines = [(all(halt.fits for halt in halts),
              f"Halteweg {cm(worst.way)} cm bei {number(worst.speed)} m/s, die Schutzzonen rechnen mit {cm(worst.planned)} cm."),
             (fastest >= MISSIONS, f"Damit sind bis zu {number(fastest)} m/s erlaubt, Aufträge fahren höchstens {number(MISSIONS)} m/s."
              if fastest else "So bremst er für keine Fahrt gut genug."),
             (None, f"Reaktion {number(min(h.reaction for h in halts))} bis {number(max(h.reaction for h in halts))} s, Bremse "
                    f"{number(min(h.braking for h in halts))} bis {number(max(h.braking for h in halts))} m/s², {len(halts)} Halte.")]
    return Result("bremse", "", None, lines, {"halte": [[round(v, 4) for v in (h.speed, h.way, h.reaction, h.braking)] for h in halts]})
