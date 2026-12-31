# Decision: HomeMy plans tight places with its true outline and trusts its position in a rearranged home

Date: 2026-12-29
Status: built, tested in simulation only
Related: [walking round a narrow place](2026-12-29-another-way-round.md), [the roomiest line through a door](2026-12-24-roomiest-line-through-doors.md), [backing up](2026-12-23-door-handles-and-backing-up.md), [self-healing](2026-12-22-self-healing.md)

## Why

In 100 homes that our own program had invented all 600 drives arrived. The owner found that too good to be true, and was right: the homes came from the same hands as the software, and the faults had been removed in those very homes. So agents who do not know this software designed 36 other homes, with four levels of difficulty: doors shut, half open, narrow and wide, slanted furniture, and everything moved after the mapping run. 24 of them are for learning, 12 stay sealed until the end (`tools/fahrsimulation/gegenprobe/README.md`: yardstick, method, limits).

The whole software, as it was then (6c8a1f89), brought HomeMy to the goal in **216 of 308 orders** that are possible for its body, on 2.1 km of way: 104 of 108 in easy homes, 74 of 97 in medium ones, 32 of 84 in hard ones, 6 of 19 in extreme ones. It **touched something three times**, and about 80 times somebody would have had to help.

What held it, in the order of how often:

1. **It planned for a circle.** Nav2 knows the robot as a circle of 26 cm; its arms are 62 cm apart. Where the best way left 8 cm or more beside the outline 122 of 129 orders succeeded, with less than 6 cm only 15 of 51 (first 18 homes). The path led it into lanes at a slant in which it fits only straight, and past half-open leaves for which the rules for doors know no line.
2. **It gave up a position that was right.** 12 orders ended with `localization_lost`, or were refused afterwards. Each time the robot was 0 to 11 cm off. Suitcases and a wheelchair hid the walls, less than 60 % of the scan fitted the map.
3. **With full hands the L2 held it.** That is the business of the L2 session ([full hands](2026-12-29-full-hands-l2.md)).
4. **All three touches happened while it turned on the spot** beside something at the height of its arms that the small LiDAR does not see: twice the frame of a clothes horse, once a door handle that the L2 had not shown.

## Decision

**The true outline has the last word** (`homemy_navigation/true_shape.py`). After all other rules `door_path` checks whether the outline fits on the next 1.2 m of the path, with 3.8 cm to spare, against everything that both LiDARs show, and against the handles that must be on every open leaf. If not, it searches a way of its own over places and directions: forwards, in curves of 1 m and more, and turning on the spot, up to where the path fits again. It prefers room, keeps 4.2 cm, and goes down to 3.2 cm only where nothing else leads on. On such a way it stays while that is free.

- Measured lines through doors keep their own, smaller margins, but only while the outline finds on them what the width of the door promises.
- **Where the LiDAR cannot look, the walls of the map stand.** An open leaf hid the wall behind it, and the way led round the leaf and through that wall. In the 100 own homes 10 of 596 drives failed for that and for the next point, 2 before.
- A handle that is only supposed on the leaf of a measured door does not count against its line: the robot waits there until the L2 has looked.
- Between the posts the rule for doors leads the robot past the handles that it has measured. If it knows of none, the outline is asked there as well: a leaf stood open at a slant behind the door, and the line led into the corner between the leaf and its handle.
- **Where nothing leads through, it does not try.** After three searches the place counts as closed, like the narrow places that it leaves alone. Whoever plans finds another way, or says that there is none.
- **It goes back only where the outline has room for that**, the turn at the beginning included. Outside doors nobody had asked.

**In a door it goes on until its casters are off the threshold, and only then it turns.** So far only narrow doors had that rule. In one of 87 cm the robot turned for a new path with a caster at the threshold, the wheels spun, and it lost position and order.

**The wheels vouch for the position.** Too little of the scan fits, but it fitted well not more than 6 m of way ago, and AMCL has followed the wheels since: then the position stays trusted. On longer ways a search around the robot decides, 60 cm and 60 degrees: the scan must fit nowhere better than where the robot takes itself to be. And when the wheels have spun and the scan says nothing clear, it stands where they began to spin, for the LiDAR saw the same picture all the time.

**What has gone is told to those who plan in a rearranged home, too.** So far only while 80 % of the scan fitted, and where most things had been moved that was never so: old furniture went on barring the way on the map.

