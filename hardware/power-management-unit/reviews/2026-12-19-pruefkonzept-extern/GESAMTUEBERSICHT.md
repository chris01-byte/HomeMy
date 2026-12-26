# Gesamtübersicht PMU (Stand 2026-12-19)

Diese Übersicht beschreibt die Power-Management-Unit (PMU) des HomeMy-Roboters als Ganzes: Platine, Schutzkonzept, Firmware, Linux-Seite, Stand der Nachweise, bewusst getroffene Entscheidungen und offene Punkte. Sie ist der Einstieg für externe Prüfer und für den Projektinhaber.

Sie fasst andere Unterlagen zusammen und ersetzt sie nicht. Bei Abweichungen gilt die Reihenfolge der Quellen in [`../../README.md`](../../README.md) („Quellen der Wahrheit“). Zahlen ohne eigene Quelle stammen aus `requirements.yaml`, dem Arbeitsprotokoll A3 und den Entscheidungen E1–E13.

**Freigabestatus:** Entwurf. Bestellung, Bestückung, Bestromung, Produktion und Aktorbewegung sind **nicht freigegeben** (`../../rev-a3-layout-280x260/release-status.json`, alle Freigaben `false`).

## 1. Aufgabe der PMU

Die PMU sitzt zwischen dem Akku und allen Verbrauchern des Roboters. Sie

- schaltet die Energie ein und aus (Taster, Selbsthaltung, kein automatischer Wiederanlauf),
- trennt die Antriebe getrennt vom Rest (Motion-Gate), damit Rechner und Logik weiterlaufen, wenn die Antriebe gesperrt sind,
- misst Strom, Spannung und Temperaturen und schaltet bei Grenzwertverletzung ab, zuerst per Software, dann als Rückfallebene in Hardware,
- nimmt Bremsenergie der Antriebe über einen analogen Bremschopper auf,
- meldet ihren Zustand per CAN an den Linux-PC und an eine LED-Leiste,
- führt ein Ereignisprotokoll, Fehleraufzeichnungen und einen Trend.

Grundsatz (festgelegt 2026-12-06): **Software schaltet zuerst, Hardware ist die Rückfallebene.** Einstellbare Schwellen liegen in der ESP32-Firmware; feste Hardware-Schwellen liegen bewusst dahinter und wirken ohne Firmware.

## 2. Eckdaten

| Größe | Wert | Quelle |
|---|---|---|
| Akku | Li-Ion 10s7p, 36 V nominal, 42,0 V voll, BMS-Abschaltung 27,5 V, 17,5 Ah, 630 Wh | BAT-001 |
| Dauerstrom / Spitze | 50 A dauernd, 150 A für 1–3 s (BMS-Angabe, kein Betriebsziel) | BAT-002 |
| Rückspeisung in den Akku | nicht erlaubt; Bremsfall höchstens 8,6 A | BAT-003, Vorgabe 2026-12-07 |
| Externe Sicherung | 60 A, mindestens 42 V DC (besser 60 V); genaues Teil und Kennlinie offen (Prüftor E0) | BAT-004 |
| Platine | Rev A3, 280 × 260 mm, 4 Lagen, Kupfer 70/35/35/70 µm, 1,6–1,7 mm, FR-4 Tg 125–135 °C (gewählt Tg 130) | PCB-001, Entscheidung 2026-12-18 |
| Bauteile | 458 Schaltplansymbole: 408 Bauteile, 40 Messpunkte, 10 Netzbrücken; 378 Bauteile vom Werk, 17 von Hand, 5 eingepresst, 4 unbestückt | Stromlaufplan-Bericht, Stückliste |
| Steuerung | ESP32-S3-WROOM-1-N8 (U10), WLAN und Bluetooth aus | CTRL-001, Entscheidung 2026-12-18 |
| Kommunikation | klassisches CAN, 1 Mbit/s, lineares Rückgrat, 12 RobStride-Gelenke + PMU | COM-001, COM-002 |
| PCB-Stand | SHA-256 `3082e9aa4ce4a93a652d83b3fbe6c230f83f38a0e68d489a1941943b575db952`, KiCad 10.0.9 | `release-status.json` |

