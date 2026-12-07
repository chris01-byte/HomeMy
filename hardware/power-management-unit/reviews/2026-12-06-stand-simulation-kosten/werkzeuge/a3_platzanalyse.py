#!/usr/bin/env python3
"""Platzanalyse für Revision A3 (nur lesend).

Liest eine KiCad-Platine (Kopie verwenden), rastert Kupfer, Bestückflächen und
Flächenfüllungen je Lage und sucht
  * freie Stellen für M3-Befestigungslöcher (E7),
  * freie Stellen für neue Kleinteile nahe ihrem Anschlusspunkt,
  * die Restspanne bis zur nächsten Stütze für einen Lochvorschlag.

Aufruf (KiCad-Python, getestet mit KiCad 10.0.8):
  python3 a3_platzanalyse.py <platine.kicad_pcb> <ausgabeordner>

Die Platine wird nicht verändert. Ausgabe: platzanalyse.json und
a3_lochvorschlag.png im Ausgabeordner. Keine absoluten Pfade in der Ausgabe.
"""
import json
import os
import sys

import numpy as np
import pcbnew
from PIL import Image, ImageDraw, ImageFont

RES = 0.2  # mm je Pixel
LAYERS = {"F": pcbnew.F_Cu, "In1": pcbnew.In1_Cu, "In2": pcbnew.In2_Cu, "B": pcbnew.B_Cu}
# Annahmen für Löcher (E7): Bohrung 3,2 mm + 1,5 mm kupferfreier Ring = Radius 3,1 mm,
# dazu 0,2 mm Abstand zu fremdem Kupfer; Unterlegscheibe/Abstandshalter Ø 7 mm + 0,25 mm;
# Lochmitte mindestens 6 mm vom Rand.
HOLE_CU_R, HOLE_CY_R, HOLE_EDGE = 3.3, 3.75, 6.0
# Kleinteil 0805 auf F: 1,5 mm zu F-Kupfer/Vias, 1,4 mm zu fremden Bestückflächen.
SMD_CU_R, SMD_CY_R = 1.5, 1.4
# Größeres Teil (SMA/SMB, SSOP-4): 3,0 mm bzw. 2,8 mm.
BIG_CU_R, BIG_CY_R = 3.0, 2.8
LOGIC_NETS = {"LOGIC_GND", "V3V3", "V5V"}  # Ebenen, deren Anschnitt unkritisch ist
EXISTING_HOLES = {"H1": (9, 9), "H2": (271, 9), "H3": (202, 251), "H4": (64, 251)}
PROPOSED_HOLES = {"N1": (22, 81), "N2": (140, 12), "N3": (252, 66),
                  "N4": (144, 114.8), "N5": (245, 186), "N6": (26.8, 205.8)}
ALTERNATIVES = {"N4": (140, 100.8), "N5": (217.8, 186)}
ANCHORS_SMALL = ["U5:3", "U2:14", "J22:1", "J22:2", "U61:4", "U10:8", "U10:12", "U10:24",
                 "U10:25", "U3:14", "Q43:3", "U34", "NT9", "J20:1", "J15:1", "J14:1"]
ANCHORS_BIG = ["D2", "J9:1", "J10:1", "U34", "NT9"]
SPOTS_BIG = {"Hall-Stecker rechts neben U10": (270, 228)}


