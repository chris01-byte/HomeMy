# Auftrag: Einträge auf Sachfelder verteilen

Lies `A/auftrag/ENDREDAKTION.md`. Ausgangspunkt ist `A/stand/eintraege.md` (eine Zeile je Eintrag: Kennung, Schwere, Urteil, Titel, Bauteile). Es sind rund 500 Einträge; viele beschreiben dasselbe aus verschiedener Sicht. Damit niemand 2 MB Text auf einmal lesen muss, werden sie zuerst nach dem **Sachverhalt** (nicht nach der Kennung) auf Felder verteilt.

Felder:
- `L1` Akkueingang, Hauptschalter U1, Überspannungs- und Verpolschutz, Einschalten, Sicherung
- `L2` Motion-Schalter U2, Hochlauf, Kurzschluss, Überstrom, Teilausfälle, Schalterprüfung
- `L3` Chopper, Bremsbank, Rückspeisung, Überspannung am Motion-Bus
- `L4` eFuses U3/U4, 5-V-Wandler, 3,3 V, LED, PC-Versorgung, Unterspannung, Neustart
- `S1` Not-Halt, Freigabe-Latch, Watchdog, Taster, Wecklogik, Störfestigkeit, Entladung, Nässe
- `S2` Messen: ADC, INA228, IMON, Hall, NTC, Kalibrierung, Ladezustand, Temperatur, Laden, Akkualterung
- `F1` Firmware: Abläufe, Zeiten, Parameter, Speicher, Update, Protokoll, Ereignisse
- `F2` Verträge, CAN, Linux-Dienst, Robotersoftware, Antriebe und ihr Verhalten nach dem Stopp
- `P1` Platine: Kupfer, Vias, Abstände, Masse, Koppelwege, Erwärmung, Lagen
- `P2` Fertigung, Bestückung, Bestellunterlagen, Teile, Einpressen, Löten, Drehlagen
- `P3` Mechanik, Stecker, Kabel, Montage, Gehäuse, Berührschutz
- `P4` Prüfstand, Messstellen, Prüfplan, Unterlagen, Widersprüche zwischen Dokumenten

Regeln: Jeder Eintrag genau ein Feld, dort, wo **Ursache und Abhilfe** liegen. Dubletten müssen im selben Feld landen; im Zweifel die Beschreibung in `A/stand/eintraege.json` lesen. Hinweise auf Dubletten stehen in den Urteilen („DOPPELT ZU“, „GLEICHE URSACHE WIE“) und in `A/zusatz/W10.json` (Feld bemerkung). Kein Feld über 65 Einträge; ist eines größer, teile es sachlich (`L2a`, `L2b`).

Ergebnis `A/stand/felder.json`: `{"L1": {"titel": "…", "eintraege": ["B04-01", "…"]}, …}`. Prüfe mit einem kurzen Skript: jeder Eintrag aus `A/stand/eintraege.json` genau einmal.
