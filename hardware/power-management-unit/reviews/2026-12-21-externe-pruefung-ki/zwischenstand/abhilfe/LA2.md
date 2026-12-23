# LA2: gemeinsame Abhilfe für den Leistungsteil

Prüfer LA2, Verfahren: eigener Zeitschrittlöser (C und Python, ohne ngspice). Alle Spannungen gelten unmittelbar am Baustein. „Typisch“ ist ein Fall mit 42 V und mittleren Werten. „Ziehung“ ist der ungünstigste von 100 Fällen mit zufälligen Toleranzen. „Ecke“ ist der ungünstigste von 12 bis 18 Fällen, in denen alle Werte gleichzeitig am Rand liegen. „SOA-Ausnutzung“ ist der Strom im Transistor geteilt durch den zulässigen Strom; 1 ist die Grenze. Maschinenlesbar: `abhilfe/LA2_daten.json`.

## 1. Ergebnis

1. **Es gibt einen gemeinsamen Satz (Satz K).** Er braucht eine Layoutänderung. In 3 200 Ziehungen über 32 schnelle Ereignisse hält er alle absoluten Grenzwerte mit mindestens 10 % Reserve ein, bis auf drei Ausnahmen (Abschnitt 3).
2. **Kern ist ein Elko mit 220 µF/100 V am Systembus.** Allein genügt er nicht: Er erhöht den Strom, den das Motion-Gate beim Klemmenkurzschluss abschalten muss, von typisch 261 auf 661 A (Kurzschluss an J3 aus 45 A). Deshalb gehören 100 Ω an R7 bis R10 und 2,2 nF an C5 dazu.
3. **Ohne Kupferänderung gibt es einen kleineren Satz (Satz O).** Er beherrscht alle Stopps, Armkabel-Kurzschlüsse, Wackelkontakt und Rückspeisung. Er beherrscht **nicht** den Kurzschluss der Akkuzuleitung und den Kurzschluss auf dem Systembus der Platine; beim Kurzschluss unmittelbar an J3/J4 bleibt die Flanke an U2 zu steil.
4. **Keine einzelne bisherige Empfehlung genügt.** Mehrere verletzen allein einen anderen Grenzwert (Abschnitt 6).
5. **Die Firmware muss den Hochlauf abbrechen:** 12 A, Abtastung höchstens alle 0,2 ms, Nullabgleich vor jeder Freigabe, keine Bedingung an die Busspannung. Ohne diesen Abbruch hilft kein Bauteil gegen die Freigabe auf einen Kurzschluss.

| Lage | heute | mit Satz K |
|---|---|---|
| Stopp aus 25 bis 110 A: VS von U1, Grenze −1 V | bis −51 V (Ziehung), 2 bis 17 % außerhalb | mindestens +23,6 V |
| Stopp ohne Wandler am Prüfstand | bis −31 V (Ziehung), −53 V (Ecke), 8 bis 35 % außerhalb | mindestens +26,2 V |
| Überspannungstrennung von U3/U4 nach Stopp aus 45/60/80/110 A | 18/46/71/77 % | 0 % |
| Kurzschluss an J3/J4: SRC von U2, Grenze −30 V | −73 V typisch, 100 % außerhalb | −12 V typisch, −25 V Ziehung |
| Kurzschluss an J9: IN von U3/U4, Grenze 67 V | 68 V typisch, 85 V Ziehung | 46 V typisch, 48 V Ziehung |
| Kurzschluss auf dem Systembus: VS von U1 | −12 V typisch, 99 % außerhalb | +33 V typisch, +23 V Ziehung |
| Kurzschluss der Akkuzuleitung: VS von U1 | −77 V typisch, 100 % außerhalb | +27 V typisch, +21 V Ziehung |
| Einschalten auf Kurzschluss am Systembus: SOA-Ausnutzung Q1 bis Q3 | 1,44 typisch, 2,92 ungünstig | 0,40 typisch, 0,65 ungünstig |
| Freigabe auf Kurzschluss: SOA-Ausnutzung Q7/Q8 | 1,63 typisch, 3,92 ungünstig | 0,31 typisch, 0,65 ungünstig |

## 2. Empfohlener Satz K

Koordinaten in Millimetern (x\|y). „Frei“ heißt: kein Bauteilumriss auf der Oberseite; die Leiterbahnführung ist nicht geprüft.

| Nr. | Teil und Änderung | Wert, Toleranz, Spannung | Bauform, Beispiel | Ort | Art |
|---|---|---|---|---|---|
| K1 | **Elko am Systembus**, neuer Platz | 220 µF ±20 %, 100 V, höchstens 50 mΩ (20 °C, 100 kHz) | Ø 12,5 × 20 mm, Raster 5; EKYC101ELL221MK20S | Mitte (90,5\|101,5); Feld x 84–97, y 95–108 frei; SYS_BUS_P bis y ≈ 100, BATT_N bis y ≈ 103 verlängern | Layout |
| K2 | **Reihenwiderstand je C408, C409, C410**; Kondensatoren mit weicher Endkontaktierung | 0,20 Ω ±1 % | 1206 Metallband; WSL1206R2000FEA | übereinander bei x 97,7–101,2 / 102,8–106,3 / 118,8–122,3, y 89,9–102 (frei) | Layout |
| K3 | **C21, C26** größer, mit Reihenwiderstand | 4,7 µF ±10 %, 100 V X7S + 0,15 Ω ±1 % | 1210 + 1206; C3225X7S2A475K200AB, WSL1206R1500FEA | x 28,3–37,2 und x 78–86,8, je y 159–168 (frei) | Layout |
| K4 | **Klemmdiode am Akkueingang**, Kathode BATT_SENSED_P | 100 V, 15 A, 220 A für 10 ms | SMPC; V15P10-M3/H | Kathode (44,5\|70), Anode (40,5\|70) mit ≥ 8 Durchkontaktierungen 0,4 mm | Layout |
| K5 | **RC-Glied am Akkueingang** neben K4 | 2 × 4,7 µF/100 V X7S in Reihe + 0,33 Ω ±1 % | 1210, 2010; C3225X7S2A475K200AB, WSL2010R3300FEA | x 39,2–51, y 58–66,5 (frei) | Layout |
| K6 | **VS von U1**: 100 Ω, C1 am Pin, Diode MAIN_COMMON → VS, C2 größer | 100 Ω ±1 %; C1 1 µF/100 V X7R; 100 V/2 A; C2 2,2 µF/25 V X7R | 1206, 1206, SOD-123W, 1206; CRCW1206100RFKEAHP, C3216X7R2A105K160AA, PMEG10020ELRX, C1206C225K3RACTU | x 78,3–88, y 93–105 (frei) | Layout |
| K7 | **CS−, CS+, ISCP von U1** klemmen | CS− 2,2 Ω + Diode; CS+ kleine Diode am Pin; R23 = 100 Ω + 3,57 kΩ (0,1 %) mit kleiner Diode an der Mitte | 0805; PMEG10020ELRX, 2 × BAT46W-E3-08 | an U1.18 bis U1.20, freie Plätze ab (74,3\|104,6) | Layout |
| K8 | **Pin C von U1** klemmen, kein Kondensator | 10 Ω ±1 % + Diode 100 V/2 A | 0805, SOD-123W; PMEG10020ELRX | an U1.24 (68,75\|101,1) | Layout |
| K9 | C4 | 22 nF ±5 %, 50 V C0G | 0805; GRM21B5C1H223JA01L | C4 | Bestückung |
| K10 | C5 | 2,2 nF ±5 %, 50 V C0G | 0805; C0805C222J5GACTU | C5 | Bestückung |
| K11 | Kondensator an MAIN_EN | 1 nF ±5 %, 50 V C0G | 0805; C0805C102J5GACTU | auf R29 (65\|106) | Bestückung |
| K12 | R7 bis R10 | 100 Ω ±1 % | 0805; RC0805FR-07100RL | R7 bis R10 | Bestückung |
| K13 | R400 | 10 kΩ ±1 % | 0805; RC0805FR-0710KL | R400 | Bestückung |
| K14 | **CS−, CS+, ISCP von U2** mit RC nach Masse | CS− 4,99 Ω + 2 × 100 nF; CS+ und ISCP je 10 Ω + 100 nF (C0G, ±5 %, 100 V); R30 90,9 Ω, R31 39,2 kΩ, R32 2,80 kΩ (0,1 %); C11 10 nF, C12 680 pF | 1206/0805; C3216C0G2A104J160AC | (181,8\|94,4), (181,7\|97,9), (174,9\|103), (179\|96) | Layout |
| K15 | **U11**: R223 bis R225, Kondensatoren an IN+, IN−, VBUS | 100 Ω; 3 × 100 nF/100 V X7R | 0805; GCM21BR72A104KA37L | vorhandene Plätze und (30\|76,5) | Layout |
| K16 | **U30**: Widerstand vor IN/EN, C300, D64 | 100 Ω pulsfest; 4,7 µF/100 V X7S; 60 V/2 A Schottky | 1206, 1210, SOD-123W | bei (221\|167) | Layout |
| K17 | Q1, Q2, Q3, alle aus einer Rolle | PSMN1R0-100ASE | CCPAK1212, gleiches Lötbild; PSMN1R0-100ASEJ | Q1 bis Q3 | Bestückung |
| K18 | **Kupfer** an D2, D1, Messleitungen und Treiberleitungen | D2.2 ≥ 5 mm breit; D1.2 ≥ 8 Durchkontaktierungen; Fläche D1.1 nach x 23–30,5, y 61–67,8; Lagenwechsel an U1/U2 doppelt | – | D2 (108\|85), D1 (35\|70), U1, U2 | Layout |
| K19 | **Firmware**: Abbruch des Hochlaufs | 12 A, ≤ 0,2 ms, Nullabgleich, ohne Busbedingung, keine selbsttätige Wiederfreigabe | – | IMON von U2 | Firmware |
| K20 | **Eingang des PC-Wandlers** (Kabelbaum) | 330 µF ±20 %, 63 V, zusammen ≤ 470 µF | extern | hinter J9 | Bestückung |

Freiwillige Zusätze: R34 82 kΩ mit C400 100 nF C0G halbiert die Empfindlichkeit gegen Leckpfade (B05X-05); mit K19 bleibt die SOA-Ausnutzung bei höchstens 0,69. V15P10 statt D405/D406 und 0,47 Ω vor C22/C27 verkleinern die negative Spitze an J9/J10 von −14 auf −3 V typisch.

### Was fehlt ohne das jeweilige Teil

Gerechnet ist jeweils Satz K ohne dieses eine Teil (16 Ereignisse, je 24 Ziehungen und die Ecken; Anschlussnetze 14 Ereignisse).

| Ohne | Folge |
|---|---|
| K1 | U3/U4 trennen wegen Überspannung nach Stopp aus 45/110 A und Kurzschluss an J3 in 12/75/79 %; IN bis −1,6 V |
| K2 | IN von U3/U4 bis −0,9 V beim Kurzschluss auf dem Systembus |
| K3 (100 nF) | IN 71 V typisch, 77 V Ziehung, 145 V Ecke an J9; −4,5 V auf dem Systembus. 1 µF ohne Widerstand: −3,4 V und 94 V. 4,7 µF ohne Widerstand: −2,7 V |
| K4 | nur in der Ecke: OUT gegen VS −80 V, CAP gegen OUT 93 V (Kurzschluss der Akkuzuleitung) |
| K5 | OUT gegen VS −60 V (Ziehung), −72 V (Ecke) beim Kurzschluss der Akkuzuleitung |
| K6 | VS bis −3,8 V, Rücksetzen in 25 von 336 Ziehungen; nur ohne Diode: OUT gegen VS bis +15,3 V, steigt mit der Tiefe des Einbruchs |
| K7, K8 | CS− bis −1,2 V, CS+ gegen CS− bis 0,62 V; C bis −2,7 V |
| K9 (1 nF) | CS+ gegen CS− von U1 0,71 V (Ziehung), 2,1 V (Ecke) |
| K10 (1 nF) | U1 schaltet beim Kurzschluss an J3 aus 45 A in 54 statt 21 % mit ab |
| K11 | EN fällt beim Kurzschluss an J3 in 58 % unter 0,41 V |
| K12 (47/10 Ω) | SRC −49/−67 V typisch; Lawine in Q7/Q8 |
| K13 (4,7/2,2 kΩ) | PU/PD gegen SRC bis 14,9/15,6 V (Ziehung), 15,95/16,2 V (Ecke) |
| K14 | Flanke 297 V/µs typisch, 864 V/µs Ziehung; CS+ bis −2,8 V |
| K15, K16 | U11 bis −3,5 V; U30 bis −0,8 V |
| K17 | SOA-Ausnutzung 1,44 typisch beim Einschalten auf Kurzschluss; CS+ von U1 70,9 V (Ecke) |
| D2 | keine Änderung: D2 führt mit K1 in keinem verlangten Ereignis Strom |

## 3. Was Satz K einhält und was nicht

Vollständige Tabelle: Anhang A. **Ausnahmen in den Ziehungen:**

