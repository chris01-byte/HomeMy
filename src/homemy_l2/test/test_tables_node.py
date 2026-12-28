"""The guide for the first approaches to tables with ROS 2 and the real mission manager. Table, position, and navigation are made up."""

import json
import math
import os
import pty
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

rclpy = pytest.importorskip("rclpy")

from conftest import BODY_MODEL
from std_msgs.msg import String

from homemy_l2 import tables, tables_node
from homemy_l2.faults import Person
from homemy_l2.measure import load
from homemy_l2.robot_model import load_body
from homemy_l2.tables import VISITS, beside, tower
from homemy_l2.zones import AXLE

FRONT, _ = tower(load_body(BODY_MODEL).boxes, 0.75)


class Home:
    def __init__(self, *how):
        self.process = subprocess.Popen([sys.executable, str(Path(__file__).with_name("made_up_home.py")), *how],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, start_new_session=True)

    def says(self, words):
        self.process.stdin.write(words + "\n")
        self.process.stdin.flush()

    def looks(self):
        self.says("?")
        return json.loads(self.process.stdout.readline())

    def answer(self, question):
        """What a person would type who measures and agrees."""
        now = self.looks()
        if "gerade nach vorn" in question:
            return f"{100 * (now['away'] - 0.20 + 0.02):.0f}"
        for side, mark in (("10 cm links", 0.10), ("10 cm rechts", -0.10)):
            if side in question:
                return f"{100 * (now['away'] - FRONT * math.cos(now['askew']) + mark * math.sin(now['askew'])):.1f}"
        return "ja" if any(words in question for words in ("(ja)", "Liegt die Stelle", "binnen einer Sekunde")) else "36" if "Miss vom Turm" in question else "fl" if "Zimmer" in question else ""


@pytest.fixture
def home(request):
    pytest.importorskip("nav2_msgs")
    made = Home(*getattr(request, "param", ()))
    yield made
    os.killpg(made.process.pid, signal.SIGKILL)
    made.process.wait()


class Helper(Person):
    def __init__(self, home, presses=None, button="button"):
        self.home, self.presses, self.told, self.line, self.button = home, presses, [], None, button

    def tell(self, text):
        print(text)
        self.told.append(text)
        if self.presses and self.presses in text:
            self.presses, self.line = None, ""

    def call(self, text):
        """What a person does whom it asks for something, 0.3 s later."""
        self.tell(">>> " + text)
        for words, changes in (("Schieb jetzt den Karton", "carton"), ("Nimm den Karton", "no carton"), ("Drück jetzt den Not-Halt", self.button),
                               ("Lös den Not-Halt", "no " + self.button), ("Stell dich", "somebody"), ("Geh wieder", "no somebody")):
            if words in text:
                threading.Timer(0.3, self.home.says, [changes]).start()

    def ask(self, text):
        self.line = self.home.answer(text)
        self.tell(f"? {text} {self.line}")

    def typed(self):
        line, self.line = self.line, None
        return line


def test_leads_to_the_table_and_back(home, tmp_path, monkeypatch):
    file, person, before = tmp_path / "drive.jsonl", Helper(home), home.looks()["at"]
    monkeypatch.setattr(tables_node, "VISITS", [visit for visit in VISITS if visit.name in ("Tisch", "Tisch, Platz zu weit hinten")])
    assert tables_node.run(file, times=2, anew=True, person=person, before=tmp_path / "none") == 0, person.told
    entries = {entry["name"]: entry for entry in load(file)}
    assert len(entries) == 2 and all(entry["ok"] for entry in entries.values())
    found = entries["Tisch"]["werte"]
    print("RESULT", entries["Tisch"]["text"])
    assert found["l2"] == [pytest.approx([0.284, 0.5, 0.75], abs=0.03)] * 2 and [run[0] for run in found["band"]] == pytest.approx([0.284] * 2, abs=0.002)
    assert [run[1] for run in found["band"]] == pytest.approx([0.5] * 2, abs=0.35)        # with the tape to 1 mm
    assert [back[0] for back in found["zurueck"]] == pytest.approx([0.396] * 2, abs=0.02)
    now = home.looks()
    orders = [order for order in now["orders"] if order["command"] == "go_to_table"]
    assert {order["room_id"] for order in orders} == {"kueche"} and {order["arm"] for order in orders} == {"links"} and not now["running"]
    assert now["away"] == pytest.approx(0.68, abs=0.01)                 # refused 0.50 m before the edge, and at last back from there
    # The first start is where the robot stood, and Nav2 aims with the middle between the wheels. It drove 9 cm back for 20 s (whole software).
    first = orders[0]["start"]
    assert (first["x"], first["y"]) == pytest.approx(beside(before, AXLE), abs=0.002) and first["yaw"] == pytest.approx(before[2], abs=0.002)
    assert any("ACHTUNG  In Stufe D3 fehlen" in text for text in person.told) and any("ACHTUNG  In Stufe D4 fehlen" in text for text in person.told)


