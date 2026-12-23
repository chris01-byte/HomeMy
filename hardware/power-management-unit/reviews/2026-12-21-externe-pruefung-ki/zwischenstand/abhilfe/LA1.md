# Gemeinsame Abhilfe für den Leistungsteil (Prüfer LA1, ngspice)

Stand 22.12.2026. Alle Zahlen sind gerechnet; an der Platine ist nichts gemessen. „Typisch“ heißt mittlere Quelle (40,8 mΩ, 0,96 µH), mittlere Bausteine, 42 V. „Ungünstig“ ist der schlechteste Wert aus den Ecken (steife Quelle mit schnellen Halbleitern, weiche Quelle mit langsamen), mit und ohne Wandler und Antriebe, oder aus 60 bis 100 Zufallsziehungen.

## 1 Ergebnis in Kürze

1. Ein gemeinsamer Satz von Änderungen ist möglich. Der Kern sind ein gedämpfter Elko am Systembus (220 µF mit 0,15 Ω), 100 Ω an R7 bis R10, je eine Klemmdiode an IN von U3 und U4, größere Kondensatoren an C1, C21 und C26, ein kleines Filter an den Messeingängen von U2 und eine Abbruchregel in der Firmware (K1 bis K11).
2. Mit dem Kern halten alle geforderten Ereignisse die Grenzwerte mit mindestens 10 % Reserve ein, bis auf den Kurzschluss unmittelbar am Systembus. Ausnahmen mit kleiner Folge stehen in Abschnitt 9.
3. Für den Kurzschluss unmittelbar am Systembus braucht U1 einen Zusatz: VS über 100 Ω mit Kondensator und Diode, Widerstände und Schottkydioden an den Messeingängen, Q1 bis Q3 mit verstärkter SOA (Z1 bis Z4). Dann bleibt U1 innerhalb seiner Grenzen und schaltet ab. IN von U3 und U4 fällt trotzdem auf bis zu −7,6 V (erlaubt −0,3 V). Das verhindert kein geprüfter Baustein; die Platine gilt danach als beschädigt.
4. Die Bausteine gehören zusammen. Einzeln schaden mehrere: Der Elko allein zieht SRC von U2 beim Klemmenkurzschluss auf −59 statt −39 V, 100 Ω allein heben den Eingang der eFuses auf 68,6 V, C1 = 1 µF allein hebt VS von U1 bei einem Kurzschluss auf der Platine auf bis zu 81 V.
5. Ohne Kupferänderung (Satz O, mit einem von Hand verdrahteten Elko) halten Stopp, Rückspeisung, Wackelkontakt, Freigabe auf Kurzschluss, Kurzschluss an J9 und J10 und an Motorkabeln ab 0,3 m Länge. Nicht beherrscht werden der Kurzschluss direkt an den Klemmen J3 bis J6 (eFuse-Eingang 64 V typisch, 85 V ungünstig; Flanke 100 V/µs), an J8 (nur Flanke, 83 V/µs) und auf der Platine.
6. Der breite Anschluss von D2 ist für die Grenzwerte nicht mehr nötig, wenn U3 und U4 eigene Klemmdioden haben. Er bleibt trotzdem sinnvoll, sobald das Layout offen ist.
7. A01 (höchstens 100 µF am Systembus) ist nur die Vorgabe für den ersten Einschaltversuch, keine Grenze der Platine. 234 µF sind für Q1 bis Q3 unkritisch (Ausnutzung der SOA höchstens 0,23). Die Annahme muss geändert werden.

## 2 Modell und Prüfung

- Gesamtmodell in ngspice-42: 45 bis 50 Anschlüsse der Kupferflächen mit allen Kopplungen (Matrix aus der Feldrechnung U02, 2 MHz, um 21 Anschlüsse erweitert), Messleitungen, Transistormodelle nach Datenblatt, eigene Verhaltensmodelle für U1, U2, U3, U4 mit den in W03 an Messkurven geeichten Zeiten und Schwellen, Messstrecke A–C 0,63 mΩ/0,7 nH.
- Verkleinertes Modell der Akkuschleife für Stopp, Rückspeisung und Wackelkontakt (0,3 s je Lauf) für die Streuungsrechnung.
- Matrix und Schaltungsauszug selbst geprüft: symmetrisch, positiv definit; sechs Schleifen mit eigenem 0,5-mm-Raster auf 2 bis 10 % bestätigt. Die Matrix zeigt D2 fälschlich breit angeschlossen; die dünne Bahn (82 mΩ) ist hier ergänzt. Mit der 50-kHz-Matrix bleibt Satz K innerhalb der Grenzen (SRC −21 V, Flanke 51 V/µs, IN 57 V, VS 65 V).

| Bekanntes Ergebnis | Quelle | dieses Modell |
|---|---|---|
| Stopp aus 45 A, 37 V: Systembus höchstens 46,3 V, VS mindestens 33,9 V, U1 sperrt nicht | W03 | 45,3 V; 33,3 V; sperrt nicht |
| Stopp aus 100 A, 37 V: Systembus 53,2 V, U1 sperrt nach 9,4 µs | W03 | 53,7 V; 8,1 µs |
| Klemmenkurzschluss: Rückstrom durch U3 133 A, Abschaltstrom 271 A, VS 8,7 bis 58,2 V, Eingang U3 64,4 V | W03 | 130 A; 257 A; 8,4 bis 57,9 V; 65,4 V |
| Klemmenkurzschluss: SRC von U2 −37 bis −49 V (U02), Median −50 V (W03) | U02, W03 | typisch −39 V, Median von 40 Ziehungen −28 V |
| Kurzschluss am Systembus, Motion aus: VS −11,7 V, Akkustrom 326 A, 1,7 µs unter der Rücksetzschwelle | W03 | −13,8 V; 328 A; 1,8 µs |
| Freigabe auf Kurzschluss, 1 m, 118 A: SRC −44,6 V mit 10 Ω, −13,7 V mit 47 Ω | U02 | −37,8 V; −12,5 V |
| Anteil der Stopps mit VS unter −1 V aus 30/45/60/80/100 A: 4/28/38/37/40 % | W03 | 5/50/50/43/35 % (je 60 Ziehungen) |
| Motion-Rampe mit Abbruch 15 A/0,2 ms, 97 °C Fahne: 138 °C, einer allein 162 °C | T04-03 | 147 °C; 170 °C |

SRC wird hier weniger negativ als in W03, die Flanke an CS− steiler (Median 126 statt 92 V/µs, weil der Eintritt des Kurzschlusses mitzählt). Für Satz K ist das unerheblich: SRC behält mindestens 14 V Abstand.

## 3 Verwendete Grenzwerte

| Baustein | Grenze | Fundstelle |
|---|---|---|
| U1 LM74930-Q1 | VS, CS+, CS−, ISCP, C −1 bis 70 V; A −65 bis 70 V; CS+ und ISCP gegen CS− ±0,3 V; OUT gegen VS −65 bis 16,5 V; CAP gegen A und OUT höchstens 85 V; C gegen A höchstens 85 V; Rücksetzschwelle VS 2,1 bis 2,7 V | SNOSDF6, S. 5 und 6 |
| U2 TPS4811-Q1 | VS, CS+, CS−, ISCP −1 bis 100 V; SRC −30 bis 100 V; PD, PU, BST gegen SRC −0,3 bis 16 V; CS+ gegen CS− ±0,3 V, dabei höchstens 100 mA für 1 ms; Flanke an den Drain-Eingängen 60 V/µs | SLUSEE5E, S. 7 |
| U3, U4 TPS2663 | IN, OUT −0,3 bis 67 V; IN 75 V für 10 ms nur bei 25 °C | SLVSE94G, S. 5 |
| U11 INA228 | IN+, IN−, VBUS −0,3 bis 85 V, 5 mA je Pin | SLYS021A, S. 3 |
| U30 TPS7A4001 | IN −0,3 bis 105 V; OUT höchstens 0,3 V über IN | SBVS162B, S. 4 |
| Q1 bis Q10 | 100 V, 175 °C; SOA Bild 3: bei 42 V und 25 °C für 1/10 ms ASF 20/7 A, 1R4-ASE 55/26 A, 1R0-ASE 100/42 A | Nexperia 20.10.2025, S. 3 und 4 |
| D1, D2 PTVS1-043C-H | Durchbruch 48 bis 53 V, 56 V typisch bei 1 kA (8/20 µs); keine Angabe zur Haltespannung | Bourns, S. 2 |

Dazu gelten MAIN-001 (Rückstromsperre, Neustart nur über den Taster, drei Transistoren je Bank), MOT-001 (Freigabe nach Fehler nur durch den ESP32), BAT-003 (keine Rückspeisung in den Akku) und E4c (Sofort-Stopp, „der Rechner läuft weiter“). Beide Sätze halten sie ein. Die Rückstromsperre von U1 über den Pin MODE abzuschalten wäre der einfachste Weg gegen die negativen Spitzen, ist aber nach MAIN-001 und BAT-003 nicht erlaubt.

## 4 Ereignistabelle: heute, mit Satz K, mit Satz O

„hält“: mindestens 10 % Reserve zum Grenzwert (bei Temperaturen 10 % der zulässigen Erwärmung). „hält knapp“: unter dem Grenzwert, aber weniger Reserve. „> 500“: der genaue Wert ist numerisch unscharf. Beim Stopp ist „typisch“ der Median der Ziehungen mit 27,5 bis 42 V.

