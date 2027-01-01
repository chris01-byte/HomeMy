# Anforderungen an die ESP32-Firmware der PMU

**Arbeitsdokument, wird fortgeführt.** Begonnen am 2026-12-06. Es sammelt, was die Firmware können muss und was sie über die Platine wissen muss. Verbindliche Zahlen stehen in `requirements.yaml`; wo dieses Dokument davon abweicht, ist es als offen markiert. Umsetzung: `../../firmware/pmu-esp32/`.

Stand der Platine: Revision A5 (`rev-a5-layout-280x260/`), das ist A4 mit einem eigenen Schalter für Räder und Lift. Frühere Revisionen haben andere Bauteilwerte in der Messkette; Firmware und Platine müssen zusammenpassen, die Firmware meldet ihre Platine als `hardware_revision` (0x0005). „ab A3“ in diesem Dokument gilt auch für A4 und A5.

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
| FW-12 | Herunterfahren: zuerst die Arme ablegen und Motion sperren (FW-64), dann Linux herunterfahren lassen (Frist 100 s, Startwert), dann `ESP_MAIN_HOLD` lösen. | A16, Vertrag `customer-power-on`, E4a |
| FW-13 | Meldet sich Linux nach dem Einschalten nicht innerhalb von 120 s (Startwert), geht die Firmware in den Fehlerzustand. | A16 |
| FW-14 | Kein automatisches Wiedereinschalten nach Abschaltung oder Fehler. | SW-003 (gesperrt) |
| FW-15 | Taster halten: Die Arme gehen ab dem ersten Moment in die Ablage, nach 3 s warnt der Streifen, nach 5 s schaltet die Firmware ab, sobald die Arme liegen, ohne auf Linux zu warten. Unabhängig davon trennt die Hardware (U16) bei gehaltenem Taster nach 8,8–23,3 s. | A11, Vertrag `customer-power-on`, Entscheidung 2026-12-23 |
| FW-16 | Einschaltsperre: Liegt der Akku nach dem Einschalten weniger als 0,5 V über Stufe 3 (unter 33,5 V mit den Startwerten), löst die Firmware die Selbsthaltung wieder und zeigt „Akku leer“, bevor der Rechner schreibt (`pmu-behavior.md`). | Entscheidung 2026-12-23, MAIN-003 |

### Watchdog und Lebenszeichen

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-20 | `ESP_WDI` wird nur aus der überwachten Hauptschleife bedient und nur, solange ein gültiges Lebenszeichen von Linux vorliegt. Bleibt es aus, sperrt die Hardware Motion nach 1,36–1,84 s. | A16 |
| FW-21 | Lebenszeichen von Linux alle 100 ms; nach 500 ms ohne Lebenszeichen sperrt die Firmware Motion (Startwerte; Ausnahme FW-22); nach `linux_lost_poweroff_min` (10 min) schaltet sie ab. | A16, Entscheidung 2026-12-19 |
| FW-22 | Arme halten ohne Rechner: Fällt das Lebenszeichen oder die Bereitschaft weg, verlieren Räder und Lift immer sofort ihren Strom (FW-23). Hat Linux zuletzt gemeldet, dass die Arme frei stehen (`ARMS_FREE`), bleibt das Motion-Gate offen, die Firmware bedient `ESP_WDI` weiter und bittet um das Ablegen der Arme. Ende mit abgelegten Armen, mit jedem anderen Stoppgrund, spätestens nach `arms_hold_max_min`. Startwert 0: aus. Ablauf und Prüfungen: `contracts/hardware/pmu-arms-hold.md`. | Entscheidung 2026-12-27 |
| FW-23 | Eigener Schalter für Räder und Lift (ab A5): Er schließt als Letztes, wenn das Motion-Gate alle Prüfungen bestanden hat; erst mit Spannung am Zweig gelten die Antriebe als freigegeben. Er beweist jedes Mal, dass er offen war und dass er öffnet. Löst er aus oder fehlt die Spannung, gehen Räder und Lift aus und die Arme werden abgelegt; öffnet er nicht, geht sofort alles aus. Der Befehl DRIVE_STOP_NOW nimmt nur Rädern und Lift den Strom. | Entscheidung 2026-12-27, Vertrag `pmu-arms-hold.md` |

