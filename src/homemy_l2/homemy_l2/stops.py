"""Stufe D4: misst, wie der Roboter anhält. Hier steht ohne ROS, was ein Halt ist und wie er beurteilt wird.

Teil 1, die Bremse: Ein Mensch fährt mit dem Controller geradeaus und lässt los. Das Programm hört nur zu.
Teil 2, Hindernisse: Der Mensch hält das Steuerkreuz gedrückt, und der Schutz muss den Roboter trotzdem anhalten.
In beiden fährt der Mensch. Lässt er los, steht der Roboter.
"""

import math
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .faults import HELD, KEPT, STANDS, Skipped, in_words, span, sudden
from .measure import Result
from .zones import BRAKING, DRIVE, MISSIONS

LOCAL = Path.home() / ".config" / "homemy" / "l2_fahrt.jsonl"

STOPS = 5
STEADY = 0.7                    # s gleichmäßige Fahrt vor dem Halt, sonst ist unklar, wie schnell er war
SLOWEST = 0.08                  # m/s; langsamer ist der Weg zu kurz zum Messen
STRAIGHT = 0.05                 # rad/s, die er dabei höchstens dreht
RESTS = 0.5                     # s, die er danach steht, dann zählt der Halt
KEEPS = 5.0                     # s, die davon gebraucht werden
INEXACT = 0.002                 # m, so genau ist der gemessene Weg
REACTION = 0.33                 # s vom Messen bis zum Nullbefehl, solange Stufe D3 nichts anderes gemessen hat (Simulation)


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
    def at_most(self):
        """m, die er bei der schnellsten Fahrt eines Auftrags höchstens braucht."""
        return way_after(MISSIONS, self.reaction, self.braking)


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


def braking_result(halts, reaction=None):
    """Das Urteil über mehrere Halte. reaction: s, die der Rechner in Stufe D3 höchstens gebraucht hat."""
    worst = max(halts, key=lambda halt: halt.way / halt.planned)
    enough, text = sudden(REACTION if reaction is None else reaction, max(halt.at_most for halt in halts))
    lines = [(all(halt.fits for halt in halts),
              f"Halteweg {cm(worst.way)} cm bei {number(worst.speed)} m/s, die Schutzzonen rechnen mit {cm(worst.planned)} cm."),
             (enough, text + ("" if reaction else " Wie schnell der Rechner reagiert, ist noch angenommen: Stufe D3 fehlt.")),
             (None, f"Antrieb: Reaktion {number(min(h.reaction for h in halts))} bis {number(max(h.reaction for h in halts))} s, Bremse "
                    f"{number(min(h.braking for h in halts))} bis {number(max(h.braking for h in halts))} m/s², {len(halts)} Halte.")]
    return Result("bremse", "", None, lines, {"halte": [[round(v, 4) for v in (h.speed, h.way, h.reaction, h.braking)] for h in halts]})


# ---- Teil 2: auf Hindernisse zu --------------------------------------------------------------------------------------

OBSTACLES = ("Karton", "Tischkante", "Regalbrett", "offene Schublade", "Stuhl")
AWAY = 0.40, 0.80               # m vor dem Sockel, so weit weg beginnt eine Fahrt
SETTLES = 0.5                   # s, die er steht, dann ist es ein Halt
LOOKS = 1.0                     # s, die er danach den Abstand misst
STARTS_WITHIN = 5.0             # s nach dem Druck aufs Steuerkreuz


@dataclass(frozen=True)
class Approach:
    """Mehrmals auf dasselbe Hindernis zu. gently: mit dem Tempobegrenzer davor, wie im Alltag; sonst nur der harte Halt."""
    what: str
    speed: float
    gently: bool = False
    times: int = STOPS

    @property
    def name(self):
        return f"{self.what}, {number(self.speed)} m/s" + (", sanft" if self.gently else "")


APPROACHES = tuple(Approach(what, *how) for what in OBSTACLES for how in ((0.05,), (MISSIONS,), (MISSIONS, True, 1)))


