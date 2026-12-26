"""Prüft Anschluss und Datenstrom des L2 ohne ROS und nennt bei Fehlern die Abhilfe. Ändert nichts."""

import fcntl
import ipaddress
import socket
import struct
import time
from dataclasses import dataclass
from pathlib import Path

from . import protocol as p
from .link import Link
from .stream import Limits, Stream

SIOCGIFADDR, SIOCGIFNETMASK = 0x8915, 0x891B
PAUSE = 0.3                     # s ohne Punkte, ab da gilt der Datenstrom als abgerissen


@dataclass
class Port:
    name: str
    address: str                # "" ohne IPv4-Adresse
    netmask: str
    plugged: bool

    def network(self):
        return ipaddress.ip_network(f"{self.address}/{self.netmask}", strict=False) if self.address else None


def ports():
    """Netzwerkanschlüsse dieses Rechners. Linux nennt so nur die erste Adresse je Anschluss."""
    found = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        def ask(request, name):
            try:
                answer = fcntl.ioctl(sock, request, struct.pack("256s", name.encode()[:15]))
                return socket.inet_ntoa(answer[20:24])
            except OSError:
                return ""
        for _, name in socket.if_nameindex():
            try:
                plugged = Path("/sys/class/net", name, "carrier").read_text().strip() == "1"
            except OSError:                     # abgeschalteter Anschluss
                plugged = False
            found.append(Port(name, ask(SIOCGIFADDR, name), ask(SIOCGIFNETMASK, name), plugged))
    return found


def check_ports(found, host, lidar):
    """[(in Ordnung, Text)] zu Adresse, Kabel und Heimnetz."""
    own = next((port for port in found if port.address == host), None)
    if own is None:
        return [(False, f"Kein Anschluss hat die Adresse {host}. Abhilfe: Adresse einrichten, siehe "
                        "hardware/l2-mount/ANSCHLUSS.md.")]
    lines = [(True, f"Anschluss {own.name} hat die Adresse {host}.")]
    lines.append((True, "Netzwerkkabel ist verbunden.") if own.plugged else
                 (False, f"An {own.name} ist kein Gerät zu sehen. Abhilfe: Kabel und 12-V-Versorgung des L2 prüfen."))
    if ipaddress.ip_address(lidar) not in own.network():
        lines.append((False, f"{lidar} liegt nicht im Netz {own.network()} von {own.name}. Abhilfe: Netzmaske prüfen."))
    others = [q.name for q in found if q is not own and q.address and q.network().overlaps(own.network())]
    lines.append((True, "Kein anderes Netz benutzt diese Adressen.") if not others else
                 (False, f"{', '.join(others)} benutzt dasselbe Netz {own.network()}, vermutlich dein Heimnetz. "
                         "Abhilfe: dem L2 andere Adressen geben, siehe hardware/l2-mount/ANSCHLUSS.md."))
    return lines


