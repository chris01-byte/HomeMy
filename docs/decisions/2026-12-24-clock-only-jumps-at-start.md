# The Clock of the Robot Computer Jumps Only Before the Robot Software Starts

Status: accepted, owner decision of 2026-12-24. Prepared as templates; nothing is installed.

## Context

A computer corrects its clock when it finds a network, and it may set it back. Measured in simulation on 2026-12-24:

| Clock set back by | Effect |
| --- | --- |
| 0.8 s | `boot_manager` and `pmu_bridge` fell silent for 0.9 s; the PMU locked at once, and raised arms would have dropped (repaired) |
| 5 s | the drive program did not stop the wheels: the robot rolled on for 1 m without any command, instead of 7 cm (repaired the same day in 40971c0, measured again: 7 cm; `src/homemy_bringup/test/test_timers_do_not_follow_the_clock.py` keeps it so) |
| 12 s and more | the pose buffer (TF) rejects new poses until the clock has caught up, except for the last 10 s (L2 session) |

Timers of ROS in Python follow the wall clock unless they are told otherwise. Programs of others, such as TF, cannot be told.

## Decision

- **The clock may jump only before the robot software starts.** The computer waits at most 30 s for the right time and then forbids jumps, in any case. From then on the clock is only corrected slowly.
- Without a network the robot starts 30 s later, with the time of its built-in clock. A wrong clock is then put right at the next start with a network.
- chrony replaces systemd-timesyncd, whose manual says that it "will step the system clock for large offsets", at any time.
- The slow correction is limited to 0.1 %. The default of chrony is one twelfth: a turn of 90° would be measured up to 7° wrong while it lasts.
- Timers that a stop or a sign of life depends on use a steady clock all the same: `create_timer(..., clock=Clock(clock_type=ClockType.STEADY_TIME))`.

## How It Works

`deployment/systemd/homemy-clock.service` runs before every ROS service: `chronyc waitsync 30 0.1 0.0 1`, then `chronyc makestep 1 0`. `deployment/chrony/homemy.conf` sets `maxslewrate 1000`. The PMU service does not wait for it: its heartbeat has to come early, and it needs no wall clock.

## Validation

With the real chrony 4.5 of Ubuntu 24.04 in a mode that does not touch the clock, and a client whose clock was 5 s ahead:

| Network | Lock | Jumps after the start of the robot software |
| --- | --- | --- |
| from the beginning | yes | 0 |
| only after the start | yes | 0 |
| only after the start | no (`makestep 1 3`, the default of Ubuntu) | 3 |

Still open, on the robot computer: start it without a network and with a clock 5 s ahead, connect the network two minutes later, and check that the journal shows no "System clock was stepped".

## Risks and Rollback

- The start can take 30 s longer.
- With a clock that is hours wrong and a network that comes late, the times in the logs stay wrong until the next start.
- Rollback: disable `homemy-clock.service` and restart chrony.
