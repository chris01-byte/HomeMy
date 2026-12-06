# Stromlaufplan PMU Rev A2

[HomeMy_PMU_RevA2_Stromlaufplan.pdf](HomeMy_PMU_RevA2_Stromlaufplan.pdf) ist der vollständige Schaltplan der aktuellen Platine, 16 Seiten im Format A2, aus dem KiCad-Projekt `../kicad/` exportiert am 2026-12-06. Die Schaltung ist identisch mit Rev A; Schriftfeld und Hinweistexte (Datum 2026-09-10, Verweis auf `release.json`) stammen noch von dort.

## So liest man ihn

- Die Blätter sind **nicht durch Linien verbunden, sondern über Netznamen**. Jede Fahne mit demselben Namen (z. B. `MOTION_BUS_P`) ist dieselbe elektrische Verbindung, auch über Seiten hinweg. Seite 1 zeigt deshalb nur leere Kästen der Unterblätter.
- Welche Bauteilanschlüsse an einem Netz hängen, steht in `../../reviews/2026-11-16-rev-a2-gegenpruefung/daten/netzliste/nets.txt` (eine Zeile je Netz).
- Bauteilwerte und Hersteller-Teilenummern stehen in der Stückliste `../manufacturing/REV_A_BOM.csv`.

## Seiten

| Seite | Blatt | Inhalt |
|---|---|---|
| 1 | Übersicht | Kästen aller Unterblätter, Kurzbeschreibung des Leistungspfads |
| 2 | 02_main_switch_lm74930 | Hauptschalter: Shunt RSH1, Q1–Q6, LM74930 (U1), Schutzdiode D1/D2, Schwellen |
| 3 | 03_motion_gate_tps48110 | Motion-Gate: Shunt RSH2, Q7–Q10, TPS48110 (U2), Unterspannungs-Latch U5 |
| 4–5 | 04_brake_chopper_p1/p2 | Analoger Bremschopper: Q40, Komparator U32, Treiber U33, Optokoppler, NTC |
| 6 | 05_pc_and_5v_efuses | eFuses U3 (PC-Wandler) und U4 (5-V-Wandler) |
| 7–8 | 06a_aon_wake_p1/p2 | Always-on-Versorgung, Ein/Aus-Taster, Startfenster, Hauptfehler-Latch |
| 9 | 06b_motion_latches | Motion-Freigabe-Latch, Watchdog, Freigabeeingang J22 |
| 10–11 | 06c_esp32_p1/p2 | ESP32-S3, 3,3-V-Regler, Messteiler, Analogschalter |
| 12 | 07_ina228_analog | Strom-/Spannungsmessung INA228, Temperaturfühler |
| 13 | 08_can_led_io | CAN-Transceiver, LED-Streifen-Treiber |
| 14 | 09_connectors_testpoints | Alle Anschlüsse J1–J18 |
| 15–16 | 09b_star_and_measurements_p1/p2 | Sternpunkt-Brücken NT1–NT10, Schienenkontakte BC1–BC15, Testpunkte |

## Leistungspfad und Anschlüsse

```mermaid
flowchart LR
    BAT["Akku 36 V<br/>+ externe 60-A-Sicherung"] -->|J1 / J2| SH1["RSH1 Shunt<br/>INA228"]
    SH1 --> HS["Hauptschalter<br/>LM74930, Q1–Q6"]
    HS --> SYS["SYS_BUS_P"]
    SYS --> EPC["eFuse U3"] -->|J9| PC["PC-Wandler 12 V<br/>(extern)"]
    SYS --> E5["eFuse U4"] -->|J10| W5["5-V-Wandler<br/>(extern)"] -->|J11| LOG["Logik, ESP32,<br/>LED-Streifen J18"]
    SYS --> SH2["RSH2 Shunt"] --> MG["Motion-Gate<br/>TPS48110, Q7–Q10"]
    MG --> MOT["MOTION_BUS_P"]
    MOT -->|J3 / J4| AL["linker Arm<br/>RobStride"]
    MOT -->|J5 / J6| AR["rechter Arm<br/>RobStride"]
    MOT -->|J7| DR["2 × ESS23<br/>Fahrantrieb"]
    MOT -->|J8| LW["24-V-Lift-Wandler<br/>(extern)"] --> ESS17["2 × ESS17<br/>Armhub"]
    MOT -->|J12| CH["Bremschopper<br/>Widerstandsbank"]
```

| Anschluss | Pin 1 | Pin 2 (bzw. 2/3) | Zweck |
|---|---|---|---|
| J1 | `BATT_FUSED_P` | — | Akku plus (nach externer Sicherung) |
| J2 | `BATT_N` | — | Akku minus |
| J3 / J4 | `MOTION_BUS_P` / `ARM_L_N` | — | linker Arm plus / minus |
| J5 / J6 | `MOTION_BUS_P` / `ARM_R_N` | — | rechter Arm plus / minus |
| J7 | `MOTION_BUS_P` | `DRIVE_N` | zwei ESS23 Fahrantrieb |
| J8 | `MOTION_BUS_P` | `LIFT_N` | Eingang 24-V-Lift-Wandler |
| J9 | `PC_BUCK_IN_P` | `PC_N` | Eingang PC-Wandler |
| J10 | `LOGIC_BUCK_IN_P` | `LOGIC_BUCK_N` | Eingang 5-V-Wandler |
| J11 | `V5V` | `LOGIC_5V_N` | Ausgang 5-V-Wandler zurück zur Platine |
| J12 | `MOTION_BUS_P` | `CHOP_DRAIN` | Bremswiderstände (beide Pins führen Spannung) |
| J13 (unbestückt) | `LIFT_24V_SAMPLE` | `LIFT_24V_N` | Messabgriff 24-V-Ausgang |
| J14 / J15 | `CHOP_NTC` / `CHOP_TEMP_ADC` | `CHOP_GND` / `LOGIC_GND` | Temperaturfühler Bremswiderstand |
| J16 / J17 | CAN_H, CAN_L, LOGIC_GND, CHASSIS | — | CAN ein / aus |
| J18 | `V5V` | `LED_DATA_OUT`, `LOGIC_5V_N` | LED-Streifen |
| J20 | `PB_CONNECTOR` | `LOGIC_GND` | Ein/Aus-Taster |
| J21 | ESP32 UART/BOOT/EN | — | Programmierung |
| J22 | `V3V3` | `MOTION_PERMIT_CONNECTOR`, `LOGIC_GND` | Hardware-Freigabe Motion |
| J23 | I2C_SDA, I2C_SCL, LOGIC_GND | — | I²C-Service |

Alle Minus-Leitungen (`ARM_L_N`, `DRIVE_N`, `LIFT_N` usw.) laufen getrennt bis zu den Sternpunkt-Brücken NT1–NT9 und treffen dort auf `BATT_N`.

## Neu erzeugen

Nach jeder Schaltplanänderung (KiCad 10):

```bash
kicad-cli sch export pdf --black-and-white -o HomeMy_PMU_RevA2_Stromlaufplan.pdf ../kicad/HomeMy_PMU_RevA.kicad_sch
```
