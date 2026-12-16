# Vorprüfung vor dem Zeichnen von Rev A3 (2026-12-07 bis 2026-12-11)

Auftrag des Projektinhabers: vor dem Neuzeichnen die ganze Platine auf Widersprüche, Fehler und
Überschneidungen prüfen, Bauteilwerte und Rechnungen nachrechnen, kritische Stellen selbst simulieren, bei
Fehlern selbst sinnvoll entscheiden. Dazu ein Ersatz für C10.

Diese Mappe hält fest, was geprüft wurde, was dabei herauskam und was ich daraufhin entschieden habe. Jede
Entscheidung hat einen Rückfallweg. Die Freigaben in `release-status.json` bleiben alle `false`.

## Umfang und Grenzen

Acht Prüfungen liefen getrennt und nur lesend. Sechs sind abgeschlossen. Zwei wurden durch das
Nutzungslimit abgebrochen und nicht wieder aufgenommen:

| Prüfung | Stand | Bericht |
|---|---|---|
| Ersatz für C10 und C3 (Lieferbarkeit, Maße) | abgeschlossen | `berichte/c10.md` |
| ESP32 und Ein-/Ausgänge | abgeschlossen | `berichte/esp_io.md` |
| Hauptschalter, Sternpunkt, Schwellen | abgeschlossen | `berichte/hauptschalter.md` |
| eFuses, Wecklogik, Always-on | abgeschlossen | `berichte/efuse_wake.md` |
| Motion-Gate und Unterspannungs-Latch | abgeschlossen | `berichte/motion.md` |
| Chopper | abgeschlossen | `berichte/chopper.md` |
| Layout der A2-Platine | **abgebrochen**, nur Zwischenstand | `berichte/layout.md` |
| Stückliste (Bestellnummern gegen Footprints und Werte) | **abgebrochen**, nur Zwischenstand | `berichte/stueckliste.md` |

Für Layout und Stückliste gilt deshalb: Es gibt keine vollständige unabhängige Prüfung. Ich habe statt
dessen selbst geprüft, was sich mit vertretbarem Aufwand prüfen ließ (KiCad-Regelprüfung, Abgleich mit dem
Schaltplan, Lage der neuen Löcher gegen alle Lagen, Bestellnummern der geänderten und der auffälligen
Bauteile). Das ersetzt die abgebrochenen Prüfungen nicht.

`rechnungen/` enthält die Rechen- und Simulationsskripte der Prüfungen mit ihren Ergebnissen.
Herstellermodelle, Datenblätter und Messbilder liegen nicht im Repository; Simulationen, die ein
Herstellermodell einbinden (`.include`), laufen deshalb nur, wenn das Modell lokal daneben liegt.

## Ersatz für C10 (Zeitglied des Motion-Gates) und C3

| Bauteil | Wahl | Ausweichtyp | Footprint |
|---|---|---|---|
| C10, 10 µF Folie | TDK B32522C0106J000, 10 µF ±5 %, 63 V, Raster 15 mm | WIMA MKS4C051006B00JSSD (Raster 27,5 mm) oder MKS4D051006D00KSSD | `C_Rect_L31.5mm_W13mm_P27.5mm_P15mm` mit beiden Rastern |
| C3, 33 µF Folie | TDK B32524R0336K000 | WIMA MKS4 gleicher Wert | unverändert |

Grund: Der bisherige Typ war nicht lieferbar. Der TDK-Typ war am 2026-12-07 bei DigiKey ab Lager zu haben
(2 085 Stück, 3,62 €). Der Footprint hat ein zusätzliches Loch, damit auch der WIMA-Typ mit 27,5 mm Raster
passt. Quellen und Lagerstände stehen in `berichte/c10.md`.

Rückfallweg: WIMA-Typ einlöten, keine Änderung an der Platine nötig.

## Befunde und Entscheidungen

Schwere wie in den Berichten. „Umsetzung" nennt, wo die Entscheidung in A3 steht: S = Schaltplan und
Platine, F = Firmware-Anforderung, D = nur Unterlagen, X = externe Stückliste.

### ESP32 und Ein-/Ausgänge

