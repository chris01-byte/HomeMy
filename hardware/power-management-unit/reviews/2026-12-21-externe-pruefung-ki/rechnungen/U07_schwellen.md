# Schwellen, Zeiten und Messbereiche der PMU Rev A3

Zweite, unabhängig gerechnete Tabelle (Kennung U07) für den Abschlussbericht. Sie gilt für neue Teile; Alterung steht in U05. Alle Werte sind gerechnet, nichts davon ist gemessen.

## 1. Das Wichtigste

- Die Tabelle enthält 261 Größen: 195 der Hardware und der Messwege und 66 der Firmware, jeweils für 25 °C, 0 bis 60 °C und 85 °C.
- Mit typischen Werten schalten alle Stufen in der gewollten Reihenfolge, mit drei bekannten Ausnahmen: Unter Last kommt der Einbruchstopp vor den Unterspannungsstufen (B06-02), die Warnung der Bremsbank kommt bei kühler Platine (bis rund 40 °C) nach ihrer analogen Abschaltung (B06X-03), und mit warmer Platine schaltet die Bank zu spät ab (B10-02).
- Eine Überlappung steht noch in keinem Eintrag (U07-01): Der Überstromvergleicher des Hauptschalters fällt erst rund 6 % unter seiner Ansprechschwelle zurück, bei 57,7 bis 97,1 A (typisch 76,5 A). Nach einer kurzen Spitze läuft sein Zeitglied deshalb bei Strömen weiter, die das Motion-Gate nicht als Überstrom sieht; das betrifft höchstens 2 bis 6 % der Exemplare.
- Bei langsam sinkender Akkuspannung ist es Zufall, ob das Motion-Latch oder der Hauptschalter zuerst abschaltet: Der Hauptschalter ist ohne Last in 35 bis 44 % der Exemplare zuerst dran, bei 50 A in 47 bis 50 % (B06-06). Vorher greift die laufende Firmware bei 31,0 V ein.
- Der Überstromschutz ist zeitlich gestaffelt: Das Motion-Gate trennt nach 0,11 bis 0,19 s, der Hauptschalter nach 0,33 bis 0,76 s. Im Strom überlappen beide; beim Kurzschluss trennt in bis zu 5 % der Exemplare der Hauptschalter bei kleinerem Strom.
- Ohne Abgleich der Busspannung liegt die 43,5-V-Schwelle der Firmware bei 32 bis 53 % der Exemplare unter der Einschaltschwelle des Choppers, mit Abgleich bei 0,2 bis 5 %.
- 49 Zahlen in vorhandenen Einträgen oder Unterlagen weichen ab (Abschnitt 6). Die wichtigsten: Die Überstromzeiten 0,50 s und 0,16 s gehören zur Eigenabschaltung der Bausteine, wirksam sind typisch 0,46 s und 0,14 s; ein Flash-Sektor braucht laut Moduldatenblatt 70 ms typisch und 500 ms höchstens, nicht 45 ms; der lange Tastendruck reicht von 4,0 bis 10,6 s statt 4,1 bis 9,5 s; der Not-Halt reagiert schon ab 0,07 ms statt 0,10 ms.

## 2. So ist die Tabelle zu lesen

- **min / typ / max:** ungünstigste Kombination aller Datenblatt- und Bauteilgrenzen. Bei 0 bis 60 °C ist es die Hüllkurve aus 0, 25 und 60 °C.
- **Streuung:** 0,1-%- und 99,9-%-Wert aus 100 000 Ziehungen bei 0 bis 60 °C. Annahme N: Halbleiterwerte normalverteilt, Datenblattgrenzen gleich ±3 Sigma, Widerstände und Kondensatoren gleichverteilt. Annahme G: alles gleichverteilt, also vorsichtiger.
- **n. m.:** nicht möglich; der Grund steht in der Fußnote der Zeile, meist nennt das Datenblatt die Grenze nicht.
- **Fußnoten:** Jede Zeile hat eine Fußnote mit Rechenweg, Bemerkung und Quellen. Die Quellen Q1 bis Q38 stehen in Abschnitt 8, „A“ bezeichnet eine benannte Annahme.
- **Akkuwiderstand:** Wo eine Schwelle unter Last vom Akku abhängt (I02, I04, I06, I08, I25), gelten die verbindlichen Werte aus W02 für einen neuen Akku: 29 / 56,5 / 121,6 mOhm bei 25 °C und 40 / 88 / 238 mOhm bei 0 °C, für den schnellen Einbruch (I08) 25 / 46 / 102 und 35 / 69 / 194 mOhm. In der Spalte 85 °C stehen die Werte für einen 25 °C warmen Akku, denn 85 °C gilt nur für die Platine.
- **Unabhängigkeit:** Die Tabelle entstand ohne Blick in fremde Ergebnisse und wurde davor eingefroren (`rechnungen/U07_eingefroren`, SHA-256 2554eaaa…). Beim Abgleich habe ich drei eigene Fehler berichtigt: Rückstromschwelle ohne Kupferwiderstand (A18, A20), Höchstwerte der Tasterzeiten (F01, F03) und das doppelt gezählte Abtastraster bei den Fristen mit INA228 (I30, I33 bis I37, I49, I58). 52 Größen sind nachgetragen und so gekennzeichnet.

## 3. Staffelung: Wer schaltet zuerst?

Prozentwerte sind der Anteil der Exemplare mit falscher Reihenfolge bei 0 bis 60 °C, Annahme N / Annahme G. Sie sind auf wenige Zehntel genau. Der Eckabstand ist der Abstand der ungünstigsten Grenzen; negativ heißt, die Bänder überlappen. Alle Paare stehen in `rechnungen/U07_staffelung.txt`.

### 3.1 Unterspannung

![Staffelung Unterspannung](U07_bilder/U07_spannung_unten.png)

| Reihenfolge | falsch (N / G) | Eckabstand | Bewertung |
|---|---|---|---|
| dip_stop 31,0 V vor Motion-Latch U5 | 0 / 0 % | +0,81 V | in Ordnung; nach 5 Jahren noch 0,16 V (U05) |
| dip_stop 31,0 V vor Hauptschalter | 0 / 0 % | +0,48 V, bei 50 A +0,27 V | in Ordnung, solange C6 dicht ist (B03C-04) |
| Motion-Latch U5 vor Hauptschalter, langsame Entladung | 35 / 44 %, bei 50 A 47 / 50 % | −2,1 V | überlappt vollständig (B06-06) |
| Motion-Latch U5 vor Hauptschalter, Einbruch auf 25, 27,5 oder 10 V | 0 / unter 0,1 % | −41, −194, −3 ms | in Ordnung, das kürzere Filter entscheidet |
| Motion-Latch U5 vor der Unterspannung von U2 (ohne Speicher) | 0 / 0 % | +1,52 V | in Ordnung, das Gate schaltet nicht unverriegelt ab |
| uv_warn, uv_dock, uv_shutdown vor dip_stop unter Last | ab 31,25 / 25 / 6,25 A immer falsch | – | dip_stop rechnet den Lasteinbruch nicht heraus (B06-02) |
| Einschaltschwelle U1 unter uv_dock 33,0 V | 0,6 / 9 % | −0,54 V | Roboter fährt noch, startet aber nicht mehr (S01-03) |
| Hauptschalter überbrückt kurze Einbrüche, eFuses auch | unter 21,8 bis 23,2 V am Bus 100 / 100 % | – | PC und Logik trennen schon nach 9 bis 16 µs (B09-07) |
| Hauptschalter vor BMS 27,5 V | nicht möglich, Toleranz des BMS unbekannt | +0,53 V | nur bei gleich geladenen Zellen (B06X-04, U05-01) |

Bauteilgrenze: der Akku (BMS 27,5 V). Der Hauptschalter hält sie bei gleichen Zellen in allen Ecken ein.

### 3.2 Überspannung

![Staffelung Überspannung](U07_bilder/U07_spannung_oben.png)

| Reihenfolge | falsch (N / G) | Eckabstand | Bewertung |
|---|---|---|---|
| Akku voll 42,0 V unter Chopper AUS | 0 / 0 % | +0,10 V | knapp; mit 8000 h Drift 0 V (G/B10) |
| Ladegerät 42,42 V unter Chopper AUS | 65 / 61 % | −0,32 V | entschieden: Antriebe beim Laden gesperrt (E2f) |
| Chopper EIN vor ov_warn und ov_no_chopper 43,5 V | ohne Abgleich 32 / 53 %, mit 0,2 / 5 % | −2,2 V, −1,25 V | Fehlwarnung beim Bremsen (B11-04, S01-04) |
| Chopper EIN vor ov_stop 45,0 V | ohne Abgleich 0 / 0,1 %, mit 0 / 0 % | −0,77 V, +0,17 V | Abgleich nötig (B11-04, B20-03) |
| ov_stop 45,0 V vor Motion aus bei 46 V | ohne Abgleich 0,1 / 2 %, mit 0 / unter 0,1 % | −1,9 V, −0,9 V | beim Bremsen mit 8,6 A steigt der Bus 1 V in rund 0,5 ms, die Hardware (11 µs) ist deshalb in rund 95 % der Fälle vor der Firmware, die nur alle 10 ms misst |
| Motion aus bei 46 V vor eFuse-Überspannung | 0 / 0 % | +1,9 V | in Ordnung, solange die 46-V-Stufe lebt (B10X-02) |
| Motion aus bei 46 V vor Durchbruch D60 | 0 / 0 % | +0,31 V bei 0 °C | knapp bei Kälte (B03C-06) |
| eFuse-Überspannung gegen Durchbruch D2 | überlappt | 48,2…50,7 gegen 46,8…54,9 V | beim Abschalten hoher Ströme trennen die eFuses mit (B16X-02) |
| Hauptschalter (Akkuseite) unter 46 V | 97 / 82 % | – | kein Fehler: andere Messstelle; greift nur, wenn die Rückstromsperre leitet (B06-03) |

Bauteilgrenzen: Fahrantrieb ESS23 50 V, PC-Wandler 55 V, RobStride-Antriebe 60 V, U3/U4 60 V im Betrieb und 67 V Grenzwert, U1 70 V, U2, MOSFETs und C312/C313 100 V. Der Chopper und die 46-V-Stufe halten den Bus darunter; D60 allein nicht (B16-09).

### 3.3 Strom

![Staffelung Strom](U07_bilder/U07_strom.png)

| Reihenfolge | falsch (N / G) | Eckabstand | Bewertung |
|---|---|---|---|
| i_stop 50 A vor Motion-Überstrom | 0 / 0 % | +6,6 A | im Strom richtig; ab 57 A ist die Hardware in der Zeit immer schneller (B06-08) |
| Motion-Überstrom vor Haupt-Überstrom (Hauptstrom 3 A größer) | 0 / 0,1 % | −5,7 A | in der Zeit gestaffelt: mindestens 136 ms Abstand |
| Motion-Überstrom vor der Rückfallschwelle des Haupt-Überstroms (A34) | Hauptstrom 3 A größer: unter 0,1 / 2 %, 5,3 A größer: 0,3 / 6 % | −9,4 A, −11,7 A | neu (U07-01): Nach einer Spitze läuft das Zeitglied des Hauptschalters weiter, die Zeitstaffelung hilft dann nicht |
| Motion-Kurzschluss vor Haupt-Kurzschluss (Hauptstrom 3 A größer) | 0,1 / 5 % | −14,6 A | überlappt, auch in der Laufzeit (rund 30 / 35 %); PC kann mit ausgehen (B05-05, B06-04) |
| Ruhestromgrenze 12 A unter 13 A der Lift-Leitung | ohne Abgleich 30 / 41 %, mit 3,5 / 16 % | −5,7 A, −2,4 A | Messfehler zu groß (B05X-01, B11-03) |
| Fehlerstrom 13 bis 50 A in einem Abgang | keine Stufe | – | B06-09 |

Bauteilgrenzen: Akku 50 A dauernd und 150 A für 1 bis 3 s, Leitung zum Lift 13 A, J12 12 A bei 10,5 A Bankstrom. Akkusicherung 60 A: Typ offen (B06-05).

### 3.4 Temperatur

![Staffelung Temperatur](U07_bilder/U07_temperatur.png)

| Reihenfolge | falsch (N / G) | Eckabstand | Bewertung |
|---|---|---|---|
| t_warn, t_stop, t_shutdown untereinander | 0 % | gleicher Messfehler | in Ordnung |
| t_shutdown unter 85 °C wahrer Fühlertemperatur | unter 0,1 / 1 % | −1,9 K | die wärmste Stelle liegt bis 24 K höher (B20X-04, B14-02) |
| Firmware-Warnung der Bank vor analoger Abschaltung J14 | 57 / 52 %, ohne Leckstrom von D416 83 / 66 % | −13,8 K | Reihenfolge zufällig: bei 25 °C Platine 76 / 62 % zu spät, bei 85 °C immer vorher (B06X-03) |
| Analoge Bankabschaltung überhaupt | bei 85 °C Platine 1,8 / 15 % nie | – | Leckstrom von D416 (B10-02) |
| Motion-Übertemperatur Q11 (140 bis 160 °C) unter Tg 130 °C | 100 / 100 % | −30 K | schützt das Laminat nicht (B05-03) |

Bauteilgrenzen: 85 °C Umgebung für ESP32-Modul, U16, U17, U21, U26, U32 und U401, Laminat Tg 130 °C, Sperrschicht der MOSFETs 175 °C.

### 3.5 Zeit

![Staffelung Zeit](U07_bilder/U07_zeit.png)

| Reihenfolge | falsch (N / G) | Eckabstand | Bewertung |
|---|---|---|---|
| dip_stop der Firmware vor Motion-Latch U5 | Einbruch auf 25 oder 27,5 V: 0 / 0 %, auf 10 V: 0,2 / 0,2 % | +25, +23, −20 ms | in Ordnung; der Parametervertrag nennt aber 0,1 s als kürzeste Zeit von U5, es sind 23 bis 66 ms (B06-07) |
| Lebenszeichen 0,5 s vor Watchdog 1,36 s | 0 % | +0,85 s | in Ordnung; nach Ausfall des Dienstes löscht U51 erst nach 1,86 bis 2,35 s |
| Startkette vor Ende des Startfensters | 0 / 0 % | +2,4 s | in Ordnung, Startzeit des ESP32 angenommen |
| Wartezeit nach dem Anstecken (C6) vor dem frühesten Einschalten | bei sofortigem Tastendruck 100 / 100 % | −1,4 s | Fehlstart, danach neuer Tastendruck nötig (B07-03) |
| Ablegen der Arme (10 s) vor hartem Aus durch langen Tastendruck | 100 / 100 % | −6,0 s | hartes Aus typisch nach 6,5 s (B20-13, S02-09) |
| Kontaktöffnung bei Erschütterung (bis 1 ms) kürzer als die Reaktion des Not-Halts (0,07 bis 0,18 ms) | 100 / 100 % | −0,9 ms | ein zulässiges Prellen stoppt sofort (T08-01) |

Zuschlag für alle Stopps der Firmware: Der Protokolleintrag wird vor den Ausgängen geschrieben. Das kostet 0,8 ms (höchstens 5 ms) je Eintrag und bei jedem 128. Eintrag 70 ms, höchstens 500 ms (I59, I60, bekannt aus B08-02).

## 4. Tabelle


### 4.1 Hauptschalter (U1 LM74930-Q1)

| Nr. | Größe | Messort | Einheit | 25 °C: min / typ / max | 0 bis 60 °C: min / typ / max | 85 °C: min / typ / max | Streuung N, 0 bis 60 °C | Streuung G, 0 bis 60 °C | Nachbarstufe oder Bauteilgrenze |
|---|---|---|---|---|---|---|---|---|---|
| A01[^A01] | Unterspannung AUS (fallend) | BATT_SENSED_P | V | 28,08 / 29,06 / 30,41 | 28,03 / 29,06 / 30,46 | 28,00 / 29,06 / 30,50 | 28,21 … 30,21 | 28,13 … 30,34 | davor dip_stop 31,0 V (I07) und U5 (B10), danach BMS 27,5 V (Angabe) |
| A02[^A02] | Unterspannung EIN (steigend) | BATT_SENSED_P | V | 30,82 / 31,70 / 33,42 | 30,76 / 31,70 / 33,48 | 30,73 / 31,70 / 33,52 | 30,95 … 33,20 | 30,87 … 33,34 | uv_warn 33,5 V (I01), uv_dock 33,0 V (I03) |
| A03[^A03] | Zuschlag auf A01/A02 durch Leckstrom von C6 (obere Schranke) | BATT_SENSED_P | V | 0,00 / 0,01 / 0,27 | 0,00 / 0,01 / 1,07 | 0,00 / 0,14 / 2,83 | 0,00 … 0,74 | 0,00 … 0,96 | dip_stop 31,0 V (I07) |
| A04[^A04] | Zeitkonstante Unterspannungsfilter (R25‖R26)·C6 | MAIN_UVLO | ms | 320 / 419 / 520 | 272 / 419 / 599 | 272 / 419 / 599 | 312 … 534 | 313 … 534 | Filter U5 (B13) muss kürzer sein |
| A05[^A05] | Verzögerung Unterspannung bei Sprung 36 → 25 V | BATT_SENSED_P | ms | 227 / 418 / 663 | 190 / 418 / 772 | 188 / 418 / 779 | 264 … 596 | 243 … 630 | U5 (B14) muss schneller sein; eFuses ohne Filter (C23) |
| A06[^A06] | Verzögerung Unterspannung bei Sprung 33 → 27,5 V | BATT_SENSED_P | ms | 204 / 529 / 1172 | 168 / 529 / 1401 | 165 / 529 / 1442 | 261 … 939 | 228 … 1052 | U5 (B15) muss schneller sein |
| A07[^A07] | Verzögerung Unterspannung bei Sprung 36 → 10 V | BATT_SENSED_P | ms | 78 / 130 / 189 | 65 / 130 / 219 | 65 / 130 / 220 | 88 … 176 | 82 … 183 | U5 (B16) muss schneller sein |
| A08[^A08] | Entprellung UVLO bis HGATE | U1 | µs | n. m. / 5,0 / 7,0 | n. m. / 5,0 / 7,0 | n. m. / 5,0 / 7,0 | n. m. | n. m. | A04 bestimmt die Zeit |
| A09[^A09] | Überspannung AUS (steigend) | BATT_SENSED_P | V | 43,32 / 44,56 / 46,98 | 43,25 / 44,56 / 47,07 | 43,19 / 44,56 / 47,12 | 43,51 … 46,67 | 43,39 … 46,87 | 42,0 V Akku voll |
| A10[^A10] | Überspannung wieder frei (fallend) | BATT_SENSED_P | V | 39,47 / 40,85 / 42,75 | 39,40 / 40,85 / 42,82 | 39,35 / 40,85 / 42,87 | 39,67 … 42,47 | 39,54 … 42,64 | Akku voll 42,0 V liegt im Hystereseband |
| A11[^A11] | Verzögerung Überspannung bei Sprung 42 → 50 V | BATT_SENSED_P | ms | 0,16 / 0,38 / 1,06 | 0,13 / 0,38 / 1,26 | 0,12 / 0,38 / 1,28 | 0,21 … 0,90 | 0,18 … 0,99 | kurze Spitzen beim Anstecken und Bremsen dürfen nicht auslösen |
| A12[^A12] | Überstrom, Rechenweg des Herstellers (nur Schwellenspannung) | Akkustrom RSH1 | A | 71,0 / 81,2 / 88,9 | 70,6 / 81,2 / 89,4 | 70,4 / 81,2 / 89,7 | 72,2 … 87,6 | 71,4 … 88,5 | BMS 50 A dauernd, 150 A 1–3 s |
| A13[^A13] | Überstrom, mit Spiegel- und Offsetfehler | Akkustrom RSH1 | A | 61,7 / 81,2 / 101,8 | 61,4 / 81,2 / 102,3 | 61,2 / 81,2 / 102,7 | 69,6 … 92,4 | 64,5 … 98,5 | BMS 50 A dauernd, 150 A 1–3 s |
| A14[^A14] | Überstromzeit bis FLT_N (setzt Fehlerspeicher, schaltet EN ab) | MAIN_TMR | ms | 337 / 457 / 741 | 330 / 457 / 762 | 345 / 474 / 777 | 369 … 644 | 349 … 706 | Motion-Zeit (B02) muss kürzer sein; Akkusicherung 60 A (Typ offen) |
| A15[^A15] | Überstromzeit bis HGATE aus durch U1 selbst | MAIN_TMR | ms | 357 / 502 / 881 | 350 / 502 / 905 | 366 / 520 / 923 | 398 … 727 | 372 … 828 | A14 wirkt vorher |
| A16[^A16] | Kurzschluss | Akkustrom RSH1 | A | 103,1 / 120,3 / 133,0 | 102,6 / 120,3 / 133,6 | 102,3 / 120,3 / 134,0 | 108,2 … 128,8 | 104,5 … 131,7 | BMS 150 A |
| A17[^A17] | Kurzschluss: Filter R23·C5 plus Laufzeit U1 | U1 | µs | 3,5 / 7,2 / 9,3 | 3,5 / 7,2 / 9,3 | 3,5 / 7,2 / 9,3 | 3,8 … 9,1 | 3,5 … 9,3 | Motion-Kurzschluss (B05) sollte schneller sein |
| A18[^A18] | Rückstrom, schneller Komparator | Q4–Q6 | A | 13 / 35 / 70 | 10 / 35 / 79 | 9 / 24 / 47 | 15 … 58 | 12 … 69 | Rückspeisung in den Akku nicht erlaubt (BAT-003) |
| A19[^A19] | Rückstrom: Laufzeit DGATE aus | U1 | µs | n. m. / 0,50 / 0,95 | n. m. / 0,50 / 0,95 | n. m. / 0,50 / 0,95 | n. m. | n. m. | U1 verträgt −1 V am Akkueingang (B03A-01) |
| A20[^A20] | Durchlassregelung: unterhalb dieses Stroms regelt U1 auf 10,4 mV | Q4–Q6 | A | 9 / 34 / 60 | 7 / 34 / 67 | 6 / 23 / 40 | 12 … 51 | 9 … 60 | BAT-003: kein Rückstrom |
| A21[^A21] | Rückstrom unter A18: Zeit, bis der Regler die Gates Q4–Q6 entladen hat | MAIN_DGATE | ms | 18 / 56 / 240 | 18 / 56 / 240 | 18 / 56 / 240 | 25 … 154 | 19 … 223 | BAT-003 |
| A22[^A22] | Durchlass wieder ein V(AC_FWD) | A–C | mV | 150 / 177 / 200 | 150 / 177 / 200 | 150 / 177 / 200 | 152 … 199 | 150 … 200 | BAT-003: kein Rückstrom |
| A23[^A23] | Pegel MAIN_EN bei AON_WAKE_EN = high | MAIN_EN | V | 1,59 / 1,66 / 1,74 | 1,55 / 1,66 / 1,78 | 1,54 / 1,66 / 1,79 | 1,58 … 1,75 | 1,57 … 1,76 | V(ENR) ≤ 1,05 V |
| A24[^A24] | EN-Schwelle steigend (fallend ≥ 0,41 V, typ. 0,7 V) | MAIN_EN | V | n. m. / 0,80 / 1,05 | n. m. / 0,80 / 1,05 | n. m. / 0,80 / 1,05 | n. m. | n. m. | Pegel A23 |
| A25[^A25] | Einschaltverzug bis Gatetreiber bereit (175 µs + C2·V(CAP_UVLOR)/I(CAP)) | U1 | ms | 1,14 / 2,59 / 6,95 | 0,98 / 2,59 / 7,96 | 0,98 / 2,59 / 7,96 | 1,51 … 5,04 | 1,29 … 6,24 | Startmaske F07 |
| A26[^A26] | Anstieg SYS_BUS: Gateladung Q1–Q3 bis Vollspannung 36 V | MAIN_HGATE | ms | 2,2 / 6,5 / 16,3 | 2,2 / 6,5 / 16,3 | 2,2 / 6,5 / 16,3 | 3,7 … 11,6 | 2,6 … 14,9 | Startmaske F07, Startfenster F06 |
| A27[^A27] | Ladungspumpe: Unterspannung CAP–VS steigend | U1 | V | 5,4 / 6,6 / 7,9 | 5,4 / 6,6 / 7,9 | 5,4 / 6,6 / 7,9 | 5,5 … 7,8 | 5,4 … 7,9 | Ladungspumpe regelt auf 11,0…14,1 V |
| A28[^A28] | VS-Einschaltschwelle steigend | U1 | V | 2,4 / 2,6 / 2,9 | 2,4 / 2,6 / 2,9 | 2,4 / 2,6 / 2,9 | 2,4 … 2,9 | 2,4 … 2,9 | BMS 27,5 V |
| A29[^A29] | Wartezeit nach dem Anstecken des Akkus, bis U1 einschalten kann (42 V) | MAIN_UVLO | s | 0,43 / 0,61 / 0,86 | 0,37 / 0,61 / 0,99 | 0,37 / 0,61 / 0,99 | 0,45 … 0,81 | 0,44 … 0,84 | frühestes EN 0,25 s nach dem Anstecken (E03 + F01) |
| A30[^A30] | Wartezeit nach dem Anstecken des Akkus, bis U1 einschalten kann (36 V) | MAIN_UVLO | s | 0,64 / 0,92 / 1,43 | 0,54 / 0,92 / 1,65 | 0,54 / 0,92 / 1,66 | 0,67 … 1,29 | 0,65 … 1,36 | frühestes EN 0,25 s nach dem Anstecken (E03 + F01) |
| A31[^A31] | Wartezeit nach dem Anstecken des Akkus, bis U1 einschalten kann (34 V) | MAIN_UVLO | s | 0,78 / 1,17 / 2,21 | 0,66 / 1,17 / 2,60 | 0,65 / 1,17 / 2,65 | 0,83 … 1,82 | 0,80 … 2,01 | frühestes EN 0,25 s nach dem Anstecken (E03 + F01) |
| A32[^A32] | Verschiebung von A01/A02 durch Masseversatz bei 50 A (150 A: +0,48…+0,54 V) | BATT_SENSED_P | V | 0,15 / 0,17 / 0,21 | 0,15 / 0,17 / 0,21 | 0,15 / 0,17 / 0,21 | 0,15 … 0,21 | 0,15 … 0,21 | Zuschlag zu A01 und A02 |
| A33[^A33] | Verschiebung von A09/A10 durch Masseversatz bei 50 A (150 A: +0,66 V) | BATT_SENSED_P | V | 0,21 / 0,22 / 0,28 | 0,21 / 0,22 / 0,28 | 0,21 / 0,22 / 0,28 | 0,21 … 0,28 | 0,21 … 0,28 | Zuschlag zu A09 und A10 |
| A34[^A34] | Überstrom, Rückfallschwelle: Zeitglied läuft weiter, bis der Strom darunter fällt | Akkustrom RSH1 | A | 58,1 / 76,5 / 96,6 | 57,7 / 76,5 / 97,1 | 57,5 / 76,5 / 97,5 | 65,7 … 87,5 | 60,7 … 93,2 | Motion-Überstrom (B01) plus Strom für PC und 5 V |
| A35[^A35] | Fehlermeldung FLT_N nach Unter- oder Überspannung | U1 | µs | n. m. / 3,0 / n. m. | n. m. / 3,0 / n. m. | n. m. / 3,0 / n. m. | n. m. | n. m. | Startmaske F07; Abtastung der Firmware 10 ms (B07X-02) |
| A36[^A36] | Kurzschluss beim Einschalten: Abschaltverzug | U1 | µs | n. m. / 4,0 / 4,6 | n. m. / 4,0 / 4,6 | n. m. / 4,0 / 4,6 | n. m. | n. m. | Kurzschlussfestigkeit Q1–Q3 |
| A37[^A37] | Betriebsspannung U1 am Pin A: Einschalten (Ausschalten 2,0/2,25/2,45 V) | MAIN_COMMON | V | 2,20 / 2,45 / 2,70 | 2,20 / 2,45 / 2,70 | 2,20 / 2,45 / 2,70 | 2,22 … 2,68 | 2,20 … 2,70 | Einbruch bei hartem Kurzschluss (B06-04) |

