"""Seite 4: MOTION_BUS_P mit Abgängen J3–J8, Bus-Kondensatoren und Bremschopper-Leistungsteil (Q40, U33)."""
import spl

NUMBER = 4
TITLE = "Motion-Bus, Abgänge und Bremschopper-Leistungsteil"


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


def draw(p):
    BUS = 13          # Sammelschiene MOTION_BUS_P (oben)
    RB, RN = 57, 83   # Chopper: Busschiene oben, CHOPPER_N unten
    DR = RB + 11      # Drainknoten CHOP_DRAIN
    GY = DR + 3       # Gate-Leitung CHOP_GATE

    # ---------------- Sammelschiene MOTION_BUS_P mit Messpunkt und (A3) Platz für einen Entladewiderstand
    p.label((12, BUS), "MOTION_BUS_P", "left")
    tp10 = p.add("TP10", "TP", 16, BUS - 2, lab="right")
    r415 = p.add("R415", "R", 30, BUS, rot=90, lab="right")
    p.gnd(r415["2"], "BATT_N")
    p.note(33, BUS + 5.2, "Entladewiderstand, Platz (A3)", 1.3)
    drops = [50, 70, 90, 112]
    p.wire((12, BUS), (16, BUS), (30, BUS), *[(x, BUS) for x in drops], (159, BUS), (159, RB), heavy=True)
    p.wire((16, BUS), tp10["1"])

    # ---------------- Abgänge: Arme, Fahrantrieb, Lift-Wandler
    j3 = p.conn("J3", drops[0] + 2, 17, side="left", text="Arm links +", lab="right")
    j4 = p.conn("J4", drops[0] + 2, 24, side="left", text="Arm links −", lab="right")
    j5 = p.conn("J5", drops[1] + 2, 17, side="left", text="Arm rechts +", lab="right")
    j6 = p.conn("J6", drops[1] + 2, 24, side="left", text="Arm rechts −", lab="right")
    j7 = p.conn("J7", drops[2] + 2, 15, side="left", pitch=4, text="Fahrantrieb 2 × ESS23", lab="right")
    j8 = p.conn("J8", drops[3] + 2, 15, side="left", pitch=4, text="Lift-Wandler 24 V", lab="right")
    for x, j in zip(drops, (j3, j5, j7, j8)):
        p.wire((x, BUS), j["MOTION_BUS_P"], heavy=True)
    for j, net in ((j4, "ARM_L_N"), (j6, "ARM_R_N"), (j7, "DRIVE_N"), (j8, "LIFT_N")):
        pin = j[net]
        end = p.wire(pin, (pin.x - 3, pin.y), heavy=True)
        p.label(end, net, "left")

    # ---------------- Messabgriff 24-V-Lift (J13 unbestückt)
    p.frame(127, 16, 156, 34, "Messabgriff Lift 24 V (nur Messung)")
    j13 = p.conn("J13", 142, 20, side="left", pitch=4, text="unbestückt", lab="right")
    tp35 = p.add("TP35", "TP", 136, 24, rot=270, lab="above")
    tp36 = p.add("TP36", "TP", 136, 28, rot=270, lab="below")
    p.wire(j13["LIFT_24V_SAMPLE"], tp35["1"])
    p.wire(j13["LIFT_24V_N"], tp36["1"])

    # ---------------- Bremschopper-Leistungsteil
    p.frame(46, RB - 7, 161, RN + 7, "Bremschopper: Gate-Treiber, Leistungsteil und Bus-Kondensatoren")
    # Busschiene (rechts herunter) mit Bus-Kondensatoren, TVS und Entladewiderstand
    cx = {"C312": 156, "C313": 149, "D60": 142, "R332": 135}
    cy = (RB + RN) // 2 - 2
    p.wire((159, RB), *[(cx[k], RB) for k in ("C312", "C313", "D60", "R332")], (120, RB), (116, RB), heavy=True)
    c312 = zweipol(p, "C312", "CP", cx["C312"], cy, rot=90)
    c313 = zweipol(p, "C313", "CP", cx["C313"], cy, rot=90)
    d60 = p.add("D60", "DZ", cx["D60"], cy + 4, rot=270)
    r332 = zweipol(p, "R332", "R", cx["R332"], cy, rot=90, text="22.0k")
    for c in (c312, c313):
        p.wire((c["1"].x, RB), c["1"], heavy=True)
        p.wire(c["2"], (c["2"].x, RN), heavy=True)
    p.wire((cx["D60"], RB), d60["K"])
    p.wire(d60["A"], (cx["D60"], RN))
    p.wire((cx["R332"], RB), r332["1"])
    p.wire(r332["2"], (cx["R332"], RN))

    # Widerstandsbank J12, Freilaufdiode D63, Chopper-FET Q40, Drain-Klemmung D61
    j12 = p.conn("J12", 122, DR - 8, side="left", pitch=4, text="Bremswiderstand 4,1 Ω", lab="right")
    p.wire((120, RB), j12["MOTION_BUS_P"], heavy=True)
    d63 = p.add("D63", "DS", 116, DR - 4, rot=270, lab="left")
    p.wire((116, RB), d63["K"], heavy=True)
    q40 = p.add("Q40", "NMOS", 101, GY, body_diode=True, text="IPT015N10N5", lab=(0.9, 3.8))
    d61 = p.add("D61", "DZ", 110, GY + 5, rot=270)
    p.wire(q40["D"], (110, DR), (116, DR), j12["CHOP_DRAIN"], heavy=True)
    p.wire(d63["A"], (116, DR), heavy=True)
    p.wire((110, DR), d61["K"])
    p.wire(q40["S"], (104, RN), heavy=True)
    p.wire(d61["A"], (110, RN))
    rail_n = [(104, RN), (110, RN), (128, RN), (cx["R332"], RN), (cx["D60"], RN), (cx["C313"], RN), (cx["C312"], RN)]
    p.wire(*rail_n, heavy=True)
    p.gnd((128, RN), "CHOPPER_N")
    p.note(130.5, RN + 3.4, "→ NT7 / NT10, Seite 13", 1.3)

    # Gate-Treiber U33 mit Ein-/Ausschaltwiderstand und Gate-Schutz
    u33 = p.ic("U33", 64, GY - 4, w=12, left=["IN+", None, "IN-"], right=["OUTH", None, "OUTL"],
               top=[None, None, "VDD"], bottom=[None, None, "GND"], text="UCC27511 · Gate-Treiber",
               lab=(-12, 6.3))
    p.wire(u33["IN+"], (59, GY - 2))
    p.label((59, GY - 2), "CHOP_REQUEST", "left")
    p.wire(u33["IN-"], (59, GY + 2))
    p.label((59, GY + 2), "CHOP_DISABLE", "left")
    vy = RB + 1
    p.wire(u33["VDD"], (70, vy), (70, vy - 2))
    p.supply((70, vy - 2), "CHOP_10V")
    c308 = zweipol(p, "C308", "C", 61, vy, rot=90)
    c309 = zweipol(p, "C309", "C", 54, vy, rot=90)
    p.wire((70, vy), c308["1"])
    p.wire(c308["1"], c309["1"])
    p.gnd(c308["2"], "CHOP_GND")
    p.gnd(c309["2"], "CHOP_GND")
    p.gnd(u33["GND"], "CHOP_GND")
    r319 = zweipol(p, "R319", "R", 80, GY - 2, text="10.0")
    r320 = zweipol(p, "R320", "R", 80, GY + 2, lab="below", text="2.20")
    p.wire(u33["OUTH"], r319["1"])
    p.wire(u33["OUTL"], r320["1"])
    p.wire(r319["2"], (86, GY - 2), (86, GY))
    p.wire(r320["2"], (86, GY + 2), (86, GY))
    r321 = zweipol(p, "R321", "R", 92, GY, rot=90, lab="left")
    d62 = p.add("D62", "DZ", 96, GY + 4, rot=270, text="BZT52H-C15")
    tp26 = p.add("TP26", "TP", 89, GY - 3, lab="right")
    p.wire((86, GY), (89, GY), r321["1"], d62["K"], (99, GY), q40["G"])
    p.wire((89, GY), tp26["1"])
    p.wire((99, GY), (99, GY - 6))
    p.label((99, GY - 6), "CHOP_GATE", "up")
    p.gnd(r321["2"], "CHOP_GND")
    p.gnd(d62["A"], "CHOP_GND")

    p.note(6, 51, "Funktion", 2.0, bold=True, color="#111")
    p.note(6, 54, "MOTION_BUS_P kommt vom Motion-Gate (Seite 3) und versorgt die Arme J3/J5, den Fahrantrieb J7\n"
                  "und den 24-V-Lift-Wandler J8; A3 hat dafür keine Kupferschiene mehr. Die Rückleiter\n"
                  "ARM_L_N, ARM_R_N, DRIVE_N und LIFT_N laufen getrennt zum Sternpunkt (Seite 13).\n"
                  "C312/C313 (2 × 470 µF/100 V) puffern den Bus, D60 begrenzt Spitzen, R332 entlädt ihn.\n"
                  "Bremschopper: Steigt der Bus beim Bremsen über 43 V, schaltet Q40 die externe Widerstandsbank\n"
                  "an J12 (A3: 2 × 8,2 Ω/100 W parallel) zu, unter 42,4 V wieder ab (Steuerung Seite 5).\n"
                  "D63 führt den Strom der Widerstands-Zuleitung zum Bus zurück, D61 klemmt Drainspitzen.\n"
                  "U33 treibt das Gate (Ein 10 Ω, Aus 2,2 Ω); R321 hält es ohne Treiber aus, D62 begrenzt auf 15 V.\n"
                  "CHOPPER_N und CHOP_GND sind getrennte Netze, nur über NT10 (Seite 13) verbunden.\n"
                  "J12: beide Pins führen Busspannung. R415 ist in A3 ein unbestückter Platz für einen\n"
                  "Entladewiderstand. Rote Linien: Hochstrompfad.", 1.6, color="#333")
