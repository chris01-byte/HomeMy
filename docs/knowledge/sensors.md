# Sensors

Roles are set in [`contracts/hardware/obstacle-protection.md`](../../contracts/hardware/obstacle-protection.md) and the [L2 decision](../decisions/2026-12-20-4d-lidar-on-tower.md). This file keeps the numbers behind them.

## STL-27L

| Fact | Value | Source |
| --- | --- | --- |
| Position | front of the base, turning axis 0.160 m ahead of the centre, centred | CAD |
| Scan plane | 0.164 m above the floor | CAD |
| Blind sectors with the slotted ring | ±73 to 76°, ±127 to 138°, ±157 to 160° (0° forward), 90.4 % free | CAD, slot decision of 2026-11-16 |
| Free directions without the ring | 87 % at 0.15 m, 94 % at 0.16 m | simulation |
| Blind sectors at 0.15 m | 103 to 114°, 127 to 141°, 223 to 234°, 247 to 258° (0° forward, 90° left) | simulation |
| Blind sectors at 0.16 m | 127 to 137°, 223 to 234° | simulation |

The plane passes through the open band between base and bell, so the scanner also sees behind the robot. Posts and wheels block the rear diagonals; straight behind is free. With the lift lowered 0.25 m, free directions drop to 83 % at 0.15 m, because the hanging arms come into the plane.

It sees no overhang. A table top, wall shelf, wall cabinet, open drawer or chair seat is invisible; of a chair it sees only the legs.

## OAK-D-S2 (head camera)

| Fact | Value | Source |
| --- | --- | --- |
| Height | 1.20 to 1.29 m | CAD |
| Good depth range | from about 0.8 m | Luxonis |
| Field of view, tilt | about 80 × 55°, 20° down | assumed |
| Floor visible from | about 0.95 m ahead of the base | simulation with the assumed values |
| Overhangs lost when close | last 0.05 to 0.65 m (table 0.30 m, chair seat 0.65 m) | simulation with the assumed values |

With one fixed tilt it cannot hold a table edge directly in front and objects on the table at the standing position. With 20° tilt it sees neither; the edge leaves the image about 0.47 m ahead of the centre. With 55° tilt it sees both, but then it sees table height only within about 0.95 m and the floor only within about 2.4 m.

Role: object detection, reporting a position to about 5 cm. It is no protection input.

## Unitree L2 (accepted, not mounted)

| Fact | Value | Source |
| --- | --- | --- |
| Field of view | 360 × 96°, a hemisphere around its axis plus 6°; only in wide-angle mode (work mode bit 0 = 1), otherwise 90°. A very small gap lies exactly on the axis | Unitree [manual v1.1](https://oss-global-cdn.unitree.com/static/Unitree%204D%20LiDAR%20L2%20User%20Manual.pdf), `unilidar_sdk2` |
| Scan | head 5.55 Hz, mirror 216 Hz, 64 000 points/s, densest along the axis | Unitree |
| Head speed of one real device | 4.36 Hz; half a turn, which covers every direction once, then takes 0.115 s | real recording (openl2) |
| Range, accuracy | 0.05 to 30 m, ≤ 2 cm | Unitree |
| Size, weight | round, Ø 75 mm, 65 mm high, 230 g; 4 × M3, 6 mm deep; scan point 44.5 mm above the mounting face | manual; 44.5 mm also in a real recording |
| Interface | Ethernet, UDP: L2 192.168.1.62 port 6101 to host 192.168.1.2 port 6201, changeable; on a port of its own on the PC ([ANSCHLUSS.md](../../hardware/l2-mount/ANSCHLUSS.md)) | manual; decision of 2026-12-22 |
| Data rate | about 2.5 Mbit/s: 216 point packets of 1044 bytes and 250 to 500 IMU packets of 80 bytes per second | calculated; sizes from a real recording ([openl2](https://github.com/exoad/openl2)) |
| Driver | HomeMy's own, [`src/homemy_l2`](../../src/homemy_l2/README.md), tested only with a synthetic L2 ([decision](../decisions/2026-12-22-own-l2-driver.md)) | decision |
| Internal clock | runs at about half real time in two independent measurements, so its time stamps need a correction | [Kovari fork](https://github.com/Kovari-Industries/unilidar_sdk2), [openl2](https://github.com/exoad/openl2) |
| Supply | 12 V DC, 10 W at 25 °C, up to 13 W (1.1 A) while heating; the manual names 1 A. From the 12 V converter of the computer, an isolated Victron Orion-Tr 48/12 set to 12.0 V, 11.5 to 15 W at the battery side ([ANSCHLUSS.md](../../hardware/l2-mount/ANSCHLUSS.md)) | manual; owner, 2026-12-31. Before: a converter of its own (2026-12-22) |
| Start | below 30 °C ambient it heats itself first and sends no points until it is warm; one user reports 30 to 50 s | manual, Kovari fork |
| Mount | through an opening in the tower front, scan point 0.155 m ahead of the centre and 0.950 m high, axis 20° down; stands out 38 mm; up to 7 mm of tolerance to the rear | [decision](../decisions/2026-12-22-l2-in-tower-front.md) |
| Coverage at 0.6 m, 0.3 to 1.2 m high | full to ±70° from forward, 91 % at ±75°, almost none from ±80° | simulation |
| Floor | visible from 3 cm ahead of the base | simulation |
| Own body in the field of view | tower and base 7.4 %, arms 0 % in rest and 2.4 % in "tragen" | simulation |
| Overhang cases, 2 m down to contact | all seen in every 0.1 s scan | simulation |
| Shoe, 0.10 m high | seen with 0.3 s windows | simulation |
| Table edge, 95 % error, 0.1 s | distance ≤ 9.2 mm, direction ≤ 1.9°, height ≤ 1.1 mm | simulation with 5.55 Hz |
| Table edge with a 4.36 Hz head | 0.1 s: outliers to 19 mm and 22°; full turn (0.23 s): at most 9.5 mm and 3.2°, 95 % within 6.5 mm and 0.7° | simulation, 196 clouds for the full turn |
| Arm reach into the housing | 0 of 266 work poses, 0 of 24 calibration poses, 0.8 % of random poses | simulation |

No LiDAR in the study sees a cable on the floor: at 2 cm accuracy it cannot be separated from the floor. Glass, mirrors and black surfaces may return no points.

The L1 PM gives 21 600 points/s. In 0.1 s it misses parts of shelf boards and shoes, and its table edge estimate scatters up to 19 mm and 24°. With 0.3 to 0.5 s it reaches the L2 values.

## Gemini 305 (wrist camera)

It measures the object at the spot the OAK reports. In simulation it finds the position within 1 mm. The depth scale must be right to 1 %: at 1 % the position stays within 2.6 mm, at 2 % it is off by up to 7 mm, mostly along the line of sight. Details are in the arm repository, `src/roboterarm_nachmessen`.
