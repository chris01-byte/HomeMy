# Versuchsplan vor der Bestellung: fünf Fragen an vier Bausteine

Anlage zum Prüfbericht, erstellt im Auftrag W05, Stand 2026-12-22. Kein Versuch ist ausgeführt; alle erwarteten Werte sind gerechnet oder aus Bildern der Hersteller abgelesen.

## 1. Worum es geht

Vier Schutzbausteine der Platine arbeiten im Fehlerfall außerhalb dessen, was ihre Hersteller zusichern. Fünf Eigenschaften davon entscheiden, ob vor der Bestellung das Layout zu ändern ist oder ob andere Bauteilwerte genügen. Alle fünf lassen sich ohne die eigene Platine messen: mit drei Evaluationsplatinen von Texas Instruments, einigen losen Teilen, einem Labornetzteil und einem Oszilloskop. Akku und Antriebe werden dafür nicht gebraucht und dürfen nicht angeschlossen werden.

| Rang | Versuch | Frage | Layout ändern, wenn … | Nur Bestückung, wenn … |
|---|---|---|---|---|
| 1 | V1, LM74930 (Hauptschalter U1) | Vergisst U1 seine Abschaltung, wenn seine Versorgung VS beim Kurzschluss für 1 bis 3 µs einbricht? | U1 nach weniger als 3 µs neu startet, ohne FLT zu melden: VS braucht Widerstand, Kondensator und Diode | FLT in jedem Lauf kommt oder U1 mindestens 3 µs übersteht |
| 2 | V2, TPS26631 (eFuses U3, U4) | Bei welchem Strom und wie schnell trennt die eFuse? Sie tut es beim Kurzschluss und nach N31-01 und U01-01 auch bei fast jedem Stopp ab rund 20 A. | der Kurzschlussstrom über rund 70 A liegt: Schutzdiode oder 4,7 µF in größerer Bauform unmittelbar an die Eingangspins | der Strom darunter bleibt: C21 und C26 auf 1 µF/100 V |
| 3 | V3, LM74930, Maßstab 1:4 | Reißt U1 beim Not-Halt aus hohem Strom den Rückstrom ab, und wie tief fällt dann der Akkueingang? | er trotz C1 = 1 µF unter die in V1 gefundene Grenze fällt, oder der PC-Zweig die Pause nicht überbrückt: gedämpfter Kondensator am Systembus | C1 = 1 µF genügt |
| 4 | V5, Schutzdiode PTVS1-043C-H (D1, D2) | Sperrt die Diode nach einem Durchbruch wieder, solange 42 V anliegen? | die Haltespannung in der Kälte unter 43 V liegt: anderer Typ in anderem Gehäuse | sie mindestens 44 V beträgt |
| 5 | V4, TPS48110 (Motion-Gate U2) | Schaltet das Motion-Gate noch ab, wenn seine Source-Leitung reißt? | das Gate danach länger als 100 ms leitet: Leitung doppelt ausführen | es in wenigen Millisekunden sperrt |

**Reihenfolge der Ausführung:** V4 und V5 zuerst, weil sie wenig Energie brauchen und nichts zerstören. Dann V1 und V3 auf derselben Platine. V2 zuletzt, weil dabei Bausteine ausfallen können. Vor V3 die Messung M1 aus `W02_messvorschriften.md` ausführen: Liegt die Induktivität der fertigen Akkuleitung samt Akku unter 0,40 µH, entfällt V3.

**Abkürzung:** Wird das Layout ohnehin noch einmal geöffnet, lassen sich alle fünf Fragen durch zusätzliche Bauplätze entschärfen (Abschnitt 9). Dafür spricht einiges: Fünf Befunde empfehlen unabhängig voneinander einen gedämpften Elko am Systembus (T04-01, T04-02, U01-01, U01-02, N31-02), und dafür gibt es heute keinen Bauplatz (nur Handarbeit zwischen TP6 und TP15). Entscheidet sich der Projektinhaber dafür, bleiben vor der Bestellung nur zwei kleine Messungen: Schritt 1d (startet U1 mit 100 Ω vor VS bei 28 bis 42 V sicher?) und V5 (Haltespannung der Schutzdiode). Alles andere wandert an den Prototyp. Bleibt das Layout dagegen, wie es ist, sind V1, V2 und V3 vor der Bestellung nötig.

## 2. Was schon ohne Versuch beantwortet ist

