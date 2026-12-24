# Mindestnachweise je Prüfbereich

Diese Datei fasst zusammen, womit die zehn Bereiche belegt sind, für die das Prüfkonzept einen Mindestnachweis verlangt. Es wurde nichts neu gerechnet. Weicht eine ältere Rechendatei von einer Zahl hier ab, gilt die Zahl hier; sie stammt aus der letzten Fassung der Befunde und Prüfpunkte.

- Drei Zahlen mit Schrägstrich bedeuten kleinster / typischer / größter Wert.
- Schwellen und Zeiten der Schutzstufen gelten, wenn nichts anderes dabeisteht, für 0 bis 60 °C und neue Teile.
- Alle Werte sind gerechnet oder aus Unterlagen gelesen. An einer Platine gemessen ist nichts.
- Akku, Kabel, Wandler und Antriebe gehen mit angenommenen Spannen ein: Akku 42,0 V, Quellwiderstand 23,9 / 40,8 / 147,9 mΩ (Mikrosekunden) und 25,4 / 45,6 / 363,9 mΩ (Millisekunden), Induktivität 0,56 / 0,955 / 2,221 µH, Kapazität am Motion-Bus 2508 / 4331 / 6670 µF.

**Häufig benutzte Datenblätter**

| Bauteil | Dokument und Fassung | Seiten |
|---|---|---|
| U1 LM74930-Q1 | TI SNOSDF6, Oktober 2023 | S. 5–9, 11/12, 17–22, 26 |
| U2 TPS48110-Q1 | TI SLUSEE5E, April 2026 | S. 8–12, 20–27 |
| U3, U4 TPS26631 | TI SLVSE94G, Juni 2024 | S. 5–9, 17–28 |
| U5 TLV3011B | TI SBOS300C, April 2023 | S. 8–10 |
| Q1–Q6 PSMN1R0-100ASF | Nexperia, 20.10.2025 | S. 4–8 |
| Q7–Q10 PSMN1R4-100ASE | Nexperia, 20.10.2025 | S. 6 und Kennlinien |
| RSH1, RSH2 CSS4J-4026R-L500F | Bourns | ±1 %, ±100 ppm/K |
| C3, C10 (Zeitglieder) | TDK B32524R0336K000, B32522C0106J000 | ±10 %, ±5 % |
| C6, C406, C401 | TDK C2012X5R0J476M125AC, C2012X5R1E156M125AC | ±20 %, Spannungskennlinie |
| U31 / U32 / U36 / U30 (Chopper) | TI SBOS410O / SLCS006Z / SBVS050N / SBVS162B | S. 7/8 / 7, 12 / 3, 6/7 / 5 |
| U16 / U21 / U15 (Wecklogik) | ADI 2954fb / LTC6993 Rev. F / 3014bfb | S. 3, 9 / 3, 12/13 / 4 |
| U17, U26 / U51 (Überwachung) | TI SBVS193D / SNVSB66A | S. 7/8 / 5/6 |
| U61, U62 (Schmitt-Eingänge) | TI SCES351Y | S. 6 |

## B01 Unterlagen und Konsistenz – Mindestnachweis

Geprüft wurden 210 technische Aussagen aus 27 Unterlagen, jede mit Zeilennummer, gegen Netzliste, Platine oder Datenblatt; dazu Schaltplan, Platine, Stücklisten und Positionsdateien Bauteil für Bauteil.

**Formaler Abgleich**

| Vergleich | Umfang | Ergebnis |
|---|---|---|
| Schaltplan gegen Netzliste | 458 Bauteile, 274 Netze | keine Abweichung |
| Platine gegen Netzliste (Wert, Footprint, Teilenummer, Bestückung, Netz je Lötfläche) | 458 Bauteile | keine Abweichung |
| Stückliste gegen Netzliste | 408 Teile: 378 Werk, 19 von Hand, 6 einpressen, 5 unbestückt | keine Abweichung; zwei Nummern gibt es beim Hersteller nicht (C245, D64) |
| Positionsdateien gegen Platine | 381 und 378 Zeilen | keine Abweichung |
| Prüfsummen | 447 Paketdateien, 16 Entwurfsdateien, Platine `3082e9aa…b952` | alle gleich |
| Anforderungen gegen Rückverfolgungsmatrix | 56 Kennungen, davon 27 gesperrt | 39 gelten für A3, 3 reine Vorgaben, 7 beschreiben noch A2, 7 mit falscher Einzelangabe |
| Pintabelle der Firmware gegen `U10` | 28 Signale | alle Pins richtig; 4 Netze heißen hinter dem Schutzwiderstand anders |

**Tabelle der geprüften Werte (Auswahl der tragenden Werte; alle 210 Zeilen in `rechnungen/B01_zahlenabgleich.txt`)**

| Wert | Unterlage und Zeile | Gegenquelle: Netzliste oder Rechnung | Ergebnis |
|---|---|---|---|
| Messwiderstand 0,5 mΩ | `GESAMTUEBERSICHT.md` Z. 41 | `RSH1` CSS4J-4026R-L500F | stimmt |
| Q1–Q6 PSMN1R0-100ASFJ | `GESAMTUEBERSICHT.md` Z. 43 | `Q1`–`Q6` | stimmt |
| Q7–Q10 PSMN1R4-100ASEJ | `GESAMTUEBERSICHT.md` Z. 48 | `Q7`–`Q10` | stimmt |
| Hauptschalter Überstrom 80 A | `requirements.yaml` Z. 151 | `R21` 49,9 Ω, `R22` 14,7 kΩ + `R64` 301 Ω: 79,8 A nach Formel, 81,2 A typisch | stimmt als Nennwert |
| Hauptschalter Kurzschluss 120 A | `requirements.yaml` Z. 153 | `R23` 3,65 kΩ: 120,3 A | stimmt |
| Hauptschalter Unterspannung 29,0 V | `requirements.yaml` Z. 147 | `R25` 523 kΩ, `R26` 10,1 kΩ: 29,06 V | stimmt |
| Verzögerung Unterspannung 0,5 s | `POWER_STAGE.md` Z. 14 | `C6` 47 µF, wirksam 0,24 / 0,35 / 0,48 s | nur mit Nennkapazität |
| Hauptschalter Überspannung 44–45 V | `GESAMTUEBERSICHT.md` Z. 105 | `R27` 732 kΩ, `R28` 10,0 kΩ: 43,2 / 44,6 / 47,1 V | falsch, Band zu eng |
| Motion-Überstrom 60 A | `GESAMTUEBERSICHT.md` Z. 103 | `R30` 100 Ω, `R31` 39,7 kΩ: 57,4 / 61,2 / 64,1 A | stimmt |
| Motion-Zeit 0,16 s | `requirements.yaml` Z. 182 | `C10` 10 µF, `R33` 100 kΩ: 0,158 s bis zur eigenen Abschaltung von `U2` | stimmt |
| Motion-Latch 29,3 V | `FIRMWARE_ANFORDERUNGEN.md` Z. 134 | `R62` 226 kΩ, `R63` 10 kΩ: 29,24 V | stimmt |
| eFuse-Überspannung 49,4 V | `FIRMWARE_ANFORDERUNGEN.md` Z. 137 | `R43`/`R53` 402 kΩ: 49,44 V | stimmt |
| Chopper ein 43,0 V, aus 42,4 V | `requirements.yaml` Z. 251/252 | `R302`–`R306`, `R331`: 43,00 V und 42,40 V | stimmt |
| Motion aus 46,0 V | `requirements.yaml` Z. 255 | `R308` 174 kΩ, `R309` 10 kΩ: 46,00 V | stimmt |
| Bremsbank 4,1 Ω, 10,5 A bei 43 V | `requirements.yaml` Z. 233/235 | externe Stückliste 2 × 8,2 Ω: 10,49 A, 451 W | stimmt |
| Strommessung 10,465 mV/A | `FIRMWARE_ANFORDERUNGEN.md` Z. 56 | `R59`–`R61`, `R258`: 10,465 mV/A | stimmt |
| Messbereich Akkustrom 327,68 A | `requirements.yaml` Z. 112 | 163,84 mV an 0,5 mΩ | stimmt |
| Startfenster 4,80–5,27 s | `GESAMTUEBERSICHT.md` Z. 115 | `R208` 120 kΩ: 5,033 s typisch | stimmt |
| Not-Halt Kontaktstrom 1,7 mA, Pegel 2,55 V | `AENDERUNGSLISTE_A3.md` Z. 163/164 | `R401`, `R239` je 220 Ω, `R238` 1,5 kΩ: 1,70 mA, 2,55 V | stimmt |
| PC-Grenze 3 A, 5-V-Grenze 2 A | `POWER_STAGE.md` Z. 122 | `R40` 6,04 kΩ: 2,98 A; `R50` 9,09 kΩ: 1,98 A | stimmt |
| 2306 metallisierte und 10 andere Löcher | Fertigerangaben Z. 21 | Platinendatei und Bohrdaten | stimmt |
| Kleinste Bahn und Abstand 0,20 mm | Fertigerangaben Z. 15 | eigener Prüflauf mit 0,199 mm ohne Meldung | stimmt |
| 378 Teile vom Werk | Bestückerangaben Z. 6 | 143 Zeilen, 378 Teile | stimmt |

**Ergebnis der 210 Aussagen:** 118 stimmen, 28 sind falsch und irreführend, 55 sind veraltet ohne Kennzeichnung, 9 sind veraltet und gekennzeichnet. Die Rechendatei nennt noch 120 und 26: Zwei zunächst als richtig gezählte Angaben sind inzwischen als falsch erkannt (letzte zwei Zeilen der folgenden Tabelle).

**Liste der Widersprüche: falsch und irreführend (28)**

| Fundstelle | Aussage | Stand A3 |
|---|---|---|
| `GESAMTUEBERSICHT.md` Z. 31 | 378 Bauteile vom Werk, 17 von Hand, 5 eingepresst, 4 unbestückt | Stückliste: 378 Werk, 19 von Hand, 6 einpressen, 5 unbestückt = 408; 17/5/4 sind Zeilenzahlen |
| `GESAMTUEBERSICHT.md` Z. 61 | eine einzige Schmelzsicherung (extern, 60 A), keine Sicherungen in den Abgänge | externe Stückliste EXT_RBANK_SICHERUNG: träge Sicherung 15 A im Bankkabel an `J12` |
| `PRUEFKONZEPT.md` Z. 308 | eFuse-Freigabe 31,4 V | mit `R46`/`R56` = 82 kΩ sicher frei ab 27,1 V; 31,4 V gehört zu 68 kΩ |
| `PRUEFKONZEPT.md` Z. 350 | Freigabe 31,4 V (`R46`/`R56` 82 kΩ) | sicher frei ab 27,1 V |
| `PRUEFKONZEPT.md` Z. 382 | Fehlerleitungen mit 10-kΩ-Serienwiderständen (A3-17) | `R410` 330 kΩ, `R411`–`R413` 100 kΩ |
| `PRUEFKONZEPT.md` Z. 432 | Teile von Hand (17) und Einpressteile (5) | 19 und 6 |
| `FIRMWARE_ANFORDERUNGEN.md` Z. 77 | bei 57–64 A nach 0,35–0,68 s | `C10` = 10 µF: Abschaltung nach 0,11–0,19 s, durch `U2` selbst nach 0,12–0,21 s |
| `FIRMWARE_ANFORDERUNGEN.md` Z. 135 | sofort; unverändert | `C7` 1 nF → 100 nF: τ = 0,99 ms vor dem OV-Eingang |
| `FIRMWARE_ANFORDERUNGEN.md` Z. 139 | 60 A (57–64 A); 0,35–0,68 s; unverändert | Zeit seit A3 geändert (`C10` 33 → 10 µF) |
| `FIRMWARE_ANFORDERUNGEN.md` Z. 178 | NTC-Fühler 10 kΩ, B = 3380 | gilt für `TH20`/`TH21`; der Fühler an `J15` hat B25/85 = 3977 K |
| `POWER_STAGE.md` Z. 16 | in series with 10 Ω | `R400` = 1 kΩ (RC0805FR-071KL) |
| `WAKE_IO.md` Z. 89 | 224 kohm/10 kohm divider targets 29,06 V | `R62` = 226 kΩ, typisch 29,24 V (auch schon in A2) |
| `A3_ARBEITSPROTOKOLL.md` Z. 527 | nennt keine Schienen und gilt unverändert | Z. 11, 19 und 30 der Unterlage nennen Schienen, Folie und 31 Schraublöcher |
| `PRUEFSTAND_ANLEITUNG.md` Z. 29 | die PMU schließt das andere Ende fest ab | `R243`, `R244`, `C244` unbestückt: kein Abschluss auf der PMU |
| `PRUEFSTAND_ANLEITUNG.md` Z. 36 | Mittelpunkt an Pin 2 (1,65 V = kein Strom) | mit `R403` 100 kΩ an HALL_SIGNAL: 3,3 V · 9,09/(10+9,09) = 1,571 V |
| `HomeMy_PMU_A3_PCB_fabrication_notes_EN.txt` Z. 6 | finished thickness 1,6 mm | PCB_STACKUP_PRESSFIT Z. 7 verlangt 1,60 +0,10/−0,00 mm; Toleranz fehlt |
| `AENDERUNGSLISTE_A3.md` Z. 51 | in Reihe mit 10 Ω 0805 | `R400` = 1 kΩ |
| `AENDERUNGSLISTE_A3.md` Z. 58 | Serienwiderstände 10 kΩ zwischen Fehlerleitung und ESP32 | `R410` 330 kΩ, `R411`–`R413` 100 kΩ |
| `AENDERUNGSLISTE_A3.md` Z. 194 | 10 kΩ Pull-up nach V3V3 | `R406` = 22 kΩ |
| `ENTSCHEIDUNGEN.md` Z. 426 | Serienwiderstände 10 kΩ an IO35–IO38 | 330/100 kΩ |
| `ENTSCHEIDUNGEN.md` Z. 434 | Gate-Kondensator 47 nF mit 10 Ω bleibt | 1 kΩ |
| `manufacturing/README.md` Z. 32 | 1,6 mm, ENIG | Toleranz +0,10/−0,00 mm fehlt |
| `A3_EXTERNE_STUECKLISTE.csv` Z. 3 | Träge Sicherung 15 A mit Halter im Bankkabel | widerspricht TOP-005 (LOCKED) und CHOP-001 |
| Stromlaufplan, Seite 1 Z. 38 | Bremswiderstände 2 × 10 Ω | 2 × 8,2 Ω (Seite 4 desselben Plans) |
| Stromlaufplan, Seite 6 Z. 38 | Abschalten bei 46,1 V | 49,44 V (Fließtext derselben Seite: 49,4 V) |
| Stromlaufplan, Seite 3 Z. 161 | Filter `R416`/`C401` | zeitbestimmend sind `R62`‖`R63` = 9,58 kΩ und `C401`; `R416` liegt hinter dem Kondensator |
| `GESAMTUEBERSICHT.md` Z. 105 | Hauptschalter trennt bei 44–45 V | 43,2 / 44,6 / 47,1 V aus den Datenblattgrenzen |
| `HomeMy_PMU_A3_PCB_fabrication_notes_EN.txt` Z. 30 | zwei Vias zu verschließen | sechs weitere Vias liegen offen in bestückten Lötflächen |

