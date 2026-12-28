"""Stufe D2: misst ohne ROS, was der echte L2 kann, und vergleicht es mit den Sollwerten.

Abstände gelten ab der Vorderkante des Sockels. Der Roboter steht still, beide Arme hängen. Gespeichert
werden nur Kennzahlen auf diesem Rechner, keine Punktwolken.
"""

import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .edge import find_edge
from .frames import SCAN_HEIGHT
from .obstacles import FilterLimits, ObstacleFilter, outside
from .robot_model import RobotModel
from .stream import Limits, Stream
from .zones import FRONT, MIN_POINTS

LOCAL = Path.home() / ".config" / "homemy" / "l2_messungen.jsonl"

# Sollwerte; mit * in der Anleitung, weil sie Annahmen sind
NOISE = 0.020                   # m, bis dahin ist der Schutz in der Simulation geprüft; Unitree verspricht dasselbe
ASSUMED = 0.010                 # m, damit sind die Testfahrten gerechnet
OUTLIERS_FROM = 4               # so viele Streuungen neben der Wand gilt ein Punkt als Ausreißer
OUTLIERS = 0.01                 # Anteil der Punkte
LONGEST_GAP = 0.5               # s, die ein Gegenstand aus der Hindernismeldung verschwinden darf
EDGE_ERROR, EDGE_ANGLE, EDGE_FOUND = 0.015, 3.0, 0.8        # m, Grad, Anteil
EDGE_HEIGHT = 0.010             # m; sieht die Handkamera die Fläche weiter daneben, bleibt der Arm stehen
TOP_SEEN, TOP_FROM = 0.4, 0.35  # Anteil, in dem er so nah (m) die Oberseite sehen muss: am ersten Halt der Tischanfahrt
WORKTOP, WORKTOP_FROM = 0.88, (0.30, 0.80)      # m; ab dieser Höhe sieht der L2 die Oberseite nur flach, deshalb eigene Messungen
FLOOR_SEEN = 0.95               # Anteil der Messungen mit erkanntem Boden
IN_THE_AIR = 20                 # falsche Hindernisse je Messung; in zwei nachgebildeten Wohnungen im Mittel 17, mit dem schlimmsten L2
PER_SOLID_ANGLE = 9000          # Punkte je Sekunde und Steradiant, 64000 über das ganze Blickfeld
NOTHING_THERE = 0.02            # Anteil der Punkte, die eine Fläche an dieser Stelle bekäme; ein Kabel von 1 cm bekommt das Dreifache

# Was Stufe D2 verlangt: Messung und Abstände (m)
WANTED = {"rauschen": (0.5, 1.0, 2.0, 4.0), "kante": (0.10, 0.30, 0.80), "boden": (None,), "luft": (None,), "dauer": (None,)}


class MeasureError(ValueError):
    pass


@dataclass
class Recording:
    clouds: list                # [(Zeit, Punkte in base_footprint)]
    up: np.ndarray              # Richtung nach oben laut IMU, None ohne IMU
    every: list = ()            # dasselbe mit jedem Punkt, auch dem, den kein Nachbar bestätigt; nur für "luft"


@dataclass
class Result:
    what: str
    name: str = ""
    distance: float = None
    lines: list = field(default_factory=list)       # (True in Ordnung, False nicht, None nur ein Wert; Text)
    values: dict = field(default_factory=dict)

    @property
    def good(self):
        return all(good is not False for good, _ in self.lines)


def record(link, seconds, wait, pose, every=False, apart=Limits().apart):
    stream, clouds, ups = Stream(Limits(apart=apart)), [], []
    unsorted, raw = Stream(Limits(apart=math.inf)) if every else None, []
    end, started = time.monotonic() + wait, False
    while time.monotonic() < end:
        got = link.receive(0.1)
        if not got:
            continue
        found, imus = stream.feed(*got)
        ups += [pose.up(*imu["quaternion"].astype(float)) for imu in imus]
        if unsorted:
            raw += [(cloud.stamp, pose.to_base(cloud.points)) for cloud in unsorted.feed(*got)[0] if started]
        for cloud in found:
            if stream.status(got[1]).usable:
                if not started:
                    started, end = True, time.monotonic() + seconds
                clouds.append((cloud.stamp, pose.to_base(cloud.points)))
    if len(clouds) < 5:
        raise MeasureError("Keine brauchbaren Daten vom L2. Zuerst 'python3 -m homemy_l2 pruefen' ausführen.")
    return Recording(clouds, np.mean(ups, axis=0) if ups else None, raw)