| Frage | Antwort | Quelle | Vorbehalt |
|---|---|---|---|
| Geht das Motion-Gate ohne Freigabe von selbst auf, wenn die Source-Leitung von U2 gerissen ist (N22-02, L02-01)? | Sehr wahrscheinlich nein. Während die Ladepumpe rund 113 µA liefert, steigt der Source-Anschluss nur um 0,75 V. Der Strom fließt also im Baustein nach Masse. | TPS4811-Q1, SLUSEE5E, S. 33, Bild 9-2; größer in SLUUCO3A, S. 6, Bild 5-2; gleich bei TPS1211-Q1 (SLUUCO4, S. 9) und TPS4810-Q1 (SLUUCV8, S. 6) | je ein Muster, beim TPS48110 Vorserie; Auflösung ±0,4 V |
| Wie lange fließt nach der Schnellabschaltung der eFuse kein Strom (T04-02)? | Rund 0,7 bis 0,9 ms, nicht einige Mikrosekunden. | SLVSE94G, S. 24, Bild 8-16, ausgemessen | 24 V, Kurzschluss blieb bestehen; ZT1a misst in SLVUBI8A, Bild 3, denselben Wert (0,69 bis 0,85 ms) |
| Wie schnell sperrt die eFuse? | In einem Bild von TI in rund 0,3 µs bei 50 A. | SLVUBQ5A, S. 10, Bild 7 | weiche Quelle, Schwestertyp TPS26633 |
| Reagiert EN von U1 auf Einbrüche unter 4 µs (B04-08, B16X-01)? | Wahrscheinlich nein. Vier Schwesterbausteine brauchen 6 bis 8 µs. | LM7480-Q1 S. 7: 8,1 µs; LM74912Q1EVM, SLUUCU8, S. 7: 5,9 und 6,9 µs, im Bild ausgemessen | für den LM74930 nicht zugesichert; 10 nF auf R29 bleiben sinnvoll |
| Zählt ein Taster, der über den Start hinaus gehalten wird (T09-01, T09-02)? | Nein, es braucht eine neue fallende Flanke. | LTC2954, S. 11 | offen nur für einen Druck innerhalb der Sperrzeit |

Die vollständige Liste mit 60 Eigenschaften, der günstigsten und der ungünstigsten Antwort und allen Fundstellen steht in `W05_ic_verhalten.csv`. Fertige Fragen an die Hersteller stehen in `W05_fragen_EN.md`. Eine Antwort von Texas Instruments auf TI-1, TI-5, TI-20 oder TI-23 kann den zugehörigen Versuch ersetzen.

## 3. Regeln für alle Versuche

- **Nur Labornetzteil und Kondensatorbank.** Kein Akku, keine Antriebe, keine Wandler. Eine Person beobachtet, eine zweite ist erreichbar.
- **Quelle:** Netzteil 0 bis 60 V mit Überspannungsschutz (OVP auf 45 V) und 1 A Strombegrenzung, dahinter eine Bank mit 1000 µF/63 V (Serienwiderstand höchstens 30 mΩ) und 10 µF Folie. Bei 42 V speichert die Bank 0,9 J, bei 24 V 0,3 J, bei 12 V 0,07 J. Mehr Kapazität ist verboten: Diese Energie steht jedem Fehler zur Verfügung.
- **Warum die Bank nötig ist:** Ein Netzteil allein ist zu weich. Im Handbuch des LM74930Q1EVM (SLUUCW6, S. 10) bricht der Eingang nach dem Kurzschluss für über 30 µs auf 0 V ein; ein Anwender maß mit 20-A-Netzteil nur 9 A statt 50 A (TI-Forum 1255726).
- **Schalter S1:** MOSFET mit 100 V und höchstens 3 mΩ, Gate-Treiber mit mindestens 4 A, angesteuert von einem Funktionsgenerator (Impulse 0,3 µs bis 50 ms). Kein Draht und kein Relais: Beide prellen.
- **Erdung:** Netzteil und Bank erdfrei betreiben; einziger Erdpunkt ist die Masse des Oszilloskops.
- **Messmittel:** Oszilloskop ab 200 MHz mit vier Kanälen, Differenztastkopf ab 100 MHz für Gate-Spannungen, Stromsonde oder Rogowski-Spule ab 20 MHz. Tastkopfmassen mit Federkontakt, keine Klemmleitung.
- **Steigern:** Immer mit 12 V beginnen, dann 24 V, zuletzt 42 V. Erst weitergehen, wenn die vorige Stufe verstanden ist.
- **Muster:** je Versuch mindestens drei Bausteine. Wegen der kleinen Zahl gilt eine Zeit nur dann als sicher, wenn das ungünstigste Muster sie um den Faktor 2 übertrifft.
- **Schutz:** Schutzbrille, Abdeckung aus Polycarbonat über dem Prüfling, Löschdecke in Reichweite. Die Bank nach jedem Lauf über 100 Ω/5 W entladen und nachmessen. Widerstände werden heiß.
- **Abbruch:** Rauch, Geruch, Spannung an einem Pin über dem Grenzwert, Ruhestrom doppelt so hoch wie zu Beginn. Nach jedem Kurzschlusslauf Ruhestrom und Einschaltschwelle prüfen; ein vorgeschädigter Baustein liefert falsche Antworten.
- **Aussagekraft:** Evaluationsplatinen sind eine Entscheidungshilfe, kein Sicherheitsnachweis. Texas Instruments schließt ihre Verwendung für Sicherheitsbewertungen in den Bedingungen aus. Die Messungen am Prototyp (Stufen T2 bis T4) bleiben Pflicht.

## 4. V1: Einbruch der Versorgung am Hauptschalter-Baustein (LM74930Q1EVM)

**Frage.** U1 bezieht seine Versorgung VS auf der Platine ungestützt vom Akkueingang. Ein harter Kurzschluss am Systembus zieht VS nach W02 für 1,0/1,8/2,9 µs unter 2,45 V, noch bevor die Kurzschlussstufe anspricht. Ohne angesteckte Wandler, also am Prüfstand, sind es 4 bis 17 µs. Laut Datenblatt (S. 19) löscht VS unter 2,1 bis 2,7 V den Fehlerspeicher. Wie lange der Einbruch dafür dauern muss, steht nirgends. Vergisst U1 den Fehler, startet er nach 0,4 bis 10 ms von selbst ein zweites Mal. Besteht der Kurzschluss noch, steigt der Strom diesmal langsam bis zur Kurzschlussschwelle, Q1 bis Q3 arbeiten dabei außerhalb ihres sicheren Bereichs (B04-01), und erst dann kommt die Meldung. Ist der Kurzschluss inzwischen weggebrannt, läuft der Roboter ohne Meldung weiter. Beides verletzt die gesperrte Anforderung MAIN-001 (Neustart nur mit dem Taster; B04-03).