**Veraltet ohne Kennzeichnung (55 Stellen, nach Unterlage)**

| Unterlage | Stellen | Beispiele |
|---|---|---|
| `CHOPPER_MECHANICS.md` | 9 | Bank 2 × 10 Ω und 8,6 A statt 2 × 8,2 Ω und 10,5 A; Kupferschienen |
| `REQUIREMENTS_TRACEABILITY.md` | 7 | Überstrom 65,09 A statt 80 A; Q7–Q10 als gleicher Typ wie Q1–Q6 |
| `FIRMWARE_ANFORDERUNGEN.md`, `WAKE_IO.md` | je 6 | Bank 8,6 A; U17 mit 3,08 V statt 2,93 V |
| `REV_A_ASSUMPTIONS.md` | 5 | Unterspannung „fast“ statt verzögert |
| `interfaces-and-layout.md` | 4 | vier statt zehn Befestigungslöcher |
| `ASTRA_PCB_HANDOFF.md` | 3 | Akkustufen 33,0/31,5/30,5 V statt 33,5/33,0/31,5 V |
| `HIGH_CURRENT_RULES.md`, `requirements.yaml`, `DESIGN_REVIEW_AND_BRINGUP.md`, `CONNECTOR_ASSEMBLY.md`, `ENTSCHEIDUNGEN.md` | je 2 | Kupferschienen; 5-Ω-Bank; Motion-Zeit 0,35–0,68 s |
| `POWER_STAGE.md`, `rev-a/README.md`, `PCB_STACKUP_PRESSFIT.md`, `AENDERUNGSLISTE_A3.md`, `ENTWURF_MANIFEST.json` | je 1 | „nichts umgesetzt“, obwohl umgesetzt |

Dazu kommen Widersprüche ohne Zahl: Die festgelegte Rangfolge der Quellen stellt ältere Unterlagen über die Entscheidungen, 16 Schaltplanblätter verweisen auf `release.json` statt `release-status.json`, und mindestens sechs Stellen versprechen bei 45 V oder 50 A einen geordneten statt eines sofortigen Stopps.

**Rechnung zum Nachvollziehen:** `rechnungen/B01_abgleich.py`, `rechnungen/B01_tabellen.txt`, `rechnungen/B01_zahlenabgleich.py`, `rechnungen/B01_zahlenabgleich.txt`, `rechnungen/B01_matrix_nachweis.txt`, `rechnungen/B01_bezeichner.txt`, `rechnungen/B01_hashes.txt`.

**Befunde dazu, je Prüfpunkt:** B01.1 [K-186] [K-189] [K-307]; B01.2 [K-311] [K-313] [K-314] [K-318] [K-305] [K-007] [K-277] [K-095] [K-160] [K-132] [K-209]; B01.3 [K-165] [K-295] [K-043] [K-044] [K-045] [K-076]; B01.4 [K-294] [K-315] [K-316] [K-203] [K-004]; B01.5 [K-319]; B01.6 [K-294] [K-308] [K-304] [K-312] [K-313] [K-315] [K-316] [K-317] [K-318] [K-310] [K-319] [K-320] [K-111] [K-120] [K-211] [K-200] [K-132] [K-006] [K-040] [K-186] [K-307] [K-326] [K-303].

## B02 Topologie und Strompfade – Mindestnachweis

Jeder Zweig wurde in der Netzliste Anschluss für Anschluss verfolgt; eine Wegsuche über alle Widerstände, Dioden, Körperdioden, Netzbrücken und Bausteine sucht Umgehungen bei gesperrten Transistoren.

| Zweig | Netze in Stromrichtung | Bauteile |
|---|---|---|
| Hauptpfad | `BATT_FUSED_P` → `BATT_SENSED_P` → `MAIN_COMMON` → `SYS_BUS_P` | `J1` (8 Stifte) – `RSH1` – `Q1`‖`Q2`‖`Q3` – `Q4`‖`Q5`‖`Q6`; Steuerung `U1` |
| Motion-Gate | `SYS_BUS_P` → `MOTION_SENSED_P` → `MOTION_COMMON` → `MOTION_BUS_P` | `RSH2` – `Q7`‖`Q8` – `Q9`‖`Q10`; Steuerung `U2` |
| Linker Arm | `MOTION_BUS_P` → Last → `ARM_L_N` → `BATT_N` | `J3`, zurück `J4` – `NT1` |
| Rechter Arm | `MOTION_BUS_P` → Last → `ARM_R_N` → `BATT_N` | `J5`, zurück `J6` – `NT2` |
| Fahrantrieb | `MOTION_BUS_P` → Last → `DRIVE_N` → `BATT_N` | `J7.1`, zurück `J7.2` – `NT3` |
| Lift-Wandler | `MOTION_BUS_P` → Last → `LIFT_N` → `BATT_N` | `J8.1`, zurück `J8.2` – `NT4` |
| Bremsbank | `MOTION_BUS_P` → `CHOP_DRAIN` → `CHOPPER_N` → `BATT_N` | `J12.1` – Bank – `J12.2` – `Q40` – `NT7`; Freilauf `D63` |
| PC | `SYS_BUS_P` → `PC_BUCK_IN_P` → Last → `PC_N` → `BATT_N` | `U3` – `J9.1`, zurück `J9.2` – `NT5` |
| 5 V und 3,3 V | `SYS_BUS_P` → `LOGIC_BUCK_IN_P` → externer Wandler → `V5V` → `V3V3` | `U4` – `J10.1` – DDR-30L-5 – `J11.1` – `U12`; zurück `J10.2` – `NT6` und `J11.2` – `NT8` |
| LED-Leiste | `V5V` → Last → `LOGIC_5V_N` | `J18.1`, zurück `J18.3` – `NT8` |
| Dauerversorgung | `BATT_SENSED_P` → `AON_FEED_MID` → `AON_LDO_IN` → `AON_3V3` | `R200` – `R201` (zusammen 9,98 kΩ) – `U15` |
| Akkuminus | `BATT_N` | `J2`; Sternpunkt `NT1`–`NT9`; `NT10` verbindet `CHOP_GND` mit `CHOPPER_N` |

**Ergebnis der Wegsuche bei gesperrten Transistoren**

| Von | Nach | Ergebnis |
|---|---|---|
| Akkuseite | `MAIN_COMMON`, `SYS_BUS_P`, `MOTION_BUS_P`, `V5V`, `V3V3`, PC- und 5-V-Abgang | nicht erreichbar |
| `SYS_BUS_P` | `MOTION_BUS_P` und umgekehrt | nicht erreichbar |
| `SYS_BUS_P`, `MOTION_BUS_P` | Akkuseite | nicht erreichbar, solange `Q4`–`Q6` sperren |
| Akkuseite | Messleitungen, Teiler, `INA_IN_P`, `INA_IN_N`, `AON_3V3` | gewollt, über 10 Ω bis 732 kΩ |
| Sperrströme | `SYS_BUS_P` | heben den Bus typisch auf 0,01 V, höchstens rund 1 V bei 60 °C und 3 V bei 85 °C |

**Strom ohne Last bei 42 V**

| Zustand | Strom | Größte Posten |
|---|---|---|
| ausgeschaltet | 0,33 mA typisch, höchstens rund 0,6 mA; dazu möglich bis 0,05 mA (`U11` stromlos) und bis 0,13 mA (85 °C) | Teiler `R25`–`R28` 0,135 mA, Dauerversorgung 0,19 mA |
| ein, vor dem Hauptschalter | 1,1 / 1,4 / 1,8 mA (höchstens 2,8 mA) | wie oben und `U1` |
| ein, Systembus | 4,2 / 5,1 / 5,9 mA | `U2`, `U3`, `U4`, Teiler |
| ein, Motion-Bus | 8,5 / 9,2 / 11,7 mA | Chopper-Steuerung, `R332` |
| ein, 5-V- und 3,3-V-Logik | 26 / 112 / 265 mA ohne LED-Leiste | `U10` |

Im Pfad liegt weder eine Schmelzsicherung noch ein Vorladewiderstand auf der Platine. Kein Armzweig enthält einen Halbleiter, Shunt oder eine eFuse, wie es MOT-005 verlangt.

**Rechnung zum Nachvollziehen:** `rechnungen/B02_pfade.py`, `rechnungen/B02_pfade.txt`, `rechnungen/B02_verbraucher.py`, `rechnungen/B02_verbraucher.txt`, `rechnungen/B02_freigabe.txt`.

**Befunde dazu, je Prüfpunkt:** B02.1 [K-087] [K-209]; B02.2 [K-273] [K-245]; B02.3 ohne Befund; B02.4 ohne Befund; B02.5 [K-014] [K-101] [K-112] [K-019] [K-020] [K-114] [K-115] [K-021] [K-062]; B02.6 [K-098] [K-124] [K-169]; B02.7 [K-048] [K-007] [K-277].

## B03 Bauteile gegen Datenblatt – Mindestnachweis

Geprüft wurde je Teilenummer, ob Grenzwerte, Bauform, Anschlüsse und Belastung zum Datenblatt passen. Die vollständige Tabelle „Bauteil, Dokument, geprüft was, Ergebnis“ liegt in `daten/nachweis_bauteile.csv`; sie nennt je Zeile Dokument, Fassung, Seite, Grenzwert, Belastung und Reserve.

| Größe | Zahl |
|---|---|
| Zeilen (Teilenummern der Platine und der externen Stückliste) | 154 |
| Ergebnis „in Ordnung“ | 128 |
| „abweichend“ | 22 |
| „nicht nachweisbar“ | 2 (`C245`, `D64`) |
| „offen“ | 2 (Bremswiderstand, Stromsensor) |
| Anschlüsse von 71 Bausteinen, Transistoren und Messwiderständen gegen Zeichnung und Netzliste | 599, ohne Abweichung |
| Anschlüsse der 23 Stecker | 93, ohne Abweichung |
| Widerstände mit Spannung, Verlust und Toleranz gerechnet | 180; höchstens 31 % der Nennspannung und 37 % der Leistung im Betrieb |
| Kondensatoren gerechnet | 107; höchstens 60 % der Nennspannung im Betrieb |
| Lieferstand am 22.12.2026 | 140 im Handel, 5 abgekündigt, 3 nur bei freien Händlern, 6 nicht zu finden |

**Die 26 Zeilen, die nicht „in Ordnung“ sind**