| Ereignis | Größe | Grenze | heute typ. | heute ungünstig | K typ. | K ungünstig | Urteil K | O typ. | O ungünstig | Urteil O |
|---|---|---|---|---|---|---|---|---|---|---|
| Stopp aus 5 A | Akkueingang an RSH1 und VS von U1, tiefster Wert | ≥ −1 V | 34,9 V | 28,0 V | 34,7 V | 28,3 V | hält | 34,7 V | 28,3 V | hält |
| Stopp aus 25 A | Akkueingang an RSH1 und VS von U1, tiefster Wert | ≥ −1 V | 32,0 V | −15,4 V | 33,8 V | 27,5 V | hält | 33,8 V | 27,5 V | hält |
| Stopp aus 45 A | Akkueingang an RSH1 und VS von U1, tiefster Wert | ≥ −1 V | −6,7 V | −53,5 V | 33,0 V | 26,7 V | hält | 33,0 V | 26,7 V | hält |
| Stopp aus 45 A | IN von U3/U4, höchster Wert | ≤ 67 V | 50,3 V | 58,5 V | 40,2 V | 47,1 V | hält | 40,2 V | 47,1 V | hält |
| Stopp aus 45 A | PC-Abgang ohne Strom | E4c: Rechner läuft weiter | 0,77 ms | 5,1 ms | 0,75 ms | 0,8 ms | – | 0,75 ms | 0,8 ms | – |
| Stopp aus 60 A | Akkueingang an RSH1 und VS von U1, tiefster Wert | ≥ −1 V | −10,3 V | −54,0 V | 32,4 V | 25,9 V | hält | 32,4 V | 25,9 V | hält |
| Stopp aus 60 A | IN von U3/U4, höchster Wert | ≤ 67 V | 55,6 V | 67,1 V | 41,9 V | 49,0 V | hält | 42,0 V | 49,0 V | hält |
| Stopp aus 60 A | PC-Abgang ohne Strom | E4c: Rechner läuft weiter | 0,80 ms | 7,3 ms | 0,75 ms | 0,8 ms | – | 0,75 ms | 0,8 ms | – |
| Stopp aus 80 A | Akkueingang an RSH1 und VS von U1, tiefster Wert | ≥ −1 V | −7,2 V | −55,9 V | 31,3 V | 24,9 V | hält | 31,3 V | 24,9 V | hält |
| Stopp aus 80 A | IN von U3/U4, höchster Wert | ≤ 67 V | 58,6 V | 71,8 V | 44,4 V | 52,6 V | hält | 44,4 V | 52,6 V | hält |
| Stopp aus 80 A | PC-Abgang ohne Strom | E4c: Rechner läuft weiter | 4,18 ms | 7,1 ms | 0,75 ms | 0,8 ms | – | 0,75 ms | 0,8 ms | – |
| Stopp aus 110 A | Akkueingang an RSH1 und VS von U1, tiefster Wert | ≥ −1 V | 16,4 V | −54,0 V | 29,6 V | 23,4 V | hält | 29,6 V | 23,4 V | hält |
| Stopp aus 110 A | IN von U3/U4, höchster Wert | ≤ 67 V | 61,6 V | 76,3 V | 48,4 V | 59,7 V | hält | 48,2 V | 60,8 V | hält knapp |
| Stopp aus 110 A | PC-Abgang ohne Strom | E4c: Rechner läuft weiter | 4,33 ms | 7,1 ms | 0,75 ms | 0,8 ms | – | 0,75 ms | 0,8 ms | – |
| Überstromabschaltung U2 (61 A) | SRC von U2 | ≥ −30 V | 20 V | 14 V | 35 V | 35 V | hält | 35 V | 35 V | hält |
| Stopp aus 110 A | SRC von U2 | ≥ −30 V | 3 V | −14 V | 29 V | 21 V | hält | 29 V | 21 V | hält |
| Stopp aus 110 A | Flanke an CS− von U2 (33 ns) | ≤ 60 V/µs | 54 V/µs | 83 V/µs | 6 V/µs | 8 V/µs | hält | 8 V/µs | 13 V/µs | hält |
| Kurzschluss J3/J4 an der Klemme | SRC von U2 | ≥ −30 V | −39 V | −63 V | 0 V | −16 V | hält | 0 V | −16 V | hält |
| Kurzschluss J3/J4 an der Klemme | Flanke an CS− von U2 (33 ns) | ≤ 60 V/µs | 150 V/µs | > 500 V/µs | 29 V/µs | 48 V/µs | hält | 100 V/µs | 237 V/µs | überschritten |
| Kurzschluss J3/J4 an der Klemme | IN von U3/U4 | ≤ 67 V | 65,6 V | 87,1 V | 53,7 V | 58,8 V | hält | 64,4 V | 84,7 V | überschritten |
| Kurzschluss J3/J4 an der Klemme | VDS von Q7/Q8 | ≤ 100 V | 73 V | 110 V | 46 V | 61 V | hält | 50 V | 69 V | hält |
| Kurzschluss J3/J4 an der Klemme | VS, CS−, CS+, ISCP von U1, tiefster Wert | ≥ −1 V | 8,4 V | −2,6 V | 12,8 V | 6,6 V | hält | 13,6 V | 7,2 V | hält |
| Kurzschluss J3/J4 an der Klemme | VS von U1, höchster Wert | ≤ 70 V | 58 V | 74 V | 54 V | 62 V | hält | 57 V | 70 V | hält knapp |
| Kurzschluss J3/J4 an der Klemme | PD gegen SRC von U2 | ≤ 16 V | 12,7 V | 15,1 V | 12,2 V | 13,6 V | hält | 12,1 V | 13,6 V | hält |
| Kurzschluss J3/J4 an der Klemme | CS+ gegen CS− von U1 | ≤ ±0,3 V | 1,9 V | 4,4 V | 0,1 V | 0,8 V | überschritten | 0,6 V | 1,4 V | überschritten |
| Kurzschluss J3/J4 an der Klemme | Rückstrom durch U3 | kein Wert von TI | 129 A | 249 A | 136 A | 235 A | – | 132 A | 232 A | – |
| Kurzschluss J3/J4, 0,3 m Kabel | SRC von U2 | ≥ −30 V | −8 V | −51 V | 13 V | 4 V | hält | 13 V | 5 V | hält |
| Kurzschluss J3/J4, 0,3 m Kabel | Flanke an CS− von U2 (33 ns) | ≤ 60 V/µs | 61 V/µs | 157 V/µs | 15 V/µs | 22 V/µs | hält | 20 V/µs | 35 V/µs | hält |
| Kurzschluss J3/J4, 0,3 m Kabel | IN von U3/U4 | ≤ 67 V | 56,7 V | 61,6 V | 52,3 V | 54,5 V | hält | 55,4 V | 59,5 V | hält |
| Kurzschluss J3/J4, 0,3 m Kabel | VDS von Q7/Q8 | ≤ 100 V | 42 V | 95 V | 35 V | 44 V | hält | 36 V | 45 V | hält |
| Kurzschluss J3/J4, 0,3 m Kabel | VS, CS−, CS+, ISCP von U1, tiefster Wert | ≥ −1 V | 28,1 V | 28,1 V | 28,4 V | 28,4 V | hält | 28,8 V | 28,8 V | hält |
| Kurzschluss J3/J4, 1 m Kabel | SRC von U2 | ≥ −30 V | 5 V | −44 V | 24 V | 5 V | hält | 24 V | 5 V | hält |
| Kurzschluss J3/J4, 1 m Kabel | Flanke an CS− von U2 (33 ns) | ≤ 60 V/µs | 54 V/µs | 107 V/µs | 8 V/µs | 17 V/µs | hält | 10 V/µs | 24 V/µs | hält |
| Kurzschluss J3/J4, 1 m Kabel | IN von U3/U4 | ≤ 67 V | 54,5 V | 58,7 V | 50,2 V | 53,7 V | hält | 49,8 V | 55,5 V | hält |
| Kurzschluss J3/J4, 1 m Kabel | VDS von Q7/Q8 | ≤ 100 V | 34 V | 87 V | 22 V | 48 V | hält | 22 V | 47 V | hält |
| Kurzschluss J3/J4, 1 m Kabel | VS, CS−, CS+, ISCP von U1, tiefster Wert | ≥ −1 V | 33,1 V | −1,5 V | 34,8 V | 30,5 V | hält | 35,2 V | 31,3 V | hält |
| Kurzschluss J3/J4, 3 m Kabel | SRC von U2 | ≥ −30 V | 7 V | −3 V | 28 V | 28 V | hält | 28 V | 28 V | hält |
| Kurzschluss J3/J4, 3 m Kabel | Flanke an CS− von U2 (33 ns) | ≤ 60 V/µs | 54 V/µs | 85 V/µs | 6 V/µs | 7 V/µs | hält | 8 V/µs | 10 V/µs | hält |
| Kurzschluss J3/J4, 3 m Kabel | IN von U3/U4 | ≤ 67 V | 54,7 V | 55,3 V | 49,9 V | 49,9 V | hält | 49,2 V | 49,2 V | hält |
| Kurzschluss J3/J4, 3 m Kabel | VDS von Q7/Q8 | ≤ 100 V | 36 V | 49 V | 17 V | 17 V | hält | 16 V | 16 V | hält |
| Kurzschluss J3/J4, 3 m Kabel | VS, CS−, CS+, ISCP von U1, tiefster Wert | ≥ −1 V | 17,4 V | −0,8 V | 37,8 V | 37,8 V | hält | 37,9 V | 37,9 V | hält |
| Kurzschluss J8 | SRC von U2 | ≥ −30 V | −6 V | −22 V | 22 V | 20 V | hält | 21 V | 20 V | hält |
| Kurzschluss J8 | Flanke an CS− von U2 (33 ns) | ≤ 60 V/µs | 83 V/µs | 204 V/µs | 13 V/µs | 19 V/µs | hält | 83 V/µs | 172 V/µs | überschritten |
| Kurzschluss J8 | IN von U3/U4 | ≤ 67 V | 59,5 V | 65,1 V | 52,3 V | 54,2 V | hält | 55,2 V | 58,0 V | hält |
| Kurzschluss J8 | VDS von Q7/Q8 | ≤ 100 V | 47 V | 71 V | 29 V | 35 V | hält | 30 V | 36 V | hält |
| Kurzschluss J8 | VS, CS−, CS+, ISCP von U1, tiefster Wert | ≥ −1 V | 19,6 V | −1,2 V | 24,0 V | 22,0 V | hält | 24,3 V | 21,6 V | hält |
| Kurzschluss J9 | IN von U3 | ≤ 67 V | 61,1 V | 73,8 V | 49,6 V | 51,4 V | hält | 49,3 V | 53,7 V | hält |
| Kurzschluss J9 | OUT von U3 | ≥ −0,3 V | −13 V | −13 V | −15 V | −15 V | überschritten | −15 V | −15 V | überschritten |
| Kurzschluss J10 | IN von U4 | ≤ 67 V | 57,5 V | 59,5 V | 47,7 V | 51,2 V | hält | 47,6 V | 54,0 V | hält |
| Freigabe auf Kurzschluss, 1 m | SRC von U2 | ≥ −30 V | −38 V | −52 V | −7 V | −9 V | hält | −7 V | −9 V | hält |
| Freigabe auf Kurzschluss, 1 m | VDS von Q7/Q8 | ≤ 100 V | 81 V | 99 V | 52 V | 54 V | hält | 52 V | 54 V | hält |
| Freigabe auf Kurzschluss, 1 m | IN von U3/U4 | ≤ 67 V | 59,1 V | 68,0 V | 54,3 V | 59,3 V | hält | 53,2 V | 56,5 V | hält |
| Freigabe auf Kurzschluss, 0,3 m | SRC von U2 | ≥ −30 V | −36 V | −49 V | −6 V | −8 V | hält | −6 V | −7 V | hält |
| Freigabe auf Kurzschluss, 0,3 m | VDS von Q7/Q8 | ≤ 100 V | 79 V | 97 V | 50 V | 50 V | hält | 50 V | 52 V | hält |
| Freigabe auf Kurzschluss, 0,3 m | IN von U3/U4 | ≤ 67 V | 59,1 V | 67,9 V | 54,3 V | 60,0 V | hält | 53,3 V | 56,5 V | hält |
| Überstromabschaltung U1 (110 A) | VS von U1 | ≤ 70 V | 55 V | 58 V | 40 V | 41 V | hält | 56 V | 59 V | hält |
| Überstromabschaltung U1 (110 A) | CS+ gegen CS− von U1 | ≤ ±0,3 V | 0,7 V | 1,1 V | 0,2 V | 0,3 V | hält knapp | 0,3 V | 0,3 V | hält knapp |
| Kurzschluss am Systembus auf der Platine, Motion aus | VS von U1, tiefster Wert | ≥ −1 V | −12 V | −14 V | 36 V | 36 V | hält | −8 V | −13 V | überschritten |
| Kurzschluss am Systembus auf der Platine, Motion aus | VS unter 2,1 V (Rücksetzschwelle) | 0 µs | 2,0 µs | 2,5 µs | 0,0 µs | 0,0 µs | – | 1,4 µs | 1,4 µs | – |
| Kurzschluss am Systembus auf der Platine, Motion aus | CS−, CS+, ISCP und C von U1 | ≥ −1 V | −12,4 V | −14,4 V | −0,6 V | −0,7 V | hält | −7,4 V | −9,4 V | überschritten |
| Kurzschluss am Systembus auf der Platine, Motion aus | VS von U1, höchster Wert | ≤ 70 V | 60 V | 67 V | 42 V | 42 V | hält | 63 V | 74 V | überschritten |
| Kurzschluss am Systembus auf der Platine, Motion aus | OUT gegen VS von U1 | ≥ −65 V | −58 V | −68 V | −49 V | −54 V | hält | −61 V | −75 V | überschritten |
| Kurzschluss am Systembus auf der Platine, Motion aus | IN von U3/U4 | ≥ −0,3 V | −5,7 V | −10,0 V | −4,5 V | −7,6 V | überschritten | −4,6 V | −6,9 V | überschritten |
| Kurzschluss am Systembus auf der Platine, Motion an | VS von U1, tiefster Wert | ≥ −1 V | −4 V | −9 V | 37 V | 37 V | hält | 0 V | −10 V | überschritten |
| Kurzschluss am Systembus auf der Platine, Motion an | VS unter 2,1 V (Rücksetzschwelle) | 0 µs | 0,8 µs | 0,8 µs | 0,0 µs | 0,0 µs | – | 0,5 µs | 0,5 µs | – |
| Kurzschluss am Systembus auf der Platine, Motion an | CS−, CS+, ISCP und C von U1 | ≥ −1 V | −4,0 V | −8,7 V | −0,1 V | −0,7 V | hält | 0,4 V | −5,2 V | überschritten |
| Kurzschluss am Systembus auf der Platine, Motion an | VS von U1, höchster Wert | ≤ 70 V | 59 V | 67 V | 42 V | 42 V | hält | 61 V | 73 V | überschritten |
| Kurzschluss am Systembus auf der Platine, Motion an | OUT gegen VS von U1 | ≥ −65 V | −50 V | −61 V | −41 V | −51 V | hält | −51 V | −68 V | überschritten |
| Kurzschluss am Systembus auf der Platine, Motion an | IN von U3/U4 | ≥ −0,3 V | −2,6 V | −8,3 V | 0,0 V | −5,6 V | überschritten | −0,1 V | −4,8 V | überschritten |
| Kurzschluss der Akkuzuleitung (zusätzlich) | CS−, CS+ von U1 | ≥ −1 V | −67,3 V | −86,9 V | −1,3 V | −2,2 V | überschritten | −59,6 V | −81,5 V | überschritten |
| Kurzschluss der Akkuzuleitung (zusätzlich) | OUT gegen VS von U1 | ≥ −65 V | −19 V | −46 V | −97 V | −116 V | überschritten | −30 V | −44 V | hält |
| Rückspeisung 8,6 A | Akkueingang an RSH1 und VS von U1 | ≥ −1 V | 13,1 V | −0,2 V | 26,1 V | 17,3 V | hält | 24,3 V | 14,1 V | hält |
| Rückspeisung 15 A | Akkueingang an RSH1 und VS von U1 | ≥ −1 V | −6,4 V | −26,2 V | 18,0 V | 8,8 V | hält | 13,7 V | 2,1 V | hält |
| Wackelkontakt, Bus um 5 V abgesunken | Akkueingang an RSH1 und VS von U1 | ≥ −1 V | 15,0 V | 4,2 V | 30,0 V | 23,5 V | hält | 30,0 V | 23,5 V | hält |
| Wackelkontakt, Bus um 10 V abgesunken | Akkueingang an RSH1 und VS von U1 | ≥ −1 V | 6,1 V | −11,1 V | 25,0 V | 18,5 V | hält | 25,0 V | 18,5 V | hält |
| Wackelkontakt, Bus um 20 V abgesunken | Akkueingang an RSH1 und VS von U1 | ≥ −1 V | 8,9 V | −36,5 V | 14,9 V | 8,4 V | hält | 14,9 V | 8,4 V | hält |
| Einschalten des Hauptschalters auf den Systembus | Strom (Q1 bis Q3) | SOA, Ausnutzung ≤ 1 | 0,5 A; 0,01 | 1,1 A; 0,03 | 8 A; 0,07 | 18 A; 0,23 | hält | 8 A; 0,07 | 18 A; 0,23 | hält |
| Anstecken des Akkus (Hauptschalter aus) | VS von U1, höchster Wert | ≤ 70 V | 57 V | 58 V | 14 V | 14 V | hält | 57 V | 58 V | hält |
| Hochlauf des Motion-Gates (4,3 mF; ungünstig 7,7 mF und 5 A) | Sperrschicht Q7/Q8 bei 60 °C Fahne | ≤ 175 °C | 74 °C | 97 °C | 74 °C | 97 °C | hält | 74 °C | 97 °C | hält |
| Freigabe auf harten Kurzschluss (60 °C; ungünstig 97 °C Fahne) | Sperrschicht Q7/Q8 | ≤ 175 °C | 259 °C | 295 °C | 99 °C | 142 °C | hält | 99 °C | 142 °C | hält |
| Freigabe auf harten Kurzschluss, ein Transistor trägt alles | Sperrschicht Q7/Q8 | ≤ 175 °C | 403 °C | 435 °C | 121 °C | 167 °C | hält | 121 °C | 167 °C | hält |
| Freigabe auf 0,3 Ω (60 °C; ungünstig 97 °C Fahne) | Sperrschicht Q7/Q8 | ≤ 175 °C | 166 °C | 202 °C | 100 °C | 140 °C | hält | 100 °C | 140 °C | hält |
| Freigabe auf 1 bis 8 Ω (60 °C; ungünstig 97 °C Fahne) | Sperrschicht Q7/Q8 | ≤ 175 °C | 99 °C | 135 °C | 95 °C | 133 °C | hält | 95 °C | 133 °C | hält |
| Einschalten des Hauptschalters auf Kurzschluss am Systembus (60 °C) | SOA-Ausnutzung Q1 bis Q3 | ≤ 1 | 0,66 | 2,50 | 0,35 | 0,65 | hält | 0,35 | 0,65 | hält |
| Unterbrechung der Akkuleitung unter Last (45 A; ungünstig 80 A) | VS von U1, tiefster Wert | ≥ −1 V | 37 V | 33 V | 38 V | 35 V | hält | 38 V | 35 V | hält |

