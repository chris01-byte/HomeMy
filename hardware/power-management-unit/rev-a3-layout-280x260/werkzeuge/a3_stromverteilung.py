#!/usr/bin/python3.12
"""Stromverteilung und Verluste in den Leistungspfaden der Platine (A3-51, GP-22).

Aufruf:  /usr/bin/python3.12 a3_stromverteilung.py <kicad-ordner> <ausgabe.json> [--wie-gegenpruefung]

Braucht pcbnew, numpy und scipy (das System-Python 3.12 hat alle drei). Modell wie in der Gegenprüfung vom
2026-11-16 (dort sheet.py/run_sheet.py, Variante ohne Kupferschienen): Das Kupfer eines Netzes wird je Lage mit
0,2 mm Zellen gerastert (70/35/35/70 µm, 1,724e-8 Ohm m bei 20 °C); Vias und metallisierte Bohrungen verbinden
die Lagen über ihre Hülse (25 µm). Je Abschnitt wird ein Strom an den Quellflächen eingespeist und an den
Senken entnommen; gelöst wird die Potenzialverteilung, daraus Widerstand, Verlust und Stromdichte.
--wie-gegenpruefung lässt die kleinen metallisierten Pad-Bohrungen (unter 1,0 mm) weg, wie das alte Skript.
"""
import json
import math
import sys
import time

import numpy as np
import pcbnew
import scipy.sparse as sp
import scipy.sparse.linalg as spl
from PIL import Image, ImageDraw

KICAD, AUS = sys.argv[1], sys.argv[2]
ALT = '--wie-gegenpruefung' in sys.argv
FEIN, DS = 0.05, 4
CELL = FEIN * DS
NX, NY = int(280 / CELL), int(260 / CELL)
RHO = 1.724e-8
LAYERS = [('F', pcbnew.F_Cu, 70e-6), ('I1', pcbnew.In1_Cu, 35e-6), ('I2', pcbnew.In2_Cu, 35e-6), ('B', pcbnew.B_Cu, 70e-6)]
ZPOS = {'F': 0.0, 'I1': 0.2025e-3, 'I2': 1.3275e-3, 'B': 1.53e-3}
b = pcbnew.LoadBoard(KICAD + '/HomeMy_PMU_RevA.kicad_pcb')
mm = lambda v: v / 1e6                                         # noqa: E731
FPS = {f.GetReference(): f for f in b.GetFootprints()}
_maske = {}


def kupfer_fein(lid, net=None):
    """Kupfer auf der Lage als Raster mit 0,05 mm: Flächen, Bahnen, Via-Ringe und Pads. net=None nimmt alle Netze."""
    W, H = int(280 / FEIN), int(260 / FEIN)
    img = Image.new('1', (W, H), 0)
    d = ImageDraw.Draw(img)
    px = lambda p: (mm(p.x) / FEIN, mm(p.y) / FEIN)             # noqa: E731

    def poly(ps):
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            pts = [px(o.CPoint(k)) for k in range(o.PointCount())]
            if len(pts) >= 3:
                d.polygon(pts, fill=1)
            for h in range(ps.HoleCount(i)):
                ho = ps.Hole(i, h)
                pts = [px(ho.CPoint(k)) for k in range(ho.PointCount())]
                if len(pts) >= 3:
                    d.polygon(pts, fill=0)

    for z in b.Zones():
        if not z.GetIsRuleArea() and net in (None, z.GetNetname()) and z.IsOnLayer(lid):
            poly(z.GetFilledPolysList(lid))
    for t in b.GetTracks():
        if net not in (None, t.GetNetname()):
            continue
        if t.GetClass() == 'PCB_VIA':
            c, r = px(t.GetPosition()), mm(t.GetWidth(lid)) / 2 / FEIN
            d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=1)
        elif t.GetLayer() == lid:
            a, e, w = px(t.GetStart()), px(t.GetEnd()), mm(t.GetWidth()) / FEIN
            d.line([a, e], fill=1, width=max(1, int(round(w))))
            for q in (a, e):
                d.ellipse([q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2], fill=1)
    for f in b.GetFootprints():
        for p in f.Pads():
            if net in (None, p.GetNetname()) and p.IsOnLayer(lid):
                ps = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(ps, lid, 0, 5000, pcbnew.ERROR_INSIDE)
                poly(ps)
    return np.array(img, dtype=bool)


def maske(ln, lid, net):
    """Kupfer des Netzes auf der Lage mit 0,2 mm Zellen (Zelle zählt ab halber Bedeckung)."""
    if (ln, net) in _maske:
        return _maske[(ln, net)]
    m = kupfer_fein(lid, net).reshape(NY, DS, NX, DS).mean(axis=(1, 3)) >= 0.5
    _maske[(ln, net)] = m
    return m


