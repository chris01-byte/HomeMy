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
               bottom=[None, "GND", "EP"], text="TPS7A4001 · LDO", lab="above")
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
    tp27 = p.add("TP27", "TP", 49, 14, lab="right")
    _ = tp27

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
    tp28 = p.add("TP28", "TP", 47, 40, lab="right")
    _ = tp28

    # =============== Komparator U32 (LM339B), vier Kanäle
    X = 84
    left = [None] * 34
    left[2], left[4] = "IN1-", "IN1+"          # y 18 / 22
    left[12], left[14] = "IN2+", "IN2-"        # y 38 / 42
    left[21], left[26], left[28], left[33] = "IN3-", "IN3+", "IN4-", "IN4+"   # y 56 / 66 / 70 / 80
    right = [None] * 34
    right[3], right[13], right[24], right[30] = "OUT1", "OUT2", "OUT3", "OUT4"   # y 20 / 40 / 62 / 74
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
    r312 = rv("R312", 70, 50)
    r313 = rv("R313", 70, 58)
    p.supply(r312["1"], REF)
    p.wire(r312["2"], (70, 56), r313["1"])
    p.wire((70, 56), u32["IN3-"])
    p.gnd(r313["2"], GND)
    r311 = rv("R311", 56, 58)
    p.supply(r311["1"], REF)
    j14 = p.conn("J14", 46, 66, side="right", text="NTC Bank", lab="above")
    c307 = rv("C307", 60, 68, sym="C")
    p.wire(r311["2"], (56, 68))
    p.wire(j14["CHOP_NTC"], (56, 68), c307["1"], (80, 68))
    p.wire(u32["IN3+"], (80, 66), (80, 68), (80, 70), u32["IN4-"])
    p.gnd(c307["2"], GND)
    p.gnd(j14["CHOP_GND"], GND)
    r314 = rv("R314", 70, 72)
    r315 = rv("R315", 70, 82)
    p.supply(r314["1"], REF)
    p.wire(r314["2"], (70, 80), r315["1"])
    p.wire((70, 80), u32["IN4+"])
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
    # K3/K4 -> CHOP_THERMAL_OK
    p.wire(u32["OUT3"], (97, 62), (97, 68))
    p.wire(u32["OUT4"], (97, 74), (97, 68))
    r316 = rv("R316", 100, 62)
    p.supply(r316["1"], V10)
    r317 = rv("R317", 100, 70)
    p.gnd(r317["2"], GND)
    d66 = p.add("D66", "D", 110, 68, rot=180, lab="above")
    p.wire((97, 68), (100, 68), (104, 68), d66["K"])
    p.wire(r316["2"], (100, 68))
    p.wire((100, 68), r317["1"])
    # gemeinsame LED-Kathode
    p.wire(d65["A"], (112, 40), (112, 48), (112, 68), d66["A"])
    # Fehler-Optokoppler U34, versorgt über Q43 nur nach Referenzfreigabe
    u34 = p.add("U34", "OPTO", 124, 47, lab="below")
    p.wire((112, 48), u34["K"])
    q43 = p.add("Q43", "PMOS", 117, 32, text="BSS84", lab="left")
    p.supply(q43["S"], V10)
    r322 = rv("R322", 120, 38, lab="left")
    p.wire(q43["D"], r322["1"])
    p.wire(r322["2"], (120, 46), u34["A"])
    p.wire(q43["G"], (113, 32))
    p.label((113, 32), "CHOP_QUALIFY_N", "left")
    p.wire(u34["C"], (136, 46))
    p.label((136, 46), "CHOP_FAULT_N", "right")
    p.gnd(u34["E"], "LOGIC_GND")
    # Q41: Treiberfreigabe nur bei NTC in Ordnung und qualifizierter Referenz
    q41 = p.add("Q41", "NMOS", 106, 78, text="2N7002", lab="right")
    p.wire((104, 68), (104, 78), q41["G"])
    r318 = rv("R318", 116, 69)
    p.supply(r318["1"], V10)
    p.wire(q41["D"], (109, 73), (116, 73), (120, 73))
    p.label((120, 73), "CHOP_DISABLE", "right")
    p.wire(q41["S"], (109, 84))
    p.label((109, 84), "CHOP_QUALIFY_N", "right")

    # Gate-Statusmeldung U35 über Q42
    u35 = p.add("U35", "OPTO", 128, 92, lab="below")
    r323 = rv("R323", 124, 82, lab="left")
    p.supply(r323["1"], V10)
    p.wire(r323["2"], (124, 91), u35["A"])
    q42 = p.add("Q42", "NMOS", 117, 96, text="2N7002", lab="left")
    p.wire(u35["K"], q42["D"])
    p.gnd(q42["S"], GND)
    p.wire(q42["G"], (114, 96))
    p.label((114, 96), "CHOP_GATE", "left")
    p.wire(u35["C"], (140, 91))
    p.label((140, 91), "CHOP_ACTIVE_N", "right")
    p.gnd(u35["E"], "LOGIC_GND")

    # Telemetrie-NTC J15 (ESP32)
    p.supply((146, 58), "V3V3")
    r324 = zweipol(p, "R324", "R", 146, 58, rot=90)
    j15 = p.conn("J15", 152, 64, side="left", text="NTC Telemetrie", lab="above")
    c310 = rv("C310", 142, 66, lab="left", sym="C")
    p.wire(r324["2"], (146, 66))
    p.wire((138, 66), c310["1"], (146, 66), j15["CHOP_TEMP_ADC"])
    p.label((138, 66), "CHOP_TEMP_ADC", "left")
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

    p.note(116, 5, "Funktion", 2.0, bold=True, color="#111")
    p.note(116, 8, "Analoge Steuerung, versorgt aus dem Motion-Bus (U30, 10 V) – arbeitet ohne ESP32.\n"
                   "K1: Bus über R302/R303/R304 gegen 2,5 V (U31); Rückkopplung vom Gate (R305/R306/R331)\n"
                   "gibt Hysterese: Chopper ein bei 43,0 V, aus bei 42,4 V (CHOP_REQUEST → U33).\n"
                   "K2: unabhängige Überspannung 46 V (R308/R309) → CHOP_FAULT_N, Chopper läuft weiter.\n"
                   "K3/K4: NTC-Fenster an J14: zu heiß (≈ 84 °C) oder Fühler offen/kurz → Treiber aus (Q41)\n"
                   "und CHOP_FAULT_N. U36 gibt erst 12–28 ms nach stabiler Referenz frei (Q44, Q43, Q41).\n"
                   "U34/U35 trennen galvanisch: CHOP_FAULT_N und CHOP_ACTIVE_N (Gate an, Q42) auf LOGIC_GND.\n"
                   "J15: zweiter, getrennter NTC für die ESP32-Telemetrie (Rückleiter nie gemeinsam).", 1.5,
           color="#333")