Häufigkeiten heute: Der Akkueingang fällt bei Stopps aus 25/45/60/80/110 A in 7/62/68/52/39 % der Ziehungen unter −1 V (Akku 27,5 bis 42 V), der eFuse-Eingang steigt aus 60/80/110 A in 1/8/18 % über 67 V, und die Überspannungsabschaltung der eFuses spricht in 44/70/76 % an. Beim Klemmenkurzschluss (40 Ziehungen, 33 bis 42 V, Kurzschlussschleife 5 bis 100 nH) liegen heute 45 % unter −30 V an SRC, 98 % über 60 V/µs (33 ns) und 18 % über 67 V am eFuse-Eingang; mit Satz K jeweils 0 %; mit Satz O 0, 85 und 0 %.

## 5 Bausteine einzeln

Jede Zeile ändert nur diese eine Stelle am heutigen Stand (V, V/µs; „typ. / ungünstig“).

| Baustein | SRC von U2, Klemme | Flanke CS−, Klemme typ. | eFuse-Eingang, Klemme | eFuse-Eingang, J9 ungünstig | CS− von U1, Stopp 110 A ungünstig | VS / CS− von U1, Kurzschluss auf der Platine typ. |
|---|---|---|---|---|---|---|
| heutiger Stand | −39 / −59 | 150 | 66 / 84 | 71 | −6 | −12 / −12 |
| R7 bis R10 = 47 Ω | −6 / −29 | 100 | 67 / 85 | 71 | −7 | −12 / −12 |
| R7 bis R10 = 100 Ω | 4 / −6 | 100 | 69 / 82 | 71 | −6 | −12 / −12 |
| Elko 220 µF, gesamt 0,19 Ω | −59 / −60 | 208 | 61 / 79 | 79 | 39 | −8 / −8 |
| Elko 220 µF, gesamt 0,05 Ω | −68 / −64 | > 500 | 60 / 74 | 85 | 39 | −2 / −2 |
| C1 = 1 µF | −37 / −60 | 144 | 65 / 82 | 72 | 20 | −13 / −11 |
| 4,7 µF + 0,33 Ω an Q1 bis Q3 | −35 / −60 | 165 | 63 / 78 | 73 | 36 | −11 / −10 |
| C21/C26 = 1 µF | −35 / −60 | 137 | 65 / 78 | 57 | −7 | −11 / −11 |
| C21/C26 = 4,7 µF | −20 / −62 | 104 | 65 / 89 | 50 | −14 | −7 / −7 |
| C21/C26 = 4,7 µF + 0,15 Ω | −27 / −61 | 123 | 61 / 74 | 48 | −15 | −9 / −9 |
| Klemmdiode an IN | −39 / −59 | 150 | 54 / 59 | 60 | −4 | −12 / −12 |
| D2 breit angeschlossen | −39 / −59 | 151 | 64 / 80 | 72 | −5 | −12 / −12 |
| 2 × 4,7 µF an RSH2 | −20 / −67 | 98 | 62 / 75 | 74 | −12 | −13 / −13 |
| Filter 4,7 Ω/100 nF an CS± von U2 | −42 / −60 | 37 | 66 / 84 | 72 | −7 | −12 / −12 |
| Diode auf R415 | −8 / −28 | 197 | 66 / 84 | 71 | −6 | −12 / −12 |
| VS-Filter mit Diode | −40 / −59 | 151 | 65 / 82 | 72 | −5 | 36 / −12 |
| D404 viermal so groß | −40 / −59 | 151 | 66 / 84 | 70 | −7 | −7 / −7 |
| R400 = 4,7 kΩ | −39 / −60 | 154 | 66 / 84 | 71 | −6 | −12 / −12 |

