# systemd Deployment

Status: layout only. No unit or target is installed, enabled, or tested.

This directory will hold HomeMy-owned systemd unit and target templates once the first local end-to-end simulation path exists. It is the deployment boundary between packaged HomeMy software and the operating system.

## Intended Units

- homemy.target: customer appliance target.
- homemy-boot-manager.service: lifecycle state machine and self-test coordinator.
- homemy-power-link.service: heartbeat and lifecycle state to the ESP32, which shows the state on the LED strip. Done by `homemy-pmu.service` and `homemy-pmu-bridge.service` below.
- homemy-local-stack.target: local ROS 2 and hardware services.
- homemy-ai-health.service: bounded external AI health supervision.

## PMU Templates (2026-12-19, not installed or tested)

- `homemy-pmu.service`: PMU service (CAN, service page on 127.0.0.1:8080, local interface `/run/homemy/pmu.sock`); password hash in `/etc/homemy/pmu-service.pw` (mode 0640, group homemy).
- `homemy-pmu-bridge.service`: ROS 2 node `pmu_bridge`; forwards the lifecycle state and leaves the shutdown to the manager.
- `homemy-boot-manager.service`: lifecycle manager (`contracts/ros/lifecycle-manager.md`); fault records in `/var/lib/homemy/faults.jsonl`.
- `homemy-clock.service`: waits at most 30 s for the right time, then forbids clock jumps. Every ROS service starts after it (`Wants=` and `After=`), the PMU service does not wait. Goes with `../chrony/homemy.conf`. Decision: `docs/decisions/2026-12-24-clock-only-jumps-at-start.md`.
- `ros.env`: network settings of every ROS program, for `/etc/homemy/ros.env`. Both ROS units above refuse to start without it. It names `fastdds.xml`, for `/etc/homemy/fastdds.xml`: programs hear a restarted one within 1 s instead of 3 s.
- `homemy-pmu-poweroff.service`: last step of a poweroff (not reboot), wanted by `poweroff.target`.
- `80-homemy-can0.network`: CAN interface for systemd-networkd.
- `../polkit/50-homemy-pmu-poweroff.rules`: lets the service account power the computer off (lifecycle manager, or the PMU service with `--poweroff-on-request`).

Contract: `contracts/ros/pmu-linux.md`. Code is expected under `/opt/homemy` (repository) and `/opt/homemy/install` (colcon).

## Computer Setup (checklist, not carried out)

The PMU switches the computer off and on by its supply, so these settings belong to every installation:

1. BIOS: switch on when power returns ("restore on AC power loss: power on"); both processor power limits (long and short term) 45 W, checked after every start, as long as the 110 W converter (Orion-Tr 48/12-9, 85 W at 40 °C) is fitted: computer and L2 together then need about 75 W at 12 V. With a larger or second converter 65 W (about 95 W together); the branch delivers at least 130 W on board A5. Calculated, to be confirmed in step 6.9 of the PMU bench guide.
2. Service account: polkit rule above, for `power-off` and `power-off-multiple-sessions`, so that an open SSH session does not block the shutdown.
3. No suspend or hibernation, no unattended updates or reboots.
4. File system with journal: the supply can end without warning (hard button press, battery protection).
5. `can0` with 1 Mbit/s and `restart-ms` (`80-homemy-can0.network`).
6. Clock: install `chrony` (it replaces `systemd-timesyncd`), keep the built-in clock on UTC (`timedatectl set-local-rtc 0`), enable `homemy-clock.service`.
7. Acceptance: ten times off and on with the button, once with an open SSH session; the PMU log must show POWER_OFF without SHUTDOWN_TIMEOUT.

**Working on the computer without running Linux** (BIOS, USB stick, installation): once a heartbeat has been seen, the PMU switches off after `linux_lost_poweroff_min` (10 min). Switch the robot off and on first and go straight into the BIOS or the USB stick: without a first heartbeat that time does not run. Otherwise set the parameter to 120 min without saving it.

## Rules

Unit files must use explicit paths, a non-interactive service account, deterministic environment files, restart policy, ordered dependencies, and journald logging. They must not depend on a desktop login, shell startup files, a developer terminal, or embedded credentials.

Developer mode stays on graphical.target. Customer mode remains inactive until simulation, cold boot, the LED state, fault reporting, safe shutdown, and hardware safety checks have been proven.

## Installation Boundary

Versioned templates live here. An explicit deployment process will later install them into the operating-system unit directory. The repository must not treat this directory as proof that a customer-mode system is enabled.
