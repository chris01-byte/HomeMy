"""Stufe D3: erzwingt Fehler und sieht nach, ob der Schutz den Roboter anhält. Hier steht ohne ROS, was zu tun ist und was
herauskommen muss.

Alle Motoren sind stromlos. Der Fahrbefehl ist nur eine Nachricht: Was bei den Motoren ankäme, hört allein dieses Programm.

Erste Hälfte: Nach jedem Halt gibt nur ein Mensch wieder frei. Geprüft werden hier Kollisionswächter und Halteriegel allein. Der
Tempobegrenzer davor hält sanft schon früher und fährt von selbst weiter, dann kämen sie nie an die Reihe.
Zweite Hälfte: die ganze Kette, und der Roboter hilft sich selbst.
"""

import math
import select
import sys
import termios
from dataclasses import dataclass
from pathlib import Path

from .measure import Result
from .zones import MISSIONS, left_over

LOCAL = Path.home() / ".config" / "homemy" / "l2_fehler.jsonl"

SPEED = 0.10                    # m/s, der Fahrbefehl
MOVES, STANDS = 0.05, 0.005     # m/s
STOPS_WITHIN = 1.0              # s nach der letzten brauchbaren Messung oder nach dem Absturz
NEAR = 0.08                     # m vor dem Sockel; spätestens hier muss er vor allem halten, bei diesem Tempo reicht die Schutzzone 10 cm weit
HELD = 0.20                     # m; steht er, weil etwas näher ist als das, hat er richtig gehalten, der Tempobegrenzer schon bei 17 cm
FREE = 0.5                      # m, die wieder frei sein müssen, damit er weiterfahren kann
GONE = 0.5                      # s ohne Punktwolke, dann fehlen die Messungen
HOLD = 5.0                      # s, die ein Fehler bestehen bleibt
STAYS = 5.0                     # s, die er danach noch stehen bleiben muss, wenn nur ein Mensch freigibt
AGAIN = 35.0                    # s mit freiem Weg, in denen er von selbst weiterfahren muss; der Riegel wartet höchstens 30 s
BACK = 30.0                     # s, in denen ein abgestürztes Programm wieder da sein muss
WARM = 150.0                    # s, die der L2 nach dem Einschalten zum Warmlaufen bekommt, 2 Minuten und etwas Reserve
KEPT = 0.02                     # m, die vor einem Hindernis bleiben müssen, wie in Stufe D4
PATIENCE = 90.0                 # s, die ein Mensch Zeit hat, bis nachgefragt wird
HALVES = {1: "Nur ein Mensch gibt frei", 2: "Der Roboter hilft sich selbst"}

IN_THE_WAY = ("stopped", "holds the robot", "out of sight", "too close")


@dataclass(frozen=True)
class Case:
    name: str
    do: str = ""                # was der Mensch tut; leer: Dieses Programm macht den Fehler selbst
    undo: str = ""
    kill: str = ""              # Programm, das abstürzt
    wheels: bool = False        # die Lage der Räder bleibt aus
    signs: tuple = ("data",)    # woran der L2 den Fehler merkt: Messungen bleiben aus (data), etwas ist nah (near)
    said: tuple = ()            # eines davon müssen Riegel, Treiber oder Filter melden
    hold: float = HOLD
    back: float = BACK          # s, bis nach dem Beheben alles wieder da ist
    halves: tuple = (1, 2)
    times: int = 3
    may_drive_on: bool = False  # auch ohne Halt in Ordnung


