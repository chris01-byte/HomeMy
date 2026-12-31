# Edges on the Floor

Status: proposed. Simulation only, never run on the robot.

Nobody sees a threshold of 5 mm. The casters climb it only square, and they come 24 cm behind the drive wheels ([decision](../../docs/decisions/2026-12-30-the-wheels-feel-the-threshold.md)). The drive wheels roll over the same edge first, and the gyro feels that.

| Topic | Type | Meaning |
| --- | --- | --- |
| `/homemy/floor/edge` | `geometry_msgs/PointStamped`, once per wheel, not latched | a drive wheel has just climbed an edge. `header.stamp`: when it stood right above it. `header.frame_id`: `base_link`. `point.y`: the wheel, > 0 the left one. `point.z`: how high, m |
| `/homemy/floor/feels_edges` | `std_msgs/Bool`, 2 Hz | true: it knows the zero of the gyro, and an edge would not go unnoticed. Silent or false for 2 s: nobody knows |

Publisher: `yaw_rate` (`homemy_state_estimation`), which reads the gyro anyway. It tells only what a wheel climbs forwards, from about 2.5 mm on, and nothing while the robot drives backwards. How the sensor sits: `yaw_axis`, `yaw_sign`, `forward_axis`, `forward_sign`, step I3 of the [commissioning](../hardware/imu-commissioning.md).

Reader: `door_path`. It keeps every edge in mind with the door in which it lies, for each way through, and leads the robot square over it. Where the wheels went through a door and climbed nothing, nothing has to wait for the casters. Edges outside doors, such as those of carpets, change nothing. While nobody feels, only the older rule holds: no turning on the spot in a door until the casters are through.

The messages are information, not protection: the motion gate and the L2 do not read them.

## Validation

`homemy_state_estimation/test/test_floor_edge_core.py`, `homemy_navigation/test/test_true_shape.py`, and the tilt of 77 recorded drives through 24 homes in simulation: 175 of 205 edges found, typically 6 mm beside the true place, and nine of ten within 30 mm. The missed ones are mostly soft carpets, or the robot stood with its wheels on a carpet when it was switched on.
