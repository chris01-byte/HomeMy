# Platinendaten für die ESP32-Firmware der PMU

Abschnitt 3 der Anforderungen `FIRMWARE_ANFORDERUNGEN.md`, für Platine Revision A4 (`rev-a4-layout-280x260/`). Hier stehen die festen Grenzen der Hardware, die Anschlüsse des ESP32 und die Messbereiche. Frühere Revisionen haben andere Bauteilwerte; Firmware und Platine müssen zusammenpassen.

## 3.1 Feste Hardware-Grenzen

Die Software muss mit ihren Schwellen davor bleiben. Werte mit Toleranz aus `reviews/2026-11-16-rev-a2-gegenpruefung/BERECHNUNGEN.md` und `REV_A_ASSUMPTIONS.md`.

| Hardware-Schutz | Schwelle (Toleranz) | wirkt nach | Stand |
|---|---|---|---|
| Hauptschalter Unterspannung | 29,0 V (28,0–30,4 V) | rund 0,5 s | Verzögerung ab A3; heute rund 10 µs |
| Motion-Gate Unterspannung (Latch) | 29,3 V (27,9–30,7 V) | 0,1–0,2 s | Filter ab A3; heute ungefiltert |
| Hauptschalter Überspannung | 44,5 V (43,2–47,0 V) | sofort | unverändert |
| Motion-Stopp bei Überspannung (Chopper-Komparator) | 46,0 V (45,7–46,3 V) | sofort, Latch | unverändert |
| eFuses PC und 5 V, Überspannung | 49,4 V (48,3–50,6 V) | sofort | ab A3; heute 46,1 V (45,0–47,2 V) |
| Bremschopper ein / aus | 43,0 V (42,7–43,3 V) / 42,4 V (42,1–42,7 V) | sofort | unverändert (E2f) |
| Motion-Gate Überstrom | 60 A (57–64 A) | 0,35–0,68 s | unverändert |
| Hauptschalter Überstrom | 80 A (58–97 A) | 0,33–0,77 s | ab A3; heute 65 A |
| Motion-Gate Kurzschluss | 86–115 A | Mikrosekunden | unverändert |
| Hauptschalter Kurzschluss | 102–134 A | Mikrosekunden | unverändert |
| Watchdog (TPS3431) | kein `ESP_WDI` | 1,36–1,84 s, sperrt Motion | unverändert |
| Startfenster | kein `ESP_MAIN_HOLD` | 4,80–5,27 s, schaltet ab | unverändert |
| BMS des Akkus (Annahme A21) | 150 A für mindestens 1 s; 27,5 V; 50 A Dauerstrom | unbekannt | Händlerangabe |

## 3.2 Anschlüsse des ESP32

