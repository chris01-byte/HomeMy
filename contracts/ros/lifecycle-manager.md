# Lifecycle Manager Contract

Status: proposed (2026-12-23). Owner: HomeMy platform. Implements the states of `system-lifecycle.md`; works with the PMU through `pmu-linux.md`. Code: `src/homemy_boot_manager` (state machine `core.py` without ROS, node `node.py`); tested against the simulated PMU only.

## Role

The lifecycle manager is the only place that decides the lifecycle state of HomeMy. It publishes it on `/homemy/lifecycle/state`; `pmu_bridge` forwards it to the PMU, which shows it on the LED strip and allows motion only in READY, READY_LIMITED and OPERATING. No state enables motion: READY only allows a later, separate MOTION_ENABLE.

Only one source may speak: `lifecycle_bridge`, the stand-in with fixed values for robots without a PMU (`system-lifecycle.md`), listens for 0.5 s before it starts and falls silent until its next start as soon as another node sends `/homemy/lifecycle/state` or `/homemy/safety/estop`. It does not come back when the PMU chain dies; then the motion gate closes.

Nothing may delay the state: 0.5 s late, and an enabled robot stops, lays down the arms and locks motion (`pmu-linux.md`, "Arms first"). Its timers therefore follow a steady clock, never the wall clock, which a computer also sets back; and nothing on this path writes to the disk. The same holds for `pmu_bridge`.

Both work with several threads (`MultiThreadedExecutor`), so their subscriptions go without the warnings of ROS about the connection (wrong QoS). ROS wakes up for these together with the messages: its waiting loop turned at full speed until some thread had fetched the message, and hardly any thread got to run meanwhile. On fast computers everything came more than a second late (found on 2026-12-24 after red runs on GitHub). `pmu_bridge` before and after: 3900 and 92 rounds a second, 0.47 and 0.03 s of computing per second, 403 and 204 ms between two status messages that are due every 200 ms. Both states at the same time on seven computers of GitHub, the chain tests three times each (run 51685008187): on the fastest, an AMD EPYC 9V45, the programs before failed every time, with 74 pauses of 0.4 to 1.7 s, and those after it passed with none but the crash that belongs to the test; on the others both passed. The program that sends still logs such a warning. A program with a single thread is not affected.

## Checks

| Check | Mandatory | OK when |
|---|---|---|
| PMU (built in) | yes | `/pmu/status` younger than 6 s (STALE counts as none; the PMU service waits 4 s for a crashed `pmu_bridge`, and the manager hears the new one up to 1 s later), and the PMU's own fault flag (`pmu_fault_active`, inhibit bit 14) clear; the PMU sets it only once motion is locked if it stops as planned. Never the LED colour: the LED shows FAULT also when this manager reports FAULT. |
| `mandatory_diagnostics` (parameter, names in `/diagnostics`) | yes | a status of that name younger than 5 s with level OK or WARN |
| `motion_control_diagnostic` (parameter) | as listed above | name of the motion controller's diagnostic: if this one fails, nobody can lay down the arms |
| `optional_diagnostics` (parameter) | no | as above; missing gives READY_LIMITED, e.g. the external AI server |

## States

| From | To | When |
|---|---|---|
| BOOTING | SELF_TEST | the PMU answers, at the latest after `boot_grace_s` (5 s) |
| SELF_TEST | READY / READY_LIMITED | all mandatory checks hold for `settle_s` (2 s); READY_LIMITED if an optional one is missing. Not while the PMU holds the arms (HOLDING, [`pmu-arms-hold.md`](../hardware/pmu-arms-hold.md)): they go down first |
| SELF_TEST | FAULT | a mandatory check still fails after `self_test_timeout_s` (60 s): E-SYS-002 |
| READY, READY_LIMITED, OPERATING | FAULT | a mandatory check fails: E-SYS-001 once per loss; a running operation is aborted. While motion is enabled and PMU and motion controller are fine, first `/pmu/motion_stop_planned` and up to `shutdown_motion_timeout_s` for LOCKED: FAULT in the heartbeat locks motion at once, and the arms would drop |
| FAULT | SELF_TEST | all mandatory checks hold again; READY only after `settle_s`, the operation is not resumed |
| READY, READY_LIMITED | OPERATING | `/homemy/operation` true (mission layer); refused in every other state |
| OPERATING | READY / READY_LIMITED | `/homemy/operation` false |
| any | SHUTTING_DOWN | the PMU requests SHUTDOWN_PENDING, or `/homemy/shutdown`; final. Evaluated before FAULT: an empty battery raises both, and the arms are laid down first |