## 3. Energiepfad (Blockbild)

```
 Akku 10s7p ─ 60-A-Sicherung (extern) ─ J1 ─┬─ D1 TVS 43 V (BATT_FUSED_P)
                                            │
                     RSH1 0,5 mΩ (INA228 U11, Kelvin)
                                            │
          Hauptschalter: LM74930-Q1 (U1) + Q1–Q6 PSMN1R0-100ASFJ (3 + 3, Rücken an Rücken)
                                            │
                                     SYS_BUS (Systembus) ── D2 TVS 43 V, D404 Schottky
         ┌───────────────────────┬──────────┴────────────────────────────┐
  eFuse U3 TPS26631        eFuse U4 TPS26631                Motion-Gate: TPS48110-Q1 (U2)
  → J9 PC-Wandler 12 V     → J10 5-V-Wandler (galv. getrennt)   + Q7–Q10 PSMN1R4-100ASEJ (2 + 2)
                             5 V zurück über J11 → U12 3,3 V    + RSH2 0,5 mΩ (Strom über IMON)
                             → ESP32, CAN, LED-Leiste J18                   │
                                                                     MOTION_BUS
                         ┌──────────────┬──────────────┬─────────────┬──────┴─────────────┐
                    J3/J4 linker   J5/J6 rechter   J7 Fahrantrieb  J8 Lift-Wandler   Bremschopper
                    Arm (+/−)      Arm (+/−)       ESS23 (8 A)     24 V (extern)     analog, eigen-
                                                                                     ständig → J12
                                                                                     Widerstandsbank
                                                                                     2 × 8,2 Ω
 Rückleiter: J2 (BATT_N), Sternpunkt NT9/NT10; LOGIC_GND, CHOP_GND getrennte Netze, Schottky-Paare D411–D414
```

Gesperrte Topologie (LOCKED): eine einzige Schmelzsicherung (extern, 60 A), keine Sicherungen in den Abgängen, keine Vorladeschaltung, Sternverteilung der Leistung, kein Hochstrom-Rückfluss über die Logikmasse (TOP-001 bis TOP-006).

### Anschlüsse

| Anschluss | Funktion | Ausführung |
|---|---|---|
| J1, J2 | Akku plus / minus | Würth 7461103, M5, eingepresst |
| J3, J4 / J5, J6 | linker / rechter Arm, plus und Rückleiter | Würth 7461103, M5, eingepresst |
| J7 | Fahrantrieb (zwei ESS23), 8 A Spitze | Phoenix MSTB 2,5/2 |
| J8 | Eingang 24-V-Lift-Wandler (Motion-Bus) | Phoenix MSTB 2,5/2 |
| J9, J10 | Eingang PC-Wandler, Eingang 5-V-Wandler (je über eFuse) | Phoenix MSTB 2,5/2 |
| J11 | geregelte 5 V vom Wandler zurück | Phoenix MSTB 2,5/2, Stecker kodiert (E5) |
| J12 | externe Bremswiderstandsbank | Phoenix MSTB 2,5/2 |
| J13 | 24-V-Klemmmessung Lift, unbestückt | Phoenix MSTB 2,5/2 |
| J14, J15 | NTC der Widerstandsbank (Analog-Schutz / Telemetrie) | Phoenix MSTB 2,5/2 |
| J16, J17 | CAN ein / aus | JST GH 4-polig |
| J18 | LED-Leiste 5 V, Daten, Masse | Phoenix MSTB 2,5/3 |
| J20 | Ein/Aus-Taster | Stiftleiste 2-polig |
| J21 | Service-UART und Boot (1 GND, 2 RX, 3 TX, 4 BOOT, 5 EN) | Stiftleiste 5-polig |
| J22 | Freigabeschleife Not-Halt (offen = Antriebe aus) | Stiftleiste 3-polig |
| J23 | I²C für Erweiterung | Stiftleiste 3-polig |
| J24 | Hall-Stromsensor am Ladekabel | JST GH 3-polig |

