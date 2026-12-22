# Bauteilnachweis: Abweichungen, die in keinem Eintrag stehen

Stand: 22. Dezember 2026. Grundlage sind die Datenblätter, die in `stand/nachweis_bauteile.csv` je Teilenummer mit Fassung und Seite genannt sind. Verglichen wurde mit der Liste `stand/eintraege.json` (518 Einträge).

Keine der sieben Abweichungen verhindert die Bestellung der Platine. Vorgeschlagen sind das Gewicht N (niedrig) für die erste und I (Hinweis) für die übrigen. Alle Zahlen stammen aus den genannten Seiten oder aus der angegebenen Rechnung. Eine Gegenprüfung steht noch aus.

## 1. TH20 und TH21: Murata schließt Dauerbetrieb bei Wärme und Schutzaufgaben aus

**Was nicht stimmt.** TH20 und TH21 (NCP18XH103F03RB) sind die Fühler, mit denen die Firmware die Platine vor Überhitzung schützt. Genau dafür lässt Murata den Typ nicht zu. Das Blatt erlaubt Haushaltsroboter nur, wenn die Aufgabe des Fühlers nicht unmittelbar Menschen oder Sachwerte schützt. Es verbietet außerdem Anwendungen, die bei hoher Temperatur dauernd unter Spannung stehen, weil Silber in den Anschlüssen wandern kann. Als Folge nennt es falsche Widerstandswerte und Kurzschluss. Es verlangt in jedem Fall eine Absicherung im Gerät gegen einen Ausfall des Fühlers.

**Was dadurch passiert.** Ein Kurzschluss liest sich als sehr heiß und löst einen unnötigen Stopp aus. Ein zu hoher Widerstand liest sich als zu kalt; dann kommt der Stopp zu spät. Die verlangte Absicherung fehlt, denn einen offenen Fühler erkennt die Firmware nicht (B11-02, B20-01).

**Zahlen und Fundstellen.**
- Murata, Dokument JEWB01BR-2600G, S. 1 (Anwendungsbereich), S. 17, Nr. 3 („Do not use chip NTC Thermistor for the application that require continuous operation under high temperature condition … Silver electrochemical migration“) und Nr. 4 („Be sure to add an appropriate fail-safe function“).
- Die Platine erreicht an TH20 86 °C und an TH21 90 °C bei 50 A dauernd und 40 °C Luft (Wärmerechnung des Entwurfs). Die Firmware stoppt die Antriebe bei 70 °C und fährt bei 80 °C herunter (`contracts/hardware/pmu-parameters.yaml`, 0x0302 und 0x0303). Im zulässigen Betrieb liegen die Fühler also bis rund 80 °C.
- Ab welcher Temperatur und Dauer die Warnung gilt, sagt das Blatt nicht. Als Beispiele nennt es Basisstationen und Rechenzentren.

**Abhilfe.** Für A3 die Prüfung auf offenen, kurzgeschlossenen und unglaubwürdigen Fühler aus B11-02 und B20-01 umsetzen und beide Fühler miteinander vergleichen. Für die nächste Revision einen Fühler wählen, dessen Datenblatt Dauerbetrieb bei Wärme zulässt. Ob der Nachfolger NCU18XH103F60RB das tut, ist nicht geprüft.

**Vorschlag:** N, Ergänzung zu B11-02 und B20-01.

## 2. Lötflächen: Bei 65 Murata-Teilen ist die Abweichung größer, als U09-03 angibt

**Was nicht stimmt.** U09-03 nennt für 68 Kondensatoren in 0805 eine um 29 bis 34 % zu große Lötfläche und führt die Bauform 0603 mit 84 bis 108 % als unauffällig. Murata gibt die Maße aber getrennt nach der Maßtoleranz des Bauteils an. Für Teile mit ±0,10 mm sind die empfohlenen Lötflächen deutlich kleiner.

| Bauteile | Lötfläche auf A3 | Größte empfohlene Lötfläche beim Löten im Ofen | Verhältnis |
|---|---|---|---|
| 55 Kondensatoren 0805 mit ±0,10 mm: die 46 Stück GRM21BR71C104KA01L sowie C201, C203, C204, C237 bis C239, C242, C254, C402 | 1,00 × 1,45 mm | 0,60 × 1,25 mm | 193 % |
| 10 Kondensatoren 0805 mit ±0,15 mm: C1, C8, C21, C26, C30, C200, C241, C303, C309, C405 | 1,00 × 1,45 mm | 0,80 × 1,40 mm | 129 % |
| 8 Kondensatoren 0603 mit ±0,10 mm: C302, C304 bis C308, C310, C311 | 0,90 × 0,95 mm | 0,70 × 0,80 mm | 153 % |
| TH20, TH21 (0603) | 0,80 × 0,95 mm | 0,70 × 0,80 mm | 136 % |

**Was dadurch passiert.** Murata warnt, dass zu viel Lot die Biegespannung im Bauteil erhöht und die Keramik reißen kann. Am schwersten wiegt das an Teilen mit Akkuspannung (B03C-03). Von den 55 stark abweichenden Teilen ist das nur C242; er hängt hinter R225 am Akkuplus (F04-01). An den übrigen liegen im Betrieb höchstens 5,15 V.

