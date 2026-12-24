# Änderungsliste für Revision A3 (Vorbereitung)

> **Berichtigung 2026-12-24.** Die gebaute Fassung A3 weicht an diesen Stellen bewusst von der Liste ab; es gilt die Platine: `R400` = 1 kΩ statt 10 Ω (**nie unter 1 kΩ**, in A4 4,7 kΩ; `D415` bleibt immer bestückt), `R406` = 22 kΩ, `R410` = 330 kΩ, `R411` bis `R413` = 100 kΩ. `D405` und `D406` sitzen neben `U3` und `U4`, nicht an den Steckern. Der Masseanschluss von `D2` (A3-30) wurde erst mit A4 richtig umgesetzt. Alle Werte von A4: `../../rev-a4-layout-280x260/werkzeuge/a4_schritt1_schaltplan.py`.

Stand 2026-12-07. **Entwurf, alle Fragen entschieden (E13). Im KiCad-Projekt ist nichts umgesetzt.** Alle Freigaben (Fertigung, Bestückung, Einschalten, Produktion) bleiben `false`.

Die Liste fasst zusammen, was A3 gegenüber A2 ändert. Quellen sind die Entscheidungen E1–E12 in [ENTSCHEIDUNGEN.md](ENTSCHEIDUNGEN.md) und die Befunde in `../2026-11-16-rev-a2-gegenpruefung/BEFUNDE.md`. Wo noch nichts entschieden ist, steht ein Vorschlag mit dem Vermerk **Freigabe nötig**. Die gesammelten Fragen an den Projektinhaber stehen in Abschnitt 7. Am 2026-12-07 sind F1–F11 entschieden (E13).

Grundlagen:
- Basis ist A2 mit KiCad 10.0.8 im Container: ERC 0, DRC 0, Parität 0, keine offenen Verbindungen. Geprüft wurde auf einer Kopie.
- Werte sind gerechnet, nicht gemessen. Rechenwege stehen in Abschnitt 5.
- Lieferbarkeit: Abfrage vom 2026-12-07, Abschnitt 6.
- Platzanalyse: [werkzeuge/a3_platzanalyse.py](werkzeuge/a3_platzanalyse.py) erzeugt [daten/a3_platzanalyse.json](daten/a3_platzanalyse.json) und [daten/a3_lochvorschlag.png](daten/a3_lochvorschlag.png).
- Probelauf der Abstandsregel: [werkzeuge/a3_hv_regeltest.py](werkzeuge/a3_hv_regeltest.py) erzeugt [daten/a3_hv_regeltest.json](daten/a3_hv_regeltest.json).

Status-Kürzel: **E** = entschieden, **F** = Vorschlag, Freigabe nötig, **P** = in A3 prüfen und nachweisen.

## 1. Ordner und Ablauf (entschieden, E13/F1)

- Vorschlag: neuer Ordner `hardware/power-management-unit/rev-a3-layout-280x260/`, angelegt als Kopie von A2. A2 bleibt unverändert als Referenz, ebenso die Berichte unter `rev-a2-layout-280x260/reports/`. Die Platinengröße bleibt 280 × 260 mm.
- Der Ordner wird zu Beginn der Zeichenarbeit angelegt. Dann werden PMU-`AGENTS.md`, `README.md` und `context/index.json` auf A3 als Arbeitsstand umgestellt.
- Reihenfolge:
  1. P1 und P3 im Schaltplan.
  2. ERC und Parität.
  3. P2 und P4 im Layout.
  4. DRC.
  5. P5 Nachweise.
- Je Paket ein Commit. Nach jedem Commit laufen ERC, DRC und Parität. Neue Berichte nur mit relativen Pfaden.
- Rückfallweg: Der A2-Ordner bleibt bestehen, A3 kann verworfen werden.

## 2. Liste der Änderungen

### P1 Bauteilwerte (gleicher Footprint, kein Layout)

| ID | Änderung | Netz / Ort | Grund | Status | Rückfall |
|---|---|---|---|---|---|
| A3-01 | R43, R53: 374 kΩ → 402 kΩ 0,1 % | `PC_OVP`, `LOGIC_OVP` | E2e, GP-05: eFuse-Überspannung 49,44 V | E | 374 kΩ |
| A3-02 | R259: 100 kΩ → 330 kΩ | `MAIN_FAULT_GPIO_N` | E2b, GP-14: High-Pegel 2,93 V | E | 100 kΩ |
| A3-03 | R22: 18,2 kΩ → 14,7 kΩ; R64: 200 Ω → 301 Ω | Strombegrenzung U1 | E2c, GP-16: Haupt-Überstrom 80 A | E | alte Werte |
| A3-04 | C6: 1 nF C0G → 47 µF X5R 0805 (TDK C2012X5R0J476M125AC, 6,3 V) | `MAIN_UVLO` | E2d, GP-15: rund 0,5 s | E (Teil: F) | 10 µF (0,1 s) oder 1 nF |
| A3-05 | Q7–Q10: PSMN1R0-100ASFJ → PSMN1R4-100ASEJ | Motion-Gate | E2a, GP-04: Linearbetrieb beim Einschalten; E13 (F10): lieferbar statt PSMN1R0-100ASEJ (Abschnitt 6) | E (E13) | ASF; später PSMN1R0-100ASEJ |
| A3-06 | C10: 33 µF → 10 µF (WIMA MKS4D051006B00KSSD), Abschnitt 4.1 | `MOTION_TMR` | GP-16: Motion löst vor dem Hauptschalter aus | E (E13) | 33 µF |
| A3-07 | R46, R56: 68 kΩ → 82 kΩ | `PC_SHDN`, `LOGIC_SHDN` | GP-14: Einschaltpegel der eFuses erst über 31,4 V garantiert | E (E13) | 68 kΩ |

