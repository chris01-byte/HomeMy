# Offene Fragen und Klärungsplan

Dieser Teil nennt, was der Prüfung an Tatsachen fehlte, wie es sich klären lässt und was davon abhängt. Entscheidungen zu einzelnen Abhilfen stehen im Änderungspaket.

## Zuerst klären

| Nr. | Klärung | Weg | Zeitpunkt | Was davon abhängt | Befunde |
|---|---|---|---|---|---|
| 1 | Verhalten von U1 (LM74930-Q1) bei Rückstrom, kurzem Einbruch an VS und kurzem Impuls an EN | Anfrage an Texas Instruments; Versuch an der Prüfplatine LM74930Q1EVM | vor der Bestellung | Wie oft der Akkueingang unter Masse gezogen wird. Startet U1 nach dem Einbruch ohne Fehlermeldung neu, steigt der Befund auf Schwere H. | [TH044] [TH216] [TH036] [TH035] [TH046] [TH224] |
| 2 | Verhalten von U2 (TPS48110-Q1) beim Kurzschluss und mit offenem SRC | Anfrage an Texas Instruments; Versuch an der Prüfplatine TPS48110Q1EVM | vor der Bestellung | Höhe und Häufigkeit der Spitzen an U3 und U4; ob ein einzelner Lötfehler das Abschalten der Antriebe verhindert | [TH217] [TH218] [TH219] [TH120] [TH047] [TH051] [TH105] [TH055] |
| 3 | Mindestdicke, Oberfläche und Lochkupfer der Einpressklemmen J1 bis J6 | Anfrage an Würth Elektronik; schriftliche Zusage des Fertigers; sonst Einpressversuch | vor der Bestellung | Bei 1,6 mm als Nennmaß sinkt die Schwere deutlich. Eine Freigabe für ENIG erledigt den Befund zur Oberfläche weitgehend. | [TH225] [TH226] [TH227] [TH238] |
| 4 | Akku, BMS, Sicherung und Ladebuchse | Anfrage an den Akkulieferanten; Messungen 1 bis 3 am Akku | Anfrage vor der Bestellung, Messung vor dem Einschalten mit Akku | Sicherungstyp, Schutz von D1 und Kupfer, Spannung an der Ladeleitung, Schwellen der Firmware | [TH066] [TH197] [TH014] [TH069] [TH073] [TH165] [TH070] [TH191] |
| 5 | Akkuschleife und Eingang des PC-Wandlers | Messungen 3, 5 und 6 an vorhandenen Geräten | vor der Bestellung | Stärke der Abhilfen am Systembus und an den eFuses U3 und U4; Größe des Rückstroms durch U3 | [TH135] [TH119] [TH120] [TH121] [TH122] [TH125] [TH126] [TH123] |
| 6 | Selbsttätiges Wiedereinschalten des Hauptschalters | Anfrage an Analog Devices und Bestand des TPS3839G18DBZR vor der Bestellung; Messung 22 am Prototyp | Anfrage vor der Bestellung, Messung vor den Antrieben | Ob der Selbststart schon heute verhindert wird und ob die Abhilfe auch bei gedrücktem Taster wirkt | [TH080] [TH091] [TH234] |
| 7 | Hochlauf-, Halte- und Bremsströme der Antriebe | Messungen 36, 37 und 39 | vor dem Betrieb der Antriebe an der PMU | Abschaltschwelle des Motion-Gates, Abstand zur 5-A-Grenze der Bremsbank, Grenze der Ruhestromprüfung, Leitungsschutz am Lift | [TH047] [TH139] [TH161] [TH152] [TH196] |
| 8 | Länge, Querschnitt und Fühler der Bremsbank-Leitung | Angabe des Projektinhabers; Messung 30 | Angabe vor dem Einschalten, Messung vor den Antrieben | Ob die Leitung ohne die 15-A-Sicherung auskommt und wie spät die Temperaturabschaltung kommt. Ob die Sicherung entfällt, ist eine Entscheidung und steht im Änderungspaket. | [TH015] [TH139] [TH147] [TH146] |

## Messplan

**Stufen.** „Vorab“ heißt: ohne PMU-Platine, an vorhandenen Geräten, Mustern oder Prüfplatinen der Hersteller. T0 ist die stromlose Prüfung. Stufe A (T1) hat nur 5 V an J11. Stufe B (T2, T6, T7) hat das Labornetzteil am Akkueingang, höchstens 42 V und 1 A, Antriebe gesperrt. Stufe C (T2 Motion-Aufbau, T3, T5) braucht eine eigene Freigabe und läuft ohne Antriebe. „Antriebe“ heißt: nach Freigabe E2.

**Regeln.**

- Jede Messung mit Antrieben: **nur mit ausdrücklicher Freigabe und Aufsicht** einer anwesenden Person, mit gesichertem Aufbau und erreichbarem Not-Halt.
- Messungen am Akku brauchen die Zustimmung des Projektinhabers und eine eigene Sicherung (15 bis 20 A, für mehr als 60 V Gleichspannung). Nur der Erwärmungsversuch mit 25 A in Messung 4 braucht eine größere, höchstens 32 A*. Der Akku wird nie absichtlich kurzgeschlossen oder überladen.
- An TP3, TP4, TP7 und TP8 nur über vorher angelötete Drähte mit Widerstand messen: 10 kΩ, für schnelle Flanken an TP7 und TP8 1 kΩ [TH267].
- Die Bootstrap-Spannung nie an C9 messen, nur an C29.1 gegen TP9 [TH268].
- Messungen mit Bezug auf 42 V nur mit Differenztastkopf [TH269].
- Kurzschlussversuche nur aus einer vorgeladenen Kondensatorbank mit begrenzter Energie, nie aus dem Akku.

Mit * markierte Grenzen legt dieser Plan fest; sie stammen nicht aus einem Datenblatt oder Befund.