def ring(cx, cy, r_in, r_out):
    out = []
    for y in range(int((cy - r_out) / CELL) - 1, int((cy + r_out) / CELL) + 2):
        for x in range(int((cx - r_out) / CELL) - 1, int((cx + r_out) / CELL) + 2):
            if r_in <= math.hypot((x + 0.5) * CELL - cx, (y + 0.5) * CELL - cy) <= r_out:
                out.append((y, x))
    return out


def rechteck(x0, y0, x1, y1):
    return [(y, x) for y in range(int(math.floor(y0 / CELL)), int(math.ceil(y1 / CELL)))
            for x in range(int(math.floor(x0 / CELL)), int(math.ceil(x1 / CELL)))]


_loch = None


def grosse_loecher():
    global _loch
    if _loch is None:
        m = np.zeros((NY, NX), dtype=bool)
        for f in b.GetFootprints():
            for p in f.Pads():
                dr = mm(p.GetDrillSize().x)
                if dr >= 1.0:
                    for y, x in ring(mm(p.GetPosition().x), mm(p.GetPosition().y), 0, dr / 2):
                        if 0 <= y < NY and 0 <= x < NX:
                            m[y, x] = True
        _loch = m
    return _loch


def pad_zellen(ref, nums=None, net=None):
    out = []
    for p in FPS[ref].Pads():
        if not p.IsOnLayer(pcbnew.F_Cu) or (nums is not None and p.GetNumber() not in nums) or (net is not None and p.GetNetname() != net):
            continue
        bb = p.GetBoundingBox()
        out += rechteck(mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))
    return out


def stifte(ref):
    out = []
    for p in FPS[ref].Pads():
        if p.GetDrillSize().x > 0:
            out += ring(mm(p.GetPosition().x), mm(p.GetPosition().y), 0.7, 1.3)
    return out


def nt_streifen(ref, seite):
    """0,4 mm breiter Streifen am Übergang der Netzbrücke, auf der Seite von Pad 1 oder Pad 2."""
    gross = {}
    for p in FPS[ref].Pads():
        fl = p.GetSizeX() * p.GetSizeY()
        if p.GetNumber() in ('1', '2') and (p.GetNumber() not in gross or fl > gross[p.GetNumber()][0]):
            gross[p.GetNumber()] = (fl, mm(p.GetPosition().x), mm(p.GetPosition().y))
    (_, x1, y1), (_, x2, y2) = gross['1'], gross['2']
    xm, ym = (x1 + x2) / 2, (y1 + y2) / 2
    if abs(x2 - x1) > abs(y2 - y1):                      # Pads nebeneinander
        s = 1 if (x1 if seite == '1' else x2) > xm else -1
        return rechteck(min(xm, xm + s * 0.4), y1 - 5, max(xm, xm + s * 0.4), y1 + 5)
    s = 1 if (y1 if seite == '1' else y2) > ym else -1    # Pads übereinander
    return rechteck(x1 - 5, min(ym, ym + s * 0.4), x1 + 5, max(ym, ym + s * 0.4))