| Teilenummer | Bauteile | Dokument, Fassung | Ergebnis |
|---|---|---|---|
| GCM21BR72A104KA37L | `C1` `C8` `C21` `C26` `C30` `C200` `C241` | Reference Sheet GCM21BR72A104KA37-01A, Ausgabe 01A, 10. April 2026 | abweichend: wirksame Kapazität unter der Vorgabe von 100 nF an U1, U3 und U4 |
| C1206C105K3RACTU | `C2` | KEMET Specsheet C1206C105K3RACTU, erzeugt am 21. Dezember 2026 | abweichend: Kapazität unter der Empfehlung für die Ladepumpe |
| C2012X5R0J476M125AC | `C6` `C406` | TDK C series Commercial grade, general, März 2023 | abweichend: Leckstrom und Kapazitätsverlust verschieben die Unterspannungsschwellen |
| GRM31A5C3A102JW01D | `C245` | kein Datenblatt zu dieser Nummer | nicht nachweisbar: Die Nummer gibt es nicht |
| PTVS1-043C-H | `D1` `D2` | PTVS1-xxxC-H, Hochstrom-Schutzdioden, Rev. 10/26, Oktober 2026 | abweichend: Dauersperrspannung beim Bremsen knapp überschritten |
| ESD2CAN24DBZRQ1 | `D40` | ESD2CAN24-Q1, CAN-Schutzdiode (SLVSFW5D), Rev. D, März 2026 | abweichend: Fremdspannung vom Akku übersteigt die Sperrspannung |
| SMCJ43A | `D60` `D61` | SMCJ Series, Schutzdioden, JC.10/29/20, 29. Oktober 2020 | abweichend: Dauersperrspannung beim Bremsen knapp überschritten; Hersteller offen |
| BAT46WS-E3-08 | `D64` | BAT46W (86406), nur Vergleich, Rev. 1.1, 20. November 2025 | nicht nachweisbar: Die Nummer gibt es nicht |
| BAT54S,215 | `D416` | BAT54S, Schottky-Doppeldiode, 1. Juli 2022 | abweichend: Leckstrom bei Wärme verschiebt die Temperaturabschaltung |
| 7461103 | `J1` `J2` `J3` `J4` `J5` `J6` | WP-RATR REDCUBE PRESS-FIT 7461103, Rev. 001.005, 11. September 2025 | abweichend: Mindestdicke der Platine und Einbaulage sind nicht vorgegeben |
| 1776508 | `J7` `J8` `J9` `J10` `J11` `J12` `J14` `J15` (`J13` unbestückt) | MSTB 2,5/ 2-GF-5,08 – 1776508, erzeugt am 21. Dezember 2026 | abweichend: J8 ohne Reserve; Stecken unter Spannung nicht verhindert |
| PSMN1R0-100ASFJ | `Q1` `Q2` `Q3` `Q4` `Q5` `Q6` | PSMN1R0-100ASF, 100-V-MOSFET, 20. Oktober 2025 | abweichend: Linearbetrieb im Kurzschluss über der Kennlinie |
| PSMN1R4-100ASEJ | `Q7` `Q8` `Q9` `Q10` | PSMN1R4-100ASE, 100-V-MOSFET, 20. Oktober 2025 | abweichend: Linearbetrieb im Kurzschluss über der Kennlinie |
| NCP18XH103F03RB | `TH20` `TH21` | NTC Thermistor Specification NCP18 series (JEWB01BR-2600G), Ausgabe G; das Dokument nennt kein Datum, PDF vom 3. August 2026 | abweichend: Dauerbetrieb bei Wärme und Schutzaufgabe schließt der Hersteller aus |
| LM74930QRGERQ1 | `U1` | LM74930-Q1, Ideal Diode Controller (SNOSDF6), erste Ausgabe, Oktober 2023 | abweichend: negative Spitzen und CS+ gegen CS− außerhalb der Grenzwerte |
| TPS48110AQDGXRQ1 | `U2` | TPS4811-Q1, Smart High-Side Driver (SLUSEE5E), Rev. E, April 2026 | abweichend: Grenzwerte im Klemmenkurzschluss nicht sicher eingehalten |
| TPS26631RGER | `U3` `U4` | TPS2663, 60-V, 6-A eFuse (SLVSE94G), Rev. G, Juni 2024 | abweichend: negative Spannung an IN und OUT im Kurzschluss |
| INA228AIDGSR | `U11` | INA228, 85-V-Leistungsmesser (SLYS021A), Rev. A, Mai 2022 | abweichend: negative Spannung an der Akkuseite |
| TLV1117LV33DCYR | `U12` | TLV1117LV, 1-A-Regler (SBVS160C), Rev. C, Januar 2023 | abweichend: Fehlerfall des 5-V-Wandlers über dem Grenzwert |
| TPS7A4001DGNR | `U30` | TPS7A4001, 100-V-Regler (SBVS162B), Rev. B, Juli 2015 | abweichend: OUT gegen IN und IN negativ beim Armkurzschluss |
| RH1008R200FE01 (im Entwurf nicht festgelegt) | extern, 2 Stück an `J12` | RH, NH, Lastwiderstände (30201), 2. September 2026 | offen: Bestellnummer im Entwurf nicht festgelegt |
| NTCLE100E3103GB0 | extern, 2 Stück an `J14` und `J15` | NTCLE100E3 (29049), 7. Mai 2025 | abweichend: Die Firmware rechnet mit dem B-Wert des Platinenfühlers |
| 1777989 | extern, 8 Stück für `J7` bis `J12`, `J14` und `J15` | MSTB 2,5/ 2-STF-5,08 – 1777989, erzeugt am 21. Dezember 2026 | abweichend: an J8 ohne Reserve |
| SSHL-002T-P0.2 | extern, 8 Stück für `J16` und `J17` | JST GH Connector, PDF vom 24. Oktober 2025 | abweichend: verlangter Leiterquerschnitt passt nicht zum Kontakt |
| Pololu 5240 (ACS71240KEXBLT-010B3) | extern, 1 Stück an `J24` | Pololu 0J2041, Maßzeichnung ACS71240 carrier / ACS71240-DS, PDF vom 19. April 2024 | offen: im Entwurf nur vorgeschlagen und nicht geprüft |
| DDR-30L-5 | extern, 1 Stück zwischen `J10` und `J11` | DDR-30-SPEC, 31. März 2026 | abweichend: Überspannung am Ausgang bis 7 V übersteigt Grenzwerte der 5-V-Schiene |

**Weitere Punkte aus diesem Abgleich.** Keiner verhindert die Bestellung der Platine. Ein zweiter Bearbeiter hat sie nachgeprüft: Die Punkte 1, 3, 4 und 6 stehen jetzt in Befunden, Punkt 2 bleibt ein Hinweis, die Punkte 5 und 7 sind für sich keine Abweichung.

1. `TH20`, `TH21`: Murata lässt den Fühlertyp nicht für Schutzaufgaben und nicht für Dauerbetrieb bei Wärme zu (JEWB01BR-2600G, S. 1 und 17). Genau dafür wird er benutzt [K-171].
2. 65 Kondensatoren in 0805 haben 129 bis 193 % der von Murata empfohlenen Lötfläche. Zu viel Lot erhöht die Biegespannung in der Keramik.
3. `TH20`, `TH21` dürfen nur nach Flussmittel auf Harzbasis und nur mit 2-Propanol gereinigt werden (S. 18/19) [K-042].
4. `R26` und `R31` tragen als E192-Werte keinen Aufdruck. Vertauscht schaltet der Hauptschalter erst unter rund 7,8 V ab; sie müssen gemessen werden [K-164].
5. An `J7` bis `J12`, `J14`, `J15` und `J18` fehlen die vom Hersteller als „optional“ gezeichneten Schraublöcher. Die Zugentlastung am Träger ist dafür entschieden.
6. `D400` bis `D403` und `D407` bis `D410` haben Feuchteklasse 3; die Bestückerangaben nennen sie nicht [K-042].
7. Der Messstrom von `TH20` und `TH21` liegt mit 0,165 bis 0,28 mA über dem Nennwert 0,100 mA. Das erwärmt sie höchstens um 0,09 K und bleibt ohne Folge.

**Rechnung zum Nachvollziehen:** `rechnungen/B03a_pinout.txt`, `rechnungen/B03b_pins.txt`, `rechnungen/B03a_grenzwerte.txt`, `rechnungen/B03b_grenzwerte.txt`, `rechnungen/B03c_grenzwerte.txt`, `rechnungen/B03c_dcbias.txt`, `rechnungen/NB03_landmasse.py`.

**Befunde dazu, je Prüfpunkt:** B03.1 [K-014] [K-275] [K-306] [K-319] [K-021] [K-034] [K-043] [K-046] [K-076] [K-137]; B03.2 [K-274] [K-175] [K-040] [K-182]; B03.3 [K-010] [K-012] [K-049] [K-050] [K-212] [K-190] [K-016] [K-018] [K-166] [K-276] [K-060] [K-115] [K-022] [K-023] [K-119] [K-120] [K-030] [K-003] [K-004] [K-005] [K-035]; B03.4 [K-011] [K-012] [K-013] [K-163] [K-306] [K-213] [K-276] [K-073] [K-208] [K-051]; B03.5 ohne Befund; B03.6 [K-069] [K-179] [K-188] [K-047]; B03.7 [K-316] [K-164] [K-165] [K-295] [K-043] [K-044] [K-045] [K-076].

## B04 Hauptschalter und Leistungspfad – Mindestnachweis

Geprüft wurden Einschalten, Abschalten, Dauerbetrieb und alle Schwellen von `U1` mit `Q1` bis `Q6`, mit Datenblattgrenzen und angenommener Akkuleitung.

**Schwellen und Zeiten (B04.4, B04.5)**

| Größe | Formel | Eingangswerte und Quelle | Ergebnis |
|---|---|---|---|
| Überstrom, zugesicherter Teil | I = V(SNS) · R21 / (0,1 · (R22 + R64)) / RSH1 | 1,08/1,22/1,32 V (SNOSDF6 S. 5–9); 49,9 Ω; 15,0 kΩ; 0,5 mΩ | 70,6 / 81,2 / 89,4 A |
| Überstrom mit allen Fehlern | wie oben, dazu Spiegel 82/90/97 und Offset ±2,1 mV | für diesen Pin nicht zugesichert, vom Pin `IMON` übernommen | 61,4 / 81,2 / 102,3 A; mit Zuschlägen 59 bis 105 A |
| Rückfallschwelle des Zeitglieds | wie oben mit fallender Schwelle | 1,02/1,15/1,25 V | 57,7 / 76,5 / 97,1 A |
| Zeit bis zur Fehlermeldung (wirksam) | t = −R24 · C3 · ln(1 − V / (I · R24)) | 1,04/1,1/1,2 V; 65/85/97 µA; 33 µF ±10 %; 100 kΩ | 330 / 457 / 762 ms |
| Zeit bis `U1` selbst trennt | wie oben | 1,1/1,2/1,4 V | 350 / 502 / 905 ms |
| Kurzschluss | I = (V(HV_SCP) + I(SCP) · R23) / RSH1 | 17,4/20/22 mV; 9,5/11/12 µA; 3,65 kΩ | 102,6 / 120,3 / 133,6 A |
| Kurzschluss, Filter und Laufzeit | R23 · C5 + t(SCP) | 3,65 µs; 0/3,5/5,5 µs | 3,5 / 7,2 / 9,3 µs |
| Unterspannung aus | V = V(UVLOF) · (1 + R25/R26) + I · R25 | 0,533/0,55/0,573 V; 523 kΩ; 10,1 kΩ; 0/50/200 nA | 28,03 / 29,06 / 30,46 V |
| Unterspannung ein | wie oben mit V(UVLOR) | 0,585/0,60/0,63 V | 30,76 / 31,70 / 33,48 V |
| Zuschlag durch Leckstrom von `C6` | 0,55 V / R(iso) · R25 | Isolationswiderstand nach Herstellerangabe, Temperaturgang angenommen | höchstens 0,14 V bei 25 °C und 0,57 V bei 60 °C |
| Zeitkonstante der Unterspannung | (R25‖R26) · C6 | 47 µF mit Spannungskennlinie | 0,24 / 0,35 / 0,48 s (verlangt 0,5 s) |
| Einbruch 36 → 25 V wird überbrückt | τ · ln(11 V / (V(aus) − 25 V)) | wie oben | 0,17 / 0,35 / 0,62 s |
| Überspannung aus (Akkuseite) | V = V(OVR) · (1 + R27/R28) + I · R27 | 0,585/0,60/0,63 V; 732 kΩ; 10,0 kΩ | 43,25 / 44,56 / 47,07 V nach 0,1 bis 1,3 ms |
| Rückstromsperre, schnelle Stufe | I = V(AC_REV) / (R(DS,on)/3 + R(Kupfer)) | 5/10,5/16 mV | 9 bis 88 A, typisch um 30 A |

**SOA-Punkte beim Einschalten (B04.1).** Quelle der Grenzkurve ist das Datenblatt des PSMN1R0-100ASF, S. 4, Bild 3; bei 42 V erlaubt es 251 A für 100 µs, 20,4 A für 1 ms und 7,5 A für 10 ms. Ausnutzung = Strom durch zulässigen Strom bei gleichwertiger Pulsdauer; über 100 % ist die Grenze verletzt.