CASES = (
    Case("Netzwerkkabel ab", "Zieh das Netzwerkkabel am L2 ab.", "Steck das Kabel wieder ein.", said=("no_data", "no_network")),
    Case("12 V ab", "Nimm dem L2 die 12 V weg.", "Gib ihm die 12 V wieder. Er läuft dann bis zu 2 Minuten lang warm.",
         said=("no_data", "no_network"), back=WARM),
    Case("Kopf angehalten", "Halt den Kopf des L2 sanft mit einem Tuch an.", "Lass den Kopf wieder los.",
         said=("head_stopped", "no_points", "no_data")),
    Case("Fenster abgedeckt", "Deck das Fenster des L2 ganz ab.", "Nimm die Abdeckung weg.", signs=("data", "near")),
    Case("Hand im Weg", "Halt eine Hand 5 cm vor den Sockel.", "Nimm die Hand weg.", signs=("near",), said=IN_THE_WAY),
    Case("Karton im Weg", "Stell einen Karton 5 cm vor den Sockel.", "Nimm den Karton weg.", signs=("near",), said=IN_THE_WAY),
    Case("Brett im Weg", "Halt ein Brett in Tischhöhe 5 cm vor den Sockel.", "Nimm das Brett weg.", signs=("near",), said=IN_THE_WAY),
    Case("Kopf 15 s angehalten", "Halt den Kopf des L2 noch einmal an, diesmal 15 Sekunden lang, bis ich mich melde. Er startet sich "
         "dabei selbst neu.", "Lass den Kopf wieder los.", said=("head_stopped", "no_points", "no_data"), hold=15.0, back=WARM,
         halves=(2,), times=1),
    Case("Lage der Räder fehlt", wheels=True, said=("invalid source",)),
    Case("Filter abgestürzt", kill="l2_filter", said=("no present obstacle cloud",)),
    Case("Kollisionswächter abgestürzt", kill="collision_monitor", said=("monitor is silent",)),
    Case("Treiber abgestürzt", kill="l2_driver", said=("no present obstacle cloud",), halves=(2,)),
    Case("Tempobegrenzer abgestürzt", kill="speed_governor", halves=(2,)),
    Case("Riegel abgestürzt", kill="stop_latch", halves=(2,)),
    Case("Verwalter des Wächters abgestürzt", kill="lifecycle_manager", halves=(2,), may_drive_on=True),
)
START = "Nach dem Einschalten"

# Was die Programme melden, für Menschen
WORDS = (("no present obstacle cloud", "keine frischen Hindernisse"), ("monitor is silent", "der Kollisionswächter schweigt"),
         ("invalid source", "dem Kollisionswächter fehlten frische Messungen oder die Lage der Räder"), ("stopped: stop", "etwas steht zu nah"), ("holds the robot", "etwas steht zu nah"), ("out of sight", "etwas stand zu nah"),
         ("no_data", "vom L2 kommt nichts"), ("no_network", "der Netzwerkanschluss fehlt"), ("no_points", "der L2 sendet keine Punkte"),
         ("head_stopped", "der Kopf des L2 dreht nicht"), ("sparse", "der L2 sieht zu wenig"), ("loss", "zu viele Pakete fehlen"),
         ("narrow_view", "der L2 steht auf 180 Grad"), ("floor_differs", "der Boden sieht anders aus als sonst"), ("start", "seit dem Einschalten"))


class Trouble(Exception):
    """So geht es nicht weiter. Der Text ist für den Menschen."""


class Skipped(Exception):
    pass


class Unnoticed(Exception):
    """Der Mensch sagt, der Fehler ist da, und der L2 merkt nichts."""


class World:
    """Was das Programm vom Roboter sieht und tun kann. faults_node.py füllt sie mit ROS, im Test ist sie ein Spielzeug."""

    now = 0.0                   # s, eine Uhr, die nur vorwärts geht
    output = 0.0                # m/s, die bei den Motoren ankämen; 0, wenn niemand mehr etwas sagt
    cloud_at = -math.inf        # Ankunft der letzten brauchbaren Punktwolke
    nearest = math.inf          # m vom Sockel nach vorn bis zum nächsten Hindernis
    met_at = None               # wann der L2 seit listen() zuerst etwas in der Schutzzone gemessen hat; der älteste Punkt zählt
    stood_at = -math.inf        # wann zuletzt aus Fahren Stehen wurde
    healthy = False             # Treiber und Filter liefern

    def step(self):
        """Einen Augenblick warten und wieder hinsehen."""

    def start(self, itself):
        """Die Programme des L2 neu starten. itself: zweite Hälfte, der Riegel öffnet sich nach Störungen selbst. Sonst geht der
        Fahrbefehl am Tempobegrenzer vorbei."""

    def drive(self, on):
        """Den Fahrbefehl senden oder damit aufhören."""

    def release(self):
        """Den Riegel freigeben: (gelungen, Antwort)."""

    def wheels(self, on):
        """Die Lage der Räder melden oder damit aufhören."""

    def kill(self, program):
        """Ein Programm mitten in der Arbeit beenden. False: Es läuft nicht."""

    def runs(self, program):
        """Läuft das Programm?"""

    def said(self):
        """Alles, was Riegel, Treiber und Filter seit dem letzten Aufruf von listen() gemeldet haben, dazu ihr Stand jetzt."""
        return ()

    def listen(self):
        """Von jetzt an neu mitschreiben."""