class Modell:
    def __init__(self, netze):
        self.idx, self.t, self.layers = {}, {}, []
        n = 0
        loch = grosse_loecher()
        for ln, lid, t in LAYERS:
            m = np.zeros((NY, NX), dtype=bool)
            for nn in netze:
                m |= maske(ln, lid, nn)
            m &= ~loch
            if m.sum() == 0:
                continue
            ind = -np.ones((NY, NX), dtype=np.int64)
            ind[m] = np.arange(n, n + m.sum())
            n += int(m.sum())
            self.idx[ln], self.t[ln] = ind, t
            self.layers.append(ln)
        self.n, self.extra = n, 0
        self.rows, self.cols, self.vals = [], [], []
        for ln in self.layers:
            ind, g = self.idx[ln], self.t[ln] / RHO
            a, c = ind[:, :-1], ind[:, 1:]
            k = (a >= 0) & (c >= 0)
            self._add(a[k], c[k], g)
            a, c = ind[:-1, :], ind[1:, :]
            k = (a >= 0) & (c >= 0)
            self._add(a[k], c[k], g)
        self.nvia = 0
        for v in b.GetTracks():
            if v.GetClass() == 'PCB_VIA' and v.GetNetname() in netze:
                self._senkrecht(int(mm(v.GetPosition().y) / CELL), int(mm(v.GetPosition().x) / CELL), mm(v.GetDrill()))
                self.nvia += 1
        self.npad = 0
        for f in b.GetFootprints():
            for p in f.Pads():
                dr = mm(p.GetDrillSize().x)
                if dr <= 0 or p.GetNetname() not in netze or p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
                    continue
                x, y = mm(p.GetPosition().x), mm(p.GetPosition().y)
                if dr >= 1.0:
                    r = ring(x, y, dr / 2, dr / 2 + 0.45)
                    for yy, xx in r:
                        self._senkrecht(yy, xx, dr, 1.0 / len(r))
                elif not ALT:
                    self._senkrecht(int(y / CELL), int(x / CELL), dr)
                    self.npad += 1
        self.term = {}

    def _add(self, a, c, g):
        a, c = np.asarray(a).ravel(), np.asarray(c).ravel()
        gv = np.full(a.shape, g, dtype=float)
        self.rows += [a, c, a, c]
        self.cols += [a, c, c, a]
        self.vals += [gv, gv, -gv, -gv]

    def _senkrecht(self, y, x, bohrung, anteil=1.0, huelse=25e-6):
        if not (0 <= y < NY and 0 <= x < NX):
            return
        da = [ln for ln in ('F', 'I1', 'I2', 'B') if ln in self.idx and self.idx[ln][y, x] >= 0]
        flaeche = math.pi * (bohrung - huelse * 1e3) * 1e-3 * huelse
        for a, c in zip(da[:-1], da[1:]):
            g = flaeche / (RHO * (ZPOS[c] - ZPOS[a])) * anteil
            self._add(np.array([self.idx[a][y, x]]), np.array([self.idx[c][y, x]]), g)

    def anschluss(self, name, zellen, lagen, g_link=2e3):
        nid = self.n + self.extra
        self.extra += 1
        cnt = 0
        for ln in lagen:
            if ln not in self.idx:
                continue
            for y, x in zellen:
                if 0 <= y < NY and 0 <= x < NX and self.idx[ln][y, x] >= 0:
                    self._add(np.array([nid]), np.array([self.idx[ln][y, x]]), g_link)
                    cnt += 1
        self.term[name] = nid
        return cnt

    def loese(self, strom, bezug):
        N = self.n + self.extra
        G = sp.coo_matrix((np.concatenate(self.vals), (np.concatenate(self.rows), np.concatenate(self.cols))), shape=(N, N)).tocsr()
        I = np.zeros(N)
        for name, cur in strom.items():
            I[self.term[name]] += cur
        _, lab = sp.csgraph.connected_components(G, directed=False)
        keep = lab == lab[self.term[bezug]]
        getrennt = [name for name in strom if not keep[self.term[name]]]
        keep[self.term[bezug]] = False
        ids = np.where(keep)[0]
        V = np.zeros(N)
        V[ids] = spl.spsolve(G[ids][:, ids].tocsc(), I[ids])
        self.V, self.G = V, G
        return V, float(V @ (G @ V)), getrennt

    def verlustkarte(self):
        """Verlust je Zelle und Lage in W: jeder Widerstand gibt seinen Verlust je zur Hälfte an seine zwei Knoten."""
        V = self.V
        W = (sp.diags(self.G.diagonal()) - self.G).tocsr()
        p = 0.5 * (V**2 * np.asarray(W.sum(axis=1)).ravel() - 2 * V * (W @ V) + W @ (V**2))
        out = {}
        for ln in self.layers:
            m, k = np.zeros((NY, NX)), self.idx[ln] >= 0
            m[k] = p[self.idx[ln][k]]
            out[ln] = m
        return out

    def stromdichte(self, ln):
        ind, g, V = self.idx[ln], self.t[ln] / RHO, self.V
        Vm = np.where(ind >= 0, V[np.clip(ind, 0, None)], np.nan)
        jx, jy = np.zeros((NY, NX)), np.zeros((NY, NX))
        dx = np.nan_to_num((Vm[:, :-1] - Vm[:, 1:]) * g)
        dy = np.nan_to_num((Vm[:-1, :] - Vm[1:, :]) * g)
        jx[:, :-1] += dx / 2
        jx[:, 1:] += dx / 2
        jy[:-1, :] += dy / 2
        jy[1:, :] += dy / 2
        J = np.hypot(jx, jy) / (CELL * 1e-3) / self.t[ln] / 1e6
        J[ind < 0] = 0
        return J


