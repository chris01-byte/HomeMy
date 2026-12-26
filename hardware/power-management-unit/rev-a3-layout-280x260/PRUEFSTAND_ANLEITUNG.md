# Prüfstand-Anleitung PMU Rev A3: Firmware aufspielen und ohne Motoren prüfen

Stand 2026-12-19, **Entwurf, noch nie durchgeführt.** Werte unter „Soll“ stammen aus Vertrag, Stromlaufplan und Simulation; erst die Messung am Prototyp bestätigt sie.

Diese Anleitung ist der Firmware-Teil der motorlosen Inbetriebnahme. Sie ersetzt nichts aus `../DESIGN_REVIEW_AND_BRINGUP.md` (Stufen T0–T8, Freigaben E0–E2) und `../verification-plan.md` (V1–V5), sondern bleibt in deren Grenzen:

| Stufe hier | entspricht | Aufbau |
|---|---|---|
| A – erstes Aufspielen | T1 | nur 5 V an J11, kein Hauptpfad |
| B – Firmware mit Hauptpfad, Antriebe gesperrt | T2 (erster Haupttest), T6, T7 | Labornetzteil höchstens 42 V / 1 A am Akkueingang, 5 V an J11 |
| C – alles mit eingeschaltetem Motion-Bus | T2 (Motion-Aufbau), T3, T5, danach E2 | **eigene Freigabe**, hier nur aufgelistet |

Voraussetzung für A: T0 (unbestromte Sichtprüfung und Messung) ist bestanden und protokolliert.

## 0. Grundregeln

- **Kein Akku.** E0 (Sicherung, Verdrahtung, BMS) ist offen; nur Labornetzteile mit eingestellter Strombegrenzung.
- **Antriebe bleiben gesperrt.** In dieser Anleitung wird nie „Antriebe freigeben“ gedrückt. Der Dienst meldet am echten Bus den Linux-Zustand „Selbsttest“; damit lehnt die PMU jede Freigabe ab. J3–J7 (Antriebe), J8 (Hub-Wandler) und J12 (Bremswiderstand) bleiben leer, J9 und J10 (Wandler für PC und 5 V) ebenfalls.
- **Abbrechen** bei unerwartetem Einschalten eines Gates, selbsttätigem Wiederanlauf, falscher Polarität, Messfehler, Überhitzung, Ansprechen einer TVS-Diode oder zusammenbrechender Versorgung: Netzteile aus, Restspannung messen, Befund festhalten, erst nach Durchsicht weiter (`../DESIGN_REVIEW_AND_BRINGUP.md`, „Records and stop criteria“).
- Jeder Schritt kommt ins Protokoll (Abschnitt 6). Fotos und Bildschirmfotos bleiben auf dem eigenen Rechner.

## 1. Was gebraucht wird

| Gerät | Einstellung, Hinweis |
|---|---|
| Labornetzteil für den Akkueingang | 0–42 V, Strombegrenzung; Stufe B: 36,0 V, 1,0 A |
| Labornetzteil 5 V für J11 | 5,0 V, Strombegrenzung 0,5 A (Stufe A), 1,0 A mit LED-Streifen |
| USB-UART-Adapter **3,3 V** | nur GND, TX, RX anschließen, nie seine Versorgung; möglichst über einen USB-Isolator |
| Isolierter USB-CAN-Adapter (SocketCAN) | eigenen 120-Ω-Abschluss einschalten (die PMU schließt das andere Ende fest ab), Kabel JST GH 4-polig an J16 |
| Linux-PC oder -Laptop | Repository, Python 3 mit PyYAML, Dienst `src/homemy_pmu_service` |
| Rechner mit ESP-IDF v5.5 | zum Bauen und Aufspielen (`firmware/pmu-esp32/README.md`) |
| Multimeter, Oszilloskop 2 Kanäle | Spannungen; Selbsthaltung beim Neustart (TP33 und Systembus) |
| Taster an J20 | Einschalttaster (Pin 1 gegen Pin 2) |
| Drahtbrücke für J22 | Not-Halt-Schleife: Pin 1 mit Pin 2 verbinden = geschlossen |
| 10-kΩ-Widerstand an J15 | ersetzt den Fühler des Bremswiderstands (zeigt rund 25 °C) |
| Ladestromsensor an J24 | Pololu 5240, oder Ersatz: zwei 10-kΩ-Widerstände von Pin 1 und Pin 3, Mittelpunkt an Pin 2 (1,65 V = kein Strom) |
| Kurzer LED-Streifen an J18 | 8 LEDs WS2812B oder SK6812 (Pin 1 +5 V, Pin 2 Daten, Pin 3 Masse) |

