# Kostenschätzung A3: Leiterplatte fertigen und teilbestücken (2026-12-11)

**Nur zur Planung.** Es wurde nichts bestellt, nichts hochgeladen und kein Konto benutzt. Alle Freigaben bleiben `false`. Das A3-Layout ist noch nicht abgeschlossen (offene Punkte im [Arbeitsprotokoll](../../rev-a3-layout-280x260/A3_ARBEITSPROTOKOLL.md)); die Zahlen gelten für den Stand nach Schritt 3e. Die offenen Layoutpunkte ändern Größe, Lagenaufbau und Stückliste nicht wesentlich.

Vorgabe: Häufige kleine SMD-Bauteile bestückt das Werk. Teure Teile, Stecker und große Bauteile werden selbst gelötet. Ziel ist der niedrigste Preis.

**Entscheidung des Projektinhabers vom 2026-12-11:** Das Werk bestückt auch die großen SMD-Bauteile (Umfang S3). Selbst gelötet werden nur noch die 19 bedrahteten Teile; die 6 Klemmen werden eingepresst.

## Ergebnis

PCBWay, 5 Leerplatinen (Mindestmenge), davon **2 bestückt**, Lieferung nach Deutschland:

| Was das Werk bestückt | Lohn | Fertiger gesamt | mit Bauteilen für 2 Platinen | in Euro, mit 19 % Einfuhrumsatzsteuer |
|---|---|---|---|---|
| nichts (nur Leerplatinen) | – | 585 $ | 1 205 $ | ≈ 1 325 € |
| S0: nur die 21 häufigsten Teilenummern (220 Teile je Platine) | 92 $ | 647 $ | 1 267 $ | ≈ 1 395 € |
| S1: alle häufigen kleinen SMD-Teile (308 Teile) | 145 $ | 699 $ | 1 319 $ | ≈ 1 450 € |
| S2: zusätzlich die kleinen ICs (359 Teile) | 160 $ | 715 $ | 1 335 $ | ≈ 1 470 € |
| **S3: alle SMD-Teile (378 Teile) – entschieden** | **166 $** | **721 $** | **1 340 $** | **≈ 1 475 €** (Spanne 1 250–1 700 €) |
| S4: alles außer den sechs Press-fit-Klemmen | 172 $ | 726 $ | 1 346 $ | ≈ 1 480 € |

„Fertiger gesamt" = Leiterplatte 534,49 $ + Lohn + DHL 50,22 $ − 30 $ Frachtabzug (nur mit Bestückung). Das sind Rechnerausgaben. Die Bauteile (310 $ je Platine) sind meine Schätzung mit etwa ±30 %; daher die Spanne. Kurs: 1 € = 1,0820 $ (EZB-Referenzkurs vom 2026-12-11). Zoll ist nicht eingerechnet.

Alle fünf Platinen bestückt (Umfang S3): ≈ 2 440 $ ≈ 2 690 € mit Einfuhrumsatzsteuer, also rund 540 € je Platine statt rund 740 €.

### Was die Zahlen sagen

1. **Selbstlöten spart beim Lohn fast nichts.** Zwischen „nur die 21 häufigsten Teilenummern" und „alles außer Press-fit" liegen 79 $ für zwei Platinen. Die zehn Leistungs-MOSFETs und die übrigen großen SMD-Teile dem Werk zu überlassen kostet 5,83 $ mehr (S2 → S3).
2. **Die Kosten stecken in Leiterplatte und Bauteilen.** Leiterplatte 534 $ (davon rund 190 $ für die Press-fit-Option) und Bauteile 310 $ je Platine.
3. **Entschieden ist S3:** Das Werk bestückt alle 378 SMD-Teile, auch die MOSFETs, Messwiderstände, TVS-Dioden, das ESP32-Modul und die JST-Stecker. Selbst bleiben die 19 bedrahteten Teile und die 6 Klemmen. Meine ursprüngliche Empfehlung war S2; S3 kostet 6 $ mehr Lohn und erspart das Löten der Leistungsteile von Hand.
4. **Voraussetzung für S3:** Die Pastenöffnungen der MOSFETs und die Massefläche von U1 (Rest von A3-34) müssen vor der Bestellung nach Herstellerzeichnung fertig sein, weil das Werk nach der Pastenlage arbeitet.

### Wo sich wirklich sparen lässt

| Maßnahme | Ersparnis | Bedingung |
|---|---|---|
| Nur 2 statt 5 Platinen bestücken | ≈ 1 100 $ | bereits in der Tabelle oben berücksichtigt |
| Leerplatinen bei JLCPCB statt PCBWay | ≈ 270 $ (≈ 300 € mit Steuer) | offene Punkte, siehe Abschnitt „JLCPCB" |
| 18 Bohrungen von 0,2 auf 0,3 mm vergrößern | 47 $ bei JLCPCB, bis 16 $ bei PCBWay | Layoutänderung, nicht umgesetzt |
| HASL statt ENIG | 28 $ bei PCBWay | nicht empfohlen (0,5-mm-Raster, Press-fit) |