### 4.2 Motion-Gate (U2 TPS48110-Q1) und Unterspannungs-Latch (U5)

| Nr. | Größe | Messort | Einheit | 25 °C: min / typ / max | 0 bis 60 °C: min / typ / max | 85 °C: min / typ / max | Streuung N, 0 bis 60 °C | Streuung G, 0 bis 60 °C | Nachbarstufe oder Bauteilgrenze |
|---|---|---|---|---|---|---|---|---|---|
| B01[^B01] | Überstrom | Motion-Strom RSH2 | A | 57,7 / 61,2 / 63,8 | 57,4 / 61,2 / 64,1 | 57,2 / 61,2 / 64,3 | 58,3 … 63,3 | 57,9 … 63,6 | Dauerstrom Akku 50 A |
| B02[^B02] | Überstromzeit bis FLT_I (löscht Freigabe-Latch U27, schaltet INP ab) | MOTION_TMR | ms | 114 / 144 / 189 | 112 / 144 / 194 | 117 / 149 / 198 | 123 … 173 | 117 … 185 | Haupt-Überstromzeit (A14) muss länger sein |
| B03[^B03] | Überstromzeit bis PD low durch U2 selbst | MOTION_TMR | ms | 124 / 158 / 206 | 121 / 158 / 212 | 127 / 164 / 216 | 135 … 189 | 127 … 201 | B02 wirkt vorher |
| B04[^B04] | Kurzschluss | Motion-Strom RSH2 | A | 86,5 / 100,0 / 113,7 | 86,2 / 100,0 / 114,2 | 85,9 / 100,0 / 114,5 | 87,9 … 111,8 | 86,9 … 113,3 | BMS 150 A |
| B05[^B05] | Kurzschluss: Filter R32·C12 plus Laufzeit U2 | U2 | µs | 2,6 / 6,7 / 7,9 | 2,6 / 6,7 / 7,9 | 2,6 / 6,7 / 7,9 | 3,0 … 7,7 | 2,7 … 7,8 | Haupt-Kurzschluss (A17) sollte langsamer sein |
| B06[^B06] | Unterspannung U2 AUS (fallend) | SYS_BUS_P | V | 25,91 / 26,21 / 26,79 | 25,87 / 26,21 / 26,84 | 25,84 / 26,21 / 26,87 | 25,98 … 26,67 | 25,94 … 26,74 | U5 (B10) muss höher liegen; BMS 27,5 V |
| B07[^B07] | Unterspannung U2 EIN (steigend) | SYS_BUS_P | V | 27,32 / 27,86 / 28,45 | 27,28 / 27,86 / 28,49 | 27,25 / 27,86 / 28,53 | 27,42 … 28,32 | 27,36 … 28,40 | BMS 27,5 V |
| B08[^B08] | Zeitkonstante Unterspannungsfilter U2 (R35‖R36)·C406 | MOTION_UVLO | ms | 245 / 333 / 433 | 208 / 333 / 498 | 208 / 333 / 498 | 242 … 440 | 242 … 440 | Filter U5 (B13) muss kürzer sein |
| B09[^B09] | Einschaltverzug U2 nach SYS_BUS-Anstieg auf 36 V (MOTION_UVLO bis 1,18 V) | MOTION_UVLO | ms | 349 / 522 / 757 | 296 / 522 / 874 | 295 / 522 / 876 | 362 … 733 | 359 … 741 | motion_start_delay_ms (I42), ramp_timeout_ms (I43) |
| B10[^B10] | Unterspannungs-Latch U5 AUS (fallend) | SYS_BUS_P | V | 28,57 / 29,24 / 29,91 | 28,35 / 29,24 / 30,14 | 28,25 / 29,24 / 30,25 | 28,71 … 29,76 | 28,54 … 29,93 | dip_stop 31,0 V (I07) darüber, Haupt-Unterspannung (A01) gleich hoch |
| B11[^B11] | Unterspannungs-Latch U5 frei (steigend) | SYS_BUS_P | V | 28,69 / 29,38 / 30,03 | 28,47 / 29,38 / 30,26 | 28,36 / 29,38 / 30,37 | 28,85 … 29,89 | 28,67 … 30,07 | kleinste Startspannung (A02) |
| B12[^B12] | Zuschlag auf B10/B11 durch Leckstrom von C401 (obere Schranke) | SYS_BUS_P | V | 0,00 / 0,00 / 0,08 | 0,00 / 0,00 / 0,33 | 0,00 / 0,04 / 0,88 | 0,00 … 0,23 | 0,00 … 0,30 | dip_stop 31,0 V (I07) |
| B13[^B13] | Zeitkonstante Filter U5 (R62‖R63)·C401 | MOTION_LATCH_UV_SENSE | ms | 106 / 136 / 169 | 90 / 136 / 195 | 90 / 136 / 195 | 103 … 174 | 103 … 174 | dip_stop 20 ms (I30) kürzer, A04 länger |
| B14[^B14] | Verzögerung U5 bei Sprung 36 → 25 V | SYS_BUS_P | ms | 85 / 130 / 190 | 68 / 130 / 231 | 66 / 130 / 238 | 93 … 176 | 89 … 184 | dip_stop (I30) vorher, Hauptschalter (A05) nachher |
| B15[^B15] | Verzögerung U5 bei Sprung 33 → 27,5 V | SYS_BUS_P | ms | 87 / 157 / 276 | 66 / 157 / 363 | 62 / 157 / 389 | 103 … 234 | 93 … 262 | dip_stop (I30) vorher, Hauptschalter (A06) nachher |
| B16[^B16] | Verzögerung U5 bei Sprung 36 → 10 V | SYS_BUS_P | ms | 28 / 41 / 57 | 23 / 41 / 68 | 22 / 41 / 69 | 30 … 54 | 29 … 56 | dip_stop (I30) vorher, Hauptschalter (A07) nachher |
| B17[^B17] | Dauer der Unterspannungsmeldung von U5 nach dem Einschalten (36 V) | MOTION_FLT_N | ms | 169 / 231 / 303 | 141 / 231 / 356 | 140 / 231 / 359 | 173 … 298 | 171 … 301 | motion_start_delay 500 ms |
| B18[^B18] | Dauer der Unterspannungsmeldung von U5 nach dem Einschalten (32 V) | MOTION_FLT_N | ms | 240 / 342 / 470 | 198 / 342 / 564 | 196 / 342 / 577 | 252 … 446 | 246 … 460 | motion_start_delay 500 ms |
| B19[^B19] | Rampe MOTION_BUS 0 → 36 V | MOTION_BUS_P | ms | 27,4 / 36,1 / 53,2 | 27,3 / 36,1 / 53,4 | 27,2 / 36,1 / 53,6 | 30,7 … 44,9 | 28,9 … 49,5 | ramp_timeout_ms 500 |
| B20[^B20] | Ladestrom je 1 mF Buskapazität während der Rampe | MOTION_BUS_P | A | 0,68 / 1,00 / 1,31 | 0,67 / 1,00 / 1,32 | 0,67 / 1,00 / 1,32 | 0,81 … 1,17 | 0,73 … 1,25 | Überstrom 58 A |
| B21[^B21] | Laden der Bootstrap-Kondensatoren C9 + C29 bis V(BST_UVLOR) | MOTION_BST | ms | 423 / 617 / 1026 | 360 / 617 / 1180 | 360 / 617 / 1180 | 490 … 855 | 462 … 935 | motion_start_delay_ms (I42), ramp_timeout_ms (I43) |
| B22[^B22] | Übertemperatur an Q11 AUS | Q11 (x 175, y 76) | °C | 140 / 150 / 160 | 140 / 150 / 160 | 140 / 150 / 160 | 141 … 159 | 140 … 160 | Basismaterial Tg 130 °C |
| B23[^B23] | Abschaltlaufzeit INP ↓ → PD ↓ | U2 | µs | n. m. / n. m. / 1,0 | n. m. / n. m. / 1,0 | n. m. / n. m. / 1,0 | n. m. | n. m. | Teil von B05 und G07 |
| B24[^B24] | Abschaltlaufzeit UVLO ↓ → PD ↓ | U2 | µs | 0,0 / 3,5 / 6,0 | 0,0 / 3,5 / 6,0 | 0,0 / 3,5 / 6,0 | 0,2 … 5,9 | 0,0 … 6,0 | Teil von B30 |
| B25[^B25] | Strommessung: Empfindlichkeit am ADC | MOTION_IMON_ADC | µV/A | 10191 / 10465 / 10743 | 10126 / 10465 / 10811 | 10080 / 10465 / 10859 | 10261 … 10673 | 10228 … 10705 | Firmware rechnet mit 10 465 µV/A |
| B26[^B26] | Motion-Gate bereit nach dem Einschalten des Systembusses (36 V): EN/UVLO und Bootstrap | U2 | s | 0,48 / 0,85 / 1,51 | 0,41 / 0,85 / 1,74 | 0,41 / 0,85 / 1,74 | 0,64 … 1,14 | 0,58 … 1,26 | motion_start_delay_ms 500 ab Firmwarestart; ramp_timeout_ms 500 |
| B27[^B27] | Motion-Gate bereit nach dem Einschalten des Systembusses (30 V): EN/UVLO und Bootstrap | U2 | s | 0,59 / 0,93 / 1,72 | 0,50 / 0,93 / 1,98 | 0,50 / 0,93 / 1,98 | 0,71 … 1,33 | 0,68 … 1,42 | motion_start_delay_ms 500 ab Firmwarestart; ramp_timeout_ms 500 |
| B28[^B28] | Rampe MOTION_BUS 0 → 36 V mit gerade freigegebener Bootstrapspannung | MOTION_BUS_P | ms | 47 / 69 / 138 | 47 / 69 / 139 | 47 / 69 / 140 | 54 … 102 | 50 … 123 | ramp_timeout_ms 500 (kleinster erlaubter Wert 100) |
| B29[^B29] | Zuschlag auf B06/B07 durch Leckstrom von C406 (obere Schranke) | SYS_BUS_P | V | 0,00 / 0,01 / 0,24 | 0,00 / 0,01 / 0,93 | 0,00 / 0,12 / 2,47 | 0,00 … 0,65 | 0,00 … 0,84 | U5-Latch B10 |
| B30[^B30] | Verzögerung Unterspannung U2 bei Sprung 36 → 10 V | SYS_BUS_P | ms | 107 / 157 / 212 | 90 / 157 / 246 | 90 / 157 / 247 | 113 … 208 | 111 … 210 | U5 (B16) muss schneller sein |
| B31[^B31] | Dauer der Meldung FLT_I nach dem Abschalten (INP low) | MOTION_FLT_N | µs | n. m. / 260 / n. m. | n. m. / 260 / n. m. | n. m. / 260 / n. m. | n. m. | n. m. | Abtastung der Firmware 10 ms (B05-02) |
| B32[^B32] | Selbsttätiger Neuversuch von U2 nach Übertemperatur | U2 | ms | n. m. / 512 / n. m. | n. m. / 512 / n. m. | n. m. / 512 / n. m. | n. m. | n. m. | Freigabe-Latch U27 |

### 4.3 eFuses (U3, U4 TPS26631)

| Nr. | Größe | Messort | Einheit | 25 °C: min / typ / max | 0 bis 60 °C: min / typ / max | 85 °C: min / typ / max | Streuung N, 0 bis 60 °C | Streuung G, 0 bis 60 °C | Nachbarstufe oder Bauteilgrenze |
|---|---|---|---|---|---|---|---|---|---|
| C01[^C01] | PC-Abgang: Strombegrenzung I(OL) (R40) | J9 | A | 2,77 / 2,98 / 3,19 | 2,77 / 2,98 / 3,19 | 2,76 / 2,98 / 3,20 | 2,78 … 3,18 | 2,77 … 3,19 | PC-003: 3 A bei schwachem Akku; J9 12 A |
| C02[^C02] | 5-V-Abgang: Strombegrenzung I(OL) (R50) | J10 | A | 1,82 / 1,98 / 2,14 | 1,82 / 1,98 / 2,14 | 1,82 / 1,98 / 2,14 | 1,83 … 2,13 | 1,82 … 2,14 | J10 12 A; Wandler DDR-30L-5 |
| C03[^C03] | PC-Abgang: Pulsgrenze 2·I(OL) (erst nach PGOOD) | J9 | A | 5,54 / 5,96 / 6,38 | 5,53 / 5,96 / 6,39 | 5,53 / 5,96 / 6,39 | 5,57 … 6,35 | 5,54 … 6,38 | J9 12 A; Haupt-Überstrom (A13) |
| C04[^C04] | 5-V-Abgang: Pulsgrenze 2·I(OL) | J10 | A | 3,64 / 3,96 / 4,28 | 3,64 / 3,96 / 4,29 | 3,63 / 3,96 / 4,29 | 3,66 … 4,26 | 3,64 … 4,28 | J10 12 A; Haupt-Überstrom (A13) |
| C05[^C05] | Schnellabschaltung I(FASTRIP) = 3·I(OL); I(SCP) 45 A | U3/U4 | A | n. m. / 8,94 / n. m. | n. m. / 8,94 / n. m. | n. m. / 8,94 / n. m. | n. m. | n. m. | Einschaltstrom der Wandler (PC-Wandler offen) |
| C06[^C06] | Dauer der Pulsgrenze t(CB) | U3/U4 | ms | 20,0 / 25,5 / 31,0 | 20,0 / 25,5 / 31,0 | 20,0 / 25,5 / 31,0 | 20,3 … 30,7 | 20,0 … 31,0 | Haupt-Überstromzeit (A14) |
| C07[^C07] | Dauer der Strombegrenzung bis Abschalten t(CL) | U3/U4 | ms | 129 / 162 / 202 | 129 / 162 / 202 | 129 / 162 / 202 | 131 … 200 | 129 … 202 | Haupt-Überstromzeit (A14) |
| C08[^C08] | FLT-Verzögerung in der Strombegrenzung | U3/U4 | ms | 1,09 / 1,30 / 1,60 | 1,09 / 1,30 / 1,60 | 1,09 / 1,30 / 1,60 | 1,10 … 1,58 | 1,09 … 1,60 | Firmware wertet FLT ohne Entprellung (S06-01) |
| C09[^C09] | Unterspannung EIN (steigend) | SYS_BUS_P | V | 23,56 / 24,12 / 24,68 | 23,52 / 24,12 / 24,72 | 23,50 / 24,12 / 24,75 | 23,66 … 24,58 | 23,60 … 24,64 | BMS 27,5 V |
| C10[^C10] | Unterspannung AUS (fallend) | SYS_BUS_P | V | 21,84 / 22,55 / 23,19 | 21,80 / 22,55 / 23,23 | 21,78 / 22,55 / 23,25 | 21,95 … 23,09 | 21,88 … 23,15 | BMS 27,5 V |
| C11[^C11] | Überspannung AUS (steigend) | SYS_BUS_P | V | 48,30 / 49,44 / 50,59 | 48,21 / 49,44 / 50,67 | 48,16 / 49,44 / 50,74 | 48,50 … 50,38 | 48,37 … 50,50 | TPS2663 60 V Betrieb, 67 V Grenzwert |
| C12[^C12] | Überspannung wieder EIN (fallend, selbsttätig) | SYS_BUS_P | V | 44,76 / 46,23 / 47,53 | 44,68 / 46,23 / 47,61 | 44,63 / 46,23 / 47,67 | 44,98 … 47,33 | 44,84 … 47,45 | Chopper EIN 43,0 V (D01), Motion aus 46 V (D04) |
| C13[^C13] | Überspannung: Laufzeit bis FLT | U3/U4 | µs | 8,5 / 11,0 / 14,0 | 8,5 / 11,0 / 14,0 | 8,5 / 11,0 / 14,0 | 8,7 … 13,8 | 8,5 … 14,0 | Klemmdauer von D2 beim Abschalten des Motion-Gates (B16X-02) |
| C14[^C14] | Freigabe SHDN: Busspannung, ab der V(SHDN) die Schwelle erreicht | SYS_BUS_P | V | 0,5 / 13,5 / 26,9 | 0,4 / 13,5 / 27,1 | 0,4 / 13,5 / 27,2 | 4,4 … 22,6 | 1,1 … 25,9 | BMS 27,5 V, Haupt-Unterspannung (A01) |
| C15[^C15] | Pegel V(SHDN) bei 50 V am Bus | PC_SHDN/LOGIC_SHDN | V | 3,72 / 3,79 / 3,86 | 3,70 / 3,79 / 3,88 | 3,68 / 3,79 / 3,90 | 3,72 … 3,86 | 3,72 … 3,86 | Grenzwert 5,5 V, Betrieb 5 V |
| C16[^C16] | Rampe am Ausgang 0 → 36 V (C20/C25 22 nF) | PC_BUCK_IN_P/LOGIC_BUCK_IN_P | ms | 13,0 / 15,8 / 19,9 | 13,0 / 15,8 / 20,0 | 13,0 / 15,8 / 20,0 | 13,8 … 18,5 | 13,3 … 19,4 | Startfenster (F06) |
| C17[^C17] | Einschaltverzug 742 µs + 49,5·C(dVdT) | U3/U4 | ms | n. m. / 1,83 / n. m. | n. m. / 1,83 / n. m. | n. m. / 1,83 / n. m. | n. m. | n. m. | Startfenster (F06) |
| C18[^C18] | Thermische Regelung (Anlauf) | U3/U4 Sperrschicht | °C | 136 / 145 / 154 | 136 / 145 / 154 | 136 / 145 / 154 | 137 … 153 | 136 … 154 | Sperrschicht U3/U4 höchstens 150 °C dauernd |
| C19[^C19] | Thermische Abschaltung | U3/U4 Sperrschicht | °C | n. m. / 165 / n. m. | n. m. / 165 / n. m. | n. m. / 165 / n. m. | n. m. | n. m. | Sperrschicht U3/U4 höchstens 150 °C dauernd |
| C20[^C20] | Rückstrommeldung V(IN)–V(OUT) | U3/U4 | mV | −20 / −15 / −9 | −20 / −15 / −9 | −20 / −15 / −9 | −20 … −9 | −20 … −9 | Fehlmeldung PC-eFuse (S06-01) |
| C21[^C21] | Ausgang gut PGTH (steigend) | PC_BUCK_IN_P/LOGIC_BUCK_IN_P | V | 23,56 / 24,12 / 24,68 | 23,52 / 24,12 / 24,72 | 23,50 / 24,12 / 24,75 | 23,66 … 24,58 | 23,60 … 24,64 | Wandler arbeiten ab 18 V (E06) |
| C22[^C22] | Ausgang gut PGTH (fallend) | PC_BUCK_IN_P/LOGIC_BUCK_IN_P | V | 21,84 / 22,57 / 23,19 | 21,80 / 22,57 / 23,23 | 21,78 / 22,57 / 23,25 | 21,95 … 23,09 | 21,88 … 23,15 | Wandler arbeiten bis 17 V (E06) |
| C23[^C23] | Unterspannung: Laufzeit bis FLT und Abschalten | U3/U4 | µs | 9 / 11 / 16 | 9 / 11 / 16 | 9 / 11 / 16 | 9 … 16 | 9 … 16 | Hauptschalter überbrückt A05–A07 |
| C24[^C24] | Wiedereinschalten nach Unterspannung, Ausgang noch über PGTH | U3/U4 | µs | 70 / 150 / 251 | 70 / 150 / 251 | 70 / 150 / 251 | 74 … 246 | 70 … 251 | Überbrückungszeit der Wandler |
| C25[^C25] | Wiedereinschalten nach Überspannung, Ausgang noch über PGTH | U3/U4 | µs | 58 / 129 / 225 | 58 / 129 / 225 | 58 / 129 / 225 | 63 … 219 | 58 … 225 | Überbrückungszeit der Wandler |
| C26[^C26] | Wiedereinschalten nach Unterspannung mit neuer Rampe bis 36 V (Ausgang unter PGTH) | PC_BUCK_IN_P/LOGIC_BUCK_IN_P | ms | 14,3 / 17,7 / 22,3 | 14,3 / 17,7 / 22,4 | 14,3 / 17,7 / 22,4 | 15,5 … 20,4 | 14,9 … 21,4 | Überbrückungszeit der Wandler |
| C27[^C27] | Selbsttätiges Wiedereinschalten nach Überstrom oder Übertemperatur | U3/U4 | ms | n. m. / n. m. / n. m. | n. m. / n. m. / n. m. | n. m. / n. m. / n. m. | n. m. | n. m. | Hauptschalter aus/ein nötig |
| C28[^C28] | Rückkehr der Meldung FLT nach Unterspannung | U3/U4 | µs | 500 / 617 / 700 | 500 / 617 / 700 | 500 / 617 / 700 | 507 … 695 | 500 … 700 | Abtastung der Firmware 10 ms |
| C29[^C29] | Rückstrom bis Meldung an FLT | U3/U4 | µs | 500 / 617 / 800 | 500 / 617 / 800 | 500 / 617 / 800 | 507 … 788 | 500 … 800 | Abtastung der Firmware 10 ms |
| C30[^C30] | Laufzeit der Schnellabschaltung zwischen I(FASTRIP) und I(SCP) (darüber typisch 1 µs) | U3/U4 | µs | 2,2 / 3,2 / 4,5 | 2,2 / 3,2 / 4,5 | 2,2 / 3,2 / 4,5 | 2,3 … 4,4 | 2,2 … 4,5 | Motion-Kurzschluss B05 |