### Messen

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-30 | Akkuspannung und Akkustrom über den INA228 (I²C) lesen; `INA_ALERT_N` auswerten. | MON-001 |
| FW-31 | `SYS_BUS_ADC` und `MOTION_BUS_ADC` (Teiler 1/31,65), `MOTION_IMON_ADC` (rund 9,995 mV/A, Nullpunkt +17 mV) und die Temperaturen `TEMP_MAIN_ADC`, `TEMP_MOTION_ADC`, `CHOP_TEMP_ADC` lesen. | A17 |
| FW-32 | Kalibrierwerte für Spannung, Strom und Temperatur sind Parameter (FW-01). | A17 |
| FW-34 | `SYS_BUS_ADC` und `MOTION_BUS_ADC` werden im Betrieb gegen die Busspannung des INA228 kalibriert (Motion an, kein Bremsen, kleiner Strom; dann sind beide Busse praktisch gleich der Akkuspannung). Ziel: Fehler höchstens ±0,2 V bei 45 V. Unkalibriert liegt allein der Teiler bei etwa ±2 % (±0,9 V). Der INA228 misst nur die Akkuseite und sieht das Bremsen nicht. | Teiler 1 %, Schritt 6 |
| FW-33 | Messrate und Filter so wählen, dass die Reaktionszeiten aus FW-42 und FW-51 eingehalten werden. | Grundsatz |

### Spannung

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-40 | Unterspannung in drei Stufen: Warnung; zur Ladestation (keine neuen Aufträge, laufenden Auftrag beenden, Station anfahren); geordnet herunterfahren (Arme ablegen und Motion sperren nach FW-64, dann wie FW-12). Jede Stufe hat Schwelle und Verzögerung als Parameter und wertet die Spannung ohne Lasteinbruch aus (FW-43). Erreicht der Roboter die Station nicht, wird bei Stufe 3 trotzdem heruntergefahren. | SW-002, E11 |
| FW-41 | Alle Unterspannungsschwellen liegen über 30,7 V (obere Toleranz der Unterspannungs-Latch des Motion-Gates; Hauptschalter 30,4 V) plus Messfehler. | E2d |
| FW-42 | Bei einem Spannungseinbruch sperrt die Firmware Motion, bevor die Hardware-Latch des Motion-Gates anspricht (Filter 0,1–0,2 s, bei tiefen Einbrüchen ab 23 ms). Startwert: gemessene Spannung (ohne Korrektur des Lasteinbruchs) unter 31,0 V für 20 ms; Zielwert für die Reaktion höchstens 50 ms. | E2d, E11 |
| FW-43 | Die Firmware unterscheidet einen kurzen Einbruch durch Laststrom von einem leeren Akku. Sie nutzt dafür Spannung und Strom gemeinsam; der angenommene Quellwiderstand ist ein Parameter. | E2d |
| FW-44 | Überspannung: Motion bei 45,0 V stoppen (Startwert). Die Hardware stoppt Motion bei 45,7–46,3 V selbst; steigt die Spannung schnell, kann sie vor der Software ansprechen. Die Firmware erkennt das am gelöschten Latch (`MOTION_ARMED_SENSE`, `CHOP_FAULT_N`) und protokolliert es. | CHOP-004, E2e |
| FW-45 | Ladezustand: Die Firmware schätzt den Ladezustand in Prozent aus Entladestrom (INA228) und Ladestrom (Hall-Sensor, FW-94). Unter der Rückfahrschwelle gilt Stufe 2 „zur Ladestation" (FW-40). Die Akkukapazität ist ein Parameter und wird über einen vollständigen Lade- und Entladezyklus eingelernt; solange sie nicht eingelernt ist, gelten nur die Spannungsstufen. Widersprechen sich Ladezustand und Spannung, gilt die vorsichtigere Stufe. Umsetzung: `contracts/hardware/pmu-battery.md`. | E11 |

