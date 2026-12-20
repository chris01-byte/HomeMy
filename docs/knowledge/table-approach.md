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

## Finding and grasping the object

| Step | Who | Result in simulation |
| --- | --- | --- |
| Report | OAK | position to about 5 cm |
| Search view and closer view | Gemini on the arm | position within 1 mm, width within 2 mm |
| Pre-grasp, open, approach | arm planning | gripper point within 1.25 mm across the jaws |
| Close | gripper, force limit | 20 N per finger, the jaws centre the object by about 0.7 mm |
| Lift 30 mm, carry, put down, release, retreat | arm planning and gripper | 10 of 10 grasps; "nothing grasped" and "lost" detected |

## Carrying at the table

The fixed pose "tragen" (0, 0, 0, 90, 90, 0)° puts the gripper 1 cm below the table top when the robot stands at the table with the lift at the top. Either the robot drives away first, or a separate pose "carry at the table" is used. The simulation uses the proposal (−73, 78, 143, 112, 141, 40)°: object upright, 9 cm above the top, close to the shoulder.

This decision is open. It is listed in the arm repository's `CURRENT_STATE.md`.