### 4.4 Bremschopper und Motion-Überspannung

| Nr. | Größe | Messort | Einheit | 25 °C: min / typ / max | 0 bis 60 °C: min / typ / max | 85 °C: min / typ / max | Streuung N, 0 bis 60 °C | Streuung G, 0 bis 60 °C | Nachbarstufe oder Bauteilgrenze |
|---|---|---|---|---|---|---|---|---|---|
| D01[^D01] | Chopper EIN | MOTION_BUS_P | V | 42,83 / 43,00 / 43,17 | 42,72 / 43,00 / 43,28 | 42,66 / 43,00 / 43,33 | 42,85 … 43,14 | 42,82 … 43,17 | 42,0 V Akku voll |
| D02[^D02] | Chopper AUS | MOTION_BUS_P | V | 42,23 / 42,40 / 42,57 | 42,10 / 42,40 / 42,69 | 42,05 / 42,40 / 42,75 | 42,26 … 42,54 | 42,22 … 42,58 | 42,0 V Akku voll |
| D03[^D03] | Chopper Hysterese | MOTION_BUS_P | V | 0,591 / 0,598 / 0,605 | 0,581 / 0,598 / 0,615 | 0,580 / 0,598 / 0,616 | 0,584 … 0,612 | 0,583 … 0,614 | D02 muss über 42,0 V bleiben |
| D04[^D04] | Überspannung Motion-Bus: Abschaltung über U32B, U34, Latch U27 | MOTION_BUS_P | V | 45,82 / 46,00 / 46,18 | 45,70 / 46,00 / 46,30 | 45,64 / 46,00 / 46,36 | 45,85 … 46,15 | 45,81 … 46,19 | TVS D60 ab 47,8 V |
| D05[^D05] | Laufzeit Überspannung bis PD aus | U32–U2 | µs | 2,5 / 10,9 / 35,1 | 2,5 / 10,9 / 35,1 | 2,5 / 10,9 / 35,1 | 5,0 … 31,5 | 3,6 … 33,9 | Busanstieg rund 2 V/ms (8,6 A, 4,3 mF) |
| D06[^D06] | Laufzeit Chopper EIN/AUS | U32–Q40 | µs | 0,4 / 2,3 / 4,1 | 0,4 / 2,3 / 4,1 | 0,4 / 2,3 / 4,1 | 1,1 … 3,5 | 0,6 … 3,9 | Busanstieg rund 2 V/ms (8,6 A, 4,3 mF) |
| D07[^D07] | Referenzfreigabe U36: Abfall (fallend) | CHOP_REF2V5 | V | 2,255 / 2,308 / 2,361 | 2,252 / 2,308 / 2,364 | 2,250 / 2,308 / 2,367 | 2,265 … 2,352 | 2,259 … 2,357 | Referenz 2,5 V |
| D08[^D08] | Referenzfreigabe U36: Freigabe (steigend) | CHOP_REF2V5 | V | 2,255 / 2,343 / 2,432 | 2,252 / 2,343 / 2,435 | 2,250 / 2,343 / 2,438 | 2,284 … 2,401 | 2,264 … 2,422 | Referenz 2,5 V |
| D09[^D09] | Freigabeverzug U36 (CT offen) | CHOP_QUALIFY_N | ms | 12 / 20 / 28 | 12 / 20 / 28 | 12 / 20 / 28 | 12 … 28 | 12 … 28 | chop_ready_wait_ms 300 |
| D10[^D10] | Hilfsspannung CHOP_10V | CHOP_10V | V | 9,84 / 9,97 / 10,10 | 9,68 / 9,97 / 10,26 | 9,67 / 9,97 / 10,27 | 9,73 … 10,20 | 9,71 … 10,23 | U31 18 V, U33 und Q43 20 V |
| D11[^D11] | Bankfühler J14: Widerstand am Abschaltpunkt | CHOP_NTC | Ohm | 1041 / 1071 / 1106 | 763 / 1071 / 1130 | 0 / 139 / 616 | 830 … 1114 | 807 … 1121 | Kabel- und Kontaktwiderstand an J14 |
| D12[^D12] | Bankfühler J14: Abschalttemperatur ohne Leckstrom D416 | Widerstandsbank | °C | 82,4 / 84,1 / 86,0 | 82,1 / 84,1 / 86,4 | 82,0 / 84,1 / 86,5 | 83,0 … 85,3 | 82,5 … 85,9 | Drähte und Stecker; RH100 selbst bis 250 °C |
| D13[^D13] | Bankfühler J14: Abschalttemperatur mit Leckstrom D416 | Widerstandsbank | °C | 82,8 / 85,0 / 87,1 | 82,2 / 85,0 / 97,3 | 101,8 / 162,1 / nie | 83,4 … 93,2 | 82,9 … 94,2 | Warnung J15 (I20); Kabel und Klebung der Bank |
| D14[^D14] | Bankfühler J14: Erkennung offener Fühler, Widerstand | CHOP_NTC | kOhm | 872 / 1000 / 1170 | 812 / 1000 / 1297 | 811 / 1000 / 1300 | 825 … 1264 | 816 … 1289 | Leitungsbruch an J14 |
| D15[^D15] | Abstand der Offen-Erkennung: V(CHOP_NTC offen) – Schwelle | CHOP_NTC_CMP | mV | 21,2 / 30,2 / 42,6 | 19,1 / 30,2 / 149,1 | 19,1 / 235,5 / 563,8 | 21,8 … 111,5 | 19,9 … 131,2 | muss größer als 0 sein |
| D16[^D16] | Strom in der Bank bei 43 V (4,1 Ohm) | J12 | A | 10,0 / 10,5 / 11,0 | 10,0 / 10,5 / 11,0 | 10,0 / 10,5 / 11,0 | 10,0 … 11,0 | 10,0 … 11,0 | Bremsfall höchstens 8,6 A; J12 12 A |
| D17[^D17] | Treiber U33: Einschaltschwelle VDD | CHOP_10V | V | 3,91 / 4,20 / 4,50 | 3,70 / 4,20 / 4,65 | 3,70 / 4,20 / 4,65 | 3,73 … 4,62 | 3,70 … 4,65 | CHOP_10V (D10) |
| D18[^D18] | Zeit vom Öffnen des Motion-Gates bis Chopper bereit | CHOP_READY_N | ms | 17 / 33 / 61 | 17 / 33 / 61 | 17 / 33 / 61 | 23 … 53 | 18 … 59 | chop_ready_wait_ms 300 |
| D19[^D19] | Spannung an den Armklemmen über dem Messpunkt des Choppers bei 11,2 A Bankstrom | MOTION_BUS_P | mV | 136 / 136 / 171 | 136 / 136 / 171 | 136 / 136 / 171 | 136 … 169 | 136 … 171 | Hysterese (D03) |
| D20[^D20] | Referenzfreigabe U36: Versorgung, ab der der Ausgang zugesichert gilt | CHOP_REF2V5 | V | n. m. / n. m. / 0,8 | n. m. / n. m. / 0,8 | n. m. / n. m. / 0,8 | n. m. | n. m. | Q44 leitet ab 0,51…0,62 V an der Referenz (U03-01) |

### 4.5 Versorgungen, Reset, Watchdog

| Nr. | Größe | Messort | Einheit | 25 °C: min / typ / max | 0 bis 60 °C: min / typ / max | 85 °C: min / typ / max | Streuung N, 0 bis 60 °C | Streuung G, 0 bis 60 °C | Nachbarstufe oder Bauteilgrenze |
|---|---|---|---|---|---|---|---|---|---|
| E01[^E01] | Always-on 3,3 V | AON_3V3 | V | 3,247 / 3,343 / 3,443 | 3,179 / 3,343 / 3,514 | 3,169 / 3,343 / 3,525 | 3,226 … 3,462 | 3,206 … 3,484 | U17 gibt spätestens bei 3,00 V frei (E02); U16 arbeitet ab E17; Logik höchstens 3,6 V |
| E02[^E02] | Always-on-Reset U17 fallend (Hysterese 29 mV typ.) | AON_3V3 | V | 2,857 / 2,930 / 2,974 | 2,857 / 2,930 / 2,974 | 2,857 / 2,930 / 2,974 | 2,861 … 2,972 | 2,857 … 2,974 | E01 darüber, U16 (2,5 V fallend) darunter |
| E03[^E03] | Always-on-Reset U17: Verzögerung | AON_RESET_N | ms | 120 / 200 / 350 | 120 / 200 / 350 | 120 / 200 / 350 | 125 … 341 | 120 … 350 | Ladezeit von C6 (A29–A31) |
| E04[^E04] | 5-V-Versorgung (DDR-30L-5) | V5V | V | 4,900 / 5,000 / 5,100 | 4,849 / 5,000 / 5,154 | 4,812 / 5,000 / 5,192 | 4,902 … 5,099 | 4,870 … 5,132 | TLV1117LV Betrieb 5,5 V, Grenzwert 6,0 V |
| E05[^E05] | 5-V-Wandler: eigene Überspannungsabschaltung | V5V | V | 5,75 / 6,76 / 7,00 | 5,75 / 6,76 / 7,00 | 5,75 / 6,76 / 7,00 | 5,81 … 6,98 | 5,75 … 7,00 | Bauteile an V5V: 6,0 V (U12), 7 V (U13, U14) |
| E06[^E06] | 5-V-Wandler: Unterspannung am Eingang | LOGIC_BUCK_IN_P | V | 17,0 / 17,5 / 18,0 | 17,0 / 17,5 / 18,0 | 17,0 / 17,5 / 18,0 | 17,0 … 18,0 | 17,0 … 18,0 | eFuse-Unterspannung (C10) darüber |
| E07[^E07] | 3,3-V-Versorgung | V3V3 | V | 3,210 / 3,298 / 3,349 | 3,205 / 3,298 / 3,355 | 3,201 / 3,298 / 3,360 | 3,237 … 3,344 | 3,214 … 3,350 | U26 (E08); ESP32 3,0…3,6 V |
| E08[^E08] | 3,3-V-Überwachung U26 fallend (Hysterese 31 mV typ.) | V3V3 | V | 3,003 / 3,080 / 3,126 | 3,003 / 3,080 / 3,126 | 3,003 / 3,080 / 3,126 | 3,007 … 3,123 | 3,003 … 3,126 | ESP32 braucht mindestens 3,0 V |
| E09[^E09] | Reserve V3V3 über der Freigabeschwelle U26 | V3V3 | mV | 34 / 187 / 346 | 29 / 187 / 352 | 25 / 187 / 357 | 105 … 280 | 62 … 324 | muss größer als 0 sein |
| E10[^E10] | 3,3-V-Überwachung U26: Verzögerung | SW_RESET_N | ms | 120 / 200 / 350 | 120 / 200 / 350 | 120 / 200 / 350 | 125 … 341 | 120 … 350 | Startfenster (F06) |
| E11[^E11] | Laufzeit U17/U26 bei Spannungsabfall | SW_RESET_N | µs | n. m. / 20 / n. m. | n. m. / 20 / n. m. | n. m. / 20 / n. m. | n. m. | n. m. | Haltezeit der Stützkondensatoren |
| E12[^E12] | Watchdog U51: Zeit ohne WDI-Flanke | ESP_WDO_N | ms | 1360 / 1600 / 1840 | 1360 / 1600 / 1840 | 1360 / 1600 / 1840 | 1375 … 1827 | 1360 … 1839 | Lebenszeichen 500 ms (I40); Flash löschen bis 500 ms (I60) |
| E13[^E13] | Watchdog U51: Dauer WDO low | ESP_WDO_N | ms | 170 / 200 / 230 | 170 / 200 / 230 | 170 / 200 / 230 | 172 … 228 | 170 … 230 | PMU_MO_ARM_TIMEOUT_MS 50 (T03-05) |
| E14[^E14] | Strombegrenzung Hall-Versorgung U401 | HALL_SUPPLY | mA | 40 / 65 / 80 | 40 / 65 / 80 | 40 / 65 / 80 | 41 … 79 | 40 … 80 | Kurzschluss an J24 |
| E15[^E15] | CAN: Zeitgrenze dominanter Pegel | U13 | ms | 1,2 / 2,5 / 3,8 | 1,2 / 2,5 / 3,8 | 1,2 / 2,5 / 3,8 | 1,3 … 3,7 | 1,2 … 3,8 | längster CAN-Rahmen 0,14 ms bei 1 Mbit/s |
| E16[^E16] | CAN: Unterspannung VIO | V3V3 | V | 1,30 / 2,00 / 2,75 | 1,30 / 2,00 / 2,75 | 1,30 / 2,00 / 2,75 | 1,34 … 2,71 | 1,30 … 2,75 | U26 (E08) darüber |
| E17[^E17] | Taster-Baustein U16: Versorgung, ab der er arbeitet (steigend) | AON_3V3 | V | 2,25 / 2,70 / 3,20 | 2,25 / 2,70 / 3,20 | 2,25 / 2,70 / 3,20 | 2,35 … 3,05 | 2,27 … 3,18 | AON_3V3 mindestens 3,17…3,25 V (E01) |
| E18[^E18] | ESP32-S3: eigene Unterspannungserkennung (Brownout) | V3V3 | V | n. m. / 2,44 / n. m. | n. m. / 2,44 / n. m. | n. m. / 2,44 / n. m. | n. m. | n. m. | U26 (E08) darüber |
| E19[^E19] | ESP32-Eingänge: sicher high ab 0,75·V3V3 | IO35–IO42, IO47 | V | 2,41 / 2,47 / 2,51 | 2,40 / 2,47 / 2,52 | 2,40 / 2,47 / 2,52 | 2,43 … 2,51 | 2,41 … 2,51 | kleinster Pegel an IO35 (E20) |
| E20[^E20] | Pegel der Hauptfehlerleitung an IO35 ohne Fehler (R215, R259, R410) | MAIN_FAULT_ESP_N | V | 2,59 / 2,92 / 3,03 | 2,53 / 2,92 / 3,09 | 2,52 / 2,92 / 3,10 | 2,67 … 3,05 | 2,58 … 3,07 | ESP32-Eingang sicher high ab E19 |
| E21[^E21] | Rücksetzbausteine U17 und U26: Versorgung, ab der der Ausgang zugesichert gilt | AON_3V3/V3V3 | V | n. m. / n. m. / 0,6 | n. m. / n. m. / 0,6 | n. m. / n. m. / 0,6 | n. m. | n. m. | LVC-Bausteine arbeiten ab 1,65 V |
| E22[^E22] | Watchdog U51: Versorgung, ab der der Ausgang zugesichert gilt | V3V3 | V | n. m. / n. m. / 0,8 | n. m. / n. m. / 0,8 | n. m. / n. m. / 0,8 | n. m. | n. m. | LVC-Bausteine arbeiten ab 1,65 V |
| E23[^E23] | 5-V-Wandler: Konstantstrom am Ausgang (110 bis 150 % von 6 A) | V5V | A | 6,60 / 7,65 / 9,00 | 6,60 / 7,65 / 9,00 | 6,60 / 7,65 / 9,00 | 6,66 … 8,92 | 6,60 … 9,00 | J11/J18 und Leitungen am 5-V-Netz; keine eigene Sicherung (B12X-02) |

### 4.6 Taster und Start

| Nr. | Größe | Messort | Einheit | 25 °C: min / typ / max | 0 bis 60 °C: min / typ / max | 85 °C: min / typ / max | Streuung N, 0 bis 60 °C | Streuung G, 0 bis 60 °C | Nachbarstufe oder Bauteilgrenze |
|---|---|---|---|---|---|---|---|---|---|
| F01[^F01] | Entprellung Einschalten (tDB,ON + tONT mit C203 22 nF) | J20 | ms | 138 / 174 / 234 | 138 / 174 / 235 | 138 / 174 / 235 | 149 … 218 | 142 … 229 | Ladezeit von C6 (A29–A31) |
| F02[^F02] | Kurzer Druck: Meldung INT an die Firmware | BUTTON_INT_N | ms | 26 / 32 / 41 | 26 / 32 / 41 | 26 / 32 / 41 | 26 … 40 | 26 … 41 | Abtastraster 10 ms |
| F03[^F03] | Langer Druck: Abschalten ohne Firmware (tPD,MIN + tPDT mit C204 1 µF) | J20 | s | 4,71 / 6,48 / 9,25 | 4,01 / 6,48 / 10,62 | 4,01 / 6,48 / 10,62 | 4,96 … 8,73 | 4,73 … 9,24 | arms_park_max_ms 10 s |
| F04[^F04] | KILL-Ausblendung nach dem Einschalten | WAKE_KILL | ms | 400 / 512 / 650 | 400 / 512 / 650 | 400 / 512 / 650 | 406 … 641 | 400 … 650 | HOLD (F08) oder Startfenster (F06) hält KILL |
| F05[^F05] | Sperrzeit bis zum nächsten Einschalten | U16 | ms | 200 / 256 / 325 | 200 / 256 / 325 | 200 / 256 / 325 | 203 … 321 | 200 … 325 | Abfall der geschalteten Versorgung (F05-01) |
| F06[^F06] | Startfenster U21 (2^21 · R208/50 kOhm · 1 µs) | STARTUP_GRANT | s | 4,868 / 5,033 / 5,200 | 4,816 / 5,033 / 5,254 | 4,804 / 5,033 / 5,267 | 4,866 … 5,202 | 4,839 … 5,230 | Startkette (F08) |
| F07[^F07] | Startmaske des Haupt-Fehlerspeichers (R262·C254) | MAIN_CAPTURE_DELAYED | ms | 2,83 / 3,87 / 5,20 | 2,39 / 3,87 / 6,00 | 2,39 / 3,87 / 6,01 | 2,96 … 4,98 | 2,82 … 5,22 | FLT-Freigabe von U1 rund 50 µs nach dem Einschalten |
| F08[^F08] | Startkette: Freigabe (WAKE_RAW_EN) bis ESP_MAIN_HOLD | ESP_MAIN_HOLD | s | 0,45 / 0,93 / 2,40 | 0,45 / 0,93 / 2,40 | 0,45 / 0,93 / 2,40 | 0,64 … 1,94 | 0,51 … 2,25 | Startfenster 4,80 s |
| F09[^F09] | Schaltschwelle Taster U20 (steigend) bei 3,3 V | PB_RAW_N | V | 1,63 / 1,84 / 2,04 | 1,63 / 1,84 / 2,04 | 1,63 / 1,84 / 2,04 | 1,64 … 2,03 | 1,63 … 2,04 | Pegel gedrückt 0,3 V |
| F10[^F10] | KILL-Schwelle von U16 (fallend, Hysterese 10/30/50 mV) | WAKE_KILL | V | 0,57 / 0,60 / 0,63 | 0,57 / 0,60 / 0,63 | 0,57 / 0,60 / 0,63 | 0,57 … 0,63 | 0,57 … 0,63 | Pegel WAKE_KILL 2,9…3,2 V |

### 4.7 Not-Halt-Kette

