# homemy_l2

Unitree L2 4D LiDAR for HomeMy. Contract:
[`contracts/hardware/obstacle-protection.md`](../../contracts/hardware/obstacle-protection.md).

Owner: HomeMy navigation and safety integration.
Real-hardware impact: none on the robot's motors.
Default path: synthetic L2 on this computer.

## Layout

| Module | Purpose |
| --- | --- |
| `protocol.py` | packet layouts, checksum, range-to-point formula; from Unitree's `unilidar_sdk2` (BSD 3-Clause, notice in `LICENSE.unilidar_sdk2`), without its precompiled library |
| `scene.py` | boxes on a floor and the mounting pose for the synthetic L2 |
| `sim.py` | synthetic L2 in virtual time: the device's packets, answers to commands, and faults |
| `server.py` | sends the synthetic L2 in real time over UDP |
| `cli.py` | German command line |

## Use

```sh
cd src/homemy_l2
python3 -m pytest -q test
python3 -m homemy_l2 kuenstlich --tisch 0.6            # table edge 0.6 m ahead of the robot centre
python3 -m homemy_l2 kuenstlich --abgezogen 5-8        # cable off from second 5 to 8
```

The household scenes and the robot model of the mounting study are available through
[`tools/lidar_study/kuenstlicher_l2.py`](../../tools/lidar_study/README.md).

## What the synthetic L2 is based on

Packet layout, checksum, calibration values, sample counts and rates were checked against a
public recording of one real L2 (test fixture of [openl2](https://github.com/exoad/openl2),
AGPL, not copied into this repository). In that recording:

- the head turns at 4.36 Hz, not at the specified 5.55 Hz; `--kopf-hz` changes it;
- the internal clock runs at half speed;
- the scan point lies 44.5 mm above the mounting face.

Assumed, not measured: 1 cm range noise, the warm-up sending IMU but no points, silence in
standby, and the answers to commands beyond the two recorded ones. Not modelled: glass,
mirrors, black surfaces, crosstalk and the small gap on the axis.

The package license field says "All rights reserved" because the repository has no license
file yet.