| Nr. | Stufe | Zweck | Aufbau, Messpunkt, Messgerät | Erwarteter Wert | Grenze bestätigt / widerlegt | Befunde | Ohne Gefahr für die Platine? |
|---|---|---|---|---|---|---|---|
| 1 | Vorab | Führt die Ladebuchse Spannung? | Akku ohne Ladegerät; Multimeter an der Ladebuchse, mit 10 kΩ belastet. Den Strom nicht durch Kurzschließen messen. | Bis 42 V | Bestätigt: Akkuspannung liegt an. Widerlegt: unter 1 V* | [TH014] [TH104] | Ja, ohne Platine |
| 2 | Vorab | Sind Lade- und Entlademinus im BMS getrennt? | Akku mit rund 10 A belasten; Multimeter im mV-Bereich zwischen beiden Minusleitern | Einige mV bis einige 10 mV bei getrennten Schaltern | Getrennt: ab 1 mV*. Darunter gemeinsamer Anschluss wahrscheinlich. Die beiden getrennten Bauarten unterscheidet nur der Lieferant. | [TH069] [TH023] | Ja, ohne Platine |
| 3 | Vorab | Widerstand und Induktivität der Akkuschleife | Akku mit Sicherung, Lastsprung rund 10 A über 4 Ω und MOSFET; Oszilloskop mit Differenztastkopf und Stromsonde am Kabelende, Auswertung im µs-, ms- und s-Bereich | 24/41/148 mΩ und 0,56/0,955/2,22 µH im µs-Bereich | Im µs-Bereich entscheidet 36 mΩ, ob bei einem Schluss an TP7 der Hauptschalter zuerst trennt. Im s-Bereich: über 160 mΩ passt die feste Obergrenze der Firmware nicht. | [TH135] [TH267] [TH062] [TH064] [TH066] [TH123] [TH216] [TH293] | Ja, ohne Platine |
| 4 | Vorab | Kapazität, Entladekurve, Ruhespannung und Erwärmung des Akkus | Elektronische Last bis zur Stufe 3 der Firmware; Ruhespannung und Innenwiderstand bei 80, 90 und 95 % Ladung; danach 25 A über 30 min mit Thermoelement am Akku | Kapazität nach Etikett; Erwärmung unbekannt | Vollpunkt bestätigt falsch: 95 % werden schon bei 87 bis 91 % gesetzt. Temperatur bestätigt: Akku über 45 °C | [TH261] [TH062] [TH324] [TH075] [TH164] | Ja, ohne Platine |
| 5 | Vorab | Eingang des PC-Wandlers | Wandler am Labornetzteil über Widerstand laden; Oszilloskop und Stromsonde: Eingangskapazität, Drossel, Einschaltschwelle und Strom der ersten 200 ms; Rückstromprobe am Eingang | 100 bis 1000 µF; Ladestoß beim Stecken 35 bis 130 A | Anlauf: widerlegt, wenn das Annahmekriterium in [TH125] erfüllt ist. Rückstrom: ab 8 A ist eine Diode nötig. | [TH135] [TH125] [TH126] [TH122] [TH121] [TH120] | Ja, ohne Platine |
| 6 | Vorab | Spannungsfestigkeit und Trennung der Wandler für PC und Lift | Ohmmeter zwischen Ein- und Ausgangsminus; danach strombegrenztes Netzteil am Eingang des PC-Wandlers mit 51 V, mit zusätzlichen 100 nF an R44 und R54 mit 53 V; Verhalten bei Regelfehler nach V3 | Nicht getrennt; 60 V Eingangsgrenze laut Verkäufer | Getrennt: über 1 MΩ*. Festigkeit bestätigt: Betrieb ohne Störung bei der Prüfspannung | [TH129] [TH077] | Ja, ohne Platine. Der Wandler kann Schaden nehmen |
| 7 | Vorab | Leistung und Herunterfahren des Rechners | Rechner am Labornetzteil; Leistungsmessung mit Spitzenwert beim Hochlauf und unter Last; Dauer des Herunterfahrens stoppen; BIOS-Einstellungen notieren | 25, 35 oder 65 W | Heutige Grenze von U3 genügt: Spitze unter 55 W*. Darüber bestätigt | [TH124] [TH084] [TH085] [TH296] | Ja, ohne Platine |
| 8 | Vorab | Startlast und Strom der LED-Leiste | 5-V-Netzteil mit Stromsonde; volle Helligkeit, alles aus, Einschaltstoß; Datenleitung offen | Bis 5 A nach LOGIC-001 | Anlauf von U4 widerlegt: Startlast sicher unter 2,5 W | [TH132] [TH128] [TH312] | Ja, ohne Platine |
| 9 | Vorab | U1: Verzug der Rückstromsperre, Einbruch an VS, Impuls an EN | Prüfplatine LM74930Q1EVM; Rückstrom mit verschiedenen Steilheiten; VS für 1 bis 3 µs unter 2,1 V; EN über 1 kΩ für 0,2/0,5/1/2/5 µs auf 0 V; Oszilloskop ab 200 MHz an HGATE und FLT | Verzug nicht zugesichert; EN wahrscheinlich 6 bis 8 µs | Rückstrom bestätigt: Verzug ändert sich mit dem Stromverlauf und es fließt Ladung zurück. VS: Neustart ohne FLT bedeutet Schwere H. EN: Reaktion unter 3 µs bedeutet Schwere M | [TH044] [TH216] [TH036] [TH035] [TH046] [TH224] | Ja, nur die Prüfplatine ist gefährdet |
| 10 | Vorab | U2: Kurzschlusszeit, offener SRC, fehlende Bootstrap-Spannung | Prüfplatine TPS48110Q1EVM; Kurzschluss mit begrenzter Energie, auch als unterbrochener Impuls; SRC auftrennen; Bootstrap-Kondensator überbrücken; Oszilloskop am Gate | Nur typische Werte; Abschalten in beiden Fehlerfällen nicht belegt | Entprellung bestätigt: Ein unterbrochener Impuls startet die Zeit neu. Offener SRC bestätigt: Gate bleibt über der Schwellenspannung oder schaltet von selbst ein | [TH061] [TH217] [TH120] [TH051] [TH105] [TH055] [TH224] | Ja, nur die Prüfplatine ist gefährdet |
| 11 | Vorab | eFuse TPS26631: Verzug, Pause, Ausgang unter Masse, SHDN | Prüfplatine TPS26630-33EVM mit TPS26631; Kurzschluss mit begrenzter Energie bei geladenem Ausgang; SHDN langsam verstellen; Differenztastkopf und Stromsonde | Verzug typisch 1 µs; Pause 0,7 bis 9 ms; Ausgang −1,9 bis −3,4 V; SHDN zwischen 0,8 und 2,0 V | Eingang: bestätigt über 67 V. Ausgang: bestätigt unter −0,3 V. Pause: widerlegt, wenn der Rechner am PC-Wandler sie ohne Neustart übersteht | [TH119] [TH121] [TH133] [TH123] [TH224] | Ja, nur die Prüfplatine ist gefährdet |
| 12 | Vorab | Leckströme und Isolation einzelner Bauteile | Netzteil und Mikroamperemeter: ein Muster von C6 (6,3-V-Typ) bei 0,8 V über Temperatur, das ist die Spannung am Teiler bei 42 V, nie 42 V anlegen; Sperrstrom von D416 bei 60 °C; D2, D60 und D61 zwischen 43 und 46,3 V | C6 rund 2 MΩ; übrige Werte unbekannt | C6 bestätigt: 2 MΩ oder weniger. D416 bestätigt: Der Sperrstrom hebt die Abschaltung über 84 °C hinaus an. Dioden: Werte in [TH025] einsetzen | [TH045] [TH145] [TH025] | Ja, ohne Platine |
| 13 | Vorab | 3,3-V-Versorgung: offene Masse an U12, Überspannung auf 5 V, LDL1117S33R mit 42 µF | Versuchsaufbau ohne ESP32; Netzteil bis 7 V, Multimeter und Oszilloskop an 3,3 V; Bausteine der Freigabekette als Muster | Rund 4,9 V bei offener Masse | Offene Masse bestätigt: über 3,6 V. Freigabe bestätigt: Ein Ausgang gibt zwischen 6,5 und 7 V frei. Regler: keine Schwingung | [TH180] [TH134] | Ja, ohne Platine |
| 14 | Vorab | Eingänge J20 und J22 bei 42 V | Muster des Eingangs; 42 V aus strombegrenzter Quelle; Oszilloskop an Diode und Logikeingang | Diode wird zerstört | Bestätigt: Logikeingang wird überlastet, oder ein Schluss nach Masse bleibt zurück | [TH022] [TH110] | Ja, ohne Platine |
| 15 | Vorab | Stecker, Klemmen und Kabelschuhe | Muster: Schraubklemme 2,54 mm in 1,0-mm-Löchern; Kodiernut am 1777989; Steckkraft J24; Crimpmuster des 90°-Kabelschuhs; Musterklemme M5 nach 24 h, 50 Temperaturwechseln 20/90 °C und Rütteln, Milliohmmeter und Drehmomentschlüssel | 30 N Steckkraft und 3,0 mm Innendurchmesser angenommen | Widerlegt: Teile passen, Nut an beiden Polen vorhanden, Steckkraft höchstens 30 N, Widerstand und Losdrehmoment bleiben gleich | [TH021] [TH130] [TH131] [TH251] [TH252] [TH250] | Ja, ohne Platine |
| 16 | Vorab | Einpressverbindung | Musterplatine des gewählten Fertigers; Dicke messen, Schliff, Klemme einpressen, Übergangswiderstand mit Milliohmmeter | 1,60 bis 1,86 mm; 38 bis 50 µm Hülsenkupfer | Dicke bestätigt: unter 1,60 mm. Kupfer bestätigt: außerhalb 38 bis 50 µm | [TH225] [TH226] [TH227] [TH229] [TH242] | Ja, nur das Muster wird zerstört |
| 17 | T0 | Lötbrücken und versteckte Kurzschlüsse | Stromlos, vor dem Verkleben; Multimeter: LOGIC_GND gegen CHOP_DRAIN (Plus an CHOP_DRAIN), Diodentest an J12, Kontrollwert an R29.1, Handlötstellen an J20 und J22, beide Netzbrücken NT9 und NT10 | Rund 16 kΩ nach dem Laden von C312 und C313; R29.1 rund 52 kΩ | Bestätigt: Wert nahe 0 Ω oder Diodenstrecke in beide Richtungen leitend. Sollwerte zuerst am fehlerfreien Muster sichern | [TH215] [TH113] [TH108] [TH141] [TH253] [TH189] [TH190] [TH263] | Ja |
| 18 | T0 | Richtige Kondensatoren C3 und C10 | Stromlos; Kapazitätsmessgerät an TP20 und TP24 | Je rund 10 µF | Bestätigt: Abweichung größer als die Toleranz des Bauteils | [TH020] [TH271] [TH256] | Ja |
| 19 | A | Kaltstart und Dauer von Suche und Löschen im Flash | 5 V an J11, J21 mitlesen; mindestens 300 Kaltstarts; Zeit bis zur Meldung am CAN; Löschzeit und Takt an ESP_WDI während des Speicherns; abgebrochenes Löschen auslesen | Suche 0,6 bis 4,0 s; Lücke bis 150 ms | Startfenster bestätigt: ein Fehlstart. Befehlsstau widerlegt: Antwortzeit der PMU sicher unter 0,35 s | [TH159] [TH278] [TH279] [TH090] [TH302] [TH306] [TH315] | Ja |
| 20 | A | Verhalten bei Absturz der Firmware | 5 V an J11; Absturz absichtlich auslösen; Oszilloskop an TP21 (Freigabe des Motion-Gates), TP33 und TP34 | Ausgänge bleiben 0,4 bis 1,3 s stehen | Bestätigt: Pegel bleiben während des Neustarts. Widerlegt: Pegel fallen sofort ab | [TH078] | Ja, ohne Motion-Bus |
| 21 | A | CAN_RX beim Einschalten | Oszilloskop an TP32 und an der 3,3-V-Schiene | Kurzer Zwischenpegel möglich | Bestätigt: Pegel an TP32 liegt zwischen 0,8 und 2,5 V*, oder die 3,3 V brechen ein | [TH177] | Ja |
| 22 | B | Selbsttätiges Wiedereinschalten | Labornetzteil 36 V, 1 A; 5 Ω als Überlast; Oszilloskop an TP6 (Systembus), TP18 (Einschaltsignal) und TP19 (Fehlermeldung von U1); danach mit TPS3839G18 und gedrücktem Taster, Unterbrechungen von 10 bis 55 ms; Strom am INA228 ablesen | Hauptschalter schaltet ohne Taster wieder ein | Bestätigt: Wiedereinschalten ohne Tastendruck. Widerlegt: FLT-Impuls an TP19 hält den Schalter sicher aus. Prüfen, ob 20 mA den ausgeschalteten Zustand sicher trennen | [TH080] [TH091] [TH042] | Ja, bei 1 A Begrenzung |
| 23 | B | Kleinste Startspannung und Versorgung AON_3V3 | Labornetzteil von 27 V in Schritten von 0,2 V erhöhen, je Schritt Taster (Abweichung von der Anleitung, die 30,5 V als untere Grenze nennt; vorher freigeben); Multimeter an TP17 und am Systembus; Startzeit des ESP32 mit Oszilloskop | Steigende Schwelle 30,76 bis 33,48 V, fallende 28,1 bis 30,2 V; TP17 3,18 bis 3,51 V; Startzeit 1,5 s | Start unter 30,5 V: fallende Schwelle gilt. Erst ab 30,7 V: steigende gilt. Startzeit über 2,9 s bestätigt [TH092] | [TH063] [TH087] [TH088] [TH092] [TH093] [TH045] | Ja |
| 24 | B | Fehlerausgang von U1 | Oszilloskop an TP19: Hauptpfad aus, beim Einschalten, nach ausgelöstem Hauptfehler und EN low | Nach Modell high, Datenblatt offen | Bleibt TP19 low, gelten [TH182] und [TH273], und in [TH295] entfällt der Fall nach einer Schutzabschaltung | [TH182] [TH273] [TH295] [TH264] | Ja |
| 25 | B | Abfallzeit der 3,3 V nach dem Ausschalten | 5-V-Wandler und LED-Leiste angeschlossen (Abweichung vom Aufbau der Anleitung, vorher freigeben); Oszilloskop an 3,3 V und Systembus | 0,23 bis 0,34 s bei 1 W, 0,08 bis 0,11 s bei 3 W | Vergleich mit der Sperrzeit von U16, 0,20 bis 0,33 s; Auswertung nach [TH079] | [TH079] | Ja |
| 26 | B | Genauigkeit der Analogwerte und I²C-Flanken | Multimeter an Akku und Systembus bei rund 10 und 50 °C; Streuung der sieben Kanäle aufzeichnen; Oszilloskop an J23, mit und ohne Kabel | Bis ±2 V, mit Drift ±2,9 V; angenommen 250 ppm/K | Bestätigt: Fehler nach dem Abgleich erreicht mit 45 V den Regelbereich des Choppers. I²C bestätigt: Lesefehler oder zu langsame Flanken | [TH160] [TH171] [TH184] | Ja |
| 27 | B | Linux-Dienst und CAN-Adapter bei Störungen | CAN trennen, Sendeschlange füllen, Bus-Off auslösen; Service-Seite über SSH-Tunnel und mit anderem Browser; Zeit am Rechner messen | Lebenszeichen endet nach einem Sendefehler | Bestätigt: Dienst sendet nach Rückkehr des Busses nicht weiter. Update-Antworten bestätigt: länger als 0,3 s unterwegs | [TH281] [TH311] [TH100] | Ja |
| 28 | C | Erste Freigabe und Auslauf des Motion-Busses | Labornetzteil, keine Antriebe; Oszilloskop mit 5 µs je Teil an TP29 und CHOP_REF2V5, kalt und bei 60 °C; Auslauf von 6 auf 2 V mit 10 und 20 kΩ an J14; C29.1 gegen TP9 und C406 für die Bootstrap-Spannung | Bereitschaft 0,4 bis 1,8 s nach dem Systembus; Falschmeldung im ms-Bereich | Bestätigt: Impuls an TP29 löscht die Freigabe, oder Meldung „Fühler offen“ beim Auslauf. Bereitschaft bestätigt: später als 0,5 s | [TH154] [TH153] [TH301] | Ja, über angelötete Drähte |
| 29 | C | Fehlermeldung bei Überstrom am Motion-Gate | Überstromschwelle mit begrenzter Energie auslösen; Oszilloskop an TP22 | 0,26 ms | Bestätigt: Impuls kürzer als die Abfrage alle 10 ms | [TH048] | Ja, bei begrenzter Energie |
| 30 | C | Bremschopper und Bank (T5) | Wirkliche Bank; Oszilloskop an TP26 und am Drain von Q40; Thermoelemente an D61, D416, J12, Kabelschuh und Bank; Stromsonde an C312 und C313; Hysterese nur am Muster auftrennen | 1 bis 26 Zusatzimpulse je Zyklus; ohne Hysterese 107 bis 430 kHz; J14 schaltet nach 1,4 bis 12 min ab | Bestätigt: Zusatzimpulse an TP26. Kritisch: ab rund 300 kHz. Dauerbetrieb bestätigt: Abschaltung erst nach Minuten; Warnung kommt nach der Abschaltung | [TH139] [TH144] [TH149] [TH150] [TH157] [TH147] [TH130] [TH076] [TH143] | Bedingt: Zeit und Temperatur begrenzen |
| 31 | C | Vergleich der Strommessungen und Reststrom | Elektronische Last am Systembus und am Motion-Bus; INA228 gegen Motion-Strom; Reststrom kurz nach dem Lösen | Motion-Strom auf ±5,5 A genau | Grenzen brauchbar: Differenz ohne Fehler unter 13 A, nach dem Sperren unter 8 A, Reststrom unter 20 mA. Sonst neu festlegen | [TH038] [TH163] [TH161] [TH042] | Ja |
| 32 | C | Erwärmung im eingebauten Zustand | Geschlossenes Gehäuse, Rechner läuft; elektronische Last 10, 20 bis 60 A, Randschiene 18 und 26 A; Thermoelemente an Q7, RSH2, Q11, J1, neben TH21 und bei (276,5; 60); Wärmebild; Spannungsabfall an RSH1 und RSH2 bei 10 A | Luft 34 bis 67 °C; RSH1 höchstens rund 100 °C; Dauerstrom 22 bis 57 A | Bestätigt: Firmware begrenzt unter 45 A, oder Q11 schaltet zwischen 50 und 64 A nicht rechtzeitig. Lötstelle bestätigt: 1 mΩ zusätzlich (10 mV bei 10 A) | [TH198] [TH199] [TH200] [TH201] [TH202] [TH205] [TH254] | Bedingt: bei 110 °C abbrechen* |
| 33 | C | Entladung des Motion-Busses | Nach dem Sperren an der Klemme messen, Oszilloskop; später mit Antrieben wiederholen | Bis rund 4 min | Prüfzeit der Schalterprüfung danach festlegen; bestätigt, wenn 7 s nicht genügen | [TH290] [TH060] | Ja |
| 34 | C | Kurzschluss mit begrenzter Energie und Start auf Widerstand und Kondensatorbank | Vorgeladene Kondensatorbank; Kurzschluss an J3/J4 und J9; Differenztastkopf an TP9 gegen Pin 6 von U2, an VS von U1 und den Eingängen von U3 und U4; Stromsonde an J9 und Q1 bis Q3; SW_RESET_N an U56 Pin 2 | SRC von U2 unter −30 V; U3 und U4 über 67 V; Rückstrom 53 bis 200 A | Bestätigt: SRC unter −30 V, Eingang über 67 V, Flanke über 60 V/µs oder SW_RESET_N fällt ab. Widerlegt: alle Werte mit Abhilfe innerhalb der Grenzen | [TH217] [TH218] [TH219] [TH034] [TH035] [TH119] [TH120] [TH122] [TH053] | Nein, nur an einem Opfermuster |
| 35 | C | Entladung und Feuchte | Prüfgenerator 0,5 bis 4 kV Kontakt an Taster und Kabeln; TP21 und Motion-Bus beobachten. Getrennt davon 40 °C und 90 % relative Feuchte, Schwellen vorher und nachher | Latch kann abfallen; Verschiebung unbekannt | Bestätigt: Latch fällt bis 4 kV ab. Feuchte bestätigt: Eine Schwelle liegt danach außerhalb ihres Sollfensters | [TH220] [TH209] [TH208] | Nein, nur an einem Muster |
| 36 | Antriebe | Hochlauf- und Spitzenstrom | **Nur mit ausdrücklicher Freigabe und Aufsicht.** Jeden Antrieb und den Lift-Wandler zuerst einzeln am Labornetzteil, dann gemeinsam; Stromsonde und Oszilloskop | Bisher nur gerechnet | Schwelle neu bestimmen: Hochlauf über 12 A* (nahe an 15 A). Spitzen über 57 A: Höhe und Dauer aufzeichnen | [TH047] [TH001] [TH196] | Ja, solange die PMU nicht angeschlossen ist |
| 37 | Antriebe | Halte- und Ruhestrom, Erwärmung von RS00 | **Nur mit ausdrücklicher Freigabe und Aufsicht.** Arme hängend und gestreckt; Stromsonde am Motion-Bus; Thermoelement am Gelenk mit wirklicher Kühlfläche; gespeicherte Grenzen auslesen | 1,4 bis 1,8 A hängend, 12 bis 16 A gestreckt; RS00 bei 5 Nm rund 110 s | Bankschutz: Ruhestrom muss klar unter 5 A liegen. Ruhestromprüfung mit 12 A bestätigt unbrauchbar: Haltestrom erreicht 12 A. RS00 bestätigt: schaltet bei Haltelast ab | [TH139] [TH161] [TH068] [TH064] | Ja |
| 38 | Antriebe | Stoppzeit, Restweg und Wiederanlauf | **Nur mit ausdrücklicher Freigabe und Aufsicht.** Not-Halt aus kleiner, dann größerer Geschwindigkeit; Weg und Zeit je Antrieb; Dauer des Ablegens der Arme; kurzer Spannungseinbruch; RS485 trennen; Taster an C243 Pin 1 aufzeichnen; Kontaktzeiten im fahrenden Roboter | Nachlauf aus den Kondensatoren; ESS23 läuft ohne Befehl weiter | Bestätigt: alter Drehzahlbefehl läuft weiter. Taster bestätigt: Öffnung ab 0,07 ms löst aus; bis 1 ms muss überbrückt werden. Ablegen über 8 s: Frist der Firmware anheben | [TH049] [TH101] [TH111] [TH290] [TH114] [TH297] | Ja |
| 39 | Antriebe | Rückspeisung und Stopp aus hohem Strom (V5) | **Nur mit ausdrücklicher Freigabe und Aufsicht.** Bremsen einzeln, dann gemeinsam in kleinen Schritten; Stromsonde und Oszilloskop am Motion-Bus und am Akkueingang; I²C-Fehler zählen | 8,6 A Vorgabe; bis 17,6 bis 20,6 A gerechnet | Bestätigt: Rückspeisung über 8,6 A, oder der Bus erreicht 46 V; dann sofort abbrechen. Stopp bestätigt: Akkueingang fällt unter 0 V | [TH152] [TH216] [TH294] [TH137] | Bedingt: erst nach bestandener Prüfung des Choppers |
| 40 | Antriebe | Lage der Armgelenke 2 und 3 nach einem Stopp | **Nur mit ausdrücklicher Freigabe und Aufsicht.** Gelenk ausgebaut oder gesichert; stromlos um 60°, 120° und mehr als eine Umdrehung drehen, dann gemeldete Lage lesen | Lage kann mehrdeutig werden | Bestätigt: gemeldete Lage weicht um einen festen Schritt ab. Widerlegt: Lage stimmt in allen Fällen | [TH287] [TH286] | Ja, eigenes Netzteil |

