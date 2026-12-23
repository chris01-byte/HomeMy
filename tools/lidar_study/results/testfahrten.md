# Virtuelle Testfahrten

Stand 23.12.2026. Ein virtueller Roboter fährt auf Hindernisse zu, und der Schutz durch den L2 muss ihn anhalten. Danach soll er sich selbst helfen. Treiber, Filter, Tempo-Regler, Haltezonen und Haltespeicher sind der echte Code aus [`src/homemy_l2`](../../../src/homemy_l2/PROTECTION.md). Sensor und Antrieb sind nachgebildet. **Am echten Roboter ist nichts davon geprüft.**

Angenommen: Bremse 0,5 m/s², Reaktion 0,1 s, 1 cm Messrauschen, Kopfdrehzahl 4,36/s wie in der Aufzeichnung eines echten L2.

## Überblick

| Reihe | Fahrten | Berührungen | kleinster Abstand | Person nötig |
| --- | --- | --- | --- | --- |
| Geradeaus auf 13 Hindernisse, mit Regler | 208 | 0 | 1.8 cm | 0 |
| Drehen neben Hindernissen, mit Regler | 192 | 0 | 3.6 cm | 0 |
| Störungen, mit Regler | 32 | 0 | 10.4 cm | 0 |
| Türen, mit Regler | 24 | 0 | 3.9 cm | 0 |
| Geradeaus, nur der harte Halt | 208 | 0 | 1.8 cm | 0 |
| Geradeaus, nur der harte Halt, Kopf 5,55/s | 104 | 0 | 1.8 cm | 0 |
| Drehen, nur der harte Halt | 192 | 0 | 4.7 cm | 16 |
| **Mit 2 cm Rauschen:** geradeaus, mit Regler | 208 | 0 | 3.3 cm | 0 |
| Drehen, mit Regler | 192 | 0 | 5.6 cm | 0 |
| Störungen, mit Regler | 32 | 0 | 9.7 cm | 0 |
| Türen, mit Regler | 24 | 0 | 4.0 cm | 1 |
| Geradeaus, nur der harte Halt | 208 | 0 | 3.3 cm | 0 |

2 cm sind die größte Ungenauigkeit, die Unitree für den L2 angibt. Der Filter misst das Rauschen selbst und stellt sich darauf ein.

Zwei Stufen werden getrennt geprüft: der Regler, der vorausschauend langsamer wird, und der harte Halt dahinter, der auch allein genügen muss.

In den Tabellen unten steht der kleinste Abstand in cm aus zwei bis vier Fahrten, wo nichts anderes steht bei 1 cm Rauschen. In einer davon geht der Fahrbefehl nach dem Halt 12 s weiter, damit Selbstfreigabe und Zurücksetzen mitgeprüft sind. X Berührung, ! unter 2 cm, - kein Halt nötig, S gar nicht erst losgefahren, P braucht eine Person.

## Störungen

Der Fahrbefehl geht einfach weiter. Zeit vom Ende der Störung, bis der Roboter wieder fährt:

| | ohne Last | Flasche rechts | Person nötig |
| --- | --- | --- | --- |
| Person bleibt 3 s im Weg stehen | 2.9 bis 2.9 s | 2.8 bis 5.5 s | nein |
| Netzwerkkabel 2 s ab | 3.4 bis 3.4 s | 3.4 bis 3.4 s | nein |
| L2 sendet 10 s keine Punkte | 3.4 bis 3.4 s | 3.4 bis 3.4 s | nein |
| L2 startet neu, 40 s | 3.4 bis 3.4 s | 3.4 bis 3.4 s | nein |
| Hindernismeldung fehlt 2 s | 2.8 bis 2.8 s | 2.8 bis 2.8 s | nein |
| Armstellung fehlt 2 s | 2.8 bis 2.8 s | 2.8 bis 2.8 s | nein |
| Kollisionswächter stumm 2 s | 2.8 bis 2.8 s | 2.8 bis 2.8 s | nein |
| Wackelkontakt, 5 Mal kurz | 5.9 bis 5.9 s | 5.9 bis 5.9 s | nein |

