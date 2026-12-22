# Auftrag: Firmware-Abhilfen angreifen (FA2)

Lies `A/auftrag/GEMEINSAM.md`, `A/auftrag/ENDREDAKTION.md`, `A/auftrag/abhilfe_firmware.md` und **nur** `A/abhilfe/FA1_regeln.json` (die Regeln, nicht zuerst den Quelltext).

1. Leite aus den Regeln, aus `P/…/FIRMWARE_ANFORDERUNGEN.md`, `requirements.yaml`, `ENTSCHEIDUNGEN.md` und den Verträgen eigene Prüffälle ab, bevor du die Umsetzung ansiehst: Grenzwerte, gleichzeitige Ereignisse, Reihenfolgen, verlorene Nachrichten, Messfehler, kaltes und heißes Teil, leerer Akku, ohne Antriebe am Prüfstand, Neustart mitten im Ablauf.
2. Schreibe sie als eigenständige Tests gegen `A/kopie/FA/firmware` (deine Dateien unter `A/rechnungen/FA2_*`) und führe sie aus. Vergleiche mit der unveränderten Firmware: Was wird besser, was schlechter?
3. Suche gezielt Verschlechterungen: falsche Auslösungen am gesunden Roboter, Fälle, in denen die Antriebe nicht mehr freigegeben werden können, Fälle, in denen die Arme öfter fallen, längere Zeit mit versorgten Antrieben nach einem Fehler, Rechner öfter hart getrennt.
4. Ergebnis `A/abhilfe/FA2.md` und `A/abhilfe/FA2.json`: `[{"regel": 1, "urteil": "haelt|haelt_mit_aenderung|haelt_nicht", "fall": "…", "nachweis": "…", "aenderung": "…"}]` und eine Liste der Regeln, die nur am echten Roboter prüfbar sind, mit Messvorschlag. Ändere den Quelltext von FA1 nicht.
