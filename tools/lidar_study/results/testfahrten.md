# Virtuelle Testfahrten

Stand 27.12.2026. Ein virtueller Roboter fährt auf Hindernisse zu, und der Schutz durch den L2 muss ihn anhalten. Danach soll er sich selbst helfen. Treiber, Filter, Tempo-Regler, Haltezonen und Haltespeicher sind der echte Code aus [`src/homemy_l2`](../../../src/homemy_l2/PROTECTION.md). Sensor und Antrieb sind nachgebildet. **Am echten Roboter ist nichts davon geprüft.**

Angenommen: Bremse 0,5 m/s², Reaktion 0,1 s, 1 cm Messrauschen, Kopfdrehzahl 4,36/s wie in der Aufzeichnung eines echten L2.

**Neu seit dem 27.12.2026: Der Kollisionswächter wartet hier wie der echte auf die Räder.** Der Antrieb meldet sie nur 17-mal je Sekunde, gerechnet war vorher mit 50. Der harte Halt kommt dadurch bis zu 0,1 s später. Die Reihen mit diesem Datum sind damit wiederholt: weiter keine Berührung, und bei 0,12 m/s, so schnell fahren Aufträge, ändert sich nichts.

## Überblick

| Reihe | Stand | Fahrten | Berührungen | kleinster Abstand | Person nötig |
| --- | --- | --- | --- | --- | --- |
| Geradeaus auf 13 Hindernisse, mit Regler | 27.12. | 104 | 0 | 1.7 cm | 0 |
| Drehen neben Hindernissen, mit Regler | 27.12. | 96 | 0 | 6.1 cm | 0 |
| Wegdrehen von einer Wand und Umdrehen davor, mit Regler | 27.12. | 96 | 0 | 3.0 cm | 3 |
| Zurück nach langem Stehen, mit Regler, ohne den Schuhkarton | 27.12. | 18 | 0 | 1.4 cm | 0 |
| Störungen, mit Regler | 27.12. | 16 | 0 | 11.8 cm | 0 |
| Türen, mit Regler | 27.12. | 12 | 0 | 3.9 cm | 0 |
| Geradeaus, nur der harte Halt | 27.12. | 104 | 0 | 1.7 cm | 0 |
| Geradeaus, nur der harte Halt, Kopf 5,55/s | 24.12. | 104 | 0 | 1.3 cm | 0 |
| Drehen, nur der harte Halt | 24.12. | 96 | 0 | 5.8 cm | 8 |
| Wegdrehen und Umdrehen, nur der harte Halt | 24.12. | 96 | 0 | 2.7 cm | 9 |
| Zurück nach langem Stehen, nur der harte Halt, ohne den Schuhkarton | 27.12. | 18 | 0 | 1.4 cm | 0 |
| **Mit 2 cm Rauschen:** geradeaus, mit Regler | 24.12. | 104 | 0 | 3.3 cm | 0 |
| Drehen, mit Regler | 24.12. | 96 | 0 | 6.1 cm | 0 |
| Wegdrehen und Umdrehen, mit Regler | 24.12. | 96 | 0 | 3.0 cm | 0 |
| Zurück nach langem Stehen, mit Regler, ohne den Schuhkarton | 24.12. | 18 | 0 | 1.3 cm | 0 |
| Störungen, mit Regler | 24.12. | 16 | 0 | 11.9 cm | 0 |
| Türen, mit Regler | 24.12. | 12 | 0 | 4.0 cm | 0 |
| Geradeaus, nur der harte Halt | 27.12. | 104 | 0 | 2.9 cm | 0 |

2 cm sind die größte Ungenauigkeit, die Unitree für den L2 angibt. Der Filter misst das Rauschen selbst und stellt sich darauf ein.

Eine Person brauchten mit Regler 3 Fahrten, nur mit dem harten Halt 17, immer mit der Flasche in der Hand und schon am Start 3 bis 7 cm neben Wand oder Tisch: Weil der Roboter nicht dorthin gefahren ist, kennt er keinen Rückweg.

Zwei Stufen werden getrennt geprüft: der Regler, der vorausschauend langsamer wird, und der harte Halt dahinter, der auch allein genügen muss.