| Ereignis | Größe | Grenze | typisch / Ziehung / Ecke | Bewertung |
|---|---|---|---|---|
| Kurzschluss an J9 oder J10 | OUT von U3/U4 | −0,3 V | −14 / −16 / −19 V, unter 1 µs | nicht lösbar; keine Diode hält −0,3 V. TI fragen, Zusatz siehe oben |
| Wackelkontakt | OUT von U3/U4 | −0,3 V | +22 / −0,78 / −0,58 V, 1 % | hinnehmbar, D405/D406 leiten |
| Kurzschluss an J3/J4 | CS+ gegen CS− von U2 | 0,3 V | 0,80 / 1,2 / 1,4 V | 660 A an 0,5 mΩ ergeben allein 0,33 V. Strom ≤ 21 mA, Grenze 100 mA für 1 ms |
| Kurzschluss Systembus, J8, Armkabel 0,3 m | CS+ gegen CS− von U2 | 0,3 V | 0,83/0,28/0,28 V; bis 1,1 V | wie oben |

**Nur in der Ecke** (alle Werte gleichzeitig am Rand): SRC −57 V und V(DS) 113 V in Q7/Q8 beim Klemmenkurzschluss; CS+ gegen CS− von U1 0,46 V; PU/PD gegen SRC 15,1 V (Grenze 16 V); CS+ von U1 63,4 V (Grenze 70 V); OUT −0,59 V nach Stopp aus 110 A.

**Zusatzfall außerhalb der Liste:** Ein Kurzschluss unmittelbar an J1/J2 wird auch von Satz K nicht beherrscht (OUT gegen VS −82 V, C gegen A 107 V, Lawine in Q4 bis Q6). Dagegen hilft nur, den Fall auszuschließen: Klemmen abdecken, Leitungen getrennt und fest verlegen.

**Funktion:** U1 fällt nie unter die Rücksetzschwelle, EN nie unter 0,41 V. U3/U4 trennen bei Stopps ab 45 A weiter in 96 bis 100 % der Fälle für 0,65 bis 0,87 ms; das überbrückt K20. Bei 25 A sind es 10 statt 97 %.

## 4. Satz O ohne Kupferänderung

Nur Bestückung und Handarbeit auf vorhandenen Lötflächen. Die Lötstellen von Elko, RC-Glied und Klemmdiode sind für einen Prototyp gedacht, nicht für die Serie.

| Nr. | Änderung |
|---|---|
| O1 | C408, C409, C410 nicht bestücken; Elko 220 µF/100 V (EKYC101ELL221MK20S) liegend auf die Flächen von C409 (104,5\|92,3) löten und kleben |
| O2 | C21, C26: 4,7 µF/100 V in 1206 (C3216X7R2A475K160AC) oder bedrahtet; bei 42 V mindestens 1,5 µF wirksam, vorher messen |
| O3, O4 | an D1: 4,7 µF/100 V mit 0,33 Ω in Reihe; dazu Schottkydiode 100 V/5 A (SB5100), Kathode an BATT_FUSED_P |
| O5, O6 | R7 bis R10 100 Ω; R400 10 kΩ |
| O7, O8, O9 | C4 und C11 22 nF; C5 2,2 nF; 1 nF auf R29 |
| O10 | R223 bis R225 100 Ω; C242 100 nF/100 V |
| O11, O12 | Q1 bis Q3 PSMN1R0-100ASE; C2 2,2 µF/25 V |
| O13, O14 | Firmware-Abbruch wie K19; 330 µF am PC-Wandler wie K20 |

**Was Satz O nicht beherrscht:**

| Ereignis | Verletzte Grenzwerte (typisch / Ziehung / Ecke) |
|---|---|
| Kurzschluss der Akkuzuleitung | VS −2,1 / −19,5 / −26,8 V; CS− −1,8 / −15,7 / −20,8 V; U11 −1,7 / −15,2 / −20 V; U1 setzt in 100 % zurück |
| Kurzschluss auf dem Systembus der Platine | VS +3,1 / −6,6 / −10,5 V; U3/U4.IN +1,3 / −3,1 / −4,7 V; Flanke an U2 197 / 360 / 396 V/µs; Rücksetzen von U1 in 19 bis 57 % |
| Klemmenkurzschluss an J3/J4 | Flanke an U2 66 / 120 / 414 V/µs (Grenze 60); SRC in der Ecke −51 V; IN von U3/U4 in der Ecke 75 V |
| Kurzschluss an J9/J10 | OUT wie bei Satz K; IN in der Ecke 67 V |
| Freigabe auf Kurzschluss | U30.IN bis −0,8 V |

Die Kupfereinträge L01-01, L02-01, B14X-01, T01-03 und N39-01 bleiben offen. L01-01 verliert mit O1 seine Bedeutung, weil D2 keinen Strom mehr führt.

## 5. Nebenwirkungen des Satzes K

| Thema | Ergebnis |
|---|---|
| **Einschaltstrom des Hauptschalters** | 9,1 A typisch, 17,5 A wenn ein FET alles trägt (heute rund 1 bis 2 A). SOA-Ausnutzung 0,03/0,07, Energie höchstens 0,2 J, Sperrschicht höchstens 69 °C ab 60 °C. |
| **Grenze von 100 µF (A01)** | Sie gilt nur für die erste Prüfvorrichtung: 1 A Netzteil, höchstens 42 V, Motion-Gate gesperrt (REV_A_ASSUMPTIONS.md Zeile 13, POWER_STAGE.md Zeile 110, DESIGN_REVIEW_AND_BRINGUP.md Schritt T2). Dort steht auch: Grenzen erst nach Auswertung der Aufnahmen mit kleiner Energie anheben. Sie ist kein Entwurfsgrenzwert und darf nach dem SOA-Nachweis erhöht werden. An der 1-A-Quelle dauert das Laden von 232 µF 10 ms mit 0,2 J; der SOA-Stützpunkt 42 V/1 A/100 ms (4,2 J) deckt das ab. |
| **Vorladung (TOP-004)** | Bleibt weg; der Elko ändert nichts an der gesperrten Vorgabe. |
| **Verriegelung (MAIN-001, MOT-001)** | Unverändert. U1 verliert seine Abschaltung nicht mehr durch Einbruch von VS. |
| **Rückstromsperre (BAT-003)** | Schwellen unverändert. 10 Ω am Pin C verschieben sie um höchstens 0,3 mV (Pinstrom ≤ 32 µA). |
| **Rechner läuft beim Not-Halt weiter (E4c)** | Erfüllt, wenn K20 vorhanden ist. |
| **Selektivität** | U1 schaltet beim Kurzschluss an J3 aus 45 A in 20 statt 44 % mit ab. Beim Wackelkontakt sind es 34 statt 14 %: Der Elko zieht mehr Nachladestrom. Danach ist ein Tastendruck nötig. |
| **Schwellen von U2** | CS− trägt 160 bis 200 µA; 4,99 Ω ergeben 0,9 mV, also 1,8 A Versatz von IMON. K19 gleicht ihn ab. Mit R30, R31 und R32 nach TI Gl. 28 und 31 bleiben 59,4 A Überstrom (heute 59,9 A) und 100 A Kurzschluss. |
| **Zeiten** | U2 löst beim Kurzschluss gleich schnell aus (C12 gleicht das RC-Glied aus). EN fällt 0,07 ms später. Vor einer neuen Freigabe mindestens 3 ms warten, bis C400 über 10 kΩ entladen ist. |
| **Q7/Q8 beim Klemmenkurzschluss** | 348 bis 418 A je FET, höchstens 14 mJ, 22 K. Bezogen auf die 10-µs-Linie 0,51 typisch, 0,56 Ziehung (heute 0,82/1,14), weil V(DS) unter 62 V bleibt. |
| **Schutzdiode D1** | Bleibt nötig. Sie leitet mit Satz K nur noch bei Überstrom von U1 und beim Kurzschluss auf dem Systembus: typisch 308 A und 0,15 J, Ecke 536 A und 0,30 J (heute Ecke 838 A und 0,36 J und Strom bei fast jedem Ereignis). |
| **Verlustwärme** | Elko: Anteil am Wechselstrom des Motion-Busses rund 21 % bei 20 kHz; bei 10 A Wechselstrom 2,1 A und 0,2 W (Nennwert 2,15 A bei 105 °C). Messen. Q1 bis Q3: höchstens 1,04 statt 0,99 mΩ (25 °C), bei 50 A zusammen rund 0,04 W mehr. |
| **Ausschalten** | Der Systembus fällt von 22,6 auf 5 V in rund 12 s statt 0,7 s. Vor Arbeiten an der Platine 1 min warten und messen. |
| **Ausfall des Elkos** | Wird er hochohmig, bleibt ein Zustand wie ohne K1: Überspannungstrennung kehrt zurück, IN bis −1,6 V, U1 und U2 bleiben geschützt. |
| **Verpolung (E6)** | Bleibt ungeschützt. Die Klemmdiode K4 leitet dann über 500 A und legiert durch; ihr Grenzlastintegral (rund 240 A²s) liegt weit unter dem einer 60-A-Sicherung (rund 6 800 A²s nach B14X-01). Die Sicherung löst dann voraussichtlich aus, die Platine ist trotzdem defekt. |
| **Platz und Höhe** | Alle Felder sind frei (`rechnungen/LA2_plaetze.py`). Der Elko ist 20 mm hoch, C312/C313 sind 35 mm hoch. Kleben gegen Rütteln. Q6 liegt 8,5 mm entfernt: Temperatur messen. |
| **Unterlagen** | T1 bis T4 ergänzen: Entladezeit, Kapazitätsgrenze in T2, Prüfung von K19. Stückliste, Schaltplan und REV_A_ASSUMPTIONS.md (A01, A05) nachziehen. |

**Warum diese Werte?** Ohne RC-Glied und Klemmen am Akkueingang müsste der Innenwiderstand des Elkos zwischen 0,1 und 0,3 Ω liegen: Darunter fiel VS in einzelnen Fällen auf −4 bis −40 V, ab 0,35 Ω trennen U3/U4 wieder wegen Überspannung. Mit K4 bis K7 ist jeder Wert von 0,02 bis 0,15 Ω brauchbar. Gerechnet ist der Elko mit 60 bis 120 % der Kapazität und 0,5- bis 3,2-fachem Innenwiderstand (Toleranz, Alterung, Kälte). 100 µF/0,1 Ω genügen fast: IN fällt beim Kurzschluss auf dem Systembus auf −0,6 V. 330 µF erhöhen den Abschaltstrom von U2 auf bis zu 1 060 A und lassen an SRC nur 8 % Reserve.

## 6. Zurückgezogene oder geänderte Empfehlungen

Die Werte in der dritten Spalte gelten für die Einzelmaßnahme allein auf dem heutigen Stand (`rechnungen/LA2_einzeln.py`, 30 Ziehungen), soweit nichts anderes steht.

| Empfehlung | Einträge | Warum |
|---|---|---|
| C1 = 1 µF ohne Widerstand | N31-03, B03C-05, T04-01 | VS steigt beim Kurzschluss auf dem Systembus auf 75/87 V statt 67/76 V (Grenze 70 V). |
| 47 oder 33 Ω an R7 bis R10 | B16-01, B16-06, B05-06, B05X-04, B03X-01 | Mit Elko SRC −49 V typisch. 100 Ω allein sind auch falsch: ohne Elko schaltet U1 in 97 % mit ab. |
| 1 µF an C21/C26 | B09-01, B16-02, B03X-42, N31-02 | IN an J9 53 V (Ziehung), 77 V (Ecke); beim Kurzschluss auf dem Systembus −7 bis −9 V. |
| 4,7 µF ohne Widerstand an C21/C26 | U01-01 | IN mit Satz K bis −2,7 V. |
| 10 nF an R44/R54 | T04-02, B16X-02 | Bei gesperrtem U1 bleibt der Bus Millisekunden zu hoch; das Filter (0,1 ms) löst nach rund 0,17 ms doch aus. Mit K1 überflüssig. |
| VS nur über Widerstand und Kondensator | N31-04, B04-02, B04-03 | OUT gegen VS +22 V typisch beim Klemmenkurzschluss, +19 V beim Wackelkontakt (Grenze 16,5 V). |
| 10 kΩ vor VS | S06-03 | OUT gegen VS +21 bis +43 V; Diode ist Pflicht, 100 Ω genügen. |
| Elko 68 bis 82 µF mit 0,25 bis 0,5 Ω | T04-01 (ZT1) | Gegen Stopps richtig, aber die Obergrenze beruht auf A01. J9, SRC und der Systembus-Kurzschluss bleiben ungelöst. |
| Klemmdiode allein | B03A-01, U01-02 | VS −15 V beim Kurzschluss der Akkuzuleitung, −4 V nach Stopps. |
| 5 µF nahe RSH2 | B03X-01 | Flanke 76/324 V/µs, U1 schaltet in 70 % mit ab. |
| Diode auf R415 | B16-01 Weg 2 | Flanke steigt auf 246/453 V/µs, SRC bis −37 V. |
| Schottkydiode vor dem PC-Wandler als Pflicht | S06-01 | Rückstrom 9 bis 54 A statt 115 bis 356 A, aber IN −0,5 bis −1,6 V beim Systembus-Kurzschluss, und U1 schaltet in 53 statt 27 % mit ab. Erst den Wandler messen. |
| 15 A im 1-ms-Takt, nur unter 3 V | B05-01 | Ausnutzung bis 1,14; mit Busbedingung greift der Abbruch bei Fehlern ab etwa 0,25 Ω nicht. |
| R34 39 kΩ mit C400 220 nF | L02-01, B06-01 | X7R behält unter Spannung rund 150 nF: Ausnutzung 0,78, 175 °C. Besser 82 kΩ mit 100 nF C0G. |
| 10 nF an R29 | B04-08 | 1 nF genügt. |

