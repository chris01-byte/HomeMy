# Prüfauftrag B12

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B12** ESP32, CAN, LED, Service-Zugang. Ergebnisdatei `A/ergebnisse/B12.json`, Befunde `B12-01` …

- Prüfe jeden Pin des Moduls U10 gegen Modul- und Chip-Datenblatt sowie die Hardware Design Guidelines von Espressif: Strapping, Zustand in Reset und Boot, Pulse beim Einschalten, Eignung als Eingang/Ausgang/ADC, Beschaltung von EN, Versorgung, Entkopplung, Masse- und Antennenbereich auf der Platine.
- CAN: Beschaltung des TCAN1042HGV, Grundzustand bei stromlosem oder zurückgesetztem ESP32, Terminierung (Bestückung beachten) und Lage im Bus, Schutz, Masse, Steckerbelegung.
- LED-Ausgang, 3,3-V-Regler (Stabilität, Verlust, Reserve), Service-Anschluss J21 mit Trennung, I²C an J23, Verhalten beim Anstecken eines USB-UART-Adapters in jedem Versorgungszustand.

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
