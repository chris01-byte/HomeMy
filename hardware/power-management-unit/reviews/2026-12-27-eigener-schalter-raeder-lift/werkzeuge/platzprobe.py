#!/usr/bin/env python3
"""Platzprobe zum Entwurf A5: Passen die Teile des neuen Schalters auf die freie Stelle der A4?

Jedes neue Teil hat ein Vorbild auf der A4 mit demselben Gehäuse; genommen wird dessen Umriss samt Abstand (Courtyard).
Frei ist, was auf der Oberseite weder Kupfer noch Bauteile trägt. Das ist keine Leiterplatte, nur der Nachweis der Fläche.
Aufruf: python3 platzprobe.py   (braucht pcbnew aus KiCad 10; ändert nichts)
"""
import os
import sys

import pcbnew
from PIL import Image, ImageDraw

HIER = os.path.dirname(os.path.abspath(__file__))
PLATINE = os.path.join(HIER, "..", "..", "..", "rev-a4-layout-280x260", "kicad", "HomeMy_PMU_RevA.kicad_pcb")
STELLE = (218.5, 41.0, 236.0, 104.0)  # mm ab der linken oberen Ecke: zwischen Motion-Schalter und Rückleitung des linken Arms
VORBILD = {  # neues Teil: Vorbild auf der A4
    "Q601": "Q9", "RSH3": "RSH2", "U601": "U2", "D601": "D60", "C601": "C300", "C602": "C300", "C603": "C300", "C604": "C300",
    "C605": "C8", "R601": "R332", "C606": "C8", "C607": "C8", "R602": "R418", "C608": "C9", "R603": "R39", "C609": "C400",
    "R604": "R400", "R605": "R4", "R606": "R45", "D602": "D415", "R607": "R502", "R608": "R503", "C610": "C502", "C611": "C503",
    "C612": "C11", "C613": "C12", "R609": "R30", "R610": "R32", "R611": "R31", "R612": "R33", "C614": "C309", "R613": "R59",
    "R614": "R35", "R615": "R36", "C615": "C205", "R616": "R519", "R617": "R39", "R618": "R521"}
RASTER = 10  # Bildpunkte je mm


def main():
    b = pcbnew.LoadBoard(PLATINE)
    rand = b.GetBoardEdgesBoundingBox()
    x0, y0, x1, y1 = STELLE
    breite, hoehe = int((x1 - x0) * RASTER), int((y1 - y0) * RASTER)

    def punkt(p):
        return ((pcbnew.ToMM(p.x - rand.GetLeft()) - x0) * RASTER, (pcbnew.ToMM(p.y - rand.GetTop()) - y0) * RASTER)

    bild = Image.new("1", (breite, hoehe), 0)
    d, oben = ImageDraw.Draw(bild), pcbnew.F_Cu
    for z in b.Zones():
        if z.IsOnLayer(oben) and not z.GetIsRuleArea():
            flaeche = z.GetFilledPolysList(oben)
            for i in range(flaeche.OutlineCount()):
                o = flaeche.Outline(i)
                d.polygon([punkt(o.CPoint(k)) for k in range(o.PointCount())], fill=1)
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA" or t.GetLayer() == oben:
            d.line([punkt(t.GetStart()), punkt(t.GetEnd())], fill=1, width=int((pcbnew.ToMM(t.GetWidth(oben) if t.GetClass() == "PCB_VIA" else t.GetWidth()) + .5) * RASTER))
    for f in b.GetFootprints():
        f.BuildCourtyardCaches()
        k = f.GetCourtyard(oben).BBox()
        if k.GetWidth():
            d.rectangle([*punkt(k.GetOrigin()), *punkt(k.GetEnd())], fill=1)
    frei = sum(1 for v in bild.getdata() if not v) / RASTER ** 2

    teile = []
    for neu, alt in VORBILD.items():
        k = b.FindFootprintByReference(alt).GetCourtyard(oben).BBox()
        teile.append((neu, pcbnew.ToMM(k.GetWidth()), pcbnew.ToMM(k.GetHeight())))
    teile.sort(key=lambda t: -t[1] * t[2])
    bedarf, rest = sum(w * h for _, w, h in teile), []
    for neu, w, h in teile:
        for a, c in [(x, y) for y in range(0, hoehe, 2) for x in range(0, breite, 2)]:
            for p, q in ((w, h), (h, w)):
                kasten = (a, c, a + int(p * RASTER), c + int(q * RASTER))
                if kasten[2] <= breite and kasten[3] <= hoehe and not bild.crop(kasten).getbbox():
                    d.rectangle([kasten[0], kasten[1], kasten[2] - 1, kasten[3] - 1], fill=1)
                    break
            else:
                continue
            break
        else:
            rest.append(neu)
    print(f"frei {frei:.0f} mm2, Bedarf {bedarf:.0f} mm2 ({100 * bedarf / frei:.0f} %), {len(teile) - len(rest)} von {len(teile)} Teilen untergebracht")
    if rest:
        print("kein Platz für:", ", ".join(rest))
    return 1 if rest else 0


if __name__ == "__main__":
    sys.exit(main())
