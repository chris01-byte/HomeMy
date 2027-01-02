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
| `scan.py` | what the small LiDAR in the base adds: the rear, blind sectors, who steps beside the robot at a table; no ROS |
| `footing.py` | where the robot really stands: the small LiDAR puts the wheels right for what the filter remembers; no ROS |
| `filter_node.py` | ROS 2 node of the filter |
| `edge.py`, `edge_node.py` | front edge of the table ahead |
| `approach.py`, `table_node.py` | drive to a table by its edge and away again, see [table approach](#table-approach) |
| `space.py` | how much room the arms have beside the robot in front of a table; no ROS |
| `zones.py` | stop zones from speed, reaction and braking |
| `governor.py`, `governor_node.py` | slows the robot down in front of obstacles |
| `latch.py`, `latch_node.py` | keeps the robot stopped after a stop or fault and lets it help itself |
| `scene.py` | boxes on a floor for the synthetic L2 |
| `sim.py` | synthetic L2 in virtual time: the device's packets, answers to commands, and faults |
| `server.py` | sends the synthetic L2 in real time over UDP |
| `drive.py` | virtual robot that drives towards obstacles and must be stopped; virtual time, no ROS |
| `calibrate.py` | measures the real mount at floor and wall |
| `measure.py` | commissioning stage D2: noise, detection, floor, table edge, endurance, and a report |
| `faults.py`, `faults_node.py` | commissioning stage D3: leads a person through forced faults and judges the protection |
| `stops.py`, `stops_node.py` | commissioning stage D4: listens while a person drives by hand, and measures how the robot stops; then the person keeps the pad pressed towards obstacles, and the protection has to stop the robot |
| `tables.py`, `tables_node.py` | after stage D5: leads a person through the first drives to a table, a worktop, a shelf, and a cupboard. It gives the orders of the app, each one after a "ja", and judges by the tape measure |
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
- **A point counts only if a ray beside it confirms it** (`apart`): a beam that hits an edge with one part and what stands behind it
  with the other may measure a point in the air ([decision](../../docs/decisions/2026-12-28-points-in-the-air-l2.md)).
- Time stamps are arrival times on this computer. The L2's own clock is not used.
- When that clock is set back, every program goes on. Set back by more than 10 s, the robot stands until it has caught up,
  because TF drops all new positions; `homemy-clock.service` therefore sets it only before the robot software starts.
- A cloud takes 0.115 s. The driver removes the robot's turning during that time with the L2's
  own gyroscope; without IMU data (`imu_per_s` 0) a turning robot smears its clouds.
- The driver publishes no TF; the filter does. Frame `l2_lidar`: origin in the centre of the
  mounting face, +z along the axis, +x away from the cable outlet.
- Lost cable, missing network address and a restart of the L2 are retried without a restart of
  the driver.
- **Self-repair:** after 3 s without wide-angle mode it sets that mode, and after 10 s with a blocked
  head or 120 s without points it restarts the L2; at most every 3 minutes, `self_repair: false`
  switches it off.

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
(JSON of the arm's gripper node, only `haelt` is used). The body comes from
[`homemy.yaml`](../../hardware/arm-body-model/homemy.yaml) of the clone in which this was built, or from
the file named by `ROBOTERARM_KOERPER`, the arm links from the collision shapes in the arm's URDF.

An arm is where its `joint_states` says, at the time of their stamp. Silence means that nobody knows: a cloud without a position
within 0.1 s is not published, and the robot stops. Ten a second are enough while an arm stands. Tried with the arm's own guard at
simulated motors (arm repository 1f99c73, 2027-01-02): no gap over 0.15 s when driver and guard take turns or the driver crashes, the
last cloud 0.76 s after an arm has lost its power, and the first 0.71 s after it is back.

| Output | Content |
| --- | --- |
| `l2/obstacles` | points from 3 cm to 1.35 m above the measured floor, up to 4 m away, one per 5 cm cell, or two at one place for a surface on the border of two cells, in `base_footprint`; without what only rays right beside a hand have seen |
| `l2/obstacles_near` | the same up to 1.7 m, and what the scanner in the base sees all around: for the protection; with an arm beyond the outline of the motion gate also what only rays right beside it have seen; in a measured narrow door only what stands out ([PROTECTION.md](PROTECTION.md)) |
| `l2/standing_out` | what stands out by more than 3 cm from everything the small LiDAR (`scan_masked`) has seen within the last 3 s before it was measured, up to 0.9 m judged point by point, so that a door handle does not drown in its leaf; without a fresh scan or odometry all of it. For costmaps that also get the scan: while the robot turns, the L2 smears posts and walls by up to 4 cm |
| `l2/clearing` | everything seen except the robot, floor and far points included: for ray tracing that frees cells. Only rays that come back do that: where nothing returns them, such as an open door to the garden, the upper part of somebody who has left can stay in the costmaps |
| `l2/surroundings` | the same as `l2/clearing` with every point, only while somebody listens |
| `l2/arms_free` | `sensor_msgs/JointState` as a list of named values: `forward` (m), until an arm or a held object comes within 3 cm of an obstacle; `left`, `right` (rad) until one of them or the rear, which swings out, comes within 4 cm, or nearer than it is already; `left_seen`, `right_seen` (rad): how far the L2 sees the way of the arms at all, not behind a thing in front of them; `back` (m) free behind the base, NaN while no scan shows the rear; `only_l2_forward`, `only_l2_left`, `only_l2_right`, `only_l2_body`: the same and the distance ahead of the body, only for what the small LiDAR does not see and which may therefore go out of sight, NaN for up to 1 s without scan or position |
| `l2/footing` | `geometry_msgs/PoseStamped`: where `base_footprint` was at the time of every scan of the small LiDAR, in the odometry frame, but as if the wheels had not slipped since this program began. For whoever remembers places. Not a localization: it drifts by some centimetres in 30 m, and it begins anew after `/homemy/localization/moved`. Not with `wheels_alone: true` |
| `/tf_static` | `base_footprint` to `l2_lidar` to `l2_imu`, from the measured mount in `~/.config/homemy/l2_einbau.yaml`, else the planned one |
| `/diagnostics` | `state`, `usable`, tilt and height of the floor, counts, computing time |

- **No joint state, no output.** Without a position of every arm and of the lift within 0.1 s of
  the cloud, nothing is published. `arms:=false` is only for a robot without arms.
- The floor is measured in every cloud, starting at the wheels and following it outwards while it
  continues. It follows a tilt of up to 6 degrees. With too little floor in view the last
  known one is used (`floor_unseen`).
- **It follows the noise of the sensor**, measured at the floor in every cloud (`noise_mm` in
  `/diagnostics`; Unitree promises at most 2 cm). The least height is three times the noise, at least
  3 cm. With more than 1.2 cm of noise, low things ahead are found over all remembered clouds:
  tested with a 5 cm cube and a 4 cm platform, while a 2 cm carpet stays floor.
- An obstacle needs 5 points of the last 2.5 s in its cell and those around it (`lonely`), and below 8 cm three close together in
  one cloud. Stray points right in front of a well visible surface are dropped.
- **Rays that hit the robot itself or pass its fixed body by less than 1 degree do not count** (`beside_body`). Beams that grazed the
  tower and hit the post beside it stopped the robot in a narrow door, once the simulated L2 was as rough as a real one may be. What
  stands in that strip is remembered. Beside raised arms every point counts, a margin there hid posts. Beside a hand that carries
  something as the robot drives, what no ray has seen that passes it by 2 cm or more does not count
  ([full hands](PROTECTION.md#with-full-hands)).
- **Obstacles are remembered for 2.5 s** and moved by the odometry (TF `odom` to `base_footprint`), put right by the scan of the small
  LiDAR: a threshold turns the robot, and its wheels do not notice ([PROTECTION.md](PROTECTION.md)). `slipped_mm` and `slipped_deg` in
  `/diagnostics` say by how much the wheels were wrong during the last 3 s.
  One cloud has gaps of about 7 degrees: a chair leg shows up in every second cloud only, and with
  the head at 5.55 Hz it can be missing for 2.4 s. What was within 0.9 m of the robot's centre and is
  now in a place that it cannot see, behind it or beside an arm, stays for up to 60 s of driving or 5 min of standing, until a ray passes
  its place or the robot has moved so that it can see it again. That holds for the hidden part of a longer edge, too, while its other end is
  still in view, and one well seen place beside an arm is enough
  ([decision](../../docs/decisions/2026-12-29-edges-beside-the-arms.md)). All of it is forgotten if somebody may have pushed the robot while its
  motors had no power (`/homemy/localization/moved`, [contract](../../contracts/ros/localization.md)).
- **On a slow computer** it takes the newest cloud and scan and leaves out the others. Odometry that comes late is carried on
  for up to 0.2 s. What is measured without a known position counts at once but is not remembered: a post remembered in the
  wrong place once held the robot in a narrow door for 60 s (simulation, 2026-12-24).
- The floor does not jump: a low platform in front of the wheels does not become the floor. The
  IMU of the L2 decides: a tilted robot feels it. Without `l2/imu` nothing is published after 2.5 s
  (`floor_differs`), and the new floor is taken over after 10 s.

| `state` | Usable |
| --- | --- |
| `ok`, `floor_unseen` | yes |
| `no_odometry` | yes; the robot is taken for standing still, and what is measured meanwhile is not remembered |
| `no_cloud`, `no_joint_state`, `bad_joint_state`, `floor_differs` | no |

Checked against the real surfaces from the CAD and the arm meshes
([`filterpruefung.py`](../../tools/lidar_study/filterpruefung.py), 2026-12-29): in 72 arm poses, 60 of them random, it
recognises every one of 242 000 points on the arms. With points in the air beside every edge some are left in 13 poses. They would
stop the robot in 5 of the random ones, never in the poses it drives in, with full hands or without. Every pose that the motion
gate takes for hanging or carrying lies within its outline for the L2 as well (`umriss`). Table, worktop, wall shelf, wall cabinet,
drawer, chair and shoe keep at least two points in every single cloud from 2 m down to 2 cm, and most of them more than 20.

Known limits:

- Obstacles within 3 cm of the body or 5 cm of an arm are hidden, and what the L2 would only see right beside the outline of the body.
- Up to 2 cm counts as floor.
- **An object in the gripper** is hidden while the gripper reports `haelt: true`, in a room of
  9 x 9 cm from 8 cm below to 25 cm above the grasp point (`held` in the configuration, owner's
  choice of 2026-12-22: up to a 30 cm bottle), plus the 5 cm of an arm. Real obstacles in that room
  are hidden too. No report for 1 s counts as an empty gripper: the object becomes an obstacle and
  the robot stops. The room stands upright when the gripper closes and turns with the gripper from then on: what was gripped from
  above leans in it. After a restart it counts as upright at that moment.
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
- **Stamp:** while the robot stands, up to six clouds count together, 0.7 s, and the stamp is that of the oldest. So whoever
  asks after the robot has stopped knows that everything was measured after that. While it drives there are two, and the stamp
  is that of the newest.
- **Position:** the point where the edge is known best, in the middle of what is seen of it. A board in a cupboard may lie half a metre
  beside the robot. On the robot's centre line it is then known to 2 cm only, on the board itself to 5 mm. When the position was the
  point on the centre line, the arm would have refused the edge before 24 of 60 shelves and cupboards, now before 2
  (calculated, 2026-12-29).
- **At a round table** the edge is the straight line that touches it square in front of the robot: turned by 0, and the position is
  the point where it does, up to 0.8 m beside the centre line (y). The whole table lies behind that line.
- **In front of a shelf** it measures the board to which `table_approach` has driven (`table_approach/surface`), as long as the
  robot is within 1.2 m of it, and nothing that differs from that edge by more than 4 cm or 6°. Without that it is the surface that
  shows best.
- **What an arm carries ahead of the robot** hides a part of the edge. Where its shadow ends the surface seems to begin, 2 to 3 cm too
  far away. Such strips do not count: no ray has passed right in front of them (`_in_a_shadow`).
- **No message means no usable edge.** `l2/table_edge/state` says why. Consumers check the age.

Only what lies between the edge and the first upright thing counts as surface: a wall, the back of a shelf, a bottle. Closed
doors beside a board stand some centimetres in front of its edge. They help with the direction, not with the distance.
Nothing is reported when something stands more than 12 cm in front of the edge, such as an open drawer or a chair.
It looks for tops from 0.55 to 0.94 m. From 0.9 m upwards it needs to be within about 0.5 m,
because the L2 then only grazes the top. The table approach, which begins further away, is content with the
front of something that ends at table height (`from_afar`); this topic never is.

| Simulated with the real surfaces, both arms, head at 4.36 Hz | Largest error | Found |
| --- | --- | --- |
| Edge 0.26 to 0.43 m ahead, standing (six clouds), tables 0.60 to 0.92 m | 3.1 mm, 0.3°, height 0.4 mm | always |
| Edge 0.5 to 1.5 m ahead, driving (two clouds), tables 0.60 and 0.75 m | 14 mm, 2.7°, height 0.7 mm | always |
| Round tables 0.7 to 1.5 m wide, 0.28 and 0.40 m ahead, standing (six clouds), nearest up to 0.31 m beside the robot | 7 mm, the nearest point 24 mm sideways | always |
| The same, nearest 0.5 to 0.65 m beside the robot | 9 mm, 53 mm | always |
| Board in 48 full shelves and 48 cupboards with doors, 0.28 to 0.43 m ahead, standing, height known from the first stop | 8 mm, 2.5° | always |

The first two rows: `tools/lidar_study/filterpruefung.py kante`, 2026-12-28, 1 cm of noise and points in the air beside every edge. The
round tables: 576 measurements with the same noise, 2026-12-29; the height is right to 2 mm there, too. The last row is from 2026-12-27, with clean edges; with 2 cm of noise the
board was found in 368 of 384 measurements.

While driving, the points of a cloud are up to 0.115 s younger than its stamp: 12 mm at 0.1 m/s.
For the last centimetres the robot should creep or stand.

## Room beside the robot at a table

`l2/table_space` tells the arm how far it is free to the left and to the right in front of the edge
([contract](../../contracts/ros/table-approach.md#room-beside-the-robot)). It comes from `table_approach`, which has the clouds
of the way: at the table the L2 sees nothing beside the shoulders and behind them, but from half a metre further back all of that
lay ahead of it. `space.py` keeps one cloud for every 2 cm of the way, moves them with the odometry, and counts for places of
5 cm how many rays ended there and how many went on. Only what a ray has passed is free. When the arm did not reach the object and
the robot comes again from 0.68 m, it still knows what it saw on the way before. If it has seen too little for the arm to move at all, it
goes back once and comes again from further away. What a hand carries is no obstacle beside it: rays that graze the hand do not get into
`l2/surroundings`. Before that the robot took a bottle in its hand for an open door and went 11 cm aside for nothing.

Whoever steps beside the robot after that is seen by the small LiDAR in the base (`Newcomers` in `scan.py`, topic `scan_masked`). On
the way it has looked past many places at which nothing stood, or the robot itself has been there. If six rays beside each other end
in one of them now, somebody has come: walls, chairs, and table legs never were such a place, and what a scanner measures in the air
right beside an edge are single points. If only one leg is seen beside a blind sector, the other one is expected in there, and
whoever goes into one is believed to stand there until he comes out again, for a minute at most.
3000 calculated visits: no false alarm, and nobody nearer than 0.60 m to the robot's middle in the room that the arm hears of
([numbers](../../tools/lidar_study/results/tischanfahrt.md#jemand-tritt-neben-ihn)).

## Table approach

The node `table_approach` brings the robot to the place at a table where an arm can work, and away again. Interface and
rules for whoever calls it: [`contracts/ros/table-approach.md`](../../contracts/ros/table-approach.md). How it drives and
why: [table approach](../../docs/knowledge/table-approach.md). It starts with `protection:=true`; `table_approach:=false`
leaves it out.

- It only asks for speeds, in front of the velocity smoother. Everything that protects the robot lies behind it.
- It works only while a goal runs. Between goals it listens to one topic and costs next to nothing, unless somebody asks for the
  room beside the robot.
- In a shelf or cupboard the goal has to say how high the board is, right to 5 cm. Beside an open door, a wall, or a fridge the
  robot stands up to 15 cm further away from it, so that the arm can swing.
- How far from the edge the robot stands is the arm's own rule, `roboterarm_planning/standplatz.py`, for the height and depth
  that were measured at the first stop: 0.28 m at a table, 0.43 m at a worktop of 0.92 m. The package comes with the arm
  ([`integration/arm`](../../integration/arm/README.md)). Without it the program says so in the log, stands 0.28 m from every
  table, and refuses what is higher than 0.79 m.
- To put something down (`dock_type` `rechts abstellen`, `links abstellen`) it stands 0.42 m from every edge, for surfaces of 0.60 to
  0.92 m: also the arm's own rule, `standplatz.abstellen`. A version of the arm's package that does not know it yet cannot put
  anything down either, and such a goal is refused at once.
- To a round table it goes from the side where it stands already, so that it only turns and goes straight on. If the arm does not
  reach the object from there or does not see where its hand has to pass, it goes around the table as far as needed, and if a chair
  stands there it looks for a free side. If the same order comes again, the arm did not get the object, and it goes to the point of the
  edge that is nearest to the object ([why](../../docs/knowledge/table-approach.md#at-a-round-table)).
- It turns square 0.72 m before the edge and then only goes straight ahead. So it also goes straight back, while the arm may
  hold something still over the surface. If it is not square at the first stop, it goes back and comes again; it never turns there.
- After a crash it is started again and still knows the table at which the robot stands. After a restart of everything, or
  when somebody has driven the robot to a table by hand, it looks for 0.4 to 0.7 s whether an edge is right ahead and closer than
  0.50 m: there the robot cannot turn. The stop latch knows no way back then and lets it go straight back by up to 45 cm
  (`straight_back`, [protection](PROTECTION.md#going-back)). What it finds so may be no table at all, so it never holds up an order for
  good ([contract](../../contracts/ros/table-approach.md#a-table-that-it-does-not-know)).

On the complete robot the order `go_to_table` of the mission manager starts it
([interface](../../contracts/api/app-bridge.md#missions)); without an order the motion gate stays shut. For a trial without gate
and mission manager, with `order_topic: ""`, for a place 1.3 m ahead of the robot:

```sh
ros2 action send_goal /table_approach nav2_msgs/action/DockRobot \
  "{use_dock_id: false, navigate_to_staging_pose: false, dock_type: rechts, dock_pose: {header: {frame_id: base_footprint}, pose: {position: {x: 1.3}}}}"
ros2 action send_goal /table_leave nav2_msgs/action/UndockRobot "{max_undocking_time: 90.0}"
```

Checked in simulation from 2026-12-24 to 27, never on the robot. Kitchen table of `zuhause_2` between wall and fridge, the real
programs, Nav2, and the whole protection; `tools/lidar_study/tischfahrt.py` plays the mission manager. All but the first and the
one with the switch repeated on 2026-12-26, since when it comes and goes straight:

| Drive | Stands before the edge | Then |
| --- | --- | --- |
| from the hall through the kitchen door and back, 8.5 m | 27.5 cm | away at 67 cm, Nav2 goes on |
| table for the left arm; place straight ahead | 27.6 cm; 27.6 cm on 2026-12-24 | the same |
| emergency stop while it creeps | the order ends, it stands still after the release; with a new order it leaves, comes again, 27.2 cm | the same |
| L2 silent for 5 s while it creeps | waits, goes on by itself, 27.1 cm | the same |
| the program is killed at the table | started again, still knows the table | the same |
| everything is switched off and on at the table | knows its place at once on a map with the kitchen in it, finds the table in 0.4 s, 1 mm off | straight back to 68 cm, in the hall after 81 s (2026-12-25) |
| Nav2 leaves it 67° askew | turns to the table by itself, 27.0 cm | the same |
| a chair pushed in at that very place, its back at the edge | refuses after 22 s, 94 cm before the edge: what ends there is 0.90 m high | Nav2 goes on |

At most 0.6° askew and 4.3 cm beside the line; the arm needs 25 to 30 cm, 3°, and 17 cm.

The worktop of the same kitchen, 0.92 m high, with things on it and wall cupboards above, 1.4 m from the table behind it. Here
the real mission manager gives the orders, and the arm's rule is there (2026-12-26):

| Drive | What happens |
| --- | --- |
| from the hall to the worktop, an object 13 cm behind its edge | stands 42.1 cm before the edge, 0.0° askew, after 99 s; the arm grasps it from there |
| from there to the kitchen table right behind it | back to 68 cm in 6 s, turns, stands 27.2 to 27.6 cm before the table |
| back to the worktop with the other arm, an object 19 cm behind the edge | goes closer, 36.3 and 36.7 cm: from there the arm grasps it |
| an object reported 45 cm behind the edge | says no at the first stop: "the place lies 40 cm behind the edge, the arm reaches 18 cm there"; the next order leaves and arrives |
| the way back from worktop, table, and worktop | straight: what the arm would hold over the surface moves aside by at most 0.2 cm, the robot turns by at most 0.1° |
| everything is switched on while the robot stands at the worktop | finds it in 0.5 s, straight back, in the hall after 82 s |

The wardrobe in the bedroom of the same home, given boards and two doors for this, the outer one open right beside the arm and the
inner one shut, with a box beside the object (2026-12-27). The height in the order is 4 cm wrong. The arm's own reader asks for
edge and room (`roboterarm_planning/flaeche_lesen.py`, arm repository 6b161e0):

| Drive | The arm hears | True |
| --- | --- | --- |
| right arm, board at 0.62 m, 1.12 m from its edge | edge 31.2 cm, board 0.620 m, free up to 80 cm to the left and 57 cm to the right | 30.5 cm, 0.620 m, door at 58 cm |
| left arm, board at 0.88 m, 1.09 m from its edge | edge 39.2 cm, board 0.879 m, free up to 62 cm to the left and 80 cm to the right | 39.7 cm, 0.880 m, door at 63 cm |
| left arm, kitchen table, no height in the order | edge 27.1 cm, 0.750 m, free up to 80 cm on both sides | 27.0 cm, 0.750 m, nothing there |

At most 0.6° askew. All three went straight back to 69 cm, where the arm hears the edge to within 1 cm, and on with Nav2.
`tischfahrt.py schrank` is a cupboard like the first, and from there the robot drives on into the hall. In 4 of 5 drives it did not
come away, because localization lost its trust beside the open door. Since that knows open cupboards
([decision](../../docs/decisions/2026-12-27-position-at-an-open-cupboard.md)), it came away in all of 6. There the edge was
sent as 30.7 to 31.4 cm, the board as 0.620 m, and the room as 80 cm to the left and 59 to 62 cm to the right. True were 30.6 to
31.1 cm, 0.620 m, and the door at 61 to 63 cm. In one of them the reader of the arm that HomeMy binds in (58f0805) asked, and got the same.

`tischfahrt.py daneben`: at the kitchen table somebody steps to the left of the robot, 0.69 m beside its middle. The arm's reader gets
80 cm, 43 cm while he stands there, and 80 cm as soon as he has gone.

`tischfahrt.py rund` (2026-12-29): instead of the kitchen table a round one, 66 cm wide, with a chair on either side, and the object
30 degrees beside its front. Nav2 leaves the robot 95 cm before the edge and 14 cm beside the line. It turns a little, goes straight on,
and stands 27.8 cm before the edge. The arm hears 28.0 cm, turned by 0, nearest 42 cm to the left. Straight back to 68 cm, and on with Nav2.
`rund_noch` puts the object on the other side, 28 degrees beside the middle of the table, and gives the same order twice, as when the
arm did not get it. Nav2 brings the robot back to its start, and the second time the middle lies 5 degrees beside the object.

**With something in the hand** (2026-12-29): the order `bring` of the mission manager, with the stand-in of the arm repository (87ccaee)
that moves the arm and the arm's own reader listening at the table. `tools/fahrsimulation/fahrt.py raum --l2 --zuhause zuhause_2`:

| Drive | Takes it from | Puts it down from | The arm hears there | All of it |
| --- | --- | --- | --- | --- |
| mug from the kitchen table to the desk | 27.1 cm | 40.4 cm before the edge, 0.1° askew | not listened to | 15.4 m in 381 s |
| bottle from the desk to the kitchen table | 27.6 cm | 41.8 cm, 0.5° | after 2.7 s: edge 42.2 cm, turned by 0.1°, 0.750 m high, free up to 80 cm on both sides and 22 cm behind the shoulders | 16.2 m in 384 s |

`tischfahrt.py hilfe` and `hilfe_…` (2026-12-28): the guide `python3 -m homemy_l2 fahrt tisch` in a terminal at the same table and
cupboard. A played person reads it, types, measures as with a tape, sets a goal in the app, and disturbs:

| Drive | Result |
| --- | --- |
| dummy and table, straight and from 20 cm beside and 15° askew, 14 arrivals | by the tape 26.9 to 27.6 cm from the shoulder to the edge, wanted 28 cm, at most 0.3° askew; back straight to 67.3 to 67.8 cm, at most 0.5 cm aside |
| that round table, twice, measured to a lath held against it (2026-12-29) | 26.7 and 27.2 cm |
| Enter while it creeps | stands after 0.5 s; the next order goes back first |
| from the dummy to a goal that the person has just set in the app, 80 cm before the table | stands 67 cm before it after 35 s, near enough to start |
| a place 45 cm behind the edge | says no at the first stop |
| network cable off for 3.5 s | stands, and goes on by itself 5 s after the cable is back |
| emergency stop, as a button and as the switch of the prototype, which only takes the power from the motors | ends the order, the robot does not move for 10 s after the release, and a new order brings it to the table |
| wardrobe with an open door, to a goal from the app in front of it | arrives, comes away, and drives on to the kitchen, four of four. When the place for the arm lay beyond the open door it said no. Switched on 1.1 m before the open wardrobe it did not find its place on the map within 120 s |
| nobody near for 3 minutes, then somebody at four places | no false alarm; noticed at all four, and free again after 1 to 2 s, once after 62 s |

80 calculated approaches to worktops and chests from 0.80 to 0.92 m: [series](../../tools/lidar_study/results/tischanfahrt.md#küchenzeile-und-kommode).
40 to shelves and 40 to cupboards with an open door: [series](../../tools/lidar_study/results/tischanfahrt.md#regale-und-schränke).
73 to all of these to put something down: [series](../../tools/lidar_study/results/tischanfahrt.md#etwas-abstellen).
The nodes on their own: `test_table_node.py`, `test_edge_node.py`, `test_approach.py`, `test_edge.py`, `test_space.py`,
`test_newcomers.py`.

## Navigation and protection

Speed governor, stop zones, stop latch and how the robot helps itself: [`PROTECTION.md`](PROTECTION.md).

## Use

```sh
cd src/homemy_l2
python3 -m pytest -q test
python3 -m homemy_l2 kuenstlich --tisch 0.6            # table edge 0.6 m ahead of the robot centre
python3 -m homemy_l2 kuenstlich --abgezogen 5-8        # cable off from second 5 to 8
python3 -m homemy_l2 pruefen                           # check a real L2 and its connection; driver off
python3 -m homemy_l2 einmessen --wand 0.80             # measure the mount, wall 0.80 m ahead of the base; driver off
python3 -m homemy_l2 messen bericht                    # results of stage D2 and what is missing; see INBETRIEBNAHME.md
python3 -m homemy_l2 fehler                            # stage D3: force faults, motors without power; needs ROS 2, starts the programs itself
python3 -m homemy_l2 fahrt bremse                      # stage D4: measure the brake while somebody drives by hand; needs ROS 2, only listens
python3 -m homemy_l2 fahrt hindernisse                 # stage D4: a person drives towards obstacles, the protection stops the robot; motors on
python3 -m homemy_l2 fahrt tisch                       # after D5: the first drives to tables, each after a "ja"; the robot's software runs, motors on
python3 -m homemy_l2 modus                             # read the work mode of a real L2; driver off
```

Connecting a real L2: [`ANSCHLUSS.md`](../../hardware/l2-mount/ANSCHLUSS.md). Commissioning, step by step: [`INBETRIEBNAHME.md`](../../hardware/l2-mount/INBETRIEBNAHME.md).

After `colcon build` (Ubuntu 24.04, ROS 2 Jazzy):

```sh
ros2 launch homemy_l2 l2.launch.py sim:=true arms:=false   # synthetic L2, robot without arms
ros2 launch homemy_l2 l2.launch.py                         # real L2 and both arms (roboterarm_description)
ros2 service call /stop_latch/release std_srvs/srv/Trigger # with protection:=true
```

Values of one robot, such as other network addresses or `self_release_after: 0.0` of the stop latch, so that only a person opens it,
stand in its local file, `~/.config/homemy/robot_local.yaml` or the one with which the whole robot is started
(`robot_params_file`): a section per program, `l2_driver`, `l2_filter`, `table_edge`, `collision_monitor`, `stop_latch`,
`table_approach`. The log names the file. A simulated L2 does not read it.

The tests of the nodes are skipped where ROS 2 is not sourced, those with Nav2 where it is missing.

Measured on 2026-12-22 with the synthetic L2 on one 2.1 GHz Xeon core: 8.6 clouds/s with about
6700 points, 250 IMU messages/s, 16 % of the core. In 10 s, the oldest point of a cloud was at
most 125 ms old on arrival at a subscriber. The filter adds 14 % of the core, 27 % with 100 Hz joint states of
both arms, and 18 ms; its obstacles are then at most 150 ms old. This was before it remembered
obstacles: now it needs 31 ms per cloud on one core here, seldom more than 42 (2026-12-28, Ubuntu's numpy 1.26, recorded in a
corridor, a door, a room, and at a table), and one arrives every 115 ms. In a hall 70 cm wide with furniture beside the arms it is 39
(54 until 2026-12-29). A newer numpy takes a quarter less.

The household scenes and the robot model of the mounting study are available through
[`tools/lidar_study/kuenstlicher_l2.py`](../../tools/lidar_study/README.md).

## Virtual test drives

[`testfahrten.py`](../../tools/lidar_study/testfahrten.py) lets a virtual robot drive at household
obstacles, with and without a bottle in the hand, and measures the gap. Stream, filter, zones and
latch are the real code. The stand-in for Nav2's monitor stops within 2.5 cm of the real one
(`test_nav2.py`). After every change of the protection, run `testfahrten.py zufall` too: random obstacles and commands find what
nobody thought of. Results: [`testfahrten.md`](../../tools/lidar_study/results/testfahrten.md).

For a larger simulation, such as MuJoCo with the STEP model and whole homes:

| Needed there | Connection |
| --- | --- |
| What the L2 sees | any object with `cast(origins, directions)`, giving distances (inf: nothing hit) in `base_footprint`, as scene of `SimulatedL2`; without the shapes of the L2 itself |
| Robot turning | set `SimulatedL2.turning` (rad/s), otherwise the clouds smear |
| Sending | `server.py` over UDP to the real driver, or `Stream.feed()` without ROS |
| Joint, lift and gripper states, TF `odom` to `base_footprint` | from the simulation, as listed above |
| Motion | obey `cmd_vel_protected`; the planner sends to `cmd_vel_smoothed` |
| Communication | set `FASTDDS_BUILTIN_TRANSPORTS=UDPv4?sockets_size=4MB` for all programs, see [`PROTECTION.md`](PROTECTION.md) |

## What the synthetic L2 is based on

Packet layout, checksum, calibration values, sample counts and rates were checked against a
public recording of one real L2 (test fixture of [openl2](https://github.com/exoad/openl2),
AGPL, not copied into this repository). In that recording:

- the head turns at 4.36 Hz, not at the specified 5.55 Hz; `--kopf-hz` changes it;
- the internal clock runs at half speed;
- the scan point lies 44.5 mm above the mounting face.

Assumed, not measured: 1 cm range noise, half of the rays right beside every edge ending in the air (`edges`, as bad as it can be),
the warm-up sending IMU but no points, silence in standby, and the answers to commands beyond the two recorded ones. Not modelled:
glass, mirrors, black surfaces, crosstalk and the small gap on the axis.

The package license field says "All rights reserved" because the repository has no license
file yet.