Anschlüsse (A3-Netzliste): J21 Pin 1 Masse, Pin 2 RX des ESP32 (an TX des Adapters), Pin 3 TX des ESP32 (an RX des Adapters), Pin 4 `ESP_BOOT_N`, Pin 5 `ESP_CHIP_EN`. J11 Pin 1 +5 V, Pin 2 Rückleiter. J1 Akku plus, J2 Akku minus. Die UART-Leitungen an J21 sind erst verbunden, wenn die 3,3 V stehen (Umschalter U65).

## 2. Firmware bauen

```bash
cd firmware/pmu-esp32
. $IDF_PATH/export.sh
idf.py -B build/esp32 build
```

Für die Update-Prüfungen in Stufe B zwei weitere Fassungen mit anderer Versionsnummer:

```bash
idf.py -B build/esp32-0.1.1 -DPROJECT_VER=0.1.1 build
```

```bash
idf.py -B build/esp32-0.1.2 -DPROJECT_VER=0.1.2 build
```

## 3. Stufe A: erstes Aufspielen (nur 5 V an J11)

Aufbau: nur das 5-V-Netzteil an J11, UART-Adapter an J21, sonst nichts angeschlossen.

1. 5 V einschalten. Stromaufnahme notieren (erwartet: einige 10 mA bis rund 150 mA; mehr als 300 mA: abbrechen).
2. Download-Modus: J21 Pin 4 mit Pin 1 verbinden (Brücke), dann J21 Pin 5 kurz mit Pin 1 verbinden und wieder lösen (Neustart). Der ESP32 wartet jetzt auf das Aufspielen.
3. Flash ganz löschen und Firmware aufspielen (Port unter Linux z. B. `/dev/ttyUSB0`, am Mac `/dev/cu.usbserial-…`):

```bash
python -m esptool --chip esp32s3 -p /dev/ttyUSB0 -b 460800 --before no_reset --after no_reset erase_flash
```

```bash
cd build/esp32 && python -m esptool --chip esp32s3 -p /dev/ttyUSB0 -b 460800 --before no_reset --after no_reset write_flash @flash_args
```

4. Brücke an Pin 4 entfernen, Pin 5 kurz gegen Pin 1 (Neustart), Ausgabe mitlesen:

```bash
python -m serial.tools.miniterm /dev/ttyUSB0 115200
```

5. Erwartet in der Ausgabe: `App version: 0.1.0`, `pmu: firmware 0.1.0, start normal`, keine Zeile `INA228 not found` und kein Neustart in Schleife.
6. Erwartet danach: Weil am Akkueingang 0 V liegen, meldet die PMU nach rund 5 s Unterspannung Stufe 3 und fährt herunter. In dieser Stufe ist das richtig (in der Simulation nachgestellt).
7. CAN-Adapter an J16, Abschluss am Adapter ein. Auf dem Linux-PC:

```bash
sudo ip link set can0 up type can bitrate 1000000
```

```bash
candump can0
```

Erwartet: Rahmen 0x302 (Zustand) alle 100 ms, 0x310–0x314 (Messwerte), 0x300 (Ereignisse). Keine Rahmen: Bitrate, Abschluss, Kabel, `CAN_STB` (IO41 muss low sein).