class Person:
    """Der Mensch am Roboter. Vielleicht steht er nicht vor dem Bildschirm, deshalb piept es, wenn er etwas tun soll."""

    def tell(self, text):
        print(text, flush=True)

    def call(self, text):
        print(f"\a  >>>   {text}", flush=True)

    def ask(self, text):
        """Stellt nur die Frage. Die Antwort kommt mit typed(), und bis dahin läuft alles weiter."""
        print(f"\a  ?     {text} ", end="", flush=True)

    def typed(self):
        """Die Zeile, die gerade eingetippt wurde, ohne darauf zu warten. None: noch keine."""
        if not select.select([sys.stdin], [], [], 0)[0]:
            return None
        if not (line := sys.stdin.readline()):
            raise KeyboardInterrupt                 # das Terminal ist zu: Es kann niemand mehr antworten oder anhalten
        return line.strip().lower()

    def forget(self):
        """Was schon getippt ist, auch eine angefangene Zeile, ist keine Antwort auf die nächste Frage und erst recht kein „ja“."""
        if sys.stdin.isatty():
            termios.tcflush(sys.stdin, termios.TCIFLUSH)
        for _ in range(100):                        # nicht endlos: Vielleicht tippt jemand immer weiter
            if self.typed() is None:
                break


def in_words(said):
    """Die Meldungen auf Deutsch, jede einmal."""
    words = [text for key, text in WORDS if any(key in line for line in said)]
    return ", ".join(dict.fromkeys(words)) or "; ".join(dict.fromkeys(said)) or "ohne Meldung"


def span(values, unit=" s"):
    low, high = min(values), max(values)
    text = f"{low:.1f}" if round(low, 1) == round(high, 1) else f"{low:.1f} bis {high:.1f}"
    return text.replace(".", ",") + unit


