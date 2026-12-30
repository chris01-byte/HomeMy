# Out of there by itself

Status: accepted (driving session, within the owner's demand of 2026-12-22 that the robot heals itself). Simulation only.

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
7. **Four times at one place, then that place is given up for this goal** (`DoorPath.gives_up`). A line across it closes it for whoever plans, so another way is found, or the order ends with "no free way". For another goal, or 20 s after the drive, it is open again. Before, a pause of 3 s was enough to count from the beginning, and it went back up to 9 times.

The limits of the owner stay: 3 cm between furniture, and 30 cm back at most on its own way. Four instead of three times at one place is a number of this session, taken from the table below.

## Evidence

How often the robot had gone back at one place (within 0.8 m) during an order, and what became of the order (rounds 4 and 5, all 24 homes):

| times | 0 | 1 | 2 | 3 | 4 | 5 and more |
| --- | --- | --- | --- | --- | --- | --- |
| arrived, of the orders that are possible with 3 cm | 454 of 500 | 48 of 64 | 10 of 19 | 10 of 18 | 4 of 12 | 4 of 43 |

Whole software, places where robots had stood for good on GitHub:

| | before | now |
| --- | --- | --- |
| w1_6, out of the bedroom into the living room, the shorter way closes for a moment | not in 420 s, or in 247 s with the change of the map alone | arrived in 160 s after 6.8 m, 5 cm to the nearest thing |
| w5_4 with a mug, past a door handle 2 cm beside the arm | stood there, for this order and two more | passes at the first attempt |
| w5_4, to a room whose door is shut, through a gap of 70 cm beside a chest | 420 s, stands in the gap | through the gap at the second attempt, "no free way" after 297 s |
| w5_4, from there back out of the dead end | not | **not:** it stands 5 degrees askew with 3.4 cm on each side. With 3 cm of protection it may neither turn nor go on nor back |

The last line is what 3 cm between furniture mean in a gap of 70 cm: the robot gets in, straight, and not out again. No rule of the way search can change that.

759 navigation tests and 156 tests of the mission manager pass.

## Risks and Rollback

- If the shorter way really is closed, every such change costs 6 s.
- The open place may lie further inside a dead end. From there the robot can turn, and comes back through the same narrow place, now straight. If it cannot, it says so after the second time.
- A place may be given up although a fifth try would have got through: about one order in 150. If it is the only way, the order ends there, and the next order opens it again.
- Way back, each on its own: `WAITS = 0` in `another_way.py`; `LEAVES_AFTER = 1e9` and `GIVES_UP_AFTER = 1000` in `door_path_node.py`; `HOLDS_AFTER = 1000` in `door_path.py`; `_straight_on` returns its path.