Nicht sinnvoll messbar ist, ob ein Lichtbogen an D1 den Platinenkern durchbrennt, bevor Sicherung oder BMS trennen [TH167]. Das zeigte nur ein zerstörender Laborversuch. Dasselbe gilt für die Frage, wie lange eine durchlegierte D1 selbst hält [TH197]. Hier helfen zuerst die Kennlinie der Sicherung und die Daten des BMS.

## Fragen an Hersteller

Die Texte enthalten keine Angaben zum Projekt. Ein Eintrag in eckigen Klammern ist vor dem Absenden aus der Stückliste zu ergänzen.

### Texas Instruments: LM74930-Q1

Befunde: [TH044] [TH216] [TH036] [TH035] [TH046] [TH065] [TH063] [TH087] [TH182] [TH273] [TH295] [TH264] [TH080]

> Hello, we use the LM74930-Q1 in a 10-cell lithium-ion system (up to 42 V). The data sheet leaves the following points open. Please state for each answer whether the value is guaranteed or typical.
>
> 1. What is the maximum delay of the reverse-current turn-off, and how does it depend on overdrive, especially for only a few millivolts beyond the threshold?
> 2. Does the absolute maximum rating of ±0.3 V between CS+ and CS− also apply to transients shorter than 1 µs?
> 3. What happens if VS falls below 2.1 V for 1 µs to 3 µs? Is the device reset, is a latched fault lost, and does it restart without asserting FLT?
> 4. What negative voltage at VS and at the current-sense pins can the device withstand for a few microseconds, and at what current?
> 5. What is the shortest low pulse at EN that turns HGATE off? Is there a deglitch filter?
> 6. Is the 3.5 µs short-circuit time a propagation delay or a deglitch time? Does the overcurrent timer keep running until the falling threshold is reached?
> 7. Which UVLO threshold applies at the first power-up, rising or falling? Data sheet SNOSDF6 appears to give different answers on page 3 and on pages 6 and 16.
> 8. What is the state of FLT while EN is low, during wake-up, and after a latched fault followed by EN low?
>
> Thank you for your help.