class Track:
    """Was das Programm vom fahrenden Roboter sieht und tun kann. stops_node.py füllt es mit ROS, im Test ist es ein Spielzeug.

    Vorwärts geht nur, solange der Mensch drückt, und nur durch den Schutz. Jeder neue Druck gibt den Riegel frei. Rückwärts und
    Drehen gehen wie sonst von Hand, ohne Schutz.
    """

    now = 0.0                   # s, eine Uhr, die nur vorwärts geht
    pressed = False             # der Mensch drückt das Steuerkreuz nach vorn
    speed = 0.0                 # m/s der Räder
    output = 0.0                # m/s, die der Schutz durchlässt
    nearest = math.inf          # m vom Sockel nach vorn bis zum nächsten Hindernis
    cloud_at = -math.inf        # Ankunft der letzten Punktwolke

    def step(self):
        """Einen Augenblick warten und wieder hinsehen."""

    def path(self, speed, gently, straight):
        """Von jetzt an gilt für das Steuerkreuz nach vorn dieses Tempo und dieser Weg. straight: Drehen ist gesperrt."""

    def listen(self):
        """Von jetzt an neu mitschreiben."""

    def said(self):
        """Was seitdem gemeldet wurde: von der Bewegungsfreigabe, wenn sie zu ist, sonst von Riegel, Treiber und Filter."""
        return ()


class NotStopped(Exception):
    """Der Mensch hat losgelassen, weil der Roboter sonst angestoßen wäre."""


