# Bell shape

Narrows the V2 bell of [`hardware/cad/homemy.step`](../../hardware/cad/homemy.step) to its design limit ([robot geometry](../../docs/knowledge/robot-geometry.md)) and writes the four quarter shells as STEP: [`hardware/bell/homemy_glocke_schmal.step`](../../hardware/bell/homemy_glocke_schmal.step). Offline, no ROS.

```bash
python3 tools/bell_shape/narrow_bell.py hardware/cad/homemy.step hardware/bell/homemy_glocke_schmal.step
```

```bash
python3 tools/bell_shape/check_bell.py hardware/bell/homemy_glocke_schmal.step hardware/cad/homemy.step
```

Each takes one to two minutes. Tested with Python 3.12, numpy 2.5, scipy 1.18 and cadquery-ocp 8.0.1; the check also needs trimesh and open3d. The model comes from Git LFS (`git lfs pull`).

## What changes

| Part of the bell | Change against V2 |
| --- | --- |
| Side walls | up to 25.5 mm further in per side, most at 0.39 m above the floor |
| Corners | quarter ellipse instead of quarter circle, radius at least 36 mm |
| Front and rear middle, up to 133 mm beside the centre | nothing in width; the wall moves at most 0.6 mm in depth at the upper corners of the service window |
| Depth, wall thickness, seams, lower edge, upper edge with its tongue | nothing |
| Two upper screw holes of the service window | 0.1 mm further in: V2 drills them exactly tangent to the edge of their tab |

The width follows the limit from `tools/arm_body_model/bell_bands.py`. To get a wall without waves the curve only falls towards the top, has one turning point, and stays up to 5.4 mm per side below the limit (1.4 mm on average). To change the shape, change the limit there, run both scripts, and check the arm's body model again ([`hardware/arm-body-model/`](../../hardware/arm-body-model/README.md)).

## Method

V2 is a rectangle with corner arcs at every height, and its wall faces end exactly where the arcs begin. Every point keeps its distance to the outer face and its way along the wall while the outline moves. The topology stays. Faces and edges that do not move stay as they are in V2; the others become splines through the moved points, to 0.006 mm.

## Limits

- Calculated, not printed or measured.
- The service cover is not in the file: the V2 cover fits, its upper corners stand off by at most 0.6 mm.
- Taken over from V2 and not repaired: above the service window the lap strip of the left rear quarter overlaps the wall of the right one, 5 mm wide and 58 mm high (751 mm³).
- Battery, computer and cables are not drawn in V2, so nothing was checked against them.
