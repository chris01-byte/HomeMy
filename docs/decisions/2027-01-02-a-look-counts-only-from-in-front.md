# A Look Counts Only From in Front of the Door, and No Lean Without Room for It

Status: in software, tried in simulation only. Two faults at narrow doors, found on 2027-01-02. Neither depends on a home, a door or an order.

## Context

An arm touched the open leaf of the bathroom door of zuhause_3 (long drive `andere_wohnung`, main 073a06c5, GitHub). It is the second touch of this kind; [the first](2027-01-01-straight-between-the-posts.md) was on 2027-01-01 at the same door on the way out.

**It took a point on the leaf for the handle, and so it did not look.** In front of a narrow door HomeMY goes to the middle, turns to the door and waits until the L2 has shown where the handle is, or three times that there is none. That was skipped here. 50 s earlier, from the far end of the hall, one point of the L2 on the leaf itself had been off by 8 cm. It passed for a handle 26 cm behind the wall. And every look from up to 2.5 m counted, also from beside the door, where the post hides the place of the real handle.

**So it came in from the side, and moved over too late.** It drove straight from the hall into the door, about 25 cm beside the middle at first. 8 cm in front of the wall the L2 showed the real handle, 58 to 70 cm behind it, and HomeMY moved over from it between the posts. There it was 8 degrees askew when its wheels came to the wall and 15 degrees when they left the threshold.

**Then it leaned.** Its right drive wheel left the threshold of 5 mm before the left one. That leans the robot by 0.6 to 0.7 degrees, 13 mm at its shoulders, and the arm was 12 mm from the leaf. The motion gate was told 13.5 mm there, and it did stop the robot. But it lets a command pass that brings nothing closer than it is now. Along the edge of the leaf the side of the arm stayed 12 mm away all the way, so the gate opened again.

The same point had passed for a handle in another recorded drive through this door (a165cdc0), and the robot was 19 degrees askew there. Of 307 recorded passages through narrow doors these two were the most askew, and the next was 11 degrees.

## Decision

1. **A look counts only from where no post hides the place at which a leaf behind the door has its handle,** on either side (`Passage.shows_handles`). That is worked out from the door as measured: for 68 cm from up to 37 cm beside the middle 45 cm in front of the wall, and 42 cm at 1 m. Else HomeMY stops in front of the middle and looks, as it does at every other narrow door. Where it cannot turn in front of the middle, for example for a leaf that stands open there, there is no better place: then looks from beside the door count as before.
2. **Where it will lean, as much as that has to be free before it drives on**, whether something comes closer on the way or not (`Margin.leans`, `/homemy/door_path/leans`, rule in [`motion-gate.md`](../../contracts/ros/motion-gate.md)). Not in a door where its wheels have felt no threshold. Going back is always allowed. This is stricter than before, never less.
3. **Held there for its lean, it turns straight on the spot and goes straight on** until its arms are out (`DoorPath._squares_up`). Else it comes again just as askew: in a small bathroom with no room in front of the door it did so three times, and the order failed. Only there, and only after the gate has held it for a second.

Nothing changes at the limits of the owner, at the speed, or in the program of the L2.

## Evidence

**The same order with the whole software,** from the kitchen to the bathroom of zuhause_3, before and after. Both times the point on the leaf passed for a handle again, 11 and 10 cm into the way:

| | Beside the middle of the clear way, 45 cm in front of the door | Askew, 5 cm in front of the wall and on the threshold | Left beside the arm beyond the lean | Time |
| --- | --- | --- | --- | --- |
| before | 26 cm | 18 and 15 degrees | 3 mm | 163 s |
| now | 2 cm | 1 and 2 degrees | 13 mm | 179 s |

With the final version it came in there three more times in one order, because the overloaded computer was late with the clouds of the L2 and the stop latch held it: 1.5 degrees at most in front of the wall, 3 on the threshold, 14 mm left at least.

**36 calculated drives through the three hardest invented homes,** with the same random numbers before and after: all 36 arrived at the first try, both times, in 172 s on average. 15 of them were the same to the second. The motion gate held the robot for 3 s in all, before for 12. The least distance to anything was 2.7 cm on average, both times, and 0.9 cm in one narrow door, both times.

**Who leans needs the room.** In the same 307 passages I worked out how much room was left beside the arm beyond the lean. It was less than nothing in two drives, and those are the two in which an arm touched. The next had 1.7 mm to spare. What the motion gate measures beside an arm is right to 2 mm, in 90 of 100 scans: with 12 mm of room it holds the robot, with 18 it lets it go.

## Rejected

Both treated what followed, not the cause, and were built before that was found.

- **Crossing over to the line right in front of the door.** HomeMY does that anyway when it goes there to look. As a rule of its own it turned the robot round for nothing in a home where it could not turn back to the door, and an order took 295 s instead of 216.
- **Turning straight on the spot between the posts every time,** not only where the gate has held it. In 44 calculated approaches to two bathroom doors, 2 to 3 mm less room was left beside the arms on average than with the present rule: it stayed beside the line where it had turned.
- **A wider margin for all askew robots.** In 6 of 307 recorded passages less than 5 mm were to spare beyond the lean. With such a margin they would all have gone back, four of them for nothing.

## Risks and Rollback

- It stops to look in front of more narrow doors than before, 2 to 4 s each, where it comes from the side.
- If the gate holds it in the door for its lean and turning straight does not help, it goes back up to 30 cm, as it does for everything else that holds it there.
- Back: revert the merge.