**Fundstellen.** Murata, Tabelle „Reflow Soldering Method“: GRM21BR71C104KA01-01 S. 26, GRM21BR61A106KE19-01 S. 25, GRM21BR72A103KA01-01C S. 27, GRM1885C1H101JA01-01A S. 27, GCM21BR72A104KA37-01A S. 27; Fühler: JEWB01BR-2600G S. 20. Rechnung: `rechnungen/NB03_landmasse.py`. Ein Fehler im engeren Sinn ist das nicht: KEMET nennt für 0805 sogar 1,15 × 1,45 mm und für 0603 0,95 × 1,00 mm (C1002_X7R, S. 12), und Murata überlässt die Bestätigung der Maße dem Anwender.

**Abhilfe.** Kein Kupfer der A3 ändern. In U09-03 die Zahlen berichtigen. Wenn die Pastenöffnungen wie dort vorgeschlagen verkleinert werden, C242 gesondert abstimmen: Ein Viertel weniger ergibt 1,09 mm², Murata empfiehlt für dieses Teil 0,75 mm².

**Vorschlag:** I, Berichtigung von U09-03.

## 3. TH20 und TH21: Die geplante Reinigung passt nur zu bestimmten Flussmitteln

**Was nicht stimmt.** B15-04 und B17-09 empfehlen, die Platine nach dem Löten reinigen zu lassen. Murata verbietet das Reinigen des Fühlers, wenn mit einem Flussmittel gelötet wurde, das auf der Platine bleiben darf („Please do not clean the products if using a non-washed type of flux“). Wasserlösliche Flussmittel sind für den Fühler ganz ausgeschlossen.

**Was dadurch passiert.** Bestellt man die Reinigung ohne diese Vorgabe, können sich der Widerstand und die Anschlüsse der beiden Fühler verändern. Eine verfälschte Temperatur fällt ohne Vergleichsmessung nicht auf.

**Fundstellen.** Murata JEWB01BR-2600G, S. 18 (nur Flussmittel auf Harzbasis, höchstens 0,1 % Halogen) und S. 19 (2-Propanol, höchstens 5 Minuten bei Raumtemperatur oder 2 Minuten bei 40 °C, danach sofort trocknen). Andere Reiniger nennt das Blatt nicht. Eine Beschichtung mit Harz ist nur nach eigener Erprobung zulässig.

**Abhilfe.** Die Vorgabe an den Bestücker um diese Grenzen ergänzen, zusammen mit dem Ultraschallverbot für das Funkmodul (B17X-01). Nach der Reinigung beide Fühler bei bekannter Raumtemperatur mit einem Thermometer vergleichen.

**Vorschlag:** I, bei der Umsetzung von B15-04, B17-09 und B17X-01 mitnehmen.

## 4. R26 und R31 tragen keinen Aufdruck

**Was nicht stimmt.** R26 (10,1 kΩ) und R31 (39,7 kΩ) stehen nur in der Reihe E192. Yageo bedruckt Widerstände der Reihe RT nur, wenn der Wert in E24 oder E96 steht. Beide Teile sind also blank.

**Was dadurch passiert.** Eine Verwechslung ist mit dem Auge und mit der automatischen Sichtprüfung nicht zu erkennen. Sind beide gegeneinander vertauscht, schaltet der Hauptschalter bei Unterspannung erst unter rund 7,8 V statt bei 29,1 V ab, und die Überstromschwelle des Motion-Gates steigt rechnerisch von 61 auf rund 240 A. Die Kurzschlussabschaltung bleibt erhalten.

**Zahlen und Fundstellen.** Yageo RT, V.17, S. 4 („RESISTANCE VALUE IS NOT IN E-24 / E96 SERIES: No marking“) und S. 5, Fußnote 2. Unterspannung: 0,551 V × (1 + 523 kΩ / 39,7 kΩ) = 7,8 V. Überstrom: TI TPS4811-Q1, SLUSEE5E, S. 9: 30,6 mV bei 39,7 kΩ; mit 10,1 kΩ rechnerisch 120 mV an 0,5 mΩ.

**Abhilfe.** Der Prüfplan verlangt in Stufe V1, die Widerstandswerte zu prüfen. Für R26 und R31 „messen, nicht ablesen“ dazuschreiben. Die Schwellenmessung in Stufe V3 deckt den Fehler ebenfalls auf.

**Vorschlag:** I, Ergänzung zu T06-03.

## 5. J7 bis J12, J14, J15 und J18: Die Löcher für die Befestigungsschrauben fehlen

**Was nicht stimmt.** Phoenix Contact sieht an jeder Leiste zwei Löcher mit 2,4 mm Durchmesser vor. Damit lässt sich die Leiste auf der Platine festschrauben (Blechschraube ISO 1481-ST 2,2 × 6,5 C, 0,3 Nm). Auf A3 fehlen diese Löcher, und keine Unterlage des Entwurfs erwähnt sie.

**Was dadurch passiert.** Der Gegenstecker wird mit der Leiste verschraubt. Zug und Hebel aus dem Kabel gehen deshalb vollständig auf zwei oder drei Lötstifte mit 1 × 1 mm.

