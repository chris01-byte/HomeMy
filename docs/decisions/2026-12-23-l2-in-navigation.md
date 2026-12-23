# Unitree L2 in Navigation: Stop Zones, Costmaps, and the Way to Doors

Status: accepted for simulation. On the robot `use_l2` stays `false` until the L2 has passed stages D0 to D4.
Date: 2026-12-23

## Context

The STL-27L sees one plane, 0.164 m above the floor. In the simulated home HomeMy drove into an open drawer at 0.5 m height: it is not on the map, and the small LiDAR looks past below it. The Unitree L2 sees it, but until now its driver, filter, and stop zones (`src/homemy_l2`) had only run in a simulation of their own, without planner, doors, and motion gate.

## Decision

`robot.launch.py use_l2:=true` adds the L2 to the complete robot. The default is `false`: as delivered nothing changes.

1. **Commands of missions** pass the protection of the L2 on their way: velocity smoother, speed governor, Nav2's collision monitor, stop latch, motion gate. The gate keeps the last word. Manual driving does not pass the L2.
2. **Both costmaps** get the layer `l2_layer` (`src/homemy_navigation/config/nav2_with_l2.yaml`). The global one needs it too, or the planner leads the robot into what the local one then stops at.
3. **`door_path`** counts what only the L2 sees on the way to a door and behind it. Doors are still measured by the STL-27L alone, which is more exact. At the edges of a lane below 0.75 m the L2 decides nothing about the path: while the robot turns, its points smear by up to 4 cm, and the path jumped.
4. **`base_footprint`** (the robot's centre) is a fixed frame on `base_link` (the axle), 9 cm behind it. The clouds stay in `base_footprint`, the costmaps turn the robot around `base_link`.
5. **Transport:** all programs use `FASTDDS_BUILTIN_TRANSPORTS=UDPv4?sockets_size=4MB` and never `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`. With LOCALHOST a program finds only the first 32 others; with the L2 there are more, and the start hung without an error.

In the simulation `sim_l2` sends the device's own packets over UDP to the unchanged driver. It looks into the same home as the physics, from where the robot really is, tilt included.

## Evidence

Simulation with the complete robot software, 35 kg, all margins as delivered:

| Drive | small LiDAR alone | with the L2 |
| --- | --- | --- |
| Hall with an open drawer, 0.88 m free beside it | hits the drawer | drives around it at the first attempt, 6 cm away at the closest |
| Home 1, four rooms, doors 0.80 to 0.90 m | 4 of 4 | 4 of 4 at the first attempt, 20 m, 8 cm away at the closest |
| Home 2, four rooms, doors 0.78 m with open leaves | not driven by itself | 4 of 4 at the first attempt, 17 m, six doors 0.6 cm beside the middle on average, 1.3 cm at worst |

- The drawer needed point 3: the straight run used to begin 0.80 m in front of the door whatever the planner knew, and led the arms into it.
- Load: the L2's programs take about 0.8 of a processor core, the filter half of it.
- When a program starved for 40 ms, the latch stopped the robot, and it went on by itself 3 s later.
- Tests: `test_sim_l2.py` (what it sees, tilt, motion), `test_l2_sim_e2e.py` (packets to motion gate: the latch holds until a person releases it, the table top is an obstacle), `test_door_path.py` and `test_door_path_node.py` (drawer, narrow doors undisturbed).

## Limits

- **Doors of 0.68 m:** between the posts HomeMy has 3 cm on each side. The L2 stops it at 2 cm and measures to about 1 cm, so it stops there even if the motion gate were allowed to go closer. Which sensor counts beside the arms in a measured door is part of the owner's open decision about the side margin.
- **Door handles** stick out about 5.5 cm at 1.05 m, exactly where the hanging arms are widest (0.31 m from the middle). The L2 sees them reliably: 2 to 7 points per cloud, none beside them. HomeMy does not evade them yet: beside a leaf in a 0.78 m door it stops 4 cm from the handle and gives up. Without the L2 nothing would stop it.
- The hanging arms send no joint states in this simulation (`l2_arms:=false`). Moving people, glass, and mirrors are missing.
- The range noise of the L2 (1 cm) is assumed. Nothing has run on the robot.

## Rollback

`use_l2:=false`, the default.
