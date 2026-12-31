# HomeMy Power Management Unit (PMU) Verification Plan

Status: Revision-A bring-up and Revision-B production evidence plan; no hardware tests have been performed.  
Date: 2026-09-10.

## Purpose

This plan is the verification counterpart to `ASTRA_PCB_HANDOFF.md` and `requirements.yaml`. Revision A exists specifically to break the measurement/design dependency: V0 calculations and reviews gate its prototype order; V1-V6 measurements made with Revision A gate only the later Revision-B production design. Passing ERC/DRC alone is insufficient for either gate. Every test result must record board revision, schematic commit, firmware commit, equipment, setup, ambient temperature, raw data location, pass/fail result, and approver.

Real actuators remain disconnected or independently inhibited until a person present at the robot explicitly authorizes the bounded test. Start with simulation, circuit analysis, current-limited supplies, and passive loads.

## Evidence levels

| Level | Permitted setup | Purpose |
| --- | --- | --- |
| V0 | calculations, datasheets, SPICE, ERC/DRC | complete and review the Rev-A prototype before ordering |
| V1 | unpowered Rev-A PCB inspection and continuity | assembly and isolation checks |
| V2 | current-limited bench supply, no battery, no motors | controller and protection bring-up |
| V3 | battery simulator or protected battery, passive/electronic loads | current, inrush, thermal, and chopper tests |
| V4 | connected converters and Linux, motion gate physically inhibited | lifecycle and load validation |
| V5 | supervised single-actuator tests | bounded transient and regeneration evidence |
| V6 | supervised integrated robot tests | final coordination and duty-cycle evidence |

No level may be skipped during physical bring-up because a lower-level test appears likely to pass. Measurements unavailable before hardware shall be recorded as Revision-B validation items, not used as a reason to leave Revision A incomplete.

## V0: Revision-A design review before ordering

### Schematic and component evidence

- Cross-reference every ID in `requirements.yaml` to a schematic sheet, part, net, test point, calculation, documented Revision-A assumption, or Revision-B measurement.
- Check controller absolute maximum ratings for battery hot-plug, chopper operation, cable inductance, gate transients, reverse polarity, and ground offsets.
- Verify exact packages, pin numbers, exposed pads, thermal vias, no-connect pins, default pull states, and power sequencing from manufacturer datasheets.
- Verify every fault/enable line has a defined state while the ESP32 is unpowered, resetting, booting, or disconnected.
- Prove that the motion gate defaults off independently of firmware.
- Prove that an open, unpowered, or disconnected external motion-inhibit input keeps the motion gate off.
- Prove that the wake latch can start from the unpowered state and cannot automatically restart after a latched fault or battery reconnection.
- Verify I2C/CAN/ADC logic levels and that no signal back-powers an unpowered domain.
- Verify that the chopper analogue control remains powered from the isolated motor-side energy after main/motion switch opening.

### Electrical calculations

Status per item for Rev A5: `rev-a5-layout-280x260/nachweise/V0_RECHNUNGEN.md`.

- Calculate main and motion MOSFET conduction, switching/turn-off, pulse, SOA, and thermal behavior with maximum hot RDS(on), not typical room-temperature values.
- Include 25 A, 45 A, 50 A, 60 A, 100/120 A short transient, and 150 A for 1-3 s where the stage can experience it.
- Calculate paralleled-FET gate charge, drive time, individual gate resistors, current sharing, and layout imbalance sensitivity.
- Calculate both shunts at DC and pulse conditions, including terminal/PCB heating and sense error from copper and input-filter bias/leakage.
- Run a worst-case tolerance analysis for undervoltage, overvoltage, overcurrent, short circuit, chopper thresholds, hysteresis, and ADC divider limits.
- Plot coordination among motor limits, software actions, TPS48110 trip, LM74930 trip, 60 A fuse curve, and BMS behavior.
- Demonstrate a realizable TPS48110 timing solution; do not accept an impractically large/leakage-sensitive timing capacitor.
- Calculate conservative, adjustable Revision-A PC and 5 V TPS26631 limits, startup blanking, thermal foldback, and retry/latch behavior from the documented provisional load envelopes. Validate and, if necessary, revise them after measuring the selected converters.
- Calculate a conservative Revision-A chopper envelope from bounded kinetic and gravitational assumptions, not only resistor nameplate power. Replace this estimate with measured energy before Revision-B release.
- Check CAN termination, stub length, common-mode range, ESD current path, and shield/chassis connection.

