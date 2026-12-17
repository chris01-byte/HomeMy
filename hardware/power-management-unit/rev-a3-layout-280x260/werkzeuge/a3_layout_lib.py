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
        self._trash = []
        self._outl = {}
        bb = self.b.GetBoardEdgesBoundingBox()
        self.x0, self.y0, self.x1, self.y1 = mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())

    # ---------- Grundfunktionen ----------
    pad_zuschlag = None      # optional: Funktion (pad, eigenes Netz, Lage) -> zusätzlicher Abstand in mm im Sperrbild

    def rm(self, obj):
        """Element von der Platine nehmen. Das Python-Objekt bleibt bis zum Programmende erhalten: wird es vorher
        freigegeben, liefert pcbnew danach keine Bahnliste mehr (Fehler in der Python-Anbindung von KiCad 10)."""
        g = obj.GetParentGroup() if hasattr(obj, 'GetParentGroup') else None
        if g is not None:
            g.RemoveItem(obj)
        self.b.Remove(obj)
        self._trash.append(obj)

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
            self.rm(t)
        return len(gone)

    def tracks_of(self, net):
        return [t for t in self.b.GetTracks() if t.GetNetname() == net]

    def fill(self):
        filler = pcbnew.ZONE_FILLER(self.b)
        filler.Fill(self.b.Zones())
        self._outl = {}

    def save(self, path=None):
        """Leiterplatte speichern. pcbnew schreibt dabei auch die Projektdatei neu (nur andere Formatierung); sie wird
        deshalb unverändert zurückgeschrieben, damit Netzklassen und Regeln nachweislich dieselben bleiben."""
        ziel = path or self.path
        pro = os.path.splitext(ziel)[0] + '.kicad_pro'
        alt = open(pro, 'rb').read() if os.path.exists(pro) else None
        pcbnew.SaveBoard(ziel, self.b)
        if alt is not None:
            with open(pro, 'wb') as fh:
                fh.write(alt)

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
                    extra = self.pad_zuschlag(p, own, layer) if self.pad_zuschlag else 0.0
                    ps = pcbnew.SHAPE_POLY_SET()
                    p.TransformShapeToPolygon(ps, lid, MM(grow + extra), MM(0.01), pcbnew.ERROR_OUTSIDE)
                    poly(ps)
                if p.GetDrillSize().x > 0:
                    c = px(mm(p.GetPosition().x), mm(p.GetPosition().y))
                    r = (mm(max(p.GetDrillSize().x, p.GetDrillSize().y)) / 2 + gh) / res
                    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=1)
        fpz = [z for f in self.b.GetFootprints() for z in f.Zones()]
        for z in list(self.b.Zones()) + fpz:
            if not z.IsOnLayer(lid) or not z.GetBoundingBox().Intersects(box):
                continue
            if z.GetIsRuleArea():
                if z.GetDoNotAllowTracks() or z.GetDoNotAllowVias():
                    ps = pcbnew.SHAPE_POLY_SET(z.Outline())
                    ps.Inflate(MM(grow), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.02))
                    poly(ps)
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
              allow_zone=None, via_any=False):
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
        vgrow = via[0] / 2 + clr + 0.2 * res      # kleiner Zuschlag; jedes Via wird unten exakt nachgeprüft
        vb = None
        vhard = (lambda z, layer: False) if via_any else hard   # via_any: ein Via darf jede Fläche durchstoßen
        for l in ('F', 'In1', 'In2', 'B'):
            r = self._raster(win, res, net, l, vgrow, vhard, grow_hole=via[1] / 2 + 0.27)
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

        def suche():
            startk = (sl, sx, sy)
            best = {startk: 0.0}
            prev = {}
            pq = [(h(sx, sy), 0.0, startk)]
            nodes = 0
            done = set()
            moves = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, D2), (1, -1, D2), (-1, 1, D2), (-1, -1, D2)]
            found = None
            while pq:
                f, g, k = heapq.heappop(pq)
                if g > best.get(k, 1e18):
                    continue
                l, x, y = k
                pk = prev.get(k)
                if pk is not None and pk[0] != l and not vok(x0 + x * res, y0 + y * res):
                    # Via hier hält den Abstand nicht exakt ein. Der Punkt bleibt über eine Bahn derselben Lage
                    # erreichbar: bester bereits bestätigter Nachbar auf dieser Lage.
                    vb[y, x] = True
                    del prev[k]
                    del best[k]
                    alt = None
                    for dx, dy, dl in moves:
                        nb = (l, x - dx, y - dy)
                        if nb in done and not (dx and dy and (blk[l][y, x - dx] or blk[l][y - dy, x])):
                            ng = best[nb] + dl * float(cost[l][y, x])
                            if alt is None or ng < alt[0]:
                                alt = (ng, nb)
                    if alt is not None:
                        best[k] = alt[0]
                        prev[k] = alt[1]
                        heapq.heappush(pq, (alt[0] + h(x, y), alt[0], k))
                    continue
                done.add(k)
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
            return found, prev, nodes

        vok = self.via_checker(net, win, via[0], 0.2, via[1])
        found, prev, nodes = suche()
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

    def own_via_near(self, net, x, y, r=0.6):
        """Nächstes Via desselben Netzes im Umkreis r oder None."""
        best = None
        for t in self.b.GetTracks():
            if t.GetClass() == 'PCB_VIA' and t.GetNetname() == net:
                d = math.hypot(mm(t.GetPosition().x) - x, mm(t.GetPosition().y) - y)
                if d < r and (best is None or d < best[0]):
                    best = (d, mm(t.GetPosition().x), mm(t.GetPosition().y))
        return best

    def commit_path(self, net, pts, w=0.2, via=(0.6, 0.3)):
        seg = [pts[0]]
        for p in pts[1:]:
            if p[2] != seg[-1][2]:
                old = self.own_via_near(net, p[0], p[1])
                if old is not None:
                    # kein zweites Via neben ein vorhandenes: beide Lagen laufen auf das vorhandene Via
                    seg.append((old[1], old[2], seg[-1][2]))
                    self.track(net, [(q[0], q[1]) for q in seg], w, seg[0][2])
                    seg = [(old[1], old[2], p[2]), p]
                    continue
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

    def via_clear(self, net, x, y, d, clr=0.2, drill=0.3):
        """Exakte Abstandsprüfung für ein Via (Durchmesser d) bei (x, y) gegen fremde Bahnen, Vias und Pads aller
        Lagen sowie gegen fremde Bohrungen. Zonen bleiben unberücksichtigt (sie weichen beim Neufüllen aus)."""
        need = d / 2 + clr
        box = pcbnew.BOX2I(V(x - need - 3, y - need - 3), pcbnew.VECTOR2I(MM(2 * need + 6), MM(2 * need + 6)))
        for t in self.b.GetTracks():
            if not t.GetBoundingBox().Intersects(box):
                continue
            if t.GetClass() == 'PCB_VIA':
                dd = math.hypot(mm(t.GetPosition().x) - x, mm(t.GetPosition().y) - y)
                if t.GetNetname() == net:
                    if 0.01 < dd < drill + 0.3:        # zwei Bohrungen desselben Netzes zu dicht
                        return False
                    continue
                if dd < need + mm(t.GetWidth(pcbnew.F_Cu)) / 2 - 1e-6:
                    return False
                continue
            if t.GetNetname() == net:
                continue
            a, b = (mm(t.GetStart().x), mm(t.GetStart().y)), (mm(t.GetEnd().x), mm(t.GetEnd().y))
            if self._pt_seg((x, y), a, b) < need + mm(t.GetWidth()) / 2 - 1e-6:
                return False
        for f in self.b.GetFootprints():
            if not f.GetBoundingBox(False).Intersects(box):
                continue
            for q in f.Pads():
                cx, cy = mm(q.GetPosition().x), mm(q.GetPosition().y)
                if q.GetDrillSize().x > 0:
                    if math.hypot(cx - x, cy - y) < drill / 2 + mm(max(q.GetDrillSize().x, q.GetDrillSize().y)) / 2 + 0.3:
                        return False
                if q.GetNetname() == net and net:
                    continue
                if not q.IsOnCopperLayer():             # reine Pastenfenster sind kein Kupfer
                    continue
                bb = q.GetBoundingBox()
                dx = max(mm(bb.GetX()) - x, 0.0, x - mm(bb.GetRight()))
                dy = max(mm(bb.GetY()) - y, 0.0, y - mm(bb.GetBottom()))
                v = q.GetLocalClearance()
                lc = mm(v) if isinstance(v, (int, float)) else 0.0
                if math.hypot(dx, dy) < d / 2 + max(clr, lc) - 1e-6:
                    return False
        return True

    def via_checker(self, net, win, d, clr=0.2, drill=0.3):
        """Wie via_clear, aber für viele Anfragen in einem Fenster: Hindernisse werden einmal eingesammelt."""
        x0, y0, x1, y1 = win
        box = pcbnew.BOX2I(V(x0 - 3, y0 - 3), pcbnew.VECTOR2I(MM(x1 - x0 + 6), MM(y1 - y0 + 6)))
        sa, sb, sw, cc, cr, own, rects, holes = [], [], [], [], [], [], [], []
        for t in self.b.GetTracks():
            if not t.GetBoundingBox().Intersects(box):
                continue
            if t.GetClass() == 'PCB_VIA':
                c = (mm(t.GetPosition().x), mm(t.GetPosition().y))
                if t.GetNetname() == net:
                    own.append(c)
                else:
                    cc.append(c)
                    cr.append(mm(t.GetWidth(pcbnew.F_Cu)) / 2)
            elif t.GetNetname() != net:
                sa.append((mm(t.GetStart().x), mm(t.GetStart().y)))
                sb.append((mm(t.GetEnd().x), mm(t.GetEnd().y)))
                sw.append(mm(t.GetWidth()) / 2)
        for f in self.b.GetFootprints():
            if not f.GetBoundingBox(False).Intersects(box):
                continue
            for q in f.Pads():
                if q.GetDrillSize().x > 0:
                    holes.append((mm(q.GetPosition().x), mm(q.GetPosition().y),
                                  mm(max(q.GetDrillSize().x, q.GetDrillSize().y)) / 2))
                if q.GetNetname() == net and net:
                    continue
                bb = q.GetBoundingBox()
                v = q.GetLocalClearance()
                rects.append((mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()),
                              max(clr, mm(v) if isinstance(v, (int, float)) else 0.0)))
        sa, sb, sw = np.array(sa).reshape(-1, 2), np.array(sb).reshape(-1, 2), np.array(sw)
        cc, cr, own = np.array(cc).reshape(-1, 2), np.array(cr), np.array(own).reshape(-1, 2)
        rects, holes = np.array(rects).reshape(-1, 5), np.array(holes).reshape(-1, 3)
        dseg = sb - sa
        l2 = np.maximum((dseg ** 2).sum(axis=1), 1e-12)
        need = d / 2 + clr
        cache = {}

        def ok(x, y):
            key = (round(x, 3), round(y, 3))
            if key in cache:
                return cache[key]
            r = True
            if len(own):
                dd = np.hypot(own[:, 0] - x, own[:, 1] - y)
                if (dd < 0.6).any():
                    cache[key] = True          # ein eigenes Via liegt so dicht, dass es mitbenutzt wird
                    return True
            if len(sa):
                t = np.clip(((x - sa[:, 0]) * dseg[:, 0] + (y - sa[:, 1]) * dseg[:, 1]) / l2, 0, 1)
                dist = np.hypot(x - sa[:, 0] - t * dseg[:, 0], y - sa[:, 1] - t * dseg[:, 1])
                r = not (dist < need + sw - 1e-6).any()
            if r and len(cc):
                r = not (np.hypot(cc[:, 0] - x, cc[:, 1] - y) < need + cr - 1e-6).any()
            if r and len(holes):
                r = not (np.hypot(holes[:, 0] - x, holes[:, 1] - y) < drill / 2 + holes[:, 2] + 0.3).any()
            if r and len(rects):
                dx = np.maximum(np.maximum(rects[:, 0] - x, x - rects[:, 2]), 0)
                dy = np.maximum(np.maximum(rects[:, 1] - y, y - rects[:, 3]), 0)
                r = not (np.hypot(dx, dy) < d / 2 + rects[:, 4] - 1e-6).any()
            cache[key] = r
            return r
        return ok

    def seg_clear(self, net, a, b, w, layer, clr=0.2):
        """Exakte Abstandsprüfung für ein kurzes gerades Bahnstück a-b (Breite w): hält es zu fremden Bahnen,
        Vias und Pads den Abstand clr? Zonen bleiben unberücksichtigt (sie weichen beim Neufüllen aus)."""
        lid = LAY[layer]
        need = w / 2 + clr
        box = pcbnew.BOX2I(V(min(a[0], b[0]) - 2, min(a[1], b[1]) - 2),
                           pcbnew.VECTOR2I(MM(abs(a[0] - b[0]) + 4), MM(abs(a[1] - b[1]) + 4)))
        for t in self.b.GetTracks():
            if t.GetNetname() == net or not t.GetBoundingBox().Intersects(box):
                continue
            if t.GetClass() == 'PCB_VIA':
                c = (mm(t.GetPosition().x), mm(t.GetPosition().y))
                if self._pt_seg(c, a, b) < need + mm(t.GetWidth(pcbnew.F_Cu)) / 2 - 1e-6:
                    return False
                continue
            if t.GetLayer() != lid:
                continue
            c, d = (mm(t.GetStart().x), mm(t.GetStart().y)), (mm(t.GetEnd().x), mm(t.GetEnd().y))
            if self._seg_seg(a, b, c, d) < need + mm(t.GetWidth()) / 2 - 1e-6:
                return False
        for f in self.b.GetFootprints():
            if not f.GetBoundingBox(False).Intersects(box):
                continue
            for q in f.Pads():
                if q.GetNetname() == net and net:
                    continue
                bb = q.GetBoundingBox()
                r = [(mm(bb.GetX()), mm(bb.GetY())), (mm(bb.GetRight()), mm(bb.GetY())),
                     (mm(bb.GetRight()), mm(bb.GetBottom())), (mm(bb.GetX()), mm(bb.GetBottom()))]
                if q.IsOnLayer(lid):
                    inside = any(r[0][0] <= e[0] <= r[2][0] and r[0][1] <= e[1] <= r[2][1] for e in (a, b))
                    dist = 0.0 if inside else min(self._seg_seg(a, b, r[i], r[(i + 1) % 4]) for i in range(4))
                    if dist < need - 1e-6:
                        return False
                if q.GetDrillSize().x > 0:
                    c = (mm(q.GetPosition().x), mm(q.GetPosition().y))
                    if self._pt_seg(c, a, b) < need + 0.15 + mm(max(q.GetDrillSize().x, q.GetDrillSize().y)) / 2:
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
                  inner=False, own='', count=1):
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
        many = []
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
            if count > 1:
                keep = (dist <= rmax) & (xs % 4 == 0) & (ys % 4 == 0)
                for k in np.argsort(dist[keep])[:count * 10]:
                    many.append((round(float(px[keep][k]), 2), round(float(py[keep][k]), 2), bool(rot), round(float(dist[keep][k]), 2)))
                continue
            i = int(np.argmin(dist))
            if dist[i] <= rmax and (best is None or dist[i] < best[3]):
                best = (round(float(px[i]), 2), round(float(py[i]), 2), bool(rot), round(float(dist[i]), 2))
        if count > 1:
            many.sort(key=lambda c: c[3])
            return many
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

    # ---------- Flächen ----------
    def fill_hit(self, net, x, y, layer, margin=0.0):
        """True, wenn (x, y) auf der Lage in einer gefüllten Fläche des Netzes liegt (mit Randabstand margin)."""
        lid = LAY[layer]
        pts = [(x, y)] if not margin else [(x, y), (x + margin, y), (x - margin, y), (x, y + margin), (x, y - margin)]
        for z in self.b.Zones():
            if z.GetIsRuleArea() or z.GetNetname() != net or not z.IsOnLayer(lid):
                continue
            if all(z.HitTestFilledArea(lid, V(px, py), 0) for px, py in pts):
                return True
        return False

    def fill_main(self, net, x, y, layer, margin=0.0, share=0.3):
        """Wie fill_hit, aber nur in einem großen zusammenhängenden Stück der Fläche (mindestens 200 mm² oder share
        der größten Teilfläche dieses Netzes auf der Lage). Kleine abgeschnittene Inseln zählen nicht."""
        if not self.fill_hit(net, x, y, layer, margin):
            return False
        key = (net, layer)
        if key not in self._outl:
            lid = LAY[layer]
            lst = []
            for z in self.b.Zones():
                if z.GetIsRuleArea() or z.GetNetname() != net or not z.IsOnLayer(lid):
                    continue
                ps = z.GetFilledPolysList(lid)
                for i in range(ps.OutlineCount()):
                    o = ps.Outline(i)
                    lst.append((abs(o.Area()), o, ps))
            self._outl[key] = lst
        lst = self._outl[key]
        amax = max((a for a, _, _ in lst), default=0.0)
        for a, o, _ in lst:
            if o.PointInside(V(x, y)):
                return a >= min(share * amax, 200e12)      # 200 mm² reichen; Inseln sind deutlich kleiner
        return False

    def zone_net_at(self, x, y, layer):
        lid = LAY[layer]
        for z in self.b.Zones():
            if not z.GetIsRuleArea() and z.IsOnLayer(lid) and z.HitTestFilledArea(lid, V(x, y), 0):
                return z.GetNetname()
        return None

    def add_zone(self, net, layer, rect, name, prio=20, clearance=0.25, min_w=0.25):
        """Kleine rechteckige Kupferfläche (massiv angebunden) anlegen. rect = (x0, y0, x1, y1)."""
        z = pcbnew.ZONE(self.b)
        z.SetLayer(LAY[layer])
        z.SetNet(self.net(net))
        z.SetZoneName(name)
        z.SetAssignedPriority(prio)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetLocalClearance(MM(clearance))
        z.SetMinThickness(MM(min_w))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline()
        o.NewOutline()
        x0, y0, x1, y1 = rect
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            o.Append(MM(x), MM(y))
        self.b.Add(z)
        self.log.append(f'Fläche {name} {net} {layer} ({x0:.2f}, {y0:.2f})–({x1:.2f}, {y1:.2f})')
        return z

    def group_add(self, group, items):
        for g in self.b.Groups():
            if g.GetName() == group:
                for it in items:
                    g.AddItem(it)
                return len(items)
        raise KeyError(group)

    # ---------- Netzgraph ----------
    @staticmethod
    def _pt_seg(p, a, b):
        ax, ay, bx, by = a[0], a[1], b[0], b[1]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
        return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)

    @classmethod
    def _seg_seg(cls, a, b, c, d):
        def ccw(p, q, r):
            return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0])
        if ccw(a, b, c) * ccw(a, b, d) < 0 and ccw(c, d, a) * ccw(c, d, b) < 0:
            return 0.0
        return min(cls._pt_seg(a, c, d), cls._pt_seg(b, c, d), cls._pt_seg(c, a, b), cls._pt_seg(d, a, b))

    def netgraph(self, net, window=None, nozone_pads=(), links=True):
        """Elemente eines Netzes (Bahnen, Vias, Pads, Flächen als ein Knoten 'z') und wer wen berührt."""
        items = []

        def inside(x, y):
            return window is None or (window[0] <= x <= window[2] and window[1] <= y <= window[3])

        for t in self.b.GetTracks():
            if t.GetNetname() != net:
                continue
            if t.GetClass() == 'PCB_VIA':
                p = (mm(t.GetPosition().x), mm(t.GetPosition().y))
                if inside(*p):
                    items.append(dict(k='v', o=t, p=p, r=mm(t.GetWidth(pcbnew.F_Cu)) / 2))
            else:
                a, b = (mm(t.GetStart().x), mm(t.GetStart().y)), (mm(t.GetEnd().x), mm(t.GetEnd().y))
                if inside(*a) or inside(*b):
                    items.append(dict(k='t', o=t, a=a, b=b, l=LNAME.get(t.GetLayer()), w=mm(t.GetWidth()),
                                      out=not (inside(*a) and inside(*b))))
        for f in self.b.GetFootprints():
            for p in f.Pads():
                if p.GetNetname() == net:
                    q = (mm(p.GetPosition().x), mm(p.GetPosition().y))
                    if inside(*q):
                        items.append(dict(k='p', o=p, name=f'{f.GetReference()}.{p.GetNumber()}', p=q))
        zi = None
        if any(z.GetNetname() == net and not z.GetIsRuleArea() for z in self.b.Zones()):
            zi = len(items)
            items.append(dict(k='z'))
        xi = None
        if window is not None:
            xi = len(items)
            items.append(dict(k='x'))      # Rest des Netzes außerhalb des Fensters
        n = len(items)
        adj = [set() for _ in range(n)]
        if not links:
            return items, adj

        def touch(u, v):
            return self._touch(u, v)

        for i in range(n):
            if i == xi:
                continue
            if xi is not None and items[i].get('out'):
                adj[i].add(xi)
                adj[xi].add(i)
            for j in range(i + 1, n):
                if i == zi or j == zi or j == xi:
                    continue
                if touch(items[i], items[j]):
                    adj[i].add(j)
                    adj[j].add(i)
        if zi is not None:
            for i, it in enumerate(items):
                if i == xi:
                    continue
                hit = False
                if it['k'] == 'v':
                    hit = any(self.fill_hit(net, it['p'][0], it['p'][1], l) for l in LAY)
                elif it['k'] == 't':
                    hit = self.fill_hit(net, *it['a'], it['l']) or self.fill_hit(net, *it['b'], it['l'])
                elif it['k'] == 'p' and it['name'] not in nozone_pads:
                    hit = any(it['o'].IsOnLayer(LAY[l]) and self.fill_hit(net, it['p'][0], it['p'][1], l) for l in LAY)
                if hit:
                    adj[i].add(zi)
                    adj[zi].add(i)
        return items, adj

    def _touch(self, u, v):
        ku, kv = u['k'], v['k']
        if ku > kv:
            u, v, ku, kv = v, u, kv, ku
        if ku == 't' and kv == 't':
            return u['l'] == v['l'] and self._seg_seg(u['a'], u['b'], v['a'], v['b']) < (u['w'] + v['w']) / 2 - 0.005
        if ku == 't' and kv == 'v':
            return self._pt_seg(v['p'], u['a'], u['b']) < v['r'] + u['w'] / 2 - 0.005
        if ku == 'v' and kv == 'v':
            return math.hypot(u['p'][0] - v['p'][0], u['p'][1] - v['p'][1]) < u['r'] + v['r']
        if ku == 'p' and kv == 't':
            pad = u['o']
            if not pad.IsOnLayer(LAY[v['l']]):
                return False
            acc = MM(v['w'] * 0.4)
            return pad.HitTest(V(*v['a']), acc) or pad.HitTest(V(*v['b']), acc)
        if ku == 'p' and kv == 'v':
            return u['o'].HitTest(V(*v['p']), MM(v['r'] * 0.8))
        return False

    def cut_ok(self, net, new_net, new_pads):
        """Nach einem Schnitt: kein Element von new_net berührt eines von net, und new_pads hängen zusammen."""
        a, adj_a = self.netgraph(new_net)
        pts = [q for u in a if u['k'] in 'tvp' for q in ((u['a'], u['b']) if u['k'] == 't' else (u['p'],))]
        if not pts:
            return False
        win = (min(q[0] for q in pts) - 2, min(q[1] for q in pts) - 2, max(q[0] for q in pts) + 2, max(q[1] for q in pts) + 2)
        b, _ = self.netgraph(net, window=win, links=False)
        for u in a:
            if u['k'] not in 'tvp':
                continue
            for v in b:
                if v['k'] in 'tvp' and self._touch(u, v):
                    return False
        N = [i for i, it in enumerate(a) if it['k'] == 'p' and it['name'] in new_pads]
        if len(N) != len(new_pads):
            return False
        one, _ = self._comp(adj_a, N[:1])
        return set(N) <= one

    @staticmethod
    def _comp(adj, start, removed=()):
        seen = set(start) - set(removed)
        todo = list(seen)
        dist = {i: 0 for i in seen}
        while todo:
            nxt = []
            for i in todo:
                for j in adj[i]:
                    if j not in seen and j not in removed:
                        seen.add(j)
                        dist[j] = dist[i] + 1
                        nxt.append(j)
            todo = nxt
        return seen, dist

    def bridges(self, net, new_pads, window=None):
        """Bahnen/Vias, deren Wegfall die Pads new_pads vom Rest des Netzes trennt, geordnet von new_pads aus."""
        items, adj = self.netgraph(net, window, nozone_pads=new_pads)
        N = [i for i, it in enumerate(items) if it['k'] == 'p' and it['name'] in new_pads]
        if len(N) != len(new_pads):
            raise KeyError(f'{net}: Pads {new_pads} nicht alle gefunden')
        O = {i for i, it in enumerate(items) if (it['k'] == 'p' and it['name'] not in new_pads) or it['k'] in 'zx'}
        base, dist = self._comp(adj, N)
        chain = []
        if base & O:
            for i in sorted(base, key=lambda i: dist[i]):
                if items[i]['k'] in 'tv':
                    c, _ = self._comp(adj, N, (i,))
                    if c & O:
                        continue
                    one, _ = self._comp(adj, N[:1], (i,))      # die neuen Pads müssen unter sich verbunden bleiben
                    if set(N) <= one:
                        chain.append(i)
        return items, adj, chain, N, O

    def _last_bridge(self, items, adj, chain, N, O, base):
        """Letzte Trennstelle, deren Wegfall keinen anderen Anschluss des Netzes abhängt (z. B. ein geteiltes Via
        oder eine Stammbahn, an der noch andere Abzweige hängen)."""
        def parts(removed):
            rest = [i for i in base if i not in removed]
            seen, n = set(), 0
            for i in rest:
                if i in O and i not in seen:
                    c, _ = self._comp(adj, [i], removed)
                    seen |= c
                    n += 1
            return n
        for cand in reversed(chain):
            side, _ = self._comp(adj, N, (cand,))
            if parts(side | {cand}) <= parts(side):
                return cand
        return None

    def strip(self, net, pads, window=None):
        """Alle Bahnen/Vias entfernen, die nur die genannten Pads an das Netz anbinden. Rückgabe: Anzahl."""
        items, adj, chain, N, O = self.bridges(net, pads, window)
        base, _ = self._comp(adj, N)
        if not chain:
            if base & O:
                tv = [i for i in base if items[i]['k'] in 'tv']
                if any(True for i in N for j in adj[i] if items[j]['k'] in 'tv'):
                    raise RuntimeError(f'{net} {pads}: keine eindeutige Trennstelle')
            return 0
        last = self._last_bridge(items, adj, chain, N, O, base)
        if last is None:
            raise RuntimeError(f'{net} {pads}: Trennstelle würde andere Anschlüsse abhängen')
        side, _ = self._comp(adj, N, (last,))
        gone = [items[i]['o'] for i in side | {last} if items[i]['k'] in 'tv']
        for o in gone:
            self.rm(o)
        self.log.append(f'{net}: {len(gone)} Bahnen/Vias an {", ".join(pads)} entfernt')
        return len(gone)

    def detach(self, net, pads, window=None):
        """Den Abzweig zu den genannten Pads an der letzten Trennstelle vom Netz lösen (nur dieses eine Stück
        entfernen, der Rest des Abzweigs bleibt liegen). Rückgabe: offenes Ende des Abzweigs (x, y, lage)."""
        items, adj, chain, N, O = self.bridges(net, pads, window)
        if not chain:
            raise RuntimeError(f'{net} {pads}: kein Abzweig gefunden')
        base, _ = self._comp(adj, N)
        last = self._last_bridge(items, adj, chain, N, O, base)
        if last is None or items[last]['k'] != 't':
            raise RuntimeError(f'{net} {pads}: keine Bahn als Trennstelle')
        side, _ = self._comp(adj, N, (last,))
        it = items[last]
        near = [items[j] for j in adj[last] if j in side]
        a_near = any(self._end_touch(o, it['a'], it) for o in near)
        e = it['a'] if a_near else it['b']
        lay = it['l']
        # liegt am offenen Ende ein Via, kann von jeder Lage aus angeschlossen werden: Oberseite bevorzugen
        if any(o['k'] == 'v' and math.hypot(o['p'][0] - e[0], o['p'][1] - e[1]) < 0.05 for o in near):
            lay = 'F'
        self.rm(it['o'])
        self.log.append(f'{net}: Abzweig zu {", ".join(pads)} bei ({e[0]:.2f}, {e[1]:.2f}) gelöst')
        return (e[0], e[1], lay)

    def rename_rest(self, net, pads, new_net):
        """Alles, was mit den genannten Pads zusammenhängt, auf new_net umbenennen."""
        items, adj = self.netgraph(net)
        N = [i for i, it in enumerate(items) if it['k'] == 'p' and it['name'] in pads]
        if len(N) != len(pads):
            raise KeyError(f'{net}: Pads {pads} nicht alle gefunden')
        side, _ = self._comp(adj, N)
        if any((items[i]['k'] == 'p' and items[i]['name'] not in pads) or items[i]['k'] == 'z' for i in side):
            raise RuntimeError(f'{net}: an {pads} hängen noch andere Pads oder eine Fläche')
        nn = self.net(new_net)
        for i in side:
            if items[i]['k'] in 'tvp':
                o = items[i]['o']
                g = o.GetParentGroup() if items[i]['k'] in 'tv' else None
                if g is not None:
                    g.RemoveItem(o)
                o.SetNet(nn)
        self.log.append(f'{net}: Teil an {", ".join(pads)} heißt jetzt {new_net}')

    def split(self, net, new_pads, new_net, prefer='new', smin=1.2, gap=1.0, window=None, place=None):
        """Netz zwischen new_pads und dem Rest auftrennen.

        place(x, y) -> Ergebnis oder None: wird an Punkten entlang der Trennstrecke gefragt (von new_pads aus, bei
        prefer='old' vom anderen Ende). Am ersten Punkt mit Ergebnis wird eine Lücke geschnitten; die Seite der
        new_pads bekommt das Netz new_net. Rückgabe: (ende_neu, ende_alt, ergebnis) mit Enden als (x, y, lage).
        """
        items, adj, chain, N, O = self.bridges(net, new_pads, window)
        if not chain:
            raise RuntimeError(f'{net}: keine Trennstrecke zwischen {new_pads} und dem Rest')
        _, dist = self._comp(adj, N)
        # Bahnen der Strecke orientieren: Anfang = Seite der new_pads
        samples = []
        for i in chain:
            it = items[i]
            if it['k'] != 't':
                continue
            near, _ = self._comp(adj, N, (i,))
            a_near = any(self._end_touch(items[j], it['a'], it) for j in adj[i] if j in near)
            a, b = (it['a'], it['b']) if a_near else (it['b'], it['a'])
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            k = max(1, int(L / 0.5))
            for s in range(k + 1):
                f = s / k
                samples.append((i, a, b, L, f * L, (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))))
        total = []
        acc, prev_i = 0.0, None
        for smp in samples:
            if smp[0] != prev_i:
                if prev_i is not None:
                    acc += prevL
                prev_i, prevL = smp[0], smp[3]
            total.append(acc + smp[4])
        length = (acc + prevL) if samples else 0.0
        order = range(len(samples)) if prefer == 'new' else range(len(samples) - 1, -1, -1)

        def versuch(idx, res):
            i, a, b, L, s, pt = samples[idx]
            it = items[i]
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            e_new = (a[0] + ux * (s - gap / 2), a[1] + uy * (s - gap / 2))
            e_old = (a[0] + ux * (s + gap / 2), a[1] + uy * (s + gap / 2))
            layer = it['l']
            undo = self._cut(net, new_net, new_pads, items, adj, N, i, a, e_new, e_old, b)
            if not self.cut_ok(net, new_net, new_pads):
                self.uncut(undo)
                del self.log[-1]
                return None
            self.log.append(f'{net}: bei ({pt[0]:.2f}, {pt[1]:.2f}) {layer} getrennt, Seite {", ".join(new_pads)} heißt jetzt {new_net}')
            return (e_new[0], e_new[1], layer), (e_old[0], e_old[1], layer), res, undo

        tries = 0
        for idx in order:
            i, a, b, L, s, pt = samples[idx]
            d_end = total[idx] if prefer == 'new' else length - total[idx]
            if d_end < smin or L < gap + 0.3 or s < gap / 2 + 0.1 or s > L - gap / 2 - 0.1:
                continue
            res = place(pt[0], pt[1]) if place else True
            if res:
                out = versuch(idx, res)
                if out:
                    return out
                tries += 1
                if tries >= 6:
                    break
        # letzter Ausweg: mitten in der längsten Bahn der Strecke
        cand = sorted({s[0] for s in samples}, key=lambda i: -math.hypot(items[i]['b'][0] - items[i]['a'][0], items[i]['b'][1] - items[i]['a'][1]))
        for i in cand[:3]:
            mids = [k for k, s in enumerate(samples) if s[0] == i]
            idx = mids[len(mids) // 2]
            res = place(samples[idx][5][0], samples[idx][5][1], True) if place else True
            if res and samples[idx][3] >= gap + 0.3:
                out = versuch(idx, res)
                if out:
                    return out
        raise RuntimeError(f'{net}: keine brauchbare Trennstelle an der Strecke ({length:.1f} mm)')

    def _cut(self, net, new_net, new_pads, items, adj, N, i, a, e_new, e_old, b):
        """Bahn i durch a–e_new (neues Netz) und e_old–b ersetzen, Seite der new_pads umbenennen."""
        it = items[i]
        layer, w = it['l'], it['w']
        grp = it['o'].GetParentGroup()
        self.rm(it['o'])
        made = self.track(new_net, [a, e_new], w, layer) + self.track(net, [e_old, b], w, layer)
        if grp is not None:
            for m in made:
                if m.GetNetname() == net:
                    grp.AddItem(m)
        side, _ = self._comp(adj, N, (i,))
        nn = self.net(new_net)
        renamed = [items[j]['o'] for j in side if items[j]['k'] in 'tv']
        for o in renamed:
            g = o.GetParentGroup()
            if g is not None:
                g.RemoveItem(o)
            o.SetNet(nn)
        for name in new_pads:
            r, p = name.split('.')
            self.pad(r, p).SetNet(nn)
        return dict(orig=(it['a'], it['b'], w, layer), made=made, renamed=renamed, pads=list(new_pads), net=net, grp=grp,
                    item=it)

    def uncut(self, undo):
        """Schnitt aus _cut zurücknehmen."""
        n = self.net(undo['net'])
        for m in undo['made']:
            self.rm(m)
        a, b, w, layer = undo['orig']
        t = self.track(undo['net'], [a, b], w, layer)
        undo['item']['o'] = t[0]      # der Graph des Aufrufers zeigt wieder auf eine gültige Bahn
        for o in undo['renamed']:
            o.SetNet(n)
        if undo['grp'] is not None:
            for o in t + undo['renamed']:
                undo['grp'].AddItem(o)
        for name in undo['pads']:
            r, p = name.split('.')
            self.pad(r, p).SetNet(n)
        self.log.append(f'{undo["net"]}: Schnitt zurückgenommen')

    def split_inline(self, net, new_pads, new_net, ok, d_new, d_old, prefer='new', smin=1.5, window=None):
        """Serienbauteil direkt in eine gerade Bahn auf F.Cu setzen.

        ok(x, y, waagrecht) prüft den Bestückplatz. d_new/d_old: Abstand der beiden Pads von der Bauteilmitte.
        Rückgabe: (x, y, waagrecht, richtung_zur_neuen_seite (dx, dy), undo) oder None.
        """
        items, adj, chain, N, O = self.bridges(net, new_pads, window)
        cands = []
        acc = 0.0
        for i in chain:
            it = items[i]
            if it['k'] != 't':
                continue
            near, _ = self._comp(adj, N, (i,))
            a_near = any(self._end_touch(items[j], it['a'], it) for j in adj[i] if j in near)
            a, b = (it['a'], it['b']) if a_near else (it['b'], it['a'])
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            horiz, vert = abs(b[1] - a[1]) < 0.005, abs(b[0] - a[0]) < 0.005
            need = d_new + d_old + 1.0
            if it['l'] == 'F' and (horiz or vert) and L >= need:
                ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                s = d_new + 0.5
                while s <= L - d_old - 0.5:
                    cands.append((acc + s, i, a, b, ux, uy, s, horiz))
                    s += 0.5
            acc += L
        total = acc
        cands = [c for c in cands if (c[0] if prefer == 'new' else total - c[0]) >= smin]
        cands.sort(key=lambda c: c[0] if prefer == 'new' else -c[0])
        bad = 0
        for dist, i, a, b, ux, uy, s, horiz in cands:
            x, y = a[0] + ux * s, a[1] + uy * s
            if not ok(x, y, horiz):
                continue
            e_new = (x - ux * d_new, y - uy * d_new)
            e_old = (x + ux * d_old, y + uy * d_old)
            undo = self._cut(net, new_net, new_pads, items, adj, N, i, a, e_new, e_old, b)
            if not self.cut_ok(net, new_net, new_pads):
                self.uncut(undo)
                del self.log[-1]
                bad += 1
                if bad >= 6:
                    break
                continue
            self.log.append(f'{net}: Serienbauteil in die Bahn bei ({x:.2f}, {y:.2f}) gesetzt, Seite {", ".join(new_pads)} heißt jetzt {new_net}')
            return x, y, horiz, (-ux, -uy), undo
        return None

    def _end_touch(self, other, pt, me):
        """Berührt das Element `other` den Endpunkt pt der Bahn `me`?"""
        k = other['k']
        if k == 't':
            return other['l'] == me['l'] and self._pt_seg(pt, other['a'], other['b']) < (other['w'] + me['w']) / 2 - 0.005
        if k == 'v':
            return math.hypot(pt[0] - other['p'][0], pt[1] - other['p'][1]) < other['r'] + me['w'] / 2
        if k == 'p':
            return other['o'].HitTest(V(*pt), MM(me['w'] * 0.4))
        return False

    def nearest_pad(self, net, x, y, exclude=()):
        best = None
        for f in self.b.GetFootprints():
            if f.GetReference() in exclude:
                continue
            for p in f.Pads():
                if p.GetNetname() == net:
                    q = (mm(p.GetPosition().x), mm(p.GetPosition().y))
                    d = math.hypot(q[0] - x, q[1] - y)
                    if best is None or d < best[0]:
                        best = (d, f.GetReference(), p.GetNumber(), q, 'F' if p.IsOnLayer(pcbnew.F_Cu) else 'B')
        return best

    # ---------- Anschluss an eine Fläche ----------
    def tap(self, ref, num, w=0.2, via=(0.6, 0.3), rmax=5.0, allow_zone=None, layers=('In1', 'In2', 'B', 'F'), group=None,
            margin=0.55, pad=None):
        """Pad über eine kurze Bahn und ein Via an eine Fläche seines Netzes anschließen.

        Liegt das Pad schon in einer gefüllten Fläche seines Netzes, geschieht nichts. Sonst wird die nächste Stelle
        gesucht, an der ein Via frei ist und in einer gefüllten Fläche des Netzes landet. Rückgabe: Via-Lage oder None.
        """
        pad = pad or self.pad(ref, num)
        net = pad.GetNetname()
        x, y = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
        side = 'F' if pad.IsOnLayer(pcbnew.F_Cu) else 'B'
        if self.fill_hit(net, x, y, side):
            self.log.append(f'{ref}.{num} {net}: liegt in der Fläche')
            return (x, y)
        res = 0.1
        win = (x - rmax - 1, y - rmax - 1, x + rmax + 1, y + rmax + 1)
        win = (math.floor(win[0] / res) * res, math.floor(win[1] / res) * res, win[2], win[3])
        allow = set(self.PLANES) | set(allow_zone or ())
        vb = None
        for l in LAY:
            r = self._raster(win, res, net, l, via[0] / 2 + 0.25, lambda z, layer: False, grow_hole=via[1] / 2 + 0.3)
            vb = r if vb is None else (vb | r)
        ys, xs = np.nonzero(~vb)
        px = win[0] + xs * res
        py = win[1] + ys * res
        d = np.hypot(px - x, py - y)
        order = np.argsort(d)
        tried = 0
        last = None
        for k in order:
            if d[k] > rmax:
                break
            if d[k] < 0.9:
                continue
            cx, cy = round(float(px[k]), 2), round(float(py[k]), 2)
            if last is not None and math.hypot(cx - last[0], cy - last[1]) < 0.5:
                continue
            if not any(self.fill_main(net, cx, cy, l, margin) for l in layers if l != side):
                continue
            if not self.own_via_near(net, cx, cy, 0.05) and not self.via_clear(net, cx, cy, via[0], 0.2, via[1]):
                continue
            last = (cx, cy)
            tried += 1
            if tried > 14:
                break
            n0 = len(self.log)
            pth = self.route(net, (x, y, side), (cx, cy, side), layers=(side,), w=w, margin=2.5, max_nodes=150_000,
                             via=via, allow_zone=allow_zone, commit=False)
            del self.log[n0:]
            if pth is None:
                continue
            tr = self.track(net, [(p[0], p[1]) for p in pth], w, side)
            new = [] if self.own_via_near(net, cx, cy, 0.05) else [self.via(net, cx, cy, via[0], via[1])]
            if group:
                self.group_add(group, tr + new)
            self.log.append(f'{ref}.{num} {net}: Via bei ({cx}, {cy}), Bahn {sum(t.GetLength() for t in tr) / 1e6:.1f} mm')
            return (cx, cy)
        self.log.append(f'{ref}.{num} {net}: KEIN Anschluss an die Fläche gefunden')
        return None

    def fp_size(self, lib, name):
        """Größe des Bauteilumrisses (Courtyard) aus der Projektbibliothek: (breite, höhe)."""
        dst = os.path.join(self.dir, 'libraries', lib + '.pretty')
        if not os.path.exists(os.path.join(dst, name + '.kicad_mod')):
            dst = os.path.join(STD, lib + '.pretty')
        f = pcbnew.FootprintLoad(dst, name)
        bb = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
        return mm(bb.GetWidth()), mm(bb.GetHeight()), mm(bb.GetCenter().x), mm(bb.GetCenter().y)

    def fill_raster(self, win, res, layer):
        """Gefüllte Flächen einer Lage als Bilder je Netz: {netz: bool-Feld}, dazu unter '' die Summe aller."""
        x0, y0, x1, y1 = win
        W, H = int(round((x1 - x0) / res)) + 1, int(round((y1 - y0) / res)) + 1
        lid = LAY[layer]
        box = pcbnew.BOX2I(V(x0, y0), pcbnew.VECTOR2I(MM(x1 - x0), MM(y1 - y0)))
        out = {'': np.zeros((H, W), dtype=bool)}
        for z in self.b.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(lid) or not z.GetBoundingBox().Intersects(box):
                continue
            img = Image.new('1', (W, H), 0)
            d = ImageDraw.Draw(img)
            ps = z.GetFilledPolysList(lid)
            for i in range(ps.OutlineCount()):
                o = ps.Outline(i)
                pts = [((mm(o.CPoint(k).x) - x0) / res, (mm(o.CPoint(k).y) - y0) / res) for k in range(o.PointCount())]
                if len(pts) >= 3:
                    d.polygon(pts, fill=1)
                for h in range(ps.HoleCount(i)):
                    ho = ps.Hole(i, h)
                    pts = [((mm(ho.CPoint(k).x) - x0) / res, (mm(ho.CPoint(k).y) - y0) / res) for k in range(ho.PointCount())]
                    if len(pts) >= 3:
                        d.polygon(pts, fill=0)
            a = np.array(img, dtype=bool)
            out[z.GetNetname()] = out.get(z.GetNetname(), np.zeros((H, W), dtype=bool)) | a
            out[''] |= a
        return out
