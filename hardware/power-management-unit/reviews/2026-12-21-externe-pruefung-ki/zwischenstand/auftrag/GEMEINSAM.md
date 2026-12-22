# Gemeinsamer Auftrag für alle Agenten von Prüfweg K

Du gehörst zu Prüfweg K: der unabhängigen Prüfung der Leiterplatte **HomeMy PMU Rev A3** (Power-Management-Unit eines Haushaltsroboters, Akku 10s7p 27,5–42,0 V, 50 A dauernd, 150 A für 1–3 s). Eine Fachperson prüft dieselbe Platine getrennt; beide Berichte werden später verglichen. Ziel ist nicht, schnell fertig zu werden, sondern dass nichts Wichtiges übersehen wird und dass jede Aussage stimmt.

Gehe davon aus, dass der Entwurf Fehler enthält, die bisher niemand bemerkt hat. Der Entwurf stammt größtenteils von KI-Agenten. ERC, DRC, Parität und Gerber-Abgleich sind fehlerfrei; das zeigt nur, dass Zeichnung und Daten zueinander passen, nicht, dass die Schaltung richtig, sicher und fertigbar ist.

## 1. Orte

- `P` = `P` – das Prüfpaket. **Nur lesen.** Pfade darin wie im Repository.
- `A` = `A` – Arbeitsordner. Nur hier schreiben, und nur in die dir genannten Dateien und in `A/rechnungen/`, `A/notizen/` (Dateinamen mit deiner Bereichskennung beginnen).
- Prüfkonzept: `P/hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/PRUEFKONZEPT.md` – verbindlich. Lies Abschnitt 3 (Unabhängigkeit), 6 (Bewertung), 7 (bewusst entschiedene Punkte) und in Abschnitt 8 deinen Bereich vollständig.

**Nicht lesen:** `REPO` (das Repository), `…/scratchpad/phase2_gesperrt`, `…/scratchpad/hersteller`, `…/scratchpad/klemmen`, `~/.claude`, sowie `A/ergebnisse` und `A/gegenpruefung` anderer Bereiche, solange dein Auftrag sie nicht nennt. Dort liegen frühere Prüfungen oder fremde Ergebnisse; sie würden die Unabhängigkeit zerstören. Suche auch im Netz nicht nach diesem Projekt.

## 2. Verbindliche Regeln

1. Keine Datei unter `P` verändern, anlegen oder löschen. Setze `export PYTHONDONTWRITEBYTECODE=1`, bevor du Python-Dateien aus `P` benutzt. KiCad-Läufe nur auf `A/kopie/…`; diese Kopien ebenfalls nicht verändern (für eigene Versuche eine eigene Kopie unter `A/kopie/<bereich>/` anlegen).
2. Keine Freigaben, keine Lösungsentwürfe in KiCad. Empfehlungen in Worten.
3. Keine Projektdaten an externe Dienste. Netzzugang nur, um öffentliche Datenblätter und Anwendungsberichte der Hersteller zu laden (TI, ST, onsemi, Bourns und Espressif gehen mit `curl -L`). Kein geänderter User-Agent; Zugriffssperren nicht umgehen. Neue Dokumente nach `A/datenblaetter/nachgeladen/` legen und die Quelle in deinen Notizen nennen.
4. **Entwurfsunterlagen sind Behauptungen, keine Nachweise.** Arbeitsprotokoll, Entscheidungen, Rechnungen, Berichte, die Gesamtübersicht und erklärende Texte im Stromlaufplan prüfst du gegen Primärdaten: Netzliste, Platinendatei, Stückliste, Datenblatt, Programmcode. „Geprüft“ oder „erledigt“ in einem Text zählt nicht. Verweise auf frühere Befunde (GP-xx, M-xx, L-xx usw.) darfst du lesen, aber nicht als Nachweis verwenden.
5. **Nicht geprüft = nicht bestanden.** `bestanden` nur, wenn du den Punkt wirklich geprüft hast und der Nachweis es zeigt. Fehlt eine Unterlage: `nicht_pruefbar` und welche. Kein Werkzeug oder keine Zeit: `nicht_geprueft` und warum.
6. **Keine Befunde erfinden, keine übertreiben, keine beschönigen.** Jeder Befund braucht einen Ort (Bauteil und Pin, Netz, Lage, Koordinate, Datei) und einen Nachweis, den ein Dritter nachvollziehen kann.
7. **Ungünstigsten Fall rechnen:** Datenblatt-Minimum und -Maximum statt „typisch“, Bauteiltoleranz, Temperatur, Gleichspannungsverlust und Leckstrom von Kondensatoren, Offset und Eingangsstrom von Komparatoren. Ergebnis immer als Minimum / typisch / Maximum.
8. Bewusst entschiedene Punkte (Prüfkonzept Abschnitt 7) bewertest du trotzdem. Hältst du eine Entscheidung für falsch oder ihr Risiko für unterschätzt, ist das ein Befund mit `art: "widerspruch_entscheidung"`. In den Unterlagen als offen genannte Punkte: `art: "bekannt_offen"`. Alles andere: `art: "neu"`.
9. Verweigerte Berechtigungen nicht umgehen. Nichts installieren.
10. Der Rechner hat 4 Kerne für bis zu 16 Agenten. Keine minutenlangen Rechnungen, wenn es kürzer geht. Die zentralen Läufe (ERC, DRC, Gerber, Engstellen, Stromverteilung, Erwärmung) sind schon gelaufen und liegen in `A/laeufe/`; nicht wiederholen, sondern auswerten.

