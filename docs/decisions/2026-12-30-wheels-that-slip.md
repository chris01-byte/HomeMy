# When the Wheels Slip, the Position Stays Where the Robot Is

Status: accepted for the simulation; nothing was tried on the robot.

## Context

At a threshold the small casters jam, and the drive wheels slip on. The position then ran 10 to 45 cm ahead within 15 s, right between the posts of a door. The match with the map put it right only then (`where the scan fits … cm away`, point 8 of [the straight run](2026-12-30-a-straight-run-into-tight-gaps.md)). By that time the robot had turned towards a door that was not where it thought (homes w4_4, w6_3 and w1_4 of independent agents).

And that match was not always right. Of 46 such leaps in four rounds 28 left the robot within 6 cm of the truth, and 6 made a good position worse, once from 13 to 40 cm. In home w6_3 the bedroom door stood half open that had been wide open during the mapping run. With the robot between its posts 77 % of the scan fitted where it was, and 88 % where it was not, 11 cm aside.

## What Was Measured

How far has the robot really come in the last 5 s? Against the truth, in drives through homes of others:

| | on average | at worst |
| --- | --- | --- |
| Its wheels, on an even floor | 0.3 cm | 1 cm |
| Its wheels, at a threshold | | 29 cm |
| `/l2/footing`, for which the program of the L2 lays every scan of the small LiDAR on an earlier one, live (1800 moments, home w6_3) | 0.4 cm | 1.4 cm, turning and slipping or not |
| Two scans, laid on each other directly (`scan_pair.step_between`), 5154 moments of 21 drives | 1 cm | 6 cm |

After 5 and 11 minutes `/l2/footing` was 0.8 and 2.6 cm off, and the wheels 77 cm. All scans show the home as it is today: no leaf that stands otherwise than on the map can deceive them.

It speaks of `base_footprint`, the middle of the robot, 9 cm behind the axle. Taken for the axle, it seemed to be wrong by 6 cm in every turn.

## Decision

1. **`/l2/footing` leads, and two scans are the check** (`localization_core.Slipped`). If the wheels differ from it by 3 cm or 4 degrees, the manager compares the present scan with the one from where the robot came to this place, and from then on every 3 s. That takes 0.1 s. More than 6 cm or 5 degrees apart they contradict each other, and nobody is believed. If the scans cannot be compared, the older rules hold.
2. **It counts from where the robot came to this place**, as long as it is within 50 cm and 40 degrees of it. Compared with where it was 5 s ago, a little was left over each time, and after ten slips in the same door the position was 20 cm off.
3. **AMCL is put right at once, and the robot does not stop for that**: as soon as it is 4 cm away from where the robot really is. Also if the scan fits the map better where AMCL is.
4. **While somebody would notice that the wheels slip, the map alone moves nobody.** As long as the last place where enough of the scan fitted is at most 6 m of way ago and AMCL has followed the way since, a better match somewhere else means that something stands otherwise than on the map. Before, three such matches in a row were enough.
5. **When the wheels spin, nobody has to stop and look any more**, if the scans tell it.
6. **Whoever remembers places in the frame of the wheels hears of it** (`/homemy/localization/real_way`, `homemy_motion_gate/real_way.py`): `door_path` with the doors that it has measured and with what it has seen beside the arms, the motion gate and `door_path` with what stands behind the struts of the LiDAR. All of that lay up to 45 cm from where it was.

Without the program of the L2 all of this is off, and the older rules hold.

## Checks

Whole software, home w6_3, from the kitchen into the bedroom, a door with a threshold of 5 mm and a leaf half open. The wheels slipped by 6 to 17 cm, again and again. Before, the position ended 21 cm off there. Now it was 2 to 5 cm off after each slip, and 10 cm at most: AMCL itself is drawn towards the leaf where that stood on the map.

It still does not get through that door each time. The opening between leaf and post is 75 cm wide, and the robot has to turn in it.

Tests: `test_real_way.py`; `test_localization_core.py`: ten slips in the same door add up to nothing, and if two scans contradict, nobody is believed; `test_localization_manager_node.py`: put right at once, without a stop, not misled by a better match, and turning on the spot is no slipping; `test_door_path_node.py`: the door stays as far away as the robot has measured it, and a corner behind a strut stays beside the arm.

## Limits

- It is no cure for most failures. In rounds 8 and 9 the position was 2 cm off in the middle where a possible order ended, and more than 6 cm in 10 of 128.
- Where the scan fits is judged with 15 cm of tolerance. With 5 cm it would have told the right place from the wrong one in the door above, while the robot stood. Not used yet.
- Along a smooth hall there is nothing to hold on to: there the wheels count alone (`homemy_l2/footing.py`).
- The L2 puts its own memory right by the same `/l2/footing`.
- Measured with the simulated LiDAR. The noise of the real STL-27L is still to be measured.