Pufferkondensator beim Stopp aus 110 A (je 40 Ziehungen, Akku 27,5 bis 42 V): Anteil der Fälle, in denen U1 den Akku trennt, und höchster eFuse-Eingang ohne Klemmdiode.

| wirksame Kapazität | 0,08 Ω | 0,10 Ω | 0,12 Ω | 0,15 Ω | 0,20 Ω | 0,30 Ω |
|---|---|---|---|---|---|---|
| 120 µF | 30 % / 52 V | 10 % / 54 V | 5 % / 55 V | 2 % / 58 V | 0 % / 63 V | 0 % / 68 V |
| 150 µF | 8 % / 51 V | 5 % / 53 V | 2 % / 55 V | 0 % / 58 V | 0 % / 62 V | 0 % / 68 V |
| 180 µF | 5 % / 51 V | 2 % / 52 V | 0 % / 54 V | 0 % / 56 V | 0 % / 62 V | 0 % / 68 V |
| 220 µF | 0 % / 50 V | 0 % / 52 V | 0 % / 54 V | 0 % / 56 V | 0 % / 61 V | 0 % / 68 V |
| 264 µF | 0 % / 50 V | 0 % / 52 V | 0 % / 54 V | 0 % / 56 V | 0 % / 61 V | 0 % / 67 V |

Ein einzelner Elko ohne Widerstand streut zu stark: Sein Innenwiderstand liegt neu und warm unter 0,05 Ω, gealtert und kalt über 0,1 Ω. Mit 0,15 Ω in Reihe bleibt der Zweig zwischen 0,17 und 0,30 Ω. Zusammen mit den Klemmdioden an U3 und U4 ist dieser ganze Bereich zulässig.

Geprüft und nicht aufgenommen: Statt des Elkos hält auch 4,7 µF mit 0,33 Ω am Akkueingang die Grenzwerte beim Stopp (RSH1 mindestens +12,5 V). Dann sperrt U1 aber weiter in 39 bis 89 % der Stopps, die eFuses trennen in 4 bis 31 % wegen Überspannung bis 6,7 ms lang, und E4c ist nicht sicher erfüllt.

## 6 Satz K: mit Kupferänderung

K1 bis K11 sind der kleinste Satz für alle geforderten Ereignisse außer dem Kurzschluss unmittelbar am Systembus. Z1 bis Z4 kommen für diesen Fall dazu. M1 ist von dieser Rechnung unabhängig und sollte beim Öffnen des Layouts mitgenommen werden, X1 liegt außerhalb der Platine.

| Nr. | Änderung | Wert, Toleranz, Spannung | Bauform; Beispiel | Ort | Art | erledigt (ganz oder zum Teil) |
|---|---|---|---|---|---|---|
| K1 | **Neuer Elko am Systembus**. Kern: Pufferkondensator zwischen SYS_BUS_P (über K2) und BATT_N | 220 µF ±20 %, 100 V, Innenwiderstand höchstens 0,05 Ω (20 °C, 100 kHz); wirksam über Leben und Kälte 130 bis 264 µF | radial, Ø 12,5 × 20 mm, Raster 5 mm (Landmuster wie C312/C313); EKYC101ELL221MK20S (Chemi-Con KYC, gleiche Reihe wie C312/C313); mit Händlereintrag gefunden: EKY-101ELL221MK25S (Ø 12,5 × 25 mm) | F.Cu, Mitte (98,8; 104,0) mm, Pins waagrecht auf y = 104,0: Plus bei x = 101,3, Minus bei x = 96,3 an BATT_N (F.Cu und In2) | Layout | T04-01, T04-02, U01-01, U01-02, N31-02, B16X-02, W05-01 |
| K2 | **Neuer Dämpfungswiderstand in Reihe zu K1**. Kern: Widerstand zwischen SYS_BUS_P und Plus des Elkos | 0,15 Ω ±1 %, 1 W, Metallstreifen; gesamt mit Elko 0,17 bis 0,30 Ω | 2512; WSL2512R1500FEA (Vishay) | F.Cu, senkrecht in der Lücke zwischen C410 und C409, Mitte (100,4; 93,7) mm | Layout | T04-01, U01-01 |
| K3 | **R7, R8, R9, R10**. Kern: Gate-Widerstände vergrößern | 100 Ω ±1 % statt 10 Ω (mindestens 82 Ω) | 0805; RC0805FR-07100RL (schon in der Stückliste, R418) | vorhandene Plätze (161,7; 43,5), (161,7; 78,5), (178,4; 26,5), (178,4; 61,5) mm | Bestückung | U02-01, B16-01, B05-06, B16-06, B05X-04 |
| K4 | **Zwei neue Klemmdioden an IN von U3 und U4**. Kern: gleiche Schutzdiode wie D2 unmittelbar in die Zuleitung vor C21 und C26, Minus breit an BATT_N | Durchbruch 48 bis 53 V, 56 V typisch bei 1 kA | DFN 8 × 6 mm; PTVS1-043C-H (schon in der Stückliste, D1/D2); Rückfalltyp 5.0SMDJ43A | F.Cu auf der SYS_BUS_P-Zuleitung, frei bei (38,1; 163,2) mm für U3 und (88,1; 163,7) mm für U4, je rund 12 mm vor den IN-Anschlüssen | Layout | B09-01, B16-02, B03X-42, N31-02, U01-01 |
| K5 | **C21, C26**. Kern: Eingangskondensatoren der eFuses vergrößern | 1 µF ±10 %, 100 V, X7S statt 100 nF | 0805 (bei geöffnetem Layout besser 1206 X7R: C3216X7R2A105K160AA wie C300); C2012X7S2A105K125AB (TDK) | vorhandene Plätze (35,0; 169,0), (85,0; 169,0) mm | Bestückung | B09-01, B16-02, B03X-42, B03C-05 |
| K6 | **C1**. Kern: Kondensator am Akkueingang vergrößern; nur zusammen mit Z1 | 1 µF ±10 %, 100 V, X7S statt 100 nF | 0805 (bei geöffnetem Layout besser 1206 X7R und breit an RSH1/Q1 bis Q3); C2012X7S2A105K125AB (TDK) | vorhandener Platz (77,0; 97,0) mm | Bestückung | T04-01, U01-02, B03C-05 |
| K7 | **Filter an CS+, CS− und ISCP von U2**. Kern: je 4,7 Ω in beide Messleitungen von RSH2 vor R30, R32 und C11, dahinter je 100 nF nach BATT_N nahe U2; Widerstand auf der Seite des Messwiderstands | 2 × 4,7 Ω ±1 %, 2 × 100 nF ±10 % 100 V X7R; R30 bleibt 100 Ω | 0805; RC0805FR-074R7L; GCM21BR72A104KA37L (schon in der Stückliste) | freie Plätze bei U2: (176,6; 98,2), (174,5; 103,0), (172,8; 103,5), (168,1; 93,8) mm | Layout | B03X-01, B16-06, B05X-04, U02-03 |
| K8 | **C4, C11, R400**. Kern: Kondensatoren zwischen CS+ und CS− von U1 und U2 vergrößern, Entladewiderstand der Rampe vergrößern | C4, C11: 10 nF ±5 % 50 V C0G statt 1 nF; R400: 4,7 kΩ ±1 % statt 1 kΩ | 0805; C0805C103J5GACTU (wie C28); RC0805FR-074K7L (wie R262) | vorhandene Plätze (71,0; 98,9), (174,0; 98,5), (189,0; 103,95) mm | Bestückung | U01-03, U02-02, U02-03 |
| K9 | **Eingang von U30**. Kern: 47 Ω in Reihe zu IN und EN, dahinter Schottkydiode von CHOP_GND nach IN, D64 hinter den Widerstand (Vorgabe aus B03A-02 und N21-01 c, hier nur mitgerechnet) | 47 Ω ±1 %; 100 V/2 A Schottky | 0805; SOD-123W; RC0805FR-0747RL; PMEG10020ELRX (schon in der Stückliste) | frei bei (217,0; 167,8) und (219,0; 167,6) mm | Layout | N21-01 |
| K10 | **Neuer Kondensator an MAIN_EN**. Kern: parallel zu R29, direkt an U1 Pin 6 und 7 | 1 nF ±5 %, 50 V, C0G | 0805; C0805C102J5GACTU (schon in der Stückliste) | neben R29 (65,0; 106,0) mm | Layout | B04-08 |
| K11 | **Abbruch der Motion-Rampe**. Kern: IMON vor jeder Freigabe bei gesperrtem Gate auf null abgleichen; während der Rampe alle 0,2 ms abtasten; Gate sofort sperren, sobald der Strom 15 A übersteigt, solange der Motion-Bus mehr als 3 V unter dem Systembus liegt; keine Bedingung an die Höhe der Busspannung; danach keine selbsttätige Wiederfreigabe | 15 A, 0,2 ms, Nullfehler höchstens ±2 A; C251 = 33 nF statt 100 nF | C251: 0805; C251: 33 nF ±5 % 50 V C0G oder X7R | Firmware; C251 auf vorhandenem Platz | Firmware | B05-01, B06-01, S06-04 |
| Z1 | **VS von U1**. Zusatz: VS über Widerstand versorgen, Kondensator und Diode von MAIN_COMMON direkt am Pin; C2 bleibt am VS-Pin | 100 Ω ±1 % (nicht mehr); 1 µF ±10 % 100 V X7R; Schottky 100 V/2 A | 0805; 1206; SOD-123W; RC0805FR-07100RL; C3216X7R2A105K160AA (wie C300); PMEG10020ELRX | frei bei U1: (67,0; 93,7), (73,0; 107,2), (75,2; 106,3) mm | Layout | B04-02, B04-03, N31-03, N31-04, N21-01, S06-03, U01-03 |
| Z2 | **CS+, CS−, ISCP und C von U1**. Zusatz: je 4,7 Ω in beide Messleitungen von RSH1 vor R21, R23, C4 und C5, dahinter je 10 nF und eine Schottkydiode nach BATT_N; 10 Ω in die Leitung zu C und eine Schottkydiode von BATT_N nach C; R21 anpassen | 2 × 4,7 Ω, 1 × 10 Ω, 2 × 10 nF 100 V X7R, 3 × Schottky 100 V/2 A; R21 45,3 Ω 0,1 % statt 49,9 Ω | 0805; SOD-123W; RC0805FR-074R7L; RC0805FR-0710RL; GRM21BR72A103KA01L; PMEG10020ELRX; RT0805BRD0745R3L | frei bei U1: (72,5; 107,0), (75,0; 105,8), (77,5; 105,8), (76,2; 107,5), (79,3; 101,0) mm | Layout | B04-02, B16-10, B03A-01 |
| Z3 | **R223, R224, R225, C242 und zwei neue Kondensatoren an U11**. Zusatz: Vorwiderstände vergrößern, je 100 nF von IN+ und IN− nach Masse | 3 × 100 Ω statt 10 Ω; 3 × 100 nF 100 V (C242 statt 10 nF) | 0805; RC0805FR-07100RL; GCM21BR72A104KA37L | R223 (38,0; 76,5), R224 (42,0; 77,9), R225 (41,0; 81,0); neu frei bei (31,5; 76,8) und (30,1; 76,0) mm | Layout | B03A-01, B04-02 |
| Z4 | **Q1, Q2, Q3**. Zusatz: Typ mit verstärkter SOA | PSMN1R0-100ASE statt PSMN1R0-100ASF | CCPAK1212, gleiches Landmuster; PSMN1R0-100ASEJ (Nexperia; Lieferzeit laut Unterlagen 26 Wochen) | vorhandene Plätze | Bestückung | B16-10 |
| M1 | **D2, D1, Messleitungen von RSH1, Abgriffe von U1 und U2**. Beim Öffnen des Layouts mitnehmen, unabhängig von dieser Rechnung: D2.2 breit an BATT_N; mehr Durchkontaktierungen an D1.2 und breitere Fläche an D1.1; Messleitungen und LOGIC_GND nicht unter D1; an SRC (U2.13), OUT, A und C (U1.15, U1.2, U1.24) mindestens zwei Vias je Lagenwechsel | wie in den Einträgen genannt | – | D2 (108,0; 85,0), D1 (35,0; 70,0) mm; Abgriffe wie in L02-01 | Layout | L01-01, B14X-01, T01-03, N39-01, L02-01, N31-05 |
| X1 | **Eingang des PC-Wandlers und Kabel J9/J10 (außerhalb der Platine)**. Eingangskapazität des PC-Wandlers messen und ergänzen; Schottkydiode in die Plusleitung von J9 und J10, aber nur zusammen mit K1 | 220 bis 470 µF, mindestens 63 V; Diode mindestens 100 V/8 A, 1,2 W Verlust bei 65 W | extern; STPS8H100D (ST, 100 V, 8 A, TO-220AC) | Kabelbaum | Bestückung | N31-01, S06-01, B16X-02 |

