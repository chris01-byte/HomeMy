# systemd Deployment

Status: layout only. No unit or target is installed, enabled, or tested.

This directory will hold HomeMy-owned systemd unit and target templates once the first local end-to-end simulation path exists. It is the deployment boundary between packaged HomeMy software and the operating system.

## Intended Units

- homemy.target: customer appliance target.
- homemy-boot-manager.service: lifecycle state machine and self-test coordinator.
- homemy-status-display.service: customer-visible state and fault display.
- homemy-local-stack.target: local ROS 2 and hardware services.
- homemy-ai-health.service: bounded external AI health supervision.

## PMU Templates (2026-12-19, not installed or tested)

- `homemy-pmu.service`: PMU service (CAN, service page on 127.0.0.1:8080, local interface `/run/homemy/pmu.sock`); password hash in `/etc/homemy/pmu-service.pw` (mode 0640, group homemy).
- `homemy-pmu-bridge.service`: ROS 2 node `pmu_bridge`; forwards the lifecycle state and leaves the shutdown to the manager.
- `homemy-boot-manager.service`: lifecycle manager (`contracts/ros/lifecycle-manager.md`); fault records in `/var/lib/homemy/faults.jsonl`.
- `homemy-pmu-poweroff.service`: last step of a poweroff (not reboot), wanted by `poweroff.target`.
- `80-homemy-can0.network`: CAN interface for systemd-networkd.
- `../polkit/50-homemy-pmu-poweroff.rules`: lets the service account power the computer off (lifecycle manager, or the PMU service with `--poweroff-on-request`).

Contract: `contracts/ros/pmu-linux.md`. Code is expected under `/opt/homemy` (repository) and `/opt/homemy/install` (colcon).

## Rules

Unit files must use explicit paths, a non-interactive service account, deterministic environment files, restart policy, ordered dependencies, and journald logging. They must not depend on a desktop login, shell startup files, a developer terminal, or embedded credentials.

Developer mode stays on graphical.target. Customer mode remains inactive until simulation, cold boot, fault display, safe shutdown, and hardware safety checks have been proven.

## Installation Boundary

Versioned templates live here. An explicit deployment process will later install them into the operating-system unit directory. The repository must not treat this directory as proof that a customer-mode system is enabled.
