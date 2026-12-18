# Anforderungen an die ESP32-Firmware der PMU

**Arbeitsdokument, wird fortgeführt.** Begonnen am 2026-12-06. Es sammelt, was die Firmware können muss und was sie über die Platine wissen muss. Firmware gibt es noch nicht; dieses Dokument ist ihre Grundlage. Verbindliche Zahlen stehen in `requirements.yaml`; wo dieses Dokument davon abweicht, ist es als offen markiert.

Stand der Platine: Revision A2, mit den für Revision A3 beschlossenen Änderungen aus `reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md`. Bis A3 gebaut ist, gelten für die vorhandene Platine die heutigen Werte.

## 1. Grundsatz

**Die Software schaltet zuerst und ist einstellbar. Die Hardware ist die feste Rückfallebene dahinter.** (Entscheidung des Projektinhabers vom 2026-12-06.)

- Schwellen und Zeiten, die im Betrieb angepasst werden sollen, liegen in der Firmware.
- Die Hardware-Grenzen sind so gelegt, dass sie im normalen Betrieb nie vor der Software eingreifen. Sie wirken, wenn der ESP32 hängt oder die Firmware einen Fehler hat.
- Die Software kann keinen Hardware-Schutz abschalten oder verschieben.

**Was die Software nicht übernehmen kann:**
- Kurzschlussabschaltung (muss in Mikrosekunden wirken).
- Bremschopper (analog, arbeitet ohne ESP32).
- Alles, was bei stromlosem oder hängendem ESP32 wirken muss: Watchdog, Startfenster, Motion-Freigabe-Latch.

## 2. Was die Firmware können muss

Kennung `FW-nn`. Spalte „Quelle" nennt die Anforderung oder Entscheidung, aus der der Punkt stammt.

### Einstellbarkeit

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-01 | Alle Schwellen, Verzögerungen und Kalibrierwerte sind Parameter mit Namen, Einheit und Startwert. Sie lassen sich ändern, ohne den Programmcode zu ändern. | Grundsatz |
| FW-02 | Die Parameter liegen in einem versionierten Satz im nichtflüchtigen Speicher. Die Firmware meldet die Version des aktiven Satzes. | A16 |
| FW-03 | Jeder Parameter hat feste Grenzen. Ein Wert, der eine Software-Schwelle hinter die Hardware-Grenze legen würde (Abschnitt 3.1), wird abgelehnt. | Grundsatz |
| FW-04 | Bei fehlendem oder ungültigem Parametersatz gelten die Startwerte, und Motion bleibt gesperrt. | SW-003 |

### Einschalten, Selbsthaltung, Abschalten

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-10 | Nach dem Start setzt die Firmware `ESP_MAIN_HOLD` spätestens 4,7 s nach dem Tastendruck. Sonst schaltet die Hardware nach dem Startfenster (4,80–5,27 s) wieder ab. | A11, CTRL-003 |
| FW-11 | Kurzer Tastendruck im Betrieb: geordnetes Herunterfahren anfordern, nicht sofort abschalten. | CTRL-003 |
| FW-12 | Herunterfahren: zuerst die Arme ablegen und Motion sperren (FW-64), dann Linux herunterfahren lassen (Frist 90 s, Startwert), dann `ESP_MAIN_HOLD` lösen. | A16, Vertrag `customer-power-on`, E4a |
| FW-13 | Meldet sich Linux nach dem Einschalten nicht innerhalb von 120 s (Startwert), geht die Firmware in den Fehlerzustand. | A16 |
| FW-14 | Kein automatisches Wiedereinschalten nach Abschaltung oder Fehler. | SW-003 (gesperrt) |
| FW-15 | Langer Tastendruck (rund 6,5 s) schaltet über die Hardware ab. Solange die Firmware läuft, sperrt sie vorher Motion. | A11, Vertrag `customer-power-on` |

