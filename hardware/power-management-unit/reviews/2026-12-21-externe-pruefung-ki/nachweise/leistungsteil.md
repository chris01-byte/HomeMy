# Schiedsspruch zur gemeinsamen Abhilfe des Leistungsteils

Stand 23. Dezember 2026. Alles ist gerechnet, an der Platine ist nichts gemessen. Verglichen sind zwei unabhängige Rechnungen (erste: Schaltungssimulation; zweite: eigener Zeitschrittlöser). „Typisch“ sind mittlere Werte bei 42 V, „ungünstig“ ist der schlechteste Eckfall, „Toleranzfälle“ sind Ziehungen mit streuenden Werten.

> **Vorrang der Maßnahmenliste.** Beim Zusammenführen mit allen anderen Befunden wurden vier Punkte anders festgelegt als hier: Der 0,15-Ω-Widerstand kommt ab Werk, und der Elko wird erst nach bestandener Stufe T2 von Hand eingelötet (hier umgekehrt). Der Kondensator an MAIN_EN hat 10 nF statt 1 nF, zusammen mit 22 kΩ an R29. Der Regler U30 bekommt in der nächsten Fassung eine Reihendiode statt 47 Ω. Die Messung der Akkuschleife ist für Stufe 1 keine Bedingung der Bestellung. Es gilt MASSNAHMEN.md.

## 1. Ergebnis

1. **Stufe 1 behebt [K-003], [K-004] und [K-005].** Sie braucht zwei neue Teile, sieben geänderte Werte und Kupfer nur in einem Feld von 26 × 41 mm um D2. In einer Kopie der Platine bleibt die DRC ohne Fehler.
2. **Stufe 2 behebt zusätzlich [K-012], [K-017], [K-022], [K-023] und [K-035]** (alle M). [K-016] wird nur teilweise besser. Sie bringt zwölf neue Teile unmittelbar an U1, U2, U3, U4 und U30 und verlangt eine neue Layoutrunde mit erneuter Prüfung.
3. **Firmware-Abbruch und C251 (Nr. 14) sind vom Layout unabhängig.** Sie beheben [K-008] (H) und müssen vor dem ersten Lauf mit Antrieben kommen, auch wenn nur Stufe 1 gebaut wird.
4. **Mein Rat:** Mindestens Stufe 1 vor der Bestellung. Wer das Layout nur einmal öffnen will, nimmt Stufe 2 gleich mit. Ein guter Mittelweg ist Stufe 1 mit den zwei Schutzdioden (Nr. 7): Er erledigt auch [K-022] und [K-023] und lässt U1 und U2 unberührt.
5. **Nicht beherrscht** bleiben auch mit beiden Stufen der Kurzschluss unmittelbar auf der Platine und der Kurzschluss der Akkuleitung. Danach gilt die Platine als beschädigt.

## 2. Vergleich der beiden Vorschläge

Beide Rechnungen haben denselben Kern: Elko 220 µF am Systembus, 100 Ω an R7 bis R10, größerer R400, größere C21/C26, Filter an U2, VS von U1 über 100 Ω mit Diode, Firmware-Abbruch. Die erste Rechnung enthielt einen Fehler im Kupferwiderstand (18,9 statt 13,6 mΩ in der Kurzschlussschleife). Maßgeblich sind die berichtigten Zahlen; der empfohlene Satz ändert sich dadurch kaum. Die berichtigte Tabelle ist vollständig (211 Läufe, keiner fehlt oder ist abgebrochen). Durch das Beenden der Läufe am 22. Dezember fehlt nichts, was hier verwendet ist; eine leere Nebenausgabe stammt von 23:28 Uhr und wurde nicht benutzt.

| Punkt | erste Rechnung | zweite Rechnung | Entscheidung und Grund |
|---|---|---|---|
| Dämpfung des Elkos | 0,15 Ω in Reihe | kein Widerstand, dafür RC-Glied und Klemmdiode am Akkueingang | Die zweite Rechnung bestätigt: Ohne Teile am Eingang sind 0,1 bis 0,3 Ω nötig. Ein Widerstand statt sechs Teilen. |
| IN von U3/U4 | 1 µF und Schutzdiode | 4,7 µF mit 0,15 Ω | Beides hält. Dioden: zwei Teile, Typ vorhanden, C21/C26 behalten ihren Platz. |
| Filter an U2 | 2 × 4,7 Ω, 2 × 100 nF | drei Widerstände, vier Kondensatoren, vier neue Werte | Das kleine Filter genügt in beiden Modellen, aber **nur mit C0G**. Die erste Rechnung nannte X7R und rechnete mit vollen 100 nF; wirksam sind 67 nF. |
| R400 | 4,7 kΩ | 10 kΩ | Gleiches Ergebnis auf 0,3 V. 4,7 kΩ. |
| C4 | 10 nF | 22 nF | Mit 10 nF blieben ungünstig 0,37 V, mit 22 nF 0,19 V. 22 nF. |
| Pins von U1, U11, C408 bis C410 | teils | vollständig geklemmt | Nur gegen Kurzschluss auf der Platine: Stufe 3. |
| Abbruch der Rampe | 15 A | 12 A | Der normale Hochlauf erreicht bis 12,5 A. 15 A. |
| D2 breit | nicht nötig | führt keinen Strom | Sinnvoll, nicht nötig (Abschnitt 5). |
| SRC heute, Kurzschluss an J3 | −47 V typisch | −70 V typisch | Die zweite Rechnung schaltet die MOSFET schneller. Beide liegen unter −30 V. |
| Stopp heute, Anteil unter −1 V | 45 bis 62 % | 2 bis 17 % | Annahme zum Rückstromvergleicher von U1 (entprellt oder speichernd) und Lage der Schwingung. Mit Elko in beiden 0 %. |
| Einschalten auf Kurzschluss, SOA von Q1 bis Q3 | 0,66 typisch | 1,44 typisch | Verschiedene Annahme zur Streuung der Schwellen. Beide ungünstig weit über 1. |

