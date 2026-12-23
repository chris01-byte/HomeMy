#!/usr/bin/env python3
"""Schnelle genaue Abstandsprüfung für A4: Bahnen, Vias und Lötflächen einmal in Felder lesen und gemeinsam rechnen.

  g = Geometrie(P, HV)               Bestand einlesen (P = Platine aus a3_layout_lib, HV = Netze an 42 V)
  g.via_frei(netz, x, y, d, h)       darf hier ein Via stehen?
  g.bahn_frei(netz, a, b, w, lage)   ist das gerade Bahnstück frei?
  g.dazu(objekt), g.weg(objekt)      Bestand nach einer Änderung nachführen

Geprüft werden 0,2 mm zu fremdem Kupfer (an 42 V auf den Außenlagen 0,3 mm zu Bahnen und Vias, 0,5 mm zu Lötflächen),
0,25 mm zwischen Bohrung und fremdem Kupfer und zwischen Bohrungen, größere Abstände nach der Liste MEHR, der Abstand von Vias zu Lötflächen und Sperrflächen.
Lötflächen zählen mit ihrem umschreibenden Rechteck, gerechnet wird also eher zu streng. Maßgeblich bleibt die KiCad-Prüfung.
"""
import math

import numpy as np
import pcbnew

LAGEN = {'F': pcbnew.F_Cu, 'In1': pcbnew.In1_Cu, 'In2': pcbnew.In2_Cu, 'B': pcbnew.B_Cu}
NAME = {v: k for k, v in LAGEN.items()}
# Größere Abstände für Leitungen, bei denen ein Schluss zu einer dauernd hohen Leitung eine Schutzfunktion aufhebt
HOCH = {'V3V3', 'AON_3V3', 'V5V', 'SW_RESET_N', 'ESP_CHIP_EN', 'AON_WAKE_EN', 'AON_WAKE_U50', 'AON_WAKE_U54'}
FREIGABE = {'MOTION_GATE_EN', 'MOTION_INP_U2'}                                   # hinter dem Freigabespeicher
MELDUNG = {'MOTION_FLT_N', 'MOTION_TEMP_FLT_N', 'CHOP_FAULT_N', 'MAIN_FAULT_N', 'MOTION_FLT_U2', 'MOTION_TFLT_U2', 'MOTION_PERMIT',
           'MOTION_PERMIT_RAW', 'MOTION_LOCAL_OK', 'MOTION_FAULTS_OK', 'MOTION_ARMED', 'MOTION_CLEAR_N', 'MOTION_CLEAR_F'}
MEHR = [(FREIGABE, HOCH, 0.5), (MELDUNG, HOCH, 0.3)]


def mm(v):
    return v / 1e6


def pkt_seg(px, py, ax, ay, bx, by):
    """Abstand Punkt–Strecke; alle Größen dürfen Felder sein."""
    dx, dy = bx - ax, by - ay
    q = dx * dx + dy * dy
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / np.where(q == 0, 1, q), 0, 1)
    return np.hypot(px - ax - t * dx, py - ay - t * dy)


def seg_seg(a, b, cx, cy, dx, dy):
    """Abstand der Strecke a-b zu vielen Strecken c-d."""
    def ccw(px, py, qx, qy, rx, ry):
        return (ry - py) * (qx - px) - (qy - py) * (rx - px)
    s = (ccw(a[0], a[1], b[0], b[1], cx, cy) * ccw(a[0], a[1], b[0], b[1], dx, dy) < 0) & \
        (ccw(cx, cy, dx, dy, a[0], a[1]) * ccw(cx, cy, dx, dy, b[0], b[1]) < 0)
    m = np.minimum(np.minimum(pkt_seg(a[0], a[1], cx, cy, dx, dy), pkt_seg(b[0], b[1], cx, cy, dx, dy)),
                   np.minimum(pkt_seg(cx, cy, a[0], a[1], b[0], b[1]), pkt_seg(dx, dy, a[0], a[1], b[0], b[1])))
    return np.where(s, 0.0, m)