### Texas Instruments: TPS48110-Q1

Befunde: [TH217] [TH218] [TH219] [TH120] [TH057] [TH061] [TH051] [TH105] [TH055]

> Hello, we use the TPS48110-Q1 in a 10-cell lithium-ion system (up to 42 V). The data sheet leaves the following points open. Please state for each answer whether the value is guaranteed or typical.
>
> 1. Is the short-circuit time t(SC) a propagation delay or a deglitch time that needs an uninterrupted signal? What is its maximum for the TPS48110 (not the TPS48111)?
> 2. Does the 60 V/µs rating at CS+, CS− and ISCP apply to any voltage swing, or is there a minimum swing or a time window?
> 3. Does the ±0.3 V rating between CS+ and CS− also apply to transients shorter than 1 µs?
> 4. What negative voltage at SRC, below −30 V, is acceptable for a pulse of a few microseconds, and does a 100 Ω series resistor make it safe?
> 5. If the SRC pin becomes open-circuit during operation, does the device still turn the external MOSFETs off? Can it turn them on by itself?
> 6. If the bootstrap capacitor is shorted or the BST–SRC voltage is lost, does PD still turn the gate off?
>
> Thank you for your help.

### Texas Instruments: TPS26631

Befunde: [TH119] [TH121] [TH122] [TH133] [TH123]

