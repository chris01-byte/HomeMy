# Prüfauftrag B02_B13

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereiche **B02** (Topologie und gesperrte Anforderungen) und **B13** (Masse, Sternpunkt, Rückströme). Zwei Ergebnisdateien: `A/ergebnisse/B02.json` (Befunde `B02-01` …) und `A/ergebnisse/B13.json` (`B13-01` …).

- Verfolge jeden Leistungspfad programmatisch durch `netze.json` (Graph über Shunts, FET-Kanäle, Netzbrücken, Dioden, Widerstände) und vergleiche mit TOP-001 bis TOP-006, MAIN-, MOT-, CHOP-, PC-, LOGIC- und LIFT-Anforderungen in `requirements.yaml`. Suche ausdrücklich nach Umgehungen und unbeabsichtigten Pfaden, auch hochohmigen.
- Liste alle Verbraucher an jeder Schiene (vor RSH1, zwischen RSH1 und Hauptschalter, Systembus, Motion-Bus, 5 V, 3,3 V, Always-on) mit ihrem Strom im Aus-Zustand und im Betrieb.
- B13: Untersuche jede Stelle, an der zwei Masse-Netze zusammentreffen (Netzbrücken, Dioden, Widerstände, Bausteine mit Pins an zwei Massen), in der Netzliste **und** auf der Platine (Geometrie, Kupferbreite, Vias). Rechne die Rückströme jedes Abgangs und den Masseversatz zwischen den Bezugspunkten bei 50 A und 150 A. Spiele den Ausfall jeder Masseverbindung einzeln durch: Welche Spannungen stellen sich ein, was tun Treiber, Fehlerleitungen und Freigaben?

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
