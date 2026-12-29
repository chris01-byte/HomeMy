# Decision: The Motion Gate Judges by the Mean of Neighbouring Beams

Date: 2026-12-29
Status: proposed, tested in simulation only
Related: [motion gate](../../contracts/ros/motion-gate.md), [homes of others](2026-12-29-homes-of-others.md), [doors measured by the LiDAR](2026-12-23-doors-measured-by-lidar.md)

## Why

The gate stops a mission when two points of a scan would come closer than 3 cm. One beam errs by about 1 cm (assumed in the simulation), and by 4.5 mm after `scan_normalize` has taken the mean of five beams. Beside an arm lie dozens of points, so in most scans two of them are too near, and the robot stands although it has room. In homes that others designed it stood like that beside furniture, posts and half-open doors.

How many scans of 100 let the robot come past something beside its arm (250 calculated scans each):

| Room | before | with 6 more neighbours on each side |
|---|---|---|
| 3.0 cm | 0 | 4 |
| 3.2 cm | 2 | 20 |
| 3.4 cm | 9 | 53 |
| 3.5 cm | 22 | 72 |
| 3.6 cm | 34 | 79 |
| 3.8 cm | 67 | 94 |
| 4.0 cm | 92 | 98 |

## Decision

**Every beam counts as the mean of itself and up to six beams on each side that measured almost the same, 1 cm at most apart** (`protection_neighbours`, `protection_neighbours_apart_m`). Beside the robot the beams are a millimetre apart, so thirteen of them see the same spot.

**The margin stays 3 cm**, as the owner decided. It becomes sharper: before, the robot in fact kept about 4 cm, and nobody had asked for that.

**Nothing is remembered.** All of these beams come from the same scan. Whatever is new, a foot or a cat, counts in the scan that shows it first, as before.

**What stands out stays nearly as sharp.** Something in front of a wall by more than 1 cm is no neighbour of the wall. A strip 3 mm wide that stands out by 2 cm was seen with 13 mm before and is seen with 11 now, a strip of 6 mm with 21 and 18.

## Rejected

- **The mean of the last eight scans**, as `door_path` takes it. Better still against noise, but the gate would have to know how far the robot has moved in between, and something that comes slowly would count later. A protection should not depend on either.
- **More points before it stops** (`protection_min_points`). A wall gives dozens, a chair leg ten, a cable one or two. No number fits all of them.
- **Less than 3 cm.** That is a question for the owner, and a different one.

## Consequences

`door_path` offers ways with 3.5 cm beside the arms, before 3.8 (`TIGHT` in `true_shape.py`). A gap of 69 cm belongs to them.

## Open

- The noise of the real STL-27L is not known, nor whether neighbouring beams err alike. If they do, their mean helps less, and the robot stands more often. It never comes closer than with a scan without noise. To be measured with a real one (`contracts/hardware/lidar-commissioning.md`).

## Rollback

`protection_neighbours: 0` in `motion_gate.yaml` and `TIGHT = 0.038` in `true_shape.py`.