## 4. Stufe B: Hauptpfad mit Labornetzteil, Antriebe gesperrt

Aufbau zusätzlich: Netzteil an J1 (+) und J2 (−), 36,0 V, 1,0 A. Taster an J20, Brücke an J22 (Pin 1–2), 10 kΩ an J15, Ladestromsensor oder Ersatz an J24, LED-Streifen an J18 (5-V-Netzteil auf 1,0 A).

**Neustart des ESP32 am Prüfstand:** Hier läuft der ESP32 aus J11, auch wenn der Hauptpfad aus ist. Nach jedem Herunterfahren (Stufe A, B11, B12, B15) bleibt die Firmware im Zustand „ausgeschaltet“, bis sie neu startet; am Roboter wäre der ESP32 dann stromlos. Deshalb vor dem nächsten Einschalten immer zuerst J21 Pin 5 kurz gegen Pin 1 (Neustart), dann den Taster drücken. Das gilt auch zu Beginn von Stufe B: Netzteil am Akkueingang ein, dann Neustart des ESP32.

Auf dem Linux-PC den Dienst starten (Linux-Zustand bleibt „Selbsttest“):

```bash
cd src/homemy_pmu_service
```

```bash
python3 -m homemy_pmu_service --can can0
```

Service-Seite: `http://127.0.0.1:8080/` (vom Mac über den SSH-Tunnel, `src/homemy_pmu_service/README.md`).