> Hello, we use the TPS26631 in a 10-cell lithium-ion system (up to 42 V). The data sheet leaves the following points open. Please state for each answer whether the value is guaranteed or typical.
>
> 1. What are the maximum delay of the fast-trip comparator and the saturation current of the internal FET when the output is shorted at 42 V input?
> 2. After a fast trip, how long does the device stay off if the output capacitor remains charged?
> 3. What reverse current from OUT to IN through the body diode is acceptable for 5 µs to 25 µs?
> 4. Are short pulses below −0.3 V at OUT acceptable? If so, how deep and how long?
> 5. What are the actual rising and falling SHDN thresholds? The data sheet only gives 0.8 V and 2.0 V.
>
> Thank you for your help.

### Texas Instruments: TPS7A4001, TPS3808G01, LM339B, TLV1117LV33

Befunde: [TH019] [TH142] [TH143] [TH153] [TH154] [TH180]

> Hello, we have a few questions on parts that we use together in one supply and monitoring circuit.
>
> 1. TPS7A4001: How does the output behave during sustained overload (thermal cycling, typical on and off times)? At what input voltage does the output switch off?
> 2. TPS7A4001, TPS3808G01, LM339B: Are single excursions beyond the absolute maximum supply voltage for a few microseconds known to cause damage?
> 3. TPS3808G01: Down to what supply voltage is RESET reliably held low? Is 0.8 V a hard limit?
> 4. LM339B: How can we tell from the marking which die version was delivered?
> 5. TLV1117LV33: What output voltage appears if the GND pin is open and the input is 5 V?
>
> Thank you for your help.