## 3. Satz a: für die Bestellung empfohlen

Koordinaten in Millimetern aus der Probe. Die letzte Spalte nennt den Fall, der ohne das Teil nicht hält.

| Nr. | Stufe | Teil | Wert, Toleranz, Spannung | Bauform; Beispiel | Ort | Art | ohne dieses Teil | Befund |
|---|---|---|---|---|---|---|---|---|
| 1 | 1 | Elko am Systembus, neu | 220 µF ±20 %, 100 V, höchstens 0,05 Ω | radial Ø 12,5 × 20 mm, Raster 5; EKYC101ELL221MK20S | Plus (99,5\|103,95), Minus (94,5\|103,95) | Kupfer | Stopp: VS bis −56 V; Überspannungsabschaltung U3/U4 | [K-003], [K-023] |
| 2 | 1 | Widerstand in Reihe zum Elko, neu | 0,15 Ω ±1 %, 1 W, Metallstreifen | 2512; WSL2512R1500FEA | (100,15\|93,45), senkrecht zwischen C410 und C409 | Kupfer | Stopp aus 110 A: 12 bis 17 % der Toleranzfälle unter −1 V | [K-003] |
| 3 | 1 | R7, R8, R9, R10 | 100 Ω ±1 % statt 10 Ω | 0805; RC0805FR-07100RL | vorhandene Plätze | Bestückung | SRC von U2 −73 V, V(DS) Q7 über 100 V | [K-005], [K-166] |
| 4 | 1 | R400 | 4,7 kΩ ±1 % statt 1 kΩ | 0805; RC0805FR-074K7L | vorhandener Platz | Bestückung | PD gegen SRC 15,0 V: weniger als 10 % Reserve | [K-018], [K-005] |
| 5 | 1 | C21, C26 | 1 µF ±10 %, 100 V X7S statt 100 nF | 0805; C2012X7S2A105K125AB | vorhandene Plätze | Bestückung | IN bei Kurzschluss an J9 71 V typisch, 77 V in Toleranzfällen, Ecke 145 V | [K-022], [K-023] |
| 6 | 1 | D2 Pin 2 breit an BATT_N | eigene In2-Fläche, Mindestbreite 0,5 mm; dünne In1-Bahn löschen | kein Teil | x 100–116, y 76–92 | Kupfer | der Befund bliebe; für die Grenzwerte mit Nr. 1 und 7 nicht nötig | [K-004] |
| 7 | 2 | Schutzdioden an IN von U3 und U4, 2 Stück, neu | Durchbruch 48 bis 53 V, 56 V bei 1 kA | DFN 8 × 6; PTVS1-043C-H (wie D2) | (34,6\|162,6) und (93,6\|158,1) | Kupfer | IN bei Kurzschluss an J3 in der Ecke 80 und 89 V | [K-022], [K-023] |
| 8 | 2 | Filter an den Messleitungen von U2: 2 Widerstände, 2 Kondensatoren, neu | 2 × 4,7 Ω ±1 %; 2 × 100 nF ±5 %, 100 V, nur C0G | 0805, 1206; RC0805FR-074R7L, C3216C0G2A104J160AC | R (176,6\|97,9), (182,6\|98,6); C (182,4\|96,1), (182,4\|93,6) | Kupfer | Flanke 238 V/µs, 78 % der Toleranzfälle über 60 | [K-035] |
| 9 | 2 | VS von U1: Widerstand und Diode, neu; Platz C1 wird Kondensator dahinter | 100 Ω ±1 %; Schottky 100 V/2 A; C1 1 µF/100 V X7S | 0805, SOD-123W, 0805; RC0805FR-07100RL, PMEG10020ELRX, C2012X7S2A105K125AB | R (59,6\|99,0), Diode (81,0\|92,4), C1 | Kupfer | VS −14 V und 0,6 bis 2,2 µs unter der Rücksetzschwelle | [K-017], [K-016] |
| 10 | 2 | Kondensator am Akkueingang, neu | 1 µF ±10 %, 100 V X7R | 1206; C3216X7R2A105K160AA | (44,0\|92,6), BATT_SENSED_P nach BATT_N | Kupfer | Trennen von 15 A Rückspeisung: Eingang bis −26 V (Ecke −42 V) | [K-003], [K-163] |
| 11 | 2 | C4, C11 | C4 22 nF ±5 %, C11 10 nF ±5 %, 50 V C0G statt 1 nF | 0805; GRM21B5C1H223JA01L, C0805C103J5GACTU | vorhandene Plätze | Bestückung | CS+ gegen CS− von U1 0,9 V bei Überstromabschaltung (Grenze 0,3 V) | [K-016], [K-166] |
| 12 | 2 | Eingang von U30: Widerstand und Diode, neu; D64 und C300 dahinter | 47 Ω ±1 %; Schottky 100 V/2 A | 0805, SOD-123W; RC0805FR-0747RL, PMEG10020ELRX | R (218,0\|157,75), Diode (220,2\|165,5) | Kupfer | OUT von U30 5 bis 6 V über IN bei Freigabe auf Kurzschluss (Grenze 0,3 V) | [K-012] |
| 13 | 2 | Kondensator an MAIN_EN, neu | 1 nF ±5 %, 50 V C0G | 0805; C0805C102J5GACTU | (62,9\|106,0) neben R29 | Kupfer | EN fällt bei Kurzschluss an J3 unter 0,41 V (58 bis 100 % der Toleranzfälle) | [K-191] |
| 14 | 2 | C251 und Abbruchregel der Firmware | 33 nF ±5 % statt 100 nF; 15 A, alle 0,2 ms, Nullabgleich, keine Busbedingung, keine selbsttätige Wiederfreigabe | 0805, X7R oder C0G | vorhandener Platz; Firmware | Firmware, Bestückung | Q7/Q8 295 °C bei Freigabe auf Kurzschluss; mit 100 nF 177 °C | [K-008] |
| 15 | 2 | Eingang des PC-Wandlers | 330 µF ±20 %, mindestens 63 V, zusammen 220 bis 470 µF | extern, Kabelbaum | hinter J9 | Bestückung | PC-Abgang 0,65 bis 0,87 ms stromlos; nötig sind 165 µF | [K-118] |
| 16 | 2 | zweite Vias in den Leitungen zu U2.13, U1.2, U1.15 und U1.24 | je zwei Vias 0,6/0,3 mm | kein Teil | siehe Abschnitt 6 | Kupfer | Einzelfehler, kein Grenzwert eines Ereignisses | [K-054] |
| 17 | 2 | Q1, Q2, Q3, sobald lieferbar | PSMN1R0-100ASE statt -100ASF | CCPAK1212; PSMN1R0-100ASEJ | vorhandene Plätze | Bestückung | Einschalten auf Kurzschluss am Systembus: SOA 0,66 bis 2,9-fach statt 0,35 bis 0,65 | [K-015] |

