"""Seite 6: eFuses U3 (PC-Wandler) und U4 (5-V-Wandler), Ausgänge J9/J10."""
NUMBER = 6
TITLE = "eFuses für PC- und 5-V-Wandler"

# Zwei gleich aufgebaute Kanäle, untereinander. Y = Höhe der Eingangs-/Ausgangsleitung.
KANAELE = [
    dict(Y=11, u="U3", cin="C21", cdvdt="C20", cout="C22", rilim="R40", uv=("R41", "R42"), ov=("R43", "R44"),
         shdn=("R45", "R46"), pg=("R47", "R48"), tpout="TP11", tppg="TP38", tpflt="TP37", j="J9", jn="PC_N",
         jtext="Ausgang", ilim="≈ 2,98 A", dout="D405", flt=("R408", "R409", "PC_EFUSE_FAULT_GPIO_N"), extern="PC-Wandler 12 V\n(extern)", rahmen="Kanal 1: PC-Wandler 12 V"),
    dict(Y=61, u="U4", cin="C26", cdvdt="C25", cout="C27", rilim="R50", uv=("R51", "R52"), ov=("R53", "R54"),
         shdn=("R55", "R56"), pg=("R57", "R58"), tpout="TP12", tppg="TP40", tpflt="TP39", j="J10", jn="LOGIC_BUCK_N",
         jtext="Ausgang", ilim="≈ 1,98 A", dout="D406", flt=None, extern="5-V-Logikwandler\n(extern), Ausgang\nzurück über J11 (V5V)", rahmen="Kanal 2: 5-V-Logikwandler"),
]

XB = 11      # gemeinsame SYS_BUS_P-Schiene links
XR = 19      # Abgriff für die Eingangsteiler
X0 = 50      # linke Kante der eFuse
XN = 31      # Teilerknoten


def kanal(p, k):
    Y = k["Y"]
    y0 = Y - 2
    p.frame(13, Y - 7, 118, Y + 39, k["rahmen"])
    u = p.ic(k["u"], X0, y0, w=20,
             left=["IN", "IN_SYS", None, "UVLO", None, None, None, None, "OVP", None, None, None, None, "SHDN"],
             right=["OUT", None, None, "PGTH", None, "PGOOD", None, "FLT_N", None, None,
                    "B_GATE", "DRV", "MODE", "IMON"],
             bottom=["GND", "EP_GND", None, "DVDT", None, None, "ILIM", None, "NC"],
             text="TPS26631 · eFuse, Latch-off", lab=(-4.5, -18.2))
    # ---- Eingang: SYS_BUS_P -> C_in -> IN / IN_SYS
    cin = p.add(k["cin"], "C", 15, Y, rot=90, text="100nF")
    p.gnd(cin["2"], "BATT_N")
    p.wire((XB, Y), (15, Y), (XR, Y), (X0 - 4, Y), u["IN"], heavy=True)
    p.wire(u["IN_SYS"], (X0 - 4, Y + 2), (X0 - 4, Y))
    # ---- Eingangsteiler UVLO / OVP / SHDN aus SYS_BUS_P
    rows = [(k["uv"], u["UVLO"], "Unterspannung: Start bei 24,1 V"),
            (k["ov"], u["OVP"], "Überspannung: Abschalten bei 46,1 V"),
            (k["shdn"], u["SHDN"], "SHDN aus SYS: Latch-Reset durch Aus/Ein")]
    p.wire((XR, Y), (XR, rows[0][1].y), (XR, rows[1][1].y), (XR, rows[2][1].y))
    for (rt, rb), pin, txt in rows:
        yr = pin.y
        top = p.add(rt, "R", 23, yr)
        bot = p.add(rb, "R", XN, yr + 1, rot=90)
        p.wire((XR, yr), top["1"])
        p.wire(top["2"], (XN, yr), pin)
        p.wire((XN, yr), bot["1"])
        p.gnd(bot["2"], "BATT_N")
        p.note(XN + 3, yr - 0.8, txt, 1.3)
    # ---- Masse, dV/dt, Strombegrenzung, offene Anschlüsse
    yb = u["GND"].y
    p.wire(u["GND"], (X0 + 2, yb + 2))
    p.wire(u["EP_GND"], (X0 + 4, yb + 2), (X0 + 2, yb + 2))
    p.gnd((X0 + 2, yb + 2), "BATT_N")
    cdv = p.add(k["cdvdt"], "C", X0 + 8, yb + 1, rot=90)
    p.wire(u["DVDT"], cdv["1"])
    p.gnd(cdv["2"], "BATT_N")
    ril = p.add(k["rilim"], "R", X0 + 14, yb + 1, rot=90)
    p.wire(u["ILIM"], ril["1"])
    p.gnd(ril["2"], "BATT_N")
    p.note(X0 + 15, yb + 4.6, k["ilim"], 1.3)
    p.note(X0 + 9, yb + 4.6, "≈ 18 ms", 1.3)
    for r in ("NC", "B_GATE", "DRV", "MODE", "IMON"):
        p.nc(u[r])
    # ---- Ausgang: OUT -> PGTH-Teiler, C_out, Testpunkt -> Steckverbinder
    xo = u["OUT"].x
    j = p.conn(k["j"], xo + 38, Y - 2, side="left", text=k["jtext"])
    jp = [r for r in j.pins if r != k["jn"]][0]
    p.wire(u["OUT"], (xo + 12, Y), (xo + 18, Y), (xo + 22, Y), (xo + 27, Y), j[jp], heavy=True)
    p.wire(j[k["jn"]], (xo + 33, Y + 2))
    p.gnd((xo + 33, Y + 2), k["jn"])
    # A3: Schottky-Diode gegen negative Spitzen am Wandlereingang
    dout = p.add(k["dout"], "DS", xo + 27, Y + 4, rot=270, lab="right", text="100 V 2 A")
    p.gnd(dout["A"], "BATT_N")
    rpt = p.add(k["pg"][0], "R", xo + 12, Y + 1, rot=90)
    rpb = p.add(k["pg"][1], "R", xo + 12, Y + 7, rot=90)
    p.wire((xo + 12, Y), rpt["1"])
    p.wire(rpt["2"], (xo + 12, Y + 6), rpb["1"])
    p.wire((xo + 12, Y + 6), u["PGTH"])
    p.gnd(rpb["2"], "BATT_N")
    cout = p.add(k["cout"], "C", xo + 18, Y, rot=90)
    p.gnd(cout["2"], "BATT_N")
    jx1 = j.body[2]
    p.box(jx1 + 8, Y - 3, jx1 + 26, Y + 5, k["extern"])
    p.arrow((jx1, Y + 1), (jx1 + 8, Y + 1))
    tpo = p.add(k["tpout"], "TP", xo + 22, Y - 1, lab="right")
    p.wire((xo + 22, Y), tpo["1"])
    # ---- Statusausgänge nur auf Testpunkte
    for tp, role in ((k["tppg"], "PGOOD"), (k["tpflt"], "FLT_N")):
        if role == "FLT_N" and k["flt"]:
            # A3: Fehlermeldung zusätzlich über Pull-up und Serienwiderstand an den ESP32
            rpu, rser, netz = k["flt"]
            yf = Y + 20
            t = p.add(tp, "TP", xo + 7, yf, rot=180, lab="right")
            ru = p.add(rpu, "R", xo + 18, yf - 4, rot=90, lab="right")
            rs = p.add(rser, "R", xo + 21, yf)
            p.supply(ru["1"], "V3V3")
            p.wire(u[role], (xo + 2, u[role].y), (xo + 2, yf), t["1"], ru["2"], rs["1"])
            p.label(rs["2"], netz, "right")
            continue
        t = p.add(tp, "TP", xo + 1, u[role].y, rot=90, lab="right")
        p.wire(u[role], t["1"])


