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
| `frames.py` | rotations and the pose of the L2 on the robot |
| `shapes.py`, `robot_model.py` | where body and arms are, from HomeMy's body model and the arm's URDF |
| `obstacles.py` | removes robot and floor from a cloud; no ROS |
| `filter_node.py` | ROS 2 node of the filter |
| `edge.py`, `edge_node.py` | front edge of the table ahead |
| `zones.py` | stop zones from speed, reaction and braking |
| `latch.py`, `latch_node.py` | keeps the robot stopped until it is released |
| `scene.py` | boxes on a floor for the synthetic L2 |
| `sim.py` | synthetic L2 in virtual time: the device's packets, answers to commands, and faults |
| `server.py` | sends the synthetic L2 in real time over UDP |
| `drive.py` | virtual robot that drives towards obstacles and must be stopped; virtual time, no ROS |
| `calibrate.py` | measures the real mount at floor and wall |
| `check.py` | checks connection and data stream, in German |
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
- A cloud takes 0.115 s. The driver removes the robot's turning during that time with the L2's
  own gyroscope; without IMU data (`imu_per_s` 0) a turning robot smears its clouds.
- The driver publishes no TF; the filter does. Frame `l2_lidar`: origin in the centre of the
  mounting face, +z along the axis, +x away from the cable outlet.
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

## Obstacle filter

