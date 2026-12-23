# Auftrag (sparsam): Mindestnachweise je Bereich

`A` = A, `P` = P (nur lesen). Eigene Hilfsdateien mit dem Namensanfang `MN_` in `A/notizen/`.

Das Prüfkonzept verlangt je Bereich einen Mindestnachweis; ohne ihn gilt der Bereich nicht als geprüft. Die Rechnungen und Tabellen sind alle vorhanden, aber verstreut. Du stellst sie in **einer** Datei `A/bericht/nachweise.md` zusammen. Du rechnest nicht neu, sondern übernimmst, prüfst gegen den letzten Stand und kürzt.

**Letzter Stand** ist in dieser Reihenfolge: `A/endfassung/*.json` (Befunde), `A/stand/pruefpunkte.json` (berichtigte Texte je Prüfpunkt), `A/stand/kippwerte.csv` und `A/stand/randbedingungen.md`. Weicht eine alte Tabelle davon ab, gilt der letzte Stand; trage den berichtigten Wert ein.

| Bereich | Verlangt | Vorarbeit |
|---|---|---|
| B01 | Tabelle der geprüften Werte mit Fundstelle in beiden Quellen; Liste der Widersprüche | `A/notizen/B01.md`, `A/rechnungen/B01_tabellen.txt`, `B01_zahlenabgleich.txt` |
| B02 | Pfadliste je Zweig mit Netznamen und Referenzbezeichnern | `A/rechnungen/B02_pfade.txt`, `A/notizen/B02.md` |
| B03 | Tabelle Bauteil, Dokument, geprüft was, Ergebnis | `A/stand/nachweis_bauteile.csv` (154 Zeilen, vollständig: nur verweisen als `daten/nachweis_bauteile.csv`, dazu eine Zusammenfassung mit Zahlen und den Auffälligkeiten aus `nachweis_bauteile_auffaellig.md`) |
| B04 | Rechnungen mit Formeln, Eingangswerten und Datenblattquellen zu B04.1–B04.5; SOA-Punkte tabelliert | `A/notizen/B04.md`, `A/rechnungen/B04_*.txt` |
| B05 | Rechnungen zu B05.1–B05.3 mit Quellen; Zeitvergleich Motion-Gate und Hauptschalter mit Toleranzen | `A/notizen/B05.md`, `A/rechnungen/B05_*.txt` |
| B06 | Schwellentabelle mit Rechenweg; Koordinationsdarstellung Strom und Spannung | `A/rechnungen/B06_schwellen.txt`, `B06_koordination.txt`, `A/notizen/U07.md`, Bilder in `A/rechnungen/U07_bilder` oder `B06_strom_zeit.png`, `B06_spannung.png` |
| B07 | Zustandstabelle je Latch (setzt, löscht, Grundzustand), Zeitrechnungen mit Toleranz, Abgleich mit „Button and fault acceptance“ | `A/notizen/B07.md`, `A/rechnungen/B07_*.txt` |
| B08 | Signalpfad J22 → U27 → U2 mit allen Bauteilen; Fehlerfalltabelle zu B08.1 | `A/notizen/B08.md`, `A/rechnungen/B08_schleife_j22.txt` |
| B10 | Schwellen-, Leistungs- und Energierechnung, Fehlerfalltabelle | `A/notizen/B10.md`, `A/rechnungen/B10_*.txt` |
| B14 | Tabelle Abschnitt, Strom, engste Stelle (Breite × Lagen), Bewertung; Bewertung der Wärmeabschätzung | `A/rechnungen/B14_tabelle.txt`, `B14_waerme_stationaer.txt`, `A/notizen/B14.md` |

Lies die Notizdatei je Bereich zuerst; sie nennt meist schon die fertige Tabelle. Portionen unter 25 000 Zeichen.

**Aufbau von `nachweise.md`:** je Bereich eine Überschrift `## B04 Hauptschalter und Leistungspfad – Mindestnachweis`, ein Satz, was geprüft wurde, dann die verlangten Tabellen mit Formel, Eingangswert, Quelle (Dokument, Revision, Seite) und Ergebnis, dann „Rechnung zum Nachvollziehen: `rechnungen/B04_einschalten.py`“ (Dateiname, den es wirklich gibt), dann die Befunde dazu als `[TH123]`. Umfang je Bereich eine halbe bis zwei Seiten, zusammen höchstens rund 60 000 Zeichen. Bilder für B06: höchstens zwei, nach `A/bericht/bilder/` kopieren und einbinden; vorher ansehen, ob sie lesbar und auf dem letzten Stand sind, sonst weglassen und die Tabelle genügen lassen.

**Form:** einfaches, klares Deutsch, Zahlen mit Einheit und Dezimalkomma, Bezeichner und Netznamen in `Code`-Schrift. Keine Arbeitskürzel (F01, ZP1, LA3, W10 …), keine absoluten Pfade. Der gemeinsame Bauteilsatz des Leistungsteils heißt „Maßnahmenliste, Paket P1“.

**Zum Schluss** ein Skript `A/notizen/MN_pruefen.py`: alle zehn Bereiche vorhanden, jede TH-Nummer gibt es, jede genannte Datei liegt in `A/rechnungen` oder `A/stand`, keine absoluten Pfade, keine Arbeitskürzel. Schreibe außerdem `A/stand/nachweise_dateien.json`: Liste aller in `nachweise.md` genannten Rechendateien.
