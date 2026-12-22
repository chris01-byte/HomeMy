# Gemeinsame Regeln der Endredaktion (Prüfweg K)

Es gelten die Orte und Verbote aus `A/auftrag/GEMEINSAM.md` (Abschnitte 1 und 2; `P` nur lesen, nichts unter `REPO`, `~/.claude`, `phase2_gesperrt`). In der Endredaktion darfst du alle Ergebnisse der Agenten lesen: `A/ergebnisse`, `A/gegenpruefung`, `A/zusatz`, `A/rechnungen`, `A/notizen`, `A/stand`.

1. **Quellenrang:** Primärdaten (Netzliste, Platine, Datenblatt, Code) > Gegenprüfung (Feld `berichtigung`, `begruendung`, `eigener_nachweis`) > Text des Finders. Hat die Gegenprüfung eine Zahl, einen Ort oder die Schwere berichtigt, gilt die Berichtigung.
2. **Widersprechen sich zwei Einträge** (Zahl, Ort, Wirkung), kläre das an den Primärdaten selbst nach und halte das Ergebnis fest. Nicht mitteln, nicht beide Zahlen nennen, ohne den Grund zu sagen.
   Spätere Einwände anderer Prüfer stehen in `eintraege.json` im Feld `einwaende`; entscheide jeden (gilt / gilt teilweise / gilt nicht) und halte das Ergebnis fest.
   Für alles außerhalb der Platine (Akku, Kabel, Wandler, Antriebe) gelten allein die Werte aus `A/stand/randbedingungen.json`; Kipppunkte stehen in `A/rechnungen/W02_kipppunkte.csv` und `A/stand/kippwerte.csv`, geeichte Modellwerte in `A/rechnungen/W03_eichung.csv`, die Beweiskraft der Bestätigungen in `A/rechnungen/W06_unabhaengigkeit.csv`, die geltenden Schwellen in `A/rechnungen/U07_schwellen.csv` und `A/rechnungen/W07_*`. „sicher“ nur, wenn die tragende Zahl zugesichert oder zweifach unabhängig belegt ist und kein Kipppunkt in der Spanne liegt.
3. Nichts erfinden, nichts verschärfen, nichts abschwächen. Fällt ein Aspekt weg, muss er widerlegt oder an anderer Stelle enthalten sein.
4. **Sprache:** Deutsch, vollständige, kurze Sätze, ein Gedanke je Satz. Leser sind eine Fachperson, die den Ablauf dieser Prüfung nicht kennt, und der Projektinhaber, technisch versiert, aber kein Leistungselektroniker. Erst sagen, was falsch ist und was dadurch passiert, dann die Zahlen. Keine Arbeitskürzel dieser Prüfung (Agentennamen, B04X-01, ZP3, „Finder“, „Runde“) im Text der Befunde; Verweise auf andere Themen als `[TH012]`. Keine absoluten Pfade. Bauteile und Netze mit ihren Namen.
5. Setze in jedem Shell-Aufruf den Arbeitsordner mit absolutem Pfad und `|| exit 1`; Suchbefehle nie unter `REPO` oder `~/.claude`.
6. Dateien nur an den genannten Stellen schreiben, mit dem genannten Werkzeug prüfen, bis GÜLTIG.
