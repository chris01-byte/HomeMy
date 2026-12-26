# Two-finger parallel gripper

Parametric CadQuery design of a small two-finger parallel gripper: central trapezoidal
lead screw, nut carriage, coupler links and a parallelogram linkage that keeps the fingers
parallel. The project documents are in German.

| Folder | State |
|---|---|
| [`85mm-xl330/`](85mm-xl330/README.md) | **Current design.** 0–85 mm opening, DYNAMIXEL XL330-M077-T, Tr8x2 lead screw, 82 × 30 × 200 mm. |
| [`115mm-nema17-v1/`](115mm-nema17-v1/README.md) | First version, 0–115 mm opening, NEMA 17 pancake stepper. Too large for the arm; kept for reference. |

## Contents of `85mm-xl330/`

- `Greifer85_Baugruppe_*.step`: full assembly (closed, half open, open), one component per part.
- `Druckteile_STL/`, `Druckteile_STEP/`: printed parts in print orientation.
- `Bilder/auslegung.json`, `auslegung_diagramme.png`: kinematics, grip force, lead-screw and servo sizing.
- `Bilder/pruefbericht_kollision.json`: collision and clearance check over the full stroke.
- `Fertigung_Spindel_Tr8x2_Weiler_LZ280S.pdf`: how to cut the Tr8x2 lead screw on the lathe.
- `Skripte/`: `greifer_modell.py` (model), `analyse.py` (sizing), `check.py` (collisions),
  `export.py` (STEP/STL), `fertigung_spindel_pdf.py` (lathe PDF).
- `varianten/Tr10x2_verworfen/`: a Tr10x2 alternative that was evaluated and dropped.

## Driver

Grasp check and grip-force feedback: [`homemy_gripper`](https://github.com/chris01-byte/roboterarm-robstride/tree/main/src/homemy_gripper) in the arm repository, contract [`contracts/hardware/gripper-force-feedback.md`](../../contracts/hardware/gripper-force-feedback.md).

## Regenerating

The scripts need Python 3 with `cadquery`, `matplotlib` and `trimesh` (the PDF script needs
`reportlab`). Run them from `Skripte/`, for example `python export.py ..`.

## Safety

The gripper is an actuator. The usual HomeMy rule applies: no powered test without a person
present who has explicitly approved it (see [`AGENTS.md`](../../AGENTS.md)).
