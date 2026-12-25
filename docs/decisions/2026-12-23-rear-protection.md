# The scanner in the base watches the rear

Status: the owner asked for it on 2026-12-23; the details below are proposed. Tested in simulation only. Relaxes one point of the [self-healing decision](2026-12-22-self-healing.md): how far and how late the robot may go back.

## Context

The L2 at the tower front sees nothing behind the robot. Until now it could go back only 30 cm and only within 60 s after it had come. After longer work of an arm at a table it was stuck there. The STL-27L in the base sees all around at a height of 0.164 m, but for six [blind sectors](2026-11-16-lidar-slot-and-support-webs.md) behind struts and webs. Driver, fixed grid and mask are in `src/homemy_lidar_bringup` and end in the topic `scan_masked`.

## Decision

- **Second source, same protection.** The L2 filter adds the scan to the near obstacles. Stop zones, governor, latch and the free angle of the rear use both. Nav2's costmap keeps the scan as its own source.
- **A scan replaces what it sees. What it cannot see is remembered** for up to 60 s: in the blind sectors and behind other things.
- **Back on its own way:** up to 60 cm and without a time limit while the scan shows a free way; 5 to 10 cm/s. If somebody stands there, it waits until they have left.
- **A way on which somebody has driven it by hand counts like its own** (owner decision 2026-12-25). The wheels tell it. Before, the robot stood in a narrow corner of the hall until somebody drove it out again.
- **Moved while its wheels did not count, it forgets its way** (owner decision 2026-12-25), as the localization tells it ([contract](../../contracts/ros/localization.md)).
- **Straight back from a table without a known way** (owner decision 2026-12-25): up to 45 cm at 5 cm/s, only once `table_approach` has found the robot at a table, at an edge closer than 0.50 m ahead, and while the scan shows the way free. A restart makes the latch forget its way, and the robot stood at the table until somebody drove it away. So close to an edge it cannot turn, so it has come straight, whoever drove it. `straight_back: 0` switches it off.
- **Without a present scan** the old rule holds: 30 cm, 60 s. The robot does not stop because of it.
- **Not in doors, not at carpets:** where `door_path` has measured the way back, 30 cm stay the limit ([owner decision](2026-12-23-door-handles-and-backing-up.md)). The robot waits there too if something stands behind it.
- **In a measured narrow door** the motion gate guards posts and leaf with the same scan, more exactly. Of the scan only what is right behind the base counts there, 20 cm to each side. Otherwise the posts, 3 cm beside the robot, would hold it.
- **Forward zones end behind the arms.** With its back to a wall the robot must be able to leave.
- The place of the scanner comes only from the frames (`lidar_link`), never from a value in this package.
- Prepared, but off: `step_back`, up to 12 cm straight back without a known way if the scan shows it free. With the governor no drive of the series needs a person any more, so it would gain little, and the scan sees only one height: a table top behind the robot is invisible to it.
- Not selected: reverse anywhere the scan is free (same reason), and the scan as a second source of Nav2's monitor (no memory for the blind sectors).
- Not selected either (2026-12-25): up to 30 cm straight back beside furniture without a known way. At 300 random places closer than 5 cm to something, in three homes, the robot went back at 135 and touched something at 14, mostly the washbasin, which the scan does not see.

## Evidence

[Virtual test drives](../../tools/lidar_study/results/testfahrten.md), series "Zurück", `test_scan.py`, and `test_nav2.py` with the real collision monitor.

## Risks and Rollback

- **Behind the robot nothing sees what is lower than 0.16 m**, such as a shoe, a bag or a lying cat, nor what is above, such as a drawer opened later. The way was free when the robot came; what is put there afterwards is touched at up to 10 cm/s.
- Something thin put exactly into a blind sector while the robot stands is seen only once the robot moves.
- Mask, direction and place of the scanner are CAD values until the steps L3 and L4 of the LiDAR contract.
- Rollback: `watch_rear: false` in `l2_filter` gives back the old behaviour. `scan_topic: ""` ends the rule for narrow doors as well.
