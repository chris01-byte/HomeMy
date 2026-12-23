# 4D LiDAR on the HomeMy tower

Status: accepted by the owner on 2026-12-20: Unitree L2 at mount A, hybrid navigation. Depth, height and wedge of the mount were replaced on 2026-12-22 by [the opening in the tower front](2026-12-22-l2-in-tower-front.md); the figures below describe the first position.

## Context

HomeMy is 1.29 m tall. Its only planned local range sensor is the STL-27L, which scans one plane at about 0.15 m. Table tops, wall shelves, wall cabinets, open drawers and chair seats lie above that plane and are invisible to it. The obstacle-protection contract therefore reserves a "future OAK 4D" role for 3D geometry above the STL plane, but no sensor, mount or protection volume exists.

The arm needs a measured table edge: the J1 axis must stand 0.25 to 0.30 m from the edge. The OAK-D-S2 head camera cannot keep the table edge and the objects in view at the standing position with one fixed tilt.

The owner proposed a Unitree 4D LiDAR (L1 PM or L2) on the tower and asked which mount, which model, and whether it should serve only the table approach or the whole navigation.

## Decision

Accepted:

1. **Sensor:** Unitree 4D LiDAR L2. The L1 PM is not selected: it delivers a third of the points and needs about 0.3 to 0.5 s where the L2 needs 0.1 s.
2. **Mount A, "Stirn":** front centre of the tower, optical centre about 0.96 m above the floor, housing just below the edge of the removable top deck (1.016 m), sensor axis tilted 20° down. A dark horizontal visor band across the tower front can hide most of the housing.
3. **STL-27L stays where it is:** front of the base, plane at 0.15 to 0.16 m. The plane passes through the open band between base and bell, so the scanner also covers the rear. That band must stay open.
4. **Navigation role, hybrid:** L2 points feed the local obstacle layers and the collision monitor for everything between 0.03 m and the robot height. Maps and localization stay 2D with the STL-27L. The algorithms come from `robot_navigation`, configured for HomeMy as the navigation contract already requires. The table approach uses the same L2 points.
5. **Not selected now:**
   - L2 only for the table approach. Overhangs would stay invisible while driving.
   - Full 3D navigation with 3D localization and 3D maps. It can be added later without a hardware change.
   - Mount B, chest at 0.85 m. It sits in the arms' table work zone.
   - Mount C, bell collar at 0.45 m. It sees only the underside of tables and nothing on them, and it is exposed to feet and pets.
   - Mount D, on the deck. It sits in front of the OAK, and the deck's own edge hides the first 5 to 15 cm.

## Evidence

All results are from a simulation with the HomeMy STEP V2 (`hardware/cad/homemy.step`, SHA-256 `46d2ce68…`) and both current arms from `chris01-byte/roboterarm-robstride` (shoulders 0.26 m from the centre, J1 at 1.057 m). Sensor models:

- L2: 5.55 Hz head, 216 Hz mirror, 64 000 points/s, 96° around the axis.
- L1 PM: 11 Hz head, 180 Hz mirror, 21 600 points/s, 90° around the axis.
- Both: 1 cm range noise. Scan figures are from Unitree's published specifications.

Scripts and raw results are in [`tools/lidar_study/`](../../tools/lidar_study/README.md).

![Mount A with a visor band](2026-12-20-4d-lidar-on-tower/gross_A_visier.png)

![Section through the robot centre: what is visible today and with the L2 at mount A](2026-12-20-4d-lidar-on-tower/abdeckung.png)

| Check | STL-27L today | OAK (assumed 20° tilt, 80 × 55°, depth from 0.35 m) | L2 at mount A |
| --- | --- | --- | --- |
| Front 5 cm of a table top at 0.75 m, 2 m down to contact | never | from 0.30 m outwards | 0 to 2 m, every 0.1 s |
| Wall shelf at 1.00 m, wall cabinet at 1.20 m, open drawer at 0.80 m | never | blind for the last 0.05 to 0.25 m | 0 to 2 m |
| Chair seat at 0.45 m | legs only | from 0.65 m outwards | 0 to 2 m |
| Shoe, 0.10 m high | never | from 0.80 m outwards | 0 to 2 m (with 0.3 s windows) |
| Cable on the floor, 1 cm | never | from 1.15 m outwards | never: not separable from the floor at 2 cm accuracy |
| Floor ahead of the base | plane only | from about 0.95 m ahead of the base | from 1 cm ahead of the base |

| Table edge at mount A, 95 % error | 0.1 s window | 0.5 s window |
| --- | --- | --- |
| L2, distance, edge 0.27 to 1.5 m ahead | ≤ 9.2 mm | ≤ 7.7 mm |
| L2, direction | ≤ 1.9° | ≤ 0.4° |
| L2, height | ≤ 1.1 mm | ≤ 0.9 mm |
| L1 PM, distance and direction | outliers to 19 mm and 24° | ≤ 6.4 mm, ≤ 0.6° |

