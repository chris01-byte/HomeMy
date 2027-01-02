"""Wie steht es um den Roboter? Eine Tabelle statt vieler einzelner Abfragen (docs/runbooks/first-bring-up.md).

    ros2 run homemy_bringup robot_check              # einmal
    ros2 run homemy_bringup robot_check --watch      # jede Sekunde neu, bis Strg-C: zum Eichen und beim Drehen von Hand

Hört drei Sekunden lang zu, und bis zu acht, solange sich noch jemand nicht gemeldet hat. Sendet nichts und bewegt nichts.

Why a tool: with "ros2 topic echo" the first question of a new terminal gets no answer, because nobody has found the topic yet, and every
message is cut after 128 characters. Three values that the runbook asked for could never be seen (first-start rehearsal, 2026-12-26).
"""

from __future__ import annotations

import json
import sys
import time
from typing import Dict, List, Optional, Tuple

LISTEN_S, AT_MOST_S = 3.0, 8.0          # with some thirty programs it can take longer than 3 s until each is found
TOPICS = {
    "drive": "/homemy/drivebase/state_json",
    "imu": "/homemy/imu/status_json",
    "yaw": "/homemy/imu/yaw_rate_status_json",
    "gate": "/homemy/motion_gate/status_json",
    "mapping": "/homemy/mapping_mode/status_json",
    "mission": "/homemy/mission/status_json",
}
SCANS = ("/scan", "/scan_unconfirmed")
ODOMETRY = "/odom"                      # from the drive driver, with use_imu_fusion from its filter
LATCH = "/stop_latch/state"             # only when the L2 was switched on (use_l2)
GATE = {
    "mode_off": "weder Fahren von Hand noch Auftrag",
    "mode_conflict": "Fahren von Hand und Auftrag zugleich",
    "command_stale": "niemand drückt das Steuerkreuz",
    "controller_link_lost": "der Controller ist nicht zu hören",
    "scan_stale": "kein Scan vom LiDAR",
    "drive_not_ready": "der Antrieb antwortet nicht",
    "wheel_cannot_be_stopped": "ein Motor antwortet nicht auf den Halt",
    "after_motor_power_loss": "die Motoren waren ohne Strom, Steuerkreuz einmal loslassen",
    "after_motor_fault": "ein Motor hat nicht mitgedreht, Steuerkreuz einmal loslassen",
    "after_estop": "nach dem Not-Halt, Steuerkreuz einmal loslassen",
    "estop_pressed": "Not-Halt gedrückt",
    "localization_not_ready": "er weiß nicht sicher, wo er ist",
    "pmu_not_enabled": "die PMU hat die Motoren nicht freigegeben",
    "arms_silent": "von einem Arm kommt keine Meldung",
    "arm_reaches_out": "ein Arm steht zu weit draußen",
    "arm_goes_down": "ein Arm legt sich gerade ab",
}
ORDERS = {
    None: "möglich",
    "busy": "einer läuft gerade",
    "mapping_active": "erst das Fahren von Hand beenden",
    "emergency_stop": "Not-Halt gedrückt",
    "drive_not_ready": "der Antrieb antwortet nicht",
    "not_ready": "der Roboter ist noch nicht bereit",
    "no_map": "noch keine gespeicherte Karte",
    "rooms_not_bound": "noch keine Räume zu dieser Karte",
    "not_localized": "er weiß noch nicht sicher, wo er ist",
    "navigation_unavailable": "die Wegplanung ist nicht bereit",
}
BY_HAND = {
    "off": "aus",
    "active": "an, es entsteht eine neue Karte",
    "driving": "an, die Karte bleibt",
}
IMU = {
    "waiting_for_standstill": "wartet auf Stillstand",
    "learning_bias": "lernt gerade den Nullpunkt, 5 Sekunden nicht bewegen",
    "bias_window_unsteady": "wurde beim Lernen bewegt, versucht es neu",
    "bias_implausibly_large": "Nullpunkt unglaubwürdig groß",
    "imu_stale": "keine Daten vom Sensor",
}
CLOSED = {
    "start": "seit dem Start",
    "stopped: stop_zone": "etwas war zu nah",
    "stopped: invalid source": "die Punkte des L2 kamen zu spät",
    "needs a person": "ein Mensch muss ihn öffnen",
    "waits for a clear way": "wartet, bis der Weg frei ist",
    "waits for: no present obstacle cloud": "wartet auf Punkte vom L2",
    "goes back to look again": "setzt zurück und sieht noch einmal nach",
}
L2_PROGRAMS = {"l2_driver": "Treiber", "l2_filter": "Filter"}
SILENT = "meldet sich nicht"
SIDES = {"left": "linke", "right": "rechte"}