### Watchdog und Lebenszeichen

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-20 | `ESP_WDI` wird nur aus der überwachten Hauptschleife bedient und nur, solange ein gültiges Lebenszeichen von Linux vorliegt. Bleibt es aus, sperrt die Hardware Motion nach 1,36–1,84 s. | A16 |
| FW-21 | Lebenszeichen von Linux alle 100 ms; nach 500 ms ohne Lebenszeichen sperrt die Firmware Motion (Startwerte). | A16 |

### Messen

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-30 | Akkuspannung und Akkustrom über den INA228 (I²C) lesen; `INA_ALERT_N` auswerten. | MON-001 |
| FW-31 | `SYS_BUS_ADC` und `MOTION_BUS_ADC` (Teiler 1/23), `MOTION_IMON_ADC` (rund 10,465 mV/A) und die Temperaturen `TEMP_MAIN_ADC`, `TEMP_MOTION_ADC`, `CHOP_TEMP_ADC` lesen. | A17 |
| FW-32 | Kalibrierwerte für Spannung, Strom und Temperatur sind Parameter (FW-01). | A17 |
| FW-34 | `SYS_BUS_ADC` und `MOTION_BUS_ADC` werden im Betrieb gegen die Busspannung des INA228 kalibriert (Motion an, kein Bremsen, kleiner Strom; dann sind beide Busse praktisch gleich der Akkuspannung). Ziel: Fehler höchstens ±0,2 V bei 45 V. Unkalibriert liegt allein der Teiler bei etwa ±2 % (±0,9 V). Der INA228 misst nur die Akkuseite und sieht das Bremsen nicht. | Teiler 1 %, Schritt 6 |
| FW-33 | Messrate und Filter so wählen, dass die Reaktionszeiten aus FW-42 und FW-51 eingehalten werden. | Grundsatz |

### Spannung

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-40 | Unterspannung in drei Stufen: Warnung; zur Ladestation (keine neuen Aufträge, laufenden Auftrag beenden, Station anfahren); geordnet herunterfahren (Arme ablegen und Motion sperren nach FW-64, dann wie FW-12). Jede Stufe hat Schwelle und Verzögerung als Parameter und wertet die Spannung ohne Lasteinbruch aus (FW-43). Erreicht der Roboter die Station nicht, wird bei Stufe 3 trotzdem heruntergefahren. | SW-002, E11 |
| FW-41 | Alle Unterspannungsschwellen liegen über 30,7 V (obere Toleranz der Unterspannungs-Latch des Motion-Gates; Hauptschalter 30,4 V) plus Messfehler. | E2d |
| FW-42 | Bei einem Spannungseinbruch sperrt die Firmware Motion, bevor die Hardware-Latch des Motion-Gates anspricht (nach A3: 0,1–0,2 s Filter). Startwert: gemessene Spannung (ohne Korrektur des Lasteinbruchs) unter 31,0 V für 20 ms; Zielwert für die Reaktion höchstens 50 ms. | E2d, E11 |
| FW-43 | Die Firmware unterscheidet einen kurzen Einbruch durch Laststrom von einem leeren Akku. Sie nutzt dafür Spannung und Strom gemeinsam; der angenommene Quellwiderstand ist ein Parameter. | E2d |
| FW-44 | Überspannung: Motion bei 45,0 V stoppen (Startwert). Die Hardware stoppt Motion bei 45,7–46,3 V selbst; steigt die Spannung schnell, kann sie vor der Software ansprechen. Die Firmware erkennt das am gelöschten Latch (`MOTION_ARMED_SENSE`, `CHOP_FAULT_N`) und protokolliert es. | CHOP-004, E2e |
| FW-45 | Ladezustand: Die Firmware schätzt den Ladezustand in Prozent aus Entladestrom (INA228) und Ladestrom (Hall-Sensor, FW-94). Unter der Rückfahrschwelle gilt Stufe 2 „zur Ladestation" (FW-40). Die Akkukapazität ist ein Parameter und wird über einen vollständigen Lade- und Entladezyklus eingelernt; solange sie nicht eingelernt ist, gelten nur die Spannungsstufen. Widersprechen sich Ladezustand und Spannung, gilt die vorsichtigere Stufe. | E11 |

