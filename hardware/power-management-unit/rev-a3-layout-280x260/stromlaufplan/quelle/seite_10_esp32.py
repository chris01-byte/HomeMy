"""Seite 10: ESP32-S3 U10 mit allen GPIO-Netzen, 3,3-V-Regler U12, Wächter U26, Service-UART J21/U65."""
NUMBER = 10
TITLE = "ESP32-S3, 3,3-V-Versorgung und Service"

HEAD = "#555"


def draw(p):
    # ================= ESP32-S3 U10 =================
    ux, uy = 64, 26
    left = ["IO21", None, None,
            "IO1", "IO2", "IO4", "IO5", "IO6", "IO7", "IO8", None, None,
            "IO35", "IO36", "IO37", "IO38", "IO39", "IO40", "IO42", "IO15", "IO47", "IO48"]
    right = ["TXD0_IO43", None, None, None, "RXD0_IO44", None, None, None, None,
             "IO11", "IO12", "IO13", "IO14", None,
             "IO17", "IO16", None, None, "IO41", None, "IO18", None, "IO9", "IO10", None]
    top = ["3V3"] + [None] * 8 + ["IO0_BOOT", "EN", None]
    nc_bottom = ["IO3_STRAP", "IO45_STRAP", "IO46_STRAP", "IO19_USB_DN", "IO20_USB_DP"]
    bottom = ["GND", "EP_GND", None] + nc_bottom
    u10 = p.ic("U10", ux, uy, w=26, left=left, right=right, top=top, bottom=bottom,
               text="ESP32-S3-WROOM-1-N8", lab=(-6, -3))
    xl, xr = ux - 2, ux + 28          # Pin-Enden links / rechts

    # Versorgung und Abblockung des Moduls
    p.supply(u10["3V3"], "V3V3")
    for ref, x in (("C239", 69), ("C205", 74), ("C240", 79)):
        c = p.add(ref, "C", x, 14, rot=90, lab="right")
        p.supply(c["1"], "V3V3")
        p.gnd(c["2"])
    p.note(68, 9, "Abblockung U10", 1.4, color=HEAD)
    gx = u10["GND"].x
    gy = u10["GND"].y + 2
    p.wire(u10["GND"], (gx, gy), (gx + 1, gy), (gx + 2, gy), u10["EP_GND"])
    p.gnd((gx + 1, gy))
    for r in nc_bottom:
        p.nc(u10[r])
    p.note(u10["IO3_STRAP"].x - 1, gy + 3.5, "offen: Strapping-Pins IO3/IO45/IO46,\nUSB D−/D+",
           1.4, color=HEAD)

    # ----- Eingänge links: Taster, Analogwerte, Fehler- und Statusmeldungen
    def inp(role, net):
        pin = u10[role]
        p.wire(pin, (xl - 3, pin.y))
        p.label((xl - 3, pin.y), net, "left")

    r221 = p.add("R221", "R", xl - 3, uy - 2, rot=90, lab="left")
    p.supply(r221["1"], "V3V3")
    p.wire(u10["IO21"], r221["2"])
    p.label(r221["2"], "BUTTON_INT_N", "left")
    for role, net in (("IO1", "TEMP_MAIN_ADC"), ("IO2", "TEMP_MOTION_ADC"), ("IO4", "CHOP_TEMP_ADC"),
                      ("IO5", "MOTION_IMON_ADC"), ("IO6", "MOTION_BUS_ADC"), ("IO7", "SYS_BUS_ADC"),
                      ("IO8", "HALL_ADC"),
                      ("IO39", "CHOP_ACTIVE_N"), ("IO40", "INA_ALERT_N"),
                      ("IO42", "MOTION_ARMED_SENSE"), ("IO15", "PC_EFUSE_FAULT_GPIO_N"),
                      ("IO47", "MOTION_PERMIT_SENSE"), ("IO48", "CHOP_READY_GPIO_N")):
        inp(role, net)
    # A3: Schutzwiderstände vor den vier Fehlereingängen (R410 330 kΩ, R411–R413 100 kΩ)
    for role, net, ref in (("IO35", "MAIN_FAULT_GPIO_N", "R410"), ("IO36", "MOTION_FLT_N", "R411"),
                           ("IO37", "MOTION_TEMP_FLT_N", "R412"), ("IO38", "CHOP_FAULT_N", "R413")):
        pin = u10[role]
        r = p.add(ref, "R", xl - 5, pin.y, lab=(0, -0.75), text="")
        p.wire(r["2"], pin)
        p.label(r["1"], net, "left")
    p.note(xl - 1, u10["IO48"].y + 2.2, "A3: R410 330 kΩ, R411–R413 100 kΩ;\nIO8, IO15, IO47, IO48 neu belegt", 1.4,
           anchor="end", color=HEAD)
    p.note(xl - 1, u10["IO1"].y - 2, "Analogeingänge (ADC)", 1.4, anchor="end", color=HEAD)
    p.note(xl - 1, u10["IO35"].y - 2, "Fehler- und Statuseingänge", 1.4, anchor="end", color=HEAD)

    # ----- Ausgänge rechts: Motion-Steuerung, CAN, LED, I²C
    def out(role, net):
        pin = u10[role]
        p.wire(pin, (xr + 3, pin.y))
        p.label((xr + 3, pin.y), net, "right")

    for role, net in (("IO11", "ESP_MOTION_REQUEST"), ("IO12", "ESP_MOTION_RESET"), ("IO13", "ESP_WDI"),
                      ("IO14", "ESP_MAIN_HOLD"), ("IO17", "CAN_TX"), ("IO41", "CAN_STB"),
                      ("IO18", "LED_DATA_3V3"), ("IO9", "I2C_SDA"), ("IO10", "I2C_SCL")):
        out(role, net)
    y_rx = u10["IO16"].y
    tp32 = p.add("TP32", "TP", xr + 2, y_rx, rot=180, lab="below")
    p.wire(u10["IO16"], tp32["1"], (xr + 3, y_rx))
    p.label((xr + 3, y_rx), "CAN_RX", "right")
    p.note(xr + 1, u10["IO11"].y - 2, "Motion, Watchdog, Selbsthaltung", 1.4, color=HEAD)
    p.note(xr + 1, u10["IO17"].y - 2, "CAN", 1.4, color=HEAD)
    p.note(xr + 1, u10["IO18"].y - 2, "LED-Daten", 1.4, color=HEAD)
    p.note(xr + 1, u10["IO9"].y - 2, "I²C", 1.4, color=HEAD)

    # ================= Service-UART J21 mit Trennschalter U65 =================
    j21 = p.conn("J21", 154, 9, side="left", text="Service-UART",
                 order=["ESP_BOOT_N", "ESP_CHIP_EN", "ESP_UART_TX", "ESP_UART_RX", "LOGIC_GND"])
    u65 = p.ic("U65", 112, 26, w=14, left=["D2", "D1"], right=["S2", "S1"],
               top=["VDD", None, "D3", "S3", "D4", "S4"],
               bottom=["GND", "SEL3", "SEL4", None, "SEL1", "SEL2"],
               text="TMUX1511PWR", lab=(7.5, -5.5))
    # MCU-seitig: TX mit 100 kΩ nach Masse, RX (A3) mit 10 kΩ nach V3V3
    r264 = p.add("R264", "R", 98, 28, rot=90, lab="right")
    p.wire(u10["TXD0_IO43"], r264["1"], u65["D2"])
    p.gnd(r264["2"])
    r263 = p.add("R263", "R", 105, 36, rot=270, lab="left")
    p.wire(u10["RXD0_IO44"], r263["1"], (107, 36), (107, 30), u65["D1"])
    p.supply(r263["2"], "V3V3")
    # steckerseitig
    p.wire(j21["ESP_UART_TX"], (142, 15), (142, 28), u65["S2"])
    p.wire(j21["ESP_UART_RX"], (144, 17), (144, 30), u65["S1"])
    p.gnd(j21["LOGIC_GND"])
    for r in ("D3", "S3", "D4", "S4"):
        p.nc(u65[r])
    p.supply(u65["VDD"], "V3V3")
    c258 = p.add("C258", "C", 136, 18, rot=90, lab="right")
    p.supply(c258["1"], "V3V3")
    p.gnd(c258["2"])
    gy = 36
    p.wire(u65["GND"], (114, gy), (116, gy), (118, gy))
    p.wire(u65["SEL3"], (116, gy))
    p.wire(u65["SEL4"], (118, gy))
    p.gnd((114, gy))
    p.wire(u65["SEL1"], (122, gy), (124, gy), (128, gy))
    p.wire(u65["SEL2"], (124, gy))
    p.label((128, gy), "SW_RESET_N", "right")
    # BOOT (GPIO0) und EN als trockene Kontakte am Stecker
    r220 = p.add("R220", "R", 126, 7, rot=90, lab="left")
    p.supply(r220["1"], "V3V3")
    p.wire(u10["IO0_BOOT"], (u10["IO0_BOOT"].x, 11), r220["2"], j21["ESP_BOOT_N"])
    r219 = p.add("R219", "R", 130, 13, rot=90, lab="right")
    p.wire(u10["EN"], (u10["EN"].x, 13), (94, 13), r219["1"], j21["ESP_CHIP_EN"])
    p.gnd(r219["2"])
    p.label((94, 13), "ESP_CHIP_EN", "down")
    p.frame(108, 3.5, 160, 41, "Service-UART J21, Trennschalter U65")

    # ================= 3,3-V-Regler U12 und Spannungswächter U26 =================
    u12 = p.ic("U12", 19, 10, w=8, left=["IN"], right=["OUT_TAB"], bottom=["GND"], text="TLV1117LV33DCYR")
    c237 = p.add("C237", "C", 9, 12, rot=90, lab="left")
    c207 = p.add("C207", "C", 13, 12, rot=90, lab="right")
    p.supply((5, 12), "V5V")
    p.wire((5, 12), c237["1"], c207["1"], u12["IN"])
    c238 = p.add("C238", "C", 33, 12, rot=90, lab="right")
    c405 = p.add("C405", "C", 38, 12, rot=90, lab="right")      # A3: zusätzliche Stützkondensatoren an V3V3
    c402 = p.add("C402", "C", 43.5, 12, rot=90, lab="right")
    p.wire(u12["OUT_TAB"], c238["1"], c405["1"], c402["1"], (48, 12))
    p.supply((48, 12), "V3V3")
    for g in (c237["2"], c207["2"], u12["GND"], c238["2"], c405["2"], c402["2"]):
        p.gnd(g)
    u26 = p.ic("U26", 19, 28, w=10, left=["VDD"], right=["RESET_N"], bottom=["GND"], text="TPS3839G33DBZR")
    c221 = p.add("C221", "C", 13, 30, rot=90, lab="left")
    p.supply((9, 30), "V3V3")
    p.wire((9, 30), c221["1"], u26["VDD"])
    p.gnd(c221["2"])
    p.gnd(u26["GND"])
    p.wire(u26["RESET_N"], (36, 30))
    p.label((36, 30), "SW_RESET_N", "right")
    p.frame(3.5, 3.5, 50.5, 40, "3,3-V-Regler U12, Spannungswächter U26")

    # ================= Funktion =================
    p.note(5, 47, "Funktion", 2.0, bold=True, color="#111")
    p.note(5, 50, "U10 (ESP32-S3-WROOM-1-N8) überwacht die PMU: Analogwerte über die\n"
                    "Trennschalter auf Seite 11, Fehler- und Statusmeldungen der Leistungs-\n"
                    "teile, Strom/Spannung per I²C (INA228). Er hält die Hauptversorgung\n"
                    "(ESP_MAIN_HOLD), fordert Motion an, bedient den Watchdog und\n"
                    "kommuniziert über CAN; Strapping-Pins IO3/45/46 bleiben offen.\n"
                    "U12 erzeugt V3V3 aus dem externen 5-V-Wandler (V5V, max. 5,5 V).\n"
                    "U26 überwacht V3V3 (Schwelle 3,08 V, 120–350 ms Verzögerung) und\n"
                    "liefert SW_RESET_N; damit schalten U60, U65 und die LED-Freigabe\n"
                    "erst bei gültiger 3,3-V-Versorgung durch.\n"
                    "J21 ist nur UART-Service ohne Stromeinspeisung: U65 trennt TX/RX\n"
                    "bei abgeschalteter Platine; R264 zieht TX auf Masse, R263 (A3) RX auf\n"
                    "V3V3. BOOT (GPIO0) und EN nur potentialfrei gegen Pin 1 (GND) tasten.\n"
                    "Neu in A3: IO8 Ladestrom (Hall-Sensor), IO15 Fehler der PC-eFuse,\n"
                    "IO47 Freigabeschleife J22, IO48 Chopper bereit; Schutzwiderstände\n"
                    "R410–R413 vor IO35–IO38.",
           1.6, color="#333")
