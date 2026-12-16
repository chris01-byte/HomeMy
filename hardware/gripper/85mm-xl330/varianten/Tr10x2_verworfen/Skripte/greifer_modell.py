"""Parametrisches Modell: kleiner Zwei-Finger-Parallelgreifer, 85 mm Oeffnung, Antrieb DYNAMIXEL XL330-M077-T.

Antrieb: XL330 (Horn nach unten) -> Mitnehmer (4 x M2 am Horn) -> Gewindestift des oberen Stellrings
         -> Tr10x2-Spindel (608ZZ nimmt die Greifkraft auf, unterer Stellring den Gegenzug)
         -> Mutternschlitten (vertikaler Hub) -> Koppeln -> Winkelhebel am inneren Lenker
         -> Parallelogramm (innerer + aeusserer Lenker) -> Finger bleiben parallel.

Koordinaten (Kinematik-Rahmen): X = Oeffnungsrichtung (rechter Finger x>0), Y = Tiefe,
Z = oben, Ursprung = Hoehe des inneren Gestell-Drehpunkts. Fuer den Export wird alles so
verschoben, dass der Ursprung auf der Greiferachse in der oberen Montageflaeche liegt.
"""
import math
import os

import cadquery as cq
from OCP.BRep import BRep_Builder
from OCP.BRepTools import BRepTools
from OCP.TopoDS import TopoDS_Shape

# ----------------------------------------------------------------------------- Kinematik
L = 48.0                 # Lenkerlaenge (Lochabstand) innen = aussen
AI = (20.5, 0.0)         # innerer Gestell-Drehpunkt (rechts)
AO = (33.5, 3.5)         # aeusserer Gestell-Drehpunkt (rechts)
RL = 14.0                # Hebelarm am inneren Lenker (Winkelhebel)
PSI_M = math.radians(180.0)  # Hebelrichtung in Hubmitte (180 deg = waagerecht nach innen)
P_LUG = 9.5              # x-Lage der Koppel-Anlenkung am Schlitten
R_ROD = 13.5             # Koppellaenge
XB_C = 7.9               # x des unteren inneren Fingergelenks bei geschlossenem Greifer
PAD_OFF = 7.9            # Greifflaeche liegt PAD_OFF innen vom Fingergelenk
TRAVEL = 42.5            # Hub je Finger -> 85 mm Oeffnung
S_MIN_MECH = -2.5        # Uebertotweg zu (Pads druecken sich zusammen)
S_MAX_MECH = 46.5        # Grenze, bis zu der die Spindelmutter voll tragen muss
S_STOP = 45.5            # Aussenlenker liegt hier flaechig am Gehaeuse an = Endanschlag "auf"
FINGER_LEN = 48.0        # Fingerspitze unter dem inneren Fingergelenk

TH_C = math.asin((XB_C - AI[0]) / L)
TH_O = math.asin((XB_C + TRAVEL - AI[0]) / L)
TH_M = 0.5 * (TH_C + TH_O)
GAMMA = PSI_M + math.pi / 2 - TH_M


def theta(s):
    return math.asin((XB_C + s - AI[0]) / L)


def u_of(th):
    return (math.sin(th), -math.cos(th))


def pose(s):
    """Lage aller Gelenkpunkte (rechte Seite) fuer Oeffnung s je Finger (0 = zu)."""
    th = theta(s)
    u = u_of(th)
    Bi = (AI[0] + L * u[0], AI[1] + L * u[1])
    Bo = (AO[0] + L * u[0], AO[1] + L * u[1])
    psi = th - math.pi / 2 + GAMMA
    E = (AI[0] + RL * math.cos(psi), AI[1] + RL * math.sin(psi))
    dx = P_LUG - E[0]
    C = (P_LUG, E[1] + math.sqrt(R_ROD ** 2 - dx ** 2))
    return dict(s=s, th=th, u=u, Bi=Bi, Bo=Bo, E=E, C=C, psi=psi)


# ----------------------------------------------------------------------------- Lagen in Y
YL = 4.0                 # Lenker 8 mm dick (|y|<=4)
Y_SIDE = 4.25            # Gehaeuse-Seitenmaterial beginnt hier (0,25 Spalt)
SLOT_HALF = 11.2         # Innenflaeche der Gehaeusewaende
Y_OUT = 15.0             # Aussenflaeche Gehaeuse (30 mm tief)
ROD_Y = (4.2, 9.7)       # Koppel-Laschen (5,5 mm)
FING_HALF = 8.5          # Finger 17 mm breit
XC, YC = 14.0, 11.0      # halbe Schlittenbreite / -tiefe
CAV_X = XC + 0.2         # Schlittenraum
TOP_X0, TOP_X1 = -17.5, 32.5   # Kopfteil in X (Servo liegt aussermittig: Achse 9,5 mm vom Ende)