**Umbau der Evaluationsplatine** (Bezeichner nach SLUUCW6, S. 11):

1. R13 (10 kΩ) durch 0 Ω ersetzen, D8 und C16 entfernen, C18 (1 µF) durch 100 nF/100 V X7R ersetzen. Damit liegt VS wie auf der Platine direkt am Eingang.
2. C1 (100 nF zwischen CAP und VS) durch 1 µF/25 V ersetzen.
3. C5 und C10 am Ausgang entfernen; auf den leeren Platz D2 eine Schottky-Diode 100 V/5 A setzen, Kathode an VOUT.
4. Eine PTVS1-043C-H mit Anschlüssen unter 10 mm zwischen J1 und J3 löten. Ohne sie treibt die Spule den Eingang rechnerisch auf 270 V.
5. TP9 (FLT) über 47 kΩ an getrennte 3,3 V, dazu 1 nF nach Masse, wie auf der Platine. J13 offen.
6. Steckbrücken: J5 1-2, J6 1-2, J7 offen, J8 2-3, J10 auf 3-4 und zugleich 5-6 (Verriegelung), J11 1-2 (kein Überstrom, außer in 1b), J14 abziehen (sonst Überspannungsabschaltung bei 37 V).
7. Zwischen Bank und J1 eine Luftspule L_q. 22 Windungen auf einem 30-mm-Rohr, 33 mm lang, ergeben rund 9 µH; 15 Windungen auf 24 mm rund 5 µH; 52 Windungen auf 78 mm rund 26 µH. Nachmessen.

**Messpunkte:** VS (TP6), HGATE gegen A (TP8 gegen TP16, Differenztastkopf), FLT (TP9), Strom in der Zuleitung. Einmal prüfen, dass EN (TP5) während des Einbruchs über 3 V bleibt.

**Ablauf:**

- **1a, Grenzdauer im Betrieb.** Last 1 kΩ, L_q rund 26 µH oder mehr. S1 zieht den Eingang (TP1 gegen TP3) für 0,3/0,5/1/2/3/5/10/20 µs auf Masse. Notieren, ab welcher Dauer HGATE fällt, ob FLT zieht und wann HGATE wiederkommt.
- **1b, Grenzdauer für den Fehlerspeicher.** J11 auf 3-4 (4 A), 6 A Last (2 Ω bei 12 V über einen zweiten MOSFET): U1 schaltet nach rund 0,7 ms ab und verriegelt. Danach dieselben Einbrüche. Notieren, ab welcher Dauer HGATE ohne Wechsel an EN wiederkommt.
- **1c, echter Kurzschluss.** J11 auf 1-2. S1 zwischen J2 und J4, 50 ms lang geschlossen, L_q 5, 9 und 26 µH, je 20 Läufe mit 12 V und mit 24 V. Mit 42 V nur, wenn das Ergebnis bis dahin nicht eindeutig ist.
- **1d, Abhilfe.** R13 = 100 Ω, C18 = 1 µF/100 V, Schottky-Diode 100 V/2 A von der gemeinsamen Source (TP16) nach VS. 1c wiederholen. Dann je zehn Kaltstarts bei 28, 33, 36 und 42 V, auch mit auf 0 °C gekühlter Platine. Zum Vergleich R13 = 2,2 kΩ und 10 kΩ: Anwender berichten, dass U1 damit über 32 V nicht oder erst nach mehreren Versuchen startet (TI-Forum 1662851).
- **1e, voller Akku.** J14 auf 1-2, Eingang mit einem Schlag auf 35,5 V legen. Das liegt zwischen den beiden Überspannungsschwellen der Evaluationsplatine (33,9 und 37,0 V). HGATE muss einschalten.
- **1f, EN.** EN (TP5) für 0,2 bis 10 µs auf Masse ziehen. Notieren, ab welcher Dauer HGATE fällt; erwartet 6 bis 8 µs.

**Erwartete Werte in 1c** (`W05_v1_vs_einbruch.txt`; Schwelle der Evaluationsplatine 20 A, Abschaltverzug 3,5 bis 5,5 µs):

| Eingang | L_q | VS unter 2,45 V | 20 A erreicht nach | U1 übersteht den Einbruch: Strom beim Abschalten | U1 setzt sich zurück: Strom beim Abschalten |
|---|---|---|---|---|---|
| 12 V | 5 µH | 12 bis 14 µs | 9 µs | 27 bis 31 A | 2,5 A je Mikrosekunde Reaktionszeit |
| 12 V | 10 µH | 22 bis 24 µs | 18 µs | 23 bis 25 A | 1,2 A je Mikrosekunde |
| 24 V | 5 µH | 8 bis 10 µs | 4 µs | 36 bis 44 A | 5 A je Mikrosekunde |
| 24 V | 10 µH | 12 bis 14 µs | 9 µs | 28 bis 32 A | 2,4 A je Mikrosekunde |

Gutes Bild: ein einziger Stromimpuls, FLT geht dabei auf low und bleibt dort, HGATE bleibt aus. Schlechtes Bild: Der erste Impuls endet weit unter 20 A, FLT bleibt high, und nach 0,4 bis 10 ms folgt ein zweiter Anlauf, bei dem der Strom langsam auf 20 A steigt; erst dann fällt FLT.