## 7. Stand der 42 Einträge

| Eintrag | mit Satz K | durch | mit Satz O |
|---|---|---|---|
| T04-01, T04-02, N31-02, U01-01 | erledigt | K1, K3, K5 | erledigt |
| U01-02 | erledigt | K1, K4, K5 | erledigt bis auf Kurzschluss der Akkuzuleitung |
| N31-01, B16X-02 | Pause bleibt, wird überbrückt | K1, K20 | ebenso |
| N31-03, N31-04, S06-03, N21-01 (VS und U30) | erledigt | K4 bis K6, K16 | offen, Netz an VS braucht Kupfer |
| U01-03 | erledigt, Ecke 0,46 V | K6, K9 | Stopps erledigt, Systembus offen |
| B03A-01, B04-02, B04-03 | erledigt | K4 bis K8, K15 | offen |
| B04-08 | erledigt | K11 | erledigt |
| B16-10 | erledigt für 1 bis 30 nH, bis auf CS+/CS− von U2 | K2, K3, K8, K14, K17 | offen |
| U02-01, B16-01, B05-06 | erledigt, Ecke −57 V | K12 mit K1, K10 | erledigt, Ecke −51 V |
| U02-02 | erledigt | K13 | erledigt |
| U02-03 | Stopps erledigt, Klemmenkurzschluss offen | K14 | ebenso mit C11 |
| B16-06, B03X-01, B05X-04 | erledigt | K14, K12 | Kabel ab 1 m erledigt, Klemme offen |
| B09-01, B16-02, B03X-42 | IN erledigt, OUT offen | K3 | IN erledigt, Ecke am Grenzwert |
| B05-01, B06-01, S06-04 | erledigt | K19 | erledigt |
| B03C-05 | erledigt | K3, K6 | teilweise |
| L01-01, L02-01, B14X-01, T01-03, N39-01 | mit K18 wie in den Einträgen beschrieben; hier nicht neu gerechnet | K18 | offen |
| S06-01 | offen | – | offen |
| N31-05 | erst Rev B; mit K1 ohne Folge für die gerechneten Ereignisse | – | offen |
| U02-04, B05X-05, W05-01 | offen (B05X-05: Zusatz R34/C400) | – | offen |

## 8. Offene Punkte

1. **OUT von U3/U4 beim Kurzschluss unmittelbar an J9/J10** lässt sich mit keinem Bauteil innerhalb der Grenze halten. TI fragen, ob −14 V für weniger als 1 µs mit Schottkydiode zulässig sind.
2. **Rückstrom durch U3** (115 bis 356 A, rund 0,3 µs): TI nennt keinen Grenzwert (S06-01).
3. **Stabilität der Strommessverstärker** von U1 (C4 = 22 nF) und U2 (C11 = 10 nF und RC-Glieder) und der Ruhestrom von CS− an U1 stehen in keinem Datenblatt. Vor der Bestellung am EVM messen.
4. **Pulsfestigkeit** der Metallbandwiderstände ist aus der Masse geschätzt (höchstens rund 20 K je Ereignis). Beim Hersteller bestätigen lassen.
5. **Leiterbahnführung** der neuen Teile ist nicht geprüft, nur die freie Fläche. Jede Zuleitung zum Elko mindestens 8 mm breit; gerechnet sind 14 nH für Elko und Anschluss.
6. **Induktivität der wirklichen Akkuzuleitung**, Eingangsdaten des PC-Wandlers und Wechselstrom des Motion-Busses sind angenommen (`stand/randbedingungen.json`).
7. **Bestellnummern:** Kondensatoren mit weicher Endkontaktierung und die Diode für D64 sind nicht geprüft; die Seiten von TDK und Nexperia waren gesperrt. Für PSMN1R0-100ASEJ nennt ein Händler 13 Wochen Lieferzeit.

## 9. Messungen am Prototyp in gefahrloser Reihenfolge

**Regeln:** Jede Stufe erst nach Auswertung der vorigen. Eine anwesende Person gibt jede Stufe frei. Der Akku bleibt bis Stufe 8 abgeklemmt, Antriebe und Arme bis Stufe 9. Schalten nur mit Halbleiterschaltern, nie durch Stecken oder Ziehen unter Spannung. Abdeckhaube, Schutzbrille, Not-Aus der Quelle griffbereit. Nach jeder Stufe Systembus und Motion-Bus auf unter 5 V entladen und messen. **Abbruch**, sobald ein Pin 80 % seines Grenzwerts erreicht. Messung am Baustein mit Differenztastkopf ab 100 MHz und kurzer Masse.

| Stufe | Aufbau | Messung | Weiter, wenn |
|---|---|---|---|
| 0a, vor der Bestellung | EVM des LM74930, höchstens 42 V, 1 A | Anlauf mit 100 Ω, 1 µF und Diode vor VS bei 28 bis 42 V; Ruhestrom von CS−; Strommessung mit C4 = 22 nF auf Schwingen | U1 startet sicher, keine Schwingung |
| 0b, vor der Bestellung | EVM des TPS4811, höchstens 42 V, 1 A | Strommessung mit C11 = 10 nF und RC-Gliedern auf Schwingen; Schwellen 59 und 100 A mit kleiner Spannung einspeisen | Schwellen ±5 % |
| 0c, vor der Bestellung | lose D1, strombegrenzt | Haltespannung nach Durchbruch (W05 V5) | mindestens 44 V |
| 0d | PC-Wandler allein, stromlos | Eingangskapazität, Innenwiderstand, Drossel, Verpolschutz | K20 festgelegt |
| 1 | Platine stromlos | Polung von Elko und Klemmdioden, Widerstände, Kapazität am Systembus (rund 235 µF), Schluss gegen Masse | Werte stimmen |
| 2 | Netzteil 42 V/1 A, Motion-Gate gesperrt, keine Wandler (T2, zuerst ohne Elko, dann mit) | V(DS), Strom und Gate von Q1 bis Q3 beim Einschalten; Entladezeit | Ladevorgang unter 100 ms bei 1 A |
| 3 | Netzteil 42 V/10 A, Lastwiderstände | IMON-Nullpunkt und Steigung von U2, U1 und U11 | Fehler unter 1 A |
| 4 | Netzteil 24 V, dann 42 V, 2 A; Motion-Bus mit C312/C313 | Hochlauf: Strom, Rampe, Abbruch der Firmware mit eingespeistem IMON-Signal | Abbruch in höchstens 1,2 ms |
| 5 | Kondensatorbank mit kleiner Energie (470 µF) und 1 bis 1,5 µH; Last 8, 5, 3, 2, 1, 0,5 Ω, dann Schluss; Spannung 12, 24, 36, 42 V | Freigabe auf Last: Strom, V(DS), Abschaltzeit | Strom beim Sperren unter 30 A |
| 6 | Quelle 42 V mit 1 bis 1,5 µH und 41 mΩ, Widerstandslast, Wandler angeschlossen | Stopp aus 5, 10, 15, 25, 35, 45, 60 A: VS, CS−, C von U1; SYS_BUS_P; IN und OUT von U3/U4; SRC von U2; Spannung am PC-Wandler | VS über +20 V, SYS_BUS_P unter 48 V, PC-Eingang über 25 V |
| 7 | wie 5, Kurzschluss durch Halbleiterschalter an J3: 3 m, 1 m, 0,3 m Kabel, Klemme; danach J8, J9, J10; 12, 24, 36, 42 V | SRC und Flanke an CS− von U2, IN und OUT von U3/U4, EN und VS von U1 | SRC über −20 V, Flanke unter 45 V/µs |
| 8 | Akku, Trennen und Schließen über Gleichstromschalter; Rückspeisung aus Netzteil 1, 3, 5, 8,6 A | VS, OUT gegen VS, Bus; Verhalten nach Wackelkontakt | OUT gegen VS unter 10 V |
| 9 | Akku und Antriebe, freigegebener Raum | Stopps aus 5 bis 45 A, Temperatur von Elko und Q1 bis Q3 | Werte wie in Stufe 6 |

**Nicht am Prototyp prüfen:** Kurzschluss auf dem Systembus der Platine, Kurzschluss der Akkuzuleitung und an J1/J2. Die Energie ist zu groß; dort zählen Rechnung und, falls gewünscht, eine Opferplatine mit begrenzter Kondensatorbank.

## 10. Verfahren und Belastbarkeit

**Schnelle Vorgänge** (0 bis 80 µs): eigener Knotenlöser in C (`LA2_kern.c`) mit Verfahren zweiter Ordnung, veränderlicher Schrittweite und Newton-Schritten. Das Netz (`LA2_pmu.py`) enthält Quelle, Kabel, Wandler, Antriebe, alle MOSFETs mit gemessenen Kennlinien und Ladungen, Schutzdioden, Kondensatoren mit Spannungsabhängigkeit und die Schaltlogik von U1 bis U4. Die Platine ist als Induktivitäts- und Widerstandsmatrix aus einer Feldrechnung bei 50 kHz und 2 MHz eingesetzt; für Elko, RC-Glied und Klemmdiode sind eigene Anschlüsse gerechnet (`LA2_feld.py`). Die Spannungen an den Pins stammen aus einem zweiten Netz mit allen Vorwiderständen, Kondensatoren und Klemmen (`LA2_pins.py`).

**Langsame Vorgänge** (Millisekunden): eigener Löser mit Sperrschichttemperatur und SOA-Auswertung über gleitende Fenster (`LA2_langsam.c`).

**Abgleich an bekannten Ergebnissen:**

| Prüfung | Bezug | LA2 |
|---|---|---|
| RLC-Schwingkreis, geschlossene Lösung (drei Fälle) | 82,97 / 81,89 / 81,73 V | 82,91 / 81,79 / 81,62 V |
| Gate-Ladung bei 10 V, PSMN1R4-100ASE / PSMN1R0-100ASF (Datenblatt) | 244 / 359 nC | 244 / 357 nC |
| TI SLUSEE5E Bild 9-13 (gemessen): Stromspitze; Zeit; Ausgang | 53,2 A; 0,54 µs; −1,5 V | 57,5 A; 0,57 µs; −6,2 V |
| TI SNOSDF6 Bild 8-13 (gemessen): Strom bei 2,95 µs; Spitze | 51,5 A; 58,0 A | 51,6 A; 56,8 A |
| TI SLVUBQ5A Bild 8 (gemessen): Eingangsstrom; Spannungsspitze | 50,3 A; 57,1 V | 45,0 A; 54,2 V |
| W03, Kurzschluss J3, typisch: SRC; Strom | −63,2 V; 271 A (38 V Akku) | −73,1 V; 331 A (42 V Akku) |
| W03, Kurzschluss am Systembus: VS von U1 | −10,4 bis 65,6 V | −11,6 bis 66,4 V |
| ZT1, Stopp ohne Wandler, 20 bis 80 A: VS kleinster Wert | 16,0/8,1/10,8/15,8/27,8 V | 13,7/9,5/17,9/24,4/26,2 V |
| ZT1, Überspannungstrennung nach Stopp aus 45/60/80/110 A | 6–26/32–56/55–73/68–83 % | 18/46/71/77 % |
| U02-01, Freigabe auf Kurzschluss, SRC: 10 Ω typisch; 100 Ω schnelle Ecke | −44,7 V; −13,6 bis −14,7 V | −47,4 V; −13,7 V |
| S06-04/ZP2, SOA bei 97 °C, ein FET: ohne Abbruch; 15 A/1 ms | 4,66; 1,23 bis 1,28 | 3,92; 1,14 |

Zwei Abweichungen sind wichtig. Mit Wandlern verschiebt schon ein kleiner Zeitunterschied der eFuse-Trennung die Phase des Bus-Schwingens; ein einzelner Stopp kann deshalb bei zwei Lösern um mehr als 20 V verschiedene Tiefstwerte haben. Verglichen werden darum Anteile. Der Anteil mit VS unter −1 V liegt bei mir (17/11/3 % bei 45/60/80 A) am unteren Rand der anderen Rechnungen (W03: 22 bis 28/22 bis 38/8 bis 37 %).

**Grenzen der Aussage:**

- Das Verhalten von U1 bis U4 außerhalb der Datenblattangaben ist angenommen: Entprellung des Rückstromvergleichers (60 % entprellt, 40 % speichernd), Pause der eFuses, Verhalten unter −1 V.
- Mein MOSFET-Modell schaltet eher schneller als die Messbilder von TI und Nexperia. Spitzen sind dadurch eher zu hoch.
- Prozentwerte sind Anteile der angenommenen Toleranzlagen, keine Ausfallwahrscheinlichkeiten. Bei 100 Ziehungen bedeutet 0 %: mit 95 % Sicherheit unter 3 %.
- Die Kapazität der neuen Keramikkondensatoren bei Temperatur und Alter ist mit 70 bis 105 % angesetzt.
- Nicht gerechnet: Störaussendung, Zuverlässigkeit der Lötstellen, Leiterbahnführung der neuen Teile, Einzelfehler der neuen Teile außer Elko.