Zu A3-04: Am Kondensator liegen unter 0,8 V, die Nennspannung 6,3 V reicht also. Vor der Bestellung ist der Isolationswiderstand im Datenblatt zu prüfen. Er muss mindestens etwa 1 MΩ betragen, damit sich die Schwelle um höchstens 1 % verschiebt (E2d). Ist er kleiner, wird die 10-V-Ausführung oder ein anderes Fabrikat gewählt.

Zu A3-07: Der Teiler 1 MΩ / 68 kΩ liefert bei 30,7 V (der unteren Einschaltgrenze des Hauptschalters) nur 1,95 V am SHDN-Eingang. Garantiert wird das Einschalten erst ab 2 V. Mit 82 kΩ werden 2 V schon bei 26,4 V erreicht. Bei 52,8 V (Durchbruch der Schutzdiode) liegen 4,0 V an, bei 70 V 5,3 V. Die Grenze des Pins ist 5,5 V, empfohlen sind höchstens 5 V. Auch nach der Änderung schalten die eFuses erst ein, wenn der Hauptschalter freigibt.

### P3 Neue Bauteile (Schaltplan und Bestückplatz)

| ID | Änderung | Netz / Ort | Grund | Status | Rückfall |
|---|---|---|---|---|---|
| A3-10 | 47 nF / 100 V C0G 1206 (KEMET C1206C473J1GACTU) in Reihe mit 10 Ω 0805, von `MOTION_GATE_DRIVE` nach `BATT_N` | bei U2, freier Platz 3,9 mm von Pin 14 | E2a, GP-04: Rampe 47 ms, Einschaltstrom 3,9 A | E | unbestückt |
| A3-11 | Filterkondensator 15 µF X5R 0805 (TDK C2012X5R1E156M125AC, 25 V), von `MOTION_LATCH_UV_SENSE` nach `LOGIC_GND` | an U5 Pin 3, freier Platz 2 mm daneben | E2d, GP-15: Unterspannungs-Latch gefiltert, 0,13–0,2 s | E (Wert: F) | unbestückt = heutiger Zustand |
| A3-12 | Not-Halt J22 robust, Einzelheiten in Abschnitt 4.2 | J22, U61 | E4c, GP-14 | E (Werte: E13) | heutige Werte |
| A3-13 | Leseeingang Not-Halt: `MOTION_PERMIT` über 1 kΩ an IO47 | U61 Pin 4 → U10 Pad 24 | E4c, FW-72 | E (E13) | unbestückt |
| A3-14 | Eingang Hall-Stromsensor, Einzelheiten in Abschnitt 4.3 | neuer Stecker rechts neben U10 → IO8 | E10 | E (Ausführung: E13) | unbestückt = Laden nur ausgeschaltet |
| A3-15 | Bereit-Signal des Choppers nach dem Ruhestromprinzip, Abschnitt 4.4 | bei U34 → IO48 | GP-18 | E (E13) | unbestückt |
| A3-16 | Fehler der PC-eFuse lesen: `PC_EFUSE_FAULT_N` mit 10 kΩ Pull-up nach `V3V3` und 10 kΩ in Reihe an IO15 | U3 Pin 14 → U10 Pad 8, Leitung mindestens rund 220 mm | GP-14 | E (E13), sofern das Layout es erlaubt | nur Testpunkt wie heute |
| A3-17 | Serienwiderstände 10 kΩ zwischen Fehlerleitung und ESP32 | IO35 `MAIN_FAULT_GPIO_N`, IO36 `MOTION_FLT_N`, IO37 `MOTION_TEMP_FLT_N`, IO38 `CHOP_FAULT_N` | GP-06 | E (E13) | 0-Ω-Brücke |
| A3-18 | Schottky-Diode 100 V / 3 A SMB (ST STPS3H100U) von `BATT_N` nach `SYS_BUS_P` | nahe D2, freier Platz 7 mm entfernt | GP-09 | E (E13) | unbestückt |
| A3-19 | Je eine Schottky-Diode 100 V / 2 A SOD-123W (Nexperia PMEG10020ELR) von `BATT_N` nach `PC_BUCK_IN_P` bzw. `LOGIC_BUCK_IN_P` | J9, J10, freier Platz 5 mm neben dem Stecker | GP-09 | E (E13) | unbestückt |
| A3-20 | ESD-Schutzdioden (TI TPD1E10B06DYAR, SOD-523) | J20 Taster, J15 Temperatur, LED-Datenleitung gegen `LOGIC_GND`; J14 gegen `CHOP_GND` | GP-14 | E (E13) | unbestückt |
| A3-21 | Massenverbindung, Abschnitt 4.5: zwei antiparallele Schottky-Paare 40 V / 1 A (onsemi MBR140SFT1G, SOD-123FL) zwischen `LOGIC_GND` und `BATT_N` | an zwei Stellen, z. B. bei U1 und U2 | GP-02 | E (E13) | unbestückt |
| A3-22 | Bestückplatz für einen Entladewiderstand 2512 von `MOTION_BUS_P` nach `BATT_N`, unbestückt | im Bereich Q9/Q10 oder an J7/J8 | E4b, FW-65 | E (E13) | bleibt unbestückt |

### P2 Layout ohne neue Bauteile

