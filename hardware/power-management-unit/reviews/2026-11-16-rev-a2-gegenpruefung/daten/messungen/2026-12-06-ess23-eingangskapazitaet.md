# Messung: Eingangskapazität ESS23 (2026-12-06)

Gemessen vom Projektinhaber an einem ESS23-Fahrantrieb, stromlos und abgesteckt, an den Versorgungsklemmen. Gerät: DER EE DE-5000, Serien-Ersatzschaltung (Cs), automatischer Messbereich. Werte von Fotos des Displays abgelesen; die Fotos sind nicht im Repository (AGENTS.md, Regel 3).

| Frequenz | Cs | D | ESR |
|---|---|---|---|
| 120 Hz | 202,4 µF | 0,033 | (rechnerisch 0,22 Ω) |
| 120 Hz | 202,3 µF | — | 0,2 Ω |
| 1 kHz | 195,49 µF | 0,135 | (rechnerisch 0,11 Ω) |
| 1 kHz | 195,43 µF | — | 0,11 Ω |

## Auswertung

- Rechenwert: **202 µF je ESS23** (120-Hz-Wert, passend zur Rampendauer im Millisekundenbereich), für die zwei Fahrantriebe an J7 rund 405 µF.
- D steigt mit der Frequenz, die Kapazität fällt leicht: Verhalten von Aluminium-Elektrolytkondensatoren. Der Messwert gilt deshalb auch unter 42 V.
- Motion-Bus gesamt ohne Lift-Wandler: 940 µF Platine + 288 µF (4 × RobStride 00) + 2288 µF (8 × RobStride 02) + 405 µF (2 × ESS23) = **3921 µF**, gespeicherte Energie bei 42 V 3,5 J.
- Der 24-V-Lift-Wandler ist noch nicht ausgewählt; seine Eingangskapazität ist unten als Spanne gerechnet.

## Folge für GP-04

Skript `werkzeuge/inrush_messwerte.py` (Modell `inrush_sim.py`, ein FET trägt alles), Ergebnisse in `../inrush_sim_2026-12-06_ess23.json`. „125 °C" ist die SOA-Kurve bei 125 °C Montagefläche, grob mit 0,7 × der 25-°C-Kurve angesetzt. Einbruch der Akkuspannung über angenommene 60–100 mΩ Quell- und Leitungswiderstand.

| Variante | 3921 µF (ohne Lift) | + 1000 µF Lift | + 4700 µF Lift |
|---|---|---|---|
| heute: ASF, kein Gate-Kondensator, 25 °C | 60 A, SOA **1,68**, Einbruch 3,6–6,0 V | 70 A, **2,03** | 103 A, **3,22** |
| ASE, kein Gate-Kondensator, 125 °C | 60 A, 0,79 | 70 A, 0,95 | 103 A, **1,51** |
| ASE, Gate-Kondensator 47 nF, 125 °C | 3,9 A / 47 ms, 0,14, Einbruch 0,2–0,4 V | 4,8 A, 0,17 | 8,3 A, 0,30 |
| wie vor, zusätzlich 5 A Last während der Rampe | 8,8 A, 0,32 | 9,7 A, 0,36 | 13,1 A, 0,49 |
| ASE, Gate-Kondensator 100 nF, 125 °C | 1,8 A / 93 ms, 0,09 | 2,3 A, 0,11 | 4,0 A, 0,20 |

**Ergebnis:**
- Der heutige Aufbau überschreitet die SOA schon ohne Lift-Wandler um den Faktor 1,7. Der Einbruch von 3,6–6,0 V kann die ungefilterte Unterspannungs-Latch U5 (bis 30,73 V, GP-15) ab einer Leerlaufspannung von 34,3–36,7 V auslösen.
- Ohne Gate-Kondensator wächst der Spitzenstrom mit dem Lift-Wandler weiter. Bei 4,7 mF zusätzlich erreicht er 103 A und liegt damit über der kleinsten Kurzschlussschwelle von 86 A.
- Die Empfehlung aus GP-04 hält mit großer Reserve: Mit ASE-Variante und 47 nF Gate-Kondensator bleibt die SOA-Ausnutzung bei höchstens 0,49, auch mit 4,7 mF Lift-Wandler und 5 A Last während der Rampe. Der Einbruch bleibt unter 1,3 V.
- Für die Auswahl des Lift-Wandlers: Eingangskapazität möglichst ≤ 2200 µF (dann SOA-Ausnutzung 0,21, mit 5 A Last während der Rampe 0,40). Günstig ist ein Wandler mit Sanftanlauf, der nicht schon während der Rampe vollen Strom zieht.
