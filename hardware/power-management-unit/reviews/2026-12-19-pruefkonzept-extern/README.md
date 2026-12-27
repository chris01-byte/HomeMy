# Externe Prüfung PMU Rev A3: Prüfkonzept (2026-12-19)

Dieser Ordner enthält alles, damit eine Fachperson (Prüfweg M) und ein KI-Agent (Prüfweg K) die Platine PMU Rev A3 **unabhängig voneinander** prüfen können, und die Gesamtübersicht der PMU.

Status: Prüfweg K (KI-Agent) abgeschlossen am 2026-12-23, Ablage `../2026-12-21-externe-pruefung-ki/`; **Prüfweg M (Fachperson) steht noch aus** und öffnet diesen Ordner erst nach Abgabe des eigenen Berichts. Prüfgegenstand: PCB-SHA-256 `3082e9aa…b952` (KiCad 10.0.9). Alle Freigaben bleiben `false` (`../../rev-a3-layout-280x260/release-status.json`).

**Seit 2026-12-27 ist Rev A5 der Prüfgegenstand für Prüfweg M** (A4 mit einem eigenen Schalter für Räder und Lift). Es gelten dieselben Regeln, Prüfbereiche und Formate; was sich ändert, steht in [NACHTRAG_A5.md](NACHTRAG_A5.md). `pruefpaket.py` baut jetzt das Paket für A5 (`HomeMy_PMU_A5_…`).

## Inhalt

| Datei | Für wen | Inhalt |
|---|---|---|
| [GESAMTUEBERSICHT.md](GESAMTUEBERSICHT.md) | alle | Was die PMU ist und kann: Energiepfad, Schutzkonzept mit Schwellen, Bedienung, Firmware, Linux-Seite, Stand der Nachweise, bewusst entschiedene Punkte, offene Punkte, wo was liegt |
| [PRUEFKONZEPT.md](PRUEFKONZEPT.md) | Prüfer M und K, Projektinhaber | Ziel, Rollen, Unabhängigkeit, Unterlagen je Phase, Ablauf P0–P6, Bewertungsmaßstab, 20 Prüfbereiche mit 132 Prüfpunkten, Prüfmatrix, Werkzeugläufe, Abgleich |
| [PROMPT_PRUEFAGENT.md](PROMPT_PRUEFAGENT.md) | Projektinhaber, KI-Agent | Teil A: so wird der Agent gestartet; Teil B: Auftragstext zum Kopieren |
| [BERICHT_VORLAGE.md](BERICHT_VORLAGE.md) | Prüfer M und K | Gliederung des Prüfberichts |
| [befunde.schema.json](befunde.schema.json) | Prüfer M und K | maschinenlesbares Befundformat mit Prüfmatrix |
| [werkzeuge/pruefpaket.py](werkzeuge/pruefpaket.py) | Projektinhaber | erzeugt die Prüfpakete Phase 1 und Phase 2 mit Manifest |
| [werkzeuge/befunde_pruefen.py](werkzeuge/befunde_pruefen.py) | alle | prüft eine `befunde.json` gegen Schema und Regeln; gleicht zwei Berichte ab |

## So läuft die Prüfung ab

1. **Paket erzeugen** (Projektinhaber), Ausgabe außerhalb des Repositorys:

   ```bash
   python3 hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge/pruefpaket.py --ausgabe ~/pmu-pruefung
   ```

   Ergebnis: `HomeMy_PMU_A3_Pruefpaket_Phase1_<commit>.zip` (Prüfunterlagen, rund 43 MB) und `…_Phase2_Abgleich_<commit>.zip` (frühere Prüfungen, Vergleichsstand A2). Die Zip-Dateien sind wiederholbar: Gleicher Commit ergibt dieselben Bytes. Dateien mit absolutem Pfad und lokalem Kontonamen (Entscheidung E9) lässt das Skript weg und nennt sie im Manifest.
2. **Prüfweg M:** Phase-1-Paket mit `PRUEFKONZEPT.md` an die Fachperson geben. Fragen in einer gemeinsamen Fragenliste führen; Antworten gehen an beide Wege.
3. **Prüfweg K:** Agent nach [PROMPT_PRUEFAGENT.md](PROMPT_PRUEFAGENT.md) in einer neuen Sitzung nur mit dem Phase-1-Paket starten.
4. **Berichte entgegennehmen**, jeweils prüfen mit:

   ```bash
   python3 hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge/befunde_pruefen.py pruefen <bericht>/befunde.json
   ```

5. **Abgleich** erst, wenn beide Berichte vorliegen (PRUEFKONZEPT.md, Abschnitt 10):

   ```bash
   python3 hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge/befunde_pruefen.py vergleich <M>/befunde.json <K>/befunde.json --ausgabe abgleich.md
   ```

6. **Entscheiden:** Jeden Befund beheben, annehmen, auf Rev B schieben oder begründet ablehnen. Danach Nachprüfung der geänderten Bereiche. Erst dann Bestellprotokoll (D7) und Freigaben durch den Projektinhaber.

## Ablage der Ergebnisse

Berichte sind Momentaufnahmen und werden nach der Abgabe nicht mehr bearbeitet:

- `../<datum>-externe-pruefung-mensch/` – Bericht, `befunde.json`, Nachweise von Prüfer M
- `../<datum>-externe-pruefung-ki/` – Bericht, `befunde.json`, Rechnungen, Laufprotokoll von Prüfagent K
- `../<datum>-abgleich-externe-pruefung/` – Abgleich, gemeinsame Befundliste, Entscheidungen

Keine Wohnungsdaten, Zugangsdaten, Kontonamen oder absoluten Benutzerpfade ablegen.

## Selbstprüfung der Werkzeuge

```bash
python3 hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge/befunde_pruefen.py --selbsttest
python3 hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge/pruefpaket.py --liste
```

Der Selbsttest prüft auch, dass die Prüfmatrix in `PRUEFKONZEPT.md` und in `befunde.schema.json` übereinstimmt und die Prüfpunkte je Bereich lückenlos nummeriert sind.

## Grenzen und Rückfallweg

- Das Konzept prüft Unterlagen und Daten, nicht die reale Platine (PRUEFKONZEPT.md, Abschnitt 12).
- Die KiCad-Dateien, Fertigungsdaten und Freigaben sind durch diesen Ordner nicht verändert.
- Rückfallweg: Der Ordner enthält nur Dokumente und lesende Werkzeuge; er kann ohne Folgen für Platine oder Firmware entfernt werden.
