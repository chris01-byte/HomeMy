# Beschlossene Änderungen an Platine, Stückliste und Bestelltext

Stand 2026-12-23. **Umgesetzt in der Fassung A4** (`../../rev-a4-layout-280x260/`), einzige Ausnahme ist `C4`. A3 bleibt als geprüfter Stand unverändert. Die geänderten Bereiche sind von vier unabhängigen KI-Prüfläufen nachgelesen; ihre Punkte sind eingearbeitet. Der Nachweis am Prototyp steht aus.

## Bauteile

| Bauteil | heute | künftig | Bauform; Beispiel | Achtung in der Stückliste | Befund | Entscheidung | umgesetzt |
|---|---|---|---|---|---|---|---|
| `U17` | TPS3839K33DBZR | TPS3839G18DBZR | SOT-23, gleiche Anschlüsse; Aufdruck PZAI | nicht mit `U26` verwechseln: gleiches Gehäuse, bleibt TPS3839G33DBZR (Aufdruck PYZI) | K-002 | 2 | ja, A4-20 |
| `R7` bis `R10` | 10 Ω | 100 Ω ±1 % (mindestens 82 Ω) | 0805; RC0805FR-07100RL | aus der Zeile `R1` bis `R10` herauslösen, `R1` bis `R6` bleiben 10 Ω | K-005 | 1a | ja, A4-03 |
| `R400` | 1 kΩ | 4,7 kΩ ±1 % | 0805; RC0805FR-074K7L | aus der Zeile mit 7 Widerständen 1 kΩ herauslösen | K-005 | 1a | ja, A4-03 |
| `C21`, `C26` | 100 nF/100 V X7R | 1 µF/100 V X7S ±10 % | 0805; C2012X7S2A105K125AB | aus der Zeile mit `C1`, `C8`, `C30` herauslösen | K-003, K-022 | 1a | ja, A4-04 |
| `C251` | 100 nF | **33 nF ±5 %, X7R oder C0G** | 0805, vorhandener Platz; Typ beim Umsetzen festlegen | **steht in der Sammelzeile mit 46 gleichen Kondensatoren (GRM21BR71C104KA01L) und muss dort heraus** | K-008 | 4 | ja, A4-03 (C0G, GRM2165C1H333JA01D) |
| `C204` | 1 µF | 2,2 µF ±10 %, X7R, 50 V, weiche Anschlüsse | 0805; C2012X7R1H225K125AE | aus der Zeile mit `C254` herauslösen, `C254` bleibt 1 µF | K-103 | 12, Teil 2 (2026-12-24) | ja, A4-26 |
| Elko, neu | – | 220 µF/100 V ±20 %, höchstens 0,05 Ω | radial Ø 12,5 × 20 mm; EKYC101ELL221MK20S | von Hand nach Stufe T2, nicht vom Werk | K-003 | 1a | ja, A4-01 (`C501`) |
| Widerstand in Reihe zum Elko, neu | – | 0,15 Ω ±1 %, 1 W | 2512; WSL2512R1500FEA | vom Werk bestückt; Impulsfestigkeit bestätigen lassen | K-003 | 1a | ja, A4-01 (`R501`) |

Die Werte hängen zusammen: Der Elko darf nie ohne `R7` bis `R10` = 100 Ω kommen. `C251` = 33 nF und der Abbruch in der Firmware (alle 0,2 ms, über 15 A) gehören zusammen; mit 100 nF erreicht ein allein belasteter Transistor rechnerisch 177 °C statt höchstens 175 °C, mit 33 nF 167 °C.

## Kupfer und Bohrungen

| Stelle | Änderung | Befund | Entscheidung | umgesetzt |
|---|---|---|---|---|
| `D2` Pin 2, In2, x 100 bis 116, y 76 bis 92 mm | eigene BATT_N-Fläche mit 0,5 mm Mindestbreite; dünne In1-Bahn mit ihren Vias löschen | K-004 | 1a | ja, A4-02 |
| bei `C409`/`C410` | Plätze und Kupfer für Elko und 0,15 Ω; Leitung zu `TP6` um 0,4 mm verschieben | K-003 | 1a | ja, A4-01 |
| Masseflächen von `U10` und `U30` | 18 Bohrungen von 0,20 auf 0,30 mm, an `U30` Pad 0,60 mm | K-182 | 6 | ja, A4-22 |

