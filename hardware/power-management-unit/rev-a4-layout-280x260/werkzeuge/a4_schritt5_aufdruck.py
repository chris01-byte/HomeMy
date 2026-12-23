#!/usr/bin/env python3
"""A4 Schritt 5: Bestückungsdruck (nach Schritt 4). Kupfer und Bohrungen bleiben unverändert.

Aufruf:  /usr/bin/python3 a4_schritt5_aufdruck.py <kicad-ordner>

  1. Alle Drucklinien der Bauformen mindestens 0,15 mm breit (Bibliothek und Platine gleich).
  2. Titel, Funktion, Spannung und Polung an jedem Stecker, Schraubseite der Klemmen J1 bis J6, Warnhinweise, Kurznamen
     der Messpunkte, Kennzeichen an D1, D2 und D63.
  3. Alle Bezeichner neu gesetzt: 1,0 mm hoch, außerhalb der Bauteilumrisse, näher am eigenen als an einem fremden Bauteil.

Ein Raster von 0,1 mm hält fest, was belegt ist: Lötstopp-Öffnungen, vorhandener Druck, Bauteilumrisse, Bohrungen.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a4_bauteil_hilfen import *  # noqa: E402,F401,F403
from a4_bauteil_hilfen import P, V, MM, mm, math, pcbnew, LAY, S4, rot, OFFEN  # noqa: E402
from a3_layout_lib import np, Image, ImageDraw  # noqa: E402

SILK = pcbnew.F_SilkS
RES = 0.1
B, H_ = 2800, 2600
VIAS = [True]


# ---------------------------------------------------------------- 1. Linienbreite
def linien(kicad):
    """0,15 mm Mindestbreite: in den Bibliotheksdateien als Text ersetzt, auf der Platine über pcbnew."""
    n = 0
    for wurzel, _, dateien in os.walk(os.path.join(kicad, 'libraries')):
        for d in dateien:
            if not d.endswith('.kicad_mod'):
                continue
            p = os.path.join(wurzel, d)
            s = open(p, encoding='utf-8').read()
            out, i = [], 0
            for m in re.finditer(r'\(fp_(line|arc|circle|poly|rect|curve)\b', s):
                if m.start() < i:
                    continue
                j, t = m.start(), 0
                while True:
                    t += {'(': 1, ')': -1}.get(s[j], 0)
                    j += 1
                    if t == 0:
                        break
                teil_ = s[m.start():j]
                if '.SilkS"' in teil_:
                    teil_ = re.sub(r'\(width (0\.0\d*|0\.1[0-4]\d*|0\.1)\)', '(width 0.15)', teil_)
                out += [s[i:m.start()], teil_]
                i = j
            neu = ''.join(out) + s[i:]
            if neu != s:
                open(p, 'w', encoding='utf-8').write(neu)
                n += 1
    k = 0
    for f in P.b.GetFootprints():
        for g in f.GraphicalItems():
            if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and g.GetClass() == 'PCB_SHAPE' and 0 < mm(g.GetWidth()) < 0.1499:
                g.SetWidth(MM(0.15))
                k += 1
    P.log.append(f'Linienbreite 0,15 mm: {n} Bauformen, {k} Linien')


# ---------------------------------------------------------------- 2. Raster und Platzsuche
class Raster:
    def __init__(self):
        self.hart = Image.new('1', (B, H_))          # Lötstopp-Öffnungen, Druck, Rand
        self.hof = Image.new('1', (B, H_))           # Bauteilumrisse
        self.via = Image.new('1', (B, H_))
        self.dh, self.dc, self.dv = ImageDraw.Draw(self.hart), ImageDraw.Draw(self.hof), ImageDraw.Draw(self.via)
        r = 10
        self.dh.rectangle((0, 0, B, r), fill=1)
        self.dh.rectangle((0, H_ - r, B, H_), fill=1)
        self.dh.rectangle((0, 0, r, H_), fill=1)
        self.dh.rectangle((B - r, 0, B, H_), fill=1)
        self.boxen = {}
        for f in P.b.GetFootprints():
            for q in f.Pads():
                if q.IsOnLayer(pcbnew.F_Mask) or q.GetDrillSize().x > 0:
                    b = q.GetBoundingBox()
                    m = 0.2 + (1.5 if q.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else 0)
                    self.rect(self.dh, mm(b.GetX()) - m, mm(b.GetY()) - m, mm(b.GetRight()) + m, mm(b.GetBottom()) + m)
            for g in f.GraphicalItems():
                if g.GetLayer() == SILK:
                    self.form(g)
            c = f.GetCourtyard(pcbnew.F_CrtYd)
            for i in range(c.OutlineCount()):
                o = c.Outline(i)
                self.dc.polygon([(mm(o.CPoint(k).x) / RES, mm(o.CPoint(k).y) / RES) for k in range(o.PointCount())], fill=1, outline=1)
            if c.OutlineCount():
                b = c.BBox()
                self.boxen[f.GetReference()] = (mm(b.GetX()), mm(b.GetY()), mm(b.GetRight()), mm(b.GetBottom()))
        for g in P.b.GetDrawings():
            if g.GetLayer() == SILK:
                if g.GetClass() == 'PCB_SHAPE':
                    self.form(g)
                else:
                    self.kasten(g)
        for t in P.b.GetTracks():
            if t.GetClass() == 'PCB_VIA':
                x, y, r = mm(t.GetPosition().x) / RES, mm(t.GetPosition().y) / RES, (mm(t.GetDrillValue()) / 2 + 0.1) / RES
                self.dv.ellipse((x - r, y - r, x + r, y + r), fill=1)

    @staticmethod
    def rect(d, x0, y0, x1, y1):
        d.rectangle((x0 / RES, y0 / RES, x1 / RES, y1 / RES), fill=1)

    def form(self, g):
        w = max(1, int(round((mm(g.GetWidth()) + 0.3) / RES)))
        a, b = g.GetStart(), g.GetEnd()
        art = g.GetShape()
        if art == pcbnew.SHAPE_T_SEGMENT:
            p = [(mm(a.x) / RES, mm(a.y) / RES), (mm(b.x) / RES, mm(b.y) / RES)]
            self.dh.line(p, fill=1, width=w)
            for x, y in p:
                self.dh.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=1)
        elif art == pcbnew.SHAPE_T_RECT:
            x0, x1, y0, y1 = sorted((mm(a.x), mm(b.x))) + sorted((mm(a.y), mm(b.y)))
            for p in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                self.dh.line([(x / RES, y / RES) for x, y in p], fill=1, width=w)
        else:
            q = g.GetBoundingBox()
            self.rect(self.dh, mm(q.GetX()) - 0.15, mm(q.GetY()) - 0.15, mm(q.GetRight()) + 0.15, mm(q.GetBottom()) + 0.15)

    def kasten(self, t, rand=0.15):
        q = t.GetBoundingBox()
        self.rect(self.dh, mm(q.GetX()) - rand, mm(q.GetY()) - rand, mm(q.GetRight()) + rand, mm(q.GetBottom()) + rand)

    def frei(self, cx, cy, w, h, r, hof=True, via=True):
        """Mittelpunkte freier Rechtecke w × h im Umkreis r um (cx, cy): zwei Felder x, y."""
        x0, y0 = max(0, int((cx - r - w) / RES)), max(0, int((cy - r - h) / RES))
        x1, y1 = min(B, int((cx + r + w) / RES)), min(H_, int((cy + r + h) / RES))
        k = (x0, y0, x1, y1)
        a = np.array(self.hart.crop(k), dtype=bool)
        if hof:
            a |= np.array(self.hof.crop(k), dtype=bool)
        if via:
            a |= np.array(self.via.crop(k), dtype=bool)
        i = np.zeros((a.shape[0] + 1, a.shape[1] + 1), dtype=np.int32)
        i[1:, 1:] = a.astype(np.int32).cumsum(0).cumsum(1)
        nw, nh = int(math.ceil(w / RES)) + 1, int(math.ceil(h / RES)) + 1
        if i.shape[0] <= nh or i.shape[1] <= nw:
            return np.empty(0), np.empty(0)
        s = i[nh:, nw:] - i[:-nh, nw:] - i[nh:, :-nw] + i[:-nh, :-nw]
        ys, xs = np.nonzero(s == 0)
        return (x0 + xs + nw / 2) * RES, (y0 + ys + nh / 2) * RES


R = [None]


def masse_text(t):
    q = t.GetBoundingBox()
    return mm(q.GetWidth()), mm(q.GetHeight())


def setze_text(t, x, y, winkel=0):
    """Mitte des Textkastens nach (x, y)."""
    t.SetTextAngle(pcbnew.EDA_ANGLE(winkel, pcbnew.DEGREES_T))
    t.SetPosition(V(x, y))
    c = t.GetBoundingBox().GetCenter()
    p = t.GetPosition()
    t.SetPosition(pcbnew.VECTOR2I(p.x + MM(x) - c.x, p.y + MM(y) - c.y))
    R[0].kasten(t)


def neuer_text(s, h, d):
    t = pcbnew.PCB_TEXT(P.b)
    t.SetText(s)
    t.SetLayer(SILK)
    t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h)))
    t.SetTextThickness(MM(d))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    P.b.Add(t)
    return t


def beschrifte(s, x, y, h=1.2, d=0.18, r=6.0, winkel=(0,), hof=True):
    """Text möglichst nah an (x, y) an eine freie Stelle setzen. Rückgabe: Ort oder None."""
    t = neuer_text(s, h, d)
    best = None
    for w in winkel:
        t.SetTextAngle(pcbnew.EDA_ANGLE(w, pcbnew.DEGREES_T))
        b, hh = masse_text(t)
        for via in (True, False):
            X, Y = R[0].frei(x, y, b + 0.2, hh + 0.2, r, hof, via)
            if len(X):
                e = np.hypot(X - x, Y - y) + (1.0 if w else 0) + (0 if via else 0.8)
                i = int(np.argmin(e))
                if e[i] <= r and (best is None or e[i] < best[0]):
                    best = (float(e[i]), float(X[i]), float(Y[i]), w)
    if best is None:
        P.b.Delete(t)
        OFFEN.append(f'Aufdruck „{s}“ bei ({x}, {y}): kein Platz')
        return None
    setze_text(t, best[1], best[2], best[3])
    return best[1], best[2]


def strich(a, b, w=0.5):
    g = pcbnew.PCB_SHAPE(P.b, pcbnew.SHAPE_T_SEGMENT)
    g.SetStart(V(*a))
    g.SetEnd(V(*b))
    g.SetWidth(MM(w))
    g.SetLayer(SILK)
    P.b.Add(g)
    R[0].form(g)


# ---------------------------------------------------------------- 3. Inhalte
MESSPUNKTE = {
    1: 'AKKU+ 42V', 2: 'NACH RSH1 42V', 3: 'RSH1+ 42V', 4: 'RSH1- 42V', 5: 'HAUPT-S 42V', 6: 'SYS+ 42V', 7: 'RSH2+ 42V', 8: 'RSH2- 42V', 9: 'MOT-S 42V',
    10: 'MOTION+ 42V', 11: 'PC+ 42V', 12: 'LOGIK+ 42V', 13: '5V', 14: '3V3', 15: 'AKKU-', 16: 'GND', 17: 'AON 3V3', 18: 'WECK EN', 19: 'HAUPTFEHLER', 20: 'TMR U1',
    21: 'MOT EIN', 22: 'MOT FLT', 23: 'MOT TEMP', 24: 'TMR U2', 25: 'IMON', 26: 'CHOP GATE', 27: '10V', 28: '2V5', 29: 'CHOP FLT', 30: 'CHOP AKTIV',
    31: 'CAN TX', 32: 'CAN RX', 33: 'HALTEN', 34: 'MOT RESET', 35: 'LIFT+', 36: 'LIFT-', 37: 'PC FLT', 38: 'PC PG', 39: 'LOGIK FLT', 40: 'LOGIK PG',
    41: 'ARMED', 42: 'FREIGABE', 43: 'WATCHDOG', 44: 'RESET', 45: 'WECK ROH', 46: 'CHOP GND'}

# Stecker: Text, Suchpunkt, Höhe; Zeichen an den Stiften: (Pin, Zeichen)
STECKER = {
    'J3': ('J3 ARM LINKS + 42V', (222.0, 26.0), 1.5, ()), 'J4': ('J4 ARM LINKS -', (263.0, 57.5), 1.5, ()),
    'J5': ('J5 ARM RECHTS + 42V', (252.0, 26.0), 1.5, ()), 'J6': ('J6 ARM RECHTS -', (263.0, 89.5), 1.5, ()),
    'J7': ('J7 FAHRANTRIEB\n42V AUS', (260.0, 105.4), 1.2, ((1, '+'), (2, '-'))), 'J8': ('J8 LIFT-WANDLER\n42V AUS', (260.0, 131.4), 1.2, ((1, '+'), (2, '-'))),
    'J9': ('J9 PC-WANDLER\n42V AUS', (20.0, 161.5), 1.2, ((1, '+'), (2, '-'))), 'J10': ('J10 5-V-WANDLER\n42V AUS', (20.0, 187.5), 1.2, ((1, '+'), (2, '-'))),
    'J11': ('J11 5V EINGANG', (20.0, 213.5), 1.2, ((1, '+'), (2, '-'))), 'J12': ('J12 BREMSWIDERSTAND\n42V', (260.0, 157.4), 1.2, ((1, '+'), (2, 'SCHALTER'))),
    'J13': ('J13 UNBESTÜCKT', (19.0, 239.5), 1.2, ((1, '+'), (2, '-'))), 'J14': ('J14 FÜHLER BREMSE\nCHOPPER', (258.5, 204.8), 1.2, ()),
    'J15': ('J15 FÜHLER ESP32', (256.8, 184.0), 1.2, ()),
    'J16': ('J16 CAN EIN:\nH L G S', (24.0, 256.5), 1.0, ()), 'J17': ('J17 CAN AUS: H L G S', (50.0, 256.5), 1.0, ()),
    'J18': ('J18 LED 5V 5A', (115.0, 244.5), 1.2, ((1, '+'), (2, 'DATEN'), (3, '-'))), 'J20': ('J20 TASTER, NUR KONTAKT', (84.9, 244.0), 1.2, ((1, '3V3'), (2, 'GND'))),
    'J21': ('J21 SERVICE 3,3V\nG RX TX BOOT EN', (206.0, 257.3), 1.0, ((1, 'G'),)),
    'J22': ('J22 STOPP 3,3V\nNUR KONTAKT', (149.0, 255.5), 1.2, ((1, '3V3'), (2, 'GND'), (3, 'RÜCK'))),
    'J23': ('J23 UNBESTÜCKT', (133.0, 243.6), 1.0, ()), 'J24': ('J24 HALL\n1 3V3 2 SIG\n3 G', (273.0, 241.5), 1.0, ()),
}
HINWEISE = [('IMMER 42V - AUCH AUSGESCHALTET', (47.0, 42.5), 1.5, 0.25), ('IMMER 42V - AUCH AUSGESCHALTET', (47.0, 67.5), 1.5, 0.25),
            ('NACH AUS 5 MIN GELADEN', (256.0, 200.8), 1.2, 0.18), ('NACH AUS 5 MIN\nGELADEN', (258.0, 165.0), 1.2, 0.18),
            ('STECKER NUR SPANNUNGSFREI\nSTECKEN UND ZIEHEN', (200.0, 8.5), 1.5, 0.25),
            ('NUR SPANNUNGSFREI\nSTECKEN', (257.0, 118.5), 1.2, 0.18)]


def inhalte():
    # --- alte Texte und Zeichen: Titel, K an D1, Pfeil und Schriftzug von J2 auf der falschen Seite, Akkutexte
    for g in list(P.b.GetDrawings()):
        if g.GetLayer() != SILK:
            continue
        if g.GetClass() == 'PCB_TEXT' and g.GetText() != 'KLEBER' and not (g.GetText() == 'KABEL' and mm(g.GetPosition().y) < 60):
            P.rm(g)
        elif g.GetClass() == 'PCB_SHAPE' and g.GetShape() == pcbnew.SHAPE_T_SEGMENT and mm(g.GetStart().x) < 13.1 and 104 < mm(g.GetStart().y) < 107.5:
            P.rm(g)
    for f in P.b.GetFootprints():                    # Bezeichner zuerst ausblenden, sie kommen zuletzt
        f.Reference().SetVisible(False)
    R[0] = Raster()
    # --- Schraubseiten der Klemmen (kräftiger Strich) und Kabelrichtung von J2
    for ref, seite in (('J1', 'o'), ('J3', 'o'), ('J5', 'o'), ('J2', 'u'), ('J4', 'r'), ('J6', 'r')):
        x0, y0, x1, y1 = R[0].boxen[ref]
        if seite in 'ou':
            y = y0 - 0.5 if seite == 'o' else y1 + 0.5
            strich((x0 + 0.5, y), (x1 - 0.5, y), 0.6)
            beschrifte('SCHRAUBE', (x0 + x1) / 2, y - 1.4 if seite == 'o' else y + 1.4, 1.0, 0.15, 5.0)
        else:
            strich((x1 + 0.5, y0 + 0.5), (x1 + 0.5, y1 - 0.5), 0.6)
            beschrifte('SCHRAUBE', x1 + 1.9, (y0 + y1) / 2, 1.0, 0.15, 5.0, (90,))
    y = 121.0
    strich((13.0, y), (4.0, y), 0.3)
    strich((4.0, y), (5.5, y - 1.0), 0.3)
    strich((4.0, y), (5.5, y + 1.0), 0.3)
    beschrifte('KABEL', 8.5, y + 1.8, 1.2, 0.2, 3.0)
    beschrifte('J1 AKKU + 42V', 9.0, 57.8, 1.5, 0.25, 8.0)
    beschrifte('J2 AKKU -', 8.0, 115.5, 1.5, 0.25, 8.0)
    beschrifte('HomeMy PMU Rev A4', 144.0, 6.0, 1.8, 0.3, 12.0)
    # --- Stecker
    for ref, (s, (x, y), h, stifte) in STECKER.items():
        x0, y0, x1, y1 = R[0].boxen[ref]
        f = P.fp(ref)
        for pin, z in stifte:
            px, py = P.pp(ref, pin)
            wo = {'r': (x0 - 1.1, py), 'l': (x1 + 1.1, py), 'u': (px, y0 - 1.1)}['r' if x1 > 278 else 'l' if x0 < 2 else 'u']
            if ref in ('J20', 'J22'):                # in einer Zeile genau über den Stiften, zwischen Schutzdiode und Lötfläche
                t = neuer_text(z, 1.0, 0.15)
                t.SetPosition(V(px, 248.45))
                R[0].kasten(t)
                continue
            beschrifte(z, *wo, 1.6 if len(z) == 1 else 1.0, 0.25 if len(z) == 1 else 0.15, 2.5 if len(z) == 1 else 7.0)
        beschrifte(s, x, y, h, 0.15 if h <= 1 else 0.18 if h < 1.5 else 0.25, 9.0)
    for s, (x, y), h, d in HINWEISE:
        beschrifte(s, x, y, h, d, 14.0)
    # --- Polung: Anschluss 1 der vier großen Schutzdioden neben dem Punkt der Bauform, Kathode von D63
    for ref in ('D1', 'D2', 'D501', 'D502'):
        f = P.fp(ref)
        dx, dy = rot(-5.0, 0, f.GetOrientationDegrees())
        beschrifte('1', mm(f.GetPosition().x) + dx + (1.3 if abs(dy) > 1 else 0), mm(f.GetPosition().y) + dy + (1.5 if abs(dx) > 1 else 0), 1.2, 0.2, 2.5)
    beschrifte('K', 225.6, 205.0, 1.5, 0.25, 2.5)
    # --- Messpunkte
    for i, s in MESSPUNKTE.items():
        x, y = P.pp(f'TP{i}', 1)
        beschrifte(f'TP{i} {s}', x, y, 1.0, 0.15, 9.0, (0, 90))


def bezeichner():
    """Bezeichner nach Dichte der Umgebung: zuerst die kleinen, eng stehenden Bauteile."""
    ras = R[0]
    fest = set(STECKER) | {'J1', 'J2'} | {f'TP{i}' for i in MESSPUNKTE}
    refs = [f.GetReference() for f in P.b.GetFootprints() if f.GetReference() not in fest and not f.GetReference().startswith(('FID', 'H'))]
    box = {r: ras.boxen.get(r) for r in refs}
    box = {r: b for r, b in box.items() if b}
    alle = list(ras.boxen.items())
    A = np.array([b for _, b in alle])
    mitte = np.stack([(A[:, 0] + A[:, 2]) / 2, (A[:, 1] + A[:, 3]) / 2], 1)
    nachbarn = {r: int((np.hypot(mitte[:, 0] - (b[0] + b[2]) / 2, mitte[:, 1] - (b[1] + b[3]) / 2) < 6).sum()) for r, b in box.items()}
    aus, fern = [], []
    for r in sorted(box, key=lambda r: (-nachbarn[r], (box[r][2] - box[r][0]) * (box[r][3] - box[r][1]), r)):
        x0, y0, x1, y1 = box[r]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        t = P.fp(r).Reference()
        t.SetLayer(SILK)
        t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
        t.SetTextThickness(MM(0.15))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        t.SetKeepUpright(False)
        t.SetVisible(True)
        nah = np.array([b for n, b in alle if n != r and b[0] < cx + 14 and b[2] > cx - 14 and b[1] < cy + 14 and b[3] > cy - 14]).reshape(-1, 4)
        best = None
        um = max(x1 - x0, y1 - y0) / 2 + 4.0
        for w in (0, 90):
            t.SetTextAngle(pcbnew.EDA_ANGLE(w, pcbnew.DEGREES_T))
            b, h = masse_text(t)
            for via in (True, False):
                X, Y = ras.frei(cx, cy, b, h, um, True, via)
                if not len(X):
                    continue
                ex, ey = np.maximum(np.maximum(x0 - X - b / 2, X - b / 2 - x1), 0), np.maximum(np.maximum(y0 - Y - h / 2, Y - h / 2 - y1), 0)
                eigen = np.hypot(ex, ey)
                fremd = np.full(len(X), 99.0)
                for f0, g0, f1, g1 in nah:
                    fremd = np.minimum(fremd, np.hypot(np.maximum(np.maximum(f0 - X - b / 2, X - b / 2 - f1), 0), np.maximum(np.maximum(g0 - Y - h / 2, Y - h / 2 - g1), 0)))
                kosten = eigen + 4.0 * np.maximum(0, eigen + 0.1 - fremd) + 0.15 * np.hypot(X - cx, Y - cy) + (0.3 if w else 0) + (0 if via else 0.6)
                i = int(np.argmin(kosten))
                if best is None or kosten[i] < best[0]:
                    best = (float(kosten[i]), float(X[i]), float(Y[i]), w, float(eigen[i]), float(fremd[i]))
        if best is None or best[4] > 4.0 or (best[4] > 1.5 and best[4] > best[5]):     # sonst läse er sich als Name des Nachbarn
            t.SetVisible(False)
            aus.append(r)
            continue
        setze_text(t, best[1], best[2], best[3])
        if best[4] > best[5] + 0.05:
            fern.append(r)
    P.log.append(f'{len(box) - len(aus)} von {len(box)} Bezeichnern gesetzt; ohne Platz: {aus}; näher an einem fremden Bauteil: {len(fern)} {fern}')


def angaben(kicad):
    """Angaben für den Fertiger in der Platinendatei: Schriftfeld, Einpresslöcher gekennzeichnet, Oberfläche chemisch Zinn."""
    b = P.b.GetTitleBlock()
    b.SetTitle('HomeMy PMU Rev A4 — WIP / NOT RELEASED')
    b.SetDate(S4.DATUM)
    b.SetRevision('A4')
    P.b.SetTitleBlock(b)
    pfad = os.path.join(kicad, 'libraries', 'PMU.pretty')
    f = pcbnew.FootprintLoad(pfad, 'Wurth_7461103')
    for g in [f, *(P.fp(f'J{i}') for i in range(1, 7))]:
        for q in g.Pads():
            q.SetProperty(pcbnew.PAD_PROP_PRESSFIT)
        g.SetLibDescription('https://www.we-online.com/components/products/datasheet/7461103.pdf; press-fit, finished hole 1.475+/-0.05mm after '
                            'immersion tin, barrel copper 38..50um, qualified press-fit process. Drill CAM must compensate plating.')
    pcbnew.FootprintSave(pfad, f)


def oberflaeche(kicad):
    """Der Lagenaufbau ist über pcbnew nicht schreibbar; geändert wird nur dieser eine Eintrag der gespeicherten Datei."""
    s = open(P.path, encoding='utf-8').read()
    if s.count('(copper_finish "ENIG")') != 1:
        raise SystemExit('Oberfläche im Lagenaufbau nicht eindeutig gefunden')
    open(P.path, 'w', encoding='utf-8').write(s.replace('(copper_finish "ENIG")', '(copper_finish "Immersion tin")'))


if __name__ == '__main__':
    linien(sys.argv[1])
    angaben(sys.argv[1])
    inhalte()
    bezeichner()
    fertig(fuellen=False, danach=lambda: oberflaeche(sys.argv[1]))
