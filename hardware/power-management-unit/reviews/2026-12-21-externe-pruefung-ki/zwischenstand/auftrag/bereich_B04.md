# Prüfauftrag B04

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B04** Hauptschalter und Leistungspfad. Ergebnisdatei `A/ergebnisse/B04.json`, Befunde `B04-01` …

- Prüfe die Beschaltung **jedes** Pins von U1 (LM74930-Q1) gegen Datenblatt, typische Anwendung, Betriebsart (common source / common drain), Zustandsdiagramm und Fußnoten: Einschaltbedingungen, UVLO/OV, OCP/SCP mit Zeitgliedern, Rückstromsperre, Verhalten nach Auslösung (Wiederversuch oder verriegelt), IMON, Schlaf- und Abschaltbetrieb.
- Rechne alle Schwellen und Zeiten als min/typ/max. Rechne Einschalten in die wirkliche Kapazität am Systembus (Bauteile auf der Platine plus benannte Annahmen für die Wandler), mit SOA der bestellten MOSFETs bei 25 °C und heiß, auch bei Start in einen Kurzschluss oder eine Last.
- Simuliere mit ngspice Anstecken, Abschalten bei 120 A und darüber mit der Kabelinduktivität (Annahme benennen, Bereich zeigen), Klemmung durch die TVS-Dioden und Spannungen an den Grenzwerten von U1 und der MOSFETs.
- Stromaufteilung: Geometrie der drei parallelen MOSFETs je Bank auf der Platine, Gate-Netzwerk, Kelvin-Anbindung.

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
