# Auftrag: Abschlusstabelle der 132 Prüfpunkte

Lies `A/auftrag/ENDREDAKTION.md`, alle `A/stand/pruefpunkte_berichtigt_*.json` (Pflichtquelle: `nachweis_neu` ist die Grundlage, berichtigte Sätze ersetzen die alten), die Prüfpunkte in `P/…/PRUEFKONZEPT.md` Abschnitt 8, `A/ergebnisse/*.json` (Felder `pruefpunkte`), `A/gegenpruefung/*.json` (Felder `stichproben`, `urteile`), `A/stand/themen.json`, `A/endfassung/*.json`, `A/stand/schweren.json`.

Schreibe `A/stand/pruefpunkte.json`: `[{"id": "B01.1", "ergebnis": "bestanden|befund|nicht_pruefbar|nicht_geprueft", "nachweis": "ein bis vier Sätze: was geprüft wurde, wie, mit welcher Zahl; bei teilweise offenem Punkt, was fehlt", "themen": ["TH001"]}]` für **alle** 132 Prüfpunkte.
1. `befund`, sobald ein Thema der Schwere K, H, M oder N zu diesem Prüfpunkt gehört (Feld `pruefpunkt` oder `weitere_pruefpunkte`) oder eine Stichprobe nicht hielt. Nur Hinweise (I): `befund` mit Verweis ist zulässig, wenn der Hinweis den Prüfpunkt betrifft.
2. `bestanden` nur, wenn Prüfer **und** Gegenprüfung ihn geprüft haben und nichts offen ist. Beruht das Ergebnis auf einer Annahme (Datenblatt fehlt, Kabel unbekannt), steht die Annahme im Nachweis.
3. Der Mindestnachweis des Bereichs nach Prüfkonzept muss aus der Summe der Einträge hervorgehen.
4. Keine Arbeitskürzel, keine absoluten Pfade, Verweise auf Themen nur im Feld `themen`.
5. Nennt `A/rechnungen/W07_*` zu einem Prüfpunkt, dass das Urteil auf Annahmen oder nicht zugesicherten Werten beruht, steht das im Nachweis.
Prüfe selbst mit einem kurzen Skript: 132 Einträge, jeder einmal, jedes Thema ab N mindestens einmal genannt, jedes genannte Thema vorhanden.
