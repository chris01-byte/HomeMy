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
- **Planner:** plans for a circle as wide as the arms (0.32 m around the axle), so that the path lies in the middle of every door. `max_angular_accel` 20.0 instead of 2.0, lookahead 0.30 m, no reverse commands, local costmap with 2.5 cm cells.
- **After finding its position** the robot empties the global costmap once. Before that, scans land in the wrong place; with the wider circle such marks closed a door out of sight for good (found by the end-to-end test).
- **Motion gate:** 3 cm side margin like the L2 zones at this speed, and at least two scan points instead of one.

Not selected: parking in front of tight doors as Amadeus does it. HomeMy has 9 cm on each side in a 0.80 m door, about as much as Amadeus in 0.64 m, so it will probably need this for narrower doors. It follows with its own tests.

## Evidence

- Amadeus, real drives: 0.011 m/s with 2000 ms ramps (K-6c), normal speed with 100 ms (K-6d); whole rounds on the spot with `max_angular_accel` 2.0 (K-6i, K-6j); 34 instead of 18 of 70 arrivals with finer local cells (its simulation).
- HomeMy, 3D simulation with 35 kg: with the old ramps the robot turned 15 to 20 degrees too far after every turn and made 2 m in 75 s. With 100 ms it stops within 1 degree.
- Setpoint period: the motor counts each ramp from the previous setpoint. With 50 ms it never catches up with a planner that changes the speed in small steps. HomeMy then turned 26 of 65 degrees and rolled 14 cm ahead while turning on the spot; with 100 ms it turns 63 degrees and rolls 0 cm (motor model). The effect is real: Amadeus measured 1.3 to 3.1 s for a change of direction under Nav2 but 0.5 s for a single step (K-6h, lifted wheels). Its own model gives 2.2 s with 50 ms and 0.9 s with 100 ms.
- HomeMy, 3D simulation, bedroom to kitchen through doors of 0.86 and 0.80 m: stopped in front of the kitchen door before these changes, with the planner's circle stopped inside the door, with 100 ms setpoints arrived (5.8 m in 64 s, 8 cm from the goal).
- HomeMy, 3D simulation, hard stop within 0.1 s: under 0.3 degrees of tilt from 0.12 m/s, about 3 degrees from 0.50 m/s. HomeMy has no caster ahead of its axle.

## Impact

`homemy_drivebase` (ramps, top speed 0.20 m/s), `homemy_navigation`, `homemy_motion_gate`, `homemy_description`. The delivered configuration still moves nothing: dry run, RS485 writes off, encoder path locked.

The controller keeps its faster level with R1 (0.20 m/s). In the simulation a start from standstill to 0.20 m/s takes the weight off the drive wheels for a moment, so R1 needs a look during H3.

## Validation

Unit tests of the four packages and the mapping drive in `tools/fahrsimulation`.

## Risks and Rollback

Mass distribution and tyre stiffness in the simulation are assumptions. Hardware must confirm ramps and stopping distance with lifted wheels first (H3). Rollback: revert the commit; the old values are in its diff.