R_HUB = 4.5
R_HUB_AI = 5.0
D_BOLT = 3.3             # M3 Durchgang
D_PIN_PRESS = 2.9        # Zylinderstift 3 mm Presssitz
D_PIN_FREE = 3.3
PIN_LEN = 20.0
NUT_AF = 5.7             # Tasche fuer M3-Stoppmutter (SW 5,5)

# ------------------------------------------------------------------- Hoehenstapel Antrieb
C_MAX = pose(S_MIN_MECH)["C"][1]
C_MIN = pose(S_MAX_MECH)["C"][1]
CAR_BODY0, CAR_TOP = 5.0, 16.5   # Schlittenkoerper relativ zu C
NUT_BARREL0 = 5.0        # (alt, Tr8) Unterkante Mutternbund relativ zu C -> bestimmt weiter das Spindelende
FLANGE_T = 3.5           # Hoehe des runden Bunds oben am Schlitten (Raum des frueheren T8-Flanschs)
# Mutter Tr10x2: Sechskant SW17, auf 8 mm abgelaengt, wird seitlich (+Y) in den Schlitten geschoben.
# Die Spindel durch Boden und Deckel haelt sie gefangen; Greifkraft geht ueber den Deckel, ohne Schrauben.
NUT_SW = 17.0            # Schluesselweite
NUT_L = 8.0              # Mutterlaenge (4 Gewindegaenge)
NUT_Z0 = 7.0             # Unterkante Mutter relativ zu C
NUT_GAP = 0.15           # Spiel der Tasche je Seite
SPINDLE_D = 10.0         # Tr10x2
UNDERCUT_D, UNDERCUT_L = 7.2, 4.0   # Gewindefreistich (gedrehte Spindel)
Z_CEIL = C_MAX + CAR_TOP + 0.5
Z_FL_MAX = C_MAX + CAR_TOP + FLANGE_T
Z_COLLAR_LO = Z_FL_MAX + 1.0         # unterer Stellring (haelt die Spindel gegen Hochdruecken)
WEB_T = 2.4
Z_WEB0 = Z_COLLAR_LO + 8.0 + 0.2     # Steg zwischen unterem Stellring und Lager
Z_BRG = Z_WEB0 + WEB_T
Z_COLLAR_UP = Z_BRG + 7.0            # oberer Stellring (traegt die Greifkraft ueber das Lager)
Z_ST = Z_COLLAR_UP + 8.0             # oberes Spindelende, buendig mit dem Stellring
HUB_FL = 3.0                         # Flansch des Mitnehmers
Z_BT = Z_ST + 2.0 + HUB_FL           # Oberkante Grundkoerper = Hornflaeche des Servos
PLATE_T = 3.0                        # Servoplatte = Ueberstand des Horns
Z_SF = Z_BT + PLATE_T                # Vorderflaeche des Servogehaeuses
SERVO_H = 23.0
IDLER_H = 3.0
POCKET_H = SERVO_H + 0.3
COVER_TOP_T = 3.8
Z_TOP = Z_SF + POCKET_H + IDLER_H + 0.4 + COVER_TOP_T
Z_SE = C_MIN + NUT_BARREL0           # unteres Spindelende
Z_THREAD_END = C_MAX + NUT_Z0 + NUT_L + NUT_GAP + 1.0   # Gewindeende oben (1 mm Reserve ueber der Mutter)
SERVO_X0, SERVO_X1, SERVO_Y = -9.5, 24.5, 10.0   # Servogehaeuse um die Abtriebsachse
TIE = [(x, sy * 11.0) for x in (-14.0, 29.0) for sy in (-1, 1)]
SERVO_HOLES = [(x, sy * 8.0) for x in (-7.5, 22.5) for sy in (-1, 1)]
MOUNT = [(sx * 10.0, sy * 12.6) for sx in (-1, 1) for sy in (-1, 1)]

# ----------------------------------------------------------------------------- Helfer


def pxz(y):
    """Ebene parallel XZ bei Hoehe y, lokale Koordinaten (X, Z), Normale -Y."""
    return cq.Plane(origin=(0, y, 0), xDir=(1, 0, 0), normal=(0, -1, 0))


def slab(sk, y0, y1):
    return cq.Workplane(pxz(y1)).placeSketch(sk).extrude(y1 - y0)


def hull(circles=(), segs=()):
    sk = cq.Sketch()
    for c, r in circles:
        sk = sk.arc(tuple(c), r, 0.0, 360.0)
    for a, b in segs:
        sk = sk.segment(tuple(a), tuple(b))
    return sk.hull()


def shadow(circles, segs=(), dz=-120.0):
    """Konvexe Huelle inkl. nach unten verschobener Kopie (= nach unten offene Tasche)."""
    c2 = list(circles) + [((c[0], c[1] + dz), r) for c, r in circles]
    s2 = list(segs) + [((a[0], a[1] + dz), (b[0], b[1] + dz)) for a, b in segs]
    return hull(c2, s2)