| ID | Änderung | Grund | Status |
|---|---|---|---|
| A3-30 | D1, D2, D60, D61: beide Anschlüsse breit und kurz in die Flächen, mehrere Vias 0,8/0,4 mm, Bahnen aus der Ausnahmegruppe `PWR_TAP_CONTROL` nehmen. Fremdes Kupfer mindestens 0,5 mm vom Gehäuseumriss der großen Klemme. | GP-01 | E (aus Befund) |
| A3-31 | Schienen BB1–BB7 und Brücken NB1–NB8 samt Schraubstellen entfernen; `BATT_N` bei x 206–220 auf F.Cu und B.Cu durchgehend führen; `ARM_R_N` auf 12 mm verbreitern; Vias an Shunts und FET-Fahnen ergänzen. Danach Verluste und Erwärmung neu rechnen (heute 6,3 W bei 50 A). | E1, GP-03, GP-11 | E |
| A3-32 | NT9 mindestens 2 mm breit mit mindestens vier Vias; NT10 ebenso verbreitern | GP-02 | E (aus Befund) |
| A3-33 | Abstandsregel 42 V und die Stellen dazu aufweiten, Einzelheiten in Abschnitt 4.6 | E8, GP-08 | E (Umfang: E13) |
| A3-34 | Landmuster und Bestückmerkmale (GP-12). Details unter der Tabelle. | GP-12 | E (aus Befund) |
| A3-35 | `MOTION_BUS_P` am rechten Rand mindestens 2 mm von der Kante (heute 0,95 mm auf 191 mm Länge) | GP-13 | E (E13) |
| A3-36 | Fernfühl-Diode Q11: Hin- und Rückleiter als Paar führen | GP-14 | E (E13) |

Einzelheiten zu A3-34 (GP-12):
- Padabstände 0,15 mm → mindestens 0,20 mm mit den Landmustern der Hersteller: U11, U30, U16, U18, U19, U23, U24, U27, U55.
- U3/U4: Pad zur Massefläche 0,20 mm → mindestens 0,27 mm (TI).
- Pin-1-Marke im Bestückungsdruck: D1, D2, U2, U51, Q1–Q10, U1, RSH1/2, J1–J6.
- Paste: CCPAK mit sechs Öffnungen (etwa 75 %), U1-Massefläche etwa 77 %; Vias in den Masseflächen von U3/U4 verschließen.
- `V3V3`-Bahn unter U51 herausnehmen.
- D63: Bohrung 1,1 mm → etwa 1,3 mm (Anschlussdiagonale bis 1,09 mm).
- U12: Kühlfläche an der Ausgangsfahne.

### P4 Mechanik

| ID | Änderung | Grund | Status |
|---|---|---|---|
| A3-40 | J2 um 180° drehen; Polaritäts- und Ausrichtungsdruck an J1/J2 (großes „+“ / „−“) | E6, GP-10 | E |
| A3-41 | Sechs neue M3-Löcher N1–N6 (Abschnitt 4.7); kupferfreier Ring 1,5 mm auf allen Lagen um alle zehn Löcher; Lochzeichnung für die Halterung ausgeben | E7, GP-13 | E (Lage: vom Layout bestimmt, Vorschlag unten) |
| A3-42 | Platz für Halter oder Kleber an C312/C313 und D63; Isolierung der D63-Fahne in die externe Stückliste | E7 | E |
| A3-43 | Durchbiegung mit den neuen Löchern nachrechnen | E7 | P |

### P5 Nachweise

| ID | Nachweis |
|---|---|
| A3-50 | ERC 0, DRC 0 (mit der neuen 42-V-Regel), Parität 0, keine offenen Verbindungen; keine neue Ausnahme ohne Begründung im Regeltext |
| A3-51 | Leistungspfade mit Breiten- und Stromkriterium statt reiner Verbindungsprüfung (GP-22). Prüfskript liegt im Repository. |
| A3-52 | Fertigungsdaten, Stückliste und Stromlaufplan neu erzeugen; Schriftfeld A3; Berichte ohne absolute Pfade |
| A3-53 | Unterlagen anpassen, Liste unten |

Diese Unterlagen werden mit A3-53 angepasst:
- `POWER_STAGE.md`: Annahme „keyed positive-polarity wiring“ (E6) und „No input filter“ bei U5.
- `WAKE_IO.md`: U5-Filter und GPIO-Tabelle.
- `MECHANICAL_BUILD.md`, `busbar-pcb-interface.json`: ohne Schienen (E1).
- `REV_A_BOM`, `REQUIREMENTS_TRACEABILITY.md`.
- `requirements.yaml`:
  - MOT-004 `requested_delay_s`, falls C10 kleiner wird.
  - Neuer Eintrag zur Ladeerkennung.
- `FIRMWARE_ANFORDERUNGEN.md`: GPIO-Tabelle und neue Prüfungen (Abschnitt 3).

## 3. GPIO-Belegung des ESP32

| GPIO | heute | A3 | Hinweis |
|---|---|---|---|
| IO8 (ADC1_CH7) | frei | Ladestrom Hall-Sensor (A3-14) | E10 |
| IO15 | frei | Fehler PC-eFuse (A3-16) | entschieden (E13) |
| IO47 | frei | Zustand Not-Halt (A3-13) | entschieden (E13) |
| IO48 | frei | Chopper bereit (A3-15) | entschieden (E13) |

Damit sind alle freien GPIOs belegt. Weitere Eingänge bräuchten später einen I/O-Baustein am I²C-Bus des INA228. IO19/IO20 (USB) und die Strapping-Pins IO3/IO45/IO46 bleiben frei. Zu prüfen: IO47/IO48 liegen in der Spannungsdomäne VDD_SPI. Beim Modul N8 (3,3-V-Flash) sind das 3,3 V; im Moduldatenblatt bestätigen.

Folgen für die Firmware, falls freigegeben:
- Nach dem Einschalten meldet U5 wegen des neuen Filters rund 0,25 s lang Unterspannung. Die Firmware gibt Motion frühestens 0,5 s nach dem Start der 3,3-V-Versorgung frei. Das ist heute schon so vorgesehen, weil Motion gesperrt startet.
- Vor jeder Freigabe muss „Chopper bereit“ anliegen.
- Not-Halt und PC-eFuse werden als Ursache angezeigt und protokolliert (FW-72).