## 11. Quellen

- TI LM74930-Q1, SNOSDF6: S. 5 (Grenzwerte), 6 bis 8 (Schwellen und Zeiten), 19, 25 (Kondensator an CAP), 31 und 32.
- TI TPS4811-Q1, SLUSEE5E: S. 7 (Grenzwerte), 9 (Ruhestrom CS−), 38 (Gl. 28 bis 31, zusätzlicher Widerstand in den Messleitungen; Schutz am Eingang und Ausgang), 39.
- TI TPS2663, SLVSE94G: S. 5 bis 9, 24 (Bild 8-16), 37 und 38. TI INA228, SLYS021A: S. 3, 34 und 35. TI TPS7A4001, SBVS162B: S. 4.
- Nexperia PSMN1R0-100ASF, PSMN1R0-100ASE, PSMN1R4-100ASE: Kennlinien, SOA, Kapazitäten, Gate-Ladung. Bourns PTVS1-043C-H.
- Nippon Chemi-Con KYC, CAT. E1001A (`datenblaetter/passiv/kyc.pdf`). TDK-Katalog für 100-V-Keramik, September 2023 (`tdk_mlcc_midvoltage.pdf`).
- Neu geladen nach `datenblaetter/nachgeladen/LA2/`: Vishay WSL (Dok. 30100), RCWE (20019), CRCW-HP e3 (20043), V15P10 (87623), V12P10 (88981), V20PWM10 (87698); Bourns CRM2512; Diodes BZT52C (ds18004).
- Vorgaben: REV_A_ASSUMPTIONS.md (A01), REQUIREMENTS_TRACEABILITY.md (TOP-004, MAIN-001, MOT-001, BAT-003), POWER_STAGE.md, DESIGN_REVIEW_AND_BRINGUP.md (T1 bis T4), REV_B_VALIDATION.md (B01).
- Rechnungen: `rechnungen/LA2_*`; Endläufe `LA2_work/voll_{A3,K,O}_*.json`, Einzelprüfungen `endtab.txt`, `pinvar.txt`, `pinvar2.txt`, `einzeln.txt`, `freigabe.txt`, `freigabe2.txt`, `freigabe3.txt`, `schnellsoa.txt`, `dj9.txt`, `out.txt`, `plaetze.txt`.

## Anhang A: Ereignistabelle (heute, Satz K, Satz O)

Je Zelle: typisch / ungünstigste von 100 Ziehungen / ungünstigster Eckfall (Anteil der Ziehungen außerhalb der Grenze). **!** heißt: Grenze in mindestens einem dieser Fälle verletzt. Gezeigt sind alle Größen, die in einem der drei Zustände 90 % des Grenzwerts überschreiten; sonst VS und IN. Weggelassen sind Größen, die einer gezeigten fast gleich sind: CS−, CS+ und ISCP von U1 (wie VS), CAP gegen OUT (13,2 V minus OUT gegen VS) und V(DS) von Q4 bis Q6 (wie C gegen A). Die langsamen Vorgänge stehen in der ersten Tabelle.

| Langsamer Vorgang | Größe | Grenze | heute typisch | heute ungünstig | Satz K typisch | Satz K ungünstig |
|---|---|---|---|---|---|---|
| Einschalten des Hauptschalters auf den Systembus | Strom | – | 0,8 bis 1,9 A | 1,4 A (ein FET trägt alles) | 9,1 A | 17,5 A |
| | SOA-Ausnutzung | 1 | 0,01 | 0,01 | 0,03 | 0,07 |
| Einschalten auf Kurzschluss am Systembus, 5 mΩ bis 8 Ω | SOA-Ausnutzung | 1 | 1,44 | 2,92; ein FET 3,83 | 0,40 | 0,65; ein FET 1,44 |
| | Sperrschicht ab 60 °C | 175 °C | 171 °C | 199 °C | 119 °C | 157 °C |
| Hochlauf des Motion-Gates, 2,5/4,3/6,7 mF | Strom | 12 A | 2,5/4,3/6,5 A | 4,9/6,7/9,2 A | wie heute | wie heute |
| Freigabe auf Kurzschluss und auf 0,3 bis 8 Ω | SOA-Ausnutzung | 1 | 1,63 | 2,51; ein FET 3,92 | 0,31 | 0,52; ein FET 0,65 |
| | Sperrschicht | 175 °C | 280 °C | 326 bis 457 °C | 107 °C | 147 bis 160 °C |

