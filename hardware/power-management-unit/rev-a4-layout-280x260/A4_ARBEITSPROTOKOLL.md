# Arbeitsprotokoll Rev A4

Auftrag: [AENDERUNGSLISTE_A4.md](AENDERUNGSLISTE_A4.md). Jeder Schritt nennt: was geändert wurde, das Prüfergebnis und was offen bleibt. Eine fehlende oder abgebrochene Prüfung gilt als nicht bestanden.

## Schritt 0 – Arbeitsordner (2026-12-23)

- `kicad/` beginnt als unveränderte Kopie von `../rev-a3-layout-280x260/kicad/`.
- Ausgangsprüfung: ERC 0, DRC 0, offene Verbindungen 0, Parität 0, auch ohne Neufüllen. PCB-SHA-256 `3082e9aa4ce4a93a652d83b3fbe6c230f83f38a0e68d489a1941943b575db952` (gleich A3).

## Schritt 1 – Schaltplan (2026-12-23)

Werkzeug: `werkzeuge/a4_schritt1_schaltplan.py` (Listen `WERTE`, `LEISTUNG`, `STEUERUNG`, `UMHAENGEN` sind die maßgebliche Aufstellung).

- 59 neue Teile auf den Blättern `11_a4_leistung` und `12_a4_steuerung`, darunter sechs Messpunkte; `D64` und `R219` entfallen; 135 vorhandene Teile mit neuem Wert oder neuer Bestellnummer; 37 Pins umgehängt.
- Neue ERC-Quellen `#PWR011` (MAIN_VS) und `#PWR012` (CHOP_IN), weil die Versorgungspins von U1 und U30 jetzt hinter einem Widerstand und einer Diode liegen. Keine Regel wurde abgeschwächt.
- Prüfung: ERC 0 Meldungen auf 19 Blättern. Netzlistenvergleich gegen A3 ohne Abweichung von den Listen: `reports/a4_schritt1_netzvergleich.json`.
- Bestellnummern: Stand der Netzrecherche 2026-12-23. Vor einer Bestellung sind alle Nummern und Bestände neu abzufragen.

## Schritt 2 – Leistungsteil der Leiterplatte (2026-12-23)

Werkzeug: `werkzeuge/a4_schritt2_leistung.py`. Neue und geänderte Teile um `U1`, `U2`, `U3`/`U4`, `D1`/`D2`, Chopper und Randschiene; Regeln für 42 V nach `werkzeuge/a4_hv_regel.py`.

## Schritt 3 – Steuerteil der Leiterplatte (2026-12-23)

Werkzeug: `werkzeuge/a4_schritt3_steuerung.py`; gesuchte Wege stehen in `werkzeuge/a4_wege.json` und werden vor jeder Wiederverwendung auf Abstand geprüft.

- `J20` und `J22` mit Schraubflansch am unteren Rand, Schutzdioden am Stift; Freigabekette mit Ableitwiderständen am Empfänger, RC-Gliedern an `U27` und `U23`; Filterkondensatoren, EN-Beschaltung und Fühlerwiderstände unmittelbar am ESP32; CAN-Masse und Schirm je Stecker am unteren Rand.
- Neun Kondensatoren in 0603 statt 0805 (`C248`, `C250`, `C252`, `C253`, `C507`, `C509` bis `C512`), damit sie an die Pins passen.
- 3,3 V: `CAN_TX` liegt auf In2 neben `CAN_RX`, die 3,3-V-Fläche des ESP32 überlappt die Hauptfläche um 2 mm, je zweites Via an `U27`, `U51` und `U12`.

## Schritt 4 – Abschluss der Leiterplatte (2026-12-23)

Werkzeug: `werkzeuge/a4_schritt4_abschluss.py`.