Billigster denkbarer Weg ohne Werksbestückung: Leerplatinen von JLCPCB (315 $ mit Versand) und ein Bauteilsatz ≈ 625 $ ≈ 690 € mit Steuer. Dann sind rund 400 Teile je Platine von Hand zu setzen; eine Lötpastenschablone kommt hinzu (nicht abgefragt).

## Aufteilung der Bauteile

Skript [`werkzeuge/a3_bauteilkosten.py`](werkzeuge/a3_bauteilkosten.py) liest die A3-Platine; Ergebnis in [`daten/a3_bauteile_aufteilung.csv`](daten/a3_bauteile_aufteilung.csv). 403 bestückte Teile, 5 nicht bestückt.

| Gruppe | Inhalt | Teilenummern | Teile | Bauteile je Platine |
|---|---|---|---|---|
| V1 – Werk | 177 Widerstände, 101 Keramikkondensatoren, 2 NTC, 21 kleine Dioden, 7 SOT-23-Transistoren | 94 | 308 | ≈ 60 $ |
| V2 – Werk (Empfehlung) | 47 kleine ICs (SOT-23, SOIC, TSSOP, VSSOP, VQFN), 3 Dioden SMB/SMC, 1 Spannungsregler SOT-223 | 30 | 51 | ≈ 68 $ |
| SELBST – große SMD-Teile | 10 MOSFETs CCPAK1212, 1 MOSFET HSOF-8, 2 Messwiderstände, 2 TVS-Dioden PTVS1, ESP32-Modul, 3 JST-GH-Stecker | 8 | 19 | ≈ 108 $ |
| THT – bedrahtet | C3, C10, 3 Elkos, D63, 9 Phoenix-Klemmen, 4 Stiftleisten | 10 | 19 | ≈ 38 $ |
| PRESS | 6 × Würth 7461103 | 1 | 6 | ≈ 36 $ |

S0 ist die Teilmenge aus V1 und V2 mit mindestens vier Stück je Teilenummer (21 Teilenummern, 220 Teile, ≈ 30 $). Die 67 Präzisionswiderstände (0,1 %) machen in V1 rund 38 $ aus.

Preisgrundlage: C3 und C10 nach DigiKey vom 2026-12-07, MOSFETs, Messwiderstände, TVS und Klemmen nach früherer Suche, der Rest Erfahrungswerte. Was PCBWay für beschaffte Bauteile berechnet, zeigt der Rechner erst nach Hochladen der Stückliste. Verschnitt bei Kleinteilen ist nicht eingerechnet.

## Was das Selbstlöten praktisch bedeutet

- **Große SMD-Teile (MOSFETs, TVS-Dioden, Messwiderstände, Q40, ESP32-Modul):** entfallen mit der Entscheidung für S3. Von Hand wären Lötpaste, eine Vorwärmung für die ganze Platine und Heißluft nötig gewesen.
- **Bedrahtete Teile:** 18 Anschlüsse haben seit Schritt 3e Wärmefallen. Zehn Anschlüsse sind bewusst massiv angebunden (Liste im Arbeitsprotokoll) und brauchen Vorwärmung und einen kräftigen Lötkolben.
- **Klemmen J1–J6:** werden eingepresst, nicht gelötet. Dafür sind eine Presse und eine Auflage nach Herstellerangabe nötig. PCBWay bietet das Einpressen an, nennt aber keinen Online-Preis.
- Auch die bedrahteten Teile kann das Werk löten (S4): 5,83 $ mehr für zwei Platinen.
- Selbst beigestellte Bauteile machten die Werksbestückung am 2026-12-06 teurer (200 $ statt 150 $). Günstiger ist, das Werk seine Teile selbst beschaffen zu lassen.

## Leiterplatte

280 × 260 mm, 4 Lagen, 1,6 mm, außen 70 µm, innen 35 µm, 5 Stück. Stand der A3-Platine: schmalste Leiterbahn 0,20 mm, kleinster Kupferabstand mindestens 0,20 mm, kleinste Bohrung 0,2 mm (18 Bohrungen in Pads), 2225 Bohrungen, davon 48 für Press-fit.

Nachweis für den Abstand: DRC auf einer Arbeitskopie mit auf 0,20 mm angehobenem Mindestabstand meldet 0 Verstöße; ein Kontrolllauf mit 0,21 mm meldet 232. Die Projektregeln wurden nicht verändert.

