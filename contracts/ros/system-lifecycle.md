# System Lifecycle Contract

Status: accepted architecture; first implementation `src/homemy_boot_manager` (`lifecycle-manager.md`, tested with the simulated PMU only). Where there is no PMU a bridge with fixed values stands in (section "Bridge Until the PMU Exists").  
Owner: HomeMy platform.

## Scope

This contract defines how the onboard Linux computer starts, reports state, and stops. It does not replace independent emergency-stop, power, or actuator-safety hardware. The physical start and shutdown path is defined in `contracts/hardware/customer-power-on.md`.

## Product Requirement

A customer presses HomeMy's physical Power button once. No Ubuntu login, password, terminal, display, or manual ROS command is required for normal operation. The robot visibly reports coarse lifecycle state through its ESP32-controlled LED strip. Detailed faults are stored locally and exposed through development/service interfaces.

## Operating Modes

| Mode | systemd target | User experience |
| --- | --- | --- |
| Developer | `graphical.target` | Normal Ubuntu login and desktop for VS Code, terminals, simulation, HDMI diagnostics, and deliberate product-service startup. |
| Customer | `homemy.target` | No GDM login screen. HomeMy services start automatically. Customer state is shown by the robot LED strip, not an Ubuntu desktop. |

systemd always starts before either mode. It chooses the configured target; it is not a customer interface.

## Service Boundary

HomeMy product processes run under a non-interactive service account such as `homemy`. They must not depend on a desktop session, shell startup files, an open terminal, or interactive input.

The future `homemy.target` composes at least:

- a boot/lifecycle manager;
- local ROS 2 and hardware services;
- power-controller communication and heartbeat;
- local diagnostic and event logging;
- a bounded external-AI health checker.

The ESP32 owns the physical LED output. Linux reports lifecycle and diagnostic state to it, but an absent or failed Linux process cannot directly create a green ready indication.

## States

| State | Meaning | LED | Motion gate |
| --- | --- | --- | --- |
| OFF | Main path is off. | Dark | Closed |
| BATTERY_EMPTY | Shown by the PMU alone: battery too weak to start, it switches off again after 5 s. Charge first. | First tenth blinks red slowly, rest dark | Closed |
| MOTION_WARNING | Shown by the PMU alone for 2 s: the drives are about to be enabled, or the arms to be laid down after standstill. | Fast blinking amber | Closed, or open before the arms move |
| BUTTON_HELD | Shown by the PMU alone: button held for 3 s; after 5 s the robot switches off as soon as the arms are down. | Fast flashing violet | Closing |
| BOOTING | Power controller, Linux, and services are starting. | Pulsing blue | Closed |
| SELF_TEST | Mandatory local dependencies are checked. | Moving yellow | Closed |
| READY | Required local functions and configured optional functions are available. | Steady green | Closed until a separate safety and mission contract permits motion |
| READY_LIMITED | Mandatory local checks pass, but a non-critical capability is unavailable. | Amber | Closed until separately permitted |
| OPERATING | An accepted customer operation is running. | Cyan activity pattern | Controlled only by separate safety and mission contracts |
| FAULT | A mandatory dependency or safety check failed. | Flashing red | Closed |
| SHUTTING_DOWN | Work is rejected, motion is stopped, and Linux is being closed. | Pulsing violet | Closed |

While the motion gate is open, both ends of the strip (a tenth each) blink amber on top of any of these pictures: the drives are live.

Allowed startup transitions are BOOTING -> SELF_TEST -> READY, BOOTING -> SELF_TEST -> READY_LIMITED, or BOOTING -> SELF_TEST -> FAULT. Any safety-critical loss while running closes the motion gate before recovery, restart, or shutdown is attempted. If the motion controller and the PMU still work, the arms are laid down first (`lifecycle-manager.md`), because a closed gate lets raised arms drop.

READY and READY_LIMITED never imply automatic actuator activation.

## Bridge Until the PMU Exists

Owner decision of 2026-11-19: while the power management unit is not built, the lifecycle manager is bridged, so that the laboratory prototype and the simulation can run.

The node `lifecycle_bridge` (`src/homemy_boot_manager`) publishes two fixed values:

