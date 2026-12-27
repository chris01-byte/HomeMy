# Bedienung und Einsatzgrenzen (Roboter mit PMU Rev A5)

Stand 2026-12-27, **Entwurf für den Prototyp.** Nichts davon ist an einer gebauten Platine erprobt. Bevor sich andere Personen im Raum mit dem laufenden Roboter aufhalten, ist diese Seite mit den Messwerten vom Prüfstand zu ergänzen.

## 1. Einsatzgrenzen

| Größe | Wert |
|---|---|
| Akku | 36 V, 17,5 Ah, 630 Wh, voll 42 V |
| Einschalten möglich | ab 33,5 V Ruhespannung |
| Warnung / zur Ladestation / Ausschalten | 35,0 / 34,5 / 33,0 V Ruhespannung |
| Dauerstrom | höchstens 35 A bis zur Erwärmungsmessung; höchstens 10 A, solange niemand die Akkutemperatur misst |
| Stopp durch die Firmware | über 50 A nach 2 s |
| Raumtemperatur | 7 bis 30 °C. Darunter gilt der Fühler der Bremswiderstände als fehlend, unter 0 °C ist der Betrieb nicht zulässig |
| Ort | trocken, im Haus, ebener Boden |
| Aufsicht | nur mit einer Person, die den Roboter sieht und den Stopp-Taster erreicht, auch wenn er umgefallen ist |

## 2. Ein- und Ausschalten

- **Einschalten:** Taster kurz drücken. Nach dem Anstecken des Akkus vorher 3 s warten. Bleibt alles dunkel oder blinkt nur das erste Zehntel des Streifens rot: Akku laden. Nach einem Fehlstart 6 s warten.
- **Ausschalten:** Taster kurz drücken. Die Arme bewegen sich noch bis zu 20 s in die Ablage.
- **Halten:** Nach 3 s blitzt der Streifen violett. **Hört das Blitzen nach 5 s auf, loslassen:** Der Roboter geht aus, sobald die Arme liegen. Wer weiter hält, trennt nach 9 bis 23 s hart, und noch erhobene Arme fallen. Das ist nur richtig, wenn die Steuerung nicht mehr reagiert. Geht er auch nach 25 s nicht aus: loslassen, 1 s warten, noch einmal halten; hilft das nicht, Akku trennen.
- **Sofort anhalten:** Stopp-Taster. Die Arme können fallen. Der Roboter bleibt unter Spannung. Nach dem Entriegeln bleibt er stehen, bis ein Mensch einen neuen Auftrag gibt (für das Fahren gebaut, nur in der Simulation geprüft). **Trotzdem vor dem Entriegeln den Auftrag abbrechen oder den Steuerknüppel loslassen.**
- **Jemand ist eingeklemmt:** Stopp gedrückt lassen, Arme von Hand wegheben, Lift an der Spindel zurückdrehen. Nie zum Befreien entriegeln.

## 3. Der LED-Streifen

| Bild | Bedeutung |
|---|---|
| blau pulsierend | startet |
| gelb wandernd | prüft sich selbst |
| grün | bereit |
| gelb, ruhig | bereit mit Einschränkung |
| **schnell gelb blinkend** | **die Antriebe werden gleich freigegeben oder die Arme gleich abgelegt: Abstand halten** |
| Enden blinken gelb | die Antriebe sind freigegeben, auch wenn sich nichts bewegt |
| türkis | arbeitet |
| rot blinkend | Fehler, Antriebe gesperrt; Ursache auf der Service-Seite |
| rot blinkend, Enden gelb | der Rechner ist ausgefallen: Räder und Lift sind aus, **die Arme haben noch Strom und halten.** Abstand halten; sie legen sich ab, sobald der Rechner wieder da ist (noch ausgeschaltet) |
| violett pulsierend | fährt herunter |

Nach 5 Minuten ohne Bewegung legt der Roboter die Arme ab und sperrt die Antriebe selbst.

## 4. Laden

Bis das eigene Projekt Ladestation abgeschlossen ist: nur mit dem mitgelieferten Gerät (42 V, 2 A), am Akku, bei ausgeschaltetem Roboter und unter Aufsicht, zwischen 0 und 45 °C Akkutemperatur. Das dauert je nach Rest 7 bis 9 Stunden. Kabel vor dem Einschalten abziehen. Etwa einmal im Monat ganz voll laden.

Der angezeigte Ladezustand stimmt danach erst wieder ab dem nächsten vollen Akku; bis dahin zählen die Spannungsstufen.

## 5. Pause, Transport, Akkutausch

- **Länger als zwei Wochen nicht benutzt:** auf rund 50 % laden, dann den Akku am Akkustecker trennen (nicht an den Schrauben der Platine). Angeschlossen entlädt ihn auch der ausgeschaltete Roboter langsam.
- **Nach einem Ausschalten wegen leerem Akku** innerhalb von zwei Wochen laden, sonst droht Tiefentladung.
- **Transport:** Akku trennen, Kontakte einzeln isolieren. Mit 630 Wh gelten die Gefahrgutregeln für große Lithium-Akkus; vor einem Versand beim Transportunternehmen fragen.
- **Anderer Akku:** „Akkukapazität“ auf der Service-Seite auf 0 stellen und speichern, bis der neue einmal voll war. Der alte Ladezustand gilt sonst weiter.

## 6. Störungen

| Beobachtung | Was tun |
|---|---|
| Nur der Rechner ist aus | Roboter aus- und einschalten; die Sicherung des Rechners setzt sich nur so zurück |
| **LED-Streifen dunkel, aber der Roboter läuft** | **Stopp-Taster drücken,** ausschalten: Das Warnlicht fehlt. Streifen und Kabel prüfen; ein Kurzschluss dort schaltet nur den Streifen ab |
| Der Roboter legt mitten im Auftrag die Arme ab, der Streifen wird rot | Die Robotersoftware ist ausgefallen. Einen Moment warten, sie startet von selbst neu; bleibt der Streifen rot, aus- und wieder einschalten. Danach einen neuen Auftrag geben |
| Räder und Lift stehen, die Arme legen sich ab | Überlast oder Schluss im Kabel der Räder oder des Lifts. Ausschalten, Kabel an `J7` und `J8` prüfen, erst dann „Fehler quittieren“ |
| Rot blinkend, „Akku trennen“ | Akku sofort trennen, nicht wieder einschalten ([WARTUNG.md](WARTUNG.md), Abschnitt 3) |
| Geruch, Rauch, Funken | Stopp-Taster, Akku trennen, Abstand |
| Roboter schaltet sich von selbst ein | Akku trennen; Tasterleitung prüfen |