**Entscheidungsregel.** t_min ist die kürzeste Dauer, nach der ein Muster in 1b von selbst wieder einschaltet.

| Ergebnis | Folge |
|---|---|
| t_min mindestens 20 µs, oder FLT zieht in jedem Lauf von 1a bis 1c schon beim ersten Einbruch mindestens 1 µs auf low (das speichert U23 außerhalb von U1) | B04-03 entfällt. VS bleibt, wie es ist. |
| t_min zwischen 3 und 20 µs, kein FLT | Kein Umbau des Layouts. Am Prüfstand keinen harten Kurzschluss am Systembus ohne angesteckte Wandler ausführen; in die Prüfanleitung aufnehmen. |
| t_min unter 3 µs, kein FLT | B04-03 ist mit H zu führen. **Layout ändern:** 100 Ω, 1 µF und Schottky-Diode an VS, sofern 1d besteht. |
| t_min unter 0,5 µs | Zusätzlich genügt C1 = 1 µF nicht als Abhilfe gegen den Abriss beim Stopp (V3): VS fällt dort bis 0,4 µs unter 2,7 V, und der Hauptschalter ginge bei einem normalen Not-Halt auf. |
| HGATE kommt in 1d oder 1e nicht zuverlässig | Widerstand an VS verkleinern und wiederholen; bei 1e den Teiler R27/R28 so ändern, dass 42,4 V unter der Freigabeschwelle liegen. |

**Energie und Gefahr.** In der Spule höchstens 10 mJ, im Leistungstransistor je Neustart in den Kurzschluss 18 mJ (12 V) bis 63 mJ (42 V), in der Bank höchstens 0,9 J. Hauptgefahr ist ein Lichtbogen an J2 bis J4 und ein durchlegierter Q3; dann entlädt sich nur die Bank.

## 5. V2: Kurzschlussabschaltung der eFuse (TPS26630-33EVM mit TPS26631)

**Frage.** An den Eingangspins von U3 und U4 liegen auf der Platine nur 100 nF (bei 42 V wirksam 67 nF) hinter 57 bis 66 nH Zuleitung; die nächste Schutzdiode sitzt über 11 cm entfernt. Trennt die eFuse schnell und bei hohem Strom, überschreitet ihr Eingang den Grenzwert von 67 V (B09-01, B16-02). Nach N31-01 und U01-01 trennt sie außerdem bei fast jedem Stopp der Antriebe ab rund 20 A, weil der hochschwingende Bus die Wandler nachlädt; dann liegt ihr Eingang schon vorher bei rund 52 V. Aus dem Feld gibt es zwei Berichte: Ein Anwender meldet zwei ausgefallene Bausteine und misst beim Kurzschlussversuch 76,8 V für 64 ns am Eingang (TI-Forum 1537881). Ein anderer kann den Ausfall auf der Evaluationsplatine wiederholen, sobald dort Schutzdiode und Eingangskondensator fehlen (1493820). Die Platine liegt nahe an diesem Zustand: keine nahe Schutzdiode und nur 100 nF.

**Umbau** (Kanal 1, Bezeichner nach SLVUBI8A, S. 16):

1. U1 durch TPS26631RGER ersetzen (vom Hersteller so vorgesehen, S. 14).
2. Q1 entfernen, R14 und R15 mit 0 Ω bestücken. Eingang und Versorgungspin sind dann wie auf der Platine verbunden.
3. D2 (33 V) und C3 (1000 µF) entfernen. R5 = 22,6 kΩ (Überspannungsschwelle 49,9 V wie auf der Platine), R13 = 27 kΩ (Ausgang „gut“ bis 21,9 V).
4. C9 = 1 µF/100 V an TP9. Unmittelbar daneben eine PTVS1-043C-H gegen Masse, Anschlüsse unter 5 mm.
5. J4 auf 5-6 (2 A, gleicher Widerstand wie R50), J5 offen (Verriegelung).
6. Zwischen Bank und T1 zwei 10 cm lange, verdrillte Leitungen (rund 80 nH).

**Messpunkte:** Eingang direkt an TP9, Ausgang an TP4, Strom zwischen Ausgang und S1, FLT an TP1.

**Ablauf:**

- **2a.** 24 V, S1 unmittelbar an T2 (Schleife höchstens 0,15 µH), 10 Läufe mit 20 µs Dauer. Strom beim Abschalten und Fallzeit (90 auf 10 %) ablesen.
- **2b.** Dasselbe mit 0,3 m und 1 m Leitung (rund 0,3 und 0,8 µH).
- **2c.** 2a und 2b mit 42 V. Hier entscheidet sich der Versuch.
- **2d, nur wahlweise und zerstörend.** Schutzdiode entfernen, zuerst mit 1 µF, dann mit 100 nF an C9. Erwartet wird der Ausfall. Für die Entscheidung nicht nötig, weil sich die Spitze aus 2c berechnen lässt.
- **2e, Pause.** 42 V, Ausgang mit 47 Ω belastet, S1 nur 3 µs geschlossen. Zeit bis zur Rückkehr des Ausgangs ablesen. Erwartet 0,7 bis 0,9 ms.

**Erwartete Spitze am Eingang der Platine** in Volt, gerechnet mit 42 V und 62 nH (`W05_v2_efuse.txt`); Grenze 67 V:

