#!/usr/bin/env python3
"""Gemeinsame Hilfsfunktionen für das Zeichnen der Leiterplatte A4.

Nutzt die Bibliotheken von A3 (Abstandsprüfung, Wegsucher, Platzsuche) mit der Bauteilliste von A4. Das erste Argument
des aufrufenden Skripts ist der KiCad-Ordner (sonst ../kicad). Dazu kommen Funktionen zum gezielten Ändern:

  weg(netz, lage, a, b), wegvia(netz, x, y)      einzelne Bahn oder einzelnes Via entfernen (Fehler, wenn nicht vorhanden)
  punkt(netz, lage, alt, neu), schiebe_via(...)  Eckpunkt einer Bahn oder Via samt Bahnenden verschieben
  bahn(netz, lage, punkte, b), via(netz, x, y)   Bahn oder Via anlegen; Leistungsnetze kommen in die Abgriffgruppe
  teil(ref, x, y, drehung)                       neues Bauteil mit seinem Bezugspunkt setzen
  versetze(ref, x, y, drehung)                   vorhandenes Bauteil verschieben (Bahnen bleiben liegen)
  padnetz(ref, pin, netz), umbenennen(...)       Netze an Pads und Bahnen ändern
  flaeche(netz, lage, punkte, name, ...)         Kupferfläche anlegen
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
A3W = os.path.abspath(os.path.join(HERE, '..', '..', 'rev-a3-layout-280x260', 'werkzeuge'))
for _p in (A3W, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import a4_schritt1_schaltplan as S4  # noqa: E402
sys.modules['a3_schritt1_schaltplan'] = S4          # die Hilfen von A3 arbeiten mit der Bauteilliste von A4
if len(sys.argv) < 2:
    sys.argv.append(os.path.join(HERE, '..', 'kicad'))
import a3_bauteil_hilfen as H  # noqa: E402
from a3_bauteil_hilfen import (P, NEU, OFFEN, NEUE_REFS, V, MM, mm, LAY, math, pcbnew, rot, lib_pads,  # noqa: E402,F401
                               verbinde, an_netz, platz, pad_xy, uuids, new_items, via_sites, prio, LEISTUNG, GRUPPE)
from a3_layout_lib import LNAME, np  # noqa: E402

LEISTUNG |= {'SYS_BUS_DAMP'}
H.PRIO[0] = 120                                     # eigene Prioritäten oberhalb der Flächen von A3
BERUEHRT = []                                       # Rechtecke geänderter Stellen für die Nachprüfung


def _felder(c):
    return {'Datasheet': c.get('source_url', ''), 'MPN': c.get('mpn', ''), 'rev_a_engineering_prototype': 'true', 'rev_b_production': 'false'}


def teil(ref, x, y, th=0):
    """Neues Bauteil: Bezugspunkt des Footprints bei (x, y)."""
    c = NEU[ref]
    lib, name = c['footprint'].split(':')
    f = P.add_fp(lib, name, ref, c['value'], x, y, rot=th, nets=c['pins'], fields=_felder(c),
                 sheet_uuid=S4.sheet_uuid(ref), sym_uuid=S4.sym_uuid(ref))
    if ref.startswith('TP'):
        f.SetExcludedFromBOM(True)
    NEUE_REFS.append(ref)
    return f


def _setze(ref, x, y, th):
    w, h, cx, cy, _ = lib_pads(NEU[ref])
    ox, oy = rot(cx, cy, th)
    return teil(ref, round(x - ox, 3), round(y - oy, 3), th)


H.setze = _setze
setze = _setze


def versetze(ref, x, y, th=None):
    f = P.fp(ref)
    f.SetPosition(V(x, y))
    if th is not None:
        f.SetOrientationDegrees(th)
    return f


def _nah(v, p, t):
    return abs(mm(v.x) - p[0]) <= t and abs(mm(v.y) - p[1]) <= t


def weg(net, lage, a, b, t=0.02):
    lid = LAY[lage]
    n = 0
    for s in [s for s in P.b.GetTracks() if s.GetClass() != 'PCB_VIA' and s.GetNetname() == net and s.GetLayer() == lid]:
        if (_nah(s.GetStart(), a, t) and _nah(s.GetEnd(), b, t)) or (_nah(s.GetStart(), b, t) and _nah(s.GetEnd(), a, t)):
            P.rm(s)
            n += 1
    if not n:
        raise SystemExit(f'Bahn nicht gefunden: {net} {lage} {a} {b}')
    return n


def wegvia(net, x, y, t=0.02):
    v = [s for s in P.b.GetTracks() if s.GetClass() == 'PCB_VIA' and s.GetNetname() == net and _nah(s.GetPosition(), (x, y), t)]
    if not v:
        raise SystemExit(f'Via nicht gefunden: {net} ({x}, {y})')
    for s in v:
        P.rm(s)


def wegwo(net, bedingung, vias=True):
    """Alle Bahnen (und Vias) eines Netzes entfernen, deren Punkte alle die Bedingung (x, y, lage) erfüllen."""
    n = 0
    for s in [s for s in P.b.GetTracks() if s.GetNetname() == net]:
        if s.GetClass() == 'PCB_VIA':
            if vias and bedingung(mm(s.GetPosition().x), mm(s.GetPosition().y), 'V'):
                P.rm(s)
                n += 1
        elif all(bedingung(mm(q.x), mm(q.y), LNAME[s.GetLayer()]) for q in (s.GetStart(), s.GetEnd())):
            P.rm(s)
            n += 1
    return n


def punkt(net, lage, alt, neu, t=0.02):
    """Eckpunkt verschieben: alle Bahnenden des Netzes, die auf der Lage (None: alle Lagen) bei alt liegen, kommen nach neu."""
    n = 0
    for s in P.b.GetTracks():
        if s.GetNetname() != net or s.GetClass() == 'PCB_VIA' or (lage and s.GetLayer() != LAY[lage]):
            continue
        if _nah(s.GetStart(), alt, t):
            s.SetStart(V(*neu))
            n += 1
        if _nah(s.GetEnd(), alt, t):
            s.SetEnd(V(*neu))
            n += 1
    if not n:
        raise SystemExit(f'Kein Bahnende: {net} {lage} {alt}')
    return n


def schiebe_via(net, alt, neu, t=0.02):
    """Via samt den dort endenden Bahnen aller Lagen verschieben."""
    v = [s for s in P.b.GetTracks() if s.GetClass() == 'PCB_VIA' and s.GetNetname() == net and _nah(s.GetPosition(), alt, t)]
    if len(v) != 1:
        raise SystemExit(f'Via nicht eindeutig: {net} {alt} ({len(v)})')
    v[0].SetPosition(V(*neu))
    if any(s.GetClass() != 'PCB_VIA' and s.GetNetname() == net and (_nah(s.GetStart(), alt, t) or _nah(s.GetEnd(), alt, t)) for s in P.b.GetTracks()):
        punkt(net, None, alt, neu, t)


BEZUG = 'BATT_N_BEZUG'               # Bezugs- und Signalmassen an BATT_N: eigene Gruppe, erlaubte Anschlüsse siehe a4_masse.py
EFUSE_EP = 'EFUSE_KUEHLFLAECHE'      # Vias in den Kühlflächen von U3 und U4


def gruppe(name, items):
    for g in P.b.Groups():
        if g.GetName() == name:
            break
    else:
        g = pcbnew.PCB_GROUP(P.b)
        g.SetName(name)
        P.b.Add(g)
    for it in items:
        alt = it.GetParentGroup()
        if alt is not None:
            alt.RemoveItem(it)
        g.AddItem(it)
    return items


def _gruppe(net, items):
    if net == 'BATT_N':
        return gruppe(BEZUG, items)
    if net in LEISTUNG:
        P.group_add(GRUPPE, items)
    return items


def bahn(net, lage, pts, w=0.2):
    return _gruppe(net, P.track(net, pts, w, lage))


def via(net, x, y, d=0.6, h=0.3, gruppe=True):
    v = P.via(net, x, y, d, h)
    if gruppe and d < 0.8:
        _gruppe(net, [v])
    return v


def padnetz(ref, pin, net):
    n = 0
    for q in P.fp(ref).Pads():
        if q.GetNumber() == str(pin):
            q.SetNet(P.net(net))
            n += 1
    assert n, (ref, pin)


def umbenennen(net, neu, bedingung):
    """Bahnen und Vias von net, die ganz die Bedingung (x, y, lage) erfüllen, auf das Netz neu legen."""
    n = 0
    nn = P.net(neu)
    for s in [s for s in P.b.GetTracks() if s.GetNetname() == net]:
        if s.GetClass() == 'PCB_VIA':
            ok = bedingung(mm(s.GetPosition().x), mm(s.GetPosition().y), 'V')
        else:
            ok = all(bedingung(mm(q.x), mm(q.y), LNAME[s.GetLayer()]) for q in (s.GetStart(), s.GetEnd()))
        if ok:
            g = s.GetParentGroup()
            if g is not None and neu not in LEISTUNG:
                g.RemoveItem(s)
            s.SetNet(nn)
            n += 1
    return n


def flaeche(net, lage, pts, name, abst=0.25, mind=0.25, pr=None, anbindung='voll'):
    """Kupferfläche; pts = Liste von Punkten oder (x0, y0, x1, y1)."""
    if len(pts) == 4 and not isinstance(pts[0], (tuple, list)):
        x0, y0, x1, y1 = pts
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    z = P.add_zone(net, lage, (min(xs), min(ys), max(xs), max(ys)), name, prio=pr or prio(), clearance=abst, min_w=mind)
    o = z.Outline()
    o.RemoveAllContours()
    o.NewOutline()
    for x, y in pts:
        o.Append(MM(x), MM(y))
    if anbindung == 'waermefalle':
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    return z


def aussparen(name, x0, y0, x1, y1):
    """Rechteck aus dem Umriss einer vorhandenen Fläche ausnehmen (dort liegt ohnehin eine Fläche mit höherem Vorrang)."""
    z = [z for z in P.b.Zones() if z.GetZoneName() == name]
    assert len(z) == 1, name
    o = z[0].Outline()
    h = o.NewHole()
    for x, y in ((x0, y0), (x0, y1), (x1, y1), (x1, y0)):
        o.Append(MM(x), MM(y), 0, h)


def waermefalle(ref, pin, steg=0.5, spalt=0.3):
    """Lötfläche mit Wärmefalle statt massiv an die Flächen anbinden."""
    for q in P.fp(ref).Pads():
        if q.GetNumber() == str(pin):
            q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            q.SetLocalThermalSpokeWidthOverride(MM(steg))
            q.SetThermalGap(MM(spalt))


def kein_kupfer(lage, x, y, r, name, n=48):
    """Kreisförmige Sperrfläche: keine Flächen und keine Bahnen auf dieser Lage (Lötaugen bleiben erlaubt)."""
    z = pcbnew.ZONE(P.b)
    z.SetIsRuleArea(True)
    z.SetLayer(LAY[lage])
    z.SetZoneName(name)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    o = z.Outline()
    o.NewOutline()
    for i in range(n):
        a = 2 * math.pi * i / n
        o.Append(MM(x + r * math.cos(a)), MM(y + r * math.sin(a)))
    P.b.Add(z)
    return z


import a4_hv_regel as _HV  # noqa: E402

HV = set(_HV.HV_NETZE)


def _zuschlag(pad, eigen, lage):
    """Der Wegsucher hält zu Lötflächen an 42 V (und von 42-V-Bahnen zu fremden Lötflächen) 0,5 mm."""
    if lage in ('F', 'B') and pad.GetNetname() != eigen and (pad.GetNetname() in HV or eigen in HV):
        return 0.3
    return 0.0


P.pad_zuschlag = _zuschlag


# Gefundene Wege werden in a4_wege.json gespeichert: Ein zweiter Lauf zeichnet denselben Weg wieder, sofern er nach
# genauer Prüfung jedes Stücks (Bahnen, Vias, Lötflächen, Bohrungen) noch frei ist; sonst wird neu gesucht.
import json  # noqa: E402
import shutil  # noqa: E402

WEGE_DATEI = os.path.join(HERE, 'a4_wege.json')
WEGE = json.load(open(WEGE_DATEI, encoding='utf-8')) if os.path.exists(WEGE_DATEI) else {}
_WEGE_ALT = json.dumps(WEGE, sort_keys=True)
_verbinde_suchen = H.verbinde


def _weg_frei(net, pts, w, clr, v):
    for a, b in zip(pts, pts[1:]):
        if a[2] != b[2]:
            if P.own_via_near(net, a[0], a[1]) is None and not P.via_clear(net, a[0], a[1], v[0], 0.2, v[1]):
                return False
        elif not P.seg_clear(net, a[:2], b[:2], w, a[2], clr):
            return False
    return True


def verbinde(net, a, b, w=0.2, **kw):
    """Wie in A3, mit Wegspeicher."""
    schluessel = f'{net} {a[0]:.3f},{a[1]:.3f},{a[2]} {b[0]:.3f},{b[1]:.3f},{b[2]} w{w} {sorted(kw.items())}'
    v = kw.get('via', (0.6, 0.3))
    clr = max(0.2, kw.get('clr', 0.22) - 0.03)
    if schluessel in WEGE:
        pts = [tuple(q) for q in WEGE[schluessel]]
        if _weg_frei(net, pts, w, clr, v):
            vorher = uuids()
            P.commit_path(net, pts, w, v)
            if net in LEISTUNG:
                P.group_add(GRUPPE, new_items(vorher))
            return True
        P.log.append(f'WEG {net}: gespeicherter Weg nicht mehr frei, neue Suche')
    gefunden = []
    suche = P.route

    def merken(*args, **k):
        r = suche(*args, **k)
        if r is not None:
            gefunden.append(r)
        return r
    P.route = merken
    try:
        ok = _verbinde_suchen(net, a, b, w=w, **kw)
    finally:
        P.route = suche
    if ok and gefunden:
        WEGE[schluessel] = [list(q) for q in gefunden[-1]]
    return ok


H.verbinde = verbinde


def wege_speichern():
    if json.dumps(WEGE, sort_keys=True) != _WEGE_ALT:
        with open(WEGE_DATEI + '.neu', 'w', encoding='utf-8') as f:
            f.write('{\n' + ',\n'.join(json.dumps(k, ensure_ascii=False) + ': ' + json.dumps(WEGE[k]) for k in sorted(WEGE)) + '\n}\n')
        shutil.move(WEGE_DATEI + '.neu', WEGE_DATEI)


def tausche_fp(ref, footprint, x, y, th):
    """Bauform eines vorhandenen Bauteils tauschen und neu setzen; Netze, Wert und Nummern kommen aus dem Schaltplan (Liste WERTE)."""
    alt = P.fp(ref)
    path = alt.GetPath().AsString()
    netze = {q.GetNumber(): q.GetNetname() for q in alt.Pads()}
    felder = {f.GetName(): f.GetText() for f in alt.GetFields() if f.GetName() not in ('Reference', 'Value')}
    P.rm(alt)
    wert = {r: (w, m, u) for r, w, m, u, _ in S4.WERTE}[ref]
    felder.update({'MPN': wert[1], 'Datasheet': wert[2] or felder.get('Datasheet', '')})
    for r, pin, net, _ in S4.UMHAENGEN:
        if r == ref:
            netze[pin] = net
    lib, name = footprint.split(':')
    f = P.add_fp(lib, name, ref, wert[0], x, y, rot=th, nets=netze, fields=felder)
    f.SetPath(pcbnew.KIID_PATH(path))
    return f


def netz_weg(net, behalten=None):
    """Alle Bahnen und Vias eines Netzes entfernen; behalten(x, y, lage) nimmt Stücke aus, die ganz darin liegen."""
    return wegwo(net, (lambda x, y, l: not behalten(x, y, l)) if behalten else (lambda x, y, l: True))


def verlege(net, folge, w=0.2, **kw):
    """Pads (ref, pin) oder Punkte (x, y, lage) der Reihe nach verbinden: jeder neue mit dem nächstgelegenen schon verbundenen."""
    def ort(q):
        return q if len(q) == 3 else pad_xy(*q)
    fertig_ = [folge[0]]
    for q in folge[1:]:
        z = ort(q)
        ziel = min(fertig_, key=lambda r: math.hypot(ort(r)[0] - z[0], ort(r)[1] - z[1]))
        verbinde(net, z, ort(ziel), w=w, **kw)
        fertig_.append(q)


def masse(ref, pin):
    """Massepad mit eigenem Via an die Massefläche legen."""
    an_netz(ref, pin)


def stellen_messpunkt(net, box, pad_abst=3.0, r=1.0, schritt=0.5, n=6):
    """Freie Stellen für einen Messpunkt mit Loch (Lötauge r): pad_abst zu fremden Lötflächen, 0,25 mm zu Bahnen und Vias
    aller Lagen, außerhalb aller Bauteilumrisse, Sperrflächen und fremden Flächen der Außenlagen. Nächste zum Netz zuerst."""
    x0, y0, x1, y1 = box
    ziele = [(mm(t.GetPosition().x), mm(t.GetPosition().y)) for t in P.b.GetTracks() if t.GetNetname() == net]
    pads = [(q.GetBoundingBox(), q.GetNetname()) for f in P.b.GetFootprints() for q in f.Pads()]
    pads = [(mm(b.GetX()), mm(b.GetY()), mm(b.GetRight()), mm(b.GetBottom()), m) for b, m in pads]
    hoefe = [f.GetCourtyard(lay) for f in P.b.GetFootprints() for lay in (pcbnew.F_CrtYd, pcbnew.B_CrtYd)]
    hoefe = [h for h in hoefe if h.OutlineCount()]
    sperren = [z for z in P.b.Zones() if z.GetIsRuleArea()]
    fremd = [z for z in P.b.Zones() if not z.GetIsRuleArea() and z.GetNetname() not in (net, 'LOGIC_GND', 'V3V3', 'BATT_N')]
    gut = []
    for i in range(int((x1 - x0) / schritt) + 1):
        for j in range(int((y1 - y0) / schritt) + 1):
            x, y = x0 + i * schritt, y0 + j * schritt
            if any(m != net and math.hypot(max(a - x, 0, x - c), max(b - y, 0, y - d)) < pad_abst for a, b, c, d, m in pads):
                continue
            q = V(x, y)
            if any(h.Collide(q, MM(r + 0.1)) for h in hoefe) or any(z.Outline().Collide(q, MM(r)) for z in sperren):
                continue
            if any(z.Outline().Collide(q, MM(r + 0.5)) for z in fremd):
                continue
            if not P.via_clear(net, x, y, 2 * r, 0.25, 1.0):
                continue
            gut.append((min(math.hypot(x - a, y - b) for a, b in ziele), x, y))
    return sorted(gut)[:n]


def _pads():
    r = []
    for f in P.b.GetFootprints():
        for q in f.Pads():
            b = q.GetBoundingBox()
            r.append((mm(b.GetX()), mm(b.GetY()), mm(b.GetRight()), mm(b.GetBottom()), q.GetNetname(), q.IsOnLayer(pcbnew.F_Cu) or q.GetDrillSize().x > 0,
                      f.GetReference(), q.GetNumber()))
    return r


def _rechteck(x, y, r):
    return math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3]))


def stellen_tp(ref, umkreis=9.0, pad_abst=3.0, r=1.0, schritt=0.25, n=5, mitte=None):
    """Freie Stellen für einen Messpunkt ohne Loch auf der Oberseite: Rand mindestens pad_abst neben fremden Lötflächen,
    0,3 mm neben Bahnen und Vias, außerhalb der Bauteilumrisse, Sperrflächen und fremden Flächen der Oberseite."""
    net = P.pad(ref, '1').GetNetname()
    ax, ay = mitte or P.pp(ref, '1')
    pads = [q for q in _pads() if q[4] != net and q[5] and q[6] != ref]
    hoefe = [f.GetCourtyard(pcbnew.F_CrtYd) for f in P.b.GetFootprints() if f.GetReference() != ref]
    hoefe = [h for h in hoefe if h.OutlineCount()]
    z42 = [z for z in P.b.Zones() if (z.GetIsRuleArea() and z.GetDoNotAllowTracks()) or (not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.F_Cu) and z.GetNetname() != net)]
    bahnen, eigen = [], []
    for t in P.b.GetTracks():
        a, b = (mm(t.GetStart().x), mm(t.GetStart().y)), (mm(t.GetEnd().x), mm(t.GetEnd().y))
        if t.GetNetname() == net:
            if math.hypot(a[0] - ax, a[1] - ay) > 1.6 and math.hypot(b[0] - ax, b[1] - ay) > 1.6:
                eigen += [(*a, 'V' if t.GetClass() == 'PCB_VIA' else LNAME[t.GetLayer()]), (*b, 'V' if t.GetClass() == 'PCB_VIA' else LNAME[t.GetLayer()])]
            continue
        if t.GetClass() == 'PCB_VIA':
            bahnen.append((a, a, mm(t.GetWidth(pcbnew.F_Cu)) / 2))
        elif t.GetLayer() == pcbnew.F_Cu:
            bahnen.append((a, b, mm(t.GetWidth()) / 2))
    k = int(umkreis / schritt)
    g = np.arange(-k, k + 1) * schritt
    X, Y = np.meshgrid(ax + g, ay + g)
    ok = (X > 2) & (X < 278) & (Y > 2) & (Y < 258)
    for x0, y0, x1, y1 in (q[:4] for q in pads):
        if x1 > ax - umkreis - 5 and x0 < ax + umkreis + 5 and y1 > ay - umkreis - 5 and y0 < ay + umkreis + 5:
            ok &= np.hypot(np.maximum(np.maximum(x0 - X, X - x1), 0), np.maximum(np.maximum(y0 - Y, Y - y1), 0)) >= pad_abst + r
    for a, b, w in bahnen:
        dx, dy = b[0] - a[0], b[1] - a[1]
        u = np.clip(((X - a[0]) * dx + (Y - a[1]) * dy) / ((dx * dx + dy * dy) or 1), 0, 1)
        ok &= np.hypot(X - a[0] - u * dx, Y - a[1] - u * dy) >= r + w + 0.3
    gut = []
    for x, y in zip(X[ok].round(3).tolist(), Y[ok].round(3).tolist()):
        q = V(x, y)
        if any(h.Collide(q, MM(r + 0.1)) for h in hoefe) or any(z.Outline().Collide(q, MM(r + 0.6)) for z in z42):
            continue
        d = min(((math.hypot(x - a, y - b), a, b, l) for a, b, l in eigen), default=(0, x, y, 'F'))
        gut.append((d[0], x, y, d[1:]))
    return sorted(gut)[:n]


_GEO = [None]


def geo(neu=False):
    """Geometrie für schnelle Abstandsprüfungen (a4_geometrie.py); neu=True liest den Bestand neu ein."""
    if _GEO[0] is None or neu:
        import a4_geometrie
        _GEO[0] = a4_geometrie.Geometrie(P, HV)
    return _GEO[0]


def ringe(x, y, rmin, rmax, schritt=0.05, winkel=24):
    """Suchpunkte um (x, y) mit wachsendem Abstand."""
    r = rmin
    while r <= rmax + 1e-9:
        for i in range(winkel):
            a = 2 * math.pi * i / winkel
            yield round(x + r * math.cos(a), 3), round(y + r * math.sin(a), 3), r
        r += schritt


def tp_neu(ref, umkreis=9.0, pad_abst=3.0, **kw):
    """Messpunkt an die nächste freie Stelle setzen (siehe stellen_tp) und mit dem Netz verbinden."""
    net = P.pad(ref, '1').GetNetname()
    x0, y0 = P.pp(ref, '1')
    f = P.fp(ref)
    f.SetPosition(V(-60, -60))                    # Stichleitung am alten Platz entfernen, danach suchen
    stummel([net])
    f.SetPosition(V(x0, y0))
    k = stellen_tp(ref, umkreis, pad_abst, n=4000, **kw)
    if not k:
        OFFEN.append(f'{ref}: keine freie Stelle mit {pad_abst} mm Abstand')
        return
    seg = [((mm(t.GetStart().x), mm(t.GetStart().y)), (mm(t.GetEnd().x), mm(t.GetEnd().y)), 'V' if t.GetClass() == 'PCB_VIA' else LNAME[t.GetLayer()])
           for t in P.b.GetTracks() if t.GetNetname() == net]
    best = None
    for _, x, y, _z in k:
        if any(l == 'V' and math.hypot(a[0] - x, a[1] - y) < 1.5 for a, b, l in seg):
            continue
        for a, b, l in seg:
            u = max(0.0, min(1.0, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / (((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) or 1)))
            q = (a[0] + u * (b[0] - a[0]), a[1] + u * (b[1] - a[1]))
            d = math.hypot(q[0] - x, q[1] - y)
            if l not in ('F', 'V') and d < 1.6:
                continue
            kosten = d + (0 if l in ('F', 'V') else 2.0) + 0.3 * math.hypot(x - x0, y - y0)
            if best is None or kosten < best[0]:
                best = (kosten, x, y, (round(q[0], 3), round(q[1], 3), 'F' if l == 'V' else l), d)
    if best is None:
        OFFEN.append(f'{ref}: kein Anschluss an {net} gefunden')
        return
    _, x, y, q, d = best
    tp_setzen(ref, x, y, q)
    P.log.append(f"TP-LISTE     '{ref}': ({x}, {y}, {q}),   # {d:.1f} mm zum Netz")


def tp_setzen(ref, x, y, q):
    """Messpunkt setzen und mit dem Netz am Punkt q = (x, y, lage) verbinden; die Stichleitung am alten Platz ist schon entfernt."""
    f = P.fp(ref)
    f.SetPosition(V(x, y))
    if math.hypot(q[0] - x, q[1] - y) > 0.05 or q[2] != 'F':
        verbinde(P.pad(ref, '1').GetNetname(), (x, y, 'F'), tuple(q))


def stummel(netze):
    """Bahnen und Vias mit losem Ende entfernen, bis keines mehr übrig ist (nur für die genannten Netze)."""
    n = 0
    for net in netze:
        while True:
            items, adj = P.netgraph(net)
            lose = []
            for i, it in enumerate(items):
                if it['k'] == 't':
                    for e in (it['a'], it['b']):
                        beruehrt = any(items[j]['k'] != 'z' and P._end_touch(items[j], e, it) for j in range(len(items)) if j != i and items[j]['k'] in 'tvp')
                        if not beruehrt and not P.fill_hit(net, e[0], e[1], it['l']):
                            lose.append(it['o'])
                            break
                elif it['k'] == 'v':
                    lagen = {items[j]['l'] for j in adj[i] if items[j]['k'] == 't'}
                    lagen |= {'pad' for j in adj[i] if items[j]['k'] == 'p'}
                    lagen |= {'z' + l for l in LAY if P.fill_hit(net, it['p'][0], it['p'][1], l)}
                    if len(lagen) < 2:
                        lose.append(it['o'])
            if not lose:
                break
            for o in lose:
                P.rm(o)
            n += len(lose)
    if n:
        P.log.append(f'{n} lose Enden entfernt')
    return n


def fertig(fuellen=True, danach=None):
    """Speichern und prüfen, dass KiCad beim Speichern kein Netz umgeschrieben hat. pcbnew überträgt Netze über Berührungen;
    eine Bahn auf einem fremden Via fiele sonst nicht als Kurzschluss auf."""
    wege_speichern()
    if fuellen:
        P.fill()
    soll = {t.m_Uuid.AsString(): t.GetNetname() for t in P.b.GetTracks()}
    P.save()
    ist = pcbnew.LoadBoard(P.path)
    falsch = []
    for t in ist.GetTracks():
        n = soll.pop(t.m_Uuid.AsString(), None)
        if n != t.GetNetname():
            q = t.GetPosition()
            falsch.append(f'{t.GetClass()} ({mm(q.x):.2f}, {mm(q.y):.2f}): {n} wurde zu {t.GetNetname()}')
    for z in P.log:
        print(z)
    print('OFFEN:', OFFEN if OFFEN else 'nichts')
    for z in falsch:
        print('NETZ GEÄNDERT:', z)
    if falsch or soll:
        print(f'FEHLER: {len(falsch)} Netze verändert, {len(soll)} Stücke fehlen')
    if danach and not (falsch or soll):
        danach()
    sys.stdout.flush()
    os._exit(1 if falsch or soll else 0)