Nachweis je Maßnahme:

| Nr. | Ergebnis |
|---|---|
| K1 | Stopp aus 110 A, 80 Ziehungen: U1 sperrt nie, RSH1 mindestens +23 V, eFuse-Eingang höchstens 59,7 V, PC-Abgang höchstens 0,84 ms stromlos (heute 39 % unter −1 V und bis 7,1 ms). |
| K2 | Karte Kapazität/Widerstand: 220 µF mit 0,05 Ω reißen beim Stopp aus 110 A noch in 17 % der Fälle ab, ab 0,12 Ω in keinem. Belastung: Stopp höchstens 11 mJ, Klemmenkurzschluss 24 mJ, Kurzschluss auf der Platine 135 mJ. |
| K3 | SRC von U2 beim Klemmenkurzschluss 0 V typisch und −16 V ungünstig statt −39 und −63 V; bei Freigabe auf einen Kurzschluss −9 statt −52 V. Mit 47 Ω blieben −38 V, mit 82 Ω −15 V. |
| K4 | IN beim Klemmenkurzschluss 53,7 V typisch, 58,8 V ungünstig statt 65,6 und 87,1 V. Ohne die Dioden bleiben auch im vollen Satz 74 V. |
| K5 | Kurzschluss unmittelbar an J9: 49,6 V typisch, 51,4 V ungünstig statt 61,1 und 73,8 V. Ohne diese Änderung 60,6 V, also unter 10 % Reserve. |
| K6 | Trennt U1 bei 15 A Rückspeisung, bleibt der Akkueingang mindestens bei +8,8 V statt −26 V; der Elko hilft hier nicht. |
| K7 | Flanke an CS− über 33 ns beim Klemmenkurzschluss 29 V/µs typisch, 48 V/µs ungünstig (Grenze 60); ohne Filter 96 und 238 V/µs, weil der Eintritt des Kurzschlusses die Spannung sofort springen lässt. |
| K8 | CS+ gegen CS− von U1 bei Überstromabschaltung 0,2 statt 0,7 V; PD gegen SRC von U2 höchstens 13,6 statt 15,1 V (Grenze 16 V). |
| K9 | IN von U30 bleibt bei allen Kurzschlüssen über −0,3 V statt bis −6,4 V; OUT liegt noch 0,4 bis 0,5 V über IN, deshalb für D64 den Typ mit kleinerer Flussspannung aus N21-01 nehmen. |
| K10 | Kopplung 3,1 pF bei 42 V Sprung: 0,13 V Einbruch statt 4,7 V; Abschaltung um 50 bis 70 µs verzögert. |
| K11 | Sperrschicht von Q7/Q8 höchstens 142 °C bei 97 °C Fahne, 167 °C wenn ein Transistor alles trägt; ohne Abbruch 295 und 435 °C. Normaler Hochlauf höchstens 12,5 A. |
| Z1 | Bei einem Kurzschluss am Systembus bleibt VS zwischen 36 und 42 V. Heute fällt VS auf −12 bis −14 V und liegt 0,4 bis 2,5 µs unter der Rücksetzschwelle. |
| Z2 | CS−, CS+, ISCP und C von U1 bleiben beim Kurzschluss am Systembus bei mindestens −0,7 V, heute fallen sie bis −14 V. Ohne Anpassung von R21 stiege die Überstromschwelle von 80 auf 87 A. |
| Z3 | Kein negativer Wert an U11 mehr (heute −11 V). Messfehler −0,22 %, abgleichbar. |
| Z4 | Einschalten auf einen Kurzschluss am Systembus bei 60 °C: SOA-Ausnutzung 0,35 typisch, 0,65 ungünstig statt 0,66 und 2,50 (Befund B04-01). |
| M1 | Für die Grenzwerte ist der breite Anschluss von D2 nicht mehr nötig, wenn K4 bestückt ist (IN höchstens 58,3 V mit und ohne). |
| X1 | Die eFuses pausieren bei Stopps ab rund 25 A weiter 0,65 bis 0,87 ms; bei 65 W und leerem Akku braucht das mindestens 165 µF. Mit Diode fließen rückwärts durch U3 höchstens 48 A (Entladung von C22 und C21) statt 129 bis 249 A. |

Weglassprobe in der ungünstigen Ecke (alles andere bleibt):

| ohne | Folge |
|---|---|
| K1/K2 Elko | Stopp: 1 bis 3 % unter −1 V, PC-Abgang bis 7,7 ms stromlos; eFuse-Eingang 60,9 V |
| K3 100 Ω | SRC −61 V und VDS von Q7/Q8 110 V beim Klemmenkurzschluss |
| K4 Klemmdioden | eFuse-Eingang 74 V beim Klemmenkurzschluss, 67,6 V bei Freigabe auf Kurzschluss |
| K5 C21/C26 | eFuse-Eingang 60,6 V bei J9 (weniger als 10 % Reserve) |
| K6 C1 | Akkueingang −26 V bei 15 A Rückspeisung |
| K7 Filter | Flanke an CS− 238 V/µs |
| K8 R400, C4, C11 | PD gegen SRC 14,8 V (weniger als 10 % Reserve); CS+ gegen CS− von U1 0,8 V |
| K11 Firmware | Q7/Q8 295 °C bei Freigabe auf Kurzschluss |
| Z1 VS-Filter | VS −14 V und bis 2,5 µs unter der Rücksetzschwelle bei Kurzschluss auf der Platine |
| D2 breit | keine Überschreitung; Systembus 63 statt 60 V |

## 7 Satz O: ohne Kupferänderung

Nur Bestückung, Firmware, Kabelbaum und ein von Hand verdrahteter Elko.

