# Platinendaten für die ESP32-Firmware der PMU

Abschnitt 3 der Anforderungen `FIRMWARE_ANFORDERUNGEN.md`, für Platine Revision A5 (`rev-a5-layout-280x260/`). Bis auf den eigenen Schalter für Räder und Lift gelten alle Werte auch für A4. Hier stehen die festen Grenzen der Hardware, die Anschlüsse des ESP32 und die Messbereiche. Frühere Revisionen haben andere Bauteilwerte; Firmware und Platine müssen zusammenpassen.

## 3.1 Feste Hardware-Grenzen

Die Software muss mit ihren Schwellen davor bleiben. Gerechnete Werte mit Toleranz; am Prototyp zu messen.

| Hardware-Schutz | Schwelle (Toleranz) | wirkt nach |
|---|---|---|
| Hauptschalter Unterspannung | 29,1 V (28,0–30,5 V) | typisch 0,35 bis 0,5 s, bei tiefen Einbrüchen ab 0,2 s |
| Hauptschalter schließt nach dem Tastendruck erst ab | 31,7 V (30,8–33,6 V) | darunter bleibt alles dunkel; die Firmware verlangt 33,5 V (FW-16) |
| Motion-Gate Unterspannung (Latch) | 29,2 V (28,3–30,2 V), überlappt mit dem Hauptschalter | 0,1–0,2 s; bei tiefen Einbrüchen ab rund 23 ms |
| Hauptschalter Überspannung | 44,5 V (43,2–47,0 V) | sofort |
| Motion-Stopp bei Überspannung (Chopper-Komparator) | 46,0 V (45,7–46,3 V) | sofort, Latch |
| eFuses PC und 5 V, Überspannung | 49,4 V (48,3–50,6 V) | sofort |
| Bremschopper ein / aus | 43,0 V (42,7–43,3 V) / 42,4 V (42,1–42,7 V) | sofort |
| Bremsbank, Temperatur (J14) | 84 °C (82–86 °C) | sofort, Latch |
| Motion-Gate Überstrom | 62 A (58–66 A) | 0,11–0,21 s |
| Hauptschalter Überstrom | 81 A (59–105 A, je Platine messen) | 0,33–0,77 s |
| Motion-Gate Kurzschluss | 88–118 A | Mikrosekunden, in der Einschaltrampe zu spät (FW-67) |
| Hauptschalter Kurzschluss | 102–134 A | Mikrosekunden |
| Räder und Lift, Überstrom | 14,6–16,3 A | 10–23 ms, bleibt aus, bis die Anforderung einmal weg war |
| Räder und Lift, Kurzschluss | 22–29 A | höchstens 1,6 µs, bleibt aus wie oben |
| Räder und Lift nach dem Hochlaufen des Motion-Busses bereit | – | höchstens 0,6 s (Bootstrap von `U601`), dann rund 30 ms Rampe |
| Watchdog (TPS3431) | kein `ESP_WDI` | 1,36–1,84 s, sperrt Motion; danach 0,17–0,23 s keine Freigabe möglich |
| Startfenster | kein `ESP_MAIN_HOLD` | 4,80–5,27 s, schaltet ab |
| BMS des Akkus (Annahme A21) | 150 A für mindestens 1 s; 27,5 V; 50 A Dauerstrom | unbekannt |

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
| Eingang, analog | `HALL_ADC` (Ladestrom, Hall-Sensor an J24) | IO8 | E10, E13 |
| Eingang, analog | `DRIVE_BUS_ADC` (ab A5) | IO3 | Spannung an Rädern und Lift |
| Eingang | `DRIVE_FLT_N` (ab A5) | IO20 | Schalter für Räder und Lift hat ausgelöst (low). USB-Pin: beim Start zieht der Baustein ihn nach high |
| Eingang | `PC_EFUSE_FAULT_GPIO_N` | IO15 | PC-eFuse hat abgeschaltet (low) (E13) |
| Eingang | `MOTION_PERMIT_SENSE` (Not-Halt J22) | IO47 | Not-Halt geschlossen (high) (E13) |
| Eingang | `CHOP_READY_GPIO_N` | IO48 | Chopper bereit (low) (E13) |
| Eingang | `MOTION_ARMED_SENSE` | IO42 | Rückmeldung des Motion-Freigabe-Latch |
| Ausgang | `ESP_MOTION_REQUEST`, `ESP_MOTION_RESET` | IO11, IO12 | Motion anfordern, Latch setzen |
| Ausgang | `ESP_DRIVE_REQUEST` (ab A5) | IO46 | Räder und Lift anfordern. Beim Start low: innerer und äußerer Pull-down (`R619`) |
| Ausgang | `ESP_WDI` | IO13 | Watchdog bedienen |
| Ausgang | `ESP_MAIN_HOLD` | IO14 | Selbsthaltung |
| Ausgang, Eingang | `CAN_TX`, `CAN_STB`, `CAN_RX` | IO17, IO41, IO16 | CAN |
| Ausgang | `LED_DATA_3V3` | IO18 | LED-Streifen |
| Bus | `I2C_SDA`, `I2C_SCL` | IO9, IO10 | INA228 |

