# ENTWURF / NICHT FREIGEGEBEN – Fertigungsdaten PMU Rev A5, 280 × 260 mm

**NICHT BESTELLBAR.** Keine Fertigungs-, Bestückungs-, Bestromungs- oder Produktionsfreigabe. Maßgeblich ist `../release-status.json`; das Manifest `DRAFT_NOT_RELEASED/ENTWURF_MANIFEST.json` bindet alle Dateien an die Prüfsumme der Platine.

Nach jeder Änderung der Platine neu erzeugen (das erste Skript bricht ab, wenn die letzte Prüfung nicht zur Platine gehört):

```bash
/usr/bin/python3 ../werkzeuge/a5_unterlagen.py fertigung
```

```bash
/usr/bin/python3 ../werkzeuge/a5_unterlagen.py zeichnung
```

## Inhalt

| Datei | Inhalt |
|---|---|
| `DRAFT_NOT_RELEASED/` | elf Gerber-Lagen mit Jobdatei, Bohrdateien, IPC-D-356-Netzliste für die elektrische Prüfung, Positionen, Manifest |
| `bestellunterlagen/HomeMy_PMU_A5_PCB_fabrication_notes.txt` | Bestelltext für die Leiterplatte (englisch): Aufbau, Dicke, chemisch Zinn, Lochklassen, Einpresslöcher, Prüfungen |
| `bestellunterlagen/HomeMy_PMU_A5_assembly_notes.txt` | Bestelltext für die Bestückung (englisch): Drehlagen, Paste, Reinigung, Prüfung, zulässiger Ersatz |
| `bestellunterlagen/HomeMy_PMU_A5_BOM_factory.csv`, `…_placement_factory.csv`, `…_orientation_pin1.csv` | Stückliste mit Hersteller und Ersatz, Positionen und Lage von Anschluss 1 für das Werk |
| `bestellunterlagen/HomeMy_PMU_A5_parts_customer.csv`, `…_pressfit_holes.csv` | Handteile und leere Plätze; Koordinaten der 48 Einpresslöcher |
| `A5_STUECKLISTE_PLATINE.csv` | gesamte Stückliste der Platine mit der Spalte „bestueckung“ |
| `A5_EXTERNE_STUECKLISTE.csv` | Teile außerhalb der Platine, von Hand gepflegt |
| `A5_BESTUECKUNGSZEICHNUNG.pdf` | Bestückung und Montage im Maßstab 1:1 auf A3 |

Das ZIP für den Fertiger entsteht mit `a5_unterlagen.py fertigung --paket`; es wird nicht eingecheckt.

## Aufteilung

Das Werk bestückt 488 SMD-Teile in 152 Zeilen, alle auf der Oberseite. Neu gegenüber A4 sind nur drei Zeilen: `TPS48111LQDGXRQ1` (`U601`), `CSS4J-4026K-2L00F` (`RSH3`) und `RC0805FR-0733RL` (`R605`). 19 bedrahtete Teile werden von Hand gelötet (`C501` erst nach der ersten Einschaltstufe), `J1` bis `J6` eingepresst. Leer bleiben `C244`, `D40`, `J13`, `J23`, `R243`, `R244` und `R415`.

## Gegenprüfung

`a3_gerber_gegenpruefung.py` zeichnet alle Lagen mit gerbv und vergleicht sie mit der Platine, dazu jede Bohrung und jede Position: keine Abweichung, Bericht `../reports/2026-12-27-a5-gerber-gegenpruefung.json`.

## Vor einer Bestellung

- Alle Bestellnummern, Bestände und Lebenszyklen neu abfragen. Nicht bei Händlern gefunden wurde `EKYC101ELL221MK20S` (`C501`); für `C2012X7S2A105K125AE`, `C0805X104K1RACTU`, `GRM21BR71E225KE11L` und `GRM21BR71H105KA12L` ist der Lebenszyklus unklar.
- Für `U601` nie den `TPS48110` von `U2` einsetzen, obwohl er passt: Er schaltet bei einem Kurzschluss zu langsam ab (bis 5 µs statt höchstens 1,6 µs).
- `C3` (33 µF Folie) sowie `C312` und `C313` (470 µF / 100 V) haben am Lager keinen gleichwertigen Ersatz: zuerst beschaffen. Für `C3` nie weniger als 33 µF, für `C312` und `C313` nur Typen mit mindestens 2,9 A Rippelstrom (100 kHz, 105 °C) und höchstens 26 mΩ.
- Hersteller fragen oder am Muster messen: Anlauf von `U1` mit 100 Ω an `VS` bei 28 bis 42 V, Messeingänge von `U1` und `U2` mit Filter, Haltespannung der Schutzdiode PTVS1-043C-H.
- Mean Well fragen, ob Ein- und Ausgang des DDR-30L-5 bei Kleinspannung eine gemeinsame Masse haben dürfen (die Platine verbindet sie).
- Anschlussfolge von `BSS84AK` und `MBR10100-E3/4W` am Datenblatt bestätigen.
- Fertiger bestätigen lassen: Dicke 1,60 bis 1,86 mm, chemisch Zinn, Hülsenkupfer der Einpresslöcher, Verschluss der zwölf Vias unter `U3` und `U4`, Restabstand an 42 V.
- Muster von `J20`/`J22` mit Gegenstecker an einer 1,6 mm dicken Kante stecken.
- Prüfung durch eine Fachperson und ausdrückliche Bestellfreigabe des Projektinhabers.

Die Dateien sagen nichts über Stromtragfähigkeit, Erwärmung oder Funktion aus.
