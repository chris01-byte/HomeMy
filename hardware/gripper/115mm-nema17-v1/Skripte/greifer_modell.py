"""Parametrisches Modell: Zwei-Finger-Parallelgreifer mit zentraler Tr8x2-Spindel.

Antrieb: NEMA17-Pancake -> Kupplung 5/8 -> Tr8x2-Spindel (Festlager 608ZZ + 2 Stellringe)
         -> Mutternschlitten (vertikaler Hub) -> Koppeln -> Winkelhebel am inneren Lenker
         -> Parallelogramm (innerer + aeusserer Lenker) -> Finger bleiben parallel.

Koordinaten (Kinematik-Rahmen): X = Oeffnungsrichtung (rechter Finger x>0), Y = Tiefe,
Z = oben, Ursprung = Hoehe des inneren Gestell-Drehpunkts. Fuer den Export wird alles so
verschoben, dass der Ursprung in der Mitte der oberen Montageflaeche liegt.
"""
import math
import cadquery as cq

# ----------------------------------------------------------------------------- Kinematik
L = 65.0                 # Lenkerlaenge (Lochabstand) innen = aussen
AI = (27.0, 0.0)         # innerer Gestell-Drehpunkt (rechts)
AO = (44.0, 5.0)         # aeusserer Gestell-Drehpunkt (rechts)
RL = 19.0                # Hebelarm am inneren Lenker (Winkelhebel)
PSI_M = math.radians(180.0)  # Hebelrichtung in Hubmitte (180 deg = waagerecht nach innen)
P_LUG = 12.0             # x-Lage der Koppel-Anlenkung am Schlitten
R_ROD = 18.0             # Koppellaenge
XB_C = 10.0              # x des unteren inneren Fingergelenks bei geschlossenem Greifer
PAD_OFF = 10.0           # Greifflaeche liegt PAD_OFF innen vom Fingergelenk
TRAVEL = 57.5            # Hub je Finger -> 115 mm Oeffnung
S_MIN_MECH = -3.0        # Uebertotweg zu (Pads druecken sich zusammen)
S_MAX_MECH = 62.0        # Grenze, bis zu der die Spindelmutter voll tragen muss
S_STOP = 61.0            # Aussenlenker liegt hier flaechig am Gehaeuse an = Endanschlag "auf"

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
YL = 6.0                 # Lenker 12 mm dick (|y|<=6)
Y_SIDE = 6.25            # Gehaeuse-Seitenmaterial beginnt hier (0,25 Spalt)
SLOT_HALF = 12.2         # Innenflaeche der Gehaeusewaende
Y_OUT = 19.2             # Aussenflaeche Grundkoerper (unten)
ROD_Y = (6.2, 11.7)      # Koppel-Laschen (5,5 mm)
FING_HALF = 11.2         # Finger 22,4 mm breit
TOP_X, TOP_Y = 32.0, 26.0  # Kopfteil 64 x 52

R_HUB = 6.0
R_HUB_AI = 6.5
D_BOLT = 4.3             # M4 Durchgang
D_PIN_PRESS = 3.9        # Zylinderstift 4 mm Presssitz
D_PIN_FREE = 4.3

# ------------------------------------------------------------------- Hoehenstapel Antrieb
C_MAX = pose(S_MIN_MECH)["C"][1]
C_MIN = pose(S_MAX_MECH)["C"][1]
CAR_BOT, CAR_BODY0, CAR_TOP = -6.5, 6.5, 19.0   # Schlitten relativ zu C
NUT_BARREL0 = 7.5        # Unterkante Mutternbund relativ zu C
FLANGE_T = 3.5
Z_CEIL = C_MAX + CAR_TOP + 0.5
Z_FL_MAX = C_MAX + CAR_TOP + FLANGE_T
Z_COLLAR_LO = Z_FL_MAX + 1.5
Z_BRG = Z_COLLAR_LO + 8.0
Z_COLLAR_UP = Z_BRG + 7.0
Z_CPL = Z_COLLAR_UP + 8.0 + 1.0
Z_MF = Z_CPL + 25.0 + 11.5      # Motorflansch (Oberkante Motorplatte)
Z_BT = Z_MF - 5.0               # Oberkante Grundkoerper
MOTOR_H = 20.0
COVER_IN_H = 27.0
COVER_TOP_T = 8.0
Z_TOP = Z_MF + COVER_IN_H + COVER_TOP_T
Z_SE = C_MIN + NUT_BARREL0      # unteres Spindelende
Z_ST = Z_CPL + 12.5             # oberes Spindelende (Mitte Kupplung)
TIE = [(sx * 27.0, sy * 17.0) for sx in (-1, 1) for sy in (-1, 1)]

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


