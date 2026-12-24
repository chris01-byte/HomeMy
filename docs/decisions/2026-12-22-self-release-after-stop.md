# The robot may release itself after an obstacle stop

Status: replaced on the same day by [self-healing](2026-12-22-self-healing.md).

## Context

The obstacle-protection contract forbade every automatic resume after a stop. In a home, people walk past the robot. It would then stand still until somebody releases it.

## Decision

- After a stop for an obstacle, the robot releases itself once the collision monitor has let its present command through for 5 s without a break, with present clouds and nothing right in front.
- A person must release it after the start or a restart, after missing clouds, after a silent collision monitor, and after an emergency stop.
- During the commissioning stages D3 and D4 only a person releases it (`self_release_after: 0`).
- A person is also needed if an obstacle came within 7 cm of an arm or 4.5 cm of the body or the L2. The filter hides what is
  that close, so a clear way no longer proves that it is gone (found in the virtual test drives, 2026-12-22).
- Not selected: only a person after every stop (safest, but the robot would often stand and wait), and continuing the moment the way is clear, as Nav2 does by itself.

## Evidence

The owner's choice. The 5 s are an assumption and not measured.

## Impact

- Safety: this relaxes the contract. The stop itself is unchanged, and the collision monitor keeps checking after a release.
- `contracts/hardware/obstacle-protection.md`, `src/homemy_l2` (`latch.py`, `config/nav2_l2.yaml`).

## Validation

Tests of the latch and with Nav2's own programs: release after 5 s of a clear way, a new start of the waiting at every interruption, no self-release after start and faults.

## Risks and Rollback

- The robot starts moving without a new order. People nearby must expect that; a light or a sound before it moves is open.
- The L2 does not see beside and behind the robot. Somebody who steps there is not noticed.
- The latch does not know an emergency stop and does not need to: one [ends the order](2026-12-24-after-an-emergency-stop.md), and without an order nothing moves. Not built yet.
- Rollback: `self_release_after: 0`.