def noise(recording, wall, pose, body):
    """Streuung entlang der Strahlen gegen eine ebene Wand."""
    p = np.vstack([points for _, points in recording.clouds])
    p = p[outside(p, body, 0.03)]
    p = p[(np.abs(p[:, 0] - FRONT - wall) < 0.15) & (np.abs(p[:, 1]) < 0.5) & (p[:, 2] > 0.35) & (p[:, 2] < 1.8)]
    if len(p) < 300:
        raise MeasureError(f"Bei {wall:.2f} m vor dem Sockel ist keine Wand zu sehen. Abstand nachmessen.")
    rows = np.column_stack([np.ones(len(p)), p[:, 1], p[:, 2] - 1.0])
    a = np.array([np.median(p[:, 0]), 0.0, 0.0])
    for allowed in (0.12, 0.08, 0.08):
        near = np.abs(p[:, 0] - rows @ a) < allowed
        a = np.linalg.lstsq(rows[near], p[near, 0], rcond=None)[0]
    eye = pose.position + 0.0445 * pose.rotation[:, 2]
    ray = p - eye
    r = np.linalg.norm(ray, axis=1)
    ray /= r[:, None]
    slope = ray[:, 0] - a[1] * ray[:, 1] - a[2] * ray[:, 2]
    steep = slope / math.sqrt(1 + a[1] ** 2 + a[2] ** 2) > 0.5          # höchstens 60 Grad schräg getroffen
    error = (r - (a[0] + a[1] * eye[1] + a[2] * (eye[2] - 1.0) - eye[0]) / slope)[steep]
    sigma = 1.4826 * float(np.median(np.abs(error - np.median(error))))
    far = np.abs(error) > OUTLIERS_FROM * sigma
    if sigma > 2 * NOISE or far.mean() > 0.2 or abs(np.median(error)) > sigma:
        raise MeasureError("Vor dem Roboter ist keine ebene Wand. Bilder, Möbel oder Leisten stören.")
    sigma, off, share = float(error[~far].std()), float(a[0] - FRONT - wall), float(far.mean())
    return Result("rauschen", distance=wall, values=dict(sigma=sigma, versatz=off, ausreisser=share), lines=[
        (sigma <= NOISE, f"Rauschen {1000 * sigma:.1f} mm, Soll höchstens {1000 * NOISE:.0f} mm."),
        (share <= OUTLIERS, f"Ausreißer über {100 * OUTLIERS_FROM * sigma:.0f} cm: {100 * share:.1f} %, Soll höchstens {100 * OUTLIERS:.0f} %."),
        (None, f"Wand {1000 * off:+.0f} mm neben dem Maßband, {len(error) // len(recording.clouds)} Punkte je Messung.")])


def _filtered(recording, body, memory, **limits):
    """[(Zeit, Ergebnis)] des Hindernisfilters für den stehenden Roboter."""
    f = ObstacleFilter(RobotModel(body, None), FilterLimits(memory=memory, **limits))
    if recording.up is not None:
        f.on_gravity(recording.up)
    return [(stamp, f.process(points, {}, 0.0, stamp=stamp)) for stamp, points in recording.clouds]


def _longest_gap(times, seen):
    """Längste Zeit ohne Treffer, am Anfang und am Ende mitgezählt."""
    hits = [t for t, hit in zip(times, seen) if hit]
    return float(max(np.diff([times[0], *hits, times[-1]]))) if hits else float(times[-1] - times[0])


def see(recording, name, distance, body, width=0.7, depth=0.30):
    """Wird ein Gegenstand erkannt? Je Messung einzeln und so, wie ihn der Schutz mit Gedächtnis sieht."""
    def there(result):
        o = result.obstacles
        return o[(o[:, 0] > FRONT + distance - 0.10) & (o[:, 0] < FRONT + distance + depth) & (np.abs(o[:, 1]) < width / 2)]

    single = [there(result) for _, result in _filtered(recording, body, 0.0)]
    times = [stamp for stamp, _ in recording.clouds]
    kept = [len(there(result)) >= MIN_POINTS for _, result in _filtered(recording, body, FilterLimits().memory)]
    share, gap = float(np.mean([len(points) >= MIN_POINTS for points in single])), _longest_gap(times, kept)
    found = [points for points in single if len(points)]
    front = float(np.median([points[:, 0].min() for points in found])) - FRONT if found else None
    lines = [(gap <= LONGEST_GAP, (f"Wird zuverlässig gemeldet, längste Lücke {gap:.1f} s." if gap <= LONGEST_GAP else
                                   f"Wird NICHT zuverlässig gemeldet, längste Lücke {gap:.1f} s, Soll höchstens {LONGEST_GAP} s.")),
             (None, f"In {100 * share:.0f} % der einzelnen Messungen zu sehen, "
                    f"im Mittel mit {np.mean([len(points) for points in single]):.0f} Punkten.")]
    if front is not None:
        lines.append((None, f"Vorderster Punkt {100 * front:.0f} cm vor dem Sockel."))
    return Result("erkennen", name, distance, lines, dict(anteil=share, luecke=gap, vorne=front))