In den Tabellen unten steht der Abstand in cm aus je einer Fahrt, wo nichts anderes steht bei 1 cm Rauschen. Der Fahrbefehl geht nach dem Halt 12 s weiter, damit Selbstfreigabe und Zurücksetzen mitgeprüft sind. Am 23.12. waren es mit den Zonen vor dem Zusammenführen doppelt so viele Fahrten, ebenfalls ohne Berührung. X Berührung, ! unter 2 cm, - kein Halt nötig, S gar nicht erst losgefahren, P braucht eine Person.

## Störungen

Der Fahrbefehl geht einfach weiter. Zeit vom Ende der Störung, bis der Roboter wieder fährt:

| | ohne Last | Flasche rechts | Person nötig |
| --- | --- | --- | --- |
| Person bleibt 3 s im Weg stehen | 5.5 bis 5.5 s | 5.4 bis 5.4 s | nein |
| Netzwerkkabel 2 s ab | 3.4 bis 3.4 s | 3.4 bis 3.4 s | nein |
| L2 sendet 10 s keine Punkte | 3.4 bis 3.4 s | 3.4 bis 3.4 s | nein |
| L2 startet neu, 40 s | 3.4 bis 3.4 s | 3.4 bis 3.4 s | nein |
| Hindernismeldung fehlt 2 s | 2.8 bis 2.8 s | 2.8 bis 2.8 s | nein |
| Armstellung fehlt 2 s | 2.8 bis 2.8 s | 2.8 bis 2.8 s | nein |
| Kollisionswächter stumm 2 s | 2.8 bis 2.8 s | 2.8 bis 2.8 s | nein |
| Wackelkontakt, 5 Mal kurz | 3.4 bis 3.4 s | 3.4 bis 3.4 s | nein |

`test_healing.py` beendet außerdem im laufenden System jedes Programm einmal hart. Der Roboter fährt danach von selbst weiter, gemessen nach 4 bis 16 s, jetzt auch mit der Netzwerkeinstellung des Roboters.

## Türen

2 m geradeaus mit gewünschten 0,3 m/s, Versatz: so weit steht der Roboter neben der Mitte. In Klammern der kleinste Abstand.

| Breite, Versatz | ohne Last | Flasche rechts |
| --- | --- | --- |
| 0.90 m, 0 cm | 7 s (14 cm) | 7 s (12 cm) |
| 0.80 m, 0 cm | 7 s (9 cm) | 7 s (7 cm) |
| 0.80 m, 3 cm | 17 s (6 cm) | 17 s (4 cm) |
| 0.76 m, 0 cm | 7 s (7 cm) | 7 s (5 cm) |
| 0.74 m, 0 cm | 11 s (6 cm) | 11 s (4 cm) |
| 0.70 m, 0 cm | 9 s (4 cm) | 0 von 1 |

Mit 2 cm Rauschen:

| Breite, Versatz | ohne Last | Flasche rechts |
| --- | --- | --- |
| 0.90 m, 0 cm | 7 s (14 cm) | 7 s (12 cm) |
| 0.80 m, 0 cm | 7 s (9 cm) | 7 s (7 cm) |
| 0.80 m, 3 cm | 9 s (6 cm) | 15 s (4 cm) |
| 0.76 m, 0 cm | 7 s (7 cm) | 7 s (5 cm) |
| 0.74 m, 0 cm | 0 von 1 | 0 von 1 |
| 0.70 m, 0 cm | 0 von 1 | 0 von 1 |

**Die längeren Zeiten kommen vom Takt der Räder und nur bei 0,3 m/s.** Der Wächter prüft dann manchmal einen älteren, schnelleren Fahrbefehl gegen eine neuere Messung und hält hart an, obwohl der Regler schon abgebremst hat. Je 16 Fahrten durch 80 cm mit 3 cm Versatz und durch 74 cm, ohne Last:

| Räder melden je Sekunde | harte Halte bei 0,3 m/s | bei 0,12 m/s |
| --- | --- | --- |
| 17, wie heute | 11 | 0 von 10 Fahrten |
| 25 | 2 | |
| 30, mit Lagesensor | 2 | |