**Stufe 3, nur Reserve oder Rev B:**

| Teil | Nutzen und Grund |
|---|---|
| Widerstände und Klemmdioden an CS+, CS−, ISCP und C von U1; 100 Ω und 100 nF an U11 | Kurzschluss auf der Platine: CS− sonst −8 bis −10 V. Greift in die Messung von U1 ein. [K-016] |
| Schottkydiode V15P10 (oder 3 × STPS3H100) und 4,7 µF mit 0,33 Ω an den Drains von Q1 bis Q3 | Nur gegen den Kurzschluss der Akkuleitung und nur zusammen mit der vorigen Zeile. [K-010] |
| je 0,2 Ω an C408 bis C410; 4,7 µF mit 0,15 Ω an C21 und C26 | Kurzschluss auf der Platine: IN von U3/U4 sonst bis −9 V. [K-016] |
| C5 auf 2,2 nF | U1 schaltet beim Kurzschluss an J3 in 21 statt 54 % mit ab; nur Selektivität, verlängert die Abschaltzeit. [K-097] |
| C2 auf 2,2 µF/25 V in 1206 | Empfehlung von TI, kein verletzter Grenzwert. [K-163] |
| Kondensator 1 µF an MAIN_COMMON | gleichwertig zu Nr. 10, nicht zusätzlich nötig |
| 0,47 Ω vor C22 und C27, kräftigere D405/D406 | OUT bei Kurzschluss an J9 sonst −13 V für unter 1 µs. [K-197] |

### Was jede Stufe bedeutet