def floor(recording, name, body, ahead=2.0, width=1.2):
    """Freier Boden: Hindernisse aus dem Nichts? Der Bereich vor dem Roboter muss leer sein."""
    results = [result for _, result in _filtered(recording, body, 0.0)]
    ghosts = []
    for result in results:
        o = result.obstacles
        ghosts.append(o[(o[:, 0] > FRONT) & (o[:, 0] < FRONT + ahead) & (np.abs(o[:, 1]) < width / 2)])
    share = float(np.mean([len(points) >= MIN_POINTS for points in ghosts]))
    seen = float(np.mean([result.floor_seen for result in results]))
    lines = [(share == 0, f"Hindernisse aus dem Nichts in {100 * share:.1f} % der Messungen, Soll 0 %."),
             (seen >= FLOOR_SEEN, f"Boden erkannt in {100 * seen:.0f} % der Messungen, Soll mindestens {100 * FLOOR_SEEN:.0f} %.")]
    many = np.vstack(ghosts)
    if len(many):
        lines.append((None, f"Meist bei {100 * (np.median(many[:, 0]) - FRONT):.0f} cm vor dem Sockel, "
                            f"{100 * np.median(many[:, 2]):.0f} cm hoch."))
    return Result("boden", name, None, lines, dict(geister=share, boden=seen))


def _density(points, at, size=0.05):
    """Wie viele der Punkte liegen in der Zelle jedes Platzes und den 26 darum herum?"""
    def code(cells):
        return (cells[:, 0] << 42) | (cells[:, 1] << 21) | cells[:, 2]

    known, counts = np.unique(code(np.floor(points / size).astype(np.int64) + (1 << 20)), return_counts=True)
    cells, total = np.floor(at / size).astype(np.int64) + (1 << 20), np.zeros(len(at))
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            for z in (-1, 0, 1):
                other = code(cells + [x, y, z])
                k = np.minimum(np.searchsorted(known, other), len(known) - 1)
                total += np.where(known[k] == other, counts[k], 0)
    return total


def air(recording, name, body, pose, lonely=FilterLimits().lonely):
    """Punkte in der Luft neben Kanten, in einem möblierten Zimmer, in dem sich nichts bewegt.

    Was dort steht, trifft der L2 immer wieder. Ein Punkt in der Luft liegt jedes Mal woanders.
    """
    every, eye = np.vstack([points for _, points in recording.every]), pose.position + SCAN_HEIGHT * pose.rotation[:, 2]
    seconds = recording.every[-1][0] - recording.every[0][0]

    def nothing_there(points):
        r = np.linalg.norm(points - eye, axis=1)
        return _density(every, points) < np.maximum(2.5, NOTHING_THERE * PER_SOLID_ANGLE * seconds * (0.15 / np.maximum(r, 0.3)) ** 2)

    near = every[np.linalg.norm(every - eye, axis=1) < 4.0]
    raw = float(nothing_there(near).sum()) / len(recording.every)
    begin, false = recording.clouds[0][0] + FilterLimits().memory, []
    for stamp, result in _filtered(recording, body, FilterLimits().memory, lonely=lonely):
        if stamp >= begin:
            # Der Filter gibt Höhen über dem gemessenen Boden an; der weicht höchstens um eine halbe Zelle ab.
            false.append(int(nothing_there(result.obstacles).sum()) if len(result.obstacles) else 0)
    if not false:
        raise MeasureError("Die Messung war zu kurz.")
    left = float(np.mean(false))
    return Result("luft", name, None, values=dict(roh=raw, falsch=left), lines=[
        (None, f"{raw:.0f} Punkte je Messung liegen in der Luft, von {len(near) / len(recording.every):.0f} bis 4 m."),
        (left <= IN_THE_AIR, f"Nach den Regeln im Treiber und im Filter bleiben {left:.1f} falsche Hindernisse je Messung, "
                             f"Soll höchstens {IN_THE_AIR}.")])


