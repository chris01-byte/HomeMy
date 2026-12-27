# Prüfstand-Anleitung PMU Rev A5, Teil 1: Regeln, Geräte, Stufen 0 bis 5

Stand 2026-12-27. **Entwurf, noch an keiner Platine durchgeführt.** Die Sollwerte sind gerechnet ([MESSLISTE.md](MESSLISTE.md)). Die Meldungen der Firmware sind am PC mit demselben Firmware-Kern durchgespielt, Schritt für Schritt wie hier beschrieben.

**Diese Anleitung ist keine Freigabe.** Jede Stufe unter Spannung braucht die Bestromungsfreigabe des Projektinhabers, ab Stufe 8 zusätzlich eine eigene Freigabe durch eine anwesende Person. Alle Freigaben in [release-status.json](release-status.json) stehen auf `false`.

Die Stufen 6 bis 10, die Abbauliste, die Bedienung in Kürze und die Fehlertabelle stehen in [Teil 2](PRUEFSTAND_ANLEITUNG_TEIL2.md). Die Nummern laufen durch.

## 1. Reihenfolge

| Stufe | Inhalt | Versorgung | entspricht |
|---|---|---|---|
| 0 | ansehen, stromlos messen, Messdrähte anlöten | keine | V1, T0 |
| 1 | 3,3 V prüfen, Firmware aufspielen, CAN | nur 5 V an `J11` | T1 |
| 2 | Wecken und Taster bei gesperrtem Hauptschalter | 36 V / 20 mA | T1 |
| 3 | Hauptschalter zum ersten Mal ein, danach Elko `C501` | 36 V / 0,1 A, dann 1 A | T2 |
| 4 | Firmware mit Hauptschalter, Antriebe gesperrt | 36 V / 1 A und 5 V | T6, T7 |
| 5 | Schutzstufen am Akkueingang und Systembus | bis 55 V, strombegrenzt | T3 |
| 6 | Abgänge PC und 5 V, Wandler | 36 bis 42 V / 8 A | T4 |
| 7 | Bremschopper bei gesperrtem Motion-Schalter | bis 47 V an `J3` | T5 |
| **8** | **eigene Freigabe:** Motion-Schalter und Schalter für Räder und Lift, ohne Antriebe | 36 V / 3 A | T2, T3 |
| **9** | **eigene Freigabe, Fachperson:** Strom, Wärme, Kurzschluss | Hochstromquelle | V3 |
| **10** | **eigene Freigabe:** Akku | Akku mit Sicherung | E0 |

Eine Stufe beginnt erst, wenn die vorige bestanden und durchgesehen ist. Antriebe kommen erst danach, nach Freigabestufe E2 (`../DESIGN_REVIEW_AND_BRINGUP.md`).

## 2. Regeln

- **Kein Akku** vor Stufe 10. `J3` bis `J8` (Antriebe, Lift) bleiben leer, bis eine Stufe etwas anderes sagt.
- **Nur spannungsfrei stecken und ziehen.** Für `J3` bis `J8` und `J12` außerdem: Motion-Bus unter 5 V. Ausgenommen sind nur `J14`, `J15`, `J20` und `J22` (höchstens 3,3 V), wenn ein Schritt es verlangt.
- **Ausgeschaltet heißt nicht spannungsfrei.** Die Akkuseite führt immer Spannung, der Motion-Bus bleibt minutenlang geladen. Vor jedem Eingriff: Netzteile aus und abziehen, fünf Minuten warten, `J1` gegen `J2`, `TP6` gegen `TP15` und `TP10` gegen `TP15` messen. Über 5 V mit 100 Ω / 10 W entladen.
- **Masse:** Alle Masseklemmen gehören an die Drahtbügel `TP15` oder `TP16`, nie an `J3`, `J5`, `TP5`, `TP9` oder eine Kühlfahne. Spannungen, die nicht gegen Minus gemessen werden, nur mit Differenztastkopf. Am Akku nur mit Differenztastkopf. Rechner immer über USB-Isolator.
- **Messen:** Nur an den Kontakten aus der Messliste, Abschnitt 3. Vorher prüfen, dass das Messgerät auf Spannung steht und die rote Leitung nicht in der Strombuchse steckt.
- **Netzteil:** Spannung und Strom offen einstellen, Überspannungsschutz setzen (5,5 V für `J11`, 43 V für den Akkueingang, höher nur in Stufe 5 und 7), Polung am Kabelende messen, erst dann spannungsfrei anschließen.
- **Abbrechen** bei unerwartetem Einschalten, selbsttätigem Wiederanlauf, falscher Polung, Werten außerhalb des Sollfensters, Hitze, Geruch oder einbrechender Versorgung: Netzteile aus, Restspannung messen, Befund aufschreiben, erst nach Durchsicht weiter. Nach jedem Zwischenfall gilt [WARTUNG.md](WARTUNG.md), Abschnitt 3.
- Aufschreiben: Datum, Personen, Platinennummer, Firmware-Version und Commit, Geräte, Raumtemperatur, jeder Istwert. Der Bericht kommt datiert nach `reports/`. Fotos und Bildschirmfotos bleiben auf dem eigenen Rechner.

