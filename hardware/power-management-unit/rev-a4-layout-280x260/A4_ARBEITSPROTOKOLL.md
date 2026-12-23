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

## Schritt 2 – Leistungsteil der Leiterplatte (gezeichnet 2026-12-23)

Werkzeug: `werkzeuge/a4_schritt2_leistung.py`. Bis zum Abschluss von Schritt 4 wird auf Arbeitskopien gezeichnet; die Leiterplatte im Ordner `kicad/` ist noch der Stand von A3 und passt so lange nicht zum Schaltplan.

- Neue und geänderte Teile um `U1`, `U2`, `U3`/`U4`, `D1`/`D2`, Chopper, Randschiene; Regeln für 42 V nach `werkzeuge/a4_hv_regel.py`.

## Schritt 3 – Steuerteil der Leiterplatte (gezeichnet 2026-12-23)

Werkzeug: `werkzeuge/a4_schritt3_steuerung.py`; gesuchte Wege stehen in `werkzeuge/a4_wege.json` und werden vor jeder Wiederverwendung auf Abstand geprüft.

- `J20` und `J22` mit Schraubflansch am unteren Rand, Schutzdioden am Stift; Freigabekette mit Ableitwiderständen am Empfänger, RC-Gliedern an `U27` und `U23`; Filterkondensatoren, EN-Beschaltung und Fühlerwiderstände unmittelbar am ESP32; CAN-Masse und Schirm je Stecker am unteren Rand.
- Sieben Kondensatoren am ESP32 und an den Speichern in 0603 statt 0805 (`C248`, `C250`, `C252`, `C253`, `C510` bis `C512`, dazu `C507`, `C509`), damit sie an die Pins passen.
- 3,3 V: `CAN_TX` liegt auf In2 neben `CAN_RX`, die 3,3-V-Fläche des ESP32 überlappt die Hauptfläche um 2 mm, je zweites Via an `U27`, `U51` und `U12`.
- Prüfung auf der Arbeitskopie (volle DRC mit Neufüllung): keine Kurzschlüsse, Abstandsfehler oder offenen Verbindungen; offen sind eine Engstellenmeldung an `U4` und der Aufdruck (Schritt 4).