## 4. Vorschläge zu den offenen Einzelpunkten

### 4.1 Zeitglied C10 des Motion-Gates (GP-16)

Formel wie in `../2026-11-16-rev-a2-gegenpruefung/BERECHNUNGEN.md`: t = −R·C·ln(1 − 1,2 V / (82 µA · 100 kΩ)). Die Grenzen sind wie bei 33 µF skaliert.

| C10 | nominal | Grenzen | gegen Hauptschalter 0,33–0,77 s | Bauteil (27,5 mm Raster, passt in 31,5 × 13 mm) |
|---|---|---|---|---|
| 33 µF (heute) | 0,52 s | 0,38–0,74 s | überlappt fast vollständig | WIMA MKS4C053306D00KSSD |
| 22 µF | 0,35 s | 0,25–0,50 s | überlappt | WIMA MKS4C052206B (63 V, 11 × 21 × 31,5 mm) |
| 15 µF | 0,24 s | 0,17–0,34 s | 8 ms Überlappung im ungünstigsten Fall | WIMA MKS4C051506B (63 V, 11 × 21 × 31,5 mm) |
| **10 µF (Empfehlung)** | 0,16 s | 0,12–0,23 s | getrennt, mindestens 0,1 s Abstand | WIMA MKS4D051006B00KSSD (100 V, 11 × 21 × 31,5 mm) |

Empfehlung: 10 µF, entschieden am 2026-12-07 (E13).
- Zwischen etwa 58 A und 86 A können beide Überstromschutze ansprechen. Mit 10 µF trennt Motion sicher zuerst: Antriebe stehen, Rechner und Logik laufen weiter.
- Ein Stromstoß über 57 A wird nur noch rund 0,12 s geduldet.
- Die Software begrenzt schon ab 45 A nach 1 s und ab 50 A nach 2 s. Ein längerer Stromstoß über 57 A ist im normalen Betrieb nicht vorgesehen.
- Die Anforderung MOT-004 (`requested_delay_s` 0,5) wird dann auf 0,16 s angepasst.
- 15 µF wäre der Mittelweg.
- Lieferbarkeit: Die 100-V-Ausführung ist nicht auf Lager (28 Wochen). Zweitquelle TDK B32524Q1106K000 ebenfalls nicht auf Lager. Die 63-V-Ausführung mit 10 µF gibt es im 27,5-mm-Raster laut WIMA-Katalog nicht.

### 4.2 Not-Halt J22 (E4c)

| Bauteil | heute | Vorschlag |
|---|---|---|
| neu: Widerstand zwischen `V3V3` und J22 Pin 1 | – | 220 Ω 0805 |
| R239 (Pin 2 → `MOTION_PERMIT_RAW`) | 1 kΩ | 220 Ω |
| R238 Pull-down | 100 kΩ | 1,5 kΩ |
| C243 | 10 nF | 100 nF X7R 0805 (Filter 34 µs) |
| neu: ESD-Dioden an Pin 1 und Pin 2 | – | TI TPD1E10B06DYAR |
| neu: Leseeingang (A3-13) | – | `MOTION_PERMIT` über 1 kΩ an IO47 |

Wirkung:
- Kontaktstrom 1,7 mA statt 0,033 mA.
- `MOTION_PERMIT_RAW` liegt bei 2,55 V. U61 (SN74LVC1G17) schaltet bei 3 V Versorgung spätestens bei 1,92 V um, die Reserve ist also 0,63 V. Offen liest der Eingang 0 V, die untere Schwelle liegt bei mindestens 0,89 V.
- Ein Kurzschluss an Pin 1 zieht nur noch 15 mA. Der Schutzwiderstand verbraucht dabei 49 mW und hält das als 0805 aus.
- Dauerlast an 3,3 V bei geschlossenem Kontakt: 5,6 mW.

Am Roboter:
- Kontaktelement für kleine Signale verwenden (vergoldet, für etwa 1 mA bei 3,3 V geeignet). Übliche Silberkontakte sind erst ab etwa 5 V und einigen mA zuverlässig.
- Bekannte Grenze: Ein Kurzschluss zwischen Pin 1 und Pin 2 im Kabel überbrückt den Not-Halt (einkanalig, E4c).

### 4.3 Eingang Hall-Stromsensor (E10)

- Sensor: Pololu 5240 mit Allegro ACS71240KEXBLT-010B3, wie in E10 empfohlen. Versorgung 3,0–3,6 V, Stromaufnahme 7,5 mA typisch und 12 mA höchstens. Bei 0 A liefert er 1,65 V, die Empfindlichkeit beträgt 132 mV/A.
- Auf dem Modul sitzen nur 0,1 µF und ein 10-kΩ-Pull-up am FAULT-Ausgang; dieser Ausgang wird nicht angeschlossen.
- Sensortyp und Stecker sind bestätigt (E13).
- Stecker: JST GH, 3-polig, stehend (BM03B-GHS-TBT). Gegenstück GHR-03V-S mit Kontakten SSHL-002T-P0.2. Platz: rechts neben U10 bei etwa (270, 228), rund 20 mm Leitung zu IO8.
- Versorgung: 3,3 V über eine rückstellbare Sicherung 50 mA (Littelfuse 1206L005/60WR).
  - Grenze: Ihr Widerstand beträgt anfangs mindestens 3,6 Ω und nach einer Auslösung bis zu 20 Ω. Bei 12 mA fallen dann bis zu 0,24 V ab, und der Sensor bekommt im ungünstigsten Fall knapp unter 3,0 V.
  - Bei 85 °C hält sie nur noch 23 mA.
  - Deshalb in A3 alternativ einen Lastschalter mit fester Strombegrenzung prüfen.
