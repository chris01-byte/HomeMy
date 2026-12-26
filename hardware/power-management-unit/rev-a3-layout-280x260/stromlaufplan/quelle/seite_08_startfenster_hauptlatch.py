"""Seite 8: Startfenster (U21), Selbsthaltung (U22, KILL), Hauptfehler-Latch U23 mit Erfassungslogik
(U24, U53, U55–U58, U62, U63), Hauptfreigabe U25 -> AON_WAKE_EN."""
NUMBER = 8
TITLE = "Startfenster, Selbsthaltung und Hauptfehler-Latch"

GND = "LOGIC_GND"
AON = "AON_3V3"
SIG = "#1d3d7a"     # Farbe der Signalnamen an internen Leitungen


def _tw(s, size=1.45):
    return len(s) * size * 0.56 / 2.54


def lab_at(u, x, y):
    """Beschriftung (Ref fett, darunter Text) linksbündig, erste Zeile bei (x, y)."""
    x0, y0, x1, y1 = u.body
    u.lab = (x - (x0 + x1) / 2, y - (y0 + y1) / 2)


def lab_above(u, text, right=None):
    """Beschriftung links über dem Kasten, rechtsbündig bis x = right (Standard: 3 Einheiten vor rechter Kante)."""
    x0, y0, x1, y1 = u.body
    right = x1 - 3 if right is None else right
    width = max(_tw(text), _tw("U00", 1.7))
    lab_at(u, right - width, y0 - 1.7)


def dec(p, u, cref, side="right", pin="VCC", rail=AON, up=4, lab=None):
    """Abblockkondensator am Versorgungspin oben: Abzweig mit Versorgungssymbol, C daneben, Masse unten."""
    v = u[pin]
    x0, y0, x1, y1 = u.body
    yt = v.y - (up - 2)
    xc = x1 + 3 if side == "right" else x0 - 3
    p.wire(v, (v.x, yt), (xc, yt))
    p.supply((v.x, yt), rail)
    c = p.add(cref, "C", xc, yt, rot=90, lab=lab or ("right" if side == "right" else "left"))
    p.gnd(c["2"], GND)
    return c


def sig(p, x, y, name):
    """Name einer seiteninternen Leitung (nur Beschriftung)."""
    p.note(x, y, name, 1.3, color=SIG)