| Nr. | Änderung | Wert | Bauform; Beispiel | Ort | Art | erledigt (ganz oder zum Teil) |
|---|---|---|---|---|---|---|
| O1 | **R7, R8, R9, R10**. wie K3 | 100 Ω ±1 % | 0805; RC0805FR-07100RL | vorhandene Plätze | Bestückung | U02-01, B16-01, B05-06 |
| O2 | **Elko 220 µF mit 0,15 Ω an kurzen Drähten**. Nacharbeit von Hand: gleicher Elko und Widerstand wie K1 und K2, an die Lötflächen von C409 (Plus Pad 1, Minus Pad 2) oder D404, Drähte höchstens 30 mm und verdrillt, Elko festkleben. Nicht an TP6/TP15: TP6 hängt an einer 0,2 mm breiten Bahn von rund 23 mm | 220 µF/100 V, 0,15 Ω/1 W | radial Ø 12,5 mm; 2512 oder bedrahtet; EKYC101ELL221MK20S; WSL2512R1500FEA | C409 (104,5; 90,7) und (104,5; 93,7) mm | Bestückung | T04-01, T04-02, U01-02, N31-02 |
| O3 | **C1**. auf demselben Platz vergrößern, aber ohne VS-Filter nur bis 0,47 µF | 0,47 µF ±10 %, 100 V, X7R | 0805; GRM21BR72A474KA73L (Murata) | vorhandener Platz | Bestückung | U01-02, B03C-05 |
| O4 | **C21, C26**. wie K5 | 1 µF, 100 V, X7S | 0805; C2012X7S2A105K125AB | vorhandene Plätze | Bestückung | B09-01, B16-02 |
| O5 | **C4, C11, R400, C251**. wie K8 und K11 | C4, C11 10 nF C0G; R400 4,7 kΩ; C251 33 nF | 0805; C0805C103J5GACTU; RC0805FR-074K7L | vorhandene Plätze | Bestückung | U01-03, U02-02, U02-03 |
| O6 | **Q1, Q2, Q3**. wie Z4 | PSMN1R0-100ASE | CCPAK1212; PSMN1R0-100ASEJ | vorhandene Plätze | Bestückung | B16-10 |
| O7 | **Abbruch der Motion-Rampe**. wie K11 | 15 A, 0,2 ms, Nullabgleich | – | Firmware | Firmware | B05-01, B06-01, S06-04 |
| O8 | **Eingang des PC-Wandlers**. wie X1, Diode in J9/J10 nur zusammen mit O2 | 220 bis 470 µF; Schottkydiode 100 V/8 A | extern; STPS8H100D | Kabelbaum | Bestückung | N31-01, S06-01, B16X-02 |
| O9 | **1 nF auf R29**. Kondensator auf R29 löten | 1 nF, 50 V, C0G | 0805; C0805C102J5GACTU | R29 (65,0; 106,0) mm | Bestückung | B04-08 |

| Nr. | Ergebnis |
|---|---|
| O1 | SRC beim Klemmenkurzschluss 0 V typisch, −16 V ungünstig. |
| O2 | Stopp aus 110 A: RSH1 mindestens +23 V, eFuse-Eingang höchstens 60,8 V, PC-Abgang höchstens 0,84 ms stromlos. Ohne den Elko fallen mit 0,47 µF an C1 noch 12 bis 19 % und mit 1 µF 1 bis 3 % der Stopps aus 45 bis 110 A unter −1 V, und der PC-Abgang ist bis 7,7 ms stromlos. |
| O3 | Rückspeisung 15 A: RSH1 mindestens +2,1 V statt −26 V. Mit 1 µF stiege VS bei einem Kurzschluss auf der Platine auf 80 statt 74 V. |
| O4 | Kurzschluss an J9 höchstens 53,7 V. Gegen den Klemmenkurzschluss an J3 bis J6 hilft es nicht. |
| O5 | CS+ gegen CS− von U1 bei Überstromabschaltung 0,3 statt 1,1 V; PD gegen SRC höchstens 13,6 V. |
| O6 | Einschalten auf Kurzschluss am Systembus: Ausnutzung 0,35 bis 0,65. |
| O7 | Q7/Q8 höchstens 142 °C bei 97 °C Fahne, 167 °C wenn einer alles trägt. |
| O8 | Mit der Diode sinkt IN von U3/U4 beim Klemmenkurzschluss von 64 auf 55 V, dafür löst auch U1 aus und der Roboter geht ganz aus. |
| O9 | wie K10 |

Was Satz O nicht beherrscht:

- **Kurzschluss direkt an J3 bis J6 oder J8:** An J3 bis J6 steigt der eFuse-Eingang auf 64 V typisch (unter 10 % Reserve) und 81 bis 85 V in der ungünstigen Ecke; in 40 Ziehungen waren es höchstens 66 V. Die Flanke an CS− von U2 liegt dort in 85 % der Fälle über 60 V/µs, an J8 bei 83 V/µs typisch. Ab 0,3 m Kabel sind beide Werte eingehalten. Isolierkappen auf J3 bis J6 vor jedem Einschalten sind deshalb nötig.
- **Kurzschluss auf der Platine am Systembus:** VS von U1 −8 bis −13 V und 0,5 bis 1,4 µs unter der Rücksetzschwelle; ob U1 dann verriegelt abschaltet, ist nicht gesichert. VS steigt danach auf bis zu 74 V.
- **Kurzschluss der Akkuzuleitung:** CS− −60 bis −82 V.
- Alternative gegen den ersten Punkt: Mit Schottkydioden in den Kabeln J9 und J10 sinkt der eFuse-Eingang auf 55 V, dafür löst auch U1 aus und schaltet den ganzen Roboter ab.

## 8 Nebenwirkungen

- **Einschaltstrom und SOA von Q1 bis Q3:** 8 A typisch, 18 A mit schnellem Gate (ngspice); vorsichtige Gegenrechnung bis 42 A. Energie 0,17 bis 0,22 J zusammen. Trägt ein Transistor alles, ist die SOA zu höchstens 0,23 ausgenutzt, die Sperrschicht erwärmt sich um 12 K. Der Akkueingang bleibt über 40 V, U1 (80 A) spricht nicht an.
- **A01:** Die 100 µF stammen aus dem Nachweis für den ersten Versuch (0,0882 J, ein Transistor bei 42 V, 1 A, 100 ms). Mit der dort vorgesehenen 1-A-Quelle lädt Satz K in 10 ms; derselbe SOA-Punkt deckt bis 2,4 mF. Die Annahme darf auf 300 µF steigen. Wer sie nicht ändern will, bestückt K2 erst nach dem ersten Einschaltversuch.
- **Verlustwärme:** K2 führt im Betrieb weniger als 0,1 W. Alle Filterwiderstände zusammen bleiben unter 10 mW. Die Diode im Kabel J9 kostet 1,2 W bei 65 W Last.
- **Q7 bis Q10:** 100 Ω verlängern das Abschalten um rund 1,3 µs. Die Abschaltenergie je Transistor steigt auf 2,6 mJ typisch und 5,6 mJ ungünstig (0,5 bis 0,9 µs bei 19 bis 30 V, 150 bis 320 A); die SOA für 10 µs bei 125 °C liegt bei 430 bis 680 A.
- **Schwellen:** Das Filter an U2 hebt die Überstromschwelle von 59,9 auf 61,0 A und senkt die Kurzschlussschwelle von 100 auf 98,4 A. Die Strommessung zeigt 4,5 % weniger und einen festen Zuschlag von 1,7 A, den der Nullabgleich entfernt; in der Firmware ist der Faktor anzupassen. An U1 hält R21 = 45,3 Ω die Schwelle bei 80 A; der Strom in CS− von U1 ist im Datenblatt nicht genannt (bei 183 µA wie an U2 wären es 78,3 A).
- **Verriegelung und Selektivität:** An der Verriegelung ändert sich nichts. In der ungünstigen Ecke löst U1 beim Klemmenkurzschluss 0,9 µs nach U2 mit aus, der Roboter geht dann ganz aus. In 40 Ziehungen kam das mit Satz K nicht vor, heute in 2 %.
- **PC-Versorgung (E4c):** Die eFuses trennen bei Stopps ab rund 25 A weiter durch ihre Schnellabschaltung und pausieren 0,65 bis 0,87 ms. Der PC-Wandler braucht dafür mindestens 165 µF am Eingang; 220 bis 470 µF vorsehen (X1).
- **Nachlauf:** Ohne angeschlossene Wandler hält der Systembus nach dem Ausschalten einige Sekunden Spannung (0,9 s bis 22 V, danach Zeitkonstante 6 s; heute rund 0,05 s bis 22 V). Mit laufendem PC-Wandler sind es 7 ms.
- **Ausfall des Elkos:** Durchlegiert er, fließen über K2 rund 220 A, U1 trennt. Bricht er, gilt der heutige Stand mit größerem C1: 1 bis 3 % der harten Stopps unter −1 V.
- **Durchlegierte Filterkondensatoren:** Die Widerstände (4,7 Ω, 100 Ω) begrenzen den Strom und brennen auf. Sie müssen deshalb auf der Seite des Messwiderstands beziehungsweise des Akkus sitzen.
- **Prüfanweisungen:** T0 misst R7 bis R10 (100 Ω), K2 (0,15 Ω), den Anschluss von D2 und zeigt am Systembus das Aufladen eines Kondensators statt „offen“. T2 nennt 234 µF. T3 prüft die geänderten Schwellen. T4 misst an IN der eFuses direkt am Baustein. Vor Arbeiten an der Platine den Systembus entladen und messen.
- **Platz:** Der Elko passt mit Ø 12,5 mm in das freie Feld x 92 bis 105,5, y 97 bis 110,4 mm; TP6 bleibt frei. Seine Pins liegen auf y = 104,0 mm, damit die Bahnen MAIN_FAULT_N (In2, y = 105,49) und TEMP_MAIN_ADC (In1, y = 108,59) nicht verlegt werden müssen. Der Widerstand 2512 passt senkrecht in die 4,7 mm breite Lücke zwischen C410 und C409. Höhe 21,5 mm; C312 und C313 sind 35 mm hoch. Den Elko wie C312 und C313 festkleben.

## 9 Ereignisse, die auch Satz K nicht vollständig beherrscht

| Ereignis | bleibt | Einordnung |
|---|---|---|
| Kurzschluss unmittelbar am Systembus auf der Platine (1 bis 30 nH) | IN von U3/U4 0 bis −7,6 V, OUT bis −6 V für weniger als 1,5 µs; CS− von U2 bis −2,3 V; CS+ gegen CS− von U1 bis 0,9 V über 50 Ω | U1 schaltet sicher ab. Platine danach nicht weiterverwenden. |
| Kurzschluss an J9 oder J10 | OUT der eFuse −12 bis −16 V (D405/D406 zu weich) | bekannt als B09X-02; TI verlangt nur die Schottkydiode |
| Kurzschluss direkt an J3 bis J6 | CS+ gegen CS− von U2 0,6 bis 0,9 V, von U1 bis 0,8 V, wenn U1 mit auslöst; Rückstrom durch U3 136 bis 235 A ohne Diode im Kabel | an U2 höchstens 9 mA über R30, erlaubt sind 100 mA für 1 ms; für U1 nennt TI keinen Strom (höchstens 16 mA über R21), ebenso für den Rückstrom (X1) |
| Freigabe auf Kurzschluss | OUT von U30 0,4 bis 0,5 V über IN | D64 mit kleinerer Flussspannung (N21-01) |
| Kurzschluss der Akkuzuleitung (zusätzlich gerechnet) | CS− −1,3 bis −2,2 V; OUT gegen VS bis −116 V | offen, siehe Abschnitt 14 |

## 10 Zurückgezogene oder eingeschränkte Empfehlungen