| Strom beim Abschalten | 100 nF, Fallzeit 100 ns | 100 nF, 200 ns | 100 nF, 400 ns | 1 µF, 100 bis 200 ns | 1 µF, 400 ns |
|---|---|---|---|---|---|
| 45 A | 78 | 69 | 55 | 56 bis 58 | 54 |
| 60 A | 90 | 78 | 60 | 60 bis 63 | 57 bis 58 |
| 80 A | 106 | 90 | 66 | 66 bis 70 | 63 bis 64 |
| 100 A | 122 | 102 | 72 | 72 bis 77 | 68 bis 69 |
| 130 A | 147 | 120 | 81 | 82 bis 88 | 76 bis 77 |

Die Zuleitungsinduktivität der Platine geben die Rechnungen dieser Prüfung mit 25 bis 66 nH an; die Tabelle nimmt mit 62 nH den ungünstigen Rand. Mit 4,7 µF/100 V (1210, wirksam 1,7 µF) sind es bei 130 A noch 63 V. Mit einer Schutzdiode (Knick 53 V) unmittelbar am Eingang bleiben es in allen Fällen 55 bis 58 V. Beim Stopp (Bus auf 52 V, 200 ns) ergeben 50 A mit 100 nF 64 bis 82 V, mit 1 µF 61 bis 70 V und mit 4,7 µF 57 bis 61 V. Im Bild von TI sind es 50 A und rund 0,3 µs; an einem steifen Bus ist mehr Strom zu erwarten.

**Entscheidungsregel.** Den größten Strom und die kürzeste Fallzeit aus 2c in die Tabelle eintragen.

| Ergebnis | Folge |
|---|---|
| Tabellenwert mit 100 nF unter 60 V (Strom höchstens 60 A und Fallzeit mindestens 400 ns) | B09-01 und B16-02 entfallen. |
| Tabellenwert mit 1 µF höchstens 60 V, Fallzeit mindestens 200 ns | Nur Bestückung: C21 und C26 = 1 µF/100 V in 0805. Beim Stopp aus mehr als rund 80 A bleibt eine knappe Reserve; in Stufe T4 nachmessen. |
| Tabellenwert mit 1 µF 60 bis 67 V | Bestückung wie oben; in Stufe T4 am Eingangspin nachmessen, bevor Leitungen angeschlossen werden. |
| Tabellenwert mit 1 µF über 67 V (ab rund 70 A) | **Layout ändern:** 4,7 µF/100 V in 1210 oder eine Schutzdiode der Klasse von D2 höchstens 10 mm neben die Eingangspins von U3 und U4 setzen. |
| Pause in 2e über 0,1 ms | 10 nF an R44 und R54 verhindern die Überspannungsabschaltung nach einem Stopp nicht. Nötig sind der gedämpfte Kondensator am Systembus (V3) oder genug Eingangskapazität am PC-Wandler. |

**Energie und Gefahr.** Durchlass bis zum Abschalten höchstens 11 mJ, Bank 0,9 J. Der Baustein kann mit einem Knall aufreißen: Abdeckung schließen. Mindestens fünf Bausteine bereitlegen. Ein ausgefallener TPS2663 hat meist einen Kurzschluss zwischen Eingang und Ausgang; nach jedem Lauf messen.

## 6. V3: Not-Halt aus hohem Strom im Maßstab 1:4 (LM74930Q1EVM)

**Frage.** Öffnet das Motion-Gate unter 30 bis 60 A, schwingt der Systembus auf rund 50 V, und der Strom kehrt zum Akku um. Sperrt U1 mitten in diesem Rückstrom, reißt er ab und zieht den Akkueingang unter Masse. U1 verträgt dort −1 V (T04-01; nach W02 in 24 bis 34 % solcher Stopps). Ob es dazu kommt, hängt davon ab, wie schnell U1 bei wenigen Millivolt Rückspannung reagiert. Zugesichert ist nur ein Sprung auf −100 mV. Die drei Gegenprüfungen schätzen die Häufigkeit unterhalb von −1 V sehr verschieden (2 bis 56 % der Stopps), vor allem weil sie die Messstrecke von U1 mit 0,6 bis 1,4 nH unterschiedlich ansetzen (N32-02). Der Versuch misst deshalb zuerst den Verzug von U1; die Tiefe auf der Platine folgt daraus durch Rechnung.

**Warum verkleinert.** Teilt man alle Ströme und Kapazitäten durch vier und vervierfacht Induktivitäten und Widerstände, bleiben Spannungen, Zeiten und die Messspannung an U1 gleich. Statt 60 A fließen 15 A, und ein Abriss belastet die Pins mit einem Viertel des Stroms.

**Umbau** (zusätzlich zu V1, Zustand nach 1c mit R13 = 0 Ω):

