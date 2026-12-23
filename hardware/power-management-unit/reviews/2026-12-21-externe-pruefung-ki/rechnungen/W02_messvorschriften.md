# W02: Messvorschriften für die äußeren Größen, vor der Bestellung

Zweck: Die Befunde aus Runde 1 bis 4 beruhen auf angenommenen Werten für Akku, Leitungen und Wandler. Diese Vorschriften liefern die wirklichen Werte mit Mitteln einer Einzelperson. Die Häufigkeiten gelten für gleichmäßig gestreute Annahmen (Dreiecksverteilung zwischen min, typ und max), nicht für den Betrieb. Die Grenzen „unter x" und „über y" stammen aus einem Rechengerüst (`W02_geruest.py`, `W02_langsam.py`); x ist der Kippwert mit ungünstigen, y der mit typischen Bausteinen, soweit nicht anders angegeben. Die Formeln sind mit gerechneten Messkurven erprobt (`W02_messformeln.txt`).

Die Platine wird für M1 bis M5 nicht gebraucht. Keine Messung betreibt einen Antrieb.

## Allgemeine Regeln

- Der Akku liefert im Kurzschluss gerechnet 300 bis 1700 A. Gefahr ist der Lichtbogen, nicht der elektrische Schlag. Schmuck ablegen, Schutzbrille tragen, Werkzeug isolieren, immer nur einen Kabelschuh freilegen, zuerst Minus trennen, zuletzt Minus anschließen.
- Zwischen Akku und Messaufbau gehört eine Sicherung, die Gleichspannung über 60 V und einige Kiloampere sicher trennt, zum Beispiel eine Solarsicherung 10 x 38 mm, 1000 V DC, 15 oder 20 A im isolierten Halter. Die 60-A-Akkusicherung bleibt zusätzlich im Kabel, wenn sie schon gewählt ist. Ohne diese Sicherung nicht messen.
- Nur bei 40 bis 80 % Ladung, Akku 20 bis 25 °C, höchstens ein Puls je 5 s. Bei Geruch, Wärme am Akku oder unerwarteter Spannung abbrechen, den Akku trennen und, solange das gefahrlos geht, ins Freie stellen.
- Tastkopfmasse nur an Akku-Minus. Ist das Oszilloskop geerdet, darf der Akku nirgends sonst geerdet sein, auch nicht über ein USB-Kabel zum Rechner.
- Jeden Messwert mit Datum, Akkutemperatur, Ladung und Bild des Aufbaus festhalten.

## M1 Akkuschleife: Induktivität und schneller Widerstand (L_QUELLE, R_QUELLE_US)

Entscheidet über T04-01, T04-02, B16X-02, B06-04, B05-05 und S02-01.

**Geräte:** Oszilloskop ab 20 MHz mit zwei Tastköpfen 10:1; Folienkondensator 4,7 µF/100 V (MKS oder MKP), Kapazität mit LCR-Meter auf 2 % gemessen; MOSFET 100 V, höchstens 10 mΩ, mit Gate-Treiber oder Funktionsgenerator (10 V, 50 Ω); die beiden für den Chopper vorgesehenen Bremswiderstände 8,2 Ω/100 W oder gleiche Drahtwiderstände parallel (4,1 Ω, rund 10 A); Schottky-Diode 100 V/10 A als Freilauf über den Widerständen; Strommesswiderstand 10 mΩ/1 %.

**Aufbau:** Endgültige Akkuleitung mit Sicherungshalter so verlegen wie im Roboter. Die beiden Kabelschuhe für J1 und J2 auf eine isolierte Platte schrauben, mit 62 mm Mittenabstand wie J1 und J2 auf der Platine. Den Folienkondensator mit Beinen unter 10 mm direkt darüber. Dahinter Widerstände mit Freilaufdiode, MOSFET und Messwiderstand gegen Minus.

**Ablauf:** 5 ms lang rund 10 A ziehen, dann den MOSFET in höchstens 0,5 µs abschalten. Spannung an den Kabelschuhen mit 2 µs je Teilung aufzeichnen. Sie schwingt um die Leerlaufspannung.

**Energiegrenze:** 5 ms x 420 W = 2 J im Widerstand, 0,05 mJ in der Schwingung; Spitze höchstens 8 V über der Akkuspannung, also unter 50 V.