| | Stufe 1 | Stufe 2 | Stufe 3 |
|---|---|---|---|
| Neue Teile auf der Platine | 2 | 12 | rund 20 |
| Geänderte Werte auf vorhandenen Plätzen | 7 (R7 bis R10, R400, C21, C26) | 4 (C1, C4, C11, C251), dazu Q1 bis Q3 | C2, C5 |
| Kupfer | In2-Fläche an D2, dünne Bahn und drei Vias weg, zwei kleine Flächen am Elko, Leitung zu TP6 um 0,4 mm verschoben | fünf Leitungen aufgetrennt (VS von U1, beide Messleitungen von U2, Eingang von U30), Schutzdioden mit Masse, zweite Vias | Pinbeschaltung von U1 und U11, Dioden an Q1 bis Q3 |
| Geänderte geprüfte Eigenschaften | Masse von D2, Bohrzahl, Stückliste, Bestückungsdaten, Kapazität am Systembus. Messleitungen, Schwellen, Steuerteil und Kupfer der übrigen Hochstromwege bleiben gleich | zusätzlich Schwellen und Messung des Motion-Gates, Versorgung von U1, Messleitungsführung, 3,3-V-Fläche bei U4, Zuleitungen der eFuses | zusätzlich Schwellen von U1 und Messung von U11 |
| Aufwand | begrenzter Bereich: DRC, Abgleich mit dem Schaltplan, Gerbervergleich nur für x 90 bis 116, y 76 bis 117 | neue Layoutrunde: Bereiche U1, U2, U3/U4 und U30 ganz neu prüfen, Vorversuche an Prüfplatinen | wie Stufe 2 |
| Danach offen | [K-035] (Flanke), [K-022] und [K-023] in der ungünstigsten Ecke, [K-017], [K-016], [K-012], Rückspeisung ab rund 9 A; J3 bis J6 mit Isolierkappen abdecken | Kurzschluss auf der Platine [K-016], Akkuleitung [K-010], Rückstrom durch U3 [K-119], OUT bei Kurzschluss an J9 [K-197], [K-015] bis Q1 bis Q3 lieferbar sind | Kurzschluss an J1/J2 |

Mit Stufe 1 allein darf auf den Platz C1 0,47 µF/100 V X7R. Das deckt die Rückspeisung ohne weiteres Kupfer ab.

## 4. Satz b und c

**Satz b, kleinster Satz ohne Kupferänderung:**

| Teil | Wert | Ort |
|---|---|---|
| Elko 220 µF mit 0,15 Ω an Drähten | wie Nr. 1 und 2 | an die Lötflächen von C409, Drähte höchstens 30 mm und verdrillt, Elko kleben |
| R7 bis R10 | 100 Ω | vorhandene Plätze |
| R400 | 4,7 kΩ | vorhandener Platz |
| C21, C26 | 1 µF/100 V X7S | vorhandene Plätze |
| C1 | 0,47 µF ±10 %, 100 V X7R, 0805; GRM21BR72A474KA73L | vorhandener Platz; nicht 1 µF, sonst VS bis 81 V |
| C4, C11 | 22 nF und 10 nF C0G | vorhandene Plätze |
| 1 nF C0G | C0805C102J5GACTU | auf R29 löten |
| C251, Firmware, PC-Wandler | wie Nr. 14 und 15 | – |
| Q1 bis Q3 | wie Nr. 17, sobald lieferbar | vorhandene Plätze |

Satz b beherrscht Stopps, Rückspeisung, Wackelkontakt, Kurzschluss an J9 und J10, Freigabe auf Kurzschluss und Armkabel ab 0,3 m. **Nicht beherrscht:** Kurzschluss unmittelbar an J3 bis J6 (IN 65 V typisch, 89 V ungünstig; Flanke 99 und 232 V/µs), Flanke an J8 (83 V/µs typisch), Kurzschluss auf der Platine (VS −8 bis −14 V, danach bis 76 V) und an der Akkuleitung. [K-004] bleibt bestehen. Ein Elko an Drähten ist nur für einen Prototyp vertretbar.

**Satz c, Nachrüstung einer gefertigten Platine:** Satz b, dazu ein isolierter Draht ab 1 mm² von D2 Pin 2 nach C409 Pin 2 (rund 10 mm). Er bringt 2 bis 7 V Reserve am Systembus. Der früher genannte Weg über TP6 und TP15 entfällt: TP6 hängt an einer 0,2 mm breiten, 23 mm langen Bahn. Reihenfolge: zuerst R7 bis R10 und R400 tauschen, zuletzt den Elko anlöten. Nie umgekehrt, denn der Elko ohne die 100 Ω verschlechtert SRC von U2.

## 5. Ereignistabelle: heute gegen Satz a

Erste Rechnung: typisch / ungünstig. Zweite Rechnung: typisch / schlechtester von 40 bis 100 Toleranzfällen / äußerste Ecke. Beim Kurzschluss an J3 startet die zweite Rechnung aus 45 A.

