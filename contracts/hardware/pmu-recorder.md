# PMU Data Recorder Contract

Status: proposed (2026-12-19). Part of `pmu-can-interface.md`; implemented in `firmware/pmu-esp32/components/pmu_core/src/recorder.c` (host tests only).

Owner: project owner. Purpose: keep enough data on the PMU itself to analyse a stop or fault afterwards, also when Linux was not running or did not record it. Linux keeps its own, longer records from the cyclic CAN messages; the PMU recorder is the second source.

## What Is Recorded

| Part | Content | Size |
|---|---|---|
| Event log | one 32-byte entry per event, with measured values (`pmu-can-interface.md`, "Event Log Entry") | 64 KiB flash, 2048 entries |
| Fault recordings | the last 10 s at 10 ms and the last 120 s at 100 ms before and after a trigger | up to 57 264 bytes each; 16 slots of 64 KiB flash |
| Trend | one 32-byte entry per `rec_trend_period_s` with minimum, mean and maximum values | 1 MiB flash, 32 768 entries: about 91 h of operation at 10 s, about 23 days at 60 s |

RAM: the two rings of the fault recorder take 57 200 bytes. The ESP32-S3-WROOM-1-N8 has 8 MiB flash and no PSRAM; the planned flash layout leaves about 1.8 MiB free (`firmware/pmu-esp32/README.md`).

## Fault Recordings

- An event with severity >= `rec_trigger_severity` (start value 2 = stop) starts a recording. Sampling continues for `rec_post_ms` (start 5 s), then both rings are frozen and written to the slot with the oldest recording.
- While the image is written (about 1 s) sampling pauses. Triggers during that time are counted and remain visible in the event log. The recorder's own events (RECORDING_SAVED, RECORDING_FAILED) never trigger.
- The data is written first and the header last. A power loss during writing leaves a slot without a valid header; it counts as empty. A total power loss before the image is written loses that recording; the event log entry and the trend remain.
- Writing happens outside the 10 ms control cycle.

Image: 64-byte header, then the fast block, then the slow block, each oldest sample first.

| Header bytes | Field |
|---|---|
| 0–3 | magic "PMUR" (0x52554D50) |
| 4–5 | format 2; format 1 (firmware for board A4) has samples of 24 bytes without the voltage for wheels and lift, Linux reads both |
| 6–7 | sample size 26 |
| 8–11 | event log sequence number of the trigger |
| 12–13 | trigger event code; 14 severity; 15 reserved |
| 16–19 | Unix time of the trigger in s (0 = unknown); 20–23 uptime in ms |
| 24–25 | fast samples; 26–27 fast period (10 ms); 28–29 slow samples; 30–31 slow period (100 ms) |
| 32–33 | index of the trigger sample in the fast block; 34–35 in the slow block |
| 36–39 | firmware version; 40–43 parameter table CRC-32 |
| 44–47 | image size; 48–51 CRC-32 of the data after the header |
| 52–59 | reserved; 60–63 CRC-32 of bytes 0–59 |

Sample (26 bytes): 0–1 battery u16 mV, 2–3 battery current s16 10 mA, 4–5 SYS bus u16 mV, 6–7 MOTION bus u16 mV, 8–9 motion current s16 10 mA, 10–11 charge current s16 10 mA, 12–13 TH20 s16 dC, 14–15 TH21 s16 dC, 16–17 J15 s16 dC, 18–19 input levels as in MEAS_IO, 20 PMU state | LED state << 4, 21 motion state | undervoltage stage << 4 | temperature stage << 6, 22 requests to Linux, 23 current stage | outputs << 2 (bit 2 ESP_MAIN_HOLD, 3 ESP_MOTION_REQUEST, 4 ESP_MOTION_RESET, 5 watchdog served, 6 ESP_DRIVE_REQUEST), 24–25 voltage for wheels and lift u16 mV.

## Trend Entry (32 bytes)

0–3 sequence number (continues across restarts), 4–7 Unix time in s (0 = unknown), 8–11 uptime in s, 12–13 battery minimum u16 mV, 14–15 battery mean, 16–17 battery current maximum s16 10 mA, 18–19 battery current mean, 20–21 MOTION bus mean u16 mV, 22–23 motion current maximum, 24–25 board temperature maximum (TH20/TH21) s16 dC, 26–27 J15 maximum, 28–29 charge current mean, 30 PMU state | LED state << 4, 31 motion state | undervoltage stage << 4 | temperature stage << 6. Unavailable values as in the CAN frames.

## Read Access (ISO-TP services)

| Service | Request | Response |
|---|---|---|
| 0x04 REC_LIST | – | u8 count, then per slot with a valid header: u8 slot, u32 trigger sequence, u16 trigger code, u32 Unix time, u32 image size |
| 0x05 REC_READ | u8 slot, u32 offset, u16 length (1–4000) | the bytes of the image |
| 0x06 TREND_INFO | – | u32 oldest, u32 newest sequence, u32 capacity, u16 period in s |
| 0x07 TREND_READ | u32 first sequence, u8 count (1–120) | u8 count, entries of 32 bytes, lost numbers skipped as in the event log |

Status (byte 1): 0 OK; REC_READ 1 slot empty, damaged or being rewritten, or offset and length outside the image, 2 flash read error; TREND_READ 1 sequence outside the stored range. Linux checks both CRC-32 values (standard CRC-32 as zlib) after reading an image.

Reading never changes or deletes data. A slot is reused only by a newer recording. The services run in the 10 ms cycle; one REC_READ of 4000 bytes takes about 0.6 s on the bus, a full recording of 57 264 bytes about 8 s.

## Validation

`firmware/pmu-esp32/test_host/test_recorder.c` and the recorder scenarios in `test_app.c`: trigger level, post time, freeze, trigger index, header and data CRC, slot rotation, damaged header, trend minimum and maximum, restart of the trend numbering, the four read services over ISO-TP. Linux side (`src/homemy_pmu_service`): decoding with damaged CRC, CSV export, end to end against the simulated PMU; the service page shows recordings and trend as charts. Not tested: flash timing and wear on the module, power loss during writing on real hardware.

## Rollback

Setting `rec_trigger_severity` to 4 limits recordings to shutdown events. The recorder can be removed without changing any other CAN message; the services 0x04–0x07 then answer "unknown service".