| Fall | Temperatur der Kühlfahne | Strom und Spannung am meistbelasteten Transistor | gleichwertige Pulsdauer | Ausnutzung |
|---|---|---|---|---|
| normales Einschalten | 25 und 97 °C | Gesamtstrom 0,8 bis 0,9 A, höchstens 4,3 A | 0,2 bis 0,7 ms | höchstens 3 % |
| Kurzschluss, drei gleiche Transistoren | 25 °C / 90 °C | 40 A bei 34 V | 0,29 / 0,35 ms | 37 % / 78 % |
| Kurzschluss, 0,2 V Schwellenunterschied | 25 °C / 90 °C | 75 A / 67 A bei 34 V | 0,31 / 0,37 ms | 75 % / 142 % |
| Kurzschluss, ein Transistor trägt alles | 25 °C / 90 °C | 121 A bei 34 V | 0,35 / 0,43 ms | 134 % / 290 % |
| entladener Motion-Bus (4,3 mF), gleiche Transistoren | 25 °C / 90 °C | 33 A / 31 A bei 27 V | 1,0 / 1,1 ms | 63 % / 107 % |
| entladener Motion-Bus, ein Transistor trägt alles | 25 °C / 90 °C | 92 A / 85 A bei 27 V | 1,1 / 1,2 ms | 187 % / 318 % |
| Last 1 Ω / 0,3 Ω am Systembus | bis 97 °C | – | – | höchstens 64 % / typisch 72 bis 82 %, ungünstig 108 bis 197 % |

Eine zweite, getrennte Rechnung ergibt für den Kurzschluss 33 bis 57 % bei gleichen Transistoren und 71 bis 110 % bei 0,25 V Unterschied (25 °C), bei 90 °C 126 bis 195 %. Der Akku ändert das Urteil nicht: Trägt ein Transistor alles, läge der Kippwert bei 410 mΩ Quellwiderstand, angenommen sind höchstens 364 mΩ.

**Abschalten eines harten Kurzschlusses am Systembus (B04.2)**

| Größe | Gerechnet | Zulässig | Bewertung |
|---|---|---|---|
| Strom beim Sperren von `Q1`–`Q3` | 168 bis 921 A, typisch rund 410 A, nach 8 bis 30 µs | – | – |
| Drain-Source-Spannung | 63 bis 82 V (Ausnahmefall kurz 103 V) | 100 V | eingehalten bis auf den Ausnahmefall |
| Energie in `Q1`–`Q3` zusammen | höchstens 69 mJ | 1630 mJ je Transistor | eingehalten |
| `D1` (Bourns PTVS1-043C-H) | bis 794 A, bis 0,46 J | 1 kA, rund 1,1 J | eingehalten |
| `U1` Pin VS nach unten | −6 bis −14 V | −1 V | überschritten |
| `U1` Pin VS nach oben | Median 66 bis 71 V | 70 V | nicht gesichert |
| `U1` Ausgangspin gegen VS | −68 bis −76 V | −65 V | überschritten |

**Dauerbetrieb (B04.3)**

| Größe | Eingangswerte und Quelle | Ergebnis |
|---|---|---|
| Widerstand je Bank, kalt / heiß | 0,99/1,6/2,3 mΩ bei 25/100/175 °C (Nexperia, zugesichert), je drei parallel | höchstens 0,36 / 0,84 mΩ; Ziel 1,5 / 2,5 mΩ |
| Strom je Transistor bei 50 A | Widerstandsnetz des Kupfers | 15,3 bis 17,8 A, rund 0,5 W |
| Temperatur an `Q1`–`Q6` bei 50 A | 40 °C Luft, zwei Wärmemodelle | 82 bis 92 °C |
| 150 A für 3 s | Schalter trennt vorher bei 102 bis 134 A | Transistoren höchstens 101 °C, Klemmen der Messwiderstände 164 °C |

**Rechnung zum Nachvollziehen:** `rechnungen/U07_schwellen.py`, `rechnungen/U07_schwellen.txt`, `rechnungen/B04_schwellen.py`, `rechnungen/B04X_schwellen.txt`, `rechnungen/B04_einschalten.py`, `rechnungen/B04X_start_in_kurzschluss.py`, `rechnungen/B04X_start_in_kurzschluss.txt`, `rechnungen/W06_kurzschluss_ladung.txt`, `rechnungen/B04_abschalten.py`, `rechnungen/B04X_kurzschluss_im_betrieb.txt`, `rechnungen/B04_stromaufteilung.txt`, `rechnungen/B04_dauerbetrieb.txt`.

**Befunde dazu, je Prüfpunkt:** B04.1 [K-015] [K-089] [K-277]; B04.2 [K-010] [K-163] [K-016] [K-017] [K-052] [K-097] [K-031] [K-003] [K-178]; B04.3 ohne Befund; B04.4 [K-086] [K-053] [K-097] [K-062] [K-246] [K-083] [K-051]; B04.5 [K-213] [K-095] [K-098] [K-216] [K-296] [K-033] [K-051]; B04.6 [K-010] [K-016] [K-087] [K-001] [K-098] [K-002] [K-118] [K-003] [K-178] [K-209]; B04.7 [K-052] [K-296] [K-031]; B04.8 [K-017] [K-089] [K-191] [K-054] [K-060] [K-002] [K-243] [K-194] [K-061] [K-251]; B04.9 [K-163] [K-017] [K-088] [K-191] [K-054] [K-033] [K-292] [K-178] [K-081]; B04.10 [K-010] [K-016] [K-053] [K-246] [K-083].

## B05 Motion-Gate – Mindestnachweis

Geprüft wurden Einschaltrampe, Abschaltstufen und Abschaltspitzen von `U2` mit `Q7` bis `Q10` sowie der Zeitabstand zum Hauptschalter.

**Einschaltrampe und Belastung (B05.1).** dV/dt = (V(BST) − V(GS)) / R34 / (C400 + 2 · C(rss)) mit `R34` = 180 kΩ und `C400` = 47 nF ergibt 671 / 952 / 1279 V/s, also 42 V nach 33 bis 63 ms. Der Ladestrom beträgt 0,67 bis 1,28 A je mF. Grenzkurve: PSMN1R4-100ASE, bei 25 und 125 °C.

| Fall | Leistungsspitze am meistbelasteten Transistor | Ausnutzung bei 25 °C | Ausnutzung bei 125 °C |
|---|---|---|---|
| 4,33 mF, ein Transistor trägt alles | 165 W bei 39 V | 19 % | 26 % |
| 5,2 mF, schnelle Rampe, 5 A Last, ein Transistor | 376 W bei 35 V | 42 % | 55 % |
| 6,7 mF, 5 A Last, 97 °C warme Lötfläche | – | höchstens 79 % (letzter Stand des Prüfpunkts, Temperatur der Kurve dort nicht genannt) | – |
| Kurzschluss, gleiche Transistoren | 1,72 bis 1,85 kW, 3,4 bis 5,7 J | 97 bis 115 % | 129 bis 154 % |
| Kurzschluss, 0,25 V Schwellenunterschied | 55 bis 58 A, 4,3 bis 6,6 J | 116 bis 129 % | 155 bis 171 % |
| Kurzschluss, 10 mΩ und 60 mΩ Quelle, gleiche Transistoren; Sperrschicht 173/207/247 °C bei 25/60/100 °C Gehäuse, zulässig 175 °C | 1,72 kW, 50 A bei 34,2 V, 4,9 J | 105 % | 140 % |

Der Akku kann den Befund kaum aufheben: Unter die Grenze fällt die Belastung typisch erst ab 118 mΩ Quellwiderstand; ein neuer Akku hat bei 25 °C 25 bis 102 mΩ.

**Schwellen (B05.2)**

| Größe | Formel | Eingangswerte und Quelle | Ergebnis |
|---|---|---|---|
| Überstrom | V(SNS_WRN) / RSH2 bei `R30` = 100 Ω, `R31` = 39,7 kΩ | 29,2/30,6/31,5 mV (SLUSEE5E S. 9) | 57,4 / 61,2 / 64,1 A |
| Zeit bis `FLT_I` (löscht `U27`, wirksam) | −R33 · C10 · ln(1 − V / (I · R33)) | 1,03/1,1/1,2 V; 73/82/91 µA; 10 µF ±5 %; 100 kΩ | 112 / 144 / 194 ms |
| Zeit bis `U2` selbst trennt | wie oben | 1,112/1,2/1,3 V | 121 / 158 / 212 ms |
| Kurzschluss | V(SNS_SCP) · (R32 + 464 Ω) / (2,1 kΩ + 464 Ω) / RSH2 | 35/40/45 mV; 2,74 kΩ | 86,2 / 100,0 / 114,2 A |
| Kurzschluss, Filter und Laufzeit | R32 · C12 + t(SC) | 2,74 µs; 0/4/5 µs | 2,6 / 6,7 / 7,9 µs |
| Unterspannung `U2` aus / ein | V · (1 + R35/R36) + I · R35 | 226 kΩ, 10 kΩ; 1,10/1,11/1,13 V und 1,16/1,18/1,20 V | 25,87 / 26,21 / 26,84 V; 27,28 / 27,86 / 28,49 V |
| Übertemperatur an `Q11` | Datenblattwert | SLUSEE5E S. 9 | 140 / 150 / 160 °C |

**Zeitvergleich Motion-Gate und Hauptschalter**

| Stufe | Motion-Gate `U2` | Hauptschalter `U1` | Abstand |
|---|---|---|---|
| Überstrom, Strom | 57,4 / 61,2 / 64,1 A | 61,4 / 81,2 / 102,3 A (mit Zuschlägen 59 bis 105 A) | überlappt von 61,4 bis 64,1 A; dort kann bei höchstens rund 1 % der Exemplare der Hauptschalter allein ansprechen |
| Überstrom, wirksame Zeit | 112 / 144 / 194 ms | 330 / 457 / 762 ms | mindestens 330 − 194 = 136 ms, wenn der Strom über beiden Schwellen bleibt |
| Kurzschluss, Strom | 86,2 / 100,0 / 114,2 A | 102,6 / 120,3 / 133,6 A | überlappt von 103 bis 114 A |
| Kurzschluss, Zeit | 2,6 / 6,7 / 7,9 µs | 3,5 / 7,2 / 9,3 µs | kein gesicherter Abstand; bei sattem Kurzschluss an `J3`/`J4` löst der Hauptschalter in 2 bis 31 % der Fälle mit aus |

**Spitzen beim Öffnen (B05.3)**

| Fall | Gerechnet | Zulässig | Bewertung |
|---|---|---|---|
| Stopp aus 50 oder 80 A: `Q7` / Systembus | höchstens 31 V / 51 bis 53 V | 100 V / 67 V an `U3`, `U4` | eingehalten |
| Kurzschluss an `J3`/`J4`: `U2` Pin SRC | Median −46 bis −50 V | −30 V | in 78 bis 88 % der Fälle überschritten |
| Kurzschluss: `Q7` | Durchbruch bei 100 V in 21 % der Fälle, höchstens 2,5 mJ | 1130 mJ | Energie eingehalten |
| Kurzschluss: Gate-Ausgang gegen SRC mit `D415` | 16,3 bis 16,7 V im ungünstigsten Fall | 16 V | überschritten |
| Stopp ab 15 bis 25 A: CS+ gegen CS− | über ±0,3 V | ±0,3 V | kurz überschritten |
| Stopp ab 20 bis 35 A: Flanke an CS− | 60 V/µs | 60 V/µs | Grenze erreicht |
| Stopp ab rund 25 bis 30 A: Akkueingang | unter −1 V | −1 V an `U1` | kann überschritten werden |

**Rechnung zum Nachvollziehen:** `rechnungen/B05_rampe.py`, `rechnungen/B05_rampe.txt`, `rechnungen/B05X_kurzschluss_ein.txt`, `rechnungen/W06_kurzschluss_ladung.py`, `rechnungen/W06_kurzschluss_ladung.txt`, `rechnungen/W02_studie_langsam.txt`, `rechnungen/U07_schwellen.py`, `rechnungen/U07_staffelung.txt`, `rechnungen/B05_schwellen.py`, `rechnungen/B05X_selektivitaet.txt`, `rechnungen/W02_studie_mitausloesen.txt`, `rechnungen/B05_spice.txt`.

**Befunde dazu, je Prüfpunkt:** B05.1 [K-315] [K-164] [K-008] [K-093] [K-097] [K-005] [K-236]; B05.2 [K-294] [K-053] [K-090] [K-055] [K-309] [K-097] [K-100] [K-062]; B05.3 [K-012] [K-016] [K-018] [K-166] [K-023] [K-118] [K-119] [K-003] [K-004] [K-005] [K-035] [K-036]; B05.4 ohne Befund; B05.5 [K-055] [K-135] [K-229]; B05.6 [K-055] [K-128] [K-130] [K-153] [K-156]; B05.7 [K-091] [K-056] [K-029] [K-153]; B05.8 [K-015] [K-008] [K-092] [K-054] [K-055] [K-214] [K-192] [K-278] [K-111] [K-112] [K-153].