def xcyl(y, z, d, x0, x1):
    return cq.Workplane("YZ", origin=(x0, 0, 0)).center(y, z).circle(d / 2).extrude(x1 - x0)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def hexprism_y(x, z, af, y0, y1):
    """Sechskanttasche (Schluesselweite af) entlang Y."""
    return cq.Workplane(pxz(y1)).center(x, z).polygon(6, af / math.cos(math.pi / 6)).extrude(y1 - y0)


def rot_left(shape):
    """Linke Seite = rechte Seite um 180 deg um die Z-Achse gedreht (gleiche Druckteile)."""
    return shape.rotate((0, 0, 0), (0, 0, 1), 180)


def add(a, b):
    return b if a is None else a.union(b)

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
    dist = 6.2 / math.sin(half)
    pt = (AI[0] + bis[0] / nb * dist, 0.0, AI[1] + bis[1] / nb * dist)
    try:
        body = body.edges("|Y").edges(cq.selectors.NearestToPointSelector(pt)).fillet(5.0)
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
    body = slab(hull([(E, 6.0), (C, 6.0)]), y0, y1)
    for p in (E, C):
        body = body.cut(ycyl(p[0], p[1], D_PIN_PRESS, y0 - 1, y1 + 1))
    return body


def pin(p, length=24.0):
    return ycyl(p[0], p[1], 4.0, -length / 2, length / 2)


def carrier(Cz):
    """Mutternschlitten mit Fuehrungsrippen, nimmt T8-Flanschmutter auf."""
    zb, zt = Cz + CAR_BODY0, Cz + CAR_TOP
    body = box(-18.5, 18.5, -12.0, 12.0, zb, zt).edges("|Z").fillet(1.0)
    body = body.union(box(-3.0, 3.0, -14.3, 14.3, zb, zt))           # Fuehrungsrippen
    for sx in (-1, 1):
        lug = slab(hull([((sx * P_LUG, Cz), 6.5)],
                        [((sx * (P_LUG - 6.5), zb + 0.2), (sx * (P_LUG + 6.5), zb + 0.2))]), -YL, YL)
        body = body.union(lug)
    body = body.cut(zcyl(0, 0, 9.0, Cz - 10, zt + 1))                 # Spindel frei
    body = body.cut(zcyl(0, 0, 10.4, Cz + NUT_BARREL0, zt + 1))       # Mutternbund
    for k in range(4):                                                # M3 Flanschschrauben
        a = math.radians(45 + 90 * k)
        body = body.cut(zcyl(8 * math.cos(a), 8 * math.sin(a), 2.6, zt - 10, zt + 1))
    for sx in (-1, 1):
        body = body.cut(ycyl(sx * P_LUG, Cz, D_PIN_FREE, -8, 8))
    return body


FINGER_PTS = [(-6.0, 13.5), (-6.0, -65.0), (6.0, -65.0), (25.5, 5.0), (25.5, 13.5)]


def finger_outline():
    """2D-Kontur des rechten Fingers im lokalen Rahmen (Ursprung = Gelenk B_i)."""
    return cq.Sketch().polygon(FINGER_PTS + [FINGER_PTS[0]])