`test_healing.py` beendet außerdem im laufenden System jedes Programm einmal hart. Der Roboter fährt danach von selbst weiter, gemessen nach 4 bis 16 s.

## Türen

2 m geradeaus mit gewünschten 0,3 m/s, Versatz: so weit steht der Roboter neben der Mitte. In Klammern der kleinste Abstand.

| Breite, Versatz | ohne Last | Flasche rechts |
| --- | --- | --- |
| 0.90 m, 0 cm | 7 s (14 cm) | 7 s (12 cm) |
| 0.80 m, 0 cm | 7 s (9 cm) | 7 s (7 cm) |
| 0.80 m, 3 cm | 7 s (6 cm) | 7 s (4 cm) |
| 0.76 m, 0 cm | 7 s (7 cm) | 7 s (5 cm) |
| 0.74 m, 0 cm | 7 s (6 cm) | 7 s (4 cm) |
| 0.70 m, 0 cm | 9 s (4 cm) | 0 von 2 |

Mit 2 cm Rauschen:

| Breite, Versatz | ohne Last | Flasche rechts |
| --- | --- | --- |
| 0.90 m, 0 cm | 7 s (14 cm) | 7 s (12 cm) |
| 0.80 m, 0 cm | 7 s (9 cm) | 7 s (7 cm) |
| 0.80 m, 3 cm | 16 s (6 cm) | 15 s (4 cm) |
| 0.76 m, 0 cm | 7 s (7 cm) | 7 s (5 cm) |
| 0.74 m, 0 cm | 0 von 2 | 0 von 2 |
| 0.70 m, 0 cm | 0 von 2 | 0 von 2 |

Der Roboter ist mit hängenden Armen 62 cm breit. Durch 70 cm kommt er nur ohne Last und mit wenig Rauschen, mit 2 cm Rauschen braucht er 76 cm.

## Geradeaus, mit Regler

Ohne Last, beide Arme hängen:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 4.0 | 8.2 | 9.9 | 9.0 |
| Tisch 0,75 m | 9.0 | 13.8 | 13.9 | 14.0 |
| Küchenzeile 0,92 m | 7.2 | 11.2 | 12.3 | 11.8 |
| Stuhl | 3.8 | 8.4 | 8.2 | 9.2 |
| Regalbrett 1,00 m | 5.1 | 9.8 | 11.1 | 11.1 |
| schmales Brett vor dem L2 | 5.9 | 10.3 | 11.0 | 11.1 |
| Hängeschrank ab 1,20 m | 11.8 | 15.4 | 16.6 | 16.6 |
| offene Schublade | 10.5 | 14.5 | 15.7 | 14.9 |
| Schuh | 2.5 | 7.6 | 6.6 | 6.0 |
| Würfel 5 cm | 1.8 ! | 6.4 | 5.7 | 5.9 |
| Stuhlbein mittig | 4.0 | 8.0 | 8.9 | 9.4 |
| Stuhlbein am Rand | 3.9 | 7.7 | 8.7 | 8.1 |
| Podest 4 cm | 2.5 | 6.5 | 5.2 | 5.7 |

Mit einer 30-cm-Flasche in der rechten Hand, beide Arme in „Tragen“:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 9.7 | 11.4 | 12.9 | 16.0 |
| Tisch 0,75 m | 9.2 | 10.9 | 10.2 | 11.3 |
| Küchenzeile 0,92 m | 9.7 | 11.3 | 10.3 | 13.0 |
| Stuhl | 3.8 | 8.8 | 9.3 | 8.1 |
| Regalbrett 1,00 m | 10.0 | 11.4 | 11.7 | 13.8 |
| schmales Brett vor dem L2 | 5.9 | 10.7 | 11.2 | 11.5 |
| Hängeschrank ab 1,20 m | 11.8 | 16.1 | 16.5 | 16.5 |
| offene Schublade | 9.5 | 10.2 | 10.5 | 10.7 |
| Schuh | 2.8 | 8.1 | 6.3 | 7.6 |
| Würfel 5 cm | 1.8 ! | 6.1 | 5.8 | 5.3 |
| Stuhlbein mittig | 3.8 | 8.8 | 8.6 | 9.4 |
| Stuhlbein am Rand | 4.0 | 8.5 | 9.2 | 9.0 |
| Podest 4 cm | 1.8 ! | 5.1 | 4.7 | 5.2 |