| Nr. | Schwere | Befund kurz | Entscheidung | Wo | Rückfallweg |
|---|---|---|---|---|---|
| E-01 | hoch | Sicherung am Hall-Stecker begrenzt einen Kurzschluss zu spät, 3,3 V brechen ein | strombegrenzter Schalter U401 (TPS22943, 40 mA) statt Sicherung | S | Sicherung 1206 auf dieselben Pads, Sensor dann nur mit kurzem Kabel |
| E-02, M-07 | mittel | 10 kΩ in Serie hilft nur gegen „GPIO fälschlich high"; ein fälschlich auf low gesetzter Ausgang zieht die Fehlerleitung auf 1,65 V | Serienwiderstände 100 kΩ (R411–R413) und 330 kΩ (R410); Firmware schaltet IO35–IO38 nie als Ausgang | S, F | 10 kΩ bestücken |
| E-03 | mittel | J15 Pin 1 liegt ohne Serienwiderstand am ESP32 | R414 zwischen Stecker und ADC-Eingang | S | R414 mit 0 Ω bestücken |
| E-04, E-13 | mittel/Hinweis | Busspannungen und NTC liegen im ungenauen ADC-Bereich | Genauigkeitsforderung in der Firmware an die Kalibrierung binden | F | keiner nötig |
| E-05 | niedrig | R263 100 kΩ gegen internen Pull-up: undefinierter Pegel | R263 10 kΩ nach `V3V3` | S | alten Wert bestücken |
| E-06 | niedrig | wenig Stützkapazität am Modul | C405 22 µF am Modul | S | nicht bestücken |
| E-07 | niedrig | Hall-Signal: Sättigung und Offset | Grenzen in der Firmware (gültig bis 2,85 V, Ladeschwelle mit Nullabgleich) | F | keiner nötig |
| E-08 | niedrig | GPIO-Tabelle unvollständig | Tabelle ergänzt | D | – |
| E-09 | niedrig | J20/J22 ohne Verriegelung | bleibt in A3, als Punkt für Rev B notiert | D | – |
| E-10 bis E-12 | Hinweis | Neustart und Latch, Pegel beim Einschalten, `ESP_CHIP_EN` | Hinweise in den Firmware-Anforderungen; keine Änderung an der Platine | F, D | – |

### Motion-Gate

| Nr. | Schwere | Befund kurz | Entscheidung | Wo | Rückfallweg |
|---|---|---|---|---|---|
| M-01 | kritisch | Der 15-µF-Filter nimmt dem Latch die schnelle Unterspannungserfassung; die eigene Unterspannungsschwelle von U2 bleibt ungefiltert und U2 schaltet nach einem kurzen Einbruch ohne Meldung selbst wieder ein | auch die Unterspannungsschwelle von U2 filtern: C406 47 µF an `MOTION_UVLO`; die Firmware sperrt das Wiedereinschalten (FW-41) | S, F | C406 nicht bestücken, dann gilt der Stand der Änderungsliste |
| M-02 | hoch | Einschalten auf einen bestehenden Fehler: während der Rampe kein Schutz | Firmware prüft vor der Freigabe den entladenen Bus und begrenzt Wiederholungen (FW-51) | F | Gate-Kondensator kleiner bestücken |
| M-03 | hoch | C1 gegen Masse hebt U_GS beim Kurzschluss über 20 V | Klemmdiode D415 (15 V) zwischen Gate und Source; der Gate-Kondensator bekommt 1 kΩ in Serie (C400, R400) | S | D415 nicht bestücken, R400 mit 0 Ω |
| M-04 | mittel | Spannungsanstieg an VS/CS des U2 über dem neuen Grenzwert | R418 100 Ω und C8 als Filter vor VS; Schottky D404 und 3 × 4,7 µF (C408–C410) an `SYS_BUS_P` | S | R418 mit 0 Ω |
| M-05 | mittel | Filterkondensator C401 entlädt sich über die Eingangsschutzdiode von U5 | R416 10 kΩ in Serie | S | 0 Ω |
| M-06, M-08, M-10 | niedrig | Zeiten und Verluste in den Unterlagen | Texte korrigiert | D | – |
| M-09 | Hinweis | J22 nicht fest gegen 42 V | bleibt; Hinweis in `WAKE_IO.md` | D | – |

### Hauptschalter, Sternpunkt

