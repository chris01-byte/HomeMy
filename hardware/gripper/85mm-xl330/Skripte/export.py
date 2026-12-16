"""Export: STEP-Baugruppen (zu / halb / auf) + Druckteile einzeln (STEP + STL, Druckorientierung)."""
import math
import os
import sys

import cadquery as cq
import greifer_modell as g

OUT = sys.argv[1]
os.makedirs(f"{OUT}/Druckteile_STL", exist_ok=True)
os.makedirs(f"{OUT}/Druckteile_STEP", exist_ok=True)

# --- Baugruppen
for s, tag in ((0.0, "geschlossen"), (g.TRAVEL / 2, "halb_offen"), (g.TRAVEL, "offen_85mm")):
    assy = g.build_assembly(s, with_hardware=True, name=f"Greifer85_{tag}")
    path = f"{OUT}/Greifer85_Baugruppe_{tag}.step"
    assy.export(path)
    print("STEP", path)


def lay_flat_link(shape, p_from, p_to):
    """Lenker flach legen (Dicke Y -> Z) und Hauptachse auf X drehen."""
    ang = math.degrees(math.atan2(p_to[1] - p_from[1], p_to[0] - p_from[0]))
    s = shape.translate((-p_from[0], 0, -p_from[1]))
    s = s.rotate((0, 0, 0), (0, 1, 0), ang)          # Hauptachse auf +X (Drehung um +Y = im Uhrzeigersinn)
    return s.rotate((0, 0, 0), (1, 0, 0), 90)


def to_bed(shape):
    bb = shape.val().BoundingBox()
    return shape.translate((-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))


ps = g.pose(g.TRAVEL / 2)
flip = lambda w: w.rotate((0, 0, 0), (1, 0, 0), 180)
printed = {
    "01_Grundkoerper_1x": flip(g.base_body()),
    "02_Servoplatte_1x": flip(g.servo_plate()),
    "03_Servohaube_1x": flip(g.cover()),
    "04_Mutternschlitten_1x": flip(g.carrier(0.0)),
    "05_Lenker_innen_Winkelhebel_2x": lay_flat_link(g.inner_link(ps), g.AI, ps["Bi"]),
    "06_Lenker_aussen_2x": lay_flat_link(g.outer_link(ps), g.AO, ps["Bo"]),
    "07_Koppel_Lasche_4x": lay_flat_link(g.rod_plate(ps, True).translate((0, -0.5 * sum(g.ROD_Y), 0)),
                                         ps["E"], ps["C"]),
    "08_Finger_2x": flip(g.finger_local()),
    "09_Greifpad_TPU_2x": g.pad_local().rotate((0, 0, 0), (0, 1, 0), -90),
    "10_Mitnehmer_1x": flip(g.drive_hub()),
}
for name, w in printed.items():
    w = to_bed(w)
    cq.exporters.export(w, f"{OUT}/Druckteile_STEP/{name}.step")
    cq.exporters.export(w, f"{OUT}/Druckteile_STL/{name}.stl", tolerance=0.01, angularTolerance=0.08)
    bb = w.val().BoundingBox()
    print(f"{name:34s} {bb.xlen:6.1f} x {bb.ylen:6.1f} x {bb.zlen:6.1f} mm  V={w.val().Volume() / 1000:6.1f} cm3")
