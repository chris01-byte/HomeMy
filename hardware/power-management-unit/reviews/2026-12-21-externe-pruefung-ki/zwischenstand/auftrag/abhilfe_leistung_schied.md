# Auftrag: Schiedsspruch zur gemeinsamen Abhilfe des Leistungsteils

Zwei Prüfer haben unabhängig voneinander einen gemeinsamen Satz von Änderungen für den Leistungsteil gesucht (`A/abhilfe/LA1.md`, `LA1_daten.json`, `LA2.md`, `LA2_daten.json`, Skripte `A/rechnungen/LA1_*`, `LA2_*`). Ihr gemeinsamer Auftrag steht in `A/auftrag/abhilfe_leistung.md` und gilt auch für dich.

1. Stelle beide Sätze und beide Ereignistabellen nebeneinander. Finde für jede Abweichung den Grund (Modell, Eingangswert, Grenzwert, Auswahl), prüfe strittige Eingangswerte selbst an Datenblatt, Netzliste und Platine und rechne strittige Fälle selbst neu.
2. Lege den endgültigen Satz fest: (a) für die Bestellung empfohlen, (b) kleinster Satz ohne Kupferänderung, (c) Nachrüstung für eine schon gefertigte Platine. Rechne den endgültigen Satz (a) in **beiden** Modellen mit allen Ereignissen des Auftrags nach.
3. Setze die Kupferänderungen von Satz (a) versuchsweise in einer **Kopie** der Platine um (`A/kopie/LA3/kicad`, Vorlage `P/hardware/power-management-unit/rev-a3-layout-280x260/kicad`, nur mit pcbnew-Skript, Original unverändert): Anschluss von D2 an BATT_N, Platz für den gedämpften Kondensator, größere Lötflächen oder Reihenwiderstände, was der Satz verlangt. Zonen füllen, `kicad-cli pcb drc --schematic-parity` ausführen und die Meldungen einzeln erklären (fehlende Schaltplaneinträge für neue Teile sind zu erwarten, Abstandsfehler nicht). Das ist ein Machbarkeitsnachweis, kein Entwurf; er gehört als Beleg zum Bericht. Nenne Koordinaten, Kollisionen und was ein Bearbeiter noch tun muss.
4. Nenne zu jedem Eintrag aus der Liste des Auftrags: erledigt / teilweise / nicht, und was dafür noch nötig ist.
5. Ergebnis `A/abhilfe/LA3.md` und `A/abhilfe/LA3_daten.json` in der Form des Auftrags; zusätzlich je Eintrag `{"eintrag": "T04-01", "stand": "erledigt|teilweise|nicht", "wodurch": "…"}` im Feld `eintraege` und die Schritte der Prototypmessung im Feld `messungen`.

**Nachtrag (22. Dezember, 20 Uhr UTC).** Nach dem Beginn von LA1 und LA2 kamen Einträge hinzu, die sie vielleicht nicht kannten; prüfe sie im endgültigen Satz ausdrücklich mit (Texte in `A/stand/eintraege.json`, Gegenprüfung in `A/gegenpruefung/ZV1.json`, `ZV2.json`, `ZV3.json`, `ZV7.json`, `ZV8.json`):
- N51-01: Kondensator am gemeinsamen Source-Knoten MAIN_COMMON (C_CS in TI Bild 8-1), 4,7 µF. Rechne ihn als mögliche Alternative oder Ergänzung zum Elko am Systembus und zu C1 mit Reihenwiderstand.
- N51-02 und N52-01: Ein niederohmiger Elko am Systembus erhöht den Abschaltstrom von U2 beim Klemmenkurzschluss; nur zusammen mit 82 bis 100 Ω an R7 bis R10. Der erste Einschaltversuch T2 begrenzt auf 1 A und 100 µF.
- N52-02: Der Rückfallweg „D415 nicht bestücken, R400 = 0 Ω“ ist gefährlich.
- N53-01 und N57-01: D1 nicht durch eine einseitige oder 43-V-Lawinendiode ersetzen; eine Leistungsdiode an J1/J2 hilft U1 und U11 nicht, sie müsste an den Drains von Q1 bis Q3 sitzen und braucht einen gedämpften Kondensator.
- W08-01: Filter unmittelbar an den Speichereingängen U27.6 und U23.7 (gehört zum Steuerteil, teilt sich aber die Bestellung).
Beachte auch die Entscheidungen der Endredaktion zu diesen Einträgen, soweit vorhanden: `A/stand/einwaende_L1.json`, `einwaende_L2.json`, `einwaende_L4.json`.