| Nr. | Schwere | Befund kurz | Entscheidung | Wo | Rückfallweg |
|---|---|---|---|---|---|
| HS-01 | hoch | Abschalten des Motion-Gates unter Last lässt `SYS_BUS_P` springen, die Überspannungserkennung löst falsch aus | C7 100 nF als Filter an `MAIN_OV` (rund 1 ms); Schottky D404 und 3 × 4,7 µF an `SYS_BUS_P` | S | C7 alter Wert |
| HS-02 | mittel | Masseversatz bei offenem Sternpunkt über der Aus-Schwelle von EN | Teiler R417/R29 (je 100 kΩ) vor EN/MODE von U1, eigenes Netz `MAIN_EN` | S | R417 mit 0 Ω |
| HS-03 | mittel | CAN-Masse liegt parallel zum Leistungsrückleiter | eigenes Netz `CAN_GND` an J16.3/J17.3, über R419 100 Ω an `LOGIC_GND` | S | R419 mit 0 Ω |
| HS-04, HS-06, HS-07 | mittel/niedrig | Toleranzen von C6, Verzögerung, Überstromschwelle | Angaben in den Unterlagen mit Spanne; C6 mit Mindest-Isolationswiderstand in der Stückliste | D | – |
| HS-05 | mittel | Einschalten auf einen Kurzschluss an `SYS_BUS_P` überlastet Q1–Q3 | bleibt als bekannte Grenze; Inbetriebnahme nur mit Strombegrenzung der Quelle | D | – |
| HS-08 bis HS-10 | niedrig/Hinweis | Unterlagen, I²C-Länge, Reserve am HGATE | Texte ergänzt; I²C bleibt bei 100 kHz | D, F | – |

### eFuses, Wecklogik

| Nr. | Schwere | Befund kurz | Entscheidung | Wo | Rückfallweg |
|---|---|---|---|---|---|
| EW-01 | hoch | Wettlauf beim ersten Freigeben von `SW_RESET_N` setzt das Fehler-Latch | U55 bekommt den Takt vom freien NAND in U24 (`SW_POWER_CLK`), das hinter dem Schmitt-Inverter hängt | S | Brücke zurück auf `SW_RESET_N` (zwei Bahnschnitte) |
| EW-02 | mittel | Schottky-Dioden zu weit vom eFuse | D405/D406 (PMEG10020ELR) an den Ausgängen der eFuses U3/U4 gegen `BATT_N`, so nah wie der Platz erlaubt | S | nicht bestücken |
| EW-03 | mittel | PC-Wandler zieht schon während der Rampe | Firmware gibt den PC erst nach `PGOOD`-Zeit frei; `PC_EFUSE_FAULT_N` an IO15 | S, F | – |
| EW-04 | mittel | 5-V-Wandler mit zu hoher Abschaltschwelle | Forderung in der externen Stückliste: Ausgang fest, Überspannungsschutz unter 5,5 V | X | – |
| EW-05 | niedrig bis mittel | Ladungsausgleich an U60 zieht `MAIN_FAULT_N` kurz herunter | C407 1 nF an `MAIN_FAULT_N`, R410 330 kΩ vor IO35 | S | C407 nicht bestücken |
| EW-06 | niedrig | U17 gibt mit nur 36 mV Reserve frei | U17 → TPS3839K33 (Schwelle 2,93 V) | S | alter Typ, gleicher Footprint |
| EW-07 | niedrig | Taster führt nur 33 µA | R204 10 kΩ | S | 100 kΩ |
| EW-08 bis EW-10 | Hinweis/niedrig | Bedeutung von FLT, Schwelle nahe D2, Unterlagen | Texte ergänzt | D, F | – |

### Chopper

| Nr. | Schwere | Befund kurz | Entscheidung | Wo | Rückfallweg |
|---|---|---|---|---|---|
| CH-01 | hoch | Bei 8,6 A Rückspeisung steht die 5-Ω-Bank bei 100 % Einschaltdauer, keine Reserve | Bank 2 × 8,2 Ω parallel = 4,1 Ω (10,5 A bei 43 V) | X | 2 × 10 Ω behalten und die Rückspeisung in der Fahrregelung auf 7,7 A begrenzen |
| CH-02 | mittel | FW-74 beschreibt die Reihenfolge am Bereitsignal falsch | FW-74 neu gefasst | F | – |
| CH-03 | mittel | Kurzschluss von Q40 wird nicht erkannt | zwei Firmware-Prüfungen (Entladezeit nach dem Abschalten, Temperaturanstieg ohne `CHOP_ACTIVE_N`) | F | – |
| CH-04 | mittel | Bankkabel ohne Sicherung | träge 15-A-Sicherung im Bankkabel | X | – |
| CH-05 | Hinweis | Bereitsignal überwacht die Referenz, nicht die 10 V | Unterlagen | D | – |
| CH-06 | niedrig | Pull-up am Bereitsignal zu hochohmig | R406 22 kΩ | S | alter Wert |
| CH-07 | niedrig | interne Pull-Widerstände stören die Pegel | Firmware schaltet an IO15, IO35–IO38, IO48 keine internen Pulls | F | – |
| CH-08 | niedrig | D64 mit zu hohem Sperrstrom bei Wärme | BAT46WS | S | alter Typ |
| CH-09 | mittel | NTC-Eingang des Komparators ohne Schutz gegen Fremdspannung am Stecker | R421 und Klemmdiode D416 | S | 0 Ω, D416 nicht bestücken |
| CH-10 | niedrig | Widersprüche in den Unterlagen (Stecker, Schwelle U33, Entladezeit) | Texte korrigiert | D | – |
| CH-11 | niedrig | C303 zu klein für die Gate-Ladung | 2,2 µF 25 V | S | alter Wert |
| CH-12 | Hinweis | Zeitverhalten von `CHOP_ACTIVE_N` | Firmware-Hinweis | F | – |