- 13 Messpunkte versetzt. Alle Messpunkte halten mindestens 2,0 mm von Rand zu Rand zu fremden Lötflächen, 39 von 46 mindestens 3 mm. Darunter liegen TP11 (2,55), TP20 (2,35), TP24 (2,55), TP35 (2,35), TP44 (2,05), TP45 (2,41) und TP46 (2,08).
- Kupferfreie Ringe von 3,8 mm (`H9`: 4,1 mm) ab Lochmitte auf Ober- und Unterseite.
- 97 Vias mindestens 0,20 mm neben die Lötflächen gerückt. Zwei passen nicht: `U1` Pin 22 (0,16 mm) und `C4` Pin 2 (0,19 mm). Die je sechs Vias in den Kühlflächen von `U3` und `U4` bleiben und sind zu verschließen.
- Zweites Via an 133 von 147 Stellen der Freigabe-, Watchdog- und Weckkette. Ohne Platz blieben 14 Stellen; an den Freigabeleitungen darunter sorgt der Ableitwiderstand am Empfänger für „aus“.
- 18 kleine Bauteile hängen nur noch über eine 0,5 mm breite Bahn an großen Leistungsflächen. KiCad-Wärmefallen gehen dort nicht, weil die Flächen mindestens 1 mm breite Anschlüsse verlangen.
- Neue benannte Ausnahmen von der 1-mm-Regel, einzeln mit Grund in `werkzeuge/a4_hv_regel.py`: `C6`, `C406`, `C506`, `R33`, die 17 schmal angebundenen Lötflächen, Pin 8 und Kühlfläche von `U3` und `U4`. Es sind nur Steuer- und Messströme unter 10 mA; der Strom der Kühlflächen läuft über deren eigene Vias.

## Schritt 5 – Bestückungsdruck (2026-12-23)

Werkzeug: `werkzeuge/a4_schritt5_aufdruck.py`. Linien 0,15 mm, Texte mindestens 1,0 mm hoch; Funktion, Spannung und Polung an allen Steckern, Schraubseite an `J1` bis `J6`, Warnhinweise, Kurznamen an allen Messpunkten. 440 von 446 Bezeichnern stehen auf der Platine; ohne Platz blieben `C205`, `C239`, `C405`, `D403`, `R324` und `R403`, 27 weitere stehen näher an einem Nachbarbauteil. Maßgeblich zum Bestücken bleibt die Bestückungszeichnung.

## Prüfstand nach Schritt 5 (erster Aufbau, inzwischen ersetzt)

Neuaufbau mit `werkzeuge/a4_bauen.sh` aus dem unveränderten Stand A3, PCB-SHA-256 `4d08fa5039b07355002707d9f8cc8eb35dd59a6e2cec99865dc850266a1b66d5`:

| Prüfung | Ergebnis | Bericht |
|---|---|---|
| ERC, DRC mit und ohne Neufüllen, offene Verbindungen, Schaltplanabgleich | je 0 | `reports/2026-12-23-a4-pruefung.json` |
| Netzliste gegen A3 | keine unbeabsichtigte Abweichung | `reports/a4_schritt1_netzvergleich.json` |
| Bezugsmasse, Kühlflächen, Kupferinseln | keine Fehler | `reports/2026-12-23-a4-masse.json` |
| Stromverteilung bei 50 A | 4,73 W Kupferverlust (A3: 4,69 W) | `reports/2026-12-23-a4-stromverteilung.json` |
| Engstellen | keine Brücke unter 1 mm zwischen großen Flächen | `reports/2026-12-23-a4-engstellen.json` |
| Erwärmung bei 50 A dauernd | höchstens 50 K offen, 70 K eingebaut, jeweils an `RSH1` (Rechnung) | `reports/2026-12-23-a4-erwaermung.json` |

## Schritt 6 – Nachprüfung der geänderten Bereiche und Nacharbeit (2026-12-23)

Vier voneinander unabhängige KI-Prüfläufe haben den ersten Aufbau gelesen: Leistungsteil, Steuerteil mit Stopp- und Weckkette, Fertigung mit Aufdruck und Bestellnummern, Abgleich mit den offenen Punkten. Ihre Punkte sind in die Schrittskripte eingearbeitet; danach wurde die Platine neu aus A3 aufgebaut. Der Text der Schritte 1 bis 5 oben beschreibt den ersten Aufbau.

