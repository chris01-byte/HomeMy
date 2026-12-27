#!/usr/bin/env python3
"""Hilfsfunktionen für das Zeichnen der Leiterplatte A5: die Funktionen von A4 mit der Bauteilliste und den Netzen von A5."""
import json
import os
import sys

A5W = os.path.dirname(os.path.abspath(__file__))     # eigener Name: der Sammelimport unten bringt HERE von A4 mit
A4W = os.path.abspath(os.path.join(A5W, '..', '..', 'rev-a4-layout-280x260', 'werkzeuge'))
for _p in (A4W, A5W):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import a5_hv_regel as _R  # noqa: E402  trägt die neuen Netze in die Listen von A4 ein, muss zuerst kommen
import a5_schritt1_schaltplan as S5  # noqa: E402
sys.modules['a4_schritt1_schaltplan'] = S5
import a4_bauteil_hilfen as _H4  # noqa: E402
from a4_bauteil_hilfen import *  # noqa: E402,F401,F403
from a4_bauteil_hilfen import P, H, V, MM, mm, LEISTUNG, gruppe, kein_kupfer, waermefalle, BEZUG, _nah, _gruppe  # noqa: E402,F401
import a4_geometrie as _G  # noqa: E402

LEISTUNG |= {'DRIVE_BUS_P', 'DRIVE_SENSED_P'}
H.PRIO[0] = 400                                     # oberhalb aller Flächen von A4
_H4.WEGE_DATEI = os.path.join(A5W, 'a5_wege.json')
_H4.WEGE.clear()
if os.path.exists(_H4.WEGE_DATEI):
    _H4.WEGE.update(json.load(open(_H4.WEGE_DATEI, encoding='utf-8')))
_H4._WEGE_ALT = json.dumps(_H4.WEGE, sort_keys=True)
_G.FREIGABE |= {'DRIVE_GATE_EN', 'DRIVE_INP'}
_G.MELDUNG |= {'DRIVE_FLT_N', 'DRIVE_FLT_U601', 'DRIVE_PERMIT_IN', 'DRIVE_ARMED_IN'}


def zone(name):
    """Die Flächen dieses Namens, je Lage eine: {lage: zone}."""
    from a3_layout_lib import LNAME
    return {LNAME[z.GetLayer()]: z for z in P.b.Zones() if z.GetZoneName() == name}


def umriss(z, pts):
    """Umriss einer vorhandenen Fläche ersetzen."""
    o = z.Outline()
    o.RemoveAllContours()
    o.NewOutline()
    for x, y in pts:
        o.Append(MM(x), MM(y))


def viafeld(net, xs, ys, d=0.8, h=0.4):
    return [P.via(net, x, y, d, h) for x in xs for y in ys]