| Nr. | Schritt | Soll |
|---|---|---|
| B1 | Netzteil am Akkueingang ein, ESP32 neu starten (J21 Pin 5) | Hauptpfad bleibt aus (Systembus 0 V), obwohl die Firmware `ESP_MAIN_HOLD` setzt: die Halteleitung allein schaltet nicht ein. Akku ≈ 36 V auf der Seite (der INA228 misst vor dem Hauptschalter). Stromaufnahme notieren. |
| B2 | Taster kurz drücken | Hauptpfad ein (Systembus ≈ Netzteilspannung); TP33 (`ESP_MAIN_HOLD`) high; nach 6 s noch ein (Startfenster 4,80–5,27 s überbrückt). |
| B3 | Service-Seite, Übersicht | Akku ≈ Netzteil (mit Multimeter an J1/J2 vergleichen, Abweichung notieren); Systembus ≈ Akku (Abweichung notieren, Abgleich erst in Stufe C); Motion-Bus ≈ 0 V; TH20, TH21, Messchip ≈ Raumtemperatur; Bremswiderstand ≈ 25 °C. |
| B4 | Neue PMU | LED rot blinkend, „Einstellungssatz ungültig“. Einstellungen → Speichern, dann „Fehler quittieren“: LED gelb wandernd (Linux „Selbsttest“), Antriebe bleiben gesperrt. |
| B5 | LED-Test (grün, 5 s) | alle 8 LEDs grün, danach wieder gelb wandernd; Farben in richtiger Reihenfolge (sonst andere LED-Art, notieren). |
| B6 | Ladestrom-Nullpunkt abgleichen (Ersatz oder Sensor ohne Strom), dann Speichern | Ladestrom ≈ 0,00 A; Einstellung „Hall-Sensor: Nullpunkt“ ≈ 1650 mV ± 50 mV. |
| B7 | Kabel an J24 abziehen, wieder stecken | nach 0,2 s „Ladestromsensor ungültig“ (Fehler), nach dem Stecken verschwindet er. |
| B8 | Brücke an J22 öffnen, schließen | „Not-Halt-Schleife offen“, Eingang `MOTION_PERMIT_SENSE` 0; danach wieder 1. |
| B9 | Seite Ein-/Ausgänge | alle `…_N`-Fehlereingänge 1, `MOTION_ARMED_SENSE` 0, `CHOP_READY_GPIO_N` 1 (Chopper unversorgt), `BUTTON_INT_N` 1; Ausgänge: `ESP_MAIN_HOLD` 1, Anforderung und Reset 0. |
| B10 | Dienst beenden (Strg+C), nach 10 s wieder starten | innerhalb von 0,5 s „Lebenszeichen von Linux fehlt“, LED rot; nach dem Neustart wieder gelb. Hauptpfad bleibt ein. |
| B11 | Taster kurz drücken | PMU fährt herunter (LED violett), „Herunterfahren angefordert“; nach `shutdown_timeout_s` (90 s) löst sie die Selbsthaltung: Systembus 0 V. Zeit notieren. Danach ESP32 neu starten, Taster. |
| B12 | Taster lang halten (Hardware, ohne Firmware) | Hauptpfad aus nach 4,1–9,5 s, auch bei gesetzter Selbsthaltung; Zeit messen (Tabelle „Button and fault acceptance“). Danach ESP32 neu starten, Taster. |
| B13 | Netzteil langsam senken: 33,4 V | nach 10 s „Unterspannung: Warnung“ |
| B14 | 32,9 V | nach 5 s „Unterspannung: zur Ladestation“, Bitte „zur Ladestation“ |
| B15 | 31,4 V (nicht unter 30,5 V gehen) | nach 5 s Stufe 3, Herunterfahren; Selbsthaltung gelöst nach `shutdown_timeout_s`. Schwellen und Zeiten notieren; danach 36 V, ESP32 neu starten, Taster. |
| B16 | Firmware → Datei `build/esp32-0.1.1/pmu_esp32.bin` → Update starten; Oszilloskop auf TP33 und Systembus | Übertragung (Dauer notieren), Neustart, „Version 0.1.1 läuft und ist bestätigt“. **Systembus bleibt während des Neustarts ein** (FW-83, erste Messung am Prototyp). |
| B17 | Einstellung „Frist für die Bestätigung neuer Firmware“ auf 30 s, Speichern. Dienst beenden. Dann: `python3 -m homemy_pmu_service update --can can0 --file ../../firmware/pmu-esp32/build/esp32-0.1.2/pmu_esp32.bin --no-confirm`, danach den Dienst wieder starten | „installiert, nicht bestätigt“. Nach 30 s startet die PMU selbst neu mit 0.1.1 (Seite Firmware); im Protokoll der PMU (B18) „Update zurückgenommen“ mit Version 0.1.2. Systembus bleibt ein. |
| B18 | Ereignisse → „Letzte 200 Einträge laden“ | alle Schritte sind im Protokoll der PMU, Nummern lückenlos aufsteigend. Bildschirmfoto für das Protokoll. |
| B19 | Abschluss: Taster kurz, warten bis aus; Netzteile aus | Restspannung an Systembus und Motion-Bus messen und notieren. |

Hinweise:
- B11: Der Dienst meldet noch kein „Linux fährt aus“ (POWEROFF_READY); deshalb wartet die PMU die volle Frist. Am Roboter übernimmt das später die Robotersoftware.
- B16 und B17 laufen nur bei gesperrten Antrieben und mit der Meldung „Arme abgelegt“; am Prüfstand sendet der Dienst diese Meldung selbst, am Roboter muss sie stimmen.
- Bleibt nach B17 die Version 0.1.2 aktiv oder schaltet der Hauptpfad beim Neustart ab: abbrechen und notieren. Rückweg: Stufe A (Aufspielen über J21).

## 5. Stufe C: nur mit eigener Freigabe

Erst wenn Stufe B bestanden und durchgesehen ist und der Motion-Aufbau nach T2 (Energie, 940 µF am Chopper-Bus) sowie T5 freigegeben sind. Dann, ohne angeschlossene Antriebe, die Firmware-Teile, die einen eingeschalteten Motion-Bus brauchen:

