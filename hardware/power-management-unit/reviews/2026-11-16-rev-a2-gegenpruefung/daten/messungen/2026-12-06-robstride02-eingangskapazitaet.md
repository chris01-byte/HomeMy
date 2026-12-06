# Messung: Eingangskapazität RobStride 02 (2026-12-06)

Gemessen vom Projektinhaber an einem RobStride-02-Gelenkantrieb, stromlos und abgesteckt, an den Versorgungsklemmen. Gerät: DER EE DE-5000, Serien-Ersatzschaltung (Cs), automatischer Messbereich. Werte von Fotos des Displays abgelesen; die Fotos sind nicht im Repository (AGENTS.md, Regel 3).

| Frequenz | Cs | D | ESR |
|---|---|---|---|
| 120 Hz | 285,6 µF | 0,048 | (rechnerisch 0,22 Ω) |
| 120 Hz | 285,8 µF | — | 0,2 Ω |
| 1 kHz | 266 µF | 0,248 | (rechnerisch 0,15 Ω) |
| 1 kHz | 266 µF | — | 0,14 Ω |

## Auswertung

- Rechenwert: **286 µF je RobStride 02**, für acht Antriebe 2288 µF.
- D steigt mit der Frequenz, der ESR bleibt etwa gleich (0,14–0,2 Ω): typisch für Aluminium-Elektrolytkondensatoren. Diese verlieren unter 42 V kaum Kapazität; der Messwert gilt im Betrieb (anders als beim RobStride 00 mit Keramik, siehe `2026-12-06-robstride00-eingangskapazitaet.md`).
- Motion-Bus gesamt: 940 µF Platine + 288 µF (4 × RobStride 00) + 2288 µF (8 × RobStride 02) = **3516 µF**, ohne ESS23 und 24-V-Lift-Wandler (noch nicht gemessen). Gespeicherte Energie bei 42 V: 3,1 J.

## Folge für GP-04

Simulation `werkzeuge/inrush_sim.py`, ein FET trägt alles, Ergebnisse in `../inrush_sim_2026-12-06_rs02.json`. „125 °C" ist die SOA-Kurve bei 125 °C Montagefläche, grob mit 0,7 × der 25-°C-Kurve angesetzt.

| Variante | 3516 µF: Spitzenstrom / Rampe | SOA-Ausnutzung | 4016 µF (+500 µF ESS/Lift) |
|---|---|---|---|
| heute: PSMN1R0-100ASF, kein Gate-Kondensator, 25 °C | 55 A / 5,4 ms | **1,53** | 1,71 |
| PSMN1R0-100ASE, kein Gate-Kondensator, 25 °C | 55 A / 5,4 ms | 0,50 | 0,56 |
| PSMN1R0-100ASE, kein Gate-Kondensator, 125 °C | 55 A / 5,4 ms | 0,72 | 0,80 |
| ASF, Gate-Kondensator 47 nF, 25 °C | 3,5 A / 46 ms | 0,29 | 0,34 |
| ASE, Gate-Kondensator 47 nF, 125 °C | 3,5 A / 46 ms | 0,12 | 0,14 |
| ASE, Gate-Kondensator 100 nF, 125 °C | 1,7 A / 93 ms | 0,08 | 0,09 |

Zusätzlich zur SOA: 55–61 A Einschaltstrom lassen die Batteriespannung über 60–100 mΩ Quell- und Leitungswiderstand um 3,3–6,1 V einbrechen. Die ungefilterte Unterspannungs-Latch des Motion-Gates (U5, 27,89–30,73 V, GP-15) kann dann schon bei einer Leerlaufspannung von 34–37 V auslösen, also etwa ab halber Ladung abwärts. Mit Gate-Kondensator (3,5–3,9 A) beträgt der Einbruch nur 0,2–0,4 V.

**Ergebnis:** Der heutige Aufbau überschreitet die SOA des FET um den Faktor 1,5–1,7. Die ASE-Variante allein hält die SOA ein, löst aber das Unterspannungsproblem nicht. Empfohlen: **ASE-Variante für Q7–Q10 und Gate-Kondensator 47 nF / 100 V mit 10 Ω in Serie** von `MOTION_GATE_DRIVE` nach Masse (TI TPS4811-Q1, Abschnitt 8.3.2.1). Bootstrap-Bedingung C_BST > Q_g + 10 × C1 = 2,16 µF + 0,47 µF = 2,63 µF ist mit wirksam rund 3,9 µF erfüllt. Das ist eine Layoutänderung (neuer Bestückplatz).
