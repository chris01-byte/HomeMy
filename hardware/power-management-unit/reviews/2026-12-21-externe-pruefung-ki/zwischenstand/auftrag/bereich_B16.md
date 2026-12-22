# Prüfauftrag B16

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B16** Transienten, EMV, ESD. Ergebnisdatei `A/ergebnisse/B16.json`, Befunde `B16-01` …

- Simuliere mit ngspice: Anstecken des Akkus (Kabel, Eingangskapazität, TVS), Abschalten großer Ströme an Haupt- und Motion-Schalter, Abschalten der eFuse-Abgänge, jeweils mit benannten Induktivitäten und Quellwiderständen als Bereich. Vergleiche die Spitzen mit den absoluten Grenzwerten **aller** Bausteine am jeweiligen Netz und die Energie mit den Schutzdioden (Klemmspannung bei wirklichem Strom, nicht nur Nennwert).
- Prüfe jeden externen Anschluss auf ESD- und Überspannungsschutz und miss auf der Platine die Weglänge Stecker → Schutzbauteil → Masse und Stecker → erster Baustein.
- Bewerte Schaltschleifen (Chopper, Gate-Treiber) und die Nachbarschaft zu empfindlichen Leitungen anhand der wirklichen Geometrie; Bildausschnitte als Beleg.

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