| Topic | Type | Value |
| --- | --- | --- |
| `/homemy/lifecycle/state` | `std_msgs/String`, latched, once per second | `READY` |
| `/homemy/safety/estop` | `std_msgs/Bool`, five times per second | `false`: emergency stop not pressed |

The bridge listens for 0.5 s before it starts and falls silent until its next start as soon as another node sends one of the two values.

What the bridge does not do:

- It runs no self-test and checks no battery, drive, sensor, or temperature.
- It exchanges no heartbeat, and the LED strip shows nothing, because both need the ESP32.
- It reports no real emergency stop: without the PMU the software receives no such signal. On the laboratory prototype an external emergency-stop switch built into the hardware secures the robot (owner decision 2026-11-20). It acts without software, and the software does not rely on reading it. The drive notices it afterwards: motors that had no power have lost what it wrote into them. Then the running order has ended (`motion-gate.md`, rule 6; `../hardware/drivebase-commissioning.md`).
- It never reports OPERATING by itself; mapping mode, the motion gate, and missions accept READY.

What still holds with the bridge:

- If the bridge stops, both values go stale and the motion gate closes.
- A person can block all motion by hand: `ros2 param set /lifecycle_bridge state FAULT`, or `estop_pressed true`.
- Unknown state names are refused.

**The other stand-in is the PMU dummy** (owner request of 2026-12-29, [decision](../../docs/decisions/2026-12-29-pmu-dummy.md), [runbook](../../docs/runbooks/pmu-dummy.md)): the firmware of the PMU as a program on the robot computer. It gives both values as the board will, with enable, stop, battery and shutdown, so this bridge has to stay off (`use_lifecycle_bridge:=false`). `/pmu/status` then says `dummy` = `true`. It switches nothing: where it says "locked", the motors still have power, and whoever has to reach into the robot presses the emergency-stop switch first.

The bridge is for the laboratory only. It ends when the PMU delivers the lifecycle state and the emergency-stop signal; removing it without a replacement leaves the motion gate closed.

## Fault Contract

Every fault record contains a stable code, severity, affected component, short message, recommended action, time, and software version. The LED strip shows only the coarse state; it does not encode detailed service instructions.

Examples:

- E-AI-001: external AI server unavailable; local operation may remain limited.
- E-SYS-001: mandatory local service failed to start; operation is unavailable.
- E-SAFE-001: required safety check failed; movement is blocked.
- E-PWR-001: power-controller or battery protection fault; movement and restart behavior follow the hardware contract.

A failed service must not leave a stale green ready indication. If systemd restarts a mandatory service, HomeMy returns to SELF_TEST with the motion gate closed.

## Heartbeat

Linux and the independent ESP32 power controller exchange a bounded heartbeat and lifecycle state. Loss of heartbeat:

1. invalidates READY or OPERATING;
2. closes the independent motion gate;
3. produces a locally available fault record where possible;
4. enters the defined restart or shutdown timeout path;
5. never automatically restores motion.

Exact transport, periods, timeout, and retry policy remain implementation parameters.

## Shutdown

A controlled shutdown first rejects new work, enters SHUTTING_DOWN, closes the motion gate, sends and verifies the required stop condition, records final state, stops HomeMy services, and requests operating-system shutdown. Only after acknowledgement does the ESP32 release the electronic main power path.

A long Power-button press is the independent forced-shutdown fallback described by the hardware contract. It is not the normal shutdown path.

## Diagnostics

The Linux diagnostic application displays voltage, signed current, power, accumulated energy and charge, estimated state of charge, remaining time, temperatures, protection state, faults, and time histories. An HDMI monitor is connected only during development. The same data is stored locally and may later be published through ROS 2, including `sensor_msgs/BatteryState` where appropriate.

## Validation

Implementation must prove simulated lifecycle transitions, customer-mode cold boot without a desktop session, correct LED output, detailed local fault recording, recovery after a non-critical AI outage, heartbeat loss, controlled shutdown, forced-shutdown fallback, and motion-gate closure before any restart attempt.

No runtime or hardware validation has been performed for this architecture document.

## Rollback

Until customer mode is validated, keep `graphical.target` as the development default and do not enable `homemy.target` as the default boot target. Disabling the HomeMy target must leave the normal developer desktop available and must not enable actuators or bypass independent safety hardware.

