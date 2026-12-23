# PMU Firmware Update over CAN Contract

Status: proposed (2026-12-19). Part of `pmu-can-interface.md` (bulk services 0x10–0x13, command UPDATE_CONFIRM, sequence "Firmware update over CAN"); implemented in `firmware/pmu-esp32/components/pmu_core/src/update.c`, `isotp.c`, `sha256.c` (host tests and simulated PMU only).

Owner: project owner. Sources: FW-82, FW-83, decision E13 (checksum, no signature), decision `docs/decisions/2026-12-18-pmu-service-access-and-can-update.md`.

## Sequence

1. Linux stops motion (MOTION_STOP_PLANNED), the arms are parked, the heartbeat carries ARMS_PARKED. If the PMU has not enabled motion since its start, the joints have had no power and cannot report their positions: then UPDATE_BEGIN is accepted without the flag, and the person at the service page confirms that the arms are down.
2. UPDATE_BEGIN with size, SHA-256 and version. From now on motion inhibit bit 12 is set, also while the PMU erases the second program area (the reply follows after the erase, Linux waits up to 30 s).
3. UPDATE_DATA in order, up to 4088 bytes each. The reply always carries the next expected offset. A block with another offset is refused with status 7 and the expected offset, so Linux can continue after a lost reply.
4. UPDATE_END: the PMU compares the SHA-256 of all received bytes, lets the platform check the image format and selects the image for the next start (UPDATE_INSTALLED).
5. Linux sends PMU_RESTART. The new image starts "pending verification": motion stays inhibited (bit 12), PMU state UPDATING.
6. Linux reads `firmware_version` (0x0001), compares it with the version it sent and sends UPDATE_CONFIRM. The PMU accepts it only after its self-test: valid heartbeat, battery measurement working, parameter set valid, event log writable. Then UPDATE_CONFIRMED and the inhibit ends.
7. Without confirmation within `update_confirm_s`, or if the new image restarts before it is confirmed, the previous image starts again. It logs UPDATE_ROLLED_BACK with the rejected version.

## Status Codes (byte 1 of the responses 0x90–0x93)

| Code | Meaning |
|---|---|
| 0 | OK |
| 1 | motion not locked, or motion was enabled since the start and ARMS_PARKED is missing |
| 2 | image empty or larger than the program area |
| 3 | busy: an update is already running or not yet confirmed, or a job is still running |
| 4 | flash error, or no program area access on this platform |
| 5 | SHA-256 mismatch |
| 6 | image invalid (format check of the platform) |
| 7 | wrong order: offset, length, END before all bytes, or no update running |

UPDATE_FAILED carries the reason: 1 aborted by Linux, 2 no request for 60 s during the transfer (the transfer is abandoned, the inhibit ends), 3 flash error, 5 SHA-256 mismatch, 6 image invalid. UPDATE_ABORT is also accepted after UPDATE_END and keeps the running image selected.

## Platform Duties (ESP-IDF)

- Program area access (`pmu_update_port_t`): erase, write, check format, select, cancel, confirm; ESP-IDF OTA functions with boot loader rollback enabled (`firmware/pmu-esp32/main/storage.c`). All calls run in a worker task (`pmu_app_update_work`), never in the 10 ms cycle. The ESP32 build erases the area block by block as the data arrives (`OTA_WITH_SEQUENTIAL_WRITES`), so UPDATE_BEGIN answers at once and no single erase holds the control task long. ESP-IDF recognises a file that is not an ESP32 application at its first block; the PMU still takes the rest and answers UPDATE_END with status 6.
- Boot state at start (`pmu_app_set_update`): normal, pending verification (first start of a new image), or after a rollback with the rejected version (reported once).
- `pins.rollback`: keep `ESP_MAIN_HOLD` with the pin hold function, mark the image invalid and restart.
- ISO-TP: `pmu_app_poll_bulk` every millisecond keeps STmin exactly; called only in the 10 ms cycle, consecutive frames go out in short bursts at the same average rate.

## Limits

- No signature (E13): anyone on the bus can send an image; only the checksum protects against transfer errors.
- In the ESP32-S3 emulator (QEMU) the app cannot check an image (the emulator crashes), so finishing an update, the restart into it and the rollback have only been tested on the PC and with the simulated PMU.
- On the ESP32 not yet built or measured: erase time, transfer time over the real bus, self-hold across the restart (motorless bench test, `pmu-can-interface.md` "Verification").
- A blank module and a failed recovery are programmed over J21 (FW-81).

## Tests

Host tests: `test_update.c` (SHA-256 test vectors, ISO-TP segmentation, flow control, block size, STmin, timeouts) and `test_app.c` (event log and parameter table over ISO-TP, refusals, wrong checksum, invalid image, abort, abandoned transfer, flash error, installation, confirmation with self-test, rollback after the deadline). End to end against the simulated PMU: `src/homemy_pmu_service/test` (update with confirmation, rollback without it, event log read).
