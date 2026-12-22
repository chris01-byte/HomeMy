# Auftrag: Schweregrade und Zeitpunkt festlegen (sparsame Fassung)

Du bist einer von drei unabhängigen Bewertern; ihr kennt eure Urteile nicht. Lies im Prüfkonzept (`P/hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/PRUEFKONZEPT.md`) die Abschnitte 1.2 und 6.2, dann `A/stand/locked_matrix.md` (welche gesperrte Anforderung ist im Sinn von 6.2 verletzt?) und `A/stand/bewertungsliste.md`. Volltexte stehen in `A/endfassung/<Paket>.json`; lies sie bei jedem Thema mit Vorschlag K oder H und bei jedem, bei dem du von der vorgeschlagenen Stufe abweichen willst.

1. Schreibe für dich je Stufe das Kriterium aus 6.2 wörtlich auf und nimm je Stufe zwei Anker.
2. Bewerte **jedes** Thema nach derselben Frage: Kann im bestimmungsgemäßen Prototypbetrieb eine Person zu Schaden kommen, etwas brennen, Akku oder Platine zerstört werden, und braucht es dafür keinen, einen oder mehrere Fehler? Ist eine Schutzfunktion unzuverlässig oder eine gesperrte Anforderung verletzt? Lässt es sich nach der Fertigung ohne Nacharbeit an der Platine lösen?
3. `wann`: `vor_bestellung` (danach nicht mehr oder nur mit Nacharbeit, oder die Bestellung selbst betreffend), `vor_bestromung`, `vor_antrieben`, `im_betrieb`, `rev_b`, `unterlagen`.
4. Lies zum Schluss alle Themen einer Stufe nebeneinander und berichtige Ausreißer.

Schreibe `A/panel/<Kennung>.json`: `{"art_der_datei": "panel", "bewerter": "P1", "bemerkung": "Kriterien und Anker", "urteile": [{"thema": "TH001", "schwere": "M", "begruendung": "ein kurzer Satz mit dem Kriterium", "wann": "vor_bestromung"}]}` für alle Themen. Prüfen: `python3 A/werkzeuge/endredaktion.py panel A/panel/<Kennung>.json`, bis GÜLTIG (der Hinweis auf verteilung.json gilt für Bewerter nicht).