- Freigabeablauf FW-61 bis FW-66 mit „Antriebe freigeben“, dabei Linux-Zustand „bereit“ (`--linux-state READY` nur für diesen beaufsichtigten Test);
- Chopper-Bereitmeldung nach dem Hochlauf (FW-74) und Ausfall des Choppers;
- Abgleich der Busspannungen (Befehl „Busspannung abgleichen“) und des Motion-Stroms;
- Zeit vom Ausfall des Lebenszeichens bis zum gesperrten Motion-Bus (Software unter 0,5 s; Hardware-Watchdog 1,36–1,84 s als Rückfall);
- Entladekurve des Motion-Busses nach dem Sperren und Schalterprüfung (FW-65; offen: R415);
- Ruhestrom im Stillstand (Startwert der Grenze 12 A).

Antriebe, Arme und Hub danach nur nach E2: ausdrückliche Freigabe einer anwesenden Person, gesicherter Aufbau, erreichbarer Not-Halt, schriftliche Grenze je Versuch (`../../../AGENTS.md`).

## 6. Protokoll

Kopf: Datum, Personen, Platinen- und Bestückungsstand, Firmware-Version und Commit, Netzteile mit Einstellungen, Messgeräte, Raumtemperatur.

| Nr. | Soll | Ist | in Ordnung | Bemerkung |
|---|---|---|---|---|
| A1 | Strom an J11 < 300 mA | | | |
| A5 | Start ohne Fehler, Version 0.1.0 | | | |
| A7 | CAN-Rahmen 0x302 alle 100 ms | | | |
| B1 | Hauptpfad aus; Strom am Akkueingang | | | |
| B2 | Selbsthaltung nach 6 s | | | |
| B3 | Akku: Seite / Multimeter / Abweichung | | | |
| B3 | Systembus: Seite / Multimeter / Abweichung | | | |
| B3 | TH20 / TH21 / Messchip / J15 | | | |
| B4 | Einstellungssatz gespeichert, Fehler quittiert | | | |
| B5 | LED-Farben richtig | | | |
| B6 | Nullpunkt Ladestrom (mV) | | | |
| B7 | Ladestromsensor ungültig erkannt | | | |
| B8 | Not-Halt-Schleife erkannt | | | |
| B9 | Eingänge und Ausgänge wie erwartet | | | |
| B10 | Lebenszeichen-Ausfall erkannt (Zeit) | | | |
| B11 | Herunterfahren, Selbsthaltung gelöst nach (s) | | | |
| B12 | Langer Tastendruck schaltet ab nach (s) | | | |
| B13–B15 | Unterspannung Stufen 1/2/3: Schwelle (V) / Zeit (s) | | | |
| B16 | Update: Dauer (s), Systembus beim Neustart ein | | | |
| B17 | Rücknahme nach (s), Version danach, Systembus ein | | | |
| B18 | Protokoll der PMU vollständig | | | |
| B19 | Restspannungen (V) | | | |

Die Ergebnisse kommen als eigener, datierter Bericht nach `reports/`; abweichende Sollwerte werden nicht in dieser Anleitung nachgetragen, sondern dort begründet.

## 7. Wenn etwas nicht geht

| Beobachtung | Prüfen |
|---|---|
| Keine Ausgabe an J21 | 3,3 V vorhanden? (U65 verbindet erst dann); TX und RX vertauscht; Adapter auf 3,3 V; Baudrate 115200 |
| esptool findet den ESP32 nicht | Brücke an J21 Pin 4 beim Neustart gesteckt; Neustart über Pin 5 erst nach dem Stecken |
| `INA228 not found` | J23 (I2C) frei; Pull-ups R226/R227; 3,3 V am INA228 |
| Kein CAN | Bitrate 1 Mbit/s, ein Abschluss am Adapter, Kabelbelegung J16, `CAN_STB` low |
| Seite zeigt „Tabelle passt nicht zum Vertrag“ | Firmware und Dienst aus demselben Commit verwenden |
| Neustart in Schleife | Ausgabe an J21 sichern; über Stufe A neu aufspielen |
| Hauptpfad geht beim Update-Neustart aus | Abbrechen: Haltefunktion von IO14 wirkt auf dieser Platine nicht wie erwartet (E12, bekannte Grenze) |