- Signal:
  - 1 kΩ in Reihe, dann 100 nF nach `LOGIC_GND` (Filter 0,1 ms; der Sensor sieht durch den Widerstand keine große Kapazität).
  - ESD-Diode TPD1E10B06DYAR.
  - 100 kΩ Pull-down: Ein abgezogenes Kabel liest 0 V statt 1,65 V.
  - Ziel IO8; der neue Netzname wird in A3 festgelegt.

### 4.4 Chopper-Bereitsignal (GP-18)

- Heute leuchtet die LED von U34 nur im Fehlerfall. Ein ausgefallener Chopper-Regler sieht deshalb aus wie „kein Fehler“.
- Vorschlag: ein dritter Optokoppler VOS618A-3T (wie U34/U35). Seine LED wird über 4,7 kΩ aus `CHOP_FAULT_PWR` nach `CHOP_GND` gespeist.
  - `CHOP_FAULT_PWR` führt nur Spannung, wenn die Chopper-Versorgung läuft und U36 die Referenz freigegeben hat (über Q44 und Q43).
  - LED-Strom etwa 1,9 mA, Übertragungsverhältnis 100–200 % bei 1 mA.
- Ausgang: Kollektor auf ein neues Netz (z. B. `CHOP_READY_N`) mit 10 kΩ Pull-up nach `V3V3`, dann 10 kΩ in Reihe an IO48. Emitter auf `LOGIC_GND`.
- Lesart: low = Chopper bereit. High bedeutet nicht bereit, keine Versorgung oder abgezogener Optokoppler.
- Die zusätzlichen 1,9 mA aus dem Chopper-Regler U30 (TPS7A4001) sind unkritisch.
- Grenze: Das Signal prüft Versorgung und Referenz, nicht den Komparator U32. Den deckt die Plausibilitätsprüfung der Firmware ab: Bus über 43,5 V, aber Chopper nicht aktiv.
- Platz bei U34, frei in 4,4 mm Abstand. Leitung zu IO48 mindestens rund 90 mm.

### 4.5 Masseverbindung (GP-02)

- Abweichend vom Befund wird **keine zweite feste Masseverbindung** vorgeschlagen. Zwei Verbindungen zwischen `LOGIC_GND` und `BATT_N` an verschiedenen Orten bilden eine Masseschleife: Ein Teil des Batterierückstroms flösse dann über die Logikmasse und stört Messungen wie die des INA228.
- Stattdessen:
  - NT9 robust ausführen (A3-32).
  - An zwei Stellen je ein Paar antiparalleler Schottky-Dioden einsetzen (A3-21). Sie leiten nur, wenn NT9 ausfällt, und halten den Versatz dann unter etwa 0,55 V bei 1 A.
- Die Pull-downs an EN und INP bleiben vorerst. Niederohmigere Pull-downs helfen wenig, solange der Treiber selbst auf der angehobenen Logikmasse steht.
- In A3 zu prüfen: ob 0,55 V Versatz unter den garantierten Low-Schwellen von LM74930 EN und TPS48110 INP liegen, und wie groß der Logikrückstrom über NT9 wirklich ist.

### 4.6 Abstandsregel 42 V (E8)

- Probelauf auf der A2-Kopie: Regel „Außenlage, 42-V-Netz gegen anderes Netz, mindestens ein Pad beteiligt, mindestens 0,4 mm“.
- Durchkontaktierungen und Bahnen sind laut Platineneinstellung auf beiden Seiten mit Lötstopplack abgedeckt. Deshalb zählen nur offene Pads.

| Variante | Meldungen | beteiligte Pads | davon in Feinraster-ICs |
|---|---|---|---|
| wörtlich nach E8 (auch 42 V gegen 42 V) | 151 | 91 | 59 |
| nur 42 V gegen Netze außerhalb der 42-V-Liste | 102 | 68 | 46 |
| zusätzlich Pin gegen Pin im selben Feinraster-IC ausgenommen | 69 | 45 | 23 |

- Die Zahl 27 aus der Gegenprüfung ist zu klein. Warum die damalige Auswertung weniger Stellen fand, ist nicht geklärt. Maßgeblich ist der neue Probelauf; sein Skript liegt im Repository und lässt sich wiederholen.
- Was tatsächlich aufzuweiten ist:
  - **22 Pads an Einzelbauteilen, Testpunkten, D63 und J12.** Das ist machbar. Bei D63 und J12 geht es um die Massefläche auf B.Cu, die auf 0,4 mm zurückgenommen wird.
  - **Fächerbahnen an 23 IC-Pins** von U1, U3, U4, U11, U30 und U2: Bahnen und Vias von den 42-V-Pins wegführen, soweit es geht.
- Pin gegen Pin innerhalb eines ICs lässt sich nicht aufweiten. Das legt das Gehäuseraster von 0,5 mm fest, und der Hersteller spezifiziert die Bausteine für diese Spannung in diesem Gehäuse.
- Entschieden (E13, F8):
  - Die Regel gilt für 42-V-Netze gegen alle anderen Netze.
  - Eine benannte Ausnahme je Feinraster-IC (U1, U2, U3, U4, U11, U15, U30) erlaubt Pin gegen Pin im selben Gehäuse 0,2 mm.
  - Jede Ausnahme steht mit Begründung in der Regeldatei; es gibt keine pauschale Ausnahme.
- Die 42-V-Netzliste aus der Gegenprüfung wird dabei überprüft. Teilerabgriffe wie `SYS_DIV_MID` führen nur einen Bruchteil der Busspannung.
- 13 Stellen innerhalb von U1 und U3 liegen sogar unter 0,2 mm. Das ist der 0,15-mm-Befund aus GP-12, der mit den Herstellerlandmustern behoben wird.

