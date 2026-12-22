# Virtuelle Testfahrten

Stand 22.12.2026. Ein virtueller Roboter fährt auf Hindernisse zu, und der Schutz durch den L2 muss ihn anhalten. Danach soll er sich selbst helfen. Treiber, Filter, Tempo-Regler, Haltezonen und Haltespeicher sind der echte Code aus [`src/homemy_l2`](../../../src/homemy_l2/PROTECTION.md). Sensor und Antrieb sind nachgebildet. **Am echten Roboter ist nichts davon geprüft.**

Angenommen: Bremse 0,5 m/s², Reaktion 0,1 s, 1 cm Messrauschen, Kopfdrehzahl 4,36/s wie in der Aufzeichnung eines echten L2.

## Überblick

| Reihe | Fahrten | Berührungen | kleinster Abstand | Person nötig |
| --- | --- | --- | --- | --- |
| Geradeaus auf 13 Hindernisse, mit Regler | 312 | 0 | 2.5 cm | 0 |
| Drehen neben Hindernissen, mit Regler | 288 | 0 | 5.6 cm | 0 |
| Störungen, mit Regler | 48 | 0 | 12.8 cm | 0 |
| Türen, mit Regler | 36 | 0 | 4.0 cm | 0 |
| Geradeaus, nur der harte Halt | 312 | 0 | 2.5 cm | 0 |
| Geradeaus, nur der harte Halt, Kopf 5,55/s | 208 | 0 | 2.5 cm | 0 |
| Drehen, nur der harte Halt | 288 | 0 | 4.7 cm | 32 |

Zwei Stufen werden getrennt geprüft: der Regler, der vorausschauend langsamer wird, und der harte Halt dahinter, der auch allein genügen muss.

In den Tabellen unten steht der kleinste Abstand in cm aus drei Fahrten. In einer davon geht der Fahrbefehl nach dem Halt 12 s weiter, damit Selbstfreigabe und Zurücksetzen mitgeprüft sind. X Berührung, ! unter 2 cm, - kein Halt nötig, S gar nicht erst losgefahren, P braucht eine Person.

## Störungen

Der Fahrbefehl geht einfach weiter. Zeit vom Ende der Störung, bis der Roboter wieder fährt:

| | ohne Last | Flasche rechts | Person nötig |
| --- | --- | --- | --- |
| Person bleibt 3 s im Weg stehen | 2.9 bis 2.9 s | 2.8 bis 2.9 s | nein |
| Netzwerkkabel 2 s ab | 3.4 bis 3.4 s | 3.4 bis 3.4 s | nein |
| L2 sendet 10 s keine Punkte | 3.4 bis 3.4 s | 3.4 bis 3.4 s | nein |
| L2 startet neu, 40 s | 3.4 bis 3.4 s | 3.4 bis 3.4 s | nein |
| Hindernismeldung fehlt 2 s | 2.8 bis 2.8 s | 2.8 bis 2.8 s | nein |
| Armstellung fehlt 2 s | 2.8 bis 2.8 s | 2.8 bis 2.8 s | nein |
| Kollisionswächter stumm 2 s | 2.8 bis 2.8 s | 2.8 bis 2.8 s | nein |
| Wackelkontakt, 5 Mal kurz | 5.9 bis 5.9 s | 5.9 bis 5.9 s | nein |

`test_healing.py` beendet außerdem im laufenden System jedes Programm einmal hart. Der Roboter fährt danach von selbst weiter, gemessen nach 2 bis 16 s. Kommen Abstürze kurz hintereinander, wartet er absichtlich länger.

## Türen

2 m geradeaus mit gewünschten 0,3 m/s, Versatz: so weit steht der Roboter neben der Mitte. In Klammern der kleinste Abstand.

