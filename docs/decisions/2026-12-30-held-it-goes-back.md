# Held, it goes back

Status: accepted (driving session, within the owner's demand of 2026-12-22 that the robot heals itself). Simulation only.

## Context

The seventh round of the counter-check drove with [out of there by itself](2026-12-30-out-of-there-by-itself.md) (f762024a). It did not get better. In the 16 homes read so far 171 of 246 orders arrived, 180 in the round before, still without a touch. Of the orders that are possible with 3 cm, on computers that kept up, 22 of 163 failed. Read one by one:

| what stopped them | orders |
| --- | --- |
| it had given a narrow place up and stood right in front of its own line across it: "too close to something" with 5 to 10 cm of room all round, or no way from there | 10 |
| the stop latch of the L2 was closed for 100 to 340 s, and the door rule told the robot to drive on | 8 |
| other | 4 |

The first is a fault of the change of that night. The line that closes a place for whoever plans came back to the door rule with the map, as a wall. It went by 0 to 25 cm from the axle, so no way began there, and the robot itself took it for a thing beside it. For the next order as well.

The second is older. Three things can keep the robot from going back. They were found by playing recorded drives back to the rules:

- Behind a passage the edge of a table had passed for a door handle, 28 to 98 cm behind the wall. So the passage seemed to last until 1.4 m behind the wall, and before going back the robot waited for it to be measured afresh. It lay behind it.
- After going back 3 cm the motion gate held it for a moment. Then it had forgotten the other 27 cm.
- By its own reckoning it had room, so nothing told it that it was stuck. Closer than 3 cm to something the L2 lets it neither drive on nor turn, only go back.

The way back was free, with 4 cm and more.

## Decision

1. **Held by the L2 for 4 s although it is told to drive, it goes back** (`DoorPathNode._barred`). A clear way opens the stop latch after 2.5 s. If data had been late, 12 s. Not when something is behind it.
2. **It keeps the rest of its way back** (`WayBack._still_behind`, `_driven_there`). What it has gone back counts: never more than 30 cm from where it was stuck first.
3. **A door that lies behind it need not be measured afresh.** After 5 s the localization is good enough. Between the posts it is not.
4. **After going back twice in vain it looks for another way out** before it tries that again. And when it stands for good it says why, every 10 s.
5. **Its own lines are no things** (`DoorPath._without_lines`). After it has given a place up, a way begins at least 32 cm from the line, and on this side of it. "Too close to something" needs a wall of the map, or four points of a sensor, within 26 cm: a single point in the air was enough before. A new order gets its full 20 s.
6. **What is longer than 45 cm is no handle** (`Passage.beside`). A line past a handle keeps 4 cm, for the leaf is behind it. Beside furniture the true outline looks for the way with the most room, as everywhere else.

The limits of the owner stay: 3 cm between furniture, 30 cm back at most on its own way.

## Evidence

- Home w3_3: the real robot stood beside the table for 290 s, for two orders. Its way back was free: 3.1 cm where it stood, at least 4.2 cm behind it. Played back, the passage behind it counts until 1.43 m behind the wall, it stands at 0.79 m, and cannot measure it. What the door rule really decided there is not in the recording. From now on it is: the robot says why it stands.
- Whole software with a stop zone 1.5 cm wider than it is, so that it is held beside that table: arrived in 70 s after three times back.
- Handles in the logs of four rounds: 6834 of 7388 reports are shorter than 30 cm, 279 are 30 to 39 cm long, 275 longer. Each case is held by a test.
- How much of this helps in whole homes only the eighth round can tell. The change of the night before looked good on the test rig as well.

## Risks and Rollback

- Somebody who stands in front of the robot for more than 4 s, within 5 cm, makes it go back up to 30 cm. It does that slowly, on the way that it has just come, and not when the L2 sees something there.
- Way back, each on its own: `BARRED_FOR = 1e9` and `IN_VAIN = 1e9` in `door_path_node.py`; `NO_HANDLE = 1e9` and `SEES_IT_BY = 1e9` in `door_path.py`.
