# Prüfauftrag B15

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B15** Abstände und Isolation. Ergebnisdatei `A/ergebnisse/B15.json`, Befunde `B15-01` …

- Lies die Regeldatei `HomeMy_PMU_RevA.kicad_dru` und die Projekteinstellungen (auch abgeschaltete oder herabgestufte Prüfungen, Ausnahmen, Schweregrade) und prüfe, ob sie wirklich das Verlangte prüfen.
- Mache auf einer **eigenen** Kopie (`A/kopie/B15/`) einen DRC-Lauf mit einer eigenen, strengeren Regeldatei, um alle Stellen zu finden, an denen Netze mit mehr als 30 V Unterschied näher als 0,4 mm, 0,5 mm und 0,6 mm liegen, getrennt nach Außenlagen, Innenlagen, Pads, Bahnen, Flächen, Platinenrand und Befestigungslöchern. Beachte die Obergrenze von KiCad für die Zahl der Meldungen je Art.
- Bewerte die Fundstellen nach IPC-2221B (Kategorie nennen) und nach der wirklichen Spannungsdifferenz auch in Fehlerfällen. Kriechstrom an hochohmigen Teilern rechnen: Welche Schwelle verschiebt sich ab welchem Oberflächenwiderstand?

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
