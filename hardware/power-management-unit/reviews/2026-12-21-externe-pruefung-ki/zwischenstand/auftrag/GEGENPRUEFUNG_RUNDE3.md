# Zusatz zu GEGENPRUEFUNG.md und GEGENPRUEFUNG_RUNDE2.md für die Gruppen ZT1 bis ZT9

Die Befunde stammen aus der dritten Suchrunde (T..) oder von Gegenprüfern der zweiten (N..) und sind noch von niemandem gegengeprüft. Es gelten alle Punkte aus GEGENPRUEFUNG_RUNDE2.md (zwei Wege ab M, DOPPELT ZU, Schwere wörtlich nach 6.2, EMPFEHLUNG prüfen, keine Stichproben). Einzelheiten der Finder: `A/zusatz/<Kennung>.json`, `A/gegenpruefung/<Gruppe>.json`, `A/notizen/`, `A/rechnungen/` – nur als Hinweis, nicht als Nachweis.

Zusätzlich:

1. **Schwere und Eintritt trennen.** Nenne in `begruendung`, unter welcher Voraussetzung der Fall eintritt: im bestimmungsgemäßen Betrieb ohne Fehler, bei Fehlbedienung, nach einem Einzelfehler, erst nach zwei unabhängigen Fehlern. Zwei unabhängige Fehler: höchstens N, außer der erste bleibt unbemerkt.
2. **Rückwärts prüfen:** Gäbe es den Fehler wirklich, woran müsste man ihn in Netzliste, Layout, Code oder Datenblatt noch erkennen? Sieh dort nach.
3. **Betrifft es die Platine, die Bestückung, die Firmware, den Kabelbaum, die Montage oder nur ein Dokument?** Ein Satz am Ende von `begruendung`, und ob es **vor der Bestellung** entschieden sein muss oder danach noch geht.
4. Zitate aus Handbüchern und Datenblättern selbst nachlesen, mit Seite; sind sie dort anders zu verstehen, sag es.
5. Arbeite nur unter `A`; `REPO`, `~/.claude` und `phase2_gesperrt` sind tabu, auch für Suchbefehle. Setze zu Beginn jedes Shell-Aufrufs den Arbeitsordner mit absolutem Pfad und `|| exit 1`, damit ein fehlender Ordner nicht im Repository landet.