## Bestelltext

| Angabe | heute | künftig | Befund | Entscheidung | umgesetzt |
|---|---|---|---|---|---|
| Dicke | „1.6 mm“ | 1,60 bis 1,86 mm zwischen den äußeren Kupferflächen, mit Messprotokoll | K-006 | 6 | ja, Bestelltext A4 |
| Oberfläche | ENIG | chemisch Zinn, mindestens 1 µm | K-037 | 6 | ja, Platine und Bestelltext A4 |
| Hülsenkupfer der 48 Einpresslöcher | 25 bis 60 µm | 38 bis 50 µm, mit Muster desselben Loses, Lochprotokoll und Schliff | K-038 | 6 | ja, Bestelltext A4 |

## Externe Teile

| Teil | heute | künftig | Befund | Entscheidung | umgesetzt |
|---|---|---|---|---|---|
| Sicherung im Bankkabel (EXT_RBANK_SICHERUNG) | 15 A träge | entfällt | K-007 | 7 | ja, externe Stückliste A4 |
| Bankleitung an `J12` | 1,5 mm² | 2,5 mm², höchstens rund 0,6 m, verdrillt, hitzefest, Kabelschuhe M6 | K-007, K-127 | 7 | ja, externe Stückliste A4 |

## Zusätzlich durch die gründliche Überarbeitung

Werte aus dem Prüfbericht; vor dem Zeichnen im Zusammenhang noch einmal nachrechnen. „Neutral“ heißt: so bestückt, dass sich die Schaltung wie ohne das Teil verhält.

| Stelle | Änderung | zuerst neutral möglich | Befund | umgesetzt |
|---|---|---|---|---|
| `D1` | Minusseite 16 statt 4 Vias 0,8/0,4 mm, Plusseite 8,4 mm breit; Messleitungen darunter nicht verlegen | – | K-031 | ja, A4-21 |
| 13 Vias, darunter an `D415`, `R408`, `U10.24`, `U56.4`, `J16.3` | mindestens 0,20 mm neben die Lötfläche; zwölf Nachbarvias mitprüfen | – | K-040 | ja, A4-22 (zwei Stellen bei 0,16 und 0,19 mm) |
| `U27.6`, `U23.7`, `U27.8`, `R219` | je 1 kΩ und 2,2 nF C0G; 33 kΩ an `U27.6`; 100 nF an `U27.8`; auf den Platz `R219` 100 nF statt 100 kΩ | – | K-036 | ja, A4-12 |
| `J1` bis `J24`, Messpunkte | Funktion, Spannung, Polung und Schraubseite aufdrucken; „J22 STOPP 3,3 V“; Bestückungs- und Montagezeichnung | – | K-034, K-046 | ja, A4-24 und Bestückungszeichnung |
| `J20`, `J22` | verriegelte Stecker, mit keinem anderen verwechselbar; `J22` mit drei Adern; `J20` von `J2` abrücken | – | K-014 | ja, A4-11 und A4-14 |
| `R402`, `R401`, `R239`, `U28`, `U29` | Rücklesen des Not-Halts vor `U61`: `R402` = 10 kΩ an MOTION_PERMIT_RAW, `R401` und `R239` = 120 Ω; Eingänge Pin 1 und 6 an `U28` und `U29` tauschen | – | K-019 | ja, A4-11 |
| Eingänge `U3` und `U4` | je eine Schutzdiode PTVS1-043C-H, erprobt bei (34,6 / 162,6) und (93,6 / 158,1) mm | ja, unbestückt | K-022, K-023 | ja, A4-04 |
| Messleitungen von `U2` | 2 × 4,7 Ω und 2 × 100 nF C0G in 1206; `C11` = 10 nF C0G | ja, 0 Ω und unbestückt | K-035 | ja, A4-05 |
| VS von `U1` | 100 Ω und Schottkydiode PMEG10020ELR, Kondensator dahinter auf dem Platz `C1` | ja, 0 Ω; dann `C1` höchstens 0,47 µF, erst mit 100 Ω 1 µF | K-017, K-163 | ja, A4-06 |
| Drains von `Q1` bis `Q3` | 1 µF/100 V X7R in 1206 nach BATT_N | ja, unbestückt | K-017 | ja, A4-06 (`C504`, weiche Anschlüsse) |
| `C4` | 22 nF C0G, erst nach Versuch an der Prüfplatine, sonst 1 nF | ja, 1 nF | K-016 | nein, bleibt 1 nF bis zum Versuch |
| `U30` | Reihendiode 1N4148WS, `C300` = 4,7 µF in 1210, `D64` entfällt | – | K-012 | ja, A4-08 |
| `R29`, `R417`; Kondensator an MAIN_EN neu | 22 kΩ statt 100 kΩ; 10 nF C0G parallel zu `R29` | – | K-033, K-191 | ja, A4-07 |