Die Schwellen des Choppers stimmen nachgerechnet: ein 43,00 V (42,68–43,31 V), aus 42,40 V,
Motion-Stopp 46,00 V (45,66–46,33 V), NTC 84,1 °C.

### Layout (Zwischenstand der abgebrochenen Prüfung und eigene Prüfung)

| Nr. | Befund kurz | Entscheidung |
|---|---|---|
| L-01 | keine Passermarken | für die Bestückung nötig, in Schritt 3 der Platine vorgesehen |
| L-02 | THT-Pads voll in den Flächen (schwer zu löten) | Wärmefallen an den von Hand zu lötenden THT-Pads, Schritt 3 |
| L-03 | `BATT_N` auf F/B bei x 112,3–117,6 unterbrochen | mit A3-31 schließen |
| L-04 | wirkungslose Ausnahmeregeln in der Regeldatei | löschen, wenn sie nachweislich kein Element mehr treffen |
| L-05 | I²C nahe am Platinenrand | mit A3-35 verlegen |
| L-06 | Lage der neuen Löcher | N6 verlegt, siehe unten |

Lochlage N6: Die vorgeschlagene Stelle (26,8 | 205,8) liegt mitten im 8 mm breiten 5-V-Kanal auf der
Innenlage In1 und hätte ihn durchtrennt. Die nächste Stelle, an der keine Fläche irgendeiner Lage unter
6,6 mm eingeengt wird, ist (21 | 178). N5 (217,8 | 186) engt die 3,3-V-Fläche auf In2 an einer Stelle auf
unter 4,2 mm ein, mindestens 1,8 mm bleiben; für die 3,3-V-Schiene (unter 1 A) reicht das.

### Stückliste (Zwischenstand und eigene Prüfung)

| Nr. | Befund kurz | Entscheidung |
|---|---|---|
| ST-01 | Bestellnummern mehrerer 100-nF-Kondensatoren passen nicht zur Spannung 100 V | GCM21BR72A104KA37L |
| ST-02 bis ST-05 | Bestellnummern passen nicht zu Wert, Toleranz oder Bauform | C202/C244 → C0805C103K5RACTU, C247/C249 → C0805C102J5GACTU, C300 → C3216X7R2A105K160AA, C301 → C3225X7R1E106K250AC |

Vor der Bestellung zu prüfen (nicht abschließend geklärt): Lieferbarkeit von C245
(GRM31A5C3A102JW01D), R320 (TNPW08052R20FEEA), R331 (TNPW0805690KBEEA), R332 (TNPW120622K0FEEA) und der
von mir eingesetzten Ersatztypen C0805C103K5RACTU und C3225X7R1E106K250AC.

Nachtrag 2026-12-11: Die Prüfung ist nachgeholt (`berichte/ersatzkondensatoren.md`). C0805C103K5RACTU
passt. Bei C3225X7R1E106K250AC passen Grunddaten und Bauform; die Restkapazität bei 10 V Gleichspannung ist
nicht belegt, weil das Herstellerdokument nicht abrufbar war.

## Was der Projektinhaber entscheiden oder wissen sollte

1. **CH-01, Chopper-Bank.** Mit den bestätigten 8,6 A Rückspeisung hat die 5-Ω-Bank keine Reserve. Ich
   habe 2 × 8,2 Ω eingetragen. Wer bei 2 × 10 Ω bleiben will, muss die Rückspeisung auf 7,7 A begrenzen.
2. **Ersatztyp C301:** erledigt am 2026-12-16. Kennlinie abgelesen: 8,4 µF bei 10 V, ungünstig gerechnet 6,4 µF gegen geforderte 4,7 µF (`berichte/ersatzkondensatoren.md`).
3. **Layout und Stückliste sind nicht vollständig unabhängig geprüft.**
4. Eingaben A1, A2, A4: eingegangen am 2026-12-16 und bewertet in `../2026-12-16-angaben-a1-a2-a4/README.md`. Der gewählte
   5-V-Wandler DDR-30L-5 erfüllt die Forderung aus EW-04 (Überspannungsschutz unter 5,5 V) nicht.
