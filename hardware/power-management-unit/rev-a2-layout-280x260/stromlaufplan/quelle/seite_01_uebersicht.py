"""Seite 1: Übersicht (Blockschaltbild), Inhaltsverzeichnis und Lesehilfe. Enthält keine Bauteile."""
import json
import os

NUMBER = 1
TITLE = "Übersicht, Inhalt und Lesehilfe"


def draw(p):
    # ---------------- Leistungspfad
    p.note(4, 5, "Energieverteilung und Steuerung (Blockschaltbild)", 2.4, bold=True, color="#111")
    p.box(4, 10, 17, 18, "Akku 36 V (10S7P)\n27,5–42 V, mit BMS")
    p.box(21, 10, 33, 18, "Sicherung 60 A\n(extern)")
    p.box(37, 9, 54, 19, "J1/J2, TVS D1\nShunt RSH1\n(Messung INA228)\nSeite 2, 11")
    p.box(58, 10, 76, 18, "Hauptschalter\nLM74930, Q1–Q6\nSeite 2")
    p.arrow((17, 14), (21, 14), heavy=True)
    p.arrow((33, 14), (37, 14), heavy=True)
    p.arrow((54, 14), (58, 14), heavy=True)
    p.arrow((76, 14), (82, 14), (82, 51), heavy=True)
    p.note(83, 12.5, "SYS_BUS_P", 1.6, bold=True, color="#9b1c1c")
    # Zweige vom Systembus
    p.arrow((82, 24), (86, 24), heavy=True)
    p.box(86, 21, 102, 27, "eFuse U3 (PC, 3 A)\nSeite 6")
    p.arrow((102, 24), (106, 24), heavy=True)
    p.box(106, 21, 124, 27, "J9 → PC-Wandler 12 V\n(extern) → Linux-PC")
    p.arrow((82, 34), (86, 34), heavy=True)
    p.box(86, 31, 102, 37, "eFuse U4 (5 V, 2 A)\nSeite 6")
    p.arrow((102, 34), (106, 34), heavy=True)
    p.box(106, 31, 124, 37, "J10 → 5-V-Wandler\n(extern, ≥ 5 A)")
    p.arrow((124, 34), (128, 34))
    p.box(128, 31, 158, 37, "J11: 5 V zurück → V5V\n3,3-V-Regler U12 (S. 10), LED J18 (S. 12)")
    p.arrow((82, 51), (86, 51), heavy=True)
    p.box(86, 47, 104, 55, "Shunt RSH2 und\nMotion-Gate TPS48110\nQ7–Q10 · Seite 3")
    p.arrow((104, 51), (110, 51), (110, 72), heavy=True)
    p.note(105, 49.5, "MOTION_BUS_P", 1.6, bold=True, color="#9b1c1c")
    outs = [(51, "J3/J4: Arm links (bis 25 A)"), (56, "J5/J6: Arm rechts (bis 25 A)"),
            (61, "J7: Fahrantrieb 2 × ESS23"), (66, "J8: 24-V-Lift-Wandler → 2 × ESS17"),
            (72, "J12: Bremschopper Q40 (S. 4/5)\n→ Bremswiderstände 2 × 10 Ω")]
    for y, t in outs:
        p.arrow((110, y), (114, y), heavy=True)
        h = 2.0 if "\n" not in t else 3.0
        p.box(114, y - h, 142, y + h, t)
    p.note(115, 45.5, "alle Abgänge: Seite 4", 1.5)

    # ---------------- Steuerung
    p.box(4, 66, 24, 74, "Always-on-Versorgung\nLT3014B aus BATT_SENSED_P\nSeite 7")
    p.box(4, 80, 24, 88, "Ein/Aus-Taster J20\nTaster-Controller LTC2954\nSeite 7")
    p.box(30, 76, 52, 86, "Startfenster, Selbsthaltung,\nHauptfehler-Latch\nSeite 8")
    p.arrow((24, 84), (30, 84))
    p.arrow((24, 70), (41, 70), (41, 76))
    p.arrow((52, 82), (67, 82), (67, 18))
    p.note(53, 80.6, "AON_WAKE_EN (Ein/Aus)", 1.5)
    p.box(56, 88, 78, 98, "ESP32-S3: Lebenszyklus,\nÜberwachung, CAN, LED\nSeite 10")
    p.arrow((56, 91), (41, 91), (41, 86))
    p.note(42, 89.6, "ESP_MAIN_HOLD", 1.5)
    p.box(4, 90, 24, 98, "Messwerte: INA228,\nBusspannungen, Temperaturen\nSeite 11")
    p.arrow((24, 95), (56, 95))
    p.box(86, 82, 108, 92, "Motion-Freigabe-Latch,\nWatchdog, Freigabe J22\nSeite 9")
    p.arrow((78, 95), (97, 95), (97, 92))
    p.note(80, 96.6, "ESP_MOTION_REQUEST / _RESET, Watchdog", 1.5)
    p.arrow((97, 82), (97, 55))
    p.note(98, 78, "MOTION_GATE_EN", 1.5)
    p.arrow((114, 74), (112, 74), (112, 87), (108, 87))
    p.note(113, 79, "CHOP_FAULT_N", 1.5)
    p.box(120, 80, 146, 88, "CAN J16/J17 (1 Mbit/s) zu den\n12 Gelenkantrieben · Seite 12")
    p.box(120, 90, 158, 98, "Sternpunkt: alle Rückleiter treffen\nnur an NT1–NT9 auf BATT_N · Seite 13")

    # ---------------- Inhaltsverzeichnis
    here = os.path.dirname(os.path.abspath(__file__))
    z = json.load(open(os.path.join(here, "zuordnung.json"), encoding="utf-8"))
    p.note(128, 5, "Inhalt", 2.2, bold=True, color="#111")
    rows = [(1, TITLE)] + [(int(k), v["titel"]) for k, v in z.items()]
    for i, (n, t) in enumerate(sorted(rows)):
        p.note(128, 8 + i * 1.55, f"{n:>2}  {t}", 1.55, color="#222")

    # ---------------- Lesehilfe
    p.note(4, 101, "Lesehilfe", 2.0, bold=True, color="#111")
    p.note(4, 103.5,
           "• Rote, dicke Linie: Hochstrompfad. Punkt: Verbindung. Kreuzende Linien ohne Punkt sind NICHT verbunden.\n"
           "• Fahne mit Netzname (z. B. „SYS_BUS_P → 3,6“): verbunden mit allen gleichnamigen Fahnen; die Zahlen nennen die Seiten.\n"
           "• Massesymbol mit Name: BATT_N (Leistungsmasse), LOGIC_GND (Logik), CHOP_GND (Chopper-Analogteil) u. a. sind\n"
           "\u00a0\u00a0getrennte Netze und treffen sich nur am Sternpunkt (Seite 13). Rotes Kreuz: Anschluss bewusst offen. Grau: nicht bestückt.\n"
           "• IC-Kästen zeigen Funktion und Pinnummern, nicht die Gehäuseanordnung. Jede Verbindung ist automatisch gegen die\n"
           "\u00a0\u00a0KiCad-Netzliste geprüft (pruefbericht.json); maßgeblich bleibt das KiCad-Projekt.", 1.55, color="#222")
