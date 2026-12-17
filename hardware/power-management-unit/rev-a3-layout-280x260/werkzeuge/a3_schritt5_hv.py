#!/usr/bin/env python3
"""A3 Schritt 5: Abstandsregel 42 V (A3-33).

Aufruf:  /usr/bin/python3 a3_schritt5_hv.py <kicad-ordner> <teil> [<teil> ...]

Teile (in dieser Reihenfolge, jeder genau einmal):
  bahnen  Bahnen, die ein Pad nach der 42-V-Regel zu dicht passieren, auf derselben Lage mit 0,45 mm Abstand neu
          verlegen (ein Versuch je Bahnzug; was nicht gelingt, bleibt unverändert und steht unter OFFEN)
  vias    Vias, die einem Pad zu nahe stehen, um höchstens 0,6 mm wegrücken; die Bahnenden wandern mit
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


def regel():
    dru = os.path.join(KICAD, PCB.replace('.kicad_pcb', '.kicad_dru'))
    t = open(dru, encoding='utf-8').read()
    if hvr.KENNUNG in t:
        raise SystemExit('Regel steht schon in der .kicad_dru')
    open(dru, 'w', encoding='utf-8').write(t.rstrip('\n') + '\n' + hvr.regeltext())
    P.log.append(f'Regel "{hvr.KENNUNG}" mit {len(hvr.AUSNAHME_ICS)} benannten Ausnahmen in die .kicad_dru geschrieben')


ALLE = {'bahnen': bahnen, 'vias': vias, 'regel': regel}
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