| Ereignis | Größe | Grenze | heute, erste | heute, zweite | Satz a, erste | Satz a, zweite |
|---|---|---|---|---|---|---|
| Stopp aus 45 A | VS von U1, kleinster Wert | −1 V | −8 / −8 | 10 / −20 / 3 | 40 / 40 | 40 / 31 / 29 |
| Stopp aus 45 A | IN von U3/U4, größter Wert | 67 V | 53,2 / 53,2 | 50,0 / 57,2 / 56,5 | 45,8 / 46,6 | 45,4 / 46,4 / 46,6 |
| Stopp aus 80 A | VS von U1, kleinster Wert | −1 V | −26 / −26 | 38 / −51 / −37 | 38 / 38 | 38 / 29 / 26 |
| Stopp aus 80 A | IN von U3/U4, größter Wert | 67 V | 69,1 / 69,1 | 56,9 / 61,5 / 61,6 | 49,8 / 49,8 | 48,6 / 52,2 / 50,2 |
| Stopp aus 110 A | VS von U1, kleinster Wert | −1 V | 34 / −4 | 35 / −20 / −34 | 37 / 32 | 37 / 26 / 24 |
| Stopp aus 110 A | IN von U3/U4, größter Wert | 67 V | 58,6 / 73,1 | 57,3 / 64,0 / 66,4 | 52,5 / 54,9 | 52,9 / 53,9 / 52,9 |
| Stopp aus 110 A | SRC von U2 | −30 V | 4 / −7 | −4 / −51 / −70 | 30 / 26 | 30 / 20 / 12 |
| Stopp aus 110 A | Flanke an CS− von U2 (33 ns) | 60 V/µs | 56 / 184 | 104 / 238 / 627 | 6 / 8 | 7 / 8 / 8 |
| Kurzschluss J3, Klemme | SRC von U2 | −30 V | −47 / −67 | −70 / −77 / −77 | −4 / −19 | −5 / −10 / −45 |
| Kurzschluss J3, Klemme | Flanke an CS− von U2 (33 ns) | 60 V/µs | 191 / 1320 | 482 / 751 / 1092 | 32 / 51 | 30 / 33 / 54 |
| Kurzschluss J3, Klemme | IN von U3/U4, größter Wert | 67 V | 65,3 / 91,5 | 63,7 / 76,9 / 117,2 | 53,9 / 60,0 | 54,2 / 54,4 / 61,7 |
| Kurzschluss J3, Klemme | PD gegen SRC von U2 | 16 V | 12,7 / 14,9 | 12,6 / 14,5 / 16,4 | 12,1 / 13,6 | 12,1 / 13,0 / 14,0 |
| Kurzschluss J3, Klemme | V(DS) Q7 bis Q10 | 100 V | 80 / 110 | 113 / 114 / 118 | 49 / 61 | 48 / 50 / 91 |
| Kurzschluss J3, Klemme | VS von U1, größter Wert | 70 V | 58 / 74 | 62 / 68 / 86 | 55 / 63 | 55 / 56 / 63 |
| Kurzschluss J3, Klemme | CS+ gegen CS− von U1 | 0,3 V | 2,08 / 5,11 | 0,89 / 3,23 / 6,69 | 0,10 / 0,19 | 0,09 / 0,12 / 0,22 |
| Kurzschluss J3, 1 m Kabel | SRC von U2 | −30 V | 7 / −15 | −24 / −55 / −72 | 23 / 22 | 22 / 13 / 9 |
| Kurzschluss J3, 1 m Kabel | Flanke an CS− von U2 (33 ns) | 60 V/µs | 50 / 109 | 102 / 214 / 670 | 8 / 11 | 11 / 12 / 16 |
| Kurzschluss J3, 1 m Kabel | IN von U3/U4, größter Wert | 67 V | 54,2 / 57,3 | 55,8 / 58,7 / 63,0 | 50,2 / 51,5 | 51,5 / 51,6 / 52,8 |
| Kurzschluss J9 | IN von U3/U4, größter Wert | 67 V | 62,6 / 77,3 | 68,3 / 84,6 / 112,4 | 53,5 / 54,2 | 53,2 / 53,3 / 59,4 |
| Freigabe auf Kurzschluss, 1 m | SRC von U2 | −30 V | −38 / −51 | −47 / −63 / −72 | −7 / −9 | −6 / −9 / −14 |
| Freigabe auf Kurzschluss, 1 m | IN von U3/U4, größter Wert | 67 V | 59,2 / 70,7 | 57,2 / 65,0 / 65,8 | 53,1 / 59,8 | 51,5 / 52,5 / 51,7 |
| Überstromabschaltung U1 | VS von U1, größter Wert | 70 V | 55 / 58 | 54 / 59 / 69 | 40 / 41 | 41 / 41 / 42 |
| Überstromabschaltung U1 | CS+ gegen CS− von U1 | 0,3 V | 0,69 / 1,15 | 0,27 / 0,86 / 2,11 | 0,13 / 0,14 | 0,04 / 0,14 / 0,24 |
| Kurzschluss Systembus, Motion aus | VS von U1, kleinster Wert | −1 V | −12 / −14 | −12 / −13 / −13 | 37 / 31 | 33 / 22 / 18 |
| Kurzschluss Systembus, Motion aus | VS von U1, größter Wert | 70 V | 60 / 69 | 67 / 75 / 109 | 42 / 42 | 42 / 40 / 42 |
| Kurzschluss Systembus, Motion aus | CS− von U1, kleinster Wert | −1 V | −11,9 / −12,8 | −12,0 / −12,8 / −12,5 | −7,7 / −7,7 | −7,5 / −8,7 / −10,2 |
| Kurzschluss Systembus, Motion aus | IN von U3/U4, kleinster Wert | −0,3 V | −6,1 / −10,8 | −6,6 / −9,5 / −11,3 | −5,4 / −8,8 | −6,1 / −7,4 / −7,8 |
| Rückspeisung 15 A | VS von U1, kleinster Wert | −1 V | – | 43 / −23 / −42 | – | 43 / 34 / 33 |
| Wackelkontakt | VS von U1, kleinster Wert | −1 V | – | 27 / −2 / 1 | – | 34 / 20 / 24 |
| Kurzschluss der Akkuleitung | CS− von U1, kleinster Wert | −1 V | −67,4 / −86,6 | −64,8 / −75,2 / −76,0 | −56,0 / −81,6 | −52,7 / −58,4 / −62,5 |