**Rechenweg:** Periodendauer T aus drei Schwingungen. L = T²/(4π²·C); mit genau 4,7 µF gilt L in µH = (T in µs)² / 185,5. Beispiele: 8,6 µs = 0,40 µH; 11,8 µs = 0,75 µH; 13,3 µs = 0,955 µH; 20,3 µs = 2,22 µH. Widerstand aus zwei aufeinanderfolgenden Spitzen U1, U2 über der Ruhespannung: R = 2·L·ln(U1/U2)/T minus Serienwiderstand des Kondensators (rund 8 mΩ). Unsicherheit rund 5 % bei L, 15 % bei R. Die zusätzliche Messsicherung mit Halter erhöht L um grob 0,05 bis 0,1 µH und R um 5 bis 15 mΩ: Diesen Anteil ohne Akku mit dem LCR-Meter bei 100 kHz bestimmen (Halter mit Sicherung und kurzen Anschlüssen) und abziehen.

| Größe | unter x: Befund entfällt | über y: Abhilfe nötig | dazwischen |
|---|---|---|---|
| L für T04-01 (Akkueingang unter −1 V beim Stopp) | unter 0,40 µH: höchstens 1 % der Stopps aus 45 und 60 A, 4 % aus 80 A (Gegenprobe mit dem Modell von T04: 0/0/1 %) | über 0,75 µH: 12 % (45 A), 30 % (60 A) und 34 % (80 A) der Stopps (Gegenprobe: 3/6/11 %, bei 0,955 µH 8/15/20 %) | Abhilfe vorsehen, sie kostet wenige Bauteile |
| L für T04-02 und B16X-02 (eFuses trennen beim Stopp) | unter 0,56 µH: 0 % (45 A), 2 % (60 A), 10 % (80 A) | über 0,95 µH: 3 % (45 A), 22 % (60 A), 42 % (80 A) | Eingangskapazität des PC-Wandlers prüfen: 220 µF überbrücken 6 ms bis rund 23 W, 470 µF bis rund 49 W |

Umgekehrt für B06-04 und B05-05 (Hauptschalter löst beim Kurzschluss an J3 mit aus): Über 2,6 µH oder über 270 mΩ entfällt der Befund auch mit ungünstigen Bausteinen; unter 1,24 µH und unter 94 mΩ ist das Mitauslösen schon typisch möglich. Für S02-01 (Abrutschen an TP7): Unter 20 mΩ trennt der Hauptschalter auch mit ungünstiger Schwelle, über 36 mΩ typisch nicht mehr, über 60 mΩ nie.

Kürzen hilft: Hin- und Rückleiter gemeinsam geführt ergeben 0,55 µH je Meter Strecke, mit 10 cm Abstand 1,4 µH je Meter. Der Akku allein wird mit 0,17 bis 0,70 µH angenommen; liegt er über 0,4 µH, ist x auch mit dem kürzesten Kabel nicht erreichbar.

## M2 Akkuwiderstand unter Last (R_QUELLE_MS, R_QUELLE_S)

Entscheidet über den Parameter 0x0109, B06-02, B09-07, B04X-02, U05-01; prüft B05-01/B06-01.

**Geräte:** Aufbau wie M1, Oszilloskop mit einstellbarem Gleichspannungsversatz oder hoher Auflösung (12 bit durch Mittelung); zum Vergleich ein Vierleiter-Messgerät für Akkus mit 1 kHz und mindestens 60 V Messbereich.

**Ablauf:** Zuerst 1-kHz-Wert an den Kabelschuhen ablesen. Dann einen Puls von 1,0 s mit 10 A; Spannung an den Kabelschuhen unmittelbar vorher (U0), nach 10 ms und nach 1 s ablesen, dazu den Strom. Wiederholen bei 20 % Ladung und, falls ein unbeheizter Raum da ist, bei 0 bis 10 °C Akkutemperatur (nicht laden unter 5 °C).

**Energiegrenze:** 1 s x 420 W = 420 J in 200 W Widerstandsleistung auf Blech; höchstens drei Pulse je Minute.

**Rechenweg:** R(10 ms) = (U0 − U10ms)/I, R(1 s) = (U0 − U1s)/I. Erwartet neu bei 25 °C: 25 bis 102 mΩ (typisch 46), also 0,25 bis 1,0 V Einbruch. Das ergibt den Anfangswert; für das Lebensende mit 1,35, für 0 °C mit 1,5 malnehmen.