@pytest.mark.parametrize("name, button, says", [
    ("Karton im Weg", "", ["hielt an und fuhr von selbst weiter, als es vorbei war"]),
    ("Not-Halt", "button", ["stand nach dem Not-Halt still", "fuhr mit einem neuen Auftrag weiter"]),
    ("Not-Halt", "switch", ["stand nach dem Not-Halt still", "fuhr mit einem neuen Auftrag weiter"]),
    ("Schrank", "", ["1-mal heran und von selbst weiter in ein anderes Zimmer"]),
    ("jemand daneben", "", ["0 Minuten lang niemanden gemeldet", "nach rechts sind 53,5 cm frei, er meldet 52,0 cm"])])
def test_leads_through_the_rest_of_the_plan(home, tmp_path, monkeypatch, name, button, says):
    monkeypatch.setattr(tables, "ALONE", (0.3, 1.2))
    monkeypatch.setattr(tables, "WAITS", 1.0)
    monkeypatch.setattr(tables, "WALKS", 0.6)
    monkeypatch.setattr(tables, "REMAINS", 0.4)
    person, answer = Helper(home, button=button), home.answer
    home.answer = lambda question: "75" if "Wie hoch" in question else answer(question)
    assert tables_node.run(tmp_path / "drive.jsonl", (name,), times=1, person=person, before=tmp_path / "none") == 0, person.told
    [entry] = load(tmp_path / "drive.jsonl")
    assert entry["ok"] and entry["text"][:len(says)] == says and not home.looks()["running"]
    if name == "Schrank":
        assert (home.looks()["orders"][1]["command"], home.looks()["orders"][1]["room_id"]) == ("go_to_room", "flur")


@pytest.mark.parametrize("home", [("slow",)], indirect=True)
def test_enter_ends_the_order_at_once(home, tmp_path):
    person, answer = Helper(home, presses="kriecht das letzte Stück"), home.answer
    home.answer = lambda question: "s" if "zählt nicht" in "".join(person.told) else answer(question)
    assert tables_node.run(tmp_path / "drive.jsonl", ("attrappe",), person=person, before=tmp_path / "none") == 1
    now = home.looks()
    assert not now["running"] and 0.45 < now["away"] < 0.50 and now["orders"][-1]["command"] == "cancel"
    assert any("Angehalten." in text for text in person.told) and not load(tmp_path / "drive.jsonl")


@pytest.mark.parametrize("home", [("slow",)], indirect=True)
@pytest.mark.parametrize("how", [signal.SIGINT, signal.SIGHUP, signal.SIGTSTP])
def test_the_order_ends_with_the_program(home, tmp_path, how):
    """Ctrl+C, the window is closed, or Ctrl+Z, which only put it to sleep: the robot drove on, and Enter reached nobody (review, 2026-12-28).
    In a terminal, for without one it refuses to drive."""
    main, other = pty.openpty()
    program = subprocess.Popen([sys.executable, "-m", "homemy_l2", "fahrt", "tisch", "--nur", "attrappe", "--datei", str(tmp_path / "drive.jsonl")],
                               stdin=other, stdout=other, stderr=other, start_new_session=True)
    os.close(other)
    seen, end = "", time.monotonic() + 40.0
    while "kriecht das letzte" not in seen:
        assert time.monotonic() < end, seen
        new = os.read(main, 4096).decode(errors="replace")
        seen += new
        if "  ?     " in new:
            question = new.rpartition("  ?     ")[2]
            os.write(main, (home.answer(question) + "\n").encode())
    assert home.looks()["running"]
    program.send_signal(how)
    assert program.wait(10) == 1
    before = home.looks()
    time.sleep(0.5)
    now = home.looks()
    assert not now["running"] and now["away"] == before["away"] > 0.45
    os.close(main)


@pytest.mark.parametrize("home", [("slow",)], indirect=True)
def test_a_fault_in_the_guide_ends_the_order(home, tmp_path):
    """Whatever goes wrong in it, the robot must not drive on without the person who could stop it."""
    person = Helper(home)
    tell = person.tell

    def and_then_it_fails(text):
        tell(text)
        if "kriecht das letzte Stück" in text:
            raise RuntimeError("a mistake of the programmer")
    person.tell = and_then_it_fails
    with pytest.raises(RuntimeError):
        tables_node.run(tmp_path / "drive.jsonl", ("attrappe",), person=person, before=tmp_path / "none")
    now = home.looks()
    assert not now["running"] and now["away"] > 0.45 and now["orders"][-1]["command"] == "cancel"


@pytest.mark.parametrize("home", [("slow",)], indirect=True)
def test_says_when_the_software_dies_on_the_way(home, tmp_path, monkeypatch):
    """The motion gate stops the robot then, for nobody says any more that an order is active. The guide would have waited for ever."""
    monkeypatch.setattr(tables_node, "SILENT", 1.0)
    person = Helper(home)
    tell = person.tell

    def and_then_it_dies(text):
        tell(text)
        if "kriecht das letzte Stück" in text:
            os.killpg(home.process.pid, signal.SIGKILL)
    person.tell = and_then_it_dies
    assert tables_node.run(tmp_path / "drive.jsonl", ("attrappe",), person=person, before=tmp_path / "none") == 1
    assert any("meldet sich nicht mehr" in text for text in person.told)


