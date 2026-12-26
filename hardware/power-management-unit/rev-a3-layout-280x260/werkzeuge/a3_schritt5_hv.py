#!/usr/bin/env python3
"""A3 Schritt 5: Abstandsregel 42 V (A3-33).

Aufruf:  /usr/bin/python3 a3_schritt5_hv.py <kicad-ordner> <teil> [<teil> ...]

Teile (in dieser Reihenfolge, jeder genau einmal):
  bahnen  Bahnen, die ein Pad nach der 42-V-Regel zu dicht passieren, auf derselben Lage mit 0,45 mm Abstand neu
          verlegen (ein Versuch je Bahnzug; was nicht gelingt, bleibt unverändert und steht unter OFFEN)
  vias    Vias, die einem Pad zu nahe stehen, um höchstens 0,6 mm wegrücken; die Bahnenden wandern mit
  hand    die sieben Stellen, an denen der Wegsucher keinen Weg fand, mit festen Koordinaten (jede Stelle einzeln
          ausgemessen); C206 und ein Massevia rücken dafür um 0,4 mm
  regel   Regeltext mit den benannten Ausnahmen an die .kicad_dru hängen

Die zu bearbeitenden Stellen kommen aus einem Probelauf der Regel auf einer Kopie (a3_hv_regel.probe).
"""
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TEILE = sys.argv[2:]
import a3_hv_regel as hvr  # noqa: E402
from a3_bauteil_hilfen import *  # noqa: E402,F401,F403
from a3_layout_lib import LNAME, PCB, LAY  # noqa: E402

HV = set(hvr.HV_NETZE)
ZIEL = 0.45                 # angestrebter Abstand; die Regel verlangt 0,4 mm, das Raster des Wegsuchers ist 0,1 mm


def _probe():
    with tempfile.TemporaryDirectory() as d:
        P.save()
        return hvr.probe(KICAD, os.path.join(d, 'k'))[0]


def _uuid_map():
    return {t.m_Uuid.AsString(): t for t in P.b.GetTracks()}


def _pt(v):
    return (v.x, v.y)


def _id(o):
    return o.m_Uuid.AsString()


RAND = 2.5        # so weit um die Meldungen herum wird das Netz auf der Lage neu verlegt


def _schnitt(a, b, win):
    """Punkt, an dem die Strecke a-b (a innen, b außen) das Fenster verlässt."""
    x0, y0, x1, y1 = win
    t = 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx > 0:
        t = min(t, (x1 - a[0]) / dx)
    if dx < 0:
        t = min(t, (x0 - a[0]) / dx)
    if dy > 0:
        t = min(t, (y1 - a[1]) / dy)
    if dy < 0:
        t = min(t, (y0 - a[1]) / dy)
    return (round(a[0] + t * dx, 4), round(a[1] + t * dy, 4))


def _gruppe(o):
    g = o.GetParentGroup()
    return g if g is not None else None


