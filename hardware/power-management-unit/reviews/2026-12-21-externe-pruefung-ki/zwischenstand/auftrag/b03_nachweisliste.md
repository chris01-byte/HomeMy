# Auftrag: Mindestnachweis des Bereichs B03 vervollständigen (Bauteiltabelle)

Lies `A/auftrag/GEMEINSAM.md`, `A/auftrag/ENDREDAKTION.md`, `A/auftrag/NACHGEREICHT.md` und im Prüfkonzept (`P/…/PRUEFKONZEPT.md`) den Bereich B03 mit seinem Mindestnachweis. Notizen und Skripte mit dem Namensanfang `NB03_`.

Der Mindestnachweis verlangt eine Tabelle aller Teilenummern mit Datenblatt (Hersteller, Dokument, Fassung, Seite). Er ist unvollständig: Bei 97 von 107 Kondensatoren fehlt die Fassung, bei 82 auch die Seite, bei sieben Steckern die Fassung, bei TH20/TH21 beides; für C245 und D64 gibt es kein Herstellerblatt (die Bestellnummern gibt es nicht).

1. Erstelle `A/stand/nachweis_bauteile.csv` mit **einer Zeile je Teilenummer** (alle bestückten und unbestückten Teile der Stückliste, dazu die Bestellnummern der externen Stückliste, soweit genannt): Teilenummer, Hersteller, Bauteile, Bauform, Hauptwerte, Datenblatt (Titel), Fassung/Datum, Seite der verwendeten Werte, Fundort (Datei unter `A/datenblaetter` oder öffentliche Quelle), Grenzwert, Belastung im Betrieb, Reserve, Status (im Handel/abgekündigt/nicht zu finden), betroffene Einträge.
2. Ausgangsdaten: `A/ergebnisse/B03a.json` bis `B03c.json`, `A/rechnungen/U08_pins.csv`, `A/rechnungen/U09_*`, `A/rechnungen/S03_teile.csv`, `A/datenblaetter/**`. Fehlende Datenblätter zuerst dort suchen, dann öffentlich beim Hersteller oder einem Distributor abrufen (kein Umgehen von Sperren; abgelehnte Abrufe nennen). Lies Fassung und Seite in der Datei selbst nach; übernimm keine Angabe ungeprüft.
3. Findest du dabei eine Abweichung (Wert, Spannung, Temperatur, Bauform, Lebenslauf), die noch in keinem Eintrag steht, schreib sie in `A/stand/nachweis_bauteile_auffaellig.md` mit Fundstelle.
4. Prüfe mit einem Skript: Jede bestückte Referenz der Stückliste ist genau einer Zeile zugeordnet; keine Zeile ohne Fassung und Seite, außer mit begründetem Vermerk.
