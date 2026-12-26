# Stromlaufplan PMU Rev A3 (Entwurf)

Zwei Fassungen desselben Schaltplans der Platine Rev A3 (280 × 260 mm):

| Datei | Wofür |
|---|---|
| [HomeMy_PMU_RevA3_Stromlaufplan_lesbar.pdf](HomeMy_PMU_RevA3_Stromlaufplan_lesbar.pdf) | **Zum Lesen und Nachvollziehen.** 13 Seiten A3 quer, nach Baugruppen geordnet, Verbindungen als Linien gezeichnet. |
| [HomeMy_PMU_RevA3_Stromlaufplan.pdf](HomeMy_PMU_RevA3_Stromlaufplan.pdf) | Direkter Export aus KiCad 10.0.9 (17 Seiten A2). Verbindungen nur über Netznamen; nur als Referenz. |

Maßgeblich bleibt das KiCad-Projekt `../kicad/`. Die lesbare Fassung ist eine geprüfte Darstellung, keine zweite Quelle: Beim Bauen wird jede gezeichnete Linie und jede Netzfahne gegen die KiCad-Netzliste abgeglichen. Stand 2026-12-18: 458 Bauteile, jedes genau einmal, alle Anschlüsse vollständig, 0 Fehler, 0 Warnungen ([pruefbericht.json](pruefbericht.json)).

**Geprüft sind die Verbindungen, nicht Texte und Werte (Hinweis 2026-12-24).** Falsch beschriftet sind: Seite 6 „Abschalten bei 46,1 V“ (richtig 49,4 V), Seite 1 Bremswiderstände 2 × 10 Ω (richtig 2 × 8,2 Ω), `C6`, `C406` und `C405` mit „3V“ (richtig 6,3 V), Seite 3 Verzögerung durch `R416` und `C401` (richtig `R62`, `R63` und `C401`). Für A4 gilt der Plan in `../../rev-a4-layout-280x260/stromlaufplan/`.

Keine Freigabe: Alle Freigaben in `../release-status.json` sind `false`.

## Seiten der lesbaren Fassung

| Seite | Inhalt | Bauteile | Neu gegenüber A2 |
|---|---|---|---|
| 1 | Übersicht: Blockschaltbild, Inhalt, Lesehilfe | – | – |
| 2 | Batterieeingang und Hauptschalter | 55 | D404, C408–C410 am Systembus; R417 vor dem Freigabeeingang |
| 3 | Motion-Gate | 51 | Einschaltrampe C400/R400, Klemmdiode D415, Filter R416/C401, C406, R418 |
| 4 | Motion-Bus, Abgänge und Bremschopper-Leistungsteil | 27 | Platz für Entladewiderstand R415; keine Schienenkontakte mehr |
| 5 | Bremschopper-Steuerung | 65 | Bereit-Meldung U400, NTC-Schutz R421/D416/D410, Schutz J15 (R414/D408) |
| 6 | eFuses für PC- und 5-V-Wandler | 38 | Schottky-Dioden D405/D406, Fehlermeldung an den ESP32 (R408/R409) |
| 7 | Always-on-Versorgung und Ein/Aus-Taster | 31 | ESD-Diode D407, U17 mit Schwelle 2,93 V |
| 8 | Startfenster, Selbsthaltung und Hauptfehler-Latch | 44 | Takt für U55 über das zweite Gatter von U24, C407 |
| 9 | Motion-Freigabe und Watchdog | 39 | Versorgung und Schutz der Freigabeschleife (R401, D400, D401), Rücklesen R402 |
| 10 | ESP32-S3, 3,3-V-Versorgung und Service | 25 | IO8, IO15, IO47, IO48 belegt; Schutzwiderstände R410–R413; C402, C405 |
| 11 | Messwerte: INA228, Busspannungen, Temperaturen | 42 | Eingang für den Hall-Stromsensor (J24, U401) |
| 12 | CAN, LED-Streifen und 5-V-Eingang | 27 | R419 an der CAN-Masse, ESD-Diode D409 |
| 13 | Sternpunkt und Massen | 14 | Schottky-Paare D411–D414; kein Schienenkontakt mehr |

Entfallen sind die 15 Schienenkontakte BC1–BC15. Neu sind 52 Bauteile; 23 Werte und 26 Anschlüsse haben sich geändert.

## So liest man die lesbare Fassung

- **Linien** sind Verbindungen. Ein **Punkt** markiert eine Abzweigung. Linien, die sich ohne Punkt kreuzen, sind **nicht** verbunden.
- **Dicke rote Linien** führen Hochstrom.
- Eine **Fahne mit Netznamen** verbindet mit allen gleichnamigen Fahnen. Die Zahlen hinter dem Pfeil nennen die Seiten, auf denen das Netz noch vorkommt.
- **Massesymbole und Versorgungspfeile** tragen ihren Netznamen. `BATT_N`, `LOGIC_GND`, `CHOP_GND` und die Minus-Rückleiter sind getrennte Netze; sie treffen sich nur am Sternpunkt (Seite 13).
- **Rotes Kreuz**: Anschluss bewusst offen. **Grau**: Bauteil nicht bestückt.
- Rahmen mit dem Titel „A3: …“ enthalten Schaltungsteile, die in A3 neu sind und über Netzfahnen angeschlossen werden.
- IC-Kästen zeigen Funktion und Pinnummern, nicht die Lage der Pins im Gehäuse.

## Neu bauen

```bash
cd quelle
python3 build.py
```

Braucht `kicad-cli` (Netzlistenexport) und Node mit Playwright (PDF). Der Lauf bricht mit Fehler ab, wenn die Prüfung gegen die Netzliste etwas findet. `python3 build.py --only 3 --out <ordner>` baut eine einzelne Seite zur Vorschau.

Der KiCad-Export entsteht mit:

```bash
kicad-cli sch export pdf -o HomeMy_PMU_RevA3_Stromlaufplan.pdf ../kicad/HomeMy_PMU_RevA.kicad_sch
```

## Weitere Prüfungen des Schaltplans (2026-12-18)

- ERC 0 Meldungen, Abgleich Schaltplan–Platine 0 Abweichungen (`../reports/2026-12-18-regeldatei-engstellen.json`).
- Schaltplan gegen Stückliste `../manufacturing/A3_STUECKLISTE_PLATINE.csv`: Wert, Footprint, Teilenummer und Bestückung stimmen bei allen 408 Teilen überein. Die 50 Bauteile ohne Stücklistenzeile sind 40 Messpunkte und 10 Netzbrücken.
- Alle 17 Blätter tragen im Schriftfeld Rev A3.