### 4.7 Befestigungslöcher (E7)

![Lochvorschlag](daten/a3_lochvorschlag.png)

Bildlegende:
- Grau: Kupfer (Bahnen, Pads, Vias aller Lagen).
- Grün: Hier ist ein Loch möglich und schneidet nur Innen- oder Logikflächen an.
- Gelb: Hier ist ein Loch möglich, es schneidet aber eine Leistungsfläche an.
- Blau: vorhandene Löcher H1–H4. Rot: Vorschlag N1–N6.

Annahmen der Analyse:
- Bohrung 3,2 mm, kupferfreier Ring 1,5 mm, dazu 0,2 mm Abstand zu fremdem Kupfer.
- Unterlegscheibe oder Abstandshalter Ø 7 mm.
- Lochmitte mindestens 6 mm vom Rand.

| Loch | Lage (mm) | stützt | angeschnittene Flächen |
|---|---|---|---|
| N1 | (22, 81) | Batterieklemmen J1/J2 | nur Innenlagen |
| N2 | (140, 12) | Mitte der Oberkante | nur Innenlagen |
| N3 | (252, 66) | Armklemmen J4/J6 | nur Innenlagen |
| N4 | (144, 114,8) | Platinenmitte | `BATT_N` auf F, In2, B; Alternative (140, 100,8) nur Innenlagen |
| N5 | (245, 186) | C312/C313, D63 | `CHOP_DRAIN` auf F, `CHOPPER_N` auf B; Alternative (217,8, 186) ohne Leistungsfläche |
| N6 | (26,8, 205,8) | Stecker J9–J13 links unten | nur Innen- und Logikflächen |

- Der größte Abstand eines Platinenpunkts zur nächsten Stütze sinkt von 161 mm auf 86 mm. 90 % der Fläche liegen dann höchstens 63 mm von einer Stütze entfernt (heute 126 mm).
- N4 und N5 schneiden Leistungsflächen an. Das ist nur zulässig, wenn die Querschnittsprüfung (A3-51) dort genug Breite zeigt. Sonst gelten die Alternativen.
- Die endgültige Lage legt das Layout fest (E7).

## 5. Rechenwege

- **U5-Filter:**
  - Quellwiderstand R62 ‖ R63 = 9,58 kΩ; mit 15 µF ist τ = 0,144 s.
  - Fällt die Spannung von 36 V schlagartig auf 27 V, 25 V oder 20 V, spricht der Schutz nach 195 ms, 135 ms bzw. 78 ms an.
  - Isolationswiderstand des Kondensators über 3 MΩ: Die Schwelle verschiebt sich um weniger als 0,3 %.
- **Entladewiderstand (A3-22):**
  - Mit 10 kΩ und 752 µF Buskapazität fällt die Spannung in rund 0,56 s um 3 V. Das reicht für die Prüfung nach FW-65 (5 s).
  - Belastung bei 42 V: 0,18 W; Bauform 2512.
  - Wert erst nach Messung festlegen (E4b).
- **J22, Hall-Eingang, SHDN-Teiler und C10:** siehe Abschnitte 4.1 bis 4.3 und die Tabelle P1.

## 6. Lieferbarkeit (Abfrage 2026-12-07)

Lagerbestände von DigiKey. Seiten von Mouser und Teile der Herstellerseiten waren nicht abrufbar.

| Bauteil | Typ | Lebenszyklus | Lager / Lieferzeit | Bewertung |
|---|---|---|---|---|
| Q7–Q10 | Nexperia PSMN1R4-100ASEJ | aktiv, Datenblatt vorläufig (2024-10-08) | DigiKey 3 066 Stück | **Gewählt (E13, F10).** Gleiches Gehäuse SOT8000A, gleiche Pinbelegung, ebenfalls für Linearbetrieb ausgelegt. Siehe Hinweis 1. |
| Q7–Q10, früher geplant | Nexperia PSMN1R0-100ASEJ | aktiv | DigiKey 0 Stück, 1 000 erwartet April 2027, 26 Wochen; Farnell 33 Wochen | Zu lange Lieferzeit; später ohne Layoutänderung einsetzbar. |
| C10 | WIMA MKS4D051006B00KSSD, 10 µF / 100 V | aktiv | nicht auf Lager, 28 Wochen | Zweitquelle TDK B32524Q1106K000, ebenfalls ohne Lager |
| C6 | TDK C2012X5R0J476M125AC, 47 µF / 6,3 V | aktiv | 1 695 Stück | Murata GRM21BR60J476ME15 läuft aus |
| U5-Filter | TDK C2012X5R1E156M125AC, 15 µF / 25 V | aktiv | 34 703 Stück | – |
| Gate-Kondensator | KEMET C1206C473J1GACTU, 47 nF / 100 V C0G 1206 | aktiv | 19 274 Stück | 0805 in C0G nicht gefunden |
| Sicherung Hall | Littelfuse 1206L005/60WR, 50 mA | aktiv | 52 220 Stück | gleichwertig: Bourns MF-NSMF005/60X-2 |
| ESD | TI TPD1E10B06DYAR, bidirektional 5,5 V, 12 pF | aktiv | 179 510 Stück | statt PESD3V3S1UL (207 pF, keine Spannungsreserve) |
| Schottky Bus | ST STPS3H100U, SMB, 100 V / 3 A, 75 A Stoß | aktiv | 58 129 Stück | Vishay SS3H10 ist SMC, nicht SMB |
| Schottky J9/J10 | Nexperia PMEG10020ELR, SOD-123W, 100 V / 2 A, 50 A Stoß | aktiv | 233 927 Stück | Landmuster SOD-123W, nicht SOD-123F |
| Schottky Masse | onsemi MBR140SFT1G, SOD-123FL, 40 V / 1 A, 30 A Stoß | aktiv | 16 641 Stück | PMEG4010CEH und PMEG3020EH: kein Lager, 30 Wochen |
| Stecker Hall | JST BM03B-GHS-TBT; GHR-03V-S; SSHL-002T-P0.2 | aktiv | 163 632 Stück; Gehäuse 0 Stück, 16 Wochen | Gehäuse bei anderen Händlern prüfen |
| Optokoppler | Vishay VOS618A-3T | aktiv | 55 089 Stück | wie U34/U35 |
| Hall-Sensor | Allegro ACS71240KEXBLT-010B3 auf Pololu 5240 | aktiv | IC 11 775 Stück; Modul bei Pololu aktiv | – |