| Eintrag | Warum |
|---|---|
| T04-01 | Die Spanne 100 µF mit 0,1 bis 0,7 Ω und mindestens 47 µF mit 0,15 bis 0,5 Ω ist zu weit. Beim Stopp aus 110 A reißt der Akkustrom mit 100 µF/0,15 Ω in 17 % und mit 47 µF/0,3 Ω in 25 % der Ziehungen ab; mit 100 µF/0,3 Ω steigt der eFuse-Eingang auf 68 V. Ersetzt durch 220 µF mit 0,15 Ω. TP6 und TP15 eignen sich nicht zum Nachrüsten. |
| U01-01 | 50 mΩ Innenwiderstand genügen nicht: 220 µF mit 0,05 Ω lassen beim Stopp aus 110 A 12 % der Fälle unter −1 V (tiefst −24 V). Der Elko allein schadet außerdem U2: SRC beim Klemmenkurzschluss −59 bis −68 statt −39 V. Er darf nur zusammen mit 100 Ω an R7 bis R10 kommen. 4,7 µF an C21/C26 helfen gegen den Klemmenkurzschluss nicht (89 V ungünstig). |
| B03C-05 | C1 auf 1 µF nur zusammen mit dem VS-Filter samt Diode. Ohne Filter steigt VS bei einem Kurzschluss auf der Platine auf 65 V typisch und 81 V ungünstig statt 60 und 67 V. Ohne Filter höchstens 0,47 µF. |
| B16-01 | Weg 1 mit 33 bis 47 Ω: SRC bleibt ungünstig bei −29 bis −39 V. Weg 2, Diode auf R415: SRC −8 V typisch, aber −28 V ungünstig, und die Flanke an CS− steigt von 150 auf 197 V/µs. Beides ersetzt durch 100 Ω. |
| B05X-04 | 33 Ω an R7 bis R10 lösen die Flanke nicht. Der Sprung beim Eintritt des Kurzschlusses hängt nicht am Gate-Widerstand (100 V/µs auch mit 100 Ω). Nötig ist das Filter an den Messeingängen. |
| B03X-01 | 5 bis 9 µF Keramik nahe RSH2 allein: Flanke weiter 93 bis 98 V/µs, SRC im ungünstigen Fall −67 V, und der Akkueingang fällt beim Stopp auf −12 statt −6 V. Ersetzt durch Filter und Elko. |
| B16-06 | Mehr Kapazität an C408 bis C410 genügt aus demselben Grund nicht. |
| B09-01 | 1 µF an C21/C26 allein genügt nur für Kurzschlüsse an J9 und J10 (57 V ungünstig). Beim Klemmenkurzschluss an J3 bis J6 schwingt der Eingang über 32 nH Zuleitung trotzdem auf 65 V typisch und 78 V ungünstig. Erst die Klemmdiode am Eingang hält. Gilt ebenso für B16-02, B03X-42 und N31-02. |
| T04-02 | 10 nF an R44 und R54 sind wirkungslos, weil U3 schon durch die Schnellabschaltung 0,65 bis 0,87 ms pausiert. Erst rund 150 nF würden helfen und eine echte Überspannung um mehr als 1 ms verzögern. Mit dem Elko entfällt der Grund. Gilt auch für B16X-02 und N31-01. |
| B04-02 | VS über Widerstand und Kondensator nur mit höchstens 100 Ω und der Diode von MAIN_COMMON nach VS. Stärkere D404 hebt CS− von U1 nur von −12 auf −7 V. Gilt auch für B04-03 („wahlweise Diode“) und S06-03 (10 kΩ mit Diode). |
| S06-01 | Diode oder Drossel im Kabel J9 nur zusammen mit dem Elko. Ohne ihn fehlt U2 der Strom aus dem PC-Wandler über der Auslöseschwelle; U1 löst dann nach 7,4 µs vor U2 (7,9 µs) aus und schaltet den ganzen Roboter ab. |
| B05-01 | Die Bedingung „Bus unter 3 V“ und Abtastung alle 1 bis 2 ms entfallen (T04-03). R34/C400 auf 39 kΩ/220 nF bringt mit der Abbruchregel nichts: 144 statt 134 °C beim harten Kurzschluss. |
| S06-04 | Schwelle 10 A löst beim normalen Hochlauf mit Last aus (9,2 bis 12,5 A). Es bleiben 15 A. |
| B05X-05 | R34 kleiner und C400 größer nicht übernehmen (verschlimmert den Fehler „PD offen“, F02). Gilt auch für B06-01 und L02-01 (2), solange R17 bis R20 nicht auf 1 MΩ geändert werden. |
| B03A-01 | Eine Diode am Akkueingang allein genügt nicht: Beim Kurzschluss der Zuleitung bleiben an CS− von U1 −13 V typisch und −35 V ungünstig, weil die Induktivität der Zuleitung zur Diode zählt. Für Stopp, Rückspeisung und Wackelkontakt ist sie mit K1 und K6 nicht nötig. |

## 11 Stand der Einträge mit beiden Sätzen

| Eintrag | mit Satz K | mit Satz O | Begründung |
|---|---|---|---|
| T04-01 | erledigt | erledigt | K1, K2, K6 |
| T04-02 | erledigt | erledigt | U1 sperrt den Rückweg nicht mehr, die Überspannungsabschaltung spricht nicht an |
| N31-01 | teilweise | teilweise | Schnellabschaltung bleibt, 220 µF am PC-Wandler überbrücken sie |
| N31-02 | erledigt | erledigt | höchstens 59,7 V, mit Satz O 60,8 V |
| N31-03 | erledigt | eingehalten | Z1; in Satz O bleibt C1 bei 0,47 µF |
| N31-04 | erledigt | entfällt | Z1 mit Diode, Z2; nicht für den Kurzschluss der Zuleitung |
| N31-05 | ohne Folge | ohne Folge | Mit Elko sperrt U1 beim Stopp auch bei 0,8- bis 1,4-fachem Widerstand der Messstrecke nicht |
| U01-01 | erledigt | teilweise | K1, K4; in Satz O 81 bis 85 V beim Klemmenkurzschluss in der ungünstigen Ecke |
| U01-02 | erledigt | erledigt | K1 und K6 bzw. O2 und O3 |
| U01-03 | erledigt | teilweise | K8, Z1; Satz O: OUT gegen VS −75 V bei Kurzschluss auf der Platine |
| U02-01 | erledigt | erledigt | 100 Ω |
| U02-02 | erledigt | erledigt | R400 |
| U02-03 | teilweise | teilweise | nur noch beim Klemmenkurzschluss 0,6 bis 0,9 V, dabei höchstens 9 mA über R30 |
| U02-04 | unverändert | unverändert | Hinweis bleibt: C312/C313 nach jedem Kurzschluss prüfen |
| B03A-01 | teilweise | teilweise | Stopp, Rückspeisung, Wackelkontakt erledigt; Kurzschluss der Akkuzuleitung bleibt offen |
| B04-02 | erledigt | offen | Z1 bis Z3 |
| B04-03 | erledigt | offen | Z1; in Satz O bleibt VS 0,5 bis 1,4 µs unter der Rücksetzschwelle |
| B04-08 | erledigt | erledigt | 1 nF |
| B16-10 | teilweise | offen | U1 geschützt, U3/U4 bis −7,6 V; weiche Endkontaktierung für C408 bis C410 bleibt sinnvoll |
| B05-01 | erledigt | erledigt | K11 |
| B06-01 | erledigt | erledigt | K11 |
| B05-06 | erledigt | erledigt | 100 Ω |
| B16-01 | erledigt | erledigt | 100 Ω |
| B16-06 | erledigt | offen | K7 |
| B03X-01 | erledigt | offen | K7 |
| B05X-04 | erledigt | offen | K7; Satz O: 100 V/µs typisch an der Klemme, ab 0,3 m Kabel höchstens 35 V/µs |
| B05X-05 | unverändert | unverändert | Reinigen, Gate-Spannung messen, Spannungsabfall überwachen |
| B09-01 | erledigt | teilweise | K4, K5; Satz O nur für J9/J10 |
| B16-02 | erledigt | teilweise | wie B09-01 |
| B03X-42 | erledigt | teilweise | wie B09-01 |
| B16X-02 | erledigt | erledigt | U1 sperrt nicht, Überspannung höchstens 7,8 µs; 220 µF am PC-Wandler nötig |
| B03C-05 | erledigt | teilweise | C1, C21, C26; C8 und C2 wie dort empfohlen |
| L01-01 | erledigt mit M1 | offen | für die Grenzwerte mit K4 nicht mehr nötig; bei fertigen Platinen Draht von D2.2 nach C409.2 |
| L02-01 | erledigt mit M1 | offen | doppelte Vias |
| S06-01 | erledigt mit X1 | erledigt mit O8 | Diode im Kabel, nur mit Elko |
| S06-03 | beachtet | beachtet | Z1 mit 100 Ω und Diode; Teile b und c unverändert |
| S06-04 | erledigt | erledigt | K11 mit C251 = 33 nF |
| N21-01 | beachtet | beachtet | Diode an VS, Typ von D64 |
| B14X-01 | erledigt mit M1 | offen | – |
| T01-03 | erledigt mit M1 | offen | – |
| N39-01 | erledigt mit M1 | offen | – |
| W05-01 | teilweise | teilweise | drei der fünf Fragen verlieren ihr Gewicht; Haltespannung der Schutzdioden wird wichtiger, weil vier statt zwei Stück sitzen |

## 12 Einwände

