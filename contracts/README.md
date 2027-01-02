# Contracts

Contracts define boundaries before package code is accepted. They are the compatibility layer between HomeMy subsystems and between HomeMy and imported capabilities.

## Active Contracts

- [System lifecycle](ros/system-lifecycle.md): developer and customer modes, systemd supervision, states, fault reporting, and shutdown.
- [Customer power-on](hardware/customer-power-on.md): physical startup, controlled shutdown, and the independent safety boundary before Linux.
- [ESS23-RS drivebase commissioning](hardware/drivebase-commissioning.md): non-moving startup, chassis measurement, and H0-H5 drivebase evidence.
- [STL-27L LiDAR commissioning](hardware/lidar-commissioning.md): sensor-only startup, new mount validation, scan normalization, and L0-L6 evidence.
- [Obstacle protection](hardware/obstacle-protection.md): STL-27L primary 2D coverage, local OAK-D-S2 depth complement, fail-closed behavior, and O0-O5 evidence without external AI.
- [Navigation geometry and safety commissioning](hardware/navigation-commissioning.md): HomeMy footprint, movement gate, and N0-N5 navigation evidence without VL53.
- [PMU CAN interface](hardware/pmu-can-interface.md) (proposed): Linux–PMU messages, parameters ([table](hardware/pmu-parameters.yaml)), events ([codes](hardware/pmu-events.yaml)), firmware update over CAN; [data recorder](hardware/pmu-recorder.md), [charging and state of charge](hardware/pmu-battery.md), [firmware update](hardware/pmu-update.md); Linux side: [PMU service and ROS 2 interface](ros/pmu-linux.md), [lifecycle manager](ros/lifecycle-manager.md).
- [Charging station](hardware/charging-station.md) (proposed): contacts, voltages, recognition, sequence of station and robot, docking actions.
- [Motion control](ros/motion-control.md) (proposed): when drives may move, setup after every stop, current and torque limits, supervision, answers to the requests of the PMU.
- [PMU behavior](hardware/pmu-behavior.md) (proposed): shutdown and update sequence, threshold checks, stops, conditions for enabling motion, LED state, failure behavior.
- [Arms hold while the base is locked](hardware/pmu-arms-hold.md) (PMU side built, off as delivered): the power stays on when the computer fails while wheels and lift stand; handshake, times, way back.
- [Gripper force feedback](hardware/gripper-force-feedback.md): sensorless grasp check and grip-force estimate for the XL330 gripper, safe defaults, and G0-G5 evidence.
- [External AI health](api/ai-server-health.md): bounded remote health checks, READY_LIMITED behavior, and customer-visible AI outage handling.
- [Localization](ros/localization.md) (proposed): whether the position is trusted, and whether the robot was moved while nobody counted its wheels.
- [Edges on the floor](ros/floor-edges.md) (proposed): what the drive wheels have climbed, before the casters get there.
- [Table approach](ros/table-approach.md) (proposed): to the place at a table where an arm can work, and away again.
- [App bridge](api/app-bridge.md): mapping-mode switch, stop request, live map, map store, and room overlay between the app and the robot.

## Contract Areas

- ros/: topics, services, actions, messages, parameters, QoS, lifecycle, and failure behavior.
- hardware/: device capabilities, frame assumptions, power, limits, interlocks, safe defaults, and commissioning.
- api/: application and external service boundaries.
- data/: durable schemas, ownership, retention, and privacy constraints.

## Contract Rule

Every contract names its owner, status, inputs, outputs, failure behavior, validation, and rollback or compatibility plan. A source implementation cannot silently define the HomeMy contract.

## Safe Default

Until a contract explicitly says otherwise, components must fail closed, use synthetic data in tests, and avoid real hardware effects.
