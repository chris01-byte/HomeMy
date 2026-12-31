# Arbeitsprotokoll Rev A5

Auftrag: [AENDERUNGSLISTE_A5.md](AENDERUNGSLISTE_A5.md). Eine fehlende oder abgebrochene Prüfung gilt als nicht bestanden. Ausgangsstand: Rev A4, PCB-SHA-256 `5f4d1eb54e787b1653cd3b9bd025a91125cf90acd358fdd211131f77b0ab93df`.

## Schritt 1 – Schaltplan (2026-12-27)

- 53 neue Teile (seit Schritt 4: 55) und drei Messpunkte auf den Blättern `13_a5_schalter` und `14_a5_freigabe`; acht Anschlüsse umgehängt oder erstmals angeschlossen: `J7`.1, `J8`.1, `U65`.8 bis .10, ESP32 IO46, IO3 und IO20.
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

- Zweites Via an 46 von 50 Stellen der neuen Freigabe-, Gate- und Messleitungen. Ohne Platz blieben vier: `DRIVE_KELVIN_N` (226,3 | 87,2), `DRIVE_PERMIT_IN` (200,3 | 210,0), `MOTION_ARMED` (189,8 | 213,1) und 3,3 V an `U602`. Reißt eines der drei letzten, bleiben Räder und Lift aus; der bisherige Weg der Freigabe zu `U2` hängt an keinem davon. Reißt das erste, misst der Treiber den Strom falsch; die Messliste prüft diesen Weg stromlos (`R607.2` gegen `TP10`). Die Masse von `U602` hat zwei Wege.
- 59 von 66 neu gesetzten Bezeichnern stehen auf der Platine; ohne Platz blieben `C404`, `C606`, `C612`, `C613`, `C617`, `R628` und `R630`. Maßgeblich zum Bestücken bleibt die Bestückungszeichnung.

## Schritt 4 – Nacharbeit nach dem frischen Blick (2026-12-27)

Eine unabhängige Durchsicht hat Schaltplan und Platine des ersten Standes (PCB-SHA-256 `802ae85b…3cee`) gegen Datenblätter, Rechnung und die Regeln der A4 geprüft. Pinbelegung, Polung, Schwellen, Freigabelogik, Unterspannung, Zeitglieder und Strompfade stimmen. Sechs Punkte und zwei eigene Funde:

| Punkt | Behandlung |
|---|---|
| Kurzschluss am Stecker: Die Schleife aus Stützkondensatoren, Transistor und Freilauf hat gezeichnet 15 nH (gerechnet, ±20 %), der Entwurf nahm 1,5 nH an. Mit `R605` = 10 Ω kämen am Transistor bis 90 V an und am SRC-Anschluss des Treibers −41 V (Grenze −30 V) | `R605` 33 Ω: höchstens 60 V und −25 V. `DRIVE_KELVIN_N` liegt nicht mehr auf In2, damit der Rückweg dort nicht geschlitzt ist. Neue Prüfprogramme `a5_schleife.py` und `a5_kurzschluss.py` |
| 16 neue Vias näher als 0,20 mm an Lötflächen, zwei davon darin | versetzt; keines der neuen Vias liegt mehr näher. `R625` sitzt jetzt am ESP32: Eine Unterbrechung davor liest sich als 0 V |
| `C601`–`C604` sind die ersten Keramikkondensatoren unmittelbar am Motion-Bus: Schließt einer kurz, fallen die Arme | getragen wie bei den Schutzdioden `D60` und `D61` am selben Bus; Bauform mit weichen Anschlüssen, 14 mm Abstand zu `J3`. Beim Einpressen Platine unterstützen ([Montage](MONTAGE.md)) |
| Entladung des offenen Zweigs zu langsam für „nach 2 s unter 15 V“ | zweiter Entladewiderstand `R631`, zusammen 11 kΩ. Die Firmware verlangt keine feste Zeit mehr, sondern alle 2 s mindestens 0,4 V weniger; das schaffen die Widerstände allein bis 5,6 mF |
| Lastabwurf der Arme von 60 A auf 0 bei 14 A im Zweig kann den Schalter auslösen | bleibt: `R610` größer hieße mehr Belastung beim Einschalten auf einen Kurzschluss. Bei 30 A löst er in keinem Fall aus. Eingangskapazität des Lift-Wandlers messen |
| Prüfstand Stufe 7 speist über `J7`, dort liegt jetzt der Schalter dazwischen | Einspeisung an `J3` und `J4`, Anleitung geändert |
| *eigener Fund:* Der Spannungsteiler des Zweigs hatte nur einen Widerstand oben; ein Schluss darin legte 42 V an `U65` und den ESP32 | `R630` in Reihe wie an den beiden anderen Bussen; die Firmware rechnete schon mit diesem Teiler |
| *eigener Fund:* `C605` lag weit vom Freilauf | sitzt jetzt an `D601` |