## 3. Geräte

| Gerät | Hinweis |
|---|---|
| Netzteil A, 0 bis 60 V, 10 mA bis 3 A einstellbar | Akkueingang `J1` (+), `J2` (−) |
| Netzteil B, 0 bis 60 V, bis 5 A | zweite Einspeisung in Stufe 5 und 7; in Stufe 6 und 7.8 zusammen mit A (je über eine Schottky-Diode) oder eine Quelle mit mindestens 8 A |
| Netzteil 5 V, 1 A | `J11` Pin 1 (+), Pin 2 (−) |
| Elektronische Last, 60 V, 10 A | Stufe 6 |
| Oszilloskop ab 100 MHz, vier Kanäle; zwei Differenztastköpfe für mindestens 100 V Gleichtakt | |
| Zwei Multimeter, eines in Reihe zum Netzteil; Milliohm-Messung mit vier Leitungen | |
| USB-UART-Adapter **3,3 V** und USB-Isolator | `J21` Pin 1 Masse, Pin 2 RX des ESP32, Pin 3 TX des ESP32; nie die Versorgung des Adapters anschließen |
| Isolierter USB-CAN-Adapter mit eigenem 120-Ω-Abschluss; zweiter Abschluss 120 Ω im Stecker an `J17` (Pin 1–2) | `J16`: Pin 1 CAN_H, 2 CAN_L, 3 Masse. Stromlos 60 Ω zwischen Pin 1 und 2 |
| Linux-Rechner mit dem Repository, Python 3 mit PyYAML, ESP-IDF v5.5 | |
| Taster an `J20` (Pin 1, 2), Drahtbrücke an `J22` (Pin 1 nach Pin 3), ab Stufe 8 der echte Stopp-Taster | `J22` Pin 2 ist Masse |
| Je ein 10-kΩ-Widerstand an `J14` und `J15` | ersetzt die Fühler der Bremsbank (zeigt rund 25 °C) |
| Kurzer LED-Streifen mit 8 LEDs an `J18` | Pin 1 +5 V, 2 Daten, 3 Masse |
| Bedrahtete Widerstände 0,25 W: 330 Ω; 1; 1,3; 1,8; 2,2; 3; 3,9; 10; 33; 47; 2 × 68 kΩ; Widerstandsdekade; eine 1,5-V-Zelle im Halter | Funktionsproben |
| 100 Ω / 10 W; 1 kΩ / 2 W; 33 Ω / 50 W; 1 Ω / 100 W; 0,1 und 0,3 Ω / 10 W; Messwiderstand 10 mΩ; zwei Schottky-Dioden 100 V / 5 A; Kondensatoren 100 µF, 4,7 mF und 22 mF, je 63 V; LCR-Messgerät bis 100 kHz | |
| MOSFET-Schalter 100 V mit Impulsgeber, 2 bis 50 ms | Schritte 5.12, 6.5, 6.6, 7.10; dazu 4,7 Ω / 50 W für 5.13 |

**Firmware bauen** (in `firmware/pmu-esp32`): Betriebsfassung, zwei Fassungen für die Update-Prüfung und die Prüffassung für Stufe 8.

