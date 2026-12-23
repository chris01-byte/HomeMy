# Änderungsliste Rev A4 gegenüber Rev A3

Freigabe zum Zeichnen: Projektinhaber, 2026-12-23. Die genaue Aufstellung aller Werte, Bestellnummern und Netze steht in `werkzeuge/a4_schritt1_schaltplan.py`; hier stehen Zweck und Grund.

| Kennung | Stelle | Änderung | Grund |
|---|---|---|---|
| A4-01 | Systembus: `C501`, `R501` | Elko 220 µF/100 V mit 0,15 Ω in Reihe; Elko von Hand nach der ersten Einschaltstufe | hält den Systembus beim Trennen großer Ströme in den Grenzen von U1, U3 und U4 |
| A4-02 | `D2` | Minus über eigene Fläche auf In2, dünne Bahn entfällt | Stoßstrom der Schutzdiode |
| A4-03 | `R7`–`R10`, `R400`, `C251` | 100 Ω, 4,7 kΩ, 33 nF | Motion-Gate schaltet flacher; schnellere Strommessung für den Abbruch durch die Firmware |
| A4-04 | `U3`, `U4`: `D501`, `D502`, `C21`, `C26` | Schutzdioden an den Eingängen, 1 µF statt 100 nF, gedreht mit kurzer breiter Zuleitung | Überspannung beim Trennen von Kurzschlüssen |
| A4-05 | Strommessung `U2`: `R502`, `R503`, `C502`, `C503`, `C11` | Filter 4,7 Ω/100 nF C0G in beiden Leitungen, 10 nF am Baustein | Flankensteilheit an den Messeingängen |
| A4-06 | Versorgung `U1`: `R504`, `D503`, `C1`, `C504` | 100 Ω, Schottkydiode von MAIN_COMMON, 1 µF dahinter, 1 µF am Akkueingang | U1 bleibt bei Kurzschluss am Systembus versorgt |
| A4-07 | `MAIN_EN`: `R29`, `R417`, `C505` | 22 kΩ, 10 nF; Leitung nicht mehr unter SYS_BUS_P | Störfestigkeit und Kriechströme |
| A4-08 | `U30`: `D504`, `C300`, `D64` entfällt | Versorgung über Diode, 4,7 µF in 1210 | Ausgang bleibt bei Kurzschluss am Motion-Bus unter dem Eingang |
| A4-09 | Treiberabgriffe `U1`, `U2`, `R505` | zweite Durchkontaktierungen, zweiter Weg zur Source-Fläche, `R34` aus zwei Widerständen | einzelne gerissene Verbindung nimmt dem Treiber nicht mehr das Gate |
| A4-10 | `U2`: `C506`, `R519`–`R521` | zweiter Stützkondensator, 10 kΩ und 2 × 1 kΩ an den Logikleitungen | Schaden an U2 trifft die 3,3-V-Logik nicht mehr |
| A4-11 | Stopp-Schleife `J22`, `R401`, `R239`, `R238`/`R506`, `C243`, `R402`, `U28`, `U29` | Stecker mit Schraubflansch am unteren Rand, Masse in der Mitte; Rücklesung vor `U61`; Eingänge getauscht; 2,2 µF | keine Verwechslung, Kontaktprellen, weniger verdeckte Einzelfehler |
| A4-12 | Löschwege `U27`, `U23`, `ESP_CHIP_EN`: `R507`–`R509`, `C507`–`C510`, `R219` entfällt | RC-Glieder am Baustein, 33 kΩ, Stützkondensator; `R218` neben den ESP32 | Störungen löschen die Freigabe nicht mehr |
| A4-13 | `R510`–`R518`, Vias der Freigabe- und Weckkette | Ableitwiderstände unmittelbar an den Empfängern; zweites Via neben fast jedem einzelnen Via und zweites Masse-Via an den Bausteinen | offene Verbindung bedeutet „aus“, ein gerissenes Via bleibt ohne Folge |
| A4-14 | Taster `J20` | Stecker mit Schraubflansch am unteren Rand | verriegelt, nicht verwechselbar, Schraubweg von `J2` frei |
| A4-15 | Eingänge des ESP32: `C511`, `C512`, `R526`–`R528`; `C248`, `C250`–`C253`, `C405` | Filterkondensatoren an die Pins, Reihenwiderstände in den Fühlerleitungen und CAN_RX, breite 3,3-V-Zuleitung | Messruhe, Schutz bei Schluss gegen 42 V |
| A4-16 | Dienststecker `J21` (`R530`–`R532`, `D505`–`D508`), `J23` | Schutzdioden und Reihenwiderstände; `J23` bleibt unbestückt | statische Entladung, Verwechslung |
| A4-17 | CAN: `R529`, `D40`, `C245`, `R245` | eigener Massewiderstand je Stecker; `D40` unbestückt; Schirmableitung 4,7 nF/1 kV und 1 MΩ/400 V am Stecker | kein Armstrom über die CAN-Masse, Fremdspannung |
| A4-18 | Messpunkte: `R522`–`R525`, `TP41`–`TP46` | 10 kΩ vor TP3, TP4, TP7, TP8; sechs neue Messpunkte; Abstand zu fremden Lötflächen | gefahrloses Messen |
| A4-19 | `D509` | Klemmung 5,1 V an AON_3V3 | Ausfall des Dauerreglers zerstört nicht die Wecklogik |
| A4-20 | Werte und Bestellnummern | `U17`, `R215`, Teiler von `U3`/`U4`, Analogeingänge, Bremschopper, lieferbare Nummern, weiche Kondensatoranschlüsse | siehe Listen im Skript |
| A4-21 | Kupfer | `D1`, Kühlflächen `U3`/`U4`, `R200` an den Anfang der Dauerversorgung, Randschiene, Rückleiter und Elkos des Choppers, Messflächen `RSH1`/`RSH2`, 3,3-V-Fläche des ESP32, Masse von `U12`, `C22` und `C27` | Stromtragfähigkeit, Wärme, Fehlerfälle |
| A4-22 | Fertigung | Bohrungen 0,30 statt 0,20 mm, Vias neben die Lötflächen, geteilte Lotpaste, kleine Bauteile nur über eine 0,5 mm breite Bahn an großen Flächen | Löten und Machbarkeit |
| A4-23 | Abstände | 42 V: 0,5 mm an Lötflächen und Flächen, 0,3 mm unter Lack, 2 mm zum Rand; Ringe um die Befestigungslöcher | Kriech- und Luftstrecken |
| A4-24 | Aufdruck | Funktion, Spannung und Polung an Steckern, Schraubseite der Klemmen, Bezeichner am Bauteil | Montage und Messung |
| A4-25 | Regeln und Nachweise | BATT_N-Bezugsmassen in eigener Prüfgruppe, Liste aller Kupferinseln der Leistungsnetze | Fehler in der Masseführung fallen auf |

## Nicht aufgenommen

Zweite 46-V-Abschaltung mit eigener Referenz, zweikanalige Stopp-Schleife, zweiter Motion-Schalter, Sperr-MOSFET an `U3`/`U4`, zwei begrenzte 5-V-Zweige, Gatter mit Schmitt-Eingängen, getrennte Fehlermeldungen von `U2` und `U5`: neue Schutzfunktionen oder neue Topologie, vorgemerkt für die nächste Fassung.