| Nr. | Größe | Messort | Einheit | 25 °C: min / typ / max | 0 bis 60 °C: min / typ / max | 85 °C: min / typ / max | Streuung N, 0 bis 60 °C | Streuung G, 0 bis 60 °C | Nachbarstufe oder Bauteilgrenze |
|---|---|---|---|---|---|---|---|---|---|
| G01[^G01] | Pegel MOTION_PERMIT_RAW bei geschlossener Schleife | MOTION_PERMIT_RAW | V | 2,47 / 2,55 / 2,60 | 2,47 / 2,55 / 2,61 | 2,46 / 2,55 / 2,61 | 2,48 … 2,59 | 2,48 … 2,60 | VT+ ≤ 2,08 V bei 3,3 V |
| G02[^G02] | Schaltschwelle U61 steigend bei 3,3 V | MOTION_PERMIT_RAW | V | 1,62 / 1,85 / 2,08 | 1,62 / 1,85 / 2,08 | 1,62 / 1,85 / 2,08 | 1,63 … 2,07 | 1,62 … 2,08 | Pegel G01 |
| G03[^G03] | Schaltschwelle U61 fallend bei 3,3 V | MOTION_PERMIT_RAW | V | 1,01 / 1,18 / 1,35 | 1,01 / 1,18 / 1,35 | 1,01 / 1,18 / 1,35 | 1,02 … 1,34 | 1,01 … 1,35 | Pegel offen 0 V |
| G04[^G04] | Größter Schleifenwiderstand, bei dem U61 noch einschaltet | J22 | Ohm | 427 / 736 / 1136 | 422 / 736 / 1142 | 419 / 736 / 1147 | 456 … 1091 | 435 … 1125 | Leitung und Kontakt |
| G05[^G05] | Schleifenstrom | J22 | mA | 1,64 / 1,70 / 1,74 | 1,63 / 1,70 / 1,75 | 1,63 / 1,70 / 1,75 | 1,65 … 1,73 | 1,64 … 1,74 | Mindeststrom des Kontakts (T08-01) |
| G06[^G06] | Öffnen der Schleife bis U61 abfällt (R238·C243) | MOTION_PERMIT | µs | 84 / 116 / 155 | 71 / 116 / 179 | 71 / 116 / 180 | 89 … 148 | 85 … 155 | Kontaktöffnung bis 1 ms bei Erschütterung (T08-01) |
| G07[^G07] | Öffnen der Schleife bis Gate aus (gesamt) | MOTION_GATE_DRIVE | µs | 85 / 117 / 158 | 72 / 117 / 182 | 71 / 117 / 183 | 91 … 150 | 86 … 157 | Kontaktöffnung bis 1 ms bei Erschütterung (T08-01) |

### 4.8 Klemmen und Grenzen kleiner Regler

| Nr. | Größe | Messort | Einheit | 25 °C: min / typ / max | 0 bis 60 °C: min / typ / max | 85 °C: min / typ / max | Streuung N, 0 bis 60 °C | Streuung G, 0 bis 60 °C | Nachbarstufe oder Bauteilgrenze |
|---|---|---|---|---|---|---|---|---|---|
| J01[^J01] | D1 (Akkuseite), D2 (Systembus) PTVS1-043C-H: Durchbruch bei 10 mA | BATT_FUSED_P/SYS_BUS_P | V | 48,0 / 50,5 / 53,0 | 48,0 / 50,5 / 53,0 | 48,0 / 50,5 / 53,0 | 48,1 … 52,9 | 48,0 … 53,0 | U1 70 V, U3/U4 67 V (60 V Betrieb) |
| J02[^J02] | D1/D2 Durchbruch mit Temperaturgang | BATT_FUSED_P/SYS_BUS_P | V | 48,0 / 50,5 / 53,0 | 46,8 / 50,5 / 54,9 | 50,9 / 53,5 / 56,2 | 47,5 … 54,1 | 47,0 … 54,7 | U1 70 V, U3/U4 67 V (60 V Betrieb) |
| J03[^J03] | D60 (Motion-Bus), D61 (Drain Q40) SMCJ43A: Durchbruch bei 1 mA | MOTION_BUS_P/CHOP_DRAIN | V | 47,8 / 50,3 / 52,8 | 46,6 / 50,3 / 54,6 | 50,7 / 53,3 / 56,0 | 47,3 … 53,9 | 46,8 … 54,5 | Bauteile am Motion-Bus 100 V |
| J04[^J04] | D415 Gate-Klemmung Motion | MOTION_GATE_DRIVE–MOTION_COMMON | V | 13,8 / 14,7 / 15,6 | 13,5 / 14,7 / 16,0 | 14,5 / 15,4 / 16,3 | 13,7 … 15,8 | 13,6 … 16,0 | Q7–Q10 ±20 V, U2 16 V |
| J05[^J05] | Strombegrenzung Always-on-Regler U15 | AON_3V3 | mA | 25 / 70 / n. m. | 25 / 70 / n. m. | 25 / 70 / n. m. | n. m. | n. m. | Bedarf höchstens 1,5 mA |
| J06[^J06] | Strombegrenzung Chopper-Regler U30 | CHOP_10V | mA | 51 / 128 / 200 | 51 / 128 / 200 | 51 / 128 / 200 | 55 … 196 | 51 … 200 | Bedarf 6,6 mA |
| J07[^J07] | Strombegrenzung 3,3-V-Regler U12 | V3V3 | A | 1,1 / n. m. / n. m. | 1,1 / n. m. / n. m. | 1,1 / n. m. / n. m. | n. m. | n. m. | Bedarf höchstens 0,28 A |
| J08[^J08] | Schaltschwelle INP an U2 (steigend ≤ 2,0 V, fallend ≥ 0,8 V) | MOTION_GATE_EN | V | 0,8 / 1,4 / 2,0 | 0,8 / 1,4 / 2,0 | 0,8 / 1,4 / 2,0 | 0,8 … 2,0 | 0,8 … 2,0 | Pegel von U54 3,2…3,35 V |

### 4.9 Messwege mit und ohne Abgleich

| Nr. | Größe | Messort | Einheit | 25 °C: min / typ / max | 0 bis 60 °C: min / typ / max | 85 °C: min / typ / max | Streuung N, 0 bis 60 °C | Streuung G, 0 bis 60 °C | Nachbarstufe oder Bauteilgrenze |
|---|---|---|---|---|---|---|---|---|---|
| H01[^H01] | Busspannung über ADC ohne Abgleich: Fehler bei 31 V | SYS_BUS_ADC/MOTION_BUS_ADC | V | −1,74 / 0,00 / 1,75 | −2,17 / 0,00 / 2,19 | −2,66 / 0,00 / 2,69 | −1,46 … 1,46 | −1,71 … 1,72 | Ziel FW-34 ±0,2 V |
| H02[^H02] | Busspannung über ADC ohne Abgleich: Fehler bei 36 V | SYS_BUS_ADC/MOTION_BUS_ADC | V | −1,83 / 0,00 / 1,84 | −2,30 / 0,00 / 2,32 | −2,81 / 0,00 / 2,84 | −1,50 … 1,51 | −1,77 … 1,79 | Schalterprüfung 3,0 V (I21) |
| H03[^H03] | Busspannung über ADC ohne Abgleich: Fehler bei 43 V | SYS_BUS_ADC/MOTION_BUS_ADC | V | −1,97 / 0,00 / 1,98 | −2,48 / 0,00 / 2,50 | −3,02 / 0,00 / 3,06 | −1,58 … 1,56 | −1,87 … 1,86 | Chopper EIN 43,0 V (D01) |
| H04[^H04] | Busspannung über ADC ohne Abgleich: Fehler bei 45 V | SYS_BUS_ADC/MOTION_BUS_ADC | V | −2,00 / 0,00 / 2,02 | −2,53 / 0,00 / 2,56 | −3,08 / 0,00 / 3,12 | −1,58 … 1,59 | −1,91 … 1,89 | Motion aus 46 V (D04) |
| H05[^H05] | Busspannung über ADC mit Abgleich (CALIBRATE_BUS_ADC): Fehler bei 36 V | SYS_BUS_ADC/MOTION_BUS_ADC | V | −0,64 / 0,00 / 0,61 | −1,14 / 0,00 / 1,09 | −1,69 / 0,00 / 1,62 | −0,43 … 0,43 | −0,69 … 0,69 | Ziel FW-34 ±0,2 V |
| H06[^H06] | Busspannung über ADC mit Abgleich (CALIBRATE_BUS_ADC): Fehler bei 45 V | SYS_BUS_ADC/MOTION_BUS_ADC | V | −0,97 / 0,00 / 1,05 | −1,50 / 0,00 / 1,63 | −2,06 / 0,00 / 2,25 | −0,52 … 0,55 | −0,89 … 0,93 | Ziel FW-34 ±0,2 V |
| H07[^H07] | Messbereich Busspannung (ADC 0…2900 mV, Teiler 1/23) | SYS_BUS_ADC/MOTION_BUS_ADC | V | n. m. / 66,7 / n. m. | n. m. / 66,7 / n. m. | n. m. / 66,7 / n. m. | n. m. | n. m. | Klemmspannung bis 69,4 V (3,02 V am ADC-Pin) |
| H08[^H08] | Filter vor dem ADC (R252‖R253‖…)·100 nF | SYS_BUS_ADC/MOTION_BUS_ADC | ms | 0,77 / 0,87 / 0,97 | 0,66 / 0,87 / 1,11 | 0,65 / 0,87 / 1,12 | 0,74 … 1,01 | 0,74 … 1,01 | Abtastraster 10 ms |
| H09[^H09] | Motion-Strom über IMON ohne Abgleich: Fehler bei 12 A | MOTION_IMON_ADC | A | −5,5 / 0,0 / 5,5 | −6,5 / 0,0 / 6,5 | −8,0 / 0,0 / 8,0 | −5,4 … 5,4 | −6,0 … 6,1 | Ruhestromgrenze 12 A, Leitung 13 A |
| H10[^H10] | Motion-Strom über IMON ohne Abgleich: Fehler bei 45 A | MOTION_IMON_ADC | A | −6,3 / 0,0 / 6,4 | −7,6 / 0,0 / 7,6 | −9,2 / 0,0 / 9,3 | −5,6 … 5,5 | −6,5 … 6,5 | Motion-Überstrom (B01) |
| H11[^H11] | Motion-Strom über IMON ohne Abgleich: Fehler bei 60 A | MOTION_IMON_ADC | A | −6,7 / 0,0 / 6,8 | −8,1 / 0,0 / 8,1 | −9,8 / 0,0 / 9,8 | −5,6 … 5,6 | −6,7 … 6,7 | Motion-Überstrom (B01) |
| H12[^H12] | Motion-Strom über IMON mit abgeglichenem Nullpunkt: Fehler bei 12 A | MOTION_IMON_ADC | A | −2,2 / 0,0 / 2,2 | −3,3 / 0,0 / 3,3 | −4,7 / 0,0 / 4,8 | −1,7 … 1,7 | −2,6 … 2,6 | Leitung 13 A |
| H13[^H13] | Messbereich Motion-Strom (IMON-Pin linear bis 5,5 V) | MOTION_IMON_RAW | A | n. m. / 164 / n. m. | n. m. / 164 / n. m. | n. m. / 164 / n. m. | n. m. | n. m. | Motion-Kurzschluss 114 A (B04) |
| H14[^H14] | NTC TH20/TH21: Fehler der Anzeige bei 25 °C | TEMP_MAIN_ADC/TEMP_MOTION_ADC | K | −2,9 / 0,0 / 3,6 | −3,3 / 0,0 / 4,0 | −3,8 / 0,0 / 4,6 | −2,1 … 2,4 | −2,8 … 3,4 | Stufen 60/70/80 °C |
| H15[^H15] | NTC TH20/TH21: Fehler der Anzeige bei 60 °C | TEMP_MAIN_ADC/TEMP_MOTION_ADC | K | −4,0 / 0,3 / 5,6 | −4,7 / 0,3 / 6,3 | −5,5 / 0,3 / 7,4 | −3,0 … 4,0 | −3,9 … 5,3 | t_warn 60 °C |
| H16[^H16] | NTC TH20/TH21: Fehler der Anzeige bei 70 °C | TEMP_MAIN_ADC/TEMP_MOTION_ADC | K | −4,6 / 0,5 / 6,9 | −5,3 / 0,5 / 7,9 | −6,3 / 0,5 / 9,3 | −3,5 … 5,2 | −4,6 … 6,7 | t_stop 70 °C |
| H17[^H17] | NTC TH20/TH21: Fehler der Anzeige bei 80 °C | TEMP_MAIN_ADC/TEMP_MOTION_ADC | K | −5,3 / 0,9 / 8,8 | −6,2 / 0,9 / 10,0 | −7,4 / 0,9 / 11,9 | −4,1 … 6,9 | −5,3 … 8,7 | t_shutdown 80 °C |
| H18[^H18] | Akkustrom INA228: Fehler bei 50 A | RSH1 | A | −0,54 / −0,01 / 0,52 | −0,78 / −0,01 / 0,76 | −0,90 / −0,01 / 0,88 | −0,62 … 0,59 | −0,64 … 0,62 | i_stop 50 A |
| H19[^H19] | Akkustrom INA228: Nullpunktfehler | RSH1 | mA | −2,0 / 0,0 / 2,0 | −3,2 / 0,0 / 3,2 | −3,2 / 0,0 / 3,2 | −3,0 … 3,0 | −3,2 … 3,2 | Ladungszählung |
| H20[^H20] | Akkuspannung INA228: Fehler bei 33 V | BATT_SENSED_P | mV | −19 / 0 / 19 | −60 / 0 / 60 | −60 / 0 / 60 | −53 … 53 | −59 … 58 | Unterspannungsstufen |
| H21[^H21] | Messbereich INA228 Strom / Spannung | U11 | A | −327,7 / 0,0 / 327,7 | −327,7 / 0,0 / 327,7 | −327,7 / 0,0 / 327,7 | −311,5 … 307,4 | −327,1 … 327,0 | BMS 150 A; Haupt-Kurzschluss 134 A |
| H22[^H22] | INA228: Dauer eines Messsatzes (3 × 540 µs × 4) | U11 | ms | 6,42 / 6,48 / 6,54 | 6,42 / 6,48 / 6,54 | 6,42 / 6,48 / 6,54 | 6,42 … 6,54 | 6,42 … 6,54 | Abtastraster 10 ms |
| H23[^H23] | Bankfühler J15: wahre Temperatur bei Anzeige 100 °C | Widerstandsbank | °C | 79,0 / 86,4 / 94,5 | 78,1 / 86,4 / 96,0 | 76,7 / 86,4 / 98,3 | 80,4 … 93,6 | 78,9 … 95,0 | analoge Abschaltung J14 (D12, D13) |
| H24[^H24] | Bankfühler J15: Anzeige der Firmware bei wahren 85 °C | Widerstandsbank | °C | 89,8 / 98,2 / 109,4 | 88,6 / 98,2 / 111,4 | 87,0 / 98,2 / 114,5 | 90,8 … 107,3 | 89,6 … 109,7 | analoge Abschaltung J14 (D12, D13) |
| H25[^H25] | Hall-Sensor: Nullpunktfehler ohne Abgleich | HALL_ADC | A | −0,49 / 0,00 / 0,49 | −0,68 / 0,00 / 0,68 | −0,80 / 0,00 / 0,80 | −0,50 … 0,50 | −0,66 … 0,65 | Ladeschwelle 0,3 A |
| H26[^H26] | Motion-Strom über IMON: Zuschlag durch Masseversatz bei 50 A | MOTION_IMON_ADC | A | 0,85 / 0,86 / 1,08 | 0,85 / 0,86 / 1,08 | 0,85 / 0,86 / 1,08 | 0,85 … 1,07 | 0,85 … 1,08 | Zuschlag zu H09…H11 |
| H27[^H27] | NTC-Bruch: höchste Anzeige des ADC (Vollausschlag) gegen die Grenze 3267 mV der Firmware | TEMP_MAIN_ADC/TEMP_MOTION_ADC | mV | 2851 / n. m. / 3246 | 2851 / n. m. / 3246 | 2851 / n. m. / 3246 | n. m. | n. m. | Grenze 3267 mV |
| H28[^H28] | Messbereich TH20/TH21 (ADC 2900 mV bis Untergrenze 33 mV der Firmware) | TEMP_MAIN_ADC/TEMP_MOTION_ADC | °C | −19 / 25 / 228 | −19 / 25 / 228 | −19 / 25 / 228 | −17 … 216 | −19 … 228 | Betrieb 0…40 °C Umgebung, Platine bis 110 °C |

### 4.10 Firmware: Schwellen, Filter, Zeitraster

