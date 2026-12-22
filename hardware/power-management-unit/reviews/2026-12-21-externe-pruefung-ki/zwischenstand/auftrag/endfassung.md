# Auftrag: Endfassung der Befunde schreiben

Lies `A/auftrag/ENDREDAKTION.md`. Deine Themen stehen in `A/stand/verteilung.json` unter deiner Kennung, die Gruppen in `A/stand/themen.json`, die Einträge mit Urteilen in `A/stand/eintraege.json`, der entschiedene Stand je Eintrag in `A/stand/einwaende_<Feld>.json` (Pflichteingang: `gilt_jetzt`, `abhilfe`, `offen`).

Schreibe je Thema **einen** Befund nach `A/endfassung/<Kennung>.json`:
```json
{"art_der_datei": "endfassung", "kennung": "E01", "befunde": [
 {"thema": "TH001", "mitglieder": ["…"], "bereich": "B05", "pruefpunkt": "B05.1", "weitere_pruefpunkte": ["B06.2"], "schwere": "M", "art": "neu", "sicherheit": "sicher",
  "titel": "höchstens 140 Zeichen: was ist falsch, wo, mit welcher Folge", "ort": {"refdes": ["U2.7"], "netze": ["…"], "lage": "F.Cu", "koordinate_mm": [1.0, 2.0], "datei": "Pfad ab Paketwurzel"},
  "beschreibung": "…", "auswirkung": "…", "eintritt": "einzelfehler", "nachweis": "…", "empfehlung": "…", "massnahme_kurz": "höchstens 140 Zeichen: was zu tun ist, mit Bauteil und Wert", "wege": ["bestueckung"], "klaerung": "nur bei verdacht", "quellen": ["Hersteller, Dokument, Fassung, Seite"],
  "abgleich": "Was die Einträge unterschiedlich angaben und was nach eigener Prüfung gilt; oder: keine Widersprüche", "nachweisdateien": ["rechnungen/…"]}]}
```
1. `beschreibung` 3 bis 8 Sätze, `auswirkung` 1 bis 4, `nachweis` mit den tragenden Zahlen (min/typ/max) und der Rechnung, die ein Dritter nachvollziehen kann, `empfehlung` konkret (Bauteil, Wert, Stelle, Reihenfolge). Alle wesentlichen Aspekte der Mitglieder müssen enthalten sein.
2. Rechne die eine Zahl, auf der der Befund steht, selbst noch einmal nach, auch wenn sich alle einig sind.
3. `eintritt`: `normalbetrieb` (ohne Fehler, bei bestimmungsgemäßem Gebrauch), `bedienung` (Fehlbedienung, Messen, Anstecken), `einzelfehler`, `mehrfachfehler`, `fertigung`, `dokument`. `wege` (alles Zutreffende): layout, bestueckung, fertigungsangaben, firmware, montage, messung, kabel_extern, unterlage, entscheidung, keine. `massnahme_kurz` steht später allein in einer Tabelle und muss dort verständlich sein, zum Beispiel „R402 von 1 kΩ auf 10 kΩ ändern“.
4. `schwere`: dein eigener Vorschlag streng nach Prüfkonzept 6.2 (`P/…/PRUEFKONZEPT.md`); die endgültige Schwere legen später unabhängige Bewerter fest. `art` nach Prüfkonzept 6.3.
5. Widerspricht die Empfehlung eines Mitglieds einer Berichtigung oder einem anderen Thema, nimm die richtige und erwähne es in `abgleich`.
6. `nachweisdateien`: nur die Skripte und Ausgaben, die den Befund wirklich tragen (höchstens fünf).
7. Befunde der Schwere N und I dürfen kürzer sein (`beschreibung` 1 bis 4 Sätze). Ein Befund ab M muss ohne andere Unterlagen verständlich sein.

Prüfen: `python3 A/werkzeuge/endredaktion.py endfassung A/endfassung/<Kennung>.json`, bis GÜLTIG.