Vor der Bestellung alle Teilenummern und Bestände neu abfragen, weil bis dahin einige Monate vergehen.

## Zuordnung der Kennungen von A4 zu den Befunden

Ohne Zusatz: an der Platine, in der Stückliste oder im Bestelltext erledigt. „(t)“: nur teilweise, der Rest steht in `status.csv`.

| Kennung | Befunde |
|---|---|
| A4-01 | K-003, K-023 |
| A4-02 | K-004 |
| A4-03 | K-005, K-008, K-018, K-166 |
| A4-04 | K-022, K-023, K-163 (t) |
| A4-05 | K-011, K-035, K-166 |
| A4-06 | K-011, K-016 (t), K-017, K-163 (t) |
| A4-07 | K-033, K-191, K-292 |
| A4-08 | K-012, K-043, K-123 (t) |
| A4-09 | K-001 (t), K-054, K-074 (t), K-084 (t), K-087, K-088 (t), K-092 |
| A4-10 | K-169 (t), K-278, K-288 (t) |
| A4-11 | K-014, K-019, K-020, K-021, K-062, K-074 (t), K-112 (t), K-114, K-115, K-185, K-231 (t), K-319 |
| A4-12 | K-036 |
| A4-13 | K-020, K-092, K-093 (t), K-112 (t), K-169 (t), K-175, K-201, K-280, K-281 |
| A4-14 | K-014, K-060, K-231 (t), K-293 |
| A4-15 | K-172, K-285, K-286, K-287 (t), K-291 (t) |
| A4-16 | K-014, K-173, K-202, K-204, K-319 |
| A4-17 | K-030, K-043, K-133, K-177, K-293, K-319 |
| A4-18 | K-081 (t), K-082 (t), K-083, K-084 (t), K-125 (t) |
| A4-19 | K-095 (t), K-193 |
| A4-20 | K-002, K-011, K-016 (t), K-024, K-025, K-026, K-027, K-028, K-029, K-032, K-044, K-045, K-050, K-051 (t), K-060, K-165, K-170, K-171, K-172, K-173, K-214 (t), K-279 (t), K-295, K-306 (t) |
| A4-21 | K-027, K-031, K-062, K-069, K-073, K-074 (t), K-181, K-196, K-197 (t), K-201, K-273, K-274, K-275, K-283, K-284 (t), K-289 |
| A4-22 | K-006, K-037, K-038, K-039, K-040, K-041, K-042, K-164, K-181, K-182, K-183, K-184, K-185, K-186, K-187, K-304 |
| A4-23 | K-078, K-176, K-290 (t), K-292 |
| A4-24 | K-034, K-046, K-056, K-064 (t), K-069, K-115, K-179, K-188, K-189, K-282 |
| A4-25 | K-175, K-299 (t) |
| A4-26 | K-103, K-060 (t) |

Darüber hinaus ohne vorherige Entscheidung mitgenommen, weil es nur kleine Kupfer-, Wert- oder Druckänderungen sind: Punkte aus Paket P10 und die Punkte der Nachprüfung (Schritt 6 im Arbeitsprotokoll von A4).