def ycyl(x, z, d, y0, y1):
    return cq.Workplane(pxz(y1)).center(x, z).circle(d / 2).extrude(y1 - y0)


def zcyl(x, y, d, z0, z1):
    return cq.Workplane("XY", origin=(0, 0, z0)).center(x, y).circle(d / 2).extrude(z1 - z0)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def hexprism_y(x, z, af, y0, y1):
    """Sechskanttasche (Schluesselweite af) entlang Y."""
    return cq.Workplane(pxz(y1)).center(x, z).polygon(6, af / math.cos(math.pi / 6)).extrude(y1 - y0)


def rot_left(shape):
    """Linke Seite = rechte Seite um 180 deg um die Z-Achse gedreht (gleiche Druckteile)."""
    return shape.rotate((0, 0, 0), (0, 0, 1), 180)

# ----------------------------------------------------------------------------- Bewegte Teile


def inner_link(ps):
    """Innerer Lenker mit Winkelhebel (gruen)."""
    Bi, E = ps["Bi"], ps["E"]
    arm = slab(hull([(AI, R_HUB_AI), (Bi, R_HUB)]), -YL, YL)
    lev = slab(hull([(AI, R_HUB_AI), (E, R_HUB)]), -YL, YL)
    body = arm.union(lev)
    # Kehle zwischen Arm und Hebel ausrunden
    ua = (Bi[0] - AI[0], Bi[1] - AI[1])
    ue = (E[0] - AI[0], E[1] - AI[1])
    na, ne = math.hypot(*ua), math.hypot(*ue)
    bis = (ua[0] / na + ue[0] / ne, ua[1] / na + ue[1] / ne)
    nb = math.hypot(*bis)
    half = 0.5 * math.acos((ua[0] * ue[0] + ua[1] * ue[1]) / (na * ne))
    dist = (R_HUB_AI - 0.3) / math.sin(half)
    pt = (AI[0] + bis[0] / nb * dist, 0.0, AI[1] + bis[1] / nb * dist)
    try:
        body = body.edges("|Y").edges(cq.selectors.NearestToPointSelector(pt)).fillet(3.5)
    except Exception as exc:  # pragma: no cover
        print("Kehle innerer Lenker nicht verrundet:", exc)
    for p, d in ((AI, D_BOLT), (Bi, D_BOLT), (E, D_PIN_FREE)):
        body = body.cut(ycyl(p[0], p[1], d, -YL - 1, YL + 1))
    return body


def outer_link(ps):
    """Aeusserer Lenker (gelb)."""
    Bo = ps["Bo"]
    body = slab(hull([(AO, R_HUB), (Bo, R_HUB)]), -YL, YL)
    for p in (AO, Bo):
        body = body.cut(ycyl(p[0], p[1], D_BOLT, -YL - 1, YL + 1))
    return body


def rod_plate(ps, front=True):
    """Koppel-Lasche (je Seite zwei Stueck, vorn/hinten)."""
    E, C = ps["E"], ps["C"]
    y0, y1 = ROD_Y if front else (-ROD_Y[1], -ROD_Y[0])
    body = slab(hull([(E, R_HUB), (C, R_HUB)]), y0, y1)
    for p in (E, C):
        body = body.cut(ycyl(p[0], p[1], D_PIN_PRESS, y0 - 1, y1 + 1))
    return body


def pin(p):
    return ycyl(p[0], p[1], 3.0, -PIN_LEN / 2, PIN_LEN / 2)


def nut_pocket_hex(af, z0, z1):
    """Sechskant entlang Z, Schluesselflaechen zeigen nach +-X, Ecken nach +-Y."""
    return (cq.Workplane("XY", origin=(0, 0, z0)).polygon(6, af / math.cos(math.pi / 6)).extrude(z1 - z0)
            .rotate((0, 0, 0), (0, 0, 1), 30))


