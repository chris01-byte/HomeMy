# The Charging Station Feeds the Computer and Charges the Battery Separately

Status: accepted (owner, 2027-01-01, to the concept in `hardware/charging-station/README.md`, state bafa5da: "arbeitet das Konzept nach der Ladestation aus").

## Context

HomeMy stays switched on at the station ([on while charging](2027-01-01-on-while-charging.md)). A computer that runs from the battery there uses it up again and again after every charge. The supplier of the battery allows only the supplied 42 V, 2 A charger and says nothing about charging and discharging at once.

## Decision

1. **Two supplies in the station.** The supplied charger only charges the battery. A second, bought 24 V supply feeds computer, sensors, power board logic and light strip through an isolated converter in the robot.
2. **The change-over sits at the inputs of the converters**, with diodes: whichever side has the higher voltage supplies. 43.0 V from the station, at most 42 V from the battery.
3. **Four contact strips** at the front of the base (battery plus, supply plus, charge minus, recognition), spring contacts in the station.
4. **No melting fuse.** Two independent blocks against current from the battery sit at its charge port, and a second, independent switch-off at about 42.6 V.
5. The robot can end charging by itself at any time.

Not selected: one 5 A charger for everything (cheaper, needs two promises from the supplier and wears the battery while the robot waits), a bought docking connector (too tall for the base, needs ±0.5 mm), contacts in the floor, charging without contacts.

## Evidence

- Calculated: `hardware/charging-station/rechnung`. The session for the power board has checked the connection to board A5 by calculation: no change of the board.
- The supplied charger has double or reinforced insulation (owner, 2027-01-01, from its label), so its output is not tied to protective earth.

## Impact

- Supersedes in [2026-12-06](2026-12-06-autonomous-charging-and-charge-detection.md): the sensor Pololu 5240, and that only the station ends charging. The station still switches the charger off; the robot tells it when.
- `hardware/charging-station`, `contracts/hardware/charging-station.md`, `src/homemy_docking`. Firmware of the power board: new limits for the sensor and three new checks, by its own session.

## Validation

None on hardware.

## Risks and Rollback

- The few centimetres between the charge port and the two blocks are protected by the battery alone. Whether its charge port has a fuse inside is not known.
- Rollback: charge as before, with the supplied charger at the battery, robot switched off. The diodes at the converters may stay, the robot runs on the battery with them.
