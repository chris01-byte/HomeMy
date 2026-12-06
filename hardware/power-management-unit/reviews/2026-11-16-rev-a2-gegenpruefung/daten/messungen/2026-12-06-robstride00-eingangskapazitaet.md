# Messung: Eingangskapazität RobStride 00 (2026-12-06)

Gemessen vom Projektinhaber an einem RobStride-00-Gelenkantrieb, stromlos und abgesteckt, direkt an den Versorgungsklemmen. Gerät: DER EE DE-5000, Serien-Ersatzschaltung (Cs), automatischer Messbereich. Werte von Fotos des Displays abgelesen; die Fotos sind nicht im Repository (AGENTS.md, Regel 3).

| Frequenz | Cs | D | ESR | Bemerkung |
|---|---|---|---|---|
| 1 kHz | 67,86 µF | 0,011 | (rechnerisch 26 mΩ) | erste Messung |
| 1 kHz | 69,44 µF | — | 0,02 Ω | zweite Messung |
| 120 Hz | 71,17 µF | 0,011 | (rechnerisch 0,21 Ω) | |
| 120 Hz | 72,00 µF | — | 0,2 Ω | |

Streuung zwischen den Wiederholungen rund 2 % (Lage der Messklemmen bzw. Kalibrierung dazwischen).

## Auswertung

- Rechenwert: **72 µF je RobStride 00** (größter Messwert), für vier Antriebe 288 µF.
- D ist bei 120 Hz und 1 kHz gleich (0,011); der ESR steigt entsprechend mit sinkender Frequenz. Das ist das Verhalten von Keramikkondensatoren (Klasse II), nicht von Aluminium-Elkos. Keramik verliert unter Gleichspannung deutlich Kapazität; bei 42 V ist mit spürbar weniger als 72 µF zu rechnen. Der Messwert ist damit eine Obergrenze und liegt für die Einschaltrechnung auf der sicheren Seite.
- Niedriger ESR bedeutet: Ein Antrieb, der an den eingeschalteten Bus gesteckt wird, zieht einen hohen Stromstoß nur über Kabel- und Kontaktwiderstand. Antriebe nur im spannungslosen Zustand anstecken.

## Folge für GP-04 (Einschalten des Motion-Gates)

Simulation `werkzeuge/inrush_sim.py` (ein FET trägt alles, 25 °C, PSMN1R0-100ASF), Ergebnisse in `../inrush_sim_2026-12-06.json`:

| RobStride 02 je Stück | ESS23 + 24-V-Wandler | Gesamt inkl. 940 µF Platine | Spitzenstrom | SOA-Ausnutzung heutiger FET |
|---|---|---|---|---|
| 0 µF | 0 µF | 1228 µF | 26 A | 0,63 |
| 72 µF | 0 µF | 1804 µF | 34 A | 0,88 |
| 72 µF | 500 µF | 2304 µF | 41 A | 1,08 |
| 150 µF | 0 µF | 2428 µF | 43 A | 1,12 |
| 150 µF | 500 µF | 2928 µF | 49 A | 1,31 |
| 300 µF | 500 µF | 4128 µF | 62 A | 1,75 |

Offen: Eingangskapazität RobStride 02 (acht Stück), ESS23-RS20 (zwei Stück) und 24-V-Lift-Wandler.