| Nr. | Größe | Messort | Einheit | 25 °C: min / typ / max | 0 bis 60 °C: min / typ / max | 85 °C: min / typ / max | Streuung N, 0 bis 60 °C | Streuung G, 0 bis 60 °C | Nachbarstufe oder Bauteilgrenze |
|---|---|---|---|---|---|---|---|---|---|
| I01[^I01] | uv_warn_mv 33.5 V: Ruhespannung beim Auslösen, 0 A | BATT_SENSED_P | V | 33,48 / 33,50 / 33,52 | 33,44 / 33,50 / 33,56 | 33,44 / 33,50 / 33,56 | 33,45 … 33,55 | 33,44 … 33,56 | Einschaltschwelle U1 (A02) |
| I02[^I02] | uv_warn_mv 33.5 V: wirkliche Ruhespannung beim Auslösen, 40 A | BATT_SENSED_P | V | 31,44 / 32,56 / 35,18 | 31,40 / 32,56 / 39,88 | 31,40 / 32,56 / 35,22 | 31,54 … 37,99 | 31,43 … 39,31 | dip_stop bei 40 A (I08) |
| I03[^I03] | uv_dock_mv 33.0 V: Ruhespannung beim Auslösen, 0 A | BATT_SENSED_P | V | 32,98 / 33,00 / 33,02 | 32,94 / 33,00 / 33,06 | 32,94 / 33,00 / 33,06 | 32,95 … 33,05 | 32,94 … 33,06 | Einschaltschwelle U1 (A02) |
| I04[^I04] | uv_dock_mv 33.0 V: wirkliche Ruhespannung beim Auslösen, 40 A | BATT_SENSED_P | V | 30,94 / 32,06 / 34,68 | 30,91 / 32,06 / 39,38 | 30,91 / 32,06 / 34,72 | 31,05 … 37,51 | 30,94 … 38,77 | dip_stop bei 40 A (I08) |
| I05[^I05] | uv_shutdown_mv 31.5 V: Ruhespannung beim Auslösen, 0 A | BATT_SENSED_P | V | 31,48 / 31,50 / 31,52 | 31,44 / 31,50 / 31,56 | 31,44 / 31,50 / 31,56 | 31,45 … 31,55 | 31,44 … 31,56 | dip_stop 31,0 V (I07), Haupt-Unterspannung (A01) |
| I06[^I06] | uv_shutdown_mv 31.5 V: wirkliche Ruhespannung beim Auslösen, 40 A | BATT_SENSED_P | V | 29,44 / 30,56 / 33,18 | 29,41 / 30,56 / 37,88 | 29,41 / 30,56 / 33,22 | 29,53 … 36,07 | 29,44 … 37,34 | dip_stop bei 40 A (I08) |
| I07[^I07] | dip_stop_mv 31,0 V: gemessene Spannung beim Auslösen | BATT_SENSED_P | V | 30,98 / 31,00 / 31,02 | 30,94 / 31,00 / 31,06 | 30,94 / 31,00 / 31,06 | 30,95 … 31,05 | 30,95 … 31,06 | U5 ≤ 30,2 V |
| I08[^I08] | dip_stop_mv 31,0 V: wirkliche Ruhespannung beim Auslösen, 40 A | BATT_SENSED_P | V | 32,00 / 32,82 / 35,08 | 31,96 / 32,82 / 38,82 | 31,96 / 32,82 / 35,12 | 32,09 … 37,28 | 31,99 … 38,38 | uv_warn 33,5 V |
| I09[^I09] | ov_warn_mv / ov_no_chopper_stop_mv 43.5 V: Busspannung beim Auslösen ohne Abgleich | SYS_BUS_P/MOTION_BUS_P | V | 41,55 / 43,50 / 45,51 | 41,05 / 43,50 / 46,06 | 40,52 / 43,50 / 46,63 | 41,86 … 44,49 | 41,59 … 44,95 | Chopper ein 43,0 V; U32B 46,0 V |
| I10[^I10] | ov_warn_mv / ov_no_chopper_stop_mv 43.5 V: Busspannung beim Auslösen mit Abgleich | SYS_BUS_P/MOTION_BUS_P | V | 42,56 / 43,50 / 44,44 | 42,02 / 43,50 / 45,00 | 41,46 / 43,50 / 45,59 | 43,00 … 44,00 | 42,66 … 44,35 | Chopper ein 43,0 V; U32B 46,0 V |
| I11[^I11] | ov_stop_mv 45.0 V: Busspannung beim Auslösen ohne Abgleich | SYS_BUS_P/MOTION_BUS_P | V | 43,02 / 45,00 / 47,04 | 42,51 / 45,00 / 47,60 | 41,97 / 45,00 / 48,18 | 43,33 … 46,00 | 43,08 … 46,46 | Chopper ein 43,0 V; U32B 46,0 V |
| I12[^I12] | ov_stop_mv 45.0 V: Busspannung beim Auslösen mit Abgleich | SYS_BUS_P/MOTION_BUS_P | V | 43,99 / 45,00 / 46,01 | 43,45 / 45,00 / 46,58 | 42,88 / 45,00 / 47,18 | 44,47 … 45,54 | 44,10 … 45,91 | Chopper ein 43,0 V; U32B 46,0 V |
| I13[^I13] | i_warn_ma 45 A: Akkustrom beim Auslösen | RSH1 | A | 44,5 / 45,0 / 45,5 | 44,3 / 45,0 / 45,7 | 44,2 / 45,0 / 45,8 | 44,5 … 45,6 | 44,5 … 45,6 | i_stop 50 A |
| I14[^I14] | i_stop_ma 50 A: Akkustrom beim Auslösen | RSH1 | A | 49,5 / 50,0 / 50,5 | 49,3 / 50,0 / 50,8 | 49,1 / 50,0 / 50,9 | 49,4 … 50,6 | 49,4 … 50,6 | Motion-Überstrom 57,8 A; BMS 50 A dauernd |
| I15[^I15] | idle_current_ma 12 A: Motion-Strom beim Auslösen ohne Abgleich | RSH2 | A | 6,6 / 12,0 / 17,6 | 5,7 / 12,0 / 18,7 | 4,3 / 12,0 / 20,3 | 6,6 … 17,5 | 6,0 … 18,1 | Leitung Lift-Wandler 1,0 mm² rund 13 A |
| I16[^I16] | idle_current_ma 12 A: Motion-Strom beim Auslösen mit abgeglichenem Nullpunkt | RSH2 | A | 9,8 / 12,0 / 14,3 | 8,8 / 12,0 / 15,4 | 7,4 / 12,0 / 16,9 | 10,4 … 13,7 | 9,5 … 14,6 | Leitung Lift-Wandler 1,0 mm² rund 13 A |
| I17[^I17] | t_warn_dc 60 °C: wahre NTC-Temperatur beim Auslösen | TH20/TH21 | °C | 55,0 / 59,7 / 64,3 | 54,4 / 59,7 / 65,0 | 53,6 / 59,7 / 66,0 | 56,4 … 63,2 | 55,3 … 64,2 | X5R, LTC2954I, TPS3839, LM339BI, ESP32-Modul 85 °C; Tg 130 °C |
| I18[^I18] | t_stop_dc 70 °C: wahre NTC-Temperatur beim Auslösen | TH20/TH21 | °C | 64,0 / 69,5 / 74,9 | 63,2 / 69,5 / 75,8 | 62,2 / 69,5 / 77,0 | 65,4 … 73,8 | 64,1 … 74,9 | X5R, LTC2954I, TPS3839, LM339BI, ESP32-Modul 85 °C; Tg 130 °C |
| I19[^I19] | t_shutdown_dc 80 °C: wahre NTC-Temperatur beim Auslösen | TH20/TH21 | °C | 72,7 / 79,1 / 85,7 | 71,8 / 79,1 / 86,9 | 70,6 / 79,1 / 88,5 | 74,2 … 84,5 | 72,8 … 85,8 | X5R, LTC2954I, TPS3839, LM339BI, ESP32-Modul 85 °C; Tg 130 °C |
| I20[^I20] | t_chop_warn_dc 100 °C: wahre Bank-Temperatur beim Auslösen | Widerstandsbank J15 | °C | 79,0 / 86,4 / 94,5 | 78,1 / 86,4 / 96,0 | 76,7 / 86,4 / 98,3 | 80,3 … 93,6 | 79,0 … 95,0 | analoge Abschaltung D12 |
| I21[^I21] | switch_check_drop_mv 3 V: wirklicher Spannungsabfall beim Bestehen ohne Abgleich (Bus 36 V) | MOTION_BUS_P | V | 1,17 / 3,00 / 4,77 | 0,65 / 3,00 / 5,25 | 0,13 / 3,00 / 5,73 | 1,50 … 4,47 | 1,22 … 4,74 | Durchlassspannung Q9/Q10 0,8 V |
| I22[^I22] | charge_threshold_ma 300 mA: Ladestrom beim Auslösen ohne Nullpunktabgleich | HALL_ADC | A | −0,20 / 0,30 / 0,81 | −0,40 / 0,30 / 1,04 | −0,52 / 0,30 / 1,16 | −0,20 … 0,80 | −0,35 … 0,97 | muss größer als 0 A sein |
| I23[^I23] | Hall-Sensor gültig 300…3000 mV (Bereich in A bei 132 mV/A) | HALL_ADC | A | −10,23 / 0,00 / 10,23 | −10,23 / 0,00 / 10,23 | −10,23 / 0,00 / 10,23 | −9,65 … 9,68 | −10,21 … 10,21 | ADC-Bereich 2900 mV; Vollausschlag 2851…3246 mV (B20X-03) |
| I24[^I24] | soc_full_mv 40,8 V: Ruhespannung beim Auslösen, 0 A | BATT_SENSED_P | V | 40,78 / 40,80 / 40,82 | 40,73 / 40,80 / 40,87 | 40,73 / 40,80 / 40,87 | 40,73 … 40,87 | 40,73 … 40,87 | Ladegerät 42,0 V |
| I25[^I25] | soc_full_mv 40,8 V: wirkliche Ruhespannung beim Setzen des Vollpunkts, 40 A | BATT_SENSED_P | V | 38,74 / 39,86 / 42,49 | 38,69 / 39,86 / 47,20 | 38,69 / 39,86 / 42,53 | 38,86 … 45,29 | 38,73 … 46,60 | Akku voll 42,0 V |
| I30[^I30] | dip_stop_delay_ms 20: Einbruch bis Motion gesperrt | Firmware, Raster 10 ms | ms | 10 / 22 / 43 | 10 / 22 / 43 | 10 / 22 / 43 | 10 … 39 | 10 … 39 | U5-Filter B14–B16 |
| I31[^I31] | ov_stop_delay_ms 10: Überspannung bis Motion gesperrt | Firmware, Raster 10 ms | ms | 0 / 6 / 25 | 0 / 6 / 25 | 0 / 6 / 25 | 0 … 23 | 0 … 23 | U32B rund 0,01 ms |
| I32[^I32] | ov_no_chopper_stop (ohne Verzögerung) | Firmware, Raster 10 ms | ms | 0 / 6 / 15 | 0 / 6 / 15 | 0 / 6 / 15 | 0 … 15 | 0 … 15 | Motion aus 46 V in 11 µs (D05) |
| I33[^I33] | i_warn_delay_ms 1000 | Firmware, Raster 10 ms | ms | 990 / 1002 / 1023 | 990 / 1002 / 1023 | 990 / 1002 / 1023 | 990 … 1020 | 990 … 1020 | i_stop 2 s (I34) |
| I34[^I34] | i_stop_delay_ms 2000: Überstrom bis Motion gesperrt | Firmware, Raster 10 ms | ms | 1990 / 2002 / 2023 | 1990 / 2002 / 2023 | 1990 / 2002 / 2023 | 1991 … 2019 | 1991 … 2019 | Motion-Überstrom 0,11–0,19 s (ab 57,8 A) |
| I35[^I35] | uv_warn_delay_ms 10 000 | Firmware, Raster 10 ms | s | 9,99 / 10,00 / 10,02 | 9,99 / 10,00 / 10,02 | 9,99 / 10,00 / 10,02 | 9,99 … 10,02 | 9,99 … 10,02 | uv_dock 5 s (I36) |
| I36[^I36] | uv_dock_delay_ms 5000 | Firmware, Raster 10 ms | s | 4,99 / 5,00 / 5,02 | 4,99 / 5,00 / 5,02 | 4,99 / 5,00 / 5,02 | 4,99 … 5,02 | 4,99 … 5,02 | dip_stop 20 ms (I30) |
| I37[^I37] | uv_shutdown_delay_ms 5000 | Firmware, Raster 10 ms | s | 4,99 / 5,00 / 5,02 | 4,99 / 5,00 / 5,02 | 4,99 / 5,00 / 5,02 | 4,99 … 5,02 | 4,99 … 5,02 | dip_stop 20 ms (I30) |
| I38[^I38] | t_delay_ms 2000 (alle Temperaturstufen) | Firmware, Raster 10 ms | ms | 1990 / 1996 / 2015 | 1990 / 1996 / 2015 | 1990 / 1996 / 2015 | 1990 … 2013 | 1990 … 2013 | Erwärmung der Platine |
| I39[^I39] | idle_check_ms 2000 | Firmware, Raster 10 ms | ms | 1990 / 1996 / 2015 | 1990 / 1996 / 2015 | 1990 / 1996 / 2015 | 1990 … 2013 | 1990 … 2013 | Erwärmung der Lift-Leitung (U04-05) |
| I40[^I40] | heartbeat_stale_ms 500: letztes Lebenszeichen bis Motion gesperrt | Firmware, Raster 10 ms | ms | 501 / 506 / 512 | 501 / 506 / 512 | 501 / 506 / 512 | 501 … 512 | 501 … 512 | Watchdog 1360 ms |
| I41[^I41] | Meldung Hardware-Fehler (HW_MOTION_OVERCURRENT usw.) bis Sperre der Anforderung | Firmware, Raster 10 ms | ms | 0 / 6 / 12 | 0 / 6 / 12 | 0 / 6 / 12 | 0 … 12 | 0 … 12 | Impulse kürzer als 10 ms (B05-02) |
| I42[^I42] | motion_start_delay_ms 500 nach dem Start der Firmware | Firmware, Raster 10 ms | ms | 500 / 500 / 511 | 500 / 500 / 511 | 500 / 500 / 511 | 500 … 511 | 500 … 511 | U5-Meldung B17/B18; Bereitschaft U2 B26/B27 |
| I43[^I43] | ramp_timeout_ms 500 | Firmware, Raster 10 ms | ms | 500 / 500 / 511 | 500 / 500 / 511 | 500 / 500 / 511 | 500 … 511 | 500 … 511 | Rampe B19, B28; Bereitschaft B26/B27 |
| I44[^I44] | chop_ready_wait_ms 300 | Firmware, Raster 10 ms | ms | 300 / 300 / 311 | 300 / 300 / 311 | 300 / 300 / 311 | 300 … 311 | 300 … 311 | D18 |
| I45[^I45] | switch_check_time_ms 5000 | Firmware, Raster 10 ms | s | 5,00 / 5,00 / 5,01 | 5,00 / 5,00 / 5,01 | 5,00 / 5,00 / 5,01 | 5,00 … 5,01 | 5,00 … 5,01 | Entladung des Motion-Busses (B20-07) |
| I46[^I46] | arms_park_max_ms 10 000 | Firmware, Raster 10 ms | s | 10,00 / 10,00 / 10,01 | 10,00 / 10,00 / 10,01 | 10,00 / 10,00 / 10,01 | 10,00 … 10,01 | 10,00 … 10,01 | langer Druck F03 |
| I47[^I47] | drives_off_timeout_ms 2000 | Firmware, Raster 10 ms | ms | 2000 / 2000 / 2011 | 2000 / 2000 / 2011 | 2000 / 2000 / 2011 | 2000 … 2011 | 2000 … 2011 | Linux-Dienst |
| I48[^I48] | charge_detect_ms 500: Ladestrom bis Zustand „Laden“ | Firmware, Raster 10 ms | ms | 490 / 496 / 515 | 490 / 496 / 515 | 490 / 496 / 515 | 490 … 513 | 490 … 513 | Freigabe während des Ladens |
| I49[^I49] | PMU_MEAS_LOSS_MS 1000: Messwert fehlt bis Stopp | Firmware, Raster 10 ms | ms | 990 / 1002 / 1023 | 990 / 1002 / 1023 | 990 / 1002 / 1023 | 991 … 1019 | 991 … 1019 | Wiederholung der INA228-Einrichtung 1000 ms (T05-03) |
| I50[^I50] | linux_start_timeout_s 120 | Firmware, Raster 10 ms | s | 120,0 / 120,0 / 120,0 | 120,0 / 120,0 / 120,0 | 120,0 / 120,0 / 120,0 | 120,0 … 120,0 | 120,0 … 120,0 | Hochlauf des Rechners |
| I51[^I51] | shutdown_timeout_s 90 | Firmware, Raster 10 ms | s | 90,0 / 90,0 / 90,0 | 90,0 / 90,0 / 90,0 | 90,0 / 90,0 / 90,0 | 90,0 … 90,0 | 90,0 … 90,0 | update_confirm_s 120 (T03-03) |
| I52[^I52] | poweroff_after_ready_ms 10 000 | Firmware, Raster 10 ms | s | 10,0 / 10,0 / 10,0 | 10,0 / 10,0 / 10,0 | 10,0 / 10,0 / 10,0 | 10,0 … 10,0 | 10,0 … 10,0 | Herunterfahren des Rechners |
| I53[^I53] | linux_lost_poweroff_min 10 | Firmware, Raster 10 ms | min | 10,00 / 10,00 / 10,00 | 10,00 / 10,00 / 10,00 | 10,00 / 10,00 / 10,00 | 10,00 … 10,00 | 10,00 … 10,00 | Herunterfahren des Rechners |
| I54[^I54] | Rücksetzpuls ESP_MOTION_RESET 10 ms | Firmware, Raster 10 ms | ms | 10 / 10 / 21 | 10 / 10 / 21 | 10 / 10 / 21 | 10 … 21 | 10 … 21 | U27 braucht nur ns |
| I55[^I55] | PMU_MO_ARM_TIMEOUT_MS 50 | Firmware, Raster 10 ms | ms | 50 / 50 / 61 | 50 / 50 / 61 | 50 / 50 / 61 | 50 … 61 | 50 … 61 | Watchdog-Impuls 170…230 ms (E13, T03-05) |
| I56[^I56] | Task-Watchdog des ESP32 (CONFIG_ESP_TASK_WDT_TIMEOUT_S = 2) | Firmware, Raster 10 ms | ms | 2000 / 2000 / 2011 | 2000 / 2000 / 2011 | 2000 / 2000 / 2011 | 2000 … 2011 | 2000 … 2011 | Watchdog U51 1360–1840 ms |
| I57[^I57] | PMU_HALL_FILTER_MS 200 | Firmware, Raster 10 ms | ms | 190 / 196 / 215 | 190 / 196 / 215 | 190 / 196 / 215 | 190 … 213 | 190 … 213 | Störungen am Hall-Kabel |
| I58[^I58] | PMU_SOC_FULL_FILTER_MS 10 000 | Firmware, Raster 10 ms | s | 9,99 / 10,00 / 10,02 | 9,99 / 10,00 / 10,02 | 9,99 / 10,00 / 10,02 | 9,99 … 10,02 | 9,99 … 10,02 | Ladeende |
| I59[^I59] | Zuschlag je Protokolleintrag: 32 Byte in den Flash, bevor die Ausgänge geschrieben werden | Firmware, Raster 10 ms | ms | 0,1 / 0,8 / 5,0 | 0,1 / 0,8 / 5,0 | 0,1 / 0,8 / 5,0 | 0,1 … 5,0 | 0,1 … 5,0 | gilt für alle Stopps der Firmware |
| I60[^I60] | Zuschlag bei jedem 128. Eintrag: Sektor löschen, bevor die Ausgänge geschrieben werden | Firmware, Raster 10 ms | ms | 30 / 70 / 500 | 30 / 70 / 500 | 30 / 70 / 500 | 31 … 500 | 31 … 500 | U5-Filter B14–B16; Watchdog 1360 ms |
| I61[^I61] | charge_release_ms 5000: Ende des Ladestroms bis Freigabe | Firmware, Raster 10 ms | s | 4,99 / 5,00 / 5,01 | 4,99 / 5,00 / 5,01 | 4,99 / 5,00 / 5,01 | 4,99 … 5,01 | 4,99 … 5,01 | Wackelkontakt der Ladekontakte |
| I62[^I62] | PMU_BAT_LOSS_MS 1000: Akkustrom fehlt bis Ladezustand unbekannt | Firmware, Raster 10 ms | ms | 990 / 1002 / 1023 | 990 / 1002 / 1023 | 990 / 1002 / 1023 | 990 … 1020 | 990 … 1020 | Ladungszählung |
| I63[^I63] | status_period_ms 100 / meas_period_ms 100 (Mindestabstand 10 ms bei Änderung) | Firmware, Raster 10 ms | ms | 100 / 100 / 111 | 100 / 100 / 111 | 100 / 100 / 111 | 100 … 111 | 100 … 111 | heartbeat_stale_ms 500 |
| I64[^I64] | update_confirm_s 120 | Firmware, Raster 10 ms | s | 120,0 / 120,0 / 120,0 | 120,0 / 120,0 / 120,0 | 120,0 / 120,0 / 120,0 | 120,0 … 120,0 | 120,0 … 120,0 | shutdown_timeout_s 90 |
| I65[^I65] | PMU_UPDATE_IDLE_MS 60 000: Übertragung ohne Anfrage abgebrochen | Firmware, Raster 10 ms | s | 60,0 / 60,0 / 60,0 | 60,0 / 60,0 / 60,0 | 60,0 / 60,0 / 60,0 | 60,0 … 60,0 | 60,0 … 60,0 | Linux-Dienst |
| I66[^I66] | PMU_ISOTP_TIMEOUT_MS 1000 | Firmware, Raster 10 ms | ms | 1000 / 1000 / 1011 | 1000 / 1000 / 1011 | 1000 / 1000 / 1011 | 1000 … 1011 | 1000 … 1011 | Linux-Dienst |
| I67[^I67] | rec_post_ms 5000 (Aufzeichnung: 10-ms- und 100-ms-Raster) | Firmware, Raster 10 ms | s | 5,00 / 5,00 / 5,01 | 5,00 / 5,00 / 5,01 | 5,00 / 5,00 / 5,01 | 5,00 … 5,01 | 5,00 … 5,01 | Speicher der Aufzeichnung |
| I68[^I68] | idle_poweroff_min 0 | Firmware, Raster 10 ms | min | n. m. / n. m. / n. m. | n. m. / n. m. / n. m. | n. m. / n. m. / n. m. | n. m. | n. m. | Startwert 0 |
| I69[^I69] | soc_dock_permille 200: Fehler der Ladungszählung | Firmware, Raster 10 ms | % | n. m. / n. m. / n. m. | n. m. / n. m. / n. m. | n. m. / n. m. / n. m. | n. m. | n. m. | Kapazität unbekannt |
| I70[^I70] | PMU_CAL_MAX_MA 5 A: größter Akkustrom, bei dem der Busabgleich angenommen wird | RSH1 | A | 4,95 / 5,00 / 5,06 | 4,92 / 5,00 / 5,08 | 4,91 / 5,00 / 5,09 | 4,94 … 5,06 | 4,94 … 5,07 | Rückspeisung in den Bus |

## 5. Was sich nicht angeben lässt

- **Grenzen, die das Datenblatt nicht nennt:** 21 Größen haben nur einen typischen Wert oder nur eine Grenze (in der Tabelle „n. m.“): A08, A19, A24, A35, A36, B23, B31, B32, C05, C17, C19, D20, E11, E18, E21, E22, J05, J07, H07, H13, H27. Drei weitere (C27, I68, I69) wirken im jetzigen Zustand gar nicht.
- **Spiegelfehler am ILIM-Pin von U1:** nicht genannt. Der Haupt-Überstrom reicht deshalb je nach Annahme von 70 bis 90 A (A12) oder von 61 bis 103 A (A13).
- **Isolationswiderstand von C6, C401 und C406:** nicht genannt; A03, B12 und B29 sind Schranken.
- **ESP32-ADC über der Temperatur:** ±50 mV sind bei 25 °C genannt, ±60 mV (0 bis 60 °C) und ±75 mV (85 °C) sind angenommen.
- **Anfangszustand der Überspannungsschwelle von U1:** Ein voller Akku (42,0 V) liegt zwischen Freigabe (39,4 bis 42,8 V) und Abschaltung (43,2 bis 47,1 V). Welchen Zustand der Vergleicher beim Einschalten annimmt, sagt das Datenblatt nicht; einmal mit 42,0 V einschalten.
- **BMS, Akkusicherung, PC-Wandler, Antriebe:** Die Schwellen und Zeiten der verbauten Teile liegen nicht vor. Beispielwerte vergleichbarer Teile stehen in `stand/randbedingungen.md` (W02).

## 6. Abweichende Zahlen in vorhandenen Einträgen und Unterlagen

Alle 140 verglichenen Angaben mit Urteil stehen in `rechnungen/U07_widersprueche.csv`. Hier nur die abweichenden; „G/“ bezeichnet eine Gegenprüfung.