| Größe | Entscheidung |
|---|---|
| Parameter 0x0109 | Auf R(1 s) setzen. Der Startwert 80 mΩ lässt die Ruhespannung bei wirklichen 56 mΩ (typischer neuer Akku, 1 s) und 45 A um 1,1 V zu hoch erscheinen. |
| B06-02 | Der Befund entfiele erst, wenn der eingestellte Widerstand unter 11 mΩ läge (0,5 V bei 45 A); das ist nicht erreichbar. Abhilfe nötig, unabhängig vom Messwert. Über 44 mΩ liegt der Sofort-Stopp bei 45 A sogar vor Stufe 2. |
| B09-07 | R(10 ms) unter 72 mΩ: entfällt bis 60 A. Über 96 mΩ: schon bei 45 A und 31,5 V Ruhespannung kann PGTH/SHDN der eFuses ansprechen, Abhilfe nötig. |
| B04X-02 | Unter 79 mΩ schaltet der Chopper bei defekter Rückstromsperre und vollem Akku nie ein; über 153 mΩ immer. Die Abhilfe (negativen Akkustrom melden) ist in beiden Fällen nötig. |
| B05-01, B06-01 | Erst über 200 mΩ bleibt die Sperrschicht typisch unter 175 °C, über 390 mΩ auch mit ungünstigen Transistoren. Ein neuer Akku liegt höchstens bei 102 mΩ. Abhilfe nötig, die Messung kann den Befund nicht aufheben. |

## M3 PC-Wandler: Eingangskapazität, Serienwiderstand, Drossel, Einschaltschwelle, Anlaufleistung

Entscheidet über B09-02, S06-01, S02-02, B16X-02 und mit über T04-01.

**Geräte:** LCR-Meter (100 Hz bis 100 kHz), Labornetzteil 0 bis 60 V mit einstellbarer Strombegrenzung, Oszilloskop, MOSFET 40 V/5 mΩ, Messwiderstand 10 mΩ mit kurzen Anschlüssen, 100 Ω/5 W.

**Schritt a, stromlos:** Eingang über 100 Ω entladen, unter 1 V kontrollieren. Bei 100 Hz Kapazität C, bei 100 kHz Serienwiderstand ESR und Blindanteil messen. Ist der Blindanteil positiv, steckt eine Drossel im Eingang: L = X/(2π·100 kHz). Zeigt das Gerät nur einige Nanofarad, sitzt eine Diode oder ein Sperrtransistor im Eingang; dann entfallen S06-01 und der Rückstrom in B16X-02.

**Schritt b, Einschaltschwelle:** Ausgang mit dem abgeschalteten, aber angeschlossenen PC oder mit 12 V/2 W belasten. Eingang in 1-V-Schritten von 0 auf 42 V erhöhen und die Spannung notieren, bei der der Ausgang erscheint (U_ein), sowie die Leistungsaufnahme davor.

**Schritt c, Anlauf wie an U3:** Netzteil auf 42 V und 0,10 A Begrenzung stellen und einschalten. Das entspricht der Leistung, die U3 in der Wärmeregelung noch liefern kann (2,6 W bei rund 20 V Spannungsabfall). Klettert der Wandlereingang in höchstens 1 s auf 42 V und liegt C unter 990 µF, ist der Anlauf gesichert. Bleibt er bei U_ein hängen oder pumpt, verriegelt U3.

**Schritt d, Rückstromprobe:** Wandlereingang über 100 Ω auf 6,0 V laden, Netzteil abtrennen, dann über das endgültige J9-Kabel mit MOSFET und Messwiderstand kurzschließen. Strom 8 µs nach dem Schließen ablesen. Energie höchstens 0,5·1000 µF·36 V² = 18 mJ.

| Größe | unter x: Befund entfällt | über y: Abhilfe nötig |
|---|---|---|
| B09-02, Leistungsaufnahme während der Rampe | höchstens 2 W bis 42 V **und** C bis 990 µF; oder Einschalten erst ab 30 V und C bis 530 µF; oder Einschalten frühestens 150 ms nach dem Anlegen und C bis 1400 µF | ab 10 W und C über 320 µF; ab 25 W aus 8 V schon über 30 µF |
| S06-01, Strom in Schritt d (6 V, 8 µs) | unter 8 A: an U3 fließen auch bei Kurzschluss an J3 weniger als 45 A | über 25 A: mehr als 100 A rückwärts, Schottky-Diode oder Drossel im PC-Kabel vorsehen |
| S06-01, Eingangsdrossel (statt Schritt d) | über 4,8 µH | unter 1,0 µH |
| S02-02, B09-01: Kabel und Drossel zusammen | über 0,70 µH: IN-Pin unter 67 V auch bei 100 ns Abschaltzeit | unter 0,20 µH: über 67 V schon bei 200 ns. Der Kurzschluss kann aber überall im Kabel liegen; die Klemme an U3/U4 ist deshalb unabhängig von der Messung nötig. |

## M4 5-V-Wandler (Mean Well DDR-30L-5): Eingangsdrossel und Serienwiderstand