| Einwand | Entscheidung | Grund |
|---|---|---|
| W03 zu T04-01 | gilt | C1 = 1 µF allein: hier 1 bis 3 % der Stopps unter −1 V, tiefst −3 bis −8 V. 100 µF mit 0,3 Ω verhindern den Abriss, lassen aber den eFuse-Eingang auf 68 V steigen. |
| W04 zu T04-01 und T04-02 | teilweise | Zur Häufigkeit nichts Neues. „C1 = 1 µF genügt“ gilt nicht: VS steigt bei einem Kurzschluss auf der Platine auf 81 V, und E4c („der Rechner läuft weiter“) wird ohne Elko nicht sicher erfüllt. |
| W05 zu T04-02 | gilt | 10 nF überbrücken die Pause der Schnellabschaltung nicht. |
| U01 zu B09-01 | teilweise | 1 µF genügt nicht, 4,7 µF aber auch nicht; der Eingang schwingt über die Zuleitung. Nötig ist die Klemmdiode. |
| W05 zu B09-01 | gilt | Schutzdiode am Pin, also Layout. |
| U02 zu B16-01 | gilt | 82 bis 100 Ω bestätigt (−15 und −9 V ungünstig). |
| W03 zu B16-01 | teilweise | 47 Ω halten in der Streuung, nicht in der Häufung ungünstiger Werte (−38 V). |
| W03 zu B16-06, B03X-01, B05X-04 | teilweise | 47 Ω und 5 µF senken nur die Flanke nach dem Abschalten. Der Sprung beim Eintritt des Kurzschlusses bleibt bei rund 90 bis 200 V/µs über 33 ns. |
| T04 zu B03X-01 | gilt | Zusätzliche Keramik ohne Dämpfung verschlechtert den Stopp (−12 statt −6 V). |
| W07 zu L01-01 | teilweise | Die Folge für U3/U4 stimmt. Mit eigenen Klemmdioden an U3/U4 ist der breite Anschluss von D2 dafür nicht mehr nötig. |
| W01 zu B16-10 | teilweise | Eine kräftigere Klemmdiode hilft nur zur Hälfte (−7 statt −12 V). |
| W23 zu B16-10 | nicht bestätigt | Beim Schluss mit 5 nH und 0,5 mΩ an J3 bleibt der Systembus in diesem Modell bei mindestens +1,8 V; VS von U1 fällt auf −2,6 V. |
| W05 zu S06-03 | gilt | VS über höchstens 100 Ω; Anlauf bei 28 bis 42 V vor der Bestellung nachweisen. |
| T04 zu B05-01 und S06-04 | gilt | 15 A ohne Bedingung an die Busspannung, selbst nachgerechnet. |
| F02 zu B05X-05 | gilt | R34 und C400 bleiben unverändert. |
| W10 zu B04-08 | gilt | 1 nF genügt. |

## 13 Messungen am Prototyp, in gefahrloser Reihenfolge

Aktoren bleiben abgeklemmt. Jeder Schritt mit Akku oder Kurzschluss braucht die ausdrückliche Freigabe einer anwesenden Person. Alle Spannungen direkt am Baustein mit Differenztastkopf messen.

| Nr. | Aufbau | Messen | Erwartung mit Satz K | Abbruch |
|---|---|---|---|---|
| 1 | vor der Bestellung, lose Teile: PTVS1-043C-H mit begrenzter Energie zünden | Haltespannung | mindestens 44 V | unter 43 V: Typ 5.0SMDJ43A einplanen |
| 2 | vor der Bestellung, Evaluationsplatine LM74930 mit 100 Ω, 1 µF und Diode an VS | Anlauf bei 28, 33 und 42 V; Spannung an 4,7 Ω in CS− (Strom des Pins) | startet sicher; CAP gegen VS über 10 V | kein sicherer Anlauf: Z1 ändern |
| 3 | stromlos: Widerstände, Polung des Elkos und der Dioden, D2 gegen BATT_N | R7 bis R10 100 Ω, K2 0,15 Ω, D2.2 unter 2 mΩ | wie genannt | jede Abweichung |
| 4 | Netzteil 1 A, Motion aus, K2 zuerst unbestückt, dann bestückt | VS, HGATE, VDS von Q1 bis Q3, Systembus | Anlauf in rund 10 ms, keine Spitze über 45 V | Strom länger als 100 ms |
| 5 | Niederspannungsquelle bis 20 A über RSH1 und RSH2 | IMON, Nullfehler, Schwellen | Nullfehler von IMON rund +1,7 A, nach Abgleich höchstens ±0,5 A | Abweichung über 5 % |
| 6 | Motion-Rampe auf 0,5/0,3/0,1 Ω mit auf 20 A begrenzter Quelle | Strom, Zeit bis zum Sperren | Sperren höchstens 0,5 ms nach 15 A | länger als 1 ms |
| 7 | Stopp mit ohmscher Last am Motion-Bus, Quelle 33 V mit gemessener Induktivität, 5, 10, 20, 40, 60 A | RSH1 gegen Masse, Systembus, IN von U3, J9 | RSH1 über 25 V, IN unter 50 V, J9 unter 0,9 ms ohne Strom | RSH1 unter 10 V oder IN über 60 V |
| 8 | Rückspeisung aus einer Quelle am Motion-Bus 2, 5, 8,6 A in eine Senke | RSH1 beim Trennen von U1 | über 17 V | unter 10 V |
| 9 | Unterbrechung der Zuleitung mit Schalter, Bus 5, 10, 20 V abgesunken | RSH1, Systembus | kein Sperren von U1 | RSH1 unter 5 V |
| 10 | Kurzschluss an J9 und J10 aus Kondensatorbank (1 mF) bei 20, 30, 42 V, Akku getrennt | IN und OUT von U3/U4 | IN unter 52 V | IN über 60 V |
| 11 | Kurzschluss am Motion-Bus aus Kondensatorbank: 1 m Kabel, 0,3 m, dann Klemme; 20, 30, 42 V | SRC gegen Pin 6 von U2, CS− (Flanke), IN von U3, Strom von U1 | SRC über −10 V, Flanke unter 50 V/µs, IN unter 59 V | SRC unter −20 V, Flanke über 54 V/µs oder IN über 62 V |
| 12 | nur auf einer Opferplatine: Kurzschluss am Systembus aus Kondensatorbank | VS, FLT, Verriegelung von U1 | VS über 35 V, U1 verriegelt, kein selbsttätiger Neustart | – |

Nach den Schritten 10 bis 12 Durchlass und Sperrverhalten von U3 und U4 sowie C312 und C313 prüfen.

## 14 Offen

- Kurzschluss unmittelbar am Systembus: IN von U3 und U4 fällt auch mit Satz K typisch auf 0 bis −4,5 V und ungünstig bis −7,6 V (erlaubt −0,3 V). Kein geprüfter Baustein verhindert das. Platine nach einem solchen Fehler nicht wieder verwenden.
- Kurzschluss der Akkuzuleitung (nicht in der Ereignisliste, aber Auslöser in B03A-01): CS− −1,3 bis −2,2 V, OUT gegen VS −97 bis −116 V (Grenze −65 V). Eine einseitig klemmende D1 bringt −1,0 V und −60 V typisch, ungünstig weiter −1,6 V und −87 V. Sie leitet bei Verpolung und ändert damit E6; das entscheidet der Projektinhaber.
- OUT von U3 und U4 fällt beim Kurzschluss an J9 oder J10 auf −11 bis −16 V (Eintrag B09X-02, D405/D406); der Satz ändert daran nichts.
- Fragen an TI: Strom in CS− von U1 und zulässige Vorwiderstände in CS−, CS+ und C; Grenze ±0,3 V zwischen CS+ und CS− für Impulse unter 1 µs; Zeitfenster der Grenze 60 V/µs bei U2; zulässiger Rückstrom durch den TPS2663; Speicherverhalten des Rückstromvergleichers von U1.
- Haltespannung der PTVS1-043C-H nach dem Durchbruch (Versuch V5 aus dem Versuchsplan zu W05-01); mit K4 sitzen vier Stück auf der Platine.
- Anlauf von U1 mit 100 Ω vor VS bei 28 bis 42 V (Versuch V1, Schritt 1d) vor der Bestellung.
- Wirksame Kapazität von C2012X7S2A105K125AB bei 42 V: gerechnet mit 0,32 bis 0,46 µF; das Kennlinienblatt des Herstellers war nicht abrufbar (HTTP 403).
- EKYC101ELL221MK20S steht im Katalog des Herstellers (CAT. No. E1001A Ver. 2 2026), ein Händlereintrag wurde nicht gefunden.
- Eine feine Feldrechnung mit 0,2 mm Raster wurde nicht ausgeführt: Die Hintergrundrechnung war nicht erlaubt. Ersatz: Linienintegral auf dem 0,5-mm-Raster; Abweichung der Schleifen 2 bis 10 %.
- Ein Transistor, der den ganzen Fehlerstrom trägt, erreicht bei 97 °C Fahne 167 °C. Das hält nur mit Nullabgleich auf ±2 A und C251 = 33 nF.
- A01 muss geändert werden (höchstens 300 µF statt 100 µF direkt geschaltete Kapazität) oder K2 wird erst nach dem ersten Einschaltversuch bestückt.
- Selektivität: 100 Ω verlängern den Fehlerstrom um rund 1,3 µs. In der ungünstigen Ecke löst U1 beim Klemmenkurzschluss mit aus (Roboter ganz aus); in 40 Ziehungen kam das nicht vor.

## 15 Quellen und Dateien

- Datenblätter: TI SNOSDF6 (LM74930-Q1), SLUSEE5E (TPS4811-Q1), SLVSE94G (TPS2663), SLYS021A (INA228), SBVS162B (TPS7A4001); Nexperia PSMN1R0-100ASF, PSMN1R0-100ASE, PSMN1R4-100ASE (20.10.2025); Bourns PTVS1-xxxC-H; Chemi-Con KYC, CAT. No. E1001A Ver. 2.
- Neu geladen: [Vishay WSL](https://www.vishay.com/docs/30100/wsl.pdf), [Vishay WSL…E, Pulsenergie](https://www.vishay.com/docs/20033/wsle.pdf), [Vishay WFM](https://www.vishay.com/docs/30387/wfm.pdf), [ST STPS8H100](https://www.st.com/resource/en/datasheet/stps8h100.pdf).
- Händlereinträge nur zur Verfügbarkeit: [WSL2512R1500FEA](https://www.datasheets.com/vishay/wsl2512r1500fea), [GRM21BR72A474KA73L](https://www.datasheets.com/murata/grm21br72a474ka73l), [EKY-101ELL221MK25S](https://www.digikey.it/en/products/detail/chemi-con/EKY-101ELL221MK25S/4001303).
- Projektunterlagen: requirements.yaml (MAIN-001, MOT-001, BAT-003, PC-001), REV_A_ASSUMPTIONS.md (A01), rev-a/design/POWER_STAGE.md Z. 110, DESIGN_REVIEW_AND_BRINGUP.md (T0 bis T4), ENTSCHEIDUNGEN.md (E4c, E6).
- Rechnungen: LA1_netz.py (Gesamtmodell), LA1_kenn.py (Grenzwerte), LA1_klein.py und LA1_mc_*.py (Streuung), LA1_tab*.py mit LA1_tab.jsonl (alle Läufe), LA1_soa*.py, LA1_einschalten.py, LA1_akku.py, LA1_energie.py, LA1_schwellen.py, LA1_platz*.py; Notizen in notizen/LA1.md.
