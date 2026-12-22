# Auftrag: Themen aller Felder zusammenführen

Lies `A/auftrag/ENDREDAKTION.md`, `A/auftrag/themen_bilden.md` und alle `A/stand/themen_<Feld>.json` (Felder in `A/stand/felder.json`).

1. Suche über die Feldgrenzen: Themen mit gleicher Ursache und gleicher Abhilfe zusammenlegen, Querverweise der Feldbearbeiter entscheiden (volle Texte in `A/stand/eintraege.json` lesen, wo es darauf ankommt), Verweise `verwandt` über Felder ergänzen.
2. Schreibe `A/stand/themen.json` in der Form aus themen_bilden.md: fortlaufend TH001 …, sortiert nach Bereich B01 bis B20 und darin nach Wichtigkeit; übernimm `kern` und `offen`.
3. Halte in `A/notizen/themen_zusammen.md` fest, welche Feldthemen zusammengelegt oder geteilt wurden und warum.
Prüfen: `python3 A/werkzeuge/endredaktion.py themen A/stand/themen.json`, bis GÜLTIG.