**The scan is averaged over the last eight** (0.8 s, `calm_scan.py`) before the outline is laid on it. One scan measures a spot to about a
centimetre; in a gap with 3.5 cm beside each arm the way was there in one second and gone in the next, and the robot turned to and fro. Where
somebody moves nothing is averaged. The motion gate still looks at every single scan.

**Points of the L2 close to the robot count when two of the last three clouds show them.** Beside a post single clouds had points between the post
and the arm, or on the arm itself, each time somewhere else, and each of them ended the way through the gap.

**It stops exactly where it has to turn.** The next answer comes 1.3 to 1.6 s after the last one, and until then the robot rolls 7 cm. In a hall,
with a bottle in its hand, 4 cm were free all round where it was to turn and 3 where it stood: there it could neither turn nor go on. Now the
answer waits until the robot is there.

**Beside furniture, too, it steers itself when it goes back**, if it has come there in the last 50 s and the outline has room on that way. The stop
latch of the L2 used to undo its last commands one by one. The last one had been the beginning of a turn, by half a degree, for which there was
no room: "went back 0 cm", until the order ended. Still 30 cm at most on its own way, and the motion gate checks every command.

**What only the L2 has shown counts for as long as the L2 cannot look there again** (`seen_before.py`, at most five minutes). HomeMY had stood in a
doorway for more than the 60 s for which the filter of the L2 remembers. Askew after a turn on the threshold it went back, came round, left its way
by 14 cm, and an arm touched the top of a hall table. The small LiDAR saw one thin leg there. Now it works out where the controller will take it on
its way back, in doorways as well, and goes only where there is room beside such things, or where it was just as close to them when it came.

**What has left while the L2 looked elsewhere is forgotten, too (2026-12-31).** In the long drive `menschen` somebody stood where HomeMY was to go, and
walked off to the side. By then it looked 60 to 80 degrees past that place. For the memory they went on standing there: with half a metre free all
round it said "No room to turn here", went back and tried again for 140 s, until the order ended (GitHub, `1b4426ff`). Driven once more on the test rig,
the same encounter ended otherwise, and no better: the planner took the goal for occupied, because the filter of the L2 remembers for five minutes what stood
beside the robot while the robot stands. It stood there for two minutes, looked 107 degrees past an empty place, and gave up. Three rules now, for things of
every kind:

- The small LiDAR looks all round, and of somebody it sees the legs. What stood on something that it had seen has left as soon as it looks through
  there, unless something that is not on the map stands within 20 cm: then it may only have moved a little.
- Where the L2 cannot look, its filter repeats for up to 60 s what it remembers, also the way on which somebody has just walked off. That confirms nothing.
- Without a way to a goal at hand (1.3 m) HomeMY turns to look there before it asks again ([homemy_mission](../../src/homemy_mission/README.md)), and so keeps an eye on
  whoever really stands there. The same encounter once more: it turned, the place was free after 7 s, and it arrived 28 s after they had left.

The recorded drive once more, with the same measurements, begun at four different moments: it is never wedged there again, and 22 to 37 s after somebody
left nothing of them counts any more. Up to 17 s of that the filter of the L2 still showed them. What hangs on a wall stays known, and so does what stands on
legs that something hides, or beside a chair that somebody takes away. In 100 invented homes 598 of 599 calculated drives arrived and nothing was touched
(595 of 598 before), so it does not forget what is still there.

**With less than 3.3 cm beside an arm there is no way.** Until the evening of 2026-12-29 the limit was 3.8 cm, because the noise of single beams
made the motion gate stop the robot below that. Since it takes the mean of three scans and of neighbouring beams, 97 scans of 100 let it pass
with 3.5 cm ([steady scan](2026-12-29-steady-scan-in-the-gate.md)).

**Where something is close beside it, it comes back to its way gently**, as it does between the posts of a measured door. In a door of 70 cm it was
4 mm beside its way and a degree askew, and steered back so hard that an arm swung out by 4 mm: the gate held it.

**Its own way goes along when the localization puts the position right.** The way was found between a handle and a door post, with 4.2 cm on each
side, and it stayed where it was on the map. In a half-open door the map came 3 cm aside under the robot and back again within 3 s. Each time the
way lay beside the gap, was lost, and the robot went back, three times, and then stood there. Doors and handles went along already.

