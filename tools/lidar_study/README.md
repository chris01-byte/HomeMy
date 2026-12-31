# 4D LiDAR mounting study

Simulation behind [`docs/decisions/2026-12-20-4d-lidar-on-tower.md`](../../docs/decisions/2026-12-20-4d-lidar-on-tower.md). It answers where a Unitree L2 or L1 PM can sit on the HomeMy tower and what it sees, compared with today's STL-27L and OAK-D-S2.

No ROS and no hardware are needed. Everything runs offline.

## Inputs

| Input | Where |
| --- | --- |
| Robot geometry | `hardware/cad/homemy.step` (STEP V2, Git LFS: `git lfs pull`) |
| Arm geometry and joint limits | `chris01-byte/roboterarm-robstride`, cloned next to this repository or given by `ROBOTERARM_SRC` (its `src/` folder) |
| Generated mesh | `build/lidar_study/` or `LIDAR_STUDY_OUT`; not committed |

Python 3.12 with `numpy scipy trimesh shapely rtree networkx pyyaml matplotlib open3d xacro cadquery-ocp`. Open3D needs `libegl1` and `libgl1` on Ubuntu.

## Run

```bash
python tools/lidar_study/step_lesen.py hardware/cad/homemy.step build/lidar_study
```

```bash
cd tools/lidar_study && python faelle.py results/faelle.json && python kante.py results/kante.json && python armkonflikt.py results/armkonflikt.json
```

```bash
cd tools/lidar_study && python diagramme.py ../../docs/decisions/2026-12-20-4d-lidar-on-tower && python schaubilder.py /tmp
```

## Scripts

| Script | Purpose |
| --- | --- |
| `step_lesen.py` | Reads the STEP assembly: part names, positions, triangle mesh |
| `welt.py` | Scene in `base_footprint` (x forward, y left, z up): body without the old arm draft, both current arms at their shoulders |
| `strahlen.py` | Ray casting with Open3D; a fixed robot scene plus a changing environment |
| `abtastung.py` | Scan patterns of L2 and L1 PM, household test scenes |
| `sicht.py` | Geometric coverage of the driving corridor, floor and table edge |
| `faelle.py` | Detection distance for 8 household cases, 4 mounts, 2 sensors, 2 time windows |
| `kante.py` | Table edge estimate (distance, direction, height) while approaching |
| `armkonflikt.py` | Whether an arm reaches the sensor housing |
| `einbautiefe.py` | View past bell, base and the opening in the tower front, by mounting depth ([decision](../../docs/decisions/2026-12-22-l2-in-tower-front.md)). Its figures use the narrowed bell from `hardware/bell/` in place of the V2 bell |
| `filterpruefung.py` | Checks the obstacle filter and the table edge of `src/homemy_l2` against the real surfaces of body and arms and the household scenes |
| `testfahrten.py` | Lets a virtual robot drive at household obstacles with the real protection code of `src/homemy_l2`; results in [`results/testfahrten.md`](results/testfahrten.md) |
| `lagefehler.py` | How far off lies what the L2 remembers, with the wheels alone, with the gyro, and with the small LiDAR: along recorded drives of the counter-check; results in [`results/testfahrten.md`](results/testfahrten.md#von-einer-schwelle-verdreht-dann-zurück) |
| `tischanfahrt.py` | The whole task at a straight or round table, worktop, shelf, or cupboard with a virtual robot: approach to take something or to put it down, stand, back, turn away, drive off; results in [`results/tischanfahrt.md`](results/tischanfahrt.md) |
| `wegfahren.py` | `/table_leave` where the robot knows no table: beside furniture in the homes of others, and after a restart at its place at a table; results in [the same file](results/tischanfahrt.md#ein-tisch-den-er-nicht-kennt) |
| `tischfahrt.py` | The same in the whole simulation of `tools/fahrsimulation`: real programs, Nav2, a kitchen between wall and fridge with a straight or a round table, or a cupboard with an open door. The cases `hilfe…` try the guide `python3 -m homemy_l2 fahrt tisch` with a played person who reads, types, measures, pushes, and disturbs. Needs ROS |
| `kuenstlicher_l2.py` | Sends these scenes over UDP as a synthetic L2 (package `src/homemy_l2`); `--roboter ruhe` adds the robot model |
| `bild.py`, `ansichten.py`, `schaubilder.py`, `diagramme.py` | Renders and charts |

## Model assumptions

- Scan patterns:
  - L2: 5.55 Hz head, 216 Hz mirror, 64 000 points/s, 96° around the axis.
  - L1 PM: 11 Hz head, 180 Hz mirror, 21 600 points/s, 90° around the axis.
  - Both: range noise of 1 cm standard deviation (accuracy specified as 2 cm).
- Surfaces are ideal reflectors. Glass, mirrors and black materials are not modelled.
- The OAK is modelled geometrically: 20° tilt, 80 × 55° field of view, depth from 0.35 m. These values are assumed, not measured.
- The STEP V2 bell is 15 to 33 mm wider than the narrowed bell in the arm repository's test scene. The wider one is used, which is conservative.
- Points on the robot itself are removed by the hit id. A real system needs a self filter for the body and the moving arms.
