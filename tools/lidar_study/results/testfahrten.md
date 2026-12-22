# Virtuelle Testfahrten

Stand 22.12.2026. Ein virtueller Roboter fährt auf Hindernisse zu, und der Schutz durch den L2 muss ihn anhalten. Treiber, Filter, Haltezonen und Haltespeicher sind der echte Code aus [`src/homemy_l2`](../../../src/homemy_l2/README.md). Sensor und Antrieb sind nachgebildet. Am echten Roboter ist nichts davon geprüft.

Alle Tabellen: kleinster Abstand in cm zwischen Roboter und Hindernis. Je Feld drei Fahrten, bei der schnelleren Kopfdrehzahl zwei. In einer davon kommt der Fahrbefehl nach dem Halt 12 s weiter, damit auch die Selbstfreigabe geprüft ist. Gerechnet nach der unabhängigen Prüfung des Codes, das Podest nach der letzten Änderung an der Bodensuche noch einmal.

| Zeichen | Bedeutung |
| --- | --- |
| X | Berührung |
| ! | weniger als 2 cm |
| - | kein Halt nötig, das Hindernis steht außer Reichweite |
| S | gar nicht erst losgefahren |

## Geradeaus

Angenommen: Bremse 0,5 m/s², Reaktion 0,1 s, 1 cm Messrauschen. Kopfdrehzahl 4,36/s wie in der Aufzeichnung eines echten L2. **312 Fahrten, keine Berührung, mindestens 2,5 cm.**

Ohne Last, beide Arme hängen:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 6.6 | 9.0 | 12.7 | 18.8 |
| Tisch 0,75 m | 11.8 | 14.0 | 18.4 | 22.8 |
| Küchenzeile 0,92 m | 9.8 | 11.4 | 14.9 | 19.7 |
| Stuhl | 3.3 | 6.0 | 8.9 | 14.6 |
| Regalbrett 1,00 m | 7.6 | 10.8 | 13.0 | 18.1 |
| schmales Brett vor dem L2 | 8.0 | 9.5 | 12.3 | 14.2 |
| Hängeschrank ab 1,20 m | 12.2 | 14.2 | 18.4 | 23.4 |
| offene Schublade | 11.8 | 14.0 | 18.4 | 23.8 |
| Schuh | 3.0 | 5.2 | 8.9 | 12.3 |
| Würfel 5 cm | 2.5 | 3.7 | 8.2 | 12.1 |
| Stuhlbein mittig | 3.0 | 5.2 | 8.9 | 12.3 |
| Stuhlbein am Rand | 4.1 | 5.8 | 7.8 | 14.1 |
| Podest 4 cm | 3.0 | 5.2 | 8.9 | 14.6 |

Mit einer 30-cm-Flasche in der rechten Hand, beide Arme in „Tragen“:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 11.4 | 11.9 | 14.8 | 16.2 |
| Tisch 0,75 m | 10.7 | 11.1 | 11.8 | 15.2 |
| Küchenzeile 0,92 m | 11.2 | 11.9 | 11.8 | 13.7 |
| Stuhl | 3.8 | 6.5 | 9.4 | 16.3 |
| Regalbrett 1,00 m | 10.9 | 11.4 | 13.5 | 13.7 |
| schmales Brett vor dem L2 | 8.0 | 10.0 | 12.1 | 16.5 |
| Hängeschrank ab 1,20 m | 11.6 | 15.4 | 18.2 | 24.1 |
| offene Schublade | 10.7 | 11.2 | 11.8 | 15.2 |
| Schuh | 3.1 | 5.7 | 7.9 | 12.3 |
| Würfel 5 cm | 2.8 | 5.7 | 7.9 | 12.3 |
| Stuhlbein mittig | 3.3 | 6.5 | 9.4 | 14.6 |
| Stuhlbein am Rand | 4.2 | 6.3 | 9.8 | 14.1 |
| Podest 4 cm | 3.1 | 5.7 | 9.4 | 14.6 |

Mit 5,55 Kopfdrehungen je Sekunde, wie Unitree angibt: 208 Fahrten, keine Berührung, mindestens 2,5 cm.

## Schlechtere Bremse

Der Stuhl trifft den Sockel, der Tisch die Flasche.

Stuhl, ohne Last:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| 0.5 m/s², 0.1 s | 3.3 | 6.0 | 8.9 | 14.6 |
| 0.5 m/s², 0.25 s | 2.8 | 3.7 | 4.4 | 7.1 |
| 0.35 m/s², 0.1 s | 3.2 | 5.0 | 5.1 | 3.9 |
| 0.35 m/s², 0.25 s | 2.7 | 2.8 | 0.6 ! | -0.5 X |
| 0.25 m/s², 0.1 s | 3.0 | 3.7 | -0.1 X | -0.6 X |
| 0.25 m/s², 0.25 s | 2.5 | 1.5 ! | -0.5 X | -1.3 X |
| 0.15 m/s², 0.1 s | 2.7 | 0.7 ! | -0.8 X | -1.1 X |
| 0.15 m/s², 0.25 s | 2.2 | -0.3 X | -0.8 X | -1.3 X |

