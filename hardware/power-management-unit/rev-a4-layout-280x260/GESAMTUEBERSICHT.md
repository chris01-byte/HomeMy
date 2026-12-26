# Gesamtübersicht PMU, Platine Rev A4 (Stand 2026-12-24)

Diese Übersicht beschreibt die Power-Management-Unit (PMU) des HomeMy-Roboters als Ganzes: Platine, Schutzkonzept, Firmware, Linux-Seite, Stand der Nachweise, bewusst getroffene Entscheidungen und offene Punkte. Sie ist der Einstieg für externe Prüfer und für den Projektinhaber.

Sie fasst andere Unterlagen zusammen und ersetzt sie nicht. Bei Abweichungen gilt die Reihenfolge der Quellen in [`../README.md`](../README.md) („Quellen der Wahrheit“). Die Fassung für A3 steht als Momentaufnahme in `../reviews/2026-12-19-pruefkonzept-extern/`.

**Freigabestatus:** Entwurf. Bestellung, Bestückung, Bestromung, Produktion und Aktorbewegung sind **nicht freigegeben** ([release-status.json](release-status.json), alle Freigaben `false`).

## 1. Aufgabe der PMU

Die PMU sitzt zwischen dem Akku und allen Verbrauchern des Roboters. Sie

- schaltet die Energie ein und aus (Taster, Selbsthaltung, kein automatischer Wiederanlauf),
- sperrt die Antriebe unabhängig vom Rest (Motion-Gate), damit Rechner und Logik weiterlaufen, wenn die Antriebe gesperrt sind,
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
| Rückspeisung in den Akku | nicht erlaubt, ausgenommen höchstens 3 As je Bremsvorgang (Entscheidung 2026-12-23); Bremsen aller Antriebe zusammen höchstens 8,6 A | BAT-003 |
| Sicherung | im Akku, 60 A; Typ und Spannung (mindestens 58 V DC) noch abzulesen (Prüftor E0); keine weitere Sicherung | BAT-004, Entscheidung 2026-12-23 |
| Platine | Rev A4, 280 × 260 mm, 4 Lagen, Kupfer 70/35/35/70 µm, 1,60–1,86 mm, FR-4 Tg 125–135 °C, Oberfläche chemisch Zinn | PCB-001, Entscheidungen 2026-12-18 und 2026-12-23 |
| Bauteile | 521 Schaltplansymbole, darunter 46 Messpunkte und 10 Netzbrücken; 433 SMD-Teile vom Werk, 19 von Hand, 6 eingepresst, 7 unbestückt | `manufacturing/README.md` |
| Steuerung | ESP32-S3-WROOM-1-N8 (U10), WLAN und Bluetooth aus | CTRL-001, Entscheidung 2026-12-18 |
| Kommunikation | klassisches CAN, 1 Mbit/s, lineares Rückgrat, 12 RobStride-Gelenke + PMU | COM-001, COM-002 |
| PCB-Stand | SHA-256 `5f4d1eb54e787b1653cd3b9bd025a91125cf90acd358fdd211131f77b0ab93df`, KiCad 10.0.9 | `release-status.json` |

## 3. Energiepfad (Blockbild)