Schaltplan:

- Sechs weitere Widerstände: `R533` (470 Ω in TX am Dienststecker), `R534` und `R538` (je 1 kΩ im Wecksignal vor `U50` und `U54`), `R535` (100 kΩ an EN), `R536` (220 kΩ an der Rücklesung der Freigabe), `R537` (33 kΩ am Setzeingang von `U23`).
- `R230` 47 kΩ: Mit 10 kΩ hätte eine Lötbrücke zwischen Pin 3 und 4 von `U2` den Motion-Schalter mit 1,5 V am Eingang eingeschaltet gehalten; jetzt bleiben 0,53 V, sicher aus ist er unter 0,8 V.
- `R202` 178 kΩ, `R246` 1 kΩ; weiche Anschlüsse auch bei `C202`, `C237`, `C242`, `C502` bis `C504`; `C306` und `J21` mit laufender Nummer; Wertfeld der großen Schutzdioden berichtigt (1 kA, 8/20 µs).

Leiterplatte:

- `J20` und `J22`: Front jetzt bündig mit dem Rand (vorher 0,6 mm dahinter), damit der Gegenstecker ganz einrastet; Schraublöcher 2,4 mm mit kupferfreier Umgebung; Masse mit Wärmefalle.
- Freigabe `MOTION_GATE_EN`: mindestens 0,5 mm zu dauernd hohen Leitungen auf allen Lagen, als eigene Regel; ausgenommen sind nur die Lötflächen von `U54` untereinander (0,35 mm).
- Zweites Via an 216 von 233 Stellen, jetzt auch an Gate-, Mess- und Chopperleitungen; Mittenabstand mindestens 0,8 mm. Zwölf von vierzehn Masseanschlüssen der Logikbausteine haben zwei Vias.
- 3,3-V-Fläche des ESP32: Die Flächen auf In2 stießen nur aneinander; jetzt verbindet sie eine 2 mm breite Bahn. (Die Angabe „überlappt um 2 mm“ in Schritt 3 war falsch.)
- Masse von `C506` führt auf kurzem Weg zu Pin 6 von `U2`; Meldeleitung und Fühlerleitung laufen mit Abstand an `C501` vorbei; `C206` steht 1,0 mm neben `C241`; Schirmkupfer hält 0,5 mm; Netzbrücken `NT1` bis `NT8` überlappen 0,1 mm; Fühlersignal läuft zuerst über `D402`.
- `TP44` bis `TP46` stehen jetzt mehr als 3 mm neben fremden Lötflächen. Darunter bleiben nur `TP11`, `TP24` (je 2,55 mm), `TP20` und `TP35` (je 2,35 mm).
- Aufdruck: Zeichen genau über den Stiften von `J20` und `J22`, Punkt und „1“ an `D1`, `D2`, `D501`, `D502`, eindeutige Messpunktnamen, Schriftfeld A4. 15 Bezeichner sind weggelassen, weil sie sich als Name des Nachbarteils gelesen hätten.
- Angaben für den Fertiger in der Platinendatei: Einpresslöcher gekennzeichnet, Oberfläche chemisch Zinn.

Berichtigung zu Schritt 4: An den Stellen ohne zweites Via führt ein Riss nicht überall zu „aus“. An `MOTION_FLT_U2`, `MOTION_FLT_N` und `MAIN_FAULT_N` würde eine Fehlermeldung unbemerkt ausbleiben; diese Meldewege sind bei der Inbetriebnahme je einmal auszulösen.

Bekannte Einschränkung: Die RC-Glieder an `U27` Pin 6, `U23` Pin 7 und `U29` Pin 6 geben langsamere Flanken, als die Hersteller für diese Logikreihe empfehlen. Es sind Pegeleingänge ohne Takt; am Prototyp sind 3,3 V und `MOTION_CLEAR_F` beim Löschen aufzunehmen.