## 4. Schutzkonzept

### 4.1 Schichten

| Schicht | Wirkt auf | Braucht Firmware? |
|---|---|---|
| Firmware-Grenzwerte (Strom, Spannung, Temperatur, Lebenszeichen, Ruhestrom) | Motion-Gate, geordnetes Herunterfahren | ja |
| Hardware Motion-Gate (TPS48110: Überstrom, Kurzschluss, Übertemperatur über Q11) | Motion-Bus | nein |
| Motion-Freigabe-Latch U27 (Watchdog, ESP-Reset, J22, Unterspannung U5, Chopper-Fehler) | Motion-Gate | nein |
| Hauptschalter (LM74930: Überstrom, Kurzschluss, Unter-/Überspannung, Rückstrom) | alles hinter RSH1 | nein |
| Bremschopper (analog, eigene Versorgung aus dem Motion-Bus) | Motion-Bus-Spannung | nein |
| eFuses U3/U4 (Strom, Überspannung, Latch-off) | PC- und 5-V-Zweig | nein |
| Externe 60-A-Sicherung, BMS | gesamter Akkustrom | nein |

### 4.2 Schwellen (Startwerte)

| Funktion | Firmware (Parameter) | Hardware (fest) |
|---|---|---|
| Strom gesamt | Warnung > 45 A nach 1 s, Stopp > 50 A nach 2 s (SW-001) | Hauptschalter 80 A nach 0,5 s, Kurzschluss 120 A (MAIN-003) |
| Strom Antriebe | – | Motion 60 A nach 0,12–0,23 s (C10 = 10 µF), Kurzschluss 100 A; endet vor dem Hauptschalter (MOT-004, E13) |
| Unterspannung | Warnung 33,5 V, Heimfahrt 33,0 V, Herunterfahren 31,5 V (geschätzte Ruhespannung); schneller Einbruch 31,0 V für 20 ms stoppt Motion (SW-002, E11) | Hauptschalter 29,0 V (Toleranz 28,0–30,4 V) nach 0,5 s; Motion-Latch 29,3 V |
| Überspannung | Chopper-Warnung 43,5 V, geordneter Stopp 45,0 V | Chopper ein 43,0 V / aus 42,4 V; Motion aus 46,0 V; Hauptschalter 44–45 V; eFuses 49,44 V |
| Temperatur (NTC auf der Platine) | Warnung 60 °C, Antriebe stoppen 70 °C, Herunterfahren 80 °C | Q11 an U2, typisch 150 °C; Chopper-NTC an J14 |
| Lebenszeichen Linux | Ausfall > 0,5 s: Motion sperren; nach `linux_lost_poweroff_min` (10 min) ausschalten | – |
| Watchdog ESP32 | – | TPS3431 U51, 1,36–1,84 s, löscht das Motion-Latch |

Die Firmware-Grenzen sind über die Service-Seite jederzeit änderbar, auch im Betrieb (Entscheidung des Projektinhabers 2026-12-18). Die Hardware-Schwellen bleiben davon unberührt.

### 4.3 Bedienung und Zustände der Hardware

- **Aus:** Nur Akku/BMS, die Abschaltdomäne des LM74930 und ein stromsparender Weck-Latch sind versorgt (CTRL-002). ESP32, LED, PC und 5-V-Wandler sind stromlos.
- **Start:** Kurzer Tastendruck (ca. 174 ms Entprellung) gibt ein Startfenster von 4,80–5,27 s. In dieser Zeit muss der ESP32 die Selbsthaltung `ESP_MAIN_HOLD` (IO14) setzen. Die Selbsthaltung allein schaltet den Hauptschalter nie ein (ODER-Glied U22 mit dem Startfenster auf den KILL-Eingang von U16 LTC2954).
- **Aus per Taster:** kurzer Druck = Bitte um geordnetes Herunterfahren (Firmware); langer Druck 4,1–9,5 s = hartes Aus ohne Firmware.
- **Antriebe:** Das Motion-Gate ist im Grundzustand aus. Es braucht eine geschlossene Not-Halt-Schleife an J22, einen bedienten Watchdog, ein gesetztes Freigabe-Latch (Reset-Flanke und Anforderung über IO11/IO12) und keinen Fehler. Kein automatischer Wiederanlauf nach Fehler oder Neustart (SW-003).
- **Laden:** Ein Hall-Sensor am Ladekabel (J24, IO8) erkennt Laden; während des Ladens sperrt die Firmware die Antriebe (CTRL-006, E10).