```
 Akku 10s7p mit 60-A-Sicherung ─── J1 ─────┬─ D1 TVS 43 V (BATT_FUSED_P)
                                            │
                     RSH1 0,5 mΩ (INA228 U11, Kelvin)
                                            │
          Hauptschalter: LM74930-Q1 (U1) + Q1–Q6 PSMN1R0-100ASFJ (3 + 3, Rücken an Rücken)
                                            │
                        SYS_BUS (Systembus) ── D2, D501, D502 TVS 43 V, D404 Schottky,
                                               C501 220 µF mit R501 0,15 Ω in Reihe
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

Gesperrte Topologie (LOCKED): eine einzige Schmelzsicherung (60 A, im Akku), keine Sicherungen in den Abgängen, keine Vorladeschaltung, Sternverteilung der Leistung, kein Hochstrom-Rückfluss über die Logikmasse (TOP-001 bis TOP-006).

### Anschlüsse

| Anschluss | Funktion | Ausführung |
|---|---|---|
| J1, J2 | Akku plus / minus | Würth 7461103, M5, eingepresst |
| J3, J4 / J5, J6 | linker / rechter Arm, plus und Rückleiter | Würth 7461103, M5, eingepresst |
| J7 | Fahrantrieb (zwei ESS23), 8 A Spitze | Phoenix MSTB 2,5/2 |
| J8 | Eingang 24-V-Lift-Wandler (Motion-Bus) | Phoenix MSTB 2,5/2 |
| J9, J10 | Eingang PC-Wandler, Eingang 5-V-Wandler (je über eFuse) | Phoenix MSTB 2,5/2 |
| J11 | geregelte 5 V vom Wandler zurück | Phoenix MSTB 2,5/2 |
| J12 | externe Bremswiderstandsbank | Phoenix MSTB 2,5/2 |
| J13 | 24-V-Klemmmessung Lift, unbestückt | Phoenix MSTB 2,5/2 |
| J14, J15 | NTC der Widerstandsbank (Analog-Schutz / Telemetrie) | Phoenix MSTB 2,5/2 |
| J16, J17 | CAN ein / aus | JST GH 4-polig |
| J18 | LED-Leiste 5 V, Daten, Masse | Phoenix MSTB 2,5/3 |
| J20 | Ein/Aus-Taster | Phoenix MC 1,5/2 mit Schraubflansch |
| J21 | Service-UART und Boot (1 GND, 2 RX, 3 TX, 4 BOOT, 5 EN) | Stiftleiste 5-polig |
| J22 | Stopp-Schleife (offen = Antriebe aus): 1 Speisung, 2 Masse, 3 Rückleitung | Phoenix MC 1,5/3 mit Schraubflansch |
| J23 | I²C, unbestückt | Stiftleiste 3-polig |
| J24 | Ladestromsensor, leer bis zum Projekt Ladestation | JST GH 3-polig |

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
| Sicherung 60 A im Akku, BMS | gesamter Akkustrom | nein |

### 4.2 Wer schaltet wann

Firmware-Werte sind Startwerte und einstellbar, Hardware-Werte sind fest. Fenster für 0 bis 60 °C aus [MESSLISTE.md](MESSLISTE.md), Abschnitt 4; keiner ist gemessen.

**Strom, von klein nach groß**

| Strom | nach | wer | Wirkung |
|---|---|---|---|
| 1,2–1,4 A | 3–11 ms | Begrenzer im LED-Kabel | Streifen dunkel, Rest läuft |
| 12 A im Stillstand | 2 s | Firmware, Motion-Strom | geordneter Stopp; ab 24,5 A Antriebe sofort gesperrt |
| 15 A in der Einschaltrampe | 0,2 ms | Firmware | Gate schließt, Quittung nötig |
| 45 A | 1 s | Firmware | Warnung, weniger Last |
| 50 A im Mittel über 5 s | – | Firmware | geordneter Stopp |
| 50 A | 2 s | Firmware | geordneter Stopp; bleibt der Strom dabei 1 s darüber, Antriebe sofort gesperrt |
| 58–66 A (nur Antriebe) | 0,11–0,21 s | Motion-Gate | sofortiger Stopp, Speicher |
| 59–105 A (gesamt) | 0,33–0,77 s | Hauptschalter | alles aus |
| 88–118 A (nur Antriebe) | 2,7–5 µs | Motion-Gate, Kurzschluss | sofortiger Stopp, Speicher |
| 102–134 A (gesamt) | Mikrosekunden | Hauptschalter, Kurzschluss | alles aus |
| 60 A Nennwert | Sekunden bis Minuten | Sicherung im Akku | Kennlinie offen |
| 150 A | mindestens 1 s angenommen | BMS | Annahme A21 |
| 3,1–3,6 A / 1,8–2,1 A | 0,15–0,24 s | Sicherungen `U3` PC / `U4` 5 V | Zweig aus bis zum nächsten Einschalten |

Zwischen rund 13 A und 50 A schützt in den einzelnen Abgängen nichts die Leitung, außer im Stillstand (angenommenes Restrisiko, E3). Die Fenster von Motion-Gate und Hauptschalter überlappen im Strom; die Zeit staffelt sie.

**Spannung, von unten nach oben**

| Spannung | nach | wer | Wirkung |
|---|---|---|---|
| 27,5 V | unbekannt | BMS | Akku trennt |
| 28,0–30,5 V | 0,2–0,8 s | Hauptschalter | alles aus |
| 28,3–30,2 V | 0,1–0,2 s, tief ab 23 ms | Motion-Gate (`U5`) | Antriebe aus, Speicher |
| 31,0 V gemessen | 20 ms | Firmware | Antriebe sofort gesperrt |
| 33,0 / 34,5 / 35,0 V Ruhespannung | 5 / 5 / 10 s | Firmware | Herunterfahren mit Ablegen / zur Ladestation / Warnung |
| 33,5 V Ruhespannung | beim Start | Firmware | darunter kein Einschalten |
| 42,1–42,7 / 42,7–43,3 V | sofort | Bremschopper aus / ein | |
| 43,5 V | 10 ms | Firmware | Warnung; ohne Chopper sofortiger Stopp |
| 45,0 V | 10 ms | Firmware | sofortiger Stopp |
| 45,7–46,3 V | sofort | Chopper-Steuerung | Antriebe aus, Speicher; der Chopper arbeitet weiter |
| 43,2–47,1 V am Akkueingang | sofort | Hauptschalter | alles aus |
| 48,2–50,7 V | sofort | Sicherungen `U3`, `U4` | Zweig aus, kommt von selbst wieder |
| 48–53 V | – | Schutzdioden | begrenzen kurze Spitzen |
| 14–17 V | sofort | Diode hinter dem PC-Wandler | begrenzt, bis `U3` trennt |

Die beiden unteren Hardware-Fenster überlappen: Hängt die Firmware, kann der Rechner vor den Antrieben ausgehen.

**Temperatur und Zeit:** Platine 60 / 70 / 80 °C Warnung / geordneter Stopp / Herunterfahren; Bremswiderstand 68 / 75 °C (Firmware, `J15`) und 82–86 °C (Hardware, `J14`); `Q11` typisch 150 °C, zählt nicht als Schutz der Platine. Lebenszeichen von Linux 0,5 s; Hardware-Watchdog 1,36–1,84 s; nach 10 min ohne Linux aus.

Die Firmware-Grenzen sind über die Service-Seite jederzeit änderbar, auch im Betrieb (Entscheidung 2026-12-18, bestätigt 2026-12-23).

### 4.3 Bedienung und Zustände der Hardware

- **Aus:** Nur Akku/BMS, die Abschaltdomäne des LM74930 und ein stromsparender Weck-Latch sind versorgt (CTRL-002). ESP32, LED, PC und 5-V-Wandler sind stromlos.
- **Start:** Kurzer Tastendruck (ca. 174 ms Entprellung) gibt ein Startfenster von 4,80–5,27 s. In dieser Zeit muss der ESP32 die Selbsthaltung `ESP_MAIN_HOLD` (IO14) setzen. Die Selbsthaltung allein schaltet den Hauptschalter nie ein (ODER-Glied U22 mit dem Startfenster auf den KILL-Eingang von U16 LTC2954).
- **Aus per Taster:** kurzer Druck = geordnetes Herunterfahren. Gehalten: nach 3 s Warnung, nach 5 s loslassen und aus, sobald die Arme liegen (Firmware); unabhängig davon trennt die Hardware nach 8,8–23,3 s (`C204` = 2,2 µF).
- **Schwacher Akku:** Unter 33,5 V bricht die Firmware das Einschalten ab; unter 30,7–33,7 V schließt der Hauptschalter gar nicht erst.
- **Antriebe:** Das Motion-Gate ist im Grundzustand aus. Es braucht eine geschlossene Stopp-Schleife an J22, einen bedienten Watchdog, ein gesetztes Freigabe-Latch (Reset-Flanke und Anforderung über IO11/IO12) und keinen Fehler. Kein automatischer Wiederanlauf nach Fehler oder Neustart (SW-003). Vor jeder Freigabe blinkt der Streifen 2 s gelb, solange sie gilt blinken seine Enden; nach 5 min Stillstand sperrt die Firmware selbst.
- **Laden:** Bis zum eigenen Projekt Ladestation nur am Akku bei ausgeschaltetem Roboter. Ein Sensor an J24 kann Laden erkennen und die Antriebe sperren (CTRL-006, E10); er ist nicht vorhanden und in der Firmware abgeschaltet.

## 5. Firmware (ESP32-S3)

Ordner `firmware/pmu-esp32`. Stand: **am PC und mit nachgebildeter PMU getestet, auf ESP-IDF v5.5.7 gebaut und im Emulator geprüft; noch nie auf der Platine gelaufen.**

| Teil | Inhalt |
|---|---|
| Kern `pmu_core` (C11, ohne ESP-IDF) | Parameter mit Grenzen und Regeln (90 Parameter, 14 Regeln), 83 Ereigniscodes, Messen und Überwachen, Lebenszyklus, Motion-Freigabe, Ladeerkennung und Ladezustand, Fehleraufzeichnung und Trend, Update über CAN (ISO-TP, SHA-256) |
| Plattform `main/` | Pins, ADC, INA228, CAN (TWAI), LED (RMT), Flash-Bereiche, Rücknahme eines fehlerhaften Updates durch den Bootloader |
| Tests | 7 Testprogramme mit 1641 Prüfungen am PC (mit Sanitizern), nachgebildete PMU über UDP, Emulator-Prüfung (QEMU) für Speicher, Neustart und Absturz |
| Verträge | `contracts/hardware/pmu-can-interface.md`, `pmu-parameters.yaml`, `pmu-events.yaml`, `pmu-recorder.md`, `pmu-battery.md`, `pmu-update.md`; die C-Tabellen werden daraus erzeugt |

Pinbelegung (Auszug): CAN TX IO17, RX IO16, STB IO41; I²C IO9/IO10 (INA228 an 0x40); LED IO18; Hall IO8; Temperaturen IO1/IO2/IO4; Motion-Strom IO5; Busspannungen IO6/IO7; Fehlerleitungen IO35–IO40; Freigabe IO11/IO12, Rückmeldung IO42; Watchdog IO13; Selbsthaltung IO14; PC-eFuse-Fehler IO15; Stopp-Schleife zurückgelesen IO47; Chopper bereit IO48. Vollständig: `../FIRMWARE_PLATINENDATEN.md`.

## 6. Linux-Seite

| Teil | Ordner | Aufgabe |
|---|---|---|
| PMU-Dienst | `src/homemy_pmu_service` | CAN-Brücke, Service-Seite im Browser (Messwerte, Parameter, Ereignisse, Aufzeichnungen, Firmware-Update), lokale Schnittstelle (Unix-Socket), Kommandozeile |
| ROS-2-Brücke | `src/homemy_pmu_bridge` | veröffentlicht den PMU-Zustand in ROS 2 Jazzy, sendet das Lebenszeichen |
| Lebenszyklus-Manager | `src/homemy_boot_manager` | Startprüfung, Zustände, geordnetes Herunterfahren, Fehlerprotokoll |
| Vorlagen | systemd, networkd, polkit | nicht installiert |

Verträge: `contracts/ros/pmu-linux.md`, `contracts/ros/lifecycle-manager.md`, `contracts/ros/motion-control.md` (Bewegungssteuerung, noch nicht umgesetzt). Zugriff vom Mac nur über den Linux-PC; Update der PMU-Firmware über CAN.

Entscheidung 2026-12-19: Robotersoftware und Service-Seite dürfen die Antriebe jederzeit freigeben (gegen die Empfehlung; Restrisiko dokumentiert in `docs/decisions/2026-12-19-pmu-linux-integration.md`). Die Hardware-Kette (J22, Watchdog, Latch) bleibt davon unberührt.

## 7. Stand der Nachweise

| Nachweis | Ergebnis | Art |
|---|---|---|
| ERC, DRC (neu gefüllt und gespeicherte Füllung), offene Verbindungen, Parität | je 0 | Werkzeug (KiCad 10.0.9), 2026-12-24 |
| Netzliste gegen A3 | keine unbeabsichtigte Abweichung | Skript, 2026-12-24 |
| Fertigungsdaten gegen Platine (gerbv) | keine Abweichung | Werkzeug, 2026-12-24 |
| Kupferverluste bei 50 A | 4,74 W (20 °C) | Rechnung |
| Erwärmung bei 50 A dauernd | `RSH1` 75 °C offen bei 25 °C, 111 °C eingebaut bei 40 °C | Abschätzung, keine Messung |
| Messliste | 129 Widerstände, 15 Diodentests, 26 Sollfenster aus den Bauteilwerten; alle Messkontakte gegen die Netzliste geprüft | Skript, 2026-12-24 |
| Firmware | 1641 Prüfungen am PC, Bau ohne Warnungen, Emulator; Prüfstand-Ablauf mit dem Firmware-Kern durchgespielt | Test, nicht auf Hardware |
| Linux-Dienste | 34 Tests des Dienstes, ROS-2-Tests mit nachgebildeter PMU | Test, nicht am Roboter |
| **Physische Prüfungen** | **keine** | – |
| **Unabhängige Prüfung durch eine Fachperson** | **ausstehend** | – |

Alle bisherigen Prüfungen stammen von Werkzeugen und KI-Agenten; eine menschliche Fachprüfung gab es noch nicht.

## 8. Bewusst entschiedene Punkte (Restrisiken)

Diese Punkte sind keine Versäumnisse, sondern Entscheidungen des Projektinhabers. Prüfer dürfen und sollen widersprechen, wenn sie das Risiko anders bewerten.

| Punkt | Entscheidung | Restrisiko |
|---|---|---|
| E1 Kupferschienen | entfallen; Rückleiter breiter im Kupfer | Wärme an RSH1 (111 °C geschätzt eingebaut); Messung in der Erprobung, bis dahin höchstens 35 A dauernd |
| E3 Abgänge (GP-19) | keine Sicherung je Abgang (gesperrte Anforderungen) | dünne Leitungen nur gemeinsam geschützt; Ruhestromprüfung der Firmware |
| Lift-Wandler (2026-12-26) | Victron Orion-Tr 48/24-5A, galvanisch getrennt, statt des Moduls mit 20 A und seiner Schutzdiode | Überlast bleibt unter den 12 A von `J8`; ein Kurzschluss in der 42-V-Leitung wird wie bisher nur gemeinsam geschützt, am 24-V-Ausgang fließen dann bis 25 A |
| E4a Arme | Ablegen vor geplantem Abschalten, bis zu 20 s, seit 2026-12-25 überall, wo die Zeit reicht | Kurzschluss, gefährliche Spannung, Schalterdefekt, Stopp-Taster und fehlendes Lebenszeichen lassen die Arme fallen (keine Bremsen); das Lebenszeichen folgt als Schritt 2 |
| E4b Motion-Schalter defekt | Erkennung durch Firmware über `MOTION_BUS_ADC` | zwei Fehler gleichzeitig (FET + ESP32) bleiben unerkannt |
| E4c Stopp-Taster | einkanalig an J22 auf den Freigabespeicher; kein zweiter Abschaltweg, kein eigener Trennschalter | ein Einzelfehler kann ihn unwirksam machen; vor jeder Versuchsreihe erproben, der Akkustecker muss erreichbar sein |
| E5 5-V-Eingang | kein Überspannungsschutz; galvanisch getrennter Wandler, Stecker teilweise kodiert | `J11` nimmt weiter jeden 42-V-Stecker auf; Verwechslung oder Wandlerfehler trifft die ganze Logik |
| E6 Akkuanschluss | Kabel laut Projektinhaber durch seine Stecker verpolungssicher; J1 und J2 einmal montieren und messen | Verpolung an den Klemmen zerstört U1/U11 |
| Ladeleitung und Abgänge | keine weiteren Sicherungen; Schutz beim Laden im Projekt Ladestation | bis dahin keine Ladeleitung am Roboter |
| E8 Schutzlack | keiner; 42-V-Stellen auf 0,5 mm aufgeweitet | Feuchte/Schmutz nur durch das Gehäuse geschützt |
| A3-36 Q11-Messleitung | unverändert | 2,2–3,7 mV Masseversatz bei 50 A; bei pulsierendem Strom beobachten |
| Basismaterial | Tg 130 (Press-fit-Qualifikation) | wenig Wärmereserve; Firmware-Temperaturstufen |
| FW-74 Chopper-Bereitmeldung | Platine unverändert, Firmware prüft nach Hochlauf | kurz ohne Chopper bei geplantem Stopp nach Ausfall der Meldung |
| Freigabe der Antriebe | Robotersoftware und Service-Seite jederzeit; nach einem Not-Halt nur für einen neuen Auftrag eines Menschen (2026-12-24, in der Robotersoftware noch nicht eingebaut) | wer am Roboter arbeitet, muss den Stopp-Taster verriegelt lassen oder den Akku trennen |
| Robotersoftware schweigt | erst Arme ablegen, dann sperren (2026-12-24); ohne jedes Lebenszeichen weiter Sperre nach 0,5 s | die Antriebe bleiben bis zu 20 s länger an, ohne Verbindung zu ROS bis zu 4 s |
| Grenzen im Betrieb änderbar | jederzeit, Bereiche unverändert | falsche Werte im Betrieb; Gegenprobe von Hand nach jedem Abgleich |
| Kurzschlüsse | Akkuleitung und Kurzschluss direkt auf der Platine werden nicht beherrscht; Rechner kann bei starkem Kurzschluss mit ausgehen | danach gilt die Platine als beschädigt |

Vollständig: `../reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md` (E1–E13 mit Nachträgen), [A4_ARBEITSPROTOKOLL.md](A4_ARBEITSPROTOKOLL.md).

## 9. Offene Punkte

1. Prüfung durch eine Fachperson (`../reviews/2026-12-19-pruefkonzept-extern/`, mit dem Nachtrag für A4).
2. Zusagen des Fertigers und des Bestückers, Lieferbarkeit aller Teile am Bestelltag.
3. Bestellnummer der 8,2-Ω-Widerstände; Wandler für PC vermessen, den neuen für den Lift nach 6.12 einstellen; Sicherung im Akku ablesen.
4. Inbetriebnahme nach der Prüfstand-Anleitung ([Teil 1](PRUEFSTAND_ANLEITUNG.md), [Teil 2](PRUEFSTAND_ANLEITUNG_TEIL2.md)), nichts davon ist durchgeführt.
5. Sicherheitsvertrag der Bewegungssteuerung (Kraft, Geschwindigkeit, Arbeitsraum) durch den Projektinhaber.
6. Für die nächste Fassung vorgemerkt: Liste „Nicht aufgenommen“ in [AENDERUNGSLISTE_A4.md](AENDERUNGSLISTE_A4.md).

## 10. Wo was liegt

| Thema | Datei |
|---|---|
| Anforderungen (maschinenlesbar) | `../requirements.yaml`, Zuordnung `../REQUIREMENTS_TRACEABILITY.md` |
| Entscheidungen | `../reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md` |
| KiCad-Projekt | `kicad/HomeMy_PMU_RevA.kicad_pro`; PDF in `stromlaufplan/` |
| Änderungen gegenüber A3, Arbeitsprotokoll, Berichte | [AENDERUNGSLISTE_A4.md](AENDERUNGSLISTE_A4.md), [A4_ARBEITSPROTOKOLL.md](A4_ARBEITSPROTOKOLL.md), `reports/` |
| Stücklisten, Bestelltexte, Fertigungsdaten | [manufacturing/README.md](manufacturing/README.md) |
| Aufbau, Kabel, Stecker | [MONTAGE.md](MONTAGE.md) |
| Inbetriebnahme, Sollwerte, Wartung | Prüfstand-Anleitung [Teil 1](PRUEFSTAND_ANLEITUNG.md) und [Teil 2](PRUEFSTAND_ANLEITUNG_TEIL2.md), [MESSLISTE.md](MESSLISTE.md), [WARTUNG.md](WARTUNG.md) |
| Bedienung, Einsatzgrenzen | [BEDIENUNG.md](BEDIENUNG.md) |
| Schaltungsauslegung, Rechnungen, Datenblätter | `../rev-a/` (`design/`, `evidence/`) |
| Prüfstrategie | `../verification-plan.md` (V0–V6), `../DESIGN_REVIEW_AND_BRINGUP.md` (D0–D7, E0–E2, T0–T8) |
| Firmware | `../FIRMWARE_ANFORDERUNGEN.md`, `../FIRMWARE_PLATINENDATEN.md`, `firmware/pmu-esp32/`, `contracts/hardware/` |
| Linux-Seite | `src/homemy_pmu_service`, `src/homemy_pmu_bridge`, `src/homemy_boot_manager`, `contracts/ros/` |
