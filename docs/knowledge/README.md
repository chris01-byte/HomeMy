# HomeMy knowledge

Facts that later work builds on: the robot's body, its sensors, the arm integration and the table approach. Every value names its source:

| Source | Meaning |
| --- | --- |
| CAD | Read from `hardware/cad/homemy.step`, STEP V2 of 2026-11-16 |
| Simulation | Computed with `tools/lidar_study/` or in `chris01-byte/roboterarm-robstride` |
| Assumed | A datasheet value or an estimate that still needs measuring |
| Measured | Nothing yet |

A measurement on the built robot replaces a CAD or simulation value here. Note the date and the method next to it.

| File | Content |
| --- | --- |
| [robot-geometry.md](robot-geometry.md) | Frames, body by height, wheels, sensor and arm positions, footprint |
| [sensors.md](sensors.md) | STL-27L, OAK-D-S2, Unitree L2 and the wrist camera: placement, coverage, limits |
| [table-approach.md](table-approach.md) | Standing distance, table edge, grasping and carrying at a table |
| [arm-integration.md](arm-integration.md) | The shared arm repository: interfaces, simulated capabilities, open points |

Decisions stay in `docs/decisions/` and contracts in `contracts/`. This folder records what is known, not what is chosen. Images from the L2 study are in [`docs/decisions/2026-12-20-4d-lidar-on-tower/`](../decisions/2026-12-20-4d-lidar-on-tower/).