def check_stream(link, wait, seconds):
    """[(in Ordnung, Text)] zum Datenstrom. Wartet höchstens wait Sekunden auf die ersten Punkte.

    Verlust und Pausen zählen über die ganze Messung, bei den übrigen Werten gilt die schlechteste Sekunde.
    """
    stream, start = Stream(Limits(cloud_turn=1.0)), time.monotonic()
    first, samples = {}, []
    none = dict(received=0, missing=0, pause=0.0, turns=0, points=0)        # nur zählen: eine Stunde Punktwolken sind 7 GB
    count = dict(none)

    def listen(duration, done=lambda: False):
        begin = time.monotonic()
        next_sample = begin + 1.0
        while time.monotonic() < begin + duration and not done():
            got = link.receive(0.1)
            if got:
                before = stream.last_points
                seq = 0 if stream.latest is None else int(stream.latest["seq"])
                found, imus = stream.feed(*got)
                count["turns"] += len(found)
                count["points"] += sum(len(cloud.points) for cloud in found)
                now = time.monotonic() - start
                first.setdefault("packet", now)
                if imus:
                    first.setdefault("imu", now)
                if stream.last_points != before:
                    first.setdefault("points", now)
                    count["received"] += 1
                    if before is not None:
                        count["missing"] += max(0, int(stream.latest["seq"]) - seq - 1)
                        count["pause"] = max(count["pause"], stream.last_points - before)
            if time.monotonic() >= next_sample:
                next_sample += 1.0
                samples.append(stream.status(time.time()))

    listen(wait, lambda: "points" in first)
    if "packet" not in first:
        return [(False, f"In {wait:.0f} s kam nichts an. Abhilfe: 12 V am L2 messen, Kabel prüfen; läuft eine "
                        "Firewall, Anschluss 6201 (UDP) freigeben.")]
    if "points" not in first:
        return [(False, f"Der L2 sendet, aber in {wait:.0f} s keine Punkte. Abhilfe: Dreht sich der Kopf? Ist er kalt, "
                        "länger warten (--warten).")]
    warm = first["points"] - first["packet"]
    lines = [(True, f"Erste Punkte nach {first['points']:.0f} s, davon {warm:.0f} s nach dem ersten Lebenszeichen.")]
    samples.clear()
    count.update(none)
    listen(seconds)
    samples.append(stream.status(time.time()))
    pause = max(count["pause"], time.time() - stream.last_points)
    if pause > PAUSE:
        only_imu = any(s.state == "no_points" for s in samples)
        lines.append((False, f"Der Datenstrom war {pause:.1f} s lang abgerissen. Abhilfe: "
                             + ("Nur die IMU sendet weiter, dreht sich der Kopf frei?" if only_imu
                                else "Stecker und Kabel an L2 und PC prüfen.")))
    v = [s.values for s in samples if "loss" in s.values]
    if not v:
        return lines
    loss = count["missing"] / max(1, count["missing"] + count["received"])
    head, sweep, echo, imu = (min(x[name] for x in v) for name in ("head_hz", "sweep_deg", "echo_share", "imu_per_s"))
    last = v[-1]
    return lines + [
        (loss < 0.01 and not last["damaged_total"],
         f"Pakete: {count['received'] / seconds:.0f}/s, Verlust {100 * loss:.1f} %, beschädigt {last['damaged_total']}."),
        (head >= 3.0, f"Kopf: {head:.2f} Umdrehungen/s (Datenblatt 5,55; aufgezeichnetes Gerät 4,36)."),
        (sweep >= 190, f"Blickwinkel: {sweep:.0f} Grad."
                       + ("" if sweep >= 190 else " Abhilfe: python3 -m homemy_l2 modus --weitwinkel")),
        (echo >= 0.2, f"Messungen mit Echo: {100 * echo:.0f} %, Schmutzwert {max(x['dirty_index'] for x in v):.0f}."),
        (imu > 100, f"IMU: {imu:.0f}/s."),
        (True, f"Höchste Temperaturen: Empfänger {max(x['apd_temperature'] for x in v):.0f} °C, "
               f"IMU {max(x['imu_temperature'] for x in v):.0f} °C."),
        (count["turns"] > 0, f"Punkte je ganzer Umdrehung: {count['points'] // max(1, count['turns'])}."),
    ]


def run(lidar, host, wait, seconds, found=None):
    """Alle Prüfungen der Reihe nach. True, wenn alles in Ordnung ist."""
    lines = check_ports(ports() if found is None else found, host[0], lidar[0])
    if lines[0][0]:
        try:
            link = Link(lidar, host)
        except OSError as error:
            lines.append((False, f"Kann auf {host[0]}:{host[1]} nicht empfangen: {error.strerror}. "
                                 "Abhilfe: Treiber beenden, er benutzt denselben Anschluss."))
        else:
            try:
                lines += check_stream(link, wait, seconds)
            finally:
                link.close()
    for good, text in lines:
        print(("ok      " if good else "FEHLER  ") + text, flush=True)
    good = all(line[0] for line in lines)
    print("Alles in Ordnung." if good else "Es gibt noch etwas zu tun.")
    return good
