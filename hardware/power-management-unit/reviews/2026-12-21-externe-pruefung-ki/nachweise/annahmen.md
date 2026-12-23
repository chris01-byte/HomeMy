# Annahmen für alles außerhalb der Platine (Stand 22. Dezember 2026)

Diese Werte gelten für die Befunde und die Abhilfen, solange keine Messung oder Angabe des Projektinhabers vorliegt. Maschinenlesbar: `daten/randbedingungen.csv`. Rechenwege: `rechnungen/W02_randbedingungen.py` und `rechnungen/W02_L_quelle.py`.

Ergänzung vom selben Tag: Am Ende stehen fünf Größen für die Fehlerstelle (FEHLER_*). Kein bestehender Wert wurde geändert. Bei welchem Wert ein Befund anders ausfiele, steht in `daten/kippwerte.csv`; wie die Werte zu messen sind, in `KLAERUNGSPLAN.md`.

## Die Werte, die einzusetzen sind

| Größe | min | typ | max | Einheit | gilt für | Kennung |
|---|---|---|---|---|---|---|
| Leerlaufspannung des Akkus (10 Zellen in Reihe) | 27,5 | 37 | 42 | V | Dauer | AKKU_U0 |
| Innenwiderstand der Quelle an J1/J2 für Mikrosekunden (Kurzschluss, Abschaltspitzen) | 23,9 | 40,8 | 147,9 | mΩ | 1 µs bis 0,5 ms | R_QUELLE_US |
| Innenwiderstand der Quelle an J1/J2 für Millisekunden (Einschalten, Spannungseinbruch 20 ms) | 25,4 | 45,6 | 363,9 | mΩ | 0,5 bis 100 ms | R_QUELLE_MS |
| Innenwiderstand der Quelle an J1/J2 für Sekunden (Überlast, Ruhespannungsrechnung der Firmware) | 29 | 56,5 | 451,9 | mΩ | 0,1 bis 10 s | R_QUELLE_S |
| Akkukabel 2 x 0,6 m eng verlegt | 0,32 | 0,428 | 0,602 | µH | schnell | L_KABEL_AKKU_ENG |
| Akkukabel 2 x 0,6 m mit 10 cm Abstand | 0,855 | 1,092 | 1,429 | µH | schnell | L_KABEL_AKKU_10CM |
| Induktivität der Quelle an J1/J2 (ohne Platine) | 0,56 | 0,955 | 2,221 | µH | 1 µs bis 1 ms | L_QUELLE |
| Eingangskapazität Lift-Wandler | 404 | 410 | 416 | µF | ms | C_LIFT |
| Ersatzwiderstand dazu | 20 | 60 | 250 | mΩ | µs | ESR_LIFT |
| Eingangskapazität 5-V-Wandler Mean Well DDR-30L-5 | 544 | 680 | 816 | µF | ms | C_5V |
| Ersatzwiderstand des 5-V-Wandlereingangs (Elko, Verpolschutz-MOSFET, Filterdrossel) | 50 | 90 | 250 | mΩ | µs | ESR_5V |
| Reiheninduktivität im 5-V-Wandlereingang (Streuung der Filterdrossel LF1) | 0,3 | 2 | 10 | µH | µs | L_5V |
| Eingangskapazität PC-Wandler (8 bis 55 V auf 12 V, 200 W, ohne Typenschild) | 100 | 470 | 1000 | µF | ms | C_PC |
| Ersatzwiderstand dazu | 20 | 50 | 200 | mΩ | µs | ESR_PC |
| Reiheninduktivität im PC-Wandlereingang | 0,02 | 0,05 | 5 | µH | µs | L_PC |
| Fahrantrieb ESS23-RS20, je Stück (2 Stück) | 182 | 202,4 | 243 | µF | ms | C_ESS23 |
| Gelenkantrieb RobStride RS02, je Stück (8 Stück) | 100 | 286 | 470 | µF | ms | C_RS02 |
| Gelenkantrieb RobStride RS00, je Stück (4 Stück) | 47 | 72 | 220 | µF | ms | C_RS00 |
| gesamte Kapazität am Motion-Bus, alles angeschlossen | 2508 | 4330,8 | 6670 | µF | ms | C_MOTORBUS |
| Schleifeninduktivität je Meter Doppelleitung | 0,55 | 0,75 | 1,5 | µH/m | schnell | KABEL_L_JE_M |
| Lufttemperatur im Gehäuse nahe der Platine | 25 | 40 | 60 | °C | Dauer | LUFT_T |
| Wärmeübergang je Seite einschließlich Strahlung, bezogen auf die Luft nahe der Platine | 4 | 7 | 12 | W/(m²·K) | Dauer | H_LUFT |
| Kurzschluss an einer M5-Klemme (J3/J4), Induktivität der Fehlerstelle | 5 | 30 | 100 | nH | 1 µs bis 0,5 ms | FEHLER_KLEMME_L |
| Kurzschluss an einer M5-Klemme, Widerstand der Fehlerstelle | 0,5 | 2 | 10 | mΩ | alle | FEHLER_KLEMME_R |
| Kurzschluss im Kabel, Widerstand der Fehlerstelle (zusätzlich zur Leitung bis dorthin) | 0,5 | 5 | 50 | mΩ | alle | FEHLER_KABEL_R |
| Kurzschluss am Systembus auf der Platine (gerissener Kondensator, durchlegierte Diode), Induktivität | 2 | 15 | 100 | nH | 1 µs bis 0,5 ms | FEHLER_SYSBUS_L |
| Kurzschluss am Systembus auf der Platine, Widerstand | 1 | 3 | 15 | mΩ | alle | FEHLER_SYSBUS_R |

