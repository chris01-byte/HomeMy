# Customer Power-On Contract

Status: accepted design direction; hardware implementation pending.  
Owner: HomeMy platform and hardware integration.

## Scope

This contract covers the customer-visible physical start and controlled shutdown path. It applies before the onboard Linux computer has booted and complements, but does not replace, the emergency-stop and actuator-safety chain. Detailed electrical assumptions are recorded in `docs/decisions/2026-09-10-battery-monitor-and-power-architecture.md`.

## Product Requirement

One customer-facing Power button starts HomeMy as an appliance. There is no customer-facing mechanical master switch. The customer must not start a Linux computer, enter an Ubuntu password, open a terminal, attach a display, or start a separate external computer.

## Selected Architecture

- An ESP32-S3 is the independent power and status controller.
- An LM74930-Q1 with external back-to-back MOSFET banks is the planned electronic main power path.
- A separate independent motion gate remains closed until the safety and mission contracts permit motion.
- An addressable 5 V LED strip is the customer-visible status indicator; HomeMy has no permanently installed graphical display.
- Detailed diagnostics are stored by Linux and are available through development/service interfaces.
- The battery fuse and BMS remain the final protection layers.
- In the OFF state, the ESP32, LED strip, Linux computer, and normal 5 V converter are unpowered. Only the BMS, main-controller shutdown domain, and low-current hardwired wake/self-hold circuit remain connected.

## Required Button Behavior

- A deliberate press while OFF asserts the hardware start path.
- After power-path startup, the ESP32 takes over electrical self-hold.
- A short press while running requests controlled HomeMy shutdown; it does not immediately remove battery power.
- A long press provides a forced-shutdown fallback if Linux or the normal shutdown path fails (owner decision 2026-12-23): the arms go down from the first moment on, after 3 s the strip warns, after 5 s the robot switches off as soon as the arms are down, without waiting for Linux. If the button stays pressed, the push-button controller also cuts the supply in hardware after 8.8 to 23.3 s.
- A press while the computer is still booting is remembered: the PMU then waits up to 90 s for the computer to shut down properly before it switches off. Whoever wants to switch off at once without a computer holds the button.
- Exact debounce, long-press duration, grace timeout, and button-driver circuit remain implementation parameters and require test evidence.
- A latched hardware fault or unrecovered low battery prevents restart. Below 33.5 V without load (start value) the robot shows BATTERY_EMPTY and switches off again after 5 s; with even less, 30.8 to 33.6 V depending on the specimen, the button seems dead. In both cases charge first. After a failed start wait 6 s before the next press.
- No power recovery causes an automatic restart.

## Startup Path

1. The customer presses the Power button.
2. The electronic path supplies the ESP32, LED strip, onboard Linux computer, and non-motion branches required for boot.
3. The ESP32 assumes self-hold and shows BOOTING.
4. Linux starts HomeMy through systemd customer mode using `homemy.target`, without a desktop login.
5. The boot manager performs mandatory local self-tests and the bounded external-AI health check.
6. The lifecycle result becomes READY, READY_LIMITED, or FAULT.
7. Power-on and ready state do not grant motion authority; the motion gate remains governed separately.

## Shutdown Path

1. A short button press or software request starts controlled shutdown.
2. HomeMy rejects new work and enters SHUTTING_DOWN.
3. The motion gate closes and the required stop condition is verified.
4. Final state and diagnostics are recorded.
5. Linux services stop and the operating system shuts down.
6. The ESP32 waits for shutdown acknowledgement or the defined timeout.
7. The ESP32 releases self-hold and the electronic main path enters low-current shutdown.

## Failure Behavior

- The ESP32 drives the status LED before Linux is available, so a failed Linux boot cannot leave a stale green state.
- Missing Linux heartbeat closes the independent motion gate before restart or shutdown handling.
- Hardware undervoltage, overcurrent, short circuit, or critical thermal faults may remove power without waiting for Linux.
- A forced long press may bypass a failed Linux shutdown, but must first command the motion gate closed wherever hardware remains responsive.
- A hardware protection trip latches until its documented reset conditions and deliberate button action are satisfied.
- Main-path removal is not used as the normal motor stop mechanism.

## Customer-Visible LED States

| State | Indication |
| --- | --- |
| OFF | Dark |
| BATTERY_EMPTY | First tenth blinks red slowly, rest dark |
| MOTION_WARNING: something is about to move | Fast blinking amber |
| BUTTON_HELD | Fast flashing violet |
| Drives live, on top of any other state | Both ends blink amber |
| BOOTING | Pulsing blue |
| SELF_TEST | Moving yellow |
| READY | Steady green |
| READY_LIMITED | Amber |
| OPERATING | Cyan activity pattern |
| FAULT | Flashing red |
| SHUTTING_DOWN | Pulsing violet |

The external 5 V converter is sized for the physical LED/logic load. No software brightness or current setting is credited as electrical protection; that is the latching current limiter in the LED cable (1.20 to 1.38 A, owner decision 2026-12-24). After it has tripped the strip stays dark until the next power-on while the robot keeps running: operators treat a dark strip on a running robot as a reason to stop. The status indication remains controlled by the ESP32 and does not depend on the Ubuntu GUI.

## Validation

Implementation must prove cold power-on, button debounce, self-hold takeover, Linux boot without customer login or GUI, failed-boot indication, short-press shutdown, long-press fallback, heartbeat loss, brownout, hardware latch-off, restart inhibition, and that no startup path enables motion automatically.

No hardware validation has been performed for this document.

## Rollback

Until this contract is implemented, retain the developer-controlled power and shutdown procedure. Removing or disabling customer power automation must leave the independent motion gate in its safe state. Real actuators remain disconnected or independently inhibited during power-controller commissioning.