```bash
. $IDF_PATH/export.sh && idf.py -B build/esp32 build
```

```bash
idf.py -B build/esp32-0.1.1 -DPROJECT_VER=0.1.1 build
```

```bash
idf.py -B build/esp32-0.1.2 -DPROJECT_VER=0.1.2 build
```

```bash
idf.py -B build/bench -DPMU_BENCH=1 -DPROJECT_VER=0.99.0 build
```

## 4. Stufe 0: stromlos

| Nr. | Schritt | Soll |
|---|---|---|
| 0.1 | Mit der Lupe ansehen, Bestückungszeichnung daneben | Punkt und „1“ an `D1`, `D2`, `D501`, `D502`; Aufdruck von `RSH1` und `RSH2` von oben nach unten lesbar, schmale Messflächen von `RSH3` rechts, bei allen dreien alle vier Anschlüsse benetzt; Aufdrucke nach der Tabelle in den Bestückerangaben, besonders `U17` PZAI und `U26` PYZI, `Q1`–`Q10`, `Q601`; keine Brücken an `U1`, `U2`, `U601`, `U602`, `U10`, `U16`, `U23`, `U27`, `U31`, `U50`, `U51`, `U54` |
| 0.2 | Handteile einlöten, ohne `C501`. Danach Flussmittel gründlich entfernen | Reste am Motion-Gate halten die MOSFETs halb offen, Reste an `U51` Pin 2 legen den Watchdog still. `C501` folgt in Stufe 3 |
| 0.3 | Nach dem Einpressen: `J1` gegen `TP15` und gegen `TP16`; jede Klemme ansehen | 310 kΩ; Klemmen liegen plan auf. Unter Spannung folgt die Isolation in 2.1 |
| 0.4 | Messliste, Abschnitt 1 und 2 vollständig | alle Werte im Soll; Istwerte aufheben |
| 0.5 | Mit vier Leitungen: `U2.13` gegen `TP9`; `U601.13` und `C608.2` gegen `TP47`; `U1.2` und `U1.15` gegen `TP5`; `U1.24` gegen `TP6`; `C9.2` und `C29.2` gegen `TP9` | höchstens 0,1 Ω, `U1.24` höchstens 0,15 Ω |
| 0.6 | `U12.1` gegen `TP16`; `U51.2` gegen `TP16` | unter 1 Ω; über 10 MΩ |
| 0.7 | Mit LCR-Messgerät: `C3` und `C10` bei 100 Hz; `C5`, `C12` und `C613` bei 100 kHz (Parallelwert `Cp`) | 33 µF, 10 µF, dreimal 1 nF; deckt auch ein Vertauschen auf |
| 0.8 | Bremsbank am Stecker; danach jede Fühlerader gegen beide Bankklemmen und das Gehäuse | 4,1 Ω ±1 %; über 1 MΩ |
| 0.9 | Drahtbügel an `TP15` und `TP16`; Drähte mit 10 kΩ nach Messliste, Abschnitt 3; ein isolierter Draht an `R29.1` | Drähte festkleben, Enden isolieren, Zahl aufschreiben (Abbauliste) |

## 5. Stufe 1: nur 5 V an J11

| Nr. | Schritt | Soll |
|---|---|---|
| 1.1 | **Erstes Einschalten jeder Platine:** mit 3,4 V beginnen, Strom 0,5 A, langsam auf 5,0 V, dabei `TP14` beobachten | bleibt bei 3,25 bis 3,35 V stehen. **Über 3,45 V sofort aus** (Masse von `U12` fehlt) |
| 1.2 | Strom an `J11` | 10 bis 150 mA; über 300 mA abbrechen |
| 1.3 | Lademodus: `J21` Pin 4 mit Masse verbinden, dann Pin 5 kurz an Masse. Löschen und aufspielen (Befehle unten), Brücke an Pin 4 lösen, Pin 5 kurz an Masse. Masse dafür an `TP16` oder `J22` Pin 2 nehmen, `J21` Pin 1 belegt der Adapter | esptool meldet Erfolg |
| 1.4 | Ausgabe an `J21` lesen (115200 Baud) | `firmware 0.1.0, start normal`, keine Zeile mit `no ADC calibration`, kein Neustart in Schleife |
| 1.5 | `TP22` und `TP43` | `TP22` unter 0,4 V (`U5` meldet den leeren Bus); `TP43` alle 1,5 bis 2,1 s für 0,17 bis 0,23 s low (`U51` arbeitet) |
| 1.6 | CAN: `candump can0` | 0x302 alle 100 ms, 0x310 bis 0x314, 0x300 bei Ereignissen |
| 1.7 | Meldungen abwarten | erwartet und richtig: 0x0505, 0x0415 oder 0x0402, 0x0703, 0x0401, 0x0406, 0x0104, 0x0606; nach 2 s 0x0308; nach 5 s 0x0102 und 0x0103; nach 10 s 0x0101; nach 15 s 0x0506. Danach startet die PMU in den Zustand „aus“ (Streifen dunkel) und meldet dasselbe noch einmal |

