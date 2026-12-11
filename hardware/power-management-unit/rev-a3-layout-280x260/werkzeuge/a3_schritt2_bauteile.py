#!/usr/bin/env python3
"""A3 Schritt 2: Leiterplatte an den Schaltplan aus Schritt 1 anpassen.

Aufruf:  /usr/bin/python3 a3_schritt2_bauteile.py [kicad-ordner]

- Werte/Bestellnummern vorhandener Bauteile nachziehen, Footprint von C10 tauschen
- sechs neue M3-Löcher (H5–H10) setzen, damit neue Bahnen sie von Anfang an meiden
- umgehängte Pins: Netz auftrennen und Serienbauteil einsetzen oder alte Anbindung entfernen
- neue Bauteile setzen und anschließen

Jede Verbindung wird einmal versucht (bei Misserfolg einmal mit größerem Suchfenster und Innenlagen).
Was nicht gelingt, steht am Ende unter OFFEN und bleibt als offene Verbindung in der KiCad-Prüfung sichtbar.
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


def via_sites(net, box, n_vias, via=(0.8, 0.4), ref=None, meiden=(), fern=()):
    """Freie Via-Lagen dicht an einem Pad (box = Padumriss), die in einer gefüllten Fläche des Netzes landen.

    meiden: Umrisse der übrigen Pads desselben (noch nicht gesetzten) Bauteils; fern: Via-Lagen eines anderen Netzes,
    die für dasselbe Bauteil schon vorgesehen sind (Mittenabstand mindestens 2,2 mm, siehe Unterseitenregel).
    """
    import numpy as np
    px0, py0, px1, py1 = box
    x, y = (px0 + px1) / 2, (py0 + py1) / 2
    res = 0.1
    win = (math.floor((x - 5) / res) * res, math.floor((y - 5) / res) * res, x + 5, y + 5)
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
        if d[k] > 2.2:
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


def flaechenanschluss(ref, num, n_vias=2, via=(0.8, 0.4)):
    """Leistungsanschluss: kleine Kupferfläche um das Pad mit Vias in die Fläche des Netzes (keine dünne Bahn)."""
    pad = P.pad(ref, num)
    net = pad.GetNetname()
    bb = pad.GetBoundingBox()
    px0, py0, px1, py1 = mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())
    sites = via_sites(net, (px0, py0, px1, py1), n_vias, via, ref)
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

# =====================================================================================================
# 1. Werte und Bestellnummern vorhandener Bauteile
for ref, value, mpn, url in S.WERTE:
    f = P.fp(ref)
    f.SetValue(value)
    f.SetField('MPN', mpn)
    if url:
        f.SetField('Datasheet', url)
for ref, mpn in S.NUR_MPN:
    P.fp(ref).SetField('MPN', mpn)

# 2. C10: Footprint mit zwei Rastern
old = P.fp('C10')
pos, ang, path = old.GetPosition(), old.GetOrientationDegrees(), old.GetPath().AsString()
felder = {f.GetName(): f.GetText() for f in old.GetFields() if f.GetName() not in ('Reference', 'Value')}
refpos = old.Reference().GetPosition()
P.rm(old)
f = P.add_fp('PMU_RevA', 'C_Rect_L31.5mm_W13mm_P27.5mm_P15mm', 'C10', 'x', mm(pos.x), mm(pos.y), rot=ang,
             nets={'1': 'MOTION_TMR', '2': 'BATT_N'}, fields=felder, ref_size=1.0)
f.SetValue(dict((w[0], w[1]) for w in S.WERTE)['C10'])
f.SetPath(pcbnew.KIID_PATH(path))
f.Reference().SetPosition(refpos)
c10 = sorted([(mm(q.GetPosition().x), mm(q.GetPosition().y)) for q in f.Pads() if q.GetNumber() == '1'])
verbinde('MOTION_TMR', (c10[0][0], c10[0][1], 'F'), (c10[1][0], c10[1][1], 'F'), w=0.5, layers=('F',))

# 3. neue M3-Löcher mit 1,5 mm kupferfreiem Ring. H1–H4 bleiben unverändert (dort liegt eine vorhandene Bahn auf
#    In2 0,93 mm neben dem Loch H3; das ist zulässig und wird nicht angefasst).
h1 = P.fp('H1')
for ref, (x, y) in LOECHER.items():
    g = pcbnew.Cast_to_FOOTPRINT(h1.Duplicate(False))
    P.b.Add(g)
    g.SetPosition(V(x, y))
    g.SetReference(ref)
    for q in g.Pads():
        q.SetLocalClearance(MM(1.5))


# =====================================================================================================
# 4. Serienbauteile in vorhandene Netze einsetzen
def serie(ref, net, new_pads, new_net, pad_new, pad_old, prefer='new', smin=1.5, window=None):
    """Serienbauteil zwischen new_pads und dem Rest des Netzes einsetzen.

    1. Wahl: direkt in ein gerades Bahnstück auf F.Cu (keine neue Bahn nötig).
    2. Wahl: Bahn auftrennen, Bauteil daneben setzen, beide Enden anschließen (höchstens vier Stellen probieren).
    """
    c = NEU[ref]
    w, h, _, _, pads = lib_pads(c)
    d_new, d_old = abs(pads[pad_new][0]), abs(pads[pad_old][0])

    def ok(x, y, horiz):
        W, H = (w + 0.3, h + 0.3) if horiz else (h + 0.3, w + 0.3)
        if P.courtyard_hits(x, y, W, H):
            return False
        if not P.free_rect(x, y, W, H, layers=('F',), clr=0.25, own=net):
            return False
        for t in P.b.GetTracks():                      # kein eigenes Via unter dem Bauteil
            if t.GetClass() == 'PCB_VIA' and t.GetNetname() == net:
                if abs(mm(t.GetPosition().x) - x) < W / 2 + 0.3 and abs(mm(t.GetPosition().y) - y) < H / 2 + 0.3:
                    return False
        return True

    r = P.split_inline(net, new_pads, new_net, ok, d_new, d_old, prefer=prefer, smin=smin, window=window)
    if r:
        x, y, horiz, (nx, ny), _ = r
        ths = (0, 180) if horiz else (90, 270)
        th = min(ths, key=lambda t: math.hypot(rot(*pads[pad_new], t)[0] - nx * d_new, rot(*pads[pad_new], t)[1] - ny * d_new))
        setze(ref, x, y, th)
        return

    def frei(x, y, weit=False):
        return P.find_free(x, y, w + 0.3, h + 0.3, rmax=8.0 if weit else 3.0, zones_block=True) or \
            (P.find_free(x, y, w + 0.3, h + 0.3, rmax=10.0, zones_block=False) if weit else None)

    start = smin
    for versuch in range(4):
        before = uuids()
        e_new, e_old, spot, undo = P.split(net, new_pads, new_net, prefer=prefer, smin=start, window=window, place=frei)
        x, y, rotated, _ = spot

        def kosten(th):
            a = rot(*pads[pad_new], th)
            b = rot(*pads[pad_old], th)
            return math.hypot(x + a[0] - e_new[0], y + a[1] - e_new[1]) + math.hypot(x + b[0] - e_old[0], y + b[1] - e_old[1])

        th = min((90, 270) if rotated else (0, 180), key=kosten)
        f = setze(ref, x, y, th)
        n0 = len(OFFEN)
        ok1 = verbinde(new_net, e_new, pad_xy(ref, pad_new))
        ok2 = ok1 and verbinde(net, e_old, pad_xy(ref, pad_old))
        if ok1 and ok2:
            return
        # zurücknehmen und weiter hinten an der Strecke probieren
        del OFFEN[n0:]
        made = {m.m_Uuid.AsString() for m in undo['made']}
        for t in new_items(before):
            if t.m_Uuid.AsString() not in made:
                P.rm(t)
        P.rm(f)
        NEUE_REFS.remove(ref)
        P.uncut(undo)
        start += 7.0
    raise RuntimeError(f'{ref}: Serienbauteil ließ sich nicht einsetzen')


serie('R410', 'MAIN_FAULT_GPIO_N', ['U10.28'], 'MAIN_FAULT_ESP_N', '2', '1')
serie('R411', 'MOTION_FLT_N', ['U10.29'], 'MOTION_FLT_ESP_N', '2', '1')
serie('R412', 'MOTION_TEMP_FLT_N', ['U10.30'], 'MOTION_TEMP_FLT_ESP_N', '2', '1')
serie('R413', 'CHOP_FAULT_N', ['U10.31'], 'CHOP_FAULT_ESP_N', '2', '1')
serie('R416', 'MOTION_LATCH_UV_SENSE', ['U5.3'], 'MOTION_LATCH_UV_IN', '2', '1', smin=1.0)
# R414: Stecker (J15.1) und Teilerwiderstand (R324.2) hängen an den beiden Enden einer durchgehenden Bahn, der
# Filterkondensator C310 und der ESP-Eingang zweigen in der Mitte ab. Dort gibt es keine einzelne Trennstelle:
# beide Abzweige werden an der Stammbahn gelöst, die Stammbahn heißt CHOP_TEMP_CONNECTOR, R414 verbindet sie
# mit den beiden gelösten Abzweigen (CHOP_TEMP_ADC).
ab = [P.detach('CHOP_TEMP_ADC', [pd]) for pd in ('U10.4', 'C310.1')]
P.rename_rest('CHOP_TEMP_ADC', ['J15.1', 'R324.2'], 'CHOP_TEMP_CONNECTOR')
for t in list(P.b.GetTracks()):        # das Via am gelösten Abzweig zu C310 hätte nur noch eine Lage
    if t.GetClass() == 'PCB_VIA' and t.GetNetname() == 'CHOP_TEMP_ADC' and \
            math.hypot(mm(t.GetPosition().x) - ab[1][0], mm(t.GetPosition().y) - ab[1][1]) < 0.05:
        P.rm(t)
platz('R414', (267.3, 225.0), rmax=8)
verbinde('CHOP_TEMP_ADC', pad_xy('R414', '2'), ab[0])
verbinde('CHOP_TEMP_ADC', pad_xy('R414', '2'), ab[1])
verbinde('CHOP_TEMP_CONNECTOR', pad_xy('R414', '1'), (265.5, round(P.pp('R414', '1')[1], 1), 'B'))
serie('R417', 'AON_WAKE_EN', ['U1.6', 'U1.7', 'R29.1'], 'MAIN_EN', '2', '1')
serie('R421', 'CHOP_NTC', ['U32.9', 'U32.10'], 'CHOP_NTC_CMP', '2', '1')
# R418: U2.20 und C8.1 hängen mitten in einer durchgeschleiften SYS_BUS_P-Steuerleitung
# (Via 169,97|95,48 – drei Bahnstücke auf F – Via 172,52|93,49; von beiden Vias geht es auf In2 weiter).
# Eine einzelne Trennstelle gibt es deshalb nicht. Die Durchschleifung wird zwischen den beiden Vias auf In2
# verlegt; die Bahnstücke auf F, die U2.20 und C8.1 verbinden, bleiben liegen und heißen MOTION_VS.
def bahn(net, layer, a, b):
    for t in P.b.GetTracks():
        if t.GetClass() != 'PCB_VIA' and t.GetNetname() == net and t.GetLayer() == LAY[layer]:
            e = ((mm(t.GetStart().x), mm(t.GetStart().y)), (mm(t.GetEnd().x), mm(t.GetEnd().y)))
            if all(min(math.hypot(q[0] - r[0], q[1] - r[1]) for r in e) < 0.01 for q in (a, b)):
                return t
    raise KeyError(f'{net}: keine Bahn {a} – {b} auf {layer}')


VIA_W, VIA_O = (169.9703, 95.481), (172.5189, 93.491)
for a, b in ((VIA_W, (171.2, 95.481)), (VIA_O, (171.2, 94.8099)), (VIA_O, (173.05, 92.9599))):
    P.rm(bahn('SYS_BUS_P', 'F', a, b))
P.rename_rest('SYS_BUS_P', ['U2.20', 'C8.1'], 'MOTION_VS')
verbinde('SYS_BUS_P', (*VIA_W, 'In2'), (*VIA_O, 'In2'), layers=('In2',))
verbinde('MOTION_VS', (171.2, 94.8099, 'F'), (173.05, 92.9599, 'F'), layers=('F',))
platz('R418', P.pp('C8', '1'), rmax=8)
verbinde('MOTION_VS', pad_xy('R418', '2'), (*P.pp('C8', '1'), 'F'))
x, y = P.pp('R418', '1')
verbinde('SYS_BUS_P', pad_xy('R418', '1'), (*min((VIA_W, VIA_O), key=lambda v: math.hypot(v[0] - x, v[1] - y)), 'F'))


# 5. Pins, die das Netz wechseln, ohne Serienbauteil
def umhaengen(ref, num, old_net, new_net, window=18):
    x, y = P.pp(ref, num)
    P.strip(old_net, [f'{ref}.{num}'], window=(x - window, y - window, x + window, y + window))
    P.pad(ref, num).SetNet(P.net(new_net))


umhaengen('J22', '1', 'V3V3', 'MOTION_PERMIT_SUPPLY')
umhaengen('R263', '2', 'LOGIC_GND', 'V3V3')
umhaengen('U55', '1', 'SW_RESET_N', 'SW_POWER_CLK')
# U24: der Masseanschluss von Pin 4 lief bisher über das Pad von Pin 5; diese Bahn entfällt, Pin 4 bekommt ein Via
x, y = P.pp('U24', '5')
x4, y4 = P.pp('U24', '4')
n = P.del_tracks(lambda t: t.GetClass() != 'PCB_VIA' and t.GetNetname() == 'LOGIC_GND' and
                 {(round(mm(t.GetStart().x), 2), round(mm(t.GetStart().y), 2)), (round(mm(t.GetEnd().x), 2), round(mm(t.GetEnd().y), 2))}
                 == {(round(x, 2), round(y, 2)), (round(x4, 2), round(y4, 2))})
assert n == 1, n
P.strip('LOGIC_GND', ['U24.5', 'U24.6'], window=(x - 15, y - 15, x + 15, y + 15))
if P.tap('U24', '4', allow_zone=POURS) is None:
    OFFEN.append('U24.4 LOGIC_GND')
for n in ('5', '6'):
    P.pad('U24', n).SetNet(P.net('SW_RESET_ASSERTED'))
for j in ('J16', 'J17'):
    umhaengen(j, '3', 'LOGIC_GND', 'CAN_GND')
for ref, num, net, _ in S.ANSCHLIESSEN:
    P.pad(ref, num).SetNet(P.net(net))
# Kontrolle: alle umgehängten Pins tragen das neue Netz
for ref, num, net in S.UMHAENGEN:
    got = P.pad(ref, num).GetNetname()
    if got != net:
        raise SystemExit(f'{ref}.{num}: Netz {got}, erwartet {net}')

# R263: jetzt Pull-up nach V3V3
if P.tap('R263', '2', allow_zone=POURS) is None:
    OFFEN.append('R263.2 V3V3')
# U24: beide Eingänge des freien NAND an SW_RESET_ASSERTED, Ausgang an den Takteingang von U55
P.track('SW_RESET_ASSERTED', [P.pp('U24', '5'), P.pp('U24', '6')], 0.2, 'F')
n = P.nearest_pad('SW_RESET_ASSERTED', *P.pp('U24', '5'), exclude=('U24',))
verbinde('SW_RESET_ASSERTED', pad_xy('U24', '5'), (n[3][0], n[3][1], 'F'))
verbinde('SW_POWER_CLK', pad_xy('U24', '3'), pad_xy('U55', '1'))
# CAN-Masse: J16.3 und J17.3 verbinden, über R419 an die Logikmasse
verbinde('CAN_GND', pad_xy('J16', '3'), pad_xy('J17', '3'))
platz('R419', (43.0, 246.5), rmax=8)
alle_pads('R419')

# =====================================================================================================
# 6. Neue Bauteile
# A3-10 / M-03: Gate-Kondensator, Entladewiderstand, Klemmdiode
# Die Anode der Klemmdiode hängt über eine kleine Kupferfläche (kein dünner Abgriff) am SRC-Bezug bei C9
cx, cy = P.pp('C9', '2')
platz('D415', (cx + 3.6, cy), rmax=5, thetas=(180,), need={'1': None, '2': None})
bruecke('MOTION_COMMON', ('C9', '2'), ('D415', '2'), 'A3/D415_A_MOTION_COMMON')
# Kathode an die vorhandene Gate-Leitung auf In1 (eine Bahn auf F entlang der MOTION_COMMON-Fläche würde deren
# Anbindung an C29 auf unter 1 mm einengen)
verbinde('MOTION_GATE_DRIVE', pad_xy('D415', '1'), (179.482, 106.0, 'In1'), layers=('F', 'In1'), layer_cost={'F': 4.0})
platz('R400', (188.0, 104.2), rmax=14, need={'2': 'BATT_N', '1': None})
platz('C400', P.pp('R400', '1'), rmax=7)
an_netz('C400', '2', ziel=pad_xy('R400', '1'))
an_netz('C400', '1')
# A3-11 / M-01
platz('C401', (206.5, 98.5), rmax=7)
alle_pads('C401')
# Masserückleitung von C406 nicht als dünne Stichbahn in der Ausnahmegruppe, sondern als kleine Fläche mit Via 0,8/0,4
try:
    platz('C406', (158.0, 96.5), rmax=7, vias={'2': 1})
    an_netz('C406', '1')
    flaechenanschluss('C406', '2', n_vias=1)
except RuntimeError:
    print('C406: kein Platz mit Flächenanschluss, Rückfall auf Stichbahn mit Via 0,6/0,3 (Ausnahmegruppe, zu begründen)')
    platz('C406', (158.0, 96.5), rmax=7)
    alle_pads('C406')
# A3-12 / A3-13: Not-Halt-Stecker J22
platz('R401', (209.0, 226.5), rmax=7)
an_netz('R401', '2', ziel=(213.0, 228.0, 'F'))
an_netz('R401', '1')
platz('D400', (216.5, 226.5), rmax=7)
alle_pads('D400')
platz('D401', (216.5, 231.5), rmax=7)
alle_pads('D401')
platz('R402', (199.5, 227.5), rmax=7)
alle_pads('R402')
# A3-14: Hall-Stromsensor
platz('J24', (263.0, 226.0), rmax=22)
jx, jy = P.pp('J24', '2')
platz('U401', (jx, jy - 5.0), rmax=9)
platz('C403', P.pp('U401', '1'), rmax=6)
platz('D403', P.pp('J24', '1'), rmax=7)
platz('C402', P.pp('U401', '5'), rmax=6)
platz('D402', P.pp('J24', '2'), rmax=8)
platz('R403', P.pp('J24', '2'), rmax=9)
platz('R404', P.pp('J24', '2'), rmax=10)
platz('C404', (256.0, 223.3), rmax=8)
an_netz('U401', '1', ziel=pad_xy('J24', '1'))
an_netz('C403', '1')
an_netz('D403', '1')
an_netz('U401', '5')
verbinde('V3V3', pad_xy('U401', '4'), pad_xy('U401', '5'), layers=('F',))
an_netz('C402', '1', ziel=pad_xy('U401', '5'))
an_netz('D402', '1', ziel=pad_xy('J24', '2'))
an_netz('R403', '1')
an_netz('R404', '1')
an_netz('R404', '2', ziel=pad_xy('C404', '1'))
an_netz('C404', '1', ziel=pad_xy('U10', '12'))
for r, n in (('U401', '2'), ('C403', '2'), ('D403', '2'), ('C402', '2'), ('D402', '2'), ('R403', '2'), ('C404', '2'), ('J24', '3')):
    an_netz(r, n)
# beide Haltelaschen von J24 liegen an Logikmasse: je ein Via in die Massefläche, sonst Bahn zum Massepin
for q in P.fp('J24').Pads():
    if q.GetNumber() == 'MP':
        if P.tap('J24', 'MP', allow_zone=POURS, pad=q) is None:
            verbinde('LOGIC_GND', (mm(q.GetPosition().x), mm(q.GetPosition().y), 'F'), pad_xy('J24', '3'))
# U401 Pin 3 (OC_N) bleibt offen; das Netz heißt wie im Schaltplan
P.pad('U401', '3').SetNet(P.net('unconnected-(U401-OC_N-Pad3)'))
# A3-15: Chopper bereit
platz('R405', (163.0, 210.0), rmax=8)
platz('U400', (156.5, 210.5), rmax=9, thetas=(180,))
an_netz('R405', '1')
an_netz('U400', '1', ziel=pad_xy('R405', '2'))
an_netz('U400', '2')
an_netz('U400', '3')
platz('R406', P.pp('U400', '4'), rmax=9)
platz('R407', P.pp('R406', '2'), rmax=6)
an_netz('R407', '2', ziel=pad_xy('U10', '25'))
an_netz('R407', '1', ziel=pad_xy('R406', '2'))
an_netz('R406', '1')
an_netz('U400', '4', ziel=pad_xy('R406', '2'))
# A3-16: Fehler der PC-eFuse
platz('R409', (257.0, 228.4), rmax=9)
platz('R408', P.pp('R409', '1'), rmax=6)
an_netz('R409', '2', ziel=pad_xy('U10', '8'))
an_netz('R408', '2', ziel=pad_xy('R409', '1'))
an_netz('R408', '1')
an_netz('R409', '1', ziel=pad_xy('TP37', '1'))
# A3-20: ESD-Dioden
platz('D407', (26.5, 227.0), rmax=7)
alle_pads('D407')
platz('D408', (265.0, 189.5), rmax=8)
an_netz('D408', '1', ziel=(269.0, 186.0, 'F'))
an_netz('D408', '2')
platz('D409', (118.0, 246.0), rmax=7)
alle_pads('D409')
platz('D410', (265.0, 209.0), rmax=8)
an_netz('D410', '1', ziel=(269.0, 212.0, 'F'))
an_netz('D410', '2')
# CH-09: Schutz des NTC-Eingangs
x, y = P.pp('U32', '9')
platz('D416', (x + 3.5, y), rmax=8)
alle_pads('D416')
# E-06, EW-05
platz('C405', (256.0, 234.5), rmax=13)
an_netz('C405', '1', ziel=pad_xy('U10', '2'), w=0.4)
an_netz('C405', '2')
platz('C407', (130.0, 197.5), rmax=7)
alle_pads('C407')

# Leistungsbauteile: Pads liegen in den Flächen oder bekommen eine eigene kleine Fläche mit Vias 0,8/0,4
platz('D404', (109.0, 92.5), rmax=14, need={'1': 'SYS_BUS_P', '2': None}, vias={'2': 3})
flaechenanschluss('D404', '2', n_vias=3)
for ref, ax in (('C408', 120.5), ('C409', 104.5), ('C410', 96.5)):
    platz(ref, (ax, 92.3), rmax=10, need={'1': 'SYS_BUS_P', '2': None}, vias={'2': 2})
    flaechenanschluss(ref, '2', n_vias=2)
# Klemmdioden an den eFuse-Ausgängen: beide Anschlüsse als kleine Fläche mit zwei Vias 0,8/0,4 – Kathode in die
# Zuleitungsfläche des Ausgangs (PC: In1 „A2/PC_FEED“, Logik: B „A2/LOGIC_BUCK_FEED“), Anode in die BATT_N-Lage.
# Keine dünne Bahn zu einem Widerstandspad (so entstand im ersten Lauf eine 14 mm lange 0,6-mm-Bahn).
for ref, anchor in (('D405', (46.0, 167.0)), ('D406', (97.0, 182.5))):
    platz(ref, anchor, rmax=10, need={'1': None, '2': None}, vias={'1': 2, '2': 2})
    flaechenanschluss(ref, '1', n_vias=2)
    flaechenanschluss(ref, '2', n_vias=2)
# Massedioden nahe am Sternpunkt NT9: ein Pad in der BATT_N-Fläche, das andere bekommt eine eigene Fläche mit Vias
# in die Logikmasse (In1)
frei_oder_n = (None, 'BATT_N')
for ref, ax, need in (('D411', 106.0, {'1': 'BATT_N', '2': frei_oder_n}), ('D412', 103.0, {'2': 'BATT_N', '1': frei_oder_n}),
                      ('D413', 100.0, {'1': 'BATT_N', '2': frei_oder_n}), ('D414', 97.0, {'2': 'BATT_N', '1': frei_oder_n})):
    platz(ref, (ax, 152.0), rmax=30, need=need, vias={('2' if need['1'] == 'BATT_N' else '1'): 2})
    flaechenanschluss(ref, '2' if need['1'] == 'BATT_N' else '1', n_vias=2)
platz('R415', (209.0, 93.0), rmax=16, need={'1': 'MOTION_BUS_P', '2': None}, vias={'2': 2})
flaechenanschluss('R415', '2', n_vias=2)

fehlt = [r for r in NEU if r not in NEUE_REFS]
if fehlt:
    raise SystemExit(f'nicht gesetzt: {fehlt}')
P.fill()


def inseln():
    """Neue Pads an Flächennetzen, die nach dem Füllen nicht am Hauptteil ihres Netzes hängen (KiCad-Verbindungsdaten)."""
    P.b.BuildConnectivity()
    conn = P.b.GetConnectivity()
    gross, out = {}, []
    for ref in NEUE_REFS:
        for q in P.fp(ref).Pads():
            net = q.GetNetname()
            if net not in FLAECHEN:
                continue
            if net not in gross:
                alle = [p2 for f in P.b.GetFootprints() for p2 in f.Pads() if p2.GetNetname() == net]
                gross[net] = max(len(conn.GetConnectedItems(p2, 0)) for p2 in alle[::max(1, len(alle) // 40)])
            if len(conn.GetConnectedItems(q, 0)) < gross[net]:
                out.append((ref, q, net, gross[net]))
    return out, conn


lose, conn = inseln()
for ref, q, net, n in lose:
    # einmal nachbessern: Bahn zum nächsten Pad, das am Hauptteil des Netzes hängt
    x, y = mm(q.GetPosition().x), mm(q.GetPosition().y)
    best = None
    for f in P.b.GetFootprints():
        if f.GetReference() == ref:
            continue
        for p2 in f.Pads():
            if p2.GetNetname() == net and p2.IsOnLayer(pcbnew.F_Cu):
                d = math.hypot(mm(p2.GetPosition().x) - x, mm(p2.GetPosition().y) - y)
                if d < 25 and (best is None or d < best[0]) and len(conn.GetConnectedItems(p2, 0)) >= n:
                    best = (d, mm(p2.GetPosition().x), mm(p2.GetPosition().y))
    P.log.append(f'{ref}.{q.GetNumber()} {net}: landet auf einer Insel, Nachbesserung ' + ('zum Pad bei (%.2f, %.2f)' % best[1:] if best else 'nicht möglich'))
    if best:
        verbinde(net, (x, y, 'F'), (best[1], best[2], 'F'))
if lose:
    P.fill()
    for ref, q, net, n in inseln()[0]:
        OFFEN.append(f'{ref}.{q.GetNumber()} {net}: nach dem Füllen nicht am Netz')
for ref in NEUE_REFS + list(LOECHER):
    P.place_ref(ref)
P.save()
for line in P.log:
    print(line)
print('OFFEN:', len(OFFEN))
for o in OFFEN:
    print('  ', o)
