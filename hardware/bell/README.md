# Narrowed bell

[`homemy_glocke_schmal.step`](homemy_glocke_schmal.step) replaces the bell of the V2 model ([`hardware/cad/homemy.step`](../cad/README.md)): four quarter shells, narrowed to the owner's design limit of 2026-12-21. The owner confirmed the shape on a 3D preview on 2026-12-22. The bodies sit at their place in the assembly, so they line up with the V2 model when inserted at its origin. The service cover stays the V2 part.

| Body | Quarter |
| --- | --- |
| `Glocke_schmal_vorn_links`, `Glocke_schmal_vorn_rechts` | front, left and right of the robot |
| `Glocke_schmal_hinten_links`, `Glocke_schmal_hinten_rechts` | rear, with the service window |

- Made from V2 by [`tools/bell_shape/`](../../tools/bell_shape/README.md), which lists every change, the checks and the open points.
- File size: 9,666,078 bytes. SHA-256: `d716681107eeac3f3ee2bc355ce3ef49fbfbd7a63b205016d79424289ef99123`.
- Checked after reading the file back: four valid solids, never above the limit, wall as thick as in V2. Calculated only, not printed yet.
- Rollback: the V2 bell in `homemy.step` is unchanged. With it the arm's body model does not hold ([`hardware/arm-body-model/`](../arm-body-model/README.md)).

The file is stored directly in Git, not in LFS.
