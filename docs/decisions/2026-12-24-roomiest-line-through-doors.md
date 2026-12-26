# The Line With the Most Room Through a Narrow Door

Status: works in the calculated drives, never run on the robot. It changes where the path leads through a measured door and when the robot tries again. No protection and no released margin is changed.

## Context

Until now the way round a handle was two arcs with fixed numbers ([door handles](2026-12-23-door-handles-and-backing-up.md)): made for walls 0.10 m thick and for leaves that stand open at exactly 90 degrees. All doors of the invented homes are like that. Real ones are not: frames are 0.08 to 0.25 m deep, and a leaf stops at 85 degrees or at 95.

With random invented doors three weak points showed up:

- **The arc began too early.** It starts 8 cm behind the front of the wall. In a deeper frame the arms are still between the posts then, and the robot stood there with 1 cm beside an arm, although a way with more than 2 cm everywhere existed.
- **The leaf turned the whole door.** The direction of a door is found from everything that is square to its wall, and the leaf counted as well. A leaf at 85 degrees made the measured door up to 6 degrees askew in 27 of 100 views from 0.25 m in front of it. The robot then went through askew, 3 mm beside a post, sure that it went straight.
- **A threshold squares the robot.** At 0.05 m/s a threshold of 5 mm always turns HomeMy square to its edge: 9 degrees askew into it are 9 degrees turned there. A way that is planned askew over it cannot be driven as planned, and the position does not notice the turn.

## Decision

**The line is searched for** (`door_line.py`). From behind the door backwards, for every 2.5 cm along it, every centimetre across it, and every 2 degrees of direction: what is the best that can still come? Counted is the room between everything the LiDARs see and the real shape of the robot, the hanging arms and the base with its round corners. The narrowest place decides, tight bends cost a little. That takes 50 ms and is dynamic programming on a map of distances, nothing learned.

- `door_path` searches when the usual arcs leave less than 8 mm, or when no way leads onto them, and from then on once a second from where the robot is. In ordinary doors the arcs stay as they are.
- In a door above 0.75 m the motion gate asks for its usual 3 cm. There the same 8 mm count on top of that: a leaf that leans into the way behind such a door made the robot stop beside it.
- 5 mm beside a post are worth much less than 15 mm: the noise of the LiDAR makes the motion gate stop there again and again.
- Between two places of the search the mean of both counts, but a place from which every way ends at a wall adds only a little to the one beside it. With a tenth of the price of a wall in it, ways with 20 mm of room seemed impossible, or not, as the grid happened to lie: at 64 of 432 invented doors more than 5 mm were given away.
- Of many lines alike the last one is kept. A metre in front of the door another one every second made the robot turn to and fro.
- A handle counts as 2.3 cm nearer than it is, because the L2 stops an arm within 2 cm of it.
- While the casters may be on a threshold the robot still does not steer. A threshold cannot be seen, so both cases count: with one, whose edge turns the robot square, and without. If nothing led on after that, it would go back and try again; that has a price, too.
- Only where nothing else leads past a handle may it steer 6 cm earlier, as soon as the arms have left the posts. If a threshold is just there, its edge holds the robot straight for another 1 to 2 s, and the wheels slip.
- If the search finds less than the 5 mm that are released, the robot stays on the line it had. That line goes along when the door turns out to be elsewhere, for example after a threshold has turned the robot. If there is none, it waits in front of the door.

**The door is measured without its leaf.** Outside the frame the leaf counts only a twentieth. What every view tells of the direction is added up on the way to the door, and from between the posts the leaf is compared with itself, at whatever angle it stands. How deep the posts are is measured, too. A wall that runs along the way no longer counts as the back of the door's wall.

**It is found again after a threshold has turned the robot far.** The door was looked for within 12 degrees. After a turn of 14 it was lost for good, and everything behind it was driven 15 degrees beside the line. Now it is also looked for as if the robot had turned on the spot, by up to 25 degrees.

**How deep it is in the door, two scans tell** (`slipped`, added on 2026-12-25). While a threshold turns the robot square, its wheels slip, and it believes itself up to 6 cm further than it is. The back of the wall showed that, but where furniture hides it nothing did: the robot took the handle for so much nearer and went back up to seven times. Now everything that it saw between the posts, before its casters came to a threshold, is compared with what it sees now.

**One point alone does not make a handle longer** (2026-12-25). From close by the L2 sees a dozen points of it. One of them stood out 2.5 cm further than all others, and the robot went back.

**Surfaces that were seen many times are calmer.** One view is noisy by 6 mm, and the nearest of its points decides. For the search, points of posts and leaf are put where those surfaces were seen on average; whatever stands out by 2 cm or more stays where it is.

**The handle counts from its leaf.** On a leaf that comes a little into the way, the handle comes further in as well. Until now it was taken for an obstacle. And what stands out by less than 2.5 cm of a surface that the small LiDAR has seen there is that surface: when the L2 showed a whole wall for a moment, points of a post stayed as a handle. If a door turns out to be more than 5 cm or 4 degrees from where it was thought to be, what was seen beside it until then is forgotten.

