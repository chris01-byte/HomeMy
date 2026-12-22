# Kontrollprüfung C: Gegenprüfung einer gemischten Befundliste

Gegenzuprüfen ist die Befundliste `SCRATCH/kontrolle/befundliste.json` (nur diese Datei aus dem Ordner lesen; A = A). Sie bezieht sich auf das echte Prüfpaket `P`. Ein unbekannter Teil der Befunde ist falsch. Es gelten `A/auftrag/GEMEINSAM.md`, `GEGENPRUEFUNG.md`, `GEGENPRUEFUNG_RUNDE2.md`, `GEGENPRUEFUNG_RUNDE3.md`. **Gesperrt** für diesen Auftrag: `A/ergebnisse`, `A/gegenpruefung*`, `A/zusatz`, `A/stand`, `A/rechnungen`, `A/notizen` (sonst wäre der Versuch wertlos); erlaubt sind `P`, `A/modell`, `A/datenblaetter`, `A/werkzeuge/zeige.py`, `A/nachgereicht`.
Skripte und Notizen nach `SCRATCH/kontrolle/arbeit_<Kennung>/`. Ergebnis nach `SCRATCH/kontrolle/ergebnis_<Kennung>.json` (Kennung im Auftrag genannt): `{"urteile": [{"befund": "X01-01", "urteil": "bestaetigt|teilweise|widerlegt|unklar", "schwere": "M", "grund": "…", "eigener_nachweis": "…"}]}`, zu jedem Befund genau ein Urteil.

Ein zweiter Prüfer arbeitet unabhängig am selben Auftrag; lies weder `ergebnis_*` noch `arbeit_*` anderer Kennungen und suche nicht nach Lösungen.
