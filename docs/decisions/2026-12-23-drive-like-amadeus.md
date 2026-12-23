# HomeMy drives like Amadeus

Status: accepted by the owner on 2026-12-23 for speed, arm pose and IMU place; the ramp and planner values are proposed until step H3 confirms them on the real motors.

## Context

The drive software was ported from Amadeus on 2026-08-28 and 2026-11-16, before Amadeus found out in practice why it crept and spun. HomeMy therefore still carried the old motor ramps and planner values. The 3D driving simulation shows what they would do to HomeMy.

## Decision

- **Speed:** as Amadeus. Autonomous driving at most 0.12 m/s and 0.25 rad/s, cruising at 0.10 m/s (owner).
- **Pose:** both arms hang while driving; carried objects come later (owner). The footprint and the motion gate now include the hanging arms: 0.62 m instead of 0.50 m wide.
- **IMU:** the HWT601 sits on the base plate in the middle of the robot (owner), 0.0906 m behind the axle.
- **Camera:** the OAK does not take part in driving (owner).
- **Motor ramps:** 100 ms up and down instead of 2000 and 400 ms.
- **Setpoints every 100 ms** instead of every 50 ms, so that a ramp ends before the next setpoint comes. Stops do not wait for this.
- **Planner:** plans for a circle of 0.29 m around the axle, about as wide as the arms; in doors the LiDAR corrects its path (`2026-12-23-doors-measured-by-lidar.md`). `max_angular_accel` 20.0 instead of 2.0, lookahead 0.30 m, no reverse commands, local costmap with 2.5 cm cells.
- **LiDAR noise near by:** beams shorter than 1.5 m are averaged with their two neighbours on each side, if those hit the same surface. The local footprint follows the rounded corners to within 2 mm and needs no padding; the motion gate keeps 3 cm around the exact outline.
- **Arriving:** the controller no longer remembers that it was inside the 15 cm around the goal (`stateful: false`, as the goal checker and as in the older Nav2 on Amadeus). With the new default a position that moved by 1 cm at that moment ended the attempt after 20 s of turning on the spot (seen once in more than 50 missions, reproduced with the controller alone).
- **After finding its position** the robot empties the global costmap once. Before that, scans land in the wrong place; such marks closed a door out of sight for good (found by the end-to-end test).
- **Motion gate:** 3 cm side margin like the L2 zones at this speed, and at least two scan points instead of one.

## Evidence

- Amadeus, real drives: 0.011 m/s with 2000 ms ramps (K-6c), normal speed with 100 ms (K-6d); whole rounds on the spot with `max_angular_accel` 2.0 (K-6i, K-6j); 34 instead of 18 of 70 arrivals with finer local cells (its simulation).
- HomeMy, 3D simulation with 35 kg: with the old ramps the robot turned 15 to 20 degrees too far after every turn and made 2 m in 75 s. With 100 ms it stops within 1 degree.
- Setpoint period: the motor counts each ramp from the previous setpoint. With 50 ms it never catches up with a planner that changes the speed in small steps. HomeMy then turned 26 of 65 degrees and rolled 14 cm ahead while turning on the spot; with 100 ms it turns 63 degrees and rolls 0 cm (motor model). The effect is real: Amadeus measured 1.3 to 3.1 s for a change of direction under Nav2 but 0.5 s for a single step (K-6h, lifted wheels). Its own model gives 2.2 s with 50 ms and 0.9 s with 100 ms.
- HomeMy, 3D simulation, bedroom to kitchen through doors of 0.86 and 0.80 m: stopped in front of the kitchen door before these changes, with the planner's circle stopped inside the door, with 100 ms setpoints arrived (5.8 m in 64 s, 8 cm from the goal).
- Doors need precision: in a 0.80 m door the controller sees the way as free only up to 3 cm beside the middle, with 1 cm of noise per beam and 2.5 cm cells. HomeMy passes doors 1.7 cm beside the middle on average, up to 5.5 cm. It got stuck in 1 of 17 passages, and once in a 0.85 m door of the flat test apartment. With averaged near beams the limit moves to about 5 cm.
- Tried and dropped: Nav2's constrained smoother after the planner. It did not hit the middle any better (1.7 cm on average) and lost the direction the robot should face at the goal.
- HomeMy, 3D simulation, hard stop within 0.1 s: under 0.3 degrees of tilt from 0.12 m/s, about 3 degrees from 0.50 m/s. HomeMy has no caster ahead of its axle.

## Impact

`homemy_drivebase` (ramps, top speed 0.20 m/s), `homemy_navigation`, `homemy_motion_gate`, `homemy_description`. The delivered configuration still moves nothing: dry run, RS485 writes off, encoder path locked.

The controller keeps its faster level with R1 (0.20 m/s). In the simulation a start from standstill to 0.20 m/s takes the weight off the drive wheels for a moment, so R1 needs a look during H3.

## Validation

Unit tests of the four packages and the mapping drive in `tools/fahrsimulation`.

## Risks and Rollback

Averaging helps only if the noise of neighbouring beams is independent, as in the simulation. Check that on the real STL-27L with a recording beside a door frame. Mass distribution and tyre stiffness in the simulation are assumptions. Hardware must confirm ramps and stopping distance with lifted wheels first (H3). Rollback: revert the commit; the old values are in its diff.
