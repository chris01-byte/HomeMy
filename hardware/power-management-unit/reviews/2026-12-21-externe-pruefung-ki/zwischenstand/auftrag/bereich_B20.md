# Prüfauftrag B20

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B20** Firmware-Hardware-Schnittstelle. Ergebnisdatei `A/ergebnisse/B20.json`, Befunde `B20-01` …

- Vergleiche `P/firmware/pmu-esp32/` (besonders `main/board.c`, `main/board.h`, `main/main.c`, `main/storage.c`, `components/pmu_core/`) und die Verträge in `P/contracts/hardware/` Zeile für Zeile mit der Netzliste: Pin, Richtung, Pull, aktiver Pegel, Grundzustand vor und während der Initialisierung, Reihenfolge der Initialisierung.
- Prüfe jede Umrechnung (Teiler, Verstärkung, Shunt, NTC, INA228-Register, ADC-Dämpfung) gegen Schaltung und Datenblatt; rechne je zwei Stützstellen von Hand.
- Prüfe Zeiten: Bootdauer bis zum Setzen der Selbsthaltung (mit den wirklichen Einstellungen in `sdkconfig.defaults` und `partitions.csv`), Watchdog-Bedienung auch während Flash-Zugriffen und Update, Freigabeablauf, Abschaltablauf.
- Prüfe Software-Schwellen und ihre erlaubten Bereiche gegen die Hardware-Schwellen (selbst aus der Netzliste gerechnet). Die Gesamtqualität der Firmware ist nicht Gegenstand.

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