## B06 Schutzkoordination – Mindestnachweis

Geprüft wurde, ob die Stufen aus Firmware, Motion-Gate, Hauptschalter, eFuses, Sicherung und BMS in der gewollten Reihenfolge wirken. Von 261 gerechneten Größen sind 56 für den wirklichen Betriebsfall zugesichert und 40 durch Programm oder Netzliste festgelegt; die übrigen beruhen ganz oder teilweise auf anderen Prüfbedingungen, typischen Werten oder Annahmen.

**Schwellentabelle.** Die Rechenwege zu `U1` und `U2` stehen bei B04 und B05, die des Choppers bei B10.

| Stufe | Rechenweg | Schwelle | Wirksame Zeit |
|---|---|---|---|
| **Spannung unten** |  |  |  |
| Firmware: Warnung | INA228, ±0,05 % und Drift, Ruhespannung | 33,44 / 33,50 / 33,56 V | 10 s |
| Firmware: zur Station | wie oben | 32,94 / 33,00 / 33,06 V | 5 s |
| Firmware: Herunterfahren | wie oben | 31,44 / 31,50 / 31,56 V | 5 s |
| Firmware: schneller Einbruch | gemessene Spannung | 30,94 / 31,00 / 31,06 V | 10 / 22 / 43 ms |
| Motion-Latch `U5` | (V(REF) + V(OS) − V(HYS)/2) · (1 + R62/R63); 1,223/1,242/1,260 V | 28,35 / 29,24 / 30,14 V | Sprung 36 → 25 V: 68 / 130 / 231 ms |
| Hauptschalter `U1` | siehe B04 | 28,03 / 29,06 / 30,46 V | Sprung 36 → 25 V: 0,17 / 0,35 / 0,62 s |
| Motion-Gate `U2` ohne Speicher | siehe B05 | 25,87 / 26,21 / 26,84 V | Filter 0,20 bis 0,41 s |
| eFuses `U3`, `U4` aus | V(UVLOF) · (1 + 191 kΩ/10 kΩ); 1,09/1,122/1,15 V | 21,80 / 22,55 / 23,23 V | 9 / 11 / 16 µs |
| eFuses sicher freigegeben (SHDN) | 1 MΩ/82 kΩ, höchstens 2,0 V | ab 27,1 V | – |
| **Spannung oben** |  |  |  |
| Chopper aus / ein | siehe B10 | 42,10 / 42,40 / 42,69 V und 42,72 / 43,00 / 43,28 V | 0,4 / 2,3 / 4,1 µs |
| Firmware: Stopp 45 V, ohne Abgleich | ESP32-Wandler ±50 mV · 23, Teiler 1 % | 42,51 / 45,00 / 47,60 V | 0 / 6 / 25 ms |
| Firmware: Stopp 45 V, mit Abgleich | Rest aus Nichtlinearität und Drift (angenommen) | 43,45 / 45,00 / 46,58 V | 0 / 6 / 25 ms |
| Motion aus über `U32` | siehe B10 | 45,70 / 46,00 / 46,30 V | 2,5 / 10,9 / 35,1 µs |
| Hauptschalter (nur Akkuseite) | siehe B04 | 43,25 / 44,56 / 47,07 V | 0,13 / 0,38 / 1,26 ms |
| eFuses `U3`, `U4` aus | V(OVPR) · (1 + 402 kΩ/10 kΩ); 1,176/1,2/1,224 V | 48,21 / 49,44 / 50,67 V | 8,5 / 11,0 / 14,0 µs |
| **Strom** |  |  |  |
| PC-Abgang / 5-V-Abgang | 18 kΩ·A / `R40` (±7 %) und / `R50` (±8 %) | 2,77 / 2,98 / 3,19 A und 1,82 / 1,98 / 2,14 A | 129 / 162 / 202 ms |
| Firmware: Ruhestrom ohne Abgleich | IMON, ESP32-Wandler ±50 mV | 5,7 / 12,0 / 18,7 A | 2 s |
| Firmware: Warnung / Stopp | INA228, `RSH1` | 44,3 / 45,0 / 45,7 A und 49,3 / 50,0 / 50,8 A | 1 s / 2 s |
| Motion-Gate Überstrom | siehe B05 | 57,4 / 61,2 / 64,1 A | 112 / 144 / 194 ms |
| Hauptschalter Überstrom | siehe B04 | 61,4 / 81,2 / 102,3 A | 330 / 457 / 762 ms |
| Motion-Gate Kurzschluss | siehe B05 | 86,2 / 100,0 / 114,2 A | 2,6 / 6,7 / 7,9 µs |
| Hauptschalter Kurzschluss | siehe B04 | 102,6 / 120,3 / 133,6 A | 3,5 / 7,2 / 9,3 µs |
| BMS des Akkus | Angabe des Händlers, Kennlinie unbekannt | 150 A | 1 bis 3 s |
| Akkusicherung 60 A | Typ nicht ausgewählt | kann je nach Typ ab 128 A vor dem Hauptschalter schmelzen | – |
| **Temperatur, Überwachung** |  |  |  |
| Firmware Warnung / Stopp / Aus | NTC `TH20`, `TH21` | 54,4 / 59,7 / 65,0 °C und 63,2 / 69,5 / 75,8 °C und 71,8 / 79,1 / 86,9 °C | 2 s |
| Motion-Gate an `Q11` | SLUSEE5E S. 9 | 140 / 150 / 160 °C | – |
| 3,3-V-Überwachung `U26` | SBVS193D S. 7/8 | 3,003 / 3,080 / 3,126 V | rund 20 µs |
| Watchdog `U51` | SNVSB66A S. 6 | ohne Flanke | 1360 / 1600 / 1840 ms |

**Koordination Strom**

![Staffelung der Stromschwellen: Toleranzbänder von eFuses, Firmware, Motion-Gate und Hauptschalter](bilder/B06_staffelung_strom.png)

**Koordination Spannung**

![Staffelung der Überspannungs- und Unterspannungsstufen mit Toleranzbändern](bilder/B06_staffelung_spannung.png)

**Bewertung der Reihenfolge**

| Paar | Abstand | Ergebnis |
|---|---|---|
| Firmware 50 A gegen Motion-Gate | 6,6 A | bei gleichmäßigem Strom gewahrt; schwankt der Strom, setzt jeder Messwert unter 50 A die Zeit zurück |
| Motion-Gate gegen Hauptschalter, Überstrom | 136 ms, aber Strombänder überlappen von 61,4 bis 64,1 A | nicht in allen Toleranzfällen gesichert |
| Motion-Gate gegen Hauptschalter, Kurzschluss | Überlappung 103 bis 114 A | Mitauslösen in 2 bis 31 % der Fälle an `J3`/`J4` |
| Hauptschalter gegen BMS | höchstens 0,76 s gegen 1 s | gewahrt |
| Firmware-Einbruch 31,0 V gegen `U5` / Hauptschalter | mindestens 0,76 V / 0,34 V, bei 50 A noch 0,17 V | gewahrt; ab rund 6 A kommt er aber vor dem Herunterfahren |
| `U5` gegen Hauptschalter, Unterspannung | Bänder überlappen vollständig | bei langsamer Entladung trennt in 35 bis 50 % der Exemplare zuerst der Hauptschalter |
| Voller Akku 42,0 V gegen Chopper aus | 0,10 V | knapp gewahrt; ein Ladegerät mit 42,42 V liegt im Band |
| Firmware 45 V gegen 46-V-Stufe | Band 43,5 bis 46,6 V nach Abgleich | kann nach der Hardware kommen |
| Abgänge `J3`, `J5`, `J7`, `J8` zwischen rund 13 und 50 A | keine Stufe | nicht geschützt |

**Rechnung zum Nachvollziehen:** `rechnungen/U07_schwellen.py`, `rechnungen/U07_schwellen.csv`, `rechnungen/U07_schwellen.md`, `rechnungen/U07_staffelung.py`, `rechnungen/U07_staffelung.txt`, `rechnungen/U07_bilder.py`, `rechnungen/B06_schwellen.txt`, `rechnungen/B06_koordination.txt`, `rechnungen/B06_firmware_stufen.txt`.

**Befunde dazu, je Prüfpunkt:** B06.1 [K-305] [K-213] [K-097] [K-217] [K-320] [K-026] [K-051]; B06.2 [K-294] [K-096] [K-097] [K-057] [K-099] [K-058] [K-100] [K-134] [K-031] [K-229]; B06.3 [K-098] [K-059] [K-120] [K-169] [K-029] [K-155] [K-156]; B06.4 [K-213] [K-094] [K-095] [K-096] [K-240] [K-216] [K-241] [K-024]; B06.5 [K-086] [K-008] [K-097] [K-022] [K-118] [K-119] [K-065]; B06.6 [K-294] [K-053] [K-055] [K-215] [K-101] [K-125] [K-155] [K-156] [K-234].

## B07 Einschaltlogik, Selbsthaltung und Fehlerspeicher – Mindestnachweis

Geprüft wurden Wecklogik, Startfenster, Fehlerspeicher und Watchdog mit einem Zustandsmodell aus der Netzliste und gestreuten Zeiten; die Dauer des ESP32-Starts (0,25 bis 1,5 s) ist angenommen.

**Zustandstabelle je Latch**

| Speicher | Setzt | Löscht | Grundzustand beim Hochlauf |
|---|---|---|---|
| `U18` `BUTTON_ARMED` | Taster offen und `AON_RESET_N` high | `AON_RESET_N` low | gelöscht; `U17` hält das Löschen 120 bis 350 ms |
| `U16` Taster-Baustein, `WAKE_EN_OD` | Druck von 138 / 174 / 235 ms | `WAKE_KILL` low (nach Ausblendung von 400 / 512 / 650 ms) oder Druck von 4,01 / 6,48 / 10,62 s | aus; vom Hersteller nur als typische Kurve gezeigt |
| `U21` `STARTUP_GRANT` | steigende Flanke `WAKE_RAW_EN` | nach 4,82 / 5,03 / 5,25 s | low |
| `U23` `MAIN_FAULT_LATCHED` | `MAIN_CAPTURE_EN` und (`MAIN_FAULT_N` low oder `SW_BROWNOUT`) | `WAKE_RAW_EN` low | gelöscht; das Aus bleibt in `U16` gespeichert, `U23` löscht sich nach höchstens 0,65 s |
| `U55` `SW_POWER_SEEN` | steigende Flanke `SW_RESET_N` bei `WAKE_RAW_EN` high | `WAKE_RAW_EN` low | gelöscht; steht 3,3 V schon vorher an, bleibt er gelöscht und die Überwachung unwirksam |
| `U27` `MOTION_ARMED` | steigende Flanke an IO12 bei `MOTION_CLEAR_N` high | eine der Bedingungen aus B08 fällt weg | gelöscht; Software-Stopp und Absturz löschen ihn nicht |
| `U51` Watchdog | – | ohne Flanke nach 1360 / 1600 / 1840 ms low für 170 / 200 / 230 ms | nach dem Hochlauf zuerst low |

**Zeitrechnungen mit Toleranz**

| Größe | Formel | Eingangswerte und Quelle | Ergebnis |
|---|---|---|---|
| Entprellung Einschalten | t(DB) + 1 ms + C203 · s | 22 nF; 5,33/6,41/8,33 ms/nF (2954fb S. 3, 9) | 138 / 174 / 235 ms |
| Langer Druck schaltet hart ab | t(PD,MIN) + 1 ms + C204 · s | 1 µF; zugesichert ist die Zeit nur für 1,5 nF | 4,01 / 6,48 / 10,62 s; mit Zuschlägen 3,8 bis 11,5 s |
| Kurzer Druck, Meldung | Datenblattwert | 2954fb S. 3 | 26 / 32 / 41 ms |
| Startfenster | 2²¹ · (R208 / 50 kΩ) · 1 µs | 120 kΩ; ±2,3 %, Temperatur ±3 % | 4,82 / 5,03 / 5,25 s |
| Selbsthaltung gesetzt | `U1` + eFuse + 5-V-Wandler + `U26` + ESP32 | Datenblätter, ESP32-Start angenommen | 0,45 / 0,93 / 2,40 s; Reserve mindestens 2,4 s |
| Startmaske des Fehlerspeichers | −R262 · C254 · ln(1 − V(T+)/V) | 4,7 kΩ; 1 µF | 2,39 / 3,87 / 6,00 ms; mit Zuschlägen 2,2 bis 6,1 ms |
| Dauerversorgung | V(ADJ) · (1 + R202/R203) + I · R202 | 174 kΩ; 100 kΩ; 1,18 bis 1,26 V (3014bfb S. 4) | 3,179 / 3,343 / 3,514 V; mindestens 0,18 V über der Freigabe von `U17` |
| Reserve der 3,3 V über der Freigabe von `U26` | V3V3 − Schwelle − Hysterese | SBVS160C, SBVS193D | ungünstig 48 mV, mit größerer Hysterese 29 mV, mit allen Zuschlägen 11 mV |
| Akku mit 17,5 Ah bis zur BMS-Abschaltung | Q / I | 0,33 mA typisch; 0,7 mA + 0,1 mA ungünstig | 2080 bis 2380 Tage typisch, mindestens 911 Tage |

