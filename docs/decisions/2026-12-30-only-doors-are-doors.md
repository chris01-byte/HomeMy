# Only Doors Are Doors

Status: accepted. It puts the software back within what the owner has allowed; nothing new is allowed.

## Context

On 2026-12-23 the owner was asked whether the robot may come within 1 cm at its sides in narrow doors that it has just measured. The answer was yes, and 0.5 cm in the narrowest ([decision](2026-12-23-doors-measured-by-lidar.md)). Everywhere else 3 cm stay.

`door_path` takes for a door what is narrower than 1 m on the saved map and has room in front of it and behind it. A gap between two pieces of furniture looks just like that. In round 11 of the counter-check (home w6_6, a flat full of books) the robot drove between a pile of atlases and boxes, 68 cm apart. An arm passed the atlases at 1.0 cm, at 5 cm/s. The small LiDAR saw them all the time, 0.4 to 1.5 cm beside the arm, and the motion gate let it pass, because `door_path` had told it that this was a door.

Of the 17 places in that round where the robot had less than 2.5 cm beside it, 14 were at real doors, and 3 at this gap.

## Decision

1. **A door joins two rooms** (`joins_two_rooms`). The rooms are drawn on the map in the app, and `homemy_room_manager` publishes them. If both sides of a narrow place, 0.45 m in front of it and 0.55 m behind, lie in one room, it is a gap between furniture.
2. **Where a room is not drawn, the map decides** (`in_a_wall`): a wall is thin, and it goes on beside the door. A post at most 25 cm deep with 30 cm of wall beside it, or 15 cm of wall with free floor in front of it and behind it.
3. **In a gap between furniture the usual 3 cm hold.** The line through it is still measured and driven straight, but only if there are 3.3 cm on both sides (3 cm, and the noise of the LiDAR). Else it is no way, and the robot looks for another one, as beside any other furniture.

Not selected:

- **The map alone.** It misses 8 of the 81 doors, those with a cupboard right beside them, and among them two of 0.65 m, which need the smaller margin.
- **To leave it as it was and ask the owner for 1 cm between furniture.** That question waits for the real robot ([decision](2026-12-30-general-rules-then-the-real-robot.md)). Until then the software does what has been allowed.

## Evidence

129 narrow places in 18 homes that others had designed, found by `doors_on` on the paths of 1300 recorded drives:

| | 81 doors | 48 gaps between furniture |
| --- | --- | --- |
| taken for a door until now | 81 | 48 |
| joins two rooms | 81 | 1 (0.99 m wide) |
| the same, every corner of every room drawn up to 30 cm off | 99 of 100 | 3 of 100 |
| the map alone | 73 | 5 |

The gap in home w6_6 once more, with the whole software: measured 69 cm wide, no way. The robot looked for another one, and nothing came closer to it than 2.3 cm, before 1.0. Into the bedroom, which needs no gap, it drove in 74 s.

## Impact

`door_path` listens to `/homemy/room_manager/status_json`. Without rooms, or with those of another map, the map decides. The contract is [motion-gate.md](../../contracts/ros/motion-gate.md). No hardware.

- The one gap between furniture that is still taken for a door is 0.99 m wide, and there the smaller margin never applies.
- A door that is not between two drawn rooms and has furniture on both sides of it needs 3.3 cm on both sides from now on: 0.69 m.

Way back: `DoorPath.is_a_door` returning True.
