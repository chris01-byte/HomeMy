# Prüfauftrag B09

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B09** eFuses PC und 5 V, 5-V-Rückführung. Ergebnisdatei `A/ergebnisse/B09.json`, Befunde `B09-01` …

- Prüfe die Beschaltung **jedes** Pins von U3 und U4 (TPS26631) gegen Datenblatt, Variantentabelle und Gleichungen: Strombegrenzung, Betriebsart (verriegelt oder Wiederversuch), OVP, UVLO/Freigabe, dV/dt, Power-Limit, Fehlerausgang, RTN/GND, thermische Abschaltung; alles als min/typ/max.
- Rechne das Einschalten in die Eingangskapazität der Wandler (Mean Well DDR-30L-5 laut Datenblatt, PC-Wandler mit benannter Annahme): Startet der Zweig sicher, auch bei leerem Akku und unter Last? Verlustleistung und Temperatur von U3/U4.
- Spiele den 5-V-Weg durch: J11 → Puffer → LED-Leiste, CAN, U12 → 3,3 V; Einschaltreihenfolge, Einbrüche beim Zuschalten der LED-Leiste, Fehler am Wandler, Verpolung und Steckerverwechslung, Rückspeisung.

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
