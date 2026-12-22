# Auftrag: Einwände und Berichtigungen eines Feldes entscheiden

Lies `A/auftrag/ENDREDAKTION.md`. Dein Feld und seine Einträge stehen in `A/stand/felder.json`, die vollen Texte in `A/stand/eintraege.json` (Felder: Text des Finders, `urteile` der Gegenprüfer mit `berichtigung`, `einwaende` späterer Prüfer).

Viele Einträge wurden von mehreren Prüfern nacheinander berichtigt: Zahl, Ort, Eintritt, Schwere, Abhilfe. Bevor daraus Themen und Endfassungen werden, muss für **jeden** Eintrag deines Feldes feststehen, was am Ende gilt.

1. Sammle je Eintrag alle Berichtigungen und Einwände. Einträge ohne Einwand und ohne strittige Berichtigung bekommen `stand: "unverändert"` und brauchen nur die Endzahlen.
2. Entscheide jeden Widerspruch **an Primärdaten**: Netzliste, Platine, Datenblatt mit Seite, Code mit Zeile, eigene kurze Rechnung mit den Werten aus `A/stand/randbedingungen.json` und den Lasten aus `A/zusatz/W04.json`. Keine Mehrheitsentscheidung, kein Mittelwert. Reicht das Vorhandene nicht, rechne selbst nach (Skripte `A/rechnungen/EF_<Feld>_*`).
3. Für Schwellen und Zeiten gelten `A/rechnungen/U07_schwellen.csv` und, soweit vorhanden, `A/rechnungen/W07_*`; für geeichte Modellwerte `A/rechnungen/W03_*`; ob „sicher“ zulässig ist, sagt `A/rechnungen/W06_nicht_sicher.csv`.
4. Sieh auch in den Bemerkungsfeldern der Dateien aus `A/zusatz` und `A/gegenpruefung` nach, ob dort eine Berichtigung zu deinen Einträgen steht (`A/rechnungen/W10_nebenfelder.csv` hilft bis zum Stand 16:38 UTC).

Ergebnis `A/stand/einwaende_<Feld>.json`: `{"feld": "L1", "eintraege": [{"id": "B04-01", "stand": "berichtigt|unverändert|hinfällig", "entscheidungen": [{"von": "W05", "worum": "…", "gilt": "ja|teilweise|nein", "nachweis": "Zahl und Fundstelle"}], "gilt_jetzt": "ein bis vier Sätze: Aussage mit den endgültigen Zahlen", "eintritt": "normalbetrieb|bedienung|einzelfehler|mehrfachfehler|fertigung|dokument", "schwere_vorschlag": "M", "sicherheit": "wahrscheinlich", "abhilfe": "endgültiger Wortlaut nach allen Berichtigungen, mit Werten", "offen": "was nur eine Messung oder der Hersteller klären kann, sonst leer"}]}`.

Prüfe mit einem Skript, dass jeder Eintrag deines Feldes genau einmal vorkommt und jeder Einwand aus `eintraege.json` eine Entscheidung hat. Ändere keine fremden Dateien. Neue Mängel, die dabei auffallen, nur in `offen` nennen, mit dem Vorsatz „NEU:“.
