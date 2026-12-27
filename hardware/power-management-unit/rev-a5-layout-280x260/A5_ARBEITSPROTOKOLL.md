# Arbeitsprotokoll Rev A5

Auftrag: [AENDERUNGSLISTE_A5.md](AENDERUNGSLISTE_A5.md). Eine fehlende oder abgebrochene Prüfung gilt als nicht bestanden. Ausgangsstand: Rev A4, PCB-SHA-256 `5f4d1eb54e787b1653cd3b9bd025a91125cf90acd358fdd211131f77b0ab93df`.

## Schritt 1 – Schaltplan (2026-12-27)

- 53 neue Teile und drei Messpunkte auf den Blättern `13_a5_schalter` und `14_a5_freigabe`; acht Anschlüsse umgehängt oder erstmals angeschlossen: `J7`.1, `J8`.1, `U65`.8 bis .10, ESP32 IO46, IO3 und IO20.
- Neue ERC-Quelle `#PWR013` (DRIVE_VS), weil der Versorgungspin von `U601` hinter 100 Ω liegt wie bei `U1`. Keine Regel wurde abgeschwächt.
- Netzliste gegen A4 ohne Abweichung von den Listen: `reports/2026-12-27-a5-netzvergleich.json`.

## Schritt 2 – Leiterplatte (2026-12-27)

- Der Schalter liegt im Streifen zwischen Motion-Schalter und Rückleitung des linken Arms (x 213 bis 235, y 36 bis 101 mm), die Freigabe über dem Steuerteil bei x 212, y 200, der Spannungsteiler neben `J7`, damit 42 V dort bleiben. Alle 534 Bauformen der A4 stehen an ihrem Ort; auch das prüft der Netzvergleich.
- **Erster Stand zu warm:** Mit dem Zweig nur auf der Oberseite des rechten Randes und `J12` nur auf der Unterseite kamen die kleinen Abgänge auf 28,4 K, erlaubt sind 20 K. Abhilfe: Zweig auch auf In1 und In2, Randschiene zu `J12` ab `J7` breit. Danach 19,5 K. Auf In1 lag dort nur die Bezugsfläche von LOGIC_GND; die Minusfläche auf In2 bleibt neben dem Streifen bis zu `D601`, `R601` und `C605`.
- Drei Leitungen vom Treiber zum Steuerteil laufen auf In1 unter der Rückleitung des linken Arms, kreuzen die Rückleitung des Lifts auf der Unterseite und laufen dann neben der Freigabeleitung des Motion-Schalters.

Benannte Ausnahmen, alle nach dem Muster von A4 und in `werkzeuge/a5_hv_regel.py`:

| Stelle | Ausnahme | Grund |
|---|---|---|
| `U601` | 0,2 mm zwischen eigenen Anschlüssen und den Bahnen im Gehäuseumriss | gleiches Gehäuse wie `U2`, Raster 0,5 mm; `U2` hat dieselbe Ausnahme |
| `U602` | weniger als 0,5 mm zwischen den eigenen Lötflächen für Freigabe und 3,3 V | gleiches Gehäuse wie `U54`; `U54` hat dieselbe Ausnahme |
| Bezugsmasse an `U601` und elf kleinen Teilen | Bahnen und Vias schmaler als 1 mm in der Gruppe `BATT_N_BEZUG` | nur Bezugs- und Signalströme; welche Lötflächen daran hängen dürfen, prüft `werkzeuge/a5_masse.py` |

## Schritt 3 – Abschluss (2026-12-27)

- Zweites Via an 52 von 57 Stellen der neuen Freigabe-, Gate- und Messleitungen. Ohne Platz blieben fünf: `DRIVE_PERMIT_IN` (200,3 | 210,0), `MOTION_ARMED` zu `R620` (drei Stellen) und 3,3 V an `U602`. Reißt eines davon, bleiben Räder und Lift aus; der bisherige Weg der Freigabe zu `U2` hängt an keinem davon. Die Masse von `U602` hat einen zweiten Weg über das Via von `R619`.
- 58 von 65 neu gesetzten Bezeichnern stehen auf der Platine; ohne Platz blieben `C404`, `C606`, `C612`, `C613`, `C617`, `R620` und `R628`. Maßgeblich zum Bestücken bleibt die Bestückungszeichnung.

## Prüfungen

Aufbau mit `werkzeuge/a5_bauen.sh`, PCB-SHA-256 `802ae85bb88b5f0814403d0885bd333e45f9156a0b4df9f1773780ef21733cee`:

| Prüfung | Ergebnis | Bericht unter `reports/` |
|---|---|---|
| ERC, DRC mit und ohne Neufüllen, offene Verbindungen, Schaltplanabgleich | je 0 | `2026-12-27-a5-pruefung.json` |
| Netzliste und Bauteillagen gegen A4 | keine unbeabsichtigte Abweichung | `2026-12-27-a5-netzvergleich.json` |
| Bezugsmasse, Kühlflächen, Kupferinseln | keine Fehler | `2026-12-27-a5-masse.json` |
| Engstellen | keine Brücke unter 1 mm zwischen großen Flächen | `2026-12-27-a5-engstellen.json` |
| Stromverteilung des Hauptpfads bei 50 A | 4,79 W (A4: 4,74 W) | `2026-12-27-a5-stromverteilung.json` |
| Kleine Abgänge, alle zugleich, Zweig mit 16,5 A | höchstens 19,5 K, erlaubt 20 K | `2026-12-27-a5-waerme.json` |
| Hauptpfad 50 A, alle Abgänge und neuer Schalter zugleich, eingebaut, 40 °C | höchstens 113 °C an `RSH1` (A4 ohne Abgänge 111 °C); `Q601` 102 °C, `RSH3` 104 °C | dieselbe Datei |

Rechenwerte, keine Messungen.

**Abgleich mit der Rechnung des Entwurfs:** Sie nimmt für einen Schluss am Stecker 7 mΩ und 40 bis 160 nH in der Platine an. Gezeichnet sind vom Motion-Bus bis `J7` 2,6 mΩ, zurück über `NT3` 4,1 mΩ, dazu überschlägig 65 nH aus Länge, Breite und Lagenabstand. Die Rechnung bleibt gültig.

## Offen

- Ein frischer Blick auf den geänderten Teil.
- Firmware, Vertrag und Dienst für den neuen Schalter; Fertigungsdaten, Stücklisten, Messliste und Anleitungen für A5.
- Was schon für A4 offen war: Prüfung durch eine Fachperson, Messungen am Prüfstand, neue Abfrage aller Bestellnummern.