## Prüfungen

Aufbau mit `werkzeuge/a5_bauen.sh`, PCB-SHA-256 `cd1a3af27a23c3551c8bc8f2a9ddb903db6e9a16decf5bf2cf39f627a7fd8993`:

| Prüfung | Ergebnis | Bericht unter `reports/2026-12-27-a5-nacharbeit-…` |
|---|---|---|
| ERC, DRC mit und ohne Neufüllen, offene Verbindungen, Schaltplanabgleich | je 0 | `pruefung.json` |
| Netzliste und Bauteillagen gegen A4 | 58 neue Teile, keine unbeabsichtigte Abweichung | `netzvergleich.json` |
| Bezugsmasse, Kühlflächen, Kupferinseln | keine Fehler | `masse.json` |
| Engstellen | keine Brücke unter 1 mm zwischen großen Flächen | `engstellen.json` |
| Stromverteilung des Hauptpfads bei 50 A | 4,78 W (A4: 4,74 W) | `stromverteilung.json` |
| Kleine Abgänge, alle zugleich, Zweig mit 16,5 A | höchstens 19,5 K, erlaubt 20 K | `waerme.json` |
| Hauptpfad 50 A, alle Abgänge und neuer Schalter zugleich, eingebaut, 40 °C | höchstens 113 °C an `RSH1` (A4 ohne Abgänge 111 °C); `Q601` 102 °C, `RSH3` 104 °C | dieselbe Datei |
| Stromschleifen des gezeichneten Kupfers | Abschaltschleife 15 nH; Kontrollrechnung mit zwei Platten stimmt | `schleife.json` |
| Kurzschluss am Stecker, 96 Fälle | höchstens 780 A (Grenze 1300 A), 60 V (100 V), Treiber −25 V (−30 V), 15 mJ; die Gegenprobe mit 10 Ω fällt durch | `kurzschluss.json` |

Rechenwerte, keine Messungen. Die Berichte `pruefung`, `netzvergleich`, `masse`, `engstellen`, `stromverteilung` und `waerme` ohne `nacharbeit` im Namen gehören zum ersten Stand.

**Arme bei einem Kurzschluss im Kabel der Räder oder des Lifts:** Der Motion-Schalter sieht mehr als seine Schwelle für höchstens 1,8 µs ab 50 cm Kabel, 2,6 µs bei 20 cm und 3,0 µs am Stecker. Er schaltet nach 2,7 bis 5 µs; die untere Zahl ist gerechnet, TI sichert keine zu. Ab etwa 50 cm behalten die Arme also ihren Strom, näher am Stecker nicht sicher.

## Schritt 5 – Fertigungsdaten und Unterlagen (2026-12-27)

- Fertigungsdaten, Stückliste, Bestelltexte, Bestückungszeichnung, Lochbild und Messliste mit `werkzeuge/a5_unterlagen.py`; Gegenprüfung mit gerbv ohne Abweichung: `reports/2026-12-27-a5-gerber-gegenpruefung.json`.
- Messliste: 153 Widerstände, 17 Diodentests, 79 Messkontakte. Alle neuen Lötbrücken zwischen Nachbarn am neuen Schalter werden stromlos gefunden.
- Montage, Prüfstand, Wartung, Bedienung, Gesamtübersicht und V0-Rechnungen sind von A4 hierher umgezogen und angepasst; die neuen Schritte 8.17 bis 8.21 sind mit der nachgebildeten PMU durchgespielt.

