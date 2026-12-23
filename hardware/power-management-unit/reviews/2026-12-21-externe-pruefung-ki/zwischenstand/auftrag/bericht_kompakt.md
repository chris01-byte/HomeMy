# Auftrag (sparsam): Text des Prüfberichts

`A` = A, `P` = P (nur lesen).

Du schreibst den Hauptteil des Prüfberichts nach der Vorlage `P/hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/BERICHT_VORLAGE.md`. Alle Tabellen mit Befunden setzt ein Skript ein. Leser sind (1) der Projektinhaber: technisch versiert, kein Leistungselektroniker, liest vermutlich nur die ersten zwei Seiten; (2) eine Fachperson, die prüft, ob das Urteil trägt.

**Eingaben:** `A/stand/aenderungspaket.md` und `.json` (Urteil, kleinstes Paket, Entscheidungen), `A/notizen/BE_hoch.md` (alle Befunde der Stufe H im Volltext), `A/notizen/PK_massnahmen.md` (alle Befunde in einer Zeile), `A/notizen/BE_zahlen.json` (Anzahlen), `A/stand/fragen.json` und `A/bericht/klaerungsplan.md`, `A/bericht/LAUFPROTOKOLL.md`, `A/bericht/wirksamkeit.md`, `A/bericht/nachweise.md` (nur überfliegen), `A/stand/randbedingungen.md` (Annahmen), `A/abhilfe/LA3.md`.

**Ausgabe** `A/bericht/BERICHT_text.md` mit diesem Aufbau:

- `# Prüfbericht PMU Rev A3 – Prüfweg K`
- **Kurzfassung** (höchstens eine Seite, vor Abschnitt 1): das Urteil in einem Satz; was das praktisch heißt; die Befunde der Stufe H je in ein bis zwei einfachen Sätzen (was passiert, was hilft); was gut ist; was der Projektinhaber jetzt entscheiden muss (Verweis auf MASSNAHMEN.md); wie sicher das Ergebnis ist (nichts gemessen, KI-Prüfung, geschätzte Lücken).
- `## 1. Angaben` als Tabelle der Vorlage. Prüfer: „KI-Agent des Herstellers Anthropic, viele unabhängige Läufe; Modellbezeichnung im Gespräch mit dem Projektinhaber genannt“. **Nirgends eine Modellbezeichnung schreiben.** Unabhängigkeit ehrlich nach dem Laufprotokoll. Phase-2-Unterlagen vor Abgabe geöffnet: nein.
- `## 2. Gesamturteil` mit dem Urteil als Schlüsselwort, drei bis acht Sätzen Begründung nach 1.2, Gegenargument, was vor der Bestellung und was vor der Bestromung geschehen muss, und der Liste „Wichtigste Befunde“ (H und die wichtigsten M, höchstens 15, je ein Satz).
- `## 3. Abdeckung`: Zeile `<!--TABELLE3-->`, davor ein Satz. Dazu `A/stand/abdeckung.json`: `[{"bereich": "B01", "status": "geprueft|teilweise|nicht_geprueft|nicht_pruefbar", "bemerkung": "…"}]` für B01 bis B20 (Grundlage: `A/stand/pruefpunkte.json`, `A/bericht/nachweise.md`; „geprueft“ nur, wenn alle Prüfpunkte ein Ergebnis haben und der Mindestnachweis dasteht; die Bemerkung nennt, was nur gerechnet oder angenommen ist).
- `## 4. Befunde – Übersicht`: Zahlen je Schwere und je Zeitpunkt, dann `<!--TABELLE4-->`.
- `## 5. Befunde – Einzelheiten`: ein Satz, dann `<!--BEFUNDE_H-->`.
- `## 6. Prüfpunkte`: ein bis zwei Sätze (wie viele bestanden, warum so wenige: ein Prüfpunkt gilt schon mit einem niedrigen Befund als „befund“), Verweis auf PRUEFPUNKTE.md.
- `## 7. Wiederholte Werkzeugprüfungen`: Tabelle aus dem Laufprotokoll, Abschnitt 3.
- `## 8. Eigene Rechnungen und Nachweise`: kurz, Verweis auf `nachweise/nachweise.md`, `nachweise/leistungsteil.md`, `rechnungen/`.
- `## 9. Fragen an den Projektinhaber`: Zeile `<!--TABELLE9-->`, Verweis auf FRAGEN.md und KLAERUNGSPLAN.md.
- `## 10. Grenzen dieser Prüfung`: nichts gemessen; Annahmen an Stelle fehlender Daten (Akku, BMS, Wandler, Sicherung, Kabel, Antriebe) mit Werten; Datenblattfassungen von Distributoren; was auf Wunsch des Auftraggebers entfiel; Unabhängigkeit; geschätzte Lücken und Kontrollversuch mit Verweis auf `nachweise/wirksamkeit.md`; Verlässlichkeit von „in Ordnung“; Firmware-Vorschläge nicht erprobt.
- `## 11. Bestätigung` nach der Vorlage für Prüfweg K (Paket unverändert: ja; `befunde_pruefen.py` ohne Fehler: ja), letzter Satz: „Dieser Bericht ist keine Freigabe.“

Dazu `A/bericht/README_text.md` (höchstens 40 Zeilen): was in dem Ordner liegt und in welcher Reihenfolge man liest.

**Form:** einfaches, klares Deutsch, kurze Sätze, ein Gedanke je Satz; Fachwort beim ersten Mal erklären; Dezimalkomma; keine Arbeitskürzel, keine absoluten Pfade. Befunde immer als `[TH123]`, Fragen als `FK-01`. Zahlen nur aus den Eingaben. Nicht beschönigen, nicht dramatisieren. Kontrolliere am Ende per Skript: jede TH-Nummer existiert, jede Anzahl stimmt mit `BE_zahlen.json` überein.

**Zum Schluss** `python3 A/werkzeuge/bericht_bauen.py A/bericht/entwurf` laufen lassen (ersetzt den Platzhaltertext, der jetzt in `BERICHT_text.md`, `README_text.md` und `abdeckung.json` steht; diese drei Dateien überschreibst du ganz). Hinweise, die deine Texte betreffen, behebst du; andere nennst du in der Rückgabe.

Weitere Hinweise: Das Prüfungsende ist der 23. Dezember 2026. Das Gesamturteil steht in `aenderungspaket.json` (`urteil`); übernimm Vorschlag, Begründung und Gegenargumente, ohne sie zu schwächen. Die Maßnahmenliste mit Paketen und Entscheidungen wird als `MASSNAHMEN.md` abgelegt. Weitere Dateien im Zielordner: `BEFUNDE.md`, `PRUEFPUNKTE.md`, `FRAGEN.md`, `KLAERUNGSPLAN.md`, `LAUFPROTOKOLL.md`, `quellen.md`, `befunde.json`, `nachweise/` (`nachweise.md`, `leistungsteil.md`, `gesperrte_anforderungen.md`, `annahmen.md`, `wirksamkeit.md`, `schlusskontrolle.md`, `laeufe/`), `daten/`, `rechnungen/`. Verlinke sie relativ, zum Beispiel `[MASSNAHMEN.md](MASSNAHMEN.md)`; `nachweise/schlusskontrolle.md` entsteht erst nach dir und wird deshalb nur als `Code` genannt, nicht verlinkt.