def draw(p):
    p.label((XB, KANAELE[0]["Y"]), "SYS_BUS_P", "left")
    p.wire((XB, KANAELE[0]["Y"]), (XB, KANAELE[1]["Y"]), heavy=True)
    for k in KANAELE:
        kanal(p, k)

    p.note(121, 25, "Funktion", 2.0, bold=True, color="#111")
    p.note(121, 28, "U3 und U4 (TPS26631) sind gleich aufgebaute eFuses am SYS_BUS_P.\n"
                    "U3 speist den externen 12-V-PC-Wandler (J9), U4 den externen\n"
                    "5-V-Logikwandler (J10). Betrieb mit Latch-off (MODE offen);\n"
                    "B_GATE und DRV offen, IN und IN_SYS verbunden: kein eigener\n"
                    "Rückstromschutz, die Sperre zum Akku bildet der Hauptschalter (S. 2).\n"
                    "Strombegrenzung über ILIM: 6,04 kΩ ≈ 2,98 A (PC), 9,09 kΩ ≈ 1,98 A\n"
                    "(5 V); Überlastimpulse bis etwa zum Doppelten werden kurz zugelassen.\n"
                    "Teiler 191 k/10 k: Start ab 24,1 V; 402 k/10 k: Abschalten ab 49,4 V.\n"
                    "SHDN über 1 MΩ/82 kΩ aus SYS_BUS_P: der 5-V-Zweig startet ohne\n"
                    "ESP32; ein Latch-off wird nur durch Aus-/Einschalten zurückgesetzt.\n"
                    "dV/dt 22 nF: ≈ 18 ms Anlauf auf 42 V. PGTH-Teiler 191 k/10 k am\n"
                    "Ausgang. PGOOD führt nur auf Testpunkte.\n"
                    "Neu in A3: FLT_N von U3 geht über R408/R409 an den ESP32 (IO15).\n"
                    "D405/D406 leiten negative Spitzen an den Wandlereingängen ab.", 1.6, color="#333")
