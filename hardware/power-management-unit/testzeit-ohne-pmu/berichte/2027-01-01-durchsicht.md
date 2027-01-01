# Durchsicht der Verdrahtung für die Testzeit, 2027-01-01

Ein zweiter KI-Prüfer hat Schaltung, Programm und Anleitung ohne Vorwissen geprüft und die Schaltung aus dem Klemmenplan neu aufgebaut. Das ersetzt keine Fachperson. Ergebnis: Die Grundschaltung stimmt. In 504 Kombinationen aus Akkuspannung und Schaltschwellen wirkte der Not-Halt immer, und nach dem Lösen startete nichts von selbst. Dazu kamen 15 Punkte:

| Nr. | Punkt | Umsetzung |
|---|---|---|
| 1 | Der Not-Halt in der Hand ist gegen Berührungen schwächer geschützt als der am Kasten | eigener Schlauch auch für die Drähte 2 und 8; mittlere Ader an Minus, 2 und 8 gegenüber; PUR- oder Gummikabel; das Programm meldet diese Fälle |
| 2 | Löst sich der Halter mit den Kontakten vom roten Kopf, hält der Taster nichts mehr an | je ein selbstüberwachender Kontakt (`S0.1`, `S3.1`); Prüfung B, Schritt 6 |
| 3 | Der Not-Halt-Versuch in den Runbooks setzte voraus, dass der Strom beim Lösen zurückkommt | beide Runbooks berichtigt: erst die grünen Taster machen den Versuch aussagekräftig |
| 4 | „Räder aus“ sperrt „Räder ein“ nicht | steht jetzt in Abschnitt 1. Ein echter Vorrang bräuchte zwei Adern mehr im Handkabel |
| 5 | Ein Automat, der bei geschlossenem Schütz eingelegt wird, schaltet ohne Vorladung | Regel in Abschnitt 1, Reihenfolge in Abschnitt 9 |
| 6 | Bei leerem Akku geht der Rechner zuerst aus (28 V), der Akku trennt erst bei 27,5 V | Abschnitt 2 und Runbook berichtigt |
| 7 | Blanke Bolzen dicht neben Draht 9 | Isolierkappen und vollisolierte Stecker, Regel 3 |
| 8 | Die Räder laufen nach, weil der Lift-Wandler sie kurz mitversorgt | gerechnet höchstens 0,4 s; Runbooks sagen „spätestens nach einer halben Sekunde“ |
| 9 | Eine lose Brücke an der gemeinsamen Minusklemme ließ Schütz 2 zu früh anziehen | zwei getrennte Klemmen 0a und 0b mit eigenem Draht |
| 10 | Eine kurzgeschlossene Diode `D1` oder `D2` fällt im Betrieb nicht auf | Diodentest gehört zur monatlichen Prüfung |
| 11 | Ringkabelschuhe M4 und M10 und Isolierkappen fehlten; der SmartShunt führt immer 42 V in den Kasten | Einkaufsliste und Regel 1 |
| 12 | Sollwerte ohne Toleranz; Relais nach dem Diodentest nicht wieder eingesteckt; Kurzschlussprobe mit 1 A irreführend | Bereiche statt Einzelwerten, Satz ergänzt, 3 A |
| 13 | Hauptschalter kurz aus und wieder ein schließt ohne Vorladung | Zeile „Ausschalten“ mit fünf Sekunden Wartezeit |
| 14 | Zu starke Sätze, Fehler nur mit mittleren Werten gerechnet | jeder Fehler mit neun Sätzen aus Spannung und Schwellen; Sätze angepasst |
| 15 | Die Kondensatoren am Eingang der Victron-Wandler sind nicht gemessen | vor dem Kauf messen, Abschnitt 3 |

Während der Durchsicht kam die Entladung mit `R7` und `R8` dazu; sie ist mitgeprüft. Die Umsetzung der 15 Punkte hat der Prüfer nicht noch einmal gesehen. Dafür liefen `schaltung_pruefen.py` und `zeichnen.py --pruefen` ohne Fehler.
