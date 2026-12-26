# Änderungsliste Rev A4 gegenüber Rev A3

Freigabe zum Zeichnen: Projektinhaber, 2026-12-23. Die genaue Aufstellung aller Werte, Bestellnummern und Netze steht in `werkzeuge/a4_schritt1_schaltplan.py`; hier stehen Zweck und Grund.

| Kennung | Stelle | Änderung | Grund |
|---|---|---|---|
| A4-01 | Systembus: `C501`, `R501` | Elko 220 µF/100 V mit 0,15 Ω in Reihe; Elko von Hand nach der ersten Einschaltstufe | hält den Systembus beim Trennen großer Ströme in den Grenzen von U1, U3 und U4 |
| A4-02 | `D2` | Minus über eigene Fläche auf In2, dünne Bahn entfällt | Stoßstrom der Schutzdiode |
| A4-03 | `R7`–`R10`, `R400`, `C251` | 100 Ω, 4,7 kΩ, 33 nF | Motion-Gate schaltet flacher; schnellere Strommessung für den Abbruch durch die Firmware |
| A4-04 | `U3`, `U4`: `D501`, `D502`, `C21`, `C26` | Schutzdioden an den Eingängen, 1 µF statt 100 nF, gedreht mit kurzer breiter Zuleitung | Überspannung beim Trennen von Kurzschlüssen |
| A4-05 | Strommessung `U2`: `R502`, `R503`, `C502`, `C503`, `C11` | Filter 4,7 Ω/100 nF C0G in beiden Leitungen, 10 nF am Baustein | Flankensteilheit an den Messeingängen; verschiebt die Strommessung, siehe „Folgen für die Firmware“ |
| A4-06 | Versorgung `U1`: `R504`, `D503`, `C1`, `C504` | 100 Ω, Schottkydiode von MAIN_COMMON, 1 µF dahinter, 1 µF am Akkueingang | U1 bleibt bei Kurzschluss am Systembus versorgt |
| A4-07 | `MAIN_EN`: `R29`, `R417`, `C505` | 22 kΩ, 10 nF; Leitung nicht mehr unter SYS_BUS_P | Störfestigkeit und Kriechströme |
| A4-08 | `U30`: `D504`, `C300`, `D64` entfällt | Versorgung über Diode, 4,7 µF in 1210 | Ausgang bleibt bei Kurzschluss am Motion-Bus unter dem Eingang |
| A4-09 | Treiberabgriffe `U1`, `U2`, `R505` | zweite Durchkontaktierungen, zweiter Weg zur Source-Fläche, `R34` aus zwei Widerständen | einzelne gerissene Verbindung nimmt dem Treiber nicht mehr das Gate |
| A4-10 | `U2`: `C506`, `R519`–`R521`, `R230` | zweiter Stützkondensator, 10 kΩ und 2 × 1 kΩ an den Logikleitungen, Pull-up 47 kΩ | begrenzt den Strom in die 3,3-V-Logik, wenn U2 ausfällt (keine Klemmung); eine Brücke zwischen Pin 3 und 4 von U2 schaltet weiter ab |
| A4-11 | Stopp-Schleife `J22`, `R401`, `R239`, `R238`/`R506`, `C243`, `R402`, `U28`, `U29` | Stecker mit Schraubflansch und zwei Schraublöchern, Front bündig am unteren Rand, Masse in der Mitte; Rücklesung vor `U61`; Eingänge getauscht; 2,2 µF | keine Verwechslung, Kontaktprellen, weniger verdeckte Einzelfehler |
| A4-12 | Löschwege `U27`, `U23`, `ESP_CHIP_EN`: `R507`–`R509`, `R535`, `R537`, `C507`–`C510`, `R219` entfällt | RC-Glieder am Baustein, Ableitwiderstände 33 und 100 kΩ, Stützkondensator; `R218` neben den ESP32 | Störungen löschen die Freigabe nicht mehr |
| A4-13 | `R510`–`R518`, `R534`, `R536`, `R538`, Freigabeleitung `MOTION_GATE_EN`, einzelne Vias | Ableitwiderstände unmittelbar an den Empfängern; je 1 kΩ im Wecksignal vor `U50` und `U54`; 0,5 mm zwischen Freigabe und dauernd hohen Leitungen; zweites Via neben fast jedem einzelnen Via der Freigabe-, Weck-, Gate- und Chopperleitungen | eine offene Freigabeleitung bedeutet „aus“; eine Brücke zu 3,3 V hält weder Antriebe noch Hauptschalter ein; ein gerissenes Via bleibt an den doppelten Stellen ohne Folge |
| A4-14 | Taster `J20` | Stecker mit Schraubflansch und zwei Schraublöchern, Front bündig am unteren Rand | verriegelt, nicht verwechselbar, Schraubweg von `J2` frei |
| A4-15 | Eingänge des ESP32: `C511`, `C512`, `R526`–`R528`; `C248`, `C250`–`C253`, `C405` | Filterkondensatoren an die Pins, Reihenwiderstände in den Fühlerleitungen und CAN_RX, breite 3,3-V-Zuleitung | Messruhe, Schutz bei Schluss gegen 42 V |
| A4-16 | Dienststecker `J21` (`R530`–`R533`, `D505`–`D508`), `J23` | Schutzdioden und Reihenwiderstände; `J23` bleibt unbestückt | statische Entladung, Verwechslung |
| A4-17 | CAN: `R529`, `D40`, `C245`, `R245` | eigener Massewiderstand je Stecker; `D40` unbestückt; Schirmableitung 4,7 nF/1 kV und 1 MΩ/400 V am Stecker | kein Armstrom über die CAN-Masse, Fremdspannung |
| A4-18 | Messpunkte: `R522`–`R525`, `TP41`–`TP46` | 10 kΩ vor TP3, TP4, TP7, TP8; sechs neue Messpunkte; Abstand zu fremden Lötflächen | gefahrloses Messen |
| A4-19 | `D509`, `R202` | Klemmung 5,1 V an AON_3V3; 178 kΩ, die Dauerversorgung liegt damit bei 3,24 bis 3,55 V | Ausfall des Dauerreglers zerstört nicht die Wecklogik; Schwelle von `U16` sicher erreicht |
| A4-20 | Werte und Bestellnummern | `U17`, `R215`, Teiler von `U3`/`U4`, Analogeingänge, Bremschopper, lieferbare Nummern, weiche Kondensatoranschlüsse | siehe Listen im Skript |
| A4-21 | Kupfer | `D1`, Kühlflächen `U3`/`U4`, `R200` an den Anfang der Dauerversorgung, Randschiene, Rückleiter und Elkos des Choppers, Messflächen `RSH1`/`RSH2`, 3,3-V-Fläche des ESP32, Masse von `U12`, `C22` und `C27` | Stromtragfähigkeit, Wärme, Fehlerfälle |
| A4-22 | Fertigung | Bohrungen 0,30 statt 0,20 mm, Vias neben die Lötflächen, geteilte Lotpaste, kleine Bauteile nur über eine 0,5 mm breite Bahn an großen Flächen | Löten und Machbarkeit |
| A4-23 | Abstände | 42 V: 0,5 mm an Lötflächen und Flächen, 0,3 mm unter Lack, 2 mm zum Rand; Ringe um die Befestigungslöcher | Kriech- und Luftstrecken |
| A4-24 | Aufdruck | Funktion, Spannung und Polung an Steckern, Schraubseite der Klemmen, Punkt und „1“ an den vier großen Schutzdioden, Bezeichner am Bauteil, Revision im Schriftfeld | Montage und Messung |
| A4-25 | Regeln und Nachweise | BATT_N-Bezugsmassen in eigener Prüfgruppe, Liste aller Kupferinseln der Leistungsnetze | Fehler in der Masseführung fallen auf |
| A4-26 | Taster-Baustein `U16`: `C204` | 2,2 µF statt 1 µF, gleiche Bauform, Kupfer unverändert (Projektinhaber, 2026-12-24) | bei gehaltenem Taster trennt die Hardware erst nach 8,8 bis 23,3 s statt 4,0 bis 10,6 s; bis dahin liegen die Arme |

