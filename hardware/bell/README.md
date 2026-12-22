# Narrowed bell

Replaces the bell of the V2 model ([`hardware/cad/homemy.step`](../cad/README.md)), narrowed to the owner's design limit of 2026-12-21. The owner confirmed the shape on a 3D preview on 2026-12-22. The bodies sit at their place in the assembly, so they line up with the V2 model when inserted at its origin.

| File | Content | Size, SHA-256 |
| --- | --- | --- |
| [`homemy_glocke_schmal.step`](homemy_glocke_schmal.step) | four quarter shells: `Glocke_schmal_vorn_links`, `_vorn_rechts`, `_hinten_links`, `_hinten_rechts` | 3,158,290 bytes, `3f3b32db3f7dff58c1856a287d83f04b6cee0cf13df9e2a7103fbedcc94ee5bc` |
| [`homemy_glocke_schmal_einteilig.step`](homemy_glocke_schmal_einteilig.step) | the same bell in one piece | 2,684,526 bytes, `9b949a8e1a175376131faff5d24a9a58fd4b50fd6c9b7c2bce6b471b3f826133` |

**No joints.** On the owner's request (2026-12-22) all joints of V2 are left out: the lap strips at the four upright seams and the tongue with its support at the upper edge. The owner designs new ones. The service window with its four screw tabs stays, and the V2 cover still fits.

## Facts for new joints

STEP frame: x right, y forward, z up, floor at z = −42 mm.

| Place | Value |
| --- | --- |
| Upright seams | flat faces in the planes x = 0 and y = 0, from z = 189 to 475 mm; at the rear the window interrupts the seam |
| Wall | 3.2 mm measured level, 2.9 to 3.2 mm square to its face |
| Upper edge | z = 475 mm (517 mm above the floor), 350 × 275 mm outside with R 65, 343.6 × 268.6 mm inside with R 61.8 |
| Tower shell above it (V2) | same outline and wall, its lower edge also at z = 475 mm |
| Lower edge | z = 189 mm (231 mm above the floor), 500 × 400 mm outside with R 100 |

V2's tongue was exactly as large as the inside of the tower shell, without any play. V2's upright strips overlapped the neighbouring wall above the service window.

## Status

- Made and checked with [`tools/bell_shape/`](../../tools/bell_shape/README.md): valid solids, flat seams, never above the limit. Calculated only, not printed.
- The version with V2's joints is in commit `efc74cf`.
- Rollback: the V2 bell in `homemy.step` is unchanged. With it the arm's body model does not hold ([`hardware/arm-body-model/`](../arm-body-model/README.md)).

The files are stored directly in Git, not in LFS.