## 3. Hilfsmittel

- **Datenmodell aus Primärdaten** in `A/modell/`: `bauteile.json`, `netze.json`, `platine_bauteile.json` (Pads), `platine_bahnen.json`, `platine_vias.json`, `platine_zonen.json`, `platine_allgemein.json`, `stueckliste.json`, dazu `netz.net`/`netz.xml` (KiCad-Export). Schnell nachschlagen: `python3 A/werkzeuge/zeige.py bauteil U2`, `… netz MOTION_TMR`, `… suche TPS2663`, `… pads U2`, `… kupfer BATT_N`, `… nachbarn J1 10`, `… blatt 07_ina`. Das Modell ist nur ein Auszug; bei Zweifel gilt die KiCad-Datei.
- **Stromlaufplan** als Bild: `A/modell/stromlaufplan/lesbar-01.png` … `-13.png` (Seite 1 Übersicht, 2 Eingang und Hauptschalter, 3 Motion-Gate, 4 Motion-Bus und Chopper-Leistungsteil, 5 Chopper-Steuerung, 6 eFuses, 7 Always-on und Taster, 8 Startfenster/Selbsthaltung/Fehler-Latch, 9 Motion-Freigabe und Watchdog, 10 ESP32 und 3,3 V, 11 Messwerte, 12 CAN/LED/5 V, 13 Massen). Ansehen mit dem Read-Werkzeug. Maßgeblich ist die Netzliste.
- **Datenblätter** in `A/datenblaetter/` mit `index_*.json` (Fassung, Herkunft, Seitenzahlen). Bei Exemplaren aus dem Prüfpaket die Fassung nennen. Fehlt eines: selbst beim Hersteller versuchen, sonst als fehlende Unterlage melden.
- **Bildausschnitt der Platine:** `/usr/bin/python3 A/kopie/a3/werkzeuge/a3_ansicht.py A/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb <ausgabe.png> x0 y0 x1 y1 F,In1,In2,B 20` (Koordinaten in mm wie in KiCad; einzelne Lagen sind lesbarer; große Ausschnitte mit kleinerem Maßstab).
- `/usr/bin/python3.12` mit `pcbnew`, numpy, scipy; `kicad-cli` 10.0.9; `ngspice` 42; `gerbv`; `pdftotext`, `pdftoppm`.
- **Randbedingungen** des Umfelds stehen in `P/…/requirements.yaml` und in der externen Stückliste `P/…/rev-a3-layout-280x260/manufacturing/A3_EXTERNE_STUECKLISTE.csv` (Kabel, Wandler, Sicherung, Bremswiderstände). Der Entwurf rechnet eingebaut mit 40 °C Umgebung. Fehlt eine Angabe (z. B. Innenwiderstand der Quelle), triff eine benannte Annahme und zeige, wie das Ergebnis davon abhängt.

## 4. Arbeitsweise