### Strom

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-50 | Warnung über 45 A nach 1 s, geordneter Stopp über 50 A nach 2 s ohne Unterbrechung (Startwerte). Bleibt der Strom während eines geordneten Stopps 1 s ohne Unterbrechung darüber, sperrt die Firmware sofort: Räder und Lift stehen dann, das ist ein Fehler. Zusätzlich der Mittelwert über 5 s mit denselben Schwellen: über 45 A Warnung, über 50 A geordneter Stopp mit Quittung, weil kurze Lücken im Strom die 2 s sonst immer neu beginnen lassen. Das hält den Dauerstrom des BMS (50 A) ein. | SW-001 |
| FW-51 | Zwischen 50 und 58 A stoppt die Software nach 2 s. Darüber schaltet das Motion-Gate selbst nach 0,11–0,21 s ab (Schwelle 58–66 A); die Software greift dort nicht vorher ein. | Grundsatz |
| FW-52 | Ruhestromprüfung: Ist Motion eingeschaltet, aber keine Bewegung angefordert, und liegt der Motion-Strom (`MOTION_IMON_ADC`) länger als die Prüfzeit über der Ruhestromschwelle, meldet die Firmware einen Fehler, legt die Arme ab und sperrt Motion (FW-64). Hält die dünnste Leitung den Strom bis dahin nicht aus (1,0 mm²: bei 20 s über 24,5 A), sperrt sie sofort. Die Schwelle liegt über dem gemessenen Haltestrom im Stillstand und möglichst unter der Belastbarkeit der dünnsten Leitung (Lift-Wandler, 1,0 mm², rund 13 A). Die Abgänge haben keine eigenen Sicherungen (E3); diese Prüfung ist der einzige Schutz gegen einen schleichenden Leitungsfehler unter 50 A, und sie wirkt nur im Stillstand. | E3 (GP-19) |
| FW-53 | Strom neben den Antrieben: Liegt der Akkustrom bei offenem Gate länger als 1 s um mehr als 11 A (nach Zweipunktabgleich 10 A) über dem Motion-Strom, stoppt die Firmware geordnet. Fließen bei gesperrtem Gate länger als 1 s mehr als 8 A aus dem Akku, öffnet sie den Hauptschalter sofort. | SW-001 |
| FW-54 | Rückstrom in den Akku ab 0,5 A länger als 0,3 s melden und die Rückladung protokollieren; bei mehr als 3 As oder bei Wiederholung innerhalb von 10 min geordnet stoppen. | BAT-003, Entscheidung 2026-12-23 |

### Motion-Freigabe

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-60 | Motion wird nie selbsttätig freigegeben: nicht nach Einschalten, Neustart, Bereitmeldung oder Fehlerbehebung. | SW-003 (gesperrt) |
| FW-61 | Freigabe in zwei Schritten: steigende Flanke an `ESP_MOTION_RESET` setzt das Hardware-Latch, `ESP_MOTION_REQUEST` öffnet das Gate. Die Firmware prüft über `MOTION_ARMED_SENSE`, ob das Latch gesetzt ist. | Stromlaufplan Seite 9 |
| FW-62 | Ein von der Hardware gelöschtes Latch wird nur nach bewusster Anforderung neu gesetzt, nie in einer Schleife. | MOT-001 (gesperrt) |
| FW-63 | Nach der Freigabe wartet die Firmware, bis `MOTION_BUS_ADC` die Busspannung erreicht hat (Rampe nach A3: rund 47 ms), bevor sie „bereit" meldet. | E2a |
| FW-64 | Geordnetes Sperren: beim Herunterfahren, Laden, Unterspannungsstufe 3, Temperaturstufen 2 und 3, ungültigen Platinenfühlern, ausgefallenen oder unglaubwürdigen Messwerten und den übrigen Ereignissen mit `stopp: geplant`. Die Firmware bittet Linux, die Arme abzulegen, und sperrt Motion, sobald Linux die Arme neu als abgelegt und alle Antriebe als stehend meldet, spätestens nach der Höchstzeit (20 s). Eine Meldung aus der Zeit vor der Bitte zählt nicht. Räder und Lift muss die Robotersoftware in dieser Zeit selbst anhalten. Alle anderen Stopps sperren sofort, auch während des Ablegens; dabei fallen die Arme. Verhalten: `contracts/hardware/pmu-behavior.md`. | E4a, Nachtrag 2026-12-23 |
| FW-65 | Prüfung des Motion-Schalters, solange das Gate gesperrt ist: Liegt der Motion-Bus über 12 V, muss er in jeder Prüfzeit (5 s) um mindestens 1 V weiter fallen; sonst gilt der Motion-Schalter als defekt. Das erkennt auch teilweise durchlegierte MOSFETs. Neue Freigabe erst, wenn der Bus unter 12 V liegt, oder wenn Linux alle Antriebe als abgeschaltet meldet und der Bus seit 3 s fällt. | E4b (GP-20) |
| FW-66 | Bei defektem Motion-Schalter: keine Freigabe mehr, Fehler anzeigen und nichtflüchtig speichern; Linux schaltet alle Antriebe über CAN ab, dann geordnetes Herunterfahren. Meldet Linux das Abschalten der Antriebe nicht innerhalb der Frist, löst die Firmware `ESP_MAIN_HOLD` sofort. Beim nächsten Einschalten wird erneut geprüft; der gespeicherte Fehler wird nur durch eine bewusste Service-Quittung gelöscht. | E4b (GP-20), FW-14 |

