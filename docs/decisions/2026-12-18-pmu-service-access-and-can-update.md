# PMU service access through the Linux computer and firmware update over CAN

Status: accepted.

## Context

No ESP32 firmware exists yet. The project owner wants to maintain the robot from an external Mac: read measured values and change thresholds, speeds and similar settings without editing code, and update the PMU firmware in the installed robot. The only permanent data link between the Linux computer and the PMU is the 1 Mbit/s CAN backbone (`hardware/power-management-unit/requirements.yaml`, COM-001 and COM-002) through an external isolated USB-CAN adapter. The service UART J21 is a workshop connection without a permanent cable. `FIRMWARE_ANFORDERUNGEN.md` left the update path open (FW-82).

## Decision

The project owner decided on 2026-12-18:

- The PMU firmware is updated over CAN from the Linux computer. The service UART J21 stays for the first programming of a blank module and as the recovery path.
- The Mac connects to the Linux computer, never directly to the PMU. The chain is Mac, Linux computer, CAN, PMU.
- The service software is a page served by the Linux computer and opened in a browser on the Mac. A native Mac program is not built.
- Four parts follow from this: the ESP32 firmware; a service process on the Linux computer that bridges the browser and the CAN bus and holds the firmware image; the service page; and a simulated PMU that speaks the same protocol, so the page and the Linux process can be used without the robot.
- PMU values come first. Settings of the robot software on Linux (for example speeds) are connected to the same page afterwards as a separate part.
- The ESP32 radio (Wi-Fi, Bluetooth) stays off.

Not selected: update over the service UART as the normal path, a native Mac program, a direct radio or cable link from the Mac to the PMU.

The interface comes first: the CAN messages between Linux and the PMU (heartbeat, status, measured values, parameter access, event log, update) are written as a contract and reviewed by the owner before firmware code is written.

## Evidence

- Owner statements of 2026-12-18 in the working session.
- Bus definition: `hardware/power-management-unit/requirements.yaml`, COM-001, COM-002; architecture decision `2026-09-10-battery-monitor-and-power-architecture.md` (isolated USB-CAN adapter, SocketCAN).
- Firmware requirements: `hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md`.

## Impact

- A new contract for the PMU CAN messages is needed; none exists. CAN identifiers must be coordinated with the twelve joint drives on the same bus and with the 50 % bus-load target.
- `FIRMWARE_ANFORDERUNGEN.md` must gain parameter access over CAN, update over CAN and the items decided in `hardware/power-management-unit/reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md` (addendum of 2026-12-18). The file is at the size limit of its context bundle and has to be split when the contract is written.
- New software parts on the Linux side (service process, page) and a simulated PMU; no systemd unit or deployment configuration is introduced by this decision.
- Safety: the service page can change PMU parameters. The firmware keeps rejecting values beyond the fixed hardware limits (FW-03). Access to the page must be limited to the robot's local network; the protection is still to be defined.
- J21 must stay reachable in the installed robot.

## Validation

No test was run. No code exists.

## Risks and Rollback

- An update over CAN shares the bus with the drives. A failed update falls back to the previous image (FW-83); if that fails, the module is reprogrammed over J21.
- A blank ESP32 cannot be programmed over CAN; the first programming always needs J21.
- Rollback: the service UART can carry the same update protocol if CAN proves unsuitable; the service page can be replaced without changing the firmware as long as the contract holds.
