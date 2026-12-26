# Nachtrag 2026-12-20: Lötklemmen statt Einpressklemmen für J1–J6

Frage des Projektinhabers: Kann man statt der Einpressklemmen Würth 7461103 Klemmen zum Löten verwenden, und können die Hersteller diese beschaffen und einbauen? Hintergrund: Die Schwierigkeiten bei den Herstellern (Lochtoleranz ±0,05 mm, 25–60 µm Hülsenkupfer, Tg 125–135 °C) kommen nur von den Einpressklemmen.

**Nur Abfrage öffentlicher Angaben.** Kein Konto, kein Upload, keine Bestellung; an der Platine ist nichts geändert. Abfrage 2026-12-20, 11:45–12:40 UTC. Rohdaten: [`daten/loetklemmen_2026-12-20.json`](daten/loetklemmen_2026-12-20.json).

## 1. Ergebnis in Kürze

- **Es gibt keine Lötklemme, die die heutige ohne Kompromiss ersetzt.** Würth REDCUBE hat keine rechtwinklige Lötklemme mit M5. Gelötet gibt es M5 nur in gerader Bauform (Kabelschuh liegt oben flach auf). Kein Kandidat passt in das heutige Lochbild; die sechs Footprints müssten neu.
- **Die Werke löten bedrahtete Teile von Hand** (JLCPCB: „will be assembled manually“; PCBWay: Hand oder Welle). Paste im Loch (THR) bietet keines der beiden ausdrücklich an. Die Würth-Lötklemme 74650195 ist laut Datenblatt aber für Reflow gemacht („Wave soldering is not applicable. Reflow soldering is recommended.“); Handlöten nennt das Datenblatt nicht. Dazu kommen die Kupferflächen ohne Wärmefallen auf 70 µm, an denen ein Lötkolben kaum durchlötet.
- **Einziger Kandidat im Standardprozess des Werks:** die SMD-Klemme **Würth 7466205R** (M5, 70 A). JLCPCB lötet sie im normalen Reflow und hat sie vorrätig. Sie liegt aber genau an der Projektuntergrenze von 70 A (PCB-003), ist gerade, und der Kabelzug wirkt auf eine einzige Lötfläche.
- **Empfehlung: beim Einpressen bleiben** (Abschnitt 4). Die Lötlösung spart nach Schätzung rund 130 € plus Einpresswerkzeug, verlangt aber eine Layoutänderung im Hauptstrompfad und weniger Reserve.

## 2. Kandidaten

Werte aus den Herstellerdatenblättern; bei Amphenol Anytek ist das Datenblatt ein Bild und die Werte sind aus der Zeichnung abgelesen (nicht nachgeprüft).

| Klemme | Bauform | Strom laut Datenblatt | Lötverfahren laut Datenblatt | Lochbild | JLCPCB | DigiKey |
|---|---|---|---|---|---|---|
| Würth 7461103 (heute) | rechtwinklig, Einpressen | 160-A-Klasse | Einpressen; Welle/Reflow nicht anwendbar | 2 × 4, Ø 1,475 mm | Bestand 5 | 776 Stück |
| **Würth 7466205R** (REDCUBE SMT) | gerade, SMD | 70 A | Reflow empfohlen, Welle nicht anwendbar | eine Fläche Ø 10 mm | „SMT Assembly“, Bestand 20 (15 bestellbar), 2,94 $ | 5 383 Stück, 2,33 $ |
| Würth 74650195R (REDCUBE THR) | gerade, Stifte | 85 A bei 20 °C | Reflow empfohlen, Welle nicht anwendbar | 3 × 3, Raster 4,435 mm, Bohrung Ø 1,85, Pad Ø 3,2 | „Wave Soldering“ (= Handlöten), Bestand 0, Vorbestellung ca. 28 Tage | 17 366 Stück, 4,08 $ |
| Amphenol Anytek AMT0450032DB0000G | rechtwinklig, 4 Lötfahnen | 120 A (ohne Bedingung) | nicht angegeben | 4 Fahnen 3,0 × 2,0 mm, Raster 12 × 8 mm, Loch Ø 4,1; ca. 22 × 14 mm | „Wave Soldering“ (= Handlöten), Bestand 63, 1,10 $ | 2 354 Stück, 0,90 $ |
| Würth Elektronik ICS K902651 (PowerOne THR) | gerade, Stifte | 135 A bei 20 °C, 81 A bei 85 °C | THR | 3 × 3, Raster 3,81 mm, Bohrung Ø 1,8 | nicht gelistet | nicht gelistet |

