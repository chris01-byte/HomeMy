"""Seite 13: Sternpunkt – alle Rückleiter treffen über NT1–NT9 auf BATT_N, Schienenkontakt BC15."""
NUMBER = 13
TITLE = "Sternpunkt, Massen und Schienenkontakte"

BUS_X = 80          # senkrechte BATT_N-Sammelschiene (Sternpunkt)
GREY_TXT = "#444"


def draw(p):
    # ---------------- Sternpunkt-Schiene BATT_N
    left = [  # (Netzbrücke, Rückleiter, y, Beschreibung)
        ("NT1", "ARM_L_N", 24, "J4 · linker Arm (RobStride), Minus"),
        ("NT2", "ARM_R_N", 36, "J6 · rechter Arm (RobStride), Minus"),
        ("NT3", "DRIVE_N", 48, "J7 · Fahrantrieb 2 × ESS23, Minus"),
        ("NT4", "LIFT_N", 60, "J8 · Eingang 24-V-Lift-Wandler, Minus"),
    ]
    right = [
        ("NT5", "PC_N", 24, "J9 · Eingang PC-Wandler, Minus", True),
        ("NT6", "LOGIC_BUCK_N", 36, "J10 · Eingang 5-V-Wandler, Minus", True),
        ("NT8", "LOGIC_5V_N", 48, "J11 / J18 · 5-V-Ausgang und LED-Streifen, Minus", True),
        ("NT9", "LOGIC_GND", 60, "Logikmasse: ESP32, CAN, INA228, Analogteil", False),
    ]
    y_chop = 72
    y_top, y_bc = 14, 86
    bus_pts = sorted({y_top, y_bc, y_chop} | {b[2] for b in left} | {b[2] for b in right})
    p.wire(*[(BUS_X, y) for y in bus_pts], heavy=True)
    p.label((BUS_X, y_top), "BATT_N", "up")
    p.note(BUS_X + 1.5, y_top - 3.6, "J2 · Akku −", 1.5, color=GREY_TXT)

    # ---------------- linke Zweige: Rückleiter des Motion-Busses (Hochstrom)
    for ref, net, y, txt in left:
        nt = p.add(ref, "NT", BUS_X - 14, y, text="", lab="above")
        p.wire(nt["2"], (BUS_X, y), heavy=True)
        p.wire(nt["1"], (BUS_X - 26, y), heavy=True)
        p.label((BUS_X - 26, y), net, "left")
        p.note(BUS_X - 26, y + 2.4, txt, 1.5, anchor="end", color=GREY_TXT)

    # Bremschopper: CHOP_GND –NT10– CHOPPER_N –NT7– BATT_N
    nt7 = p.add("NT7", "NT", BUS_X - 14, y_chop, text="", lab="above")
    p.wire(nt7["2"], (BUS_X, y_chop), heavy=True)
    p.wire(nt7["1"], (BUS_X - 20, y_chop), heavy=True)
    p.wire((BUS_X - 20, y_chop), (BUS_X - 20, y_chop + 4), heavy=True)
    p.label((BUS_X - 20, y_chop + 4), "CHOPPER_N", "down")
    nt10 = p.add("NT10", "NT", BUS_X - 28, y_chop, text="", lab="above")
    p.wire((BUS_X - 20, y_chop), nt10["2"])
    p.wire(nt10["1"], (BUS_X - 36, y_chop))
    p.label((BUS_X - 36, y_chop), "CHOP_GND", "left")
    p.note(BUS_X - 36, y_chop + 2.4, "Bezugsmasse der analogen Chopper-Steuerung", 1.5, anchor="end", color=GREY_TXT)
    p.note(BUS_X - 19, y_chop + 8.6, "Bremschopper, Source Q40", 1.5, color=GREY_TXT)

    # ---------------- rechte Zweige: Wandler-Rückleiter und Logikmasse
    for ref, net, y, txt, heavy in right:
        nt = p.add(ref, "NT", BUS_X + 14, y, rot=180, text="", lab="above")
        p.wire((BUS_X, y), nt["2"], heavy=heavy)
        p.wire(nt["1"], (BUS_X + 26, y), heavy=heavy)
        p.label((BUS_X + 26, y), net, "right")
        p.note(BUS_X + 26, y + 2.4, txt, 1.5, color=GREY_TXT)

    # ---------------- Schienenkontakt zur Rückleiterschiene BB7
    p.add("BC15", "BC", BUS_X, y_bc, rot=180, lab="right", text="→ BB7 (Rückleiterschiene)")

    # ---------------- Gruppen und Funktion
    p.frame(BUS_X - 56, 17, BUS_X - 3, 82, "Motion-Bus: Hochstrom-Rückleiter")
    p.frame(BUS_X + 3, 17, BUS_X + 48, 66, "Wandler und Logik")

    p.note(110, 74, "Funktion", 2.0, bold=True, color="#111")
    p.note(110, 77, "Sternpunkt der Platine: Jeder Minus-Rückleiter läuft als eigenes Netz\n"
                    "bis zu seiner Netzbrücke (NT1–NT9) und trifft erst hier auf BATT_N.\n"
                    "So fließt kein Laststrom (Arme, Fahrantrieb, Lift, Chopper, Wandler,\n"
                    "LED-Streifen) über die Logikmasse oder durch Mess- und Kelvinbereiche.\n"
                    "NT10 verbindet die analoge Chopper-Masse CHOP_GND lokal an der\n"
                    "Q40-Source mit CHOPPER_N; erst NT7 führt CHOPPER_N zum Stern.\n"
                    "BC15 ist der Klemmkontakt zur Rückleiterschiene BB7, die BATT_N\n"
                    "zum Akku-Minus J2 führt. Rot: Hochstrom-Rückleiter.", 1.6, color="#333")
