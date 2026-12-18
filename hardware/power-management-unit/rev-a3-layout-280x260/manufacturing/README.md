# ENTWURF / NICHT FREIGEGEBEN – Fertigungsdaten PMU Rev A3, 280 × 260 mm

**NICHT BESTELLBAR. Keine Fertigungs-, Bestückungs-, Bestromungs- oder Produktionsfreigabe.** Dieser Satz dient der Durchsicht. Maßgeblich ist `../release-status.json`.

Stand der Platine: PCB-SHA-256 `3082e9aa4ce4a93a652d83b3fbe6c230f83f38a0e68d489a1941943b575db952`, geprüft mit `../reports/2026-12-18-stand-fuer-fertigungsdaten-entwurf.json` (ERC 0, DRC 0 in beiden Läufen, offene Verbindungen 0, Parität 0). Nach jeder Änderung der Platine ist der Satz neu zu erzeugen:

```bash
/usr/bin/python3 ../werkzeuge/a3_fertigungsdaten.py
```

## Inhalt

| Datei | Inhalt |
|---|---|
| `DRAFT_NOT_RELEASED/gerbers/` | elf Lagen (vier Kupferlagen, Lötstopp, Paste und Bestückungsdruck beidseitig, Umriss) und die Jobdatei |
| `DRAFT_NOT_RELEASED/drill/` | Bohrdateien PTH und NPTH (Excellon, mm) und der Bohrbericht von KiCad |
| `DRAFT_NOT_RELEASED/ENTWURF_SMD_positionen.csv` | 381 Positionen: 378 SMD-Bauteile und 3 Passermarken; nicht bestückte Teile fehlen |
| `DRAFT_NOT_RELEASED/ENTWURF_MANIFEST.json` | bindet alle Dateien über SHA-256 an den Stand der Platine; Abgleich und Vorgaben |
| `A3_STUECKLISTE_PLATINE.csv` | Stückliste aus der Platine: 408 Bauteile in 169 Zeilen, mit der Spalte „bestueckung" |
| `A3_EXTERNE_STUECKLISTE.csv` | Teile außerhalb der Platine (25 Zeilen), von Hand gepflegt |

Das Skript gleicht ab: Rückgabewerte der drei Exporte, Zahl der Bohrungen je Durchmesser gegen die Platine (2306 metallisiert, 10 nicht metallisiert), Positionsdatei gegen die SMD-Bauteile, elf Gerber-Lagen, keine absoluten Pfade. Ergebnis: bestanden.

## Gegenprüfung mit einem zweiten Programm

`../werkzeuge/a3_gerber_gegenpruefung.py` lässt gerbv alle elf Lagen zeichnen und vergleicht sie mit der Platinendatei; dazu Bohrdateien und Positionsdatei Stück für Stück. Stand 2026-12-18: keine Abweichung (Toleranz 0,05 mm), Bericht `../reports/2026-12-18-gerber-gegenpruefung-gerbv.json`. Nach jeder Änderung der Platine sind Fertigungsdaten und Gegenprüfung neu zu erzeugen.

`B_Paste` und `B_Silkscreen` sind leer: Die Rückseite hat keine SMD-Bauteile und keinen Aufdruck.

## Vorgaben für den Fertiger

- 4 Lagen, Kupfer 70/35/35/70 µm (fertige Mindestdicken), 1,6 mm, ENIG. **Basismaterial: FR-4 mit Tg 125–135 °C** (Entscheidung des Projektinhabers vom 2026-12-18, „TG 130“). `../../rev-a/manufacturing/PCB_STACKUP_PRESSFIT.md` verlangt FR-4 mit Tg 125–135 °C, weil der Klemmenhersteller nur dort das Einpressen qualifiziert hat. Die frühere Angabe „TG 150 oder höher“ an dieser Stelle stammte aus der Preisabfrage und war ohne Abgleich mit dieser Unterlage übernommen. Das Manifest des Entwurfssatzes nennt noch den alten Text; es wird mit dem nächsten Erzeugen berichtigt.
- Fertiges Fräsprofil genau 280 × 260 mm (Mittellinie der Randlinie; die Jobdatei nennt 280,05 × 260,05 mm einschließlich Strichbreite).
- Kleinste Leiterbahn und kleinster Abstand 0,20 mm; kleinste Bohrung 0,2 mm (18 Stück in Pads).
- **48 Press-fit-Bohrungen 1,475 mm fertig, ±0,05 mm** (J1–J6, Würth 7461103). Der Rohbohrer ist Sache des Fertigers und darf nicht in die Bohrdatei eingesetzt werden.
- Vias abgedeckt. **Zwei Vias von der Rückseite verschlossen** (IPC-4761 Typ III-a): (40,0 | 176,0) mit 0,4 mm und (90,0 | 176,0) mit 0,3 mm, in den Masseflächen von U3 und U4.
- **Lötpastenschablone 0,15 mm.** Die Pastenfenster der MOSFETs (sechs je Kühlfläche) und von U1 (vier) stehen in der Pastenlage und dürfen nicht zu einer Öffnung zusammengefasst werden.
- Zehn Befestigungslöcher 3,2 mm, nicht metallisiert; Lage in `../mechanik/lochbild.csv`.

## Bestückung

Entscheidung vom 2026-12-11: Das Werk bestückt alle 378 SMD-Bauteile der Oberseite. 19 bedrahtete Teile werden von Hand gelötet, die sechs Klemmen J1–J6 eingepresst, 5 Plätze bleiben leer (C244, J13, R243, R244, R415). Die Zuordnung steht in der Spalte „bestueckung" der Stückliste.

Änderungen der externen Stückliste gegenüber A2: Kupferschienen und Brücken samt Schrauben, Federn, Scheiben und Folie entfallen (E1). Neu sind Abstandshalter, Kleber, Isolierung für D63, Isolierkappen, die Sicherung im Bankkabel und der Stecker für den Hall-Sensor. Geändert sind die Bankwiderstände (2 × 8,2 Ω) und die Angaben zu den drei Wandlern.

## Grenzen

- Die Stückliste fasst gleiche Teilenummern nur zusammen, wenn auch der Werttext gleich ist; vor einer Bestellung nach Teilenummer zusammenführen.
- Lieferbarkeit und Bestellnummern sind nicht neu geprüft. In der externen Stückliste stehen Bestellnummern nur, wo sie schon für A2 festlagen.
- `../../rev-a/manufacturing/MECHANICAL_BUILD.md` beschreibt den Stand mit Kupferschienen; ein Hinweis am Anfang sagt, welche Abschnitte für A3 nicht gelten. Eine eigene Montageanleitung für A3 gibt es nicht.
- Kein Nachweis der Stromtragfähigkeit, Erwärmung, Fertigbarkeit oder Funktion.