def finger_local():
    bo = (AO[0] - AI[0], AO[1] - AI[1])
    body = slab(finger_outline(), -FING_HALF, FING_HALF)
    for (x, z), r in zip(FINGER_PTS, (2.0, 3.0, 4.0, 8.0, 3.0)):
        body = body.edges("|Y").edges(cq.selectors.NearestToPointSelector((x, 0, z))).fillet(r)
    # Gabelschlitz (nur Mittellage) fuer beide Lenker inkl. Schwenkbereich, nach oben offen
    ths = [theta(S_MIN_MECH) - math.radians(3), theta(S_MAX_MECH) + math.radians(3)]
    for c in ((0.0, 0.0), bo):
        circ = [(c, 6.6)]
        for th in ths:
            u = u_of(th)
            circ.append(((c[0] - 26 * u[0], c[1] - 26 * u[1]), 6.6))
        body = body.cut(slab(shadow(circ, dz=+60.0), -Y_SIDE, Y_SIDE))
    # Bohrungen + Mutterntaschen (Stoppmutter auf -Y)
    for c in ((0.0, 0.0), bo):
        body = body.cut(ycyl(c[0], c[1], D_BOLT, -FING_HALF - 1, FING_HALF + 1))
        body = body.cut(hexprism_y(c[0], c[1], 7.2, -FING_HALF - 1, -FING_HALF + 2.0))
    # Schwalbenschwanz-Nut fuer Greifpad (senkrecht, oben offen, unten geschlossen)
    dov = (cq.Workplane("XY", origin=(0, 0, -60.0))
           .polyline([(-6.2, -4.0), (-3.0, -5.5), (-3.0, 5.5), (-6.2, 4.0)]).close()
           .extrude(60.0 + 13.0))
    body = body.cut(dov)
    return body


def pad_local():
    """Greifpad (TPU) im lokalen Fingerrahmen; Greifflaeche bei x = -PAD_OFF."""
    z0, z1 = -62.0, -14.0
    body = box(-PAD_OFF, -6.0, -FING_HALF, FING_HALF, z0, z1)
    body = body.edges("|Y").fillet(1.2)
    tongue = (cq.Workplane("XY", origin=(0, 0, z0 + 2.0))
              .polyline([(-6.05, -3.85), (-3.15, -5.3), (-3.15, 5.3), (-6.05, 3.85)]).close()
              .extrude(z1 - z0 - 2.0))
    body = body.union(tongue)
    for k in range(10):                                   # Griffrillen
        zc = z0 + 4.0 + 4.6 * k
        body = body.cut(box(-PAD_OFF - 1, -PAD_OFF + 0.8, -FING_HALF - 1, FING_HALF + 1, zc, zc + 1.6))
    return body


def place_local(shape, ps):
    return shape.translate((ps["Bi"][0], 0, ps["Bi"][1]))

# ----------------------------------------------------------------------------- Gehaeuse


