# Table approach

Source: simulation in `chris01-byte/roboterarm-robstride` and in `tools/lidar_study/`, with a 0.75 m table and the lift at the top.

## Where the robot must stand

| Fact | Value |
| --- | --- |
| Shoulder (J1 axis) to table edge | 0.25 to 0.30 m |
| At 0.20 m | the "bereit" pose already hits the edge |
| Tower front to table edge | then 0.11 to 0.16 m |
| Tested grasp region, one arm | 6 to 26 cm behind the edge, 0.22 m outward to 0.12 m inward of that arm's shoulder |
| Grasp map at the test table | 21 to 22 of 30 places graspable with a side grasp |

The base and the lower bell may pass under the table top. The tower decides the distance.

## Measuring the edge

The OAK alone cannot measure it at the standing position (see [sensors.md](sensors.md)). The Unitree L2 sees the edge on the whole way in:

1. Find the horizontal plane of the table top in front.
2. In 5 cm strips across, take the front-most points of the top and its edge face.
3. Fit a line through them.

The 95 % error from 1.5 m down to the standing position, in a 0.1 s scan, is ≤ 9.2 mm in distance, ≤ 1.9° in direction and ≤ 1.1 mm in height. Points on the robot itself must be filtered out first, or the tower front looks like an edge.

The node `table_edge` in [`src/homemy_l2`](../../src/homemy_l2/README.md) does this with a full head turn. With the real surfaces and the slower head it stays within 7.6 mm, 1.1° and 1.1 mm at the standing position (Simulation, 2026-12-22).

## Finding and grasping the object

| Step | Who | Result in simulation |
| --- | --- | --- |
| Report | OAK | position to about 5 cm |
| Search view and closer view | Gemini on the arm | position within 1 mm, width within 2 mm |
| Pre-grasp, open, approach | arm planning | gripper point within 1.25 mm across the jaws |
| Close | gripper, force limit | 20 N per finger, the jaws centre the object by about 0.7 mm |
| Lift 30 mm, carry, put down, release, retreat | arm planning and gripper | 10 of 10 grasps; "nothing grasped" and "lost" detected |

## Carrying at the table

The owner decided on 2026-12-20: after lifting, the arm goes to its own fixed pose "carry at the table" (`tragen_am_tisch`, (−55, 88, 134, 107, 161, 41)°). The rules are in the arm repository's `contracts/gelenke.md`; the pose was computed there in commit `c59fff3`.

| Fact | Value | Source |
| --- | --- | --- |
| Object | upright, grasp point 14 cm above the table top, 0.32 m in front of the J1 axis, 3 cm towards the robot centre | Simulation |
| Clearance | at least 8 cm to the table top with can, cup or box; 3.7 cm to the body and the L2 housing | Simulation |
| Valid while | the table top lies at least 0.26 m below `arm_base_link`: tables up to 0.79 m with the lift at the top | Simulation |
| Switch to "tragen" | after at least 0.22 m straight back; the J1 axis then stands 0.47 m in front of the table edge | Simulation |

The fixed pose "tragen" (0, 0, 0, 90, 90, 0)° would put the gripper 1 cm below the table top at the standing distance. The arm moves only while the robot stands, so leaving a table starts with 0.22 m straight back, the object held in front. Higher tables such as kitchen worktops need their own pose (arm masterplan, D2).