### Fehler lesen, anzeigen, protokollieren

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-70 | Eingänge auswerten: `MAIN_FAULT_GPIO_N`, `MOTION_FLT_N`, `MOTION_TEMP_FLT_N`, `CHOP_FAULT_N`, `CHOP_ACTIVE_N`, `INA_ALERT_N`. | Stromlaufplan Seite 10 |
| FW-71 | LED ohne Linux, höchstens 1 A (Begrenzer im Kabel): OFF, BOOTING, SELF_TEST, READY, READY_LIMITED, OPERATING, FAULT, SHUTTING_DOWN. | CTRL-004, Vertrag `customer-power-on` |
| FW-72 | Ursache jeder Abschaltung und jedes Motion-Stopps nichtflüchtig protokollieren, mit Messwerten zum Zeitpunkt des Ereignisses. | `CURRENT_STATE.md`, Schritt 6 |
| FW-73 | `CHOP_ACTIVE_N` sagt nur, ob der Chopper in den letzten 10 ms gearbeitet hat; Einschaltdauer und Häufigkeit gibt das langsame Optokoppler-Signal nicht her, die Zähler sind ein Anhalt. Belastung der Bremswiderstände nach FW-88. | SIMULATION.md |
| FW-74 | Der Chopper wird aus dem Motion-Bus versorgt und meldet „bereit“ (IO48) erst nach dem Öffnen des Gates. Die PMU meldet die Antriebe erst als freigegeben, wenn die Bereitmeldung innerhalb `chop_ready_wait_ms` nach dem Hochlaufen da ist; sonst schließt sie sofort, bevor sich etwas bewegt. Fällt die Meldung im Betrieb weg: Fehler, geplanter Stopp (FW-64), über `ov_no_chopper_stop_mv` sofort. | E13 (GP-18), 2026-12-19 |
| FW-75 | Datenschreiber: Ereignisprotokoll, Aufzeichnungen um jeden Stopp oder Fehler (10 s fein, 120 s grob) und Verlauf im Flash; Aufbau in `contracts/hardware/pmu-recorder.md`. | Wunsch des Projektinhabers 2026-12-19 |

### Laden

