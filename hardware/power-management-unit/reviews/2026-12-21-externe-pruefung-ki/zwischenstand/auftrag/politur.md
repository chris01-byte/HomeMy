# Auftrag: Befunde aus Vorlagen fertigstellen (sparsame Fassung)

Lies `A/auftrag/ENDREDAKTION.md` (besonders Regel 4 zur Sprache). Dein Paket ist `A/stand/roh/<Paket>.json`: je Thema ein fast fertiger Befund, aus den entschiedenen Texten zusammengesetzt, dazu Rohmaterial (`nachweis_roh`, `einarbeiten`, `offen`, `quellen_roh`, `dateien_roh`). Lies es mit einem Skript in Portionen unter 25 000 Zeichen. Öffne andere Dateien nur, wenn eine Angabe widersprüchlich ist.

Schreibe `A/stand/politur/<Paket>.json`: `{"paket": "E01", "themen": [{"thema": "TH001", …nur die Felder, die neu sind oder sich ändern…}]}`. Nicht genannte Felder übernimmt ein Skript unverändert.

**Immer** liefern:
- `nachweis`: zwei bis fünf Sätze mit den tragenden Zahlen und dem Weg, wie man darauf kommt (Rechnung, Datenblatt mit Seite, Netzliste, Codezeile), aus `nachweis_roh`. Nur Zahlen, die zum Text passen; überholte weglassen.
- `massnahme_kurz`: höchstens 140 Zeichen, allein verständlich, mit Bauteil und Wert.
- `wege`: alles Zutreffende aus layout, bestueckung, fertigungsangaben, firmware, montage, messung, kabel_extern, unterlage, entscheidung, keine.
- `quellen`: höchstens fünf Einträge „Hersteller, Dokument, Fassung, Seite“ oder „Datei, Zeile“; `nachweisdateien`: höchstens drei Pfade aus `dateien_roh`, die den Befund tragen.

**Nur bei Bedarf** (sonst weglassen):
- `titel`: wenn länger als 160 Zeichen, unverständlich oder mit Arbeitskürzeln.
- `beschreibung`, `auswirkung`, `empfehlung`: wenn etwas aus `einarbeiten` oder `offen` hineingehört, ein Feld leer oder falsch getrennt ist, Arbeitskürzel dieser Prüfung vorkommen (Kennungen ohne Klammer, „Finder“, „Gegenprüfer“, Dateinamen wie W02_…, „Feld P1“) oder ein Satz unverständlich ist. Dann das ganze Feld neu liefern, Aussage und Zahlen unverändert. Verweise der Form [TH012] bleiben stehen.
- `eintritt` (normalbetrieb, bedienung, einzelfehler, mehrfachfehler, fertigung, dokument), `sicherheit` (sicher, wahrscheinlich, verdacht), `art` (neu, widerspruch_entscheidung, bekannt_offen): wenn leer oder im Widerspruch zu `schluss`.
- `klaerung`: Pflicht bei `verdacht`; sonst nur, wenn eine Messung oder Auskunft das Urteil ändern könnte (aus `offen`).
- `ort`: nur wenn falsch.

Zurückgezogene Empfehlungen dürfen nicht vorkommen: C1 = 1 µF ohne Reihenwiderstand, 47 Ω an R7 bis R10, D415 weglassen mit R400 = 0 Ω, D1 durch eine einseitige Schutzdiode ersetzen, 10 kΩ vor VS, 10 nF an R44/R54, 0,5 s Prüfzeit für den Motion-Schalter. Wo der Wert vom gemeinsamen Bauteilsatz des Leistungsteils abhängt, verweise auf die Maßnahmenliste (Paket P1).

Danach `python3 A/werkzeuge/kompakt.py uebernehmen <Paket>` und `python3 A/werkzeuge/endredaktion.py endfassung A/endfassung/<Paket>.json`, bis dein Paket GÜLTIG ist.

Hinweise: Bei Themen, deren `schluss` mit „siehe Text.“ und „Berichtigung der Gegenprüfung“ weitergeht, gilt die Berichtigung: Titel und Text daran anpassen. „LA3“ heißt im Bericht „der gemeinsame Bauteilsatz (Maßnahmenliste, Paket P1)“. Prozentzahlen aus Streuungsrechnungen als „Anteil der gerechneten Toleranzfälle“ bezeichnen, nie als Wahrscheinlichkeit. Personen: „Projektinhaber“ bleibt.
