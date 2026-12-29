# What an Arm Hides Is Not Forgotten

Status: accepted (owner, 2026-12-29). Built on the same day, tested in simulation only.

## Context

The owner had ordered an independent test of the whole software: 36 homes, designed by agents who do not know it ([homes from others](2026-12-29-homes-of-others.md)). In the first 24 of them the robot touched something three times. Each time it turned on the spot, and a hanging arm grazed something at the height of the arm that the small LiDAR does not see: twice the frame of a clothes horse, 0.95 to 0.98 m high, once the handle of a half open door. A later state of the driving software touched a hall table in the same way. Three causes came together:

1. **In those drives the L2 did not know that the robot has arms.** `fahrt.py` starts it with `l2_arms:=false` unless a hand carries something. The home and the judge had the arms, the protection had none: 3 cm beside the clothes horse it called a turn of 76 degrees free. On the robot the switch is on (`robot.launch.py`). The simulation belongs to the driving session, which was told at once.
2. **After a minute it had forgotten.** Beside a hanging arm the L2 sees nothing, so its filter remembers what was there before the arm hid it, for 60 s. At the clothes horse the robot had stood for 130 s, at the hall table for more than 60. With the arms known, the old filter would still have called the turn free until the arm touched.
3. **An edge along the way was forgotten at once.** The last cell in view, 5 cm long, is half hidden, and its visible half replaced what was known of the whole. At 0.1 m/s the robot moves 1 cm from cloud to cloud, so this went on cloud after cloud, and beside the arm nothing was ever remembered. For a post, which goes out of sight all at once, the memory had worked.

## Decision

- **A remembered place stays as long as the L2 cannot see it**, also if something in the same cell is still in view. Of every place in the room the views with the most points count, from before a part of it was hidden, and their mean.
- **While the robot stands, it is remembered for up to 5 min instead of one.** Nothing moves then but what somebody carries away. In motion the minute stays: wheels slip, and what is then remembered in the wrong place holds the robot. The driving software keeps what the L2 has shown just as long (`seen_before.py`).
- **Such a place counts alone** if at least 25 points had shown it. Beside an arm that turns there are often only one or two cells, now and then in reach together: from cloud to cloud the way was free, then not, and the stop latch took it for something that had vanished.
- **The filter became faster in return**, with the same result bit for bit in 614 recorded clouds. In a narrow hall more is remembered, and at first 53 clouds came too late there in 7 min, each of them a halt; now none. It compares a ray only with places that are about as steep, looks only at obstacles on the way of each part of an arm, and keeps the shapes of the arms while they stand still.

Not selected: turning more slowly beside such things (proposal of the driving session). At 0.2 rad/s the robot stops within 5 degrees. It has to know the thing, and that was what was missing. Also not selected: remembering without an end while it stands. Whoever stepped beside the robot and left behind it would then hold it for good where it cannot go back to look.

## Evidence

- **The real touch once more.** The recorded track of the drive that touched the clothes horse, seen by the calculated L2, arms known. In the last 2 s before the touch the old filter called the turn free (24 to 36 degrees, really 0 to 12). The new one does not let the arm turn against it from 4 s before on.
- **95 random drives close past a board or a handle, then turning to and fro** ([results](../../tools/lidar_study/results/testfahrten.md)): 0 touches instead of 1, never closer than 2 cm instead of 8 times. It turned as far as before (69 degrees on average, before 65), and a person was needed as often as before, once.
- **320 random obstacles and commands:** 0 touches as before. The protection is no stricter: 10 of 155 turns and 23 of 165 drives not begun, a person needed 9 times, each number as before.
- **Whole software in the own home, arms known:** through the bathroom door of 81 cm in 47 and 51 s (104 s once, after a cloud that came too late), before in 49, 50, and 53 s. Living room, kitchen, and bedroom one after the other in 387 s, as before.
- **Computing time** in a hall 70 cm wide, the longest that has been recorded: 34 ms per cloud instead of 37, with a full hand in a door 20 instead of 23.

## Limits, Risks, and Rollback

- **Where less than 3 cm remain beside an arm the robot does not drive.** That rule is not new, but with empty hands no simulation had shown it. In the homes from others it did not get past the clothes horse (70 cm for its 62) nor through the half open door of the children's room, with the old filter as with the new one.
- What stands beside an arm from the start, or after more than 5 min of standing, is unknown to it until it has moved.
- Closer than 3 cm to a remembered edge the filter calls every direction blocked, also the one that leads away from it. The robot then has only its own way back.
- What has been taken away behind an arm holds the robot from turning there for up to 5 min, until a ray passes its place or the robot moves on. It goes back a little to look, if it can.
- Way back: `git revert` of the commit. `STANDING_AGE = 1.0` in `obstacles.py` ends only the longer memory while it stands.
