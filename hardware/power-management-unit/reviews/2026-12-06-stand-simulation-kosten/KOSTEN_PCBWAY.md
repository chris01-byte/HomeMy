# Kostenschätzung: PMU bei PCBWay fertigen und teilbestücken (2026-12-06)

**Nur zur Planung.** Der heutige Stand A2 soll laut Gegenprüfung nicht bestellt werden; die Zahlen gelten sinngemäß für eine korrigierte Revision A3 mit gleicher Größe und gleichem Aufbau. Es wurde nichts bestellt, nichts hochgeladen und kein Konto benutzt. Alle Freigaben bleiben `false`.

## Ergebnis

| Variante | netto | mit 19 % Einfuhrumsatzsteuer |
|---|---|---|
| 5 Leerplatinen (Mindestmenge), geliefert | 585 $ ≈ 520 € | ≈ 620 € |
| 5 Leerplatinen, davon **2 SMD-bestückt**, bedrahtete Teile selbst | ≈ 1 390 $ ≈ 1 240 € | **≈ 1 480 €** (Spanne 1 250–1 700 €) |
| 5 Leerplatinen, **alle 5 SMD-bestückt**, bedrahtete Teile selbst | ≈ 2 520 $ ≈ 2 250 € | **≈ 2 680 €** (Spanne 2 150–3 200 €) |

Umrechnung mit 1 € ≈ 1,12 $ (Stand Oktober 2026 laut Suchergebnis; aktuellen Kurs prüfen). Je bestückter Platine sind das rund 740 € bei zwei Stück und rund 540 € bei fünf Stück.

Gesichert sind Leiterplattenpreis, Bestückungslohn und Versand (Ausgabe des PCBWay-Rechners). Die Bauteilkosten sind meine Schätzung mit etwa ±30 % und machen den größten Teil der Unsicherheit aus.

## Woraus sich das zusammensetzt

### 1. Leiterplatte (Rechnerausgabe)

Abgefragt am 2026-12-06 auf `pcbway.com/orderonline.aspx` als anonymer Besucher, Ziel Deutschland. 280 × 260 mm, 4 Lagen, FR-4 S1000H TG150, 1,6 mm, außen 70 µm (2 oz), innen 35 µm, Lötstopp grün, Bestückungsdruck weiß, Vias abgedeckt.

| Ausführung | 5 Stück | 10 Stück | Fertigung |
|---|---|---|---|
| ENIG, 8/8 mil, Bohrung ≥ 0,3 mm, ohne Press-fit-Option | 328,66 $ | 425,91 $ | 4–5 Tage |
| wie vor, bleifrei HASL statt ENIG | 290,95 $ | 398,72 $ | 4–5 Tage |
| ENIG, **mit Press-fit-Bohrungen** (±0,05 mm) | 518,88 $ | 701,78 $ | 9–10 Tage |
| ENIG, Press-fit, 6/6 mil, Bohrung 0,2 mm (**entspricht dem heutigen A2-Layout**) | **534,49 $** | 733,01 $ | 9–10 Tage |
| zum Vergleich: außen nur 35 µm, sonst wie erste Zeile | 248,43 $ | 325,97 $ | 4–5 Tage |

- Versand DHL nach Deutschland: 50,22 $ (5 Stück, 1,27 kg), 65,99 $ (10 Stück).
- Die Press-fit-Option allein verschiebt den Auftrag auf eine langsamere Fertigungslinie und kostet rund 190 $ mehr. Die Platine braucht sie wegen der 48 Bohrungen für die M5-Klemmen (1,475 mm fertig). Feinere Abstände und 0,2-mm-Bohrungen kosten dann nur noch 16 $ zusätzlich.
- TG170-Material kostet auf dieser Linie nichts extra.
- Jeder Preis trägt den Hinweis „Final price is subject to our review". Der Rechner kennt weder die Zahl der Bohrungen (rund 1950) noch die Goldfläche; beides kann den geprüften Preis erhöhen.

### 2. Bestückungslohn (Rechnerausgabe)

