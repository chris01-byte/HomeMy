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
from a3_layout_lib import LNAME  # noqa: E402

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


def fertig(fuellen=True):
    """Speichern und prüfen, dass KiCad beim Speichern kein Netz umgeschrieben hat. pcbnew überträgt Netze über Berührungen;
    eine Bahn auf einem fremden Via fiele sonst nicht als Kurzschluss auf."""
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
    sys.stdout.flush()
    os._exit(1 if falsch or soll else 0)