def base_body():
    """Grundkoerper (grau) - geschlossener Block mit nach unten offenen Fuehrungsschlitzen."""
    circ = []
    for sx in (-1, 1):
        circ += [((sx * AO[0], AO[1]), 10.0), ((sx * AI[0], AI[1]), 10.0), ((sx * 13.0, -17.0), 3.0),
                 ((sx * 49.0, 14.0), 5.0)]
    outline = hull(circ, [((-TOP_X, Z_BT), (TOP_X, Z_BT))])
    body = slab(outline, -Y_OUT, Y_OUT)
    # Kopfteil 64 x 52 mit 45-Grad-Uebergang auf die Unterteilbreite (druckbar ohne Stuetzen)
    h = TOP_Y - Y_OUT
    s1 = cq.Sketch().rect(2 * TOP_X, 2 * Y_OUT).vertices().fillet(3.0)
    s2 = cq.Sketch().rect(2 * TOP_X, 2 * TOP_Y).vertices().fillet(3.0)
    z0 = Z_BRG - 2.0
    trans = cq.Workplane("XY", origin=(0, 0, z0)).placeSketch(
        s1, s2.moved(cq.Location(cq.Vector(0, 0, h)))).loft()
    upper = cq.Workplane("XY", origin=(0, 0, z0 + h)).placeSketch(s2).extrude(Z_BT - z0 - h)
    body = body.union(trans).union(upper)

    # --- Mittellage: Schlitten/Hebel-Raum + Schwenkfaecher der Lenker (nach unten offen)
    th_lo = theta(S_MIN_MECH) - math.radians(2)
    th_hi = theta(S_MAX_MECH) + math.radians(2)
    mid = slab(shadow([], [((-18.7, Z_CEIL), (18.7, Z_CEIL))]), -Y_SIDE, Y_SIDE)
    for sx in (-1, 1):
        ai, ao = (sx * AI[0], AI[1]), (sx * AO[0], AO[1])
        circ = [(ai, 7.0)]
        for s in (S_MIN_MECH, 0.5 * (S_MIN_MECH + S_MAX_MECH), S_MAX_MECH):
            E = pose(s)["E"]
            circ.append(((sx * E[0], E[1]), 6.8))
        # Hebel durchlaeuft 180 deg (innerster Punkt)
        circ.append(((sx * (AI[0] - RL), AI[1]), 6.8))
        for th in (th_lo, th_hi):
            u = u_of(th)
            circ.append(((sx * (AI[0] + 24 * u[0]), AI[1] + 24 * u[1]), 6.8))
        mid = mid.union(slab(shadow(circ), -Y_SIDE, Y_SIDE))
        # Aussenlenker: Faecher; Aussenkante liegt exakt auf der Lenkerkante bei S_STOP
        # -> dort liegt der Lenker flaechig am Gehaeuse an (Endanschlag "auf")
        th_st = theta(S_STOP)
        u_lo, u_st = u_of(th_lo), u_of(th_st)
        n_lo, n_st = (math.cos(th_lo), math.sin(th_lo)), (math.cos(th_st), math.sin(th_st))
        p1 = (AO[0] + R_HUB * n_st[0], AO[1] + R_HUB * n_st[1])
        p2 = (p1[0] + 30 * u_st[0], p1[1] + 30 * u_st[1])
        p4 = (AO[0] - 6.8 * n_lo[0], AO[1] - 6.8 * n_lo[1])
        p3 = (p4[0] + 30 * u_lo[0], p4[1] + 30 * u_lo[1])
        quad = [((sx * a[0], a[1]), (sx * b[0], b[1])) for a, b in ((p1, p2), (p3, p4))]
        mid = mid.union(slab(shadow([], quad), -Y_SIDE, Y_SIDE))
        mid = mid.union(slab(shadow([(ao, 7.5)]), -Y_SIDE, Y_SIDE))
    body = body.cut(mid)
    # --- Seitenlagen: Schlitten + Koppeln
    body = body.cut(slab(shadow([], [((-18.7, Z_CEIL), (18.7, Z_CEIL))]), -SLOT_HALF, SLOT_HALF))
    # --- Fuehrungsnuten fuer Schlittenrippen
    body = body.cut(box(-3.3, 3.3, -14.7, 14.7, -60.0, Z_CEIL))
    # --- Spindel-/Lagerbereich
    body = body.cut(zcyl(0, 0, 23.5, Z_CEIL - 1.0, Z_FL_MAX + 0.5))     # Flansch der Mutter
    body = body.cut(zcyl(0, 0, 17.5, Z_FL_MAX, Z_BRG + 0.01))           # unterer Stellring
    body = body.cut(zcyl(0, 0, 22.15, Z_BRG, Z_BRG + 7.0))              # Lagersitz 608
    body = body.cut(zcyl(0, 0, 27.0, Z_BRG + 7.0, Z_BT + 1.0))          # Kupplungsraum
    # --- Montageoeffnungen (+Y) fuer Madenschrauben Stellringe/Kupplung
    body = body.cut(ycyl(0, Z_COLLAR_LO + 4.0, 6.0, 0, TOP_Y + 1))
    slot = (cq.Workplane(pxz(TOP_Y + 1)).center(0, 0.5 * (Z_COLLAR_UP + 1.0 + Z_CPL + 7.0))
            .slot2D(Z_CPL + 7.0 - Z_COLLAR_UP - 1.0, 7.0, 90).extrude(TOP_Y + 1))
    body = body.cut(slot)
    # --- Gelenkbohrungen + Mutterntaschen
    for sx in (-1, 1):
        nut_y = (-Y_OUT - 1, -Y_OUT + 3.0) if sx > 0 else (Y_OUT - 3.0, Y_OUT + 1)
        for p in (AI, AO):
            body = body.cut(ycyl(sx * p[0], p[1], D_BOLT, -Y_OUT - 1, Y_OUT + 1))
            body = body.cut(hexprism_y(sx * p[0], p[1], 7.2, *nut_y))
    # --- Gewindeeinsaetze M4 fuer Zuganker
    for x, y in TIE:
        body = body.cut(zcyl(x, y, 5.6, Z_BT - 10.0, Z_BT + 1))
    return body