1. Q4 (60 V) durch einen MOSFET mit 100 V und 2,3 bis 2,7 mΩ im gleichen 5 x 6-mm-Gehäuse ersetzen, zum Beispiel BSC027N10NS5. Mit dem alten Q4 liefe der Versuch in den Durchbruch.
2. 62 oder 68 nF/25 V zwischen DGATE (TP7) und A (TP16), damit U1 dieselbe Gate-Last von 72 nF sieht.
3. L_q = 3,8 µH (viermal 0,955 µH; nach M1 anpassen), Widerstand der Zuleitung insgesamt rund 0,18 Ω.
4. Eingang: C2 entfernen, C18 = 18 nF (entspricht C1 = 100 nF) oder 100 nF (entspricht C1 = 1 µF, wirksam 0,41 µF).
5. Ausgang: 1,2 µF Folie und eine PTVS1-043C-H zwischen J2 und J4. D2 aus V1 entfernen.
6. Schwankt VS mit 18 nF schon in Ruhe um mehr als 1 V, 33 nF nehmen und die übrigen Werte im selben Verhältnis ändern.
7. Last: 5,1/3,4/2,5 Ω induktivitätsarm mit Freilaufdiode, dahinter S1 nach J4. Das ergibt 7,5/11/15 A, auf der Platine 30/45/60 A.

**Messpunkte:** Eingang und VS (TP1, TP6), DGATE gegen A (TP7 gegen TP16), HGATE gegen A (TP8 gegen TP16), Ausgang (TP2), Strom in der Zuleitung.

**Ablauf.** S1 für 0,1 ms schließen, dann in unter 100 ns öffnen. Je 20 Läufe bei 33, 38 und 42 V und den drei Strömen. Zuerst mit 100 nF am Eingang, erst danach mit 18 nF. Zum Schluss 22 µF/63 V mit 1,2 Ω an den Ausgang legen (entspricht 100 µF mit 0,3 Ω) und wiederholen. Eine zweite Reihe mit dem Anschluss C von U1 hinter R2 statt vor R2 fahren (Leitung von Pin 24 auftrennen und an VOUT legen): Damit wächst die Messstrecke von rund 2,5 auf 3,5 mΩ und um einige Nanohenry, wie es N32-02 für die Platine rechnet.

**Erwartete Werte** bei 38 V (`W05_v3_stopp.txt`; Messstrecke 0,61 mΩ und 0,78 nH, ohne Wandler gerechnet, also strenger als im Roboter):

| Verzug von U1 | Rückstrom beim Abriss | L_q 3,8 µH: Eingang mit 18 nF / 100 nF | L_q 6 µH: Eingang mit 18 nF / 100 nF |
|---|---|---|---|
| 0,5 µs | 2,5 bis 3,2 A | +1 V / +20 V | −21 V / +12 V |
| 1 µs | 3,8 bis 3,9 A | −17 V / +14 V | −33 V / +8 V |
| 2 µs | 4,8 bis 5,7 A | −44 V / +4 V | −50 V / +1 V |
| über 4 µs | kein Abriss | Eingang schwingt nur | Eingang schwingt nur |

**Entscheidungsregel.**

| Ergebnis | Folge |
|---|---|
| DGATE bleibt in allen Läufen beider Reihen an | T04-01 und T04-02 entfallen. Kein Umbau. |
| Mit 100 nF bleibt der Eingang über +3 V, HGATE bleibt an | Nur Bestückung: C1 = 1 µF/100 V auf der vorhandenen Lötfläche. |
| Mit 100 nF fällt der Eingang unter 2,7 V, HGATE bleibt an | wie oben, dazu Reserve am Prototyp nachweisen |
| Mit 100 nF fällt HGATE ab | **Layout ändern:** gedämpfter Elko am Systembus nahe Q4 bis Q6 (100 µF mit 0,3 Ω nach T04-01 oder 220 µF/80 V mit 50 bis 100 mΩ nach U01-01). VS allein zu stützen genügt nicht (N32-01). |
| DGATE sperrt, und die Pause aus V2 (2e) liegt über 0,1 ms | Der PC-Zweig bleibt nach einem Stopp 3 bis 8 ms stromlos. Den gedämpften Kondensator vorsehen oder am PC-Wandler mindestens 680 µF (45 W) nachweisen. |

**Energie und Gefahr.** Je Lauf 32 bis 63 mJ in der Last, Bank 0,9 J. Der Lauf mit 18 nF kann U1 beschädigen; dafür ein eigenes Muster verwenden und ihn weglassen, wenn C1 ohnehin auf 1 µF geändert wird.

## 7. V4: Gerissene Source-Leitung am Motion-Gate (TPS48110Q1EVM)

**Frage.** U2 sperrt das Motion-Gate, indem er die Gates mit dem Pin SRC verbindet. Dieser Pin hängt auf der Platine an einer einzigen Kette aus drei 0,3-mm-Durchkontaktierungen (L02-01). TI schreibt für diesen Baustein, der Transistor schalte bei offenem SRC ab, für fünf Schwesterbausteine das Gegenteil. Dass das Gate ohne Freigabe von selbst aufgeht, ist nach den Bildern von TI unwahrscheinlich geworden (Abschnitt 2) und wird hier nur kontrolliert.

**Umbau** (Bezeichner nach SLUUCO3A, S. 3):

1. U1 ist in der Stückliste ein Vorserienbaustein (PTPS48110-Q1). Durch TPS48110AQDGXRQ1 ersetzen.
2. Die Bahn von SRC (Pin 13) und C6 zum Ausgang hinter C6 auftrennen und eine Drahtbrücke W1 über die Trennstelle legen.
3. Parallel zu C6 zwei Kondensatoren 4,7 µF/25 V. Zwischen TP5 (GATE) und Ausgang 2,2 MΩ. C9 = 47 nF/100 V und R15 = 10 Ω bestücken (Gate gegen Masse wie C400 und R400). Eine 15-V-Zenerdiode vom Knoten SRC (Anode) nach TP5 (Kathode).
4. Ausgang mit 100 µF/63 V und 1 kΩ belasten. Eingang 42 V, 0,5 A Begrenzung.