class Geometrie:
    def __init__(self, P, hv):
        self.P, self.hv, self.netze = P, set(hv), {}
        self.T, self.V, self.tid, self.vid = [], [], [], []
        for t in P.b.GetTracks():
            self._lesen(t)
        pads = []
        for f in P.b.GetFootprints():
            for q in f.Pads():
                b = q.GetBoundingBox()
                kupfer = q.IsOnCopperLayer()
                bohr = mm(max(q.GetDrillSize().x, q.GetDrillSize().y)) / 2
                if not kupfer and not bohr:
                    continue                       # reine Pastenfenster
                n = q.GetNetname()
                lc = q.GetLocalClearance()
                npth = q.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
                loet = bool(q.GetNumber()) and q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD
                pads.append((mm(b.GetX()), mm(b.GetY()), mm(b.GetRight()), mm(b.GetBottom()), mm(q.GetPosition().x), mm(q.GetPosition().y), bohr, self.id(n),
                             n in self.hv, (q.IsOnLayer(pcbnew.F_Cu) or bohr > 0) and not npth, (q.IsOnLayer(pcbnew.B_Cu) or bohr > 0) and not npth, bohr > 0 and not npth,
                             mm(lc) if isinstance(lc, (int, float)) else 0.0, loet))
        self.PD = np.array(pads, dtype=float)
        self.sperre = [(z, z.GetDoNotAllowTracks(), z.GetDoNotAllowVias()) for z in [*P.b.Zones(), *(z for f in P.b.GetFootprints() for z in f.Zones())] if z.GetIsRuleArea() and (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias())]
        self._felder()

    def _mehr(self, net, soll, ids):
        """Sollabstand je fremdem Netz nach der Liste MEHR anheben."""
        for a, b, c in MEHR:
            andere = b if net in a else a if net in b else None
            if andere:
                soll = np.where(np.isin(ids, [self.id(n) for n in andere]), np.maximum(soll, c), soll)
        return soll

    def id(self, n):
        return self.netze.setdefault(n, len(self.netze))

    def _lesen(self, t):
        n = t.GetNetname()
        a = (mm(t.GetStart().x), mm(t.GetStart().y))
        if t.GetClass() == 'PCB_VIA':
            self.V.append((*a, mm(t.GetWidth(pcbnew.F_Cu)) / 2, mm(t.GetDrillValue()) / 2, self.id(n), n in self.hv))
            self.vid.append(t.m_Uuid.AsString())
        else:
            self.T.append((*a, mm(t.GetEnd().x), mm(t.GetEnd().y), mm(t.GetWidth()) / 2, self.id(n), n in self.hv, list(LAGEN).index(NAME[t.GetLayer()])))
            self.tid.append(t.m_Uuid.AsString())

    def _felder(self):
        self.TA = np.array(self.T, dtype=float).reshape(-1, 8)
        self.VA = np.array(self.V, dtype=float).reshape(-1, 6)

    def dazu(self, *objekte):
        for t in objekte:
            self._lesen(t)
        self._felder()

    def weg(self, *objekte):
        ids = {t.m_Uuid.AsString() for t in objekte}
        for liste, idl in ((self.T, self.tid), (self.V, self.vid)):
            for i in range(len(idl) - 1, -1, -1):
                if idl[i] in ids:
                    del liste[i], idl[i]
        self._felder()

    def _nah(self, A, x0, y0, x1, y1, r, bahn):
        if bahn:
            return (np.minimum(A[:, 0], A[:, 2]) - r < x1) & (np.maximum(A[:, 0], A[:, 2]) + r > x0) & (np.minimum(A[:, 1], A[:, 3]) - r < y1) & (np.maximum(A[:, 1], A[:, 3]) + r > y0)
        return (A[:, 0] - r < x1) & (A[:, 0] + r > x0) & (A[:, 1] - r < y1) & (A[:, 1] + r > y0)

    def via_frei(self, net, x, y, d=0.6, h=0.3, clr=0.2, loet=0.2):
        r, i, hv = d / 2, self.id(net), net in self.hv
        if not (0.5 + r < x < 279.5 - r and 0.5 + r < y < 259.5 - r) or (hv and not (2 + r < x < 278 - r and 2 + r < y < 258 - r)):
            return False
        T = self.TA[self._nah(self.TA, x, y, x, y, 5.0, True)]
        T = T[T[:, 5] != i]
        if len(T):
            e = pkt_seg(x, y, T[:, 0], T[:, 1], T[:, 2], T[:, 3]) - T[:, 4]
            aussen = (T[:, 7] == 0) | (T[:, 7] == 3)
            soll = self._mehr(net, np.where(aussen & ((T[:, 6] > 0) | hv), 0.3, clr), T[:, 5])
            if (e < r + soll - 1e-6).any() or (e < h / 2 + 0.25 - 1e-6).any():
                return False
        V = self.VA[self._nah(self.VA, x, y, x, y, 3.0, False)]
        if len(V):
            e = np.hypot(V[:, 0] - x, V[:, 1] - y)
            gleich = V[:, 4] == i
            soll = self._mehr(net, np.where((V[:, 5] > 0) | hv, 0.3, clr), V[:, 4])
            if (e[~gleich] < (r + V[:, 2] + soll)[~gleich] - 1e-6).any() or (e < h / 2 + V[:, 3] + 0.3 - 1e-6).any():
                return False
        Q = self.PD
        ex, ey = np.maximum(np.maximum(Q[:, 0] - x, x - Q[:, 2]), 0), np.maximum(np.maximum(Q[:, 1] - y, y - Q[:, 3]), 0)
        nah = (ex < 4) & (ey < 4)
        Q, e = Q[nah], np.hypot(ex, ey)[nah]
        if len(Q):
            kupfer = (Q[:, 9] > 0) | (Q[:, 10] > 0)
            gleich = Q[:, 7] == i
            soll = self._mehr(net, np.where((Q[:, 8] > 0) | hv, 0.5, np.maximum(clr, Q[:, 12])), Q[:, 7])
            if (kupfer & ~gleich & (e < r + soll - 1e-6)).any() or (kupfer & gleich & (Q[:, 13] > 0) & (e < r + loet - 1e-6)).any():
                return False
            loch = np.hypot(Q[:, 4] - x, Q[:, 5] - y) - Q[:, 6]
            if ((Q[:, 6] > 0) & (loch < np.maximum(h / 2 + 0.3, np.where(kupfer, 0, r + Q[:, 12])) - 1e-6)).any():
                return False
        p = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
        return not any(v and z.Outline().Collide(p, pcbnew.FromMM(r)) for z, _, v in self.sperre)

    def bahn_frei(self, net, a, b, w, lage, clr=0.2):
        i, hv, l = self.id(net), net in self.hv, list(LAGEN).index(lage)
        x0, y0, x1, y1 = min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])
        rand = (2.0 if hv else 0.5) + w / 2
        if x0 < rand or y0 < rand or x1 > 280 - rand or y1 > 260 - rand:
            return False
        aussen = l in (0, 3)
        T = self.TA[self._nah(self.TA, x0, y0, x1, y1, 5.0, True)]
        T = T[(T[:, 5] != i) & (T[:, 7] == l)]
        if len(T):
            e = seg_seg(a, b, T[:, 0], T[:, 1], T[:, 2], T[:, 3])
            if (e < w / 2 + T[:, 4] + self._mehr(net, np.where(aussen & ((T[:, 6] > 0) | hv), 0.3, clr), T[:, 5]) - 1e-6).any():
                return False
        V = self.VA[self._nah(self.VA, x0, y0, x1, y1, 3.0, False)]
        V = V[V[:, 4] != i]
        if len(V):
            e = pkt_seg(V[:, 0], V[:, 1], a[0], a[1], b[0], b[1])
            soll = self._mehr(net, np.where(aussen & ((V[:, 5] > 0) | hv), 0.3, clr), V[:, 4])
            if (e < w / 2 + V[:, 2] + soll - 1e-6).any() or (e < w / 2 + V[:, 3] + 0.25 - 1e-6).any():
                return False
        Q = self.PD
        Q = Q[(Q[:, 0] < x1 + 4) & (Q[:, 2] > x0 - 4) & (Q[:, 1] < y1 + 4) & (Q[:, 3] > y0 - 4) & (Q[:, 7] != i)]
        if len(Q):
            auf = Q[:, 9] > 0 if l == 0 else Q[:, 10] > 0 if l == 3 else Q[:, 11] > 0
            e = np.minimum(np.minimum(seg_seg(a, b, Q[:, 0], Q[:, 1], Q[:, 2], Q[:, 1]), seg_seg(a, b, Q[:, 2], Q[:, 1], Q[:, 2], Q[:, 3])),
                           np.minimum(seg_seg(a, b, Q[:, 2], Q[:, 3], Q[:, 0], Q[:, 3]), seg_seg(a, b, Q[:, 0], Q[:, 3], Q[:, 0], Q[:, 1])))
            innen = (Q[:, 0] <= a[0]) & (a[0] <= Q[:, 2]) & (Q[:, 1] <= a[1]) & (a[1] <= Q[:, 3])
            e = np.where(innen, 0, e)
            soll = self._mehr(net, np.where(aussen & ((Q[:, 8] > 0) | hv), 0.5, np.maximum(clr, Q[:, 12])), Q[:, 7])
            if (auf & (e < w / 2 + soll - 1e-6)).any():
                return False
            loch = pkt_seg(Q[:, 4], Q[:, 5], a[0], a[1], b[0], b[1]) - Q[:, 6]
            if ((Q[:, 6] > 0) & (loch < w / 2 + np.maximum(0.25, np.where(auf, 0, Q[:, 12])) - 1e-6)).any():
                return False
        for z, t, _ in self.sperre:
            if t and z.IsOnLayer(LAGEN[lage]):
                n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.25))
                for k in range(n + 1):
                    p = pcbnew.VECTOR2I(pcbnew.FromMM(a[0] + (b[0] - a[0]) * k / n), pcbnew.FromMM(a[1] + (b[1] - a[1]) * k / n))
                    if z.Outline().Collide(p, pcbnew.FromMM(w / 2)):
                        return False
        return True