def motor_plate():
    """Motorplatte mit Lagerhuelse (haelt 608 axial nach oben)."""
    body = box(-TOP_X, TOP_X, -TOP_Y, TOP_Y, Z_BT, Z_MF).edges("|Z").fillet(3.0)
    body = body.union(zcyl(0, 0, 26.6, Z_BRG + 7.0, Z_BT + 0.1))
    body = body.cut(zcyl(0, 0, 19.8, Z_BRG + 6.0, Z_COLLAR_UP + 8.5))
    body = body.cut(zcyl(0, 0, 21.4, Z_COLLAR_UP + 8.5, Z_BT + 0.2))
    body = body.cut(zcyl(0, 0, 8.0, Z_BT, Z_MF + 1))
    body = body.cut(zcyl(0, 0, 22.4, Z_MF - 2.2, Z_MF + 1))                # Motorzentrierung
    body = body.cut(box(-3.5, 3.5, -20, 20, Z_BRG + 6.0, Z_CPL + 7.5))      # Montagefenster (beidseitig)
    for sx in (-1, 1):
        for sy in (-1, 1):
            body = body.cut(zcyl(sx * 15.5, sy * 15.5, 3.4, Z_BT - 1, Z_MF + 1))
            body = body.cut(zcyl(sx * 15.5, sy * 15.5, 6.2, Z_BT - 1, Z_BT + 3.0))
    for x, y in TIE:
        body = body.cut(zcyl(x, y, 4.5, Z_BT - 1, Z_MF + 1))
    return body


def cover():
    """Motorhaube mit neutraler Deckplatte (Platzhalter-Bohrungen)."""
    body = box(-TOP_X, TOP_X, -TOP_Y, TOP_Y, Z_MF, Z_TOP).edges("|Z").fillet(3.0)
    body = body.faces(">Z").edges().fillet(1.5)
    body = body.cut(box(-22.75, 22.75, -22.75, 22.75, Z_MF - 1, Z_MF + COVER_IN_H))
    for x, y in TIE:
        body = body.cut(zcyl(x, y, 4.5, Z_MF - 1, Z_TOP + 1))
        body = body.cut(zcyl(x, y, 8.0, Z_TOP - 4.5, Z_TOP + 1))
    for sx in (-1, 1):
        for sy in (-1, 1):
            body = body.cut(zcyl(sx * 15.0, sy * 15.0, 6.4, Z_TOP - 7.5, Z_TOP + 1))
    body = body.cut(xcyl(0, Z_MF + 13.5, 12.5, -TOP_X - 1, -20.0))       # Kabelverschraubung M12
    return body

# ----------------------------------------------------------------------------- Kaufteile


def motor():
    body = box(-21.15, 21.15, -21.15, 21.15, Z_MF, Z_MF + MOTOR_H).edges("|Z").chamfer(3.5)
    body = body.union(zcyl(0, 0, 22.0, Z_MF - 2.0, Z_MF))
    body = body.union(zcyl(0, 0, 5.0, Z_MF - 24.0, Z_MF))
    return body


def coupling():
    body = zcyl(0, 0, 19.0, Z_CPL, Z_CPL + 25.0)
    for zc in (Z_CPL + 9.5, Z_CPL + 12.5, Z_CPL + 15.5):
        body = body.cut(zcyl(0, 0, 30, zc - 0.6, zc + 0.6).cut(zcyl(0, 0, 15.0, zc - 1, zc + 1)))
    return body.cut(zcyl(0, 0, 5.0, Z_CPL + 12.5, Z_CPL + 26)).cut(zcyl(0, 0, 8.0, Z_CPL - 1, Z_CPL + 12.5))


def collar(z0):
    body = zcyl(0, 0, 16.0, z0, z0 + 8.0).cut(zcyl(0, 0, 8.0, z0 - 1, z0 + 9))
    return body.cut(ycyl(0, z0 + 4.0, 4.0, 3.5, 9.0))


def bearing():
    body = zcyl(0, 0, 22.0, Z_BRG, Z_BRG + 7.0).cut(zcyl(0, 0, 8.0, Z_BRG - 1, Z_BRG + 8))
    ring = zcyl(0, 0, 19.0, Z_BRG + 6.7, Z_BRG + 7.1).cut(zcyl(0, 0, 12.0, Z_BRG, Z_BRG + 8))
    ring2 = zcyl(0, 0, 19.0, Z_BRG - 0.1, Z_BRG + 0.3).cut(zcyl(0, 0, 12.0, Z_BRG - 1, Z_BRG + 8))
    return body.cut(ring).cut(ring2)


