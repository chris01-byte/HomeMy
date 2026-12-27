"""Wie oft meldet sich der Controller, und wie lange schweigt er höchstens? Schritt M1 in contracts/hardware/manual-drive.md.

    ros2 run homemy_manual_drive controller_link_check          # eine Minute lang
    ros2 run homemy_manual_drive controller_link_check 300      # oder fünf

Bewegt nichts und braucht kein laufendes ROS. Dabei mit dem Controller durch die Wohnung gehen, so weit, wie man später von
ihm aus steuern will: Die längste Pause sagt, ob ``link_timeout_s`` groß genug ist.
"""

from __future__ import annotations

import math
import os
import select
import sys
import time
from pathlib import Path
from typing import Callable

import yaml

from homemy_manual_drive.controller_link import EventDecoder, GapMeter, list_input_devices, motion_sensors, read_available

EVERY_S = 5.0


def comma(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def listen(path: str, seconds: float, say: Callable[[str], None] = print) -> GapMeter:
    """Counts the reports for so long."""

    meter, decoder = GapMeter(), EventDecoder()
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    began = told = time.monotonic()
    try:
        while (now := time.monotonic()) - began < seconds:
            if select.select([fd], [], [], 0.05)[0]:
                for data in read_available(fd):
                    meter.note_reports(decoder.feed(data), time.monotonic())
            if now - told >= EVERY_S:
                told = now
                say(f"{now - began:4.0f} s: {meter.rate_hz():.0f} Meldungen je Sekunde, längste Pause {comma(meter.longest_s, 3)} s")
    finally:
        os.close(fd)
    if meter.last_at is not None:                   # silent until the end
        meter.longest_s = max(meter.longest_s, time.monotonic() - meter.last_at)
    return meter


def verdict(longest_s: float, timeout_s: float) -> str:
    """At least twice the longest pause: one minute has not seen the worst."""

    if longest_s * 2.0 <= timeout_s:
        return f"Die Grenze von {comma(timeout_s, 2)} s (link_timeout_s) passt."
    needed = math.ceil(longest_s * 2.0 / 0.05) * 0.05
    if needed > 0.5:
        return ("Die Verbindung ist hier zu schlecht zum Fahren. Bluetooth-Stick wechseln oder näher am Roboter bleiben; "
                "die Grenze nicht so weit hochsetzen.")
    return (f"Die Grenze von {comma(timeout_s, 2)} s (link_timeout_s) ist zu knapp, HomeMY würde ab und zu grundlos anhalten. "
            f"Vorschlag für die örtliche Datei: link_timeout_s: {needed:.2f}")


LOCAL_FILE = Path("~/.config/homemy/robot_local.yaml").expanduser()        # docs/runbooks/first-bring-up.md


def timeout_in(*configs: Path) -> float:
    """The limit that counts: a later file is laid over the earlier ones, as at the start of the robot."""

    values = {}
    for config in configs:
        if config.is_file():
            values.update(((yaml.safe_load(config.read_text()) or {}).get("controller_link") or {}).get("ros__parameters") or {})
    return float(values["link_timeout_s"])


def main(args=None) -> int:
    from ament_index_python.packages import get_package_share_directory

    args = sys.argv[1:] if args is None else args
    found = motion_sensors(list_input_devices())
    if len(found) != 1:
        print("Mehr als ein Controller ist verbunden. Bitte alle bis auf einen ausschalten." if found else
              "Kein Controller mit Bewegungssensor gefunden. Ist er eingeschaltet und verbunden?")
        return 1
    print(f"{found[0].name} ({found[0].event_path})")
    try:
        meter = listen(found[0].event_path, float(args[0]) if args else 60.0)
    except PermissionError:
        print("Kein Zugriff. Der Benutzer muss in der Gruppe „input“ sein.")
        return 1
    except OSError:
        print("Die Verbindung ist abgerissen.")
        return 1
    if meter.reports < 2:
        print("Er meldet sich nicht.")
        return 1
    print(f"Längste Pause: {comma(meter.longest_s, 3)} s bei {meter.rate_hz():.0f} Meldungen je Sekunde.")
    delivered = Path(get_package_share_directory("homemy_manual_drive")) / "config" / "manual_drive.yaml"
    print(verdict(meter.longest_s, timeout_in(delivered, LOCAL_FILE)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
