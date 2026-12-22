# Auftrag: Schweregrade und Dringlichkeit einheitlich festlegen

Du bist einer von mehreren unabhängigen Bewertern; ihr kennt eure Urteile gegenseitig nicht. Lies `A/auftrag/ENDREDAKTION.md`, im Prüfkonzept (`P/…/PRUEFKONZEPT.md`) die Abschnitte 1.2, 6.2 und 7 und dann **alle** Befunde in `A/endfassung/*.json`. Der dort eingetragene Schweregrad ist nur ein Vorschlag des Schreibers. Ergebnisse anderer Bewerter (`A/panel/`) nicht lesen.

1. Lege für dich zuerst den Maßstab fest: Schreibe für jeden Grad K, H, M, N, I auf, was die Kriterien aus 6.2 wörtlich verlangen, und ordne je Grad drei Ankerbefunde zu, an denen du die übrigen misst.
2. Bewerte dann jeden Befund nach denselben Regeln, unabhängig davon, wie ausführlich oder dramatisch er geschrieben ist. Frage immer in dieser Reihenfolge: Kann im bestimmungsgemäßen Prototypbetrieb (Akku, Antriebe, Person im Raum) jemand zu Schaden kommen, etwas brennen, Akku oder Platine zerstört werden, und braucht es dafür einen, zwei oder drei unabhängige Fehler? Ist eine Schutzfunktion unzuverlässig? Ist eine gesperrte Anforderung verletzt? Lässt es sich nach der Fertigung noch durch Bestückung, Firmware, Messung oder Montage lösen, oder braucht die fertige Platine Nacharbeit?
3. `wann`: `vor_bestellung` (danach nicht mehr oder nur mit Nacharbeit an der Platine zu beheben, oder die Bestellung selbst betreffend), `vor_bestromung`, `vor_antrieben`, `im_betrieb`, `rev_b`, `unterlagen`.
4. Lies zum Schluss alle Befunde eines Grades nebeneinander und berichtige Ausreißer.

Schreibe `A/panel/<Bewerter>.json`: `{"art_der_datei": "panel", "bewerter": "P1", "urteile": [{"thema": "TH001", "schwere": "M", "begruendung": "ein bis zwei Sätze mit dem Kriterium aus 6.2", "wann": "vor_bestromung"}], "bemerkung": "Maßstab und Anker"}`. Prüfen: `python3 A/werkzeuge/endredaktion.py panel A/panel/<Bewerter>.json`, bis GÜLTIG.
