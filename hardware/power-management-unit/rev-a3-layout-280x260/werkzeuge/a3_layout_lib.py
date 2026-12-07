#!/usr/bin/env python3
"""Werkzeug zum Zeichnen der A3-Leiterplatte mit pcbnew (KiCad 10).

Aufruf nur mit /usr/bin/python3 (dort liegt pcbnew).

  Platine(kicad_ordner)            Leiterplatte laden
  .add_fp(...)                     neues Bauteil aus der Projektbibliothek setzen (Footprint wird bei Bedarf
                                   aus der KiCad-Standardbibliothek in libraries/ kopiert)
  .track(netz, punkte, breite, lage), .via(netz, x, y, d, bohrung)
  .route(netz, start, ziel, ...)   kurzer Wegsucher auf einem 0,1-mm-Raster (A*), begrenzt durch max_knoten
  .del_tracks(bedingung)           Bahnen/Vias entfernen
  .fill()                          alle Zonen neu füllen
  .save()

Der Wegsucher ist bewusst einfach: Er kennt Bahnen, Pads, Vias, Zonen und den Platinenrand, aber keine
Sonderregeln. Maßgeblich bleibt die KiCad-Prüfung (a3_pruefen.py). Jeder Aufruf ist durch max_knoten begrenzt;
es gibt keine Wiederholungsschleife.
"""
import heapq
import math
import os
import shutil

import numpy as np
import pcbnew
from PIL import Image, ImageDraw

LAY = {'F': pcbnew.F_Cu, 'In1': pcbnew.In1_Cu, 'In2': pcbnew.In2_Cu, 'B': pcbnew.B_Cu}
LNAME = {v: k for k, v in LAY.items()}
STD = '/usr/share/kicad/footprints'
PCB = 'HomeMy_PMU_RevA.kicad_pcb'
ROOT_UUID = 'b1479d06-bf48-57a0-93b4-20b5002f34bc'


def MM(v):
    return pcbnew.FromMM(float(v))


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def mm(v):
    return v / 1e6


