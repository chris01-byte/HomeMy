# Away from a Wall: Manoeuvring Where There Is No Room to Turn

Status: proposed, tested in simulation only. Uses what the owner has already allowed: back on its own way, up to 60 cm, while the scan sees the rear ([rear protection](2026-12-23-rear-protection.md)). Nothing new is allowed.

## Context

On the spot the robot sweeps 0.343 m around its wheel axle (rear corners of the base, hanging arms), and the motion gate wants 3 cm more. So closer than 0.375 m to a wall, a door post or a table it cannot turn. The controllers of Nav2 do nothing else when the way on lies to the side: they turned, the gate held them, and after 20 s without progress the same began again.

- Beside a door post, where it had waited for somebody, HomeMy stood for 23 s: the way on was 6 degrees to the right (GitHub, "menschen_eng", 2026-12-25).
- Started at a desk with an arm 3.6 cm beside the leg of a chair, it stood for 136 s, and the mission gave up (whole software). Somebody who parks it close beside something with the controller gets that every time.
- Of 120 random places right beside walls, furniture and posts (two homes, any heading) there was a way out of every one, in geometry: from 82 by turns and curves forwards, from the others with up to 30 cm backwards.
- What the motion gate really lets pass is less. It wants 3 cm in every single scan, looks 1 s ahead along the present command, and opens again only after 0.5 s without a break. With 1 cm of noise it stops an arm that is 4.0 cm beside a wall in 14 of 100 scans, one at 3.6 cm in 86; to turn at 0.2 rad/s an arm needs 6 cm. So turns and curves forwards lead out of 50 of 120 places.

## Decision

**A small search instead of one turn** (`homemy_navigation/way_off.py`). When the way on needs a turn for which there is no room, or an arm is held beside something, `door_path` looks for the quickest way out: turns by 10 degrees and curves of 5 cm forwards, until the robot can turn towards its path and go on, or has room to turn as it likes. Every step is checked with the real outline against scan and L2, and 1 s further, as the gate does: 5.2 cm must stay free, or 4.2 cm at the price of 4 s; the stop zone of the L2 at creeping speed counts as well. The axle sits near the front, so the nose often passes a wall where the tail does not: turning the other way round is one of the ways. The two controllers for doors drive it, `Door` turns and `Through` curves. Gate and L2 check every command as always. Along a straight wall it works from 5.5 cm beside an arm, and nearer if the robot looks away from it.

**It creeps with an arm less than 5.5 cm beside something.** At more than 0.05 m/s the L2 wants 3 cm beside the arms and 10 cm ahead of the whole front. It held the robot 5 cm from a wall although the way on was free.

**Beside a wall one protection is enough** (added the same evening, owner decision 2026-12-25). While the robot creeps there, follows a way out, or goes back, `door_path` tells the full 3 cm on `/homemy/door_path/side_margin`. For the motion gate that changes nothing. The L2 then leaves to it what the small LiDAR sees, instead of holding the robot a second time for the same wall, and goes on guarding what only the L2 sees, what a strut hides, and what is right behind the base.

**Back only where nothing leads out forwards.** After 4 s the robot goes back up to 30 cm on its own way, three times at one place, like in a door. It does not tell the stop latch of the L2 that it steers along a measured way, so the rule of the latch holds: only the way it knows, only while the scan sees the rear free. A way on which somebody has driven it by hand the latch knows from the wheels (added the same evening, owner decision 2026-12-25). Only where it knows no way does the robot stay, and the app says what to do.

**Until it goes back it stands** (added the same evening). In those 4 s the controller turned it on the spot towards the path, as far as the motion gate let it: by 39 to 100 degrees. So askew to its own way it cannot go back, and it stood at the wall for good. Before, the L2 had held it there by chance; with one protection beside a wall nothing did (found by the L2 session, one of three places). Where it knows no way back, or has tried it three times, it turns as before. While it gets on straight ahead it neither stands nor goes back: one answer that saw too little room beside a shoe rack had stopped it there, and it went back 26 cm for nothing (GitHub, "regal").

**It also goes back when there would be room to go on, but it does not get on for 4 s.** The search finds a turn with 4.2 cm, and the motion gate, which looks at every scan, does not let it pass. That counts as wedged in. Not when something stands in front of it: then it waits.