def carrier(Cz):
    """Mutternschlitten fuer Sechskantmutter Tr10x2 SW17 x 8, im Gehaeuse rechteckig gefuehrt.

    Die Mutter wird von vorn (+Y) in eine Tasche geschoben; die Schluesselflaechen liegen an den Wangen
    (Verdrehsicherung). Boden und Deckel nehmen die Axialkraft in beide Richtungen auf, die Spindel durch
    beide Bohrungen verhindert das Herausrutschen. Oben ein runder Bund Oe22 x 3,5 im Raum des alten Flanschs.
    """
    zb, zt = Cz + CAR_BODY0, Cz + CAR_TOP
    body = box(-XC, XC, -YC, YC, zb, zt).edges("|Z").fillet(1.0)
    body = body.union(zcyl(0, 0, 22.0, zt - 0.01, zt + FLANGE_T))      # Bund (Deckel der Muttertasche)
    for sx in (-1, 1):
        lug = slab(hull([((sx * P_LUG, Cz), R_HUB)],
                        [((sx * (P_LUG - R_HUB), zb + 0.2), (sx * (P_LUG + R_HUB), zb + 0.2))]), -YL, YL)
        body = body.union(lug)
    body = body.cut(zcyl(0, 0, SPINDLE_D + 1.0, Cz - 10, zt + FLANGE_T + 1))   # Spindel frei
    z0, z1 = Cz + NUT_Z0 - NUT_GAP, Cz + NUT_Z0 + NUT_L + NUT_GAP
    af = NUT_SW + 2 * NUT_GAP
    body = body.cut(nut_pocket_hex(af, z0, z1))
    body = body.cut(box(-af / 2, af / 2, 0, YC + 1, z0, z1))                  # Einschub von vorn
    for sx in (-1, 1):
        body = body.cut(ycyl(sx * P_LUG, Cz, D_PIN_FREE, -YL - 1, YL + 1))
    return body


FINGER_PTS = [(-4.4, 10.0), (-4.4, -FINGER_LEN), (4.4, -FINGER_LEN), (19.0, 3.0), (19.0, 10.0)]


def finger_outline():
    """2D-Kontur des rechten Fingers im lokalen Rahmen (Ursprung = Gelenk B_i)."""
    return cq.Sketch().polygon(FINGER_PTS + [FINGER_PTS[0]])


def finger_local():
    bo = (AO[0] - AI[0], AO[1] - AI[1])
    body = slab(finger_outline(), -FING_HALF, FING_HALF)
    for (x, z), r in zip(FINGER_PTS, (1.5, 2.5, 3.0, 6.0, 2.5)):
        body = body.edges("|Y").edges(cq.selectors.NearestToPointSelector((x, 0, z))).fillet(r)
    # Gabelschlitz (nur Mittellage) fuer beide Lenker inkl. Schwenkbereich, nach oben offen
    ths = [theta(S_MIN_MECH) - math.radians(3), theta(S_MAX_MECH) + math.radians(3)]
    for c in ((0.0, 0.0), bo):
        circ = [(c, R_HUB + 0.6)]
        for th in ths:
            u = u_of(th)
            circ.append(((c[0] - 19 * u[0], c[1] - 19 * u[1]), R_HUB + 0.6))
        body = body.cut(slab(shadow(circ, dz=+45.0), -Y_SIDE, Y_SIDE))
    # Bohrungen + Mutterntaschen (Stoppmutter auf -Y)
    for c in ((0.0, 0.0), bo):
        body = body.cut(ycyl(c[0], c[1], D_BOLT, -FING_HALF - 1, FING_HALF + 1))
        body = body.cut(hexprism_y(c[0], c[1], NUT_AF, -FING_HALF - 1, -FING_HALF + 1.5))
    # Schwalbenschwanz-Nut fuer Greifpad (senkrecht, oben offen, unten geschlossen)
    dov = (cq.Workplane("XY", origin=(0, 0, -FINGER_LEN + 4.0))
           .polyline([(-4.6, -3.2), (-2.2, -4.4), (-2.2, 4.4), (-4.6, 3.2)]).close()
           .extrude(FINGER_LEN - 4.0 + 10.0))
    body = body.cut(dov)
    return body


PAD_Z0, PAD_Z1 = -FINGER_LEN + 2.0, -10.0


def pad_local():
    """Greifpad (TPU) im lokalen Fingerrahmen; Greifflaeche bei x = -PAD_OFF."""
    body = box(-PAD_OFF, -4.4, -FING_HALF, FING_HALF, PAD_Z0, PAD_Z1)
    body = body.edges("|Y").fillet(1.0)
    tongue = (cq.Workplane("XY", origin=(0, 0, PAD_Z0 + 2.0))
              .polyline([(-4.45, -3.05), (-2.35, -4.2), (-2.35, 4.2), (-4.45, 3.05)]).close()
              .extrude(PAD_Z1 - PAD_Z0 - 2.0))
    body = body.union(tongue)
    for k in range(8):                                    # Griffrillen
        zc = PAD_Z0 + 3.0 + 4.0 * k
        body = body.cut(box(-PAD_OFF - 1, -PAD_OFF + 0.7, -FING_HALF - 1, FING_HALF + 1, zc, zc + 1.4))
    return body


def place_local(shape, ps):
    return shape.translate((ps["Bi"][0], 0, ps["Bi"][1]))

# ----------------------------------------------------------------------------- Gehaeuse