**Abgleich mit „Button and fault acceptance“** (`DESIGN_REVIEW_AND_BRINGUP.md`, Z. 52–65)

| Zeile der Tabelle | Nachrechnung | Ergebnis |
|---|---|---|
| Akku anstecken mit gedrücktem Taster | 1400 Einschaltvorgänge, kein Start ohne neuen Druck | bestätigt |
| Kurzer Start, rund 174 ms | 138 / 174 / 235 ms; in den ersten 0,4 bis 1,7 s nach dem Anstecken (36 bis 42 V) Abbruch | bestätigt, mit Lücke |
| Ohne Selbsthaltung aus nach 4,80–5,27 s | 4,82 / 5,03 / 5,25 s | bestätigt |
| Selbsthaltung spätestens nach 4,7 s | 0,45 / 0,93 / 2,40 s; ein zweiter Start im selben Fenster hat nur die Restzeit | bestätigt, mit Lücke |
| Kurzer Druck im Betrieb | meldet nur, schaltet nichts ab | bestätigt |
| Langer Druck, 4,1–9,5 s | 4,01 / 6,48 / 10,62 s | Fenster der Tabelle zu eng |
| Hauptfehler, Maske 1–5,5 ms | 2,39 / 3,87 / 6,00 ms; 5464 Einschaltvorgänge ohne Wiederanlauf | Verhalten bestätigt, Maske etwas länger |
| Einbruch der 3,3 V | setzt den Fehlerspeicher unter 3,00 bis 3,13 V | bestätigt, wenn 3,3 V erst nach dem Start kommt |
| ESP-Reset oder Watchdog | löscht `U27`; nach Absturz bleiben die Ausgänge bis zu 1,84 s stehen | nur für Reset und Watchdog bestätigt |
| Freigabe an `J22` weg | löscht `U27` ohne Firmware | bestätigt |
| Strom, Temperatur, Unterspannung, Chopper-Fehler | jeder Weg löscht `U27` | bestätigt |
| 46-V-Abschaltung | `CHOP_FAULT_N` löscht, Chopper arbeitet weiter | bestätigt; bei Fühlerfehler wird der Chopper dagegen mit gesperrt |

**Rechnung zum Nachvollziehen:** `rechnungen/B07_zustandsmodell.py`, `rechnungen/B07_zustandsmodell.txt`, `rechnungen/B07X_modell.py`, `rechnungen/B07_zeiten_ruhestrom.py`, `rechnungen/B07X_zeiten.txt`, `rechnungen/B07_streuung.txt`, `rechnungen/B07_gatterlaufzeiten.txt`, `rechnungen/B07_akku_unterbrechung.txt`, `rechnungen/U07_schwellen.txt`.

**Befunde dazu, je Prüfpunkt:** B07.1 [K-193] [K-279] [K-245]; B07.2 [K-095] [K-219] [K-296] [K-297] [K-167] [K-028]; B07.3 [K-060] [K-194] [K-074]; B07.4 [K-089] [K-060] [K-102] [K-103] [K-242] [K-218] [K-243] [K-194] [K-244] [K-297] [K-172]; B07.5 [K-017] [K-002] [K-194] [K-251]; B07.6 [K-002] [K-194] [K-195] [K-036]; B07.7 [K-116] [K-281] [K-074] [K-047] [K-237] [K-270]; B07.8 [K-101] [K-280] [K-028] [K-287] [K-142]; B07.9 [K-061] [K-202]; B07.10 [K-060] [K-002] [K-279] [K-280] [K-036].

## B08 Not-Halt und Freigabekette – Mindestnachweis

Geprüft wurde der Weg von der Schleife an `J22` über das Freigabe-Latch `U27` bis zum Eingang von `U2`, fehlerfrei in 4608 Zuständen und mit 138 Einzelfehlern.

**Signalpfad `J22` → `U27` → `U2`**

| Schritt | Netz am Ausgang | Bauteile | Funktion |
|---|---|---|---|
| 1 | `MOTION_PERMIT_SUPPLY` | `R401` 220 Ω von `V3V3`, `D400`, `J22.1` | speist die Schleife |
| 2 | `MOTION_PERMIT_CONNECTOR` | externer Öffner, `J22.2`, `D401` | Rücklauf der Schleife |
| 3 | `MOTION_PERMIT_RAW` | `R239` 220 Ω, `R238` 1,5 kΩ nach `LOGIC_GND`, `C243` 100 nF | Pegel und Filter |
| 4 | `MOTION_PERMIT` | `U61` (Schmitt-Eingang); Rücklesen über `R402` 1 kΩ an IO47 | geschlossen = high |
| 5 | `MOTION_LOCAL_OK` | `U29`: UND mit `ESP_CHIP_EN` und `ESP_WDO_N` | Reset, Watchdog |
| 6 | `MOTION_CLEAR_N` | `U50`: UND mit `MOTION_FAULTS_OK` (aus `U28`) und `AON_WAKE_EN` | sammelt alle Löschwege |
| 7 | `MOTION_ARMED` | `U27`: Takt IO12 (`R235` 100 kΩ), Löschen Pin 6; Rücklesen über `R240` 1 kΩ an IO42 | Freigabe-Latch |
| 8 | `MOTION_GATE_EN` | `U54`: UND mit IO11 (`R234` 100 kΩ) und `AON_WAKE_EN`; `R237` 10 kΩ, `R39` 100 kΩ nach Masse | Anforderung |
| 9 | `MOTION_GATE_DRIVE` | `U2.3` Eingang, `U2.14` Ausgang, `R7`–`R10` je 10 Ω, `D415`, `C400`, `R400` | Gates von `Q7`–`Q10` |

**Rechnung zur Schleife**

| Größe | Formel | Ergebnis |
|---|---|---|
| Kontaktstrom | V3V3 / (R401 + R239 + R238) | 1,63 / 1,70 / 1,75 mA |
| Pegel an `U61` | V3V3 · R238 / (R401 + R239 + R238) | 2,47 / 2,55 / 2,61 V |
| Einschaltschwelle / Ausschaltschwelle `U61` | SCES351Y S. 6, auf 3,3 V umgerechnet | 1,62 / 1,85 / 2,08 V und 1,01 / 1,18 / 1,35 V |
| Größter zulässiger Zusatzwiderstand | R238 · (V3V3/V(T+) − 1) − R401 − R239 | 422 / 736 / 1142 Ohm |
| Öffnen bis `U61` umschaltet | R238 · C243 · ln(V / V(T−)) | 71 / 116 / 179 µs |
| Öffnen bis Gate aus | dazu Logik, `U2` und Gate-Entladung | 72 / 117 / 182 µs; mit Zuschlägen 67 bis 187 µs |
| Nebenschluss, der die Freigabe hält | Teiler über dem offenen Kontakt | unter rund 3 kΩ im ungünstigsten Fall |

**Fehlerfalltabelle zu B08.1**

| Fall an `J22` | Pegel an `U61` | Antriebe | Schaden | 3,3 V |
|---|---|---|---|---|
| Kontakt offen, Kabel oder Stecker ab | 0 V (höchstens 8 mV) | aus nach 72 bis 182 µs | nein | bleibt |
| Ader 1 nach Masse | 0 V | aus | nein; 15 mA, `R401` 52 mW von 125 mW | bleibt |
| Ader 2 nach Masse, Kontakt zu | 0 V | aus | nein; 15 mA | bleibt |
| Ader 1 mit Ader 2 | 2,55 V | bleiben freigegeben, nicht erkennbar | nein | bleibt |
| Nässe über dem offenen Kontakt, unter rund 3 kΩ | über der Ausschaltschwelle | können freigegeben bleiben | nein | bleibt |
| Ader 2 an 3,3 V | 2,88 V | bleiben freigegeben, nicht erkennbar | nein | bleibt |
| Ader 2 an 5 V | 4,36 V, höchstens 4,60 V | bleiben freigegeben, nicht erkennbar | nein | bleibt |
| Ader 1 an 5 V | – | normal | nein; 7,7 bis 9,4 mA in `V3V3` | bleibt |
| Ader 2 an 42 V | 8,7 bis 12,2 V (Grenze 6,5 V) | nicht vorhersagbar | `D401` und `U61` zerstört | bleibt zunächst |
| Ader 1 an 42 V | – | nicht vorhersagbar | `D400` zerstört, `R401` 6,8 W | kann steigen (bis 176 mA Einspeisung) |
| Stecker verdreht oder um einen Pin versetzt | 0 V | aus | nein | bleibt |
| Stecker von `J22` auf `J23` | 0 V an `J22` | aus; I²C kurzgeschlossen | nein | bleibt |
| Tasterstecker von `J20` auf `J22` | wie Schließer | aus, solange nicht gedrückt | nein | bleibt |
| Prellen, Erschütterung | – | jede Unterbrechung ab rund 70 µs löscht; keine Freigabe ohne neue Flanke | nein | bleibt |

**Einzelfehler der Kette (138):** 103 lassen den Not-Halt wirksam, 21 fängt nur die Firmware ab, 14 heben ihn auf oder lassen ihn nicht mehr sicher wirken, ohne dass etwas es meldet. Der Not-Halt ist damit einkanalig.

**Rechnung zum Nachvollziehen:** `rechnungen/B08_schleife_j22.py`, `rechnungen/B08_schleife_j22.txt`, `rechnungen/B08X_schleife.txt`, `rechnungen/B08_freigabekette.py`, `rechnungen/B08_freigabekette.txt`, `rechnungen/B08_flanken.txt`, `rechnungen/B08X_logik.txt`.

**Befunde dazu, je Prüfpunkt:** B08.1 [K-014] [K-091] [K-112] [K-020] [K-114] [K-115] [K-021] [K-062] [K-046]; B08.2 [K-091] [K-092] [K-104] [K-142]; B08.3 [K-090] [K-019] [K-020] [K-116] [K-062]; B08.4 [K-055] [K-101] [K-279] [K-280] [K-281] [K-124] [K-125] [K-170] [K-036]; B08.5 [K-092] [K-054] [K-104] [K-109] [K-110] [K-111] [K-061] [K-112] [K-113] [K-019] [K-117] [K-280] [K-281] [K-282] [K-220] [K-168] [K-147] [K-153]; B08.6 [K-104] [K-105] [K-106] [K-107] [K-108] [K-142] [K-149] [K-263].

## B10 Bremschopper – Mindestnachweis

Geprüft wurden Schwellen, Leistung und Energie des Choppers und die Folgen einzelner Fehler, zuletzt für 458 Fehlerarten.

**Schwellenrechnung**

| Größe | Formel | Eingangswerte | Ergebnis |
|---|---|---|---|
| Chopper ein | (V(REF) + V(OS)) · (1 + Ra/R304 + Ra/Rh) − I · Ra | Ra = `R302` + `R303` = 161,4 kΩ; `R304` 10,0 kΩ; Rh = 2,69 MΩ; 2,5 V; ±5,5 mV | 42,72 / 43,00 / 43,28 V |
| Chopper aus | Ein-Schwelle − V(10V) · Ra/Rh | 9,97 V | 42,10 / 42,40 / 42,69 V |
| Hysterese | V(10V) · Ra/Rh | wie oben | 0,581 / 0,598 / 0,615 V |
| Motion aus bei Überspannung | (V(REF) + V(OS)) · (1 + R308/R309) − I · R308 | 174 kΩ; 10 kΩ | 45,70 / 46,00 / 46,30 V |
| Freigabe der Referenz `U36` | V(IT) · (1 + R325/R326) | 0,405 V ±2 %; 117 kΩ; 24,9 kΩ | 2,252 / 2,308 / 2,364 V; Verzug 12 / 20 / 28 ms |
| Motion-Gate auf bis Chopper bereit | Rampe + Referenz + Verzug | SBOS410O, SBVS050N | 17 / 33 / 61 ms; mit Zuschlägen bis 76 ms |
| Abschalttemperatur Bankfühler `J14` | Fühlerwiderstand am Schaltpunkt, Vishay-Gleichung | `R311`–`R313`, Leckstrom von `D416` | 82,2 / 85,0 / 97,3 °C |

Abstand zum vollen Akku: 42,10 − 42,0 = 0,10 V, mit Zuschlägen 0,07 V, bei 85 °C 0,02 V; nach 8000 h Alterung bleibt im ungünstigsten Fall nichts übrig. Abstand zur Motion-Abschaltung: 45,70 − 43,28 = 2,4 V.

**Leistungs- und Energierechnung**