Entscheidet mit über T04-01 und T04-02. Schritt a aus M3 am Eingang des DDR-30L-5 ausführen (Prüfbericht des Herstellers: C5 680 µF/80 V; eine Drossel davor ist dort nicht beziffert).

| Größe | Entscheidung |
|---|---|
| Eingangsdrossel | Über 3 µH sinkt der Anteil der Stopps mit negativem Akkueingang bei 45 A von rund 45 auf 9 bis 16 %, bei 60 A von 42 bis 50 auf 16 bis 29 %. Der Befund T04-01 wird kleiner, entfällt aber nicht. Unter 1 µH ist die Abhilfe dringlich. |

## M5 Kapazität am Motion-Bus (C_MOTORBUS)

Entscheidet über B04-01 (zweiter Fall), B05X-03, B05.1, F07-09 und T07-01.

**Geräte:** Labornetzteil 10 V/0,2 A, 100 Ω/5 W, Oszilloskop oder schreibendes Multimeter. **Aufbau:** alle Antriebe und der Lift-Wandler parallel an einer Verteilung, spannungslos und mechanisch gesichert, ohne CAN und ohne Platine. **Ablauf:** 10,0 V über 100 Ω anlegen, Zeit bis 6,3 V messen. Geht der Strom danach nicht auf null zurück, läuft schon eine Elektronik an; dann mit 5,0 V wiederholen. **Energiegrenze:** 0,33 J. **Rechenweg:** C = t/100 Ω; 433 ms = 4,33 mF.

| Größe | unter x: Befund entfällt | über y: Abhilfe nötig |
|---|---|---|
| C für B04-01/B05X-03 | unter 1,2 mF | über 2,2 mF; das Projekt hat 3,92 mF ohne Lift-Wandler gemessen, y ist also schon überschritten |

## M6 Leitungslängen

Mit Maßband am verlegten Kabel, je Ader von der Klemme bis zum Verbraucher; Querschnitt vom Aufdruck. Rechenweg: L = 0,75 µH/m x Länge (Paar), R = 2 x Länge x 17,2 mΩ·mm²/m / Querschnitt.

| Größe | unter x: Befund entfällt | über y: Abhilfe nötig |
|---|---|---|
| B16-01/B05-06, Entfernung des Kurzschlusses von J3 | erst ab 6 m Armkabel wäre SRC auch mit ungünstigen Bausteinen über −30 V | jeder Fehler näher als 1,0 m verletzt −30 V typisch. Der Ort des Fehlers ist nicht wählbar: Abhilfe (R7 bis R10 größer) ohne Messung einplanen. |
| B09-01, Kurzschluss im J9-Kabel | erst ab 0,25 m Abstand von J9 typisch unter 67 V | wie oben, Abhilfe ohne Messung |

## Größen, die sich vor der Bestellung nicht messen lassen

- **Laststrom beim Stopp** (T04-01, T04-02): Dafür müssten die Antriebe laufen; das ist ohne anwesende Aufsicht und ohne Not-Halt nicht zulässig. Den Wert aus dem Lastprofil übernehmen (Auftrag W04). Unter 20 A entfällt T04-01, ab 30 A sind 5 %, ab 45 A 24 % der gerechneten Stopps betroffen.
- **Ort, Widerstand und Induktivität einer Fehlerstelle** (B04-02, B04-03, B05-06, B09-01, B16-01): nicht wählbar. Hier entscheidet nicht der Messwert, sondern ob der Fehler dort möglich ist.
- **Streuung der Bausteine** (U2: Schwelle 43 bis 57 mV, Zeit 3 bis 5 µs, Entprellung oder Laufzeit; Gate-Ladung 0,75- bis 1,3-fach; Schwellenunterschied der Transistoren). Sie beherrscht B05-01/B06-01, B05-06, B16-01, B16-06 und B03X-01. Keine äußere Größe hebt diese Befunde innerhalb ihres Bereichs auf. Entscheidung: Abhilfe durch Bestückung jetzt vorsehen und an der ersten Platine mit 12 V und begrenztem Strom nachmessen.
- **Verhalten von U1 unter seiner Rücksetzschwelle** (B04-03) und **zulässiger Rückstrom von U3** (S06-01) stehen in keinem Datenblatt; hier hilft nur eine Anfrage beim Hersteller oder ein Versuch an einer Musterplatine.
- **Kurzschlussschwelle des BMS**: Ein Versuch wäre ein Kurzschluss mit 500 bis 900 A und ist einer Einzelperson nicht zuzumuten. B14X-01 ist deshalb durch mehr Durchkontaktierungen an D1 zu lösen, nicht durch Messung.
