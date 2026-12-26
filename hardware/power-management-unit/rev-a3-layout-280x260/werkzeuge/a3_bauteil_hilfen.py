#!/usr/bin/env python3
"""Gemeinsame Hilfsfunktionen für das Zeichnen von A3 (Schritt 2 und Schritt 3).

Beim Laden wird die Leiterplatte aus dem Ordner geöffnet, der als erstes Argument des aufrufenden Skripts steht
(sonst ../kicad). Enthalten sind: Platzsuche für neue Bauteile, Anschluss an Netze und Flächen, Via-Lagen für
Leistungsanschlüsse (Regeln siehe via_sites) und kleine Kupferflächen mit Vias.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew  # noqa: E402
import a3_schritt1_schaltplan as S  # noqa: E402
from a3_layout_lib import Platine, V, MM, mm, LAY  # noqa: E402

KICAD = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'kicad')
P = Platine(KICAD)
NEU = {c['ref']: c for c in S.NEU if not c.get('virtual')}
OFFEN = []
NEUE_REFS = []
FLAECHEN = {'LOGIC_GND', 'V3V3', 'BATT_N', 'CHOP_GND', 'SYS_BUS_P', 'MOTION_BUS_P', 'MOTION_COMMON'}
LEISTUNG = {'BATT_N', 'SYS_BUS_P', 'MOTION_BUS_P', 'MOTION_COMMON', 'BATT_FUSED_P', 'BATT_SENSED_P', 'MAIN_COMMON',
            'MOTION_SENSED_P'}
POURS = {('F', 'BATT_N'), ('B', 'BATT_N')}       # dürfen von kurzen Anschlüssen durchquert werden
GRUPPE = 'PWR_TAP_CONTROL'
# vorgesehene Lochlagen (A3-41): N1, N2, N3, N4 (Ausweichlage), N5 (Ausweichlage), N6 (Ausweichlage).
# N6 lag bei (26,8 | 205,8) mitten im 8 mm breiten 5-V-Kanal auf In1 und hätte ihn durchtrennt; (21 | 178) ist die
# nächste Lage, an der kein Bauteil, keine Bahn und keine Fläche irgendeiner Lage eingeengt wird.
LOECHER = {'H5': (22.0, 81.0), 'H6': (140.0, 12.0), 'H7': (252.0, 66.0), 'H8': (140.0, 100.8), 'H9': (217.8, 186.0),
           'H10': (21.0, 178.0)}


def rot(dx, dy, th):
    c, s = math.cos(math.radians(th)), math.sin(math.radians(th))
    return dx * c + dy * s, -dx * s + dy * c


def lib_pads(c):
    lib, name = c['footprint'].split(':')
    f = pcbnew.FootprintLoad(os.path.join(KICAD, 'libraries', lib + '.pretty'), name)
    w, h, cx, cy = P.fp_size(lib, name)
    pads = {}
    for q in f.Pads():
        pads.setdefault(q.GetNumber(), (mm(q.GetPosition().x) - cx, mm(q.GetPosition().y) - cy))
    return w, h, cx, cy, pads


def uuids():
    return {t.m_Uuid.AsString() for t in P.b.GetTracks()}


def new_items(before):
    return [t for t in P.b.GetTracks() if t.m_Uuid.AsString() not in before]


def setze(ref, x, y, th):
    """Bauteil so setzen, dass die Mitte seines Umrisses bei (x, y) liegt."""
    c = NEU[ref]
    lib, name = c['footprint'].split(':')
    w, h, cx, cy, _ = lib_pads(c)
    ox, oy = rot(cx, cy, th)
    f = P.add_fp(lib, name, ref, c['value'], round(x - ox, 3), round(y - oy, 3), rot=th, nets=c['pins'],
                 fields={'Datasheet': c.get('source_url', ''), 'MPN': c.get('mpn', ''),
                         'rev_a_engineering_prototype': 'true', 'rev_b_production': 'false'},
                 sheet_uuid=S.sheet_uuid(), sym_uuid=S.sym_uuid(ref), dnp=bool(c.get('dnp')))
    NEUE_REFS.append(ref)
    return f


def lib_padsize(c):
    lib, name = c['footprint'].split(':')
    f = pcbnew.FootprintLoad(os.path.join(KICAD, 'libraries', lib + '.pretty'), name)
    return {q.GetNumber(): (mm(q.GetSize().x), mm(q.GetSize().y)) for q in f.Pads()}


def platz(ref, anchor, rmax=6.0, need=None, thetas=None, ziel=None, vias=None):
    """Freien Platz nahe anchor suchen und Bauteil setzen.

    need: {pad: netzname | None} – das Pad muss auf F.Cu in der gefüllten Fläche dieses Netzes liegen
          (None: in keiner Fläche). ziel: {pad: (x, y)} – Ausrichtung so wählen, dass diese Wege kurz werden.
    """
    c = NEU[ref]
    w, h, cx, cy, pads = lib_pads(c)
    ziel = dict(ziel or {})
    for num, net in c['pins'].items():
        if net and net not in FLAECHEN and num not in ziel:
            n = P.nearest_pad(net, anchor[0], anchor[1], exclude=(ref,))
            if n:
                ziel[num] = n[3]

    R = rmax + 6
    fwin = (anchor[0] - R, anchor[1] - R, anchor[0] + R, anchor[1] + R)
    fmap = P.fill_raster(fwin, 0.1, 'F') if need else None

    def ok(x, y, th):
        for num, want in (need or {}).items():
            dx, dy = rot(*pads[num], th)
            px, py = x + dx, y + dy
            for ex, ey in ((0, 0), (0.45, 0), (-0.45, 0), (0, 0.45), (0, -0.45)):
                i, j = int(round((px + ex - fwin[0]) / 0.1)), int(round((py + ey - fwin[1]) / 0.1))
                wants = want if isinstance(want, tuple) else (want,)
                if not any((not fmap[''][j, i]) if wn is None else (wn in fmap and fmap[wn][j, i]) for wn in wants):
                    return False
        return True

    def kosten(x, y, th):
        s = 0.0
        for num, (tx, ty) in ziel.items():
            dx, dy = rot(*pads[num], th)
            s += math.hypot(x + dx - tx, y + dy - ty)
        return s

    psize = lib_padsize(c) if vias else None
    schlecht = []
    for zones_block in ((False,) if need else (True, False)):
        cands = P.find_free(anchor[0], anchor[1], w + 0.3, h + 0.3, rmax=rmax, zones_block=zones_block,
                            count=6000 if need else 60)
        for x, y, rotated, dist in cands or []:
            ths = [t for t in ((90, 270) if rotated else (0, 180)) if thetas is None or t in thetas]
            ths = [t for t in ths if ok(x, y, t)]
            if not ths:
                continue
            th = min(ths, key=lambda t: kosten(x, y, t))
            if vias:
                if any(math.hypot(x - b[0], y - b[1]) < 1.5 for b in schlecht):
                    continue
                good = True
                boxes = {}
                for num in pads:
                    if num not in psize:
                        continue
                    dx, dy = rot(*pads[num], th)
                    sx, sy = psize[num] if th in (0, 180) else psize[num][::-1]
                    boxes[num] = (x + dx - sx / 2, y + dy - sy / 2, x + dx + sx / 2, y + dy + sy / 2)
                gesetzt = []        # (Netz, Via-Lagen) der schon geprüften Pads dieses Bauteils
                for num, n in vias.items():
                    netz = c['pins'][num]
                    sites = via_sites(netz, boxes[num], n, meiden=[b for k, b in boxes.items() if k != num],
                                      fern=[q for nn, ss in gesetzt if nn != netz for q in ss])
                    if len(sites) < n:
                        good = False
                        break
                    gesetzt.append((netz, sites))
                if not good:
                    schlecht.append((x, y))
                    if len(schlecht) > 150:
                        break
                    continue
            return setze(ref, x, y, th)
    raise RuntimeError(f'{ref}: kein Platz bei {anchor} (Radius {rmax})')


def verbinde(net, a, b, w=0.2, **kw):
    """a, b: (x, y, lage). Einmal normal, bei Misserfolg einmal mit größerem Fenster und Innenlagen."""
    before = uuids()
    dist = math.hypot(a[0] - b[0], a[1] - b[1])
    base = dict(w=w, allow_zone=POURS, margin=8.0 if dist < 60 else 14.0)
    base.update(kw)
    if (round(a[0], 3), round(a[1], 3)) in FEIN or (round(b[0], 3), round(b[1], 3)) in FEIN:
        base.update(res=0.05, clr=0.205, max_nodes=8_000_000)
    elif dist > 130:
        base.update(res=0.2, clr=0.24, max_nodes=4_000_000)
    elif dist > 60:
        base.update(max_nodes=6_000_000)
    r = P.route(net, a, b, **base)
    if r is None:
        base.update(layers=('F', 'B', 'In1', 'In2'), margin=base['margin'] + 10, max_nodes=8_000_000, via_any=True)
        r = P.route(net, a, b, **base)
    if r is None:
        OFFEN.append(f'{net}: ({a[0]:.2f}, {a[1]:.2f}) -> ({b[0]:.2f}, {b[1]:.2f})')
        return False
    if net in LEISTUNG:
        P.group_add(GRUPPE, new_items(before))
    return True


AUSFAHRT = {}
FEIN = set()      # Feinraster-Pads ohne freie Ausfahrt: Verbindung wird auf einem 0,05-mm-Raster gesucht


def pad_xy(ref, num):
    """Anschlusspunkt eines Pads. Bei Feinraster-ICs zuerst ein gerades Stück aus der Padreihe heraus."""
    x, y = P.pp(ref, num)
    pad = P.pad(ref, num)
    sx, sy = mm(pad.GetSize().x), mm(pad.GetSize().y)
    if not ref.startswith('U') or min(sx, sy) >= 0.5 or pad.GetDrillSize().x > 0:
        return (x, y, 'F')
    if (ref, num) in AUSFAHRT:
        return AUSFAHRT[(ref, num)]
    bb = pad.GetBoundingBox()
    f = P.fp(ref)
    cx, cy = mm(f.GetPosition().x), mm(f.GetPosition().y)
    if mm(bb.GetWidth()) >= mm(bb.GetHeight()):       # Pad liegt quer: Ausfahrt in x
        d = (1 if x > cx else -1, 0)
        half = mm(bb.GetWidth()) / 2
    else:
        d = (0, 1 if y > cy else -1)
        half = mm(bb.GetHeight()) / 2
    # gerades Stück nach außen, wenn vor dem Padende 0,5 mm frei sind; sonst beginnt die Bahn in der Padmitte
    e = (round(x + d[0] * (half + 0.5), 3), round(y + d[1] * (half + 0.5), 3))
    mx, my = x + d[0] * (half + 0.3), y + d[1] * (half + 0.3)
    if not P.free_rect(mx, my, 0.5 if d[0] else 0.2, 0.5 if d[1] else 0.2, layers=('F',), clr=0.2, own=pad.GetNetname()):
        # außen verbaut: gerades Stück nach innen bis zur Mittellinie unter dem Gehäuse, wenn dort exakt
        # geprüft 0,2 mm Abstand zu allen fremden Pads und Bahnen bleiben (nur bei zweireihigen Gehäusen)
        i = (round(cx, 3), round(y, 3)) if d[0] else (round(x, 3), round(cy, 3))
        if math.hypot(i[0] - x, i[1] - y) >= half + 0.6 and P.seg_clear(pad.GetNetname(), (x, y), i, 0.2, 'F', 0.2):
            tr = P.track(pad.GetNetname(), [(x, y), i], 0.2, 'F')
            if pad.GetNetname() in LEISTUNG:
                P.group_add(GRUPPE, tr)
            P.log.append(f'{ref}.{num}: Ausfahrt nach innen unter das Gehäuse bis ({i[0]:.2f}, {i[1]:.2f})')
            FEIN.add(i)
            AUSFAHRT[(ref, num)] = (i[0], i[1], 'F')
            return AUSFAHRT[(ref, num)]
        FEIN.add((round(x, 3), round(y, 3)))
        AUSFAHRT[(ref, num)] = (x, y, 'F')
        return AUSFAHRT[(ref, num)]
    tr = P.track(pad.GetNetname(), [(x, y), e], 0.2, 'F')
    if pad.GetNetname() in LEISTUNG:
        P.group_add(GRUPPE, tr)
    AUSFAHRT[(ref, num)] = (e[0], e[1], 'F')
    return AUSFAHRT[(ref, num)]


def kein_feinraster(ref, num):
    pad = P.pad(ref, num)
    return not ref.startswith('U') or min(mm(pad.GetSize().x), mm(pad.GetSize().y)) >= 0.5


def an_netz(ref, num, w=0.2, ziel=None, **kw):
    """Pad eines neuen Bauteils anschließen: Flächennetz -> Via in die Fläche, sonst Bahn zum nächsten Pad."""
    pad = P.pad(ref, num)
    net = pad.GetNetname()
    x, y = P.pp(ref, num)
    if net in FLAECHEN:
        if kein_feinraster(ref, num) and P.tap(ref, num, allow_zone=POURS, group=GRUPPE if net in LEISTUNG else None) is not None:
            return
        if net in LEISTUNG:
            OFFEN.append(f'{ref}.{num} {net}: kein Via in die Fläche')
            return
        # Rückfall für Logikmasse/3,3 V/Choppermasse: Bahn zum nächsten Pad des Netzes, das an der Fläche hängt
        n = P.nearest_pad(net, x, y, exclude=(ref,))
        ziel = (n[3][0], n[3][1], 'F')
    if ziel is None:
        n = P.nearest_pad(net, x, y, exclude=(ref,))
        if n is None:
            return
        ziel = (n[3][0], n[3][1], 'F')
    verbinde(net, pad_xy(ref, num), ziel, w=w, **kw)


def alle_pads(ref, skip=(), w=0.2):
    for num in NEU[ref]['pins']:
        if num in skip or NEU[ref]['pins'][num] is None:
            continue
        if num == 'MP':
            continue      # Haltelaschen werden einzeln über masse_laschen() angeschlossen
        an_netz(ref, num, w=w)


PRIO = [59]
PATCH = {}
F_DURCH = {'LOGIC_GND': ('BATT_N',)}     # Massedioden D411–D414 sitzen in der BATT_N-Fläche am Sternpunkt


def prio():
    """Jede neue kleine Fläche bekommt eine eigene Priorität (KiCad verlangt das bei Überlappung)."""
    PRIO[0] += 1
    return PRIO[0]


def via_sites(net, box, n_vias, via=(0.8, 0.4), ref=None, meiden=(), fern=(), dmax=2.2):
    """Freie Via-Lagen dicht an einem Pad (box = Padumriss), die in einer gefüllten Fläche des Netzes landen.

    meiden: Umrisse der übrigen Pads desselben (noch nicht gesetzten) Bauteils; fern: Via-Lagen eines anderen Netzes,
    die für dasselbe Bauteil schon vorgesehen sind (Mittenabstand mindestens 2,2 mm, siehe Unterseitenregel).
    """
    import numpy as np
    px0, py0, px1, py1 = box
    x, y = (px0 + px1) / 2, (py0 + py1) / 2
    res = 0.1
    hw = max(5.0, dmax + 3.0)
    win = (math.floor((x - hw) / res) * res, math.floor((y - hw) / res) * res, x + hw, y + hw)
    vb = None
    for l in LAY:
        r = P._raster(win, res, net, l, via[0] / 2 + 0.3, lambda z, layer: False, grow_hole=via[1] / 2 + 0.3)
        vb = r if vb is None else (vb | r)
    # Unterseite: Im Umkreis von 1,75 mm kein fremdes Kupfer und kein anderes eigenes Via, sonst bleibt zwischen den
    # Freistellungen ein Kupfersteg unter 1 mm stehen (Regel „outer power connections“). Ausnahme: Das Via liegt
    # mitten in einer Fläche des eigenen Netzes.
    rb = P._raster(win, res, net, 'B', 1.75, lambda z, layer: False)
    own = [(mm(t.GetPosition().x), mm(t.GetPosition().y)) for t in P.b.GetTracks()
           if t.GetClass() == 'PCB_VIA' and t.GetNetname() == net and abs(mm(t.GetPosition().x) - x) < 9
           and abs(mm(t.GetPosition().y) - y) < 9]
    # Flächenbilder einmal je Aufruf statt einer Flächenabfrage je Punkt
    fl = {l: P.fill_raster(win, res, l) for l in ('F', 'In1', 'In2', 'B')}
    H, W = vb.shape
    leer = np.zeros((H, W), dtype=bool)

    def bild(layer, netz):
        return fl[layer].get(netz, leer)

    def am(a, cx, cy, offs):
        for ox, oy in offs:
            i, j = int(round((cx + ox - win[0]) / res)), int(round((cy + oy - win[1]) / res))
            if not (0 <= i < W and 0 <= j < H) or not a[j, i]:
                return False
        return True

    kreuz = lambda r: ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r))                        # noqa: E731
    stern = ((0, 0), (1.2, 0), (-1.2, 0), (0, 1.2), (0, -1.2), (0.85, 0.85), (-0.85, 0.85), (0.85, -0.85), (-0.85, -0.85))
    fremd_f = fl['F'][''] & ~bild('F', net)
    for durch in F_DURCH.get(net, ()):         # Flächen, in die die kleine Fläche dieses Netzes gesetzt werden darf
        fremd_f = fremd_f & ~bild('F', durch)
    ring = tuple((1.9 * math.cos(a * math.pi / 4), 1.9 * math.sin(a * math.pi / 4)) for a in range(8))
    ys, xs = np.nonzero(~vb)
    gx, gy = win[0] + xs * res, win[1] + ys * res
    dx = np.maximum(np.maximum(px0 - gx, gx - px1), 0)
    dy = np.maximum(np.maximum(py0 - gy, gy - py1), 0)
    d = np.hypot(dx, dy)
    sites = []
    for k in np.argsort(d):
        if d[k] < via[0] / 2 + 0.15:
            continue
        if d[k] > dmax:
            break
        cx, cy = round(float(gx[k]), 2), round(float(gy[k]), 2)
        # zwei Vias entweder so dicht, dass ihre Freistellungen auf der Unterseite verschmelzen (Mittenabstand
        # 1,3–1,4 mm), oder so weit auseinander, dass mindestens 1 mm Kupfer dazwischen stehen bleibt
        if any(math.hypot(cx - s[0], cy - s[1]) < 1.3 or 1.4 < math.hypot(cx - s[0], cy - s[1]) < 2.6 for s in sites):
            continue
        if any(math.hypot(max(b[0] - cx, cx - b[2], 0), max(b[1] - cy, cy - b[3], 0)) < via[0] / 2 + 0.25 for b in meiden):
            continue
        if any(math.hypot(cx - q[0], cy - q[1]) < 2.2 for q in fern):
            continue
        if not any(am(bild(l, net), cx, cy, kreuz(0.6)) for l in ('In1', 'In2', 'B')):
            continue
        # schmale Zuleitungsflächen fremder Netze auf den Innenlagen (z. B. „A2/PC_FEED“, 6 mm breit) nicht durchbohren
        if any(n and n != net and n not in FLAECHEN and any(am(a, cx, cy, ((ox, oy),)) for ox, oy in kreuz(0.7))
               for l in ('In1', 'In2') for n, a in fl[l].items()):
            continue
        if not am(bild('B', net), cx, cy, kreuz(1.0)):
            if rb[int(ys[k]), int(xs[k])] or any(math.hypot(cx - o[0], cy - o[1]) < 2.6 for o in own):
                continue
        if any(fremd_f[min(H - 1, max(0, int(round((cy + oy - win[1]) / res)))), min(W - 1, max(0, int(round((cx + ox - win[0]) / res))))]
               for ox, oy in stern):
            continue          # die kleine Fläche um das Via soll keine fremde Fläche auf F anschneiden
        # durchstößt das Via auf der Unterseite eine fremde Fläche, dann nur mitten in ihr (ringsum 1,9 mm dieselbe
        # Fläche), damit neben der Freistellung kein schmaler Steg stehen bleibt
        mitte = [n for n, a in fl['B'].items() if n and n != net and am(a, cx, cy, ((0, 0),))]
        if mitte and not am(fl['B'][mitte[0]], cx, cy, ring):
            continue
        if any(h != ref for h in P.courtyard_hits(cx, cy, via[0], via[0])):
            continue
        if not P.via_clear(net, cx, cy, via[0], 0.2, via[1]):
            continue
        if not any(P.fill_main(net, cx, cy, l, 0.6) for l in ('In1', 'In2', 'B')):
            continue          # nur große zusammenhängende Flächen, keine abgeschnittenen Inseln
        sites.append((cx, cy))
        if len(sites) == n_vias:
            break
    return sites


def flaechenanschluss(ref, num, n_vias=2, via=(0.8, 0.4), dmax=2.2):
    """Leistungsanschluss: kleine Kupferfläche um das Pad mit Vias in die Fläche des Netzes (keine dünne Bahn)."""
    pad = P.pad(ref, num)
    net = pad.GetNetname()
    bb = pad.GetBoundingBox()
    px0, py0, px1, py1 = mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())
    sites = via_sites(net, (px0, py0, px1, py1), n_vias, via, ref, dmax=dmax)
    if len(sites) < n_vias:
        OFFEN.append(f'{ref}.{num} {net}: nur {len(sites)} von {n_vias} Vias für den Flächenanschluss')
        if not sites:
            return
    for cx, cy in sites:
        P.via(net, cx, cy, via[0], via[1])
    r = via[0] / 2 + 0.2
    x0 = min([px0] + [s[0] - r for s in sites]) - 0.1
    y0 = min([py0] + [s[1] - r for s in sites]) - 0.1
    x1 = max([px1] + [s[0] + r for s in sites]) + 0.1
    y1 = max([py1] + [s[1] + r for s in sites]) + 0.1
    # berührt die Fläche eine schon angelegte kleine Fläche desselben Netzes, muss die gemeinsame Kante mindestens
    # 1,5 mm lang sein (sonst entsteht dort ein Steg unter 1 mm)
    for (a0, b0, a1, b1) in PATCH.get(net, []):
        ox, oy = min(x1, a1) - max(x0, a0), min(y1, b1) - max(y0, b0)
        if ox > -0.6 and oy > -0.6:
            if ox < 1.5:
                if x0 > a0:
                    x0 = a1 - 1.5
                else:
                    x1 = a0 + 1.5
            if oy < 1.5:
                if y0 > b0:
                    y0 = b1 - 1.5
                else:
                    y1 = b0 + 1.5
    PATCH.setdefault(net, []).append((x0, y0, x1, y1))
    P.add_zone(net, 'F', (x0, y0, x1, y1), f'A3/{ref}_{num}_{net}', prio=prio())


def bruecke(net, a, b, name):
    """Zwei benachbarte Pads desselben Netzes über eine kleine Kupferfläche verbinden (mindestens 1,2 mm breit)."""
    ba, bb = P.pad(*a).GetBoundingBox(), P.pad(*b).GetBoundingBox()
    x0, x1 = min(mm(ba.GetX()), mm(bb.GetX())), max(mm(ba.GetRight()), mm(bb.GetRight()))
    y0, y1 = max(mm(ba.GetY()), mm(bb.GetY())), min(mm(ba.GetBottom()), mm(bb.GetBottom()))
    if y1 - y0 < 1.2:
        ym = (y0 + y1) / 2
        y0, y1 = ym - 0.6, ym + 0.6
    if x1 - x0 > 7 or y1 - y0 > 4:
        OFFEN.append(f'{net}: Brücke {a} – {b} zu groß')
        return
    P.add_zone(net, 'F', (x0, y0, x1, y1), name, prio=prio())


# Laufzeitanzeige: Aufrufe über 3 s sofort auf stderr melden (die Meldungsliste erscheint erst am Ende)
import time  # noqa: E402
T0 = time.time()


def _mit_zeit(fn):
    def wrap(*a, **k):
        t = time.time()
        try:
            return fn(*a, **k)
        finally:
            if time.time() - t > 3:
                print(f'[{time.time() - T0:5.0f} s] {fn.__name__} {a[0] if a else ""} {a[1] if len(a) > 1 and isinstance(a[1], str) else ""}: '
                      f'{time.time() - t:.0f} s', file=sys.stderr, flush=True)
    return wrap


platz, verbinde, an_netz, flaechenanschluss = (_mit_zeit(f) for f in (platz, verbinde, an_netz, flaechenanschluss))
