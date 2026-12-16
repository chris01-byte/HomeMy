"""Kollisions- und Freigangspruefung ueber den gesamten Hub."""
import itertools
import json
import sys
import time

import greifer_modell as g

# Paare mit gewollter Beruehrung / Presssitz (Bohrung = Nenndurchmesser)
ALLOWED = [
    ("Stift_", "Koppel_"),                 # 3-mm-Stift im 2,9-mm-Presssitz der Koppel
    ("Spindel_Tr10x2", "Mutter_Tr10x2"), ("Spindel_Tr10x2", "Stellring"), ("Spindel_Tr10x2", "Lager_608"),
    ("Lager_608", "Stellring"), ("Lager_608", "Grundkoerper"),
    ("Mutter_Tr10x2", "Mutternschlitten"),
    ("XL330_", "XL330_"), ("XL330_Abtriebsscheibe", "Mitnehmer"), ("XL330_Gehaeuse", "Servoplatte"),
    ("XL330_Gehaeuse", "Servohaube"),
    ("Stellring_oben", "Mitnehmer"),      # Gewindestift liegt im Schlitz des Mitnehmers an
    ("Servoplatte", "Grundkoerper"), ("Servoplatte", "Servohaube"),
    ("M3x35_Zuganker", "Servohaube"), ("M3x35_Zuganker", "Servoplatte"), ("M3x35_Zuganker", "Grundkoerper"),
    ("Greifpad", "Finger"),
    ("Greifpad_R", "Greifpad_L"),         # Pads beruehren sich bei s=0 (gewollt)
]
STATIC = {"Grundkoerper", "Servoplatte", "Servohaube", "Mitnehmer", "Stellring_oben", "Stellring_unten",
          "Lager_608ZZ", "Spindel_Tr10x2", "XL330_Gehaeuse", "XL330_Abtriebsscheibe", "XL330_Gegenlager_Achse",
          "XL330_Gegenlager_Scheibe"} | {f"M3x35_Zuganker_{i}" for i in range(1, 5)}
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
    for a, b in itertools.combinations(list(shapes), 2):
        if a in STATIC and b in STATIC and s != 0.0:
            continue   # statische Paare nur einmal pruefen
        if allowed(a, b) or not bbox_overlap(boxes[a], boxes[b]):
            continue
        v = shapes[a].intersect(shapes[b]).Volume()
        if v > TOL:
            hits.append((a, b, round(v, 3)))
    return hits, shapes


def clearance(shapes, pairs):
    return {f"{a} | {b}": round(shapes[a].distance(shapes[b]), 2) for a, b in pairs if a in shapes and b in shapes}


CLEAR_PAIRS = [
    ("Mutternschlitten", "Grundkoerper"), ("Mutternschlitten", "Lenker_innen_R"),
    ("Mutternschlitten", "Stellring_unten"), ("Mutter_Tr10x2_SW17", "Grundkoerper"),
    ("Spindel_Tr10x2", "Mutternschlitten"), ("Spindel_Tr10x2", "Grundkoerper"), ("Spindel_Tr10x2", "Koppel_vorn_R"),
    ("Koppel_vorn_R", "Grundkoerper"), ("Koppel_vorn_R", "Mutternschlitten"),
    ("Lenker_innen_R", "Grundkoerper"), ("Lenker_aussen_R", "Grundkoerper"),
    ("Lenker_innen_R", "Lenker_aussen_R"), ("Lenker_innen_R", "Lenker_innen_L"),
    ("Lenker_innen_R", "Spindel_Tr10x2"), ("Finger_R", "Grundkoerper"), ("Finger_R", "Finger_L"),
    ("Finger_R", "Lenker_innen_R"), ("Finger_R", "Lenker_aussen_R"),
    ("Koppel_vorn_R", "Koppel_vorn_L"), ("Stift_Hebel_R", "Grundkoerper"),
    ("Mitnehmer", "Grundkoerper"), ("Mitnehmer", "Servoplatte"), ("Stellring_unten", "Grundkoerper"),
    ("Stellring_oben", "Grundkoerper"),
]

if __name__ == "__main__":
    t0 = time.time()
    static_cache = {n: w.val() for n, (w, _) in g.build_parts(0.0).items() if n in STATIC}
    s_list = [g.S_MIN_MECH, -1.25, 0.0] + [round(i * g.TRAVEL / 12, 2) for i in range(1, 12)] + \
             [g.TRAVEL, g.TRAVEL + 1, g.TRAVEL + 2, g.S_STOP, g.S_STOP + 0.5]
    report = {"poses": []}
    for s in s_list:
        hits, shapes = check_pose(s, static_cache)
        cl = clearance(shapes, CLEAR_PAIRS)
        report["poses"].append({"s": s, "kollisionen": hits, "freigang": cl})
        print(f"s={s:6.2f}  {'OK' if not hits else 'KOLLISION'}  {hits if hits else ''}  ({time.time() - t0:.0f}s)",
              flush=True)
    mins = {}
    for p in report["poses"]:
        if 0.0 <= p["s"] <= g.TRAVEL:
            for k, v in p["freigang"].items():
                mins[k] = min(mins.get(k, 1e9), v)
    report["min_freigang_arbeitsbereich"] = mins
    print(f"\nMinimaler Freigang im Arbeitsbereich (0..{g.TRAVEL} mm je Finger):")
    for k, v in sorted(mins.items(), key=lambda kv: kv[1]):
        print(f"  {v:6.2f} mm  {k}")
    json.dump(report, open(sys.argv[1] if len(sys.argv) > 1 else "check_report.json", "w"), indent=1)
