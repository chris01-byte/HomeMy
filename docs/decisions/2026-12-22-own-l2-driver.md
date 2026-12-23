# Own driver for the Unitree L2

Status: accepted by the owner on 2026-12-22. Tested only with a synthetic L2.

## Context

The [L2 decision](2026-12-20-4d-lidar-on-tower.md) named Unitree's `unilidar_sdk2` as the driver. Reading it (2.0.10, commit `0e3c51f`) showed that its ROS 2 node cannot serve as a protection input without changes.

## Decision

- HomeMy uses its own driver, `src/homemy_l2`. It takes the packet layouts and the range-to-point formula from `unilidar_sdk2` (BSD 3-Clause), not its precompiled library.
- Not selected:
  - Unitree's node with repairs. Its core is a precompiled library without source.
  - `l2lidar_node`. It is made for Jazzy but is under GPL-3 and needs Qt 6.11.
  - `openl2`. It has no ROS node and is under AGPL-3.

## Evidence

- Unitree's node sends work mode 0 at every start (180° instead of 192° per sweep), publishes the IMU's w as x, reports no lost connection, and was tested by Unitree on Ubuntu 20.04 with ROS 2 Foxy only.
- The internal clock of the L2 runs at half speed in two independent measurements and in the recording below. The driver therefore uses arrival times.
- HomeMy's reader decodes all 235 packets of a public recording of a real L2 without an error, and the attitude fits the measured gravity. The recording belongs to openl2 and is not copied.

## Impact

- `src/homemy_l2` and its interface in the [README](../../src/homemy_l2/README.md); `docs/knowledge/sensors.md`; status of the obstacle-protection contract.
- Safety: without usable data the driver publishes no cloud, so consumers see it as missing.
- Privacy: the driver stores nothing.

## Validation

- 49 tests on Ubuntu 24.04 with ROS 2 Jazzy, all with the synthetic L2: lost, damaged and missing packets, unplugged cable, restart, warm-up, stopped head, wrong work mode, wrong clocks, missing network.
- `colcon build`, launch with `sim:=true`, load and age measured (README).
- Not checked: any real device.

## Risks and Rollback

- Behaviour in warm-up and standby, and the limits for loss and echoes, are assumptions until stages D1 and D2.
- At the first connection, the points are compared with Unitree's own example program.
- Rollback: run Unitree's node or `l2lidar_node` on the same topic names. How they behave with bad data would then need its own check, because consumers here rely on the age of the cloud alone.