### Layout review

- Confirm fabricator-approved four-layer stack-up and current-carrying copper/busbar construction.
- Review high-current loop area, FET symmetry, shunt Kelvin paths, star return, creepage/clearance, via current/thermal density, connector temperature rise, and chassis heat flow.
- Review separation of chopper/gate-drive nodes from INA228, ESP32 ADC, CAN, oscillator, antenna, and Power-button nets.
- Confirm all required test points remain accessible after assembly and installation.
- Confirm the ESP32 antenna keep-out against enclosure metal, busbars, battery, and harnesses.
- Obtain project-owner review of the Revision-A schematic, BOM, layout, calculations, and assumptions list before ordering; a second qualified review is strongly preferred.

**Rev A5:** V1 to V3 are carried out with [PRUEFSTAND_ANLEITUNG.md](rev-a5-layout-280x260/PRUEFSTAND_ANLEITUNG.md) (stages 0–5) and [Teil 2](rev-a5-layout-280x260/PRUEFSTAND_ANLEITUNG_TEIL2.md) (stages 6–10); contacts and target values are in [MESSLISTE.md](rev-a5-layout-280x260/MESSLISTE.md), recurring checks in [WARTUNG.md](rev-a5-layout-280x260/WARTUNG.md).

## V1: incoming PCB and unpowered assembly

- Photograph and identify board revision, assembly revision, shunts, MOSFETs, controllers, connectors, polarity markings, and fuse interface.
- Inspect polarity, solder voiding, exposed pads, press-fit/stud installation, busbars, isolation slots, and thermal-interface material.
- Measure resistance/continuity for every power path with converters and loads disconnected.
- Confirm no short between positive buses, returns, shield/chassis, gates, sense lines, and logic rails.
- Verify Kelvin sense traces terminate only at dedicated shunt terminals.
- Verify motion enable is electrically inactive with the ESP32/module absent.
- Check programmed resistor values independently against the calculation sheet.

## V2: current-limited motorless bring-up

Use a current-limited supply with an explicit energy limit. Start below nominal battery voltage and at a current insufficient to damage the board.

1. Verify off-state current and that ESP32, LED, Linux branches, and motion bus are off.
2. Exercise the Power button and observe the hardware wake interval before fitting/enabling the ESP32.
3. Verify 5 V and 3.3 V sequencing, brownout behavior, reset behavior, and hold transfer.
4. Verify short press produces only a shutdown request.
5. Verify the hardware long-press fallback with no firmware response.
6. Verify power removal and reconnection do not cause automatic restart.
7. Verify every fault input closes the motion gate and latches as designed.
8. Open and disconnect the hardware motion-inhibit input and verify that motion power cannot enable.
9. Verify CAN transmit/receive and termination selection using a controlled bus fixture.
10. Verify LED states with a short test strip; software brightness is not credited as overcurrent protection.

## V3: measurement, eFuse, switch, and chopper tests

### INA228 and shunts

- Calibrate voltage, signed current, power, energy, and charge at zero and at multiple positive/negative current points.
- Compare against a traceable reference at approximately 1 A, 5 A, 25 A, 45 A, and the highest safe bench point.
- Measure offset after thermal soak and after high-current pulses.
- Inject sense-open/sense-short faults where safe and verify diagnostic behavior.

### Main and motion switches

- Measure path resistance and temperature distribution across every parallel MOSFET.
- Capture gate, drain-source voltage, shunt voltage, supply voltage, and fault outputs during enable, disable, overload, and short tests.
- Validate UV/OV thresholds on rising and falling voltage, including delay and hysteresis.
- Validate overcurrent and short thresholds with worst-case resistor tolerances.
- Verify hard trips latch and require the intended deliberate reset.
- Verify motion faults do not require the external main fuse to open.
- Increase load only after each lower-current result passes and is reviewed.
- Until the temperature rise at 20, 30, 40 and 50 A has been measured in the enclosure, plan with at most 35 A continuous. The board sensors read 8 to 17 K (calculated) below the hottest point; take the real difference from this measurement. Between 50 A and the motion overcurrent threshold (Rev A4: 58–66 A) only the sensors and the firmware protect the board from overheating; Q11 acts too late and does not count.