### Würth Elektronik

Befunde: [TH225] [TH226] [TH227] [TH237] [TH240]

> Hello, we plan to use your M5 press-fit terminal 7461103 on a four-layer board with 70 µm outer copper.
>
> 1. The data sheet asks for a board thickness of 1.6 mm. Is this a nominal thickness, or the minimum measured thickness of the finished board?
> 2. Is the terminal approved for ENIG? If not, which risk do you see, and is immersion tin mandatory?
> 3. Which finished hole diameter, drill diameter and copper thickness in the hole do you require? Is 38 µm to 50 µm acceptable?
> 4. What maximum press-in force, speed and support clearance apply?
> 5. Please send us document SN025c and the current press-fit design guide.
>
> Thank you for your help.

### RobStride

Befunde: [TH064] [TH286] [TH287] [TH137] [TH138] [TH068] [TH118]

> Hello, we use RS00 and RS02 actuators on a 36 V battery bus.
>
> 1. May the torque limit or current limit be reduced permanently and stored in the actuator? Which parameters are intended for this, and how many write cycles are allowed?
> 2. How do the actuators behave if the bus voltage rises above 60 V? Is there an internal overvoltage shutdown?
> 3. What happens if the supply is disconnected while the actuator is braking?
> 4. Which settings (limits, CAN timeout, zero position) are lost after a power cycle?
> 5. With additional external gearing, can the output position be ambiguous after a power cycle?
> 6. What continuous holding torque at standstill is allowed for the RS00, with and without a cooling plate?
> 7. The RS00 manual contains sample code with V_MIN and V_MAX both set to 33. Is this a misprint, and should V_MIN be −33?
>
> Thank you for your help.

### Hersteller der Antriebe ESS23

Befunde: [TH049] [TH101] [TH137] [TH138]