| Breite, Versatz | ohne Last | Flasche rechts |
| --- | --- | --- |
| 0.90 m, 0 cm | 7 s (14 cm) | 7 s (12 cm) |
| 0.80 m, 0 cm | 7 s (9 cm) | 7 s (7 cm) |
| 0.80 m, 3 cm | 12 s (6 cm) | 12 s (4 cm) |
| 0.76 m, 0 cm | 9 s (7 cm) | 9 s (5 cm) |
| 0.74 m, 0 cm | 12 s (6 cm) | 2 von 3 |
| 0.70 m, 0 cm | 0 von 3 | 0 von 3 |

Der Roboter ist mit hängenden Armen 62 cm breit. Durch 70 cm passt er nicht mit dem nötigen Rand.

## Geradeaus, mit Regler

Ohne Last, beide Arme hängen:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 6.6 | 11.0 | 11.6 | 10.5 |
| Tisch 0,75 m | 10.5 | 16.2 | 16.3 | 15.4 |
| Küchenzeile 0,92 m | 9.8 | 13.8 | 14.5 | 14.2 |
| Stuhl | 3.3 | 8.5 | 7.4 | 7.8 |
| Regalbrett 1,00 m | 7.6 | 12.0 | 12.6 | 12.6 |
| schmales Brett vor dem L2 | 8.0 | 11.9 | 11.2 | 12.2 |
| Hängeschrank ab 1,20 m | 12.2 | 16.7 | 15.8 | 16.2 |
| offene Schublade | 11.3 | 16.5 | 16.6 | 16.0 |
| Schuh | 3.0 | 7.2 | 7.9 | 7.8 |
| Würfel 5 cm | 2.5 | 5.1 | 5.4 | 5.1 |
| Stuhlbein mittig | 3.0 | 8.0 | 8.2 | 8.4 |
| Stuhlbein am Rand | 4.1 | 7.8 | 8.3 | 8.8 |
| Podest 4 cm | 3.0 | 6.9 | 5.9 | 7.0 |

Mit einer 30-cm-Flasche in der rechten Hand, beide Arme in „Tragen“:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 11.2 | 12.5 | 14.5 | 15.6 |
| Tisch 0,75 m | 10.7 | 12.4 | 11.7 | 14.1 |
| Küchenzeile 0,92 m | 11.2 | 12.8 | 11.9 | 14.2 |
| Stuhl | 3.8 | 8.6 | 7.8 | 8.0 |
| Regalbrett 1,00 m | 10.4 | 13.0 | 13.1 | 13.9 |
| schmales Brett vor dem L2 | 8.0 | 12.3 | 12.2 | 13.0 |
| Hängeschrank ab 1,20 m | 11.3 | 16.6 | 16.6 | 15.8 |
| offene Schublade | 10.7 | 12.6 | 12.8 | 14.2 |
| Schuh | 3.1 | 7.5 | 8.2 | 7.2 |
| Würfel 5 cm | 2.8 | 6.4 | 5.7 | 5.4 |
| Stuhlbein mittig | 3.3 | 8.5 | 8.3 | 7.5 |
| Stuhlbein am Rand | 4.1 | 8.6 | 8.7 | 8.8 |
| Podest 4 cm | 3.1 | 6.8 | 7.2 | 7.1 |

## Schlechtere Bremse, nur der harte Halt

Der Stuhl trifft den Sockel, der Tisch die Flasche. Daraus folgen die Höchstgeschwindigkeiten in Stufe D4 der [Inbetriebnahme](../../../hardware/l2-mount/INBETRIEBNAHME.md).

Stuhl, ohne Last:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| 0.5 m/s², 0.1 s | 3.3 | 6.0 | 8.9 | 14.6 |
| 0.5 m/s², 0.25 s | 2.8 | 3.7 | 4.4 | 7.1 |
| 0.35 m/s², 0.1 s | 3.2 | 5.0 | 5.1 | 3.9 |
| 0.35 m/s², 0.25 s | 2.7 | 2.8 | 0.6 ! | -0.5 X |
| 0.25 m/s², 0.1 s | 3.0 | 3.7 | -0.1 X | -0.6 X |
| 0.25 m/s², 0.25 s | 2.5 | 0.6 ! | -0.5 X | -1.3 X |
| 0.15 m/s², 0.1 s | 2.7 | -0.0 X | -0.8 X | -1.1 X |
| 0.15 m/s², 0.25 s | 2.2 | -0.3 X | -0.8 X | -1.3 X |

