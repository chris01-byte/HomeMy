"""Seite 2: Batterieeingang, Hauptshunt und Hauptschalter (LM74930, Q1–Q6)."""
NUMBER = 2
TITLE = "Batterieeingang und Hauptschalter"


def draw(p):
    # ---------------- Eingang: J1/J2, Eingangs-TVS, Hauptshunt
    j1 = p.conn("J1", 3, 11, side="right", text="Akku +")
    j2 = p.conn("J2", 3, 24, side="right", text="Akku −")
    d1 = p.add("D1", "TVS2", 11, 13, rot=90, lab="right")
    tp1 = p.add("TP1", "TP", 13, 11, lab="right")
    rsh = p.add("RSH1", "SHUNT", 16, 13)
    p.wire(j1["BATT_FUSED_P"], (11, 13), (13, 13), rsh["FORCE_P"], heavy=True)
    p.wire((13, 13), tp1["1"])
    p.gnd(d1["TVS_B"], "BATT_N")
    p.wire(j2["BATT_N"], (11, 26), (13, 26), heavy=True)
    p.gnd((11, 26), "BATT_N")
    tp15 = p.add("TP15", "TP", 13, 26, lab="right")
    _ = tp15

    # ---------------- Leistungsteil: BATT_SENSED_P -> Q1..Q3 -> MAIN_COMMON <- Q4..Q6 -> SYS_BUS_P
    gx = [36, 48, 60, 78, 90, 102]
    q = [p.add(f"Q{i + 1}", "NMOS", x, 20, body_diode=True, text="", lab=(1.0, -2.6)) for i, x in enumerate(gx)]
    rg = [p.add(f"R{i + 1}", "R", x - 6, 20) for i, x in enumerate(gx)]
    rgs = [p.add(f"R{i + 11}", "R", x - 1, 22, rot=90, lab="left") for i, x in enumerate(gx)]
    for i in range(6):
        p.wire(rg[i]["2"], (gx[i] - 1, 20), q[i]["G"])
        p.wire((gx[i] - 1, 20), rgs[i]["1"])
        p.wire(rgs[i]["2"], (gx[i] - 1, 27))
    # Sammelschienen
    bs = [rsh["FORCE_N"], (26, 13), (28, 13), (33, 13), (39, 13), (44, 13), (51, 13), (56, 13), (63, 13)]
    p.wire(*bs, heavy=True)
    for i in range(3):
        p.wire(q[i]["D"], (gx[i] + 3, 13), heavy=True)
    p.wire((81, 13), (88, 13), (93, 13), (100, 13), (105, 13), (110, 13), (114, 13), (118, 13), (124, 13), (130, 13), (136, 13), (142, 13), heavy=True)
    for i in range(3, 6):
        p.wire(q[i]["D"], (gx[i] + 3, 13), heavy=True)
    mc = [(35, 27), (39, 27), (47, 27), (51, 27), (59, 27), (63, 27), (66, 27), (75, 27), (77, 27), (81, 27),
          (89, 27), (93, 27), (99, 27), (101, 27), (105, 27)]
    p.wire(*mc, heavy=True)
    for i in range(6):
        p.wire(q[i]["S"], (gx[i] + 3, 27), heavy=True)
    p.note(39, 33.5, "Q1–Q6: PSMN1R0-100ASFJ, 100 V, je 0,99 mΩ (25 °C)", 1.5)
    # Messpunkte, TVS und (A3) Schottky-Diode und Stützkondensatoren am Systembus
    tp2 = p.add("TP2", "TP", 33, 11, lab="right")
    p.wire((33, 13), tp2["1"])
    p.wire((26, 13), (26, 9))
    p.label((26, 9), "BATT_SENSED_P", "up")
    tp5 = p.add("TP5", "TP", 75, 29, rot=180, lab="right")
    p.wire((75, 27), tp5["1"])
    d2 = p.add("D2", "TVS2", 110, 13, rot=90, lab="right")
    p.gnd(d2["TVS_B"], "BATT_N")
    tp6 = p.add("TP6", "TP", 114, 11, lab="right")
    p.wire((114, 13), tp6["1"])
    d404 = p.add("D404", "DS", 118, 17, rot=270, lab="right")
    p.gnd(d404["A"], "BATT_N")
    for ref, x in (("C408", 124), ("C409", 130), ("C410", 136)):
        c = p.add(ref, "C", x, 13, rot=90, lab="right")
        p.gnd(c["2"], "BATT_N")
    p.label((142, 13), "SYS_BUS_P", "right")

    # ---------------- Steuerung LM74930
    u1 = p.ic("U1", 58, 46, w=26,
              top=["HGATE", None, None, "A", None, "OUT", None, None, "DGATE", None, None, "C"],
              left=["VS", None, "CAP", None, "CS-", None, "CS+", None, "ISCP"],
              right=["EN", "MODE", None, "FLT_N", None, "ILIM", None, None, "TMR", None, None, "GND", "OVCLAMP",
                     None, "SW", "IMON", "NC", "EP_FLOAT"],
              bottom=[None, "UVLO", None, None, None, None, "OV"], lab=(-5, -6))
    # Gate-Ansteuerung
    for i in range(3):
        p.wire(rg[i]["1"], (gx[i] - 6, 31))
    p.wire((30, 31), (42, 31), (54, 31), (60, 31))
    p.wire((60, 31), u1["HGATE"])
    for i in range(3, 6):
        p.wire(rg[i]["1"], (gx[i] - 6, 33))
    p.wire((72, 33), (76, 33), (84, 33), (96, 33))
    p.wire((76, 33), u1["DGATE"])
    p.wire(u1["A"], (66, 40))
    p.wire(u1["OUT"], (70, 40), (66, 40))
    p.wire((66, 40), (66, 27))
    p.wire(u1["C"], (82, 38))
    p.label((82, 38), "SYS_BUS_P", "right")
    # Versorgung VS und Ladungspumpe
    p.wire((28, 13), (28, 40), (28, 48), (50, 48), (56, 48))
    c1 = p.add("C1", "C", 30, 40, rot=90)
    p.wire((28, 40), c1["1"])
    p.gnd(c1["2"], "BATT_N")
    c2 = p.add("C2", "C", 54, 52, rot=180)
    p.wire(u1["CAP"], c2["1"])
    p.wire(c2["2"], (50, 48))
    # Strommessung: Kelvin-Leitungen und Filter
    p.wire(rsh["SENSE_N"], (21, 56), (24, 56), (44, 56), (48, 56), u1["CS-"])
    p.wire(rsh["SENSE_P"], (19, 60), (19, 64), (19, 67), (19, 70))
    r21 = p.add("R21", "R", 40, 60)
    p.wire((19, 60), r21["1"])
    p.wire(r21["2"], (48, 60), u1["CS+"])
    c4 = p.add("C4", "C", 48, 60, rot=270, lab="right")
    r23 = p.add("R23", "R", 40, 64)
    p.wire((19, 64), r23["1"])
    p.wire(r23["2"], (52, 64), u1["ISCP"])
    c5 = p.add("C5", "C", 52, 64, rot=90, lab="right")
    p.label(c5["2"], "MAIN_KELVIN_N", "left")
    p.wire((24, 56), (24, 52))
    p.label((24, 52), "MAIN_KELVIN_N", "right")
    tp4 = p.add("TP4", "TP", 44, 54, lab="right")
    p.wire((44, 56), tp4["1"])
    p.label((19, 70), "MAIN_KELVIN_P", "down")
    tp3 = p.add("TP3", "TP", 17, 67, rot=270, lab="left")
    p.wire((19, 67), tp3["1"])
    _ = (tp3,)

    # ---------------- Freigabe, Fehler, Strombegrenzung, Timer
    p.wire(u1["MODE"], (89, 50), (89, 48))
    r417 = p.add("R417", "R", 111, 48, rot=180)
    p.wire(u1["EN"], (89, 48), (104, 48), r417["2"])
    p.wire(r417["1"], (114, 48), (118, 48))
    p.label((118, 48), "AON_WAKE_EN", "right")
    tp18 = p.add("TP18", "TP", 114, 46, lab="right")
    p.wire((114, 48), tp18["1"])
    r29 = p.add("R29", "R", 104, 48, rot=90)
    p.gnd(r29["2"], "BATT_N")
    p.wire(u1["FLT_N"], (89, 54))
    p.label((89, 54), "MAIN_FAULT_N", "right")
    r22 = p.add("R22", "R", 88, 58)
    r64 = p.add("R64", "R", 94, 58)
    p.wire(u1["ILIM"], r22["1"])
    p.wire(r22["2"], r64["1"])
    p.gnd(r64["2"], "BATT_N")
    p.wire(u1["TMR"], (100, 64), (104, 64), (108, 64))
    c3 = p.add("C3", "C", 100, 64, rot=90, lab="right")
    tp20 = p.add("TP20", "TP", 104, 66, rot=180, lab="right")
    p.wire((104, 64), tp20["1"])
    r24 = p.add("R24", "R", 108, 64, rot=90)
    p.gnd(c3["2"], "BATT_N")
    p.gnd(r24["2"], "BATT_N")
    p.wire(u1["GND"], (89, 70), (89, 72), (89, 74))
    p.wire(u1["OVCLAMP"], (89, 72))
    p.gnd((89, 74), "BATT_N")
    for r in ("SW", "IMON", "NC", "EP_FLOAT"):
        p.nc(u1[r])

    p.note(117, 26, "Funktion", 2.0, bold=True, color="#111")
    p.note(117, 29, "Der Akku (J1/J2, extern mit 60 A abgesichert) speist über den\n"
                    "Hauptshunt RSH1 den Knoten BATT_SENSED_P. Q1–Q3 und Q4–Q6 sind\n"
                    "gegeneinander geschaltete MOSFET-Bänke mit gemeinsamer Source\n"
                    "(MAIN_COMMON): Q1–Q3 (HGATE) schalten ab, Q4–Q6 (DGATE) arbeiten\n"
                    "als ideale Diode und sperren Rückstrom in den Akku.\n"
                    "U1 misst den Strom am Shunt (Kelvin-Abgriff, Filter R21/C4 und\n"
                    "R23/C5), überwacht Unter-/Überspannung (Teiler R25/R26, R27/R28)\n"
                    "und schaltet bei Fehlern ab (Zeitglied C3/R24, Latch-Betrieb).\n"
                    "Ein-/Ausschalten über AON_WAKE_EN (Seite 8), Fehlermeldung\n"
                    "über MAIN_FAULT_N. Rote Linien: Hochstrompfad.\n"
                    "Neu in A3: D404 leitet negative Spitzen am Systembus ab, C408–C410\n"
                    "stützen ihn. R417 trennt den Freigabeeingang (MAIN_EN) von AON_WAKE_EN,\n"
                    "C6 verzögert die Unterspannungsabschaltung auf rund 0,5 s.", 1.6, color="#333")

    # ---------------- Unter-/Überspannungsteiler
    p.wire(u1["UVLO"], (62, 88), (62, 90))
    r26 = p.add("R26", "R", 62, 90, rot=90)
    p.gnd(r26["2"], "BATT_N")
    p.wire((62, 88), (58, 88), (58, 90))
    c6 = p.add("C6", "C", 58, 90, rot=90, lab="left")
    p.gnd(c6["2"], "BATT_N")
    r25 = p.add("R25", "R", 50, 88)
    p.wire((58, 88), r25["2"])
    p.label(r25["1"], "BATT_SENSED_P", "left")
    p.wire(u1["OV"], (72, 88), (72, 90))
    r28 = p.add("R28", "R", 72, 90, rot=90, lab="left")
    p.gnd(r28["2"], "BATT_N")
    p.wire((72, 88), (76, 88), (76, 90))
    c7 = p.add("C7", "C", 76, 90, rot=90)
    p.gnd(c7["2"], "BATT_N")
    r27 = p.add("R27", "R", 84, 88, rot=180, lab="below")
    p.wire((76, 88), r27["2"])
    p.label(r27["1"], "BATT_SENSED_P", "right")