def _lokal_neu(net, lay, win, breiten):
    """Bahnen des Netzes mit einer der genannten Breiten auf der Lage im Fenster entfernen und ihre Anschlusspunkte
    (alles Kupfer desselben Netzes, das an einem Ende übrig bleibt, und die Schnittpunkte am Fensterrand) mit dem
    Abstand der 42-V-Regel neu verbinden. True bei Erfolg; sonst wird der alte Zustand wiederhergestellt."""
    x0, y0, x1, y1 = win
    lid = LAY[lay]

    def innen(q):
        return x0 <= q[0] <= x1 and y0 <= q[1] <= y1

    weg, gekuerzt, punkte, ziele = [], [], [], []
    for s in list(P.b.GetTracks()):
        if s.GetClass() != 'PCB_TRACK' or s.GetNetname() != net or s.GetLayer() != lid or mm(s.GetWidth()) not in breiten:
            continue
        a, b = (mm(s.GetStart().x), mm(s.GetStart().y)), (mm(s.GetEnd().x), mm(s.GetEnd().y))
        ia, ib = innen(a), innen(b)
        if not ia and not ib:
            continue
        if ia and ib:
            weg.append((s, _gruppe(s)))
            punkte += [a, b]
        else:
            inn, aus = (a, b) if ia else (b, a)
            c = _schnitt(inn, aus, win)
            gekuerzt.append((s, (s.GetStart().x, s.GetStart().y), (s.GetEnd().x, s.GetEnd().y)))
            (s.SetStart if ia else s.SetEnd)(V(*c))
            punkte.append(inn)
            ziele.append(c)

    def zurueck():
        for s, a, b in gekuerzt:
            s.SetStart(pcbnew.VECTOR2I(*a))
            s.SetEnd(pcbnew.VECTOR2I(*b))

    w = sorted({mm(s.GetWidth()) for s, _ in weg} | {mm(s.GetWidth()) for s, _, _ in gekuerzt})
    if len(w) != 1:
        zurueck()
        return False, f'Bahnbreiten {w}'
    w = w[0]
    gruppen = {g.GetName() for _, g in weg if g is not None}
    if len(gruppen) > 1 or (gruppen and any(g is None for _, g in weg)):
        zurueck()
        return False, f'Bahnen aus verschiedenen Gruppen {sorted(gruppen)}'
    gruppe = [g for _, g in weg if g is not None][0] if gruppen else None
    for s, _ in weg:
        P.rm(s)
    # Anschlusspunkte: Enden der entfernten Bahnen, an denen Kupfer desselben Netzes übrig bleibt
    pads = [q for f in P.b.GetFootprints() for q in f.Pads() if q.GetNetname() == net and q.IsOnLayer(lid)]
    rest = [t for t in P.b.GetTracks() if t.GetNetname() == net]
    zonen = [z for z in P.b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == net and z.IsOnLayer(lid)]
    for pt in punkte:
        v = V(*pt)
        pad = [q for q in pads if q.HitTest(v)]
        if pad:
            ziele.append((mm(pad[0].GetPosition().x), mm(pad[0].GetPosition().y)))
            continue
        via = [t for t in rest if t.GetClass() == 'PCB_VIA' and t.HitTest(v)]
        if via:
            ziele.append((mm(via[0].GetPosition().x), mm(via[0].GetPosition().y)))
            continue
        if any(t.GetClass() == 'PCB_TRACK' and t.GetLayer() == lid and t.HitTest(v) for t in rest) \
                or any(z.HitTestFilledArea(lid, v, 0) for z in zonen):
            ziele.append(pt)
    ziele = [z for i, z in enumerate(ziele) if all(math.hypot(z[0] - y[0], z[1] - y[1]) > 0.002 for y in ziele[:i])]

    def alt():
        for s, g in weg:
            P.b.Add(s)
            P._trash.remove(s)
            if g is not None:
                g.AddItem(s)
        zurueck()

    if len(ziele) < 2:
        alt()
        return False, f'{len(ziele)} Anschlusspunkte'
    # Feinraster-ICs, an deren Pads das Netz hier endet, behalten den normalen Abstand (benannte Ausnahme)
    frei = {q.GetParentFootprint().GetReference() for q in pads
            if q.GetParentFootprint().GetReference() in hvr.AUSNAHME_ICS and innen((mm(q.GetPosition().x), mm(q.GetPosition().y)))}

    def zuschlag(pad, own, layer):
        if pad.GetParentFootprint().GetReference() in frei:
            return 0.0
        return ZIEL - 0.22 if (net in HV or pad.GetNetname() in HV) else 0.0

    vorher = {_id(t) for t in P.b.GetTracks()}
    P.pad_zuschlag = zuschlag
    ok = True
    try:
        fertig = [ziele[0]]
        for z in ziele[1:]:
            n = min(fertig, key=lambda f: math.hypot(f[0] - z[0], f[1] - z[1]))
            if P.route(net, (z[0], z[1], lay), (n[0], n[1], lay), layers=(lay,), w=w, clr=0.22,
                       window=(x0 - 1.5, y0 - 1.5, x1 + 1.5, y1 + 1.5)) is None:
                ok = False
                break
            fertig.append(z)
    finally:
        P.pad_zuschlag = None
    neue = [t for t in P.b.GetTracks() if _id(t) not in vorher]
    if not ok:
        for t in neue:
            P.rm(t)
        alt()
        return False, 'kein Weg'
    if gruppe is not None:
        for t in neue:
            gruppe.AddItem(t)
    return True, f'{len(ziele)} Anschlusspunkte, Breite {w} mm' + (f', Ersatzbahnen bleiben in der Gruppe {gruppe.GetName()}' if gruppe is not None else '')