![One 0.1 s L2 scan from mount A in front of a table](2026-12-20-4d-lidar-on-tower/punktwolke.png)

![Table edge distance error while approaching, mount A](2026-12-20-4d-lidar-on-tower/kante.png)

Other results:

- **Coverage:** from the front centre between 0.40 and 1.00 m with the axis 0 to 15° down, every point of the driving corridor from the floor to 1.32 m is visible from 2 m down to 0.2 m ahead of the base. Steeper axes lose the space just above the sensor.
- **Self-occlusion at mount A:** the tower and base below the sensor cover 7.4 % of the field of view. The arms cover 0 % in rest and up to 3.4 % in "bereit" or "tragen". A self filter is needed: a fixed mask for the body and the arm model for the arms.
- **Arm conflict:** no arm part comes within 3 cm of the housing in any fixed pose, nor in 266 table work poses (search views, closer views, pre-grasps, grasps). Of 20 000 random poses within the joint limits, 0.8 % at mount A would; B 1.5 %, C 0.2 %, D 0.1 %. The housing must be in the arm planning's body model.
- **Mounts compared:**

  ![Today, A with visor band, A, B, C, D](2026-12-20-4d-lidar-on-tower/vergleich.png)

- **Coverage boundary at mount A:** at 0.6 m from the centre and 0.3 to 1.2 m high, everything is visible up to ±60° from the driving direction, 84 % at ±75° and 42 % at ±90°. Nothing is visible beyond ±105° or behind the robot. Beside the tower, 49 to 67 % of the space is visible next to its front half and almost nothing next to its rear half.
- **STL-27L rear view:** at 0.15 m, 87 % of directions are free (94 % at 0.16 m). Blind sectors lie only at the rear diagonals, where the aluminium posts and wheels stand. Straight behind is free.

## Impact

- `contracts/hardware/obstacle-protection.md`: the 3D protection role assigned to a "future OAK 4D" moves to the L2. The STL-27L keeps the floor plane and the rear. The coverage boundary and its gaps are recorded there. Changed in a separate commit.
- `contracts/hardware/navigation-commissioning.md`: L2 pose, masks, self filter and stale-data behaviour join the installation evidence. The footprint includes the housing, which protrudes about 4 to 8 cm from the tower front. Changed in a separate commit.
- `contracts/hardware/lidar-commissioning.md`: the STL-27L mount facts from the CAD and the rule that the band between base and bell stays open. Changed in a separate commit.
- Arm repository: the housing is a fixed box in the planning test scene (`anbauten` in `src/roboterarm_planning/config/pruefszene.yaml`, `roboterarm-robstride` `main` at `d214efd`, 7 tests). No fixed pose, none of the 24 calibration poses and none of the 266 work poses at the table comes closer than 3 cm.
- Power and wiring: the L2 needs Ethernet and its own supply. One retailer lists about 10 W. That figure is unverified and belongs in the 65 W compute and sensor budget (`PC-002`). The PMU requirements are not changed; this is an open decision in `CURRENT_STATE.md`.
- Privacy: L2 point clouds of the home are environment data like maps and bags. They are never committed.

## Validation

Checks run, all in simulation, no hardware:

- STEP read with 157 parts. The robot was cut into height slices and compared with the arm repository's test scene. The STEP V2 bell is 15 to 33 mm wider than the narrowed bell; the wider one was used, which is conservative.
- Ray-cast coverage of 5 heights × 8 tilts.
- Detection over 0 to 2 m for 8 household cases × 4 mounts × 2 sensors × 2 time windows, with the arms in rest and in "tragen", 3 runs each.
- Table edge estimate for 6 distances, 3 table rotations and 4 runs, for each mount, sensor and window.
- Arm conflict on 20 000 random poses, 6 fixed poses and 266 work poses.
- Coverage boundary around the robot for mount A: front corridor, both sides, rear, and directions in 15° steps.

## Risks and Rollback

- **Model assumptions:** the scan pattern follows Unitree's published frequencies, and noise is taken as 1 cm. Surfaces are ideal: glass, mirrors and black materials are not modelled and can return no points. The OAK field of view is assumed.
- **Rear:** above 0.15 m there is no 3D coverage behind the robot. Reverse only along known free space, slowly and for short distances.
- **Cables and very flat objects:** no LiDAR in this study can see them. That stays a task for the camera or for keepout areas.
- **Hardware:** moving parts, dust and vibration on a household robot are untested. The L2 is not a safety-rated device; the independent emergency stop stays the final boundary.
- **Rollback:** remove the L2 from the obstacle layers and run the documented STL-27L-only envelope under the obstacle-protection contract; cover the opening with a blank cap. The 2D navigation stays as it is, because the hybrid role adds a source but replaces none.