def number(value: Optional[float], digits: int, unit: str, sign: bool = True) -> str:
    if value is None:
        return "?"
    text = f"{round(value, digits) or 0.0:{'+' if sign else ''}.{digits}f}{unit}"          # no minus in front of zero
    return text.replace(".", ",").replace("-", "−")


def per_second(stamps: List[float]) -> float:
    """By the stamps of the scans: a busy computer hands them over in bunches."""

    return (len(stamps) - 1) / (stamps[-1] - stamps[0]) if len(stamps) > 2 and stamps[-1] > stamps[0] else 0.0


def drive_line(drive: Optional[dict]) -> str:
    if drive is None:
        return SILENT
    if drive.get("dry_run"):
        return "GESPERRT, der Treiber rechnet nur (dry_run)"
    side = drive.get("cannot_stop")
    if side in SIDES:
        return f"ACHTUNG: Der {SIDES[side]} Motor antwortet nicht auf den Halt. Dreht er sich noch: sofort Not-Halt!"
    if side or not drive.get("ready"):
        return "nicht bereit, die Motoren antworten nicht (Not-Halt gedrückt? Stecker?). Dreht sich noch ein Rad: sofort Not-Halt!"
    if side := drive.get("motor_fault"):
        return f"Störung: {'Der ' + SIDES[side] + ' Motor hat' if side in SIDES else 'Beide Motoren haben'} nicht mitgedreht, wartet auf Loslassen"
    if drive.get("wait_for_zero"):
        return "bereit, wartet aber darauf, dass das Steuerkreuz einmal losgelassen wird"
    return "bereit"


def lidar_line(rates: Dict[str, float]) -> str:
    if rates.get("/scan", 0.0) > 0.0:
        return f"{number(rates['/scan'], 1, ' Hz', sign=False)}, freigegeben"
    if rates.get("/scan_unconfirmed", 0.0) > 0.0:
        return f"{number(rates['/scan_unconfirmed'], 1, ' Hz', sign=False)}, GESPERRT (alignment_confirmed)"
    return "kein Scan"


def pose_line(rates: Dict[str, float]) -> str:
    """The L2 waits for the next pose of the robot before it says stop: the fewer, the later (found by the L2 session, 2026-12-27)."""

    each_second = rates.get(ODOMETRY, 0.0)
    return f"{number(each_second, 1, '', sign=False)}-mal je Sekunde (erwartet: rund 17, mit Lagesensor 30)" if each_second > 0.0 else SILENT


def imu_line(imu: Optional[dict], yaw: Optional[dict]) -> str:
    if imu is None:
        return SILENT
    if not imu.get("ready"):
        return f"nicht bereit: {imu.get('state')}, {imu.get('reason')}"
    if yaw is None or not yaw.get("ready"):
        reason = (yaw or {}).get("reason")
        return f"liefert, aber {IMU.get(reason, reason or 'noch ohne Nullpunkt')}"
    return f"bereit, Nullpunkt {number(yaw.get('bias_radps'), 4, ' rad/s')}"


def l2_line(latch: str, programs: Dict[str, Tuple[bool, str]]) -> str:
    """latch: its state message; programs: the L2's by name, whether they are well and what they say."""

    reason, _, doing = latch.removeprefix("closed: ").partition("; ")
    words = ", ".join(CLOSED.get(part, part) for part in (reason, doing) if part)
    said = [f"Riegel {'offen' if latch == 'open' else 'zu (' + words + ')'}"]
    for name, title in L2_PROGRAMS.items():
        well, text = programs.get(name, (False, SILENT))
        said.append(f"{title} {'in Ordnung' if well else text}")
    return ", ".join(said)


def why(reasons: List[str], words: Dict[str, str]) -> str:
    return ", ".join(words.get(reason, reason) for reason in reasons)


