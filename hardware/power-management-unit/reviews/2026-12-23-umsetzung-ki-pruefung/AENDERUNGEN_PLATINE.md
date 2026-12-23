# Beschlossene Änderungen an Platine, Stückliste und Bestelltext

Stand 2026-12-23. **Noch nichts davon ist umgesetzt.** Alles wird in einem Durchgang geändert, wenn auch über die übrigen Platinenänderungen entschieden ist (Rest von Entscheidung 1, Entscheidung 5). Erst danach folgen Nachprüfung und Bestelldaten. Eine Zeile gilt als erledigt, wenn Schaltplan, Platine, Stückliste, Bestückungsdaten und die genannten Unterlagen denselben Wert zeigen.

## Bauteile

| Bauteil | heute | künftig | Bauform; Beispiel | Achtung in der Stückliste | Befund | Entscheidung | umgesetzt |
|---|---|---|---|---|---|---|---|
| `U17` | TPS3839K33DBZR | TPS3839G18DBZR | SOT-23, gleiche Anschlüsse; Aufdruck PZAI | nicht mit `U26` verwechseln: gleiches Gehäuse, bleibt TPS3839G33DBZR (Aufdruck PYZI) | K-002 | 2 | nein |
| `R7` bis `R10` | 10 Ω | 100 Ω ±1 % (mindestens 82 Ω) | 0805; RC0805FR-07100RL | aus der Zeile `R1` bis `R10` herauslösen, `R1` bis `R6` bleiben 10 Ω | K-005 | 1a | nein |
| `R400` | 1 kΩ | 4,7 kΩ ±1 % | 0805; RC0805FR-074K7L | aus der Zeile mit 7 Widerständen 1 kΩ herauslösen | K-005 | 1a | nein |
| `C21`, `C26` | 100 nF/100 V X7R | 1 µF/100 V X7S ±10 % | 0805; C2012X7S2A105K125AB | aus der Zeile mit `C1`, `C8`, `C30` herauslösen | K-003, K-022 | 1a | nein |
| `C251` | 100 nF | **33 nF ±5 %, X7R oder C0G** | 0805, vorhandener Platz; Typ beim Umsetzen festlegen | **steht in der Sammelzeile mit 46 gleichen Kondensatoren (GRM21BR71C104KA01L) und muss dort heraus** | K-008 | 4 | nein |
| Elko, neu | – | 220 µF/100 V ±20 %, höchstens 0,05 Ω | radial Ø 12,5 × 20 mm; EKYC101ELL221MK20S | von Hand nach Stufe T2, nicht vom Werk | K-003 | 1a | nein |
| Widerstand in Reihe zum Elko, neu | – | 0,15 Ω ±1 %, 1 W | 2512; WSL2512R1500FEA | vom Werk bestückt; Impulsfestigkeit bestätigen lassen | K-003 | 1a | nein |

Die Werte hängen zusammen: Der Elko darf nie ohne `R7` bis `R10` = 100 Ω kommen. `C251` = 33 nF und der Abbruch in der Firmware (alle 0,2 ms, über 15 A) gehören zusammen; mit 100 nF erreicht ein allein belasteter Transistor rechnerisch 177 °C statt höchstens 175 °C, mit 33 nF 167 °C.

## Kupfer und Bohrungen

| Stelle | Änderung | Befund | Entscheidung | umgesetzt |
|---|---|---|---|---|
| `D2` Pin 2, In2, x 100 bis 116, y 76 bis 92 mm | eigene BATT_N-Fläche mit 0,5 mm Mindestbreite; dünne In1-Bahn mit ihren Vias löschen | K-004 | 1a | nein |
| bei `C409`/`C410` | Plätze und Kupfer für Elko und 0,15 Ω; Leitung zu `TP6` um 0,4 mm verschieben | K-003 | 1a | nein |
| Masseflächen von `U10` und `U30` | 18 Bohrungen von 0,20 auf 0,30 mm, an `U30` Pad 0,60 mm | K-182 | 6 | nein |

## Bestelltext

| Angabe | heute | künftig | Befund | Entscheidung | umgesetzt |
|---|---|---|---|---|---|
| Dicke | „1.6 mm“ | 1,60 bis 1,86 mm zwischen den äußeren Kupferflächen, mit Messprotokoll | K-006 | 6 | nein |
| Oberfläche | ENIG | chemisch Zinn, mindestens 1 µm | K-037 | 6 | nein |
| Hülsenkupfer der 48 Einpresslöcher | 25 bis 60 µm | 38 bis 50 µm, mit Muster desselben Loses, Lochprotokoll und Schliff | K-038 | 6 | nein |

## Externe Teile

| Teil | heute | künftig | Befund | Entscheidung | umgesetzt |
|---|---|---|---|---|---|
| Sicherung im Bankkabel (EXT_RBANK_SICHERUNG) | 15 A träge | entfällt | K-007 | 7 | nein |
| Bankleitung an `J12` | 1,5 mm² | 2,5 mm², höchstens rund 0,6 m, verdrillt, hitzefest, Kabelschuhe M6 | K-007, K-127 | 7 | nein |

Vor der Bestellung alle Teilenummern und Bestände neu abfragen, weil bis dahin einige Monate vergehen.
