"""Seite 3: Motion-Gate – Shunt RSH2, Q7–Q10, TPS48110 (U2), SYS-Unterspannungsmelder U5, Q11, IMON-Teiler."""
NUMBER = 3
TITLE = "Motion-Gate"


def draw(p):
    # ---------------- Leistungsteil: SYS_BUS_P -> RSH2 -> MOTION_SENSED_P -> Q7/Q8 -> MOTION_COMMON <- Q9/Q10 -> MOTION_BUS_P
    rsh = p.add("RSH2", "SHUNT", 14, 13)
    p.label((11, 13), "SYS_BUS_P", "left")
    p.wire((11, 13), rsh["FORCE_P"], heavy=True)

    gx = [38, 50, 70, 82]
    q = [p.add(f"Q{i + 7}", "NMOS", x, 20, body_diode=True, text="", lab=(1.0, -2.6)) for i, x in enumerate(gx)]
    rg = [p.add(f"R{i + 7}", "R", x - 6, 20) for i, x in enumerate(gx)]
    rgs = [p.add(f"R{i + 17}", "R", x - 1, 22, rot=90, lab="left") for i, x in enumerate(gx)]
    for i in range(4):
        p.wire(rg[i]["2"], (gx[i] - 1, 20), q[i]["G"])
        p.wire((gx[i] - 1, 20), rgs[i]["1"])
        p.wire(rgs[i]["2"], (gx[i] - 1, 27))
    # Drain-Schiene Eingang (MOTION_SENSED_P)
    p.wire(rsh["FORCE_N"], (27, 13), (41, 13), (46, 13), (53, 13), heavy=True)
    for i in range(2):
        p.wire(q[i]["D"], (gx[i] + 3, 13), heavy=True)
    # Drain-Schiene Ausgang (MOTION_BUS_P)
    p.wire((73, 13), (85, 13), (98, 13), heavy=True)
    for i in range(2, 4):
        p.wire(q[i]["D"], (gx[i] + 3, 13), heavy=True)
    p.label((98, 13), "MOTION_BUS_P", "right")
    # gemeinsame Source MOTION_COMMON
    p.wire((37, 27), (41, 27), (49, 27), (53, 27), (69, 27), (73, 27), (81, 27), (85, 27), (90, 27), heavy=True)
    p.wire((90, 27), (94, 27))
    p.label((94, 27), "MOTION_COMMON", "right")
    for i in range(4):
        p.wire(q[i]["S"], (gx[i] + 3, 27), heavy=True)
    p.note(22, 33.5, "Q7–Q10: PSMN1R4-100ASEJ, 100 V, je 1,36 mΩ (25 °C)", 1.5)
    p.note(29, 14.4, "MOTION_SENSED_P", 1.2)
    p.note(45, 30.1, "MOTION_GATE_DRIVE", 1.2)

    # ---------------- TPS48110 (U2)
    u2 = p.ic("U2", 50, 47, w=38,
              top=["VS", None, "PU", None, "PD", None, None, None, "SRC", None, None, "BST"],
              left=["CS-", None, "CS+", None, "ISCP", None, None, None, None, "INP"],
              right=["FLT_T_N", None, "FLT_I_N", None, "IMON", None, None, None, None, "DIODE"],
              bottom=[None, "EN_UVLO", None, None, "OV", "GND", None, "NC", None, None, "IWRN", None, None, None, None,
                      "TMR"],
              text="TPS48110AQDGXRQ1 · Motion-Gate-Treiber", lab=(-8, -1))
    # Gate-Ansteuerung: alle Gatewiderstände an MOTION_GATE_DRIVE (PD direkt, PU über R34)
    for i in range(4):
        p.wire(rg[i]["1"], (gx[i] - 6, 31))
    p.wire((30, 31), (32, 31), (44, 31), (56, 31), (60, 31), (64, 31), (76, 31))
    p.label((30, 31), "MOTION_GATE_DRIVE", "left")
    r34 = p.add("R34", "R", 56, 42, rot=270, lab="right")
    p.wire(u2["PU"], r34["1"])
    p.wire(r34["2"], (56, 31))
    p.wire(u2["PD"], (60, 31))
    # Ladungspumpe BST–SRC (C9 ∥ C29)
    c9 = p.add("C9", "C", 80, 40, rot=270, lab="left")
    c29 = p.add("C29", "C", 85, 40, rot=270, lab="right")
    p.wire(u2["BST"], (74, 40), c9["1"])
    p.wire(c9["1"], c29["1"])
    p.wire((90, 27), (90, 30), (90, 36), c29["2"])
    p.wire(c29["2"], c9["2"])
    p.wire(c9["2"], (68, 36), u2["SRC"])
    tp9 = p.add("TP9", "TP", 92, 30, rot=90, lab="right")
    p.wire((90, 30), tp9["1"])
    # Versorgung VS
    r418 = p.add("R418", "R", 42, 38)
    p.wire(u2["VS"], (52, 38), (48, 38), r418["2"])
    p.wire((40, 38), r418["1"])
    p.label((40, 38), "SYS_BUS_P", "left")
    c8 = p.add("C8", "C", 48, 38, rot=90, lab="right")
    p.gnd(c8["2"], "BATT_N")

    # ---------------- Strommessung: Kelvin-Abgriffe RSH2 und Filter
    p.wire(rsh["SENSE_N"], (19, 41), (19, 49), (26, 49), (40, 49), u2["CS-"])
    p.wire(rsh["SENSE_P"], (17, 41), (17, 53), (17, 57))
    r30 = p.add("R30", "R", 30, 53)
    p.wire((17, 53), r30["1"])
    p.wire(r30["2"], (40, 53), u2["CS+"])
    p.add("C11", "C", 40, 53, rot=270, lab="right")
    r32 = p.add("R32", "R", 30, 57)
    p.wire((17, 57), r32["1"])
    p.wire(r32["2"], (44, 57), u2["ISCP"])
    c12 = p.add("C12", "C", 44, 57, rot=90, lab="right")
    p.label(c12["2"], "MOTION_KELVIN_N", "left")
    p.note(32, 59.2, "Kurzschluss ≈ 100 A", 1.3, anchor="middle")
    p.wire((26, 49), (26, 46))
    p.label((26, 46), "MOTION_KELVIN_N", "up")
    tp7 = p.add("TP7", "TP", 15, 41, rot=270, lab="left")
    tp8 = p.add("TP8", "TP", 21, 41, rot=90, lab="right")
    p.wire((17, 41), tp7["1"])
    p.wire((19, 41), tp8["1"])

    # ---------------- Freigabe INP, Unterspannung EN/UVLO
    p.wire(u2["INP"], (38, 67), (34, 67))
    p.label((34, 67), "MOTION_GATE_EN", "left")
    r39 = p.add("R39", "R", 38, 67, rot=90, lab="right")
    p.gnd(r39["2"], "BATT_N")
    p.wire(u2["EN_UVLO"], (54, 79))
    r36 = p.add("R36", "R", 54, 79, rot=90)
    p.gnd(r36["2"], "BATT_N")
    r35 = p.add("R35", "R", 46, 79)
    p.wire(r35["2"], (54, 79), (58, 79))
    c406 = p.add("C406", "C", 58, 79, rot=90, lab="right")
    p.gnd(c406["2"], "BATT_N")
    p.label(r35["1"], "SYS_BUS_P", "left")
    p.note(38, 81.6, "EN/UVLO: ein 27,9 V, aus 26,2 V", 1.3)
    # OV bewusst auf Masse, GND, NC
    p.wire(u2["OV"], (60, 73), (62, 73))
    p.wire(u2["GND"], (62, 73), (62, 75))
    p.gnd((62, 75), "BATT_N")
    p.nc(u2["NC"])
    # Überstromschwelle IWRN, Fehlerzeit TMR
    r31 = p.add("R31", "R", 72, 72, rot=90, lab="right")
    p.wire(u2["IWRN"], r31["1"])
    p.gnd(r31["2"], "BATT_N")
    p.note(72.9, 76.0, "≈ 60 A", 1.3)
    p.wire(u2["TMR"], (82, 73))
    c10 = p.add("C10", "C", 82, 73, rot=90, lab="left")
    p.gnd(c10["2"], "BATT_N")
    p.note(80.6, 76.9, "0,12–0,23 s", 1.3, anchor="end")
    r33 = p.add("R33", "R", 86, 73, rot=90, lab="right")
    p.wire((82, 73), r33["1"])
    p.wire(r33["1"], (90, 73))
    p.gnd(r33["2"], "BATT_N")
    tp24 = p.add("TP24", "TP", 90, 74, rot=180, lab="right")
    p.wire((90, 73), tp24["1"])

    # ---------------- Fehlerausgänge (FLT_I_N und U5 bilden ein Wired-OR auf MOTION_FLT_N)
    p.wire(u2["FLT_T_N"], (94, 49))
    p.label((94, 49), "MOTION_TEMP_FLT_N", "right")
    p.wire(u2["FLT_I_N"], (153, 53))
    p.label((153, 53), "MOTION_FLT_N", "right")

    # ---------------- IMON: Last 10 k und Teiler 20 k / 10 k zum ADC
    p.wire(u2["IMON"], (94, 57))
    r59 = p.add("R59", "R", 94, 57, rot=90, lab="right")
    p.gnd(r59["2"], "BATT_N")
    r60 = p.add("R60", "R", 96, 57)
    p.wire((94, 57), r60["1"])
    p.wire(r60["2"], (104, 57), (109, 57), (115, 57), (118, 57))
    r61 = p.add("R61", "R", 104, 57, rot=90, lab="right")
    p.gnd(r61["2"], "BATT_N")
    c28 = p.add("C28", "C", 109, 57, rot=90, lab="right")
    p.gnd(c28["2"], "BATT_N")
    tp25 = p.add("TP25", "TP", 115, 58, rot=180, lab="right")
    p.wire((115, 57), tp25["1"])
    p.label((118, 57), "MOTION_IMON_INPUT", "right")

    # ---------------- Temperaturfühler Q11 (Basis und Kollektor an DIODE)
    p.wire(u2["DIODE"], (96, 67), (100, 67), (103, 67))
    c13 = p.add("C13", "C", 96, 67, rot=90, lab="left")
    p.gnd(c13["2"], "BATT_N")
    q11 = p.add("Q11", "NPN", 100, 71, text="MMBT3904", lab="right")
    p.wire((100, 67), q11["B"])
    p.wire((103, 67), q11["C"])
    p.gnd(q11["E"], "BATT_N")

    # ---------------- U5: unabhängiger SYS-Unterspannungsmelder (Logikmasse)
    p.frame(106, 73, 160, 102, "SYS-Unterspannung, unabhängig (U5)")
    p.note(107, 76.5, "Schwelle ≈ 29,3 V (Referenz 1,242 V); A3: Filter R416/C401, 0,13–0,2 s\n"
                      "Open-Drain-Ausgang, Wired-OR mit U2 FLT_I_N", 1.3)
    u5 = p.ic("U5", 136, 83, w=10, left=["IN+", None, "IN-", "REF"], right=[None, None, "OUT_OD"],
              top=["VCC"], bottom=["GND"], text="TLV3011B", lab=(6, 5))
    r62 = p.add("R62", "R", 114, 85)
    p.label(r62["1"], "SYS_BUS_P", "left")
    r63 = p.add("R63", "R", 120, 85, rot=90, lab="left")
    c401 = p.add("C401", "C", 124, 85, rot=90, lab="right")
    r416 = p.add("R416", "R", 127, 85)
    p.wire(r62["2"], (120, 85), (124, 85), r416["1"])
    p.wire(r416["2"], u5["IN+"])
    p.wire(r63["2"], (122, 89), c401["2"])
    p.gnd((122, 89), "LOGIC_GND")
    p.wire(u5["IN-"], (132, 89), (132, 91), u5["REF"])
    c31 = p.add("C31", "C", 132, 93, rot=90, lab="left")
    p.wire((132, 91), c31["1"])
    p.gnd(c31["2"], "LOGIC_GND")
    p.gnd(u5["GND"], "LOGIC_GND")
    p.wire(u5["VCC"], (138, 78), (138, 76))
    p.supply((138, 76), "V3V3")
    c30 = p.add("C30", "C", 150, 78, rot=90, lab="left")
    p.wire((138, 78), c30["1"])
    p.gnd(c30["2"], "LOGIC_GND")
    p.wire(u5["OUT_OD"], (153, 89), (153, 53))

    # ---------------- A3: Einschaltrampe und Schutz der Gate-Leitung
    p.frame(108, 34, 150, 51, "A3: Einschaltrampe und Gate-Schutz")
    c400 = p.add("C400", "C", 124, 40)
    r400 = p.add("R400", "R", 130, 40)
    p.wire((120, 40), (122, 40), c400["1"])
    p.label((120, 40), "MOTION_GATE_DRIVE", "left")
    p.wire(c400["2"], r400["1"])
    p.wire(r400["2"], (137, 40), (137, 42))
    p.gnd((137, 42), "BATT_N")
    d415 = p.add("D415", "DZ", 130, 46, rot=180, lab="below")
    p.wire((122, 40), (122, 46), d415["K"])
    p.wire(d415["A"], (133, 46))
    p.label((133, 46), "MOTION_COMMON", "right")

    # ---------------- Funktion
    p.note(110, 19, "Funktion", 2.0, bold=True, color="#111")
    p.note(110, 22, "Das Motion-Gate schaltet den Motorbus MOTION_BUS_P (Arme, Fahr-\n"
                    "antrieb, Lift, Bremschopper) vom Systembus. RSH2 misst den Strom\n"
                    "(Kelvin-Abgriff, Filter R30/C11 und R32/C12). Q7/Q8 und Q9/Q10 sind\n"
                    "gegeneinander geschaltete MOSFET-Paare mit gemeinsamer Source.\n"
                    "U2 schaltet über PU und R34 = 180 kΩ langsam ein und über PD direkt\n"
                    "ab. Überstrom ≈ 60 A (R31), Kurzschluss ≈ 100 A (R32), Unterspannung\n"
                    "EN/UVLO 27,9 V ein / 26,2 V aus; OV bewusst auf Masse.\n"
                    "Freigabe über MOTION_GATE_EN; FLT_I/FLT_T gehen an das Motion-Latch.\n"
                    "U5 zieht MOTION_FLT_N bei SYS < 29,3 V unabhängig auf Low, damit\n"
                    "auch diese Unterspannung gespeichert wird. Q11: Übertemperatur\n"
                    "≈ 150 °C. IMON-Teiler R59–R61: 11,25 mV/A, am ADC mit R258 10,465 mV/A.\n"
                    "Neu in A3: C400/R400 verlängern die Einschaltrampe, D415 begrenzt die\n"
                    "Gate-Source-Spannung auf 15 V. R418 und C8 entkoppeln VS. C406 und der\n"
                    "Filter R416/C401 verzögern die beiden Unterspannungsabschaltungen.", 1.6, color="#333")