def report(seen: Dict[str, dict], rates: Dict[str, float], link: Optional[bool], latch: Optional[str] = None,
           l2: Optional[Dict[str, Tuple[bool, str]]] = None) -> List[str]:
    """The table. ``seen``: the last message of each topic; ``rates``: scans and poses per second; ``link``: whether the controller is heard;
    ``latch`` and ``l2``: see l2_line, None without the L2."""

    drive, yaw, gate = seen.get("drive"), seen.get("yaw"), seen.get("gate")
    mode = (seen.get("mapping") or {}).get("mapping_mode")
    mission = seen.get("mission")
    lines = [
        ("Antrieb", drive_line(drive)),
        ("LiDAR", lidar_line(rates)),
        *([("L2", l2_line(latch, l2 or {}))] if latch else []),
        ("Lagesensor", imu_line(seen.get("imu"), yaw)),
        ("Controller", SILENT if link is None else "wird gehört" if link else "wird NICHT gehört"),
        ("Von Hand", SILENT if mode is None else BY_HAND.get(mode.get("state"), str(mode.get("state")))),
        ("Freigabe", SILENT if gate is None else "OFFEN" if gate.get("open") else f"zu: {why(gate.get('reasons', []), GATE)}"),
        ("Aufträge", SILENT if mission is None else ORDERS.get(mission.get("start_block_reason"), str(mission.get("start_block_reason")))),
    ]
    drive, yaw = drive or {}, yaw or {}
    lines += [
        ("", ""),
        ("Weg der Räder", f"x {number(drive.get('x'), 3, ' m')}   y {number(drive.get('y'), 3, ' m')}"),
        ("Drehung", f"Räder {number(yaw.get('wheel_yaw_deg'), 1, '°')}   Lagesensor {number(yaw.get('gyro_yaw_deg'), 1, '°')}"),
        ("Encoder", f"links {drive.get('encoder_position_left_i32', '?')}   rechts {drive.get('encoder_position_right_i32', '?')}"
         .replace("None", "?").replace("-", "−")),
        ("Längste Pause", f"{number(drive.get('longest_gap_s'), 3, ' s', sign=False)} (Motortreiber, muss unter 0,2 s bleiben)"),
        ("Lagemeldung", pose_line(rates)),
    ]
    return [f"{name:<15}{text}".rstrip() for name, text in lines]


def main(args=None) -> int:
    import rclpy
    from diagnostic_msgs.msg import DiagnosticArray
    from nav_msgs.msg import Odometry
    from rclpy.node import Node
    from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import Bool, String

    watch = "--watch" in (sys.argv[1:] if args is None else args)
    rclpy.init()
    node = Node("robot_check")
    seen: Dict[str, dict] = {}
    stamps: Dict[str, List[Tuple[float, float]]] = {topic: [] for topic in (*SCANS, ODOMETRY)}       # when it came, and its own stamp
    link: List[bool] = []
    latch: List[str] = []
    l2: Dict[str, Tuple[bool, str]] = {}

    def diagnostics(message) -> None:
        for status in message.status:
            if (name := status.name.partition(":")[0]) in L2_PROGRAMS:
                l2[name] = (status.level == b"\0", status.message)

    def everybody_heard() -> bool:
        """The L2 only if it was switched on: its programs are known by name before their first message comes."""
        with_l2 = latch or "stop_latch" in node.get_node_names()
        return bool(len(seen) == len(TOPICS) and link and any(stamps[topic] for topic in SCANS) and stamps[ODOMETRY] and (
            not with_l2 or latch and len(l2) == len(L2_PROGRAMS)))

    for name, topic in TOPICS.items():
        node.create_subscription(String, topic, lambda m, name=name: seen.__setitem__(name, json.loads(m.data)), 10)
    for topic, kind in (*((topic, LaserScan) for topic in SCANS), (ODOMETRY, Odometry)):
        node.create_subscription(kind, topic, lambda m, topic=topic: stamps[topic].append(
            (time.monotonic(), m.header.stamp.sec + 1e-9 * m.header.stamp.nanosec)), qos_profile_sensor_data)
    node.create_subscription(Bool, "/homemy/controller/link", lambda m: link.append(m.data), 10)
    node.create_subscription(String, LATCH, lambda m: latch.append(m.data), QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    node.create_subscription(DiagnosticArray, "/diagnostics", diagnostics, 10)
    try:
        while True:
            began, shown = time.monotonic(), bool(seen)
            while (passed := time.monotonic() - began) < (1.0 if shown else LISTEN_S) or (
                    not shown and passed < AT_MOST_S and not everybody_heard()):
                rclpy.spin_once(node, timeout_sec=0.05)
            now, rates = time.monotonic(), {}
            for topic, times in stamps.items():
                times[:] = [(came, stamp) for came, stamp in times if now - came < LISTEN_S]
                rates[topic] = per_second([stamp for _, stamp in times])
            if watch:
                print("\033[2J\033[H", end="")
            print("\n".join(report(seen, rates, link[-1] if link else None, latch[-1] if latch else None, l2)), flush=True)
            if not watch:
                return 0
            link.clear()
    except KeyboardInterrupt:
        return 0
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    sys.exit(main())