def base_body():
    """Grundkoerper (grau) - geschlossener Block mit nach unten offenen Fuehrungsschlitzen."""
    circ = []
    for sx in (-1, 1):
        circ += [((sx * AO[0], AO[1]), 7.5), ((sx * AI[0], AI[1]), 7.5), ((sx * 10.0, -12.5), 2.5),
                 ((sx * 36.5, 10.5), 4.0)]
    # Kopfteil: gerade Seitenwaende ueber die letzten 12 mm, darunter schraeg auf die Gelenkbreite
    outline = hull(circ, [((TOP_X0, Z_BT), (TOP_X1, Z_BT)), ((TOP_X0, Z_BT - 12.0), (TOP_X1, Z_BT - 12.0))])
    body = slab(outline, -Y_OUT, Y_OUT)

    # --- Mittellage: Schlitten/Hebel-Raum + Schwenkfaecher der Lenker (nach unten offen)
    th_lo = theta(S_MIN_MECH) - math.radians(2)
    th_hi = theta(S_MAX_MECH) + math.radians(2)
    r_fan = R_HUB + 0.8
    mid = slab(shadow([], [((-CAV_X, Z_CEIL), (CAV_X, Z_CEIL))]), -Y_SIDE, Y_SIDE)
    for sx in (-1, 1):
        ai, ao = (sx * AI[0], AI[1]), (sx * AO[0], AO[1])
        circ = [(ai, R_HUB_AI + 0.5)]
        for s in (S_MIN_MECH, 0.5 * (S_MIN_MECH + S_MAX_MECH), S_MAX_MECH):
            E = pose(s)["E"]
            circ.append(((sx * E[0], E[1]), r_fan))
        # Hebel durchlaeuft 180 deg (innerster Punkt)
        circ.append(((sx * (AI[0] - RL), AI[1]), r_fan))
        for th in (th_lo, th_hi):
            u = u_of(th)
            circ.append(((sx * (AI[0] + 18 * u[0]), AI[1] + 18 * u[1]), r_fan))
        mid = mid.union(slab(shadow(circ), -Y_SIDE, Y_SIDE))
        # Aussenlenker: Faecher; Aussenkante liegt exakt auf der Lenkerkante bei S_STOP
        # -> dort liegt der Lenker flaechig am Gehaeuse an (Endanschlag "auf")
        th_st = theta(S_STOP)
        u_lo, u_st = u_of(th_lo), u_of(th_st)
        n_lo, n_st = (math.cos(th_lo), math.sin(th_lo)), (math.cos(th_st), math.sin(th_st))
        p1 = (AO[0] + R_HUB * n_st[0], AO[1] + R_HUB * n_st[1])
        p2 = (p1[0] + 22 * u_st[0], p1[1] + 22 * u_st[1])
        p4 = (AO[0] - r_fan * n_lo[0], AO[1] - r_fan * n_lo[1])
        p3 = (p4[0] + 22 * u_lo[0], p4[1] + 22 * u_lo[1])
        quad = [((sx * a[0], a[1]), (sx * b[0], b[1])) for a, b in ((p1, p2), (p3, p4))]
        mid = mid.union(slab(shadow([], quad), -Y_SIDE, Y_SIDE))
        mid = mid.union(slab(shadow([(ao, R_HUB + 1.5)]), -Y_SIDE, Y_SIDE))
    body = body.cut(mid)
    # --- Seitenlagen: Schlitten + Koppeln
    body = body.cut(slab(shadow([], [((-CAV_X, Z_CEIL), (CAV_X, Z_CEIL))]), -SLOT_HALF, SLOT_HALF))
    # --- Spindel-/Lagerbereich
    body = body.cut(zcyl(0, 0, 23.5, Z_CEIL - 1.0, Z_FL_MAX + 0.5))     # Flansch der Mutter
    body = body.cut(zcyl(0, 0, 17.5, Z_FL_MAX, Z_WEB0))                 # unterer Stellring
    # Steg unter dem Lager: Bohrung in Stufen (Schlitz, Quadrat, rund), damit er beim Kopfueber-Druck
    # aus geraden Bruecken besteht
    body = body.cut(zcyl(0, 0, 9.2, Z_WEB0 - 1, Z_BRG + 1))
    body = body.cut(box(-4.6, 4.6, -4.6, 4.6, Z_BRG - 0.5, Z_BRG + 0.01))
    body = body.cut(box(-4.6, 4.6, -11.07, 11.07, Z_BRG - 0.25, Z_BRG + 0.01))
    body = body.cut(zcyl(0, 0, 22.15, Z_BRG, Z_BRG + 7.0))              # Lagersitz 608
    body = body.cut(zcyl(0, 0, 22.6, Z_BRG + 7.0, Z_BT + 1.0))          # Raum fuer Stellring + Mitnehmer
    # --- Montageoeffnungen (+Y) fuer die Gewindestifte der Stellringe
    body = body.cut(ycyl(0, Z_COLLAR_LO + 4.0, 5.0, 0, Y_OUT + 1))
    body = body.cut(box(-3.0, 3.0, 0, Y_OUT + 1, Z_COLLAR_UP + 1.5, Z_BT + 1))
    # --- Gelenkbohrungen + Mutterntaschen
    for sx in (-1, 1):
        nut_y = (-Y_OUT - 1, -Y_OUT + 4.5) if sx > 0 else (Y_OUT - 4.5, Y_OUT + 1)
        for p in (AI, AO):
            body = body.cut(ycyl(sx * p[0], p[1], D_BOLT, -Y_OUT - 1, Y_OUT + 1))
            body = body.cut(hexprism_y(sx * p[0], p[1], NUT_AF, *nut_y))
    # --- Gewindeeinsaetze M3 fuer Zuganker
    for x, y in TIE:
        body = body.cut(zcyl(x, y, 4.0, Z_BT - 7.0, Z_BT + 1))
    return body