Ab Revision A3. Grundlage: Entscheidung E10 (Ladestation mit Kontakten, Hall-Stromsensor an der Ladeseite des Akkus).

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-90 | Der Ladestrom wird über den Hall-Sensor an IO8 gemessen. Liegt er länger als die Erkennungszeit über der Ladeschwelle, gilt der Zustand „Laden". | E10 |
| FW-91 | Beim Wechsel in „Laden" meldet die Firmware das an Linux, damit die Fahrt kontrolliert endet und die Arme abgelegt werden, und sperrt danach Motion (FW-64). Solange „Laden" gilt, setzt sie weder das Freigabe-Latch noch `ESP_MOTION_REQUEST`. | E10 |
| FW-92 | Liegt der Ladestrom länger als die Freigabezeit unter der Ladeschwelle, endet „Laden" und die Sperre fällt weg. Das Ende des Ladens gibt Motion nicht selbst frei: Losfahren setzt wie sonst eine Anforderung der Ablaufsteuerung voraus. | E10, SW-003 |
| FW-93 | Liegt das Sensorsignal unter dem gültigen Bereich (Leitungsbruch, fehlende Versorgung), ist Laden nicht mehr erkennbar: Die Firmware legt die Arme ab, sperrt Motion geordnet (FW-64) und nimmt keine neue Freigabe an. Über dem Bereich kann Fremdspannung am Sensorkabel anliegen: Fehler, ebenfalls geordnet sperren; 47 kΩ schützen den Eingang. Rückfallweg ohne Sensor: `charge_sensor_present` = 0; geladen wird dann nur bei ausgeschaltetem Roboter (R304 siehe E2f, sonst `pmu-battery.md`). Der Nullpunkt wird kalibriert, wenn sicher nicht geladen wird. | E10 |
| FW-94 | Der Ladestrom wird für die Ladezustandsschätzung mitgezählt, weil der INA228 ihn nicht sieht, und mit Zeitstempel protokolliert. | E10, MON-001 |
| FW-95 | Solange die Ladestation den Rechner versorgt, bleibt Motion gesperrt, auch ohne Ladestrom: Die Kontakte stehen dann unter Spannung. Erkennung: gültiges Lebenszeichen und unter 0,1 A aus dem Akku für 3 s; Ende nach der Freigabezeit über 0,3 A. Ein freigegebener Antrieb stoppt geordnet (FW-64), „Abschalten bei Nichtgebrauch“ ruht. Nur mit eingestelltem Ladestromsensor. | Ladestation, 2027-01-01 |
| FW-96 | Nach dem Einschalten vergleicht die Firmware den gezählten Ladezustand einmal mit der Ruhespannung und hebt ihn an, wenn der Akku deutlich voller ist (mehr als 10 Punkte). Sie senkt ihn nie. Grund: Im ausgeschalteten Zustand wird nicht gezählt. | Ladestation, 2027-01-01 |
| FW-97 | Liegt der Systembus bei gesperrten Antrieben 5 s lang mehr als 1,0 V über dem Akku, speist die Ladestation über eine defekte Diode an `J9` oder `J10` zurück: Fehler melden. Die Prüfung des Hauptschalters (FW-87) wartet so lange. | Ladestation, 2027-01-01 |

### Kommunikation und Service

