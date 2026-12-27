# Short Steps: Tried and Rejected, HomeMY Keeps Its Speed Commands

Status: rejected on 2026-12-27 by the two sessions that are responsible for driving, HomeMY and Amadeus. The owner had asked them that day to decide whether it is needed at all.

## Context

An ESS23-RS keeps the speed that it was told until it is told to stop; its manual knows no stop on a lost connection. When the drive program crashes, its guard stops the wheels ([every program comes back](2026-12-26-every-program-comes-back.md)). But when the computer dies, the USB plug comes off or the bus breaks, nobody can tell them anything any more.

A motor that is told to go to a position stops there. So the driver was to give each motor its speed and a position 0.35 s ahead every 0.1 s. The owner agreed on 2026-12-26 to build it in the simulation. The present driver was to stay if HomeMY drove worse with it.

## Decision

HomeMY drives with speed commands, on the robot and in the simulation, as Amadeus does. The steps are out of the driver again; their code is in the history (commit 8f96cba of claude/fahrsimulation).

- **On the real motor they drive worse.** Measured by the owner on 2026-12-27 with one ESS23-RS on a table, without load (`tools/radmotortest`): the motor changes its speed at the pace "change of the commanded speed / ramp time". After a small change, 60 to 61 rpm, it has only 10 rpm per second left, and it brakes with that toward its position: told 62 rpm it turned at about 20. 60 s of a drive from the simulation ended up to 1052 mm beside its way. A stop then took effect only at the old position, up to 0.73 s later.
- **The simulation could not show it.** Its motor knew that rule only for speed commands. There the robot drove as smoothly as before, and all tests passed.
- **Speed commands do not have the problem.** From an even speed the motor stood after 0.09 to 0.10 s, and after 0.1 s at most when the stop came right after a change from 60 to 2 rpm. Amadeus reports 54 drives with them from 2026-12-21 to 24, none of which failed because of how the motors are commanded.
- **They help in one rare case only,** a dead computer, and cost something in every normal drive: more telegrams, behaviour that the manual does not describe, and a second way to drive that every later change would have to be checked with.

## What Covers the Gap

| What fails | What stops the wheels |
|---|---|
| The drive program crashes or hangs | its guard, 10 to 15 ms or 0.7 s later; the power stays on |
| USB plug, bus or the whole computer, on a robot with a PMU | the PMU cuts the power; raised arms drop |
| The same on the prototype without a PMU | a person at the emergency stop. Somebody always stands beside it, as with Amadeus |

So raised arms still drop when the computer dies. The ways that are left for that, first of all leaving the power on while the robot stands, are in [arms go down first](2026-12-25-arms-go-down-first.md), step 2.

## If Somebody Takes It up Again

- In the simulation the steps did what they were for: with the computer standing still for 3 s at 0.12 m/s the robot rolled 2.8 cm instead of 35.5 cm; with the bus cut for 1 s at 0.10 m/s 2.7 cm instead of 12.8 cm.
- The real motor needs a detour before small changes: half the speed to the same position for 14 ms, then the right one. With that and a stop before every change of direction the same drive was 15 mm off at most (one motor, no load).
- A wheel that shall turn round has to stop first. From turning on the spot to driving ahead the other one has to wait for it, or the robot swings on by 9 instead of 4 degrees. If both wait every time, it stands still for a moment 35 times in 200 s.
- Put the rule for the ramps into the simulated motor first, then compare how it drives, not only whether it arrives.