def lead_screw():
    return zcyl(0, 0, 8.0, Z_SE, Z_ST)


def t8_nut(Cz):
    zf = Cz + CAR_TOP
    body = zcyl(0, 0, 22.0, zf, zf + FLANGE_T).union(zcyl(0, 0, 10.2, Cz + NUT_BARREL0, zf))
    body = body.cut(zcyl(0, 0, 8.0, Cz, zf + 5))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        body = body.cut(zcyl(8 * math.cos(a), 8 * math.sin(a), 3.5, zf - 1, zf + 5))
    return body


def bolt_y(x, z, y_head, length, head_dir=+1):
    """Zylinderschraube M4 entlang Y; Kopf liegt bei y_head (Auflage), Schaft in -head_dir."""
    if head_dir > 0:
        head = ycyl(x, z, 7.0, y_head, y_head + 4.0)
        shank = ycyl(x, z, 4.0, y_head - length, y_head)
    else:
        head = ycyl(x, z, 7.0, y_head - 4.0, y_head)
        shank = ycyl(x, z, 4.0, y_head, y_head + length)
    return head.union(shank)


def nyloc_y(x, z, y0, y1):
    return hexprism_y(x, z, 7.0, y0, y1).cut(ycyl(x, z, 4.0, y0 - 1, y1 + 1))


def tie_bolt(x, y):
    zt = Z_TOP - 4.5
    return zcyl(x, y, 7.0, zt, zt + 4.0).union(zcyl(x, y, 4.0, zt - 45.0, zt))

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
    parts["Motorplatte"] = (motor_plate(), "dunkel")
    parts["Motorhaube"] = (cover(), "grau")
    parts["Mutternschlitten"] = (carrier(Cz), "lila")
    if with_hardware:
        parts["Motor_NEMA17_Pancake"] = (motor(), "dunkel")
        parts["Kupplung_5x8"] = (coupling(), "stahl")
        parts["Stellring_oben"] = (collar(Z_COLLAR_UP), "stahl")
        parts["Stellring_unten"] = (collar(Z_COLLAR_LO), "stahl")
        parts["Lager_608ZZ"] = (bearing(), "stahl")
        parts["Spindel_Tr8x2"] = (lead_screw(), "stahl")
        parts["Mutter_T8_Flansch"] = (t8_nut(Cz), "messing")
        for side, f in (("R", lambda a: a), ("L", rot_left)):
            parts[f"Stift_Koppel_oben_{side}"] = (f(pin(ps["C"])), "stahl")
            parts[f"Stift_Hebel_{side}"] = (f(pin(ps["E"])), "stahl")
            for nm, p, ln in (("A_innen", AI, 45.0), ("A_aussen", AO, 45.0)):
                parts[f"M4x45_{nm}_{side}"] = (f(bolt_y(p[0], p[1], Y_OUT + 0.8, ln)), "dunkel")
                parts[f"Mutter_{nm}_{side}"] = (f(nyloc_y(p[0], p[1], -Y_OUT - 2.0, -Y_OUT + 3.0)), "dunkel")
            for nm, p in (("B_innen", ps["Bi"]), ("B_aussen", ps["Bo"])):
                parts[f"M4x30_{nm}_{side}"] = (f(bolt_y(p[0], p[1], FING_HALF + 0.8, 30.0)), "dunkel")
                parts[f"Mutter_{nm}_{side}"] = (f(nyloc_y(p[0], p[1], -FING_HALF - 3.0, -FING_HALF + 2.0)), "dunkel")
        for i, (x, y) in enumerate(TIE):
            parts[f"M4x45_Zuganker_{i + 1}"] = (tie_bolt(x, y), "dunkel")
    return parts


def to_export_frame(shape):
    """Ursprung -> Mitte Montageflaeche oben."""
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
    print(f"C_MAX={C_MAX:.2f} C_MIN={C_MIN:.2f} Z_CEIL={Z_CEIL:.2f} Z_BRG={Z_BRG:.2f} Z_CPL={Z_CPL:.2f} "
          f"Z_MF={Z_MF:.2f} Z_BT={Z_BT:.2f} Z_TOP={Z_TOP:.2f} Z_SE={Z_SE:.2f} Z_ST={Z_ST:.2f} "
          f"Spindel={Z_ST - Z_SE:.1f}")
