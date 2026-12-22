# Auftrag: Alle Abhilfen zusammen prüfen (Änderungspaket)

Lies `A/auftrag/ENDREDAKTION.md`, `A/endfassung/*.json`, `A/abhilfe/*.json`, `A/stand/schweren.json` und `A/stand/fehlerbaum.md`. Einzeln wirken die Abhilfen; du prüfst, ob sie **zusammen** wirken.

1. Lege Tabellen an: (a) je Bauteil und Wert, wer was ändern will; (b) je Layoutstelle; (c) je Firmware-Größe, Schwelle, Zeit und Ablauf; (d) je Anweisung in Prüfstand-Anleitung, Fertigerangaben, Bestelltexten; (e) je externes Teil.
2. Suche Widersprüche (zwei Werte für ein Teil, zwei Regeln für einen Ablauf), Rückwirkungen (eine Änderung verschiebt die Schwelle einer anderen), Reihenfolgeabhängigkeiten und Doppelarbeit. Entscheide an Primärdaten und rechne den gemeinsamen Endzustand nach, ungünstigster Fall: Schwellenstaffelung, Zeiten, Verluste, Einschaltvorgang, Stopp unter Last, Kurzschluss.
3. Teile das Ergebnis in Pakete, die sich getrennt umsetzen und zurücknehmen lassen: P1 Layoutänderungen vor der Bestellung, P2 Stückliste und Bestückung, P3 Fertigerangaben und Bestelltext, P4 Firmware vor dem ersten Einschalten, P5 Firmware vor den Antrieben, P6 Anleitung und Kontrolle, P7 Kabel und externe Teile, P8 Unterlagen, P9 Rev B. Nenne je Paket die Entscheidungen, die der Projektinhaber treffen muss, mit Wahlmöglichkeiten und deiner Empfehlung.
4. Was ist das **kleinste** Paket, mit dem die Platine als Prototyp verantwortbar bestellt werden kann? Begründe an 6.2 und 1.2 des Prüfkonzepts.

Ergebnis: `A/stand/aenderungspaket.md` (lesbar, mit Tabellen) und `A/stand/aenderungspaket.json`: `{"pakete": [{"paket": "P1", "titel": "…", "schritte": [{"nr": 1, "was": "…", "wo": "…", "wert": "…", "themen": ["TH001"], "nachweis": "…"}], "entscheidungen": [{"frage": "…", "wahl": ["…"], "empfehlung": "…"}]}], "widersprueche": [{"themen": ["…"], "worin": "…", "loesung": "…"}], "kleinstes_paket": ["P1.1", "…"], "korrekturen_an_abhilfen": [{"thema": "TH001", "neuer_wortlaut": "…", "grund": "…"}]}`.