def servo_plate():
    """Servoplatte: traegt den Servo (4 x M2 von unten), das Horn ragt durch die Mittelbohrung."""
    body = box(TOP_X0, TOP_X1, -Y_OUT, Y_OUT, Z_BT, Z_SF).edges("|Z").fillet(2.0)
    body = body.cut(zcyl(0, 0, 16.8, Z_BT - 1, Z_SF + 1))
    for x, y in SERVO_HOLES:
        body = body.cut(zcyl(x, y, 2.2, Z_BT - 1, Z_SF + 1))
        body = body.cut(zcyl(x, y, 4.2, Z_BT - 1, Z_BT + 1.7))
    for x, y in TIE:
        body = body.cut(zcyl(x, y, 3.4, Z_BT - 1, Z_SF + 1))
    return body


def cover():
    """Servohaube mit neutraler Montageflaeche oben (Platzhalter-Bohrungen)."""
    body = box(TOP_X0, TOP_X1, -Y_OUT, Y_OUT, Z_SF, Z_TOP).edges("|Z").fillet(2.0)
    body = body.faces(">Z").edges().chamfer(0.8)
    zp = Z_SF + POCKET_H
    body = body.cut(box(SERVO_X0 - 0.3, SERVO_X1 + 0.3, -SERVO_Y - 0.3, SERVO_Y + 0.3, Z_SF - 1, zp))
    body = body.cut(zcyl(0, 0, 17.5, zp - 0.1, zp + IDLER_H + 0.4))      # Gegenlagerscheibe frei
    for sy in (-1, 1):                                                   # Fenster fuer die Stecker
        body = body.cut(box(1.5, 16.5, sy * (SERVO_Y - 1), sy * (Y_OUT + 1), Z_SF + 12.5, zp)
                        if sy > 0 else box(1.5, 16.5, -Y_OUT - 1, -SERVO_Y + 1, Z_SF + 12.5, zp))
    for x, y in TIE:
        body = body.cut(zcyl(x, y, 3.4, Z_SF - 1, Z_TOP + 1))
        body = body.cut(zcyl(x, y, 6.0, Z_TOP - 3.2, Z_TOP + 1))
    for x, y in MOUNT:                                                   # Platzhalter Roboterflansch
        body = body.cut(zcyl(x, y, 2.5, Z_TOP - 6.0, Z_TOP + 1))
    return body


def drive_hub():
    """Mitnehmer: Flansch am Servohorn (4 x M2, Teilkreis 12), Glocke ueber dem oberen Stellring.

    Der Schlitz greift den ueberstehenden Gewindestift M4x6 des Stellrings. Axial ist die Verbindung
    frei, der Servo bekommt also keine Laengskraft aus der Spindel.
    """
    body = zcyl(0, 0, 16.0, Z_BT - HUB_FL, Z_BT)
    # Glocke; oben 45-Grad-Kegel auf den Flansch, damit sie mit dem Flansch auf dem Bett ohne Ueberhang druckt
    body = body.union(zcyl(0, 0, 20.5, Z_COLLAR_UP + 2.0, Z_BT - 2.85))
    cone = cq.Solid.makeCone(10.25, 8.0, 2.25, pnt=cq.Vector(0, 0, Z_BT - 2.85), dir=cq.Vector(0, 0, 1))
    body = body.union(cq.Workplane("XY").add(cone))
    body = body.cut(zcyl(0, 0, 16.3, Z_COLLAR_UP, Z_BT - HUB_FL))
    body = body.cut(zcyl(0, 0, 6.0, Z_BT - HUB_FL - 1, Z_BT + 1))
    for k in range(4):
        a = math.radians(90 * k)
        body = body.cut(zcyl(6 * math.cos(a), 6 * math.sin(a), 2.2, Z_BT - HUB_FL - 1, Z_BT + 1))
    body = body.cut(box(-2.2, 2.2, 0, 12, Z_COLLAR_UP, Z_COLLAR_UP + 6.4))   # Schlitz fuer Gewindestift
    return body

# ----------------------------------------------------------------------------- Kaufteile