An IO35 bis IO38 liegen die Signale hinter Reihenwiderständen (100 bis 330 kΩ, Netznamen mit `_ESP_N`): Dort dürfen keine internen Pull-up- oder Pull-down-Widerstände eingeschaltet werden.

Motion-Gate offen heißt in der Hardware: `ESP_MOTION_REQUEST` und Latch gesetzt und Hauptversorgung ein. Der Schalter für Räder und Lift braucht dazu `ESP_DRIVE_REQUEST`, das Latch und den geschlossenen Freigabekontakt J22 (`U602`). Das Latch löscht sich selbst, sobald eine Bedingung fehlt (Fehler von Motion-Gate oder Chopper, Übertemperatur, Watchdog, Freigabekontakt J22). Einzelheiten: lesbarer Stromlaufplan, Seiten 9 und 10.

## 3.3 Messbereiche

- INA228: Shunt 0,5 mΩ, Bereich ±163,84 mV, also ±327,68 A.
- Akkuspannung am INA228: Anzeige × 1,015, weil `R225` (15 kΩ) vor dem Eingang liegt (1 MΩ). I²C mit 100 kHz.
- Spannungsteiler der drei Busse (System, Motion, Räder und Lift): 1/31,653 mit Last (100 kΩ + 100 kΩ gegen 6,98 kΩ parallel 100 kΩ), ADC-Bereich 6 dB (bis 1,6 V, also 50 V; Fehler des Wandlers ±10 mV, also ±0,3 V).
- Motion-Strom: rund 9,995 mV/A am ADC, bei 0 A rund +17 mV; Bereich 2,5 dB (bis 1,1 V, rund 105 A; Fehler ±6 mV, also ±0,6 A). Abgleich an zwei Punkten bei rund 5 und 12 A gegen den INA228.
- Fühler `TH20`, `TH21` auf der Platine: NTC 10 kΩ, B = 3380, Vorwiderstand 47 kΩ, Bereich 2,5 dB. Fühler der Bremswiderstände an J15: 10 kΩ, B = 3977. Rohwert 4095 heißt Leitungsbruch, unter 10 mV Kurzschluss. Unter rund 0 °C (ungünstig 7 °C an J15) liest ein gesunder Fühler wie ein abgerissener; ein ausgekühlter Roboter muss sich erst erwärmen.
- Ladestromsensor an J24: TMCS1108A2U, 0,33 V ohne Strom und 100 mV/A, ohne Widerstand in der Signalleitung (`R404`, 47 kΩ auf der Platine, schützt den Eingang). Bereich 6 dB, Fehler des Wandlers ±10 mV, also ±0,1 A. Der Wert am ESP32 muss beim Start unter 1,4 V liegen, auch während des Ladens (bei 5 A sind es 0,83 V); sonst steht der Eingang in einem ausgeschlossenen Bereich. Ein Sensor mit dem Nullpunkt in der Mitte der Versorgung passt deshalb nicht.
- `MAIN_FAULT_GPIO_N` (IO35), `MOTION_PERMIT_SENSE` (IO47) und der Taster (IO21) gelten erst nach zwei gleichen Abtastungen: Kurze Einbrüche der Versorgung ziehen sie ohne Fehler auf low.