| Langsamer Vorgang | Größe | heute | Satz a |
|---|---|---|---|
| Hauptschalter auf den Systembus | Strom; SOA-Ausnutzung | 0,5 bis 2 A; 0,03 | typisch 8 bis 10 A, ein MOSFET allein 22 A; höchstens 0,23 (beide Rechnungen, heutiger Typ von Q1 bis Q3) |
| Anstecken des Akkus, Hauptschalter aus | Eingang; Strom | 58 V; 17 A | 60 V am Kondensator, 54 V am Messwiderstand; 47 A für rund 1 µs. Q1 bis Q3 sperren, der Elko liegt dahinter |
| Hauptschalter auf Kurzschluss am Systembus | SOA-Ausnutzung | 0,66 bis 2,5 und 1,44 bis 2,9 | unverändert; mit Nr. 17 0,35 bis 0,65 |
| Freigabe auf harten Kurzschluss | Sperrschicht Q7/Q8 | 259 bis 295 °C | 99 bis 142 °C, ein MOSFET allein 167 °C |

**Einordnung.** Alle geforderten Ereignisse bis auf den Kurzschluss auf der Platine halten in beiden Rechnungen. Ausnahmen: SRC −45 V in der äußersten Ecke (kein Toleranzfall unter −10 V); IN 60 bis 62 V und Flanke 54 V/µs dort mit etwas weniger oder gerade 10 % Reserve; OUT von U3/U4 bei Kurzschluss an J9/J10 −13 V für unter 1 µs und nach Stopps ab 80 A bis −1,7 V, dabei leiten D405/D406; CS+ gegen CS− von U2 beim Klemmenkurzschluss 0,9 V bei höchstens 10 mA; OUT von U30 0,5 V über IN (D64 mit kleinerer Flussspannung wählen).

**Stufe 1 allein, Kurzschluss an J3:** SRC −4 und −5 V typisch; IN 64 und 62 V typisch, kein Toleranzfall über 67 V, Ecke 83 und 91 V; Flanke 101 und 82 V/µs, 78 % der Toleranzfälle über 60. Stopps bis 110 A: VS mindestens +21 V, IN höchstens 60 V.

**Ausdrücklich geprüft:**

- **Kondensator an MAIN_COMMON (TI Bild 8-1):** 1 µF allein lässt beim Stopp noch 2 bis 5 % der Toleranzfälle unter −1 V (tiefst −3,6 V); U1 sperrt weiter in 55 bis 95 %. Neben dem Elko bringt er beim Stopp nichts. Bei 15 A Rückspeisung wirkt er wie 1 µF am Akkueingang (+14 statt −26 V). Beim Kurzschluss auf der Platine ist der Akkueingang die bessere Stelle (CS− −7,2 statt −11,3 V). Ergebnis: nicht nötig.
- **Teile an den Drains von Q1 bis Q3:** Der 1-µF-Kondensator (Nr. 10) sitzt dort. Diode und 4,7 µF heben CS− beim Kurzschluss der Akkuleitung von −56 auf −10 V typisch und von −82 auf −37 V ungünstig. Das genügt nicht, deshalb Stufe 3.
- **D2 breit:** Sind die Eingänge von U3 und U4 selbst geklemmt, ändert D2 dort nichts (54 V mit und ohne, Ecke 60 V). Mit Stufe 1 allein bringt sie an IN 1 bis 8 V. Urteil: sinnvoll, nicht nötig, und kostenlos.
- **Erstes Einschalten (Stufe T2: 1 A, 100 µF):** Die 100 µF sind nur die Vorgabe für den ersten Versuch. Nr. 2 zunächst nicht bestücken, T2 mit heutiger Kapazität fahren, dann Nr. 2 einlöten und T2 wiederholen. 234 µF laden an 1 A in 10 ms mit 0,2 J; der SOA-Punkt 42 V, 1 A, 100 ms trägt 4,2 J. Die Annahme auf 300 µF ändern.

## 6. Probe in einer Kopie der Platine

Umgesetzt sind alle Kupferänderungen und neuen Plätze der Stufen 1 und 2, bis auf einen Teil der zweiten Vias. Zonen neu gefüllt, DRC mit Abgleich gegen den Schaltplan. Das unveränderte Original meldet nichts.