SERVO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "servo_xl330")
SERVO_FILES = {"XL330_Gehaeuse": "gehaeuse.brep", "XL330_Abtriebsscheibe": "abtriebsscheibe.brep",
               "XL330_Gegenlager_Achse": "gegenlager_achse.brep",
               "XL330_Gegenlager_Scheibe": "gegenlager_scheibe.brep"}
_SERVO_CACHE = {}


def servo_parts():
    """Servo-Aussenmodell aus der STEP des Nutzers, um 180 deg gedreht: Horn zeigt zur Spindel.

    In der Quelle liegt die Hornflaeche bei z = -51, die Abtriebsachse auf x = y = 0.
    """
    if not _SERVO_CACHE:
        for name, fn in SERVO_FILES.items():
            s = TopoDS_Shape()
            BRepTools.Read_s(s, os.path.join(SERVO_DIR, fn), BRep_Builder())
            shp = cq.Shape.cast(s).rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, Z_BT - 51.0))
            _SERVO_CACHE[name] = cq.Workplane("XY").add(shp)
    return _SERVO_CACHE


def collar(z0, long_screw=False):
    body = zcyl(0, 0, 16.0, z0, z0 + 8.0).cut(zcyl(0, 0, 8.0, z0 - 1, z0 + 9))
    body = body.cut(ycyl(0, z0 + 4.0, 4.0, 3.5, 9.0))
    if long_screw:                                   # Gewindestift M4x6 steht 2 mm ueber
        body = body.union(ycyl(0, z0 + 4.0, 4.0, 4.0, 10.0))
    return body


def bearing():
    body = zcyl(0, 0, 22.0, Z_BRG, Z_BRG + 7.0).cut(zcyl(0, 0, 8.0, Z_BRG - 1, Z_BRG + 8))
    ring = zcyl(0, 0, 19.0, Z_BRG + 6.7, Z_BRG + 7.1).cut(zcyl(0, 0, 12.0, Z_BRG, Z_BRG + 8))
    ring2 = zcyl(0, 0, 19.0, Z_BRG - 0.1, Z_BRG + 0.3).cut(zcyl(0, 0, 12.0, Z_BRG - 1, Z_BRG + 8))
    return body.cut(ring).cut(ring2)


def lead_screw():
    """Gedrehte Spindel: Tr10x2 (Nenn-Oe10) bis Z_THREAD_END, Freistich Oe7,2 x 4, darueber Platzhalter Oe8.

    Der obere Teil (Lager, Stellringe/Flansch) entspricht noch dem alten Modell; die eigene Spindel des
    Nutzers hat dort Oe10-Lagersitz und Motorflansch.
    """
    body = zcyl(0, 0, SPINDLE_D, Z_SE, Z_THREAD_END)
    body = body.union(zcyl(0, 0, UNDERCUT_D, Z_THREAD_END - 0.01, Z_THREAD_END + UNDERCUT_L))
    return body.union(zcyl(0, 0, 8.0, Z_THREAD_END + UNDERCUT_L - 0.01, Z_ST))


def tr10_nut(Cz):
    """Sechskantmutter Tr10x2, SW17, auf NUT_L abgelaengt."""
    z0 = Cz + NUT_Z0
    return nut_pocket_hex(NUT_SW, z0, z0 + NUT_L).cut(zcyl(0, 0, SPINDLE_D, z0 - 1, z0 + NUT_L + 1))


def bolt_y(x, z, y_head, length):
    """Zylinderschraube M3 entlang Y; Kopf liegt bei y_head auf, Schaft nach -Y."""
    return ycyl(x, z, 5.5, y_head, y_head + 3.0).union(ycyl(x, z, 3.0, y_head - length, y_head))


def nyloc_y(x, z, y0, y1):
    return hexprism_y(x, z, 5.5, y0, y1).cut(ycyl(x, z, 3.0, y0 - 1, y1 + 1))


def tie_bolt(x, y):
    zt = Z_TOP - 3.2
    return zcyl(x, y, 5.5, zt, zt + 3.0).union(zcyl(x, y, 3.0, zt - 35.0, zt))

# ----------------------------------------------------------------------------- Baugruppe

COL = {
    "grau": cq.Color(0.80, 0.80, 0.82), "dunkel": cq.Color(0.25, 0.25, 0.28),
    "gelb": cq.Color(0.98, 0.78, 0.18), "gruen": cq.Color(0.45, 0.85, 0.35),
    "rot": cq.Color(0.95, 0.40, 0.33), "lila": cq.Color(0.70, 0.60, 0.95),
    "weiss": cq.Color(0.95, 0.95, 0.95), "stahl": cq.Color(0.60, 0.62, 0.66),
    "messing": cq.Color(0.85, 0.68, 0.30), "blau": cq.Color(0.45, 0.55, 0.90),
}