def edge(recording, distance, body, height=None):
    """Kante eines Tischs oder einer Küchenzeile gegen das Maßband; der Roboter steht gerade davor. height: m über dem Boden."""
    clouds = [result.surroundings for _, result in _filtered(recording, body, 0.0)]
    found = [e for e, _ in (find_edge(np.vstack(pair), from_afar=True) for pair in zip(clouds, clouds[1:])) if e]
    share, tops = len(found) / (len(clouds) - 1), [e for e in found if e.top]
    if not found:
        return Result("kante", "", distance, [(False, "Keine Tischkante gefunden. Steht etwas davor?")], dict(anteil=0.0))
    d = np.array([e.distance for e in found]) - FRONT
    angle = np.degrees([e.angle for e in found])
    off, turned = float(d.mean() - distance), float(angle.mean())
    seen, high = len(tops) / (len(clouds) - 1), float(np.mean([e.height for e in tops or found]))
    near, wrong = distance <= TOP_FROM, None if height is None else high - height
    return Result("kante", "" if height is None else f"{height:.2f} m hoch", distance,
                  values=dict(anteil=share, fehler=off, streuung=float(d.std()), winkel=turned, oberseite=seen, hoehe=high), lines=[
        (share >= EDGE_FOUND, f"Gefunden in {100 * share:.0f} % der Messungen, Soll mindestens {100 * EDGE_FOUND:.0f} %."),
        (abs(off) <= EDGE_ERROR, f"Abstand {1000 * off:+.0f} mm neben dem Maßband, Soll höchstens {1000 * EDGE_ERROR:.0f} mm; "
                                 f"Streuung {1000 * d.std():.0f} mm."),
        (abs(turned) <= EDGE_ANGLE, f"Winkel {turned:+.1f} Grad, Soll höchstens {EDGE_ANGLE:.0f} Grad."),
        (seen >= TOP_SEEN if near else None, f"Oberseite gesehen in {100 * seen:.0f} % der Messungen"
                                             + (f", Soll so nah mindestens {100 * TOP_SEEN:.0f} %." if near else ".")),
        (None if wrong is None else abs(wrong) <= EDGE_HEIGHT, f"Höhe {100 * high:.1f} cm" + (
            "." if wrong is None else f", {1000 * wrong:+.0f} mm neben dem Maßband, Soll höchstens {1000 * EDGE_HEIGHT:.0f} mm."))])


def save(result, path):
    """Eine Zeile je Messung. Dieselbe Messung noch einmal ersetzt im Bericht die alte."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = dict(zeit=time.strftime("%Y-%m-%d %H:%M"), was=result.what, name=result.name, abstand=result.distance,
                 ok=result.good, werte=result.values, text=[text for _, text in result.lines])
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")


def load(path):
    path = Path(path)
    if not path.is_file():
        return []
    latest = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        latest[entry["was"], entry["name"], entry["abstand"]] = entry
    return list(latest.values())


def report(entries):
    """Bericht als Markdown und was in Stufe D2 noch fehlt."""
    order = ("rauschen", "erkennen", "kante", "boden", "luft", "dauer")
    entries = sorted(entries, key=lambda e: (order.index(e["was"]), e["name"], e["abstand"] or 0))
    out = ["| Messung | Abstand | Urteil | Ergebnis |", "| --- | --- | --- | --- |"]
    for e in entries:
        far = "" if e["abstand"] is None else f"{e['abstand']:.2f} m"
        out.append(f"| {e['was']}{' ' + e['name'] if e['name'] else ''} | {far} | {'ok' if e['ok'] else 'NICHT ok'} | {' '.join(e['text'])} |")
    sigmas = [e["werte"]["sigma"] for e in entries if e["was"] == "rauschen"]
    out.append("")
    if sigmas:
        worst = max(sigmas)
        out.append(f"Größtes Rauschen {1000 * worst:.1f} mm, gerechnet wurde mit {1000 * ASSUMED:.0f} mm. Testfahrten damit "
                   f"wiederholen: `python testfahrten.py alles <arm.urdf> --rauschen {worst:.4f}`")
    unseen = sorted({f"{e['name']} ({e['abstand']:.2f} m)" for e in entries if e["was"] == "erkennen" and not e["ok"]})
    if unseen:
        out.append("Nicht zuverlässig erkannt: " + ", ".join(unseen) + ".")
    done = {(e["was"], e["abstand"]) for e in entries}
    missing = [f"{what}" + ("" if at is None else f" {at:.2f} m") for what, ats in WANTED.items() for at in ats
               if not any(w == what and (at is None or abs(d - at) < 0.05) for w, d in done)]
    missing += [f"kante an der Küchenzeile {at:.2f} m" for at in WORKTOP_FROM
                if not any(e["was"] == "kante" and abs(e["abstand"] - at) < 0.05 and e["werte"].get("hoehe", 0.0) >= WORKTOP for e in entries)]
    if not any(e["was"] == "erkennen" for e in entries):
        missing.append("erkennen (Glas, Spiegel, schwarze Fläche, Stuhlbein, Haushalt)")
    out.append("Es fehlt noch: " + ", ".join(missing) + "." if missing else "Alle Messungen dieses Programms liegen vor.")
    return "\n".join(out)