| Größe | Angabe | Kennung | richtig | Grund |
|---|---|---|---|---|
| Haupt-Unterspannung AUS | 28,1 bis 30,3 V | B19-04 (Empfehlung); U08 | 28,08/29,06/30,41 (25 °C); 28,03/29,06/30,46 (0–60 °C); 28,00/29,06/30,50 (85 °C) V [A01] | Pinstrom (0,10 V) und Widerstandstoleranz fehlen; als Prüfgrenze am Muster zu eng |
| Haupt-Unterspannung AUS | 27,9/29,0/30,5 V | S05 | 28,08/29,06/30,41 (25 °C); 28,03/29,06/30,46 (0–60 °C); 28,00/29,06/30,50 (85 °C) V [A01] | der Pinstrom fließt nur in den Pin und hebt die Schwelle; S05 setzt ihn mit beiden Vorzeichen an (Kleinstwert 0,1 V zu tief) |
| Haupt-Unterspannung AUS | 28,03/29,03/30,35 V | G/B03c | 28,08/29,06/30,41 (25 °C); 28,03/29,06/30,46 (0–60 °C); 28,00/29,06/30,50 (85 °C) V [A01] | Widerstandstoleranz fehlt oben (0,1 V) |
| Haupt-Unterspannung EIN | 30,8 bis 33,3 V | B19.2; B19-04; U08; S01-03 (30,9 bis 33,3); G/ZP5 (30,9 bis 33,3) | 30,82/31,70/33,42 (25 °C); 30,76/31,70/33,48 (0–60 °C); 30,73/31,70/33,52 (85 °C) V [A02] | Pinstrom und Widerstandstoleranz fehlen; sicher ein erst ab 33,5 V, mit Leckstrom von C6 noch höher (A03) |
| Zeitkonstante Haupt-Unterspannungsfilter | 0,32/0,47/0,64 s; 303/448/622 ms; 0,30 bis 0,59 s | B04.5; B07-03; B03.4; B06-06 | 320/419/520 (25 °C); 272/419/599 (0–60 °C); 272/419/599 (85 °C) ms [A04] | Kapazitätsverlust durch Gleichspannung (rund 10 %) nicht oder nur teilweise berücksichtigt; typisch 0,42 s |
| Verzögerung Haupt-Unterspannung | „0,5 s“ | GESAMTUEBERSICHT 4.2; T04; T07; B09-07; G/B09 | 190/418/772 ms [A05]; 168/529/1401 ms [A06]; 65/130/219 ms [A07] | ein RC-Glied hat keine feste Verzögerung: 0,07 bis 1,4 s je nach Tiefe des Einbruchs |
| Verzögerung Haupt-Unterspannung | 36→27,5 V: 0,4 bis 1,5 s, typisch 0,8 s | G/ZP1 (F01-03) | 0,29/0,71/1,66 s (0–60 °C, U07_gegenwerte.txt) | ZP1 rechnet ohne Kapazitätsverlust und ohne Temperaturgang von C6 |
| Wartezeit nach dem Anstecken, bis U1 einschalten kann | 36 V: 1,0 bis 1,4 s | B19.2; B19 (Hinweis) | 0,64/0,92/1,43 (25 °C); 0,54/0,92/1,65 (0–60 °C); 0,54/0,92/1,66 (85 °C) s [A30] | unterer Wert zu hoch: typisch 0,92 s, günstig 0,54 s |
| Haupt-Überspannung AUS | 43,4/44,6/46,9 V; mindestens 43,4 V | B15-05; B15 (Hinweis); G/B17 (B17-09) | 43,32/44,56/46,98 (25 °C); 43,25/44,56/47,07 (0–60 °C); 43,19/44,56/47,12 (85 °C) V [A09] | Widerstandstoleranz fehlt (unten 0,1 bis 0,2 V); die Aussage zum Kriechstrom bleibt richtig |
| Haupt-Überspannung AUS | 43,3 bis 46,8 V; höchstens 46,8 V; 43,4 bis 46,7 V | B19-04; B19.2; U08; U04-03 | 43,32/44,56/46,98 (25 °C); 43,25/44,56/47,07 (0–60 °C); 43,19/44,56/47,12 (85 °C) V [A09] | Pinstrom 200 nA an 732 kOhm (0,15 V) und Temperatur fehlen |
| Haupt-Überspannung AUS | 43,05 V Kleinstwert | S05 (Rechnung) | 43,32/44,56/46,98 (25 °C); 43,25/44,56/47,07 (0–60 °C); 43,19/44,56/47,12 (85 °C) V [A09] | Vorzeichen des Pinstroms (siehe Unterspannung) |
| Haupt-Überspannung AUS | 44 bis 45 V | GESAMTUEBERSICHT 4.2; MAIN-003; genannt in B06-10, G/B01, G/B02 | 43,32/44,56/46,98 (25 °C); 43,25/44,56/47,07 (0–60 °C); 43,19/44,56/47,12 (85 °C) V [A09] | Nennwert, keine garantierte Grenze |
| Haupt-Überstrom | 59,9/79,8/101,4 A; 60/80/101 A | B04.4; B04-05; B05.2; B06.1; B06-04 | 61,7/81,2/101,8 (25 °C); 61,4/81,2/102,3 (0–60 °C); 61,2/81,2/102,7 (85 °C) A [A13] | die Toleranz −11,5 % gehört zum typischen Wert 1,22 V, angewandt wurde sie auf 79,8 A (gerechnet mit 1,2 V); Kleinstwert dadurch 1,4 A zu tief |
| Haupt-Überstrom | 61/80/100 A; 60,8/79,8/100,0 A | T07; B20.3 | 61,7/81,2/101,8 (25 °C); 61,4/81,2/102,3 (0–60 °C); 61,2/81,2/102,7 (85 °C) A [A13] | Höchstwert 2 bis 3 A kleiner; die Fehleranteile sind dort nur überschlagen |
| Haupt-Überstrom | 58 bis 97 A | Entwurf, genannt in B04-05, F04-04 | 61,7/81,2/101,8 (25 °C); 61,4/81,2/102,3 (0–60 °C); 61,2/81,2/102,7 (85 °C) A [A13] | oben 5 A zu klein, unten 3 A zu tief |
| Haupt-Überstromzeit | 0,35/0,50/0,90 s; bis 0,88 s; „0,5 s“; Entwurf 0,33 bis 0,77 s | T07; B20.3; GESAMTUEBERSICHT 4.2 | wirksam 330/457/762 ms [A14]; Eigenabschaltung 350/502/905 ms [A15] | T07 und B20 rechnen die Eigenabschaltung von U1 (1,2 V); sie wirkt nur bei defektem Fehlerspeicher |
| Motion-Überstrom | typisch 59,95 A / 60 A | S05; U08; G/B01 (B01-13); GESAMTUEBERSICHT 4.2 | 57,7/61,2/63,8 (25 °C); 57,4/61,2/64,1 (0–60 °C); 57,2/61,2/64,3 (85 °C) A [B01] | Gl. 6 ergibt 60,0 A, die Kennwerttabelle nennt für genau diese Widerstände 30,6 mV, also 61,2 A |
| Motion-Überstromzeit | 0,12/0,16/0,21 s; 0,12 bis 0,23 s | T07; B20.3; U04; G/ZP9; G/ZT2 (0,11 bis 0,21 s); GESAMTUEBERSICHT 4.2 | wirksam 112/144/194 ms [B02]; Eigenabschaltung 121/158/212 ms [B03] | Eigenabschaltung von U2 (1,2 V) statt der früheren Abschaltung über FLT_I |
| Motion-Überstromzeit | 0,35 bis 0,68 s | FIRMWARE_ANFORDERUNGEN, genannt in B01-04, B06-10 | 114/144/189 (25 °C); 112/144/194 (0–60 °C); 117/149/198 (85 °C) ms [B02] | gehört zu C10 = 33 µF, bestückt sind 10 µF |
| Zeitkonstante Filter U2 (C406) | 237/362/518 ms; 228/336/464 ms; 0,21 bis 0,43 s | B03.4; G/B03c; G/B01 (B01-06) | 245/333/433 (25 °C); 208/333/498 (0–60 °C); 208/333/498 (85 °C) ms [B08] | B03 ohne vollen Kapazitätsverlust durch Gleichspannung |
| Unterspannungs-Latch U5 | 28,2/29,3/30,4 V (Titel B06-06: 28,2 bis 30,4 V) | B06.1; B06-06 | fallend 28,57/29,24/29,91 (25 °C); 28,35/29,24/30,14 (0–60 °C); 28,25/29,24/30,25 (85 °C) V [B10]; frei 28,36/29,38/30,37 V [B11] | 30,4 V ist die Freigabeschwelle (halbe Hysterese aufgeschlagen); beim Abschalten höchstens 30,25 V |
| Kürzeste Reaktion von U5 | 24 bis 43 ms (32,0 V Ruhespannung, 45 bis 57 A); 25/35/47 ms | B06-07; G/B06 (B06-07) | 36/47/65 ms für 26,3/27,4/28,4 V gemessen (0–60 °C, U07_gegenwerte.txt) | B06 rechnet mit der Freigabeschwelle 30,4 V statt der Abschaltschwelle; die Aussage „kürzer als die 0,1 s im Parametervertrag“ bleibt richtig |
| Meldung U5 nach dem Einschalten | 0,33/0,42/0,51 s bei 31 V | B01 (Hinweis) | 0,23/0,40/0,72 s bei 31 V (0–60 °C, U07_gegenwerte.txt) | Toleranz der Schwelle fehlt; kurz über der Schwelle wirkt sie am stärksten |
| Meldung U5 nach dem Einschalten | „rund 0,25 s“ | Parametervertrag motion_start_delay_ms, genannt in S06-02 | 141/231/356 ms [B17] (36 V); 198/342/564 ms [B18] (32 V) | gilt nur für vollen Akku; bei 32 V bis 0,56 s |
| eFuse-Unterspannung | aus 21,9 bis 23,1 V | B03a (Hinweis) | 21,84/22,55/23,19 (25 °C); 21,80/22,55/23,23 (0–60 °C); 21,78/22,55/23,25 (85 °C) V [C10] | Pinstrom ±150 nA und Widerstandstoleranz fehlen |
| eFuse-Überspannung | 48,5 bis 50,4 V; 48,4/49,4/50,5 V; 48,45 bis 50,43 V | G/B16 (B16X-02); U08; T04-02 | 48,30/49,44/50,59 (25 °C); 48,21/49,44/50,67 (0–60 °C); 48,16/49,44/50,74 (85 °C) V [C11] | nur die Toleranz der Referenz gerechnet; Pinstrom und Widerstände fehlen (0,3 V) |
| eFuse-Überspannung | 46,1 V | lesbarer Stromlaufplan S. 6, genannt in B01-10, G/B09 | 48,30/49,44/50,59 (25 °C); 48,21/49,44/50,67 (0–60 °C); 48,16/49,44/50,74 (85 °C) V [C11] | entspräche 374 kOhm, bestückt sind 402 kOhm |
| eFuse-Freigabe über SHDN | höchstens 26,4 V; „spätestens bei 26,4 V“ | B01-11; B01 (Hinweis) | sicher frei ab 26,9 V (25 °C), 27,1 V (0–60 °C), 27,2 V (85 °C) [C14] | 26,4 V ist der Nennwert; mit 1-%-Widerständen bis 27,2 V |
| eFuse-Freigabe über SHDN | 31,4 V | Prüfkonzept B06.1 und B09.2, genannt in B01-11, B06-10, B09-09, G/ZP6 (N26-03) | 26,9/27,1/27,2 V [C14] | gehört zu 68 kOhm, bestückt sind 82 kOhm; N26-03 übernimmt den falschen Wert |
| Bankabschaltung J14 | neue Platine 82,9/84,1/85,3 °C | U05 (Rechnung) | 82,4/84,1/86,0 (25 °C); 82,1/84,1/86,4 (0–60 °C); 82,0/84,1/86,5 (85 °C) °C [D12] | Fühler dort nur mit ±3 % angesetzt; Vishay nennt 2 % bei 25 °C und zusätzlich ±0,75 % auf den B-Wert, bei 84 °C zusammen rund 3,7 %, dazu der Komparator |
| Reserve 3,3 V über U26 | mindestens 85 mV | B07.6; G/B07 | 34/187/346 (25 °C); 29/187/352 (0–60 °C); 25/187/357 (85 °C) mV [E09] bis zur Freigabeschwelle; 75 bis 84 mV bis zur Abschaltschwelle | 85 mV zählen bis zur Abschaltschwelle 3,126 V; zum Starten muss die Freigabeschwelle 3,157 V überschritten werden, also 53 mV |
| Watchdog nach Ausfall des Lebenszeichens | 1,36 bis 1,84 s (Prüfstandanleitung Stufe C) | genannt in G/ZP7 (B19X-02) | 1,86 bis 2,35 s aus I40 und E12 | die Firmware bedient WDI bis zur Frist des Lebenszeichens (0,5 s) weiter |
| Entprellung Einschalten | 132/174/216 ms; 131/173/215 ms | B07.2; G/B07; T08 | 138/174/234 (25 °C); 138/174/235 (0–60 °C); 138/174/235 (85 °C) ms [F01] | Höchstwert zu klein: garantiert sind 13,5 ms bei 1,5 nF, das liegt 27 % über der Formel; auch die eigene erste Tabelle hatte 216 ms |
| Langer Tastendruck | 4,1 bis 9,5 s | GESAMTUEBERSICHT 4.3; WAKE_IO; S02-09; G/B03b | 4,71/6,48/9,25 (25 °C); 4,01/6,48/10,62 (0–60 °C); 4,01/6,48/10,62 (85 °C) s [F03] | bei 25 °C 4,7 bis 9,3 s, mit Temperaturgrenzen der X7R-Klasse 4,0 bis 10,6 s |
| Langer Tastendruck | 4,3/6,5/8,9 s; 4,4/6,5/8,9 s; 4,0 bis 8,4 s | B20-13; G/B20; T08 | 4,71/6,48/9,25 (25 °C); 4,01/6,48/10,62 (0–60 °C); 4,01/6,48/10,62 (85 °C) s [F03] | Höchstwert aus der Formel statt aus dem garantierten Tabellenpunkt |
| Langer Tastendruck | 3,7 bis 8,7 s | U05 | 4,71/6,48/9,25 (25 °C); 4,01/6,48/10,62 (0–60 °C); 4,01/6,48/10,62 (85 °C) s [F03] | Kleinstwert mit gealtertem C204; Höchstwert nutzt nicht den garantierten Tabellenpunkt |
| Startfenster | mindestens 4,78 s | B20.2 | 4,868/5,033/5,200 (25 °C); 4,816/5,033/5,254 (0–60 °C); 4,804/5,033/5,267 (85 °C) s [F06] | 20 ms Unterschied aus der angesetzten Toleranz von R208; ohne Folge |
| Startmaske des Fehlerspeichers | 1 bis 5,5 ms | Entwurf; B19-04; G/B12 (B12-09) | 2,83/3,87/5,20 (25 °C); 2,39/3,87/6,00 (0–60 °C); 2,39/3,87/6,01 (85 °C) ms [F07] | Kleinstwert zu tief, Höchstwert zu klein |
| Not-Halt: Öffnen bis Abschalten | 0,10 bis 0,17 ms; 0,10/0,13/0,19 ms | B18-05; G/B18; G/B19 (B19X-02); U04 (auch U04-01) | 84/116/155 (25 °C); 71/116/179 (0–60 °C); 71/116/180 (85 °C) µs [G06] | Temperaturgang von C243 und die Schwelle bei 3,3 V statt 3 V fehlen; Kleinstwert ist 0,07 ms |
| Busspannung ohne Abgleich | ±0,9 V | FW-34, genannt in B11-04, B20-03 | −2,00/0,00/2,02 (25 °C); −2,53/0,00/2,56 (0–60 °C); −3,08/0,00/3,12 (85 °C) V [H04] | ADC-Fehler fehlt |
| Busspannung mit Abgleich | ±0,2 V | FW-34; B06.3 | −0,97/0,00/1,05 (25 °C); −1,50/0,00/1,63 (0–60 °C); −2,06/0,00/2,25 (85 °C) V [H06] | ein Einpunktabgleich beseitigt die Nichtlinearität und die Drift nicht; das Ziel ist nicht belegt |
| Motion-Strom ohne Abgleich | ±4,8 A | G/ZP6; S06-04; G/B08; G/B05 | −5,5/0,0/5,5 (25 °C); −6,5/0,0/6,5 (0–60 °C); −8,0/0,0/8,0 (85 °C) A [H09] | nur der ADC; mit U2, RSH2 und Teiler ±5,5 A |
| Reihenfolge Bankwarnung (Firmware) und Bankabschaltung (J14) | Warnung kommt nach der Abschaltung | B06X-03 | 25 °C: 76/62 % der Exemplare Warnung zu spät, 0–60 °C: 57/52 %, 85 °C: 0/0 % (U07_staffelung.txt) | gilt nur bei kühler Platine: Ab rund 40 °C an D416 hebt dessen Leckstrom die Abschaltung über 86,4 °C, dann kommt die Warnung zuerst; mit Messfehler ist die Reihenfolge zufällig |
| Reaktion Überspannungsstopp (45 V, 10 ms) | erst nach 10 bis 20 ms | F03-03; B06 (Rechnung) | 0/6/25 ms [I31] | pmu_delay_update zählt ab der letzten Abtastung unter der Schwelle; 10 ms sind deshalb schon bei der ersten Abtastung darüber erfüllt |
| Reaktion auf Fehlerleitungen (IO35 bis IO42, IO47) | nach 10 bis 20 ms | G/ZP3 (F03-03) | 0/6/12 ms [I41] | die Leitungen haben keine Verzögerung in der Firmware; höchstens ein Regelschritt |
| Löschzeit eines Flash-Sektors | 45 ms typisch (bis 400 oder 500 ms) | B20-08; G/B20 (B20-08); S01; T03-04; T03-06; T05; U04 (nicht_geprueft); G/ZT4 (T03-04, T03-06); README der Firmware | 30/70/500 ms [I60] | das Moduldatenblatt nennt 70 ms typisch und 500 ms höchstens; 45 ms ist eine Annahme aus dem README. Beim Schreiben einer Aufzeichnung wächst die längste Lücke von rund 95 auf rund 150 ms |
| Rückfall des Haupt-Überstroms | Zeitglied wird entladen, sobald der Strom unter die Ansprechschwelle (61,3 bis 102,5 A) fällt | G/B06 (B06X-01) | 58,1/76,5/96,6 (25 °C); 57,7/76,5/97,1 (0–60 °C); 57,5/76,5/97,5 (85 °C) A [A34] | der Vergleicher von U1 hat eine eigene Rückfallschwelle, rund 6 % tiefer (U07-01); für U2 nennt das Datenblatt keine Hysterese |
| Pegel der Hauptfehlerleitung an IO35 | 2,54/2,93/3,07 V gegen 2,52 V, Reserve +27 mV; 2,543 V, Reserve +31 mV | B12.2; B12-09; G/B12 | 2,59/2,92/3,03 (25 °C); 2,53/2,92/3,09 (0–60 °C); 2,52/2,92/3,10 (85 °C) V [E20] gegen 2,41/2,47/2,51 (25 °C); 2,40/2,47/2,52 (0–60 °C); 2,40/2,47/2,52 (85 °C) V [E19] | Temperaturgang der Teilerwiderstände (±1,6 % statt ±1 %) fehlt; mit ihm ist im ungünstigsten Fall keine Reserve mehr da |
| Schwelle „geordneter Stopp 45,0 V“ | geordnet | GESAMTUEBERSICHT 4.2, genannt in S05-06 | Sofortstopp [I11/I31] | monitor.c ordnet OV_STOP dem Sofortstopp zu |

## 7. Rechenwege und Quellen je Zeile