def abschnitte(I0):
    """Die zehn Abschnitte des Hauptstrompfads: (Name, Netze, Quellen, Senken)."""
    Q = lambda refs, net, i: [(q, pad_zellen(q, net=net), ('F',), i) for q in refs]          # noqa: E731
    alle = ('F', 'I1', 'I2', 'B')
    return [
        ('A BATT_FUSED_P J1 -> RSH1.1', ['BATT_FUSED_P'], [('J1', stifte('J1'), ('F', 'B'), I0)], [('RSH1', pad_zellen('RSH1', ['1']), ('F',), -I0)]),
        ('B BATT_SENSED_P RSH1.4 -> Q1-3', ['BATT_SENSED_P'], [('RSH1', pad_zellen('RSH1', ['4']), ('F',), I0)], Q(['Q1', 'Q2', 'Q3'], 'BATT_SENSED_P', -I0 / 3)),
        ('C MAIN_COMMON Q1-3 -> Q4-6', ['MAIN_COMMON'], Q(['Q1', 'Q2', 'Q3'], 'MAIN_COMMON', I0 / 3), Q(['Q4', 'Q5', 'Q6'], 'MAIN_COMMON', -I0 / 3)),
        ('D SYS_BUS_P Q4-6 -> RSH2.1', ['SYS_BUS_P'], Q(['Q4', 'Q5', 'Q6'], 'SYS_BUS_P', I0 / 3), [('RSH2', pad_zellen('RSH2', ['1']), ('F',), -I0)]),
        ('E MOTION_SENSED_P RSH2.4 -> Q7,8', ['MOTION_SENSED_P'], [('RSH2', pad_zellen('RSH2', ['4']), ('F',), I0)], Q(['Q7', 'Q8'], 'MOTION_SENSED_P', -I0 / 2)),
        ('F MOTION_COMMON Q7,8 -> Q9,10', ['MOTION_COMMON'], Q(['Q7', 'Q8'], 'MOTION_COMMON', I0 / 2), Q(['Q9', 'Q10'], 'MOTION_COMMON', -I0 / 2)),
        ('G MOTION_BUS_P Q9,10 -> J3,J5', ['MOTION_BUS_P'], Q(['Q9', 'Q10'], 'MOTION_BUS_P', I0 / 2), [(j, stifte(j), ('F', 'B'), -I0 / 2) for j in ('J3', 'J5')]),
        ('H1 ARM_L_N J4 -> NT1.1', ['ARM_L_N'], [('J4', stifte('J4'), ('F', 'B'), I0 / 2)], [('NT1', nt_streifen('NT1', '1'), alle, -I0 / 2)]),
        ('H2 ARM_R_N J6 -> NT2.1', ['ARM_R_N'], [('J6', stifte('J6'), ('F', 'B'), I0 / 2)], [('NT2', nt_streifen('NT2', '1'), alle, -I0 / 2)]),
        ('I BATT_N NT1.2,NT2.2 -> J2', ['BATT_N'], [('NT1', nt_streifen('NT1', '2'), alle, I0 / 2), ('NT2', nt_streifen('NT2', '2'), alle, I0 / 2)],
         [('J2', stifte('J2'), ('F', 'I2', 'B'), -I0)]),
    ]


def main():
    I0 = 50.0
    erg = []
    for name, netze, quellen, senken in abschnitte(I0):
        t0 = time.time()
        m = Modell(netze)
        strom, leer = {}, []
        for tn, zellen, lagen, i in quellen + senken:
            if m.anschluss(tn, zellen, lagen) == 0:
                leer.append(tn)
            strom[tn] = i
        V, P, getrennt = m.loese(strom, senken[0][0])
        iin = sum(i for _, _, _, i in quellen)
        info = {'abschnitt': name, 'strom_a': iin, 'widerstand_uohm': round(P / iin**2 * 1e6, 1), 'verlust_w': round(P, 3),
                'vias': m.nvia, 'pad_bohrungen_klein': m.npad, 'zellen': {ln: int((m.idx[ln] >= 0).sum()) for ln in m.layers},
                'anschluss_ohne_zellen': leer, 'anschluss_getrennt': getrennt,
                'spannung_mv': {tn: round(float(V[m.term[tn]]) * 1e3, 3) for tn in strom}}
        for ln in m.layers:
            J = m.stromdichte(ln)
            jj = J[m.idx[ln] >= 0]
            yx = np.unravel_index(np.argmax(J), J.shape)
            info['stromdichte_' + ln] = {'max': round(float(J.max()), 1), 'p999': round(float(np.percentile(jj, 99.9)), 1),
                                         'p99': round(float(np.percentile(jj, 99)), 1),
                                         'ort_mm': [round((yx[1] + 0.5) * CELL, 1), round((yx[0] + 0.5) * CELL, 1)]}
        erg.append(info)
        print(f"{name:34s} R = {info['widerstand_uohm']:7.1f} µΩ  P = {info['verlust_w']:.3f} W bei {iin:.0f} A  Vias {m.nvia}"
              f"  {time.time() - t0:.0f} s" + (f'  LEER {leer}' if leer else '') + (f'  GETRENNT {getrennt}' if getrennt else ''), flush=True)
    summe = round(sum(e['verlust_w'] for e in erg), 3)
    print('Summe:', summe, 'W')
    json.dump({'modell': 'wie Gegenprüfung' if ALT else 'mit kleinen Pad-Bohrungen', 'zelle_mm': CELL, 'temperatur_c': 20,
               'gesamtstrom_a': I0, 'summe_verlust_w': summe, 'abschnitte': erg}, open(AUS, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