### Inrush and no-precharge decision

- Test with the final external 12 V, 24 V, and 5 V converters and representative output capacitance.
- Capture peak current, duration, battery/simulator sag, gate waveform, connector behavior, and FET temperature.
- Repeat the starts at 35 V, 36 V, and 42 V and across expected temperature extremes, then lower the voltage to 31.0 V while running. Below about 33.7 V the main switch may not close, and the firmware refuses a start below 33.5 V.
- Keep the no-precharge decision only if all limits and reliable starts pass with margin.

### Brake chopper

- Use a controlled regenerative-energy emulator or programmable source before any motor test.
- Verify off/on thresholds, hysteresis, analogue independence from ESP32, status output, overtemperature response, and hardware motion-off at the upper threshold.
- Capture resistor current sharing and both resistor temperatures.
- Apply the calculated worst approved pulse and repetition pattern; remain below manufacturer pulse curves and chassis temperature limits.
- Test chopper open, MOSFET/gate stuck off, and a controlled stuck-on simulation.
- Verify a chopper fault cannot drive current into the battery.
- Treat conduction of D60 during normal chopper cycling as a failure. D61 at the drain of Q40 conducts briefly at every turn-off; accept at most 25 K above ambient after 60 s with 5 A. Above 85 V at the drain increase R320.
- D2, D60 and D61 have 43 V stand-off, the switch-on threshold of the chopper: record the current of system and motion bus at 46 V. Operation is limited to 0 °C and above. Do not raise the chopper or 46 V thresholds without selecting these diodes anew.

### Small branches and external converters

- Characterize the PC converter and 5 V converter alone on a bench supply at 27.5 V, 36 V, and 42 V.
- Measure efficiency, startup current, current limit, short response, thermal equilibrium, output ripple, input transients, and recovery.
- Demonstrate the PC eFuse allows normal startup while protecting its harness. Show 4.8 A at `J9` for 30 min at 31.5 V without a trip (reserve for 130 W at 12 V, owner 2026-12-31). Confirm the processor limit separately in Linux/BIOS; do not infer it from the eFuse setting.
- Demonstrate the 5 V converter supports the maximum physical LED/logic load without relying on a software current limit.
- Characterize the 24 V lift converter (Victron Orion-Tr 48/24-5A since 2026-12-26, set to 23.5 V) with two electronic loads: 4 A continuous, 6 A for 10 s, short circuit once. The J8 input current stays below 12 A.
- The PC converter is a Victron Orion-Tr 48/12-9 (110 W) since 2026-12-31 (before: an unbranded module). Before it or the lift converter is connected to the PMU, record on a current-limited bench supply, without motors:
  - input withstand at the highest system voltage with margin: PC converter 51 V (eFuse overvoltage trip up to 50.6 V), lift converter 47 V (motion hardware stop up to 46.3 V), each for at least 10 minutes with the planned load;
  - input turn-on and turn-off thresholds, and the delay from input applied to output in regulation with the real load connected (replaces EW-03 for the PC converter: it takes power no earlier than 150 ms after the input is applied and has at most 1000 µF at its input, or it has at most 470 µF and takes at most 5 W during the first 150 ms; otherwise U3 latches off while starting);
  - no-load input current at 27.5 V, 36 V and 42 V (needed for the firmware quiescent-current check);
  - output overshoot at start and at load release;
  - resistance between input minus and output minus: both converters above 1 MΩ, otherwise do not install;
  - the lift branch has no fuse (owner decision 2026-12-16, residual risk accepted): the converter limits an overload, not a short circuit in J8 or in the 1.0 mm² input wire.

## V4: Linux lifecycle with motion inhibited