class Platine:
    def __init__(self, kicad_dir):
        self.dir = kicad_dir
        self.path = os.path.join(kicad_dir, PCB)
        self.b = pcbnew.LoadBoard(self.path)
        self.log = []
        bb = self.b.GetBoardEdgesBoundingBox()
        self.x0, self.y0, self.x1, self.y1 = mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())

    # ---------- Grundfunktionen ----------
    def net(self, name):
        n = self.b.FindNet(name)
        if n is None:
            n = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(n)
        return n

    def fp(self, ref):
        f = self.b.FindFootprintByReference(ref)
        if f is None:
            raise KeyError(ref)
        return f

    def pad(self, ref, num):
        for p in self.fp(ref).Pads():
            if p.GetNumber() == str(num):
                return p
        raise KeyError(f'{ref}.{num}')

    def pp(self, ref, num):
        p = self.pad(ref, num).GetPosition()
        return (round(mm(p.x), 4), round(mm(p.y), 4))

    def add_fp(self, lib, name, ref, value, x, y, rot=0, back=False, nets=None, fields=None, sheet_uuid=None,
               sym_uuid=None, dnp=False, ref_at=None, ref_size=0.8):
        """Bauteil setzen. nets: {padnummer: netzname}. ref_at: Lage des Referenztexts relativ zur Bauteilmitte."""
        dst = os.path.join(self.dir, 'libraries', lib + '.pretty')
        if not os.path.exists(os.path.join(dst, name + '.kicad_mod')):
            os.makedirs(dst, exist_ok=True)
            shutil.copy(os.path.join(STD, lib + '.pretty', name + '.kicad_mod'), dst)
            self._ensure_lib(lib)
            self.log.append(f'Footprint {lib}:{name} in libraries/ übernommen')
        f = pcbnew.FootprintLoad(dst, name)
        f.SetFPID(pcbnew.LIB_ID(lib, name))
        f.SetReference(ref)
        f.SetValue(value)
        f.Value().SetVisible(False)
        self.b.Add(f)
        f.SetPosition(V(x, y))
        if back:
            f.Flip(V(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(rot)
        for k, v in (fields or {}).items():
            f.SetField(k, v)
            fld = f.GetField(k)
            if fld is not None:
                fld.SetVisible(False)
        if sheet_uuid and sym_uuid:
            f.SetPath(pcbnew.KIID_PATH(f'/{ROOT_UUID}/{sheet_uuid}/{sym_uuid}'))
        if dnp:
            f.SetDNP(True)
        for p in f.Pads():
            n = (nets or {}).get(p.GetNumber())
            if n:
                p.SetNet(self.net(n))
        t = f.Reference()
        t.SetTextSize(pcbnew.VECTOR2I(MM(ref_size), MM(ref_size)))
        t.SetTextThickness(MM(0.12 if ref_size < 1 else 0.15))
        if ref_at is not None:
            t.SetPosition(V(x + ref_at[0], y + ref_at[1]))
        self.log.append(f'{ref} {lib}:{name} bei ({x}, {y}) {rot}° {"B" if back else "F"}')
        return f

    def _ensure_lib(self, lib):
        p = os.path.join(self.dir, 'fp-lib-table')
        s = open(p, encoding='utf-8').read()
        if f'(name "{lib}")' in s:
            return
        entry = (f'\n(lib (name "{lib}") (type "KiCad") (uri "${{KIPRJMOD}}/libraries/{lib}.pretty") (options "") '
                 f'(descr "Project-vendored footprint"))')
        s = s.rstrip()
        assert s.endswith(')')
        open(p, 'w', encoding='utf-8').write(s[:-1] + entry + ')')

    def track(self, net, pts, w=0.2, layer='F'):
        n = self.net(net)
        out = []
        for a, b in zip(pts, pts[1:]):
            if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
                continue
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(V(*a))
            t.SetEnd(V(*b))
            t.SetWidth(MM(w))
            t.SetLayer(LAY[layer])
            t.SetNet(n)
            self.b.Add(t)
            out.append(t)
        return out

    def via(self, net, x, y, d=0.6, drill=0.3):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(V(x, y))
        v.SetWidth(pcbnew.F_Cu, MM(d))
        v.SetDrill(MM(drill))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(self.net(net))
        self.b.Add(v)
        return v

    def del_tracks(self, pred):
        gone = [t for t in self.b.GetTracks() if pred(t)]
        for t in gone:
            self.b.Remove(t)
        return len(gone)

    def tracks_of(self, net):
        return [t for t in self.b.GetTracks() if t.GetNetname() == net]

    def fill(self):
        filler = pcbnew.ZONE_FILLER(self.b)
        filler.Fill(self.b.Zones())

    def save(self, path=None):
        pcbnew.SaveBoard(path or self.path, self.b)

    # ---------- Hindernisraster ----------
    def _raster(self, win, res, own, layer, grow, hard_zone, grow_hole=None):
        """Sperrbild einer Lage: True = Mittellinie einer Bahn (halbe Breite + Abstand = grow) darf hier nicht liegen."""
        x0, y0, x1, y1 = win
        W, H = int(round((x1 - x0) / res)) + 1, int(round((y1 - y0) / res)) + 1
        img = Image.new('1', (W, H), 0)
        d = ImageDraw.Draw(img)
        lid = LAY[layer]

        def px(x, y):
            return ((x - x0) / res, (y - y0) / res)

        box = pcbnew.BOX2I(V(x0 - 3, y0 - 3), pcbnew.VECTOR2I(MM(x1 - x0 + 6), MM(y1 - y0 + 6)))

        def poly(ps):
            for i in range(ps.OutlineCount()):
                o = ps.Outline(i)
                pts = [px(mm(o.CPoint(k).x), mm(o.CPoint(k).y)) for k in range(o.PointCount())]
                if len(pts) >= 3:
                    d.polygon(pts, fill=1)

        for t in self.b.GetTracks():
            if t.GetNetname() == own or not t.GetBoundingBox().Intersects(box):
                continue
            if t.GetClass() == 'PCB_VIA':
                c = px(mm(t.GetPosition().x), mm(t.GetPosition().y))
                r = (mm(t.GetWidth(pcbnew.F_Cu)) / 2 + grow) / res
                d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=1)
                continue
            if t.GetLayer() != lid:
                continue
            a, b = px(mm(t.GetStart().x), mm(t.GetStart().y)), px(mm(t.GetEnd().x), mm(t.GetEnd().y))
            w = (mm(t.GetWidth()) + 2 * grow) / res
            d.line([a, b], fill=1, width=max(1, int(math.ceil(w))))
            r = w / 2
            for q in (a, b):
                d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=1)
        gh = grow if grow_hole is None else grow_hole
        for f in self.b.GetFootprints():
            if not f.GetBoundingBox(False).Intersects(box):
                continue
            for p in f.Pads():
                if p.GetNetname() == own and own:
                    continue
                if p.IsOnLayer(lid):
                    ps = pcbnew.SHAPE_POLY_SET()
                    p.TransformShapeToPolygon(ps, lid, MM(grow), MM(0.01), pcbnew.ERROR_OUTSIDE)
                    poly(ps)
                if p.GetDrillSize().x > 0:
                    c = px(mm(p.GetPosition().x), mm(p.GetPosition().y))
                    r = (mm(max(p.GetDrillSize().x, p.GetDrillSize().y)) / 2 + gh) / res
                    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=1)
        for z in self.b.Zones():
            if not z.IsOnLayer(lid) or not z.GetBoundingBox().Intersects(box):
                continue
            if z.GetIsRuleArea():
                if z.GetDoNotAllowTracks():
                    poly(z.Outline())
                continue
            if z.GetNetname() == own:
                continue
            if hard_zone(z, layer):
                ps = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(lid))
                ps.Inflate(MM(grow), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.02))
                poly(ps)
        # Zeichnungen auf Kupfer (z. B. Text) und Rand
        for dr in self.b.GetDrawings():
            if dr.GetLayer() == lid and dr.GetBoundingBox().Intersects(box):
                bb = dr.GetBoundingBox()
                a, b = px(mm(bb.GetX()) - grow, mm(bb.GetY()) - grow), px(mm(bb.GetRight()) + grow, mm(bb.GetBottom()) + grow)
                d.rectangle([a, b], fill=1)
        arr = np.array(img, dtype=bool)
        # Platinenrand: 0,5 mm kupferfrei
        e = 0.5 + grow
        xs = x0 + np.arange(W) * res
        ys = y0 + np.arange(H) * res
        arr[:, (xs < self.x0 + e) | (xs > self.x1 - e)] = True
        arr[(ys < self.y0 + e) | (ys > self.y1 - e), :] = True
        return arr

    def _soft(self, win, res, own, layer):
        """Kostenbild: Flächen fremder Netze, die durchquert werden dürfen (Bahn schneidet einen Schlitz)."""
        x0, y0, x1, y1 = win
        W, H = int(round((x1 - x0) / res)) + 1, int(round((y1 - y0) / res)) + 1
        img = Image.new('1', (W, H), 0)
        d = ImageDraw.Draw(img)
        lid = LAY[layer]
        box = pcbnew.BOX2I(V(x0, y0), pcbnew.VECTOR2I(MM(x1 - x0), MM(y1 - y0)))
        for z in self.b.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(lid) or z.GetNetname() == own or not z.GetBoundingBox().Intersects(box):
                continue
            ps = z.GetFilledPolysList(lid)
            for i in range(ps.OutlineCount()):
                o = ps.Outline(i)
                pts = [((mm(o.CPoint(k).x) - x0) / res, (mm(o.CPoint(k).y) - y0) / res) for k in range(o.PointCount())]
                if len(pts) >= 3:
                    d.polygon(pts, fill=1)
        return np.array(img, dtype=bool)

    # ---------- Wegsucher ----------
    PLANES = {('In1', 'LOGIC_GND'), ('In2', 'BATT_N'), ('In2', 'V3V3'), ('B', 'LOGIC_GND')}

    def route(self, net, start, goal, layers=('F', 'B'), w=0.2, clr=0.22, res=0.1, margin=12.0, via=(0.6, 0.3),
              via_cost=60.0, layer_cost=None, soft_cost=1.6, max_nodes=3_000_000, window=None, commit=True,
              allow_zone=None):
        """Verbindung von start nach goal suchen und als Bahnen/Vias anlegen.

        start, goal: (x, y, lage). Rückgabe: Liste der Wegpunkte [(x, y, lage), …] oder None.
        Flächen in PLANES (und allow_zone) dürfen durchquert werden (Mehrkosten soft_cost), alle anderen Flächen
        fremder Netze sind Hindernisse.
        """
        layers = list(layers)
        for pnt in (start, goal):
            if pnt[2] not in layers:
                layers.append(pnt[2])
        lc = {'F': 1.0, 'B': 1.15, 'In1': 1.6, 'In2': 1.6}
        lc.update(layer_cost or {})
        if window is None:
            window = (min(start[0], goal[0]) - margin, min(start[1], goal[1]) - margin,
                      max(start[0], goal[0]) + margin, max(start[1], goal[1]) + margin)
        x0, y0 = max(window[0], self.x0), max(window[1], self.y0)
        x1, y1 = min(window[2], self.x1), min(window[3], self.y1)
        x0, y0 = math.floor(x0 / res) * res, math.floor(y0 / res) * res
        win = (x0, y0, x1, y1)
        allow = set(self.PLANES) | set(allow_zone or ())

        def hard(z, layer):
            return (layer, z.GetNetname()) not in allow

        grow = w / 2 + clr
        blocked = {l: self._raster(win, res, net, l, grow, hard, grow_hole=w / 2 + 0.27) for l in layers}
        soft = {l: self._soft(win, res, net, l) & ~blocked[l] for l in layers}
        vgrow = via[0] / 2 + clr
        vb = None
        for l in ('F', 'In1', 'In2', 'B'):
            r = self._raster(win, res, net, l, vgrow, hard, grow_hole=via[1] / 2 + 0.27)
            vb = r if vb is None else (vb | r)
        H, Wd = vb.shape

        def cell(p):
            return (int(round((p[0] - x0) / res)), int(round((p[1] - y0) / res)))

        sx, sy = cell(start)
        gx, gy = cell(goal)
        li = {l: i for i, l in enumerate(layers)}
        sl, gl = li[start[2]], li[goal[2]]
        # Start- und Zielumgebung freigeben (eigenes Pad)
        for (cx, cy, l) in ((sx, sy, start[2]), (gx, gy, goal[2])):
            blocked[l][max(0, cy - 1):cy + 2, max(0, cx - 1):cx + 2] = False
        cost = [np.where(soft[l], lc[l] * soft_cost, lc[l]).astype(np.float32) for l in layers]
        blk = [blocked[l] for l in layers]
        mincost = min(lc[l] for l in layers)
        D2 = math.sqrt(2)

        def h(x, y):
            dx, dy = abs(x - gx), abs(y - gy)
            return mincost * (max(dx, dy) + (D2 - 1) * min(dx, dy))

        startk = (sl, sx, sy)
        best = {startk: 0.0}
        prev = {}
        pq = [(h(sx, sy), 0.0, startk)]
        nodes = 0
        moves = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, D2), (1, -1, D2), (-1, 1, D2), (-1, -1, D2)]
        found = None
        while pq:
            f, g, k = heapq.heappop(pq)
            if g > best.get(k, 1e18):
                continue
            l, x, y = k
            if x == gx and y == gy and l == gl:
                found = k
                break
            nodes += 1
            if nodes > max_nodes:
                break
            b = blk[l]
            c = cost[l]
            for dx, dy, dl in moves:
                nx, ny = x + dx, y + dy
                if nx < 0 or ny < 0 or nx >= Wd or ny >= H or b[ny, nx]:
                    continue
                if dx and dy and (b[y, nx] or b[ny, x]):
                    continue
                ng = g + dl * float(c[ny, nx])
                nk = (l, nx, ny)
                if ng < best.get(nk, 1e18):
                    best[nk] = ng
                    prev[nk] = k
                    heapq.heappush(pq, (ng + h(nx, ny), ng, nk))
            if not vb[y, x]:
                for l2 in range(len(layers)):
                    if l2 == l or blk[l2][y, x]:
                        continue
                    ng = g + via_cost
                    nk = (l2, x, y)
                    if ng < best.get(nk, 1e18):
                        best[nk] = ng
                        prev[nk] = k
                        heapq.heappush(pq, (ng + h(x, y), ng, nk))
        if found is None:
            self.log.append(f'ROUTE {net}: kein Weg ({nodes} Knoten)')
            return None
        path = [found]
        while path[-1] in prev:
            path.append(prev[path[-1]])
        path.reverse()
        pts = [(round(x0 + x * res, 4), round(y0 + y * res, 4), layers[l]) for l, x, y in path]
        pts[0] = (start[0], start[1], start[2]) if abs(pts[0][0] - start[0]) < res and abs(pts[0][1] - start[1]) < res else pts[0]
        # Ecken zusammenfassen
        out = [pts[0]]
        for i in range(1, len(pts) - 1):
            a, b, c = out[-1], pts[i], pts[i + 1]
            if b[2] != a[2] or b[2] != c[2]:
                out.append(b)
                continue
            d1 = (round(b[0] - pts[i - 1][0], 4), round(b[1] - pts[i - 1][1], 4))
            d2 = (round(c[0] - b[0], 4), round(c[1] - b[1], 4))
            if d1 != d2:
                out.append(b)
        out.append(pts[-1])
        # exakte Endpunkte anhängen (Pads liegen selten genau auf dem Raster)
        if (out[0][0], out[0][1]) != (start[0], start[1]):
            out.insert(0, (start[0], start[1], start[2]))
        if (out[-1][0], out[-1][1]) != (goal[0], goal[1]):
            out.append((goal[0], goal[1], goal[2]))
        if commit:
            self.commit_path(net, out, w, via)
        length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(out, out[1:]))
        nv = sum(1 for a, b in zip(out, out[1:]) if a[2] != b[2])
        self.log.append(f'ROUTE {net}: {length:.1f} mm, {nv} Vias, {nodes} Knoten')
        return out

    def commit_path(self, net, pts, w=0.2, via=(0.6, 0.3)):
        seg = [pts[0]]
        for p in pts[1:]:
            if p[2] != seg[-1][2]:
                if len(seg) > 1:
                    self.track(net, [(q[0], q[1]) for q in seg], w, seg[0][2])
                self.via(net, p[0], p[1], via[0], via[1])
                seg = [p]
            else:
                seg.append(p)
        if len(seg) > 1:
            self.track(net, [(q[0], q[1]) for q in seg], w, seg[0][2])

    # ---------- Hilfen ----------
    def free_rect(self, x, y, w, h, layers=('F',), clr=0.25, own=''):
        """True, wenn im Rechteck (Mitte x, y) auf den Lagen kein fremdes Kupfer, Pad oder Bauteilumriss liegt."""
        win = (x - w / 2 - 1, y - h / 2 - 1, x + w / 2 + 1, y + h / 2 + 1)
        res = 0.05
        for l in layers:
            r = self._raster(win, res, own, l, clr, lambda z, layer: True)
            i0, j0 = int(round(1 / res)), int(round(1 / res))
            sub = r[j0:j0 + int(round(h / res)) + 1, i0:i0 + int(round(w / res)) + 1]
            if sub.any():
                return False
        return True

    def courtyard_hits(self, x, y, w, h, back=False):
        """Referenzen der Bauteile, deren Umriss (Courtyard) das Rechteck schneidet."""
        box = pcbnew.BOX2I(V(x - w / 2, y - h / 2), pcbnew.VECTOR2I(MM(w), MM(h)))
        hits = []
        for f in self.b.GetFootprints():
            if (f.GetLayer() == pcbnew.B_Cu) != back:
                continue
            cy = f.GetCourtyard(pcbnew.B_CrtYd if back else pcbnew.F_CrtYd)
            if cy.OutlineCount() and cy.BBox().Intersects(box):
                hits.append(f.GetReference())
        return hits

    def find_free(self, cx, cy, w, h, rmax=8.0, back=False, clr=0.25, zones_block=True, step=0.1, both=True,
                  inner=False, own=''):
        """Nächstgelegenen freien Bestückplatz suchen.

        Gesucht wird ein Rechteck w × h (oder gedreht h × w), in dem auf der Bestückseite kein Kupfer, kein Via
        und kein fremder Bauteilumriss liegt. Rückgabe: (x, y, gedreht, abstand) oder None.
        """
        res = step
        m = rmax + max(w, h)
        win = (cx - m, cy - m, cx + m, cy + m)
        layer = 'B' if back else 'F'
        blk = self._raster(win, res, own, layer, clr, (lambda z, l: True) if zones_block else (lambda z, l: False))
        if inner:
            for l in ('In1', 'In2', 'F' if back else 'B'):
                blk |= self._raster(win, res, own, l, clr, lambda z, l2: False)
        H, W = blk.shape
        img = Image.fromarray(blk.astype(np.uint8) * 255).convert('1')
        d = ImageDraw.Draw(img)
        box = pcbnew.BOX2I(V(win[0], win[1]), pcbnew.VECTOR2I(MM(2 * m), MM(2 * m)))
        for f in self.b.GetFootprints():
            if (f.GetLayer() == pcbnew.B_Cu) != back or not f.GetBoundingBox(False).Intersects(box):
                continue
            cyd = f.GetCourtyard(pcbnew.B_CrtYd if back else pcbnew.F_CrtYd)
            for i in range(cyd.OutlineCount()):
                o = cyd.Outline(i)
                pts = [((mm(o.CPoint(k).x) - win[0]) / res, (mm(o.CPoint(k).y) - win[1]) / res) for k in range(o.PointCount())]
                if len(pts) >= 3:
                    d.polygon(pts, fill=1, outline=1)
        silk = pcbnew.B_SilkS if back else pcbnew.F_SilkS
        for f in self.b.GetFootprints():
            if not f.GetBoundingBox(True).Intersects(box):
                continue
            for t in f.GetFields():
                if t.GetLayer() == silk and t.IsVisible():
                    bb = t.GetBoundingBox()
                    d.rectangle([((mm(bb.GetX()) - win[0]) / res, (mm(bb.GetY()) - win[1]) / res),
                                 ((mm(bb.GetRight()) - win[0]) / res, (mm(bb.GetBottom()) - win[1]) / res)], fill=1)
        blk = np.array(img, dtype=bool)
        ii = np.zeros((H + 1, W + 1), dtype=np.int32)
        ii[1:, 1:] = np.cumsum(np.cumsum(blk.astype(np.int32), axis=0), axis=1)
        best = None
        for rot, (ww, hh) in enumerate(((w, h), (h, w)) if both else ((w, h),)):
            nw, nh = int(math.ceil(ww / res)), int(math.ceil(hh / res))
            if nw >= W or nh >= H:
                continue
            s = ii[nh:, nw:] - ii[:-nh, nw:] - ii[nh:, :-nw] + ii[:-nh, :-nw]
            ys, xs = np.nonzero(s == 0)
            if len(xs) == 0:
                continue
            px = win[0] + (xs + nw / 2) * res
            py = win[1] + (ys + nh / 2) * res
            dist = np.hypot(px - cx, py - cy)
            i = int(np.argmin(dist))
            if dist[i] <= rmax and (best is None or dist[i] < best[3]):
                best = (round(float(px[i]), 2), round(float(py[i]), 2), bool(rot), round(float(dist[i]), 2))
        return best

    def _silk_raster(self, win, res, back, skip_ref=None, grow=0.15):
        """Sperrbild für Beschriftung: offene Pads, vorhandener Bestückungsdruck, Bohrungen, Rand."""
        x0, y0, x1, y1 = win
        W, H = int(round((x1 - x0) / res)) + 1, int(round((y1 - y0) / res)) + 1
        img = Image.new('1', (W, H), 0)
        d = ImageDraw.Draw(img)
        cu = pcbnew.B_Cu if back else pcbnew.F_Cu
        silk = pcbnew.B_SilkS if back else pcbnew.F_SilkS
        box = pcbnew.BOX2I(V(x0 - 2, y0 - 2), pcbnew.VECTOR2I(MM(x1 - x0 + 4), MM(y1 - y0 + 4)))

        def rect(bb, g=grow):
            d.rectangle([((mm(bb.GetX()) - g - x0) / res, (mm(bb.GetY()) - g - y0) / res),
                         ((mm(bb.GetRight()) + g - x0) / res, (mm(bb.GetBottom()) + g - y0) / res)], fill=1)

        for f in self.b.GetFootprints():
            if not f.GetBoundingBox(True).Intersects(box):
                continue
            for p in f.Pads():
                if p.IsOnLayer(cu) or p.GetDrillSize().x > 0:
                    rect(p.GetBoundingBox(), grow + 0.1)
            for g in f.GraphicalItems():
                if g.GetLayer() == silk:
                    rect(g.GetBoundingBox())
            for t in f.GetFields():
                if t.GetLayer() == silk and t.IsVisible() and not (skip_ref and f.GetReference() == skip_ref and t.GetName() == 'Reference'):
                    rect(t.GetBoundingBox())
        for dr in self.b.GetDrawings():
            if dr.GetLayer() == silk and dr.GetBoundingBox().Intersects(box):
                rect(dr.GetBoundingBox())
        for t in self.b.GetTracks():
            if t.GetClass() == 'PCB_VIA' and t.GetBoundingBox().Intersects(box):
                pass  # Vias sind mit Lötstopplack abgedeckt
        arr = np.array(img, dtype=bool)
        xs = x0 + np.arange(W) * res
        ys = y0 + np.arange(H) * res
        arr[:, (xs < self.x0 + 0.6) | (xs > self.x1 - 0.6)] = True
        arr[(ys < self.y0 + 0.6) | (ys > self.y1 - 0.6), :] = True
        return arr

    def place_ref(self, ref, rmax=7.0, size=0.8):
        """Referenztext des Bauteils an die nächste freie Stelle im Bestückungsdruck setzen."""
        f = self.fp(ref)
        back = f.GetLayer() == pcbnew.B_Cu
        t = f.Reference()
        t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        t.SetTextThickness(MM(0.12 if size < 1 else 0.15))
        t.SetTextAngleDegrees(0)
        t.SetVisible(True)
        w, h = len(ref) * size * 0.95 + 0.3, size * 1.35 + 0.2
        cx, cy = mm(f.GetPosition().x), mm(f.GetPosition().y)
        res = 0.1
        m = rmax + w
        win = (cx - m, cy - m, cx + m, cy + m)
        blk = self._silk_raster(win, res, back, skip_ref=ref)
        # Umrisse fremder Bauteile meiden (Text wäre nach dem Bestücken verdeckt)
        img = Image.fromarray(blk.astype(np.uint8) * 255).convert('1')
        d = ImageDraw.Draw(img)
        box = pcbnew.BOX2I(V(win[0], win[1]), pcbnew.VECTOR2I(MM(2 * m), MM(2 * m)))
        for g in self.b.GetFootprints():
            if (g.GetLayer() == pcbnew.B_Cu) != back or not g.GetBoundingBox(False).Intersects(box):
                continue
            cyd = g.GetCourtyard(pcbnew.B_CrtYd if back else pcbnew.F_CrtYd)
            for i in range(cyd.OutlineCount()):
                o = cyd.Outline(i)
                pts = [((mm(o.CPoint(k).x) - win[0]) / res, (mm(o.CPoint(k).y) - win[1]) / res) for k in range(o.PointCount())]
                if len(pts) >= 3:
                    d.polygon(pts, fill=1, outline=1)
        blk = np.array(img, dtype=bool)
        H, W = blk.shape
        ii = np.zeros((H + 1, W + 1), dtype=np.int32)
        ii[1:, 1:] = np.cumsum(np.cumsum(blk.astype(np.int32), axis=0), axis=1)
        best = None
        for rot, (ww, hh) in enumerate(((w, h), (h, w))):
            nw, nh = int(math.ceil(ww / res)), int(math.ceil(hh / res))
            s = ii[nh:, nw:] - ii[:-nh, nw:] - ii[nh:, :-nw] + ii[:-nh, :-nw]
            ys, xs = np.nonzero(s == 0)
            if len(xs) == 0:
                continue
            px = win[0] + (xs + nw / 2) * res
            py = win[1] + (ys + nh / 2) * res
            dist = np.hypot(px - cx, py - cy) + (0.6 if rot else 0.0)
            i = int(np.argmin(dist))
            if dist[i] <= rmax and (best is None or dist[i] < best[3]):
                best = (float(px[i]), float(py[i]), rot, float(dist[i]))
        if best is None:
            t.SetVisible(False)
            self.log.append(f'{ref}: kein Platz für die Beschriftung, Text ausgeblendet')
            return None
        t.SetPosition(V(best[0], best[1]))
        ang = 90 if best[2] else 0
        if back:
            t.SetMirrored(True)
        t.SetTextAngleDegrees(ang)
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        return best
