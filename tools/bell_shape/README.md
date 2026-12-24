# Bell shape

Builds the narrowed bell from the V2 bell in [`hardware/cad/homemy.step`](../../hardware/cad/homemy.step) and its design limit ([robot geometry](../../docs/knowledge/robot-geometry.md)) and writes the STEP files in [`hardware/bell/`](../../hardware/bell/README.md). Offline, no ROS.

```bash
python3 tools/bell_shape/narrow_bell.py hardware/cad/homemy.step hardware/bell
```

```bash
python3 tools/bell_shape/check_bell.py hardware/bell hardware/cad/homemy.step
```

Each takes one to two minutes. Tested with Python 3.12, numpy 2.5, scipy 1.18 and cadquery-ocp 8.0.1; the check also needs trimesh and open3d. The V2 model comes from Git LFS (`git lfs pull`).

## Shape

V2 is a rectangle with corner arcs at every height. The script reads its half-width, half-depth and corner radius and builds the shell new, one smooth face per wall section.

| Part of the bell | Against V2 |
| --- | --- |
| Side walls | up to 25.5 mm further in per side, most at 0.39 m above the floor |
| Corners | quarter ellipse instead of quarter circle, radius at least 36 mm |
| Depth, wall, lower and upper outline, service window | the same; the window edge moves in depth by at most 0.7 mm at its upper corners |
| Screw tabs of the window | the same, but the holes sit 0.1 mm further in: V2 drills them exactly tangent to the rounded rim |
| Joints | left out: lap strips at the upright seams, tongue and support at the upper edge |

The width follows the limit from `tools/arm_body_model/bell_bands.py`. To get a wall without waves the curve only falls towards the top, has one turning point, and stays up to 5.4 mm per side below the limit. To change the shape, change the limit there, run both scripts, and check the arm's body model again ([`hardware/arm-body-model/`](../../hardware/arm-body-model/README.md)).

## Limits

- Calculated, not printed or measured.
- The service cover is not in the files: the V2 cover fits, its upper corners stand off by at most 0.7 mm.
- The aluminium frame inside keeps 5 mm to the bell at its corners (7 mm in V2). Battery, computer and cables are not drawn in V2, so nothing was checked against them. New joints on the inside need their own check against the frame.