> Hello, we use your ESS23 integrated drives with RS485 control.
>
> 1. After a short supply dip, does the drive resume the last speed command by itself?
> 2. Is there a communication timeout that stops the motor when RS485 commands are missing? How is it configured?
> 3. How does the drive behave if the bus voltage rises above 50 V, for example while braking? Is there an overvoltage shutdown?
> 4. The factory current setting appears to be 5.6 A, while the maximum is given as 4.0 A. Which value is correct?
>
> Thank you for your help.

### Espressif

Befunde: [TH159] [TH160] [TH161]

> Hello, we use the ESP32-S3-WROOM-1-N8. The Hardware Design Guidelines (v1.9, page 21) ask that ADC inputs are not between 1.4 V and 2.0 V during chip start.
>
> 1. Does this requirement apply to this module without exception?
> 2. What exactly can happen if it is violated, and how likely is it?
> 3. Which pins and which time window are affected?
> 4. What drift over temperature should we expect for the calibrated ADC?
>
> Thank you for your help.

### Mean Well

Befunde: [TH136] [TH132] [TH134]

> Hello, we plan to use the DDR-30L-5 from a 36 V battery (up to 42 V).
>
> 1. May the negative input and the negative output be connected together in an extra-low-voltage system? The installation manual appears to forbid it.
> 2. At what rising input voltage does the converter start, and what input current does it draw during a slow input ramp?
> 3. What maximum output capacitance is allowed at start-up?
> 4. What is the exact range of the output overvoltage protection?
>
> Thank you for your help.

### Analog Devices: LTC2954

Befunde: [TH080] [TH091] [TH063]

> Hello, we use the LTC2954 in a 10-cell lithium-ion system (up to 42 V). The data sheet leaves the following points open. Please state for each answer whether the value is guaranteed or typical.
>
> 1. The pushbutton is held down while the supply is interrupted for 10 ms to 55 ms. Does the device treat the held button as a new start request after the supply returns?
> 2. If the contact opens for 0.05 ms to 0.11 ms during a long press, does the power-down timer start again from zero?
> 3. What is the lowest supply voltage at which the device reliably starts and keeps its state?
>
> Thank you for your help.

### Bourns

Befunde: [TH224] [TH197] [TH167]

> Hello, we use a PTVS1-043C-H diode on a 42 V battery input.
>
> 1. What is the lowest holding or clamping voltage after breakdown, over temperature?
> 2. If the diode fails short, what continuous current and what energy can it carry before it opens or arcs?
> 3. Can you provide the pulse power curve for the 0.5 mΩ CSS4J-4026 shunt?
>
> Thank you for your help.

### TDK

Befunde: [TH045]

> Hello, we use the ceramic capacitor C2012X5R0J476M125AC at about 0.6 V to 0.8 V DC across the lower resistor (10.1 kΩ) of a high-impedance divider, and the film capacitor B32522C0106J000 in a timing circuit.
>
> 1. C2012X5R0J476M125AC: What is the minimum insulation resistance at this voltage at 25 °C, 60 °C and 85 °C, new and after ageing?
> 2. B32522C0106J000: Will capacitance, tolerance or temperature behaviour change with the announced change of film material?
>
> Thank you for your help.

### Murata

Befunde: [TH111]

> Hello, we use GRM21BR71E225KE11L at 3.3 V DC in a contact filter.
>
> 1. What is the minimum effective capacitance at 3.3 V over 0 °C to 60 °C, including tolerance and ageing? We need at least 1.55 µF.
>
> Thank you for your help.

### STMicroelectronics

Befunde: [TH134]

> Hello, we consider the LDL1117S33R as a 3.3 V regulator.
>
> 1. Is the regulator stable with a total output capacitance of 42 µF made of ceramic capacitors?
>
> Thank you for your help.

### Phoenix Contact

Befunde: [TH157] [TH196] [TH130] [TH131]

> Hello, we use the header 1776508 with the plug 1777989.
>
> 1. Can you provide the derating curve for exactly this combination?
> 2. Does the plug 1777989 have slots for the CP-MSTB coding profile at both positions, and does the coding block a wrong plug reliably?
>
> Thank you for your help.

### Leiterplattenfertiger

Befunde: [TH225] [TH227] [TH228] [TH229] [TH238] [TH239] [TH240] [TH241] [TH243] [TH255]

> Hello, please confirm the following points in writing before we place an order for a four-layer board, 280 mm × 260 mm, 70 µm outer and 35 µm inner finished copper.
>
> 1. Finished thickness between 1.60 mm and 1.86 mm, measured on the delivered board.
> 2. Laminate with Tg 125 °C to 135 °C. If this is not standard, which laminate do you offer?
> 3. Base copper foil, plated copper and finished copper thickness for outer layers and holes.
> 4. 38 µm to 50 µm copper in the 48 press-fit holes, with an unassembled sample board, a cross-section and a measurement report.
> 5. Tolerances for position and diameter of the mounting holes.
> 6. Smallest drill at this thickness, via filling options (Type III-a, or filled and capped) and minimum annular ring with 70 µm copper.
> 7. Solder mask process (film or direct imaging) and whether you enlarge the openings.
>
> Thank you for your help.

### Bestücker

Befunde: [TH236] [TH262] [TH233] [TH230] [TH231] [TH208] [TH245] [TH232] [TH234]

> Hello, please answer the following questions for our assembly request (board size 280 mm × 260 mm).
>
> 1. Which zero orientation and rotation direction do you use for the placement file, and do you keep a correction angle per part number?
> 2. How are the following parts oriented in the tape: PTVS1-043C-H, BM04B-GHS-TBT(LF)(SN), BM03B-GHS-TBT(LF)(SN), ESD2CAN24DBZRQ1, PSMN1R0-100ASFJ, PSMN1R4-100ASEJ and the 100 V Schottky diode in SOD-323 that we will name?
> 3. If only a part number is given, which manufacturer do you use? Please confirm that you do not substitute without our approval.
> 4. Which solder alloy, flux type, reflow profile and stencil thickness do you use? Is a step stencil with 0.10 mm and 0.125 mm areas possible?
> 5. Do you clean the board after reflow and after hand soldering, and how do you verify it?
> 6. Which optical and X-ray inspection and which acceptance class are included?
> 7. What is the largest board size, and what clear edge do you need for transport?
>
> Thank you for your help.

