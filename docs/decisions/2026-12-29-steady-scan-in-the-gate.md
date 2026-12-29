# Decision: The Motion Gate Judges by the Mean of Three Scans and of Neighbouring Beams

Date: 2026-12-29
Status: proposed, tested in simulation only
Related: [motion gate](../../contracts/ros/motion-gate.md), [homes of others](2026-12-29-homes-of-others.md), [doors measured by the LiDAR](2026-12-23-doors-measured-by-lidar.md)

## Why

The gate stops a mission when two points of a scan would come closer than 3 cm. One beam errs by about 1 cm (assumed in the simulation), and by 4.5 mm after `scan_normalize` has taken the mean of five beams. Beside an arm lie dozens of points, so in most scans two of them are too near, and the robot stands although it has room. In homes that others designed it stood like that beside furniture, posts and half-open doors.

After every stop the gate wants half a second without anything in the way. In a door of 70 cm, with 4 cm beside each arm, it was open for half the time, a few tenths of a second each, and after 8 s the robot went back, again and again. Not one order led out of that room (home w4_4).

How many scans of 100 let the robot come past something beside its arm (200 calculated scans each):

| Room | before | six neighbours on each side | and three scans |
|---|---|---|---|
| 2.8 cm | 0 | 0 | 0 |
| 3.0 cm | 0 | 3 | 5 |
| 3.2 cm | 2 | 16 | 51 |
| 3.4 cm | 13 | 49 | 93 |
| 3.5 cm | 22 | 67 | 97 |
| 3.6 cm | 38 | 80 | 100 |
| 4.0 cm | 86 | 98 | 100 |

## Decision

**Every beam counts as the mean of the last three scans** (0.2 s) where they measured almost the same, 2 cm at most from the newest (`protection_scans`, `protection_scans_apart_m`), **and then of up to six beams on each side** that are 1 cm apart at most (`protection_neighbours`, `protection_neighbours_apart_m`). Beside the robot the beams are a millimetre apart, so thirteen of them see the same spot. What is left of the noise is 1.6 mm.

**The margin stays 3 cm**, as the owner decided. It becomes sharper: before, the robot in fact kept about 4 cm, and nobody had asked for that.

**What is new counts at once**, a foot or a cat, in the scan that shows it first: it is further than 2 cm from what was there. What comes slower than that, up to 0.2 m/s, is seen 1 cm late at most. The gate looks a second ahead, so this is as if it looked 0.9 s ahead. When the scans stop for 0.35 s, or their grid changes, nothing before counts.

**What stands out stays nearly as sharp.** Something in front of a wall by more than 1 cm is no neighbour of the wall. A strip 3 mm wide that stands out by 2 cm was seen with 13 mm before and is seen with 11 now, a strip of 6 mm with 21 and 18.

## Evidence

- On the scans recorded in that door the gate is open for 85 to 100 % of the time, before for 43 to 55 %.
- Home w4_4, whole software: the living room in 90 s and back through the same door; no order had ever got there.

## Rejected

- **The mean of eight scans**, as `door_path` takes it. What comes slowly would count 4 cm late.
- **More points before it stops** (`protection_min_points`). A wall gives dozens, a chair leg ten, a cable one or two. No number fits all of them.
- **Looking ahead for a shorter time.** It helps less (open for 60 instead of 55 % of the time) and takes away room to stop.
- **Less than 3 cm.** That is a question for the owner, and a different one.

## Consequences

`door_path` offers ways with 3.3 cm beside the arms, before 3.8 (`TIGHT` in `true_shape.py`). A gap of 69 cm belongs to them.

## Open

- The noise of the real STL-27L is not known, nor whether neighbouring beams err alike. If they do, their mean helps less, and the robot stands more often. It never comes closer than with a scan without noise. To be measured with a real one (`contracts/hardware/lidar-commissioning.md`).

## Rollback

`protection_scans: 1` and `protection_neighbours: 0` in `motion_gate.yaml`, `TIGHT = 0.038` in `true_shape.py`.
