"""Kollisions- und Freigangspruefung ueber den gesamten Hub."""
import itertools
import json
import math
import sys
import time

import greifer_modell as g

# Paare mit gewollter Beruehrung / Presssitz (Bohrung = Nenndurchmesser)
ALLOWED = [
    ("Stift_", "Koppel_"),                 # 4-mm-Stift im 3,9-mm-Presssitz der Koppel
    ("Spindel_Tr8x2", "Mutter_T8"), ("Spindel_Tr8x2", "Stellring"), ("Spindel_Tr8x2", "Lager_608"),
    ("Spindel_Tr8x2", "Kupplung"), ("Motor_NEMA17", "Kupplung"),
    ("Lager_608", "Stellring"), ("Lager_608", "Motorplatte"), ("Lager_608", "Grundkoerper"),
    ("Mutter_T8", "Mutternschlitten"), ("Motor_NEMA17", "Motorplatte"), ("Motor_NEMA17", "Motorhaube"),
    ("Motorplatte", "Grundkoerper"), ("Motorplatte", "Motorhaube"),
    ("M4x45_Zuganker", "Motorhaube"), ("M4x45_Zuganker", "Motorplatte"), ("M4x45_Zuganker", "Grundkoerper"),
    ("Greifpad", "Finger"),
    ("Greifpad_R", "Greifpad_L"),         # Pads beruehren sich bei s=0 (gewollt)
]
STATIC = {"Grundkoerper", "Motorplatte", "Motorhaube", "Motor_NEMA17_Pancake", "Kupplung_5x8",
          "Stellring_oben", "Stellring_unten", "Lager_608ZZ", "Spindel_Tr8x2"}
TOL = 1e-3   # mm^3


def allowed(a, b):
    for p, q in ALLOWED:
        if (a.startswith(p) and b.startswith(q)) or (a.startswith(q) and b.startswith(p)):
            return True
    return False


def bbox_overlap(ba, bb, m=0.0):
    return not (ba.xmax + m < bb.xmin or bb.xmax + m < ba.xmin or ba.ymax + m < bb.ymin or
                bb.ymax + m < ba.ymin or ba.zmax + m < bb.zmin or bb.zmax + m < ba.zmin)


def check_pose(s, static_cache):
    parts = g.build_parts(s)
    shapes = {}
    for n, (w, _) in parts.items():
        shapes[n] = static_cache[n] if n in static_cache else w.val()
    boxes = {n: v.BoundingBox() for n, v in shapes.items()}
    hits = []
    names = list(shapes)
    for a, b in itertools.combinations(names, 2):
        if a in STATIC and b in STATIC and s != 0.0:
            continue   # statische Paare nur einmal pruefen
        if allowed(a, b) or not bbox_overlap(boxes[a], boxes[b]):
            continue
        v = shapes[a].intersect(shapes[b]).Volume()
        if v > TOL:
            hits.append((a, b, round(v, 3)))
    return hits, shapes


def clearance(shapes, pairs):
    out = {}
    for a, b in pairs:
        if a in shapes and b in shapes:
            out[f"{a} | {b}"] = round(shapes[a].distance(shapes[b]), 2)
    return out


CLEAR_PAIRS = [
    ("Mutternschlitten", "Grundkoerper"), ("Mutternschlitten", "Stellring_unten"),
    ("Mutternschlitten", "Lenker_innen_R"), ("Mutter_T8_Flansch", "Stellring_unten"),
    ("Koppel_vorn_R", "Grundkoerper"), ("Koppel_vorn_R", "Mutternschlitten"),
    ("Lenker_innen_R", "Grundkoerper"), ("Lenker_aussen_R", "Grundkoerper"),
    ("Lenker_innen_R", "Lenker_aussen_R"), ("Lenker_innen_R", "Lenker_innen_L"),
    ("Lenker_innen_R", "Spindel_Tr8x2"), ("Finger_R", "Grundkoerper"), ("Finger_R", "Finger_L"),
    ("Finger_R", "Lenker_innen_R"), ("Finger_R", "Lenker_aussen_R"),
    ("Koppel_vorn_R", "Koppel_vorn_L"), ("Stift_Hebel_R", "Grundkoerper"),
]

if __name__ == "__main__":
    t0 = time.time()
    static_cache = {n: w.val() for n, (w, _) in g.build_parts(0.0).items() if n in STATIC}
    s_list = [g.S_MIN_MECH, -1.5, 0.0] + [round(x, 2) for x in
                                          [i * g.TRAVEL / 12 for i in range(1, 12)]] + \
             [g.TRAVEL, 58.5, 59.5, 60.5, g.S_STOP, g.S_STOP + 0.5]
    report = {"poses": []}
    for s in s_list:
        hits, shapes = check_pose(s, static_cache)
        cl = clearance(shapes, CLEAR_PAIRS)
        report["poses"].append({"s": s, "kollisionen": hits, "freigang": cl})
        flag = "OK" if not hits else "KOLLISION"
        print(f"s={s:6.2f}  {flag}  {hits if hits else ''}  ({time.time() - t0:.0f}s)", flush=True)
    # minimale Freigaenge im Arbeitsbereich 0..TRAVEL
    mins = {}
    for p in report["poses"]:
        if 0.0 <= p["s"] <= g.TRAVEL:
            for k, v in p["freigang"].items():
                mins[k] = min(mins.get(k, 1e9), v)
    report["min_freigang_arbeitsbereich"] = mins
    print("\nMinimaler Freigang im Arbeitsbereich (0..57,5 mm je Finger):")
    for k, v in sorted(mins.items(), key=lambda kv: kv[1]):
        print(f"  {v:6.2f} mm  {k}")
    json.dump(report, open(sys.argv[1] if len(sys.argv) > 1 else "check_report.json", "w"), indent=1)