**Messpunkte:** nur TP5 und TP2 mit Tastköpfen 10:1. Den Knoten SRC selbst nicht antasten: Schon 10 MΩ verfälschen das Ergebnis.

**Ablauf:**

- **a.** W1 geschlossen, INP (TP6) an Masse, einschalten. Soll: beide Spannungen unter 1 V.
- **b.** W1 offen, sonst wie a, 60 s aufzeichnen (entspricht dem Riss an der ersten Durchkontaktierung).
- **c.** Wie b, aber C6 und die Zusatzkondensatoren mit dem unteren Ende an den Ausgang (nur der Pin offen).
- **d.** W1 geschlossen, INP high, Ausgang auf 42 V. W1 öffnen, 1 s warten, INP auf low. Zeit messen, bis TP5 um 9 V gefallen ist und bis der Ausgang fällt.
- **e.** Wie d, aber C6 über 10 Ω kurzgeschlossen statt W1 geöffnet.

**Erwartete Werte** (`W05_v4_src.txt`): In b und c mit innerem Rückweg TP5 höchstens 1 bis 3 V und Ausgang unter 1 V. Ohne inneren Rückweg erreicht TP5 nach 2 ms 3 V, und der Ausgang steht nach rund 17 ms auf 30 V. In d mit Rückweg 10 bis 30 ms bis zum Sperren, ohne ihn Sekunden bis Minuten.

**Entscheidungsregel.**

| Ergebnis | Folge |
|---|---|
| b und c: Ausgang bleibt 60 s unter 1 V (bis 3 V ist unkritisch, Wert notieren) | N22-02 entfällt, ebenso der Teil „schaltet von selbst ein“ in L02-01 und F02-01. |
| b oder c: Ausgang steigt über 3 V | N22-02 gilt. Layout ändern oder Draht von C9.2 nach R18.2. |
| d: gesperrt in unter 5 ms | Der Teil U2 von L02-01 wird N. |
| d: 5 bis 100 ms | Der Transistor arbeitet solange im Linearbetrieb; zweite Durchkontaktierungen bei der nächsten Layoutänderung. |
| d: länger als 100 ms | Die Kette vor der Bestellung doppelt ausführen oder die Abgriffe in Stufe T0 vierdrähtig messen und das Restrisiko annehmen. |

**Energie und Gefahr.** Höchstens 0,1 J am Ausgang. Ungefährlich.

## 8. V5: Haltespannung der Schutzdiode (PTVS1-043C-H)

**Frage.** Die Kennlinie der Diode springt nach dem Durchbruch auf eine kleinere Spannung zurück. Wie weit, nennt Bourns nicht. D1 liegt vor allen Schaltern am Akku und bricht bei jedem Anstecken kurz durch. Bliebe ihre Haltespannung unter 42,0 V, führte sie danach Dauerstrom (B16-11). Gerechnet liegt sie zwischen 47 und 50 V, im ungünstigsten denkbaren Fall bei 0 °C bei 42,1 V. Ein anderer Hersteller sichert für vergleichbare Dioden eine Haltespannung oberhalb der Betriebsspannung ausdrücklich zu (Littelfuse 5.0SMDJ-FB, nur ab 58 V).

**Aufbau.** Fünf bis acht Dioden, einzeln mit kurzen Anschlüssen geprüft. Speicher: 470 µF/63 V, über 1 kΩ auf U0 geladen, dann vom Netzteil getrennt und über eine Schottky-Diode 100 V/5 A mit dem Prüfling verbunden. Zündimpuls: 4,7 µF Folie auf 58 V, über 0,33 Ω und S1 an den Prüfling. Damit fließen je nach Muster 15 bis 30 A, ähnlich wie beim Anstecken des Akkus. Keine Spannung liegt über 60 V.

**Ablauf:**

- **a.** Durchbruchspannung bei 10 mA messen, bei 25 °C und bei 0 °C (Soll 48 bis 53 V und 46,8 bis 51,7 V).
- **b.** U0 = 42,5 V, zünden, Spannung am Prüfling und am Speicher 1 ms lang aufzeichnen. Fünf Läufe je Muster bei 25 °C, 0 °C und −10 °C.
- **c.** Wie b mit U0 = 46,3 V (höchste Busspannung beim Bremsen) bei 25 °C und 0 °C.
- **d.** Aus dem Zündimpuls die Klemmspannung bei 10 und 20 A ablesen.

**Erwartete Werte.** Sperrt die Diode wieder, bleibt der Speicher auf U0. Leitet sie weiter, fällt der Speicher auf die Haltespannung und bleibt dort stehen; dieser Wert plus 0,5 V Schottky-Abfall ist das Ergebnis. Beispiel: von 46,3 auf 43,6 V am Speicher, also 43,1 V Haltespannung; umgesetzt werden dabei rund 60 mJ.

**Entscheidungsregel** (ungünstigstes Muster, kälteste Stufe):

| Haltespannung | Folge |
|---|---|
| in b und c keine Entladung, also über rund 45,8 V | B16-11 entfällt. |
| 44 bis 45,8 V | D1 und D2 bleiben; Wert in die Unterlagen aufnehmen. |
| 43 bis 44 V | D1 bleibt (Abstand zum vollen Akku mindestens 1 V). D2 am Systembus durch einen anderen Typ ersetzen, weil der Bus beim Bremsen 43,3 V erreicht. |
| unter 43 V | **Layout ändern:** D1 und D2 durch 43-V-Lawinendioden ohne Rücksprung ersetzen. Sie haben ein anderes Gehäuse. |

