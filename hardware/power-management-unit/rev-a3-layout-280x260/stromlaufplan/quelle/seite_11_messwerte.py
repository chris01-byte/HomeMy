"""Seite 11: Messwerte – INA228 am Hauptshunt, NTC-Temperaturen, Analogschalter U60 mit Busspannungsteilern."""
NUMBER = 11
TITLE = "Messwerte: INA228, Busspannungen, Temperaturen"


def draw(p):
    # ================= INA228: Strom und Spannung am Hauptshunt =================
    u11 = p.ic("U11", 44, 14, w=12,
               left=["IN+", None, "IN-", None, "VBUS"],
               right=["SDA", None, None, None, "SCL", None, None, None, "ALERT"],
               top=["VS"], bottom=["GND", "A0", "A1"],
               text="INA228AIDGSR", lab=(-4, 3))
    p.supply(u11["VS"], "V3V3")
    c206 = p.add("C206", "C", 38, 7, rot=90, lab="left")
    p.supply(c206["1"], "V3V3")
    p.gnd(c206["2"])
    # Kelvin-Filter (eigene 10-Ω-Widerstände, getrennt vom LM74930)
    r223 = p.add("R223", "R", 24, 16, lab="above")
    r224 = p.add("R224", "R", 24, 20, lab="below")
    c241 = p.add("C241", "C", 34, 16, rot=90, lab="right")
    p.label(r223["1"], "MAIN_KELVIN_P", "left")
    p.label(r224["1"], "MAIN_KELVIN_N", "left")
    p.wire(r223["2"], c241["1"], u11["IN+"])
    p.wire(r224["2"], c241["2"], u11["IN-"])
    # VBUS: Akkuspannung hinter dem Shunt
    r225 = p.add("R225", "R", 24, 24, lab="below")
    c242 = p.add("C242", "C", 37, 24, rot=90, lab="right", text="10nF 100V")
    p.label(r225["1"], "BATT_SENSED_P", "left")
    p.wire(r225["2"], c242["1"], u11["VBUS"])
    p.gnd(c242["2"])
    # Adresse
    p.wire(u11["GND"], (46, 38), (48, 38), (50, 38))
    p.wire(u11["A0"], (48, 38))
    p.wire(u11["A1"], (50, 38))
    p.gnd((48, 38))
    p.note(51.5, 39.5, "A0 = A1 = GND → I²C-Adresse 0x40", 1.4, color="#444")
    # I²C mit Pull-ups, Service-Stecker J23, ALERT
    j23 = p.conn("J23", 82, 14, side="left", text="I²C-Service")
    r226 = p.add("R226", "R", 62, 12, rot=90, lab="left")
    r227 = p.add("R227", "R", 62, 20, rot=90, lab="left")
    r228 = p.add("R228", "R", 62, 28, rot=90, lab="left")
    for r in (r226, r227, r228):
        p.supply(r["1"], "V3V3")
    p.wire(u11["SDA"], r226["2"], (66, 16), j23["I2C_SDA"])
    p.label((66, 16), "I2C_SDA", "down")
    p.wire(u11["SCL"], r227["2"], (66, 24), (76, 24), (76, 18), j23["I2C_SCL"])
    p.label((66, 24), "I2C_SCL", "down")
    p.gnd(j23["LOGIC_GND"])
    p.wire(u11["ALERT"], r228["2"], (66, 32))
    p.label((66, 32), "INA_ALERT_N", "right")
    p.frame(4, 3.5, 90, 42, "Strom und Spannung am Hauptshunt RSH1 (INA228)")

    # ================= NTC-Temperaturfühler =================
    for th, rb, cc, x, net, txt in (("TH20", "R260", "C252", 104, "TEMP_MAIN_ADC", "TH20: bei Q1–Q6 (Hauptschalter)"),
                                    ("TH21", "R261", "C253", 132, "TEMP_MOTION_ADC", "TH21: bei Q7–Q10 (Motion-Gate)")):
        r = p.add(rb, "R", x, 10, rot=90, lab="right")
        t = p.add(th, "NTC", x, 18, rot=90, lab="right", text="10k NTC")
        c = p.add(cc, "C", x + 7, 18, rot=90, lab="right")
        p.supply(r["1"], "V3V3")
        p.wire(r["2"], t["1"])
        p.wire(t["1"], c["1"], (x + 12, 18))
        p.label((x + 12, 18), net, "right")
        p.gnd(t["2"])
        p.gnd(c["2"])
        p.note(x - 2, 30, txt, 1.5, color="#444")
    p.frame(94, 3.5, 158, 34, "Temperaturen der MOSFET-Bänke (NTC 10 kΩ, B 3380 K)")

    # ================= Analogschalter U60 =================
    u60 = p.ic("U60", 48, 58, w=14,
               left=["S1"] + [None] * 4 + ["S2"] + [None] * 4 + ["S3"] + [None] * 4 + ["S4"],
               right=["D1"] + [None] * 4 + ["D2"] + [None] * 4 + ["D3"] + [None] * 4 + ["D4"],
               top=["VDD"], bottom=["SEL1", "SEL2", "SEL3", "SEL4", None, "GND"],
               text="TMUX1511PWR", lab=(-4, -1))
    p.supply(u60["VDD"], "V3V3")
    c234 = p.add("C234", "C", 56, 50, rot=90, lab="right")
    p.supply(c234["1"], "V3V3")
    p.gnd(c234["2"])
    p.gnd(u60["GND"])
    for s in ("SEL1", "SEL2", "SEL3", "SEL4"):
        p.wire(u60[s], (u60[s].x, 96))
    p.wire((56, 96), (54, 96), (52, 96), (50, 96), (46, 96))
    p.label((46, 96), "SW_RESET_N", "left")
    # Busspannungsteiler 200 kΩ / 10 kΩ
    for (ra, rb, rl, cf, y, net, sp) in (("R250", "R251", "R252", "C247", 60, "SYS_BUS_P", "S1"),
                                         ("R254", "R255", "R256", "C249", 70, "MOTION_BUS_P", "S2")):
        r1 = p.add(ra, "R", 20, y)
        r2 = p.add(rb, "R", 27, y)
        r3 = p.add(rl, "R", 36, y, rot=90, lab="left")
        c = p.add(cf, "C", 40, y, rot=90, lab="right")
        p.label(r1["1"], net, "left")
        p.wire(r1["2"], r2["1"])
        p.wire(r2["2"], r3["1"], c["1"], u60[sp])
        p.gnd(r3["2"])
        p.gnd(c["2"])
    p.wire(u60["S3"], (38, 80))
    p.label((38, 80), "MOTION_IMON_INPUT", "left")
    p.wire(u60["S4"], (38, 90))
    p.label((38, 90), "MAIN_FAULT_N", "left")
    # ADC-Seite: 100-kΩ-Pulldowns und Ladekondensatoren
    for (rp, cf, y, net, dp) in (("R253", "C248", 60, "SYS_BUS_ADC", "D1"),
                                 ("R257", "C250", 70, "MOTION_BUS_ADC", "D2"),
                                 ("R258", "C251", 80, "MOTION_IMON_ADC", "D3")):
        r = p.add(rp, "R", 68, y, rot=90, lab="left")
        c = p.add(cf, "C", 72, y, rot=90, lab="right")
        p.wire(u60[dp], r["1"], c["1"], (77, y))
        p.label((77, y), net, "right")
        p.gnd(r["2"])
        p.gnd(c["2"])
    r259 = p.add("R259", "R", 68, 90, rot=90, lab="left")
    p.wire(u60["D4"], r259["1"], (72, 90))
    p.label((72, 90), "MAIN_FAULT_GPIO_N", "right")
    p.gnd(r259["2"])
    p.note(9, 76, "Teiler 2 × 100 kΩ / 10 kΩ;\nmit 100 kΩ am ADC: 1/23", 1.4, color="#444")
    p.frame(4, 45, 92, 102, "Analogschalter U60: Messsignale zum ESP32")

    # ================= Funktion =================
    # ================= A3: Eingang für den Hall-Stromsensor (Ladestrom) =================
    p.frame(96, 64, 160, 101, "A3: Eingang für den Hall-Stromsensor (Ladestrom)")
    p.note(97.5, 67.5, "U401 begrenzt den Strom zum Sensor auf rund 40 mA: Ein Kurzschluss im Kabel zieht V3V3 nicht herunter.",
           1.4, color="#444")
    u401 = p.ic("U401", 106, 72, w=10, left=[None, "VIN", "ON"], right=[None, "VOUT", "OC_N"], bottom=["GND"],
                text="TPS22943 · Strombegrenzung")
    j24 = p.conn("J24", 150, 72, side="left", pitch=4, order=["VDD", "OUT", "GND", "MP_MP"], text="Hall-Sensor")
    p.supply((100, 76), "V3V3")
    p.wire((100, 76), (102, 76), u401["VIN"])
    p.wire((102, 76), (102, 78), u401["ON"])
    p.nc(u401["OC_N"])
    p.gnd(u401["GND"])
    c403 = p.add("C403", "C", 124, 76, rot=90, lab="right")
    d403 = p.add("D403", "ESD", 131, 76, rot=90, lab="right", text="ESD")
    p.wire(u401["VOUT"], c403["1"], d403["1"], j24["VDD"])
    p.gnd(c403["2"])
    p.gnd(d403["2"])
    d402 = p.add("D402", "ESD", 136, 92, rot=90, lab="right", text="ESD")
    r403 = p.add("R403", "R", 130, 92, rot=90, lab="right")
    r404 = p.add("R404", "R", 126, 92, rot=180)
    c404 = p.add("C404", "C", 118, 92, rot=90, lab="right")
    p.wire(j24["OUT"], (142, 80), (142, 92), d402["1"], r403["1"], r404["1"])
    p.wire(r404["2"], c404["1"], (114, 92))
    p.label((114, 92), "HALL_ADC", "left")
    for g in (d402["2"], r403["2"], c404["2"]):
        p.gnd(g)
    p.wire(j24["GND"], (146, 84), (146, 88), j24["MP_MP"])
    p.gnd((146, 88))

    p.note(98, 46, "Funktion", 2.0, bold=True, color="#111")
    p.note(98, 49, "U11 (INA228) misst den Akkustrom am Hauptshunt RSH1 über eigene\n"
                   "Kelvin-Leitungen und Filter R223/R224/C241 (Eckfrequenz ≈ 80 kHz)\n"
                   "sowie die Akkuspannung BATT_SENSED_P (R225/C242). Adresse 0x40,\n"
                   "Messbereich ±163,84 mV; Daten per I²C an den ESP32, Grenzwert-\n"
                   "meldung über INA_ALERT_N. J23 ist ein I²C-Servicezugang.\n"
                   "TH20/TH21 (10-kΩ-NTC mit 10-kΩ-Vorwiderstand) liefern die\n"
                   "Temperatur der beiden MOSFET-Bänke an ADC-Eingänge des ESP32.\n"
                   "U60 trennt vier Signale, die auch bei abgeschaltetem 3,3-V-Netz\n"
                   "anliegen können (SYS- und Motion-Bus-Teiler, Motion-IMON,\n"
                   "Hauptfehler), vom ESP32. Alle Schalter folgen SW_RESET_N, also\n"
                   "dem Spannungswächter der 3,3-V-Versorgung (U26, Seite 10).\n"
                   "Teiler 200 kΩ / 10 kΩ, mit 100-kΩ-ADC-Pulldown 1/23: 42 V → 1,83 V.\n"
                   "Neu in A3: J24 nimmt den Hall-Stromsensor für den Ladestrom auf\n"
                   "(HALL_ADC an IO8); R259 ist jetzt 330 kΩ.",
           1.6, color="#333")
