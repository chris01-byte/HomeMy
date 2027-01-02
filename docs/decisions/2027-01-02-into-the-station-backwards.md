# HomeMy Goes Into Its Charging Station Backwards

Status: accepted (owner, 2027-01-02: "Warum fährt er dann nicht einfach mit der Rückseite an die Ladestation? Dort wäre ja alles frei." and, asked whether it may go back 25 to 35 cm for that although only the small LiDAR looks behind it: "Ja, er darf rückwärts fahren zur Ladestation. Hiermit ist meine Erlaubnis gültig").

Replaces one point of the [contract of the station](../../contracts/hardware/charging-station.md): until now the contacts were at the front.

## Context

With its face to the wall a hand that carries something reaches 9.7 cm beyond the contact plane, and the wall is 10 cm behind it. HomeMy could not charge with anything in its hand. It would also have had to leave backwards, 60 cm into a room that it had not looked at for hours, and behind it only the small LiDAR sees, 16 cm above the floor.

The front had been chosen because the small LiDAR and the wheels are there and the L2 sees nothing behind. Calculated anew: between base and bell the small LiDAR sees straight back as well, 20 degrees to each side, and the robot meets the contacts just as well.

## Decision

1. The contact strips are at the back of the base. Seen along the robot they change sides; the station stays as it is.
2. HomeMy comes forwards to 0.6 m in front of the station and looks at the place with the L2. If something lies there, such as a cat, it waits and after a minute gives up.
3. It turns round on the spot, looks for the station behind itself, and **goes back 25 to 35 cm** to the contacts, at most 5 cm/s, the last 3 cm at 2 cm/s.
4. If more than 40 s have passed since it has looked, for somebody has held it, it goes away, looks again, and begins anew.
5. It leaves forwards.

This is the only way back that it has not come itself and where no table is ahead. It holds only here, for this distance, with its back to a station that its LiDAR has found.

## Evidence

Nothing measured. Calculated: 120 of 120 ways with all errors together arrive (start up to 15 cm beside and 20 degrees askew, LiDAR wrong by 15 mm, casters that swing round, drive late by 0.2 to 0.45 s), at most 1.8 mm beside the middle, 29 to 33 cm back (`src/homemy_docking/test`). In the CAD the back is as even as the front, x = −0.200 m, and nothing stands behind the shell there for 9 cm.

Simulated by the session for driving with the whole software, physics and casters, without an L2 (2027-01-02): docked and charged 4 of 4 times, at most 1.5 mm beside the middle and 0.3 degrees askew, 31 and 32 cm back in one go, never faster than 49 mm/s, about 50 s from the order, nothing touched. With an L2 the stop latch holds it after the turn, as expected; it gives up, drives out forwards, and tries once more.

## Impact

- `src/homemy_docking`, the contract, the contact field in `hardware/charging-station/mechanik`.
- Motion gate (session for driving): its exception for the last 15 cm now holds for the back.
- Stop latch of the L2 (its own session): it lets the robot go back only the way it came. It needs an exception of its own, once the sensor is there. Until then, with `use_l2`, it turns round and comes no further.
- The gap between base and bell must stay open at the back as well, also for cables.
- Still not decided: whether it goes there with something in its hand. There is space for it now, but while it charges its arms have no power and hang.

## Risks and Rollback

- While it goes back, what is lower than 16 cm and comes only then is not seen and is touched at up to 5 cm/s. That is at most about 20 s after it has looked.
- How the real casters behave when they swing round is open. The first trials stop 5 cm in front of the contacts (`stop_before_m`).
- Rollback: `git revert` of this change; the contacts at the front fit the same station.