```bash
python -m esptool --chip esp32s3 -p /dev/ttyUSB0 -b 460800 --before no_reset --after no_reset erase_flash
```

```bash
cd build/esp32 && python -m esptool --chip esp32s3 -p /dev/ttyUSB0 -b 460800 --before no_reset --after no_reset write_flash @flash_args
```

```bash
sudo ip link set can0 up type can bitrate 1000000
```

## 6. Stufe 2: Wecken und Taster, Hauptschalter gesperrt

`J11` abziehen. Den Draht von `R29.1` (`MAIN_EN`) mit `TP15` verbinden: Der Hauptschalter bleibt dann aus. Vorher stromlos bestätigen, dass dort 13,0 kΩ gegen `TP15` liegen, sonst ist es der falsche Punkt. Taster an `J20`.

| Nr. | Schritt | Soll |
|---|---|---|
| 2.1 | Netzteil A: 20 mA, langsam auf 36 V, dann 42 V | 0,3 bis 0,7 mA. **Über 1 mA abbrechen** |
| 2.2 | `TP17`; `TP19` | 3,24 bis 3,55 V; mindestens 3,0 V. Liegt `TP19` tiefer, zieht `U1` den Fehlerausgang auch gesperrt herunter: anhalten, Fachperson fragen |
| 2.3 | 3 s warten, Taster kurz drücken, `TP18` und `TP6` mitschreiben | `TP18` high für 4,8 bis 5,3 s, danach low; `TP6` bleibt unter 1 V |
| 2.4 | `TP19` über 1 kΩ an `TP16` legen, Taster 10 s halten. **1 kΩ danach wieder abnehmen** | an `TP18` genau **ein** Impuls von 2,4 bis 6,0 ms |
| 2.5 | Netzteil aus, Taster drücken und halten, Netzteil ein | `TP18` bleibt low, bis der Taster losgelassen und neu gedrückt wird |
| 2.6 | Netzteil aus, Draht von `TP15` lösen und isolieren | |

## 7. Stufe 3: Hauptschalter zum ersten Mal ein

`J11` bleibt ab. Ohne laufende Firmware endet jeder Versuch nach höchstens 5,3 s von selbst. Oszilloskop: `TP5`, `TP6` und die Drähte an `R1.1`, `R4.1`, alle gegen `TP15`.

| Nr. | Schritt | Soll |
|---|---|---|
| 3.1 | Netzteil A 36 V / **0,1 A**, 3 s warten, Taster kurz | `TP6` steigt in 2 bis 16 ms auf 36 V, bleibt 4,8 bis 5,3 s, fällt dann von selbst. `R1.1` mindestens 9 V über `TP5`. Strom nach dem Hochlauf unter 10 mA. `TP9`, `TP10` und `TP47` unter 1 V. **Pulsiert `TP6`, sofort aus** |
| 3.2 | 6 s warten, dasselbe mit 1 A | wie 3.1 |
| 3.3 | Während `TP6` an ist: `J9` und `J10`, Pin 1 gegen Pin 2 | folgen in 13 bis 20 ms auf 36 V |
| 3.4 | **Einbruch der 3,3 V:** Taster, nach 1 s die 5 V an `J11` ein, nach weiteren 1 bis 2 s wieder aus | Hauptschalter geht mit den 5 V sofort aus und bleibt ohne neuen Tastendruck aus |
| 3.5 | Spannungsfrei: `C501` einlöten (Plus an `R501`), W2 wiederholen, dann 3.1 mit 1 A | Netzteil bricht kurz ein, ein einziger Hochlauf |
| 3.6 | **Zu früh gedrückt:** Spannung anlegen und in weniger als 0,5 s drücken, `TP19` und `R1.1` mitschreiben. 6 s warten, neu drücken | Der erste Versuch darf fehlschlagen, der zweite gelingt |

