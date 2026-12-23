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

## Prüfstand nach Schritt 5

Neuaufbau mit `werkzeuge/a4_bauen.sh` aus dem unveränderten Stand A3, PCB-SHA-256 `4d08fa5039b07355002707d9f8cc8eb35dd59a6e2cec99865dc850266a1b66d5`:

| Prüfung | Ergebnis | Bericht |
|---|---|---|
| ERC, DRC mit und ohne Neufüllen, offene Verbindungen, Schaltplanabgleich | je 0 | `reports/2026-12-23-a4-pruefung.json` |
| Netzliste gegen A3 | keine unbeabsichtigte Abweichung | `reports/a4_schritt1_netzvergleich.json` |
| Bezugsmasse, Kühlflächen, Kupferinseln | keine Fehler | `reports/2026-12-23-a4-masse.json` |
| Stromverteilung bei 50 A | 4,73 W Kupferverlust (A3: 4,69 W) | `reports/2026-12-23-a4-stromverteilung.json` |
| Engstellen | keine Brücke unter 1 mm zwischen großen Flächen | `reports/2026-12-23-a4-engstellen.json` |
| Erwärmung bei 50 A dauernd | höchstens 50 K offen, 70 K eingebaut, jeweils an `RSH1` (Rechnung) | `reports/2026-12-23-a4-erwaermung.json` |

Offen: unabhängige Nachprüfung der geänderten Bereiche, Fertigungsdaten, Bestückungszeichnung, Firmware. Nichts davon ist an einer gebauten Platine gemessen.
