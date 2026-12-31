# Wiederkehrende Prüfungen PMU Rev A5

Stand 2026-12-27, Entwurf. Viele Schutzstufen können ausfallen, ohne dass es im Betrieb auffällt. Diese Liste nennt, wann welche Prüfung zu wiederholen ist. Schritte 0.1 bis 5.13 stehen in [Teil 1](PRUEFSTAND_ANLEITUNG.md), Schritte ab 6.1 in [Teil 2](PRUEFSTAND_ANLEITUNG_TEIL2.md) der Prüfstand-Anleitung, Werte wie W2 oder DT5 in [MESSLISTE.md](MESSLISTE.md).

## 1. Sicher am Gerät arbeiten

1. Ausschalten, warten, bis der Streifen dunkel ist.
2. **Akku am Akkustecker trennen.** Wer nur kurz etwas prüft, lässt mindestens den Stopp-Taster gedrückt und verriegelt: Die Robotersoftware darf die Antriebe sonst jederzeit wieder freigeben, angekündigt nur durch 2 s gelbes Blinken.
3. Fünf Minuten warten. `TP1` gegen `TP15`, `TP6` gegen `TP15` und `TP10` gegen `TP15` messen: unter 5 V, sonst mit 100 Ω / 10 W entladen.
4. Erst dann stecken, ziehen, schrauben oder löten. Angehobene Arme vorher ablegen oder abstützen, sie haben keine Bremsen.

## 2. Wann was

**Vor jeder Probe, die die Antriebe sperrt** (Stopp-Taster, Watchdog, 8.4 bis 8.8, 8.18 bis 8.20): Arme in die Ablage fahren oder abstützen, sie fallen sonst. **Für 7.1 bis 7.5, 8.6 bis 8.8 und 8.18 bis 8.20 zuerst `J3` bis `J8` spannungsfrei abziehen,** denn dort liegen bis zu 47 V an. 8.4, 8.5 und 8.17 gehen am fertigen Roboter.

| Wann | Prüfung |
|---|---|
| **Vor jeder Versuchsreihe** | Stopp-Taster bei freigegebenen Antrieben, Arme abgelegt: hält sofort, 0x0406 (8.4 ohne Oszilloskop: Seite Ein-/Ausgänge, `MOTION_ARMED_SENSE` wird 0). Taster kurz: fährt herunter. LED-Streifen leuchtet. Seite: alle Messwerte glaubhaft, keine offene Warnung |
| **Vor schnellen Bewegungen, sonst halbjährlich** | Bremschopper: 7.1 bis 7.5 |
| **Nach jedem Abgleich** | Gegenprobe von Hand wie 8.9: Spannungen, Motion-Strom null bei gesperrten Antrieben, Temperaturen gegen Raum |
| **Nach jedem Firmware-Update** | Version auf der Seite, dann Stopp-Taster und Watchdog (8.4, 8.5) |
| **Jährlich, nach Transport und nach jeder Reparatur** | W1 bis W14, DT1 bis DT17; Lötstellen von `D2`, `D501`, `D502` mit der Lupe; Hauptschalter: 4.13 (langer Druck), 4.14, 5.1, 5.5 bis 5.8; Motion-Schalter: 8.4 bis 8.8; Räder und Lift: 8.17 bis 8.20; Wecken: 2.2 bis 2.5; Sicherungen: 6.1, 6.2; Schutzdioden der Wandler und LED-Begrenzer: 6.10, 6.11; Spannungen über den Shunts bei 10 A (Abschnitt 13) mit den alten Werten vergleichen |
| **Akku, monatlich** | mit dem mitgelieferten Gerät am Akku ganz laden, damit die Zellen angeglichen werden |
| **Akku, jährlich** | mit elektronischer Last bis zur Abschaltung entladen, Kapazität und Innenwiderstand notieren und eintragen; deutliche Änderung heißt Akku tauschen. Akku nicht öffnen |

## 3. Nach einem Zwischenfall

Nach Kurzschluss, Funken, Hitze, Abrutschen mit der Messspitze, Wasser oder einer Abschaltung ohne klare Ursache: Akku trennen, entladen, **nicht wieder einschalten**, bevor diese Punkte in Ordnung sind.

| Wo | Prüfung, stromlos |
|---|---|
| Überall | W1 bis W14 und DT1 bis DT17, mit den Werten der Erstmessung vergleichen |
| Kurzschluss an `J9` oder `J10` | `TP6` (+) gegen `TP11` und `TP12`: viele kΩ. Unter 1 Ω ist der Schalter durchlegiert |
| Kurzschluss am Motion-Bus | DT5 und DT7; W27 bis W31 (Messleitungen, Shunts); danach 7.2, 8.4, 8.7 |
| Kurzschluss an Rädern oder Lift | DT16 und DT17 (`Q601`, `D601`); danach 8.17 bis 8.20 |
| Verdacht auf Überspannung oder Funken am Akkuanschluss | Schutzdiode `D1` nach 5.8. **Ist `D1` ausgefallen, die Platine nicht reparieren:** Die Messleitungen des Hauptschalters laufen unter ihr hindurch und können beschädigt sein. Geschieht es doch: 10 A durch `RSH1` schicken, `TP3` gegen `TP4` muss 5,0 mV zeigen, dazu die Anzeige des Akkustroms vergleichen |
| Dauerversorgung `TP17` war über 3,6 V | alle Bausteine an `AON_3V3` tauschen, nicht nur den Regler |
| 12-V-Wandler für Rechner und L2 ausgefallen | gleichen Typ einsetzen, nach 6.4 auf 12,0 V stellen, Schutzdiode nach 6.10 prüfen oder ersetzen; Rechner und L2 erst am Labornetzteil prüfen |
| Wandler für den Lift ausgefallen | gleichen Typ einsetzen und nach 6.12 auf 23,5 V stellen, bevor die Liftmotoren angesteckt werden |
| Überlast an den Antrieben | `TP7` gegen `TP6` und `TP8` gegen `TP6` 10 kΩ, danach 8.7; ein Schluss an diesen Leitungen nimmt den Überstromschutz unbemerkt |

Danach die passenden Schritte aus Abschnitt 2, Zeile „nach jeder Reparatur“.

## 4. Einstellungen, die nicht verändert werden sollen

- „Höchstzeit für das Ablegen der Arme“ nicht über 20 s, solange die Bremswiderstände nicht für längere Last nachgewiesen sind.
- Temperaturstufen erst nach der Erwärmungsmessung (Stufe 9) ändern.
- Die Schwellen von Chopper und 46-V-Stufe sind Bauteilwerte; sie nicht anheben, ohne die Schutzdioden neu zu wählen.
