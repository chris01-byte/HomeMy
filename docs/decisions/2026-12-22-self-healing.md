# The robot helps itself after stops and faults

Status: the owner's requirement of 2026-12-22; the details below are proposed. Replaces the [self-release decision](2026-12-22-self-release-after-stop.md) of the same day. Tested in simulation only.

## Context

The owner's requirement: the robot drives as autonomously as possible and needs a person only in exceptional cases. The protection must not be too strict, and healing itself is mandatory. Until then a person had to release the robot after every sensor or software fault, and after two of three stops at 5 cm/s.

## Decision

- **Slow down first.** A speed governor in front of the collision monitor reduces the speed to what the free way allows. Close to an obstacle the robot waits and goes on as soon as the way is clear. The hard stop behind it stays and does not rely on the governor.
- **Release itself after every stop and fault** once all inputs are healthy and the monitor has let its command through for 2.5 s without a break. If that did not help, the wait doubles, up to 30 s.
- **Go back and look again.** If something may be too close to be seen, the robot goes back up to 12 cm at 5 cm/s, only on the way it has just come, not older than 60 s, and only while somebody asks for motion.
- **Repair the sensor and the programs.** The driver restarts the L2 after a wrong work mode, a blocked head or a warm-up without end. Every program that crashes is started again.
- **Do not give up meanwhile.** While the protection lacks an input the mission waits, up to 180 s, and an attempt that ends because of it is not counted (`homemy_mission`, 2026-12-24).
- **A person is still needed**
  - after switching on, until [the Power button counts as the release](2026-12-22-power-button-releases.md), and after an emergency stop;
  - if something is still too close after the robot has gone back, or there is no way back;
  - in the commissioning stages D3 and D4 (`self_release_after: 0`).
- Not selected: a person after faults (safest, but no autonomy), and going back without a limit.

## Evidence

[Virtual test drives](../../tools/lidar_study/results/testfahrten.md) and `test_healing.py`, which kills every program of the running chain once.

2026-12-23: after a crash the collision monitor sometimes did not come back at all (one of two identical CI runs). Nav2's lifecycle manager notices the crash after 4 s, tells the monitor to stop, and waits for the answer without a limit (Nav2 1.3.14, no parameter for it). If the new monitor is not up by then, on a busy computer, it waits for the dead one for good. Now `l2.launch.py` starts the manager anew together with the monitor. With a monitor that needs 5 s to start, the old launch file fails every time, and the new one watches again after 8 s (`test_the_monitor_comes_back_even_if_it_starts_slowly`). The robot stood still in the meantime, also before.

## Impact

- Safety: relaxes the obstacle-protection contract. While an input is missing or the way is blocked the robot still stands.
- `src/homemy_l2` (`governor.py`, `latch.py`, `driver_node.py`, launch and configuration), `contracts/hardware/obstacle-protection.md`, `CURRENT_STATE.md`.

## Risks and Rollback

- **The L2 does not see the rear.** Whoever steps right behind the robot within 60 s can be touched at 5 cm/s, when a planner asks for reverse at up to 10 cm/s. The STL-27L must cover the rear before real drives.
- After a fault the robot starts moving without a new order. A light or a sound before it moves is open.
- The latch does not know an emergency stop yet. The movement gate must keep it closed after one.
- The 2.5 s, 12 cm and 60 s are assumptions.
- Rollback: `self_release_after: 0` switches all self-help of the latch off, `self_repair: false` that of the driver.