| Nr. | Anforderung | Quelle |
|---|---|---|
| FW-80 | CAN mit 1 Mbit/s, klassisches CAN; die PMU ist ein Teilnehmer neben zwölf Gelenkantrieben. Nachrichten, Kennungen und Abläufe: `contracts/hardware/pmu-can-interface.md` (Entwurf 2026-12-18). | COM-001 |
| FW-81 | Service-Zugang über UART an J21. Erstes Aufspielen und Rückfallweg: in der Werkstatt bei ausgeschaltetem Roboter, ESP32 über externe 5 V an J11 versorgt; Anleitung offen (GP-21). | Stromlaufplan Seite 10, E12 |
| FW-82 | Update im Betrieb: Die Firmware empfängt ein neues Programm von Linux über CAN (Entscheidung 2026-12-18) und schreibt es in den zweiten Programmbereich. Voraussetzungen: Motion gesperrt und Arme abgelegt (FW-64); waren die Antriebe seit dem Start der PMU nie freigegeben, bestätigt das die Person an der Service-Seite, weil die Gelenke ohne Strom nichts melden. Linux bestätigt das Update. Vor dem Umschalten prüft die Firmware die Prüfsumme des Programms (keine Signatur, E13). Umsetzung: `contracts/hardware/pmu-update.md`. | E12 (GP-21), E13 |
| FW-83 | Neustart nach dem Update ohne Abschaltung: Die Firmware setzt `ESP_MAIN_HOLD`, friert den Ausgang mit der Haltefunktion des ESP32-S3 ein (`gpio_hold_en`) und startet neu. Das neue Programm konfiguriert den Ausgang wieder und löst danach die Haltefunktion. Bestätigt sich das neue Programm nicht innerhalb einer Frist, startet der ESP32 das vorherige Programm (Rückfall). Motion bleibt nach dem Neustart gesperrt (FW-60). | E12 (GP-21), SW-003 |
| FW-84 | Parameter über CAN lesen und schreiben: Schreiben wirkt sofort und nur bis zum Neustart („ausprobieren“), Speichern übernimmt alle aktiven Werte, Rückkehr zum gespeicherten Satz oder zu den Startwerten. Grenzen und Regeln aus `contracts/hardware/pmu-parameters.yaml` prüft die PMU bei jedem Schreiben. Jede Änderung kommt mit altem und neuem Wert ins Protokoll. Schutzgrenzen sind auch bei laufenden Antrieben änderbar, außer der Schalter `protection_change_motion_off` ist gesetzt. | Entscheidung 2026-12-18 |
| FW-85 | Sicherer Neustart: Nach jedem Start und im Absturzpfad gehen `ESP_MOTION_REQUEST`, `ESP_MOTION_RESET` und `ESP_WDI` zuerst auf low, `ESP_MAIN_HOLD` bleibt gesetzt. Eine hängende Hauptschleife startet den ESP32 neu. Nach drei Abstürzen ohne 10 min Betrieb dazwischen fährt die PMU den Roboter geordnet herunter. | Vertrag `pmu-behavior` |
| FW-86 | Selbstprüfung der Löschkette: Nach jedem Start und jedem Stopp bedient die Firmware `ESP_WDI` erst wieder, wenn der Freigabespeicher gefallen ist. Bleibt er 2,0 s gesetzt, oder bleibt er trotz offener Not-Halt-Schleife gesetzt, ist Motion bis zum nächsten Start gesperrt. | Vertrag `pmu-behavior` |
| FW-87 | Prüfung des Hauptschalters: Nach dem Lösen von `ESP_MAIN_HOLD` prüft die Firmware, ob Akkustrom und Systembus verschwinden. Öffnet der Schalter nicht, meldet sie das, speichert es und sperrt Motion bis zur Service-Quittung. Öffnet die Hardware den Hauptschalter von selbst, löst die Firmware die Selbsthaltung. | E4b, FW-14 |
| FW-67 | Freigabe auf einen Kurzschluss: Vom Öffnen des Motion-Gates bis zum Ende der Einschaltrampe misst die Firmware den Motion-Strom alle 0,2 ms und schließt das Gate über 15 A sofort. Fehlt die Rampe (Bus nach höchstens 20 ms oben), sperrt sie ebenfalls. Keine neue Freigabe ohne Quittung. | GP-19, E3 |
| FW-88 | Bremswiderstände überwachen: Stromvergleich vor und nach dem Öffnen des Gates, Dauerbetrieb des Choppers bei Entladung, Fühler J15 mit Warnung ab 68 °C und geordnetem Stopp ab 75 °C, Aussetzer und Festhängen der Bereitmeldung. Ein ungültiger Fühler verhindert nur eine neue Freigabe. | FW-73, FW-74 |
| FW-68 | Motion-Bus im Betrieb: Liegt er 20 ms lang mehr als 4 V unter dem Systembus, sperrt die Firmware das Gate; neue Freigabe nur mit Quittung. Danach setzt Linux Grenzwerte und Nullbezug der Antriebe neu. | E4b |
| FW-69 | Freigabe sichtbar machen: Vor jeder Freigabe blinkt der Streifen `motion_warn_ms` (2 s) bei geschlossenem Gate; solange die Antriebe freigegeben sind, blinken seine Enden. Nach `idle_lock_min` (5 min) ohne Bewegung warnt er ebenso, dann wird geordnet gesperrt (FW-64). | Entscheidung 2026-12-23 |

## 3. Was die Firmware über die Platine wissen muss

Feste Hardware-Grenzen (3.1), Anschlüsse des ESP32 (3.2) und Messbereiche (3.3) stehen in `FIRMWARE_PLATINENDATEN.md`.

## 4. Startwerte der Parameter

Alle Parameter mit Startwert, Grenzen und Quelle stehen jetzt in `contracts/hardware/pmu-parameters.yaml` (Stand 2026-12-18); die Tabelle, die hier stand, ist dorthin übernommen. Prüfung: `python3 tools/contracts/check_pmu_parameters.py`. Noch zu messen: Ruhestrom im Stillstand (Startwert 12 A, höchstens 13 A), Akkukapazität, Entladung des Motion-Busses (FW-65), Quellwiderstand von Akku und Leitung.