| | nur Stufe 1 | Stufe 1 und 2 |
|---|---|---|
| Abstand, Kurzschluss, Kreuzung, Bohrabstand, Bestückungshof | 0 | 0 |
| offene Verbindungen | 0 | 0 |
| zu schmale Verbindung | 0 | 1 (R33 Pin 2, 0,21 mm) |
| Aufdruck (Warnung) | 1 | 16 |
| Abgleich mit dem Schaltplan (Warnung) | 2 | 36 |

- **R33:** Das BATT_N-Kupfer dort ist gegenüber dem Original unverändert (gleiche Fläche). Warum die Regel nun anspricht, ist nicht geklärt; der Bearbeiter muss die Stelle ansehen.
- **Aufdruck:** Bezeichner von C6, C7, C9, C300, C400, C409, D64, R22 und R30 liegen auf neuen Lötflächen und müssen weichen.
- **Schaltplan:** 14 neue Teile ohne Eintrag, 12 Anschlüsse mit neuen Netzen (VS von U1, Messleitungen von U2, Eingang von U30), 10 geänderte Werte. Das ist zu erwarten.
- **D2:** Pin 2 ist ohne die dünne Bahn mit J2 verbunden. Die neue In2-Fläche füllt sich in einem Stück mit 205 mm². Der Widerstand allein über In2 beträgt rund 2,5 mΩ statt 82 mΩ; die Außenlagen senken ihn weiter.
- **Vias:** 2 066 statt 2 049, dazu zwei Bohrungen für den Elko.

Unterwegs gefundene Kollisionen: Der Elko passt nicht an den zuerst genannten Platz mit Plus bei x = 101,3, weil die Leitung zu TP6 bei x = 102 im Weg ist; er sitzt jetzt 1,8 mm weiter links. An U4 ist unter der Zuleitung kein Platz, weil dort die 5-V-Leitung auf In1 Vias verbietet; die Schutzdiode sitzt deshalb oberhalb und braucht BATT_N auf In2 (kleine Aussparung in der 3,3-V-Fläche). TP3 und TP4 versperren x 48 bis 50 am Akkueingang. Neben (182,27|84,38) passt kein zweites Via, solange die 3,3-V-Leitung auf F.Cu (y 85,07) und die Masseleitung auf In2 (y 83,70) dort liegen.

**Was ein Bearbeiter noch tun muss:** Schaltplan, Stückliste, Bestückungsdaten und Bohrzahl nachführen; Landmuster 2512 mit Kupferbreite für die Impulsleistung prüfen; Leitung vom Elko verbreitern; Messleitungen an U2 paarweise führen (in der Probe laufen sie getrennt); C1 möglichst näher an U1.22 setzen; die übrigen zweiten Vias setzen; Aufdruck ordnen; Elko kleben (20 mm hoch, rund 11 mm neben Q6, Temperatur messen).

## 7. Zurückgezogene oder geänderte Empfehlungen

| Bisher | Jetzt | Befund |
|---|---|---|
| Elko 100 µF mit 0,3 Ω oder 220 µF mit 0,1 Ω | 220 µF mit 0,15 Ω: 100 µF mit 0,15 Ω reißen in 17 % der Fälle ab, mit 0,3 Ω steigt IN auf 68 V | [K-003], [K-005], [K-023] |
| Elko zwischen TP6 und TP15 nachrüsten | an die Lötflächen von C409 | [K-023] |
| rund 5 µF Keramik nahe RSH2 | entfällt; hilft nicht gegen den Sprung beim Eintritt des Kurzschlusses | [K-035] |
| 4,7 µF in 1210 an C21/C26 | entfällt; Schutzdioden sind gleichwertig | [K-022] |
| Filter an U2 erst in Rev B; X7R erlaubt | Stufe 2, nur C0G | [K-035] |
| R400 = 10 Ω oder 0 Ω, D415 weglassen | gefährlich; 4,7 kΩ, D415 bleibt | [K-315], [K-018] |
| C1 = 1 µF ohne Widerstand | höchstens 0,47 µF, sonst 100 Ω davor | [K-163], [K-017] |
| mindestens 1 µF wirksam an VS | rund 0,45 µF wirksam genügen | [K-017] |
| Dioden an den Drains lassen −2 bis −4 V | −10 V typisch, −37 V ungünstig | [K-010] |
| R34 kleiner, C400 größer, R17 bis R20 1 MΩ | bleiben unverändert | [K-092], [K-054], [K-192] |
| D1 durch einseitige oder 43-V-Diode ersetzen; Diode an J1/J2 | bleibt falsch | [K-010] |

## 8. Messungen am Prototyp in gefahrloser Reihenfolge

Eine anwesende Person gibt jede Stufe frei. Akku bis Stufe 7 und Antriebe bis Stufe 8 abgeklemmt. Nur mit Halbleiterschaltern schalten. Abbruch bei 80 % eines Grenzwerts. Nach jeder Stufe beide Busse unter 5 V entladen und messen.