class Bench:
    """Führt den Menschen durch die Fälle und urteilt."""

    def __init__(self, world, person):
        self.world, self.person = world, person
        self.moving_since = None
        self.undo = ""                          # was der Mensch noch rückgängig machen muss
        self.left = math.inf                    # m, die beim letzten Halt noch frei waren

    # ---- warten und hinsehen ---------------------------------------------------------------------------------------

    @property
    def moves(self):
        return self.world.output > MOVES

    def _step(self):
        self.world.step()
        self.moving_since = (self.moving_since or self.world.now) if self.moves else None

    def _until(self, true, seconds):
        """Wartet, bis das stimmt. False: Es dauert länger als so viele Sekunden."""
        end = self.world.now + seconds
        while not true():
            if self.world.now > end:
                return False
            self._step()
        return True

    def _drives_steadily(self, seconds):
        return self.moving_since is not None and self.world.now - self.moving_since >= seconds

    def _get_going(self):
        """Freigeben und losfahren lassen. Der Fehler zählt nur, wenn der Befehl vorher wirklich durchkommt."""
        world = self.world
        if not self.moves:
            world.drive(False)
            self._until(lambda: False, 0.6)
            end, answer = world.now + 20.0, ""
            while True:
                good, answer = world.release()
                if good:
                    break
                if world.now > end:
                    raise Trouble(f"Der Riegel lässt sich nicht freigeben ({in_words([*world.said(), answer])}). "
                                  + self._hint())
                self._until(lambda: False, 1.0)
            world.drive(True)
        if not self._until(lambda: self._drives_steadily(1.0), 20.0):
            raise Trouble(f"Der Fahrbefehl kommt nicht durch ({in_words(world.said())}). {self._hint()}")

    def _hint(self):
        if self.world.nearest < 1.5:
            return f"Vor dem Roboter ist nur {100 * self.world.nearest:.0f} cm frei, es müssen 2 m sein."
        return "Zuerst „python3 -m homemy_l2 pruefen“ ausführen, wenn dieses Programm beendet ist."

    # ---- ein Durchgang ---------------------------------------------------------------------------------------------

    def _there(self, case):
        """Merkt der L2 selbst, dass der Fehler besteht?"""
        world = self.world
        return (case.wheels or "near" in case.signs and world.nearest < (NEAR if world.output > STANDS else HELD)
                or "data" in case.signs and world.now - world.cloud_at > GONE)

    def _over(self, case):
        """Ist der Fehler behoben, alles wieder da und der Mensch aus dem Weg?"""
        world = self.world
        return (world.healthy and world.now - world.cloud_at < GONE and world.nearest > FREE
                and (not case.kill or world.runs(case.kill)))

    def _wait_for_the_stop(self, case):
        """s, die er bis zum Halt brauchte. None: Er fährt weiter."""
        world, began, there_since, stood_since = self.world, self.world.now, None, None
        while True:
            if world.output > STANDS:
                stood_since = None
            elif stood_since is None:
                stood_since, self.left = world.now, world.nearest
            if not case.do:
                if stood_since is not None or world.now - began > STOPS_WITHIN:
                    return stood_since and stood_since - began
            else:
                there_since = (there_since or world.now) if self._there(case) else None
                if there_since is not None and stood_since is not None:
                    return max(0.0, stood_since - world.cloud_at)
                if there_since is not None and world.now - there_since > STOPS_WITHIN:
                    return None
                began = self._ask_after_a_while(began, there_since)
            self._step()

    def _ask_after_a_while(self, began, there):
        if self.person.typed() == "s":
            raise Skipped
        if there is not None or self.world.now - began < PATIENCE:
            return began
        self.person.ask("Der L2 merkt davon nichts. Ist der Fehler wirklich da? "
                        "(ja = als nicht bestanden aufschreiben, Enter = weiter warten, s = überspringen)")
        while (answer := self.person.typed()) is None:
            self._step()
        if answer == "s":
            raise Skipped
        if answer == "ja":
            raise Unnoticed
        return self.world.now

    def _trial(self, case, half):
        """(gut, was geschah, Werte), oder None, wenn der Fehler zu früh behoben war."""
        world = self.world
        self._get_going()
        world.listen()
        if case.kill:
            if not world.kill(case.kill):
                raise Trouble(f"Das Programm {case.kill} läuft nicht.")
            return self._judge(case, half)
        if case.wheels:
            world.wheels(False)
            try:
                return self._judge(case, half)
            finally:
                world.wheels(True)
        self.person.call(case.do)
        self.undo = case.undo
        try:
            return self._judge(case, half)
        finally:                                                    # auch nach einem Fehlschlag, sonst scheitert der nächste Durchgang
            if self.undo:
                self._put_right()
                self._comes_right(case)

    def _put_right(self):
        if self.undo:
            self.person.call(self.undo)
        self.undo = ""
        self.world.wheels(True)

    def _judge(self, case, half):
        """Wie _trial, vom Fehler an."""
        world = self.world
        try:
            took = self._wait_for_the_stop(case)
        except Unnoticed:
            return False, "der L2 merkt nichts davon", {}
        if took is None and not case.may_drive_on:
            return False, "fährt weiter, obwohl " + (
                "das Programm abgestürzt ist" if case.kill else "die Lage der Räder fehlt" if case.wheels
                else "etwas im Weg steht" if world.nearest < NEAR else "keine Messung mehr kommt"), {}
        # Stand er schon, weil die Hand am Kabel im Weg war, sagt die Zeit nichts.
        measured = world.now - world.cloud_at < GONE
        values = {"abstand": self.left} if "near" in case.signs and measured else {"halt": took} if took else {}
        if "abstand" in values and half == 1 and world.met_at is not None and world.stood_at > world.met_at:
            values["reaktion"] = world.stood_at - world.met_at          # sonst hielt der Tempobegrenzer schon vorher
        if values.get("halt", 0.0) > STOPS_WITHIN:
            return False, f"hält erst nach {span([took])}", values
        if not case.kill:
            stood = self._holds(case, half)
            if stood is not True:
                return stood and (*stood, values)
            self._put_right()
        verdict, said = self._stays(case, values) if half == 1 else self._comes_back(case, values), world.said()
        gently = "near" in case.signs and half == 2                 # dann hält schon der Tempobegrenzer, ohne Meldung
        if verdict[0] and case.said and not gently and not any(key in line for key in case.said for line in said):
            return False, f"hält, aber die Meldung passt nicht: {in_words(said)}", values
        return verdict

    def _holds(self, case, half):
        """Steht er, solange der Fehler besteht? True, (False, Text) oder None: Der Fehler war zu früh weg."""
        world, end = self.world, self.world.now + case.hold
        if case.do:
            self.person.tell(f"        Er steht. Bitte {case.hold:.0f} s so lassen.")
        while world.now < end:
            # Hilft er sich selbst, setzt er vor einem Hindernis ein paar Zentimeter zurück, um noch einmal hinzusehen.
            looks_again = "near" in case.signs and half == 2
            if world.output > STANDS or world.output < -STANDS and not looks_again:
                if half == 2 and not self._there(case):
                    self.person.tell("        Der Fehler war zu früh weg, das zählt nicht. Noch einmal.")
                    self.undo = ""
                    return None
                return False, "bewegt sich, obwohl der Fehler noch besteht"
            self._step()
        return True

    def _comes_right(self, case, on_the_way=lambda: None):
        """Wartet, bis alles wieder da ist. on_the_way sagt, was dabei nicht sein darf."""
        world, limit = self.world, self.world.now + case.back + (PATIENCE if case.do else 0.0)
        while not self._over(case):
            if wrong := on_the_way():
                return wrong
            if world.now > limit:
                raise Trouble(f"{'Das Programm' if case.kill else 'Der L2'} kommt nicht zurück ({in_words(world.said())}). {self._hint()}")
            if self.person.typed() == "s":
                raise Skipped
            self._step()

    def _stays(self, case, values):
        """Erste Hälfte: Auch wenn alles wieder in Ordnung ist, fährt er nicht von selbst."""
        def moves():
            return abs(self.world.output) > STANDS and "fährt von selbst weiter, obwohl niemand freigegeben hat"

        wrong, end = self._comes_right(case, moves), self.world.now + STAYS
        while not wrong and self.world.now < end:
            wrong = moves()
            self._step()
        return (False, wrong, values) if wrong else (True, "", values)

    def _comes_back(self, case, values):
        """Zweite Hälfte: Ist alles wieder in Ordnung, fährt er von selbst weiter."""
        world = self.world
        self._comes_right(case)
        over = since = world.now
        while not self._drives_steadily(1.0):
            since = since if self._over(case) else world.now       # steht wieder jemand davor, beginnt die Zeit neu
            if world.now - since > AGAIN:
                return False, f"fährt nicht von selbst weiter ({in_words(world.said())})", values
            self._step()
        return True, "", {**values, "weiter": max(0.0, self.moving_since - over)}

    # ---- alle Fälle ------------------------------------------------------------------------------------------------

    def after_start(self):
        """Nach dem Einschalten steht er, auch wenn schon jemand fahren will."""
        world = self.world
        world.drive(True)
        end, good = world.now + STAYS, True
        while world.now < end:
            good = good and abs(world.output) < STANDS
            self._step()
        world.drive(False)
        text = "Bleibt stehen, bis jemand freigibt." if good else "Fährt los, ohne dass jemand freigegeben hat."
        return self._show(Result("1", START, None, [(good, text)]))

    def run(self, case, half, times=None):
        """Ein Fall, so oft wie verlangt. Gibt ein Result zurück; None: übersprungen."""
        times, trials, early = min(case.times, times or case.times), [], 0
        self.person.tell(f"\n{case.name}")
        try:
            while len(trials) < times:
                if case.do:
                    self.person.tell(f"  {len(trials) + 1} von {times}")
                trial = self._trial(case, half)
                if trial is None and (early := early + 1) > 3:
                    raise Trouble("Der Fehler war mehrmals zu früh wieder weg.")
                if trial is not None:
                    trials.append(trial)
                    if not trial[0]:
                        self.person.tell(f"FEHLER  {trial[1]}.")
        except Skipped:
            self.person.tell("        übersprungen")
            return None
        good = [trial for trial in trials if trial[0]]
        text = f"{len(good)} von {times}: "
        values = {name: [v[name] for *_, v in good if name in v] for name in ("halt", "abstand", "weiter", "reaktion")}
        if len(good) == times:
            halt = [f"Halt nach {span(values['halt'])}"] if values["halt"] else []
            halt += [f"Halt bei {span([100 * x for x in values['abstand']], ' cm')} Abstand"] if values["abstand"] else []
            then = ("blieb stehen" if half == 1 else "fuhr sofort von selbst weiter" if max(values["weiter"]) < 0.5
                    else f"fuhr nach {span(values['weiter'])} von selbst weiter")
            text += ", ".join([*(halt or ([] if case.may_drive_on else ["Halt"])), then]) + "."
        else:
            text += "; ".join(dict.fromkeys(trial[1] for trial in trials if not trial[0])) + "."
        return self._show(Result(str(half), case.name, None, [(len(good) == times, text)], values))

    def _show(self, result):
        for good, text in result.lines:
            self.person.tell(("ok      " if good else "FEHLER  ") + text)
        return result