## 5. Firmware (ESP32-S3)

Ordner `firmware/pmu-esp32`. Stand: **am PC und mit nachgebildeter PMU getestet, auf ESP-IDF v5.5.7 gebaut und im Emulator geprüft; noch nie auf der Platine gelaufen.**

| Teil | Inhalt |
|---|---|
| Kern `pmu_core` (C11, ohne ESP-IDF) | Parameter mit Grenzen und Regeln (77 Parameter, 13 Regeln), 56 Ereigniscodes, Messen und Überwachen, Lebenszyklus, Motion-Freigabe, Ladeerkennung und Ladezustand, Fehleraufzeichnung und Trend, Update über CAN (ISO-TP, SHA-256) |
| Plattform `main/` | Pins, ADC, INA228, CAN (TWAI), LED (RMT), Flash-Bereiche, Rücknahme eines fehlerhaften Updates durch den Bootloader |
| Tests | 6 Testprogramme mit 487 Prüfungen am PC (mit Sanitizern), nachgebildete PMU über UDP, Emulator-Prüfung (QEMU) für Speicher und Neustart |
| Verträge | `contracts/hardware/pmu-can-interface.md`, `pmu-parameters.yaml`, `pmu-events.yaml`, `pmu-recorder.md`, `pmu-battery.md`, `pmu-update.md`; die C-Tabellen werden daraus erzeugt |

Pinbelegung (Auszug): CAN TX IO17, RX IO16, STB IO41; I²C IO9/IO10 (INA228 an 0x40); LED IO18; Hall IO8; Temperaturen IO1/IO2/IO4; Motion-Strom IO5; Busspannungen IO6/IO7; Fehlerleitungen IO35–IO40; Freigabe IO11/IO12, Rückmeldung IO42; Watchdog IO13; Selbsthaltung IO14; PC-eFuse-Fehler IO15; Not-Halt-Rücklesen IO47; Chopper bereit IO48. Vollständig: `../../FIRMWARE_ANFORDERUNGEN.md`.

## 6. Linux-Seite

| Teil | Ordner | Aufgabe |
|---|---|---|
| PMU-Dienst | `src/homemy_pmu_service` | CAN-Brücke, Service-Seite im Browser (Messwerte, Parameter, Ereignisse, Aufzeichnungen, Firmware-Update), lokale Schnittstelle (Unix-Socket), Kommandozeile |
| ROS-2-Brücke | `src/homemy_pmu_bridge` | veröffentlicht den PMU-Zustand in ROS 2 Jazzy, sendet das Lebenszeichen |
| Lebenszyklus-Manager | `src/homemy_boot_manager` | Startprüfung, Zustände, geordnetes Herunterfahren, Fehlerprotokoll |
| Vorlagen | systemd, networkd, polkit | nicht installiert |

Verträge: `contracts/ros/pmu-linux.md`, `contracts/ros/lifecycle-manager.md`. Zugriff vom Mac nur über den Linux-PC; Update der PMU-Firmware über CAN.

Entscheidung 2026-12-19: Robotersoftware und Service-Seite dürfen die Antriebe jederzeit freigeben (gegen die Empfehlung; Restrisiko dokumentiert in `docs/decisions/2026-12-19-pmu-linux-integration.md`). Die Hardware-Kette (J22, Watchdog, Latch) bleibt davon unberührt.