**Fundstellen.** Phoenix Contact 1776508 und 1776511, S. 2 („Attachment on the PCB“); Serienzeichnung 00855760/06, S. 7 im Blatt 1776524 („optional for fastening screw“). Das Wort „optional“ steht in der Zeichnung; ein Verstoß gegen eine Vorgabe ist es also nicht. Auf der Platine haben die Footprints nur die Lötstifte mit 1,4 mm Bohrung.

**Abhilfe.** Für A3 die Kabel dicht neben den Steckern abfangen und das in die Montageanleitung schreiben (B18-04). Für die nächste Revision die Löcher aufnehmen, soweit Platz ist.

**Vorschlag:** I.

## 6. D400 bis D403 und D407 bis D410 sind feuchteempfindlich

**Was nicht stimmt.** Die acht Schutzdioden TPD1E10B06DYAR haben die Feuchteklasse 3. Die Angaben für den Bestücker nennen als empfindliche Teile nur das Funkmodul U10 und „ICs“. Eine kleine Diode übersieht man dort leicht.

**Was dadurch passiert.** Liegt eine angebrochene Rolle länger als 168 Stunden offen, kann das Gehäuse beim Löten reißen. Der ESD-Schutz der Stecker kann dann beschädigt sein, ohne dass es auffällt.

**Fundstellen.** TI SLLSEB1G, S. 22 („Level-3-260C-168 HR“); `HomeMy_PMU_A3_assembly_notes_EN.txt`, letzter Punkt. Klasse 2 (ein Jahr) haben laut Bestelltabellen U1, U2, U11, U30 und U31. Klasse 3 hat sonst nur U10 (ESP32-S3-WROOM-1 v1.8, S. 47), soweit die Datenblätter eine Klasse nennen. Unter den Halbleitern nennen sie keine Klasse für Q1 bis Q11, Q20, Q21 und Q40 bis Q44, für D62, D404 bis D406, D411 bis D414 und D416 sowie für U15, U16 und U21.

**Abhilfe.** Im Satz zu den feuchteempfindlichen Teilen die acht Dioden nennen. Für die Teile ohne Angabe gilt die Klasse auf der Verpackung.

**Vorschlag:** I, zusammen mit B17-09 und B17X-01.

## 7. TH20 und TH21: Der Messstrom liegt über dem Nennwert, ohne merkliche Folge

**Was nicht stimmt.** Murata nennt für den Fühler einen höchsten Messstrom von 0,100 mA. Mit R260 und R261 (je 10 kΩ an 3,3 V) fließen 0,165 mA bei 25 °C und 0,28 mA bei 80 °C.

**Was dadurch passiert.** Nichts Merkliches. Der Nennwert ist als der Strom festgelegt, der den Fühler ohne Platine um 0,1 K erwärmt. Auf der Platine sind es höchstens 0,09 K (0,27 mW bei 3,0 mW/K). Die zulässige Spannung von 5,00 V wird mit 1,65 V eingehalten.

**Fundstellen.** Murata JEWB01BR-2600G, S. 2 (Fußnote 3) und S. 3.

**Abhilfe.** Keine nötig.

**Vorschlag:** I, nur zur Vollständigkeit.

## Berichtigungen an vorhandenen Prüfunterlagen

- **U09-03:** siehe Abschnitt 2.
- **`rechnungen/S03_teile.csv`, Grenztemperaturen:** PMEG10020ELRX (D405, D406) verträgt 175 °C an der Sperrschicht, nicht 150 °C (Nexperia, 1. Januar 2023, S. 2). Die GH-Stecker J16, J17 und J24 sind im Katalogblatt vom Oktober 2025 bis 105 °C angegeben, nicht bis 85 °C (JST eGH, S. 1); ältere Dateien von JST nennen −25 bis 85 °C. Beide Berichtigungen vergrößern nur die Reserve.
- **PTVS1-043C-H (D1, D2):** Bourns hat das Blatt im Oktober 2026 neu ausgegeben (REV. 10/26). Alle in den Einträgen benutzten Werte aus REV. 06/25 sind unverändert.

## Geprüft und ohne neue Abweichung

- Die Werte von 286 Widerständen und Kondensatoren stimmen mit der Stückliste überein. Wo die Stückliste eine Toleranz (108-mal) oder Nennspannung (45-mal) nennt, stimmt auch sie. C245 ist ausgenommen, weil es seine Nummer nicht gibt.
- Alle 26 Nummern von Texas Instruments stehen in der Bestelltabelle des aktuellen Datenblatts als „Active, Production“.
- 48 Dokumente wurden am 22. Dezember 2026 neu vom Hersteller geladen und sind unverändert (`datenblaetter/nachgeladen/NB03/abgleich.txt`).
- Die Tabelle führt 22 Zeilen als „abweichend“, 2 als „nicht nachweisbar“ (C245, D64) und 2 als „offen“ (Lastwiderstand, Stromsensor). Bis auf TH20 und TH21 (Abschnitt 1) decken die dort genannten Einträge die Gründe ab.
