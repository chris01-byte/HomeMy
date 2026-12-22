# Unitree L2 through the tower front

Status: accepted by the owner on 2026-12-22. Replaces the depth, height and wedge of mount A in the [L2 decision](2026-12-20-4d-lidar-on-tower.md); sensor, tilt and role stay. Calculated only, nothing printed or mounted. Parts: [`hardware/l2-mount/`](../../hardware/l2-mount/README.md).

## Context

With Unitree's dimensions, mount A (scan point 0.18 m ahead of the centre) put the housing 12 mm into the closed tower wall. Moving it forward would have made it stand out 83 mm. The owner wants it to stand out as little as possible. The tower is 3D printed, so its front can get an opening.

## Decision

The L2 looks through a round opening in the tower front; its rear part, the holder and the cable are inside.

| Quantity | Value |
| --- | --- |
| Scan point | x = 0.155 m, y = 0, z = 0.950 m (25 mm further back and 10 mm lower than before) |
| Axis | 20° down, cable outlet downwards |
| Centre of the mounting face (origin of the point cloud) | x = 0.1132 m, z = 0.9652 m |
| Opening | Ø 86 mm, centre at z = 0.956 m: at least 2.5 mm of air when the L2 is pushed straight through from inside, at any head position |
| Visor band | flush with the tower front, x = 0.1375 m |
| Stands out | 38 mm; 24 mm behind the front edge of the base |
| Free depth inside | about 75 mm behind the front for housing, holder and cable |

STEP heights are 42 mm lower.

![Dimensions for the opening and the holder](2026-12-22-l2-in-tower-front/masse.png)

Not selected: in front of the closed wall (stands out 83 mm); 30 mm further back (only 2 mm of tolerance); 40 mm (blind in front of the base); 0.85 m high (no better view, inside the arms' table work zone).

## Evidence

`tools/lidar_study/einbautiefe.py`, with the narrowed bell and both arms in rest. A beam counts only if a bundle of 20 mm diameter passes; that width is assumed.

| Scan point x | Floor visible from, ahead of the base | ±70° | ±75° | ±80° |
| --- | --- | --- | --- | --- |
| 0.180 m, z 0.96 (before) | 2.0 cm | 100 % | 85 % | 70 % |
| **0.155 m** | **3.0 cm** | **100 %** | **91 %** | **2 %** |
| 0.148 m | 3.2 cm | 100 % | 93 % | 0 % |
| 0.146 m | 3.2 cm | 100 % | 4 % | 0 % |
| 0.144 m | 5.0 cm | 59 % | 0 % | 0 % |
| 0.140 m | 16 cm | 0 % | 0 % | 0 % |

The angles hold at 0.6 m from the centre, 0.3 to 1.2 m high.

- The bell does not limit the view; the edge of the opening does.
- The sensor may sit up to 7 mm too deep before the view to the side suffers. A tilt error of 2° changes nothing that matters.
- Table top, wall shelf, wall cabinet, drawer, chair and shoe are seen from 2 m down to contact.
- Table edge in one full head turn (0.23 s, 4.36 Hz), 196 clouds: at most 9.5 mm and 3.2°, 95 % within 6.5 mm and 0.7°.

## Impact

- The housing lies inside the L2 box of `hardware/arm-body-model/homemy.yaml` or inside the tower. The file needs no change; the box could end at x = 0.185 m instead of 0.230 m.
- The front segment of the tower shell gets the opening and an inside holder, both in `hardware/l2-mount/`. `homemy.step` is unchanged. The owner designs how the segment is fixed to the robot; the pose of the L2 depends on it.
- To the side the L2 sees nothing beyond about ±75 to 80°. Turning on the spot depends on what the costmap has seen before, as the obstacle-protection contract already requires.
- The L2 gives off part of its 10 W inside the tower. The manual allows at most 85 °C at its bottom.

## Validation

Simulation and CAD only. The CAD shows no part in the space behind the opening, but battery, computer and cables are not drawn in it. The housing was modelled from the dimension drawing in Unitree's manual.

## Risks and Rollback

- Check hole pattern and housing shape on the real device before printing the final front.
- Temperature is measured in stage D2.
- Rollback: a closed front segment, and the L2 in front of it on a wedge with the scan point at x = 0.200 m.