Tisch 0,75 m, Flasche rechts:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| 0.5 m/s², 0.1 s | 10.7 | 11.1 | 11.8 | 15.2 |
| 0.5 m/s², 0.25 s | 9.9 | 8.9 | 7.3 | 7.7 |
| 0.35 m/s², 0.1 s | 10.6 | 10.2 | 8.0 | 4.5 |
| 0.35 m/s², 0.25 s | 9.8 | 7.4 | 3.5 | -0.6 X |
| 0.25 m/s², 0.1 s | 10.4 | 8.6 | 2.8 | -1.0 X |
| 0.25 m/s², 0.25 s | 9.7 | 6.2 | -0.5 X | -1.3 X |
| 0.15 m/s², 0.1 s | 10.1 | 5.9 | -0.9 X | -1.4 X |
| 0.15 m/s², 0.25 s | 9.4 | 3.6 | -1.0 X | -1.6 X |

## Drehen auf der Stelle, mit Regler

Hindernis neben dem Roboter, Abstand von der Robotermitte. Zu schnelle Drehungen macht der Regler langsamer.

Ohne Last:

| | 0.2 rad/s | 0.3 rad/s | 0.4 rad/s | 0.6 rad/s |
| --- | --- | --- | --- | --- |
| Pfosten 0.4 m | 7.2 | 7.2 | 7.2 | 6.5 |
| Pfosten 0.5 m | 16.2 - | 16.2 - | 16.2 | 16.2 - |
| Tischkante 0.4 m | 11.5 | 11.5 | 11.5 | 11.5 |
| Tischkante 0.5 m | 21.5 - | 21.5 - | 21.5 - | 21.5 - |
| Regalbrett 0.4 m | 9.6 | 9.6 | 9.6 | 9.6 |
| Regalbrett 0.5 m | 19.1 - | 19.1 - | 19.1 - | 19.1 - |

Mit Flasche rechts, beide Arme in „Tragen“:

| | 0.2 rad/s | 0.3 rad/s | 0.4 rad/s | 0.6 rad/s |
| --- | --- | --- | --- | --- |
| Pfosten 0.4 m | 6.0 | 5.6 | 5.8 | 5.8 |
| Pfosten 0.5 m | 9.9 | 8.5 | 5.6 | 5.6 - |
| Tischkante 0.4 m | S | S | S | S |
| Tischkante 0.5 m | 9.7 | 8.5 | 8.8 | 8.8 |
| Regalbrett 0.4 m | 9.6 | 9.6 | 9.6 | 9.6 |
| Regalbrett 0.5 m | 9.9 - | 9.4 - | 9.5 - | 9.5 - |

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
| Der Filter blendet aus, was sehr nah ist, danach galt der Weg als frei | Selbstfreigabe direkt vor einem Hindernis möglich |
| Nav2s Kollisionswächter verstummt 2 s nach einem Halt | keine Selbstfreigabe nach längeren Halten |
| Der seitliche Rand war bei jedem Tempo gleich | Halt vor einer 80-cm-Tür bei 3 cm Versatz |
| Der gemeinsame Speicher von Fast DDS klemmt, wenn ein Programm hart endet | keine Heilung nach einem Absturz |

## Grenzen

- Einfache Körper statt der genauen STEP-Form, ebener Boden, kein Schlupf. Menschen treten nur vor den Roboter, nicht hinter ihn.
- Glas, Spiegel und schwarze Flächen fehlen. Das misst Stufe D2.
- Der nachgebildete Kollisionswächter hielt im Vergleich höchstens 2,3 cm neben dem echten von Nav2 (bis 0,3 m/s geprüft).

Wiederholen: `python testfahrten.py alles <arm.urdf>`, für den harten Halt allein mit `--ohne-regler`, mit dem gemessenen Rauschen des echten L2 mit `--rauschen 0.007`, siehe [README](../README.md).
