# Prüfauftrag B05

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B05** Motion-Gate. Ergebnisdatei `A/ergebnisse/B05.json`, Befunde `B05-01` …

- Prüfe die Beschaltung **jedes** Pins von U2 (TPS48110-Q1) gegen Datenblatt, typische Anwendung, Fußnoten und Gleichungen: Bootstrap-Versorgung, Gate-Treiber (PU/PD), Strommessung mit Vor- und Teilerwiderständen, IWRN, ISCP, TMR (Verzögerung, Wiederversuch, Verriegelung), EN/UVLO, OV, Temperaturdiode, FLT-Ausgänge, IMON, Verhalten nach Auslösung.
- Rechne Schwellen und Zeiten als min/typ/max, dazu die Einschaltrampe mit dem wirklich bestückten Gate-Netzwerk. Rechne die Energie in Q7–Q10 beim Laden der Kapazität am Motion-Bus (Platine plus angeschlossene Verbraucher; die Eingangskapazität des Lift-Wandlers steht in der externen Stückliste, für die Antriebe benannte Annahmen) gegen die SOA der bestellten MOSFETs, heiß und mit ungleicher Aufteilung.
- Simuliere mit ngspice Einschalten, Einschalten auf Kurzschluss, Abschalten unter Last und die Gate-Source-Spannung über alle Vorgänge.
- Untersuche Rückspeisung bei offenem Gate und den Ausfall einzelner MOSFETs.

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