### Akkulieferant (Deutsch)

Befunde: [TH014] [TH066] [TH069] [TH070] [TH072] [TH073] [TH075] [TH095] [TH013] [TH164] [TH165] [TH191] [TH197]

> Guten Tag, wir verwenden Ihren Akku 36175 (10 Zellen in Reihe, bis 42 V) und bitten um folgende Angaben:
>
> 1. Typ, Hersteller, Kennlinie, zulässige Gleichspannung und Schaltvermögen der mitgelieferten 60-A-Sicherung.
> 2. Dauerstrom, Überstromschwelle und Kurzschlussschwelle des BMS, jeweils mit Verzögerung, und wie sich das BMS danach zurücksetzt.
> 3. Innenwiderstand und größter Kurzschlussstrom des Akkus.
> 4. Schaltbild des BMS: Sind Lade- und Entlademinus getrennt? Darf man sie außen verbinden?
> 5. Liegt an der Ladebuchse ohne Ladegerät Spannung an? Wie viel Strom kann sie abgeben, und ist sie innen abgesichert?
> 6. Abschaltspannung je Zelle beim Laden und Entladen, Überwachung je Zellgruppe und Einsatzspannung des Zellausgleichs.
> 7. Hat das BMS einen Temperaturfühler? Bei welchen Werten sperrt es Laden und Entladen? Gelten 45 °C und 60 °C für die Umgebung oder für die Zelle?
> 8. Was geschieht, wenn versehentlich ein Ladegerät mit 54,6 V angeschlossen wird?
> 9. Darf der Akku gleichzeitig geladen und entladen werden? Ist ein stärkeres Ladegerät als 2 A zugelassen?
> 10. Eigenverbrauch des BMS im Betrieb und nach dem Abschalten, zulässige Lagerdauer.
>
> Bitte senden Sie uns auch das Datenblatt des Akkus und des Ladegeräts. Vielen Dank.

## Gewünschte Unterlagen

| Unterlage | Von wem | Angabe daraus | Befunde |
|---|---|---|---|
| Datenblatt des Akkus und Schaltbild des BMS | Akkulieferant | Schwellen, Zeiten, Innenwiderstand, Lade- und Entlademinus, Temperaturgrenzen | [TH066] [TH069] [TH070] [TH014] [TH165] [TH197] |
| Datenblatt der mitgelieferten Sicherung | Akkulieferant | Gleichspannung, Schaltvermögen, Kennlinie | [TH066] [TH197] [TH191] |
| Datenblatt des Ladegeräts | Akkulieferant | Spannung, Strom, Stecker und Belegung | [TH073] [TH013] |
| Datenblätter der Wandler für PC und Lift | Projektinhaber oder Verkäufer | Eingangsgrenze, Kapazität, Trennung, Überspannungsschutz | [TH129] [TH125] [TH126] [TH077] [TH196] |
| Kabelplan mit Längen, Querschnitten und Führung | Projektinhaber | Trennung der Plusleitungen, Bankleitung, Armkabel, CAN-Masse und Schirm | [TH104] [TH015] [TH147] [TH188] [TH176] [TH222] [TH223] [TH258] |
| Zeichnung von Gehäuse, Träger und Gestell | Projektinhaber | Innenmaße, Werkstoff, Wärmequellen, Werkzeugwege, Gestellbezug | [TH200] [TH252] [TH253] [TH194] [TH254] |
| Mechanik von Lift, Fahrwerk und Armen | Projektinhaber | Handlösung, Gewinde, Massen, Untersetzung und Arbeitsbereich | [TH102] [TH152] [TH287] |
| Programme für Bewegung, Gelenke und Ablauf sowie systemd-Vorlagen | Projektinhaber | Verhalten nach einem Stopp, eigene Überwachung, Fristen | [TH097] [TH098] [TH283] [TH286] [TH085] [TH175] |
| Vertrag über Sicherheit und Aufträge | Projektinhaber | Grenzen für Kraft, Geschwindigkeit und offene Freigabe | [TH002] [TH313] |
| Datenblätter von Stopp-Taster, Einschalttaster und Funkgerät | Projektinhaber | Prellzeit, Schutzart, Verhalten bei Funkausfall | [TH111] [TH109] [TH096] |
| Datenblätter der LED-Leiste und des Ladestromsensors | Projektinhaber | Strom, Kapazität; Spannungsfestigkeit, Nullpunkt | [TH128] [TH132] [TH172] [TH023] |
| Schrift SN025c und Design Guide für Einpresstechnik | Würth Elektronik | Mindestdicke, Oberfläche, Lochkupfer | [TH225] [TH226] [TH227] |
| Schriftliche Machbarkeitszusage, Schliff und Messprotokoll | Leiterplattenfertiger | Dicke, Laminat, Hülsenkupfer, Toleranzen | [TH225] [TH227] [TH228] [TH238] [TH255] |
| Schriftliche Zusage zu Teilen, Drehlagen, Lot und Reinigung | Bestücker | Originalteile, Gurtlage, Schablone, Prüfumfang | [TH233] [TH236] [TH230] [TH231] [TH208] [TH262] |
| Originaldatenblatt der Ersatzdiode für D40 | Hersteller der Diode | Pinbelegung und Klemmspannung gegen ±70 V an U13 | [TH174] |
| Datenblatt BSS84AK | Nexperia, Abruf im Browser | Anschlussfolge als Ersatz für Q43 | [TH029] |
| Belastungskurve 1776508 mit 1777989 | Phoenix Contact | Zulässiger Strom an J8 und J12 | [TH157] [TH196] |
| Handbücher und Parameterlisten von RobStride und ESS23 | Hersteller der Antriebe | Grenzwerte, speicherbare Grenzen, Überwachung | [TH064] [TH137] [TH138] [TH101] [TH286] |
| Normen EN ISO 13850, EN ISO 13849-1, ISO 13482, IEC 60947-5-1 und -5-5 | Normenverlag oder Fachkraft für funktionale Sicherheit | Produktnorm, verlangtes Niveau, zulässige Kontaktöffnung | [TH117] [TH111] |
| IPC-2221C | IPC | Abstände bei 42 V unter Lötstopplack | [TH212] |
