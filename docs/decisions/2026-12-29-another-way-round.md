# Decision: HomeMy walks round a narrow place if it can, and else through the middle

Date: 2026-12-29
Status: built, tested in simulation only. Since 2026-12-30 the way round must be an easy one: [held, it goes back](2026-12-30-held-it-goes-back.md). Since 2027-01-02 it also leaves alone what it waits for in vain
Related: [the roomiest line through a door](2026-12-24-roomiest-line-through-doors.md), [how HomeMy carries something](2026-12-29-carrying-pose.md), [self-healing](2026-12-22-self-healing.md)

## Why

All rules for narrow doors were made in three invented homes. The question was whether they hold anywhere else. So a program now invents homes, any number of them, and the robot drives through them by calculation (`tools/fahrsimulation/erfinden.py`, `viele.py`).

In 100 homes, three ways each, 293 of 300 drives arrived with hanging arms and 294 of 300 with something in both hands. Carrying costs nothing. What went wrong had never shown in the three homes, and it was nearly always the same with hanging arms:

- **A gap beside a table.** The shortest way led between the open leaf of a door and a coffee table, 69 cm wide. The robot is 62 cm wide. It tried the gap for two minutes and gave up. On the other side of the table there was more than a metre of room.
- **To and fro in front of a door.** Before a narrow door the robot stands and looks for the handle. If the way to the middle of the door was just as wide as needed, the noise of the LiDAR opened and shut it every few seconds. The robot turned to and fro, and while it turns no look counts.
- **A path close to a corner although there was room.** The planner knows the robot as a circle of 26 cm, for otherwise it would close narrow doors. Its path went 32 cm past the end of a door leaf, with 38 cm free on the other side. The robot needs 34. It followed the path to the centimetre, stopped, went back, and tried the same again.

## Decision

**A narrow place is left alone if another way leads to the goal.** As soon as the robot has measured it:

- if the way round is at most 3 m longer, at once. Through a narrow place it drives at 5 cm/s, close to both sides, and first it stops to look: that takes longer than a few metres more;
- however long the way round is, if the place is narrower than any door (0.66 m), or the robot was stuck in it twice.

Only floor that the map knows counts as a way. At first the walls alone counted. Then a way seemed to lead round the outside of the home, and the robot left the only door of the kitchen alone (whole software, 2026-12-29).

If there is no other way, nothing changes: it goes through as before. The same rule takes another door into a room when the first one is blocked.

**What it means for the others.** `door_path` says which places it leaves alone, `/homemy/door_path/shut`. The localization manager, which already tells the planner what is gone from the map, tells it that these count as walls. Two seconds later the planner is asked again. After the drive all places are open again, and also 6 s after the planner has found no way without them.

**A path moves to the middle.** For the next 2.5 m it keeps 39 cm from everything that the LiDARs see beside it, or as much as there is. So much the robot needs to turn there. The measured line through a door stays as it is, and so does the end of the path (`homemy_navigation/in_the_middle.py`).

**Where it looks from is decided once.** If the way to the middle of the door is not free, the robot looks from where it stands, and stays with that.

**It turns in front of a handle if there is no room behind it.** 1.10 m behind a door stood a desk. Past the handle of the open leaf, 0.80 m behind the door, the robot could not turn any more, so it waited in front of an open door. Now it looks for a place to turn on the way through the door, which keeps away from the leaf. Before, it looked only on the axis of the door, and there 3 cm were missing.

**The rest of the path stays as it is.** If a path turned back towards the wall right behind a door, the rule for the handle drew more than a metre of it together into a line of 14 cm to the side. The robot turned after it and got stuck beside a bed. That was a mistake in `to_the_side`.

**The top of a table counts where the robot turns.** The small LiDAR shows the legs, the L2 the top. For the way through a door the points of the L2 do not count within 8 cm of what is known, for its noise would make the door look too narrow. So the robot believed that the top ended at the legs. It stuck out by 4 cm, the robot turned towards its corner until its own L2 held it, and it did not get away. Now everything counts that stands 3 cm or more in front of what the small LiDAR shows, wherever the robot turns or drives beside something (`DoorPath.look_near`). And if it is held after a turn on the spot, it may go back on its way although it is askew to it ([going back](2026-12-23-door-handles-and-backing-up.md)). Either of the two alone solves that place.

