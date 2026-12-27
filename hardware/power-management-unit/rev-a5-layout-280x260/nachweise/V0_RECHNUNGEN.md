# Rechnungen vor der Bestellung (Prüftor V0): Stand für A5

Stand 2026-12-27. Die zehn Punkte stehen in [`verification-plan.md`](../../verification-plan.md), Abschnitt V0, „Electrical calculations“. Diese Liste sagt nur, was vorliegt und wo. Sie ist keine Freigabe; alle Werte sind gerechnet, keiner ist gemessen.

**Bedeutung:** *liegt vor* = für die Werte der A5 gerechnet (alles, was A5 nicht ändert, für die der A4); *teilweise* = ein Teil gilt noch für einen älteren Stand oder fehlt; *Prüfweg K* = in den Unterlagen des KI-Prüfwegs gerechnet. Prüfer M öffnet diese erst nach Abgabe des eigenen Berichts und rechnet den Punkt bitte selbst.

| Nr. | Rechnung | Stand | Fundstelle |
|---|---|---|---|
| 1 | MOSFETs: Durchlass heiß, Abschalten, Puls, SOA, Wärme | teilweise | Durchlass bei 100 °C und Wärme: `reports/2026-12-27-a5-nacharbeit-waerme.json`. Einschalten gegen die SOA: `ENTSCHEIDUNGEN.md`, E2a und F10; mit `R400` = 4,7 kΩ ist die Rampe gleich lang oder länger. Abschalten von `Q7` bis `Q10` mit 100 Ω am Gate: Prüfweg K |
| 2 | Lastfälle 25, 45, 50, 60, 100/120 A und 150 A für 1 bis 3 s | teilweise | `rev-a/evidence/power/calculated.json` (Durchlass, Shuntpuls); über 105 A trennt der Hauptschalter nach höchstens 0,77 s, 150 A für 3 s kommen auf der Platine nicht vor |
| 3 | Parallele MOSFETs: Gate-Ladung, Schaltzeit, Aufteilung | teilweise | Gate-Ladung: `rev-a/design/POWER_STAGE.md`. Aufteilung im Kupfer: `reports/2026-12-27-a5-nacharbeit-stromverteilung.json`. Streuung der Transistoren: Prüfweg K; Nachweis in V3 |
| 4 | Shunts: Dauer, Puls, Wärme, Messfehler durch Kupfer und Filter | teilweise | Verlust und Puls: `calculated.json`; Wärme: wie Nr. 1; Filter an `U2` in den Fenstern der `MESSLISTE.md`, Abschnitt 4. Fehler durch Kupfer: Prüfweg K; Abgleich in V3 |
| 5 | Ungünstigster Fall aller Schwellen und Teiler | liegt vor | `MESSLISTE.md`, Abschnitt 4 (gerechnet mit `werkzeuge/a5_unterlagen.py messliste`); ADC-Teiler: `FIRMWARE_PLATINENDATEN.md` |
| 6 | Staffelung von Motorgrenzen, Software, `U2`, `U1`, Sicherung, BMS | liegt vor, Sicherung und BMS als Annahme | `GESAMTUEBERSICHT.md`, Abschnitt 4.2 |
| 7 | Ausführbares Zeitglied für `U2` | liegt vor | `C10` = 10 µF Folie; 0,11 bis 0,21 s; `MESSLISTE.md`, `ENTSCHEIDUNGEN.md`, E13 |
| 8 | Grenzen der eFuses, Anlauf, Verhalten nach dem Auslösen | teilweise | Grenzen: `MESSLISTE.md`. Anlauf mit den echten Wandlern: erst nach der Messung in Schritt 6.4 der Prüfstand-Anleitung |
| 9 | Bremschopper: Energie und Leistung der Bank | teilweise | `rev-a/design/CHOPPER_MECHANICS.md` und `rev-a/design/chopper-calculations.json` für 4,1 Ω. Bremsenergie des Roboters: Vorgabe höchstens 8,6 A (BAT-003), Messung in V5 |
| 10 | CAN: Abschluss, Stichleitung, Gleichtakt, ESD, Schirm | teilweise | `MONTAGE.md`, Abschnitt 9, `../rev-a4-layout-280x260/AENDERUNGSLISTE_A4.md` (A4-16, A4-17). Stichleitungen und Gleichtakt hängen vom Kabelbaum ab |
| + | Kleine Abgänge: Kupfer und Wärme | liegt vor | `reports/2026-12-27-a5-nacharbeit-waerme.json`: alle Abgänge zugleich höchstens 19,5 K Übertemperatur (Grenze 20 K), eingebaut bei 40 °C |
| + | Schalter für Räder und Lift: Schwellen, Einschalten gegen die SOA, Kurzschluss, Lastsprünge | liegt vor | [Entwurf](../../reviews/2026-12-27-eigener-schalter-raeder-lift/README.md); Kurzschluss und Lastabwurf mit dem gezeichneten Kupfer: `reports/2026-12-27-a5-nacharbeit-kurzschluss.json` |

**Offen vor der Bestellung:** die Punkte mit *Prüfweg K* in einer eigenen Rechnung der Fachperson bestätigen; die drei Fragen an die Hersteller von `U1`, `U2` und `D1` (Anlauf mit 100 Ω an `VS`, Verhalten der Messeingänge mit Filter, Haltespannung der Schutzdiode) beantworten lassen oder als Risiko des Prototyps annehmen.