## Folgen für die Firmware

Die Firmware für A3 passt nicht zu A4. Vor dem ersten Aufspielen sind nachzuführen:

| Stelle | A3 | A4 |
|---|---|---|
| Teiler `SYS_BUS_ADC`, `MOTION_BUS_ADC` | 1/23 | 1/31,65 (Last 100 kΩ eingerechnet), Bereich 6 dB |
| Vorwiderstand der Fühler `TH20`, `TH21`, J15 | 10 kΩ | 47 kΩ, Bereich 2,5 dB |
| Akkuspannung am `INA228` | ohne Faktor | × 1,015 (`R225` = 15 kΩ) |
| Motion-Strom `MOTION_IMON_ADC` | 10,465 mV/A, Nullpunkt 0 | 9,995 mV/A, Nullpunkt +17 mV; Bereich 2,5 dB |
| Rücklesung der Stopp-Schleife (IO47) und Hauptfehler (IO35) | eine Abtastung | zwei gleiche Abtastungen |
| Ladestromsensor an `J24` | Ruhewert 1,65 V | Ruhewert unter 1,4 V nötig (`IO8` beim Start) |
| Freigabespeicher `U27` | – | Takt frühestens 10 µs nach Freigabe der Löschleitung |

## Nicht aufgenommen

Für die nächste Fassung vorgemerkt, weil es neue Schutzfunktionen, eine neue Topologie oder ein größerer Umbau wäre:

