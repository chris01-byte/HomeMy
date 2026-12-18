"""Seite 7: Always-on-Versorgung (U15, U17), Ein/Aus-Taster J20 mit Entprellung, Release-to-Arm-Sperre
(U18/U19), Taster-Controller LTC2954 (U16) und Puffer U64."""
NUMBER = 7
TITLE = "Always-on-Versorgung und Ein/Aus-Taster"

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


def draw(p):
    # ================================================================ Always-on-Versorgung
    p.frame(3, 3, 95, 31, "Always-on-Versorgung AON_3V3 (nur Weck-Logik)")
    p.label((14, 12), "BATT_SENSED_P", "left")
    r200 = p.add("R200", "R", 14, 12, text="4.99k 0,75W")
    r201 = p.add("R201", "R", 20, 12, text="4.99k 0,75W")
    p.wire(r200["2"], r201["1"])
    sig(p, 16.9, 14.3, "AON_FEED_MID")
    c200 = p.add("C200", "C", 26, 12, rot=90, text="100nF 100V")
    p.gnd(c200["2"], GND)
    u15 = p.ic("U15", 31, 10, w=10, left=["IN"], right=["OUT", None, None, "ADJ"],
               bottom=["NC", None, None, "GND"], text="LT3014B · LDO bis 80 V")
    lab_above(u15, "LT3014B · LDO bis 80 V", right=41)
    p.wire(r201["2"], (26, 12), u15["IN"])
    p.nc(u15["NC"])
    p.gnd(u15["GND"], GND)
    # Ausgang, Rückkopplung, Ausgangskondensatoren
    r202 = p.add("R202", "R", 47, 12, rot=90)
    r203 = p.add("R203", "R", 47, 20, rot=90)
    p.wire(u15["OUT"], (47, 12), (52, 12), (57, 12), (62, 12))
    p.wire(r202["2"], (47, 18), r203["1"])
    p.wire(u15["ADJ"], (47, 18))
    sig(p, 43.6, 17.2, "AON_FB")
    p.gnd(r203["2"], GND)
    c201 = p.add("C201", "C", 52, 12, rot=90)
    c210 = p.add("C210", "C", 57, 12, rot=90)
    p.gnd(c201["2"], GND)
    p.gnd(c210["2"], GND)
    p.supply((62, 12), AON)
    p.note(44, 28.5, "AON_3V3 = 1,22 V · (1 + 174k/100k) ≈ 3,34 V", 1.3)
    # AON-Überwachung
    u17 = p.ic("U17", 70, 14, w=10, right=[None, "RESET_N", None], top=[None, None, None, "VDD"],
               bottom=[None, None, None, "GND"], text="TPS3839K33 · Reset < 2,93 V")
    lab_above(u17, "TPS3839K33 · Reset < 2,93 V")
    dec(p, u17, "C212", pin="VDD")
    p.gnd(u17["GND"], GND)
    p.wire(u17["RESET_N"], (86, 18))
    p.label((86, 18), "AON_RESET_N", "right")

    # ================================================================ Funktion
    p.note(100, 6, "Funktion", 2.0, bold=True, color="#111")
    p.note(100, 9, "U15 (LT3014B) speist nur die Weck-Logik: aus BATT_SENSED_P über die\n"
                   "strombegrenzenden Vorwiderstände R200/R201 entsteht AON_3V3 (≈ 3,34 V).\n"
                   "U17 hält AON_RESET_N low, solange AON_3V3 unter ≈ 2,93 V liegt (A3: K33).\n"
                   "Taster J20 (schließt nach LOGIC_GND) wird mit R205/R204/C202 entprellt;\n"
                   "die Schmitt-Inverter U20/U59 liefern PB_PRESSED und PB_RELEASED.\n"
                   "Release-to-Arm: U18 wird erst gesetzt (BUTTON_ARMED), wenn der Taster\n"
                   "nach gültiger AON-Spannung losgelassen ist; erst dann gibt U19 einen\n"
                   "Tastendruck als PB an U16 weiter. Ein beim Anstecken gedrückter Taster\n"
                   "startet daher nichts. U16 (LTC2954-1) gibt EN nach ≈ 174 ms Druck frei\n"
                   "(C203), meldet Tastendrücke über INT an den ESP32 und schaltet nach\n"
                   "≈ 6,5 s Druck (C204) oder bei KILL = low ab. U64 puffert EN zu\n"
                   "WAKE_RAW_EN (Startfenster und Hauptfreigabe auf Seite 8).", 1.6, color="#333")

    # ================================================================ Taster, Entprellung, Release-to-Arm
    p.frame(3, 36, 108, 98, "Ein/Aus-Taster, Entprellung und Release-to-Arm-Sperre")
    j20 = p.conn("J20", 5, 50, side="right", text="Taster")
    # A3: ESD-Diode D407 zwischen den beiden Steckerpins
    d407 = p.add("D407", "ESD", 13, 53, rot=90, lab="right")
    p.wire(j20["LOGIC_GND"], (11, 57), d407["2"])
    p.gnd((11, 57), GND)
    r205 = p.add("R205", "R", 14, 52)
    p.wire(j20["PB_CONNECTOR"], (13, 52), r205["1"])
    p.wire((13, 52), d407["1"])
    r204 = p.add("R204", "R", 22, 44, rot=90)
    p.supply(r204["1"], AON)
    c202 = p.add("C202", "C", 26, 52, rot=90)
    p.gnd(c202["2"], GND)
    u20 = p.ic("U20", 33, 48, w=10, left=[None, "A", None], right=[None, "Y", None],
               top=[None, None, None, "VCC"], bottom=["NC", None, None, "GND"],
               text="SN74LVC1G14 · Schmitt-Inverter")
    lab_above(u20, "SN74LVC1G14 · Schmitt-Inverter")
    p.wire(r205["2"], (22, 52), (26, 52), u20["A"])
    p.wire(r204["2"], (22, 52))
    sig(p, 27.4, 50.9, "PB_RAW_N")
    p.nc(u20["NC"])
    p.gnd(u20["GND"], GND)
    dec(p, u20, "C215")
    # PB_PRESSED verzweigt zu U59 und U19 (2A)
    u59 = p.ic("U59", 53, 62, w=10, left=[None, "A", None], right=[None, "Y", None],
               top=[None, None, None, "VCC"], bottom=["NC", None, None, "GND"],
               text="SN74LVC1G14 · Schmitt-Inverter")
    lab_above(u59, "SN74LVC1G14 · Schmitt-Inverter")
    p.wire(u20["Y"], (49, 52), (74, 52))
    p.wire((49, 52), (49, 66), u59["A"])
    sig(p, 60, 50.9, "PB_PRESSED")
    p.nc(u59["NC"])
    p.gnd(u59["GND"], GND)
    dec(p, u59, "C233")
    sig(p, 66.2, 67.6, "PB_RELEASED")

    u19 = p.ic("U19", 76, 50, w=10, left=["2A", None, "2B", None, None, None, None, "1A", None, "1B"],
               right=[None, "2Y", None, None, None, None, None, None, "1Y"],
               top=[None, None, None, "VCC"], bottom=[None, None, None, "GND"],
               text="SN74LVC2G00 · 2× NAND")
    lab_above(u19, "SN74LVC2G00 · 2× NAND")
    p.wire(u59["Y"], u19["1A"])
    p.label(u19["2B"], "BUTTON_ARMED", "left")
    p.label(u19["1B"], "AON_RESET_N", "left")
    p.gnd(u19["GND"], GND)
    dec(p, u19, "C214")

    u18 = p.ic("U18", 86, 80, w=12, left=[None, "D", "CLK"], right=[None, "Q", None, "Q_N"],
               top=["PRE_N", None, None, None, "VCC"], bottom=["GND", None, None, None, "CLR_N"],
               text="SN74LVC1G74 · D-Flipflop")
    lab_at(u18, 85.4 - _tw("SN74LVC1G74 · D-Flipflop"), 79.6)
    p.wire(u19["1Y"], u18["PRE_N"])
    sig(p, 88.6, 72.5, "BUTTON_ARM_SET_N")
    p.wire(u18["D"], (82, 84), (82, 86), (82, 88))
    p.wire(u18["CLK"], (82, 86))
    p.gnd((82, 88), GND)
    p.label(u18["CLR_N"], "AON_RESET_N", "down")
    p.gnd(u18["GND"], GND)
    p.nc(u18["Q_N"])
    p.label(u18["Q"], "BUTTON_ARMED", "right")
    dec(p, u18, "C213", up=6)

    # ================================================================ LTC2954 und Puffer
    p.frame(109, 36, 162, 98, "Taster-Controller LTC2954 und Puffer")
    u16 = p.ic("U16", 118, 50, w=12, left=[None, "PB", None, None, None, None, None, "KILL"],
               right=[None, "EN", None, None, None, None, None, "INT"],
               top=["VIN"], bottom=["ONT", None, "PDT", None, "GND"],
               text="LTC2954-1 · Taster-Controller")
    lab_at(u16, 122, 48.3)
    p.wire(u19["2Y"], u16["PB"])
    sig(p, 96, 52.9, "PB_LTC_N")
    p.label(u16["KILL"], "WAKE_KILL", "left")
    p.label(u16["INT"], "BUTTON_INT_N", "right")
    dec(p, u16, "C211", pin="VIN", side="left")
    c203 = p.add("C203", "C", 120, 73, rot=90, lab="left")
    c204 = p.add("C204", "C", 124, 73, rot=90)
    p.wire(u16["ONT"], c203["1"])
    p.wire(u16["PDT"], c204["1"])
    p.gnd(c203["2"], GND)
    p.gnd(c204["2"], GND)
    p.gnd(u16["GND"], GND)
    p.note(114, 83, "C203: Einschaltverzögerung ≈ 174 ms\nC204: Zwangs-Aus nach ≈ 6,5 s", 1.3)
    # EN (open drain) mit Pull-up/Pull-down, Puffer U64
    r206 = p.add("R206", "R", 135, 46, rot=90)
    p.supply(r206["1"], AON)
    r207 = p.add("R207", "R", 138, 56, rot=90)
    p.gnd(r207["2"], GND)
    u64 = p.ic("U64", 143, 50, w=8, left=[None, "A", None], right=[None, "Y", None],
               top=[None, None, "VCC"], bottom=["NC", None, "GND"],
               text="SN74LVC1G17 · Schmitt-Puffer")
    lab_above(u64, "SN74LVC1G17 · Schmitt-Puffer")
    p.wire(u16["EN"], (135, 54), (138, 54), u64["A"])
    p.wire(r206["2"], (135, 54))
    p.wire((138, 54), r207["1"])
    sig(p, 131.9, 55.3, "WAKE_EN_OD")
    p.nc(u64["NC"])
    p.gnd(u64["GND"], GND)
    dec(p, u64, "C257", up=6)
    p.wire(u64["Y"], (154, 54))
    p.label((154, 54), "WAKE_RAW_EN", "right")
    _ = (c200, c201, c210)