## Innenwiderstand der Quelle nach Zustand (mΩ, Akku mit BMS, Sicherung, 2 × 0,6 m Kabel, Klemmen)

| Zeitbereich | neu 25 °C | neu 0 °C | gealtert 25 °C | gealtert 0 °C |
|---|---|---|---|---|
| 1 µs bis 0,5 ms | 24 / 41 / 82 | 26 / 48 / 102 | 24 / 46 / 116 | 26 / 55 / 148 |
| 0,5 bis 100 ms | 25 / 46 / 102 | 35 / 69 / 194 | 25 / 61 / 179 | 35 / 95 / 364 |
| 0,1 bis 10 s | 29 / 56 / 122 | 40 / 87 / 238 | 29 / 76 / 219 | 40 / 121 / 452 |

## Drei fertige Rechensätze

| | KS_HART | TYP | KS_WEICH |
|---|---|---|---|
| zweck | größte Kurzschlussströme, größte negative Spitzen am Bus | wahrscheinlicher Fall | größte Überschwinger beim Abschalten, langsame Kurzschlüsse |
| U0_V | 42,0 | 42,0 | 42,0 |
| R_quelle_mOhm | 23,9 | 40,8 | 81,6 |
| L_quelle_uH | 0,56 | 0,96 | 2,22 |
| C_PC_uF | 1000 | 470 | 100 |
| ESR_PC_mOhm | 20 | 50 | 200 |
| L_PC_uH | 0,02 | 0,05 | 5 |
| C_5V_uF | 816 | 680 | 544 |
| ESR_5V_mOhm | 50 | 90 | 250 |
| L_5V_uH | 0,3 | 2 | 10 |

## Alle Größen mit Quelle und Rechenweg