@pytest.mark.parametrize("home", [("slow",)], indirect=True)
def test_the_order_ends_even_before_it_was_answered(home, tmp_path, monkeypatch):
    """Ctrl+C in the milliseconds after the yes: the guide did not know yet that the order was its own (review, 2026-12-28)."""
    until = tables_node.Ordered._until

    def interrupted(robot, true, seconds):
        if seconds == tables_node.ANSWERS:
            raise KeyboardInterrupt
        return until(robot, true, seconds)
    monkeypatch.setattr(tables_node.Ordered, "_until", interrupted)
    assert tables_node.run(tmp_path / "drive.jsonl", ("attrappe",), person=Helper(home), before=tmp_path / "none") == 1
    now = home.looks()
    assert [order["command"] for order in now["orders"]][:2] == ["go_to_table", "cancel"] and not now["running"] and now["away"] > 1.1


@pytest.mark.parametrize("home", [("slow",)], indirect=True)
def test_the_order_does_not_go_on_when_the_mission_manager_comes_to_again(home, tmp_path, monkeypatch):
    """It only hangs. The guide ended without a word to it, and then the robot drove on (review, 2026-12-28)."""
    monkeypatch.setattr(tables_node, "SILENT", 1.0)
    person = Helper(home)
    tell = person.tell

    def and_then_it_hangs(text):
        tell(text)
        if "kriecht das letzte Stück" in text:
            os.killpg(home.process.pid, signal.SIGSTOP)
            threading.Timer(2.5, os.killpg, [home.process.pid, signal.SIGCONT]).start()
    person.tell = and_then_it_hangs
    assert tables_node.run(tmp_path / "drive.jsonl", ("attrappe",), person=person, before=tmp_path / "none") == 1
    now = home.looks()
    assert not now["running"] and now["orders"][-1]["command"] == "cancel" and now["away"] > 0.45


def test_an_order_from_the_app_is_not_its_own():
    """After the last way back the guide waits for an answer. Somebody sends the robot off with the app, it says again that it is away
    from any table, and the guide canceled that order."""
    robot, canceled = object.__new__(tables_node.Ordered), []
    robot.leaving, robot.words, robot.stop = True, [], lambda: canceled.append(True)
    for robot.running in (False, True):
        robot._on_words(String(data="is away: stands at no table"))
        assert len(canceled) == robot.running


def test_without_a_person_nothing_drives(tmp_path):
    program = subprocess.run([sys.executable, "-m", "homemy_l2", "fahrt", "tisch", "--datei", str(tmp_path / "drive.jsonl")],
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    assert program.returncode == 1 and "Ohne einen Menschen am Bildschirm" in program.stdout


def test_takes_the_body_of_the_robot_where_the_others_do(tmp_path, monkeypatch, capsys):
    """Outside the clone only the environment says where it is. The guide did not look there (whole software, 2026-12-28)."""
    monkeypatch.setenv("ROBOTERARM_KOERPER", str(tmp_path / "gone.yaml"))
    assert tables_node.run(tmp_path / "drive.jsonl", person=Helper(None)) == 1 and "gone.yaml" in capsys.readouterr().out


@pytest.mark.parametrize("home, says", [(("no_l2",), "Der L2 fährt nicht mit"), (("dry",), "rechnet nur")], indirect=["home"])
def test_says_what_is_missing(home, tmp_path, monkeypatch, says):
    monkeypatch.setattr(tables_node, "FOUND_WITHIN", 4.0)
    person = Helper(home)
    assert tables_node.run(tmp_path / "drive.jsonl", person=person, before=tmp_path / "none") == 1
    assert any(says in text for text in person.told) and not home.looks()["orders"]


def test_says_when_the_software_of_the_robot_does_not_run(tmp_path, monkeypatch):
    monkeypatch.setattr(tables_node, "FOUND_WITHIN", 1.0)
    person = Helper(None)
    assert tables_node.run(tmp_path / "drive.jsonl", person=person, before=tmp_path / "none") == 1
    assert any("Die Auftragsverwaltung meldet sich nicht" in text for text in person.told)


@pytest.mark.parametrize("home", [("mapping",)], indirect=True)
def test_waits_for_the_end_of_the_mapping_mode(home, tmp_path):
    person = Helper(home)
    tell = person.tell

    def and_ends_it(text):
        tell(text)
        if "Er kann gerade nicht fahren" in text:
            home.says("no mapping")
    person.tell = and_ends_it
    assert tables_node.run(tmp_path / "drive.jsonl", ("attrappe",), times=1, person=person, before=tmp_path / "none") == 0, person.told
    assert sum("Er kann gerade nicht fahren" in text for text in person.told) == 1