Hinweis 1 zu Q7–Q10:
- PSMN1R0-100ASF und -ASE haben dasselbe Gehäuse und dieselbe Pinbelegung, das Layout ändert sich also nicht.
- Die ASF-Ausführung ist lieferbar (DigiKey 1 290 Stück), aber für Schaltbetrieb ausgelegt. Die ASE-Ausführung ist für Linearbetrieb beim Einschalten ausgelegt.
- Mit dem neuen Gate-Kondensator (A3-10) arbeiten die FETs beim Einschalten 47 ms lang im Linearbetrieb.
- Nachrechnung 2026-12-07 (`werkzeuge/a3_einschalten_asf_ase.py`, Ergebnis `daten/a3_einschalten_asf_ase.json`). Ausnutzung der Belastungsgrenze bei 125 °C, ein FET trägt den ganzen Strom, schlechtester Fall Lift-Wandler 4,7 mF und 5 A Last während der Rampe:

  | Bauteil | Gate-C 47 nF | Gate-C 100 nF | ohne Lift-Wandler, ohne Last, 47 nF |
  |---|---|---|---|
  | PSMN1R0-100ASE | 0,49 | 0,46 | 0,14 |
  | PSMN1R4-100ASE | 0,59 | 0,48 | 0,17 |
  | PSMN1R0-100ASF | 1,71 (überlastet) | 1,47 (überlastet) | 0,47 |

- Die ASF-Ausführung reicht nur mit 100 nF, höchstens etwa 2 A Last während der Rampe und einem Lift-Wandler mit höchstens etwa 1 mF Eingangskapazität.
- PSMN1R4-100ASE reicht mit dem geplanten 47 nF in allen gerechneten Fällen. Für die Rechnung wurde ihre kleinere Gate- und Miller-Kapazität angesetzt, die Rampe wird dadurch nur etwa 1,5 ms kürzer.
- Preis von PSMN1R4-100ASE: höherer Durchlasswiderstand, bei 100 °C höchstens 2,2 statt 1,7 mΩ je FET. Bei 45 A im Motion-Pfad sind das etwa 4,5 statt 3,4 W für alle vier FETs zusammen, etwa 1,1 statt 0,9 W je FET. Die Vorgabe MOT-002 (heiß 2,0–2,5 mΩ) bleibt erfüllt.
- Das Datenblatt von PSMN1R4-100ASE ist vorläufig (2024-10-08). Vor der Bestellung mit dem aktuellen Datenblatt von Nexperia vergleichen.
- Weitere Händler (Mouser, Farnell, Arrow, RS) waren nicht automatisch abrufbar. Suchmaschinen-Auszüge ohne Datum zeigten PSMN1R0-100ASEJ bei Mouser und Farnell DE auf Lager; das ist von Hand zu prüfen.
- Andere Bauformen (Infineon OptiMOS Linear FET in D2PAK-7, TI CSD19536KTT) bräuchten einen neuen Footprint und haben keinen Vorteil gegenüber PSMN1R4-100ASE.

## 7. Fragen an den Projektinhaber

| Nr. | Frage | Empfehlung | Stand |
|---|---|---|---|
| F1 | Neuer Ordner `rev-a3-layout-280x260/`, A2 bleibt als Referenz? | ja | entschieden (E13) |
| F2 | C10 auf 10 µF (Abschnitt 4.1)? | 10 µF | entschieden (E13) |
| F3 | Werte an J22 und Leseeingang IO47 (Abschnitt 4.2, A3-13)? | ja | entschieden (E13) |
| F4 | Hall-Sensor Pololu 5240 und Stecker JST GH bestätigen; Strombegrenzung über rückstellbare Sicherung oder Lastschalter? | Pololu 5240, JST GH, in A3 Lastschalter prüfen | entschieden (E13) |
| F5 | Fehler der PC-eFuse an IO15 (Leitung mindestens rund 220 mm)? | ja, falls das Layout es ohne Umwege erlaubt | entschieden (E13) |
| F6 | Chopper-Bereitsignal mit drittem Optokoppler an IO48 (GP-18)? | ja | entschieden (E13) |
| F7 | Masse: Schottky-Paare statt zweiter fester Verbindung (Abschnitt 4.5)? | ja | entschieden (E13) |
| F8 | Abstandsregel mit benannten Ausnahmen je Feinraster-IC (Abschnitt 4.6)? | ja | entschieden (E13) |
| F9 | Kleinere Punkte A3-07 (SHDN-Teiler), A3-17 bis A3-20 (Serienwiderstände, Schottky- und ESD-Dioden), A3-22 (Entladewiderstand), A3-35, A3-36 | ja, gesammelt | entschieden (E13) |
| F10 | Q7–Q10: ASE früh bestellen oder ASF mit Gate-Kondensator nachrechnen lassen? | beides: nachrechnen, und ASE vorbestellen, sobald die Bestellung absehbar ist | entschieden (E13): PSMN1R4-100ASEJ, lieferbar, 47 nF bleibt (Abschnitt 6, Hinweis 1) |
| F11 | Aus früheren Schritten: Soll die Signaturpflicht in FW-82 bleiben? | Signatur in der Update-Routine | entschieden (E13): nur Prüfsumme |

