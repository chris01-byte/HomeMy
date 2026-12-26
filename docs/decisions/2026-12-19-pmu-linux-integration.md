# PMU Linux Integration

Date: 2026-12-19. Status: decided by the project owner (questions asked in the work session).

## Context

The PMU firmware, the Linux PMU service with its service page and a simulated PMU exist (`firmware/pmu-esp32`, `src/homemy_pmu_service`). The robot software (ROS 2) must report its lifecycle state to the PMU, receive battery data and PMU requests, and command motion. Open item in `contracts/hardware/pmu-can-interface.md`: "Linux-side contract". `CURRENT_STATE.md` lists command ownership as an open decision.

## Decisions

1. **Command sources:** the robot software and the service page may both enable motion at any time; stopping is always allowed from both. (Owner's choice; the recommendation was one source at a time with a service session.) Every command is logged with its source and the last enabling source is shown. Confirmed on 2026-12-23, also for the time after an emergency stop or a stop on the service page; a hold that only a person can release was offered and declined. Refined on 2026-12-24: after an emergency stop the robot software enables only for [a new order by a person](2026-12-24-after-an-emergency-stop.md).
2. **Linux crash or hang:** the PMU switches off when no heartbeat has arrived for `linux_lost_poweroff_min` (start 10 min, adjustable 3–120). A Linux restart of about a minute is not affected.
3. **ROS 2 Jazzy** (Ubuntu 24.04) for the ROS side; installed in the cloud container for building and testing only.
4. **Architecture** (proposed with this change): the PMU service stays a separate process without ROS and remains the only sender to the PMU; a small ROS 2 node talks to it over a local Unix socket. The heartbeat carries the state of the whole chain (lifecycle manager → bridge → service). Details: `contracts/ros/pmu-linux.md`.

## Consequences

- Firmware: parameter 0x040E `linux_lost_poweroff_min`, event 0x0508 LINUX_LOST_POWEROFF.
- Service: local interface, lifecycle source "api" by default on a real bus, command sources, `poweroff-ready` step, optional poweroff on a PMU request until the lifecycle manager exists.
- New package `src/homemy_pmu_bridge`; systemd templates in `deployment/systemd` (not installed).

## Rollback

Decision 1: restrict MOTION_ENABLE to one source in `local_api.API_COMMANDS` or in the web service. Decision 2: set `linux_lost_poweroff_min` to 120. Architecture: run the service with a fixed lifecycle state and without the local interface.