[^A01]: **A01** V(UVLOF)·(1 + R25/R26) + I(UVLO)·R25 mit 0,533/0,55/0,573 V, 0/50/200 nA, 523 kOhm, 10,1 kOhm. Ohne Leckstrom von C6 (siehe A03). Quellen: Q1, Q21.
[^A02]: **A02** V(UVLOR)·(1 + R25/R26) + I(UVLO)·R25 mit 0,585/0,60/0,63 V. Einschalten nur über Taster; ohne Leckstrom von C6. Quellen: Q1, Q21.
[^A03]: **A03** 0,55 V/R(iso)·R25 mit R(iso) = 50 Ohm·F/47 µF (25 °C), Faktor 50 je 100 K. Typisch 1000 Ohm·F angenommen; TDK nennt den Isolationswiderstand nur auf der gesperrten Produktseite; bei 9 % der Nennspannung ist der Leckstrom kleiner als linear gerechnet. Quellen: Q34, A.
[^A04]: **A04** (R25‖R26)·C6·k, k = 0,86/0,90/0,93 (Gleichspannung), C6 ±20 %, X5R ±15 %. Kleinsignalkapazität laut TDK-Kurve bis 28 % kleiner: Zeiten können um diesen Anteil kürzer sein. Quellen: Q23, Q21.
[^A05]: **A05** A04·ln((36 − 25)/(A01 − 25)). Quellen: Q1, Q23.
[^A06]: **A06** A04·ln((33 − 27,5)/(A01 − 27,5)). Quellen: Q1, Q23.
[^A07]: **A07** A04·ln((36 − 10)/(A01 − 10)). Zusammenbruch der Akkuspannung (Kurzschluss, schwacher Akku). Quellen: Q1, Q23.
[^A08]: **A08** Datenblattwert ohne Rechnung. Minimum nicht genannt; nicht möglich: Kleinstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q1.
[^A09]: **A09** V(OVR)·(1 + R27/R28) + I(OV)·R27 mit 0,585/0,60/0,63 V, 732 kOhm, 10 kOhm. Messort ist die Akkuseite vor dem Hauptschalter, nicht der Systembus. Quellen: Q1, Q21.
[^A10]: **A10** V(OVF)·(1 + R27/R28) + I(OV)·R27 mit 0,533/0,55/0,573 V. Wirkt nur, wenn U1 ohne EN-Wechsel weiterläuft; Fehlerspeicher U23 schaltet ab, Wiedereinschalten über Taster (A09 gilt). Quellen: Q1, Q21.
[^A11]: **A11** (R27‖R28)·C7·ln(8 V/(50 V − A09)) + 4 µs. Quellen: Q1, Q24.
[^A12]: **A12** V(SNS_TH)·R21/(0,1·(R22 + R64))/RSH1 mit 1,08/1,22/1,32 V. TI-Rechner nennt 0,88…1,10 des typischen Werts; Gl. 3 ergibt 79,8 A, mit 1,22 V typisch 81,2 A. Quellen: Q1, Q20, Q21.
[^A13]: **A13** (V(SNS_TH)·R21/(0,1·m·(R22 + R64)) − V(OS))/RSH1 mit m = 82/90…97/90 und V(OS) = ±2,1 mV. Annahme: Spiegel zum ILIM-Pin so ungenau wie zum IMON-Pin (82/90/97), Offset ±2,1 mV wie dort; für ILIM nicht einzeln genannt. Quellen: Q1, Q20, Q21, A.
[^A14]: **A14** −R24·C3·ln(1 − V(TMR_FLT)/(I(TMR)·R24)) mit 1,04/1,1/1,2 V, 65/85/97 µA, 33 µF ±10 %. Maßgebende Zeit: FLT_N löst über U53/U58/U24/U23 die Abschaltung aus, bevor U1 selbst bei V(TMR_OC) abschaltet; ohne Drift (3 %) und Feuchte. Quellen: Q1, Q22.
[^A15]: **A15** wie A14 mit V(TMR_OC) = 1,1/1,2/1,4 V. Nur ohne wirksamen Fehlerspeicher. Quellen: Q1, Q22.
[^A16]: **A16** (V(HV_SCP) + I(SCP)·R23)/RSH1 mit 17,4/20/22 mV und 9,5/11/12 µA. Quellen: Q1, Q20, Q21.
[^A17]: **A17** R23·C5 + t(SCP) = 3,65 µs + 0/3,5/5,5 µs. Minimum der Laufzeit nicht genannt (0 angesetzt); Filter verzögert eine Stromrampe um R·C. Quellen: Q1, Q33.
[^A18]: **A18** V(AC_REV)/(RDS(on)/3 + R(Cu)) mit 5/10,5/16 mV. RDS(on) min 0,60 mOhm angenommen; Kupferanteil 0,043 mOhm nach dem Abgleich mit B04 ergänzt (vorher ohne Kupfer 15/40/80 A bei 25 °C). Quellen: Q1, Q27, Q37, A.
[^A19]: **A19** Datenblattwert ohne Rechnung. Minimum nicht genannt; nicht möglich: Kleinstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q1.
[^A20]: **A20** V(AC_REG)/(RDS(on)/3 + R(Cu)) mit 3,6/10,4/13,7 mV. Kupferanteil wie A18 ergänzt. Quellen: Q1, Q27, Q37, A.
[^A21]: **A21** 3·Q(G)/I(DGATE) mit 150/250/400 nC und 5/13,5/25 µA. Schätzung: je FET 150/250/400 nC von rund 11 V bis zur Schwelle; Senkenstrom 5 µA min, 13,5 µA typ, oberes Ende angenommen; so lange fließt Bremsstrom in den Akku. Quellen: Q1, Q27, A.
[^A22]: **A22** Datenblattwert ohne Rechnung. Quellen: Q1.
[^A23]: **A23** V(AON)·R29/(R417 + R29) − I(EN + MODE)·(R417‖R29). EN und MODE hängen zusammen; Schwelle siehe A24. Quellen: Q1, Q10.
[^A24]: **A24** Datenblattwert ohne Rechnung. Minimum nicht genannt; nicht möglich: Kleinstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q1.
[^A25]: **A25** 175 µs + C2·V(CAP_UVLOR)/I(CAP). I(CAP) max aus Bild 6-4 abgelesen. Quellen: Q1, Q33, A.
[^A26]: **A26** 3·(Q(GS) + Q(GD)·36/50)/I(HGATE). QGS(th) min/max aus QGS-Streuung geschätzt. Quellen: Q1, Q27, A.
[^A27]: **A27** Datenblattwert ohne Rechnung. Fallend 4,4/5,5/6,6 V. Quellen: Q1.
[^A28]: **A28** Datenblattwert ohne Rechnung. Fallend 2,2/2,1/2,7 V (Druckfehler im Datenblatt beim typischen Wert). Quellen: Q1.
[^A29]: **A29** −(R25‖R26)·C6·ln(1 − V(UVLOR)/V(Ende)) bei 42 V. Nachgetragen nach dem Abgleich: Tastendruck davor wird als Unterspannungsfehler verriegelt (bekannt: B07-03). Quellen: Q1, Q21, Q23.
[^A30]: **A30** wie A29 bei 36 V. Nachgetragen nach dem Abgleich: Tastendruck davor wird als Unterspannungsfehler verriegelt (bekannt: B07-03). Quellen: Q1, Q21, Q23.
[^A31]: **A31** wie A29 bei 34 V. Nachgetragen nach dem Abgleich: Tastendruck davor wird als Unterspannungsfehler verriegelt (bekannt: B07-03). Quellen: Q1, Q21, Q23.
[^A32]: **A32** Potenzialunterschied Teilerfuß R26 gegen U1.13 (Layoutmodell B13) mal 52,8. Nachgetragen nach dem Abgleich: hebt die Unterspannungsschwelle unter Last; Höchstwert bei warmem Kupfer (×1,26). Quellen: Q36.
[^A33]: **A33** Potenzialunterschied Teilerfuß R28 gegen U1.13 (Layoutmodell B13) mal 74,2. Nachgetragen nach dem Abgleich: nur bei Entladestrom; beim Bremsen und Laden rund 0. Quellen: Q36.
[^A34]: **A34** wie A13 mit V(SNS_TH) fallend = 1,02/1,15/1,25 V. Nachgetragen nach dem Abgleich: Fehleranteile wie A13; der Vergleicher hat rund 6 % Hysterese. Quellen: Q1, Q20, Q21, A.
[^A35]: **A35** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: Rückkehr typisch 4 µs; nicht möglich: Kleinstwert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q1.
[^A36]: **A36** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: bei V(VS) = 12 V, V(CS–) = 0 V; dazu Filter R23·C5 3,65 µs; nicht möglich: Kleinstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q1.
[^A37]: **A37** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich. Quellen: Q1.
[^B01]: **B01** V(SNS_WRN)·(R30/100 Ohm)·(39,7 kOhm/R31)/RSH2 mit 29,2/30,6/31,5 mV. Datenblatt nennt die Schwelle genau für 100 Ohm / 39,7 kOhm; Gl. 6 ergibt 60,0 A. Quellen: Q2, Q20, Q21.
[^B02]: **B02** −R33·C10·ln(1 − V(TMR_FLT)/(I(TMR)·R33)) mit 1,03/1,1/1,2 V, 73/82/91 µA, 10 µF ±5 %. Maßgebende Zeit; ohne Drift (3 %) und Feuchte. Quellen: Q2, Q22.
[^B03]: **B03** wie B02 mit V(TMR_OC) = 1,112/1,2/1,3 V. Quellen: Q2, Q22.
[^B04]: **B04** V(SNS_SCP)·(R32 + 464 Ohm)/(2,1 kOhm + 464 Ohm)/RSH2 mit 35/40/45 mV. Grenzen ±12,5 % aus dem Datenblattpunkt 2,1 kOhm auf 2,74 kOhm übertragen (Gl. 11). Quellen: Q2, Q20, Q21.
[^B05]: **B05** R32·C12 + t(SC) = 2,74 µs + 0/4/5 µs. Minimum der Laufzeit nicht genannt (0 angesetzt). Quellen: Q2, Q33.
[^B06]: **B06** V(UVLOF)·(1 + R35/R36) + I(UVLO)·R35 mit 1,10/1,11/1,13 V. Ohne Leckstrom C406; schaltet selbsttätig wieder ein, wenn INP noch high ist. Quellen: Q2, Q21.
[^B07]: **B07** V(UVLOR)·(1 + R35/R36) + I(UVLO)·R35 mit 1,16/1,18/1,20 V. Quellen: Q2, Q21.
[^B08]: **B08** (R35‖R36)·C406·k, k = 0,68/0,74/0,80. DC-Bias bei 1,1…1,8 V aus der Kurve (1 V 39 µF, 2 V 31 µF). Quellen: Q23, Q21.
[^B09]: **B09** −B08·ln(1 − V(UVLOR)/V(Ende)) bei 36 V. Davor kein Motion möglich. Quellen: Q2, Q23.
[^B10]: **B10** (V(REF) + V(OS) − V(HYS)/2)·(1 + R62/R63) mit 1,223/1,242/1,260 V, ±6 mV (warm ±9 mV), 2/6/8 mV. Drift der Referenz 100 ppm/K; löscht das Freigabe-Latch, Motion bleibt aus. Quellen: Q4, Q21.
[^B11]: **B11** wie B10 mit + V(HYS)/2. Quellen: Q4, Q21.
[^B12]: **B12** 1,24 V/R(iso)·R62 mit R(iso) = 50 Ohm·F/15 µF. Wie A03, C401 15 µF/25 V; wirkliche Werte kleiner. Quellen: Q34, A.
[^B13]: **B13** (R62‖R63)·C401·k, k = 0,92/0,95/0,98. DC-Bias bei 1,24…1,8 V aus der Kurve. Quellen: Q23, Q21.
[^B14]: **B14** B13·ln((36 − 25)/(B10 − 25)). Quellen: Q4, Q23.
[^B15]: **B15** B13·ln((33 − 27,5)/(B10 − 27,5)). Quellen: Q4, Q23.
[^B16]: **B16** B13·ln((36 − 10)/(B10 − 10)). Quellen: Q4, Q23.
[^B17]: **B17** −B13·ln(1 − B11/36 V). Hält das Freigabe-Latch gelöscht. Quellen: Q4, Q23.
[^B18]: **B18** −B13·ln(1 − B11/32 V). Leerer Akku. Quellen: Q4, Q23.
[^B19]: **B19** 36 V/(I(G)/(C400 + 2·C(rss))), I(G) = (V(BST) − V(GS))/R34 − V(GS)/2,5 MOhm. Vgs im Linearbetrieb 2,3/3,1/4,2 V aus VGS(th) und Steilheit geschätzt. Quellen: Q2, Q27, Q33, A.
[^B20]: **B20** 1 mF·36 V/B19. Bekannt sind C312/C313 0,94 mF und Lift-Wandler 0,41 mF; Antriebe unbekannt. Quellen: Q2, Q27, Q33, A.
[^B21]: **B21** (C9 + C29)·V(BST_UVLOR)/I(BST). Beginnt, wenn EN/UVLO über V(ENF)+Hysterese liegt; davor kein Einschalten des Gates. Quellen: Q2, Q33, A.
[^B22]: **B22** Datenblattwert ohne Rechnung. Gilt für MMBT3904 als Fühler; Wiedereinschalten von U2 bei rund 130 °C nach 512 ms, das Freigabe-Latch bleibt aber gelöscht. Quellen: Q2.
[^B23]: **B23** Datenblattwert ohne Rechnung. Nur Maximum genannt; Gate-Entladung über 10 Ohm rund 1 µs dazu; nicht möglich: Kleinstwert, typischer Wert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q2.
[^B24]: **B24** Datenblattwert ohne Rechnung. Minimum nicht genannt (0 angesetzt). Quellen: Q2.
[^B25]: **B25** 0,9·RSH2/R30·(R59‖(R60 + R61‖R258))·Teiler R60/R61‖R258. Firmware rechnet mit 10 465 µV/A. Quellen: Q2, Q20, Q21.
[^B26]: **B26** Maximum aus B09 und (EN über V(ENF)+Hysterese) + B21 bei 36 V. Nachgetragen nach dem Abgleich: Zusammenfassung aus B09 und B21; davor läuft jede Freigabe in ramp_timeout_ms (bekannt: S06-02). Quellen: Q2, Q23, Q33.
[^B27]: **B27** wie B26 bei 30 V. Nachgetragen nach dem Abgleich: Zusammenfassung aus B09 und B21; davor läuft jede Freigabe in ramp_timeout_ms (bekannt: S06-02). Quellen: Q2, Q23, Q33.
[^B28]: **B28** wie B19 mit V(BST) = 7,0/7,9/8,6 V. Nachgetragen nach dem Abgleich: V(BST–SRC) 7,0/7,9/8,6 V statt 11…13 V (Pumpe lädt während der Rampe weiter). Quellen: Q2, Q27, Q33, A.
[^B29]: **B29** 1,11 V/R(iso)·R35 mit R(iso) = 50 Ohm·F/47 µF. Nachgetragen nach dem Abgleich: wie A03; wirkliche Werte kleiner. B06 schaltet ohne Speicherung ab; U5 (B10) muss deshalb höher liegen. Quellen: Q34, A.
[^B30]: **B30** (R35‖R36)·C406·k·ln((36 − 10)/(B06 − 10)). Nachgetragen nach dem Abgleich: immer nach U5 (B16). Quellen: Q2, Q23.
[^B31]: **B31** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich; nicht möglich: Kleinstwert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q2.
[^B32]: **B32** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: wirkungslos, solange das Freigabe-Latch U27 gelöscht ist (F02-03); nicht möglich: Kleinstwert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q2.
[^C01]: **C01** 18 kOhm·A/R40 ±7 %. Grenzen ±7 % aus dem Datenblattpunkt 4,02 kOhm. Quellen: Q3, Q21.
[^C02]: **C02** 18 kOhm·A/R50 ±8 %. Grenzen ±8 % aus dem Datenblattpunkt 9 kOhm. Quellen: Q3, Q21.
[^C03]: **C03** 2·C01. Faktor 2 nur typisch genannt. Quellen: Q3.
[^C04]: **C04** 2·C02. Faktor 2 nur typisch genannt. Quellen: Q3.
[^C05]: **C05** Datenblattwert ohne Rechnung. Nur typisch; U4 5,94 A; nicht möglich: Kleinstwert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q3.
[^C06]: **C06** Datenblattwert ohne Rechnung. Quellen: Q3.
[^C07]: **C07** Datenblattwert ohne Rechnung. Danach verriegelt (MODE offen); Rücksetzen nur durch UVLO, SHDN oder Spannungsunterbrechung, also Hauptschalter aus/ein. Quellen: Q3.
[^C08]: **C08** Datenblattwert ohne Rechnung. Quellen: Q3.
[^C09]: **C09** V(UVLOR)·(1 + 191 kOhm/10 kOhm) + I·191 kOhm mit 1,176/1,2/1,224 V, ±150 nA. Quellen: Q3, Q21.
[^C10]: **C10** wie C09 mit V(UVLOF) = 1,09/1,122/1,15 V. Quellen: Q3, Q21.
[^C11]: **C11** V(OVPR)·(1 + 402 kOhm/10 kOhm) + I·402 kOhm mit 1,176/1,2/1,224 V. Quellen: Q3, Q21.
[^C12]: **C12** wie C11 mit V(OVPF) = 1,09/1,122/1,15 V. PC und Logik kommen danach von selbst wieder. Quellen: Q3, Q21.
[^C13]: **C13** Datenblattwert ohne Rechnung. Quellen: Q3.
[^C14]: **C14** (V(SHDN)/R46 − I(SHDN))·R45 + V(SHDN) mit 0,8/1,4/2,0 V und 0/5/10 µA. Schwelle nur mit ≥ 0,8 V (fallend) und ≤ 2,0 V (steigend) genannt; der Pin liefert bis 10 µA (hilft beim Einschalten); typische Werte angenommen. Quellen: Q3, Q21, A.
[^C15]: **C15** 50 V·R46/(R45 + R46). Ohne Pinstrom. Quellen: Q3, Q21.
[^C16]: **C16** 36 V·C(dVdT)/(I(dVdT)·25). Quellen: Q3, Q33.
[^C17]: **C17** 742 µs + 49,5 µs/nF·22 nF. Nur Nennwert genannt; nicht möglich: Kleinstwert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q3.
[^C18]: **C18** Datenblattwert ohne Rechnung. Quellen: Q3.
[^C19]: **C19** Datenblattwert ohne Rechnung. Nur typisch; Hysterese 11 K; nicht möglich: Kleinstwert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q3.
[^C20]: **C20** Datenblattwert ohne Rechnung. Ohne Sperr-FET nur Meldung an FLT nach 617 µs. Quellen: Q3.
[^C21]: **C21** wie C09 am Ausgang. Nachgetragen nach dem Abgleich: gleicher Teiler wie UVLO. Quellen: Q3, Q21.
[^C22]: **C22** wie C21 mit V(PGTHF) = 1,09/1,123/1,15 V. Nachgetragen nach dem Abgleich: entscheidet zwischen schnellem Wiedereinschalten (C24, C25) und neuer Rampe (C26). Quellen: Q3, Q21.
[^C23]: **C23** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: kein Filter am UVLO-Teiler. Quellen: Q3.
[^C24]: **C24** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich. Quellen: Q3.
[^C25]: **C25** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich. Quellen: Q3.
[^C26]: **C26** C17 + C16. Nachgetragen nach dem Abgleich: Verzug 742 µs + 49,5·C nur als Nennwert genannt, ±30 % angenommen. Quellen: Q3, Q33, A.
[^C27]: **C27** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: nicht möglich: MODE offen = verriegelt; Rücksetzen nur über Hauptschalter aus/ein (UVLO oder SHDN). Quellen: Q3.
[^C28]: **C28** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich. Quellen: Q3.
[^C29]: **C29** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: Fehlmeldung „PC-Sicherung“ bei kurzen Businbrüchen (S06-01). Quellen: Q3.
[^C30]: **C30** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich. Quellen: Q3.
[^D01]: **D01** (V(REF) + V(OS))·(1 + Ra/R304 + Ra/Rh) − I(B)·Ra, Ra = R302 + R303, Rh = R305 + R306 + R331. Referenz einschließlich 92 ppm Hysterese und Drift. Quellen: Q5, Q6, Q21.
[^D02]: **D02** D01 − V(10V)·Ra/Rh. Quellen: Q5, Q6, Q8, Q21.
[^D03]: **D03** V(10V)·Ra/Rh. Quellen: Q8, Q21.
[^D04]: **D04** (V(REF) + V(OS))·(1 + R308/R309) − I(B)·R308. Keine Hysterese; der Auftrag nennt U35, in der Netzliste ist es U34. Quellen: Q5, Q6, Q21.
[^D05]: **D05** RC-Filter 0,95 µs + LM339B + Optokoppler U34 + Logik und U2. Filter 0,95 µs, LM339B, Optokoppler U34 (Einschaltzeit angenommen), Logik und INP. Quellen: Q6, Q32, A.
[^D06]: **D06** RC-Filter 0,94 µs + LM339B + UCC27511. Quellen: Q6, Q9, A.
[^D07]: **D07** V(IT)·(1 + R325/R326) + I·R325 mit 0,405 V ±2 %. Quellen: Q7, Q21.
[^D08]: **D08** D07·(1 + Hysterese 0/1,5/3 %). Quellen: Q7, Q21.
[^D09]: **D09** Datenblattwert ohne Rechnung. In dieser Zeit ist der Chopper gesperrt. Quellen: Q7.
[^D10]: **D10** V(FB)·(1 + 75 kOhm/10 kOhm) − I(FB)·75 kOhm. Quellen: Q8, Q21.
[^D11]: **D11** Fühlerwiderstand, bei dem V(CHOP_NTC_CMP) = V(REF)·R313/(R312 + R313) + V(OS); Leckstrom von D416 fließt über R421. Temperatur = Platinentemperatur an D416; 0 Ohm heißt: selbst ein kurzgeschlossener Fühler löst nicht aus. Leckstrom typisch nach Bild 2 (10 V: 0,7 µA bei 25 °C, 35 µA bei 85 °C), abzüglich untere Diode; ×0,5…1,25 angenommen. Quellen: Q5, Q6, Q25, A.
[^D12]: **D12** Vishay-Gleichung T(R/R25) für D11 ohne Leckstrom. Fühler NTCLE100E3103GB0 (2 %, B ±0,75 %). Quellen: Q5, Q6, Q19.
[^D13]: **D13** Vishay-Gleichung T(R/R25) für D11 mit Leckstrom. 999 = löst nie aus. Quellen: Q5, Q6, Q19, Q25, A.
[^D14]: **D14** V/(V(REF) − V)·R311 mit V = V(REF)·R315/(R314 + R315). Abstand zur Referenz nur 24,8 mV; ohne Fühler zieht R311 auf 2,5 V. Quellen: Q5, Q6.
[^D15]: **D15** V(REF) + (2·I(B) + I(Leck))·(R311 + R421) − V(REF)·R315/(R314 + R315) − V(OS). Muss > 0 sein. Quellen: Q5, Q6.
[^D16]: **D16** 43 V/4,1 Ohm ±5 %. Toleranz der noch nicht gewählten Widerstände ±5 % angenommen. Quellen: A.
[^D17]: **D17** Datenblattwert ohne Rechnung. Ausschaltschwelle 3,45/3,9/4,35 V. Quellen: Q9.
[^D18]: **D18** Rampe bis rund 12 V + Anlauf der Referenz + D09. Rampe bis rund 12 V, Referenz 0,2 ms je µF an 2,2 µF, U36. Quellen: Q5, Q7, Q8, A.
[^D19]: **D19** Layoutmodell B13: 62 mV Plusleiter + 73 mV Rückleiter. Nachgetragen nach dem Abgleich: wirksame Hysterese an den Klemmen rund 0,46 V statt 0,60 V; Höchstwert bei warmem Kupfer (×1,26). Quellen: Q36.
[^D20]: **D20** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: darunter ist der Ausgang nicht definiert; beim Hochlauf der Referenz ist ein Fehlimpuls auf CHOP_FAULT_N möglich (bekannt: U03-01); nicht möglich: Kleinstwert, typischer Wert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q7.
[^E01]: **E01** V(ADJ)·(1 + R202/R203) + I(ADJ)·R202 mit 1,20/1,22/1,24 V (Temperatur 1,18…1,26 V). Lastregelung < 10 mV bei µA-Last. Quellen: Q10, Q21.
[^E02]: **E02** Datenblattwert ohne Rechnung. Grenzen −40…85 °C. Quellen: Q13.
[^E03]: **E03** Datenblattwert ohne Rechnung. Quellen: Q13.
[^E04]: **E04** 5 V·(1 ± 2 %)·(1 ± 0,03 %/K·ΔT). ±2 % einschließlich Einstellung und Last, ±0,03 %/K; ohne Spannungsfall auf dem Rückkabel. Quellen: Q28.
[^E05]: **E05** Datenblattwert ohne Rechnung. Typischer Wert = Messwert im Prüfbericht des Herstellers. Quellen: Q28.
[^E06]: **E06** Datenblattwert ohne Rechnung. Aus ≤ 17 V, ein ≥ 18 V. Quellen: Q28.
[^E07]: **E07** 3,3 V·(1 ± 1,5 %)·(1 ± 0,005 %/K·ΔT) − Last- und Leitungsregelung (bis 40 mV). ±1,5 % gilt bei 25 °C; Drift ±0,3 % bei 85 °C aus Bild 6-6 angenommen; Last- und Leitungsregelung bis 40 mV. Quellen: Q15, A.
[^E08]: **E08** Datenblattwert ohne Rechnung. Löst Reset aus und setzt nach dem Start den Haupt-Fehlerspeicher. Quellen: Q13.
[^E09]: **E09** E07 − E08 − Hysterese (0/31/50 mV). Hysterese max 50 mV angenommen (nur typisch 31 mV genannt). Quellen: Q13, Q15, A.
[^E10]: **E10** Datenblattwert ohne Rechnung. Quellen: Q13.
[^E11]: **E11** Datenblattwert ohne Rechnung. Nur typisch; nicht möglich: Kleinstwert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q13.
[^E12]: **E12** Datenblattwert ohne Rechnung. CWD offen, SET1 = 1. Quellen: Q14.
[^E13]: **E13** Datenblattwert ohne Rechnung. Löscht das Freigabe-Latch U27. Quellen: Q14.
[^E14]: **E14** Datenblattwert ohne Rechnung. Quellen: Q31.
[^E15]: **E15** Datenblattwert ohne Rechnung. Typischer Wert = Mitte (nicht genannt). Quellen: Q31.
[^E16]: **E16** Datenblattwert ohne Rechnung. Typischer Wert = Mitte (nicht genannt). Quellen: Q31.
[^E17]: **E17** V(UVL) fallend 2,2/2,3/2,5 V + Hysterese 0,05/0,4/0,7 V. Nachgetragen nach dem Abgleich: beide Höchstwerte zusammen 3,2 V, E01 liegt im ungünstigsten Fall darunter (bekannt: S04-02, S01-03). Quellen: Q11.
[^E18]: **E18** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: Voreinstellung von ESP-IDF, übernommen aus T03; Grenzen nennt das Datenblatt nicht; U26 löst vorher aus (E08); nicht möglich: Kleinstwert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: A.
[^E19]: **E19** 0,75·E07. Nachgetragen nach dem Abgleich: sicher low unter 0,25·V3V3 (0,80…0,84 V). Quellen: Q15, Q17.
[^E20]: **E20** V(AON)·R259/(R215 + R259) − (I(U53) + I(U1))·(R215‖R259) − I(ESP32)·(R410 + R215‖R259). Nachgetragen nach dem Abgleich: typische Leckströme angenommen; kleinste Reserve gegen E19 mit Temperaturgang der Teiler rund 0 mV, ohne den Höchstwert von U53 0,2 V (bekannt: B12-09, U03). Quellen: Q1, Q10, Q17, Q26, A.
[^E21]: **E21** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: bei 1 µA am Ausgang; nicht möglich: Kleinstwert, typischer Wert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q13.
[^E22]: **E22** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: bis zur Mindestversorgung bleibt WDO low; nicht möglich: Kleinstwert, typischer Wert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q14.
[^E23]: **E23** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: typischer Wert = Messwert im Prüfbericht des Herstellers (127,5 %). Quellen: Q28.
[^F01]: **F01** t(DB,ON) + 1 ms + C203·s, s = 5,33/6,41/8,33 ms/nF. Korrigiert nach dem Abgleich mit T09 und S05 (Höchstwert vorher 216 ms): garantierter Punkt 13,5 ms bei 1,5 nF liegt 27 % über der Formel. Quellen: Q11, Q24.
[^F02]: **F02** Datenblattwert ohne Rechnung. Quellen: Q11.
[^F03]: **F03** t(PD,MIN) + 1 ms + C204·s, s wie F01. Korrigiert wie F01 (vorher 4,43…8,36 s bei 25 °C); +15 % der X7R-Klasse bei Temperatur ist die äußerste Grenze; ein Druck, der vor Ablauf von F04 beginnt, zählt nicht (bekannt: T09-01). Quellen: Q11, Q24.
[^F04]: **F04** Datenblattwert ohne Rechnung. Quellen: Q11.
[^F05]: **F05** Datenblattwert ohne Rechnung. Quellen: Q11.
[^F06]: **F06** 2^21·(R208/50 kOhm)·1 µs ±2,3 % (Temperatur ±3 %). DIV 0,470·V+ = Code 7 (Fenster 0,454…0,484). Quellen: Q12, Q21.
[^F07]: **F07** −R262·C254·ln(1 − VT+/V(Versorgung)). Schwelle folgt der Versorgung; typische Schwelle = Mitte. Quellen: Q24, Q26.
[^F08]: **F08** A25 + A26 + eFuse (C17 + C16) + Anlauf 5-V-Wandler + E10 + Start des ESP32. U1 (A25+A26), eFuse (C16+C17), Wandler 120 + 85 ms (Grenzen angenommen), U26, Start des ESP32 0,25/0,5/1,5 s angenommen. Quellen: Q1, Q3, Q13, Q28, A.
[^F09]: **F09** Datenblattwert ohne Rechnung. Typischer Wert = Mitte; fallend 0,95…1,27 V. Quellen: Q26.
[^F10]: **F10** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: Pegel mit HOLD oder Startfenster 2,9…3,2 V, sonst 0 V. Quellen: Q11.
[^G01]: **G01** V3V3·R238/(R401 + R239 + R238). Quellen: Q21, Q15.
[^G02]: **G02** Datenblattwerte bei 3 V und 4,5 V, linear auf 3,3 V. Typischer Wert = Mitte. Quellen: Q26.
[^G03]: **G03** wie G02. Typischer Wert = Mitte. Quellen: Q26.
[^G04]: **G04** R238·(V3V3/VT+ − 1) − R401 − R239. Schwelle und Pegel folgen beide V3V3. Quellen: Q21, Q26.
[^G05]: **G05** V3V3/(R401 + R239 + R238). Kontaktstrom des Not-Halt-Tasters. Quellen: Q21.
[^G06]: **G06** R238·C243·ln(G01/VT−). Quellen: Q21, Q24, Q26.
[^G07]: **G07** G06 + Logik, U2 und Gate-Entladung (0,3/1,5/3 µs). Logik wenige ns, INP → PD ≤ 1 µs, Gate-Entladung. Quellen: Q2, Q21, Q24, Q26, A.
[^J01]: **J01** Datenblattwert ohne Rechnung. Werte 25 °C; +0,1 %/K (85 °C: +6 %); Klemmspannung typisch 56 V bei Nennstoßstrom; typischer Wert = Mitte. Quellen: Q32.
[^J02]: **J02** VBR·(1 + 0,1 %/K·ΔT). Quellen: Q32.
[^J03]: **J03** VBR·(1 + 0,1 %/K·ΔT). Klemmspannung höchstens 69,4 V bei 21,7 A. Quellen: Q32.
[^J04]: **J04** V(Z)·(1 + 0,08 %/K·ΔT). V(BST–SRC) höchstens 13,0 V, also knapp darunter; Temperaturgang +0,08 %/K angenommen. Quellen: Q32, A.
[^J05]: **J05** Datenblattwert ohne Rechnung. Maximum nicht genannt; nicht möglich: Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q10.
[^J06]: **J06** Datenblattwert ohne Rechnung. Quellen: Q8.
[^J07]: **J07** Datenblattwert ohne Rechnung. Nur Minimum genannt; thermische Abschaltung typisch 165 °C; nicht möglich: typischer Wert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q15.
[^J08]: **J08** Datenblattwert ohne Rechnung. Pegel aus U54: 0 V / 3,2…3,35 V. Quellen: Q2.
[^H01]: **H01** (V·Teiler + e)·23 − V bei 31 V, e = ±50 mV (25 °C), Teiler R250…R253 je ±1 %. Teiler 1 % und ADC ±50 mV (Espressif, 25 °C); 0–60 °C ±60 mV und 85 °C ±75 mV angenommen (nicht genannt). Quellen: Q17, Q21, Q29.
[^H02]: **H02** wie H01 bei 36 V. Teiler 1 % und ADC ±50 mV (Espressif, 25 °C); 0–60 °C ±60 mV und 85 °C ±75 mV angenommen (nicht genannt). Quellen: Q17, Q21, Q29.
[^H03]: **H03** wie H01 bei 43 V. Teiler 1 % und ADC ±50 mV (Espressif, 25 °C); 0–60 °C ±60 mV und 85 °C ±75 mV angenommen (nicht genannt). Quellen: Q17, Q21, Q29.
[^H04]: **H04** wie H01 bei 45 V. Teiler 1 % und ADC ±50 mV (Espressif, 25 °C); 0–60 °C ±60 mV und 85 °C ±75 mV angenommen (nicht genannt). Quellen: Q17, Q21, Q29.
[^H05]: **H05** wie H02 nach Einpunktabgleich bei 33…42 V gegen INA228, Rest: Nichtlinearität ±2 × 10 mV, Drift. Abgleich bei 33…42 V und 25 °C gegen INA228; Nichtlinearität ±10 mV, ADC-Drift ±10 mV (0–60 °C), ±25 mV (85 °C) angenommen; Ziel FW-34: ±0,2 V bei 45 V. Quellen: Q16, Q17, Q21, Q29, A.
[^H06]: **H06** wie H05 bei 45 V. Abgleich bei 33…42 V und 25 °C gegen INA228; Nichtlinearität ±10 mV, ADC-Drift ±10 mV (0–60 °C), ±25 mV (85 °C) angenommen; Ziel FW-34: ±0,2 V bei 45 V. Quellen: Q16, Q17, Q21, Q29, A.
[^H07]: **H07** 2900 mV·23. Nennwert; nicht möglich: Kleinstwert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q17.
[^H08]: **H08** (R250 + R251)‖R252‖R253·100 nF. Quellen: Q21, Q24.
[^H09]: **H09** (I·k + V(OS)-Anteil + e)/10,465 mV/A − I bei 12 A. ±50 mV am ADC sind ±4,8 A. Quellen: Q2, Q17, Q20, Q21, Q29.
[^H10]: **H10** wie H09 bei 45 A. ±50 mV am ADC sind ±4,8 A. Quellen: Q2, Q17, Q20, Q21, Q29.
[^H11]: **H11** wie H09 bei 60 A. ±50 mV am ADC sind ±4,8 A. Quellen: Q2, Q17, Q20, Q21, Q29.
[^H12]: **H12** wie H09 ohne Nullpunktfehler, Rest ±2 × 10 mV und Drift. Imon_offset_mv bei 0 A bestimmt (nur von Hand möglich, kein Abgleichbefehl). Quellen: Q2, Q17, Q20, Q29, A.
[^H13]: **H13** 5,5 V/33,5 mV/A. 5,5 V / 33,5 mV/A; am ADC 1,72 V; nicht möglich: Kleinstwert, Höchstwert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q2.
[^H14]: **H14** Anzeige(R(NTC)) − T bei 25 °C mit B = 3380 K und 3300 mV fest. Temperaturspalte = Temperatur von ESP32 und Teiler; Firmware rechnet mit B = 3380 und 3300 mV fest. Quellen: Q17, Q18, Q21, Q29.
[^H15]: **H15** wie H14 bei 60 °C. Temperaturspalte = Temperatur von ESP32 und Teiler; Firmware rechnet mit B = 3380 und 3300 mV fest. Quellen: Q17, Q18, Q21, Q29.
[^H16]: **H16** wie H14 bei 70 °C. Temperaturspalte = Temperatur von ESP32 und Teiler; Firmware rechnet mit B = 3380 und 3300 mV fest. Quellen: Q17, Q18, Q21, Q29.
[^H17]: **H17** wie H14 bei 80 °C. Temperaturspalte = Temperatur von ESP32 und Teiler; Firmware rechnet mit B = 3380 und 3300 mV fest. Quellen: Q17, Q18, Q21, Q29.
[^H18]: **H18** (I·RSH1·(1 + G) + V(OS))/0,5 mOhm − I bei 50 A. Shunt_main_uohm wird in der Firmware nicht verwendet, der Shuntfehler ist also nicht abgleichbar. Quellen: Q16, Q20, Q29.
[^H19]: **H19** V(OS)/0,5 mOhm. Auflösung 0,625 mA. Quellen: Q16.
[^H20]: **H20** V·G + V(OS) bei 33 V. R225 10 Ohm gegen 1 MOhm vernachlässigbar. Quellen: Q16.
[^H21]: **H21** ±163,84 mV/0,5 mOhm. ADCRANGE 0; Spannung 0…85 V. Quellen: Q16.
[^H22]: **H22** 3 Kanäle × 540 µs × 4 Mittelungen. Takt ±1 %; Mittel über den Satz. Quellen: Q16.
[^H23]: **H23** wahre Temperatur nach Vishay bei dem Widerstand, den die Firmware mit B = 3380 K als 100 °C liest. Firmware rechnet mit B = 3380 K, der Fühler hat 3977 K. Quellen: Q17, Q19, Q29.
[^H24]: **H24** Anzeige mit B = 3380 K bei wahren 85 °C. Quellen: Q17, Q19, Q29.
[^H25]: **H25** (V(OE) + e)/132 mV/A. Quellen: Q17, Q30.
[^H26]: **H26** Layoutmodell B13: 9 mV zwischen R61 und LOGIC_GND bei 50 A. Nachgetragen nach dem Abgleich: stromproportional (+1,8 %, warm +2,3 %), mit imon_uv_per_a abgleichbar. Quellen: Q36.
[^H27]: **H27** übernommen: Rohwert 4095 über alle 256 eFuse-Kalibrierwerte. Nachgetragen nach dem Abgleich: übernommen aus B20-01, B11-02 und ZP10 (ESP-IDF-Kalibrierung für alle 256 eFuse-Werte): die Grenze wird nie erreicht, ein offener Fühler nicht erkannt; typischer Wert hängt vom Baustein ab; nicht möglich: typischer Wert im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung. Quellen: Q29, A.
[^H28]: **H28** Umrechnung mit B = 3380 K, 10 kOhm und 3300 mV. Nachgetragen nach dem Abgleich: typischer Wert = Nennpunkt; kälter als −19 °C liegt außerhalb des genannten ADC-Bereichs. Quellen: Q17, Q29.
[^I01]: **I01** (33,5 V − V(OS))/(1 + G). Quellen: Q16, Q29.
[^I02]: **I02** I01 − 40 A·80 mOhm + 40 A·R(wahr), R(wahr) = 29/56,5/121,6 mOhm (ab 25 °C), 40/88/238 mOhm (0 °C). Innenwiderstand nach W02 für einen neuen Akku, gealtert bei 0 °C bis 452 mOhm; die Firmware rechnet mit 80 mOhm. Quellen: Q16, Q29, Q38.
[^I03]: **I03** (33,0 V − V(OS))/(1 + G). Quellen: Q16, Q29.
[^I04]: **I04** wie I02 mit 33,0 V. Innenwiderstand nach W02 für einen neuen Akku, gealtert bei 0 °C bis 452 mOhm; die Firmware rechnet mit 80 mOhm. Quellen: Q16, Q29, Q38.
[^I05]: **I05** (31,5 V − V(OS))/(1 + G). Quellen: Q16, Q29.
[^I06]: **I06** wie I02 mit 31,5 V. Innenwiderstand nach W02 für einen neuen Akku, gealtert bei 0 °C bis 452 mOhm; die Firmware rechnet mit 80 mOhm. Quellen: Q16, Q29, Q38.
[^I07]: **I07** (31,0 V − V(OS))/(1 + G). Quellen: Q16, Q29.
[^I08]: **I08** I07 + 40 A·R(wahr). Lastsprung, Widerstand für Millisekunden; nach Sekunden wie I02 rund 0,4 V höher. Sofortstopp (Arme fallen) bei Last vor der Warnstufe 33,5 V. Quellen: Q16, Q29, Q38.
[^I09]: **I09** kleinster Wert aus (43,5/23 − e)/Teiler von Systembus und Motion-Bus. Die Firmware nimmt den höchsten der drei Messwerte. Quellen: Q17, Q21, Q29.
[^I10]: **I10** wie I09 nach Einpunktabgleich (H05). Ein Kanal. Quellen: Q16, Q17, Q21, Q29, A.
[^I11]: **I11** wie I09 mit 45,0 V. Die Firmware nimmt den höchsten der drei Messwerte. Quellen: Q17, Q21, Q29.
[^I12]: **I12** wie I10 mit 45,0 V. Ein Kanal. Quellen: Q16, Q17, Q21, Q29, A.
[^I13]: **I13** (45 A·0,5 mOhm − V(OS))/(RSH1·(1 + G)). Quellen: Q16, Q20, Q29.
[^I14]: **I14** wie I13 mit 50 A. Quellen: Q16, Q20, Q29.
[^I15]: **I15** (12 A·10,465 mV/A − e)/k − V(OS)/RSH2. Quellen: Q2, Q17, Q20, Q29.
[^I16]: **I16** wie I15 mit Rest aus H12. Quellen: Q2, Q17, Q20, Q29, A.
[^I17]: **I17** wahre NTC-Temperatur bei Anzeige 60 °C (Umkehrung von H14). Wärmste Stelle bis 24 K darüber (Entwurfsangabe). Quellen: Q17, Q18, Q21, Q29.
[^I18]: **I18** wie I17 bei 70 °C. Wärmste Stelle bis 24 K darüber (Entwurfsangabe). Quellen: Q17, Q18, Q21, Q29.
[^I19]: **I19** wie I17 bei 80 °C. Wärmste Stelle bis 24 K darüber (Entwurfsangabe). Quellen: Q17, Q18, Q21, Q29.
[^I20]: **I20** gleich H23. Gleich H23. Quellen: Q17, Q19, Q29.
[^I21]: **I21** 36 V − ((36 V·(1 + G) + V(OS) − 3 V)/23 − e)/Teiler. Diode in Q9/Q10 rund 0,5…0,8 V. Quellen: Q16, Q17, Q21, Q29.
[^I22]: **I22** (0,3 A·132 mV/A − V(OE) − e)/(132 mV/A·s). Negativ = Zustand „Laden“ ohne Ladestrom; dann lehnt die Firmware auch CALIBRATE_HALL_ZERO ab. Quellen: Q17, Q29, Q30.
[^I23]: **I23** (V − 1650 mV)/132 mV/A. ADC nur bis 2900 mV genannt (9,5 A); Leitung ab: 0 V. Quellen: Q17, Q29, Q30.
[^I24]: **I24** (40,8 V − V(OS))/(1 + G). Quellen: Q16, Q29.
[^I25]: **I25** wie I02 mit 40,8 V. Nachgetragen nach dem Abgleich: ist der wirkliche Innenwiderstand kleiner als 80 mOhm, gilt der Akku unter Last zu früh als voll (bekannt: U04-07). Quellen: Q16, Q29, Q38.
[^I30]: **I30** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Messsatz 6,5 ms, Auslesen alle 10 ms; dazu I59/I60 (Protokoll vor der Ausgabe). Höchstwert berichtigt (vorher 53 ms, Raster doppelt gezählt). Quellen: Q16, Q29.
[^I31]: **I31** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Schaltet schon bei der ersten Abtastung über der Schwelle; dazu I59/I60 (Protokoll vor der Ausgabe). Quellen: Q17, Q29.
[^I32]: **I32** nächste Abtastung (0…10 ms) + ADC. Dazu I59/I60 (Protokoll vor der Ausgabe). Quellen: Q17, Q29.
[^I33]: **I33** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Quellen: Q16, Q29.
[^I34]: **I34** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Jede Abtastung unter 50 A beginnt die Frist neu (bekannt: B06X-01); dazu I59/I60 (Protokoll vor der Ausgabe). Quellen: Q16, Q29.
[^I35]: **I35** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Quellen: Q16, Q29.
[^I36]: **I36** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Quellen: Q16, Q29.
[^I37]: **I37** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Quellen: Q16, Q29.
[^I38]: **I38** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Rückfall 5 K tiefer (t_hysteresis_dc). Quellen: Q29.
[^I39]: **I39** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Quellen: Q29.
[^I40]: **I40** erste Abtastung mit mehr als 500 ms seit dem letzten Rahmen. Ab dem letzten empfangenen Rahmen; ab dem Ausfall (Rahmen alle 100 ms) 0,40…0,51 s. Quellen: Q29.
[^I41]: **I41** nächste Abtastung (0…10 ms) + Rechenzeit. Ohne Entprellung; Impulse unter 10 ms werden oft verpasst (bekannt: B05-02, B07X-02). Quellen: Q29.
[^I42]: **I42** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Zählt ab pmu_app_init, nicht ab Einschalten der 3,3 V. Quellen: Q29.
[^I43]: **I43** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Quellen: Q29.
[^I44]: **I44** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Beim Hochlauf ab Bus oben; im Betrieb als Filter (dann 290…312 ms). Quellen: Q29.
[^I45]: **I45** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Quellen: Q29.
[^I46]: **I46** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Quellen: Q29.
[^I47]: **I47** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Quellen: Q29.
[^I48]: **I48** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Quellen: Q29.
[^I49]: **I49** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Wiederholversuch der INA228-Einrichtung ebenfalls nach 1000 ms (bekannt: T05-03). Quellen: Q29.
[^I50]: **I50** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Quellen: Q29.
[^I51]: **I51** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Quellen: Q29.
[^I52]: **I52** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Quellen: Q29.
[^I53]: **I53** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Quellen: Q29.
[^I54]: **I54** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Quellen: Q29.
[^I55]: **I55** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Quellen: Q29.
[^I56]: **I56** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Meldet nur; kein Neustart ohne CONFIG_ESP_TASK_WDT_PANIC. Quellen: Q29.
[^I57]: **I57** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Quellen: Q29.
[^I58]: **I58** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Quellen: Q29.
[^I59]: **I59** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: 0,8/5 ms je Seite laut Modul; kürzester Wert angenommen; ein Stopp schreibt 1 bis 4 Einträge. Quellen: Q35, A.
[^I60]: **I60** Datenblattwert ohne Rechnung. Nachgetragen nach dem Abgleich: 70/500 ms laut Modul (nicht 45 ms wie im README); kürzester Wert angenommen; bekannt: B08-02. Quellen: Q35, A.
[^I61]: **I61** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Nachgetragen nach dem Abgleich. Quellen: Q29.
[^I62]: **I62** Frist über pmu_delay_update: d − 10 ms (erste auffällige Abtastung) bis d, dazu 0…10 ms bis zur nächsten Abtastung, Laufzeit der Messung und höchstens ein verpasster Schritt. Nachgetragen nach dem Abgleich. Quellen: Q29.
[^I63]: **I63** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Nachgetragen nach dem Abgleich. Quellen: Q29.
[^I64]: **I64** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Nachgetragen nach dem Abgleich. Quellen: Q29.
[^I65]: **I65** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Nachgetragen nach dem Abgleich. Quellen: Q29.
[^I66]: **I66** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Nachgetragen nach dem Abgleich: Vergleich ist „> 1000 ms“. Quellen: Q29.
[^I67]: **I67** Frist ab dem Schritt, in dem der Zustand begann: d bis d + 10 ms (ms-Rundung). Nachgetragen nach dem Abgleich. Quellen: Q29.
[^I68]: **I68** entfällt. Nachgetragen nach dem Abgleich: nicht möglich: Startwert 0 = abgeschaltet. Quellen: Q29.
[^I69]: **I69** entfällt. Nachgetragen nach dem Abgleich: nicht möglich: battery_capacity_mah hat den Startwert 0 (unbekannt), die Stufe ist dann ohne Wirkung; Zählfehler je Tag 0,08 Ah aus H19 und ±1,1…1,8 % aus H18. Quellen: Q29.
[^I70]: **I70** wie I13 mit 5 A. Nachgetragen nach dem Abgleich: der Akkustrom ist beim Bremsen 0 A, die Grenze schützt dann nicht (bekannt: U06-01). Quellen: Q16, Q20, Q29.