Regeln für später: Nach dem Anlegen der Spannung 3 s warten, dann drücken. Nach einem Fehlstart 6 s warten.

## 8. Stufe 4: Firmware mit Hauptschalter, Antriebe gesperrt

Aufbau: Netzteil A 36 V / 1 A, 5 V / 1 A an `J11`, Taster, Brücke `J22` Pin 1 nach 3, je 10 kΩ an `J14` und `J15`, LED-Streifen, CAN. **`J24` bleibt leer:** Der Ladestromsensor gehört zum eigenen Projekt Ladestation.

Dienst starten (vorher einmal `set-password`), Seite `http://127.0.0.1:8080/`. In dieser Stufe nie „Antriebe freigeben“ drücken; der Zustand „Selbsttest“ sperrt sie zusätzlich:

```bash
cd src/homemy_pmu_service && python3 -m homemy_pmu_service --can can0 --linux-state SELF_TEST
```

**So verhält sich die PMU am Netzteil:** Der ESP32 läuft aus `J11` weiter, wenn der Hauptschalter öffnet. Zwei Sekunden danach startet er neu in den Zustand „aus“ (Streifen dunkel). Der nächste Tastendruck schaltet normal ein. Direkt nach einem Start kann einmal 0x0402 oder 0x0415 erscheinen, dann „Fehler quittieren“. 0x0401 verschwindet nur durch einen Neustart; bleibt es danach, abbrechen. **Ausgangszustand:** Wo nichts anderes steht, beginnt jeder Schritt eingeschaltet: 36 V, Taster kurz, 6 s warten, Meldungen quittieren.

