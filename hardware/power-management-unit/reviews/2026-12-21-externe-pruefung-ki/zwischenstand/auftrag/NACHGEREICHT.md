# Nachgereichte Unterlagen (2026-12-21)

Der Projektinhaber hat gesperrte Herstellerunterlagen nachgeliefert. Verzeichnis mit Fassungen, Seiten und abgelesenen Werten: `A/datenblaetter/index_nutzer.json`, Dateien in `A/datenblaetter/nutzer/`. Neu sind LTC2954 (ganzes Datenblatt), LTC6993 Rev. F, LT3014B Rev. B, TDK-Kennlinien „DC Bias“ für C6/C406, C401, C408–C410, C300 und C301, TDK MLCC-Spezifikation, TDK Folienkondensatoren (PET: Temperatur, Feuchte, Drift, Isolationswiderstand), Littelfuse BF1 58 V und MIDI 70 V (60 A, Zeit-Strom-Kennlinie, als Annahme für die noch nicht gewählte Akkusicherung), Phoenix-Derating-Kurven und die Bestätigung, dass Würth 7461103 Rev. 001.005, BSS84 Rev. 06, BSS138BK Rev. 1 und 2N7002 Rev. 7 aktuell sind.

Wo ein Prüfer mangels dieser Unterlagen mit Annahmen gerechnet oder `nicht_pruefbar` vermerkt hat, ist mit den wirklichen Werten nachzurechnen.

## Projektdateien, die im Phase-1-Paket fehlten

Mehrere Prüfer haben Projektdateien vermisst. Sie liegen, aus demselben Commit, unter `A/nachgereicht/` mit den Pfaden des Repositorys: `tools/contracts/` (Prüfskript der Parametertabelle, zum Bauen der Firmware nötig), `contracts/ros/pmu-linux.md`, `contracts/ros/lifecycle-manager.md`, `contracts/ros/system-lifecycle.md`, `contracts/hardware/customer-power-on.md` und `src/homemy_pmu_service/` (Linux-Dienst; Befehle und Anzeigen der `PRUEFSTAND_ANLEITUNG.md`).
