# The Line With the Most Room Through a Narrow Door

Status: works in the calculated drives, never run on the robot. It changes where the path leads through a measured door and when the robot tries again. No protection and no released margin is changed.

## Context

Until now the way round a handle was two arcs with fixed numbers ([door handles](2026-12-23-door-handles-and-backing-up.md)): made for walls 0.10 m thick and for leaves that stand open at exactly 90 degrees. All doors of the invented homes are like that. Real ones are not: frames are 0.08 to 0.25 m deep, and a leaf stops at 85 degrees or at 95.

With random invented doors three weak points showed up:

- **The arc began too early.** It starts 8 cm behind the front of the wall. In a deeper frame the arms are still between the posts then, and the robot stood there with 1 cm beside an arm, although a way with more than 2 cm everywhere existed.
- **The leaf turned the whole door.** The direction of a door is found from everything that is square to its wall, and the leaf counted as well. A leaf at 85 degrees made the measured door up to 6 degrees askew in 27 of 100 views from 0.25 m in front of it. The robot then went through askew, 3 mm beside a post, sure that it went straight.
- **A threshold squares the robot.** At 0.05 m/s a threshold of 5 mm always turns HomeMy square to its edge: 9 degrees askew into it are 9 degrees turned there. A way that is planned askew over it cannot be driven.

## Decision

**The line is searched for** (`door_line.py`). From behind the door backwards, for every 2.5 cm along it, every centimetre across it, and every 2 degrees of direction: what is the best that can still come? Counted is the room between everything the LiDARs see and the real shape of the robot, the hanging arms and the base with its round corners. The narrowest place decides, tight bends cost a little. That takes about 40 ms and is dynamic programming on a map of distances, nothing learned.

- `door_path` searches in doors below 0.75 m when the usual arcs leave less than 8 mm, and from then on once a second from where the robot is. In ordinary doors the arcs stay as they are.
- A handle counts as 2.3 cm nearer than it is, because the L2 stops an arm within 2 cm of it.
- While the casters may be on a threshold the robot still does not steer. A threshold cannot be seen, so both cases count: with one, whose edge turns the robot square, and without. If nothing led on after that, it would go back and try again; that has a price, too.
- Only where nothing else leads past a handle may it steer 6 cm earlier, as soon as the arms have left the posts. If a threshold is just there, its edge holds the robot straight for another 1 to 2 s, and the wheels slip.
- If the search finds less than the 5 mm that are released, the robot stays on the line it had. If there is none, it waits in front of the door.

**The door is measured without its leaf.** Outside the frame the leaf counts only a twentieth. What every view tells of the direction is added up on the way to the door, and from between the posts the leaf is compared with itself, at whatever angle it stands. How deep the posts are is measured, too. A wall that runs along the way no longer counts as the back of the door's wall.

**Surfaces that were seen many times are calmer.** One view is noisy by 6 mm, and the nearest of its points decides. For the search, points of posts and leaf are put where those surfaces were seen on average; whatever stands out by 2 cm or more stays where it is.

**The handle counts from its leaf.** On a leaf that comes a little into the way, the handle comes further in as well. Until now it was taken for an obstacle. And what stands out by less than 2.5 cm of a surface that the small LiDAR has seen there is that surface: when the L2 showed a whole wall for a moment, points of a post stayed as a handle.

**A door may be wider than on the map**, by up to 0.22 m, when the robot measures it from right in front. One that was 0.14 m wider than on the map was never believed, and the robot waited in front of it until the mission gave up. Narrower than on the map stays suspicious at 0.12 m.

**Trying again.** Behind the posts the robot goes back only so far that its arms and casters stay out of the door. If that did not help, the next try may use the whole 0.30 m, still counted from where it was stuck first. A door below 0.80 m in which it was stuck is then driven like a narrow one: slowly, on the measured line, 1 cm at the sides, which the owner has released on 2026-12-23.

## Evidence

Random invented doors, driven by the real door rule with a simple controller and laser noise: clear width 0.68 m, frame 0.08 to 0.25 m deep, leaf at 90 ± 5 degrees on either side and in either direction, a handle 5.5 cm out of the leaf, walls beside the way, furniture, and a threshold at any depth in every second door (`tools/fahrsimulation/tuerprobe.py`). No motion gate and no L2 stop there, so what would touch counts as touched.

| The same doors | Through without touching, before | now | Touched, before | now |
|---|---|---|---|---|
| 0.665 m, 30 doors | 18 | 26 | 0 | 1 |
| 0.68 m, 140 doors | 100 | 134 | 9 | 1 |
| 0.72 m, 30 doors | 22 | 29 | 2 | 0 |
| 0.78 m, 30 doors | 28 | 30 | 2 | 0 |
| 0.85 m, 30 doors | 30 | 30 | 0 | 0 |

At the others the robot waits in front of the door or stands in it: the leaf leans far into the way on the robot's side, or furniture stands where it would have to evade. The two touches are 3 mm, with a leaf at 79 degrees, and one in a door with 2 cm on each side; the motion gate stops at 5 mm.

Calculated drives with the planner, the full physics, and thresholds, in the invented home `zuhause_2` between its rooms, all from or to the two doors of 0.68 m: 41 of 41 arrived at the first try, never closer than 1.7 cm to a wall or a leaf.

Direction of the measured door over the whole way through, with a position that drifts, 24 random doors for each angle of the leaf (80, 85, 90, 97 degrees): never more than 3 degrees off, 1.3 degrees in 95 of 100 views. Before, 27 of 100 views were off by more than 3 degrees at 85 degrees, 0.25 m in front of the door. The middle is right to 1 cm.

Thresholds in the full physics, 0.05 m/s, 5 mm: turned back by 2.7, 6.1, 8.8, and 11.8 degrees after an approach at 3, 6, 9, and 12 degrees.

## Limits

- Leaves that lean far into the way on the side from which the robot comes stay impassable. A person has to open them further.
- In wide doors, above 0.75 m, the line is not searched for yet. Where a leaf leans into the way behind such a door, the robot may turn off too early and stand beside it.
- The search trusts what the LiDARs see. What neither of them shows is not planned for; the protection is the same as before.
- Never run on the robot. Its real casters and thresholds may behave differently.

## Rollback

Set `Limits.roomy` in `door_path.py` to a large negative number: then the arcs are used everywhere, with the better measurement. For the state before this change, revert the commit; nothing else depends on it.