| PCBWay (Rechner) | Preis | Fertigung | mit DHL |
|---|---|---|---|
| a) 6/6 mil, Bohrung 0,2 mm, ENIG, Press-fit – **passt zum Layout** | 534,49 $ | 9–10 Tage | 584,71 $ |
| b) 8/8 mil, Bohrung 0,3 mm, ENIG, Press-fit | 518,88 $ | 9–10 Tage | 569,10 $ |
| c) wie a, bleifrei HASL | 506,10 $ | 9–10 Tage | 556,32 $ |
| d) 8/8 mil, Bohrung 0,3 mm, ENIG, ohne Press-fit | 328,66 $ | 4–5 Tage | 378,88 $ |

Die Preise a, b und d sind gegenüber dem 2026-12-06 unverändert. 0,20 mm sind 7,9 mil; für Variante b müsste PCBWay das als 8 mil annehmen und die 18 kleinen Bohrungen müssten größer werden.

| JLCPCB (Rechner), ENIG, innen 35 µm | Preis |
|---|---|
| Bohrung 0,3 mm, ohne Press-fit | 182,96 $ |
| Bohrung 0,3 mm, Press-fit | 234,11 $ |
| Bohrung 0,2 mm, ohne Press-fit | 229,89 $ |
| Bohrung 0,2 mm, Press-fit – **entspricht dem Layout** | 281,04 $ |

Versand nach Deutschland (1,54 kg): DHL Express 33,76 $, EuroPacket 26,99 $. Fertigung 3–4 Tage.

## JLCPCB als Alternative

Die Leerplatine ist dort rund 270 $ billiger. Für die Bestückung gibt es ohne Gerber-Upload keinen Sofortpreis, nur eine Gebührentabelle. Daraus habe ich für zwei Platinen gerechnet (Standard-Bestückung, einseitig; **keine Rechnerausgabe**):

| Umfang | JLCPCB Lohn (gerechnet) | JLCPCB mit Platine und Versand | PCBWay zum Vergleich |
|---|---|---|---|
| S0 | ≈ 158 $ | ≈ 473 $ | 647 $ |
| S1 | ≈ 270 $ | ≈ 585 $ | 699 $ |
| S2 | ≈ 317 $ | ≈ 632 $ | 715 $ |

Der Lohn ist bei JLCPCB höher, weil jede Teilenummer 1,53 $ kostet und für Platinen über 650 cm² 57,46 $ anfallen. Insgesamt bliebe JLCPCB 80–175 $ billiger. Als Versand ist der Preis für Leerplatinen eingesetzt (33,76 $); der Versand bestückter Platinen war nicht abfragbar.

Vor einer Entscheidung für JLCPCB sind zu klären:

- ob 70 µm Kupfer und Press-fit-Bohrungen bei Bestückungsaufträgen angenommen werden (auf den gelesenen Seiten nicht genannt),
- der kleinste zulässige Leiterabstand bei 70 µm (Platine: 0,20 mm),
- ob alle Teilenummern in der JLCPCB-Bauteilbibliothek vorhanden sind (nicht geprüft),
- die Via-Abdeckung: Der Rechner ließ nur „Plugged" zu, „Tented" war gesperrt.

## Grenzen

- Jeder Rechnerpreis trägt den Hinweis „Final price is subject to our review". Die Rechner kennen weder die Zahl der Bohrungen noch die Bohrungen in Pads.
- Neun der zehn Bestückungsabfragen liefen mit dem voreingestellten Zielland USA. Der Kontrolllauf mit Deutschland (S3, 5 Stück) ergab denselben Lohn.
- Die 19 % Einfuhrumsatzsteuer sind vereinfacht auf die ganze Summe gerechnet, auch auf selbst gekaufte Bauteile.
- Werkzeug ist nicht enthalten: Vorwärmplatte, Heißluft, Presse, gegebenenfalls Schablone.
- Die Verfügbarkeit der Bauteile ist nicht neu geprüft. Bei C301 (C3225X7R1E106K250AC) ist die Restkapazität bei 10 V noch nicht belegt ([Prüfbericht](../2026-12-07-vorpruefung-a3/berichte/ersatzkondensatoren.md)).
- Die Bohrungsvorgabe des Klemmenherstellers ist mit dem Fertiger abzustimmen, bevor bestellt wird.

## Dateien

| Datei | Inhalt |
|---|---|
| [`daten/preisabfrage_2026-12-11.json`](daten/preisabfrage_2026-12-11.json) | Rechnerausgaben PCBWay und JLCPCB, Gebührentabelle, Kurs, nicht ermittelte Punkte, Quellen |
| [`daten/a3_bauteile_aufteilung.csv`](daten/a3_bauteile_aufteilung.csv) | Stückliste der A3-Platine nach Gruppen mit Schätzpreisen |
| [`werkzeuge/a3_bauteilkosten.py`](werkzeuge/a3_bauteilkosten.py) | erzeugt die Aufteilung aus der Platinendatei |

Vorgänger: [`../2026-12-06-stand-simulation-kosten/KOSTEN_PCBWAY.md`](../2026-12-06-stand-simulation-kosten/KOSTEN_PCBWAY.md) (Stand A2, Kurs 1,12).