| Kennung | Größe | min / typ / max | Einheit | Zeitbereich | Art | Quelle | Rechenweg |
|---|---|---|---|---|---|---|---|
| AKKU_U0 | Leerlaufspannung des Akkus (10 Zellen in Reihe) | 27,5 / 37 / 42 | V | Dauer | Vorgabe | requirements.yaml BAT-001; Produktseite Art. 36175 (nachgeladen/F07) | 42,0 V = Ladeschluss 4,20 V je Zelle; einige Minuten nach dem Laden 41,5 bis 41,8 V. Kurzschluss- und Stoppfälle mit 42,0 V rechnen. |
| ZELLE_R_AC | eine Zelle 18650, rund 2,5 Ah: Wechselstromwiderstand 1 kHz, neu, 25 °C | 12 / 20 / 40 | mΩ | 1 µs bis 0,5 ms | Datenblatt/Messung | Hochstromzellen: Samsung 25R S. 3 und 5 (13,2 ±2, Grenze 18), Sony VTC5 S. 1 (13,0 typ.), Landinger 2021 Tab. 4 (25R 12,6; VTC5 11,9 gemessen), EVE 25P (≤15). 3C-Zellen: DMEGC INR18650-26E Nr. 3.10 (<25), EVE ICR18650/26V 7.4 (≤30). Energiezelle: Samsung ICR18650-26J 33 bis 47 (Landinger Diss. 4.2) | Die Händlerangabe 50 A dauernd bedeutet 7,1 A je Zelle, also knapp 3C. Dazu passen 3C-Zellen mit 2,5 bis 2,6 Ah (höchstens 7,5 bis 7,8 A); ihr Höchstwert ist 25 bis 30 mΩ, der wahrscheinliche Wert rund 0,75 davon = 20 mΩ. Kleinster Wert: Hochstromzelle. Größter Wert: Energiezelle, die mit 7,1 A schon überlastet wäre. |
| F_T_AC | Faktor Kälte auf den Wechselstromanteil, 0 °C gegen 25 °C | 1,15 / 1,25 / 1,35 | - | 1 µs bis 1 ms | Messung (fremde Zelle) | Ludwig u. a., J. Power Sources 490 (2021) 229523, Bild 3a: 1 ms: 0,75/0,78/0,833/0,905 bei 40/30/20/10 °C; Landinger 2021, 4.2 | Fortschreibung der Stufen auf 0 °C: rund 1,005; bezogen auf 0,805 bei 25 °C = 1,25. |
| F_A_AC | Faktor Alterung auf den Wechselstromanteil | 1 / 1,2 / 1,6 | - | 1 µs bis 1 ms | Datenblatt/Annahme | Samsung 25R S. 13: 50 Tage bei 60 °C: 13,2 -> 15,3 mΩ (1,16) bei 92 % Restkapazität | typ. = nach rund 1 bis 2 Jahren; max. = Lebensende bei 70 bis 80 % Kapazität (Annahme). |
| F_DC_MS | Gleichstrom- zu Wechselstromwiderstand der Zelle, 1 bis 100 ms | 1,09 / 1,17 / 1,35 | - | 1 bis 100 ms | Messung (fremde Zelle) | Ludwig 2021 Bild 3a/3b/4a: MJ1 25 °C 32,2/34,6/35,7 mΩ bei 1/10/100 ms; Landinger 2021 Tab. 4: MJ1 29,5 mΩ | 32,2/29,5 = 1,09; 34,6/29,5 = 1,17; 35,7/29,5 = 1,21. Hochstromzellen haben einen größeren Anteil Ladungsübergang, daher max. 1,35. |
| F_DC_S | Gleichstrom- zu Wechselstromwiderstand der Zelle, 1 bis 10 s | 1,3 / 1,55 / 1,7 | - | 1 bis 10 s | Datenblatt/Messung | Samsung 25R S. 3/5: 22,15/13,2 = 1,68; S. 13: 20,2/13,2 = 1,53; Ludwig 2021 Tab. 1: 45,3 mΩ bei 10 s / 29,5 = 1,54; Bild 3c: 38,4/29,5 = 1,30 bei 1 s | Verhältnis direkt aus den Messwerten. |
| F_T_DC | Faktor Kälte auf den Gleichstromwiderstand, 0 °C gegen 25 °C | 1,5 / 1,7 / 2,2 | - | 10 ms bis 10 s | Messung (fremde Zelle) | Ludwig 2021 Bild 4a (100 ms, 55 % Ladung): 32/34/38/46 mΩ bei 40/30/20/10 °C | Verdopplung des Zuwachses je 10 K: R = 30 + 16·2^((10-T)/10); 0 °C: 62 mΩ, 25 °C: 35,7 mΩ -> 1,74. Bild 3b (10 ms): 1,56; Bild 3c/3i: 1,67. |
| F_A_DC | Faktor Alterung auf den Gleichstromwiderstand | 1 / 1,45 / 2 | - | 10 ms bis 10 s | Datenblatt/Annahme | Samsung 25R S. 13: 50 Tage bei 60 °C: 20,2 -> 29,3 mΩ (1,45) bei 92 % Restkapazität | max. = Lebensende (Verdopplung, übliche Definition). |
| F_SOC_DC | Faktor niedriger Ladezustand (5 %) auf den Gleichstromwiderstand | 1,3 / 1,45 / 2 | - | 10 ms bis 10 s | Messung (fremde Zelle) | Ludwig 2021 Bild 4a: 51,5 gegen 35,7 mΩ (100 ms); Bild 3c bei 10 °C bis 2,2 | nur für Unterspannungsfälle; bei vollem Akku 1,0 bis 1,2. |
| BMS_R | BMS 50 A: Schalttransistoren, Messwiderstand, Bahnen | 1,5 / 4 / 10 | mΩ | alle | Datenblatt (Beispiel) | JBD SP22S003 S. 4: Schleifenwiderstand ≤10 mΩ (40 bis 100 A, gemeinsamer Anschluss) | Höchstwert aus dem Datenblatt; bei getrennten Anschlüssen liegt nur eine Transistorgruppe im Entladeweg, daher typ. 4 und min. 1,5 mΩ (Annahme). |
| VERBINDER_R | Zellverbinder und Schweißpunkte im Pack | 0,8 / 2 / 5 | mΩ | alle | gerechnet | Nickelband 0,15 x 8 mm, 20 mm je Übergang, 6,99e-8 Ω·m (Stahl vernickelt rund doppelt) | 6,99e-8·0,02/(0,15e-3·8e-3) = 1,17 mΩ je Zelle, durch 7 = 0,17 mΩ je Übergang, x 11 Übergänge = 1,8 mΩ; Schweißpunkte 0,3 mΩ je Stück: 2·0,3/7·10 = 0,9 mΩ. |
| SICHERUNG_R | 60-A-Sicherung einschließlich Halter | 0,75 / 1 / 1,6 | mΩ | alle | Datenblatt | Littelfuse BF1 58 V (142.xxxx.5602) S. 2: kalt 0,75 mΩ, 75 mV bei 60 A = 1,25 mΩ warm; MIDI 70 V (4998060) S. 2: 0,94 mΩ, 81 mV bei 60 A = 1,35 mΩ | kalt für schnelle Vorgänge, warm für Dauerstrom, dazu 0 bis 0,25 mΩ Schraubkontakte. |
| KABEL_AKKU_R | Akkukabel 2 x 0,6 m, 6 mm², feindrähtig | 3,3 / 4 / 4,9 | mΩ | alle | gerechnet | IEC 60228 Klasse 5, 6 mm²: 3,30 mΩ/m bei 20 °C (aus Fachkenntnis; Gegenprobe 17,24/6·1,1 = 3,2); externe Stückliste EXT_AKKUKABEL | 1,2 m · 3,30 = 3,96 mΩ; min. 2 x 0,5 m; max. 60 °C (x 1,157) und 2 x 0,64 m. |
| KONTAKTE_R | Akkustecker, Kabelschuhe an Halter und Platine | 0,4 / 1,2 / 3 | mΩ | alle | Annahme | kein Datenblatt; übliche Werte: Stecker 0,2 bis 0,6 mΩ je Pol, verschraubter Kabelschuh 0,05 bis 0,2 mΩ | 2 Pole Stecker + 6 Schraubkontakte. |
| R_QUELLE_US_neu_25C | Innenwiderstand der Quelle an J1/J2 für Mikrosekunden, neu, 25 °C | 23,9 / 40,8 / 81,6 | mΩ | 1 µs bis 0,5 ms | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_T_AC, F_A_AC) |
| R_QUELLE_US_neu_0C | Innenwiderstand der Quelle an J1/J2 für Mikrosekunden, neu, 0 °C | 26,5 / 47,9 / 101,6 | mΩ | 1 µs bis 0,5 ms | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_T_AC, F_A_AC) |
| R_QUELLE_US_alt_25C | Innenwiderstand der Quelle an J1/J2 für Mikrosekunden, gealtert, 25 °C | 23,9 / 46,5 / 115,9 | mΩ | 1 µs bis 0,5 ms | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_T_AC, F_A_AC) |
| R_QUELLE_US_alt_0C | Innenwiderstand der Quelle an J1/J2 für Mikrosekunden, gealtert, 0 °C | 26,5 / 55,1 / 147,9 | mΩ | 1 µs bis 0,5 ms | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_T_AC, F_A_AC) |
| R_QUELLE_MS_neu_25C | Innenwiderstand der Quelle an J1/J2 für Millisekunden, neu, 25 °C | 25,4 / 45,6 / 101,6 | mΩ | 0,5 bis 100 ms | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_DC_MS, F_T_DC, F_A_DC) |
| R_QUELLE_MS_neu_0C | Innenwiderstand der Quelle an J1/J2 für Millisekunden, neu, 0 °C | 34,8 / 69 / 194,2 | mΩ | 0,5 bis 100 ms | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_DC_MS, F_T_DC, F_A_DC) |
| R_QUELLE_MS_alt_25C | Innenwiderstand der Quelle an J1/J2 für Millisekunden, gealtert, 25 °C | 25,4 / 60,7 / 178,8 | mΩ | 0,5 bis 100 ms | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_DC_MS, F_T_DC, F_A_DC) |
| R_QUELLE_MS_alt_0C | Innenwiderstand der Quelle an J1/J2 für Millisekunden, gealtert, 0 °C | 34,8 / 94,6 / 363,9 | mΩ | 0,5 bis 100 ms | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_DC_MS, F_T_DC, F_A_DC) |
| R_QUELLE_S_neu_25C | Innenwiderstand der Quelle an J1/J2 für Sekunden, neu, 25 °C | 29 / 56,5 / 121,6 | mΩ | 0,1 bis 10 s | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_DC_S, F_T_DC, F_A_DC) |
| R_QUELLE_S_neu_0C | Innenwiderstand der Quelle an J1/J2 für Sekunden, neu, 0 °C | 40,2 / 87,5 / 238,2 | mΩ | 0,1 bis 10 s | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_DC_S, F_T_DC, F_A_DC) |
| R_QUELLE_S_alt_25C | Innenwiderstand der Quelle an J1/J2 für Sekunden, gealtert, 25 °C | 29 / 76,4 / 218,8 | mΩ | 0,1 bis 10 s | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_DC_S, F_T_DC, F_A_DC) |
| R_QUELLE_S_alt_0C | Innenwiderstand der Quelle an J1/J2 für Sekunden, gealtert, 0 °C | 40,2 / 121,4 / 451,9 | mΩ | 0,1 bis 10 s | gerechnet | Einzelwerte oben | Summe je Spalte: 10/7 · ZELLE_R_AC · Faktoren + BMS_R + VERBINDER_R + SICHERUNG_R + KABEL_AKKU_R + KONTAKTE_R (Faktoren F_DC_S, F_T_DC, F_A_DC) |
| R_QUELLE_US | RECHENWERT Innenwiderstand der Quelle an J1/J2 für Mikrosekunden (Kurzschluss, Abschaltspitzen) | 23,9 / 40,8 / 147,9 | mΩ | 1 µs bis 0,5 ms | gerechnet | Einzelwerte oben | min. = beste Zelle neu bei 25 °C, typ. = 3C-Zelle neu bei 25 °C, max. = schlechteste Zelle gealtert bei 0 °C. Obere Grenze für einen neuen Akku bei 25 °C: 82 mΩ. |
| R_QUELLE_MS | RECHENWERT Innenwiderstand der Quelle an J1/J2 für Millisekunden (Einschalten, Spannungseinbruch 20 ms) | 25,4 / 45,6 / 363,9 | mΩ | 0,5 bis 100 ms | gerechnet | Einzelwerte oben | wie R_QUELLE_US mit den Gleichstromfaktoren |
| R_QUELLE_S | RECHENWERT Innenwiderstand der Quelle an J1/J2 für Sekunden (Überlast, Ruhespannungsrechnung der Firmware) | 29 / 56,5 / 451,9 | mΩ | 0,1 bis 10 s | gerechnet | Einzelwerte oben | wie R_QUELLE_US mit den Gleichstromfaktoren; neu/gealtert bei 25 °C typ. 56/76 mΩ, bei 0 °C 87/121 mΩ. Der Startwert der Firmware (80 mΩ) liegt dazwischen. |
| L_PACK | Induktivität des Akkupacks (Schleife durch 10 Zellgruppen, Wickelanteil der Zellen) | 0,172 / 0,321 / 0,705 | µH | 1 µs bis 1 ms | gerechnet/Messung | Geometrie 290 x 118 x 70 mm (Produktseite), rechnungen/W02_L_quelle.txt; Wickelanteil je Zelle 14,8 bis 226,8 nH (Landinger 2021 Tab. 4, 25R 38,6; Dissertation 26J 130 bis 140) | geometrische Schleife 0,14/0,20/0,38 µH + 10/7 · Lcc (22/81,5/227 nH) |
| L_KABEL_AKKU_ENG | Akkukabel 2 x 0,6 m eng verlegt | 0,32 / 0,428 / 0,602 | µH | schnell | gerechnet | rechnungen/W02_L_quelle.txt | Zweidrahtleitung, Leiterradius 1,7 mm, Achsabstand 6,5 / 10 / 20 mm (Zusage des Projektinhabers: eng nebeneinander) |
| L_KABEL_AKKU_10CM | Akkukabel 2 x 0,6 m mit 10 cm Abstand | 0,855 / 1,092 / 1,429 | µH | schnell | gerechnet | rechnungen/W02_L_quelle.txt | wie vor, Abstand 5 / 10 / 20 cm |
| L_HALTER | Sicherungshalter, Anschlussleitung des Akkus, Aufweitung an J1/J2 | 0,068 / 0,206 / 0,425 | µH | schnell | gerechnet | rechnungen/W02_L_quelle.txt | Ausbuchtung 60x20 / 100x40 / 150x60 mm und Anschlussleitung 0 / 0,1 / 0,3 m |
| L_QUELLE | RECHENWERT Induktivität der Quelle an J1/J2 (ohne Platine) | 0,56 / 0,955 / 2,221 | µH | 1 µs bis 1 ms | gerechnet | Summe der drei Teile | min./typ. mit eng verlegtem Kabel, max. mit 10 cm Abstand. Mit typischem Pack und 10 cm Abstand: 1.62 µH. Die Platineninduktivität (J1 bis Systembus und zurück) kommt aus den Feldrechnungen der Platine hinzu, sie ist hier nicht enthalten. |
| C_QUELLE | Kapazität an der Quelle vor J1 | 0 / 0 / 0 | µF | - | Annahme | BMS mit einigen 100 nF bis 1 µF, Zellen verhalten sich ab 2 kHz induktiv (Landinger) | keine Stützkapazität ansetzen |
| BMS_OC1 | BMS Überstrom Stufe 1 (Beispiel 50-A-Ausführung) | 60 / 70 / 80 | A | 7 bis 13 s | Datenblatt (Beispiel) | JBD SP22S003 S. 5 und 7, Zeile 50 A: 70 ±10 A, 7/10/13 s | Beispiel; das verbaute BMS ist unbekannt, Projektvorgabe: 150 A für mindestens 1 s (A21). |
| BMS_OC2 | BMS Überstrom Stufe 2 (Beispiel) | 120 / 140 / 160 | A | 8 / 320 / 640 ms | Datenblatt (Beispiel) | wie vor: 140 ±20 A | wie vor |
| BMS_SC | BMS Kurzschluss (Beispiel) | 560 / 700 / 840 | A | 70 / 200 / 400 µs | Datenblatt (Beispiel) | wie vor: 700 ±140 A, 70/200/400 µs | Bei R_QUELLE_US typ. fließen an J1 höchstens 42 V/41 mΩ = 1030 A; das BMS kann bei einem Kurzschluss vor dem Hauptschalter nach 70 bis 400 µs selbst trennen. |
| SICHERUNG_I2T | Schmelzintegral der 60-A-Sicherung | 6800 / 11500 / 16200 | A²s | < 0,1 s | Datenblatt (typisch) | MIDI 70 V S. 2: 6800; BF1 58 V S. 2: 16 200 | typ. = Mitte; beide Werte sind Mittelwerte, Streuung nicht angegeben. |
| SICHERUNG_T_300 | Auslösezeit bei 180 A (300 %) | 0,3 / 1,2 / 4 | s | - | Datenblatt | BF1 S. 3: 0,3 bis 3 s; MIDI S. 3: 0,3 bis 4 s | typ. = geometrisches Mittel |
| SICHERUNG_T_200 | Auslösezeit bei 120 A (200 %) | 1 / 10 / 100 | s | - | Datenblatt | BF1 S. 3: 3 bis 100 s; MIDI S. 3: 1 bis 50 s | typ. = geometrisches Mittel |
| C_LIFT | Eingangskapazität Lift-Wandler | 404 / 410 / 416 | µF | ms | Messung (Projektinhaber) | externe Stückliste EXT_WANDLER_LIFT: 404 bis 416 µF | gemessen; Verfahren und Temperatur nicht angegeben, über Temperatur und Alter ±20 % zusätzlich ansetzen |
| ESR_LIFT | Ersatzwiderstand dazu | 20 / 60 / 250 | mΩ | µs | Annahme | Elko 100 V, 390 bis 470 µF: NCC KYC/KZN 25 bis 33 mΩ (100 kHz, 20 °C); einfache Reihen tan δ 0,08 bei 120 Hz | min. = guter Elko mit Keramik parallel, max. = einfacher Elko kalt |
| C_5V | Eingangskapazität 5-V-Wandler Mean Well DDR-30L-5 | 544 / 680 / 816 | µF | ms | Datenblatt | Prüfbericht DDR-30L-5 S. 5: „Input Capacitor Voltage C5 Rated 680 µ/80 V“ (nachgeladen/MeanWell_DDR-30L-5-rpt.pdf) | 680 µF ±20 %. Gegenprobe Haltezeit: 48 V · 0,6918 A · 21,8 ms = 0.724 J, bis 17 V: 719 µF. Frühere Annahmen (B16: 100 µF mit PC zusammen, T04: 47 bis 330 µF) sind damit überholt. |
| ESR_5V | Ersatzwiderstand des 5-V-Wandlereingangs (Elko, Verpolschutz-MOSFET, Filterdrossel) | 50 / 90 / 250 | mΩ | µs | Annahme | Elko 80 V/680 µF rund 25 bis 40 mΩ (NCC KZN S. 2: 470 µF/80 V 33 bis 36 mΩ), MOSFET 20 bis 40 mΩ, Filter LF1/L1 10 bis 30 mΩ | Summe; Verpolschutz „by internal MOSFET“ (Datenblatt S. 2) |
| L_5V | Reiheninduktivität im 5-V-Wandlereingang (Streuung der Filterdrossel LF1) | 0,3 / 2 / 10 | µH | µs | Annahme | Blockschaltbild DDR-30 S. 3 (EMI-Filter), Prüfbericht nennt LF1 | Streuinduktivität stromkompensierter Drosseln üblich 0,5 bis 1 % der Hauptinduktivität von 0,2 bis 1 mH; min. = keine wirksame Drossel |
| UVLO_5V | 5-V-Wandler: Einschalten ab / Ausschalten unter | 17 / 18 / 18 | V | - | Datenblatt | DDR-30-SPEC S. 2: ein ≥18 V, aus ≤17 V | direkt |
| ILAST_5V | Leistungsaufnahme 5-V-Zweig (akkuseitig) | 3 / 12 / 34 | W | Dauer | gerechnet | 5 V/6 A mit 88 % (Prüfbericht S. 4) | Logik 0,5 A und LED 1 bis 5 A; max. = 30 W/0,88 |
| C_PC | Eingangskapazität PC-Wandler (8 bis 55 V auf 12 V, 200 W, ohne Typenschild) | 100 / 470 / 1000 | µF | ms | Annahme | kein Datenblatt; Rippelstrom bei 12 V/5,4 A und Tastgrad 0,29: 2,5 A, bei 200 W 7,6 A: verlangt mindestens rund 2 x 220 µF oder Keramik | min. = ein Elko 100 µF mit Keramik, typ. = 470 µF oder 2 x 220 µF, max. = 2 x 470 µF; Messung vorgeschrieben (rechnungen/W02_messvorschriften.md) |
| ESR_PC | Ersatzwiderstand dazu | 20 / 50 / 200 | mΩ | µs | Annahme | Elko 63 V: NCC KZN 470 µF/63 V rund 32 mΩ, einfache Ware bis 150 mΩ | typ. = ein guter Elko mit Leiterbahn |
| L_PC | Reiheninduktivität im PC-Wandlereingang | 0,02 / 0,05 / 5 | µH | µs | Annahme | einfache Module haben keine Eingangsdrossel | nur Bahnen; max. mit Drossel |
| ILAST_PC | Leistungsaufnahme PC-Zweig (akkuseitig) | 25 / 35 / 65 | W | Dauer | Vorgabe | requirements.yaml PC-002 (25 W gemessen, 65 W Grenze) | direkt |
| C_BUS_PLATINE | C312 und C313 auf der Platine | 752 / 940 / 1128 | µF | ms | Datenblatt | EKYC101ELL471MK35S, 2 x 470 µF ±20 % | direkt |
| ESR_BUS_PLATINE | Ersatzwiderstand C312 parallel C313 | 6 / 10 / 25 | mΩ | µs | Datenblatt | NCC KYC S. 2: ≤25 mΩ je Stück bei 100 kHz, 20 °C | Höchstwert 12,5 mΩ für beide; typ. 0,8 davon; kalt (-10 °C) rund doppelt |
| C_ESS23 | Fahrantrieb ESS23-RS20, je Stück (2 Stück) | 182 / 202,4 / 243 | µF | ms | Messung (Projektinhaber) | a3_einschalten_asf_ase.py Zeile 45 (2 x 202,4 µF, gemessen 2026-12-06, ENTSCHEIDUNGEN E2a) | gemessen; -10/+20 % für Temperatur und zweites Stück |
| C_RS02 | Gelenkantrieb RobStride RS02, je Stück (8 Stück) | 100 / 286 / 470 | µF | ms | Entwurfsangabe | a3_einschalten_asf_ase.py Zeile 45 (8 x 286 µF); Handbuch RS02 nennt keine Kapazität | typ. = Wert des Entwurfs, Herkunft nicht belegt; Bereich Annahme |
| C_RS00 | Gelenkantrieb RobStride RS00, je Stück (4 Stück) | 47 / 72 / 220 | µF | ms | Entwurfsangabe | wie vor (4 x 72 µF); Handbuch RS00 nennt keine Kapazität | wie vor |
| ESR_ANTRIEB | Ersatzwiderstand je Antrieb (Elko, Leiterbahn, Stecker XT30) | 20 / 60 / 300 | mΩ | µs | Annahme | kein Datenblatt | max. = Elko mit 50 V/63 V kalt |
| C_MOTORBUS | RECHENWERT gesamte Kapazität am Motion-Bus, alles angeschlossen | 2508 / 4330,8 / 6670 | µF | ms | gerechnet | Summe der Teile | 940 + 2·202,4 + 8·286 + 4·72 + 410 = 4331 µF. Nur Platine: 752/940/1128 µF; Platine und Lift 1156/1350/1544 µF. Davon sitzen nur 940 µF niederohmig auf der Platine; der Rest liegt hinter Kabeln (mΩ und µH der Leitungen beachten). |
| I_ANTRIEB_RUHE | Ruhestrom je Gelenkantrieb | 5 / 12 / 18 | mA | Dauer | Datenblatt | Handbuch RS00/RS02: standby ≤18 mA | 12 Gelenke: höchstens 0,22 A |
| I_RUECK | Rückspeisung aller Antriebe zusammen | 0 / 3 / 8,6 | A | ms bis s | Vorgabe | ENTSCHEIDUNGEN, Vorgabe Bremsfall 2026-12-07 | max. = Vorgabe, nicht technisch erzwungen |
| KABEL_L_JE_M | Schleifeninduktivität je Meter Doppelleitung | 0,55 / 0,75 / 1,5 | µH/m | schnell | gerechnet | mu0/pi·ln(D/r) | verdrillt oder aneinander 0,55 bis 0,60; locker im Bündel 0,75; Adern 5 cm auseinander 1,5 |
| KABEL_J3_LAENGE | Leitung an J3/J4 und J5/J6 (Armkabel je Seite, 4 mm²), einfache Länge | 0,5 / 1,2 / 2,5 | m | - | Annahme | Querschnitt: interfaces-and-layout.md Abschnitt 2; Länge in den Unterlagen nicht genannt | Roboter mit Lift; Wandler nahe der Platine |
| KABEL_J3_R | dazu Widerstand hin und zurück | 4,95 / 11,9 / 26,7 | mΩ | alle | gerechnet | IEC 60228 Klasse 5: 4,95 mΩ/m bei 20 °C | 2 · Länge · Belag; max. bei 40 °C Kabelschuhe je 0,1 mΩ zusätzlich |
| KABEL_J3_L | dazu Schleifeninduktivität | 0,275 / 0,9 / 3,75 | µH | schnell | gerechnet | KABEL_L_JE_M | Länge · Belag |
| KABEL_J7_LAENGE | Leitung an J7 (Fahrantrieb, 1,5 mm²), einfache Länge | 0,3 / 0,8 / 1,5 | m | - | Annahme | Querschnitt: interfaces-and-layout.md Abschnitt 2; Länge in den Unterlagen nicht genannt | Roboter mit Lift; Wandler nahe der Platine |
| KABEL_J7_R | dazu Widerstand hin und zurück | 7,98 / 21,3 / 43,1 | mΩ | alle | gerechnet | IEC 60228 Klasse 5: 13,3 mΩ/m bei 20 °C | 2 · Länge · Belag; max. bei 40 °C Stecker je Pol 1 bis 5 mΩ zusätzlich |
| KABEL_J7_L | dazu Schleifeninduktivität | 0,165 / 0,6 / 2,25 | µH | schnell | gerechnet | KABEL_L_JE_M | Länge · Belag |
| KABEL_J8_LAENGE | Leitung an J8 (Lift-Wandler, 1,0 mm²), einfache Länge | 0,2 / 0,6 / 1,5 | m | - | Annahme | Querschnitt: interfaces-and-layout.md Abschnitt 2; Länge in den Unterlagen nicht genannt | Roboter mit Lift; Wandler nahe der Platine |
| KABEL_J8_R | dazu Widerstand hin und zurück | 7,8 / 23,4 / 63,2 | mΩ | alle | gerechnet | IEC 60228 Klasse 5: 19,5 mΩ/m bei 20 °C | 2 · Länge · Belag; max. bei 40 °C Stecker je Pol 1 bis 5 mΩ zusätzlich |
| KABEL_J8_L | dazu Schleifeninduktivität | 0,11 / 0,45 / 2,25 | µH | schnell | gerechnet | KABEL_L_JE_M | Länge · Belag |
| KABEL_J9_LAENGE | Leitung an J9 (PC-Wandler, 0,75 mm²), einfache Länge | 0,2 / 0,5 / 1 | m | - | Annahme | Querschnitt: interfaces-and-layout.md Abschnitt 2; Länge in den Unterlagen nicht genannt | Roboter mit Lift; Wandler nahe der Platine |
| KABEL_J9_R | dazu Widerstand hin und zurück | 10,4 / 26 / 56,2 | mΩ | alle | gerechnet | IEC 60228 Klasse 5: 26,0 mΩ/m bei 20 °C | 2 · Länge · Belag; max. bei 40 °C Stecker je Pol 1 bis 5 mΩ zusätzlich |
| KABEL_J9_L | dazu Schleifeninduktivität | 0,11 / 0,375 / 1,5 | µH | schnell | gerechnet | KABEL_L_JE_M | Länge · Belag |
| KABEL_J10_LAENGE | Leitung an J10 (5-V-Wandler Eingang, 0,75 mm²), einfache Länge | 0,2 / 0,5 / 1 | m | - | Annahme | Querschnitt: interfaces-and-layout.md Abschnitt 2; Länge in den Unterlagen nicht genannt | Roboter mit Lift; Wandler nahe der Platine |
| KABEL_J10_R | dazu Widerstand hin und zurück | 10,4 / 26 / 56,2 | mΩ | alle | gerechnet | IEC 60228 Klasse 5: 26,0 mΩ/m bei 20 °C | 2 · Länge · Belag; max. bei 40 °C Stecker je Pol 1 bis 5 mΩ zusätzlich |
| KABEL_J10_L | dazu Schleifeninduktivität | 0,11 / 0,375 / 1,5 | µH | schnell | gerechnet | KABEL_L_JE_M | Länge · Belag |
| KABEL_J11_LAENGE | Leitung an J11 (5-V-Wandler Ausgang, 1,0 mm²), einfache Länge | 0,2 / 0,5 / 1 | m | - | Annahme | Querschnitt: interfaces-and-layout.md Abschnitt 2; Länge in den Unterlagen nicht genannt | Roboter mit Lift; Wandler nahe der Platine |
| KABEL_J11_R | dazu Widerstand hin und zurück | 7,8 / 19,5 / 42,1 | mΩ | alle | gerechnet | IEC 60228 Klasse 5: 19,5 mΩ/m bei 20 °C | 2 · Länge · Belag; max. bei 40 °C Stecker je Pol 1 bis 5 mΩ zusätzlich |
| KABEL_J11_L | dazu Schleifeninduktivität | 0,11 / 0,375 / 1,5 | µH | schnell | gerechnet | KABEL_L_JE_M | Länge · Belag |
| KABEL_J12_LAENGE | Leitung an J12 (Widerstandsbank, 1,5 mm²), einfache Länge | 0,2 / 0,6 / 1,5 | m | - | Annahme | Querschnitt: interfaces-and-layout.md Abschnitt 2; Länge in den Unterlagen nicht genannt | Roboter mit Lift; Wandler nahe der Platine |
| KABEL_J12_R | dazu Widerstand hin und zurück | 5,32 / 16 / 43,1 | mΩ | alle | gerechnet | IEC 60228 Klasse 5: 13,3 mΩ/m bei 20 °C | 2 · Länge · Belag; max. bei 40 °C Stecker je Pol 1 bis 5 mΩ zusätzlich |
| KABEL_J12_L | dazu Schleifeninduktivität | 0,11 / 0,45 / 2,25 | µH | schnell | gerechnet | KABEL_L_JE_M | Länge · Belag |
| BANK_L | Widerstandsbank 2 x 8,2 Ω: Induktivität der Widerstände ohne Leitung | 0,5 / 5 / 15 | µH | µs | Annahme | Vishay RH100 drahtgewickelt, kein Wert im Datenblatt; Ausführung NH100 induktionsarm | zwei Widerstände parallel |
| LUFT_T | Lufttemperatur im Gehäuse nahe der Platine | 25 / 40 / 60 | °C | Dauer | Annahme | Entwurf rechnet eingebaut mit 40 °C; Raum 20 bis 30 °C | max.: 35 °C Raum und 25 K Eigenerwärmung (PC, Bank, Wandler im selben Gehäuse); eine Messung am Gerät fehlt |
| H_LUFT | Wärmeübergang je Seite einschließlich Strahlung, bezogen auf die Luft nahe der Platine | 4 / 7 / 12 | W/(m²·K) | Dauer | gerechnet | freie Konvektion nach Lehrbuch (Nu = 0,59/0,54/0,27·Ra^0,25), Emissionsgrad Lötstopplack 0,9 | Konvektion bei 30 K: senkrecht 4.4, liegend oben 5.7, unten 2.8; Strahlung gegen Flächen auf Lufttemperatur 7.3. max. = frei im Raum senkrecht (12), typ. = Strahlung zur Hälfte (warme Wände), min. = enges Gehäuse, Unterseite liegend, warme Wände. Der Entwurf rechnet mit 5 W/(m²·K) und 40 °C; das liegt auf der ungünstigen Seite, ist aber nicht der ungünstigste Fall. |
| T_KUEHL_FET | Fahnentemperatur der MOSFETs zu Beginn eines Fehlers | 25 / 60 / 97 | °C | - | Annahme | Wärmemodell des Entwurfs (50 A, 40 °C): bis 97 °C; Kaltstart 25 °C | typ. = 40 °C Luft und mittlere Last |
| FEHLER_KLEMME_L | RECHENWERT Kurzschluss an einer M5-Klemme (J3/J4), Induktivität der Fehlerstelle | 5 / 30 / 100 | nH | 1 µs bis 0,5 ms | Annahme | Mittenabstand J3–J4 52 mm, J5–J4 34 mm (modell/platine_bauteile.json); Schleifen von B05 (5 nH), B05X (13 nH) und B16 (20 bis 50 nH) | min. = Werkzeug liegt flach auf beiden Klemmen, typ. = Kabelschuh oder Schraubendreher im Bogen von 5 bis 6 cm, max. = loser Draht von 10 cm |
| FEHLER_KLEMME_R | RECHENWERT Kurzschluss an einer M5-Klemme, Widerstand der Fehlerstelle | 0,5 / 2 / 10 | mΩ | alle | Annahme | Kontaktwiderstand Kupfer auf Zinn unter Druck 0,1 bis 1 mΩ, Schraubendreherspitze einige mΩ | ohne Lichtbogen; ein Lichtbogen wirkt wie 20 bis 30 V Gegenspannung und ist milder |
| FEHLER_KABEL_R | RECHENWERT Kurzschluss im Kabel, Widerstand der Fehlerstelle (zusätzlich zur Leitung bis dorthin) | 0,5 / 5 / 50 | mΩ | alle | Annahme | gequetschte Litzen: Berührung mehrerer Einzeldrähte | min. = verschweißt, max. = wenige Litzen |
| FEHLER_SYSBUS_L | RECHENWERT Kurzschluss am Systembus auf der Platine (gerissener Kondensator, durchlegierte Diode), Induktivität | 2 / 15 / 100 | nH | 1 µs bis 0,5 ms | Annahme | Baugröße 1210 bzw. SMC mit Anbindung 2 bis 15 nH; Drahtstück oder Messspitze bis 100 nH |  |
| FEHLER_SYSBUS_R | RECHENWERT Kurzschluss am Systembus auf der Platine, Widerstand | 1 / 3 / 15 | mΩ | alle | Annahme | durchlegierter Chip 1 bis 3 mΩ, gerissener Kondensator auch deutlich mehr ([K-011]: 0,45 bis 20 Ω, dann kein harter Kurzschluss) |  |

[K-011]: ../befunde/B03.md#k-011
