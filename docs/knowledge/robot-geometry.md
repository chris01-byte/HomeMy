# Robot geometry

Source: CAD (STEP V2) unless marked. Read and sliced with `tools/lidar_study/step_lesen.py` on 2026-12-20.

## Frames

- **base_footprint (ROS):** x forward, y left, z up. Origin on the floor below the robot centre. Metres.
- **STEP:** x right, y forward, z up, millimetres. The floor lies at z = −42 mm.
- **Conversion:** x_ros = y_step / 1000, y_ros = −x_step / 1000, z_ros = (z_step + 42) / 1000.
- **Arm frame (arm repository):** x forward, y left, origin on the J1 axis of the right arm. The robot centre lies at +0.26 m in y.

## Body by height

| Height above floor | Part | Width × depth | Note |
| --- | --- | --- | --- |
| 0 to 0.13 m | base tray with drive | 0.50 × 0.40 m | |
| 0.14 to 0.25 m | open band | posts and wheels only | the STL-27L scans through it; must stay open |
| 0.25 to 0.49 m | bell | narrows from 0.50 × 0.40 to 0.354 × 0.278 m | STEP V2 bell; see below |
| 0.53 to 1.016 m | tower shell | 0.35 × 0.276 m | front face at x = +0.138 m |
| 1.016 to 1.148 m | removable top deck | 0.353 × 0.278 m | |
| 1.15 to 1.20 m | OAK pod | | |
| 1.20 to 1.29 m | OAK-D-S2 | | highest point, 1.291 m |

**Narrowed bell, design limit (owner's decision, 2026-12-21):** the bell was narrowed after V2 to give the hand room. It narrows evenly: at no height may it be wider than straight lines through these points.

| Height | Half-width, at most |
| --- | --- |
| 0.24 m | 0.2500 m |
| 0.28 m | 0.2415 m |
| 0.32 m | 0.2229 m |
| 0.36 m | 0.2009 m |
| 0.40 m | 0.1825 m |
| 0.44 to 0.52 m | 0.1750 m |

HomeMy's body model for the arm follows this line in 1 cm bands ([`hardware/arm-body-model/`](../../hardware/arm-body-model/README.md)).

The owner confirmed the shape on 2026-12-22. It is drawn as four quarter shells and in one piece in [`hardware/bell/`](../../hardware/bell/README.md), without joints: the owner designs new ones. `homemy.step` itself still holds the V2 bell, which is up to 21 mm wider than the limit, most at 0.40 m.

| Clearance, exact surfaces (Simulation) | V2 bell | Narrowed bell |
| --- | --- | --- |
| Hand hanging in rest, in MoveIt's coarser shapes | 6 mm, 0.3 mm | 11 mm, 10 mm |
| Hand after a power loss in "camera front", gripper fully open | hits the bell, 14 mm deep | 5 mm |
| The same with the gripper half open, closed | 2 mm, 22 mm | 18 mm, 37 mm |
| Aluminium frame inside, at its corners (0.26 m high) | 7 mm | 5 mm |

## Drive and frame parts

| Part | x | y | z |
| --- | --- | --- | --- |
| Drive wheels, tyre Ø 0.153 m | +0.013 to +0.168 m | ±0.186 to ±0.213 m | 0 to 0.153 m |
| Aluminium posts 40 × 40 | −0.046 to −0.006 m | ±0.184 to ±0.224 m | 0.042 to 0.222 m |

**Turning point:** the drive wheels sit in the front half of the base, their axle at x = +0.0906 m. The robot turns around that point, not around the origin of base_footprint. Its rear corners (radius 0.10 m) swing out to 0.343 m from there, 9 cm beyond the side of the base; hanging arms reach 0.33 m. A planner needs its robot frame on the axle.

Two casters (Ø 30 mm) sit at x = −0.142 m, y ±0.170 m.

## Sensors and their positions

| Sensor | Position | Note |
| --- | --- | --- |
| STL-27L | housing x +0.133 to +0.179 m, centred, z 0.137 to 0.159 m | scan plane about 0.15 to 0.16 m |
| OAK-D-S2 | x −0.004 to +0.039 m, y −0.056 to +0.051 m, z 1.198 to 1.291 m | on the top deck, looking forward |
| Unitree L2, accepted, not mounted | scan point (0.155, 0, 0.950) m, axis 20° down; centre of the mounting face (0.1132, 0, 0.9652) m, Unitree's point cloud origin | through an opening Ø 86 mm in the tower front, centre 0.956 m high ([decision](../decisions/2026-12-22-l2-in-tower-front.md)); housing x 0.100 to 0.176 m, z 0.920 to 1.001 m |

## Arms

| Fact | Value | Source |
| --- | --- | --- |
| Shoulders (J1 axes) | 0.26 m left and right of the centre, level with it front to back | arm test scene (the STEP V2 arm draft shows about 0.275 m) |
| J1 base, lift at the top | 1.057 m above the floor | arm test scene |
| Lift travel | at least 0.25 m down | arm studies use 0, 0.12 and 0.25 m |
| Lift with arms down | rest: at most 0.05 m down (touches at 0.06 m); "camera front" (J4 50°): at most 0.15 m (touches at 0.185 m); "carry", "ready" and "carry at the table": whole travel | body-model check with the gripper open, 2026-12-21 |
| Arm hanging in rest | from 1.114 m down to 0.349 m, 0.179 to 0.31 m beside the centre | simulation |
| Clearance arm to tower in rest | 4 mm at the shoulder (z ≈ 1.07 m) | simulation |

## Footprint

| Configuration | x | y |
| --- | --- | --- |
| Body | −0.204 to +0.200 m | ±0.25 m |
| With arms hanging | −0.204 to +0.200 m | ±0.31 m |

The L2 reaches x = +0.176 m, less than the base. Arms in other poses reach further: the arm repository lists the poses.