**When the localization puts the position right while it goes back, its way goes along.** The wheels have told that way a moment ago. After a leap of 4 cm it seemed to have left it, stopped after 6 cm, and knew no way any more.

**No way from where it stands: back first, then the way from there** (added the same evening). With its nose closer than about 10 cm to a wall the wheel axle lies where the costmap says that no robot can be, and the planner names no way at all. Whoever had parked it like that with the controller heard "no free way" after two minutes, for every order. Now the tree asks `door_path` for a way from 30 cm further back on the way on which the robot has come (action `plan_from_behind`). It is wedged in where it stands, so it goes back as described above and then follows that way. If the map does not know what stands so close, it may be a person, and the robot waits for 20 s first. If it does not know on which way it came, for example right after switching on, the mission ends after 20 s with `too_close`, and the app asks to drive it away from there by hand.

**Somebody in front of it is waited for.** Only what stands beside the arms starts the search.

**On the measured line through a narrow door the door rule decides alone.** There an arm may come closer than the search wants. When both had a say, they took turns, the way back began anew each time, and the robot gave up beside a handle (one calculated drive of 33).

**Turning round in a narrow hall** (added the same evening). The hall of the third home is 1.05 m wide. Between two doors at its sides the map showed it 0.99 m wide in one place and 1.02 m elsewhere, so that place counted as a door, 31 times on 143 planned ways. That did no harm until the robot stood there and had to turn round, with the handle of a closed door beside it. "Between the posts" it does not turn on the spot. It drove a curve, 20 cm to the side, and there it stood 3 cm beside the wall for good. Two changes:

- A wide gap is a piece of the hall when 0.6 to 0.9 m away the hall is just as narrow on both sides of it. Real doors and gaps between furniture stay: none of the ten doors of the second and third home is lost.
- Between posts it may turn on the spot after all when the way leads more than 45 degrees elsewhere and 38.5 cm around the axle are free.

Whole software in that hall with the seven handles: turned round, bathroom, bedroom, and back, 19.6 m in 412 s, no stop by the L2 and no step back.

Three faults in front of doors came to light on the way. All three made the robot turn to and fro:

- As soon as the line through the door was less than 25 cm beside it, the path leapt there. Now it comes to the line at a slant, but not past a handle in front of the wall: the robot has to be beside that first.
- The first turn on the spot cost nothing in the search for the way to the line, so straight across seemed as good as at a slant, and the two took turns: 340 degrees in 36 s in front of one door. Now it counts.
- One noisy view from 0.9 m away, with 5 mm instead of 3 cm of room on the usual line, made the robot search another line, and it kept to such ones, now from the left and now from the right. Now the usual line stays until it is short by 5 mm more, and comes back as soon as it has room.

Two more came to light on 2026-12-26. A long drive of the L2 session on GitHub ended in the bathroom: 1 m in front of its door, with the handle of the open leaf ahead, the robot turned to and fro until the mission gave up. Nothing was touched.

- The line that leads past a handle begins 1.2 m in front of the wall. From nearer by, the way led back to that place as soon as the planner's route kept more than 30 cm away from the leaf, and otherwise onto the line at once. That hook was 17 cm long, but the controllers look 20 and 30 cm ahead: one drove it, the other left it out. Now the line begins where the robot is, unless something stands on it. And no way leads back by less than 35 cm if there is another one.
- The goal in the bathroom lies 1 m behind the door, and the next one led out through the same door. When the first 10 cm of the path led a little deeper into the room, the robot seemed to be on its way in still. The door was not found a second time in the other direction, and the robot followed the planner's path, which knows neither leaf nor handle, to the wall beside the door. Now a path that comes back through the door counts as the way out.

## Evidence

Calculated drives (`tools/fahrsimulation/wegprobe.py`: real planner, door rule, gate, and stop zones; a gate that has closed opens again after 0.5 s without a break, the latch after 2.5 s, as the real ones do):

| | before | now |
|---|---|---|
| 32 random starts right beside something, away within 45 s, the way there known | 4 | 24 |
| The same after somebody drove it there by hand | 6 | 15 |
| From beside the door post to the bathroom, 48 drives: arrived | 44 | 45 |
| Turned on that way, of that on the spot | 186 degrees, 9 s | 164 degrees, 7 s |
| Third home, any room to any other | 24 of 24 | 33 of 33 |
| Second home | 35 of 35 | 54 of 54 |
| Third home with seven handles of closed doors in its hall, any room to any other (later the same day) | 39 of 40 | 40 of 40 |