| Nr. | Schritt | Soll |
|---|---|---|
| 4.1 | **Zuerst 36 V, dann 5 V ein,** 3 s warten, Taster kurz | `TP6` 36 V, nach 6 s immer noch; `TP33` high; Streifen blinkt rot (0x0703, 0x0606) |
| 4.2 | Einstellungen: „Anzahl LEDs“ 8, „Ladestromsensor vorhanden“ 0, „Speichern“; dann „Fehler quittieren“ | Streifen läuft gelb (Selbsttest); 0x0607 bleibt als Hinweis stehen, bis es einen Ladestromsensor gibt |
| 4.3 | Übersicht mit dem Multimeter vergleichen | Akku gegen `TP2`–`TP15` ±0,1 V; Systembus ±1 V (Abgleich erst Stufe 8); Motion-Bus und „Räder und Lift“ rund 0 V; `TH20`, `TH21`, Messchip Raumtemperatur ±5 K; Bremswiderstand rund 25 °C |
| 4.4 | „LED-Test (grün, 5 s)“ | alle 8 LEDs grün; andere Farbe heißt andere LED-Art, notieren |
| 4.5 | Seite Ein-/Ausgänge | `MOTION_ARMED_SENSE` 0, alle übrigen Eingänge 1; Selbsthaltung 1; Anforderung, Setzimpuls und `ESP_DRIVE_REQUEST` 0 |
| 4.6 | `J22` öffnen und schließen; danach Pin 1 und Pin 3 je kurz mit Pin 2 verbinden | nur `MOTION_PERMIT_SENSE` wechselt, 0x0406; die 3,3 V bleiben stehen |
| 4.7 | **Jede Fehlerleitung einmal**, je 5 s an `TP16`: `TP22` über 330 Ω, `TP23` über 330 Ω, `TP29` über 2,2 kΩ, `TP37` über 1 kΩ, `TP49` über 1 kΩ | 0x0402, 0x0403, 0x0404 (nach 3 s), 0x040A; bei `TP49` wechselt nur `DRIVE_FLT_ESP_N` auf 0, ohne Meldung, solange Räder und Lift nicht angefordert sind. Es wechselt immer **nur der eine** Eingang. Danach „Fehler quittieren“ |
| 4.8 | `J15` abziehen und stecken; `TH20` mit einer Pinzette kurzschließen; `TH21` mit dem Finger wärmen | nach 2 s 0x0308; nach 2 s 0x0304; nur `TH21` steigt |
| 4.9 | Dienst beenden, 10 s warten, starten | Streifen nach 0,5 s rot, 0x0501; `TP43` pulst wie in 1.5; danach wieder gelb. Hauptschalter bleibt ein |
| 4.10 | Taster kurz | 0x0504, Streifen violett; ohne Meldung „Linux ist aus“ nach 100 s 0x0503 und 0x0506, `TP6` fällt, Zustand „aus“ |
| 4.11 | Im Zustand „aus“: Taster kurz | startet normal |
| 4.12 | Taster **8 s halten** | nach 3 s schnelles violettes Blitzen; nach 5 s endet es, 0x050B und aus |
| 4.13 | **Zwangs-Aus der Hardware:** `J21` Pin 5 fest an Masse (ESP32 steht), freies Ende des Drahts an `TP14` mit `TP33` verbinden (Selbsthaltung). Taster kurz; nach 6 s neu drücken und halten | Hauptschalter öffnet nach **8,8 bis 23,3 s**, Zeit notieren; 2 s weiter halten, er bleibt aus. Drähte lösen. Öffnet er nach 25 s nicht: Netzteil aus, `U16` prüfen |
| 4.14 | Im Betrieb `TP19` kurz über 1 kΩ an `TP16` | Hauptschalter sofort aus, bleibt aus; 0x0401, danach 0x0506, dazwischen eventuell 0x0903 |
| 4.15 | Netzteil auf 34,8 V; 34,3 V; zurück auf 36 V; dann 32,8 V | nach 10 s 0x0101; nach 5 s 0x0102; Meldungen gehen weg; nach 5 s 0x0103 und Herunterfahren |
| 4.16 | **Schwacher Akku:** im Zustand „aus“ 31,0 / 32,0 / 33,0 / 33,4 V einstellen, je 6 s warten, Taster kurz | entweder dunkel (Hauptschalter schließt nicht) oder erstes Zehntel des Streifens blinkt rot, 0x050A, aus nach 4,8 bis 5,3 s. **Nie** ein laufender Betrieb. Ab 34,0 V startet sie normal |
| 4.17 | Seite Firmware: `build/esp32-0.1.1/pmu_esp32.bin` aufspielen; `TP33` und `TP6` mitschreiben | Version 0.1.1 bestätigt; **`TP6` bleibt während des Neustarts an** |
| 4.18 | „Frist für die Bestätigung neuer Firmware“ 30 s, speichern, Dienst beenden, Befehl unten, Dienst starten | nach 30 s wieder 0.1.1, im Protokoll 0x0804; `TP6` bleibt an. Frist zurück auf 120 s, speichern |
| 4.19 | „Letzte 200 Einträge laden“; eine Aufzeichnung ansehen | Nummern lückenlos, Kurven plausibel |

```bash
python3 -m homemy_pmu_service update --can can0 --file ../../firmware/pmu-esp32/build/esp32-0.1.2/pmu_esp32.bin --no-confirm
```

## 9. Stufe 5: Schutzstufen am Akkueingang

Damit die Firmware nicht vorher abschaltet, steht der ESP32 und die Selbsthaltung kommt vom Draht `TP14`–`TP33` (wie 4.13). An `J9` und `J10` hängt nichts. Eingeschaltet wird immer bei 36 V, danach die Spannung verstellt. Sollfenster: Messliste, Abschnitt 4.