| Größe | Formel und Quelle | Ergebnis | Zulässig |
|---|---|---|---|
| Bankstrom bei 43 V | U / R, 2 × 8,2 Ω parallel = 4,1 Ω ±5 % | 10,0 / 10,5 / 11,0 A | `J12`: 10,5 A bis rund 74 °C Umgebung |
| Bankleistung bei 43 V | U² / R | 451 W | 200 W dauernd, nur auf zwei großen Aluminiumplatten bei 25 °C |
| Bank dauernd am Akku | 42 V / 36 V an 4,1 Ω | 430 W / 316 W | 200 W: überschritten |
| Puls 500 J | je Widerstand die Hälfte | 250 J | 2500 J kurzzeitig (Vishay 30201) |
| Größte Rückspeisung (Massen angenommen) | Bewegungsenergie | 14,8 A, 53 J; im normalen Betrieb netto nichts | – |
| Verlust in `Q40` | 1 bis 7 kHz, gealtert bis 13 kHz | höchstens rund 0,3 W | – |
| Abschaltspitze an `Q40` | `D61` begrenzt | 63 bis 85 V | 100 V |
| Bus ohne Chopper bei 8,6 A | `D60` begrenzt | typisch 58 V, ungünstig bis 66 V, höchstens 23 ms | Fahrantrieb 50 V: überschritten |

**Fehlerfalltabelle**

| Fehler | Wirkung | Hardware erkennt | Firmware erkennt | Folge |
|---|---|---|---|---|
| Bank ab, Leitung oder Sicherung offen, `Q40`, `U33`, `R319`, `R302`, `R303` oder `Q41` offen | Chopper ohne Wirkung | erst bei 46 V | erst beim Bremsen (43,5 V Warnung, 45 V Stopp) | Bus steigt bei 370 W in 3,0 bis 8,1 ms von 43,5 auf 50 V |
| ein Bremswiderstand offen | 8,2 Ω, halber Strom | wie oben | wie oben | halbe Bremsleistung unbemerkt |
| `Q40` oder `D61` kurzgeschlossen, `J12.2` an Masse, `R304` offen | Bank dauernd ein, bis 430 W | nur Fühler `J14`, nach 1,4 bis 7,4 min bei 42 V, 1,8 bis 12 min bei 36 V | nur Warnung über `J15` | Bank überlastet |
| `U32` ohne Versorgung oder Masse | Bank dauernd ein, Fühlerabschaltung zugleich tot | nichts | nur Warnung über `J15` | Bank ohne Grenze |
| Fühlerleitung `J14` Ader 2 an der geschalteten Bankklemme | Bank dauernd ein, 10,1 A; Fühler unwirksam | nichts | nur Warnung über `J15` | Bank ohne Grenze |
| Fühler `J14` offen oder kurz | Chopper und Motion-Gate gesperrt | ja, nach höchstens 5,3 ms | ja | beim Bremsen steigt der Bus über 50 V |
| `D63` oder Bankleitung kurzgeschlossen | bis zum ersten Einsatz keine | nichts | nichts | dann `Q40`, `D61`, `D63` zerstört |
| `D63` offen oder Lochhülse gerissen | `D61` nimmt die Leitungsenergie auf | nichts | nichts | `D61` kann überlastet werden |
| `D60`, `C312` oder `C313` kurzgeschlossen | Motion-Bus kurz | `U2` | ja | sicher aus |
| `R308` offen | keine 46-V-Abschaltung | nichts | 45-V-Stopp bleibt | verborgen |
| `R312` offen | keine Heiß-Erkennung | nichts | nichts | verborgen |
| `U34` offen | Störung erreicht `U27` nicht | teilweise | nichts | verborgen |
| `U30`, `U31`, `U36`, `Q43`, `Q44` oder `U400` ausgefallen | keine Bereitmeldung | Treiber gesperrt | ja, Freigabe verweigert | erkannt |
| 10-V-Versorgung taktet | Chopper fehlt immer wieder 30 bis 100 ms | nichts | nichts, sie verlangt 300 ms am Stück | unbemerkt |
| `U30` durchlegiert oder `R300` offen | 10-V-Schiene bis zur Busspannung | nichts | „bereit“ bleibt stehen | Steuerung überlastet |

Mindestens 79 der 458 Fehlerarten nehmen eine Schutz- oder Meldefunktion weg, ohne dass es auffällt. Die Zahl ist eine Größenordnung, denn sie hängt von der Einstufung ab.

**Rechnung zum Nachvollziehen:** `rechnungen/U07_schwellen.txt`, `rechnungen/B10_schwellen.py`, `rechnungen/B10X_schwellen.txt`, `rechnungen/B10_bank_dauerlast.py`, `rechnungen/B10_bank_dauerlast.txt`, `rechnungen/B10X_bank_ntc.txt`, `rechnungen/B10X_regelkreis.txt`, `rechnungen/B10X_abschaltspitze.txt`, `rechnungen/B10X_ausfall_versorgung.txt`, `rechnungen/B10_optokoppler_versorgung.txt`.

**Befunde dazu, je Prüfpunkt:** B10.1 ohne Befund; B10.2 [K-223] [K-170] [K-284]; B10.3 [K-069] [K-027] [K-221] [K-283] [K-284] [K-211]; B10.4 [K-007] [K-120] [K-127] [K-222] [K-211]; B10.5 [K-012] [K-123] [K-043]; B10.6 [K-098] [K-067] [K-120] [K-121] [K-009] [K-122] [K-069] [K-123] [K-124] [K-125] [K-026] [K-126] [K-169]; B10.7 [K-123] [K-124] [K-125] [K-298] [K-223]; B10.8 [K-284].

## B14 Strombelastbarkeit und Wärme im Layout – Mindestnachweis

Geprüft wurden alle Leistungsabschnitte mit eigenen Programmen aus der Platinendatei. Lagen: F.Cu und B.Cu 70 µm, In1 und In2 35 µm; der Bestelltext verlangt diese fertigen Dicken nicht eindeutig.

**Tabelle der Abschnitte.** Querschnitt = Summe aus Breite × Lagendicke an der engsten Stelle; mittlere Stromdichte = Strom / Querschnitt.

| Abschnitt | Strom | Engste Stelle: Breite × Lagen | Querschnitt / Stromdichte | Bewertung |
|---|---|---|---|---|
| `BATT_FUSED_P`, `J1` bis `RSH1` | 50 A | 20,0 mm F + 21,7 mm B | 2,92 mm² / 17 A/mm² | engste Stelle des Hauptpfads, reicht |
| `BATT_SENSED_P` | 50 A | 63,4 mm F + 63,1 mm B | 8,86 mm² / 6 A/mm² | reicht |
| `MAIN_COMMON` | 50 A | 50,0 mm F + 67,6 mm B | 8,23 mm² / 6 A/mm² | reicht |
| `SYS_BUS_P` | 50 A | 61,9 mm F + 61,5 mm B | 8,64 mm² / 6 A/mm² | reicht |
| `MOTION_SENSED_P` | 50 A | 50,2 mm F + 50,2 mm B | 7,02 mm² / 7 A/mm² | reicht |
| `MOTION_COMMON` | 50 A | 45,3 mm F + 51,9 mm B | 6,80 mm² / 7 A/mm² | reicht |
| `MOTION_BUS_P` zum Kopf `J3`/`J5` | 25 A | 34,0 mm F + 34,0 mm B | 4,76 mm² / 5 A/mm² | reicht |
| `BATT_N` unter dem Systembus-Abgang | 50 A | 38,4 mm F + 27,1 mm In2 + 28,5 mm B | 5,63 mm² / 9 A/mm² | reicht |
| `ARM_L_N` | 25 A | 12,0 mm F + 12,0 mm B | 1,68 mm² / 15 A/mm² | reicht |
| `ARM_R_N` | 25 A | 10,6 mm F + 10,6 mm B | 1,48 mm² / 17 A/mm² | reicht |
| `MOTION_BUS_P`, Randschiene für `J7`, `J8`, `J12` | 26 A | 3,0 mm F + 3,0 mm B | 0,42 mm² / 62 A/mm² | zu knapp: 105 bis 108 °C, heißeste Stelle |
| `MOTION_BUS_P`, Stich `J7` | 8 A | 4,0 mm F + 4,0 mm In2 + 4,0 mm B | 0,70 mm² / 11 A/mm² | reicht |
| `MOTION_BUS_P`, Stich `J8` | 10 A | 4,0 mm F + 4,0 mm B | 0,56 mm² / 18 A/mm² | reicht |
| `MOTION_BUS_P`, unter `J12` | 10,5 A | 3,0 mm F + 3,0 mm In2 | 0,32 mm² / 33 A/mm² | reicht |
| `DRIVE_N` | 8 A | 8,4 mm F | 0,59 mm² / 14 A/mm² | reicht |
| `LIFT_N` | 10 A | 9,0 mm In1 + 9,0 mm In2 | 0,63 mm² / 16 A/mm² | reicht |
| `CHOP_DRAIN`, Hals an `J12` | 10,5 A | 2,9 mm F | 0,20 mm² / 51 A/mm² | kurz, reicht |
| `CHOPPER_N`, Hals an `Q40` | 10,5 A | 1,4 mm B | 0,10 mm² / 107 A/mm² | kurz; rechnerisch nur 1,2 K wärmer |
| `SYS_BUS_P`, Zuleitung der eFuses | 5 A | 4,4 mm F | 0,31 mm² / 16 A/mm² | reicht |
| `PC_BUCK_IN_P` / `PC_N` | 3,3 A | 6,0 mm In1 / 12,0 mm B | 0,21 / 0,84 mm²; 16 / 4 A/mm² | reicht |
| `LOGIC_BUCK_IN_P` / `LOGIC_BUCK_N` | 2,2 A | 6,0 mm B / 9,7 mm In2 | 0,42 / 0,34 mm²; 5 / 7 A/mm² | reicht |
| `V5V` / `LOGIC_5V_N` | 5,6 A | 8,0 mm In1 / 10,9 mm B | 0,28 / 0,76 mm²; 20 / 7 A/mm² | reicht |
| `D2` nach Akkuminus (Stoßstrom) | Kurzschluss | 0,2 mm × 33,2 mm In1 | 82 mΩ | nicht in Ordnung, Diode kaum wirksam |
| `D1` nach Akkuminus (Fehlerfall) | ab 450 A | 4 Vias; Plusseite 3,53 mm | 0,247 mm² an der Plusseite | Verdacht: Vias schmelzen vor der Sicherung |

Durchkontaktierungen: Bei 50 A trägt keine mehr als 3,1 A und erwärmt sich um weniger als 0,5 K, auch bei nur 18 µm Hülse. An `J1` trägt der am stärksten belastete Stift 16 bis 17 A von zulässigen 50 A. Die Kurven der IPC-2152 enden weit unterhalb der Querschnitte des Hauptpfads; das Urteil stützt sich deshalb auf das Wärmemodell.

**Bewertung der Wärmeabschätzung**

| Fall | Annahmen | Ergebnis | Bewertung |
|---|---|---|---|
| Entwurf, 50 A | 40 °C Luft, 5 W/(m²·K) je Seite | 110 °C an `RSH1` | Rasterfehler einer Randzelle, liegt auf der sicheren Seite |
| Eigene Modelle, 50 A | gleich | wärmste Stelle 91 bis 101 °C | unter der Glasübergangstemperatur von 125 bis 135 °C |
| Spanne des Einbaus, 50 A | 25 bis 60 °C Luft, 4 bis 12 W/(m²·K) | 71 bis 138 °C | Grenze nur bei warmer Luft und engem Einbau erreicht |
| Stopp der Firmware bei 70 °C | 40 °C Luft, 7 W/(m²·K); Spanne wie oben | typisch 46 A, 22 bis 57 A | 50 A dauernd nicht gesichert; im Betrieb im Mittel höchstens 19 A |
| 64 A, kurz unter der Hardware-Schwelle | 40 °C Luft, 5 W/(m²·K) | `Q7` 148 bis 162 °C, `Q11` 123 bis 132 °C | `U2` trennt erst bei 140 bis 160 °C an `Q11`, zu spät |
| 150 A für 3 s aus dem warmen Zustand | 40 °C Luft, 5 W/(m²·K) | MOSFETs 133 bis 135 °C (höchstens 160 °C), Klemmen 148 bis 164 °C, 34 J je Messwiderstand | bestanden; zulässig 175 °C, dokumentiert 250 J in 5 s |
| Randschiene, 26 A | 40 °C Luft, 5 W/(m²·K) | 105 bis 108 °C | heißeste Stelle, weit weg von den Fühlern |
| Fehlerstrom 35 A an `J8` | aus dem Betrieb | 130 °C nach 102 s, Endwert 165 °C | keine Stufe schaltet ab |
| Klemme `J1`, 50 A | 40 / 60 °C Luft | 78 bis 98 °C / 98 bis 118 °C | zulässig (Hersteller bis 150 °C) |

Die Rechnung des Entwurfs ist damit im Ergebnis brauchbar, ihr Höchstwert aber örtlich falsch. Für das Gehäuse fehlt eine Vorgabe zur Wärmeabfuhr; gerechnet sind 34 bis 57 °C Luft an der Platine bei 25 °C Raumtemperatur.

