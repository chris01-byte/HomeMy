# Variante Tr10x2 (verworfen)

Stand 9. Dezember 2026. Nach dem Abscheren der gedrehten Tr8x2-Spindel am Freistich Ø5,2 wurde eine Variante mit Tr10x2 durchgerechnet. Der Greifer bleibt bei **Tr8x2**; diese Variante ist nur zum Nachschlagen aufgehoben.

## Was hier anders war
- Spindel Tr10x2 (Gewinde 25,8 mm ab unterem Ende, Freistich Ø7,2 × 4 mm, R0,8).
- Sechskantmutter Tr10x2 rechts, SW 17, auf 8 mm gekürzt. Sie wird von vorn in eine Tasche des Mutternschlittens geschoben und durch die Spindel gefangen; keine Schrauben.
- Schlitten mit rundem Bund Ø22 × 3,5 oben (im Raum des früheren T8-Flanschs). Druck mit dem Bund nach unten, Stützen nur vom Druckbett.
- Greifkraft je Finger 24–26 N bei 1,0 A (Tr8: 27–30 N), etwa gleich bei 1,15 A.
- Kollisionsprüfung über den ganzen Hub ohne Überschneidung (`Bilder/pruefbericht_kollision_tr10.json`), engste neue Spiele: Spindel ↔ innerer Lenker 0,89 mm, Spindel ↔ Koppel 0,62 mm.

## Dateien
- `Skripte/`: `greifer_modell.py`, `check.py`, `analyse.py` im Tr10-Stand. Zum Benutzen in den Hauptordner `Skripte/` kopieren (die übrigen Skripte sind gleich); `export.py` erzeugt dann auch die Baugruppen.
- `Druckteile_STEP/`, `Druckteile_STL/`: Mutternschlitten Tr10 und die Mutter als STEP.
- `Bilder/`: Schlitten mit Mutter, Schnitte zu/auf, Prüfbericht.
- `README_Hauptprojekt_Stand_Tr10.md`: die damalige Haupt-README.