| Nr. | Schritt | Soll |
|---|---|---|
| 5.1 | Ab 31,5 V in Schritten von 0,1 V senken, je 3 s warten, `TP22` und `TP6` beobachten | `TP22` low bei 28,3 bis 30,2 V, Hauptschalter aus bei 28,0 bis 30,5 V. **Beide Werte notieren;** welcher zuerst kommt, ist von Platine zu Platine verschieden |
| 5.2 | Ab 30,5 V in Schritten von 0,5 V: 6 s warten, Taster | schließt erstmals bei 30,7 bis 33,7 V |
| 5.3 | Einbruch von 36 auf 25 V, dabei 0,5 A Last an `J1`–`J2`, damit die Spannung schnell fällt: Zeit bis `TP19` low | 0,2 bis 0,8 s. An `TP6` ist sie nicht ablesbar, `C501` hält die Spannung |
| 5.4 | Überspannungsschutz auf 48 V, von 42 V langsam höher, höchstens 47,5 V | aus bei 43,2 bis 47,1 V |
| 5.5 | **Überstrom mit eingespeistem Messstrom**, 36 V / 1 A: spannungsfrei 1,3 kΩ unmittelbar an `C4.1` und einen kurzen Draht an `C4.2` löten. 1,5-V-Zelle ohne weitere Verbindung: Minus an den Draht, Plus an den Widerstand | aus nach 0,3 bis 0,8 s. Mit 1,8 kΩ zusätzlich in Reihe bleibt er ein |
| 5.6 | Ebenso 68 kΩ an `C5.1`, Draht an `C5.2` (Kurzschlussstufe). **Danach Widerstände und Drähte wieder ablöten** | sofort aus. Mit 68 kΩ zusätzlich in Reihe bleibt er ein |
| 5.7 | **Rückstromsperre:** ESP32 läuft; mit 36 V / 1 A einschalten, dann auf 0,1 A stellen, Multimeter in Reihe zu Netzteil A. Netzteil B (0,1 A) über die Schottky-Diode an `TP6`, langsam von 0 auf 40 V | kein Strom zurück in Netzteil A (unter 3 mA), Seite zeigt 0,00 A; `R4.1` gegen `TP5` geht auf 0 V |
| 5.8 | **Schutzdioden:** Hauptschalter aus, `J11` ab, Netzteil auf **10 mA** und 55 V: zuerst an `J1`/`J2` für `D1`, dann an `TP6`/`TP15`, je höchstens 10 s | Spannung bleibt bei 48 bis 53 V stehen. Steigt sie auf 55 V, ist die Diode offen: **nie einen Akku anstecken.** An `TP6` liegen `D2`, `D501`, `D502` parallel, dort fällt nur der Ausfall aller drei auf: ihre Lötstellen einzeln mit der Lupe prüfen |
| 5.9 | Hauptschalter aus, Netzteil B an `TP6`: 46,0 V | Strom unter 10 mA, notieren (die Schutzdioden sind nur bis 43 V sperrend zugesichert) |
| 5.10 | Weiter bis höchstens 50,7 V, Grenze 50 mA, Spannung an `J9` und `J10` | fällt bei 48,2 bis 50,7 V weg. Hält eine Schutzdiode die Spannung vorher fest, ist der Schritt nicht messbar; nicht weiter erhöhen |
| 5.11 | 5.1 nach einer Stunde Betrieb wiederholen | höchstens 0,3 V höher; mehr heißt: `C6` tauschen |
| 5.12 | **Kein Wiedereinschalten nach Aussetzern:** bei 36 V die Plusleitung für 2, 5, 10, 20, 30 und 50 ms unterbrechen, jeweils ohne und mit gehaltenem Taster; `TP6` und `TP18` mitschreiben. Dasselbe ohne 5 V an `J11` im Startfenster | Kurze Aussetzer überbrückt die Wecklogik (bis 8 ms sicher, typisch bis 16 ms). Sobald `TP18` einmal low war, bleibt der Hauptschalter **aus, bis der Taster neu gedrückt wird** |
| 5.13 | **Überlast am Systembus:** 4,7 Ω / 50 W von `TP6` nach `TP15`, 36 V / 1 A, Taster kurz, `TP6` mitschreiben | höchstens kurze Versuche in der ersten Sekunde, danach dauerhaft aus. **Pulsiert `TP6` weiter: Netzteil aus** |