`pcbway.com/quotesmt.aspx`, einseitig, Bauteile von PCBWay beschafft („Turnkey"). Schablone und Rüsten sind enthalten.

| Umfang | 2 Stück | 5 Stück |
|---|---|---|
| A: nur SMD (111 Positionen, 327 Teile, davon 30 mit feinem Raster oder ohne Beinchen) | 150,37 $ | 299,47 $ |
| B: SMD und 19 bedrahtete Teile (alles außer den sechs Press-fit-Klemmen) | 156,20 $ | 313,93 $ |

- Bei gemeinsamer Bestellung von Platine und Bestückung zeigt der Rechner 30 $ Rabatt.
- Selbst beigestellte Bauteile wären teurer (200,49 $ bzw. 399,30 $ für Umfang A).
- Einpressen der Klemmen und Schutzlack werden angeboten, haben aber keinen Online-Preis (nur auf Anfrage).
- Mindestmenge: 5 Leerplatinen; bestückt werden können auch nur 2.

### 3. Bauteile (Schätzung)

Skript `werkzeuge/bauteilkosten.py`, Ergebnis `daten/bauteilkosten_schaetzung.csv`. Kleinmengenpreise bei Katalogdistributoren, sechs teure Positionen per Suche geprüft, der Rest Erfahrungswerte.

| Gruppe | je Platine |
|---|---|
| Leistungs-MOSFETs (10 × PSMN1R0-100, 1 × IPT015N10N5) | 91 $ |
| ICs (47 Stück, u. a. LM74930, TPS48110, INA228, ESP32) | 69 $ |
| Klemmen und Stecker (6 × Würth 7461103, 9 × Phoenix, 6 kleine) | 54 $ |
| Präzisionswiderstände 0,1 % (67 Stück) | 38 $ |
| große Kondensatoren (2 × WIMA 33 µF, 3 Elkos) | 23 $ |
| Schutzdioden, Shunts, übrige Widerstände, Kondensatoren und Kleinteile | 26 $ |
| **Summe** | **≈ 300 $** |

Davon entfallen rund 224 $ auf SMD-Teile und rund 76 $ auf bedrahtete Teile und Press-fit-Klemmen. PCBWay schlägt nach eigener Aussage nichts auf den Bauteilpreis auf, rechnet aber Beschaffung, Versand und Zoll in die Stückpreise ein und kauft Reserve mit. Angesetzt sind dafür 20 % bei 2 Stück und 15 % bei 5 Stück.

### 4. Rechnung der beiden bestückten Varianten

| Posten | 2 bestückt | 5 bestückt |
|---|---|---|
| 5 Leiterplatten (Zeile „entspricht A2") | 534 $ | 534 $ |
| Bestückungslohn Umfang A | 150 $ | 299 $ |
| Rabatt | −30 $ | −30 $ |
| Versand DHL | 50 $ | 50 $ (eher 60–70 $ wegen Gewicht) |
| SMD-Bauteile über PCBWay | ≈ 540 $ | ≈ 1 290 $ |
| bedrahtete Teile und Klemmen, selbst gekauft | ≈ 150 $ | ≈ 380 $ |
| **Summe netto** | **≈ 1 390 $** | **≈ 2 520 $** |

Soll PCBWay auch die 19 bedrahteten Teile löten (Umfang B), steigt der Lohn nur um 6 $ bzw. 14 $.

## Nicht enthalten

- Einfuhrumsatzsteuer ist in der Ergebnistabelle eingerechnet, Zoll nicht (Leerplatinen in der Regel zollfrei, bestückte Baugruppen je nach Einreihung wenige Prozent), ebenso wenig die Verzollungspauschale des Paketdienstes.
- Externe Teile aus `REV_A_EXTERNAL_BOM.csv`: Kupferschienen, Bremswiderstände, Wandler, Sicherung, Kabel, Kabelschuhe, Gegenstecker, Abdeckungen, Schrauben.
- Einpressen der sechs M5-Klemmen (48 Stifte), Schutzlack, Funktionsprüfung.
- Eine zweite Bestellung, falls der erste Prototyp Fehler zeigt.

## Was die Abfrage für das Layout bedeutet

- **Abstände bei 70 µm Kupfer:** PCBWay nennt für 2 oz mindestens 6,5/6,5 mil (0,165 mm) bei Mustern, als Normalprozess 7/8 mil; unter 5/6 mil ist nicht herstellbar. Die Designregel der Platine erlaubt 0,15 mm (5,9 mil), und GP-12 nennt Pad-Abstände von 0,15 mm. Diese Stellen müssen in A3 auf mindestens 0,2 mm, sonst lehnt der Fertiger ab oder ändert selbst.
- **Press-fit:** Toleranz ±0,05 mm ist als Option bestellbar. Die Frage aus GP-12, ob der Fertiger 1,475 mm fertig bei 1,60 mm Bohrer zusagt, beantwortet der Rechner nicht; das braucht eine Anfrage mit Zeichnung.
- **0,2-mm-Bohrungen:** Es gibt 18 Stück. Ab 0,25 mm entfällt dieser Aufpreis, solange keine Press-fit-Option gewählt ist; mit Press-fit spart das nur 16 $.
- Größe, Lagenzahl und Dicke liegen innerhalb der Standardfertigung; es gab keinen Hinweis auf ein manuelles Angebot.

## Empfehlung

Für den ersten Prototyp 5 Leerplatinen und **2 SMD-bestückte** bestellen, Umfang A. Die M5-Klemmen selbst einpressen (Dornpresse mit Gegenhalter, siehe GP-10 und GP-13), die übrigen bedrahteten Teile von Hand löten. Die drei übrigen Leerplatinen dienen als Reserve und für Einpress- und Lötversuche. Vor der Bestellung ein geprüftes Angebot mit Gerber-Daten und Stückliste einholen; erst das ist verbindlich.

## Quellen und Daten

- `daten/pcbway_preisabfrage_2026-12-06.json`: alle abgefragten Preise mit Optionen, Versand, Fähigkeitsangaben und den zitierten PCBWay-Seiten.
- `daten/bauteilkosten_schaetzung.csv`: Preisannahme je Stücklistenposition.
- Preisbelege per Suche (2026-12-06): PSMN1R0-100ASFJ und -ASEJ (DigiKey, Farnell), Würth 7461103 (DigiKey), Bourns PTVS1-043C-H (RS), WIMA MKS4C053306D00KSSD (LCSC), Bourns CSS4J-4026R-L500F (Bürklin, Octopart).
- Der Folienkondensator WIMA MKS4C053306D00KSSD war in den Suchergebnissen nirgends ab Lager gelistet. Lieferbarkeit vor der Bestellung prüfen.
