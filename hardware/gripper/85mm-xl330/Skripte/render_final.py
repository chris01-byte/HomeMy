import os
import sys

import cadquery as cq
import greifer_modell as g
import render as r

OUT = sys.argv[1]
cut = ("Grundkoerper", "Servoplatte", "Servohaube", "M3x35_Zug", "M3x30_A", "Mutter_A", "Mitnehmer",
       "Mutternschlitten", "Mutter_T8", "Stellring", "Lager")
foc = (0, 0, 5)
for s, tag in ((0.0, "zu"), (g.TRAVEL / 2, "halb"), (g.TRAVEL, "auf")):
    parts = g.build_parts(s)
    r.render(parts, f"{OUT}/schnitt_{tag}.png", view="front", cut_front=cut, zoom=0.95, size=(1100, 1250), focal=foc)
    if tag != "halb":
        r.render(parts, f"{OUT}/ansicht_{tag}.png", view="iso", zoom=0.95, size=(1100, 1250), focal=foc)
# Antrieb im Detail
parts = g.build_parts(g.TRAVEL / 2)
top = {k: v for k, v in parts.items() if not k.startswith(("Finger", "Greifpad", "Lenker", "M3x20", "Mutter_B"))}
r.render(top, f"{OUT}/schnitt_antrieb.png", view="front", cut_front=cut, zoom=1.0, size=(1100, 1100), focal=(7, 0, 60))
if len(sys.argv) > 2:
    D = sys.argv[2]
    layout = {"01_Grundkoerper_1x": (0, 0), "02_Servoplatte_1x": (75, 0), "03_Servohaube_1x": (135, 0),
              "04_Mutternschlitten_1x": (75, -45), "05_Lenker_innen_Winkelhebel_2x": (-5, -60),
              "06_Lenker_aussen_2x": (-5, -80), "07_Koppel_Lasche_4x": (120, -45),
              "08_Finger_2x": (190, 0), "09_Greifpad_TPU_2x": (190, -45), "10_Mitnehmer_1x": (150, -45)}
    cols = {"01": "grau", "02": "dunkel", "03": "grau", "04": "lila", "05": "gruen", "06": "gelb", "07": "weiss",
            "08": "grau", "09": "rot", "10": "blau"}
    pp = {n: (cq.importers.importStep(os.path.join(D, n + ".step")).translate((x, y, 0)), cols[n[:2]])
          for n, (x, y) in layout.items()}
    r.render(pp, f"{OUT}/druckteile_orientierung.png", view="iso", zoom=1.25, size=(1400, 900), focal=(90, -30, 15))
