"""Seite 5: Analoge Bremschopper-Steuerung (U30 10-V-LDO, U31 Referenz, U32 Komparatoren, U36, Optokoppler)."""
import spl

NUMBER = 5
TITLE = "Bremschopper-Steuerung"


def zweipol(p, ref, sym, x, y, rot=0, lab=None, text=None):
    """Wie p.add, für R/C des Chopper-Blatts: deren Anschlussnamen sind in der Netzliste Netznamen
    statt 1/2. Die Symbolanschlüsse 1/2 werden hier über die Pinnummer zugeordnet; Pin 1 liegt bei (x, y)."""
    g, pins, body = spl.SYMBOLS[sym]({})
    role = {num: r for num, (_, r) in spl.netlist()["pins"][ref].items()}
    c = spl.Comp(p, ref, sym, x, y, rot, False, lab, text, {}, graphics=g,
                 pins_local={role[k]: v for k, v in pins.items()}, body_local=body)
    if ref in p.comps:
        raise SystemExit(f"{ref} ist auf Seite {p.number} doppelt gezeichnet")
    p.comps[ref] = c
    return c


REF = "CHOP_REF2V5"
V10 = "CHOP_10V"
GND = "CHOP_GND"


def draw(p):
    def rv(ref, x, y, lab=None, text=None, sym="R"):
        """Senkrechtes Zweipol-Bauteil, Pin 1 oben bei (x, y)."""
        return zweipol(p, ref, sym, x, y, rot=90, lab=lab, text=text)

    # =============== 10-V-Hilfsversorgung U30 (aus MOTION_BUS_P)
    u30 = p.ic("U30", 18, 12, w=10, left=["IN", None, "EN"], right=["OUT", None, "FB", None, "NC"],
               bottom=[None, "GND", "EP"], text="TPS7A4001 · LDO 10 V", lab="above")
    p.nc(u30["NC"])
    p.wire(u30["GND"], (22, 28))
    p.wire(u30["EP"], (24, 28), (22, 28))
    p.gnd((22, 28), GND)
    # Eingang
    p.supply((8, 14), "MOTION_BUS_P")
    c300 = rv("C300", 11, 14, lab="left", sym="C")
    p.wire((8, 14), (11, 14), (14, 14), u30["IN"])
    p.wire(u30["EN"], (14, 18), (14, 14))
    p.gnd(c300["2"], GND)
    # Ausgang, Rückkopplung, Rückentladung D64
    d64 = p.add("D64", "D", 34, 12, rot=270, lab="left")
    p.supply(d64["K"], "MOTION_BUS_P")
    p.wire(u30["OUT"], (34, 14), (38, 14), (42, 14), (46, 14), (49, 14))
    p.wire((34, 14), d64["A"])
    r300 = rv("R300", 38, 14, lab="left")
    r301 = rv("R301", 38, 20, lab="left")
    p.wire(r300["2"], r301["1"])
    p.wire(u30["FB"], r300["2"])
    p.gnd(r301["2"], GND)
    c301 = rv("C301", 42, 14, sym="C")
    p.gnd(c301["2"], GND)
    p.supply((46, 14), V10)
    p.add("TP27", "TP", 49, 14, lab="right")

    # =============== 2,5-V-Referenz U31
    u31 = p.ic("U31", 18, 38, w=10, left=["VIN"], right=["VOUT", None, "TEMP", "TRIM_NR", "DNC", "NC"],
               bottom=[None, "GND"], text="REF5025 · Referenz 2,5 V", lab="above")
    for r in ("TEMP", "TRIM_NR", "DNC", "NC"):
        p.nc(u31[r])
    p.gnd(u31["GND"], GND)
    p.supply((12, 40), V10)
    c302 = rv("C302", 12, 40, lab="left", sym="C")
    p.wire(c302["1"], u31["VIN"])
    p.gnd(c302["2"], GND)
    c303 = rv("C303", 36, 40, sym="C")
    p.wire(u31["VOUT"], (36, 40), (40, 40), (47, 40))
    p.gnd(c303["2"], GND)
    p.supply((40, 40), REF)
    p.add("TP28", "TP", 47, 40, lab="right")

    # =============== Komparator U32 (LM339B), vier Kanäle
    X = 84
    left = [None] * 36
    left[2], left[4] = "IN1-", "IN1+"          # y 18 / 22
    left[12], left[14] = "IN2+", "IN2-"        # y 38 / 42
    left[23], left[28], left[30], left[35] = "IN3-", "IN3+", "IN4-", "IN4+"   # y 60 / 70 / 74 / 84
    right = [None] * 36
    right[3], right[13], right[26], right[32] = "OUT1", "OUT2", "OUT3", "OUT4"   # y 20 / 40 / 66 / 78
    u32 = p.ic("U32", X, 12, w=8, left=left, right=right, top=[None, None, "VCC"], bottom=[None, None, "GND"],
               text="LM339B", lab=(-1.3, -32))
    p.gnd(u32["GND"], GND)
    p.wire(u32["VCC"], (90, 8), (90, 6))
    p.supply((90, 6), V10)
    c304 = rv("C304", 95, 8, sym="C")
    p.wire((90, 8), c304["1"])
    p.gnd(c304["2"], GND)

    # --- K1: Chopper ein/aus mit Hysterese (Busteiler + Rückkopplung vom Gate)
    r302 = rv("R302", 70, 7)
    r303 = rv("R303", 70, 13)
    p.supply(r302["1"], "MOTION_BUS_P")
    p.wire(r302["2"], r303["1"])
    r305 = rv("R305", 62, 6)
    r306 = rv("R306", 62, 11)
    r331 = rv("R331", 62, 16)
    p.wire(r305["2"], r306["1"])
    p.wire(r306["2"], r331["1"])
    p.wire(r305["1"], (58, 6))
    p.label((58, 6), "CHOP_GATE", "left")
    r304 = rv("R304", 74, 22, lab="left")
    c305 = rv("C305", 78, 22, sym="C")
    p.wire(r331["2"], (62, 22), (70, 22), r304["1"], c305["1"], u32["IN1+"])
    p.wire(r303["2"], (70, 22))
    p.gnd(r304["2"], GND)
    p.gnd(c305["2"], GND)
    p.wire(u32["IN1-"], (79, 18))
    p.supply((79, 18), REF)

    # --- K2: Überspannung 46 V
    r308 = rv("R308", 70, 36)
    p.supply(r308["1"], "MOTION_BUS_P")
    r309 = rv("R309", 74, 42, lab="left")
    c306 = rv("C306", 78, 42, sym="C")
    p.wire(r308["2"], (70, 42), r309["1"], c306["1"], u32["IN2-"])
    p.gnd(r309["2"], GND)
    p.gnd(c306["2"], GND)
    p.wire(u32["IN2+"], (79, 38))
    p.supply((79, 38), REF)

    # --- K3/K4: NTC-Fenster (zu heiß / Fühler offen)
    r312 = rv("R312", 70, 54)
    r313 = rv("R313", 70, 62)
    p.supply(r312["1"], REF)
    p.wire(r312["2"], (70, 60), r313["1"])
    p.wire((70, 60), u32["IN3-"])
    p.gnd(r313["2"], GND)
    r311 = rv("R311", 60, 62)
    p.supply(r311["1"], REF)
    j14 = p.conn("J14", 50, 70, side="right", text="NTC Bremswiderstand", lab="above")
    c307 = rv("C307", 64, 72, sym="C", lab="left")
    p.wire(r311["2"], (60, 72))
    r421 = p.add("R421", "R", 73, 72, lab="below")
    p.wire(j14["CHOP_NTC"], (60, 72), c307["1"], r421["1"])
    p.wire((60, 72), (60, 79))
    p.label((60, 79), "CHOP_NTC", "down")
    p.wire(r421["2"], (78.5, 72), (80, 72))
    p.wire((78.5, 72), (78.5, 75))
    p.label((78.5, 75), "CHOP_NTC_CMP", "down")
    # A3: Schutz des NTC-Eingangs (Klemmdioden an den Komparatoreingängen, ESD-Diode am Stecker)
    p.frame(93.5, 42, 110.5, 65.5, "A3: NTC-Schutz")
    d416 = p.ic("D416", 103, 48, left=["K1A2"], top=["K2"], bottom=["A1"], w=6, text="BAT54S", lab=(3.2, 3.8))
    p.label(d416["K1A2"], "CHOP_NTC_CMP", "left")
    p.supply(d416["K2"], V10)
    p.gnd(d416["A1"], GND)
    d410 = p.add("D410", "ESD", 99, 60, lab="below")
    p.label(d410["1"], "CHOP_NTC", "left")
    p.wire(d410["2"], (106, 60), (106, 62))
    p.gnd((106, 62), GND)
    p.wire(u32["IN3+"], (80, 70), (80, 72), (80, 74), u32["IN4-"])
    p.gnd(c307["2"], GND)
    p.gnd(j14["CHOP_GND"], GND)
    r314 = rv("R314", 70, 76)
    r315 = rv("R315", 70, 86)
    p.supply(r314["1"], REF)
    p.wire(r314["2"], (70, 84), r315["1"])
    p.wire((70, 84), u32["IN4+"])
    p.gnd(r315["2"], GND)

    # =============== Ausgänge der Komparatoren
    # K1 -> Chopper-Anforderung an U33 (Seite 4)
    r307 = rv("R307", 100, 14)
    p.supply(r307["1"], V10)
    p.wire(u32["OUT1"], (100, 20), (104, 20))
    p.wire(r307["2"], (100, 20))
    p.label((104, 20), "CHOP_REQUEST", "right")
    # K2 -> D65 -> Fehler-LED
    r310 = rv("R310", 100, 34)
    p.supply(r310["1"], V10)
    d65 = p.add("D65", "D", 108, 40, rot=180, lab="above")
    p.wire(u32["OUT2"], (100, 40), d65["K"])
    p.wire(r310["2"], (100, 40))
    # K3/K4 (offene Kollektoren parallel) -> CHOP_THERMAL_OK
    p.wire(u32["OUT3"], (97, 66), (97, 72))
    p.wire(u32["OUT4"], (97, 78), (97, 72))
    r316 = rv("R316", 100, 66)
    p.supply(r316["1"], V10)
    r317 = rv("R317", 100, 74)
    p.gnd(r317["2"], GND)
    d66 = p.add("D66", "D", 110, 72, rot=180, lab="above")
    p.wire((97, 72), (100, 72), (104, 72), d66["K"])
    p.wire(r316["2"], (100, 72))
    p.wire((100, 72), r317["1"])
    # gemeinsame LED-Kathode
    p.wire(d65["A"], (112, 40), (112, 48), (112, 72), d66["A"])
    # Fehler-Optokoppler U34, versorgt über Q43 nur nach Referenzfreigabe
    u34 = p.add("U34", "OPTO", 124, 47, lab=(-8.5, 3.0))
    p.wire((112, 48), u34["K"])
    q43 = p.add("Q43", "PMOS", 117, 32, text="BSS84", lab="right")
    p.supply(q43["S"], V10)
    r322 = rv("R322", 120, 38, lab="left")
    p.wire(q43["D"], r322["1"])
    p.wire(r322["2"], (120, 46), u34["A"])
    p.label(r322["1"], "CHOP_FAULT_PWR", "right")
    # A3: Bereit-Meldung nach dem Ruhestromprinzip (LED von U400 leuchtet, solange Q43 die Fehler-LED versorgt)
    p.frame(128.5, 18.5, 161, 41.5, "A3: Bereit-Meldung (Ruhestromprinzip)")
    r405 = p.add("R405", "R", 137, 27)
    p.label(r405["1"], "CHOP_FAULT_PWR", "left")
    u400 = p.add("U400", "OPTO", 143, 28, lab="below", text="Optokoppler")
    p.wire(r405["2"], u400["A"])
    p.wire(u400["K"], (142, 29), (142, 31))
    p.gnd((142, 31), GND)
    r406 = p.add("R406", "R", 155, 23, rot=90, lab="right")
    r407 = p.add("R407", "R", 155, 37, rot=180)
    p.supply(r406["1"], "V3V3")
    p.wire(u400["C"], (155, 27), (155, 37))
    p.wire(u400["E"], (151, 31))
    p.gnd((151, 31), "LOGIC_GND")
    p.label(r407["2"], "CHOP_READY_GPIO_N", "left")
    p.wire(q43["G"], (113, 32))
    p.label((113, 32), "CHOP_QUALIFY_N", "left")
    p.wire(u34["C"], (136, 46))
    p.label((136, 46), "CHOP_FAULT_N", "right")
    p.gnd(u34["E"], "LOGIC_GND")
    # Q41: Treiberfreigabe nur bei NTC in Ordnung und qualifizierter Referenz
    q41 = p.add("Q41", "NMOS", 106, 82, text="2N7002", lab="right")
    p.wire((104, 72), (104, 82), q41["G"])
    r318 = rv("R318", 116, 73)
    p.supply(r318["1"], V10)
    p.wire(q41["D"], (109, 77), (116, 77), (120, 77))
    p.label((120, 77), "CHOP_DISABLE", "right")
    p.wire(q41["S"], (109, 88))
    p.label((109, 88), "CHOP_QUALIFY_N", "right")

    # Gate-Statusmeldung U35 über Q42
    u35 = p.add("U35", "OPTO", 124, 92, lab=(-8.5, 3.0))
    r323 = rv("R323", 120, 84, lab="left")
    p.supply(r323["1"], V10)
    p.wire(r323["2"], (120, 91), u35["A"])
    q42 = p.add("Q42", "NMOS", 113, 96, text="2N7002", lab=(-6.2, -2.4))
    p.wire(u35["K"], q42["D"])
    p.gnd(q42["S"], GND)
    p.wire(q42["G"], (110, 96))
    p.label((110, 96), "CHOP_GATE", "left")
    p.wire(u35["C"], (136, 91))
    p.label((136, 91), "CHOP_ACTIVE_N", "right")
    p.gnd(u35["E"], "LOGIC_GND")

    p.frame(128, 42, 161, 100, "Logikseite (LOGIC_GND), galvanisch getrennt")

    # Telemetrie-NTC J15 (ESP32)
    p.supply((148, 58), "V3V3")
    r324 = zweipol(p, "R324", "R", 148, 58, rot=90)
    j15 = p.conn("J15", 152, 64, side="left", text="NTC Telemetrie", lab="above")
    d408 = p.add("D408", "ESD", 146, 66, rot=90, lab="left")
    r414 = p.add("R414", "R", 144, 66, rot=180)
    c310 = rv("C310", 138, 66, lab="left", sym="C")
    p.wire(r324["2"], (148, 66))
    p.wire(r414["1"], (146, 66), (148, 66), j15["CHOP_TEMP_ADC"])
    p.wire((136, 66), c310["1"], r414["2"])
    p.label((136, 66), "CHOP_TEMP_ADC", "left")
    p.gnd(d408["2"], "LOGIC_GND")
    p.gnd(c310["2"], "LOGIC_GND")
    p.gnd(j15["LOGIC_GND"], "LOGIC_GND")

    # =============== Referenzüberwachung U36, Freigabe Q44
    Y = 86
    u36 = p.ic("U36", 16, Y, w=12, left=[None, "SENSE"], right=["RESET_N", None, "CT"],
               top=["MR_N", None, "VDD"], bottom=[None, None, "GND"], text="TPS3808", lab=(-2.5, -0.3))
    p.nc(u36["CT"])
    p.gnd(u36["GND"], GND)
    p.wire(u36["MR_N"], (18, Y - 4), (22, Y - 4))
    p.wire(u36["VDD"], (22, Y - 4), (22, Y - 10), (22, Y - 12))
    p.supply((22, Y - 12), REF)
    c311 = rv("C311", 28, Y - 10, sym="C")
    p.wire((22, Y - 10), c311["1"])
    p.gnd(c311["2"], GND)
    r325 = rv("R325", 8, Y - 6)
    r326 = rv("R326", 8, Y + 6)
    p.supply(r325["1"], REF)
    p.wire(r325["2"], (8, Y + 4), r326["1"])
    p.wire((8, Y + 4), u36["SENSE"])
    p.gnd(r326["2"], GND)
    r327 = rv("R327", 34, Y - 4)
    p.supply(r327["1"], REF)
    r328 = zweipol(p, "R328", "R", 36, Y + 2)
    p.wire(u36["RESET_N"], (34, Y + 2), r328["1"])
    p.wire(r327["2"], (34, Y + 2))
    q44 = p.add("Q44", "NPN", 44, Y + 2, text="MMBT3904", lab="right")
    r329 = rv("R329", 42, Y + 4, lab="left")
    p.wire(r328["2"], (42, Y + 2), q44["B"])
    p.wire((42, Y + 2), r329["1"])
    p.gnd(r329["2"], GND)
    p.gnd(q44["E"], GND)
    r330 = rv("R330", 47, Y - 9)
    p.supply(r330["1"], V10)
    p.wire(r330["2"], (47, Y - 3), q44["C"])
    p.wire((47, Y - 3), (51, Y - 3))
    p.label((51, Y - 3), "CHOP_QUALIFY_N", "right")

    # Überschriften der Funktionsgruppen
    def head(x, y, title, sub=None):
        p.note(x, y, title, 1.8, bold=True, color=spl.GREY)
        if sub:
            p.note(x, y + 1.1, sub, 1.4, color=spl.GREY)

    head(4.5, 5, "10-V-Hilfsversorgung")
    head(4.5, 33.5, "Referenz 2,5 V")
    head(4.5, 69, "Anlauffreigabe", "Referenzwächter, 12–28 ms")
    head(49.5, 25.5, "K1 · Chopper", "ein 43,0 V · aus 42,4 V")
    head(49.5, 44.5, "K2 · Überspannung", "46,0 V → CHOP_FAULT_N")
    head(43.5, 54.5, "K3/K4 · NTC-Fenster", "K3 zu heiß ≈ 84 °C (< 0,248 V)\nK4 Fühler offen (> 2,475 V)")

    p.note(116, 5, "Funktion", 2.0, bold=True, color="#111")
    p.note(116, 8, "Analoge Steuerung, versorgt aus dem Motion-Bus (U30, 10 V) – arbeitet ohne ESP32.\n"
                   "K1: Bus über R302/R303/R304 gegen 2,5 V (U31); Rückkopplung vom Gate (R305/R306/R331)\n"
                   "gibt Hysterese: Chopper ein bei 43,0 V, aus bei 42,4 V (CHOP_REQUEST → U33).\n"
                   "K2: unabhängige Überspannung 46 V (R308/R309) → CHOP_FAULT_N, Chopper läuft weiter.\n"
                   "K3/K4: NTC-Fenster an J14: zu heiß (≈ 84 °C) oder Fühler offen/kurz → Treiber aus (Q41)\n"
                   "und CHOP_FAULT_N. U36 gibt erst 12–28 ms nach stabiler Referenz frei (Q44, Q43, Q41).\n"
                   "U34/U35 trennen galvanisch: CHOP_FAULT_N und CHOP_ACTIVE_N (Gate an, Q42) auf LOGIC_GND.\n"
                   "Die Pull-ups von CHOP_FAULT_N/CHOP_ACTIVE_N sitzen auf der Logikseite (Seite 9).\n"
                   "D64 entlädt CHOP_10V in den Bus, wenn dieser abfällt.\n"
                   "J15: zweiter, getrennter NTC für die ESP32-Telemetrie (Rückleiter nie gemeinsam).\n"
                   "Neu in A3: U400 meldet „Chopper bereit“; fällt die Versorgung der Steuerung aus, erlischt\n"
                   "die Meldung. R421/D416 und D410 schützen den NTC-Eingang, R414/D408 den Eingang J15.", 1.5,
           color="#333")