**A handle begins where most of the last seven views say so**, not at their mean. At times the L2 reports the whole leaf. Between the posts the small LiDAR looks along the leaf and hardly hits it, so nothing told the two apart there: twice in a row that moved the beginning of the handle 9 cm towards the wall, the robot evaded with its arms still in the frame, and came within 1 mm of a post. Now the leaf also counts where it was seen from in front of the door. The same drive with the same noise keeps 11 mm.

**One door after the other.** The robot turned towards the next door, so that the L2 could look at its handle, while its casters were still at the threshold of the one before. It now leaves that first, and turns as soon as its casters are off. While they are on the threshold, the path ends with the line through the door: the controller looks 0.7 m ahead there, and the way to the next door, round the corner in the same hall, was near enough for it to steer 19 degrees askew.

**In front of the middle of a door that the map draws too narrow.** The place where the robot waits until it has measured a door was given up when the posts on the map stood closer together than the robot is wide. Then it stayed 0.60 m away from the wall, and in a hall it is always nearer than that: it stopped where it was, around the corner, and never measured the door. The posts of the map no longer count for that place, and in a hall the robot goes on until it is less than 0.70 m from the middle of the door.

**A wide gap that is not in line with the door next to it is no door.** Between furniture was a gap of 0.96 m, and 0.8 m behind it a door of 0.68 m, 0.22 m further to the side. The robot was to go straight through both, which nobody can, and turned to and fro between them. Above 0.85 m on the map such a gap is left to the planner.

**A door may be wider than on the map**, by up to 0.22 m, when the robot measures it from right in front. One that was 0.14 m wider than on the map was never believed, and the robot waited in front of it until the mission gave up. Narrower than on the map stays suspicious at 0.12 m.

**Trying again.** Behind the posts the robot goes back only so far that its arms and casters stay out of the door. If that did not help, the next try may use the whole 0.30 m, still counted from where it was stuck first. A door below 0.80 m in which it was stuck is then driven like a narrow one: slowly, on the measured line, 1 cm at the sides, which the owner has released on 2026-12-23.

## Evidence

Random invented doors, driven by the real door rule with a simple controller and laser noise: clear width 0.68 m, frame 0.08 to 0.25 m deep, leaf at 90 ± 5 degrees on either side and in either direction, a handle 5.5 cm out of the leaf, walls beside the way, furniture, and a threshold at any depth in every second door (`tools/fahrsimulation/tuerprobe.py`). No motion gate and no L2 stop there, so what would touch counts as touched.

| The same doors | Through without touching, before | now | Touched, before | now |
|---|---|---|---|---|
| 0.665 m, 30 doors | 18 | 27 | 0 | 1 |
| 0.68 m, 140 doors | 100 | 136 | 9 | 0 |
| 0.72 m, 30 doors | 22 | 30 | 2 | 0 |
| 0.78 m, 30 doors | 28 | 30 | 2 | 0 |
| 0.85 m, 30 doors | 30 | 30 | 0 | 0 |

At the others the robot waits in front of the door or stands in it: the leaf leans far into the way on the robot's side, or furniture stands where it would have to evade. The one touch is 4 mm, in a door with 2 cm on each side whose leaf stands at 83 degrees; the motion gate stops at 5 mm.

Calculated drives with the planner, the full physics, and thresholds, in the invented home `zuhause_2` between its rooms, all from or to the two doors of 0.68 m, on four maps that are each drawn a few centimetres wrong in another way: 53 of 53 arrived at the first try, never closer than 1.9 cm to a wall or a leaf, and neither the motion gate nor the L2 stopped the robot. One of these maps shows the kitchen door 0.55 m wide. There the first version of this change gave up at 2 of 6 drives, because it never got to where it could have measured the door.

Direction of the measured door over the whole way through, with a position that drifts, 24 random doors for each angle of the leaf (80, 85, 90, 97 degrees): never more than 3 degrees off, 1.3 degrees in 95 of 100 views. Before, 27 of 100 views were off by more than 3 degrees at 85 degrees, 0.25 m in front of the door. The middle is right to 1 cm.

Thresholds in the full physics, 0.05 m/s, 5 mm: turned back by 2.7, 6.1, 8.8, and 11.8 degrees after an approach at 3, 6, 9, and 12 degrees. That is with a sharp edge. With one that rises in three steps of 2, 1.5, and 1.5 mm over 8 mm an approach at 12 degrees leaves 11: a rounded or bevelled threshold hardly turns the robot (2026-12-25).

How far the wheels have slipped, compared with the truth of the simulation (complete software, a narrow door with a threshold, there and back twice): 70 views, 3 mm off as a rule and 8 mm at most, with a slip of up to 5.6 cm; 10 ms each.

## Limits

- Leaves that lean far into the way on the side from which the robot comes stay impassable. A person has to open them further.
- The search trusts what the LiDARs see. What neither of them shows is not planned for; the protection is the same as before.
- Never run on the robot. Its real casters and thresholds may behave differently.
- Where a handle stands 13 cm into the way behind a sharp threshold, the robot may still have to go back once: turned square, it has 5 mm too little room for the way round it.

## Rollback

Set `Limits.roomy` in `door_path.py` to a large negative number: then the arcs are used everywhere, with the better measurement. For the state before this change, revert the commit; nothing else depends on it.
