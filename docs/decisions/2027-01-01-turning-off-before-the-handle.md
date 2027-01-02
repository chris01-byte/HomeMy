# Turning Off Before the Handle Where There Is No Room Behind It

Status: in software, tried in simulation only. A plain fault of narrow doors, found on 2027-01-01. It depends on no home, door or order.

## Context

With other random numbers 4 of 594 calculated drives on `main` (39961d48) did not arrive. One only took longer than the 300 s after which the calculation stops. In the three others the robot stood in front of an open door of 68 cm and called it blocked until the time was up. With the numbers before that it had been 4 of 592.

The place is always the same: the leaf stands open behind the door, with its handle 0.67 to 0.75 m behind the wall. A low table stands 1.25 m behind the wall. The route of the planner turns away from the leaf right behind the posts, with plenty of room. But `door_path` wanted to go straight on past the handle first, 1.05 m behind the wall. There it was 26 cm from the table and could not turn any more. So no way led on, and the door counted as blocked.

There already was a rule for this (`not_reached`, since 2026-12-25, for shoes in a hall): what the robot does not come to, because it can turn before, is no handle. It looked for that room only on the way that ignores the handle. In a door of 68 cm the leaf is 34 cm beside that way, and turning takes 37.5 cm. Where the robot has moved over, as it does to pass a handle, there are 39 to 40 cm.

## Decision

If a narrow door would count as blocked and a handle stands behind it, the robot moves over as if to pass the handle and turns off before it, where there is the most room (`turns_off`). Only if

- there it can turn on the spot with 3 cm to spare, from posts, leaf, handle and everything else that is known, and
- its way on keeps as far from the handle as that. Round the end of the leaf no way leads before the handle, so there the door stays blocked.

Where the robot found a way until now, nothing changes.

**Between the posts it keeps to the kind of way on which it came in,** past the handle or turning off before it. The first version (77eb0274) did not: after one answer without a way past the handle it would have turned off in the middle of the bend round it. In 23 calculated drives through two doors of 68 cm that never happened, but six tests show it. One answer without a way never changed the path between the posts before, and it does not now.

## Numbers

Calculated drives through the three invented homes in which it had stood in front of such a door (37, 40 and 70), hanging and carrying, each with the same random numbers:

| | Rule of `main` | Now |
| --- | --- | --- |
| Arrived | 28 of 36 | 36 of 36 |
| Touched something | 0 | 0 |

In the moments in which it had stood there, its new way turns off 47 to 52 cm behind the front of the wall, with 39.6 to 40.5 cm of room, and keeps at least 39.3 cm from everything behind that. Its arms sweep 34.5 cm.

## Limits

- The handle has to begin at least 0.43 m behind the wall. Nearer there is no place to turn before it.
- The route of the planner has to lead away from the leaf. If it does not, the robot still waits, and the mission looks for another way.

## Back

Revert the merge.