## 8. Quellen

- **Q1:** TI LM74930-Q1, SNOSDF6, Okt. 2023, S. 5–9 (Kennwerte), S. 11/12 (Bild 6-8 bis 6-18), S. 17–22, 26
- **Q2:** TI TPS4811-Q1, SLUSEE5E, Apr. 2026, S. 8–10, 11/12, 20–27
- **Q3:** TI TPS2663, SLVSE94G, Juni 2024, S. 5–9 (UVLO/OVP S. 6, Strom und SHDN S. 7, Zeiten S. 8/9), 17–28
- **Q4:** TI TLV3011B, SBOS300C, Apr. 2023, S. 8–10
- **Q5:** TI REF5025 (REF50), SBOS410O, Okt. 2025, S. 7/8 (High Grade)
- **Q6:** TI LM339B, SLCS006Z, Mai 2025, S. 7, 12
- **Q7:** TI TPS3808, SBVS050N, Aug. 2026, S. 3, 6/7
- **Q8:** TI TPS7A4001, SBVS162B, Juli 2015, S. 5
- **Q9:** TI UCC27511, SLUSAW9F, Nov. 2014, S. 9
- **Q10:** ADI LT3014B, Rev. B, S. 4
- **Q11:** ADI LTC2954, Rev. B (2954fb), S. 3 (Kennwerte), 5 (Kennlinien), 9 (Formel)
- **Q12:** ADI LTC6993-1, Rev. F, S. 3, 12/13
- **Q13:** TI TPS3839, SBVS193D, Juli 2015, S. 7/8
- **Q14:** TI TPS3431, SNVSB66A, Okt. 2021, S. 5/6
- **Q15:** TI TLV1117LV, SBVS160C, Jan. 2023, S. 5/6
- **Q16:** TI INA228, SLYS021A, Mai 2022, S. 5/6
- **Q17:** Espressif ESP32-S3, Datenblatt, Tab. 5-5/5-6 (S. 66)
- **Q18:** Murata NCP18XH103F03RB, R/T-Tabelle (10 kOhm ±1 %, B25/50 3380 K ±1 %)
- **Q19:** Vishay NTCLE100E3, 29049, 07.05.2025, S. 2 und Koeffizienten Mat A (3977 K ±0,75 %)
- **Q20:** Bourns CSS4J-4026R-L500F: ±1 %, ±100 ppm/K
- **Q21:** Yageo RT0805BRD07 (0,1 %, 25 ppm/K), RC0805FR-07 (1 %, 100 ppm/K); Vishay TNPW0805…BEEA (0,1 %, 25 ppm/K)
- **Q22:** TDK B32524R0336K000 (33 µF ±10 %), B32522C0106J000 (10 µF ±5 %); TDK Film General Technical Information Okt. 2025, S. 3, 10, 13 (PET +600 ppm/K, Drift 3 %)
- **Q23:** TDK C2012X5R0J476M125AC und C2012X5R1E156M125AC: ±20 %, X5R ±15 %, DC-Bias-Kurven der Produktseite
- **Q24:** Murata GRM21BR71C105KA01L (1 µF ±10 %, X7R), GRM21BR71C104KA01L (100 nF ±10 %, X7R), GRM21B5C1H223JA01L (22 nF ±5 %, C0G)
- **Q25:** Nexperia BAT54S, 01.07.2022, S. 3 (Tab. 7, Bild 2)
- **Q26:** TI SN74LVC1G17, SCES351Y, S. 6; SN74LVC1G14, SCES218AA, S. 7 (zwischen 3 V und 4,5 V linear)
- **Q27:** Nexperia PSMN1R0-100ASF (20.10.2025) S. 6–8, PSMN1R4-100ASE
- **Q28:** Mean Well DDR-30-SPEC 2026-03-31 (DDR-30L-5) und Prüfbericht DDR-30L-5 (Schutzfunktionen)
- **Q29:** Firmware firmware/pmu-esp32 (board.c, monitor.c, measure.c, motion.c, app.c), contracts/hardware/pmu-parameters.yaml
- **Q30:** Allegro ACS71240KEXBLT-010B3 (Pololu 5240)
- **Q31:** TI TPS22943, SLVS832D, S. 4; TI TCAN1042HGV-Q1, SLLSES9D, S. 9–12
- **Q32:** Vishay VOS618A; Bourns PTVS1-043C-H; Littelfuse/Vishay SMCJ43A
- **Q33:** KEMET C1206C105K3RACTU, C1206C475K3RACTU, C1206C473J1GACTU, C0805C223J5GACTU
- **Q34:** Murata GRM21BR60J226ME39: Isolationswiderstand ≥ 50 Ohm·F bei Nennspannung; GCM21BR72A104KA37: 500 Ohm·F bei 25 °C, 10 Ohm·F bei 125 °C (Faktor 50 auf 100 K)
- **Q35:** Espressif ESP32-S3-WROOM-1, Moduldatenblatt, Tab. 6-8 (Flash: Seite 0,8 ms typ., 5 ms max.; Sektor 4 KB 70 ms typ., 500 ms max.); gleich ESP32-S3 v2.2, Tab. 5-11 (S. 68)
- **Q36:** Layoutmodell B13 (ergebnisse/B13.json, rechnungen/B13_masseversatz.txt), bestätigt in gegenpruefung/B13.json; hier übernommen, nicht selbst gerechnet
- **Q37:** Stromaufteilung B04 (rechnungen/B04_stromaufteilung.txt): V(A)–V(C) 0,303 mOhm bei 25 °C, davon 0,26 mOhm Q4–Q6; Kupferanteil übernommen
- **Q38:** Verbindliche Randbedingungen W02 (stand/randbedingungen.md, Fassung 1): Widerstand der Akkuseite an J1/J2 für Sekunden (R_QUELLE_S) und für Millisekunden (R_QUELLE_MS), neuer Akku
- **A:** benannte Annahme (kein Datenblattwert)

Skripte: `rechnungen/U07_schwellen.py`, `U07_mess.py`, `U07_kern.py`, `U07_staffelung.py`, `U07_gegenwerte.py`, `U07_bilder.py`, `U07_widersprueche.py`, `U07_md.py`. Zahlenreihen: `U07_schwellen.csv`.