- Not-Halt und Antriebe: zweikanalige Stopp-Schleife, zweiter Motion-Schalter, Wirkung des Stopps auf den Hauptschalter, schnelle Entladung des Motion-Busses, getrennte Fehlermeldungen von `U2` und `U5`, Gatter mit Schmitt-Eingängen, Klemmdioden an den Meldeleitungen von `U2`.
- Bremschopper: zweite 46-V-Abschaltung mit eigener Referenz, Temperaturabschaltung unabhängig von `U32`, Fühler von `J14` am ESP32, Rücklesung der Schaltspannung, Überwachung der 10-V-Schiene, zweite Verbindung zwischen Chopper-Masse und Rückleiter, Sicherungswiderstand in der Fühlerleitung.
- Versorgung: Sperr-MOSFET an `U3`/`U4`, kräftigere Dioden an deren Ausgängen, zwei begrenzte 5-V-Zweige, Verpol- und Überspannungsschutz an `J11`, Strommessung der Wandlerausgänge, zusätzliche Diode vom Systembus zur Chopper-Versorgung.
- Akku und Hauptschalter: RC-Glied am Akkueingang, überwachter Spannungsabfall, Messabgriffe von `U1` unmittelbar an `Q4` bis `Q6`, Eingang für die Akkutemperatur, Abschaltleitung zur Ladestation, Logikmasse nicht unter dem Akkukupfer.
- Mechanik und Messen: Schraublöcher und verschiedene Polzahlen an `J7` bis `J18`, Temperaturfühler an den Klemmen, Messpunkte für die Gate- und die Bootstrapspannung, Pull-ups an `TP38` bis `TP40`, doppelte Fußpunktwiderstände `R36` und `R63`, `C400` aus zwei Teilen.

Offener Wert: `C4` an `U1` bleibt 1 nF. Nach dem Kurzschlussversuch an der Prüfplatine ist zu entscheiden, ob er auf 22 nF C0G geändert wird (C0805C223J5GACTU, gleicher Platz).