def bahnen():
    hv = _probe()
    um = _uuid_map()
    fenster = {}
    for v in hv:
        tr = [x for x in v['teile'] if x['art'] == 'Track']
        if len(tr) != 1 or tr[0]['uuid'] not in um:
            continue
        t = um[tr[0]['uuid']]
        key = (t.GetNetname(), LNAME[t.GetLayer()], mm(t.GetWidth()))
        xs = [mm(t.GetStart().x), mm(t.GetEnd().x)]
        ys = [mm(t.GetStart().y), mm(t.GetEnd().y)]
        # nur der Teil der Bahn nahe am Pad zählt
        pad = [x for x in v['teile'] if x['ref']][0]
        bx = (max(min(xs), pad['x'] - 2), max(min(ys), pad['y'] - 2), min(max(xs), pad['x'] + 2), min(max(ys), pad['y'] + 2))
        fenster.setdefault(key, []).append([bx[0] - RAND, bx[1] - RAND, bx[2] + RAND, bx[3] + RAND])
    # überlappende Fenster desselben Netzes zusammenlegen
    plan = []
    for key, fl in fenster.items():
        fl = [list(f) for f in fl]
        geaendert = True
        while geaendert:
            geaendert = False
            for i in range(len(fl)):
                for j in range(i + 1, len(fl)):
                    a, b = fl[i], fl[j]
                    if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                        fl[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                        del fl[j]
                        geaendert = True
                        break
                if geaendert:
                    break
        plan += [(key, tuple(round(c, 3) for c in f)) for f in fl]
    P.log.append(f'bahnen: {len(hv)} Meldungen der Regel, {len(plan)} Stellen mit Bahnen')
    n_ok = 0
    for (net, lay, breite), win in plan:
        wer = f'{net} auf {lay} im Fenster ({win[0]:.1f} | {win[1]:.1f})–({win[2]:.1f} | {win[3]:.1f})'
        if lay not in ('F', 'B'):
            OFFEN.append(f'{wer}: Innenlage')
            continue
        ok, info = _lokal_neu(net, lay, win, (breite,))
        if ok:
            n_ok += 1
            P.log.append(f'neu verlegt: {wer}, {info}')
        else:
            OFFEN.append(f'{wer}: {info}')
    P.log.append(f'bahnen: {n_ok} von {len(plan)} Stellen neu verlegt')


def _pad_abstand(pad, x, y):
    bb = pad.GetBoundingBox()
    dx = max(mm(bb.GetX()) - x, 0.0, x - mm(bb.GetRight()))
    dy = max(mm(bb.GetY()) - y, 0.0, y - mm(bb.GetBottom()))
    return math.hypot(dx, dy)


def vias():
    hv = _probe()
    um = _uuid_map()
    faelle = {}
    for v in hv:
        vi = [x for x in v['teile'] if x['art'] == 'Via']
        pa = [x for x in v['teile'] if x['ref']]
        if len(vi) == 1 and pa and vi[0]['uuid'] in um:
            faelle.setdefault(vi[0]['uuid'], []).append(pa[0])
    P.log.append(f'vias: {len(faelle)} Vias')
    for uid, pl in faelle.items():
        v = um[uid]
        net = v.GetNetname()
        x0, y0 = mm(v.GetPosition().x), mm(v.GetPosition().y)
        d = mm(v.GetWidth(pcbnew.F_Cu))
        wer = f'Via {net} ({x0:.2f}, {y0:.2f}) an {", ".join(p["ref"] + "." + p["pad"] for p in pl)}'
        # alle Pads der Außenlagen im Umkreis, für die die Regel gilt
        nah = [q for f in P.b.GetFootprints() for q in f.Pads()
               if q.GetNetname() != net and q.IsOnCopperLayer() and (net in HV or q.GetNetname() in HV)
               and _pad_abstand(q, x0, y0) < 3.0]
        enden = []
        for s in P.b.GetTracks():
            if s.GetClass() != 'PCB_TRACK' or s.GetNetname() != net:
                continue
            for wo, q in (('a', s.GetStart()), ('e', s.GetEnd())):
                if math.hypot(mm(q.x) - x0, mm(q.y) - y0) < d / 2:       # Bahnende liegt im Via-Pad
                    enden.append((s, wo))
        gruppe = v.GetParentGroup()
        best = None
        for r in (0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6):
            for k in range(24):
                x, y = round(x0 + r * math.cos(k * math.pi / 12), 3), round(y0 + r * math.sin(k * math.pi / 12), 3)
                if any(_pad_abstand(q, x, y) < d / 2 + ZIEL - 0.03 for q in nah):
                    continue
                P.b.Remove(v)
                try:
                    ok = P.via_clear(net, x, y, d, 0.2, mm(v.GetDrill()))
                    if ok:
                        for s, wo in enden:
                            o = s.GetEnd() if wo == 'a' else s.GetStart()
                            if not P.seg_clear(net, (x, y), (mm(o.x), mm(o.y)), mm(s.GetWidth()), LNAME[s.GetLayer()], 0.2):
                                ok = False
                                break
                finally:
                    P.b.Add(v)
                    if gruppe is not None:
                        gruppe.AddItem(v)
                if ok:
                    best = (x, y)
                    break
            if best:
                break
        if not best:
            OFFEN.append(f'{wer}: keine freie Lage im Umkreis 0,6 mm')
            continue
        v.SetPosition(V(*best))
        for s, wo in enden:
            (s.SetStart if wo == 'a' else s.SetEnd)(V(*best))
        P.log.append(f'gerückt: {wer} -> ({best[0]}, {best[1]}), {len(enden)} Bahnenden mitgezogen')


# ---------- Handarbeit: feste Koordinaten ----------
def _h_weg(net, lay, win):
    """Alle Bahnen des Netzes auf der Lage entfernen, die ganz im Fenster liegen. Rückgabe: Gruppe der entfernten
    Bahnen (oder None); gemischte Gruppen brechen ab."""
    x0, y0, x1, y1 = win
    weg = []
    for t in list(P.b.GetTracks()):
        if t.GetClass() != 'PCB_TRACK' or t.GetNetname() != net or t.GetLayer() != LAY[lay]:
            continue
        if all(x0 <= mm(q.x) <= x1 and y0 <= mm(q.y) <= y1 for q in (t.GetStart(), t.GetEnd())):
            weg.append(t)
    if not weg:
        raise SystemExit(f'{net}: keine Bahn im Fenster {win}')
    gr = {(_gruppe(t).GetName() if _gruppe(t) is not None else None) for t in weg}
    if len(gr) != 1:
        raise SystemExit(f'{net}: Bahnen aus verschiedenen Gruppen {gr}')
    g = _gruppe(weg[0])
    for t in weg:
        P.rm(t)
    return len(weg), g


def _h_ende(net, lay, alt, neu):
    """Bahnende bei alt auf neu setzen (genau ein Ende wird erwartet)."""
    n = 0
    for t in P.b.GetTracks():
        if t.GetClass() != 'PCB_TRACK' or t.GetNetname() != net or t.GetLayer() != LAY[lay]:
            continue
        for setze, q in ((t.SetStart, t.GetStart()), (t.SetEnd, t.GetEnd())):
            if math.hypot(mm(q.x) - alt[0], mm(q.y) - alt[1]) < 0.002:
                setze(V(*neu))
                n += 1
    if n != 1:
        raise SystemExit(f'{net}: {n} Bahnenden bei {alt} statt 1')


def _h_neu(net, lay, pts, w, gruppe):
    vorher = {_id(t) for t in P.b.GetTracks()}
    P.track(net, pts, w, lay)
    if gruppe is not None:
        for t in P.b.GetTracks():
            if _id(t) not in vorher:
                gruppe.AddItem(t)


def _h_via(net, alt, neu):
    v = [t for t in P.b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetname() == net
         and math.hypot(mm(t.GetPosition().x) - alt[0], mm(t.GetPosition().y) - alt[1]) < 0.002]
    if len(v) != 1:
        raise SystemExit(f'{net}: {len(v)} Vias bei {alt}')
    v = v[0]
    r = mm(v.GetWidth(pcbnew.F_Cu)) / 2
    n = 0
    for t in P.b.GetTracks():
        if t.GetClass() != 'PCB_TRACK' or t.GetNetname() != net:
            continue
        for setze, q in ((t.SetStart, t.GetStart()), (t.SetEnd, t.GetEnd())):
            if math.hypot(mm(q.x) - alt[0], mm(q.y) - alt[1]) < r:
                setze(V(*neu))
                n += 1
    v.SetPosition(V(*neu))
    return n


def hand():
    # 1. R45/R46: PC_SHDN sauber neu (ersetzt die gestuften Bahnen aus Teil "bahnen"), Stichleitung SYS_BUS_P
    #    0,21 mm tiefer, damit sie 0,43 mm unter dem Pad R46.1 liegt.
    n, _ = _h_weg('PC_SHDN', 'F', (22.3, 183.9, 29.0, 187.5))
    _h_ende('PC_SHDN', 'F', (28.5, 187.155), (30.4, 187.155))
    _h_neu('PC_SHDN', 'F', [(24.0, 184.088), (25.3, 184.088), (27.124, 185.912), (28.0, 185.912)], 0.2, None)
    _h_neu('PC_SHDN', 'F', [(24.0, 184.088), (23.1, 184.088), (22.75, 184.438), (22.75, 187.05), (23.1, 187.4),
                            (30.155, 187.4), (30.4, 187.155)], 0.2, None)
    m, g = _h_weg('SYS_BUS_P', 'F', (23.9, 185.0, 31.3, 186.8))
    _h_neu('SYS_BUS_P', 'F', [(24.0, 185.912), (25.038, 186.95), (29.297, 186.95), (31.157, 185.09)], 0.2, g)
    P.log.append(f'R45/R46: PC_SHDN {n} Bahnstücke durch zwei gerade Züge ersetzt; SYS_BUS_P-Stichleitung ({m} Stücke, '
                 f'Gruppe {g.GetName() if g is not None else "–"}) auf y 186,95')
    # 2. R43/R41: PC_UVLO in der Padlücke auf y 170,9 (0,40 mm zu den 42-V-Pads, 0,20 mm zum Pad PC_OVP) und mit
    #    0,5 mm um Pad R43.1; PC_OVP dafür 0,29 mm weiter links.
    n, _ = _h_weg('PC_OVP', 'F', (20.5, 169.5, 23.5, 173.5))
    _h_neu('PC_OVP', 'F', [(23.0, 170.088), (21.7, 170.088), (21.3, 170.488), (21.3, 173.212), (21.586, 173.498)], 0.2, None)
    #    Die Schräge von PC_UVLO lag 0,25 mm an der unteren Padecke; sie rückt 0,3 mm zu PC_OVP hin (dazu 0,52 mm).
    m, _ = _h_weg('PC_UVLO', 'F', (21.5, 169.9, 27.5, 175.95))
    _h_ende('PC_UVLO', 'F', (25.433, 175.912), (25.012, 175.912))
    _h_neu('PC_UVLO', 'F', [(27.0, 170.088), (26.188, 170.9), (22.0, 170.9), (21.75, 171.15), (21.75, 172.65),
                            (25.012, 175.912)], 0.2, None)
    P.log.append(f'R43/R41: PC_OVP ({n} Stücke) und PC_UVLO ({m} Stücke) neu geführt')
    # 3. C27: LOGIC_EFUSE_PGOOD 0,21 mm weiter rechts um C27.1 herum.
    n, _ = _h_weg('LOGIC_EFUSE_PGOOD', 'F', (94.9, 170.9, 97.8, 175.8))
    _h_ende('LOGIC_EFUSE_PGOOD', 'F', (96.775, 171.0), (97.25, 171.0))
    _h_neu('LOGIC_EFUSE_PGOOD', 'F', [(94.95, 175.75), (95.45, 175.75), (97.9, 173.3), (97.9, 171.65), (97.25, 171.0)], 0.2, None)
    P.log.append(f'C27: LOGIC_EFUSE_PGOOD ({n} Stücke) um C27.1 herum auf x 97,9')
    # 4. R21: MAIN_CAP nicht mehr zwischen den beiden 42-V-Pads von R21 hindurch, sondern oben und links um R21 herum.
    n, g = _h_weg('MAIN_CAP', 'F', (66.0, 94.9, 70.6, 99.9))
    _h_neu('MAIN_CAP', 'F', [(70.525, 95.0), (66.95, 95.0), (66.15, 95.8), (66.15, 98.8), (67.203, 99.853), (68.605, 99.853)], 0.2, g)
    P.log.append(f'R21: MAIN_CAP ({n} Stücke, Gruppe {g.GetName() if g is not None else "–"}) außen um R21 geführt')
    # 5. C4: Via BATT_SENSED_P 0,065 mm nach unten (0,41 mm zu C4.1; die Pads von U1 fallen unter die Ausnahme).
    n = _h_via('BATT_SENSED_P', (69.871, 100.275), (69.871, 100.34))
    P.log.append(f'C4: Via BATT_SENSED_P auf (69.871, 100.34), {n} Bahnenden mitgezogen')
    # 6. U11/C206: INA_VBUS läuft zwischen den Pads von U11 und C206.1 (V3V3) nach unten. Die Lücke von 0,7 mm
    #    reicht nicht für 0,4 mm nach beiden Seiten. C206 und das Massevia an C206.2 rücken deshalb 0,4 mm nach
    #    rechts; INA_VBUS läuft dann auf x 33,4 mit je 0,45 mm Abstand.
    fp = P.fp('C206')
    pos = fp.GetPosition()
    fp.SetPosition(pcbnew.VECTOR2I(pos.x + MM(0.4), pos.y))
    _h_weg('V3V3', 'F', (34.0, 80.9, 35.0, 82.05))
    _h_neu('V3V3', 'F', [(34.45, 81.0), (34.9, 81.45), (34.9, 82.0)], 0.25, None)
    _h_weg('LOGIC_GND', 'F', (35.9, 80.2, 37.1, 81.1))
    k = _h_via('LOGIC_GND', (37.048, 80.293), (37.448, 80.293))
    _h_neu('LOGIC_GND', 'F', [(37.448, 80.293), (37.057, 80.293), (36.35, 81.0)], 0.2, None)
    n, g = _h_weg('INA_VBUS', 'F', (32.9, 79.9, 38.45, 83.1))
    _h_ende('INA_VBUS', 'F', (32.995, 80.0), (33.173, 80.0))
    _h_ende('INA_VBUS', 'F', (38.12, 81.0), (38.4, 81.0))
    _h_neu('INA_VBUS', 'F', [(33.173, 80.0), (33.4, 80.227), (33.4, 82.0), (34.47, 83.07), (36.33, 83.07), (38.4, 81.0)], 0.2, g)
    P.log.append(f'U11: C206 und das Massevia an C206.2 um 0,4 mm nach rechts ({k} Bahnenden am Via mitgezogen); '
                 f'INA_VBUS ({n} Stücke) auf x 33,4, Anschlüsse von C206 nachgeführt')
    # 7. C11: MOTION_GATE_DRIVE-Schräge 0,22 mm früher, MOTION_BST-Schräge 0,07 mm früher (hält 0,22 mm dazu).
    _h_weg('MOTION_GATE_DRIVE', 'F', (172.5, 99.7, 173.8, 100.9))
    _h_ende('MOTION_GATE_DRIVE', 'F', (172.569, 99.75), (172.35, 99.75))
    _h_ende('MOTION_GATE_DRIVE', 'F', (173.702, 100.883), (173.483, 100.883))
    _h_neu('MOTION_GATE_DRIVE', 'F', [(172.35, 99.75), (173.483, 100.883)], 0.2, None)
    _h_weg('MOTION_BST', 'F', (172.8, 100.7, 174.1, 102.05))
    _h_ende('MOTION_BST', 'F', (172.823, 100.75), (172.75, 100.75))
    _h_ende('MOTION_BST', 'F', (174.073, 102.0), (174.0, 102.0))
    _h_neu('MOTION_BST', 'F', [(172.75, 100.75), (174.0, 102.0)], 0.2, None)
    P.log.append('C11: Schrägen von MOTION_GATE_DRIVE und MOTION_BST versetzt')


def naht():
    """Schritt 5a hat Bahnen am Fensterrand geteilt. Zwei Stücke gleicher Breite und Gruppe, die in einer Flucht
    liegen und sich nur an dieser Naht berühren, werden wieder zu einem Stück. (An einer solchen Naht der
    0,8-mm-Stichleitung von SYS_BUS_P neben U4 meldete die Engstellenprüfung je nach Elementreihenfolge einen
    Fehler.)"""
    n = 0
    fertig = False
    while not fertig:
        fertig = True
        segs = [t for t in P.b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu)]
        enden = {}
        for t in segs:
            for q in (_pt(t.GetStart()), _pt(t.GetEnd())):
                enden.setdefault((t.GetNetname(), t.GetLayer(), q), []).append(t)
        vias = {(v.GetNetname(), _pt(v.GetPosition())) for v in P.b.GetTracks() if v.GetClass() == 'PCB_VIA'}
        for (net, lay, q), ts in enden.items():
            if len(ts) != 2 or (net, q) in vias:
                continue
            a, b = ts
            if _id(a) == _id(b) or a.GetWidth() != b.GetWidth():
                continue
            ga, gb = _gruppe(a), _gruppe(b)
            if (ga.GetName() if ga is not None else None) != (gb.GetName() if gb is not None else None):
                continue
            pa = _pt(a.GetEnd()) if _pt(a.GetStart()) == q else _pt(a.GetStart())
            pb = _pt(b.GetEnd()) if _pt(b.GetStart()) == q else _pt(b.GetStart())
            kreuz = (pa[0] - q[0]) * (pb[1] - q[1]) - (pa[1] - q[1]) * (pb[0] - q[0])
            skalar = (pa[0] - q[0]) * (pb[0] - q[0]) + (pa[1] - q[1]) * (pb[1] - q[1])
            if abs(kreuz) > 1e3 * max(math.hypot(pa[0] - q[0], pa[1] - q[1]), math.hypot(pb[0] - q[0], pb[1] - q[1])) or skalar >= 0:
                continue                         # nicht in einer Flucht (Toleranz 1 µm) oder Umkehr
            if any(p.HitTest(pcbnew.VECTOR2I(*q)) for f in P.b.GetFootprints() for p in f.Pads() if p.IsOnLayer(lay)):
                continue                         # Naht liegt in einem Pad: bleibt
            # nur Nähte aus Schritt 5a: Koordinate auf 0,1 mm (Fensterrand) oder 0,001 mm gerundet reicht als Merkmal nicht;
            # zusammengelegt wird jede solche Naht, das ändert kein Kupfer
            (a.SetStart if _pt(a.GetStart()) == q else a.SetEnd)(pcbnew.VECTOR2I(*pb))
            P.rm(b)
            n += 1
            fertig = False
            break
    P.log.append(f'naht: {n} Nähte zwischen fluchtenden Bahnstücken gleicher Breite und Gruppe auf F und B zusammengelegt')


def regel():
    dru = os.path.join(KICAD, PCB.replace('.kicad_pcb', '.kicad_dru'))
    t = open(dru, encoding='utf-8').read()
    if hvr.KENNUNG in t:
        raise SystemExit('Regel steht schon in der .kicad_dru')
    open(dru, 'w', encoding='utf-8').write(t.rstrip('\n') + '\n' + hvr.regeltext())
    P.log.append(f'Regel "{hvr.KENNUNG}" mit {len(hvr.AUSNAHME_ICS)} benannten Ausnahmen in die .kicad_dru geschrieben')


ALLE = {'bahnen': bahnen, 'vias': vias, 'hand': hand, 'naht': naht, 'regel': regel}
if __name__ == '__main__':
    if not TEILE or any(t not in ALLE for t in TEILE):
        raise SystemExit(f'Teil angeben: {", ".join(ALLE)}')
    for t in TEILE:
        ALLE[t]()
    P.fill()
    print('\n'.join(P.log))
    print('OFFEN:', len(OFFEN))
    for o in OFFEN:
        print('  ', o)
    P.save()