**Energie und Gefahr.** Speicher höchstens 0,5 J. Die Diode kann platzen: Abdeckung schließen. Nie ein Netzteil mit mehr als 50 mA dauernd am leitenden Prüfling lassen.

## 9. Statt messen: vorsorgliche Bauplätze

Wenn das Layout aus anderen Gründen geöffnet wird, erledigen diese Ergänzungen die fünf Fragen. Bis auf den Elko am Systembus, die 4,7 µF an den eFuses und C1 = 1 µF dürfen sie unbestückt bleiben, bis der Prototyp gemessen ist.

| Versuch | Ergänzung im Layout | Hinweis |
|---|---|---|
| V1 | Bahn zu VS von U1 über einen Bauplatz 0603 führen (0 oder 100 Ω), 1 µF/100 V und Platz für eine Schottky-Diode von MAIN_COMMON nach VS | C2 bleibt am Pin VS. Nur zusammen mit C1 = 1 µF und einer Klemme am Akkueingang umsetzen (N32-01, B03A-01). |
| V2 | an den Eingangspins von U3 und U4 je ein Platz 1210 für 4,7 µF/100 V, wahlweise dazu eine Schutzdiode in SMB, mit eigenem Massebezug | U01-01 empfiehlt 4,7 µF zusammen mit dem Elko am Systembus |
| V3 | Platz für einen Elko 100 bis 220 µF, mindestens 63 V, besser 80 V, mit zusammen 50 bis 300 mΩ zwischen SYS_BUS_P und BATT_N nahe Q4 bis Q6 | wirkt zugleich gegen T04-02, U01-01, U01-02 und N31-02; der Einschaltstrom ist nach U01-01 unkritisch |
| V4 | zweite Durchkontaktierung an jedem Lagenwechsel der Source-Leitung, D415, C9 und C29 unmittelbar an MOTION_COMMON | L02-01 nennt die freien Flächen |
| V5 | zweites Landmuster (SMC) parallel zu D1 und D2 | nur eines bestücken |

## 10. Teile und Protokoll

**Teile:** LM74930Q1EVM, TPS48110Q1EVM, TPS26630-33EVM; LM74930QRGERQ1 (3), TPS26631RGER (5), TPS48110AQDGXRQ1 (2), PTVS1-043C-H (10); MOSFET 100 V/höchstens 3 mΩ in 5 x 6 mm (3, für Q4 und S1), Gate-Treiber; Schottky-Dioden 100 V/2 A und 100 V/5 A; Folienkondensatoren 18 nF, 100 nF, 1,2 µF, 4,7 µF, 10 µF/100 V; Elkos 470 µF und 1000 µF/63 V; Drahtwiderstände 2,5 bis 5,1 Ω/50 W. Preise und Lieferbarkeit sind nicht geprüft.

**Je Lauf festhalten:** Datum, Musternummer, Umbauzustand mit Foto, Eingangsspannung, L_q, Kapazität am Eingang, Temperatur, Bilddatei, abgelesene Werte, Ruhestrom vorher und nachher, Urteil nach der Entscheidungsregel. Auch misslungene Läufe aufbewahren.

**Was der Plan nicht leistet:** Streuung über Lose, Alterung und Temperaturen über 40 °C bleiben offen, ebenso die Festigkeit gegen negative Spannung an VS und den Messeingängen von U1. Letztere wird nicht gemessen, weil wenige Muster sie nicht beweisen können; dort ist die Beanspruchung zu beseitigen (C1 = 1 µF, Klemmdiode nach B03A-01). Der zulässige Rückstrom der eFuse (S06-01) entscheidet nicht über das Layout; Abhilfe ist eine Diode oder Drossel im Kabel.

## 11. Quellen

Texas Instruments (https://www.ti.com/lit/pdf/ und die Nummer): SNOSDF6 (LM74930-Q1), SLUUCW6 (LM74930Q1EVM), SLUSEE5E (TPS4811-Q1), SLUUCO3A (TPS48110Q1EVM), SLUUCO4 (TPS1211Q1EVM), SLUUCV8 (TPS4810Q1EVM), SLUUCU8 (LM74912Q1EVM), SLVSE94G (TPS2663), SLVUBI8A (TPS26630-33EVM), SLVUBQ5A (TPS2663-166EVM), SFFS364, SFFS634, SFFS636 (Fehlerarten der Pins). Bourns: PTVS1-xxxC-H Rev. 10/26, Anwendungsbericht e/ESD2243. Analog Devices: LTC2954. Beiträge im TI-Forum (https://e2e.ti.com, Nummern 1194849, 1255726, 1337855, 1493820, 1537881, 1662851) sind nur als Auszug einer Suchmaschine gelesen, weil das Forum automatische Abrufe ablehnt; sie lassen sich im Browser ohne Anmeldung öffnen und sollten vor der Entscheidung selbst gelesen werden.

Eigene Rechnungen: `W05_v1_vs_einbruch.py`, `W05_v2_efuse.py`, `W05_v3_stopp.py`, `W05_v4_src.py`, `W05_energie.py`, `W05_bild_bst.py`, `W05_bild_zeiten.py`, jeweils mit Ausgabe `.txt`; Randbedingungen aus `stand/randbedingungen.json` und `W02_kipppunkte.csv`.
