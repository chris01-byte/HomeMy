"""Seite 9: Motion-Freigabe-Latch U27 mit Löschbedingungen (U28, U29, U50), Gate-Freigabe U54,
Watchdog U51 und Freigabeeingang J22 mit Schmitt-Puffer U61."""
NUMBER = 9
TITLE = "Motion-Freigabe und Watchdog"

GND = "LOGIC_GND"
V33 = "V3V3"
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


def dec(p, u, cref, side="right", pin="VCC", rail=V33, up=4, lab=None):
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


def and3(p, ref, x0, y0, left, w=10):
    """SN74LVC1G11 (UND, 3 Eingänge): Eingänge links in der gegebenen Reihenfolge, Y rechts."""
    u = p.ic(ref, x0, y0, w=w, left=left, right=[None, "Y", None],
             top=[None] * (w // 2 - 2) + ["VCC"], bottom=[None] * (w // 2 - 2) + ["GND"], text="SN74LVC1G11 · UND")
    lab_above(u, "SN74LVC1G11 · UND")
    p.gnd(u["GND"], GND)
    return u


def pullup(p, ref, x, y_line, top=None):
    """Pull-up nach V3V3: senkrechter Widerstand, unteres Ende 2 Einheiten über der Leitung."""
    r = p.add(ref, "R", x, y_line - 6, rot=90, lab="left")
    p.supply(r["1"], V33)
    p.wire(r["2"], (x, y_line))
    return r


def draw(p):
    # ================================================================ Fehlermeldungen
    p.frame(3, 3, 75.5, 47.5, "Motion-Fehlermeldungen (Open-Drain, Pull-up 10k)")
    lines = [("MOTION_FLT_N", "R229", "TP22", 14), ("MOTION_TEMP_FLT_N", "R230", "TP23", 24),
             ("CHOP_FAULT_N", "R231", "TP29", 34), ("CHOP_ACTIVE_N", "R232", "TP30", 44)]
    for net, rref, tref, y in lines:
        p.label((15, y), net, "left")
        pullup(p, rref, 18, y)
        p.add(tref, "TP", 22, y, lab="right", text="")
    u28 = and3(p, "U28", 58, 20, ["A", "B", "C"])
    p.wire((15, 14), (18, 14), (22, 14), (53, 14), (53, 22), u28["A"])
    p.wire((15, 24), (18, 24), (22, 24), u28["B"])
    p.wire((15, 34), (18, 34), (22, 34), (53, 34), (53, 26), u28["C"])
    p.wire((15, 44), (18, 44), (22, 44))
    p.note(25, 44.4, "nur Meldung, nicht Teil der Freigabelogik", 1.3)
    dec(p, u28, "C223")

    # ================================================================ Watchdog und Freigabeeingang
    p.frame(3, 49.5, 75.5, 101, "Watchdog und Freigabeeingang J22")
    u51 = p.ic("U51", 28, 58, w=12, left=[None, "WDI", None, "CWD"], right=[None, "WDO_N", None, "ENOUT"],
               top=[None, "EN", "SET1", "VDD"], bottom=[None, "GND", "EP_GND"], text="TPS3431 · Watchdog 1,6 s")
    lab_at(u51, 14.6, 56.6)
    p.wire(u51["EN"], u51["SET1"], u51["VDD"])
    dec(p, u51, "C226", pin="VDD", lab="left")
    p.nc(u51["CWD"])
    p.nc(u51["ENOUT"])
    p.wire(u51["GND"], u51["EP_GND"])
    p.gnd(u51["EP_GND"], GND)
    p.note(14.6, 73.0, "CWD offen, SET1 = high: WDO_N wird low, wenn\n1,6 s (1,36–1,84 s) keine Flanke an ESP_WDI kommt", 1.3)
    p.label((19, 62), "ESP_WDI", "left")
    r236 = p.add("R236", "R", 22, 62, rot=90, lab="left")
    p.gnd(r236["2"], GND)
    p.wire((19, 62), (22, 62), u51["WDI"])
    r233 = p.add("R233", "R", 46, 56, rot=90)
    p.supply(r233["1"], V33)
    u29 = and3(p, "U29", 58, 58, ["A", "B", "C"])
    p.wire(u51["WDO_N"], (46, 62), u29["B"])
    p.wire(r233["2"], (46, 62))
    sig(p, 47.4, 63.4, "ESP_WDO_N")
    p.label(u29["A"], "ESP_CHIP_EN", "left")
    dec(p, u29, "C224")

    # Freigabeeingang J22: Relaiskontakt Pin 1–2 oder aktive 3,3 V an Pin 2
    j22 = p.conn("J22", 5, 80, side="right", text="Freigabe", lab="below")
    p.wire(j22["V3V3"], (13, 82), (13, 79.5))                 # A3: Versorgung der Schleife über R401
    p.label((13, 79.5), "MOTION_PERMIT_SUPPLY", "up")
    p.gnd(j22["LOGIC_GND"], GND)
    d401 = p.add("D401", "ESD", 15, 84, rot=90, lab="right")  # A3: ESD-Schutz des Eingangs
    p.gnd(d401["2"], GND)
    r239 = p.add("R239", "R", 19, 84, lab="above")
    p.wire(j22["MOTION_PERMIT_CONNECTOR"], d401["1"], r239["1"])
    r238 = p.add("R238", "R", 26, 84, rot=90, lab="left")
    p.gnd(r238["2"], GND)
    c243 = p.add("C243", "C", 30, 84, rot=90)
    p.gnd(c243["2"], GND)
    u61 = p.ic("U61", 36, 80, w=10, left=[None, "A", None], right=[None, "Y", None],
               top=[None, None, None, "VCC"], bottom=["NC", None, None, "GND"], text="SN74LVC1G17 · Schmitt-Puffer")
    lab_above(u61, "SN74LVC1G17 · Schmitt-Puffer")
    p.wire(r239["2"], (26, 84), (30, 84), u61["A"])
    p.nc(u61["NC"])
    p.gnd(u61["GND"], GND)
    dec(p, u61, "C235")
    p.wire(u61["Y"], (54, 84), (54, 64), u29["C"])
    p.wire((54, 84), (57, 84))
    p.label((57, 84), "MOTION_PERMIT", "right")
    # A3: Strombegrenzung und ESD-Schutz der Freigabeschleife, Rücklesen durch den ESP32
    p.frame(86, 80, 160, 99, "A3: Versorgung und Rücklesen des Freigabeeingangs J22")
    r401 = p.add("R401", "R", 94, 86)
    p.supply(r401["1"], V33, "left")
    d400 = p.add("D400", "ESD", 102, 86, rot=90, lab="right")
    p.wire(r401["2"], d400["1"], (104, 86))
    p.label((104, 86), "MOTION_PERMIT_SUPPLY", "right")
    p.gnd(d400["2"], GND)
    r402 = p.add("R402", "R", 130, 86)
    p.label(r402["1"], "MOTION_PERMIT", "left")
    p.label(r402["2"], "MOTION_PERMIT_SENSE", "right")
    p.note(121, 91, "R401 begrenzt den Strom bei Kurzschluss im Kabel,\n"
                    "D400 und D401 (am Stecker) schützen gegen ESD.\n"
                    "R402 führt den Zustand der Schleife an den ESP32 (IO47).", 1.4)
    tp14 = p.add("TP14", "TP", 60, 94, rot=180, lab="right")
    p.supply(tp14["1"], V33)
    p.note(4.5, 98.4, "J22: potentialfreier Kontakt Pin 1–2 oder 3,3 V ±5 % an Pin 2 (kein 24-V-Eingang); offen = keine Freigabe",
           1.3)

    # ================================================================ Freigabe-Latch und Gate-Freigabe
    p.frame(76.5, 3, 162, 53, "Motion-Freigabe-Latch und Gate-Freigabe")
    u50 = and3(p, "U50", 88, 38, ["B", "C", "A"])
    p.wire(u28["Y"], (80, 24), (80, 40), u50["B"])
    sig(p, 80.6, 30.0, "MOTION_FAULTS_OK")
    p.wire(u29["Y"], (82, 62), (82, 44), u50["A"])
    sig(p, 82.6, 57.0, "MOTION_LOCAL_OK")
    p.label(u50["C"], "AON_WAKE_EN", "left")
    dec(p, u50, "C225", lab="left")

    u27 = p.ic("U27", 112, 24, w=12, left=["D", None, "CLK"], right=[None, "Q", None, "Q_N"],
               top=["PRE_N", None, None, None, "VCC"], bottom=["CLR_N", None, None, None, "GND"],
               text="SN74LVC1G74 · D-Flipflop")
    lab_at(u27, 111.5, 17.4)
    # D, PRE_N, VCC fest an V3V3
    p.wire(u27["D"], (108, 26), (108, 20), (104, 20))
    p.wire((108, 20), (114, 20), (122, 20))
    p.wire(u27["PRE_N"], (114, 20))
    p.wire(u27["VCC"], (122, 20))
    p.supply((122, 20), V33)
    c222 = p.add("C222", "C", 104, 20, rot=90, lab="left")
    p.gnd(c222["2"], GND)
    p.nc(u27["Q_N"])
    p.gnd(u27["GND"], GND)
    p.wire(u50["Y"], (114, 42), u27["CLR_N"])
    sig(p, 102.6, 41.0, "MOTION_CLEAR_N")
    # Setzen nur durch steigende Flanke von ESP_MOTION_RESET
    p.label((102, 30), "ESP_MOTION_RESET", "left")
    r235 = p.add("R235", "R", 104, 32, rot=90)
    p.gnd(r235["2"], GND)
    tp34 = p.add("TP34", "TP", 106, 30, rot=180, lab="right", text="")
    p.wire((102, 30), (104, 30), (106, 30), u27["CLK"])
    p.wire((104, 30), r235["1"])
    _ = tp34

    u54 = and3(p, "U54", 136, 22, ["A", "C", "B"], w=8)
    p.wire(u27["Q"], (128, 28), u54["B"])
    p.label((126, 12), "ESP_MOTION_REQUEST", "left")
    p.wire((126, 12), (128, 12), (131, 12), (131, 24), u54["A"])
    p.label(u54["C"], "AON_WAKE_EN", "left")
    r240 = p.add("R240", "R", 128, 32, rot=90)
    p.wire((128, 28), r240["1"])
    p.label(r240["2"], "MOTION_ARMED_SENSE", "down")
    sig(p, 128.6, 30.2, "MOTION_ARMED")
    dec(p, u54, "C228")
    r237 = p.add("R237", "R", 148, 28, rot=90, lab="right")
    p.gnd(r237["2"], GND)
    tp21 = p.add("TP21", "TP", 151, 26, rot=180, lab="right", text="")
    p.wire(u54["Y"], (148, 26), (151, 26), (153, 26))
    p.wire((148, 26), r237["1"])
    p.label((153, 26), "MOTION_GATE_EN", "right")
    r234 = p.add("R234", "R", 128, 12, rot=90, lab="left")
    p.gnd(r234["2"], GND)
    _ = (tp21, r234, c243)

    # ================================================================ Funktion
    p.note(86, 66, "Funktion", 2.0, bold=True, color="#111")
    p.note(86, 69, "U27 ist das Motion-Freigabe-Latch (Versorgung V3V3). D und PRE_N liegen fest auf high;\n"
                   "nur eine steigende Flanke an ESP_MOTION_RESET setzt MOTION_ARMED, und nur solange\n"
                   "MOTION_CLEAR_N high ist. U28, U29 und U50 löschen das Latch asynchron, sobald eine\n"
                   "Bedingung fehlt:\n"
                   "\u00a0\u00a0\u00a0MOTION_CLEAR_N = MOTION_FLT_N · MOTION_TEMP_FLT_N · CHOP_FAULT_N\n"
                   "\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0\u00a0· ESP_CHIP_EN · ESP_WDO_N · MOTION_PERMIT · AON_WAKE_EN\n"
                   "U54 gibt das Motion-Gate (TPS48110, Seite 3) frei:\n"
                   "\u00a0\u00a0\u00a0MOTION_GATE_EN = ESP_MOTION_REQUEST · MOTION_ARMED · AON_WAKE_EN\n"
                   "Das Verschwinden eines Fehlers setzt das Latch nicht wieder. Watchdog U51 löscht es,\n"
                   "wenn der ESP32 ESP_WDI nicht mehr umschaltet. R234/R235/R236 halten die ESP32-Ausgänge\n"
                   "low, solange der ESP32 sie nicht treibt.", 1.6, color="#333")
