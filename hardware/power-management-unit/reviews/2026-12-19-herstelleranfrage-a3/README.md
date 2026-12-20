# Herstellerabfrage PMU Rev A3 (2026-12-19)

**Nur Abfrage, keine Bestellung.** Abgefragt wurden die öffentlichen Fähigkeitsangaben und Preisrechner von fünf Herstellern, ohne Konto, ohne Hochladen von Dateien und ohne persönliche Daten. Ob ein Hersteller die Platine wirklich fertigen kann, sagt verbindlich erst seine Datenprüfung (DFM) nach dem Hochladen; dafür braucht es ein Kundenkonto des Projektinhabers (Abschnitt 5). Alle Freigaben bleiben `false`.

Abfrage: Samstag, 2026-12-19, 20:47–21:25 UTC. Kurs: 1 € = 1,0704 $ (EZB-Referenzkurs vom 2026-12-18). Rohdaten und Quellen: [`daten/abfrage_2026-12-19.json`](daten/abfrage_2026-12-19.json).

Geprüfte Anforderungen (aus `../../rev-a3-layout-280x260/manufacturing/BESTELLPAKET_KANDIDAT/`): 280 × 260 mm, 4 Lagen, 1,6 mm, Kupfer fertig 70/35/35/70 µm, FR-4 mit **Tg 125–135 °C**, ENIG, Bahn/Abstand 0,20/0,20 mm, kleinste Bohrung 0,2 mm, 48 Einpresslöcher (1,475 ± 0,050 mm, Rohbohrung 1,600 +0/−0,030 mm, **25–60 µm Kupfer in der Hülse**), Vias abgedeckt, zwei Vias nach IPC-4761 III-a verschlossen; 5 Leerplatinen, davon 2 bestückt (378 SMD-Teile, 143 Teilenummern, nur oben).

## 1. Ergebnis in Kürze

- **Kein Hersteller erfüllt nach seinen veröffentlichten Angaben alle Punkte.** Jeder braucht mindestens eine Rückfrage.
- **Empfehlung: PCBWay anfragen.** Leiterplatte und Bestückung kommen aus einer Hand, und die Einpresslöcher (±0,05 mm, Hülse 25 µm wählbar) sind veröffentlicht. Offen sind zwei Punkte: Material Tg 140 statt 125–135 °C und die Größe für die Bestückung (die Angaben widersprechen sich: 250 × 500, 381 × 508 und 330 × 530 mm; berichtigt am 2026-12-20).
- **JLCPCB ist bei der Leerplatine am günstigsten** (234 $ statt 482 $). Mit Bestückung schrumpft der Vorteil nach Schätzung auf rund 75 $ (≈ 80 € mit Einfuhrumsatzsteuer), weil die Bestückung dort teurer ist. Dagegen steht ein harter Punkt: JLCPCB nennt 18 µm Kupfer in der Hülse, die Einpressklemmen brauchen 25–60 µm. Nur sinnvoll, wenn JLCPCB das schriftlich bestätigt.
- **Multi Circuit Boards (Deutschland)** erfüllt die Leerplatine fast vollständig (Tg 135, Einpresslöcher ±0,05 mm, 25 µm) für 344 € netto, verkauft aber nur an Firmen und bestückt nicht.
- **Lötklemmen statt Einpressklemmen** sind geprüft: [LOETKLEMMEN.md](LOETKLEMMEN.md) (Nachtrag 2026-12-20). Ergebnis: Einpressen behalten; die einzige Lötklemme im Standardprozess eines Werks (Würth 7466205R, SMD, 70 A bei JLCPCB) spart rund 130 €, verlangt aber eine Layoutänderung und hat weniger Reserve.
- **Nicht geeignet:** Eurocircuits (kein Tg 125–135, 70 µm außen nur mit 70 µm innen, 851 € netto), NextPCB (Einpresslöcher nur ±0,075 mm), ALLPCB (Webseite außer Betrieb).

## 2. Vergleich der Anforderungen

✓ veröffentlicht erfüllt · ? unklar, nachfragen · ✗ laut Veröffentlichung nicht erfüllt