Input: `l2/points`, `arm_rechts/joint_states`, `arm_links/joint_states` and `lift/joint_states`
(joint `lift`, metres below the top), and `arm_rechts/greifer/status`, `arm_links/greifer/status`
(JSON of the arm's gripper node, only `haelt` is used). The body comes from `ROBOTERARM_KOERPER`
([`homemy.yaml`](../../hardware/arm-body-model/homemy.yaml)), the arm links from the collision
shapes in the arm's URDF.

| Output | Content |
| --- | --- |
| `l2/obstacles` | points from 3 cm to 1.35 m above the measured floor, up to 4 m away, one per 5 cm cell, in `base_footprint` |
| `l2/clearing` | everything seen except the robot, floor and far points included: for ray tracing that frees cells |
| `l2/surroundings` | the same as `l2/clearing` with every point, only while somebody listens |
| `l2/arms_free` | `sensor_msgs/JointState` as a list of named values: `forward` (m), `left`, `right` (rad) until an arm or a held object comes within 3 cm of an obstacle; `left_seen`, `right_seen` (rad): how far the L2 sees the way of the arms at all |
| `/tf_static` | `base_footprint` to `l2_lidar` to `l2_imu`, from the measured mount in `~/.config/homemy/l2_einbau.yaml`, else the planned one |
| `/diagnostics` | `state`, `usable`, tilt and height of the floor, counts, computing time |

- **No joint state, no output.** Without a position of every arm and of the lift within 0.1 s of
  the cloud, nothing is published. `arms:=false` is only for a robot without arms.
- The floor is measured in every cloud, starting at the wheels and following it outwards while it
  continues. It follows a tilt of up to 6 degrees. With too little floor in view the last
  known one is used (`floor_unseen`).
- Below 8 cm an obstacle needs three points close together, above it one is enough.
- **Obstacles are remembered for 2.5 s** and moved by the odometry (TF `odom` to `base_footprint`).
  One cloud has gaps of about 7 degrees: a chair leg shows up in every second cloud only, and with
  the head at 5.55 Hz it can be missing for 2.4 s.
- The floor does not jump: a low platform in front of the wheels does not become the floor. If it
  differs for more than 2.5 s, nothing is published (`floor_differs`); after 10 s the new floor is
  taken over. By then the stop latch waits for a person.

| `state` | Usable |
| --- | --- |
| `ok`, `floor_unseen` | yes |
| `no_odometry` | yes; the robot is taken for standing still |
| `no_cloud`, `no_joint_state`, `bad_joint_state`, `floor_differs` | no |

Checked against the real surfaces from the CAD and the arm meshes
([`filterpruefung.py`](../../tools/lidar_study/filterpruefung.py)): in 68 arm poses, 60 of them
random, none of 10 764 points on the arms was left over. Table, worktop, wall shelf, wall cabinet,
drawer, chair and shoe keep at least three points in every cloud from 2 m down to 2 cm.

Known limits:

- Obstacles within 3 cm of the body or 5 cm of an arm are hidden.
- Up to 2 cm counts as floor. Switched on in front of a wide 4 cm platform, the filter reports
  `floor_differs` and takes the platform for the floor after 10 s: look before you release the robot.
- **An object in the gripper** is hidden while the gripper reports `haelt: true`, in a room of
  9 x 9 cm from 8 cm below to 25 cm above the grasp point (`held` in the configuration, owner's
  choice of 2026-12-22: up to a 30 cm bottle), plus the 5 cm of an arm. Real obstacles in that room
  are hidden too. No report for 1 s counts as an empty gripper: the object becomes an obstacle and
  the robot stops.
- The room assumes the arm's rule to grip at most 6 cm above the bottom. Gripped 15 cm above it, a
  bottle sticks out and stops the robot. Gripped 8 to 13 cm above it, its lowest part is hidden but
  not covered by `l2/arms_free`.
- Missing floor, such as stairs going down, is not reported. HomeMy runs on level floors only
  (owner, 2026-12-22).

## Table edge

`l2/table_edge` (`geometry_msgs/PoseWithCovarianceStamped`, in `base_footprint`) is the interface to
navigation and arm. It works only while somebody listens and needs odometry to join two clouds.

- **Position:** x is the distance of the edge on the robot's centre line, z the height of the top.
- **Orientation:** x points into the table. Yaw 0 means square in front of it, positive: the edge is
  turned to the left.
- **Covariance:** x, z and yaw, including the systematic part known from the simulation.
- **No message means no usable edge.** `l2/table_edge/state` says why. Consumers check the age.

Nothing is reported when something stands in front of the edge, such as an open drawer or a chair.
It looks for tops from 0.55 to 0.94 m. From 0.9 m upwards it needs to be within about 0.5 m,
because the L2 then only grazes the top.

| Simulated with the real surfaces, both arms, head at 4.36 Hz | Largest error | Found |
| --- | --- | --- |
| Edge 0.26 to 0.35 m ahead (standing), tables 0.60 to 0.92 m | 7.6 mm, 1.1°, height 1.1 mm | always |
| Edge 0.5 to 1.5 m ahead, tables 0.60 and 0.75 m | 7.0 mm, 2.9°, height 0.5 mm | always |

While driving, the points of a cloud are up to 0.115 s younger than its stamp: 12 mm at 0.1 m/s.
For the last centimetres the robot should creep or stand.

## Navigation and protection

[`config/nav2_l2.yaml`](config/nav2_l2.yaml) holds the parts for Nav2 (Jazzy):

- **Local costmap:** a 3D voxel layer, because the L2 sees the floor below a table and a 2D layer
  would then erase the table. `l2/obstacles` marks, `l2/clearing` clears.
- **Collision monitor:** stops for two points inside a zone that grows with speed.

| Speed | Zone ahead of the base |
| --- | --- |
| up to 0.05 m/s | 4 cm: the robot can creep to a table |
| up to 0.15 m/s | 9 cm |
| up to 0.30 m/s | 20 cm |
| up to 0.50 m/s | 42 cm |

Arms and a held object reach beyond the base, so the latch also stops when `l2/arms_free` is shorter
than the stopping distance or angle, or older than 0.5 s. Heights count: the arm may pass above a
table. `check_arms: false` is only for a robot without arms; the launch file sets it from `arms`.

- **Unseen is not free.** With an arm in front, tower and arm hide most of what is beside the robot.
  The latch refuses turns towards that arm that are faster than the visible part allows: about
  0.4 rad/s in "carry", none in "carry at the table". The planner must stay below that.
- **What vanishes is not gone.** The filter hides everything within 5 cm of an arm and 3 cm of the
  body. If an obstacle came that close, the robot does not release itself; a person has to look.

- **Stop latch:** Nav2's monitor lets the robot continue the moment the zone is clear. The latch
  behind it waits. After a stop for an obstacle the robot releases itself once the monitor has let
  its command through for 5 s without a break (`self_release_after`, 0 switches this off). After the
  start, and after missing clouds or a silent monitor, only a person can release it, through the
  service `stop_latch/release`: with present clouds, nothing right in front and no command to move
  ([decision](../../docs/decisions/2026-12-22-self-release-after-stop.md)). It refuses to reverse
  until a sensor covers the rear. It stands in until HomeMy has its movement gate and is no safety
  device.

`cmd_vel_smoothed` goes to the monitor, `cmd_vel_monitored` to the latch, `cmd_vel_protected` to
the drive. No drive is connected.

Provisional: footprint from the CAD with hanging arms, 0.1 s reaction and 0.5 m/s² braking of the
drive are assumed ([`zones.py`](homemy_l2/zones.py)). The STL-27L is not a source yet.

## Use

```sh
cd src/homemy_l2
python3 -m pytest -q test
python3 -m homemy_l2 kuenstlich --tisch 0.6            # table edge 0.6 m ahead of the robot centre
python3 -m homemy_l2 kuenstlich --abgezogen 5-8        # cable off from second 5 to 8
python3 -m homemy_l2 pruefen                           # check a real L2 and its connection; driver off
python3 -m homemy_l2 einmessen --wand 0.80             # measure the mount, wall 0.80 m ahead of the base; driver off
python3 -m homemy_l2 modus                             # read the work mode of a real L2; driver off
```

Connecting a real L2: [`ANSCHLUSS.md`](../../hardware/l2-mount/ANSCHLUSS.md). Commissioning, step by step: [`INBETRIEBNAHME.md`](../../hardware/l2-mount/INBETRIEBNAHME.md).

After `colcon build` (Ubuntu 24.04, ROS 2 Jazzy):

```sh
export ROBOTERARM_KOERPER=$PWD/hardware/arm-body-model/homemy.yaml
ros2 launch homemy_l2 l2.launch.py sim:=true arms:=false   # synthetic L2, robot without arms
ros2 launch homemy_l2 l2.launch.py                         # real L2 and both arms (roboterarm_description)
ros2 service call /stop_latch/release std_srvs/srv/Trigger # with protection:=true
```

The tests of the nodes are skipped where ROS 2 is not sourced, those with Nav2 where it is missing.

Measured on 2026-12-22 with the synthetic L2 on one 2.1 GHz Xeon core: 8.6 clouds/s with about
6700 points, 250 IMU messages/s, 16 % of the core. In 10 s, the oldest point of a cloud was at
most 125 ms old on arrival at a subscriber. The filter adds 14 % of the core, 27 % with 100 Hz joint states of
both arms, and 18 ms; its obstacles are then at most 150 ms old. This was before it remembered
obstacles: now it needs about 27 ms per cloud in a furnished room.

The household scenes and the robot model of the mounting study are available through
[`tools/lidar_study/kuenstlicher_l2.py`](../../tools/lidar_study/README.md).

## Virtual test drives

[`testfahrten.py`](../../tools/lidar_study/testfahrten.py) lets a virtual robot drive at household
obstacles, with and without a bottle in the hand, and measures the gap. Stream, filter, zones and
latch are the real code. The stand-in for Nav2's monitor stops within 2.5 cm of the real one
(`test_nav2.py`). Results: [`testfahrten.md`](../../tools/lidar_study/results/testfahrten.md).

For a larger simulation, such as MuJoCo with the STEP model and whole homes:

| Needed there | Connection |
| --- | --- |
| What the L2 sees | any object with `cast(origins, directions)`, giving distances (inf: nothing hit) in `base_footprint`, as scene of `SimulatedL2`; without the shapes of the L2 itself |
| Robot turning | set `SimulatedL2.turning` (rad/s), otherwise the clouds smear |
| Sending | `server.py` over UDP to the real driver, or `Stream.feed()` without ROS |
| Joint, lift and gripper states, TF `odom` to `base_footprint` | from the simulation, as listed above |
| Motion | obey `cmd_vel_protected`; the planner sends to `cmd_vel_smoothed` |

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
