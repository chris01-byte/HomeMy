# homemy_l2

Unitree L2 4D LiDAR for HomeMy. Contract:
[`contracts/hardware/obstacle-protection.md`](../../contracts/hardware/obstacle-protection.md).

Owner: HomeMy navigation and safety integration.
Real-hardware impact: none on the robot's motors. The driver only listens; `modus --weitwinkel`
changes a setting in the L2 and restarts it.
Default path: synthetic L2 on this computer. No real L2 has been connected yet.

## Layout

| Module | Purpose |
| --- | --- |
| `protocol.py` | packet layouts, checksum, range-to-point formula; from Unitree's `unilidar_sdk2` (BSD 3-Clause, notice in `LICENSE.unilidar_sdk2`), without its precompiled library |
| `link.py` | UDP connection with the kernel's arrival times |
| `stream.py` | datagrams to clouds, and the judgement whether they are usable; no ROS |
| `driver_node.py` | ROS 2 node |
| `scene.py` | boxes on a floor and the mounting pose for the synthetic L2 |
| `sim.py` | synthetic L2 in virtual time: the device's packets, answers to commands, and faults |
| `server.py` | sends the synthetic L2 in real time over UDP |
| `cli.py` | German command line |

## Driver interface

| Output | Type | Content |
| --- | --- | --- |
| `l2/points` | `sensor_msgs/PointCloud2` | x, y, z, intensity, time in the frame `l2_lidar`; one cloud per half head turn. The stamp belongs to the first point, `time` is seconds after it |
| `l2/imu` | `sensor_msgs/Imu` | attitude, rotation, acceleration in the frame `l2_imu`, about 250 Hz; the heading drifts |
| `/diagnostics` | `diagnostic_msgs/DiagnosticArray` | `state`, `usable` and measured values, once per second and on every change |

- **No usable data, no cloud.** Consumers only need to check the age of `l2/points`. An old or
  missing cloud means: do not rely on the L2.
- Time stamps are arrival times on this computer. The L2's own clock is not used.
- The driver publishes no TF. The pose of `l2_lidar` (origin: centre of the mounting face, +z
  along the axis, +x away from the cable outlet) comes from the calibration, which is open.
- Lost cable, missing network address and a restart of the L2 are retried without a restart of
  the driver.

| `state` | Meaning | Usable |
| --- | --- | --- |
| `ok` | everything within the limits | yes |
| `starting` | less than 0.5 s of packets after a pause | no |
| `no_points` | IMU only: warming up or head blocked; an error after 120 s | no |
| `no_data`, `no_network` | nothing received for 0.3 s, or no address to listen on | no |
| `narrow_view` | not in wide-angle mode | no |
| `head_stopped`, `loss`, `sparse` | head too slow, over 20 % of packets missing, under 20 % echoes | no |

Addresses and limits are in [`config/l2.yaml`](config/l2.yaml). The limits are provisional until
stage D2 has measured the real sensor.

## Use

```sh
cd src/homemy_l2
python3 -m pytest -q test
python3 -m homemy_l2 kuenstlich --tisch 0.6            # table edge 0.6 m ahead of the robot centre
python3 -m homemy_l2 kuenstlich --abgezogen 5-8        # cable off from second 5 to 8
python3 -m homemy_l2 modus                             # read the work mode of a real L2; driver off
```

After `colcon build` (Ubuntu 24.04, ROS 2 Jazzy):

```sh
ros2 launch homemy_l2 l2.launch.py sim:=true           # driver with the synthetic L2
ros2 launch homemy_l2 l2.launch.py                     # driver for the real L2
```

The tests of the node are skipped where ROS 2 is not sourced.

Measured on 2026-12-22 with the synthetic L2 on one 2.1 GHz Xeon core: 8.6 clouds/s with about
6700 points, 250 IMU messages/s, 16 % of the core. In 10 s, the oldest point of a cloud was at
most 125 ms old on arrival at a subscriber.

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
