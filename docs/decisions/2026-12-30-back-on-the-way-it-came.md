# Back on the Way It Came, and Along Its Curve

Status: accepted (owner, 2026-12-30: secure the way back). Built on the same day, tested in simulation only.

## Context

The owner wants the protection to check before every piece backwards whether an arm would touch something there. After the filter had learned [where things are](2026-12-30-remembered-where-it-is.md) and [how near they are](2026-12-30-three-centimetres.md), two things were still missing:

- **It went back beside the way it had come.** In round 9 of the counter-check an arm came against the post of a door (home w1_4). The robot had turned by 14 degrees on the spot. `door_path` then took it back straight, twice 10 cm. The latch takes commands back by their distance. A turn on the spot has none, so it fell out as if it had been undone. Later the latch drove its own way back, and after 20 cm it was 3 cm beside its track.
- **It looked straight back only.** The driving session saw it held seven times by the handle of a pram 4 to 7 cm behind an arm, while `door_path` steered it past (home w2_4). The other way round, nobody looked at what it would swing into on a curve.

## Decision

1. **Its own way counts only as long as it fits.** Once the robot has turned 3 degrees further on a measured way back than on the way here, the latch forgets the rest of its own way.
2. **Behind it counts what lies on the curve on which it goes back** (`back_free(points, bend)`), in the latch, on its own way and on the one along which `door_path` steers. Arms and base count as before, 3 cm wider on each side. The governor slows it down only for what is in its way straight back as well as on the curve.
3. **On a measured way back 60 s are no limit any more while the small LiDAR sees the rear.** It could not leave a door by itself after a minute of standing, although nobody can step behind it unseen. Without the scan the 60 s stay.
4. **The governor says when it lets nothing through, and why** (`speed_governor/state`), and the filter tells the others where the robot stands with its wheels put right (`l2/footing`).
5. **`steered_back`** in [`config/nav2_l2.yaml`](../../src/homemy_l2/config/nav2_l2.yaml): the 30 cm of a measured way. The driving session tries out in the simulation how much [further back](2026-12-30-further-back-to-turn.md) helps. Its argument `go_back_to_turn_m` sets both. The owner decides about more than 30 cm.

Not changed: the stop zones of Nav2 behind the robot. They are fixed shapes and do not bend. What is in them, up to 7 cm behind an arm, holds the robot on a curve, too.

## Evidence

- **The turn that fell out,** the same commands once more: up to 3 cm beside its track before, less than 1 cm now (test).
- **48 drives past something at arm height, turned there by a threshold, then steered back** ([results](../../tools/lidar_study/results/testfahrten.md#von-einer-schwelle-verdreht-dann-zurück)). How far it went back, by the room that was really there on its curve:

| room, with 3 cm left beside it | drives | by the wheels alone | today |
| --- | --- | --- | --- |
| 1 to 3 cm | 3 | 15 cm, touched | 0 cm |
| 11 to 20 cm | 15 | 19 cm, touched | 10 cm |
| 21 to 29 cm | 16 | 22 cm, as near as 7 mm | 15 cm |
| 30 cm and more | 14 | 30 cm | 28 cm |

  It came no nearer than 3.3 cm to anything that it had not been nearer to before.
- **The hard bedroom door of home w6_3,** whole software together with the state of the driving session: through it at the first attempt, both times (213 and 197 s, 3.7 cm at the closest). In 8 tries before that it got in twice. The driving session had changed its part as well.
- **94 drives close past an edge** and the 24 tight places in homes of others, with all three changes of the day: no touch, 2.9 cm at the closest ([there](2026-12-30-three-centimetres.md)). **320 random drives**, the same with all three: no touch, 6 mm at the closest, before 3. It did not begin 30 of the 320 commands, before 33. Doors of 68 and 81 cm with full hands, things on the leaf, and what steps behind it: as before.

## Limits, Risks, and Rollback

- The curve is the one of the present command, or of the next 5 cm of its own way. If it steers differently afterwards, that is checked then.
- After its own way is forgotten it still goes back where `door_path` has measured the way, but it cannot go back to look again by itself.
- Where no curve leads past it, the robot still stands before a handle right behind an arm, and `door_path` has to look for another way.
- Way back: `ASKEW = math.inf` in `latch.py` for 1; `points` not handed over in `latch_node.py`, and `back = self.back` in `governor.py` for 2.
