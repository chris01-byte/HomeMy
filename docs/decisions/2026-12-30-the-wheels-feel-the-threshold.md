# The Drive Wheels Feel the Threshold Before the Casters Reach It

Status: accepted for the simulation; nothing was tried on the robot. The part about larger casters is for the owner to decide before the chassis is built.

## Context

In homes of independent agents the robot was turned by more than 8 degrees 43 times in 435 orders without its wheels noticing: 27 times by a walking stick on the floor, 16 times by a threshold of 4 or 5 mm in a wide door. After that its position, its way back, and what it had measured of the door were wrong. The rules for thresholds knew only narrow doors, where it cannot come at a slant.

## What Was Found

Calculated in 3D, 35 kg, casters with wheels of 30 mm and 16 mm of trail, over a sharp edge of 5 mm at 0.05 m/s. How far it is turned without its wheels noticing, and how far they run ahead:

| Slant | straight on | steering 0.05 rad/s further askew | steering square to it |
| --- | --- | --- | --- |
| 5° | 5°, 3 cm | 8°, 4 cm | 2°, 1 cm |
| 10° | 10°, 4 cm | 19°, 7 cm | 1°, 1 cm |
| 20° | 20°, 9 cm | 34°, 13 cm | 1°, 2 cm |
| 30° | 30°, 14 cm | 50°, 20 cm | 5°, 6 cm |

So the threshold turns the robot square, whatever its wheels do. Where the controller steered against that, it jammed (home w6_3: 5 s, and 25 cm ahead of itself). The reason is a lack of grip. A wheel of 30 mm needs 1.1 times its load to climb 5 mm, about 80 N. At a slant one caster gets there first, up to 27 cm beside the middle of the robot. To hold it straight against that takes more than the tyres can hold. Driving faster moves the limit from 6 to 15 degrees only.

## Decision

1. **The gyro tells what the drive wheels climb** (`homemy_state_estimation/floor_edge_core.py`, [contract](../../contracts/ros/floor-edges.md)). They roll over the same edge 24 cm before the casters. One wheel on 5 mm tilts the robot by 0.7 degrees to the side, both by 1.2 degrees backwards.
2. **It keeps that in mind with the door** (`DoorPath.sills`), for each way through it: where the edge is, or that there is none. The odometry would not do. While the casters jam, the wheels run ahead.
3. **Its own ways cross a felt edge square** (`true_shape.Sill`), even if that takes two turns more. In home w6_3 the shortest way between a console and a half-open leaf led over the threshold 24 degrees askew, and jammed in every drive. A square one was there, with 4.8 cm to spare. A path that crosses it askew counts as one that does not fit. If nothing leads square over it from where the robot stands, it goes back and takes a run at it. If coming square there ends at a leaf, that is no way.
4. **Before it knows a door,** it takes the face of the wall for a possible edge, and prefers to meet that square.
5. **If it is askew all the same, it comes square** as soon as its drive wheels are over, if there is room: towards a point 35 cm ahead in the direction of the door, with the controller that hardly steers against anything (`DoorPath._comes_square`). On a measured line through a door it stays on that line.
6. **Where the wheels have climbed nothing, nothing waits for the casters.**
7. Without the gyro all of this is off, and the older rules hold.

## For the Chassis

- **The gyro is not optional.** Without it the robot notices neither the threshold nor that it has been turned.
- **Larger casters would end this.** The same calculation, straight on at a slant of 20 and 30 degrees: wheels of 30 mm 20 and 30 degrees, 40 mm with 20 mm of trail 2 and 16, 50 mm with 25 mm of trail 1 and 1. But a caster of 50 mm is about 70 mm high, one of 40 mm about 55, and the base plate is 38 mm above the floor. It would need an opening of about 8 to 10 cm in the plate and a higher mount above it.
- **Driven through the 14 hardest homes of others** (whole software, 191d9543 with 30 mm and 16 mm of trail, 4d663d4e with 50 and 25; the same orders, 2026-12-30). In the seven homes with thresholds of 4 to 5 mm 42 of 76 possible orders arrived with the small casters and 54 of 84 with the large ones; in the seven without any, 56 of 74 and 56 of 73. Of 122 orders that both drove, 3 arrived only with the small ones and 12 only with the large ones. Something turned the robot by more than 8 degrees without its wheels noticing at 65 places with the small casters, at one with the large ones. No touch with the large ones, one with the small ones, which had nothing to do with a threshold.
- **How many more orders arrive with them is open again** (found the same day). Part of that lead came from the computers of GitHub. Where one was too slow for everything at once, clouds of the L2 were missing, its latch closed, and the robot stood: in home w3_4 dozens of times with the small casters, hardly ever with the large ones, which happened to drive on a faster computer. Without the orders in which that closed the latch three times or more, 92 of 134 arrived with the small casters and 103 of 143 with the large ones; in the homes with thresholds 39 of 63 and 50 of 77, in those without 53 of 71 and 53 of 66. Of 104 orders that both drove like that, 6 arrived only with the large ones and none only with the small ones. That a threshold hardly turns the large ones stands. Both are to be driven again with the same newer software. Which casters are built, the owner decides.

## Limits

- Edges in the simulation are sharp, and grip is assumed (0.8 for the tyres, 0.5 for the casters). A bevelled strip turns the robot less.
- In home w6_3 it got over the threshold square in the first attempt (whole software), and then stood beside the leaf: the motion gate wants 3 cm, and where it has to turn there are 3 to 5.
- What the casters cannot climb at all, such as a walking stick of 2 cm, is felt as well. Nothing acts on that yet.

## Tests

`test_floor_edge_core.py`; `test_compiled_search.py`: over a threshold it goes square; `test_true_shape.py`: the door of home w6_3, with two turns more and with a run at it; it comes square; it need not wait where nothing was felt. Calculation: `tools/fahrsimulation/schwelle.py`.