Ausgeschieden: XFCN TR54130180-1500 (Gewinde im dünnen Messingblech, 1,6 Nm, Lochmaße fehlen), Keystone (M5 nur 30 A), PEM SMTSO (bis M4), TE ERNI und alle rechtwinkligen PowerOne-Klemmen (Einpressen), K95681 (M6).

## 3. Was die Werke dazu sagen

| Punkt | JLCPCB | PCBWay |
|---|---|---|
| Bedrahtete Teile | „The part's assembly type marked with ‚wave soldering‘ … will be assembled manually“ | Hand- oder Wellenlöten; Lötroboter vorhanden |
| THR / Paste im Loch | nicht angeboten (nur nicht erklärte Position „Pre-reflow Soldering“ in der Preisliste) | nur in Blogartikeln, nicht als Dienst |
| Grenzen Gewicht, Wärmemasse, Kupfer | nicht veröffentlicht | nicht veröffentlicht |
| Kosten bedrahtet, 2 Platinen | 3,58 $ + 0,0164 $ je Lötstelle; geschätzt 7–45 $ | Rechner: 25 bedrahtete Teile + 7,61 $ |
| Beschaffung | Bibliothek oder Global Sourcing (ohne feste Gebühr) | über DigiKey, Mouser, Farnell u. a. |
| Größe für Bestückung | bis 460 × 500 mm | drei widersprüchliche Angaben: 250 × 500, 381 × 508 und 330 × 530 mm |

Aus der Abfrage nebenbei: In der JLCPCB-Bibliothek fehlt der Elko Chemi-Con EKYC101ELL471MK35S (C312/C313; Global Sourcing nötig), und MBR10100 (D63) sowie B32524 (C3) sind dort fälschlich als SMD-Teile eingestuft. Das ist beim Stücklistenabgleich zu korrigieren.

## 4. Bewertung

| | A: Einpressen behalten (7461103) | B: SMD-Klemme 7466205R |
|---|---|---|
| Strom | 160-A-Klasse, viel Reserve | 70 A, genau die Untergrenze aus PCB-003 |
| Kabelabgang | seitlich, wie entschieden (A3-40) | Kabelschuh oben flach, Höhe 7 mm statt 14 mm |
| Mechanik | Einpressverbindung, für Schraubkräfte gebaut | Kabelzug und Anzugsmoment (2,2 Nm) auf einer Lötfläche; Zugentlastung nötig |
| Wärme | unkritisch | J1 liegt neben RSH1; geschätzt 88 °C eingebaut bei 50 A. Lot unter Dauerlast bei dieser Temperatur kann kriechen |
| Platine | unverändert | sechs neue Footprints im Hauptstrompfad, Via-Felder, Prüfungen und Fertigungsdaten neu |
| Hersteller | PCBWay (Tg 140 statt 135, Einpressen als Dienst angeboten) oder Multi-CB (nur Firmen) | JLCPCB vollständig im Standardprozess; Tg frei wählbar (z. B. 155 mit mehr Wärmereserve) |
| Kosten (Schätzung, 2 bestückt + 3 leer, mit Einfuhrumsatzsteuer) | ≈ 1 450 € bei PCBWay, Einpressdienst noch ohne Preis | ≈ 1 330 € bei JLCPCB, kein Einpresswerkzeug |

Schätzung B: Leiterplatte ohne Press-fit 229,89 $, Bestückung ≈ 347 $, Versand 33,36 $, Bauteile ≈ 583 $ (Schätzung vom 2026-12-11 mit 7466205R statt 7461103); Kurs 1,0704.

**Empfehlung: A.** Der Kostenvorteil von B ist klein gegenüber dem Verlust an Stromreserve, der Kriechgefahr an der warmen Stelle J1 und dem Aufwand einer Layoutänderung im Hauptstrompfad kurz vor der externen Prüfung. Wenn der Preis entscheidet, ist B die einzige Lötvariante, die ein Werk im Standardprozess sicher lötet. Die rechtwinklige Anytek-Klemme und die THR-Klemme 74650195R empfehle ich nicht: Beide würden von Hand an dicke Kupferflächen gelötet, und bei Anytek fehlen Angaben zu Strombedingung, Lötverfahren und Pads.

## 5. Offen

- Preis und Ablauf des Einpressens bei PCBWay (Frage Q8 im Anfragetext).
- Bei Wahl von B: Erwärmung der Klemme bei 50 A (kein Datenblatt nennt Temperaturanstieg oder Kabelquerschnitt), 150 A für 1–3 s, Bestätigung des Lötens durch JLCPCB, Mechanik der Zugentlastung.