Aufträge fahren 0,12 m/s, deshalb bleibt alles, wie es ist. Wer schneller fahren will, muss zuerst die Räder öfter melden lassen. Den Regler vorausschauender zu machen half nicht.

Der Roboter ist mit hängenden Armen 62 cm breit. Durch 70 cm kommt er nur ohne Last und mit wenig Rauschen.

Eine Fahrt je Zeile ist wenig. Für die 80-cm-Tür mit 3 cm Versatz gab es deshalb je 16 weitere Fahrten, noch ohne den STL-27L: Bei 1 und 1,5 cm Rauschen kam er 16-mal durch, bei 2 cm nur 12-mal innerhalb von 30 s. Der Fahrbefehl geht dabei stur geradeaus. Ein Planer würde den Versatz ausgleichen.

## Geradeaus, mit Regler

Ohne Last, beide Arme hängen:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 4.1 | 10.0 | 11.8 | 11.1 |
| Tisch 0,75 m | 7.3 | 14.6 | 15.3 | 15.3 |
| Küchenzeile 0,92 m | 7.2 | 13.1 | 13.5 | 14.3 |
| Stuhl | 3.6 | 9.7 | 9.9 | 10.6 |
| Regalbrett 1,00 m | 5.0 | 11.8 | 12.6 | 12.4 |
| schmales Brett vor dem L2 | 5.8 | 11.9 | 12.7 | 12.8 |
| Hängeschrank ab 1,20 m | 10.5 | 15.9 | 16.6 | 16.4 |
| offene Schublade | 9.1 | 15.0 | 15.5 | 15.9 |
| Schuh | 2.9 | 7.5 | 7.8 | 8.1 |
| Würfel 5 cm | 2.0 ! | 7.8 | 8.3 | 8.5 |
| Stuhlbein mittig | 4.1 | 10.0 | 9.8 | 11.0 |
| Stuhlbein am Rand | 8.2 | 13.1 | 12.7 | 12.8 |
| Podest 4 cm | 2.3 | 7.3 | 7.6 | 6.9 |

Mit einer 30-cm-Flasche in der rechten Hand, beide Arme in „Tragen“:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 9.7 | 12.7 | 13.6 | 14.9 |
| Tisch 0,75 m | 9.2 | 10.8 | 13.5 | 14.1 |
| Küchenzeile 0,92 m | 9.7 | 12.8 | 12.3 | 13.7 |
| Stuhl | 3.8 | 10.2 | 10.8 | 11.3 |
| Regalbrett 1,00 m | 10.0 | 11.1 | 11.9 | 13.3 |
| schmales Brett vor dem L2 | 5.7 | 12.8 | 12.7 | 12.7 |
| Hängeschrank ab 1,20 m | 10.2 | 17.0 | 16.8 | 17.2 |
| offene Schublade | 9.5 | 11.0 | 13.0 | 14.8 |
| Schuh | 2.7 | 8.1 | 8.4 | 8.2 |
| Würfel 5 cm | 1.7 ! | 8.6 | 8.3 | 8.2 |
| Stuhlbein mittig | 4.3 | 11.1 | 10.8 | 11.6 |
| Stuhlbein am Rand | 8.1 | 12.6 | 12.7 | 13.6 |
| Podest 4 cm | 2.2 | 7.3 | 6.5 | 7.5 |

Mit 2 cm Rauschen, ohne Last:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 4.8 | 11.5 | 11.9 | 11.9 |
| Tisch 0,75 m | 8.1 | 14.9 | 15.2 | 14.3 |
| Küchenzeile 0,92 m | 7.5 | 14.1 | 14.6 | 14.8 |
| Stuhl | 4.2 | 10.7 | 11.0 | 11.3 |
| Regalbrett 1,00 m | 5.3 | 12.0 | 12.8 | 12.8 |
| schmales Brett vor dem L2 | 6.1 | 12.2 | 13.0 | 13.1 |
| Hängeschrank ab 1,20 m | 10.4 | 16.5 | 16.9 | 17.0 |
| offene Schublade | 8.8 | 15.5 | 16.1 | 16.1 |
| Schuh | 4.8 | 10.5 | 10.4 | 10.8 |
| Würfel 5 cm | 3.3 | 9.5 | 9.3 | 9.6 |
| Stuhlbein mittig | 4.0 | 11.2 | 11.3 | 11.4 |
| Stuhlbein am Rand | 8.2 | 13.5 | 13.4 | 14.0 |
| Podest 4 cm | 4.8 | 10.9 | 10.2 | 9.9 |

