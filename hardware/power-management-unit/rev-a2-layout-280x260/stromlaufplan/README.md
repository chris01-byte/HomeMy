# Stromlaufplan PMU Rev A2

Hier liegen zwei Fassungen desselben Schaltplans der aktuellen Platine (Rev A2, 280 × 260 mm):

| Datei | Wofür |
|---|---|
| [HomeMy_PMU_RevA2_Stromlaufplan_lesbar.pdf](HomeMy_PMU_RevA2_Stromlaufplan_lesbar.pdf) | **Zum Lesen und Nachvollziehen.** 13 Seiten A3 quer, nach Baugruppen geordnet, Verbindungen als Linien gezeichnet. |
| [HomeMy_PMU_RevA2_Stromlaufplan.pdf](HomeMy_PMU_RevA2_Stromlaufplan.pdf) | Direkter Export aus KiCad (16 Seiten A2). Verbindungen nur über Netznamen; nur als Referenz. |

Maßgeblich bleibt das KiCad-Projekt `../kicad/`. Die lesbare Fassung wird aus dessen Netzliste geprüft: Jede gezeichnete Linie und jede Netzfahne ist automatisch gegen die KiCad-Netzliste abgeglichen. Alle 421 Bauteile erscheinen genau einmal, und alle Anschlüsse sind vollständig. Das Ergebnis steht in [pruefbericht.json](pruefbericht.json).

## Lesbare Fassung: Seiten

| Seite | Inhalt | Bauteile |
|---|---|---|
| 1 | Übersicht: Blockschaltbild des Energiepfads und der Steuerung, Inhalt, Lesehilfe | – |
| 2 | Batterieeingang und Hauptschalter (J1/J2, D1/D2, RSH1, LM74930 U1, Q1–Q6, Schwellen) | 56 |
| 3 | Motion-Gate (RSH2, TPS48110 U2, Q7–Q10, Unterspannungs-Latch) | 48 |
| 4 | Motion-Bus, Abgänge J3–J8 und J12, Bremschopper-Leistungsteil Q40 | 30 |
| 5 | Bremschopper-Steuerung (LM339B, UCC27511, Schwellen, Temperatur, Statusmeldungen) | 56 |
| 6 | eFuses für PC- und 5-V-Wandler (U3, U4) | 34 |
| 7 | Always-on-Versorgung (LT3014B) und Ein/Aus-Taster (LTC2954) | 30 |
| 8 | Startfenster, Selbsthaltung und Hauptfehler-Latch | 43 |
| 9 | Motion-Freigabe-Latch, Watchdog, Freigabeeingang J22 | 35 |
| 10 | ESP32-S3, 3,3-V-Regler, Spannungswächter, Service-UART | 19 |
| 11 | Messwerte: INA228, Busspannungsteiler, Temperaturfühler, Analogschalter U60 | 34 |
| 12 | CAN-Transceiver und Backbone J16/J17, LED-Streifen J18, 5-V-Eingang J11 | 25 |
| 13 | Sternpunkt: Netzbrücken NT1–NT10 und Schienenkontakt BC15 | 11 |

## So liest man die lesbare Fassung

- **Linien** sind Verbindungen. Ein **Punkt** markiert eine Abzweigung. Linien, die sich ohne Punkt kreuzen, sind **nicht** verbunden.
- **Dicke rote Linien** führen Hochstrom (Akku, Systembus, Motion-Bus, Rückleiter).
- Eine **Fahne mit Netznamen** verbindet mit allen gleichnamigen Fahnen. Die Zahlen hinter dem Pfeil nennen die Seiten, auf denen das Netz noch vorkommt, z. B. `SYS_BUS_P → 3,6`.
- **Massesymbole und Versorgungspfeile** tragen ihren Netznamen. `BATT_N`, `LOGIC_GND`, `CHOP_GND` und die Minus-Rückleiter sind getrennte Netze. Sie treffen sich nur am Sternpunkt (Seite 13).
- **Rotes Kreuz**: Anschluss bewusst offen. **Grau**: Bauteil nicht bestückt.
- IC-Kästen zeigen Funktion und Pinnummern, nicht die Lage der Pins im Gehäuse. Steckverbinder sind teilweise in anderer Pinreihenfolge gezeichnet; die Pinnummern stehen jeweils daneben.
- Jede Seite hat einen kurzen Abschnitt „Funktion“, der die Baugruppe erklärt.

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

## KiCad-Export (Referenz)

Der KiCad-Export verbindet die Blätter nur über Netznamen. Schriftfeld und Hinweistexte (Datum 2026-09-10, Verweis auf `release.json`) stammen noch von Rev A; die Schaltung ist dieselbe. Welche Anschlüsse an einem Netz hängen, steht in `../../reviews/2026-11-16-rev-a2-gegenpruefung/daten/netzliste/nets.txt`. Werte und Teilenummern stehen in `../manufacturing/REV_A_BOM.csv`.

| Seite | KiCad-Blatt |
|---|---|
| 1 | Übersicht |
| 2 | 02_main_switch_lm74930 |
| 3 | 03_motion_gate_tps48110 |
| 4–5 | 04_brake_chopper_p1/p2 |
| 6 | 05_pc_and_5v_efuses |
| 7–8 | 06a_aon_wake_p1/p2 |
| 9 | 06b_motion_latches |
| 10–11 | 06c_esp32_p1/p2 |
| 12 | 07_ina228_analog |
| 13 | 08_can_led_io |
| 14 | 09_connectors_testpoints |
| 15–16 | 09b_star_and_measurements_p1/p2 |

## Neu erzeugen

Beide Fassungen müssen nach jeder Schaltplanänderung neu erzeugt werden.

KiCad-Export (KiCad 10):

```bash
kicad-cli sch export pdf --black-and-white -o HomeMy_PMU_RevA2_Stromlaufplan.pdf ../kicad/HomeMy_PMU_RevA.kicad_sch
```

Lesbare Fassung (benötigt `kicad-cli`, Python 3 und Node mit Playwright; aus `quelle/`):

```bash
python3 build.py
```

Das Skript exportiert die Netzliste, zeichnet alle Seiten und prüft jede Verbindung. Es schreibt `HomeMy_PMU_RevA2_Stromlaufplan_lesbar.pdf` und `pruefbericht.json`. Bei einer Abweichung von der Netzliste bricht es mit Fehlerliste ab. Wenn sich die Schaltung geändert hat, wird die passende Seitendatei `quelle/seite_NN_*.py` angepasst. Neue Bauteile werden in `quelle/zuordnung.json` einer Seite zugeordnet.

Teilbau mit Vorschaubildern:

```bash
python3 build.py --only 2,3 --out /tmp/spl --png
```

| Datei in `quelle/` | Inhalt |
|---|---|
| `spl.py` | Zeichen- und Prüfrahmen: Symbole, Raster, Verbindungserkennung, Abgleich mit der Netzliste, SVG-Ausgabe |
| `build.py` | Baut alle Seiten, prüft und erzeugt das PDF |
| `pdf.cjs` | SVG → PDF (A3 quer) mit Playwright |
| `zuordnung.json` | Welche Bauteile auf welcher Seite stehen |
| `seite_NN_*.py` | Je eine Seite |