At first such an edge only kept paths from coming nearer to it. That was worse than before: 596 of 600 (GitHub, d0de53b4). A path stayed 32 cm beside the end of a leaf because of a desk on the other side, where the middle would have left 39 cm on both sides. Now the edge counts like any other thing. The line of a door that is only on the map does not hold the path any more either, for such a door may be the gap between a leaf and a desk. And the robot stops to look for a handle only where it has room to turn.

**In front of a door only its measured line stays.** Until then the path did not move at all within 0.9 m of a narrow door. So it passed the end of the leaf at 32 cm, with 41 cm to the leaf and to a wardrobe in the middle, and three times the robot got no further there. Now the way to the line goes through the middle too, up to 0.4 m in front of the posts.

## What it was tested with

Calculation only: the real planner, the real rule for doors, and the real protection, against a model of the robot.

- 100 homes, three ways each (GitHub, 22b09d67): 298 of 300 with hanging arms and 299 of 300 with something in both hands, no touch.
- The two places that were left (homes 32 and 40) are the reason for the last two rules above. With them it was 599 of 600 (GitHub, a85fb708).
- The last one, home 6, is the reason for the next section.
- The three homes of the repository: as before, every drive arrives without a touch.

## Rejected

- **A planner that knows the real width of the robot.** Its grid has cells of 5 cm, and a door of 0.68 m leaves 3 cm on each side: it would close doors that the robot fits through.
- **A higher price for narrow places in the planner.** The price of a cell can be at most five times that of a free one. A gap of 20 cm then costs a metre, and the way round the table was longer.
- **Trying the gap first and giving up later.** Two minutes are lost each time, and with something in the hand every try is a risk.

## Open

- Something that nobody has on the map, for example a chair, may stand on the way round. Then the planner says so, and the robot comes back to the narrow place. (Changed on 2026-12-30, see below.)
- All of it on the real robot.

## Changed on 2026-12-30

In home w4_4 of the independent agents the robot left a door of 74 cm alone. The way round led through a double door with 3 to 4 cm on each side, and there its outline did not fit. So the planner found no way at all, everything was open again, and the robot left the same door alone once more: to and fro for 20 minutes, four orders long.

- If the planner finds no way, those places are opened first that the robot only did not choose (`DoorPath.opens_again`). For the same goal it goes through them. What did not fit stays closed until nobody finds a way without it either.
- A place of 72 cm or more it does not leave alone at all, unless it was stuck in it twice. Since it plans with its true outline it gets through with 5 cm on each side, and nobody knows what stands on the way round.

## Changed on 2027-01-02

The rule asked first whether the robot had measured the place. In front of a gap of 65 cm between a door leaf and a coffee table (home 1) it never could: from there the LiDAR saw one leg of the table at most. In another drive it had measured 71 cm from leg to leg, and the L2 saw the top stand out into the way, so no line led through. Both times it waited until the order failed, with more than a metre of room on the other side of the table.

- **Where the robot has waited in vain for ten answers, about 10 s, from one place, it takes any other way to the goal, however long** (`DoorPath.leaves_alone`). In vain means that it cannot measure the place from there, or that no way leads through. The same helps in front of a door that is closed by now, or where somebody stays.
- Should no other way lead there after all, it waits at that place as before, and does not leave it alone again for the same goal.
- While it comes nearer or turns, it does not count as waiting: it may see more in a moment.

Calculated again with the same random numbers, the three drives in home 1 that had failed arrive, and so do the three with something in the hand. In home 60 a drive had ended between two tables with 67.5 cm. There nothing was wrong: stuck twice, the robot went round by itself, and it arrives after 308 s. The calculation ends after 300.

## Way Back

`roundabout` = 0 and `no_door` = 0 in `Limits` (`homemy_navigation/door_path.py`): then a place is left alone only after the robot was stuck in it twice. `WANTED` = 0 in `in_the_middle.py`: paths stay as the planner makes them.