## 7. Stand der Nachweise

| Nachweis | Ergebnis | Art |
|---|---|---|
| ERC, DRC (neu gefüllt und gespeicherte Füllung), offene Verbindungen, Parität Schaltplan ↔ Platine | 0 / 0 / 0 / 0 | Werkzeug (KiCad 10.0.9), 2026-12-18 |
| 42-V-Abstandsregel 0,4 mm auf den Außenlagen | aktiv, 0 Meldungen; benannte IC-Ausnahmen | Werkzeug |
| Fertigungsdaten gegen Platine (gerbv, 11 Lagen) | 0 Abweichungen | Werkzeug, 2026-12-18 |
| Lesbarer Stromlaufplan gegen Netzliste | 458 Symbole, 0 Fehler | Skript, 2026-12-18 |
| Verluste Hauptpfad bei 50 A | 4,69 W Kupfer (20 °C); gesamt 15,9 W mit Shunts und FETs | Rechnung |
| Erwärmung bei 50 A dauernd | RSH1: 74 °C frei bei 25 °C; 110 °C eingebaut bei 40 °C | Abschätzung, keine Messung |
| Durchbiegung | höchstens 0,34 mm bei 10 N mit zehn Löchern | Rechnung |
| Firmware | 487 Prüfungen am PC, Build ohne Warnungen, Emulator | Test, nicht auf Hardware |
| Linux-Dienste | Tests grün, ROS-2-Pakete gebaut | Test, nicht am Roboter |
| **Physische Prüfungen** | **keine** | – |
| **Unabhängige Prüfung durch eine Fachperson** | **ausstehend** (Gegenstand dieses Ordners) | – |

Frühere Prüfungen: Gegenprüfung A2 vom 2026-11-16 (GP-01 bis GP-25, alle entschieden), Vorprüfung A3 vom 2026-12-07. Beide wurden mit KI-Agenten erstellt; eine menschliche Fachprüfung gab es bisher nicht.

## 8. Bewusst entschiedene Punkte (Restrisiken)

Diese Punkte sind keine Versäumnisse, sondern Entscheidungen des Projektinhabers. Prüfer dürfen und sollen widersprechen, wenn sie das Risiko anders bewerten.

| Punkt | Entscheidung | Restrisiko |
|---|---|---|
| E1 Kupferschienen | entfallen; Rückleiter breiter im Kupfer | Wärme an RSH1 (110 °C geschätzt eingebaut); Messung in der Erprobung |
| E3 Abgänge (GP-19) | keine Sicherung je Abgang (gesperrte Anforderungen) | dünne Leitungen nur gemeinsam geschützt; Ruhestromprüfung der Firmware |
| Lift-Wandler 20 A (2026-12-16) | Modul ohne Typenschild, 20 A | schützt J8 (12 A) und 1,0 mm² nicht mehr; vom Eigentümer getragen |
| E4a Arme | Ablegen vor geplantem Abschalten | Sofort-Stopps lassen die Arme fallen (keine Bremsen) |
| E4b Motion-Schalter defekt | Erkennung durch Firmware über `MOTION_BUS_ADC` | zwei Fehler gleichzeitig (FET + ESP32) bleiben unerkannt |
| E4c Not-Halt | einkanalig an J22 auf das Latch | kein zweiter Kanal; endgültige Sicherheitsarchitektur erst für Rev B |
| E5 5-V-Eingang | kein Überspannungsschutz; galvanisch getrennter Wandler und kodierter Stecker | Verwechslung oder Wandlerfehler trifft die ganze Logik |
| E6 Akkuanschluss | nicht verpolungsfest; Druck, Kappen, J2 gedreht | Verpolung zerstört U1/U11 |
| E8 Schutzlack | keiner; 42-V-Stellen auf 0,4 mm aufgeweitet | Feuchte/Schmutz nur durch das Gehäuse geschützt |
| A3-36 Q11-Messleitung | unverändert | ca. 1–2 mV Masseversatz, < 1 K |
| D415 Klemmdiode | Anschluss unverändert | Ströme abgeschätzt, Messung bei Kurzschluss |
| Basismaterial | Tg 130 (Press-fit-Qualifikation) | wenig Wärmereserve; Firmware-Temperaturstufen |
| FW-74 Chopper-Bereitmeldung | Platine unverändert, Firmware prüft nach Hochlauf | kurz ohne Chopper bei geplantem Stopp nach Ausfall der Meldung |
| Freigabe der Antriebe | Robotersoftware und Service-Seite jederzeit | Fehlbedienung über die Service-Seite |
| Grenzen im Betrieb änderbar | jederzeit | falsche Werte im Betrieb |