Tisch 0,75 m, Flasche rechts:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| 0.5 m/s², 0.1 s | 10.7 | 11.1 | 11.8 | 15.2 |
| 0.5 m/s², 0.25 s | 10.2 | 8.9 | 8.8 | 7.7 |
| 0.35 m/s², 0.1 s | 10.6 | 10.2 | 8.0 | 4.5 |
| 0.35 m/s², 0.25 s | 10.1 | 7.9 | 5.0 | -0.6 X |
| 0.25 m/s², 0.1 s | 10.4 | 8.9 | 2.8 | -1.0 X |
| 0.25 m/s², 0.25 s | 9.9 | 6.6 | -0.1 X | -1.3 X |
| 0.15 m/s², 0.1 s | 10.1 | 5.9 | -0.9 X | -1.4 X |
| 0.15 m/s², 0.25 s | 9.6 | 3.6 | -0.8 X | -1.6 X |

Daraus folgen die Höchstgeschwindigkeiten in Stufe D4 der [Inbetriebnahme](../../../hardware/l2-mount/INBETRIEBNAHME.md).

## Drehen auf der Stelle

Hindernis neben dem Roboter, Abstand von der Robotermitte. 288 Fahrten, keine Berührung.

Ohne Last:

| | 0.2 rad/s | 0.3 rad/s | 0.4 rad/s | 0.6 rad/s |
| --- | --- | --- | --- | --- |
| Pfosten 0.4 m | 7.2 | 7.2 | 7.2 | 6.5 |
| Pfosten 0.5 m | 16.2 - | 16.2 - | 16.2 | 16.2 - |
| Tischkante 0.4 m | 11.5 | 11.5 | S | S |
| Tischkante 0.5 m | 21.5 - | 21.5 - | 21.5 - | 21.5 - |
| Regalbrett 0.4 m | 9.6 | 9.6 | S | S |
| Regalbrett 0.5 m | 19.1 - | 19.1 - | 19.1 - | 19.1 - |

Mit Flasche rechts, beide Arme in „Tragen“:

| | 0.2 rad/s | 0.3 rad/s | 0.4 rad/s | 0.6 rad/s |
| --- | --- | --- | --- | --- |
| Pfosten 0.4 m | 6.5 | 6.2 | 4.7 | S |
| Pfosten 0.5 m | 9.8 | 9.1 | 9.5 | S |
| Tischkante 0.4 m | S | S | S | S |
| Tischkante 0.5 m | 9.7 | 9.2 | 10.0 | S |
| Regalbrett 0.4 m | 9.6 | 9.6 | S | S |
| Regalbrett 0.5 m | 11.1 - | 10.1 - | 10.6 - | S |

## Herankriechen an den Tisch

Der Schutz lässt den Roboter bis 0,25 bis 0,26 m an die Tischkante (Schulter bis Kante). Zum Greifen gebraucht werden 0,25 bis 0,30 m.

## Was die Fahrten gefunden haben

Alles davon ist behoben:

| Fehler | Folge vorher |
| --- | --- |
| Dünne Dinge fehlen in vielen Messungen, ein Stuhlbein in jeder zweiten | Stuhlbein und 5-cm-Würfel berührt |
| Ein 4 cm hohes Podest galt als Boden | Podest berührt |
| Der Halt vor Arm und Flasche rechnete das Alter der Messung zu knapp | Pfosten beim Drehen berührt |
| Was Turm und Arm neben dem Roboter verdecken, galt als frei | Pfosten beim Drehen berührt |
| Der Filter blendet aus, was näher als 5 cm am Arm ist, danach galt der Weg als frei | Selbstfreigabe direkt vor einem Hindernis möglich, bei schwacher Bremse |
| Nav2s Kollisionswächter verstummt 2 s nach einem Halt | keine Selbstfreigabe nach längeren Halten |
| Dasselbe direkt vor dem L2 (gefunden von der unabhängigen Prüfung) | der Roboter kroch nach jedem Halt knapp 3 cm weiter auf ein schmales Brett zu |
| Direkt vor einem Podest eingeschaltet, galt es als Boden | nur noch 1,3 cm Abstand |

## Grenzen

- Einfache Körper statt der genauen STEP-Form, ebener Boden, kein Schlupf, keine Menschen, die sich bewegen.
- Glas, Spiegel und schwarze Flächen fehlen. Das misst Stufe D2.
- Der nachgebildete Kollisionswächter hielt im Vergleich höchstens 2,3 cm neben dem echten von Nav2 (bis 0,3 m/s geprüft).
- Nach einem Halt aus 0,05 m/s braucht der Roboter in zwei von drei Fahrten eine Person, aus 0,15 m/s in vier von zehn, aus 0,30 m/s in jeder dreizehnten, aus 0,50 m/s nie. Bei langsamer Fahrt hält er so nah, dass der Filter das Hindernis fast schon ausblendet. Ob sich das verringern lässt, hängt am echten Messrauschen (Stufe D2).

Wiederholen: `python testfahrten.py alles <arm.urdf>`, siehe [README](../README.md).
