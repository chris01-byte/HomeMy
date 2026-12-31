# Änderungsliste Rev A5 gegenüber Rev A4

Freigabe zum Zeichnen: Projektinhaber, 2026-12-27 („Platine A5 zeichnen“). Alle Werte, Bestellnummern und Netze stehen in `werkzeuge/a5_schritt1_schaltplan.py`; hier stehen Zweck und Grund. Kein Bauteil der A4 ist entfallen oder verschoben; geändert ist nur der Wert von `R40` (A5-07).

| Kennung | Stelle | Änderung | Grund |
|---|---|---|---|
| A5-01 | Schalter hinter dem Motion-Bus: `RSH3`, `Q601`, `U601`, `D601`, `D602`, `R601`–`R618`, `R631`, `C601`–`C615` | neues Netz `DRIVE_BUS_P`; `J7` Platz 1 (Räder) und `J8` Platz 1 (Lift-Wandler) wechseln vom Motion-Bus dorthin. Arme und Bremschopper bleiben am Motion-Bus | Räder und Lift gehen allein aus, wenn der Rechner ausfällt, ein Rad sich nicht anhalten lässt oder ihr Kabel einen Schluss hat |
| A5-02 | Freigabe und Rückmeldung: `U602`, `R619`–`R630`, `C616`–`C618`; `U65` Kanal 3; ESP32 IO46, IO3, IO20 | der neue Schalter schließt nur mit Anforderung des ESP32, gesetztem Freigabespeicher und unmittelbarer Freigabe der Stopp-Schleife; Spannung des Zweigs und Fehler des Treibers gehen an den ESP32 | der Not-Halt erreicht Räder und Lift auch an Freigabespeicher und `U2` vorbei; die Firmware prüft den Schalter bei jeder Freigabe |
| A5-03 | Messpunkte `TP47` bis `TP49` | Spannung des Zweigs, Freigabe, Fehler des Treibers | Inbetriebnahme |
| A5-04 | Kupfer | Zweig vom Transistor über In1 und In2 unter der Rückleitung des linken Arms hindurch, dann am rechten Rand auf Oberseite, In1 und In2 bis `J8`. Die Randschiene des Motion-Busses zu `J12` liegt nur noch auf der Unterseite, ab `J7` dafür breit | zwei Leistungswege statt eines am rechten Rand |
| A5-05 | Aufdruck | Bezeichner der neuen Teile, Namen der Messpunkte, Punkt an Anschluss 1 von `Q601` und `U601`; drei Texte und elf Bezeichner der A4 sind ausgewichen | Bestückung und Messung |
| A5-06 | Schriftfeld | Revision A5, Datum 2026-12-31 | – |
| A5-07 | Abgang für Rechner und L2: `R40`; Bohrungen unter `U3`, Meldeleitung `PC_EFUSE_FAULT_N` | `R40` 3,09 kΩ statt 5,36 kΩ: `U3` trennt bei 5,4 bis 6,2 A statt bei 3,1 bis 3,6 A. 16 statt 6 von hinten verschlossene Bohrungen in der Kühlfläche; die Meldeleitung auf In2 macht dafür einen Bogen | Vorgabe des Projektinhabers vom 2026-12-31: mindestens 130 W am 12-V-Wandler. Mit sechs Bohrungen würde `U3` zu warm |

## Folgen für die Firmware

IO46 fordert den Schalter an (High), IO3 misst den Zweig mit demselben Teiler wie System- und Motion-Bus (2 × 100 kΩ und 6,98 kΩ, Faktor 31,653, über `U65`), IO20 meldet einen Fehler des Treibers mit Low. Ohne die Firmware für A5 bleiben Räder und Lift ohne Strom: IO46 liegt dann auf Low. Eine Firmware für A5 gibt auf einer A4 keine Antriebe frei, weil dort die Spannung des Zweigs fehlt.
