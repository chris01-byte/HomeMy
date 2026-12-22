# Prüfauftrag B03c

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B03**, Teil c: MOSFETs und Transistoren (Q1–Q11, Q20, Q21, Q40–Q44), Dioden (D1, D2, D60–D66, D404–D406, D411–D416), Shunts RSH1/RSH2, NTC TH20/TH21, alle Widerstände und Kondensatoren. Ergebnisdatei `A/ergebnisse/B03c.json`, Befunde `B03C-01` …, `teil`: `B03.1,B03.2,B03.3,B03.4,B03.5,B03.6,B03.7`.

Für jedes Bauteil eine Zeile in deinen Notizen: bestellte Teilenummer mit Suffix → Gehäuse laut Bestelltabelle → Pinzuordnung **dieses** Gehäuses aus dem Datenblatt gegen Symbol-Pinname, Footprint-Padnummer und Netz → Landmuster (Raster, Reihenabstand, Padgröße, freiliegendes Pad, Pin-1-Lage) gegen den KiCad-Footprint → Behandlung unbenutzter Pins und des freiliegenden Pads laut Datenblatt → absolute Grenzwerte jedes Pins gegen die höchste Spannung seines Netzes im Normal- **und** Fehlerfall. Lies die Pinbelegung wirklich aus der richtigen Zeichnung oder Tabelle; verlasse dich nicht auf Symbolnamen. Nutze das Feld `teil` in der Ergebnisdatei (Komma-Liste der bearbeiteten Prüfpunkte), `bereich` ist `B03`.

Zusätzlich programmatisch über **alle** R und C: höchste Spannung über dem Bauteil im Normal- und Fehlerfall (aus der Schaltung abgeleitet, nicht nur Netz gegen Masse), Nennspannung und Reserve, Verlustleistung und Pulsbelastung der Widerstände, Gleichspannungs-Kapazitätsverlust der Keramikkondensatoren dort, wo der Wert zählt (Zeitglieder, Stützkondensatoren, Reglerstabilität), Polarität der Elkos und Dioden, Temperaturgrenzen nahe der heißen Zone.

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