| Richtung | Signal | Pin | Bedeutung |
|---|---|---|---|
| Eingang | `BUTTON_INT_N` | IO21 | Taster |
| Eingang, analog | `TEMP_MAIN_ADC`, `TEMP_MOTION_ADC`, `CHOP_TEMP_ADC` | IO1, IO2, IO4 | Temperaturen |
| Eingang, analog | `MOTION_IMON_ADC` | IO5 | Motion-Strom |
| Eingang, analog | `MOTION_BUS_ADC`, `SYS_BUS_ADC` | IO6, IO7 | Busspannungen |
| Eingang | `MAIN_FAULT_GPIO_N` | IO35 | Hauptschalter meldet Fehler (low) |
| Eingang | `MOTION_FLT_N`, `MOTION_TEMP_FLT_N` | IO36, IO37 | Motion-Gate meldet Fehler bzw. Übertemperatur (low) |
| Eingang | `CHOP_FAULT_N`, `CHOP_ACTIVE_N` | IO38, IO39 | Chopper-Fehler bzw. Chopper schaltet gerade (low) |
| Eingang | `INA_ALERT_N` | IO40 | Alarm des INA228 |
| Eingang, analog | `HALL_ADC` (Ladestrom, Hall-Sensor an J24) | IO8 | ab A3 (E10, E13) |
| Eingang | `PC_EFUSE_FAULT_GPIO_N` | IO15 | ab A3: PC-eFuse hat abgeschaltet (low) (E13) |
| Eingang | `MOTION_PERMIT_SENSE` (Not-Halt J22) | IO47 | ab A3: Not-Halt geschlossen (high) (E13) |
| Eingang | `CHOP_READY_GPIO_N` | IO48 | ab A3: Chopper bereit (low) (E13) |
| Eingang | `MOTION_ARMED_SENSE` | IO42 | Rückmeldung des Motion-Freigabe-Latch |
| Ausgang | `ESP_MOTION_REQUEST`, `ESP_MOTION_RESET` | IO11, IO12 | Motion anfordern, Latch setzen |
| Ausgang | `ESP_WDI` | IO13 | Watchdog bedienen |
| Ausgang | `ESP_MAIN_HOLD` | IO14 | Selbsthaltung |
| Ausgang, Eingang | `CAN_TX`, `CAN_STB`, `CAN_RX` | IO17, IO41, IO16 | CAN |
| Ausgang | `LED_DATA_3V3` | IO18 | LED-Streifen |
| Bus | `I2C_SDA`, `I2C_SCL` | IO9, IO10 | INA228 |

Motion-Gate offen heißt in der Hardware: `ESP_MOTION_REQUEST` und Latch gesetzt und Hauptversorgung ein. Das Latch löscht sich selbst, sobald eine Bedingung fehlt (Fehler von Motion-Gate oder Chopper, Übertemperatur, Watchdog, Freigabekontakt J22). Einzelheiten: lesbarer Stromlaufplan, Seiten 9 und 10.

## 3.3 Messbereiche

- INA228: Shunt 0,5 mΩ, Bereich ±163,84 mV, also ±327,68 A.
- Akkuspannung am INA228: Anzeige × 1,015, weil `R225` (15 kΩ) vor dem Eingang liegt (1 MΩ). I²C mit 100 kHz.
- Spannungsteiler der Busse: 1/31,653 mit Last (100 kΩ + 100 kΩ gegen 6,98 kΩ parallel 100 kΩ), ADC-Bereich 6 dB (bis 1,6 V, also 50 V; Fehler des Wandlers ±10 mV, also ±0,3 V).
- Motion-Strom: rund 9,995 mV/A am ADC, bei 0 A rund +17 mV; Bereich 2,5 dB (bis 1,1 V, rund 105 A; Fehler ±6 mV, also ±0,6 A). Abgleich an zwei Punkten bei rund 5 und 12 A gegen den INA228.
- Fühler `TH20`, `TH21` auf der Platine: NTC 10 kΩ, B = 3380, Vorwiderstand 47 kΩ, Bereich 2,5 dB. Fühler der Bremswiderstände an J15: 10 kΩ, B = 3977. Rohwert 4095 heißt Leitungsbruch, unter 10 mV Kurzschluss. Unter rund 0 °C (ungünstig 7 °C an J15) liest ein gesunder Fühler wie ein abgerissener; ein ausgekühlter Roboter muss sich erst erwärmen.
- Ladestromsensor an J24: Der Ruhewert am ESP32 muss unter 1,4 V liegen, weil der Eingang beim Start sonst in einem ausgeschlossenen Bereich steht. Mit dem Pololu 5240 (1,65 V) gehört deshalb ein Widerstand von 47 kΩ in die Signalleitung direkt am Sensor; mit `R403` (100 kΩ) bleiben 1,12 V und 89,8 mV/A. Bereich 6 dB.
- `MAIN_FAULT_GPIO_N` (IO35), `MOTION_PERMIT_SENSE` (IO47) und der Taster (IO21) gelten erst nach zwei gleichen Abtastungen: Kurze Einbrüche der Versorgung ziehen sie ohne Fehler auf low.