Mit 2 cm Rauschen, ohne Last:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 4.8 | 10.2 | 10.2 | 9.3 |
| Tisch 0,75 m | 9.6 | 14.6 | 15.9 | 14.7 |
| Küchenzeile 0,92 m | 7.7 | 13.0 | 12.7 | 14.5 |
| Stuhl | 3.8 | 9.1 | 9.0 | 9.3 |
| Regalbrett 1,00 m | 5.6 | 11.7 | 11.8 | 11.9 |
| schmales Brett vor dem L2 | 5.9 | 11.8 | 10.6 | 12.0 |
| Hängeschrank ab 1,20 m | 11.8 | 15.4 | 16.8 | 15.9 |
| offene Schublade | 10.3 | 14.6 | 15.9 | 15.2 |
| Schuh | 4.8 | 9.0 | 8.7 | 9.1 |
| Würfel 5 cm | 3.3 | 7.4 | 8.1 | 8.3 |
| Stuhlbein mittig | 4.0 | 9.1 | 9.2 | 9.5 |
| Stuhlbein am Rand | 4.5 | 8.1 | 8.7 | 9.7 |
| Podest 4 cm | 5.1 | 9.1 | 9.3 | 9.3 |

## Schlechtere Bremse, nur der harte Halt

Der Stuhl trifft den Sockel, der Tisch die Flasche. Daraus folgen die Höchstgeschwindigkeiten in Stufe D4 der [Inbetriebnahme](../../../hardware/l2-mount/INBETRIEBNAHME.md).

Stuhl, ohne Last:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| 0.5 m/s², 0.1 s | 3.8 | 6.2 | 9.2 | 13.1 |
| 0.5 m/s², 0.25 s | 3.0 | 2.8 | 4.7 | 7.3 |
| 0.35 m/s², 0.1 s | 3.7 | 4.8 | 5.3 | 2.4 |
| 0.35 m/s², 0.25 s | 2.7 | 1.8 ! | 0.8 ! | -0.1 X |
| 0.25 m/s², 0.1 s | 3.3 | 2.8 | 0.2 ! | -1.1 X |
| 0.25 m/s², 0.25 s | 2.5 | 1.1 ! | -0.5 X | -1.1 X |
| 0.15 m/s², 0.1 s | 3.0 | 0.1 ! | -0.2 X | -0.8 X |
| 0.15 m/s², 0.25 s | 2.3 | -0.0 X | -0.8 X | -0.9 X |

Tisch 0,75 m, Flasche rechts:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| 0.5 m/s², 0.1 s | 9.2 | 9.9 | 11.3 | 11.2 |
| 0.5 m/s², 0.25 s | 8.4 | 7.6 | 6.8 | 3.7 |
| 0.35 m/s², 0.1 s | 9.1 | 8.9 | 7.5 | 0.5 ! |
| 0.35 m/s², 0.25 s | 8.3 | 6.2 | 3.0 | -1.1 X |
| 0.25 m/s², 0.1 s | 8.9 | 7.6 | 2.3 | -1.2 X |
| 0.25 m/s², 0.25 s | 8.2 | 5.2 | -0.3 X | -1.7 X |
| 0.15 m/s², 0.1 s | 8.6 | 4.6 | -0.6 X | -0.8 X |
| 0.15 m/s², 0.25 s | 7.9 | 2.4 | -0.7 X | -1.2 X |

