#!/usr/bin/env python3
"""Bildausschnitt der Leiterplatte als PNG (Kontrolle beim Zeichnen von A3).

Aufruf:
  /usr/bin/python3 a3_ansicht.py <platine.kicad_pcb> <ausgabe.png> x0 y0 x1 y1 [lagen] [px_je_mm]

lagen: Komma-Liste aus F,In1,In2,B (Standard F,B). Gezeichnet werden gefüllte Zonen, Bahnen, Vias, Pads,
Bauteilumrisse (Courtyard) und Referenzen; an Pads steht das Netz, wenn Platz ist.
Nur lesend.
"""
import sys

import pcbnew
from PIL import Image, ImageDraw, ImageFont

LAYERS = {'F': pcbnew.F_Cu, 'In1': pcbnew.In1_Cu, 'In2': pcbnew.In2_Cu, 'B': pcbnew.B_Cu}
COL = {'F': (200, 40, 40), 'In1': (40, 160, 60), 'In2': (200, 150, 30), 'B': (50, 80, 220)}


def mm(v):
    return v / 1e6


def render(board, out, x0, y0, x1, y1, layers=('F', 'B'), s=20, labels=True, highlight=None):
    W, H = int((x1 - x0) * s), int((y1 - y0) * s)
    img = Image.new('RGB', (W, H), (255, 255, 255))
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', max(9, int(s * 0.55)))
        small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', max(8, int(s * 0.4)))
    except Exception:
        font = small = ImageFont.load_default()

    def P(x, y):
        return ((mm(x) - x0) * s, (mm(y) - y0) * s)

    box = pcbnew.BOX2I(pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0)),
                       pcbnew.VECTOR2I(pcbnew.FromMM(x1 - x0), pcbnew.FromMM(y1 - y0)))
    for name in layers:
        lid = LAYERS[name]
        col = COL[name]
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        zc = col + (70,)
        for z in board.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(lid):
                continue
            if not z.GetBoundingBox().Intersects(box):
                continue
            poly = z.GetFilledPolysList(lid)
            hl = highlight and z.GetNetname() == highlight
            for i in range(poly.OutlineCount()):
                o = poly.Outline(i)
                pts = [P(o.CPoint(k).x, o.CPoint(k).y) for k in range(o.PointCount())]
                if len(pts) >= 3:
                    d.polygon(pts, fill=(255, 200, 0, 150) if hl else zc)
                for h in range(poly.HoleCount(i)):
                    ho = poly.Hole(i, h)
                    pts = [P(ho.CPoint(k).x, ho.CPoint(k).y) for k in range(ho.PointCount())]
                    if len(pts) >= 3:
                        d.polygon(pts, fill=(255, 255, 255, 255))
        tc = col + (190,)
        for t in board.GetTracks():
            if t.GetClass() == 'PCB_VIA':
                continue
            if t.GetLayer() != lid or not t.GetBoundingBox().Intersects(box):
                continue
            w = max(1, int(mm(t.GetWidth()) * s))
            c = (255, 140, 0, 230) if (highlight and t.GetNetname() == highlight) else tc
            a, b = P(t.GetStart().x, t.GetStart().y), P(t.GetEnd().x, t.GetEnd().y)
            d.line([a, b], fill=c, width=w)
            r = w / 2
            for q in (a, b):
                d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=c)
        img = Image.alpha_composite(img.convert('RGBA'), ov).convert('RGB')
    d = ImageDraw.Draw(img)
    # Vias
    for t in board.GetTracks():
        if t.GetClass() != 'PCB_VIA' or not t.GetBoundingBox().Intersects(box):
            continue
        c = P(t.GetPosition().x, t.GetPosition().y)
        r = mm(t.GetWidth(pcbnew.F_Cu)) * s / 2
        rd = mm(t.GetDrillValue()) * s / 2
        d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(90, 90, 90))
        d.ellipse([c[0] - rd, c[1] - rd, c[0] + rd, c[1] + rd], fill=(255, 255, 255))
    # Pads und Bauteile
    for f in board.GetFootprints():
        if not f.GetBoundingBox(False).Intersects(box):
            continue
        back = f.GetLayer() == pcbnew.B_Cu
        cy = f.GetCourtyard(pcbnew.B_CrtYd if back else pcbnew.F_CrtYd)
        for i in range(cy.OutlineCount()):
            o = cy.Outline(i)
            pts = [P(o.CPoint(k).x, o.CPoint(k).y) for k in range(o.PointCount())]
            if len(pts) >= 3:
                d.line(pts + [pts[0]], fill=(150, 0, 150) if not back else (0, 130, 130), width=1)
        for p in f.Pads():
            on = [n for n in layers if p.IsOnLayer(LAYERS[n])]
            if not on:
                continue
            poly = pcbnew.SHAPE_POLY_SET()
            lay = LAYERS[on[0]]
            p.TransformShapeToPolygon(poly, lay, 0, 5000, pcbnew.ERROR_INSIDE)
            pc = (255, 120, 120) if p.IsOnLayer(pcbnew.F_Cu) and 'F' in layers else (120, 150, 255)
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                pc = (190, 170, 60)
            if highlight and p.GetNetname() == highlight:
                pc = (255, 140, 0)
            for i in range(poly.OutlineCount()):
                o = poly.Outline(i)
                pts = [P(o.CPoint(k).x, o.CPoint(k).y) for k in range(o.PointCount())]
                if len(pts) >= 3:
                    d.polygon(pts, fill=pc, outline=(0, 0, 0))
            if p.GetDrillSize().x > 0:
                c = P(p.GetPosition().x, p.GetPosition().y)
                rd = mm(p.GetDrillSize().x) * s / 2
                d.ellipse([c[0] - rd, c[1] - rd, c[0] + rd, c[1] + rd], fill=(255, 255, 255), outline=(0, 0, 0))
            if labels:
                c = P(p.GetPosition().x, p.GetPosition().y)
                txt = p.GetNumber() + (':' + p.GetNetname()[:14] if p.GetNetname() else '')
                d.text((c[0] + 2, c[1] - 4), txt, fill=(0, 0, 0), font=small)
        c = P(f.GetPosition().x, f.GetPosition().y)
        d.text((c[0] - 8, c[1] - 14), f.GetReference(), fill=(120, 0, 120), font=font)
    # Raster und Rand
    step = 5 if (x1 - x0) <= 80 else 10
    gx = int(x0 // step) * step
    while gx <= x1:
        if gx >= x0:
            X = (gx - x0) * s
            d.line([(X, 0), (X, H)], fill=(210, 210, 210), width=1)
            d.text((X + 2, 2), str(gx), fill=(90, 90, 90), font=small)
        gx += step
    gy = int(y0 // step) * step
    while gy <= y1:
        if gy >= y0:
            Y = (gy - y0) * s
            d.line([(0, Y), (W, Y)], fill=(210, 210, 210), width=1)
            d.text((2, Y + 2), str(gy), fill=(90, 90, 90), font=small)
        gy += step
    for dr in board.GetDrawings():
        if dr.GetLayer() == pcbnew.Edge_Cuts and dr.GetClass() == 'PCB_SHAPE':
            try:
                a, b = P(dr.GetStart().x, dr.GetStart().y), P(dr.GetEnd().x, dr.GetEnd().y)
                d.line([a, b], fill=(0, 0, 0), width=2)
            except Exception:
                pass
    img.save(out)
    return out


if __name__ == '__main__':
    if len(sys.argv) < 7:
        sys.exit(__doc__)
    b = pcbnew.LoadBoard(sys.argv[1])
    lays = tuple(sys.argv[7].split(',')) if len(sys.argv) > 7 else ('F', 'B')
    sc = float(sys.argv[8]) if len(sys.argv) > 8 else 20
    render(b, sys.argv[2], *[float(v) for v in sys.argv[3:7]], layers=lays, s=sc)
    print(sys.argv[2])