Vollständig: `../2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md` (E1–E13 mit Nachträgen), `../../rev-a3-layout-280x260/A3_ARBEITSPROTOKOLL.md`.

## 9. Offene Punkte

1. **Externe Prüfung** dieser Platine nach dem [Prüfkonzept](PRUEFKONZEPT.md) (Mensch und KI-Agent).
2. Wandler ohne Typenschild (Lift 24 V/20 A, PC, 5 V) vermessen; Eingangsdaten fehlen (`verification-plan.md`, V3/T6).
3. Innenwiderstand der Akkuquelle; genaues Teil und Kennlinie der 60-A-Sicherung (Prüftor E0).
4. Stromverteilung der kleinen Abgänge nicht gerechnet (A3-51 Rest).
5. Bestellnummer der 8,2-Ω-Widerstände und der Sicherung im Bankkabel offen (externe Stückliste).
6. Lieferbarkeit und Annahme der Daten durch einen Fertiger nicht geprüft.
7. Prüfstand-Inbetriebnahme nach `../../rev-a3-layout-280x260/PRUEFSTAND_ANLEITUNG.md` (Entwurf, nicht durchgeführt).
8. Für Rev B vorgemerkt: eigenes Messnetz Q11, Chopper-Versorgung auch aus dem Systembus, endgültige Not-Halt- und Sicherheitsarchitektur, Schutzlack, Gehäuse und Wärmeabfuhr.

## 10. Wo was liegt

| Thema | Datei |
|---|---|
| Anforderungen (maschinenlesbar) | `hardware/power-management-unit/requirements.yaml` |
| Topologie und Schutzidee | `hardware/power-management-unit/ASTRA_PCB_HANDOFF.md` |
| Anschlüsse und Layoutregeln | `hardware/power-management-unit/interfaces-and-layout.md` |
| Schaltungsauslegung, Rechnungen, Datenblätter | `hardware/power-management-unit/rev-a/` (`design/`, `evidence/`, `manufacturing/`) |
| KiCad-Projekt A3 | `hardware/power-management-unit/rev-a3-layout-280x260/kicad/HomeMy_PMU_RevA.kicad_pro` |
| Stromlaufplan als PDF (lesbar und KiCad-Export) | `hardware/power-management-unit/rev-a3-layout-280x260/stromlaufplan/` |
| Stücklisten, Positionsdaten, Fertigerangaben | `hardware/power-management-unit/rev-a3-layout-280x260/manufacturing/` |
| Prüfskripte und Berichte A3 | `.../rev-a3-layout-280x260/werkzeuge/`, `.../reports/`, `.../nachweise/` |
| Arbeitsprotokoll A3 | `.../rev-a3-layout-280x260/A3_ARBEITSPROTOKOLL.md` |
| Entscheidungen und Änderungsliste | `hardware/power-management-unit/reviews/2026-12-06-stand-simulation-kosten/` |
| Prüf- und Inbetriebnahmestrategie | `verification-plan.md` (V0–V6), `DESIGN_REVIEW_AND_BRINGUP.md` (D0–D7, E0–E2, T0–T8) |
| Firmware-Anforderungen | `hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md` |
| Firmware | `firmware/pmu-esp32/` |
| Linux-Dienste | `src/homemy_pmu_service`, `src/homemy_pmu_bridge`, `src/homemy_boot_manager` |
