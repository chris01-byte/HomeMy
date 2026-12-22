# Auftrag: Themengruppen abschließen

Lies `A/auftrag/ENDREDAKTION.md`, `A/auftrag/themen_bilden.md`, `A/stand/themen.json` und alle `A/stand/themen_kritik_*.json`. Entscheide jeden Vorschlag an den vollen Texten der Einträge und arbeite berechtigte Vorschläge in `A/stand/themen.json` ein (Kennungen TH001 fortlaufend neu vergeben, nach Bereich sortiert). Halte in `A/notizen/themen_entscheidungen.md` je Vorschlag fest: übernommen oder abgelehnt, warum. Prüfen mit `python3 A/werkzeuge/endredaktion.py themen A/stand/themen.json`, bis GÜLTIG.

Teile danach alle Themen in Pakete zu 8 bis 11 Themen, die fachlich zusammengehören, und schreibe `A/stand/verteilung.json`: `{"E01": ["TH001", …], "E02": […], …}`; jedes Thema genau einmal.