## Schlechtere Bremse, nur der harte Halt

Der Stuhl trifft den Sockel, der Tisch die Flasche. Beide stehen schon da, der L2 sieht sie also lange vorher. Für etwas, das plötzlich auftaucht, bleibt weniger. Das rechnet Stufe D4 der [Inbetriebnahme](../../../hardware/l2-mount/INBETRIEBNAHME.md) mit der gemessenen Bremse aus.

Stuhl, ohne Last:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| 0.5 m/s², 0.1 s | 3.6 | 5.7 | 9.3 | 11.2 |
| 0.5 m/s², 0.25 s | 3.4 | 2.9 | 3.9 | 5.2 |
| 0.35 m/s², 0.1 s | 3.5 | 4.7 | 5.4 | 0.6 ! |
| 0.35 m/s², 0.25 s | 3.2 | 1.9 ! | 0.1 ! | -0.1 X |
| 0.25 m/s², 0.1 s | 3.4 | 3.0 | 0.4 ! | -1.1 X |
| 0.25 m/s², 0.25 s | 3.1 | 1.2 ! | -0.6 X | -1.0 X |
| 0.15 m/s², 0.1 s | 3.1 | -0.1 X | -0.6 X | -0.7 X |
| 0.15 m/s², 0.25 s | 2.5 | -0.2 X | -0.3 X | -0.2 X |

Tisch 0,75 m, Flasche rechts:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| 0.5 m/s², 0.1 s | 9.2 | 10.0 | 14.2 | 15.0 |
| 0.5 m/s², 0.25 s | 9.2 | 7.9 | 8.8 | 7.5 |
| 0.35 m/s², 0.1 s | 9.1 | 9.1 | 10.3 | 4.3 |
| 0.35 m/s², 0.25 s | 9.1 | 5.9 | 4.9 | -0.7 X |
| 0.25 m/s², 0.1 s | 9.0 | 7.8 | 5.2 | -0.9 X |
| 0.25 m/s², 0.25 s | 9.0 | 5.5 | -0.2 X | -0.9 X |
| 0.15 m/s², 0.1 s | 8.7 | 4.8 | -0.2 X | -0.7 X |
| 0.15 m/s², 0.25 s | 8.7 | 2.7 | -1.0 X | -0.7 X |

## Drehen auf der Stelle, mit Regler

Hindernis auf der Seite, zu der er dreht, Abstand von der Robotermitte. Zu schnelle Drehungen macht der Regler langsamer.

Mit Regler brauchte kein Fall eine Person.

Ohne Last:

| | 0.2 rad/s | 0.3 rad/s | 0.4 rad/s | 0.6 rad/s |
| --- | --- | --- | --- | --- |
| Pfosten 0.4 m | 26.5 - | 27.4 - | 22.4 - | 18.1 - |
| Pfosten 0.5 m | 36.4 - | 37.3 - | 37.7 - | 36.9 - |
| Tischkante 0.4 m | 33.4 - | 33.0 - | 30.2 - | 26.5 - |
| Tischkante 0.5 m | 43.4 - | 43.0 - | 42.4 - | 41.8 - |
| Regalbrett 0.4 m | 31.3 - | 31.3 - | 30.2 - | 25.1 - |
| Regalbrett 0.5 m | 41.1 - | 41.1 - | 41.1 - | 41.0 - |

Mit Flasche rechts, beide Arme in „Tragen“:

