# Prüfauftrag B07

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B07** Always-on, Start, Selbsthaltung, Latches, Watchdog. Ergebnisdatei `A/ergebnisse/B07.json`, Befunde `B07-01` …

- Baue die gesamte Start-, Halte- und Fehlerlogik aus der Netzliste als Zustandsmodell in Python nach: Gatter, Flipflops mit asynchronem Setzen/Löschen und Takt, Schmitt-Trigger, RC-Glieder, Spannungsüberwacher und Zeitglieder (LTC2954-1, LTC6993-1, TPS3839, TPS3431) mit min/max-Zeiten. Prüfe Polarität und Typ jedes Zeitglieds im Datenblatt nach (Varianten -1/-2 usw.).
- Spiele mindestens durch: Akku anstecken mit offenem und mit gedrücktem Taster; kurzer Druck, ESP32 übernimmt oder übernimmt nicht; kurzer und langer Druck im Betrieb; Fehler während und nach der Startmaske; Einbruch der 3,3 V; ausbleibender Watchdog; hängende Ausgänge; Akku kurz weg und wieder da; prellender Taster; gleichzeitige Ereignisse. Vergleiche mit der Tabelle „Button and fault acceptance“ in `DESIGN_REVIEW_AND_BRINGUP.md`.
- Ruhestrom im Aus-Zustand Posten für Posten rechnen. Rückspeisung zwischen versorgten und stromlosen Bereichen für jede Leitung prüfen, die eine Grenze überschreitet (Ioff-Eigenschaft, Klemmdioden, Pull-ups).
- Einschalt-Grundzustand jedes Flipflops und Zustand jedes ESP32-Pins in Reset und Boot gegen das Espressif-Datenblatt.

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
