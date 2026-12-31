# Out of there by itself

Status: accepted (driving session, within the owner's demand of 2026-12-22 that the robot heals itself). Simulation only. Its first round did not get better; what was wrong with point 7 and what else held the robot: [held, it goes back](2026-12-30-held-it-goes-back.md).

## Context

In the fifth round of the counter-check (24 homes of independent agents, 4eae2c4f) nothing was touched on 2.3 km, but 34 times the robot stood somewhere for good at the end of an order, and mostly for the next ones as well. A person would have had to fetch it. The yardstick says: never.

Three guesses were looked at in the recordings, and two of them were wrong:

- **"It has driven into a dead end and may go back only 30 cm."** Calculated with the true outline and the true furniture of homes w1_4, w4_4 and w5_4: from 32 of 36 such places a way led out forwards or with a turn, with at least 2.5 cm to spare, and from 8 places looked at more closely it was 0.2 to 2.4 m long.
- **"The way on is closed."** In 80 of 375 orders the planned way suddenly grew by more than 3 m while the robot drove. 36 of these orders failed, of the others 83 of 295. In home w1_6 the shorter way was closed by three points in the air behind the edge of a door leaf, for some seconds. The robot turned its back to it at once, and so never saw that it was free.
- **"Somebody holds it."** Of 4886 s that it stood in failed orders the motion gate, the stop latch or the localization had said why for at most 4142 s. For the rest nobody had: beside something that only the L2 sees its governor allows no bend, and stops everything that bends more than a radius of 2 m.

## Decision

1. **Patience with the shorter way** (`another_way.ShorterWay`). When the planner suddenly names a way that is more than 2 m longer than what was left, the robot stands and looks for up to 6 s and asks for a way anew every second. If the shorter one is free again, it goes on. Not when the door rule itself has just left a narrow place alone, and not for a new goal. The app says why it waits.
2. **To the next place where it can turn round** (`true_shape.to_an_open_place`, `DoorPath.way_out_of_here`). When it has stood for 10 s and cannot go back either, it no longer looks along its path only. It searches 1.2 m around, then 2.4 m, for the cheapest way with its true outline to any place where it has 4.5 cm all round in every direction, goes there, and asks the planner for a way from there. At most twice from around the same place in one drive. The search takes 0.2 s.
3. **The planner may begin there as well** (`plan_from_behind`). If it finds no way from where the robot stands, `door_path` offers the place 30 cm behind on its own way, as before, and now also that open place. Only if neither helps, a person is asked.
4. **Going back is no longer forgotten.** While the door rule waited for the L2 to look at the next door, nothing counted as "no room to turn": beside a chest the robot had gone back 8 cm of its 30, and stood there for this order and the next two. Now 10 s are enough. And the time between two questions counts from the last answer: one that took more than 3 s on a slow computer had passed for a new drive, and everything counted from the beginning again.
5. **Straight on where it may not steer** (`DoorPath._straight_on`). Ways of its own began with a bend of up to 4 degrees, only because the search knows places one centimetre apart. Where the L2 allows no bend they now begin exactly straight, up to where it does.

6. **It learns from standing** (`DoorPath.held`). Told to turn or to bend to one side for 4 answers, and it stands as it did although nothing is in front of it: then something holds it to that side, whatever that is. Its next way does not begin with that. The same place, 6 cm and 9 degrees around, counts for 20 answers. Not while it waits for data, and not while somebody stands in front of it.
7. **After four times at one place it takes another way, if one leads to its goal, and after ten it gives that place up for this goal** (`DoorPath.goes_round`, `gives_up`; changed in the afternoon, see below). A line across it closes it for whoever plans. If no other way leads there, it tries on, and works it out anew each time. Not while it stands in that place itself: from there every way leads on. When it has given up, the order ends at once with `too_tight`, and the app asks to clear something out of the way there. For another goal, or 20 s after the drive, the place is open again. Before, a pause of 3 s was enough to count from the beginning. Only those times count in which its wheels have rolled back at all.

8. **"No way" is not said from inside a narrow place.** If there is no way to the goal at all for 6 s and the robot stands where it cannot turn round, it first goes to the next open place, and the order ends there. Else it blocks itself for the next order. `plan_from_behind` then answers with the way out alone.

9. **Its own ways begin gently.** In a hall with 4.9 cm on each side the robot stood for 13 to 50 s. The recorded chain of commands showed the motion gate, not the L2: its way led it 2 cm aside, into the middle, within the first 10 cm. That made 0.09 rad/s, and an arm would have come closer than 3 cm. Now it takes up to 45 cm of way for that (`in_the_middle`), and with less than 6.5 cm of room it comes back to its way only as fast as the gate lets it (`_gently`; before, below 4.3 cm), counted the way the gate counts: with the first bend held for a second. It now sets off after 4 s.

10. **Where its wheels spin in a turn it first rolls on** (`DoorPath.tries_otherwise`). At the edge of a mat of 8 mm the casters catch when it turns on the spot. If it does not go back, because it knows no way back or that has not helped, its next way goes 12 cm straight on before it turns. Twice at one place, then a person is asked as before.
11. **Between the posts "blocked" is no reason to wait for good.** In front of a door somebody may be about to leave it. Between its posts, with a leaf across the line, nobody does: after 10 s it looks for a way out there as well.

12. **The line through a door answers only for the room that the door promises** (`DoorPath._between_the_posts`). Between the posts nothing was wrong until something really stood inside the outline. Behind a door of 74 cm with a leaf half open the line led to 7 mm from the handle, and there the robot stuck. Now a place on that line counts as good with the room that the width of the door leaves at the posts, and with 3.6 cm once the arms are behind them. Otherwise the true outline looks for a way, and if there is none, it takes the line as before. Not for a handle that it has measured: past that the line leads by half a centimetre, on purpose.

13. **A path that doubles back is not driven as it is** (`doubles_back` in `door_path.py`). Past a handle in front of the wall the line through a door begins up to 1.3 m in front of it. If the robot stands nearer, its path led back there, and then on along the line. The controllers look 20 to 30 cm ahead: as soon as that corner was nearer, they looked round it, and the robot turned to and fro. Now the true outline looks for a way onto what comes behind the corner. If it finds none, the path stays as it is. Only for that corner, not for one behind a door: a first version was for all of them, and held the robot for 45 s where a path led sharply round a post (calculated drive, home 32).

14. **It gives the latch of the L2 the time to open** (`_stands_for_good`, `RATHER_ON`). A clear way opens that after 2.5 s of the same command. After two times back in vain the robot had only 1.5 s of patience. Now it is 4 s while that latch is closed. And with less than 10 cm left of its way back it does not try again what has not helped: the controller calls the goal reached 15 cm before the end of a path, so it only stood there.

15. **One moment of spinning wheels is no reason to give an order up** (`_tries_on`). Its casters had jammed at a threshold, it looked where it was, the door was to be measured afresh, and 8 s later the order was over with `wheels_spin`. 14 orders of six rounds ended like that. Now it stands for 4 s and tries on. At the third time at one place somebody has to help.

16. **It remembers its way in for longer, and from a little beside it.** 78 times in round 11 it stood in a tight place and said that it knew no way back. Mostly its 30 cm were used up, and that is the owner's limit. But having gone back a little askew it stood 4 cm beside its former way, and then the whole way was lost; and turning by 23 degrees to and fro 20 times filled the memory of 400 steps. Now it may stand 8 cm beside it (`BESIDE_ITS_TRACK`), and the memory holds 4000. With the 30 cm it knows a way in 22 instead of 18 of those places, with 1.5 m as a trial in 54 instead of 34, and in 37 instead of 11 more than one metre of it. Whether it gets back onto that way without coming closer to anything, `_free` works out before it goes, as before.

17. **It turns where the L2 lets it since that evening** (`SWING_LEAST`, `_may_turn`): until 4 cm are left, 5 cm around arms that carry, and away from what is nearer already ([the owner's decision](2026-12-30-turning-until-four-centimetres.md)). Until then the search left out every turn that had not 21 degrees more to spare beside what only the L2 sees, for its governor would not have begun it. The rear counts now, too.

The limits of the owner stay: 3 cm between furniture, and 30 cm back at most on its own way. Four and ten times at one place are numbers of this session, taken from the tables below.

## Evidence

How often the robot had gone back at one place (within 0.8 m) during an order, and what became of the order (rounds 4 and 5, all 24 homes):

| times | 0 | 1 | 2 | 3 | 4 | 5 and more |
| --- | --- | --- | --- | --- | --- | --- |
| arrived, of the orders that are possible with 3 cm | 454 of 500 | 48 of 64 | 10 of 19 | 10 of 18 | 4 of 12 | 4 of 43 |

**Giving up after the fourth time was wrong,** and it cost more than it brought. In 34 of the 49 failures of round 8 and in 39 of 52 of round 9 the robot had given a place up. Hardly any other way led anywhere, so that ended the order, and mostly the next ones too. Possible orders in which it had gone back four times or more at one place:

| times | 4 | 5 | 6 | 7 | 8 and 9 | 10 and more | together |
| --- | --- | --- | --- | --- | --- | --- | --- |
| rounds 4 to 6, it tries on | 5 of 9 | 2 of 8 | 1 of 4 | 2 of 9 | 3 of 8 | 0 of 8 | 13 of 46 |
| rounds 7 to 9 and two more like them, it gives up after the fourth | 4 of 93 | 3 of 29 | 0 of 8 | 2 of 9 | 1 of 14 | 0 of 6 | 10 of 159 |

In home w1_4 a threshold of 6 mm made its wheels spin twice. It went back each time, that counted, and so it gave up a passage with 6.5 cm on each side that it had driven through in every round before. How much the new numbers bring, the next round has to show. In home w6_4, with 31 mm on each side, it got out twice in round 6, after the tenth and the eleventh time: that is luck, not a way. With `own_way_side_margin_m:=0.01` it arrived behind that place on the test rig, 14.3 m in 388 s.

**The line through a door** (point 12). In 60 recorded drives on the test rig the robot answered 564 times from between the posts of a door. In 82 of them the line came closer than 3.3 cm to something behind the posts, and the outline knew a way with more room: 58 times without a measured handle, in 12 drives. Home w1_4, whole software, from the back hall into the bedroom, a door of 81 cm with a threshold of 5 mm and a leaf that stands open by 67 degrees:

| | before | now |
| --- | --- | --- |
| closest to the leaf or its handle | 1.7 cm by the true furniture, 0.7 cm by its own measurement | 2.7 cm by its own measurement |
| what became of the order | stood there for two minutes, and for the next order | tried ten times, then `too_tight` after 338 s |

**It still does not get in there.** Its way turns behind the posts while the casters are on the threshold. There they jam while the wheels turn on, and the robot was up to 17 cm away from where it believed to be. In rounds 6 to 9 and three trials 1 of 21 orders arrived, and that one with casters of 50 mm.

**The path that doubles back** (point 13). Home w3_1, an easy one, round 10: from the bedroom to the kitchen the robot turned to and fro between 0 and 150 degrees for two minutes, with 23 cm free all round, until the order failed. The door rule with a simple controller that looks 22 cm ahead, 16 starts in front of such a door: before, 70 to 381 degrees of turning and 14 to 34 answers until it was at the door, now 70 to 234 degrees and 14 to 24 answers. The whole software drove the same order twice on the test rig without that fault, with the old rule, so there it is not shown.

**The latch that could not open** (point 14). Home w6_3, round 11, from the kitchen into the bedroom, a door with a threshold and a leaf half open: the robot had gone back 24 of its 30 cm, with an arm 3.7 cm beside a console in the hall, and the L2 had closed its latch. For 57 s it changed its mind every two to three seconds, eight times "back" by the last few centimetres, and on for less than 2 s in between. When it happened to be told to go on for 2.5 s, the latch opened at once. By then it had counted ten times back, and soon gave up its only way. In six rounds 7 of 18 possible orders through that door arrived.

Whole software, places where robots had stood for good on GitHub:

| | before | now |
| --- | --- | --- |
| w1_6, out of the bedroom into the living room, the shorter way closes for a moment | not in 420 s, or in 247 s with the change of the map alone | arrived in 160 s after 6.8 m, 5 cm to the nearest thing |
| w5_4 with a mug, past a door handle 2 cm beside the arm | stood there, for this order and two more | passes at the first attempt |
| w1_4 with a mug, begun in a hall 70 cm wide between a chest and the wall, to be turned back | stood there, for two orders | after 10 s 0.6 m on to where it can turn, arrived in 139 s after 5.4 m |
| w5_4, to a room whose door is shut, through a gap of 70 cm beside a chest | 420 s, stands in the gap | through the gap at the second attempt, "no free way" after 297 s |
| w5_4, from there back out of the dead end | not | **not:** it stands 5 degrees askew with 3.4 cm on each side, and may neither turn nor go on nor back |
| w1_4, over the edge of a mat, and through a door whose leaf stands half open | "wheels spin" after 10 s; on GitHub never through that door | rolls on and turns, crosses the threshold square, and then **not:** the gate holds it beside the leaf |
| the same with `own_way_side_margin_m:=0.01`, simulation only | | arrived in 111 s, 1.4 cm beside the handle, no touch |

The line about the dead end shows the limit. In a gap of 70 cm the robot gets in, straight, and not out again. Two rules hold it there: the motion gate with its 3 cm, and the governor of the L2, which lets it not turn by a single degree there, because the arms would need room for 18 degrees more. Tried with 1 cm instead of 3 (`own_way_side_margin_m:=0.01`, simulation only): it stands in the same place, 3 degrees askew. So less protection alone does not help there; it has to stay straight, or the L2 has to allow small corrections at creeping speed.

857 navigation tests and 159 tests of the mission manager pass. Of our own homes the five hardest, calculated with a1d4826c: 36 of 36 ways, 1.7 cm at the closest. The same drive with f762024a comes to 2.5 cm, in a measured door of 68 cm.

## Risks and Rollback

- If the shorter way really is closed, every such change costs 6 s.
- Between the posts the search now runs more often, 0.05 to 0.2 s each time.
- The open place may lie further inside a dead end. From there the robot can turn, and comes back through the same narrow place, now straight. If it cannot, it says so after the second time.
- Ten times going back and on again take up to four minutes. Whoever waits for the robot sees it try. If it is the only way, the order ends there, and the next order opens it again.
- Way back, each on its own: `WAITS = 0` in `another_way.py`; `LEAVES_AFTER = 1e9`, `LOOKS_ROUND_AFTER = 1000`, and `GIVES_UP_AFTER = 4` (as before) or `1000` (never) in `door_path_node.py`; `HOLDS_AFTER = 1000` in `door_path.py`; `_straight_on` returns its path.