| Anforderung | PCBWay | JLCPCB | Multi-CB | NextPCB | Eurocircuits |
|---|---|---|---|---|---|
| 280 × 260 mm, 4 Lagen, 70/35 µm | ✓ | ✓ | ✓ | ✓ | ✗ (70 µm außen nur mit 70 µm innen) |
| Tg 125–135 °C | ✗ Tg 140 (S1141) im Rechner für anspruchsvolle Platinen; Standard fest Tg 150 | ✓ KB6164 Tg 135, ? falls die 0,2-mm-Bohrungen Tg 155 erzwingen (Abschnitt 4) | ✓ Tg 135, ? Ersatzmaterial erlaubt | ✓ Tg 130/135 („Random“) | ✗ 145–150 °C |
| Bahn/Abstand 0,20 mm bei 2 oz | ✓ | ✓ | ✓ | ✓ | ✓ |
| Einpresslöcher ±0,05 mm | ✓ | ✓ | ✓ | ✗ ±0,075 mm | ? |
| Rohbohrung 1,600 +0/−0,030 mm | ? | ? | ? | ? | ? |
| Kupfer in der Hülse 25–60 µm | ✓ 25 µm wählbar (Aufpreis nach Prüfung) | ✗ 18 µm Durchschnitt | ✓ 25 µm | ? | ? |
| ENIG | ✓ | ✓ | ✓ | ✓ | ✓ |
| Vias abgedeckt | ✓ | „Plugged“ statt „Tented“, kostenlos | ✗ nur überdruckt, Vias können offen bleiben | ✓ | ? |
| 2 Vias IPC-4761 III-a | ? Sonderwunsch | ? | ? „nicht empfohlen“ | ? | ? |
| Bestückung 280 × 260 mm | ? widersprüchlich: 250 × 500 / 381 × 508 / 330 × 530 mm | ✓ bis 460 × 500 mm | ✗ keine Bestückung | ? | ✓ bis 340 × 440 mm |
| Einpressen J1–J6 als Dienst | ✓ angeboten, Preis offen | – | – | – | – |
| Verkauf an Privatpersonen | ✓ | ✓ | ✗ nur Firmen | ✓ | ✓ |

## 3. Preise

### 3.1 Leerplatine, 5 Stück (Rechnerausgaben)

| Hersteller, Variante | Preis | Fertigung | Versand DE |
|---|---|---|---|
| **PCBWay**, Rechner für anspruchsvolle Platinen, Tg 140, 6/6 mil, 0,2 mm, ENIG, Press-fit | **482,24 $** | 9–10 Tage | FedEx 38,97 $, DHL 50,22 $ |
| PCBWay, Standardrechner (Tg 150 fest), sonst gleich | 534,49 $ | 9–10 Tage | wie oben |
| **JLCPCB**, KB6164 Tg 135, kleinste Bohrung 0,3 mm, ENIG, Press-fit | **234,11 $** | 3–4 Tage | EuroPacket 26,99 $, DHL 33,36 $ |
| JLCPCB, kleinste Bohrung 0,2 mm (erzwingt Tg 155 und Kelvin-Prüfung), Press-fit | 281,04 $ | 3–4 Tage | wie oben |
| **Multi-CB**, Tg 135, 70/35 µm, ENIG, Press-fit, Hülse 25 µm, „Saving“ | **344,25 € netto** | ca. 15 Arbeitstage | UPS ca. 6,95 € netto |
| NextPCB, Tg 130, ohne Press-fit (nicht wählbar) | 294,97 $ | 8 Tage | DHL 38,57 $ |
| Eurocircuits, Tg 145–150, 35 µm außen, Press-fit | 851,15 € netto | 7 Arbeitstage | nicht ermittelbar |

Die Dollarpreise sind ohne Einfuhrumsatzsteuer und Zoll. Jeder Rechnerpreis steht unter Vorbehalt der Prüfung durch den Hersteller.

### 3.2 Zwei bestückte und drei leere Platinen, Gesamtschätzung

| Posten | PCBWay | JLCPCB |
|---|---|---|
| Leiterplatte (5 Stück) | 482,24 $ (Rechner) | 234,11 $ (Rechner) |
| Bestückungslohn (2 Stück) | 165,84 $ (Rechner) | ≈ 345 $ (aus der Gebührentabelle geschätzt: 143 Teilenummern × 1,53 $, Großplatine 57,46 $, Einrichtung, Schablone, Röntgen) |
| Versand | 38,97 $ | 33,36 $ |
| Bauteile für 2 Platinen | ≈ 620 $ (Schätzung aus der Kostenprüfung vom 2026-12-11, ±30 %) | ≈ 620 $ (dito) |
| **Summe** | **≈ 1 307 $ ≈ 1 220 €**, mit 19 % Einfuhrumsatzsteuer **≈ 1 450 €** | **≈ 1 233 $ ≈ 1 150 €**, mit Einfuhrumsatzsteuer **≈ 1 370 €** |
| Spanne durch die Bauteile | ≈ 1 250–1 660 € | ≈ 1 160–1 580 € |

Nicht enthalten: Aufpreis für 25 µm Hülsenkupfer (PCBWay, erst nach Prüfung), Einpressen durch das Werk, Zoll, selbst zu beschaffende Teile (19 bedrahtete Teile, 6 Klemmen, externe Stückliste), Werkzeug.

Zum Vergleich mit Multi-CB: Die Leerplatine kostet dort ≈ 418 € mit Steuer und Versand (PCBWay ≈ 580 €, JLCPCB ≈ 290 €). Die Bestückung müsste ein anderer Betrieb übernehmen; ihr Preis ist nicht ermittelt.

