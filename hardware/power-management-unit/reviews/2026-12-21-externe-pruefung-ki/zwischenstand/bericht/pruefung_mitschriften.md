# Prüfung der Mitschriften aller Prüfer (Stand 2026-12-22, 17:00 UTC; wird fortgeschrieben)

Drei Suchläufe über alle Mitschriften (alle Läufe der Runden 1 bis 5, Kritiker und Gegenprüfer):

1. Werkzeugaufrufe mit gesperrten Pfaden (Repo-Arbeitskopie, gesperrte Phase-2-Unterlagen, Mitschriften anderer, frühere Befundlisten).
2. Werkzeugaufrufe ohne ausdrücklichen Ort; dann gilt das Startverzeichnis, und das ist die Repo-Arbeitskopie (243 Aufrufe, alle eingesehen: eigene Ausgabedateien, ESP-IDF, Programmversionen, freie Rechnungen).
3. Ausgaben mit relativen Pfaden von Dateien, die nur im Repo und nicht im Prüfpaket liegen.

Ergebnis:

- S02 und S04 haben am Anfang `CURRENT_STATE.md` der Repo-Arbeitskopie gelesen, S02 dazu die Dateiliste des Hauptordners. Darin steht zur Vorgeschichte nur, dass eine Gegenprüfung vom 2026-11-16 zur Fassung A2 25 Befunde hatte; Inhalte der Befunde stehen dort nicht.
- ZP10 hat einmal versehentlich im Startverzeichnis gesucht und rund 50 Zeilen Quelltext von Linux-Programmen gesehen (`src/homemy_boot_manager`, `homemy_pmu_bridge`, `homemy_pmu_service`); keine früheren Befunde.
- F01 und T05 haben ihre eigene Mitschrift gelesen, um die eigene Reihenfolge zu belegen; ZP10 ebenso.
- ZT3 und ZT6 haben am Ende `git status` in der Repo-Arbeitskopie aufgerufen (keine Inhalte), um zu zeigen, dass sie dort nichts verändert haben.
- F02 hat zwei Zwischenkopien außerhalb des Arbeitsordners angelegt und wieder gelöscht.
- Alle übrigen Treffer sind Ausschlüsse in Suchbefehlen, Pfade nachgereichter Dateien (`A/nachgereicht`) oder Verweise in Texten.
- Dateien, die nur im Repo liegen, erscheinen in Ausgaben nur, soweit sie nachgereicht waren (vier Verträge, Quelltext des PMU-Dienstes), mit der einen Ausnahme ZP10.