| | 0.2 rad/s | 0.3 rad/s | 0.4 rad/s | 0.6 rad/s |
| --- | --- | --- | --- | --- |
| Pfosten 0.4 m | 8.6 | 7.2 | 7.2 | 7.2 |
| Pfosten 0.5 m | 6.8 - | 6.8 - | 6.8 - | 6.8 - |
| Tischkante 0.4 m | S | S | S | S |
| Tischkante 0.5 m | 6.1 - | 6.1 - | 6.1 - | 6.1 - |
| Regalbrett 0.4 m | 9.8 - | 9.6 - | 9.8 - | 9.8 - |
| Regalbrett 0.5 m | 9.1 - | 9.1 - | 9.1 - | 9.1 - |

## Das Heck schwenkt aus

Der Roboter dreht um die Radachse, 9 cm vor seiner Mitte. Das Heck schwenkt dabei bis zu 9 cm über die Sockelseite hinaus, zur Gegenseite der Drehung. Hier fährt er erst 0,8 m an einer Wand oder einem Pfosten entlang und dreht sich dann davon weg (Ziel 90°), oder er dreht sich vor einer Wand um (Ziel 180°). Abstand von der Robotermitte, der Sockel ist 0,25 m breit nach jeder Seite. In Klammern: so weit kam er.

Ohne Last, mit Regler:

| | 0.2 rad/s | 0.3 rad/s | 0.6 rad/s |
| --- | --- | --- | --- |
| Wand daneben 0.36 m | 4.9 (0 bis 0) | 4.9 (0 bis 0) | 4.9 (0 bis 0) |
| Wand daneben 0.38 m | 4.2 (30 bis 30) | 4.2 (29 bis 30) | 4.2 (29 bis 30) |
| Wand daneben 0.42 m | 7.0 (90 bis 90) | 7.0 (90 bis 90) | 7.0 (90 bis 90) |
| Pfosten am Heck 0.36 m | 9.5 (90 bis 90) | 9.5 (90 bis 90) | 9.5 (90 bis 90) |
| Pfosten am Heck 0.40 m | 12.1 (90 bis 90) | 12.1 (90 bis 90) | 12.1 (90 bis 90) |
| Wand davor 0.42 m | 7.8 (60 bis 62) | 8.2 (60 bis 61) | 8.2 (60 bis 61) |
| Wand davor 0.47 m | 4.1 (120 bis 124) | 4.1 (120 bis 124) | 4.1 (120 bis 124) |
| Wand davor 0.53 m | 8.9 (180 bis 180) | 8.9 (180 bis 180) | 8.9 (180 bis 180) |

Mit Flasche rechts:

| | 0.2 rad/s | 0.3 rad/s | 0.6 rad/s |
| --- | --- | --- | --- |
| Wand daneben 0.36 m | 3.0 (0 bis 0) P | 3.0 (0 bis 0) P | 3.0 (0 bis 0) P |
| Wand daneben 0.38 m | 4.2 (29 bis 30) | 4.2 (30 bis 30) | 4.2 (30 bis 30) |
| Wand daneben 0.42 m | 7.0 (90 bis 90) | 7.0 (90 bis 90) | 7.0 (90 bis 90) |
| Pfosten am Heck 0.36 m | 3.6 (9 bis 90) | 3.6 (90 bis 90) | 3.6 (90 bis 90) |
| Pfosten am Heck 0.40 m | 12.1 (90 bis 90) | 12.1 (90 bis 90) | 12.1 (90 bis 90) |
| Wand davor 0.42 m | 3.0 (0 bis 0) | 3.0 (0 bis 0) | 3.0 (0 bis 0) |
| Wand davor 0.47 m | 7.9 (0 bis 0) | 7.9 (0 bis 0) | 7.9 (0 bis 0) |
| Wand davor 0.53 m | 7.6 (11 bis 15) | 7.7 (12 bis 14) | 7.7 (12 bis 14) |

Von einer Wand in 0,42 m (17 cm neben dem Sockel) dreht er sich frei weg. In 0,38 m hält er an, bevor das Heck die Wand berührt. Umdrehen kann er ab 0,53 m vor einer Wand, mit der Flasche braucht er mehr Platz.

## Zurück nach langem Stehen

