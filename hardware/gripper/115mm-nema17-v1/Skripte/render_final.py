import sys, os
import cadquery as cq
import greifer_modell as g
import render as r

OUT = sys.argv[1]
cut = ("Grundkoerper", "Motorplatte", "Motorhaube", "M4x45_Zug", "M4x45_A", "Mutter_A")
for s, tag in ((0.0, "zu"), (g.TRAVEL / 2, "halb"), (g.TRAVEL, "auf")):
    parts = g.build_parts(s)
    r.render(parts, f"{OUT}/schnitt_{tag}.png", view="front", cut_front=cut, zoom=0.95, size=(1100, 1250))
    if tag != "halb":
        r.render(parts, f"{OUT}/ansicht_{tag}.png", view="iso", zoom=0.95, size=(1100, 1250))
# Druckteile in Druckorientierung auf einem "Bett"
D = os.path.join(os.path.dirname(OUT), "Druckteile_STEP")
layout = {"01_Grundkoerper_1x": (0, 0), "02_Motorplatte_1x": (95, 0), "03_Motorhaube_Deckplatte_1x": (170, 0),
          "04_Mutternschlitten_1x": (95, -65), "05_Lenker_innen_Winkelhebel_2x": (-10, -80),
          "06_Lenker_aussen_2x": (-10, -110), "07_Koppel_Lasche_4x": (170, -65),
          "08_Finger_2x": (240, 0), "09_Greifpad_TPU_2x": (240, -60)}
cols = {"01": "grau", "02": "dunkel", "03": "grau", "04": "lila", "05": "gruen", "06": "gelb", "07": "weiss",
        "08": "grau", "09": "rot"}
parts = {}
for n, (x, y) in layout.items():
    w = cq.importers.importStep(os.path.join(D, n + ".step")).translate((x, y, 0))
    parts[n] = (w, cols[n[:2]])
r.render(parts, f"{OUT}/druckteile_orientierung.png", view="iso", zoom=1.25, size=(1400, 900), focal=(110, -40, 20))