### Strom

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-50 | Warnung über 45 A nach 1 s, Stopp über 50 A nach 2 s (Startwerte). Das hält den Dauerstrom des BMS (50 A) ein. | SW-001 |
| FW-51 | Der Software-Stopp wirkt, bevor das Motion-Gate bei 57–64 A nach 0,35–0,68 s auslöst. | Grundsatz |
| FW-52 | Ruhestromprüfung: Ist Motion eingeschaltet, aber keine Bewegung angefordert, und liegt der Motion-Strom (`MOTION_IMON_ADC`) länger als die Prüfzeit über der Ruhestromschwelle, sperrt die Firmware Motion und meldet einen Fehler. Die Schwelle liegt über dem gemessenen Haltestrom im Stillstand und möglichst unter der Belastbarkeit der dünnsten Leitung (Lift-Wandler, 1,0 mm², rund 13 A). Die Abgänge haben keine eigenen Sicherungen (E3); diese Prüfung ist der einzige Schutz gegen einen schleichenden Leitungsfehler unter 50 A, und sie wirkt nur im Stillstand. | E3 (GP-19) |

### Motion-Freigabe

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-60 | Motion wird nie selbsttätig freigegeben: nicht nach Einschalten, Neustart, Bereitmeldung oder Fehlerbehebung. | SW-003 (gesperrt) |
| FW-61 | Freigabe in zwei Schritten: steigende Flanke an `ESP_MOTION_RESET` setzt das Hardware-Latch, `ESP_MOTION_REQUEST` öffnet das Gate. Die Firmware prüft über `MOTION_ARMED_SENSE`, ob das Latch gesetzt ist. | Stromlaufplan Seite 9 |
| FW-62 | Ein von der Hardware gelöschtes Latch wird nur nach bewusster Anforderung neu gesetzt, nie in einer Schleife. | MOT-001 (gesperrt) |
| FW-63 | Nach der Freigabe wartet die Firmware, bis `MOTION_BUS_ADC` die Busspannung erreicht hat (Rampe nach A3: rund 47 ms), bevor sie „bereit" meldet. | E2a |
| FW-64 | Geplantes Sperren (Herunterfahren, Laden, Unterspannungsstufe „Motion sperren"): Die Firmware fordert von Linux die Ablageposition der Arme an und sperrt Motion, sobald Linux die Ablage meldet, spätestens nach der Höchstzeit. Alle anderen Stopps sperren sofort; dabei fallen die Arme. | E4a |
| FW-65 | Prüfung des Motion-Schalters vor jeder Freigabe und nach jedem Stopp: Bei gesperrtem Gate muss `MOTION_BUS_ADC` innerhalb der Prüfzeit um mindestens die Prüfschwelle unter die Akkuspannung fallen. Bleibt die Spannung knapp darunter (Durchlassspannung der Dioden in Q9/Q10, rund 0,5–0,8 V), gilt der Motion-Schalter als defekt. | E4b (GP-20) |
| FW-66 | Bei defektem Motion-Schalter: keine Freigabe mehr, Fehler anzeigen und nichtflüchtig speichern; Linux schaltet alle Antriebe über CAN ab, dann geordnetes Herunterfahren. Meldet Linux das Abschalten der Antriebe nicht innerhalb der Frist, löst die Firmware `ESP_MAIN_HOLD` sofort. Beim nächsten Einschalten wird erneut geprüft; der gespeicherte Fehler wird nur durch eine bewusste Service-Quittung gelöscht. | E4b (GP-20), FW-14 |

### Fehler lesen, anzeigen, protokollieren

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-70 | Eingänge auswerten: `MAIN_FAULT_GPIO_N`, `MOTION_FLT_N`, `MOTION_TEMP_FLT_N`, `CHOP_FAULT_N`, `CHOP_ACTIVE_N`, `INA_ALERT_N`. | Stromlaufplan Seite 10 |
| FW-71 | LED-Zustände ohne Linux anzeigen: OFF, BOOTING, SELF_TEST, READY, READY_LIMITED, OPERATING, FAULT, SHUTTING_DOWN. | CTRL-004, Vertrag `customer-power-on` |
| FW-72 | Ursache jeder Abschaltung und jedes Motion-Stopps nichtflüchtig protokollieren, mit Messwerten zum Zeitpunkt des Ereignisses. | `CURRENT_STATE.md`, Schritt 6 |
| FW-73 | Dauer und Häufigkeit von `CHOP_ACTIVE_N` erfassen. Grenzwerte dafür sind offen (Bank nimmt höchstens 8,6 A auf, Impulsbelastbarkeit noch nicht nachgewiesen). | SIMULATION.md, offen |
| FW-74 | Ab A3: Motion nur freigeben, wenn der Chopper „bereit“ meldet (IO48). Fällt die Meldung weg: Fehler melden, Motion geplant stoppen (FW-64), über 43,5 V sofort sperren. | E13 (GP-18) |

### Laden

Ab Revision A3. Grundlage: Entscheidung E10 (Ladestation mit Kontakten, Hall-Stromsensor an der Ladeseite des Akkus).

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-90 | Der Ladestrom wird über den Hall-Sensor an IO8 gemessen. Liegt er länger als die Erkennungszeit über der Ladeschwelle, gilt der Zustand „Laden". | E10 |
| FW-91 | Beim Wechsel in „Laden" meldet die Firmware das an Linux, damit die Fahrt kontrolliert endet und die Arme abgelegt werden, und sperrt danach Motion (FW-64). Solange „Laden" gilt, setzt sie weder das Freigabe-Latch noch `ESP_MOTION_REQUEST`. | E10 |
| FW-92 | Liegt der Ladestrom länger als die Freigabezeit unter der Ladeschwelle, endet „Laden" und die Sperre fällt weg. Das Ende des Ladens gibt Motion nicht selbst frei: Losfahren setzt wie sonst eine Anforderung der Ablaufsteuerung voraus. | E10, SW-003 |
| FW-93 | Liegt das Sensorsignal außerhalb des gültigen Bereichs (Leitungsbruch, Kurzschluss, fehlende Versorgung), meldet die Firmware einen Fehler und sperrt Motion. Mit dem vorgeschlagenen Sensor liegt der Ruhewert bei 1,65 V; ein abgezogenes Kabel liest über den Pull-down 0 V. Der Nullpunkt wird kalibriert, wenn sicher nicht geladen wird. | E10 |
| FW-94 | Der Ladestrom wird für die Ladezustandsschätzung mitgezählt, weil der INA228 ihn nicht sieht, und mit Zeitstempel protokolliert. | E10, MON-001 |

### Kommunikation und Service

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-80 | CAN mit 1 Mbit/s, klassisches CAN; die PMU ist ein Teilnehmer neben zwölf Gelenkantrieben. Kennungen und Nachrichteninhalt sind offen. | COM-001 |
| FW-81 | Service-Zugang über UART an J21. Erstes Aufspielen und Rückfallweg: in der Werkstatt bei ausgeschaltetem Roboter, ESP32 über externe 5 V an J11 versorgt; Anleitung offen (GP-21). | Stromlaufplan Seite 10, E12 |
| FW-82 | Update im Betrieb: Die Firmware empfängt ein neues Programm von Linux (über CAN oder die Service-UART) und schreibt es in den zweiten Programmbereich. Voraussetzungen: Motion gesperrt und Arme abgelegt (FW-64), Linux bestätigt das Update. Vor dem Umschalten prüft die Firmware die Prüfsumme des Programms (keine Signatur, E13). | E12 (GP-21), E13 |
| FW-83 | Neustart nach dem Update ohne Abschaltung: Die Firmware setzt `ESP_MAIN_HOLD`, friert den Ausgang mit der Haltefunktion des ESP32-S3 ein (`gpio_hold_en`) und startet neu. Das neue Programm konfiguriert den Ausgang wieder und löst danach die Haltefunktion. Bestätigt sich das neue Programm nicht innerhalb einer Frist, startet der ESP32 das vorherige Programm (Rückfall). Motion bleibt nach dem Neustart gesperrt (FW-60). | E12 (GP-21), SW-003 |

## 3. Was die Firmware über die Platine wissen muss

### 3.1 Feste Hardware-Grenzen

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

### 3.2 Anschlüsse des ESP32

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
| Ausgang | `CAN_TX`, `CAN_STB` | IO17, IO41 | CAN |
| Ausgang | `LED_DATA_3V3` | IO18 | LED-Streifen |
| Bus | `I2C_SDA`, `I2C_SCL` | IO9, IO10 | INA228 |

Motion-Gate offen heißt in der Hardware: `ESP_MOTION_REQUEST` und Latch gesetzt und Hauptversorgung ein. Das Latch löscht sich selbst, sobald eine Bedingung fehlt (Fehler von Motion-Gate oder Chopper, Übertemperatur, Watchdog, Freigabekontakt J22). Einzelheiten: lesbarer Stromlaufplan, Seiten 9 und 10.

### 3.3 Messbereiche

- INA228: Shunt 0,5 mΩ, Bereich ±163,84 mV, also ±327,68 A.
- Spannungsteiler der ADC-Eingänge: 1/23 mit Last.
- Motion-Strom: rund 10,465 mV/A am ADC.
- NTC-Fühler 10 kΩ, B = 3380; die Beta-Näherung ist bei hohen Temperaturen ungenau.

## 4. Startwerte der Parameter

| Parameter | Startwert | Quelle | Stand |
|---|---|---|---|
| Strom: Warnung | über 45 A für 1 s | SW-001 | vorläufig |
| Strom: Stopp | über 50 A für 2 s | SW-001 | vorläufig |
| Strom: Ruhestromschwelle (FW-52) | offen | E3 | **zu messen:** Haltestrom von Armen, Fahrantrieb und Lift im Stillstand |
| Strom: Prüfzeit Ruhestrom (FW-52) | 2 s | E3 | Vorschlag |
| Spannung: Warnung (Stufe 1) | unter 33,5 V (3,35 V je Zelle) für 10 s, ohne Lasteinbruch | E11 | beschlossen als Startwert |
| Spannung: zur Ladestation (Stufe 2) | unter 33,0 V (3,30 V je Zelle) für 5 s, ohne Lasteinbruch | E11 | beschlossen als Startwert |
| Spannung: Herunterfahren (Stufe 3) | unter 31,5 V (3,15 V je Zelle) für 5 s, ohne Lasteinbruch | E2d, E11 | beschlossen als Startwert |
| Spannung: Motion sperren bei Einbruch (FW-42) | gemessene Spannung unter 31,0 V für 20 ms | E11 | beschlossen als Startwert |
| Ladezustand: zur Ladestation (FW-45) | unter 20 % | E11 | beschlossen als Startwert |
| Überspannung: Warnung | über 43,5 V | CHOP-004 | vorläufig |
| Überspannung: Motion stoppen | über 45,0 V | CHOP-004 | vorläufig |
| Laden: Ladeschwelle | 0,3 A | E10 | Vorschlag für Pololu 5240 (132 mV/A, Nullpunkt 1,65 V) |
| Laden: gültiger Signalbereich | 0,3–3,0 V | E10 | Vorschlag für Pololu 5240 |
| Laden: Erkennungszeit | 0,5 s | E10 | Vorschlag |
| Laden: Freigabezeit | 5 s | E10 | Vorschlag |
| Höchstzeit für das Ablegen der Arme (FW-64) | 10 s | E4a | Vorschlag, am Prototyp messen |
| Prüfschwelle Motion-Schalter (FW-65) | 3 V unter Akkuspannung | E4b | Vorschlag |
| Prüfzeit Motion-Schalter (FW-65) | 5 s | E4b | **zu messen:** Entladung des Motion-Busses nach dem Sperren |
| Frist Antriebe abschalten (FW-66) | 2 s | E4b | Vorschlag |
| Lebenszeichen Linux | 100 ms, veraltet nach 500 ms | A16 | Vorschlag |
| Frist Linux-Start | 120 s | A16 | Vorschlag |
| Frist Herunterfahren | 90 s | A16 | Vorschlag |
| Quellwiderstand Akku und Leitung | 60–100 mΩ (Annahme) | BERECHNUNGEN, Abschnitt 8 | am Prototyp messen |

## 5. Offene Punkte

- Entladekurve und Kapazität des echten Akkus messen; danach die Startwerte der Stufen (FW-40, FW-42) und die Rückfahrschwelle (FW-45) abstimmen. Prüfen, ob die Reserve zwischen Stufe 2 und Stufe 3 für die längste Fahrt zur Station reicht.
- Grenzwerte für die Chopper-Überwachung (FW-73).
- Ruhestromprüfung (FW-52): Haltestrom im Stillstand messen. Festlegen, woher die Firmware weiß, dass keine Bewegung angefordert ist (Lebenszeichen von Linux oder Status der Antriebe über CAN). Liegt der Haltestrom nahe 13 A, schützt die Prüfung den Lift-Abgang nicht. Zu prüfen: Melden die Antriebe ihren Strom über CAN, kann die Firmware ihn mit dem Motion-Strom vergleichen und einen Leitungsfehler auch während der Bewegung erkennen.
- Ladeerkennung: Sensor Pololu 5240 bestätigt (E13); LED-Anzeige für „Laden" offen.
- Ablegen der Arme (FW-64): Ablageposition, Meldung von Linux an die Firmware, Verhalten, wenn ein Arm etwas hält; klären, ob der Lift ohne Strom hält.
- Prüfung des Motion-Schalters (FW-65): Entladekurve des Motion-Busses messen; fällt die Spannung zu langsam, Entladewiderstand in A3. Service-Zugang für Fehlersuche und Quittung (FW-66) festlegen.
- Not-Halt als Ursache erkennen (FW-72): ab A3 über IO47 (E13); A2 sieht nur das gelöschte Latch.
- Ab A3 meldet U5 nach dem Einschalten rund 0,25 s Unterspannung (Filter, E2d). Motion frühestens 0,5 s nach dem Start der 3,3-V-Versorgung freigeben.
- CAN-Kennungen und Nachrichten (FW-80).
- Werkstatt-Anleitung für das erste Aufspielen (FW-81, GP-21). Update im Betrieb (FW-82, FW-83): Übertragungsweg CAN oder UART festlegen; am Prototyp messen, dass `ESP_MAIN_HOLD` über den Neustart gehalten wird.
- Temperaturgrenzen und ihre Stufen; die NTC lesen bis 24 K unter der wärmsten Stelle (A3-Arbeitsprotokoll).
- Zustandsautomat mit allen Übergängen; Simulation auf Logikebene zusammen mit der Wake-Logik.

## Änderungsverlauf

| Datum | Änderung |
|---|---|
| 2026-12-18 | GPIO-Netznamen A3; NTC-Abstand. |
| 2026-12-07 | E13: IO15, IO47, IO48 ab A3; FW-74; Hall-Sensor bestätigt; U5-Startverzögerung; FW-82 nur Prüfsumme. |
| 2026-12-07 | E4b: FW-65, FW-66. E4c: Not-Halt als Ursache. E11: Unterspannung in drei Stufen mit Rückfahrt (FW-40 bis FW-42, FW-45). E12: Update im Betrieb (FW-81 bis FW-83). |
| 2026-12-06 | Angelegt mit dem Grundsatz „Software zuerst, Hardware als Rückfallebene“ (Quellen: `requirements.yaml`, Annahmen, Stromlaufplan, E2a, E2c, E2d). Ergänzt: E2e (FW-44), FW-34, E2f und E10 (FW-90 bis FW-94), E3 (FW-52), E4a (FW-64; FW-12, FW-91). |
