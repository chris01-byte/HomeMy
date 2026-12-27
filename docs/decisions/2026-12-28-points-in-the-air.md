# Points in the air

Status: accepted (driving session, after a finding of the L2 session on 2026-12-27). Simulation only.

## Context

The simulated STL-27L was too good. Every beam came back, and beside an edge it hit either the edge or what stands behind it. A real LiDAR often covers both with one beam and answers with a distance in between: a point in the air. The L2 session's rule for people beside the robot raised 397 false alarms in 12 000 scans with such points, and none without them.

With the simulated LiDAR measuring that way, the whole software made its own map and drove to three rooms. Then it found no way out of the children's room, 46 attempts long. In the planner's cost map one such point in a doorway closes the door. The next scan opens it again and closes it elsewhere, and what lies out of sight later stays for good.

## Decision

- **`scan_normalize` drops every beam that hit no surface**, before the grid and the smoothing (`drop_points_in_the_air`). A surface is hit by three beams side by side that lie on a line, no steeper than a wall that the beams graze at 11 degrees.
- **The simulated LiDAR keeps measuring wrong** (`lidar_faults.py`): every second beam beside an edge ends in the air, every twentieth gets lost.
- **`lidar_check stats` counts both on the real sensor**, at the step of the runbook in which the robot stands still in front of it anyway.

Not selected:

- **Only in the cost map** (Nav2's `DenoiseLayer`, which takes out lone cells). It would take the legs of a chair as well, which are one or two cells, and everybody else would still get the points.
- **Only what two scans in a row show.** Better still against such points, but everything new would arrive 0.1 s later, also where the robot has to stop for it.

## Evidence

One round through two homes, calculated, 174 and 337 scans:

| | before | now |
| --- | --- | --- |
| points in the air per scan, within 3 m | 9.0 and 11.3 | 0.2 and 0.1 |
| real beams dropped | | 1.2 and 1.4 of 100; within 1.5 m 0.3 |

A chair leg of 3 cm stays up to 3 m, a rod of 1 cm up to 1 m.

Whole software on the map that the robot had made itself with this LiDAR, "Zuhause 3": five orders in a row in 749 s, among them twice the way that had failed, in 155 and 153 s. One attempt more was needed on the way, not 46. "Zuhause 2", the one with the narrowest doors, also on its own map: all six rooms in 720 s, at most 3 mm beside the middle of the ten doors.

One of the few points that are left lay on the goal in the hall for a moment. The second planner then led to 23 cm beside it, that path stayed valid, and the robot stood at its end for 20 s. A path of the second planner is now kept only until the first one finds the whole way; it is asked every second (`navigate_to_pose_no_recovery.xml`).

## Risks and Rollback

- Both shares of the simulated LiDAR are assumed. A sensor that times single pulses, as this one does, may do it less often. If the real one does it more often, the numbers in `lidar_faults.py` follow it.
- What is thinner than 1 cm and stands alone, the small LiDAR may show later than before. The L2 sees it on its own.
- `wegprobe.py` does not show its planner what the LiDAR sees, so it did not find this. Whether a way stays open, only the whole software tells.
- Way back: `drop_points_in_the_air: false`.