- Boot basic Ubuntu and repeat the existing approximately 25 W battery-side baseline measurement.
- Run the intended ROS nodes, sensors, logging, CAN/RS485 adapters, and realistic CPU load.
- Configure and verify the processor limit (45 W with the 110 W converter) using BIOS/RAPL or the final Linux mechanism; computer and L2 together stay below 85 W at 12 V with the 110 W converter.
- Verify `homemy.target` boots without a GUI/login and `graphical.target` remains available for development.
- Verify heartbeat, power telemetry, dashboard, logs, button events, and every LED lifecycle state.
- Verify a short press closes the motion gate, logs final state, shuts Linux down, and only then releases main self-hold.
- Verify failed boot, lost heartbeat, frozen user space, lost CAN, and missing shutdown acknowledgement.
- Verify hard hardware trips protect the battery even if Linux and ESP32 software are non-responsive.

## V5: bounded actuator evidence

- With pulsed motor current watch whether MOTION_TEMP_FLT_N responds briefly: ground shift between Q11 and U2 counts with 4.2 K per millivolt if it changes between the two measurements of U2.
- Record the battery temperature at 10, 25 and 45 A.
- Before each test series confirm that the LED strip lights up: its cable limiter latches off after a short circuit and the PMU does not notice.
- Log the INA228 current during every braking: at most 3 As into the battery per braking (BAT-003, owner decision 2026-12-23).

Requires an attending person's explicit authorization, physical restraints/stands, a tested emergency stop at J22 within reach and the battery connection within reach (owner decision 2026-12-23: no separate switch), cleared workspace, and a written single-test limit.

- Test one ESS23 drive channel at a time, then the pair, while capturing supply current and regenerative bus voltage.
- Test one ESS17 lift at a time without payload, then both, while capturing 24 V output overshoot during commanded lowering/deceleration and forced stop.
- Decide whether the DNP local 24 V clamp becomes necessary from the measured output.
- Test one RobStride joint at a time with conservative torque/speed limits; measure battery and arm-branch current.
- Build an enforceable per-arm current envelope and validate the selected connector/contact/wire temperature.
- Characterize stop/deceleration settings that limit regeneration without weakening commanded stop behavior.

## V6: integrated coordination

- Exercise representative simultaneous drive, lift, arm, compute, sensor, and LED loads while keeping normal battery current no greater than 45 A.
- Demonstrate warn/derate above 45 A, immediate motion stop above 50 A for 2 s (the arms may drop; the 5 s mean above 50 A stops as planned), and independent hardware protection without opening the 60 A fuse during expected recoverable faults.
- Test low-battery warning, task rejection, controlled shutdown, hardware undervoltage latch, and deliberate restart after voltage recovery.
- Verify the full CAN traffic target at 1 Mbit/s and 100 Hz joint updates remains below 50 percent measured utilization with adequate error margin.
- Measure worst-case enclosure and chassis temperatures at the approved duty cycle and ambient range.
- Repeat regenerative scenarios using the maximum approved simultaneous axes and payload.
- Confirm no protection recovery automatically grants motion.

## Release records

### Revision-A prototype order record

The Revision-A fabrication package may be ordered after all of the following are recorded:

- every `REV_A_DESIGN` requirement has an exact circuit/part/footprint or a documented safe alternative;
- every `REV_A_ASSUMPTION` has a conservative value, adjustment method, test point, and linked Revision-B measurement;
- all `REV_A_ENERGIZATION_GATE` items are either closed or explicitly labelled as required before battery power;
- schematic, BOM, layout, calculations, and assumption record have project-owner review;
- ERC/DRC and manufacturing-rule reports have no unreviewed exclusions;
- initial bring-up procedure uses a current-limited supply, disconnected actuators, and an accessible service disconnect.

This record authorizes only a functional engineering prototype. It is not a claim of product safety, production readiness, or unrestricted actuator operation.

### Revision-B production record

Production release additionally requires:

- all `rev_b_production_validation_gates` from `requirements.yaml` closed;
- reproducible calculation files updated with measured values;
- oscilloscope captures and thermal images for inrush, trips, switching, regeneration, and chopper tests;
- calibrated INA228 results and converter reports;
- connector/harness temperature and pull/retention evidence;
- firmware/Linux versions and fault-injection results;
- final mechanics, motion-safety architecture, deviations, residual risks, and rollback instructions.

Until the Revision-B record exists, Revision A remains a prototype for controlled motorless or explicitly supervised tests.