## Prüfstand nach Schritt 6

Neuaufbau mit `werkzeuge/a4_bauen.sh` aus dem unveränderten Stand A3, PCB-SHA-256 `cf25fb6167a6a6d9ed722c255d6fda9d03e10bc4d0ec30f0523095a61536729b`:

| Prüfung | Ergebnis | Bericht |
|---|---|---|
| ERC, DRC mit und ohne Neufüllen, offene Verbindungen, Schaltplanabgleich | je 0 | `reports/2026-12-23-a4-nacharbeit-pruefung.json` |
| Netzliste gegen A3 | 521 statt 458 Bauteile, 65 neu, 2 entfallen, 140 mit neuem Wert oder neuer Nummer, 40 Pins umgehängt, 298 statt 274 Netze; keine unbeabsichtigte Abweichung | `reports/2026-12-23-a4-nacharbeit-netzvergleich.json` |
| Bezugsmasse, Kühlflächen, Kupferinseln | keine Fehler | `reports/2026-12-23-a4-nacharbeit-masse.json` |
| Stromverteilung bei 50 A | 4,74 W Kupferverlust (A3: 4,69 W) | `reports/2026-12-23-a4-nacharbeit-stromverteilung.json` |
| Engstellen | keine Brücke unter 1 mm zwischen großen Flächen | `reports/2026-12-23-a4-nacharbeit-engstellen.json` |
| Erwärmung bei 50 A dauernd | höchstens 50 K offen, 71 K eingebaut, jeweils an `RSH1` (Rechnung) | `reports/2026-12-23-a4-nacharbeit-erwaermung.json` |

Offen zu diesem Stand: Prüfung durch eine Fachperson. Nichts davon ist an einer gebauten Platine gemessen.

## Schritt 7 – C204 auf 2,2 µF (2026-12-24)

Entscheidung des Projektinhabers: Bei gehaltenem Taster soll der Roboter die Arme ablegen, bevor die Hardware trennt. `U16` trennt nach 6,4 s je µF an `C204`:

| `C204` | früheste | typisch | späteste Zeit (0 bis 60 °C) |
|---|---|---|---|
| 1 µF (bisher) | 4,0 s | 6,5 s | 10,6 s |
| 2,2 µF | 8,8 s | 14,2 s | 23,3 s |

- Bauteil: TDK `C2012X7R1H225K125AE`, 2,2 µF ±10 %, 50 V, X7R, 0805, weiche Anschlüsse; bei mehreren Händlern gelistet (Abfrage 2026-12-24). `C254` bleibt 1 µF.
- Nachteil: Reagiert die Firmware nicht mehr, dauert das harte Ausschalten bis zu 23 s. Die Antriebe sperrt der Hardware-Watchdog in diesem Fall nach höchstens 1,84 s.
- Geändert sind nur Wert, Nummer und Datenblattverweis in Schaltplan, Symbol und Platine (acht Zeilen). Ein vollständiger Neuaufbau mit `werkzeuge/a4_bauen.sh` ergab denselben Schaltplan und dieselbe Platine; dabei weichen drei der 467 Flächenfüllungen um ein bis zwei Randpunkte ab (Rundung). Übernommen ist deshalb das schon geprüfte Kupfer.

PCB-SHA-256 `5f4d1eb54e787b1653cd3b9bd025a91125cf90acd358fdd211131f77b0ab93df`:

| Prüfung | Ergebnis | Bericht |
|---|---|---|
| ERC, DRC mit und ohne Neufüllen, offene Verbindungen, Schaltplanabgleich | je 0 | `reports/2026-12-24-a4-c204-pruefung.json` |
| Netzliste gegen A3 | keine unbeabsichtigte Abweichung | `reports/2026-12-24-a4-c204-netzvergleich.json` |
| Gerber- und Bohrdaten | gegenüber Schritt 6 nur neue Datumszeilen; Gegenprüfung mit gerbv ohne Abweichung | `reports/2026-12-24-a4-c204-gerber-gegenpruefung.json` |

