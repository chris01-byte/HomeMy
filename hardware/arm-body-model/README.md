# Arm body model

[`homemy.yaml`](homemy.yaml) is HomeMy's body model for the arm planning. It uses format 1 of the arm repository [`chris01-byte/roboterarm-robstride`](https://github.com/chris01-byte/roboterarm-robstride), defined in its `contracts/koerpermodell.md`. The arm planning keeps every arm link out of these boxes. The floor, the table and objects are not part of it; the planning adds them.

Frame: ROS `base_footprint`, x forward, y left, z up, origin on the floor below the robot centre, metres, lift at the top. Each box encloses the real part.

## Parts and sources

| Box | Covers | Source |
| --- | --- | --- |
| `sockel` | base tray, drive wheels, posts, STL-27L and the open band, up to 0.24 m | STEP V2, x +5 mm |
| `glocke_1` to `glocke_6` | bell from 0.24 to 0.52 m | y: the narrowed bell ([robot geometry](../../docs/knowledge/robot-geometry.md)), each band at its widest; x: STEP V2, +5 mm |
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

Result on 2026-12-21 (Simulation, arm branch `claude/a9-koerpermodell`, lift at the top):

| Poses | Count | Closest |
| --- | --- | --- |
| Fixed poses (SRDF) | 5 | "camera front": wrist 1 mm from `glocke_3` |
| Calibration poses | 24 | 36 mm, link 1 to the top deck |
| Work at the table | 258 | 27 mm, link 2 to the tower in one grasp |

No contact. The left arm gives the same fixed and calibration results; the body is symmetric.

The arm's planning flow check `ablauf_planung.py` also passes with this model (variable `ROBOTERARM_KOERPER` set): 22 of 30 places graspable, as with the arm's example, and a full grasp runs clear.

Lowering the lift with the right arm hanging:

| Lift lowered | Rest | "Camera front" | "Carry", "ready", "carry at the table" |
| --- | --- | --- | --- |
| 0 | 11 mm | 1 mm | at least 36 mm |
| 0.005 m | 11 mm | touches | at least 36 mm |
| 0.05 m | 4 mm | touches | at least 36 mm |
| 0.08 m | touches | touches | at least 36 mm |
| 0.12 m, 0.25 m | touches | touches | at least 36 mm |

Rule that follows: the lift goes down only with both arms out of rest and "camera front"; in rest at most 0.05 m. The lift control and the movement gate have to enforce it.

## Open points

- "Camera front" keeps only 1 mm to the bell box at 0.32 to 0.36 m. The box takes the widest point of that band, so the real gap is somewhat larger, but the narrowed bell profile within the band is not drawn anywhere. Either narrow the bell there by about 1 cm or turn the hand differently in that pose.
- The STEP still shows the V2 bell, which is 15 to 33 mm wider at 0.30 to 0.42 m. Built as V2, the hanging arm touches it. The model assumes the narrowed bell.
- Not in the model: the lift carriage and its rails, cables, handles. Their geometry is not known yet.
- The L2 box is drawn from the sensor size. Once the wedge bracket is built, its real size replaces the estimate.

## Rollback

The model is under version control. If a change fails the check, the previous version stays in use. The arm planning refuses a missing or faulty file and never falls back to its example on its own.