## Schritt 6 – Abgang für Rechner und L2 auf 130 W (2026-12-31)

Vorgabe des Projektinhabers: Der 12-V-Zweig soll 120 bis 130 W liefern, weil neben dem Rechner jetzt der L2 daran hängt. Die alte Grenze von rund 75 W kam aus dem Budget von 65 W am Akku (PC-002) und steckte in einem Widerstand. Kennung A5-07 in der [Änderungsliste](AENDERUNGSLISTE_A5.md).

**Rechnung:** 18 kΩ / 3,09 kΩ = 5,83 A, mit den Toleranzen des Bausteins (±7 %) und des Widerstands 5,36 bis 6,30 A. Mit 87 % Wirkungsgrad kommen am Wandler sicher an: 131 W bei 28 V am Eingang, 147 W bei 31,5 V, 168 W bei 36 V. TI erlaubt 3 bis 30 kΩ und 6 A Dauerstrom.

**Fund beim Nachrechnen:** Die Wärmerechnung führte `U3` bisher nicht als Wärmequelle. Mit dem höheren Strom und den alten sechs Bohrungen kam sie auf über 125 °C. Seit 16 Bohrungen in der Kühlfläche sitzen, sind es 64 K über der Umgebung.

**Fund beim Bauen:** Eine zweite Zeile im Schritt 1 leerte die Liste der neuen Werte wieder, und der Netzvergleich las dieselbe leere Liste. Aufgefallen ist es an der Messliste. Der Netzvergleich liest die Werte jetzt zusätzlich in der Platinendatei und meldet eine leere Liste als Fehler.

Neu gebaut mit `werkzeuge/a5_bauen.sh`, PCB-SHA-256 `ba19af5896c03cff4fdd8e0d45fdc7a1bdaf66b9b4c5467563e9b95038b64b6a`:

| Prüfung | Ergebnis | Bericht unter `reports/2026-12-31-a5-130w-…` |
|---|---|---|
| ERC, DRC mit und ohne Neufüllen, offene Verbindungen, Schaltplanabgleich | je 0 | `pruefung.json` |
| Netzliste, Werte und Bauteillagen gegen A4 | 58 neue Teile, `R40` geändert, keine unbeabsichtigte Abweichung | `netzvergleich.json` |
| Bezugsmasse, Engstellen | keine Fehler, keine Brücke unter 1 mm zwischen großen Flächen | `masse.json`, `engstellen.json` |
| Abgänge, alle zugleich, `U3` mit 6,25 A | höchstens 19,7 K, erlaubt 20 K; der Abgang selbst 9,4 K | `waerme.json` |
| Alles zugleich, eingebaut, 40 °C, `U3` dauernd mit 4,8 A | höchstens 115 °C an `RSH1`, `U3` 104 °C, erlaubt 125 °C | dieselbe Datei |
| Hauptpfad, Schleife und Kurzschluss am Schalter für Räder und Lift | wie Schritt 4, keine Fehler | `stromverteilung.json`, `schleife.json`, `kurzschluss.json` |
| Fertigungsdaten mit gerbv, Messliste | ohne Abweichung | `gerber-gegenpruefung.json`, `messliste.json` |

Rechenwerte, keine Messungen; den Nachweis bringen die Schritte 6.1, 6.4 und 6.9 der Prüfstand-Anleitung. Dieser Schritt ist noch nicht von einer zweiten Stelle durchgesehen. Rückfallweg: Commit `88e0525`.

## Offen

- Beim ersten Kurzschlussversuch mit begrenzter Energie die Spannung zwischen `C608`.2 und Masse am Treiber messen, nicht an `TP47`.
- Was schon für A4 offen war: Prüfung durch eine Fachperson, Messungen am Prüfstand, neue Abfrage aller Bestellnummern.