**Where it is tight it turns at half the speed.** The motion gate looks a second ahead along every command. At 0.2 rad/s those are 11 degrees, even
if only 7 are left to turn. In the same door it held the robot for two minutes, although there was room (found by the L2 session). In recorded
drives the gate let 92 of 107 such turns pass to their end, and at 0.1 rad/s all of them.

**Between door posts, too, it turns where its own way turns.** The rule for doors had said that only curves may be driven there, and that stayed. In a
kitchen door the robot was to turn by 24 degrees and then to go straight on. It cut that corner, came out 3 cm beside its way, and the curve back
led within 1 cm of the post. The motion gate held it for 37 s, five times in a row (home w1_4).

**If it does not get on along its own way for three answers, 4 s, it looks for a new one from where it stands**, and where there is none it goes back
at once.

**Where the controller for open rooms would cut a corner too closely, the exact one drives.** `door_path` works out where the first one would take
the robot in the next 60 cm. Up to 5 cm lay between that and the path.

**It looks straight ahead before it goes into a narrow place.** A turn costs the search more where less than 4.2 cm are free, and on the last 15 cm
before. Its way used to turn the last degrees between the posts, and the robot is never quite as far round as its way. It also looks for a way of its
own as soon as the path has less than 4.2 cm somewhere, before 3.6: such a path had led into a door at a slant. The way that it finds is put into the
middle to a millimetre or two; the search knows places one centimetre apart, 3.3 cm on one side and 4.7 on the other.

**After a turn on the spot it goes on along its way.** It has turned before the next answer comes, and drives on. Until then it had been told a
straight line in the new direction, and was 4 cm beside its way after three turns.

**A way that closes is looked for anew**, every fourth answer at most: from 1 m away a gap seemed 1 cm further aside than from close by.

**What it remembers counts only where it could touch it from where it stands**, up to 0.68 m, and not beside an edge that the small LiDAR sees now. The
handle of a leaf, seen a minute ago, had wandered 10 cm into the door while the robot turned round, and closed it.

**In the simulation the L2 now always knows the arms, as on the robot.** Until the evening of 2026-12-29 it did so only with full hands. All five
touches in set A happened with empty hands, and the numbers with empty hands until then belong to a robot whose arms nobody guards
([what the L2 session found](2026-12-29-edges-beside-the-arms.md)).

The margins of the protection are the same as before. Motion gate and L2 check the robot on these ways like on any other, with 3 cm.

## Evidence

- **Position:** calculated for the places where the robot really was, in nine homes that had been rearranged most: the search around it confirms 94 of 100 right positions and none of 972 wrong ones, among them 324 that were off by 20 cm to 1 m and 324 turned by 8 to 40 degrees.
- **Single orders that had failed**, once more with the whole software: living room in w4_3, where it had lost its position, now 164 s; kitchen in w1_2 192 s instead of giving up after 399 s; hall in w1_2 with a mug and a bottle 74 s.
- **The half-open door of home w3_4:** the children's room in 82 s, before it gave up after 250 s.
- **The door of 70 cm in home w4_4:** in three rounds of the counter-check not one of the 28 possible orders to another room got out of the first. Now there in 57 to 79 s and
  back in 57 to 91 s, six times out of six (single drives, whole software, the last three states of that evening).
- **The gap of 69 cm in home w6_4:** there and back at the first attempt; before, 1 of 36 orders got through.
- All 24 homes again: see `tools/fahrsimulation/gegenprobe/README.md`.

Not selected: a smaller circle or the true footprint in Nav2's own planner. It would close the narrow doors, or let the path through where the robot does not fit; the direction in which it stands matters, and Theta* does not know it. Also not selected: less than 3 cm beside furniture. That is for the owner to decide; so far 1 cm holds in measured doors only.

## Risks and Rollback

- Nothing of this has run on the robot. The search takes 0.3 to 0.6 s here, and it runs at most every third answer where it finds nothing.
- A wrong leaf in the scan costs 5.5 cm of room for a handle that is not there. What the map shows as a wall counts as a wall.
- Behind a real error of more than 6 m of way without a scan that fits, the robot still says that it is lost. That is right.
- Way back: revert the merge. The older rules are all still there and take over where the search finds nothing.