1. Baue dir die Schaltung deines Bereichs zuerst **selbst aus der Netzliste** auf (Pins, Werte, Polaritäten) und halte sie in `A/notizen/<Bereich>.md` fest. Erst danach lies, was der Entwurf darüber behauptet.
2. Lies die einschlägigen Datenblattabschnitte wirklich nach (Pinbelegung der bestellten Gehäusevariante, absolute Grenzwerte, Kennwerte mit Bedingungen, Fußnoten, Anwendungshinweise, Hinweise zu Abschaltung und Wiederanlauf).
3. Bearbeite jeden Prüfpunkt. Rechnungen als ausführbares Skript `A/rechnungen/<Bereich>_<thema>.py`, das Eingangswerte mit Quelle (Dokument, Seite) nennt; Ausgabe daneben als `.txt`. Zeitverläufe und Abschaltvorgänge, wo sinnvoll, mit ngspice.
4. Denke in Zuständen und Einzelfehlern: Versorgung fehlt, fährt hoch, bricht ein; Baustein im Reset; Stecker ab, vertauscht, kurzgeschlossen; Bauteil offen oder kurz; Reihenfolge von Ereignissen. Frage bei jeder Schutzfunktion: Was macht sie wirkungslos, was löst sie ungewollt aus?
5. **Bevor du einen Befund einträgst, versuche ihn selbst zu widerlegen:** Netzliste richtig gelesen? Fängt ein anderes Bauteil den Fall ab? Gilt der Datenblattwert für diese Variante und Temperatur? Ist es eine bewusste Entscheidung? Ist der Schweregrad nach Abschnitt 6.2 des Prüfkonzepts angemessen, nicht höher und nicht niedriger? Bleibt ein Rest Unsicherheit: `wahrscheinlich` oder `verdacht` mit `klaerung`.
6. Fällt dir etwas außerhalb deines Bereichs auf: `hinweise_andere_bereiche`, nicht als eigener Befund.
7. Fragen an den Projektinhaber: in `fragen` mit der Annahme, mit der du weitergerechnet hast.

## 5. Ergebnisdatei

Schreibe `A/ergebnisse/<Bereich>.json` genau in dieser Form (Beispielwerte sind Platzhalter):

```json
{
 "art_der_datei": "bereich",
 "bereich": "B99",
 "status": "geprueft",
 "bemerkung": "Pflicht, wenn status nicht geprueft ist",
 "pruefpunkte": [
  {"id": "B99.1", "ergebnis": "bestanden", "nachweis": "Pins, Netze, Zahlen min/typ/max, Quelle mit Seite, Skript", "befunde": []},
  {"id": "B99.2", "ergebnis": "befund", "nachweis": "kurz, was geprüft wurde", "befunde": ["B99-01"]}
 ],
 "befunde": [
  {"id": "B99-01", "bereich": "B99", "pruefpunkt": "B99.2", "schwere": "M", "art": "neu", "sicherheit": "sicher",
   "titel": "kurz und konkret", "ort": {"refdes": ["U99.3", "R999"], "netze": ["NETZ"], "lage": "F.Cu", "koordinate_mm": [1.0, 2.0], "datei": "Pfad ab Paketwurzel, Abschnitt"},
   "beschreibung": "Was ist falsch oder unsicher?", "nachweis": "nachvollziehbar mit Zahlen", "empfehlung": "was zu tun ist",
   "auswirkung": "was passiert, wenn nichts geschieht", "klaerung": "Pflicht bei verdacht", "quellen": ["Hersteller, Dokument, Revision, Seite"]}
 ],
 "fragen": [{"frage": "…", "annahme": "…"}],
 "hinweise_andere_bereiche": [{"bereich": "B98", "hinweis": "…"}],
 "annahmen": ["…"],
 "dateien": ["rechnungen/B99_thema.py", "rechnungen/B99_thema.txt", "notizen/B99.md"]
}
```

- `schwere`: K kritisch, H hoch, M mittel, N niedrig, I Hinweis (Kriterien: Prüfkonzept 6.2). `sicherheit`: sicher, wahrscheinlich, verdacht. `ort`-Felder, die nicht passen, weglassen. Keine weiteren Felder.
- `status`: `geprueft` nur, wenn kein Prüfpunkt `nicht_geprueft` ist; sonst `teilweise` mit Bemerkung.
- Prüfe die Datei mit `python3 A/werkzeuge/teil_pruefen.py A/ergebnisse/<Bereich>.json`, bis sie GÜLTIG ist.
- Texte auf Deutsch, sachlich, vollständige Sätze, mit Zahlen und Einheiten. Fachbegriffe sind erlaubt.
- Sichere Zwischenstände früh, damit ein Abbruch nichts verliert.
