"""Seite 12: CAN-Transceiver U13 mit Backbone J16/J17, LED-Puffer U14 und 5-V-Eingang J11/J18."""
NUMBER = 12
TITLE = "CAN, LED-Streifen und 5-V-Eingang"


def draw(p):
    # ================= CAN =================
    u13 = p.ic("U13", 40, 18, w=14,
               left=["TXD", None, None, None, "RXD", None, None, None, "STB"],
               right=[None, "CANH", None, None, None, "CANL"],
               top=["VCC", None, None, "VIO"], bottom=["GND"],
               text="TCAN1042HGVDRQ1", lab=(-5.5, 2))
    p.supply(u13["VCC"], "V5V")
    p.supply(u13["VIO"], "V3V3")
    p.gnd(u13["GND"])
    c236 = p.add("C236", "C", 45, 8, rot=90, lab="right")
    p.supply(c236["1"], "V5V")
    p.gnd(c236["2"])
    c208 = p.add("C208", "C", 53, 8, rot=90, lab="right")
    p.supply(c208["1"], "V3V3")
    p.gnd(c208["2"])

    # Logikseite (vom ESP32, Seite 10)
    r241 = p.add("R241", "R", 34, 16, rot=90, lab="left")
    p.supply(r241["1"], "V3V3")
    tp31 = p.add("TP31", "TP", 30, 20, rot=180, lab="below")
    p.wire(u13["TXD"], r241["2"], tp31["1"], (26, 20))
    p.label((26, 20), "CAN_TX", "left")
    p.wire(u13["RXD"], (26, 28))
    p.label((26, 28), "CAN_RX", "left")
    r242 = p.add("R242", "R", 34, 32, rot=90, lab="left")
    p.supply(r242["1"], "V3V3")
    p.wire(u13["STB"], r242["2"], (26, 36))
    p.label((26, 36), "CAN_STB", "left")

    # Busseite: J16 (ein) und J17 (aus) als durchgehender Backbone
    j16 = p.conn("J16", 102, 8, side="left", text="CAN ein")
    j17 = p.conn("J17", 102, 36, side="left", text="CAN aus",
                 order=["CHASSIS", "LOGIC_GND", "CAN_L", "CAN_H"])
    xh, xl, xg, xc = 70, 86, 92, 97
    d40 = p.ic("D40", 72, 16, w=12, left=["IO1"], right=["IO2"], bottom=["GND"], text="ESD2CAN24DBZRQ1")
    p.gnd(d40["GND"])
    # CAN_H (außen)
    p.wire(j16["CAN_H"], (xh, 10), d40["IO1"], (xh, 22), (xh, 34), (xh, 44), j17["CAN_H"])
    p.wire(u13["CANH"], (xh, 22))
    # CAN_L
    p.wire(j16["CAN_L"], (xl, 12), d40["IO2"], (xl, 30), (xl, 34), (xl, 42), j17["CAN_L"])
    p.wire(u13["CANL"], (xl, 30))
    # Split-Terminierung (nicht bestückt)
    r243 = p.add("R243", "R", 71, 34)
    r244 = p.add("R244", "R", 81, 34)
    c244 = p.add("C244", "C", 78, 34, rot=90, lab="left")
    p.wire((xh, 34), r243["1"])
    p.wire(r243["2"], (78, 34), r244["1"])
    p.wire(r244["2"], (xl, 34))
    p.gnd(c244["2"])
    # Masse der Stecker (A3: eigenes Netz CAN_GND, über R419 an LOGIC_GND)
    p.wire(j16["LOGIC_GND"], (xg, 14), (xg, 26), (xg, 40), j17["LOGIC_GND"])
    r419 = p.add("R419", "R", 84, 26, rot=180)
    p.wire((xg, 26), r419["1"])
    p.gnd(r419["2"])
    # Schirm/Gehäuse: 1 MΩ ∥ 1 nF nach LOGIC_GND
    p.wire(j16["CHASSIS"], (xc, 16), (xc, 24), (xc, 38), j17["CHASSIS"])
    r245 = p.add("R245", "R", 100, 24, rot=90, lab="right")
    c245 = p.add("C245", "C", 106, 24, rot=90, lab="right", text="1nF 1kV")
    p.wire((xc, 24), r245["1"], c245["1"])
    p.gnd(r245["2"])
    p.gnd(c245["2"])
    p.frame(4, 3.5, 112, 50, "CAN-Bus: Transceiver U13, Backbone J16 → J17")

    # ================= 5-V-Eingang und LED-Streifen =================
    j11 = p.conn("J11", 8, 74, side="right", text="5-V-Wandler, Ausgang")
    j18 = p.conn("J18", 128, 72, side="left", text="LED-Streifen 5 V / 5 A")
    top, bot = 60, 100
    # V5V-Schiene oben, LOGIC_5V_N-Rückleiter unten (Laststrom LED-Streifen)
    p.wire(j11["+5V"], (16, 76), (16, top), heavy=True)
    p.wire((16, top), (24, top), (30, top), (68, top), (72, top), (120, top), (146, top), heavy=True)
    p.wire((120, top), (120, 74), j18["+5V"], heavy=True)
    c246 = p.add("C246", "CP", 146, 78, rot=90, lab="right")
    p.wire((146, top), c246["1"], heavy=True)
    p.wire(c246["2"], (146, bot), heavy=True)
    p.wire(j11["LOGIC_5V_N"], (18, 78), (18, bot), heavy=True)
    p.wire((18, bot), (30, bot), (122, bot), (146, bot), heavy=True)
    p.wire(j18["LOGIC_5V_N"], (122, 78), (122, bot), heavy=True)
    p.supply((24, top), "V5V")
    tp13 = p.add("TP13", "TP", 30, top, lab="right")
    _ = tp13
    p.label((30, bot), "LOGIC_5V_N", "down")

    # LED-Datenpuffer U14 (3,3 V -> 5 V), Freigabe über Q21
    u14 = p.ic("U14", 60, 74, w=10, left=["A"], right=["Y"], top=[None, None, None, "VCC"],
               bottom=["GND", None, "OE_N"], text="SN74AHCT1G125", lab="above")
    p.wire(u14["VCC"], (68, top))
    c209 = p.add("C209", "C", 72, top, rot=90, lab="right")
    p.gnd(c209["2"])
    p.gnd(u14["GND"])
    r247 = p.add("R247", "R", 52, 76, rot=90, lab="left")
    p.wire((46, 76), r247["1"], u14["A"])
    p.label((46, 76), "LED_DATA_3V3", "left")
    p.gnd(r247["2"])
    q21 = p.add("Q21", "NMOS", 63, 92)
    r246 = p.add("R246", "R", 70, 82, rot=90, lab="right")
    p.supply(r246["1"], "V5V")
    p.wire(u14["OE_N"], (66, 86), q21["D"])
    p.wire(r246["2"], (66, 86))
    p.gnd(q21["S"])
    p.wire(q21["G"], (58, 92))
    p.label((58, 92), "SW_RESET_N", "left")
    r248 = p.add("R248", "R", 76, 76)
    r249 = p.add("R249", "R", 84, 76, rot=90, lab="right")
    p.wire(u14["Y"], r248["1"])
    d409 = p.add("D409", "ESD", 92, 76, rot=90, lab="right", text="ESD")      # A3
    p.wire(r248["2"], r249["1"], d409["1"], j18["LED_DATA_OUT"])
    p.gnd(d409["2"])
    p.gnd(r249["2"])
    p.frame(4, 53, 158, 103, "5-V-Eingang J11 und LED-Streifen J18")
    p.note(78, 96.5, "Laststrom des LED-Streifens (bis 5 A): J11 → J18 und zurück über\n"
                     "LOGIC_5V_N (rot) direkt zum Sternpunkt, nicht über LOGIC_GND", 1.5, color="#444")

    # ================= Funktion =================
    p.note(115, 6, "Funktion", 2.0, bold=True, color="#111")
    p.note(115, 9, "U13 setzt CAN_TX/CAN_RX des ESP32 (VIO = 3,3 V) auf den Bus um\n"
                   "(VCC = 5 V). R242 hält STB hoch: ohne ESP-Ansteuerung bleibt\n"
                   "der Transceiver im Standby, R241 hält TXD rezessiv.\n"
                   "J16/J17 führen den Backbone durch; D40 schützt CAN_H/CAN_L\n"
                   "gegen Transienten (kein 42-V-Dauerfehler).\n"
                   "R243/R244/C244: Split-Terminierung 120,8 Ω, nur bestücken,\n"
                   "wenn die PMU ein Busende ist. CHASSIS ist über 1 MΩ ∥ 1 nF/1 kV\n"
                   "an LOGIC_GND gekoppelt.\n"
                   "U14 setzt die LED-Daten auf 5 V um; OE_N bleibt über R246 hoch\n"
                   "(Ausgang hochohmig), bis Q21 bei gültigem SW_RESET_N einschaltet.\n"
                   "J11 bringt die externe 5-V-Versorgung zurück; C246 (1000 µF)\n"
                   "puffert am LED-Ausgang, LOGIC_5V_N führt zum Sternpunkt (NT8).\n"
                   "Neu in A3: R419 (100 Ω) verbindet die Masse der CAN-Stecker\n"
                   "(CAN_GND) mit LOGIC_GND; D409 schützt den LED-Datenausgang.",
           1.6, color="#333")