## 8. Stand der Umsetzung (2026-12-11)

Einzelheiten, Prüfergebnisse und Abweichungen stehen in `../../rev-a3-layout-280x260/A3_ARBEITSPROTOKOLL.md`. „Umgesetzt“ heißt: im Schaltplan und auf der Leiterplatte geändert und mit ERC, DRC und Paritätsprüfung ohne Meldung geprüft. Es heißt nicht gefertigt, gemessen oder freigegeben.

| Punkte | Stand | Anmerkung |
|---|---|---|
| A3-01 bis A3-07 (P1) | umgesetzt | C10 ist TDK B32522C0106J000 (10 µF ±5 %, 63 V) statt der WIMA-Type, C3 ist TDK B32524R0336K000; Begründung in `../2026-12-07-vorpruefung-a3/` |
| A3-10 bis A3-22 (P3) | umgesetzt | 52 neue Bauteile; weitere Ergänzungen aus der Vorprüfung im Arbeitsprotokoll, Schritt 1 |
| A3-30, A3-32 | umgesetzt | Schritt 3a |
| A3-31 | teilweise | Schraubstellen entfernt, `BATT_N` läuft an den Arm-Sternpunkten auf F und B durch, `ARM_R_N` 10,6 mm (12 mm passen nicht); Vias an Shunts und FET-Fahnen und die Gesamtrechnung der Verluste fehlen |
| A3-33 | offen | nicht begonnen |
| A3-34 | teilweise | Padabstände 0,20 mm, U3/U4, Pin-1-Marken, D63-Bohrung, `V3V3` an U51 erledigt; Pastenöffnungen und Kühlfläche U12 offen |
| A3-35 | umgesetzt | Schritt 3b |
| A3-36 | offen | nicht begonnen |
| A3-40 | umgesetzt | Aufdruck der Kabelschuh-Richtung offen (Richtung nicht festgelegt) |
| A3-41 | teilweise | Löcher und kupferfreier Rand erledigt; H10 liegt bei (21 \| 178) statt N6; Lochzeichnung fehlt |
| A3-42, A3-43 | offen | nicht begonnen |
| A3-50 | teilweise | ERC 0, DRC 0, Parität 0, keine offenen Verbindungen; die 42-V-Regel gibt es noch nicht |
| A3-51, A3-52, A3-53 | offen | Nachweise und Unterlagen; begonnen ist nur das Arbeitsprotokoll |

Zusätzlich umgesetzt (nicht in der Liste): Passermarken, Wärmefallen an 18 bedrahteten Lötpins, I²C-Leitungen mindestens 2,4 mm vom Rand, 47 Feinraster-Ausnahmeregeln gelöscht.

## 9. Stand der Umsetzung (2026-12-18)

Ersetzt die Zeilen aus Abschnitt 8, die sich seither geändert haben. Bedeutung von „umgesetzt“ wie dort; geprüft mit KiCad 10.0.9, PCB-SHA-256 `3082e9aa…b952`.

| Punkte | Stand | Anmerkung |
|---|---|---|
| A3-31 | umgesetzt | Vias an Messwiderständen und MOSFETs (Schritt 4c); Verluste 4,69 W bei 50 A (A2 ohne Schienen 6,32 W); Erwärmung abgeschätzt: 49 K an RSH1 frei an der Luft, 70 K eingebaut; `ARM_R_N` bleibt bei 10,6 mm |
| A3-33 | umgesetzt | Regel aktiv, sieben benannte IC-Ausnahmen (Schritte 5a, 5b) |
| A3-34 | umgesetzt | Pastenfenster, Vias unter U3/U4 verschlossen, Kühlfläche U12; CCPAK nach Nexperia Fig. 19 (Schritte 4a, 4b) |
| A3-36 | nicht umgesetzt, entschieden | Messleitung bleibt in A3 wie sie ist; eigenes Messnetz für Rev B vorgemerkt (`ENTSCHEIDUNGEN.md`, Nachtrag zu F9) |
| A3-40 | umgesetzt | Kabelrichtung nach außen zum linken Rand, aufgedruckt (Schritt 4b) |
| A3-41 | umgesetzt | Lochzeichnung in `../../rev-a3-layout-280x260/mechanik/` |
| A3-42 | umgesetzt | Klebeflächen (Schritt 4d) |
| A3-43 | umgesetzt | höchstens 0,34 mm bei 10 N mit zehn Löchern |
| A3-50 | umgesetzt | ERC 0, DRC 0 mit der 42-V-Regel, auch auf der gespeicherten Füllung; Parität 0; keine offenen Verbindungen |
| A3-51 | teilweise | Stromverteilung und Erwärmung der zehn Hauptabschnitte gerechnet, Skripte im Repository; kein festgelegter Grenzwert, Abgänge nicht gerechnet |
| A3-52 | umgesetzt | Fertigungsdaten und Stücklisten als Entwurf, mit gerbv gegengeprüft (keine Abweichung); Stromlaufplan als KiCad-Export und als lesbare, gegen die Netzliste geprüfte Fassung |
| A3-53 | umgesetzt | Abschnitte zu A3 in `POWER_STAGE.md`, `WAKE_IO.md`, `MECHANICAL_BUILD.md`; CTRL-006 in `requirements.yaml`; Netznamen in `FIRMWARE_ANFORDERUNGEN.md`; Einzelheiten im Arbeitsprotokoll |