## Shutdown

1. SHUTTING_DOWN (LED violet), new operations refused.
2. `/pmu/motion_stop_planned`: the PMU asks for parked arms and locks motion.
3. Wait until the PMU reports motion LOCKED, at most `shutdown_motion_timeout_s` (32 s; the PMU itself locks after `arms_park_max_ms`, 20 s; otherwise E-SAFE-002), then until the motion bus is below 12 V, at most 2 s more.
4. `poweroff_command` (`systemctl poweroff`). The poweroff unit then tells the PMU (`pmu-linux.md`), which switches off 10 s later. From the button press to POWEROFF_READY at most 83 s, or 95 s if the PMU does not lock in time, of the 100 s that the PMU waits: `TimeoutStopSec` and `DefaultTimeoutStopSec` 10 s, the first phase limited by `JobTimeoutSec` of `shutdown.target`.

`pmu_bridge` runs with `take_over_shutdown:=true` so that the PMU service does not power off on its own.

## Fault Records

Each record has code, severity, component, message, recommended action, time and software version (`system-lifecycle.md`). Published on `/homemy/faults` (`diagnostic_msgs/DiagnosticStatus`, name = code), logged, and appended to `fault_log_path` (JSON lines, last 2000 kept; default `/var/lib/homemy/faults.jsonl`).

| Code | Meaning |
|---|---|
| E-SYS-001 | a mandatory check failed while running |
| E-SYS-002 | self-test not passed within `self_test_timeout_s` |
| E-SAFE-002 | motion not reported locked before the poweroff |
| E-PWR-xxxx | PMU event of severity fehler or higher, xxxx = event code (`pmu-events.yaml`) |

## Interface

| Name | Type | Direction |
|---|---|---|
| `/homemy/lifecycle/state` | `std_msgs/String`, latched, 10 Hz | out; also for the motion gate, the mapping mode and the missions (`motion-gate.md`) |
| `/homemy/lifecycle` | `diagnostic_msgs/DiagnosticStatus`, 1 Hz: state, reason, time in state, each check | out |
| `/homemy/faults` | `diagnostic_msgs/DiagnosticStatus` per record | out |
| `/homemy/operation` | `std_srvs/SetBool` | service |
| `/homemy/shutdown` | `std_srvs/Trigger` | service |
| `/pmu/status`, `/pmu/events`, `/diagnostics` | as in `pmu-linux.md` | in |

## Validation

`src/homemy_boot_manager/test/test_core.py` (all transitions with a simulated clock, no lock-in through the LED, shutdown waiting for locked motion and its timeout, fault codes) and `test_chain.py` (simulated PMU → PMU service → `pmu_bridge` → `boot_manager` with ROS 2: new PMU fails the self-test, commissioning, recovery through SELF_TEST, READY without motion, the motion gate closing on an emergency stop and on a silent PMU even with `lifecycle_bridge` running beside it, OPERATING, button press → SHUTTING_DOWN → poweroff; broken temperature sensor and empty battery with motion enabled: arms laid down by a stand-in motion controller, then LOCKED, only then FAULT or poweroff). Not tested: systemd, a real robot computer, real mandatory services.

## Rollback

Stop `homemy-boot-manager.service` and start `pmu_bridge` with `fixed_lifecycle_state:=SELF_TEST`: motion stays inhibited. The PMU service can take over the shutdown again with `--poweroff-on-request`.