Der STL-27L im Sockel sieht rundum auf 16 cm Höhe, mit sechs blinden Winkeln hinter Streben und Stegen. Der Roboter fährt 0,8 m vor und steht 90 s, etwa zum Greifen. Dann taucht hinter ihm etwas auf, und er soll zurück oder sich wegdrehen. Danach ist es weg, und er muss von selbst weiterfahren. In Klammern: so weit kam er, solange es da war.

| | ohne Last | Flasche rechts | Person nötig |
| --- | --- | --- | --- |
| nichts | (60 cm) | (60 cm) | nein |
| Beine 15 cm hinter ihm | 7.7 cm (7 cm) | 7.7 cm (7 cm) | nein |
| Beine 30 cm hinter ihm | 6.6 cm (23 cm) | 6.6 cm (23 cm) | nein |
| Stuhlbein 15 cm hinter ihm | 6.3 cm (7 cm) | 6.3 cm (7 cm) | nein |
| Stuhlbein im toten Winkel hinten | 5.2 cm (8 cm) | 5.2 cm (8 cm) | nein |
| Beine im toten Winkel hinten | 4.9 cm (7 cm) | 4.9 cm (7 cm) | nein |
| Schuhkarton hinter ihm | -12.0 cm X (60 cm) | -12.0 cm X (60 cm) | nein |
| Beine neben dem Heck | 2.5 cm (0°) | 2.2 cm (0°) | nein |
| Stuhlbein im toten Winkel neben dem Heck | 2.8 cm (14°) | 2.1 cm (16°) | nein |
| Beine im toten Winkel neben dem Heck | 1.4 cm (12°) | 1.4 cm (12°) | nein |

**Der Schuhkarton (12 cm hoch) ist die bekannte Lücke:** Er liegt unter der Scanebene, und der L2 sieht nicht nach hinten. Was niedriger als 16 cm ist und hinter dem stehenden Roboter abgelegt wird, sieht keiner der Sensoren. Fällt der Scan aus, fährt der Roboter weiter und darf nur noch 30 cm und nur innerhalb von 60 s zurück.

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
| Schutz und Simulation drehten den Roboter um seine Mitte statt um die Radachse | Heck berührt beim Wegdrehen eine Wand daneben |
| Vor dem Zurücksetzen hielt der Roboter nicht erst an | Rückweg bis 14° falsch, 2,4 statt 7 cm neben der Wand |
| Nach langer gerader Fahrt galt die Grenze für den Rückweg nicht | Rückwärtsfahrt ohne Sicht weiter als 30 cm möglich |
| Kam ein Fahrbefehl 0,1 s zu spät, begann die Selbstfreigabe von vorn | unter Rechenlast lange Pausen |
| Ein Hindernis neben dem Roboter löste auch beim Geradeausfahren das Zurücksetzen aus | unnötige Rufe nach einer Person |
| Die Haltezonen waren hinten so breit wie vorne an den Armen | Halt mitten in der Tür, obwohl der Pfosten schon neben dem Heck war |
| Der Rückweg zählte Befehle, auch wenn sich kein Rad drehte | Rückweg verbraucht oder falsch, wenn die Bewegungsfreigabe zu war |
| Fahren von Hand läuft am Haltespeicher vorbei, er merkte sich trotzdem den alten Weg | wäre an einem anderen Ort ins Unbekannte zurückgefahren |

## Grenzen

- Einfache Körper statt der genauen STEP-Form, ebener Boden, kein Schlupf. Der Scan des STL-27L kommt in einem Augenblick, nicht über eine Umdrehung verteilt.
- Glas, Spiegel und schwarze Flächen fehlen. Das misst Stufe D2.
- Das Rauschen ist gleichmäßig verteilt. Echte Sensoren haben zusätzlich Ausreißer, etwa an Kanten.
- Der nachgebildete Kollisionswächter hielt im Vergleich höchstens 1,3 cm neben dem echten von Nav2 (0,05 bis 0,5 m/s, Räder 17-mal je Sekunde).

Wiederholen: `python testfahrten.py alles <arm.urdf>`, für den harten Halt allein mit `--ohne-regler`, mit dem gemessenen Rauschen des echten L2 mit `--rauschen 0.007`, siehe [README](../README.md).