Masse, Stromverteilung, Engstellen und Erwärmung aus Schritt 6 gelten weiter, weil das Kupfer gleich ist.

Die Zeit bei gehaltenem Taster ist am Prototyp zu messen.

## Schritt 8 – Unterlagen für Aufbau und Inbetriebnahme (2026-12-24)

Am Schaltplan und an der Leiterplatte ist nichts geändert, die Prüfsumme aus Schritt 7 gilt weiter.

- **Prüfstand-Anleitung** in elf Stufen, **Messliste**, **Wartung**, **Montage** mit Kabelplan, **Bedienung**, **Gesamtübersicht** und Stromlaufplan als PDF. Die Firmware-Meldungen der Anleitung sind mit dem Firmware-Kern am PC durchgespielt.
- `werkzeuge/a4_messliste.py` rechnet 129 Widerstände, 15 Diodentests und die Sollfenster der Schutzstufen aus Schaltplan und Platine und vergleicht jeden Messkontakt in den Anleitungen mit der Netzliste: `reports/2026-12-24-a4-messliste.json`.
- `werkzeuge/a4_zweignetze.py` rechnet die kleinen Abgänge, für die KiCad keine Mindestbreite kennt: zusammen 3,36 W, höchstens 18,2 K Übertemperatur bei gleichzeitiger Last (Grenze 20 K, eingebaut, 40 °C): `reports/2026-12-24-a4-zweignetze.json`.
- `nachweise/V0_RECHNUNGEN.md` sagt für jede vor der Bestellung verlangte Rechnung, ob sie vorliegt und wo.
- `mechanik/lochbild.csv` und `.svg`: Lochbild für den Träger, gleiche Lochlage wie A3.

## Schritt 9 – Zusatzschutz in den Kabeln (2026-12-24)

Entscheidung des Projektinhabers: Strombegrenzer im LED-Kabel und je eine Schutzdiode am Ausgang der Wandler für Rechner und Lift. Schaltplan und Leiterplatte bleiben, wie sie sind; die Prüfsumme aus Schritt 7 gilt weiter.

- Teile in `manufacturing/A4_EXTERNE_STUECKLISTE.csv`, Schaltung und Einbau in `MONTAGE.md`, Abschnitt 10, Prüfung in den Schritten 6.10 bis 6.12.
- `werkzeuge/a4_wandlerfehler.py` rechnet den durchlegierten Wandler mit Diode (88 Fälle, ngspice): am Rechner höchstens 20,3 V für 0,5 ms, danach höchstens 16,5 V, bis `U3` trennt; an den Liftmotoren 28 bis 34 V, bis der Motion-Schalter trennt. Bericht: `reports/2026-12-24-a4-wandlerfehler.json`. Drossel und Kondensatoren der Wandler sind angenommen.
- Die Firmware dimmt lange oder helle LED-Streifen auf rund 1 A, damit der Begrenzer im Betrieb nicht auslöst.

## Schritt 10 – Getrennter Lift-Wandler (2026-12-26)

Entscheidung des Projektinhabers nach seiner Messung: Victron Orion-Tr 48/24-5A statt des vorhandenen Wandlers, die Schutzdiode am Lift aus Schritt 9 entfällt. Schaltplan und Leiterplatte bleiben, wie sie sind. Geändert: Einkaufsliste, `MONTAGE.md` (Abschnitte 7 und 10), Schritte 6.10 und 6.12, `WARTUNG.md`, Anforderungen LIFT-001 bis LIFT-003. Der Teil zum Lift in `a4_wandlerfehler.py` gilt nur noch für den Rückfallweg.

Offen: Prüfung durch eine Fachperson, Zusagen der Hersteller, Bau. Nichts davon ist an einer gebauten Platine gemessen.