With standing until it goes back (added the same evening), again calculated, the last 60 cm driven there by hand:

| | before | now |
|---|---|---|
| The place in the hall that the L2 session found | 4 of 10 free | 8 of 8 |
| Its two other places, in the bathroom and beside a shelf | not counted | 8 of 8 and 12 of 12 |
| 51 new random starts 2.5 to 5.5 cm beside something | 29 free | 34 free, none lost |

Whole software: free after 32, 33 and 25 s at the three places.

At 14 of those 51 starts the planner names no way at all. With the way from further back, 44 other random places with the nose 3 to 7 cm from something, the last 60 cm driven there by hand, calculated: all 44 free, 19 before, 2.4 cm at the least from anything. Of the 51 starts it is now free from 46. Any room to any other in the second and third home: 64 of 64 at the first attempt, as before. Whole software, nose 5 cm from the wall of a hall: before, given up after 125 s without moving; now free after 27 s, and there after 120 s.

Three of the 32 starts are gaps of 59 cm with no way out at all. The three drives from the door post that fail begin so close to it that only backwards leads out, and a calculated drive knows no way there.

Whole software in real time:

| | before | now |
|---|---|---|
| From beside the door post to the bathroom, 2.4 m | 82 to 98 s, 224 to 366 degrees on the spot | 65 to 69 s, 84 to 122 degrees |
| Start at a desk with an arm 3.6 cm beside the leg of a chair | 136 s without moving, given up | free after 8 s, through two narrow doors in the kitchen after 164 s |

Out of the bathroom again, from 0.9 to 1.2 m in front of its door and up to 21 cm beside the line, the handle known from the way in (added on 2026-12-26):

| | before | now |
|---|---|---|
| 32 calculated starts, 0.9 to 1.1 m away | 27 at the first attempt; the others turned by up to 1000 degrees | 31; the last one showed the second fault |
| 40 other starts, 0.9 to 1.2 m away | not counted | 40, at least 2.8 cm from the handle, no stop |
| Any room to any other, second and third home | 107 of 107 | 120 of 120, 2.3 cm at the least |
| Whole software: into the bathroom, on to the bedroom, three places to stop | 1 of 3 long drives on GitHub gave up there | 3 of 3, through the door 49 to 54 s after the order |

A third start shows the limit: an arm 5.6 cm from a wall, the robot turned 8 degrees towards it. Going on along the wall would bring the arm to less than 4.2 cm, so the search finds nothing. The robot turned by 2 degrees whenever the gate opened for a moment, and was free after 82 s. A slower turn, for which the gate looks less far ahead, would solve only one or two of 60 such places.

## Impact

`homemy_navigation` only: `way_off.py`, `door_path.py`, `door_path_node.py`, `door_line.py`. No contract, no message and no limit changes, and no new parameter. Motion gate, stop zones and stop latch stay as they are, but for the two points added the same evening. A search takes 0.05 to 0.3 s on the development computer, and only while the robot stands closer than 0.38 m to something.

## Validation

- `homemy_navigation`: 383 tests passed, 27 of them in `test/test_way_off.py`; the new ones for slanted paths and for one noisy view fail with the software before. With the narrow hall 427, of which the two new cases for it fail with the software before.
- `homemy_bringup` (all but the long drives), `homemy_drivebase`, `homemy_motion_gate`, `homemy_mission` and `homemy_simulation`: all passed.
- With the two faults found on 2026-12-26: 375 tests of `homemy_navigation` passed. Seven of the eight new cases fail with the software before.
- Calculated drives and drives with the whole software as listed above, no contact with anything in any of them. Second home, whole software, kitchen and bathroom through three narrow doors: no stop and no second attempt.
- The ten long drives on GitHub start with this commit; their results are in pull request 4.
- Not tested: the real robot.

## Risks and Rollback

- The scan sees one height, 0.164 m. A thing beside the robot that is higher or lower counts only if the L2 sees it, and beside and behind the arms it does not.
- With more noise than in the simulation the gate stops the robot further from a wall, and the search has to keep more room (`KEEPS`).
- Turning by up to 300 degrees at a wall may surprise somebody.
- Rollback: revert the commit. `go_back_on_floor: false` switches off going back beside walls and at carpets.