def gate1(p, ref, x0, y0, text, w=10):
    """Gatter mit einem Eingang (LVC1G14/LVC1G17): A links, Y rechts, NC/GND unten, VCC oben."""
    u = p.ic(ref, x0, y0, w=w, left=[None, "A", None], right=[None, "Y", None],
             top=[None] * (w // 2 - 2) + ["VCC"], bottom=["NC"] + [None] * (w // 2 - 3) + ["GND"], text=text)
    lab_above(u, text)
    p.nc(u["NC"])
    p.gnd(u["GND"], GND)
    return u


def draw(p):
    # ================================================================ Erfassungsfenster (U62, U63)
    p.frame(3, 3, 84, 27, "Erfassungsfenster nach dem Einschalten")
    r262 = p.add("R262", "R", 11, 16)
    p.label(r262["1"], "WAKE_RAW_EN", "left")
    c254 = p.add("C254", "C", 19, 16, rot=90, lab="left")
    p.gnd(c254["2"], GND)
    u62 = gate1(p, "U62", 26, 12, "SN74LVC1G17 · Schmitt-Puffer")
    p.wire(r262["2"], (19, 16), u62["A"])
    sig(p, 19.6, 14.9, "MAIN_CAPTURE_RC")
    dec(p, u62, "C255")
    u63 = p.ic("U63", 50, 12, w=10, left=["A", "B", "C"], right=[None, "Y", None],
               top=[None, None, None, "VCC"], bottom=[None, None, None, "GND"], text="SN74LVC1G11 · UND")
    lab_above(u63, "SN74LVC1G11 · UND")
    p.label(u63["A"], "WAKE_RAW_EN", "left")
    p.wire(u62["Y"], u63["B"])
    p.label(u63["C"], "AON_RESET_N", "left")
    p.gnd(u63["GND"], GND)
    dec(p, u63, "C256")
    p.note(4.5, 25.4, "Erfassung ab ≈ 1–5,5 ms nach steigender WAKE_RAW_EN-Flanke (R262 · C254 = 4,7 ms)", 1.3)

    # ================================================================ Hauptfehler und Einbruch V3V3
    p.frame(3, 29, 84, 98, "Hauptfehler und Einbruch der geschalteten 3,3 V")
    # MAIN_FAULT_N (Open-Drain FLT des LM74930) mit Pull-up
    r215 = p.add("R215", "R", 16, 34, rot=90, lab="left")
    p.supply(r215["1"], AON)
    tp19 = p.add("TP19", "TP", 20, 38, lab="right")
    u53 = gate1(p, "U53", 26, 36, "SN74LVC1G14 · Schmitt-Inverter")
    p.label((13, 40), "MAIN_FAULT_N", "left")
    p.wire((13, 40), (16, 40), (18, 40), (20, 40), u53["A"])
    c407 = p.add("C407", "C", 18, 40, rot=90, lab="right")     # A3: Filter an MAIN_FAULT_N
    p.gnd(c407["2"], GND)
    p.wire(r215["2"], (16, 40))
    p.wire((20, 40), tp19["1"])
    dec(p, u53, "C227")
    sig(p, 44, 38.9, "MAIN_FAULT_ASSERTED")

    # SW_RESET_N (Supervisor der geschalteten V3V3)
    u55 = p.ic("U55", 26, 58, w=12, left=["D", None, "CLK"], right=[None, "Q", None, "Q_N"],
               top=["PRE_N", None, None, None, "VCC"], bottom=["CLR_N", None, None, None, "GND"],
               text="SN74LVC1G74 · D-Flipflop")
    lab_at(u55, 25, 51.6)
    # D, PRE_N und VCC fest an AON_3V3
    p.wire(u55["D"], (22, 60), (22, 54), (28, 54), (36, 54), (41, 54))
    p.wire(u55["PRE_N"], (28, 54))
    p.wire(u55["VCC"], (36, 54))
    p.supply((36, 54), AON)
    c229 = p.add("C229", "C", 41, 54, rot=90)
    p.gnd(c229["2"], GND)
    p.nc(u55["Q_N"])
    p.gnd(u55["GND"], GND)
    p.wire(u55["CLR_N"], (28, 72))
    p.label((28, 72), "WAKE_RAW_EN", "left")

    # A3: U55 wird nicht mehr direkt von SW_RESET_N getaktet, sondern über U56 und das zweite Gatter von U24
    p.wire(u55["CLK"], (22, 64))
    p.label((22, 64), "SW_POWER_CLK", "left")
    p.label((13, 76), "SW_RESET_N", "left")
    r218 = p.add("R218", "R", 15, 74, rot=270, lab="right")
    p.label(r218["2"], "ESP_CHIP_EN", "left")
    r217 = p.add("R217", "R", 17, 78, rot=90, lab="left")
    p.gnd(r217["2"], GND)
    p.wire((13, 76), (15, 76), (17, 76), (20, 76))
    p.wire((15, 76), r218["1"])
    p.wire((17, 76), r217["1"])
    u56 = gate1(p, "U56", 26, 80, "SN74LVC1G14 · Schmitt-Inverter")
    p.wire((20, 76), (20, 84), u56["A"])
    dec(p, u56, "C230", lab="left")

    u57 = p.ic("U57", 46, 60, w=10, left=["A", "C", "B"], right=[None, "Y", None],
               top=[None, None, None, "VCC"], bottom=[None, None, None, "GND"], text="SN74LVC1G11 · UND")
    lab_above(u57, "SN74LVC1G11 · UND")
    p.wire(u55["Q"], u57["A"])
    p.supply(u57["C"], AON, "left")
    p.wire(u56["Y"], (42, 84), (42, 66), u57["B"])
    p.wire((42, 84), (46, 84))
    p.label((46, 84), "SW_RESET_ASSERTED", "right")       # A3: geht zusätzlich an U24 (2A/2B)
    p.gnd(u57["GND"], GND)
    dec(p, u57, "C231")

    u58 = p.ic("U58", 68, 58, w=10, left=["A", None, "B"], right=[None, "Y", None],
               top=[None, None, None, "VCC"], bottom=[None, None, None, "GND"], text="SN74LVC1G32 · ODER")
    lab_above(u58, "SN74LVC1G32 · ODER")
    p.wire(u53["Y"], (66, 40), u58["A"])
    p.wire(u57["Y"], u58["B"])
    p.gnd(u58["GND"], GND)
    dec(p, u58, "C232", lab="left")
    sig(p, 59.6, 65.8, "SW_BROWNOUT")

    # ================================================================ Startfenster und Selbsthaltung
    p.frame(88, 3, 162, 44, "Startfenster und Selbsthaltung (KILL)")
    u21 = p.ic("U21", 108, 12, w=12, left=["TRIG"], right=[None, "OUT", None],
               top=[None, None, None, "V+"], bottom=["DIV", None, "SET", None, "GND"],
               text="LTC6993-1 · Monoflop ≈ 5 s")
    lab_above(u21, "LTC6993-1 · Monoflop ≈ 5 s", right=115)
    p.label((101, 14), "WAKE_RAW_EN", "left")
    p.wire((101, 14), u21["TRIG"])
    dec(p, u21, "C216", pin="V+")
    p.gnd(u21["GND"], GND)
    r209 = p.add("R209", "R", 103, 18, rot=90, lab="left")
    p.supply(r209["1"], AON)
    r210 = p.add("R210", "R", 103, 24, rot=90, lab="left")
    p.gnd(r210["2"], GND)
    p.wire(u21["DIV"], (103, 22), r210["1"])
    r208 = p.add("R208", "R", 114, 24, rot=90, lab="left")
    p.wire(u21["SET"], r208["1"])
    p.gnd(r208["2"], GND)

    u22 = p.ic("U22", 130, 14, w=10, left=["A", None, "B"], right=[None, "Y", None],
               top=[None, None, None, "VCC"], bottom=[None, None, None, "GND"], text="SN74LVC1G32 · ODER")
    lab_above(u22, "SN74LVC1G32 · ODER")
    p.wire(u21["OUT"], u22["A"])
    sig(p, 122.5, 17.3, "STARTUP_GRANT")
    p.gnd(u22["GND"], GND)
    dec(p, u22, "C217")
    # Haltesignal vom ESP32
    p.label((106, 36), "ESP_MAIN_HOLD", "left")
    tp33 = p.add("TP33", "TP", 108, 34, lab="right")
    r222 = p.add("R222", "R", 111, 36, rot=90)
    p.gnd(r222["2"], GND)
    r211 = p.add("R211", "R", 114, 36, lab="below")
    r212 = p.add("R212", "R", 122, 36, rot=90)
    p.gnd(r212["2"], GND)
    p.wire((106, 36), (108, 36), r222["1"], r211["1"])
    p.wire((108, 36), tp33["1"])
    p.wire(r211["2"], r212["1"], (125, 36), (125, 20), u22["B"])
    sig(p, 125.6, 33.0, "ESP_MAIN_\nHOLD_AON")
    # KILL-Knoten
    r213 = p.add("R213", "R", 145, 18)
    p.wire(u22["Y"], r213["1"])
    r214 = p.add("R214", "R", 152, 20, rot=90)
    p.gnd(r214["2"], GND)
    p.wire(r213["2"], (152, 18), (155, 18))
    p.wire((152, 18), r214["1"])
    p.label((155, 18), "WAKE_KILL", "right")
    # Messpunkte der AON-Versorgung
    tp17 = p.add("TP17", "TP", 146, 34, rot=180, lab="right")
    p.supply(tp17["1"], AON)
    tp16 = p.add("TP16", "TP", 154, 34, lab="right")
    p.gnd(tp16["1"], GND)

    # ================================================================ Hauptfehler-Latch und Hauptfreigabe
    p.frame(88, 47, 162, 84, "Hauptfehler-Latch und Hauptfreigabe")
    u24 = p.ic("U24", 91, 56, w=10, left=["1A", None, "1B"], right=[None, "1Y", None, "2Y"],
               top=[None, None, None, "VCC"], bottom=["2A", "2B", None, "GND"], text="SN74LVC2G00 · NAND")
    lab_above(u24, "SN74LVC2G00 · NAND")
    p.wire(u63["Y"], (86, 16), (86, 58), u24["1A"])
    sig(p, 66, 14.9, "MAIN_CAPTURE_EN")
    p.wire(u58["Y"], u24["1B"])
    # A3: zweites Gatter als Inverter: SW_RESET_ASSERTED -> SW_POWER_CLK (Takt für U55)
    p.wire(u24["2B"], u24["2A"], (93, 73))
    p.label((93, 73), "SW_RESET_ASSERTED", "down")
    p.wire(u24["2Y"], (105, 64))
    p.label((105, 64), "SW_POWER_CLK", "right")
    p.gnd(u24["GND"], GND)
    dec(p, u24, "C219")

    u23 = p.ic("U23", 114, 64, w=12, left=[None, "D", "CLK"], right=[None, "Q", None, None, "Q_N"],
               top=["PRE_N", None, None, None, "VCC"], bottom=["GND", None, None, None, "CLR_N"],
               text="SN74LVC1G74 · D-Flipflop")
    lab_at(u23, 105.5, 64.4)
    p.wire(u24["1Y"], (116, 60), u23["PRE_N"])
    sig(p, 104.6, 61.3, "MAIN_FAULT_SET_N")
    p.wire(u23["D"], (110, 68), (110, 70), (110, 72))
    p.wire(u23["CLK"], (110, 70))
    p.gnd((110, 72), GND)
    p.gnd(u23["GND"], GND)
    p.label(u23["CLR_N"], "WAKE_RAW_EN", "down")
    dec(p, u23, "C218", up=6)
    # Q20 zieht WAKE_KILL bei gesetztem Latch nach Masse
    q20 = p.add("Q20", "NMOS", 134, 64, lab="right", text="BSS138BK")
    p.wire(u23["Q"], (132, 68), (132, 64), q20["G"])
    p.wire(q20["D"], (137, 58))
    p.label((137, 58), "WAKE_KILL", "right")
    p.gnd(q20["S"], GND)
    sig(p, 128.3, 69.4, "MAIN_FAULT_\nLATCHED")

    u25 = p.ic("U25", 140, 70, w=8, left=["A", "B", "C"], right=[None, "Y", None],
               top=[None, None, "VCC"], bottom=[None, None, "GND"], text="SN74LVC1G11 · UND")
    lab_above(u25, "SN74LVC1G11 · UND")
    p.label(u25["A"], "WAKE_RAW_EN", "left")
    p.wire(u23["Q_N"], u25["B"])
    sig(p, 128.6, 73.0, "MAIN_LATCH_OK")
    p.label(u25["C"], "AON_RESET_N", "left")
    p.gnd(u25["GND"], GND)
    dec(p, u25, "C220", up=6)
    r216 = p.add("R216", "R", 152, 76, rot=90)
    p.gnd(r216["2"], GND)
    p.wire(u25["Y"], (152, 74))
    p.wire((152, 74), r216["1"])
    p.label((152, 74), "AON_WAKE_EN", "right")
    _ = (c229,)

    # ================================================================ Funktion
    p.note(89, 87, "Funktion", 2.0, bold=True, color="#111")
    p.note(89, 90, "Startfenster: Jede steigende Flanke von WAKE_RAW_EN startet das nicht nachtriggerbare\n"
                   "Monoflop U21 (≈ 5,0 s; RSET R208 = 120k, Teiler R209/R210 → DIVCODE 7).\n"
                   "U22 hält WAKE_KILL high, solange STARTUP_GRANT oder ESP_MAIN_HOLD anliegt; ohne\n"
                   "Haltesignal schaltet U16 (Seite 7) ab. R222/R212 halten den Haltepfad low, solange der ESP32 nicht treibt.\n"
                   "Hauptfehler-Latch U23 wird gesetzt, wenn nach dem Erfassungsfenster (U62/U63, ≈ 1–5,5 ms)\n"
                   "MAIN_FAULT_N low ist oder SW_RESET_N nach einmal erreichter V3V3 wieder low wird (U55–U58).\n"
                   "Neu in A3: U55 wird über U56 und das zweite Gatter von U24 getaktet (SW_POWER_CLK); C407 filtert MAIN_FAULT_N.\n"
                   "Dann sperrt U25 AON_WAKE_EN und Q20 zieht WAKE_KILL low; nur WAKE_RAW_EN = low löscht es.\n"
                   "AON_WAKE_EN = WAKE_RAW_EN · MAIN_LATCH_OK · AON_RESET_N (EN des LM74930, Seite 2).",
           1.6, color="#333")