def printed_parts_right(s):
    """Bewegte Druckteile der rechten Seite fuer Oeffnung s (Weltkoordinaten)."""
    ps = pose(s)
    return ps, {
        "Lenker_innen": inner_link(ps),
        "Lenker_aussen": outer_link(ps),
        "Koppel_vorn": rod_plate(ps, True),
        "Koppel_hinten": rod_plate(ps, False),
        "Finger": place_local(finger_local(), ps),
        "Greifpad": place_local(pad_local(), ps),
    }


def build_parts(s, with_hardware=True):
    """Alle Koerper als dict name -> (Workplane, Farbe)."""
    parts = {}
    ps, right = printed_parts_right(s)
    colors = {"Lenker_innen": "gruen", "Lenker_aussen": "gelb", "Koppel_vorn": "weiss",
              "Koppel_hinten": "weiss", "Finger": "grau", "Greifpad": "rot"}
    for name, shp in right.items():
        parts[name + "_R"] = (shp, colors[name])
        parts[name + "_L"] = (rot_left(shp), colors[name])
    Cz = ps["C"][1]
    parts["Grundkoerper"] = (base_body(), "grau")
    parts["Servoplatte"] = (servo_plate(), "dunkel")
    parts["Servohaube"] = (cover(), "grau")
    parts["Mutternschlitten"] = (carrier(Cz), "lila")
    parts["Mitnehmer"] = (drive_hub(), "blau")
    if with_hardware:
        for name, w in servo_parts().items():
            parts[name] = (w, "rot" if "Abtrieb" in name else ("gelb" if "Gegenlager" in name else "dunkel"))
        parts["Stellring_oben"] = (collar(Z_COLLAR_UP, long_screw=True), "stahl")
        parts["Stellring_unten"] = (collar(Z_COLLAR_LO), "stahl")
        parts["Lager_608ZZ"] = (bearing(), "stahl")
        parts["Spindel_Tr10x2"] = (lead_screw(), "stahl")
        parts["Mutter_Tr10x2_SW17"] = (tr10_nut(Cz), "messing")
        for side, f in (("R", lambda a: a), ("L", rot_left)):
            parts[f"Stift_Koppel_oben_{side}"] = (f(pin(ps["C"])), "stahl")
            parts[f"Stift_Hebel_{side}"] = (f(pin(ps["E"])), "stahl")
            for nm, p in (("A_innen", AI), ("A_aussen", AO)):
                parts[f"M3x30_{nm}_{side}"] = (f(bolt_y(p[0], p[1], Y_OUT + 0.5, 30.0)), "dunkel")
                parts[f"Mutter_{nm}_{side}"] = (f(nyloc_y(p[0], p[1], -Y_OUT + 0.5, -Y_OUT + 4.5)), "dunkel")
            for nm, p in (("B_innen", ps["Bi"]), ("B_aussen", ps["Bo"])):
                parts[f"M3x20_{nm}_{side}"] = (f(bolt_y(p[0], p[1], FING_HALF + 0.5, 20.0)), "dunkel")
                parts[f"Mutter_{nm}_{side}"] = (f(nyloc_y(p[0], p[1], -FING_HALF - 2.5, -FING_HALF + 1.5)), "dunkel")
        for i, (x, y) in enumerate(TIE):
            parts[f"M3x35_Zuganker_{i + 1}"] = (tie_bolt(x, y), "dunkel")
    return parts


def to_export_frame(shape):
    """Ursprung -> Greiferachse in der oberen Montageflaeche."""
    return shape.translate((0, 0, -Z_TOP))


def build_assembly(s, with_hardware=True, name="Greifer"):
    assy = cq.Assembly(name=name)
    for nm, (shp, col) in build_parts(s, with_hardware).items():
        assy.add(to_export_frame(shp), name=nm, color=COL[col])
    return assy


if __name__ == "__main__":
    for s in (S_MIN_MECH, 0.0, TRAVEL / 2, TRAVEL, S_MAX_MECH):
        ps = pose(s)
        print(f"s={s:6.2f} th={math.degrees(ps['th']):7.2f} E=({ps['E'][0]:6.2f},{ps['E'][1]:6.2f}) "
              f"C_z={ps['C'][1]:6.2f}")
    print(f"C_MAX={C_MAX:.2f} C_MIN={C_MIN:.2f} Z_CEIL={Z_CEIL:.2f} Z_BRG={Z_BRG:.2f} Z_BT={Z_BT:.2f} "
          f"Z_SF={Z_SF:.2f} Z_TOP={Z_TOP:.2f} Z_SE={Z_SE:.2f} Z_ST={Z_ST:.2f} Spindel={Z_ST - Z_SE:.1f}")
    tip = pose(0)["Bi"][1] - FINGER_LEN
    print(f"Gesamthoehe zu: {Z_TOP - tip:.1f} mm, Hub Mutter {pose(0)['C'][1] - pose(TRAVEL)['C'][1]:.2f} mm")