**Rechnung zum Nachvollziehen:** `rechnungen/B14_schnitte.py`, `rechnungen/B14_schnitte.txt`, `rechnungen/B14_tabelle.py`, `rechnungen/B14_tabelle.txt`, `rechnungen/B14_waerme_stationaer.py`, `rechnungen/B14_waerme_stationaer.txt`, `rechnungen/B14X_waerme.txt`, `rechnungen/B14X_puls.txt`, `rechnungen/B14X_puls_fein.txt`, `rechnungen/B14X_abgaenge.txt`, `rechnungen/B14X_schiene_zeit.txt`, `rechnungen/B14_randzelle.txt`, `rechnungen/B14_leitungsschutz.txt`.

**Befunde dazu, je Prüfpunkt:** B14.1 [K-284] [K-031] [K-289] [K-299] [K-004] [K-038] [K-039]; B14.2 [K-274] [K-283] [K-031] [K-004] [K-038] [K-180]; B14.3 [K-135] [K-229] [K-162] [K-136] [K-323] [K-039] [K-180]; B14.4 [K-006] [K-037] [K-038] [K-075] [K-076] [K-206]; B14.5 [K-007] [K-065] [K-066] [K-127] [K-211] [K-134] [K-289]; B14.6 ohne Befund; B14.7 [K-062] [K-069] [K-283] [K-204] [K-184].

[K-001]: ../befunde/B04.md#k-001
[K-002]: ../befunde/B07.md#k-002
[K-003]: ../befunde/B16.md#k-003
[K-004]: ../befunde/B16.md#k-004
[K-005]: ../befunde/B16.md#k-005
[K-006]: ../befunde/B17.md#k-006
[K-007]: ../befunde/B02.md#k-007
[K-008]: ../befunde/B05.md#k-008
[K-009]: ../befunde/B10.md#k-009
[K-010]: ../befunde/B03.md#k-010
[K-011]: ../befunde/B03.md#k-011
[K-012]: ../befunde/B03.md#k-012
[K-013]: ../befunde/B03.md#k-013
[K-014]: ../befunde/B03.md#k-014
[K-015]: ../befunde/B04.md#k-015
[K-016]: ../befunde/B04.md#k-016
[K-017]: ../befunde/B04.md#k-017
[K-018]: ../befunde/B05.md#k-018
[K-019]: ../befunde/B08.md#k-019
[K-020]: ../befunde/B08.md#k-020
[K-021]: ../befunde/B08.md#k-021
[K-022]: ../befunde/B09.md#k-022
[K-023]: ../befunde/B09.md#k-023
[K-024]: ../befunde/B09.md#k-024
[K-026]: ../befunde/B10.md#k-026
[K-027]: ../befunde/B10.md#k-027
[K-028]: ../befunde/B11.md#k-028
[K-029]: ../befunde/B11.md#k-029
[K-030]: ../befunde/B12.md#k-030
[K-031]: ../befunde/B14.md#k-031
[K-033]: ../befunde/B15.md#k-033
[K-034]: ../befunde/B15.md#k-034
[K-035]: ../befunde/B16.md#k-035
[K-036]: ../befunde/B16.md#k-036
[K-037]: ../befunde/B17.md#k-037
[K-038]: ../befunde/B17.md#k-038
[K-039]: ../befunde/B17.md#k-039
[K-040]: ../befunde/B17.md#k-040
[K-042]: ../befunde/B17.md#k-042
[K-043]: ../befunde/B17.md#k-043
[K-044]: ../befunde/B17.md#k-044
[K-045]: ../befunde/B17.md#k-045
[K-046]: ../befunde/B17.md#k-046
[K-047]: ../befunde/B19.md#k-047
[K-048]: ../befunde/B02.md#k-048
[K-049]: ../befunde/B03.md#k-049
[K-050]: ../befunde/B03.md#k-050
[K-051]: ../befunde/B03.md#k-051
[K-052]: ../befunde/B04.md#k-052
[K-053]: ../befunde/B04.md#k-053
[K-054]: ../befunde/B05.md#k-054
[K-055]: ../befunde/B05.md#k-055
[K-056]: ../befunde/B05.md#k-056
[K-057]: ../befunde/B06.md#k-057
[K-058]: ../befunde/B06.md#k-058
[K-059]: ../befunde/B06.md#k-059
[K-060]: ../befunde/B07.md#k-060
[K-061]: ../befunde/B08.md#k-061
[K-062]: ../befunde/B08.md#k-062
[K-065]: ../befunde/B09.md#k-065
[K-066]: ../befunde/B09.md#k-066
[K-067]: ../befunde/B09.md#k-067
[K-069]: ../befunde/B10.md#k-069
[K-073]: ../befunde/B15.md#k-073
[K-074]: ../befunde/B15.md#k-074
[K-075]: ../befunde/B18.md#k-075
[K-076]: ../befunde/B18.md#k-076
[K-081]: ../befunde/B19.md#k-081
[K-083]: ../befunde/B19.md#k-083
[K-086]: ../befunde/B04.md#k-086
[K-087]: ../befunde/B04.md#k-087
[K-088]: ../befunde/B04.md#k-088
[K-089]: ../befunde/B04.md#k-089
[K-090]: ../befunde/B05.md#k-090
[K-091]: ../befunde/B05.md#k-091
[K-092]: ../befunde/B05.md#k-092
[K-093]: ../befunde/B05.md#k-093
[K-094]: ../befunde/B06.md#k-094
[K-095]: ../befunde/B06.md#k-095
[K-096]: ../befunde/B06.md#k-096
[K-097]: ../befunde/B06.md#k-097
[K-098]: ../befunde/B06.md#k-098
[K-099]: ../befunde/B06.md#k-099
[K-100]: ../befunde/B06.md#k-100
[K-101]: ../befunde/B07.md#k-101
[K-102]: ../befunde/B07.md#k-102
[K-103]: ../befunde/B07.md#k-103
[K-104]: ../befunde/B08.md#k-104
[K-105]: ../befunde/B08.md#k-105
[K-106]: ../befunde/B08.md#k-106
[K-107]: ../befunde/B08.md#k-107
[K-108]: ../befunde/B08.md#k-108
[K-109]: ../befunde/B08.md#k-109
[K-110]: ../befunde/B08.md#k-110
[K-111]: ../befunde/B08.md#k-111
[K-112]: ../befunde/B08.md#k-112
[K-113]: ../befunde/B08.md#k-113
[K-114]: ../befunde/B08.md#k-114
[K-115]: ../befunde/B08.md#k-115
[K-116]: ../befunde/B08.md#k-116
[K-117]: ../befunde/B08.md#k-117
[K-118]: ../befunde/B09.md#k-118
[K-119]: ../befunde/B09.md#k-119
[K-120]: ../befunde/B10.md#k-120
[K-121]: ../befunde/B10.md#k-121
[K-122]: ../befunde/B10.md#k-122
[K-123]: ../befunde/B10.md#k-123
[K-124]: ../befunde/B10.md#k-124
[K-125]: ../befunde/B10.md#k-125
[K-126]: ../befunde/B10.md#k-126
[K-127]: ../befunde/B10.md#k-127
[K-128]: ../befunde/B11.md#k-128
[K-130]: ../befunde/B11.md#k-130
[K-132]: ../befunde/B12.md#k-132
[K-134]: ../befunde/B14.md#k-134
[K-135]: ../befunde/B14.md#k-135
[K-136]: ../befunde/B14.md#k-136
[K-137]: ../befunde/B18.md#k-137
[K-142]: ../befunde/B20.md#k-142
[K-147]: ../befunde/B20.md#k-147
[K-149]: ../befunde/B20.md#k-149
[K-153]: ../befunde/B20.md#k-153
[K-155]: ../befunde/B20.md#k-155
[K-156]: ../befunde/B20.md#k-156
[K-160]: ../befunde/B11.md#k-160
[K-162]: ../befunde/B14.md#k-162
[K-163]: ../befunde/B03.md#k-163
[K-164]: ../befunde/B03.md#k-164
[K-165]: ../befunde/B03.md#k-165
[K-166]: ../befunde/B05.md#k-166
[K-167]: ../befunde/B07.md#k-167
[K-168]: ../befunde/B09.md#k-168
[K-169]: ../befunde/B10.md#k-169
[K-170]: ../befunde/B10.md#k-170
[K-171]: ../befunde/B11.md#k-171
[K-172]: ../befunde/B12.md#k-172
[K-175]: ../befunde/B13.md#k-175
[K-178]: ../befunde/B16.md#k-178
[K-179]: ../befunde/B17.md#k-179
[K-180]: ../befunde/B17.md#k-180
[K-182]: ../befunde/B17.md#k-182
[K-184]: ../befunde/B17.md#k-184
[K-186]: ../befunde/B17.md#k-186
[K-188]: ../befunde/B17.md#k-188
[K-189]: ../befunde/B17.md#k-189
[K-190]: ../befunde/B03.md#k-190
[K-191]: ../befunde/B04.md#k-191
[K-192]: ../befunde/B05.md#k-192
[K-193]: ../befunde/B07.md#k-193
[K-194]: ../befunde/B07.md#k-194
[K-195]: ../befunde/B07.md#k-195
[K-200]: ../befunde/B11.md#k-200
[K-202]: ../befunde/B12.md#k-202
[K-203]: ../befunde/B13.md#k-203
[K-204]: ../befunde/B14.md#k-204
[K-206]: ../befunde/B18.md#k-206
[K-208]: ../befunde/B18.md#k-208
[K-209]: ../befunde/B19.md#k-209
[K-211]: ../befunde/B01.md#k-211
[K-212]: ../befunde/B03.md#k-212
[K-213]: ../befunde/B04.md#k-213
[K-214]: ../befunde/B05.md#k-214
[K-215]: ../befunde/B06.md#k-215
[K-216]: ../befunde/B06.md#k-216
[K-217]: ../befunde/B06.md#k-217
[K-218]: ../befunde/B07.md#k-218
[K-219]: ../befunde/B07.md#k-219
[K-220]: ../befunde/B08.md#k-220
[K-221]: ../befunde/B10.md#k-221
[K-222]: ../befunde/B10.md#k-222
[K-223]: ../befunde/B10.md#k-223
[K-229]: ../befunde/B14.md#k-229
[K-234]: ../befunde/B20.md#k-234
[K-236]: ../befunde/B20.md#k-236
[K-237]: ../befunde/B20.md#k-237
[K-240]: ../befunde/B06.md#k-240
[K-241]: ../befunde/B06.md#k-241
[K-242]: ../befunde/B07.md#k-242
[K-243]: ../befunde/B07.md#k-243
[K-244]: ../befunde/B07.md#k-244
[K-245]: ../befunde/B07.md#k-245
[K-246]: ../befunde/B11.md#k-246
[K-251]: ../befunde/B20.md#k-251
[K-263]: ../befunde/B20.md#k-263
[K-270]: ../befunde/B20.md#k-270
[K-273]: ../befunde/B02.md#k-273
[K-274]: ../befunde/B03.md#k-274
[K-275]: ../befunde/B03.md#k-275
[K-276]: ../befunde/B03.md#k-276
[K-277]: ../befunde/B04.md#k-277
[K-278]: ../befunde/B05.md#k-278
[K-279]: ../befunde/B07.md#k-279
[K-280]: ../befunde/B08.md#k-280
[K-281]: ../befunde/B08.md#k-281
[K-282]: ../befunde/B08.md#k-282
[K-283]: ../befunde/B10.md#k-283
[K-284]: ../befunde/B10.md#k-284
[K-287]: ../befunde/B12.md#k-287
[K-289]: ../befunde/B14.md#k-289
[K-292]: ../befunde/B15.md#k-292
[K-294]: ../befunde/B01.md#k-294
[K-295]: ../befunde/B03.md#k-295
[K-296]: ../befunde/B07.md#k-296
[K-297]: ../befunde/B07.md#k-297
[K-298]: ../befunde/B10.md#k-298
[K-299]: ../befunde/B14.md#k-299
[K-303]: ../befunde/B20.md#k-303
[K-304]: ../befunde/B01.md#k-304
[K-305]: ../befunde/B01.md#k-305
[K-306]: ../befunde/B03.md#k-306
[K-307]: ../befunde/B17.md#k-307
[K-308]: ../befunde/B01.md#k-308
[K-309]: ../befunde/B05.md#k-309
[K-310]: ../befunde/B01.md#k-310
[K-311]: ../befunde/B01.md#k-311
[K-312]: ../befunde/B01.md#k-312
[K-313]: ../befunde/B01.md#k-313
[K-314]: ../befunde/B01.md#k-314
[K-315]: ../befunde/B01.md#k-315
[K-316]: ../befunde/B01.md#k-316
[K-317]: ../befunde/B01.md#k-317
[K-318]: ../befunde/B01.md#k-318
[K-319]: ../befunde/B03.md#k-319
[K-320]: ../befunde/B06.md#k-320
[K-323]: ../befunde/B14.md#k-323
[K-326]: ../befunde/B19.md#k-326