def main(pcb_path, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    b = pcbnew.LoadBoard(pcb_path)
    bb = b.GetBoardEdgesBoundingBox()
    x0, y0 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())
    w = int(np.ceil(pcbnew.ToMM(bb.GetWidth()) / RES)) + 1
    h = int(np.ceil(pcbnew.ToMM(bb.GetHeight()) / RES)) + 1
    err = pcbnew.FromMM(0.01)

    def px(v):
        return ((pcbnew.ToMM(v.x) - x0) / RES, (pcbnew.ToMM(v.y) - y0) / RES)

    def draw(dr, ps, val=1):
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            pts = [px(o.CPoint(k)) for k in range(o.PointCount())]
            if len(pts) > 2:
                dr.polygon(pts, fill=val)
            for j in range(ps.HoleCount(i)):
                hh = ps.Hole(i, j)
                pts = [px(hh.CPoint(k)) for k in range(hh.PointCount())]
                if len(pts) > 2:
                    dr.polygon(pts, fill=0)

    obst, zone, zone_names = {}, {}, {}
    for name, layer in LAYERS.items():
        im = Image.new("L", (w, h), 0)
        dr = ImageDraw.Draw(im)
        for t in b.GetTracks():
            if t.IsOnLayer(layer):
                ps = pcbnew.SHAPE_POLY_SET()
                t.TransformShapeToPolygon(ps, layer, 0, err, pcbnew.ERROR_INSIDE)
                draw(dr, ps)
        for f in b.GetFootprints():
            for p in f.Pads():
                if p.IsOnLayer(layer) or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    ps = pcbnew.SHAPE_POLY_SET()
                    p.TransformShapeToPolygon(ps, layer, 0, err, pcbnew.ERROR_INSIDE)
                    draw(dr, ps)
        obst[name] = np.array(im) > 0
        zi = Image.new("I", (w, h), 0)
        zd = ImageDraw.Draw(zi)
        names = {}
        for z in b.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(layer):
                continue
            idx = names.setdefault(z.GetNetname(), len(names) + 1)
            draw(zd, z.GetFilledPolysList(layer), idx)
        zone[name] = np.array(zi)
        zone_names[name] = {v: k for k, v in names.items()}
    cy = {}
    for side, layer in (("F", pcbnew.F_CrtYd), ("B", pcbnew.B_CrtYd)):
        im = Image.new("L", (w, h), 0)
        dr = ImageDraw.Draw(im)
        for f in b.GetFootprints():
            ps = f.GetCourtyard(layer)
            if ps.OutlineCount():
                draw(dr, ps)
        cy[side] = np.array(im) > 0
    im = Image.new("L", (w, h), 0)
    ps = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(ps, True)
    draw(ImageDraw.Draw(im), ps)
    inside = np.array(im) > 0
    im = Image.new("L", (w, h), 0)
    dr = ImageDraw.Draw(im)
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            x, y = px(t.GetPosition())
            r = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2 / RES
            dr.ellipse([x - r, y - r, x + r, y + r], fill=1)
    vias = np.array(im) > 0

    def disk(rmm):
        r = int(np.ceil(rmm / RES))
        yy, xx = np.ogrid[-r:r + 1, -r:r + 1]
        return (xx * xx + yy * yy) <= (rmm / RES) ** 2

    def dilate(mask, rmm):
        k = disk(rmm).astype(float)
        sh = (mask.shape[0] + k.shape[0], mask.shape[1] + k.shape[1])
        c = np.fft.irfft2(np.fft.rfft2(mask.astype(float), sh) * np.fft.rfft2(k, sh), sh)
        o = k.shape[0] // 2
        return c[o:o + mask.shape[0], o:o + mask.shape[1]] > 0.5

    outside = ~inside
    outside[0, :] = outside[-1, :] = outside[:, 0] = outside[:, -1] = True
    cu_all = obst["F"] | obst["In1"] | obst["In2"] | obst["B"] | vias
    cy_all = cy["F"] | cy["B"]
    free_hole = ~(dilate(cu_all, HOLE_CU_R) | dilate(cy_all, HOLE_CY_R) | dilate(outside, HOLE_EDGE))
    outer_power = np.zeros_like(free_hole)
    for name in ("F", "B"):
        for idx, net in zone_names[name].items():
            if net not in LOGIC_NETS:
                outer_power |= zone[name] == idx
    free_hole_cheap = free_hole & ~dilate(outer_power, 3.1)
    free_small = ~(dilate(obst["F"] | vias, SMD_CU_R) | dilate(cy["F"], SMD_CY_R) | dilate(outside, 1.5))
    free_big = ~(dilate(obst["F"] | vias, BIG_CU_R) | dilate(cy["F"], BIG_CY_R) | dilate(outside, 2.0))

    def zones_at(x, y, r=3.1):
        cx, cyy, rr = int((x - x0) / RES), int((y - y0) / RES), int(r / RES)
        out = {}
        for name in LAYERS:
            ids = set(np.unique(zone[name][max(cyy - rr, 0):cyy + rr + 1, max(cx - rr, 0):cx + rr + 1])) - {0}
            if ids:
                out[name] = sorted(zone_names[name][i] for i in ids)
        return out

    def nearest(mask, x, y):
        ys, xs = np.nonzero(mask)
        xx, yy = xs * RES + x0, ys * RES + y0
        d = np.hypot(xx - x, yy - y)
        i = int(d.argmin())
        return round(float(xx[i]), 1), round(float(yy[i]), 1), round(float(d[i]), 1)

    def anchor(a):
        ref, _, pin = a.partition(":")
        f = b.FindFootprintByReference(ref)
        p = f.GetPosition() if not pin else [q for q in f.Pads() if q.GetNumber() == pin][0].GetPosition()
        return pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)

    def free_at(mask, x, y):
        return bool(mask[int((y - y0) / RES), int((x - x0) / RES)])

    sub = inside[::5, ::5]
    ys, xs = np.nonzero(sub)
    gx, gy = xs * 5 * RES + x0, ys * 5 * RES + y0

    def span(holes):
        p = np.array(list(holes))
        d = np.min(np.hypot(gx[:, None] - p[None, :, 0], gy[:, None] - p[None, :, 1]), axis=1)
        return round(float(d.max()), 1), round(float(np.percentile(d, 90)), 1)

    result = {
        "annahmen": {"raster_mm": RES, "loch_kupfer_r_mm": HOLE_CU_R, "loch_bestueckflaeche_r_mm": HOLE_CY_R,
                     "loch_rand_mm": HOLE_EDGE, "klein_kupfer_r_mm": SMD_CU_R, "gross_kupfer_r_mm": BIG_CU_R},
        "loecher_vorschlag": {k: {"xy": v, "frei": free_at(free_hole, *v), "nur_innen_oder_logik": free_at(free_hole_cheap, *v),
                                  "angeschnittene_flaechen": zones_at(*v)} for k, v in PROPOSED_HOLES.items()},
        "loecher_alternativen": {k: {"xy": v, "frei": free_at(free_hole, *v), "nur_innen_oder_logik": free_at(free_hole_cheap, *v),
                                     "angeschnittene_flaechen": zones_at(*v)} for k, v in ALTERNATIVES.items()},
        "restspanne_mm": {"A2_4_loecher": span(EXISTING_HOLES.values()),
                          "A3_vorschlag_10_loecher": span(list(EXISTING_HOLES.values()) + list(PROPOSED_HOLES.values()))},
        "kleinteile_0805": {a: dict(zip(("x", "y", "abstand_mm"), nearest(free_small, *anchor(a)))) for a in ANCHORS_SMALL},
        "groessere_teile": {a: dict(zip(("x", "y", "abstand_mm"), nearest(free_big, *anchor(a)))) for a in ANCHORS_BIG},
        "feste_stellen_gross": {k: {"xy": v, "frei": free_at(free_big, *v)} for k, v in SPOTS_BIG.items()},
    }
    with open(os.path.join(out_dir, "platzanalyse.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)

    img = np.full(cu_all.shape + (3,), 255, np.uint8)
    img[~inside] = (230, 230, 230)
    img[cy["F"]] = (225, 225, 240)
    img[free_hole] = (250, 225, 140)
    img[free_hole_cheap] = (170, 225, 170)
    img[cu_all] = (110, 110, 110)
    sc = 2
    pic = Image.fromarray(img)
    pic = pic.resize((pic.width // sc, pic.height // sc), Image.NEAREST)
    dr = ImageDraw.Draw(pic)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 16)
    except OSError:
        font = ImageFont.load_default()

    def p2(x, y):
        return (x - x0) / RES / sc, (y - y0) / RES / sc

    def circ(x, y, col, lab):
        cx, cyy = p2(x, y)
        rr = 3.1 / RES / sc
        dr.ellipse([cx - rr, cyy - rr, cx + rr, cyy + rr], outline=col, width=3)
        dr.text((cx + rr + 3, cyy - 9), lab, fill=col, font=font)

    for k, v in EXISTING_HOLES.items():
        circ(*v, (30, 60, 200), k)
    for k, v in PROPOSED_HOLES.items():
        circ(*v, (200, 20, 20), k)
    labels = {"J1": (20, 50), "J2": (20, 112), "J3": (222, 18), "J5": (252, 18), "J4": (263, 50), "J6": (263, 82),
              "C312/313": (250, 172), "D63": (230, 205), "C10": (138, 151), "U10": (244, 228)}
    for lab, (x, y) in labels.items():
        cx, cyy = p2(x, y)
        dr.text((cx - 12, cyy - 8), lab, fill=(0, 0, 0), font=font)
    pic.save(os.path.join(out_dir, "a3_lochvorschlag.png"), optimize=True)
    print(json.dumps(result["restspanne_mm"], ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