| Ereignis | Größe | Grenze | heute: typ / Ziehung / Ecke (Anteil) | Satz K | Satz O |
|---|---|---|---|---|---|
| Stopp 5 A | U1.VS gegen Masse, kleinster Wert | −1 V | 41,4 / 32,4 / 31,1 (0 %) | 41,7 / 32,6 / 32,4 (0 %) | 41,7 / 32,7 / 32,5 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 42,8 / 42,5 / 44,1 (0 %) | 41,9 / 41,6 / 42,0 (0 %) | 41,9 / 41,6 / 42,1 (0 %) |
| Stopp 25 A | U1.VS gegen Masse, kleinster Wert | −1 V | 39,5 / −20,4 / 19,2 (5 %) **!** | 40,8 / 31,8 / 30,7 (0 %) | 40,9 / 31,9 / 30,8 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 39,5 / −20,0 / 19,4 (5 %) **!** | 40,9 / 31,9 / 30,8 (0 %) | 40,9 / 31,9 / 30,8 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,43 / 0,67 / 1,1 (94 %) **!** | 0,02 / 0,03 / 0,03 (0 %) | 0,01 / 0,03 / 0,03 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 5 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 97 % | 10 % | 9 % |
| Stopp 45 A | U1.VS gegen Masse, kleinster Wert | −1 V | 9,7 / −19,8 / 3,5 (17 %) **!** | 39,9 / 30,9 / 29,0 (0 %) | 40,0 / 31,0 / 29,1 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 10,0 / −19,2 / 3,8 (17 %) **!** | 40,0 / 31,0 / 29,1 (0 %) | 40,0 / 31,0 / 29,1 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,72 / 1,1 / 1,9 (100 %) **!** | 0,03 / 0,05 / 0,06 (0 %) | 0,02 / 0,05 / 0,06 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 27,6 / 44,2 / 79,8 (0 %) **!** | 1,1 / 1,5 / 1,7 (0 %) | 3,8 / 7,2 / 14,3 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | 14,0 / −1,5 / −1,3 (5 %) **!** | 26,7 / 11,9 / 8,8 (0 %) | 26,6 / 11,7 / 8,8 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 20 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 18 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Stopp 60 A | U1.VS gegen Masse, kleinster Wert | −1 V | 36,6 / −23,7 / −35,1 (11 %) **!** | 39,3 / 30,3 / 27,8 (0 %) | 39,4 / 30,4 / 27,9 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,07 / 0,32 / 0,38 (1 %) **!** | 0,03 / 0,03 / 0,03 (0 %) | 0,03 / 0,03 / 0,03 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 12,1 / 69,3 / 77,3 (0 %) | 0 / 9,1 / 1,5 (0 %) | 0 / 9,1 / 1,5 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 36,7 / −23,4 / −34,8 (11 %) **!** | 39,4 / 30,4 / 27,9 (0 %) | 39,4 / 30,4 / 27,9 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | 12,6 / −16,6 / −39,9 (0 %) **!** | 34,7 / 25,1 / 19,5 (0 %) | 34,6 / 24,9 / 19,4 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,92 / 1,4 / 2,4 (100 %) **!** | 0,04 / 0,06 / 0,07 (0 %) | 0,03 / 0,06 / 0,07 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 32,4 / 53,7 / 104 (0 %) **!** | 1,4 / 1,9 / 2,2 (0 %) | 4,1 / 8,0 / 13,9 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | 5,4 / −2,6 / −1,7 (41 %) **!** | 24,2 / 9,5 / 6,4 (0 %) | 24,3 / 9,3 / 6,3 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 12 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 46 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Stopp 80 A | U1.VS gegen Masse, kleinster Wert | −1 V | 38,1 / −51,3 / −36,5 (3 %) **!** | 38,4 / 29,0 / 26,1 (0 %) | 38,5 / 29,0 / 26,2 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,13 / 0,42 / 0,53 (2 %) **!** | 0,04 / 0,04 / 0,04 (0 %) | 0,04 / 0,04 / 0,04 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 13,3 / 97,8 / 80,3 (1 %) **!** | 0 / 7,1 / 2,3 (0 %) | 0 / 7,5 / 2,6 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 38,2 / −50,7 / −36,2 (3 %) **!** | 38,5 / 29,1 / 26,2 (0 %) | 38,5 / 29,1 / 26,2 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | 5,4 / −31,2 / −57,1 (1 %) **!** | 32,6 / 22,6 / 16,3 (0 %) | 32,4 / 22,5 / 16,0 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 37,0 / 73,2 / 95,2 (0 %) | 6,7 / 9,9 / 10,4 (0 %) | 9,0 / 12,6 / 14,1 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 1,2 / 1,8 / 3,1 (100 %) **!** | 0,05 / 0,09 / 0,10 (0 %) | 0,04 / 0,08 / 0,09 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 36,4 / 65,9 / 129 (3 %) **!** | 1,8 / 2,4 / 2,7 (0 %) | 4,5 / 9,8 / 14,1 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 56,9 / 61,5 / 61,6 (0 %) | 44,2 / 44,9 / 45,1 (0 %) | 44,1 / 44,9 / 45,1 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | −0,98 / −3,4 / −2,3 (79 %) **!** | 21,9 / 7,3 / 3,6 (0 %) | 21,2 / 7,2 / 3,5 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 38,5 / 76,3 / 99,2 (0 %) | 8,7 / 12,2 / 13,5 (0 %) | 9,2 / 12,9 / 14,4 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 3 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 71 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Stopp 110 A | U1.VS gegen Masse, kleinster Wert | −1 V | 35,0 / −20,0 / −34,4 (2 %) **!** | 37,2 / 26,8 / 23,6 (0 %) | 37,2 / 25,0 / 23,7 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,24 / 0,51 / 0,77 (21 %) **!** | 0,06 / 0,06 / 0,06 (0 %) | 0,06 / 0,06 / 0,06 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 16,5 / 68,7 / 78,5 (0 %) | 2,4 / 11,9 / 2,5 (0 %) | 2,3 / 12,1 / 2,5 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 35,1 / −19,4 / −34,1 (2 %) **!** | 37,2 / 26,9 / 23,7 (0 %) | 37,2 / 25,0 / 23,7 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −4,0 / −50,6 / −70,3 (2 %) **!** | 29,6 / 18,5 / 11,8 (0 %) | 29,4 / 18,4 / 11,4 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 46,1 / 93,2 / 108 (0 %) **!** | 8,9 / 13,6 / 14,0 (0 %) | 11,9 / 15,5 / 17,1 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 1,5 / 2,5 / 3,9 (100 %) **!** | 0,07 / 0,12 / 0,13 (0 %) | 0,06 / 0,10 / 0,12 (0 %) |
|  | U2: Strom in CS+ | 0,1 A | 0,02 / 0,04 / 0,09 (0 %) | 0 / 0 / 0 (0 %) | 0 / 0 / 0,01 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 45,3 / 83,8 / 153 (17 %) **!** | 2,3 / 3,2 / 3,4 (0 %) | 5,6 / 16,4 / 21,1 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 57,3 / 64,0 / 66,4 (0 %) | 44,7 / 46,7 / 46,1 (0 %) | 44,6 / 46,6 / 46,2 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | −1,9 / −3,8 / −2,6 (95 %) **!** | 18,4 / 2,5 / −0,59 (0 %) **!** | 18,1 / 2,4 / −0,60 (0 %) **!** |
|  | V(DS) Q7–Q10 | 100 V | 47,8 / 97,1 / 112 (0 %) **!** | 11,4 / 15,1 / 16,6 (0 %) | 12,1 / 15,8 / 17,4 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 2 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 77 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 96 % | 96 % |
|  | U1 schaltet mit aus, Anteil | 0 % | 1 % | 11 % | 8 % |
| Stopp 25 A ohne Wandler | U1.VS gegen Masse, kleinster Wert | −1 V | 8,8 / −31,3 / −51,6 (35 %) **!** | 40,9 / 31,9 / 30,8 (0 %) | 40,9 / 31,9 / 30,9 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 40,1 / 74,7 / 86,0 (0 %) **!** | 0 / 0 / 0 (0 %) | 0 / 0 / 0,02 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 9,0 / −30,7 / −50,5 (35 %) **!** | 40,9 / 31,9 / 30,9 (0 %) | 40,9 / 31,9 / 30,9 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,43 / 0,67 / 1,1 (94 %) **!** | 0,02 / 0,03 / 0,03 (0 %) | 0,01 / 0,03 / 0,03 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 50 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 13 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 86 % | 0 % | 0 % |
| Stopp 25 A ohne Antriebe | U1.VS gegen Masse, kleinster Wert | −1 V | 39,7 / −20,6 / 19,3 (2 %) **!** | 40,8 / 31,8 / 30,9 (0 %) | 40,9 / 31,9 / 30,9 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 39,7 / −20,3 / 19,5 (2 %) **!** | 40,9 / 31,9 / 31,0 (0 %) | 40,9 / 31,9 / 31,0 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,41 / 0,64 / 1,0 (93 %) **!** | 0,02 / 0,03 / 0,03 (0 %) | 0,01 / 0,02 / 0,03 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 2 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 97 % | 6 % | 5 % |
| Stopp 45 A ohne Wandler | U1.VS gegen Masse, kleinster Wert | −1 V | 33,6 / −23,8 / −52,6 (20 %) **!** | 40,0 / 31,0 / 29,2 (0 %) | 40,1 / 31,1 / 29,2 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,09 / 0,23 / 0,28 (0 %) | 0,02 / 0,02 / 0,02 (0 %) | 0,02 / 0,02 / 0,02 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 17,2 / 70,2 / 92,9 (0 %) **!** | 0 / 4,2 / 2,3 (0 %) | 0 / 4,3 / 0,92 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 33,7 / −23,4 / −50,8 (20 %) **!** | 40,1 / 31,1 / 29,2 (0 %) | 40,1 / 31,1 / 29,2 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,72 / 1,1 / 1,9 (100 %) **!** | 0,03 / 0,05 / 0,06 (0 %) | 0,02 / 0,05 / 0,06 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 27,6 / 44,2 / 79,7 (0 %) **!** | 1,1 / 1,5 / 1,7 (0 %) | 3,7 / 7,2 / 14,3 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 30 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 67 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 91 % | 0 % | 0 % |
| Stopp 45 A ohne Antriebe | U1.VS gegen Masse, kleinster Wert | −1 V | 11,4 / −52,3 / 2,8 (19 %) **!** | 40,1 / 31,1 / 29,5 (0 %) | 40,1 / 31,2 / 29,6 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 32,7 / 95,8 / 36,1 (1 %) **!** | 0 / 4,3 / 0,81 (0 %) | 0 / 4,3 / 0,79 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 11,6 / −51,8 / 3,2 (20 %) **!** | 40,1 / 31,2 / 29,6 (0 %) | 40,1 / 31,2 / 29,6 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,67 / 1,0 / 1,8 (100 %) **!** | 0,03 / 0,04 / 0,05 (0 %) | 0,02 / 0,04 / 0,05 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 26,4 / 42,9 / 74,9 (0 %) **!** | 1,1 / 1,4 / 1,7 (0 %) | 3,8 / 7,0 / 14,0 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | 15,5 / −1,4 / −1,2 (1 %) **!** | 27,1 / 12,8 / 19,2 (0 %) | 27,1 / 12,8 / 19,2 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 21 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 14 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 99 % | 99 % |
| Stopp 80 A ohne Wandler | U1.VS gegen Masse, kleinster Wert | −1 V | 33,5 / −28,4 / −45,7 (8 %) **!** | 38,5 / 29,1 / 26,2 (0 %) | 38,6 / 29,2 / 26,3 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,19 / 0,46 / 0,56 (18 %) **!** | 0,04 / 0,04 / 0,04 (0 %) | 0,04 / 0,04 / 0,04 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 17,2 / 73,5 / 89,3 (0 %) **!** | 0 / 8,8 / 2,4 (0 %) | 0 / 9,1 / 2,8 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 33,6 / −27,8 / −45,3 (8 %) **!** | 38,6 / 29,2 / 26,3 (0 %) | 38,6 / 29,2 / 26,3 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | 5,4 / −31,1 / −57,0 (1 %) **!** | 32,6 / 22,7 / 16,4 (0 %) | 32,5 / 22,6 / 16,1 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 37,0 / 73,2 / 95,2 (0 %) | 6,7 / 9,7 / 10,4 (0 %) | 9,1 / 12,6 / 14,1 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 1,2 / 1,8 / 3,1 (100 %) **!** | 0,05 / 0,09 / 0,10 (0 %) | 0,04 / 0,08 / 0,09 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 36,3 / 65,9 / 129 (3 %) **!** | 1,8 / 2,5 / 2,7 (0 %) | 4,5 / 9,6 / 14,1 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 38,5 / 76,3 / 99,2 (0 %) | 8,7 / 12,2 / 13,5 (0 %) | 9,2 / 13,0 / 14,4 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 9 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 78 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 99 % | 0 % | 6 % |
| Stopp 80 A ohne Antriebe | U1.VS gegen Masse, kleinster Wert | −1 V | 36,4 / −34,2 / −34,0 (4 %) **!** | 38,8 / 29,9 / 27,5 (0 %) | 38,9 / 28,3 / 27,5 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,10 / 0,37 / 0,43 (1 %) **!** | 0,04 / 0,04 / 0,04 (0 %) | 0,04 / 0,04 / 0,04 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 14,4 / 76,4 / 77,1 (0 %) | 0 / 7,9 / 1,7 (0 %) | 0 / 7,9 / 1,7 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 36,5 / −33,8 / −33,7 (4 %) **!** | 38,9 / 30,0 / 27,6 (0 %) | 38,9 / 28,3 / 27,6 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | 3,2 / −33,6 / −52,2 (1 %) **!** | 32,0 / 22,4 / 17,3 (0 %) | 31,9 / 22,2 / 17,0 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 39,4 / 75,2 / 99,3 (0 %) | 9,2 / 12,2 / 12,0 (0 %) | 9,7 / 13,5 / 15,3 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 1,0 / 1,6 / 2,9 (100 %) **!** | 0,05 / 0,07 / 0,09 (0 %) | 0,04 / 0,07 / 0,08 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 35,8 / 60,0 / 118 (1 %) **!** | 1,6 / 2,1 / 2,5 (0 %) | 4,3 / 10,4 / 13,2 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 57,3 / 61,3 / 60,2 (0 %) | 44,0 / 44,5 / 44,9 (0 %) | 43,9 / 44,5 / 44,9 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | 0,70 / −3,1 / −1,8 (69 %) **!** | 23,0 / 8,4 / 5,8 (0 %) | 22,7 / 8,2 / 5,7 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 40,6 / 78,1 / 103 (0 %) **!** | 9,4 / 13,1 / 14,6 (0 %) | 9,8 / 13,8 / 15,6 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 5 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 58 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Überstrom U1 90 A | U1.VS gegen Masse, größter Wert | 70 V | 54,3 / 58,8 / 69,5 (0 %) | 41,1 / 40,0 / 41,6 (0 %) | 53,1 / 56,5 / 60,1 (0 %) |
|  | U1.CS+/CS−/ISCP, größter Wert | 70 V | 53,9 / 57,8 / 63,8 (0 %) | 52,8 / 55,9 / 57,4 (0 %) | 52,7 / 56,0 / 58,5 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,27 / 0,86 / 2,1 (52 %) **!** | 0,04 / 0,08 / 0,11 (0 %) | 0,04 / 0,10 / 0,15 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,18 / 1,5 / 0,42 (4 %) **!** | 0,04 / 0,06 / 0,05 (0 %) | 0,04 / 0,06 / 0,05 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | 32,0 / −2,3 / 18,6 (3 %) **!** | 36,4 / 25,5 / 22,5 (0 %) | 35,9 / 24,9 / 22,1 (0 %) |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 1 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Kurzschluss J3/J4 Klemme | U1.VS gegen Masse, kleinster Wert | −1 V | 8,3 / −8,9 / −1,8 (2 %) **!** | 39,3 / 29,8 / 28,8 (0 %) | 17,8 / 11,2 / 10,5 (0 %) |
|  | U1.VS gegen Masse, größter Wert | 70 V | 63,1 / 67,2 / 81,8 (0 %) **!** | 42,9 / 48,8 / 51,0 (0 %) | 45,3 / 51,8 / 69,8 (0 %) |
|  | U1.CS+/CS−/ISCP, größter Wert | 70 V | 61,1 / 64,1 / 73,5 (0 %) **!** | 43,2 / 53,5 / 58,5 (0 %) | 45,3 / 51,8 / 57,5 (0 %) |
|  | U1.C, kleinster Wert | −1 V | 7,7 / −0,23 / −2,4 (0 %) **!** | 16,3 / 10,1 / 9,1 (0 %) | 17,2 / 10,7 / 9,9 (0 %) |
|  | U1.C, größter Wert | 70 V | 64,0 / 65,7 / 86,5 (0 %) **!** | 42,6 / 48,6 / 50,5 (0 %) | 44,3 / 50,9 / 59,2 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 1,1 / 2,0 / 5,6 (100 %) **!** | 0,06 / 0,09 / 0,19 (0 %) | 0,06 / 0,09 / 0,18 (0 %) |
|  | U1.OUT gegen VS, größter Wert | 16,5 V | 5,7 / 9,3 / 17,3 (0 %) **!** | 0,61 / 0,76 / 2,5 (0 %) | 1,3 / 2,1 / 7,9 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 8,2 / −8,5 / −2,1 (2 %) **!** | 29,7 / 20,9 / 18,8 (0 %) | 17,9 / 11,3 / 10,6 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −73,1 / −79,3 / −75,6 (100 %) **!** | −12,2 / −23,9 / −56,8 (0 %) **!** | −14,2 / −25,9 / −50,4 (0 %) **!** |
|  | U2.CS+/CS−/ISCP, kleinster Wert | −1 V | 7,3 / −0,70 / −7,1 (0 %) **!** | 16,7 / 10,2 / 9,5 (0 %) | 16,0 / 9,7 / 9,1 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 105 / 106 / 109 (74 %) **!** | 34,6 / 41,7 / 76,0 (0 %) | 51,6 / 64,8 / 107 (0 %) **!** |
|  | U2.PU/PD gegen SRC, größter Wert | 16 V | 13,7 / 14,7 / 16,5 (0 %) **!** | 12,0 / 12,9 / 13,4 (0 %) | 12,0 / 12,9 / 13,4 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 6,1 / 10,3 / 16,0 (100 %) **!** | 0,80 / 1,2 / 1,4 (100 %) **!** | 0,60 / 0,91 / 1,1 (100 %) **!** |
|  | U2: Strom in CS+ | 0,1 A | 0,11 / 0,19 / 0,24 (71 %) **!** | 0,01 / 0,01 / 0,02 (0 %) | 0,03 / 0,05 / 0,17 (0 %) **!** |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 174 / 270 / 415 (100 %) **!** | 12,6 / 15,0 / 39,5 (0 %) | 69,3 / 120 / 413 (62 %) **!** |
|  | U3/U4.IN, kleinster Wert | −0,3 V | 9,7 / 0,34 / −2,7 (0 %) **!** | 20,4 / 12,7 / 10,9 (0 %) | 20,5 / 10,6 / 10,8 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 69,9 / 74,6 / 115 (29 %) **!** | 43,3 / 49,3 / 54,4 (0 %) | 51,4 / 56,8 / 73,3 (0 %) **!** |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | 10,5 / 1,2 / −1,8 (0 %) **!** | 21,3 / 13,5 / 11,7 (0 %) | 21,4 / 11,4 / 11,5 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 113 / 114 / 118 (82 %) **!** | 46,9 / 60,4 / 113 (0 %) **!** | 53,8 / 68,1 / 113 (0 %) **!** |
|  | U1.EN unter 0,41 V (Freigabe fällt kurz weg), Anteil | 0 % | 100 % | 0 % | 0 % |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 20 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 78 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
|  | U1 schaltet mit aus, Anteil | 0 % | 7 % | 1 % | 0 % |
| Kurzschluss J3 aus 45 A | U1.VS gegen Masse, kleinster Wert | −1 V | 4,2 / −44,5 / −53,1 (19 %) **!** | 37,5 / 27,8 / 25,8 (0 %) | 16,8 / 10,6 / 9,3 (0 %) |
|  | U1.VS gegen Masse, größter Wert | 70 V | 61,9 / 68,0 / 85,7 (0 %) **!** | 43,6 / 49,2 / 51,5 (0 %) | 45,0 / 55,8 / 69,2 (0 %) |
|  | U1.CS+/CS−/ISCP, größter Wert | 70 V | 59,4 / 64,8 / 76,8 (0 %) **!** | 43,9 / 55,8 / 59,4 (0 %) | 45,0 / 55,5 / 60,0 (0 %) |
|  | U1.C, kleinster Wert | −1 V | 7,5 / −0,07 / −2,3 (0 %) **!** | 15,9 / 9,9 / 8,6 (0 %) | 16,8 / 10,5 / 9,3 (0 %) |
|  | U1.C, größter Wert | 70 V | 60,3 / 72,2 / 84,4 (2 %) **!** | 43,8 / 49,6 / 51,4 (0 %) | 44,6 / 51,9 / 59,2 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,89 / 3,2 / 6,7 (100 %) **!** | 0,08 / 0,12 / 0,26 (0 %) | 0,08 / 0,11 / 0,27 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 43,7 / 87,6 / 90,2 (1 %) **!** | 0 / 11,1 / 9,2 (0 %) | 0,11 / 11,0 / 9,7 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 4,4 / −43,8 / −51,0 (19 %) **!** | 28,4 / 19,6 / 16,7 (0 %) | 17,0 / 10,8 / 9,4 (0 %) |
|  | U11.IN+/IN−/VBUS, größter Wert | 85 V | 59,6 / 65,3 / 77,5 (0 %) | 43,6 / 48,8 / 48,7 (0 %) | 45,0 / 55,5 / 59,2 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −69,8 / −77,3 / −76,8 (99 %) **!** | −13,5 / −24,9 / −57,4 (0 %) **!** | −15,6 / −26,7 / −50,9 (0 %) **!** |
|  | U2.CS+/CS−/ISCP, kleinster Wert | −1 V | 7,0 / −0,60 / −7,8 (0 %) **!** | 16,3 / 9,6 / 8,8 (0 %) | 15,6 / 9,4 / 8,5 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 105 / 106 / 108 (76 %) **!** | 36,1 / 42,1 / 76,2 (0 %) | 53,2 / 65,3 / 107 (0 %) **!** |
|  | U2.PU/PD gegen SRC, größter Wert | 16 V | 12,6 / 14,5 / 16,4 (0 %) **!** | 12,0 / 12,9 / 13,3 (0 %) | 12,0 / 12,9 / 13,3 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 5,7 / 10,6 / 16,4 (100 %) **!** | 0,79 / 1,2 / 1,4 (100 %) **!** | 0,60 / 0,90 / 1,1 (100 %) **!** |
|  | U2: Strom in CS+ | 0,1 A | 0,10 / 0,19 / 0,24 (76 %) **!** | 0,01 / 0,01 / 0,02 (0 %) | 0,03 / 0,06 / 0,17 (0 %) **!** |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 184 / 279 / 405 (99 %) **!** | 13,0 / 15,2 / 39,8 (0 %) | 66,0 / 116 / 414 (56 %) **!** |
|  | U3/U4.IN, kleinster Wert | −0,3 V | 9,4 / 0,52 / −2,6 (0 %) **!** | 19,8 / 12,2 / 10,3 (0 %) | 20,0 / 10,5 / 10,0 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 63,7 / 76,9 / 117 (37 %) **!** | 43,8 / 50,2 / 55,2 (0 %) | 51,6 / 57,2 / 74,6 (0 %) **!** |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | 10,2 / 1,4 / −1,7 (0 %) **!** | 20,7 / 12,9 / 11,0 (0 %) | 20,9 / 11,2 / 10,7 (0 %) |
|  | U30.IN, kleinster Wert | −0,3 V | 12,4 / 2,4 / −0,79 (0 %) **!** | 37,5 / 28,0 / 27,2 (0 %) | 18,4 / 12,0 / 13,3 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 113 / 114 / 118 (83 %) **!** | 48,4 / 61,0 / 113 (0 %) **!** | 55,6 / 68,6 / 113 (0 %) **!** |
|  | U1.EN unter 0,41 V (Freigabe fällt kurz weg), Anteil | 0 % | 100 % | 0 % | 0 % |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 37 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 74 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
|  | U1 schaltet mit aus, Anteil | 0 % | 44 % | 20 % | 11 % |
| Kurzschluss Armkabel 0.3 m | U1.VS gegen Masse, kleinster Wert | −1 V | 28,1 / −11,8 / 13,7 (3 %) **!** | 40,6 / 31,0 / 30,5 (0 %) | 30,7 / 23,0 / 21,1 (0 %) |
|  | U1.VS gegen Masse, größter Wert | 70 V | 56,5 / 58,6 / 65,2 (0 %) | 42,3 / 44,4 / 45,8 (0 %) | 43,4 / 46,5 / 48,5 (0 %) |
|  | U1.CS+/CS−/ISCP, größter Wert | 70 V | 55,9 / 57,8 / 63,1 (0 %) | 42,6 / 44,8 / 45,9 (0 %) | 43,4 / 46,5 / 47,9 (0 %) |
|  | U1.C, größter Wert | 70 V | 57,2 / 58,4 / 69,2 (0 %) | 42,0 / 44,1 / 45,5 (0 %) | 42,6 / 45,8 / 46,9 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,48 / 1,1 / 2,3 (72 %) **!** | 0,03 / 0,04 / 0,08 (0 %) | 0,03 / 0,04 / 0,08 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 28,1 / −11,3 / 13,8 (3 %) **!** | 36,1 / 26,6 / 25,0 (0 %) | 30,8 / 23,1 / 21,1 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −55,3 / −73,1 / −75,0 (62 %) **!** | 9,3 / 2,3 / −24,8 (0 %) | 8,7 / 1,7 / −25,8 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 92,6 / 107 / 109 (4 %) **!** | 26,3 / 29,8 / 54,4 (0 %) | 29,9 / 33,6 / 75,5 (0 %) |
|  | U2.PU/PD gegen SRC, größter Wert | 16 V | 12,8 / 14,1 / 16,2 (0 %) **!** | 12,0 / 12,8 / 13,0 (0 %) | 12,0 / 12,8 / 13,0 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 2,9 / 3,9 / 7,4 (100 %) **!** | 0,28 / 0,37 / 0,46 (3 %) **!** | 0,24 / 0,31 / 0,41 (1 %) **!** |
|  | U2: Strom in CS+ | 0,1 A | 0,06 / 0,08 / 0,11 (0 %) **!** | 0 / 0 / 0,01 (0 %) | 0,01 / 0,01 / 0,05 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 97,7 / 125 / 272 (86 %) **!** | 5,4 / 6,2 / 13,0 (0 %) | 17,5 / 25,0 / 134 (0 %) **!** |
|  | U3/U4.IN, größter Wert | 67 V | 58,9 / 61,5 / 74,9 (0 %) **!** | 42,3 / 44,5 / 47,1 (0 %) | 45,4 / 47,1 / 53,3 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 96,8 / 112 / 114 (6 %) **!** | 28,6 / 32,3 / 70,5 (0 %) | 30,6 / 34,4 / 77,9 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 4 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 76 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Kurzschluss Armkabel 1 m | U1.VS gegen Masse, kleinster Wert | −1 V | 33,5 / −13,1 / 13,7 (5 %) **!** | 40,9 / 30,1 / 29,5 (0 %) | 35,8 / 27,0 / 23,8 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,34 / 0,67 / 1,1 (49 %) **!** | 0,02 / 0,04 / 0,05 (0 %) | 0,02 / 0,04 / 0,05 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 33,6 / −12,6 / 13,8 (5 %) **!** | 38,0 / 27,5 / 24,9 (0 %) | 35,9 / 27,0 / 23,9 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −23,7 / −55,2 / −72,2 (11 %) **!** | 22,2 / 13,5 / 11,6 (0 %) | 22,2 / 13,5 / 11,0 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 63,4 / 92,6 / 108 (0 %) **!** | 19,6 / 22,1 / 24,3 (0 %) | 19,6 / 22,1 / 33,1 (0 %) |
|  | U2.PU/PD gegen SRC, größter Wert | 16 V | 12,8 / 13,9 / 16,0 (0 %) **!** | 12,0 / 12,9 / 13,5 (0 %) | 12,0 / 12,9 / 13,5 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 1,9 / 2,6 / 5,1 (100 %) **!** | 0,11 / 0,15 / 0,19 (0 %) | 0,11 / 0,13 / 0,18 (0 %) |
|  | U2: Strom in CS+ | 0,1 A | 0,03 / 0,05 / 0,10 (0 %) **!** | 0 / 0 / 0 (0 %) | 0 / 0 / 0,02 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 60,6 / 95,5 / 228 (32 %) **!** | 3,1 / 4,0 / 5,5 (0 %) | 9,0 / 13,4 / 43,1 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 55,8 / 58,7 / 63,0 (0 %) | 41,9 / 43,9 / 44,1 (0 %) | 43,4 / 45,6 / 46,6 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 65,9 / 96,8 / 112 (0 %) **!** | 19,6 / 22,2 / 30,9 (0 %) | 19,6 / 22,1 / 33,9 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 6 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 75 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Kurzschluss Armkabel 3 m | U1.VS gegen Masse, kleinster Wert | −1 V | 33,5 / −13,4 / 16,9 (5 %) **!** | 40,3 / 29,4 / 28,2 (0 %) | 37,6 / 27,6 / 25,2 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,27 / 0,60 / 0,91 (41 %) **!** | 0,03 / 0,04 / 0,05 (0 %) | 0,03 / 0,04 / 0,04 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 33,6 / −12,9 / 17,1 (5 %) **!** | 38,1 / 27,9 / 25,7 (0 %) | 37,6 / 27,6 / 25,2 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −5,5 / −34,5 / −62,8 (4 %) **!** | 28,8 / 19,8 / 19,4 (0 %) | 28,6 / 19,7 / 19,2 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 46,6 / 73,8 / 108 (0 %) **!** | 13,2 / 16,4 / 15,6 (0 %) | 13,2 / 16,4 / 20,6 (0 %) |
|  | U2.PU/PD gegen SRC, größter Wert | 16 V | 12,9 / 14,1 / 15,9 (0 %) | 12,1 / 13,0 / 13,7 (0 %) | 12,1 / 13,0 / 13,7 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 1,5 / 2,5 / 4,3 (97 %) **!** | 0,07 / 0,12 / 0,15 (0 %) | 0,06 / 0,10 / 0,13 (0 %) |
|  | U2: Strom in CS+ | 0,1 A | 0,02 / 0,05 / 0,10 (0 %) | 0 / 0 / 0 (0 %) | 0 / 0 / 0,01 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 44,3 / 87,8 / 169 (14 %) **!** | 2,4 / 3,3 / 3,9 (0 %) | 6,0 / 11,1 / 26,7 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 54,1 / 57,2 / 62,1 (0 %) | 42,2 / 43,4 / 43,5 (0 %) | 42,7 / 44,6 / 45,0 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 48,4 / 76,7 / 112 (0 %) **!** | 13,2 / 16,4 / 19,5 (0 %) | 13,2 / 16,4 / 21,1 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 6 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 64 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Kurzschluss Armkabel 1 m ohne Antriebe und Wandler | U1.VS gegen Masse, kleinster Wert | −1 V | 24,7 / −11,3 / 0,28 (4 %) **!** | 40,6 / 30,7 / 30,3 (0 %) | 32,6 / 21,9 / 21,8 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,48 / 1,1 / 1,6 (87 %) **!** | 0,03 / 0,06 / 0,06 (0 %) | 0,03 / 0,06 / 0,06 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 24,7 / −10,8 / 0,44 (4 %) **!** | 36,7 / 25,4 / 25,2 (0 %) | 32,7 / 22,0 / 21,8 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −49,4 / −77,6 / −84,9 (85 %) **!** | 1,5 / 0,97 / 1,1 (0 %) | 1,5 / 0,97 / 1,1 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 79,8 / 109 / 109 (3 %) **!** | 40,3 / 40,4 / 40,8 (0 %) | 40,3 / 40,4 / 40,7 (0 %) |
|  | U2.PU/PD gegen SRC, größter Wert | 16 V | 13,7 / 15,1 / 16,3 (0 %) **!** | 12,0 / 13,0 / 13,0 (0 %) | 12,0 / 13,0 / 13,0 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 2,0 / 2,9 / 4,6 (100 %) **!** | 0,15 / 0,16 / 0,18 (0 %) | 0,14 / 0,15 / 0,17 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 64,5 / 104 / 205 (51 %) **!** | 3,3 / 4,6 / 5,1 (0 %) | 10,2 / 27,7 / 40,2 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 56,4 / 59,1 / 63,2 (0 %) | 42,0 / 42,1 / 42,8 (0 %) | 42,0 / 43,1 / 44,5 (0 %) |
|  | U30.IN, kleinster Wert | −0,3 V | 11,8 / 3,9 / −0,79 (0 %) **!** | 38,3 / 30,1 / 30,1 (0 %) | 11,8 / 9,1 / 9,3 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 82,5 / 112 / 112 (3 %) **!** | 40,3 / 40,4 / 40,8 (0 %) | 40,3 / 40,4 / 40,7 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 5 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 84 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
|  | U1 schaltet mit aus, Anteil | 0 % | 28 % | 0 % | 0 % |
| Freigabe auf Kurzschluss, Trennen durch U2 | U1.VS gegen Masse, kleinster Wert | −1 V | 32,9 / −13,8 / −3,8 (8 %) **!** | 37,6 / 26,0 / 24,4 (0 %) | 37,6 / 26,1 / 24,5 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,21 / 0,57 / 0,72 (16 %) **!** | 0,05 / 0,05 / 0,05 (0 %) | 0,05 / 0,05 / 0,05 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 32,9 / −13,3 / −3,6 (9 %) **!** | 37,6 / 26,1 / 24,5 (0 %) | 37,6 / 26,1 / 24,5 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −47,4 / −63,1 / −72,2 (99 %) **!** | −6,0 / −8,4 / −14,0 (0 %) | −6,1 / −8,3 / −13,9 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 90,3 / 107 / 109 (3 %) **!** | 43,5 / 43,7 / 52,6 (0 %) | 46,5 / 47,2 / 57,7 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 1,6 / 3,3 / 4,2 (100 %) **!** | 0,07 / 0,12 / 0,13 (0 %) | 0,05 / 0,11 / 0,13 (0 %) |
|  | U2: Strom in CS+ | 0,1 A | 0,03 / 0,08 / 0,11 (0 %) **!** | 0 / 0 / 0 (0 %) | 0 / 0,01 / 0,02 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 61,6 / 133 / 172 (62 %) **!** | 2,3 / 3,0 / 3,4 (0 %) | 21,9 / 39,0 / 56,9 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 57,2 / 65,0 / 65,8 (0 %) | 43,8 / 44,3 / 45,1 (0 %) | 43,8 / 43,9 / 45,1 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | −1,8 / −3,5 / −2,6 (98 %) **!** | 19,1 / 3,4 / −0,01 (0 %) | 18,6 / 2,0 / −0,08 (0 %) |
|  | U30.IN, kleinster Wert | −0,3 V | −1,1 / −1,2 / −1,2 (100 %) **!** | 1,8 / 0,92 / 0,90 (0 %) | 0,17 / −0,76 / −0,80 (26 %) **!** |
|  | V(DS) Q7–Q10 | 100 V | 92,6 / 111 / 112 (7 %) **!** | 46,2 / 46,8 / 56,9 (0 %) | 46,8 / 47,5 / 58,3 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 15 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 60 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Freigabe auf Kurzschluss, Abbruch durch Firmware | U2.SRC gegen Masse, kleinster Wert | −30 V | −25,6 / −31,5 / −42,6 (5 %) **!** | −3,8 / −5,4 / −8,3 (0 %) | −3,8 / −5,3 / −8,2 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 68,9 / 74,1 / 90,3 (0 %) | 43,9 / 43,5 / 48,8 (0 %) | 45,1 / 45,1 / 51,7 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,71 / 1,3 / 1,6 (100 %) **!** | 0,02 / 0,04 / 0,04 (0 %) | 0,02 / 0,03 / 0,04 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 33,0 / 59,8 / 123 (0 %) **!** | 0,93 / 1,3 / 1,5 (0 %) | 13,8 / 21,6 / 31,3 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | 21,9 / 8,9 / −0,62 (0 %) **!** | 40,0 / 16,1 / 29,7 (0 %) | 40,0 / 16,2 / 29,7 (0 %) |
|  | U30.IN, kleinster Wert | −0,3 V | −0,92 / −0,93 / −0,96 (100 %) **!** | 0,53 / 0,27 / 0,26 (0 %) | −0,49 / −0,75 / −0,79 (82 %) **!** |
|  | V(DS) Q7–Q10 | 100 V | 70,3 / 76,2 / 92,5 (0 %) | 44,9 / 44,9 / 51,3 (0 %) | 45,3 / 45,4 / 52,1 (0 %) |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 3 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 45 % | 44 % |
| Kurzschluss J8 | U1.VS gegen Masse, kleinster Wert | −1 V | 23,9 / −13,0 / 13,8 (7 %) **!** | 40,6 / 30,9 / 30,7 (0 %) | 31,1 / 24,1 / 22,7 (0 %) |
|  | U1.VS gegen Masse, größter Wert | 70 V | 56,4 / 58,0 / 63,6 (0 %) | 42,3 / 43,8 / 45,3 (0 %) | 43,3 / 45,9 / 47,3 (0 %) |
|  | U1.C, größter Wert | 70 V | 57,1 / 58,1 / 68,1 (0 %) | 42,0 / 43,5 / 45,0 (0 %) | 42,4 / 45,1 / 46,3 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,48 / 1,1 / 2,1 (56 %) **!** | 0,03 / 0,05 / 0,07 (0 %) | 0,03 / 0,05 / 0,07 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 23,9 / −12,5 / 13,9 (7 %) **!** | 36,0 / 27,6 / 25,8 (0 %) | 31,2 / 24,2 / 22,7 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −37,6 / −65,3 / −66,1 (20 %) **!** | 14,0 / 9,5 / −6,0 (0 %) | 13,4 / 9,1 / −8,0 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 76,3 / 107 / 108 (2 %) **!** | 18,3 / 21,6 / 36,9 (0 %) | 25,2 / 29,4 / 55,8 (0 %) |
|  | U2.PU/PD gegen SRC, größter Wert | 16 V | 12,9 / 14,1 / 16,0 (0 %) **!** | 12,1 / 13,0 / 13,3 (0 %) | 12,1 / 13,0 / 13,3 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 2,6 / 3,6 / 7,5 (97 %) **!** | 0,28 / 0,32 / 0,43 (1 %) **!** | 0,21 / 0,25 / 0,34 (0 %) **!** |
|  | U2: Strom in CS+ | 0,1 A | 0,05 / 0,08 / 0,13 (0 %) **!** | 0 / 0 / 0,01 (0 %) | 0,01 / 0,01 / 0,04 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 91,7 / 130 / 271 (42 %) **!** | 5,2 / 6,1 / 11,1 (0 %) | 37,3 / 38,1 / 97,2 (0 %) **!** |
|  | U3/U4.IN, größter Wert | 67 V | 58,6 / 62,0 / 73,8 (0 %) **!** | 42,2 / 43,8 / 46,6 (0 %) | 45,0 / 47,2 / 51,6 (0 %) |
|  | U30.IN, kleinster Wert | −0,3 V | 17,3 / 7,5 / −0,66 (0 %) **!** | 38,5 / 30,3 / 30,1 (0 %) | 17,4 / 12,6 / 13,6 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 79,9 / 112 / 113 (2 %) **!** | 24,0 / 27,2 / 50,3 (0 %) | 25,8 / 30,1 / 57,7 (0 %) |
|  | U1.EN unter 0,41 V (Freigabe fällt kurz weg), Anteil | 0 % | 6 % | 0 % | 0 % |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 10 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 71 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Kurzschluss J9 | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,01 / 0,18 / 0,61 (0 %) **!** | 0 / 0,01 / 0,02 (0 %) | 0,01 / 0,02 / 0,04 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,16 / 0,55 / 1,4 (24 %) **!** | 0,01 / 0,05 / 0,10 (0 %) | 0,03 / 0,08 / 0,17 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 15,0 / 30,3 / 58,5 (0 %) | 2,1 / 3,4 / 4,8 (0 %) | 8,0 / 16,5 / 41,4 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 68,3 / 84,6 / 112 (7 %) **!** | 45,9 / 47,8 / 58,7 (0 %) | 46,4 / 55,3 / 66,4 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | −11,8 / −13,1 / −14,9 (100 %) **!** | −13,8 / −14,2 / −17,1 (100 %) **!** | −15,2 / −14,1 / −16,1 (100 %) **!** |
|  | U1.EN unter 0,41 V (Freigabe fällt kurz weg), Anteil | 0 % | 4 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Kurzschluss J10 | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,01 / 0,17 / 0,69 (0 %) **!** | 0 / 0,01 / 0,02 (0 %) | 0,01 / 0,02 / 0,03 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,16 / 0,58 / 1,4 (22 %) **!** | 0,01 / 0,05 / 0,09 (0 %) | 0,02 / 0,07 / 0,15 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 14,4 / 29,6 / 55,4 (0 %) | 2,1 / 3,3 / 4,5 (0 %) | 7,8 / 14,4 / 29,5 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 62,5 / 76,0 / 112 (2 %) **!** | 45,9 / 47,3 / 58,3 (0 %) | 45,6 / 55,0 / 67,0 (0 %) **!** |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | −13,2 / −14,3 / −16,5 (100 %) **!** | −14,2 / −15,8 / −18,7 (100 %) **!** | −15,0 / −15,8 / −18,0 (100 %) **!** |
|  | U1.EN unter 0,41 V (Freigabe fällt kurz weg), Anteil | 0 % | 3 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Kurzschluss Systembus, Motion ein | U1.VS gegen Masse, kleinster Wert | −1 V | −5,1 / −7,9 / −7,4 (87 %) **!** | 33,9 / 23,9 / 19,8 (0 %) | 8,9 / −3,4 / −7,6 (10 %) **!** |
|  | U1.VS gegen Masse, größter Wert | 70 V | 65,2 / 73,5 / 106 (6 %) **!** | 41,9 / 41,2 / 41,9 (0 %) | 58,1 / 60,9 / 75,2 (0 %) **!** |
|  | U1.CS+/CS−/ISCP, größter Wert | 70 V | 62,0 / 65,9 / 87,0 (0 %) **!** | 56,0 / 58,4 / 63,4 (0 %) | 56,2 / 58,5 / 67,5 (0 %) |
|  | U1.C, kleinster Wert | −1 V | −5,6 / −7,4 / −8,1 (87 %) **!** | 7,4 / 3,0 / 2,9 (0 %) | 7,4 / 3,0 / 2,8 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 1,0 / 2,1 / 7,7 (99 %) **!** | 0,17 / 0,21 / 0,43 (0 %) **!** | 0,17 / 0,22 / 0,55 (0 %) **!** |
|  | U1.OUT gegen VS, kleinster Wert | −65 V | −57,4 / −68,6 / −104 (4 %) **!** | −34,0 / −36,1 / −39,9 (0 %) | −49,4 / −55,2 / −69,5 (0 %) **!** |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | −5,3 / −7,6 / −8,9 (92 %) **!** | 15,8 / 9,8 / 8,8 (0 %) | 8,8 / 4,0 / 2,3 (0 %) |
|  | U11.IN+/IN−/VBUS, größter Wert | 85 V | 61,4 / 65,1 / 81,9 (0 %) | 51,1 / 52,5 / 54,1 (0 %) | 56,0 / 58,2 / 65,5 (0 %) |
|  | U2.CS+/CS−/ISCP, kleinster Wert | −1 V | −5,8 / −8,2 / −7,5 (92 %) **!** | 9,3 / 4,7 / 5,8 (0 %) | 8,3 / 3,7 / 4,1 (0 %) |
|  | U2.PU/PD gegen SRC, größter Wert | 16 V | 15,4 / 16,1 / 17,6 (2 %) **!** | 13,0 / 14,0 / 15,1 (0 %) | 13,0 / 14,0 / 15,2 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 1,6 / 2,7 / 3,3 (100 %) **!** | 0,83 / 1,0 / 1,1 (100 %) **!** | 0,82 / 1,0 / 1,1 (100 %) **!** |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 78,2 / 150 / 232 (78 %) **!** | 17,4 / 24,9 / 28,8 (0 %) | 180 / 290 / 338 (100 %) **!** |
|  | U3/U4.IN, kleinster Wert | −0,3 V | −5,1 / −8,4 / −10,4 (99 %) **!** | 11,5 / 5,0 / 3,0 (0 %) | 6,5 / −0,48 / −3,6 (3 %) **!** |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | −3,9 / −6,8 / −8,7 (99 %) **!** | 12,3 / 5,7 / 3,7 (0 %) | 7,3 / 0,42 / −2,5 (0 %) **!** |
|  | V(DS) Q1–Q3 | 100 V | 54,7 / 61,4 / 92,9 (0 %) | 47,4 / 53,9 / 59,4 (0 %) | 47,6 / 54,1 / 64,6 (0 %) |
|  | U1.EN unter 0,41 V (Freigabe fällt kurz weg), Anteil | 0 % | 100 % | 0 % | 0 % |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 99 % | 0 % | 19 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Kurzschluss Systembus, Motion aus | U1.VS gegen Masse, kleinster Wert | −1 V | −12,3 / −13,1 / −12,8 (99 %) **!** | 32,8 / 22,6 / 17,9 (0 %) | 3,1 / −6,6 / −10,5 (19 %) **!** |
|  | U1.VS gegen Masse, größter Wert | 70 V | 66,7 / 75,3 / 109 (10 %) **!** | 41,9 / 41,2 / 41,9 (0 %) | 57,5 / 60,5 / 75,7 (0 %) **!** |
|  | U1.CS+/CS−/ISCP, größter Wert | 70 V | 62,7 / 66,6 / 88,2 (0 %) **!** | 55,5 / 58,0 / 62,8 (0 %) | 55,8 / 58,3 / 67,3 (0 %) |
|  | U1.C, kleinster Wert | −1 V | −12,6 / −13,3 / −13,1 (98 %) **!** | 0,46 / −0,46 / −0,46 (0 %) | 0,48 / −1,9 / −1,9 (7 %) **!** |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 1,2 / 2,5 / 8,2 (99 %) **!** | 0,19 / 0,25 / 0,46 (0 %) **!** | 0,18 / 0,26 / 0,58 (0 %) **!** |
|  | U1.OUT gegen VS, kleinster Wert | −65 V | −65,3 / −74,8 / −110 (25 %) **!** | −43,0 / −43,6 / −45,8 (0 %) | −56,1 / −60,8 / −75,3 (0 %) **!** |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | −12,0 / −12,8 / −12,5 (99 %) **!** | 11,4 / 4,9 / 3,3 (0 %) | 3,3 / −0,37 / 0,33 (1 %) **!** |
|  | U11.IN+/IN−/VBUS, größter Wert | 85 V | 61,9 / 65,7 / 82,7 (0 %) | 50,4 / 51,8 / 53,2 (0 %) | 55,6 / 58,1 / 65,3 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −23,8 / −23,1 / −24,3 (0 %) | −16,7 / −23,4 / −27,3 (0 %) | −16,8 / −24,1 / −26,6 (0 %) |
|  | U2.CS+/CS−/ISCP, kleinster Wert | −1 V | −13,0 / −13,8 / −13,4 (100 %) **!** | 1,6 / −0,43 / 0,22 (0 %) | 0,30 / −2,0 / −1,7 (9 %) **!** |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,31 / 0,40 / 0,84 (27 %) **!** | 0,18 / 0,21 / 0,20 (0 %) | 0,03 / 0,03 / 0,05 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 85,8 / 162 / 249 (88 %) **!** | 20,5 / 28,0 / 31,8 (0 %) | 197 / 360 / 396 (100 %) **!** |
|  | U3/U4.IN, kleinster Wert | −0,3 V | −6,6 / −9,5 / −11,3 (100 %) **!** | 7,2 / 0,30 / 0,97 (0 %) | 1,3 / −3,1 / −4,7 (41 %) **!** |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | −5,2 / −7,8 / −9,5 (100 %) **!** | 8,2 / 1,2 / 1,7 (0 %) | 2,1 / −1,9 / −3,4 (24 %) **!** |
|  | U30.IN, kleinster Wert | −0,3 V | −0,33 / −0,73 / −0,76 (61 %) **!** | 0 / 0 / 0 (0 %) | −0,79 / −0,87 / −0,89 (100 %) **!** |
|  | V(DS) Q1–Q3 | 100 V | 62,1 / 67,0 / 99,1 (0 %) | 54,1 / 58,6 / 64,6 (0 %) | 54,7 / 58,9 / 70,5 (0 %) |
|  | U1.EN unter 0,41 V (Freigabe fällt kurz weg), Anteil | 0 % | 100 % | 0 % | 0 % |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 100 % | 0 % | 57 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Kurzschluss Akkuzuleitung | U1.VS gegen Masse, kleinster Wert | −1 V | −76,8 / −106 / −99,4 (100 %) **!** | 26,7 / 20,7 / 19,9 (0 %) | −2,1 / −19,5 / −26,8 (98 %) **!** |
|  | U1.CS+/CS−/ISCP, kleinster Wert | −1 V | −64,8 / −75,2 / −76,0 (100 %) **!** | −0,46 / −0,63 / −0,72 (0 %) | −1,8 / −15,7 / −20,8 (93 %) **!** |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,84 / 3,8 / 3,3 (99 %) **!** | 0,07 / 0,17 / 0,16 (0 %) | 0,04 / 0,15 / 0,13 (0 %) |
|  | U1.OUT gegen VS, größter Wert | 16,5 V | 17,8 / 34,5 / 24,9 (55 %) **!** | 0,08 / 0,08 / 0,08 (0 %) | 3,9 / 10,2 / 14,0 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 106 / 112 / 112 (100 %) **!** | 42,5 / 56,0 / 62,8 (0 %) | 43,8 / 63,2 / 73,1 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | −63,9 / −73,8 / −74,2 (100 %) **!** | 7,1 / 3,4 / 2,5 (0 %) | −1,7 / −15,2 / −20,0 (100 %) **!** |
|  | U2.PU/PD gegen SRC, größter Wert | 16 V | 13,0 / 14,6 / 14,7 (0 %) | 12,0 / 13,0 / 13,1 (0 %) | 12,1 / 13,4 / 13,7 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 0,26 / 0,50 / 0,53 (44 %) **!** | 0 / 0,02 / 0,02 (0 %) | 0,01 / 0,04 / 0,05 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 18,9 / 34,1 / 42,5 (0 %) | 1,3 / 2,5 / 4,3 (0 %) | 47,4 / 108 / 140 (22 %) **!** |
|  | U1.EN unter 0,41 V (Freigabe fällt kurz weg), Anteil | 0 % | 4 % | 0 % | 0 % |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 100 % | 0 % | 100 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 83 % | 89 % |
| Kurzschluss an J1/J2 | U1.VS gegen Masse, kleinster Wert | −1 V | −129 / −137 / −130 (100 %) **!** | 25,7 / 20,2 / 19,7 (0 %) | −66,0 / −92,4 / −72,2 (100 %) **!** |
|  | U1.VS gegen Masse, größter Wert | 70 V | 43,6 / 49,6 / 74,9 (0 %) **!** | 41,9 / 40,7 / 41,9 (0 %) | 43,2 / 42,6 / 44,3 (0 %) |
|  | U1.CS+/CS−/ISCP, kleinster Wert | −1 V | −87,7 / −92,9 / −87,9 (100 %) **!** | −1,2 / −1,3 / −1,2 (43 %) **!** | −46,0 / −58,0 / −54,5 (100 %) **!** |
|  | U1.C, größter Wert | 70 V | 56,0 / 58,6 / 75,0 (0 %) **!** | 66,6 / 67,4 / 69,0 (0 %) | 68,1 / 70,9 / 73,3 (1 %) **!** |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 3,9 / 9,1 / 6,0 (100 %) **!** | 0,31 / 0,71 / 0,54 (41 %) **!** | 0,29 / 0,65 / 0,50 (39 %) **!** |
|  | U1.OUT gegen VS, kleinster Wert | −65 V | −22,1 / −29,2 / −34,8 (0 %) | −82,5 / −83,6 / −82,9 (54 %) **!** | −22,8 / −23,6 / −26,0 (0 %) |
|  | U1.OUT gegen VS, größter Wert | 16,5 V | 42,3 / 60,3 / 45,8 (99 %) **!** | 0,08 / 0,08 / 0,08 (0 %) | 41,5 / 46,6 / 41,8 (86 %) **!** |
|  | U1.C gegen A, größter Wert | 85 V | 113 / 114 / 114 (100 %) **!** | 107 / 109 / 109 (53 %) **!** | 109 / 112 / 111 (76 %) **!** |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | −85,1 / −90,0 / −85,3 (100 %) **!** | 4,2 / 2,6 / 2,0 (0 %) | −44,1 / −55,9 / −52,6 (100 %) **!** |
|  | U2.PU/PD gegen SRC, größter Wert | 16 V | 15,0 / 16,4 / 16,7 (2 %) **!** | 12,3 / 13,5 / 13,5 (0 %) | 13,6 / 14,6 / 15,0 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 1,1 / 1,5 / 1,6 (99 %) **!** | 0,03 / 0,09 / 0,11 (0 %) | 0,09 / 0,19 / 0,20 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 49,4 / 75,9 / 88,3 (7 %) **!** | 10,0 / 13,3 / 16,4 (0 %) | 270 / 394 / 387 (100 %) **!** |
|  | U3/U4.IN, größter Wert | 67 V | 55,7 / 60,7 / 81,7 (0 %) **!** | 42,7 / 42,1 / 46,9 (0 %) | 45,9 / 47,5 / 57,1 (0 %) |
|  | U1.EN unter 0,41 V (Freigabe fällt kurz weg), Anteil | 0 % | 98 % | 0 % | 0 % |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 100 % | 0 % | 100 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Anstecken Akku | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,21 / 0,41 / 0,63 (17 %) **!** | 0,03 / 0,05 / 0,08 (0 %) | 0 / 0 / 0,01 (0 %) |
|  | U1.OUT gegen VS, kleinster Wert | −65 V | −56,3 / −58,4 / −61,2 (0 %) | −19,6 / −20,5 / −21,8 (0 %) | −51,5 / −54,2 / −55,0 (0 %) |
| Unterbrechung Akkuleitung 50 A | U1.VS gegen Masse, kleinster Wert | −1 V | 36,8 / 25,5 / 26,9 (0 %) | 39,0 / 28,7 / 27,8 (0 %) | 38,4 / 27,8 / 27,4 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 39,8 / 38,6 / 41,3 (0 %) | 39,8 / 38,6 / 40,7 (0 %) | 39,8 / 38,6 / 40,7 (0 %) |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 100 % | 100 % | 100 % |
| Rückspeisung 8,6 A | U1.VS gegen Masse, kleinster Wert | −1 V | 18,3 / 0,04 / −1,9 (0 %) **!** | 42,0 / 32,5 / 32,9 (0 %) | 37,3 / 27,3 / 26,5 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 18,5 / 0,23 / −1,7 (0 %) **!** | 40,8 / 30,6 / 30,5 (0 %) | 37,3 / 27,3 / 26,5 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 2 % | 0 % | 0 % |
| Rückspeisung 15 A | U1.VS gegen Masse, kleinster Wert | −1 V | 42,6 / −23,2 / −41,8 (3 %) **!** | 42,6 / 33,2 / 32,9 (0 %) | 42,6 / 26,3 / 20,9 (0 %) |
|  | U1.C gegen A, größter Wert | 85 V | 0,01 / 61,2 / 77,9 (0 %) | 0,01 / 11,2 / 15,3 (0 %) | 0,01 / 11,2 / 15,3 (0 %) |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 42,6 / −22,9 / −42,3 (3 %) **!** | 42,6 / 32,0 / 28,5 (0 %) | 42,6 / 26,3 / 20,9 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 3 % | 0 % | 0 % |
| Wackelkontakt, Bus 8 V tiefer | U1.VS gegen Masse, kleinster Wert | −1 V | 27,3 / −2,2 / 0,90 (1 %) **!** | 33,9 / 17,5 / 23,9 (0 %) | 34,0 / 17,5 / 24,0 (0 %) |
|  | U1.VS gegen Masse, größter Wert | 70 V | 54,9 / 57,2 / 62,5 (0 %) | 43,1 / 42,9 / 44,3 (0 %) | 43,5 / 57,5 / 63,2 (0 %) |
|  | U1.C, größter Wert | 70 V | 54,2 / 56,4 / 63,5 (0 %) | 42,8 / 41,9 / 43,7 (0 %) | 42,8 / 42,1 / 43,5 (0 %) |
|  | U1.CS+/ISCP gegen CS−, Betrag | 0,3 V | 0,32 / 1,1 / 1,8 (31 %) **!** | 0,05 / 0,12 / 0,29 (0 %) | 0,05 / 0,14 / 0,31 (0 %) **!** |
|  | U11.IN+/IN−/VBUS, kleinster Wert | −0,3 V | 27,4 / −1,6 / 1,1 (1 %) **!** | 34,0 / 17,5 / 24,0 (0 %) | 34,0 / 17,5 / 24,0 (0 %) |
|  | U2.SRC gegen Masse, kleinster Wert | −30 V | −3,3 / −43,9 / −67,4 (7 %) **!** | 29,0 / 11,2 / 6,6 (0 %) | 28,8 / 10,7 / 6,0 (0 %) |
|  | U2.CS gegen SRC, größter Wert | 100 V | 44,2 / 77,7 / 109 (0 %) **!** | 8,5 / 14,9 / 22,9 (0 %) | 11,6 / 16,6 / 31,4 (0 %) |
|  | U2.CS+ gegen CS−, Betrag | 0,3 V | 1,4 / 2,8 / 5,3 (54 %) **!** | 0,07 / 0,12 / 0,19 (0 %) | 0,05 / 0,10 / 0,17 (0 %) |
|  | U2: Strom in CS+ | 0,1 A | 0,02 / 0,06 / 0,10 (0 %) | 0 / 0 / 0 (0 %) | 0 / 0 / 0,02 (0 %) |
|  | U2.CS+/CS−/ISCP, Flanke über 100 ns | 60 V/µs | 44,0 / 97,7 / 225 (11 %) **!** | 2,3 / 3,5 / 5,7 (0 %) | 5,5 / 18,8 / 54,3 (0 %) |
|  | U3/U4.IN, größter Wert | 67 V | 54,8 / 63,4 / 67,6 (0 %) **!** | 42,7 / 42,9 / 43,6 (0 %) | 42,8 / 42,7 / 44,3 (0 %) |
|  | U3/U4.OUT, kleinster Wert | −0,3 V | 21,7 / −3,3 / −2,0 (23 %) **!** | 22,1 / −0,78 / −0,58 (1 %) **!** | 21,9 / −0,96 / −0,58 (2 %) **!** |
|  | U30.IN, kleinster Wert | −0,3 V | 26,6 / 6,4 / −0,79 (0 %) **!** | 34,0 / 17,5 / 24,0 (0 %) | 33,7 / 16,7 / 20,9 (0 %) |
|  | V(DS) Q7–Q10 | 100 V | 45,9 / 80,8 / 113 (0 %) **!** | 11,1 / 16,1 / 29,5 (0 %) | 11,8 / 16,9 / 32,2 (0 %) |
|  | U1.VS unter Rücksetzschwelle 2,45 V, Anteil | 0 % | 2 % | 0 % | 0 % |
|  | U3/U4 trennen wegen Überspannung für Millisekunden, Anteil | 0 % | 36 % | 0 % | 0 % |
|  | U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil | 0 % | 82 % | 81 % | 81 % |
|  | U1 schaltet mit aus, Anteil | 0 % | 14 % | 34 % | 28 % |