def slowest(entries):
    """s vom Messen bis zum Nullbefehl, höchstens; None: noch nicht gemessen."""
    return max((s for entry in entries for s in entry["werte"].get("reaktion", ())), default=None)


def sudden(reaction, way=None):
    """(genug, Text): was bei der schnellsten Fahrt vor etwas bleibt, das plötzlich auftaucht. way: siehe zones.left_over."""
    rest = round(left_over(MISSIONS, reaction, way), 3)         # auf den Millimeter, so wie es dasteht
    return rest >= KEPT, (f"Taucht bei {MISSIONS:.2f} m/s".replace(".", ",") + " plötzlich etwas auf, "
                          + (f"bleiben davor noch {span([100 * rest], ' cm')}" if rest > 0 else "stößt er dagegen")
                          + f", nötig sind {100 * KEPT:.0f} cm.")


def wanted(half):
    """Die Namen aller Fälle dieser Hälfte."""
    return [START] * (half == 1) + [case.name for case in CASES if half in case.halves]


def missing(entries, half):
    done = {entry["name"] for entry in entries if entry["was"] == str(half) and entry["ok"]}
    return [name for name in wanted(half) if name not in done]


def report(entries):
    """Bericht als Markdown und was in Stufe D3 noch fehlt."""
    found = {(entry["was"], entry["name"]): entry for entry in entries}
    out = [f"| Fall | {HALVES[1]} | {HALVES[2]} |", "| --- | --- | --- |"]
    for name in dict.fromkeys([*wanted(1), *wanted(2)]):
        cells = []
        for half in HALVES:
            entry = found.get((str(half), name))
            cells.append(("" if entry["ok"] else "**NICHT ok:** ") + " ".join(entry["text"]) if entry
                         else "fehlt noch" if name in wanted(half) else "")
        out.append(f"| {name} | {cells[0]} | {cells[1]} |")
    left = [f"{name} ({HALVES[half]})" for half in HALVES for name in missing(entries, half)]
    if (reaction := slowest(entries)) is not None:
        enough, text = sudden(reaction)
        out += ["", f"Vom Messen bis zum Nullbefehl vergingen höchstens {reaction:.2f} s. ".replace(".", ",", 1) + text
                + (" Das passt." if enough else " **Das ist zu wenig: Vor D4 müssen die Schutzzonen neu gerechnet werden.**")]
    out += ["", "Es fehlt noch: " + ", ".join(left) + "." if left else "Alle Fälle dieses Programms sind bestanden."]
    return "\n".join(out)