1. **Vor der Bestellung:** Akkuschleife und Eingang des PC-Wandlers messen [K-198]; Haltespannung der PTVS1. Für Stufe 2 zusätzlich an Prüfplatinen bis 42 V und 1 A: Anlauf von U1 mit 100 Ω an VS bei 28 bis 42 V; Strommessung von U1 mit 22 nF und von U2 mit Filter auf Schwingen.
2. **Stromlos:** Werte von R7 bis R10, R400 und 0,15 Ω, Polung von Elko und Dioden, D2 Pin 2 gegen J2 höchstens 3 mΩ.
3. **Netzteil 1 A, Motion-Gate gesperrt:** T2 ohne den 0,15-Ω-Widerstand, dann mit. Ladezeit rund 10 ms, Entladezeit notieren.
4. **Netzteil 24 V, dann 42 V, 2 A:** Hochlauf des Motion-Gates; Abbruch der Firmware mit eingespeistem Stromsignal.
5. **Kondensatorbank mit kleiner Energie:** Freigabe auf 8, 5, 3, 2, 1 und 0,5 Ω, dann auf Kurzschluss; Strom beim Sperren unter 30 A.
6. **Quelle 42 V mit 1 bis 1,5 µH, Lastwiderstände:** Stopp aus 5 bis 60 A in Schritten von 5 A, auch ohne Wandler. VS über +20 V, Systembus unter 50 V. Danach Kurzschluss über 3 m, 1 m und 0,3 m Kabel, zuletzt an der Klemme und an J9 und J10, je bei 12, 24, 36 und 42 V: SRC über −20 V, Flanke unter 50 V/µs, IN unter 60 V. Mit Stufe 1 allein den Kurzschluss unmittelbar an der Klemme nicht bei voller Spannung versuchen.
7. **Akku, ohne Antriebe:** Anstecken, Einschalten, Rückspeisung mit 1, 3, 5 und 8,6 A.
8. **Antriebe im freigegebenen Raum:** Stopps aus 5 bis 45 A, Temperatur von Elko und Q1 bis Q3.

Kurzschluss auf der Platine, an der Akkuleitung und an J1/J2 nicht am Prototyp versuchen.

## 9. Offen

1. Entscheidung des Projektinhabers: Stufe 1, Stufe 1 mit Schutzdioden oder Stufe 1 und 2; dazu das Risiko aus [K-010] und [K-015].
2. PSMN1R0-100ASE war am 22. Dezember 2026 nicht lieferbar [K-045]. Der Typ von Q7 bis Q10 ist kein Ersatz (SOA-Ausnutzung bis 1,1, ein MOSFET allein 1,8 bis 2,6).
3. Lieferbarkeit von 100 nF C0G in 1206, 0,15 Ω in 2512 und dem Elko prüfen; Impulsfestigkeit des Widerstands vom Hersteller bestätigen lassen (bis 9 kW, 24 mJ beim Klemmenkurzschluss, 135 mJ beim Kurzschluss auf der Platine).
4. Rückstrom durch U3 (137 bis 278 A für unter 1 µs) und −13 V an OUT: TI nennt keinen Grenzwert für die Dauer; anfragen [K-119], [K-197].
5. Die Rechnungen nehmen Akkuschleife und Wandlereingänge an [K-198]. Die Probe ist kein Entwurf; die Induktivitäten der verschobenen Teile sind nicht neu berechnet.
6. Filter 1 kΩ/2,2 nF an U27.6 und U23.7 gehört in dieselbe Bestellung [K-036], ist hier aber weder gerechnet noch in der Kopie umgesetzt. Ebenso offen: Vias und Flächen an D1 [K-031] und die Messleitungen unter D1 [K-246].

[K-003]: ../befunde/B16.md#k-003
[K-004]: ../befunde/B16.md#k-004
[K-005]: ../befunde/B16.md#k-005
[K-008]: ../befunde/B05.md#k-008
[K-010]: ../befunde/B03.md#k-010
[K-012]: ../befunde/B03.md#k-012
[K-015]: ../befunde/B04.md#k-015
[K-016]: ../befunde/B04.md#k-016
[K-017]: ../befunde/B04.md#k-017
[K-018]: ../befunde/B05.md#k-018
[K-022]: ../befunde/B09.md#k-022
[K-023]: ../befunde/B09.md#k-023
[K-031]: ../befunde/B14.md#k-031
[K-035]: ../befunde/B16.md#k-035
[K-036]: ../befunde/B16.md#k-036
[K-045]: ../befunde/B17.md#k-045
[K-054]: ../befunde/B05.md#k-054
[K-092]: ../befunde/B05.md#k-092
[K-097]: ../befunde/B06.md#k-097
[K-118]: ../befunde/B09.md#k-118
[K-119]: ../befunde/B09.md#k-119
[K-163]: ../befunde/B03.md#k-163
[K-166]: ../befunde/B05.md#k-166
[K-191]: ../befunde/B04.md#k-191
[K-192]: ../befunde/B05.md#k-192
[K-197]: ../befunde/B09.md#k-197
[K-198]: ../befunde/B09.md#k-198
[K-246]: ../befunde/B11.md#k-246
[K-315]: ../befunde/B01.md#k-315