## 5. Offene Punkte

- Entladekurve und Kapazität des echten Akkus messen; danach die Startwerte der Stufen (FW-40, FW-42) und die Rückfahrschwelle (FW-45) abstimmen. Prüfen, ob die Reserve zwischen Stufe 2 und Stufe 3 für die längste Fahrt zur Station reicht.
- Ruhestromprüfung (FW-52): Haltestrom im Stillstand messen. Ob keine Bewegung angefordert ist, meldet Linux im Lebenszeichen (Kennzeichen MOTION_IDLE, Vertrag). Liegt der Haltestrom nahe 13 A, schützt die Prüfung den Lift-Abgang nicht. Zu prüfen: Melden die Antriebe ihren Strom über CAN, kann die Firmware ihn mit dem Motion-Strom vergleichen und einen Leitungsfehler auch während der Bewegung erkennen.
- Ladeerkennung: Projekt Ladestation; LED-Anzeige für „Laden“ offen.
- Ablegen der Arme (FW-64): Ablageposition, Meldung von Linux an die Firmware, Verhalten, wenn ein Arm etwas hält. Lift und Räder halten ohne Strom, Spindel und Getriebe sind selbsthemmend (Projektinhaber, 2026-12-25).
- Prüfung des Motion-Schalters (FW-65): Entladekurve des Motion-Busses messen. Ebenso die der Räder und des Lifts (FW-23), im Stand und mit drehenden Rädern.
- CAN-Nachrichten: Entwurf `contracts/hardware/pmu-can-interface.md`, Durchsicht durch den Projektinhaber offen.
- Werkstatt-Anleitung für das erste Aufspielen (FW-81, GP-21): Entwurf `rev-a5-layout-280x260/PRUEFSTAND_ANLEITUNG.md`. Update im Betrieb (FW-82, FW-83): Übertragungsweg CAN; am Prototyp messen, dass `ESP_MAIN_HOLD` über den Neustart gehalten wird.
- Temperaturstufen 60/70/80 °C (Startwerte); NTC bis 24 K unter der wärmsten Stelle.

## Änderungsverlauf

| Datum | Änderung |
|---|---|
| 2027-01-01 | FW-95 bis FW-97 für die Ladestation; Ladestromsensor TMCS1108A2U ohne Widerstand in der Signalleitung. |
| 2026-12-27 | Platine A5: FW-23 neu, FW-22 ohne die Fahrsperre: Räder und Lift verlieren immer ihren Strom, freie Arme behalten ihren; ausgeschaltet. |
| 2026-12-27 | FW-22: Arme halten ohne Rechner, solange Räder und Lift gesperrt sind; ausgeschaltet. Der Hauptschalter öffnet nach „Linux fährt aus“ erst, wenn Motion gesperrt ist. |
| 2026-12-25 | Arme zuerst ablegen, wo die Zeit reicht: FW-50, FW-52, FW-93 und der zu warme Hauptschalter stoppen geordnet; Höchstzeit 20 s (FW-64), Frist für das Herunterfahren 100 s (FW-12). FW-15: Das Blitzen endet nach 5 s, dann loslassen. |
| 2026-12-23 | FW-15: Taster 3 s Warnung, 5 s aus. FW-69. Akkustufen angehoben, FW-16. FW-64 erweitert, FW-50: Mittelwert, FW-93: fehlendes Signal stoppt geordnet. |
| 2026-12-23 | FW-85, FW-86: sicherer Neustart, Selbstprüfung der Löschkette. Platine A4: Messbereiche (3.3), Faktor der Akkuspannung, Fühler J15, Ladestromsensor mit 47 kΩ in der Signalleitung, zwei gleiche Abtastungen an IO35, IO47 und IO21. |
| 2026-12-06 bis 2026-12-18 | Angelegt nach dem Grundsatz „Software zuerst, Hardware als Rückfallebene“; ergänzt um E2 bis E4, E10 bis E13 und die Beschlüsse vom 2026-12-18. Einzelheiten: Git-Verlauf. |