## Drehen auf der Stelle, mit Regler

Hindernis neben dem Roboter, Abstand von der Robotermitte. Zu schnelle Drehungen macht der Regler langsamer.

Nur mit dem harten Halt brauchte der Roboter in 16 Fahrten eine Person, immer in derselben Aufstellung: Er wird mit der Flasche 7 cm neben eine Tischkante gestellt. Weil er nicht dorthin gefahren ist, kennt er keinen Rückweg. Er fährt gar nicht erst los.

Ohne Last:

| | 0.2 rad/s | 0.3 rad/s | 0.4 rad/s | 0.6 rad/s |
| --- | --- | --- | --- | --- |
| Pfosten 0.4 m | 6.9 | 7.1 | 6.5 | 6.5 |
| Pfosten 0.5 m | 16.2 - | 16.2 - | 16.2 - | 16.2 - |
| Tischkante 0.4 m | 11.5 | 11.5 | 11.5 | 11.5 |
| Tischkante 0.5 m | 21.5 - | 21.5 - | 21.5 - | 21.5 - |
| Regalbrett 0.4 m | 9.6 - | 9.6 | 9.6 | 9.6 |
| Regalbrett 0.5 m | 19.1 - | 19.1 - | 19.1 - | 19.1 - |

Mit Flasche rechts, beide Arme in „Tragen“:

| | 0.2 rad/s | 0.3 rad/s | 0.4 rad/s | 0.6 rad/s |
| --- | --- | --- | --- | --- |
| Pfosten 0.4 m | 6.2 | 6.0 | 6.0 | 6.0 |
| Pfosten 0.5 m | 6.2 | 3.6 - | 3.6 - | 4.4 - |
| Tischkante 0.4 m | S | S | S | S |
| Tischkante 0.5 m | 7.1 | 7.1 | 7.1 | 7.1 |
| Regalbrett 0.4 m | 9.0 | 9.0 - | 9.0 - | 9.0 - |
| Regalbrett 0.5 m | 7.8 - | 7.5 - | 7.5 - | 7.5 - |

## Herankriechen an den Tisch

Der Schutz lässt den Roboter bis auf 0,23 bis 0,24 m an die Tischkante heran (Schulter bis Kante), mit 2 cm Rauschen auf 0,24 bis 0,27 m. Zum Greifen gebraucht werden 0,25 bis 0,30 m.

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
| Ab 1,3 cm Rauschen entstanden Geisterpunkte am Boden und am eigenen Turm | Halt vor Türen, ab 1,6 cm auch auf freier Strecke |
| Unter einem Tisch genügte ein einzelner verrauschter Bodenpunkt als Hindernis | grundloses Zurücksetzen |
| Hielt nur der Regler, vergaß der Filter ein vom Arm verdecktes Hindernis nach 2,5 s | Pfosten beim Drehen berührt, 13 von 480 Fahrten |
| Der Filter blendete auch aus, was klar hinter dem Arm liegt | Tischkante beim Drehen nur noch 2 cm entfernt |
| Die Haltezonen waren hinten so breit wie vorne an den Armen | Halt mitten in der Tür, obwohl der Pfosten schon neben dem Heck war |

## Grenzen

- Einfache Körper statt der genauen STEP-Form, ebener Boden, kein Schlupf. Menschen treten nur vor den Roboter, nicht hinter ihn.
- Glas, Spiegel und schwarze Flächen fehlen. Das misst Stufe D2.
- Das Rauschen ist gleichmäßig verteilt. Echte Sensoren haben zusätzlich Ausreißer, etwa an Kanten.
- Der nachgebildete Kollisionswächter hielt im Vergleich höchstens 1 cm neben dem echten von Nav2 (bis 0,3 m/s geprüft).

Wiederholen: `python testfahrten.py alles <arm.urdf>`, für den harten Halt allein mit `--ohne-regler`, mit dem gemessenen Rauschen des echten L2 mit `--rauschen 0.007`, siehe [README](../README.md).