## 4. Was die Abfrage über die Platine selbst gezeigt hat

- **Die 18 Bohrungen mit 0,2 mm** sind die Wärme-Vias in den Footprints von U10 (ESP32-Modul, 12 Stück, Ring 0,6 mm) und U30 (TPS7A4001, 6 Stück, Ring 0,5 mm). JLCPCB schreibt: „if the via diameter ≥ 0.45mm, the 0.2mm hole is also without an extra charge“. Dann fallen sie dort voraussichtlich in die normale Klasse, und Tg 135 bleibt wählbar. Das bestätigt erst JLCPCB nach dem Hochladen.
- **Bauteile bei JLCPCB:** Alle 19 geprüften Schlüsselteile stehen in der Bibliothek, alle als „Extended“. Ohne Lagerbestand, nur vorbestellbar sind: PSMN1R0-100ASFJ (Q1–Q6), PSMN1R4-100ASEJ (Q7–Q10), CSS4J-4026R-L500F (RSH1/RSH2), TPS48110AQDGXRQ1, LTC6993IS6-1, LT3014BIS5 und TPS3431SDRBR. IPT015N10N5 (Q40) gibt es nur als Beistellteil. Das ist ein Hinweis auf die allgemeine Lieferbarkeit und gilt nicht nur für JLCPCB.
- **Materialwahl:** Bei PCBWay ist Tg 125–135 °C für 4 Lagen nicht im Rechner. Das nächste Material ist Shengyi S1141 mit Tg 140 °C (DSC). Es ist ein verbreitetes Standard-FR-4 mit mehr Wärmereserve als Tg 130. Es liegt aber außerhalb des Bereichs, für den Würth das Einpressen geprüft hat; vor einer Freigabe sollte Würth bestätigen, oder die erste Platine dient als Probe.

## 5. So stellen Sie die verbindliche Anfrage

Die Prüfung durch den Hersteller ist kostenlos und unverbindlich. Sie braucht ein Kundenkonto. Das Konto legen Sie selbst an; dieses Projekt legt keine Konten an und gibt keine persönlichen Daten weiter.

**PCBWay (empfohlen):**

1. Konto auf pcbway.com anlegen.
2. Rechner für anspruchsvolle Platinen öffnen („Advanced PCB“, `pcbway.com/HighQualityOrderOnline.aspx`) und einstellen: 280 × 260 mm, 5 Stück, 4 Lagen, 1,6 mm, Tg140 FR-4, außen 2 oz, innen 1 oz, 6/6 mil, kleinste Bohrung 0,2 mm, ENIG, Press-fit holes ja, Hole copper 25 µm, IPC Class 2.
3. `HomeMy_PMU_A3_Gerber_Bohrdaten.zip` hochladen (erzeugt mit `python3 hardware/power-management-unit/rev-a3-layout-280x260/werkzeuge/a3_bestellpaket.py`; liegt unter `rev-a3-layout-280x260/manufacturing/BESTELLPAKET_KANDIDAT/`).
4. Den Text aus [`ANFRAGE_PCBWAY_EN.txt`](ANFRAGE_PCBWAY_EN.txt) als Bemerkung eintragen bzw. dem Ansprechpartner schicken, dazu die Fertigungs- und Bestückungshinweise (`…_fabrication_notes_EN.txt`, `…_assembly_notes_EN.txt`).
5. Für die Bestückung zusätzlich Stückliste und Positionsdatei hochladen (`HomeMy_PMU_A3_BOM_Werksbestueckung.csv`, `HomeMy_PMU_A3_Positionen_Werksbestueckung.csv`), Menge 2.
6. Zur Prüfung einreichen und **nicht bezahlen**. Die Antwort mit Lagenaufbau, Material, DFM-Befunden und Endpreis hier ablegen (ohne persönliche Daten).

**JLCPCB (nur als Rückfrage):** Vor einem Upload über den Kundendienst fragen, ob die 48 Einpresslöcher mit mindestens 25 µm Hülsenkupfer gefertigt werden. Nur wenn ja, die Anfrage nach [`ANFRAGE_JLCPCB_EN.txt`](ANFRAGE_JLCPCB_EN.txt) stellen.

## 6. Grenzen

- Rechnerpreise und veröffentlichte Angaben, keine verbindlichen Angebote. Die Rechner kennen weder die Zahl der Bohrungen noch die Bohrungen in Pads.
- Bestückungslohn bei JLCPCB und alle Bauteilkosten sind geschätzt.
- Einfuhrumsatzsteuer vereinfacht mit 19 % auf die ganze Summe; Zoll nicht eingerechnet.
- Die Abfrage ersetzt weder die externe Prüfung (`../2026-12-19-pruefkonzept-extern/`) noch die Bestellfreigabe durch den Projektinhaber.
- Bildschirmfotos der Herstellerseiten liegen nicht im Repository.
