# Arm body model

[`homemy.yaml`](homemy.yaml) is HomeMy's body model for the arm planning. It uses format 1 of the arm repository [`chris01-byte/roboterarm-robstride`](https://github.com/chris01-byte/roboterarm-robstride), defined in its `contracts/koerpermodell.md`. The arm planning keeps every arm link out of these boxes. The floor, the table and objects are not part of it; the planning adds them.

Frame: ROS `base_footprint`, x forward, y left, z up, origin on the floor below the robot centre, metres, lift at the top. Each box encloses the real part.

## Parts and sources

| Box | Covers | Source |
| --- | --- | --- |
| `sockel` | base tray, drive wheels, posts, STL-27L and the open band, up to 0.24 m | STEP V2, x +5 mm |
| `glocke_01` to `glocke_28` | bell from 0.24 to 0.52 m in 1 cm bands ([`tools/arm_body_model/bell_bands.py`](../../tools/arm_body_model/bell_bands.py)) | y: the bell's design limit ([robot geometry](../../docs/knowledge/robot-geometry.md)), each band at its widest; x: STEP V2, +5 mm |
| `turm` | tower shell, 0.52 to 1.016 m | STEP V2 (x ±0.138, y ±0.175), x +2 mm |
| `deck` | removable top deck, 1.016 to 1.148 m | 0.353 × 0.278 m |
| `oak` | OAK pod and OAK-D-S2, up to 1.291 m | STEP V2, +5 mm |
| `l2` | Unitree L2 on its 20° wedge at the tower front | 75 × 75 × 65 mm tilted 20°, mounting face centre about 0.975 m, 5 to 10 mm margin, below the deck edge |
| `arm_rechts_*`, `arm_links_*` | each arm link hanging in rest, moving with the lift | arm repository meshes, +10 mm, [`tools/arm_body_model/rest_boxes.py`](../../tools/arm_body_model/rest_boxes.py) |

An arm's own boxes are hidden from its own planning (`gehoert_zu`). The other arm counts only while it hangs in rest; format 1 does not cover both arms moving at once.

## Check

In the arm repository, `src/roboterarm_planning`:

```bash
python3 -m roboterarm_planning.koerper_pruefen <path>/hardware/arm-body-model/homemy.yaml
```

It counts every pose twice: the exact surface of the arm with the gripper half open as drawn, and the collision shapes MoveIt plans with, gripper fully open. A contact of either one fails the check. The whole check takes about half a minute.

Result on 2026-12-21 (Simulation, arm `main` since `62e6405`, lift at the top):

| Poses | Count | Exact surface, closest | MoveIt's shapes, closest |
| --- | --- | --- | --- |
| Fixed poses (SRDF) | 5 | 11 mm, the hand to the bell in rest | 10 mm, the same |
| Calibration poses | 24 | 36 mm, link 1 to the top deck | 20 mm, link 2 to the tower |
| Work at the table | 258 | 27 mm, link 2 to the tower in one grasp | 20 mm, link 2 to the top deck |

No contact. The left arm gives the same fixed and calibration results; the body is symmetric.

Lowering the lift, with the gripper open:

| Pose | Free down to | Touches at |
| --- | --- | --- |
| Rest | 0.055 m | 0.06 m |
| "Camera front" (J4 50°, J5 90°) | 0.18 m | 0.185 m |
| "Carry", "ready", "carry at the table" | whole travel, 0.25 m | – |

Rules that follow:

- In rest the lift goes down at most 0.05 m, in "camera front" at most 0.15 m. The lift control and the movement gate have to enforce it.
- While the arm hangs, J5 never turns: the open fingers reach 7 cm to each side, and MoveIt's shapes then touch the bell (the exact surface keeps 5 mm). From rest, J4 lifts to 50° first, then J5 turns (arm repository, `contracts/gelenke.md`).

## Open points

- The model encloses the narrowed bell ([`homemy_glocke_schmal.step`](../bell/homemy_glocke_schmal.step), never above the design limit). With the V2 bell, up to 21 mm wider, it does not hold.
- Not in the model: the lift carriage and its rails, cables, handles. Their geometry is not known yet.
- The L2 box is drawn from the sensor size. Once the wedge bracket is built, its real size replaces the estimate.

## Rollback

The model is under version control. If a change fails the check, the previous version stays in use. The arm planning refuses a missing or faulty file and never falls back to its example on its own.