class Course:
    """Führt den Menschen durch die Fahrten und urteilt."""

    def __init__(self, track, person):
        self.track, self.person = track, person

    def _until(self, true, seconds=math.inf):
        end = self.track.now + seconds
        while not true():
            if self.track.now > end:
                return False
            if self.person.typed() == "s":
                raise Skipped
            self.track.step()
        return True

    def _stands(self):
        return abs(self.track.speed) < STANDS

    def _goes_to_the_start(self):
        """Der Mensch stellt den Roboter hin. Auch hier hält ihn vorwärts der Schutz an."""
        track = self.track
        track.path(MISSIONS, True, False)

        def there():
            return AWAY[0] <= track.nearest <= AWAY[1] and self._stands() and not track.pressed
        if track.nearest < AWAY[0]:
            self.person.call("Loslassen, dann rückwärts, bis es piept.")
            self._until(lambda: track.nearest > AWAY[0] + 0.05)
            self.person.call("Weit genug.")
        if not self._until(there, 3.0):
            self.person.call(f"Bis zum Hindernis sollen es {100 * AWAY[0]:.0f} bis {100 * AWAY[1]:.0f} cm sein, gerade davor.")
            self._until(there)

    def _distance(self):
        """m bis zum Hindernis, während er steht: die Mitte aus mehreren Punktwolken. inf: Es kommen keine mehr."""
        found, last, end = [], self.track.cloud_at, self.track.now + LOOKS
        while self.track.now < end + (0.0 if found else 2.0):
            if self.track.cloud_at != last:
                last = self.track.cloud_at
                found.append(self.track.nearest)
            self.track.step()
        return float(np.median(found)) if found else math.inf

    def _one(self, approach):
        """Einmal hin: m, die davor bleiben, oder warum es nicht zählt."""
        track = self.track
        self._goes_to_the_start()
        track.path(approach.speed, approach.gently, True)
        self.person.call("Steuerkreuz nach vorn, und gedrückt halten, bis er von selbst steht.")
        self._until(lambda: track.pressed)
        if track.nearest < AWAY[0]:
            return "zu nah dran"
        track.listen()
        began, moved, still = track.now, False, None
        while track.pressed:
            if not self._stands() or track.output > STANDS:
                moved, still = moved or not self._stands(), None
            elif still is None:
                still = track.now
            if moved and still is not None and track.now - still > SETTLES:
                rest = self._distance()
                return rest if rest < HELD else (f"er steht schon {cm(rest)} cm davor" if rest < math.inf else "der L2 misst nichts mehr") + (
                    f" ({in_words(track.said())})")
            if not moved and track.now - began > STARTS_WITHIN:
                return f"er fährt nicht los ({in_words(track.said())})"
            track.step()
        if moved and self._asks("Losgelassen, bevor er von selbst stand. Wäre er angestoßen? (ja, sonst Enter)") == "ja":
            raise NotStopped
        return "zu früh losgelassen"

    def _asks(self, text):
        self.person.ask(text)
        while (answer := self.person.typed()) is None:
            self.track.step()
        return answer

    def _measured_by_hand(self):
        """m nach dem Zollstock, None: nicht gemessen."""
        while answer := self._asks("Miss einmal nach: Wie viele cm sind es vom Sockel bis dorthin? (Zahl, sonst Enter)"):
            try:
                return float(answer.replace(",", ".").removesuffix("cm")) / 100
            except ValueError:
                self.person.tell("        Bitte nur eine Zahl, zum Beispiel 6,5.")
        return None

    def run(self, approach):
        """Alle Fahrten auf ein Hindernis zu. None: übersprungen."""
        self.person.tell(f"\n=== {approach.name}, {approach.times}-mal ===")
        self.person.call(f"Hindernis: {approach.what}. " + ("Einen weichen Karton nehmen." if approach.what == "Karton" else "Schaumstoff an die Kante."))
        seen, by_hand = [], None
        try:
            while len(seen) < approach.times:
                found = self._one(approach)
                if isinstance(found, str):
                    self.person.tell(f"        zählt nicht: {found}")
                    if self.track.pressed:
                        self.person.call("Loslassen.")
                        self._until(lambda: not self.track.pressed)
                    continue
                seen.append(found)
                self.person.tell(f"  {len(seen)} von {approach.times}: steht {cm(found)} cm davor")
                if len(seen) == 1:
                    by_hand = self._measured_by_hand()
        except Skipped:
            self.person.tell("        übersprungen")
            return None
        except NotStopped:
            return Result("hindernis", approach.name, None, [(False, "der Schutz hat nicht angehalten")], {"l2": seen})
        # Der Zollstock gilt: Um so viel lag der L2 beim ersten Mal daneben, um so viel wohl auch bei den anderen.
        off = 0.0 if by_hand is None else by_hand - seen[0]
        rests = [round(rest + off, 3) for rest in seen]
        text = f"steht {span([100 * rest for rest in rests], ' cm')} davor" + ("" if by_hand is None else ", nachgemessen")
        values = {"abstand": rests, "l2": [round(rest, 4) for rest in seen], "zollstock": by_hand}
        good = min(rests) >= KEPT
        return Result("hindernis", approach.name, None, [(good, text + ("" if good else f", nötig sind {100 * KEPT:.0f} cm"))], values)


def missing(entries):
    """Was von Teil 2 noch nicht bestanden ist."""
    passed = {entry["name"] for entry in entries if entry["was"] == "hindernis" and entry["ok"]}
    return [approach for approach in APPROACHES if approach.name not in passed]


def report(entries):
    """Bericht als Markdown und was in Stufe D4 noch fehlt."""
    brake = next((entry for entry in entries if entry["was"] == "bremse"), None)
    found = {entry["name"]: entry for entry in entries if entry["was"] == "hindernis"}
    out = [f"Bremse: {' '.join(brake['text'])}" if brake else "Die Bremse ist noch nicht gemessen.", "",
           f"| Hindernis | 0,05 m/s | {number(MISSIONS)} m/s, nur der harte Halt | {number(MISSIONS)} m/s wie im Alltag |", "| --- | --- | --- | --- |"]
    for what in OBSTACLES:
        cells = [found.get(approach.name) for approach in APPROACHES if approach.what == what]
        out.append(f"| {what} | " + " | ".join("fehlt noch" if entry is None else ("" if entry["ok"] else "**NICHT ok:** ") + " ".join(entry["text"])
                                               for entry in cells) + " |")
    left = len(missing(entries))
    return "\n".join([*out, "", f"Es fehlen noch {left} von {len(APPROACHES)} Reihen." if left else "Alle Fahrten dieses Programms sind bestanden."])
