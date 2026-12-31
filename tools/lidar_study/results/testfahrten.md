# Virtuelle Testfahrten

Stand 28.12.2026. Ein virtueller Roboter fährt auf Hindernisse zu, und der Schutz durch den L2 muss ihn anhalten. Danach soll er sich selbst helfen. Treiber, Filter, Tempo-Regler, Haltezonen und Haltespeicher sind der echte Code aus [`src/homemy_l2`](../../../src/homemy_l2/PROTECTION.md). Sensor und Antrieb sind nachgebildet. **Am echten Roboter ist nichts davon geprüft.**

Angenommen: Bremse 0,5 m/s², Reaktion 0,1 s, 1 cm Messrauschen, Kopfdrehzahl 4,36/s wie in der Aufzeichnung eines echten L2.

**Neu seit dem 28.12.2026: Der nachgebildete L2 misst unsauber.** Neben jeder Kante endet jeder zweite Strahl irgendwo in der Luft, so schlimm, wie man es annehmen kann ([Entscheidung](../../../docs/decisions/2026-12-28-points-in-the-air-l2.md)). Mit den drei Regeln dagegen bleibt es bei null Berührungen, und die Abstände sind fast dieselben wie vorher mit einem sauberen L2.

**Seit dem 27.12.2026 wartet der Kollisionswächter hier wie der echte auf die Räder.** Der Antrieb meldet sie nur 17-mal je Sekunde, gerechnet war vorher mit 50. Der harte Halt kommt dadurch bis zu 0,1 s später. Bei 0,12 m/s, so schnell fahren Aufträge, ändert das nichts.

## Überblick

| Reihe | Stand | Fahrten | Berührungen | kleinster Abstand | Person nötig |
| --- | --- | --- | --- | --- | --- |
| Geradeaus auf 13 Hindernisse, mit Regler | 28.12. | 312 | 0 | 1.4 cm | 0 |
| Drehen neben Hindernissen, mit Regler | 28.12. | 288 | 0 | 6.1 cm | 0 |
| Wegdrehen von einer Wand und Umdrehen davor, mit Regler | 28.12. | 288 | 0 | 3.0 cm | 6 |
| Zurück nach langem Stehen, mit Regler, ohne den Schuhkarton | 28.12. | 54 | 0 | 1.4 cm | 0 |
| Störungen, mit Regler | 28.12. | 48 | 0 | 11.0 cm | 0 |
| Türen, mit Regler | 28.12. | 36 | 0 | 3.9 cm | 0 |
| Geradeaus, nur der harte Halt | 28.12. | 312 | 0 | 1.4 cm | 0 |
| Geradeaus, nur der harte Halt, Kopf 5,55/s | 28.12. | 104 | 0 | 1.1 cm | 0 |
| Drehen, nur der harte Halt | 28.12. | 288 | 0 | 5.8 cm | 20 |
| Wegdrehen und Umdrehen, nur der harte Halt | 28.12. | 288 | 0 | 3.0 cm | 24 |
| Zurück nach langem Stehen, nur der harte Halt, ohne den Schuhkarton | 27.12. | 18 | 0 | 1.4 cm | 0 |
| **Mit 2 cm Rauschen:** geradeaus, mit Regler | 28.12. | 104 | 0 | 2.3 cm | 0 |
| Drehen, mit Regler | 28.12. | 96 | 0 | 6.1 cm | 0 |
| Wegdrehen und Umdrehen, mit Regler | 28.12. | 96 | 0 | 3.0 cm | 0 |
| Zurück nach langem Stehen, mit Regler, ohne den Schuhkarton | 28.12. | 18 | 0 | 1.4 cm | 0 |
| Störungen, mit Regler | 28.12. | 16 | 0 | 11.4 cm | 0 |
| Türen, mit Regler | 28.12. | 12 | 0 | 4.0 cm | 0 |
| Geradeaus, nur der harte Halt | 28.12. | 104 | 0 | 2.3 cm | 0 |

2 cm sind die größte Ungenauigkeit, die Unitree für den L2 angibt. Der Filter misst das Rauschen selbst und stellt sich darauf ein.

Eine Person brauchten mit Regler 6 Fahrten, nur mit dem harten Halt 44, immer mit der Flasche in der Hand und schon am Start 3 bis 7 cm neben Wand oder Tisch: Weil der Roboter nicht dorthin gefahren ist, kennt er keinen Rückweg.

Zwei Stufen werden getrennt geprüft: der Regler, der vorausschauend langsamer wird, und der harte Halt dahinter, der auch allein genügen muss.

In den Tabellen unten steht der kleinste Abstand in cm aus je drei Fahrten bei 1 cm Rauschen, mit 2 cm Rauschen und bei der schlechteren Bremse aus einer. Der Fahrbefehl geht in jeder ersten Fahrt nach dem Halt 12 s weiter, damit Selbstfreigabe und Zurücksetzen mitgeprüft sind. X Berührung, ! unter 2 cm, - kein Halt nötig, S gar nicht erst losgefahren, P braucht eine Person.

## Störungen

Der Fahrbefehl geht einfach weiter. Zeit vom Ende der Störung, bis der Roboter wieder fährt:

| | ohne Last | Flasche rechts | Person nötig |
| --- | --- | --- | --- |
| Person bleibt 3 s im Weg stehen | 5.5 bis 5.5 s | 5.4 bis 5.5 s | nein |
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
| 0.70 m, 0 cm | 9 s (4 cm) | 0 von 3 |

Mit 2 cm Rauschen:

| Breite, Versatz | ohne Last | Flasche rechts |
| --- | --- | --- |
| 0.90 m, 0 cm | 7 s (14 cm) | 7 s (12 cm) |
| 0.80 m, 0 cm | 7 s (9 cm) | 7 s (7 cm) |
| 0.80 m, 3 cm | 18 s (6 cm) | 16 s (4 cm) |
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
| Wand | 4.1 | 10.0 | 11.4 | 11.3 |
| Tisch 0,75 m | 7.1 | 13.8 | 14.9 | 14.9 |
| Küchenzeile 0,92 m | 6.8 | 13.1 | 13.5 | 13.6 |
| Stuhl | 3.5 | 9.7 | 9.9 | 10.6 |
| Regalbrett 1,00 m | 5.0 | 11.8 | 12.6 | 11.9 |
| schmales Brett vor dem L2 | 5.7 | 11.3 | 12.2 | 11.8 |
| Hängeschrank ab 1,20 m | 10.1 | 15.3 | 16.6 | 16.4 |
| offene Schublade | 8.9 | 15.0 | 15.5 | 15.9 |
| Schuh | 2.4 | 7.2 | 7.8 | 8.1 |
| Würfel 5 cm | 1.4 ! | 7.3 | 6.6 | 7.4 |
| Stuhlbein mittig | 3.9 | 10.0 | 10.4 | 9.8 |
| Stuhlbein am Rand | 8.2 | 12.9 | 12.7 | 13.2 |
| Podest 4 cm | 1.8 ! | 7.1 | 7.3 | 6.8 |

Mit einer 30-cm-Flasche in der rechten Hand, beide Arme in „Tragen“:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 9.7 | 11.2 | 11.5 | 13.8 |
| Tisch 0,75 m | 9.0 | 10.9 | 10.4 | 10.2 |
| Küchenzeile 0,92 m | 9.7 | 11.3 | 10.4 | 12.3 |
| Stuhl | 3.8 | 10.0 | 9.6 | 10.6 |
| Regalbrett 1,00 m | 9.3 | 10.4 | 11.0 | 12.0 |
| schmales Brett vor dem L2 | 5.7 | 11.8 | 10.6 | 11.7 |
| Hängeschrank ab 1,20 m | 10.2 | 15.9 | 15.9 | 16.9 |
| offene Schublade | 9.4 | 10.0 | 10.6 | 10.3 |
| Schuh | 2.1 | 6.7 | 7.5 | 8.0 |
| Würfel 5 cm | 1.7 ! | 8.1 | 8.0 | 8.6 |
| Stuhlbein mittig | 4.2 | 9.9 | 9.0 | 10.1 |
| Stuhlbein am Rand | 8.1 | 12.6 | 12.7 | 13.4 |
| Podest 4 cm | 1.7 ! | 7.1 | 6.6 | 7.2 |

Mit 2 cm Rauschen, ohne Last:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| Wand | 4.7 | 11.0 | 11.8 | 11.3 |
| Tisch 0,75 m | 7.9 | 14.6 | 15.2 | 14.0 |
| Küchenzeile 0,92 m | 7.5 | 14.0 | 14.1 | 14.4 |
| Stuhl | 4.2 | 10.4 | 10.9 | 10.3 |
| Regalbrett 1,00 m | 5.5 | 11.1 | 11.7 | 12.6 |
| schmales Brett vor dem L2 | 5.6 | 11.2 | 12.4 | 12.5 |
| Hängeschrank ab 1,20 m | 10.5 | 16.4 | 16.8 | 17.3 |
| offene Schublade | 11.5 | 14.6 | 16.0 | 16.2 |
| Schuh | 4.7 | 10.9 | 11.0 | 10.3 |
| Würfel 5 cm | 2.9 | 9.4 | 8.7 | 9.3 |
| Stuhlbein mittig | 4.1 | 10.0 | 10.8 | 10.6 |
| Stuhlbein am Rand | 8.6 | 13.1 | 13.4 | 14.0 |
| Podest 4 cm | 2.3 | 10.4 | 10.4 | 10.2 |

## Zufällige Hindernisse und Befehle

Die festen Reihen prüfen nur, woran jemand gedacht hat. Hier sind Hindernisse (Pfosten, Kisten, Tischkanten, Bretter), Armhaltung und Fahrbefehl gewürfelt, und der Befehl geht nach jedem Halt 12 s stur weiter, auch genau auf ein Hindernis zu. Gezählt wird beides: ob der Schutz zu wenig aufpasst und ob er zu streng ist. Je 960 Fahrten:

| | vor den drei Regeln, sauberer L2 | heute, unsauberer L2 |
| --- | --- | --- |
| Berührungen | 1 (1,0 cm) | 1 (0,2 cm) |
| näher als 2 cm | 13 | 12 |
| Drehen: gar nicht erst losgefahren | 27 von 450 | 26 von 450 |
| Fahren: gar nicht erst losgefahren | 71 von 510 | 70 von 510 |
| Person nötig | 29 | 27 |

Beide Berührungen sind von derselben Art: Die Kante eines Pfostens steht seitlich nur Millimeter im Weg des Greifers, und der Mittelwert eines Würfels von 5 cm verbirgt das. Der Rand neben den Armen, den es am 28.12.2026 kurz gab, fiel hier mit 3 Berührungen in 320 Fahrten auf, in der schmaleren Form mit 2 in 640 und mit 52 statt 9 von 159 Drehbefehlen, die er gar nicht ausführte.

**Mit dem genaueren Filter** ([3 cm sind 3 cm](#3-cm-sind-3-cm), 320 dieser Fahrten am 30.12.2026) berührte er nichts, kam höchstens bis auf 6 mm heran (vorher 3 mm) und fuhr bei 8 von 155 Drehbefehlen und 22 von 165 Fahrbefehlen gar nicht erst los, vorher bei 10 und 23.

**Mit der neuen Regel fürs Drehen** ([bis 4 cm übrig sind](#drehen-bis-4-cm-übrig-sind), dieselben 320 Fahrten): keine Berührung, höchstens bis auf 12 mm heran, beim Drehen auf der Stelle 5- statt 7-mal näher als 4 cm, und bei 7 von 155 Dreh- und 22 von 165 Fahrbefehlen gar nicht erst losgefahren. Eine Zwischenfassung berührte zweimal etwas: Ein dicker Pfosten stand direkt vor HomeMY zwischen beiden gestreckten Armen, und eine Hand schwenkte gegen seine Seite, die der L2 nie gesehen hatte. Vorher war das mit 6 und 8 mm gerade noch gut gegangen. Jetzt schwenkt keine Hand mehr hinter etwas, das er nur von vorn sieht, und dort bleiben 8 cm.

**Mit voller Hand** (`--haltung 'Flasche unterwegs'`, 640 Fahrten am 29.12.2026) ist der Schutz nicht strenger: 13 von 308 Drehbefehlen und 40 von 332 Fahrbefehlen führte er gar nicht aus, 10-mal war eine Person nötig. Fünfmal streifte er die Kante eines schmalen Pfostens um 2 bis 10 mm, dieselbe Art Berührung wie oben. Ohne die Regel gegen Punkte in der Luft neben der Hand waren es vier von diesen fünf. Der fünfte Pfosten stand von Anfang an 5 cm vor der Hand, vom L2 aus genau dahinter, und nur streifende Strahlen trafen ihn. Alle fünf standen auf dem Boden. Dort hält am echten Roboter schon die Bewegungsfreigabe mit dem kleinen LiDAR, die es in diesen Fahrten nicht gibt. Mit der neuen Regel fürs Drehen (320 Fahrten am 30.12.2026) war es eine Berührung, 8 mm an einem Ding, das der L2 hinter der Hand nie sah, mit dem Stand davor genauso; 4 von 149 Drehbefehlen und 24 von 171 Fahrbefehlen führte er gar nicht aus.

## Dicht an einer Kante vorbei und dann drehen

`python testfahrten.py kanten <arm.urdf> --fahrten 96`: Mit hängenden Armen fährt HomeMY 0 bis 7 cm neben etwas vorbei, das nur der L2 sieht (eine Platte in 35 bis 105 cm Höhe auf dünnen Beinen oder die Klinke eines Türblatts), bleibt manchmal daneben stehen und dreht dann hin und wieder her. 95 gültige Fahrten am 29.12.2026:

| | bis zum 29.12. | Verdecktes bleibt gemerkt | Enden bleiben, wo sie sind (30.12.) | dazu drehen bis 4 cm |
| --- | --- | --- | --- | --- |
| Berührungen | 1 | 0 | 0 | 0 |
| näher als 1 cm | 2 | 0 | 0 | 0 |
| näher als 2 cm | 8 | 0 | 0 | 0 |
| kleinster Abstand | berührt | 2,0 cm | 2,9 cm | 2,9 cm |
| im Mittel gedreht | 65° | 69° | 65° | 64° |
| gar nicht gedreht | 4 | 2 | 5 | 5 |
| Person nötig | 1 | 1 | 1 | 1 |

Der alte Filter vergaß eine Kante Stück für Stück, während sie neben dem Arm verschwand, und nach 60 s ganz. Beides fand die Gegenprobe in fremden Wohnungen ([Entscheidung](../../../docs/decisions/2026-12-29-edges-beside-the-arms.md)). Danach mittelte er über alle Ansichten eines Orts, und der Mittelwert wanderte von der Ecke einer Platte weg, je mehr der Arm davon verdeckte. Jetzt behält er die äußersten ([Entscheidung](../../../docs/decisions/2026-12-30-three-centimetres.md)).

## 3 cm sind 3 cm

`python testfahrten.py vorbei <arm.urdf>`: HomeMY steht mit hängenden Armen neben einer Wand, der Kante einer Tischplatte, einer Klinke oder einem dünnen Pfosten. Bei so viel der Wolken lässt der L2-Schutz den Arm geradeaus vorbei (30.12.2026):

| Zwischen Arm und Ding | 2,4 cm | 2,8 cm | 3,0 cm | 3,2 cm | 3,4 cm | 3,6 cm | 3,8 cm | 4,4 cm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Wand, bisher | 0 % | 0 % | 0 % | 0 % | 0 % | 15 % | 99 % | 100 % |
| Wand, jetzt | 0 % | 0 % | 0 % | 100 % | 100 % | 100 % | 100 % | 100 % |
| Klinke, bisher | 0 % | 0 % | 0 % | 0 % | 1 % | 67 % | 100 % | 100 % |
| Klinke, jetzt | 0 % | 0 % | 0 % | 0 % | 67 % | 67 % | 100 % | 100 % |
| Pfosten, bisher | 0 % | 0 % | 0 % | 0 % | 0 % | 100 % | 100 % | 100 % |
| Pfosten, jetzt | 0 % | 0 % | 0 % | 33 % | 33 % | 67 % | 100 % | 100 % |
| Tischplatte, bisher und jetzt | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % |

Eine Wand lässt er jetzt ab 3,2 cm vorbei, vorher ab 3,8. Das gilt für das angenommene Messrauschen von 1 cm. Bei 1,5 cm (`--rauschen 0.015`) lässt er den Arm selbst bei 4,4 cm höchstens in der Hälfte der Wolken an der Wand vorbei, bei 2 cm in keiner, mit dem alten Filter ebenso. Eine Klinke oder ein Pfosten füllt nur ein bis zwei Würfel, da ändert sich wenig. Auf der Höhe der Tischplatte (72 bis 75 cm) ist der hängende Arm schmaler, darum kommt er dort immer vorbei.

Der Filter mittelt alle Punkte eines Würfels von 5 cm. Eine Grenze der Würfel liegt 35 cm neben der Mitte des Roboters, 4 cm neben dem Arm. Eine Wand genau dort zerfiel in zwei Hälften, und in der näheren lagen nur die zu kurz gemessenen Punkte. Jetzt bekommen beide Hälften einen gemeinsamen Mittelwert.

**An engen Stellen fremder Wohnungen** (dieselben 24 Stellen wie [unten](#von-einer-schwelle-verdreht-dann-zurück)) hält er so noch seltener zu Unrecht:

| Hält zu Unrecht | bis 30.12. | Gemerktes am richtigen Ort | dazu 3 cm genau |
| --- | --- | --- | --- |
| Haltezone beim Kriechen | 1,2 % | 0,0 % | 0,0 % |
| Arme geradeaus | 3,5 % | 1,6 % | 1,5 % |
| Drehen nach links | 4,5 % | 0,8 % | 0,2 % |
| Drehen nach rechts | 1,2 % | 0,3 % | 0,4 % |
| zurück | 5,3 % | 3,5 % | 3,1 % |
| zusammen, Wolken | 697 | 278 | 230 |
| hinten zu nah und nicht bemerkt, von 237 Wolken | 21 | 22 | 11 |

Von den übrigen 230 gehören 139 zu einer Tür, deren Pfosten wirklich nur 3,1 cm neben den Armen stehen.

## Von einer Schwelle verdreht, dann zurück

`python testfahrten.py schwelle <arm.urdf>`: HomeMY fährt mit hängenden Armen 4 bis 10 cm neben einer Platte oder Klinke vorbei, die nur der L2 sieht. Dort dreht ihn eine Türschwelle um 8 bis 35°, und die Räder merken nichts davon. Dann führt ihn die Türregel bis zu 30 cm zurück, gerade oder gelenkt. So streifte ein Arm in der Gegenprobe die Ecke einer Konsole. 48 Fahrten, jede einmal mit den Rädern allein und einmal so, dass der kleine LiDAR sie berichtigt (30.12.2026):

| | nur die Räder | der kleine LiDAR berichtigt sie | dazu [3 cm genau](#3-cm-sind-3-cm) und der Blick entlang der Kurve |
| --- | --- | --- | --- |
| Berührungen | 4 | 0 | 0 |
| näher als 1 cm | 8 | 1 | 0 |
| näher als 2 cm | 11 | 2 | 1 |

Die knappen Fahrten mit Berichtigung waren schon vor dem Zurücksetzen so nah. **Zu streng ist er dabei nicht.** So weit fuhr er zurück, je nachdem, wie weit er auf seiner Kurve wirklich gekommen wäre, ohne dass ihm etwas näher als 3 cm kommt:

| Platz auf seiner Kurve | Fahrten | nur die Räder | berichtigt | alles zusammen |
| --- | --- | --- | --- | --- |
| 1 bis 3 cm | 3 | 15 cm, berührt | 7 cm | 0 cm |
| 11 bis 20 cm | 15 | 19 cm, berührt | 11 cm | 10 cm |
| 21 bis 29 cm | 16 | 22 cm | 18 cm | 15 cm |
| 30 cm und mehr | 14 | 30 cm | 30 cm | 28 cm |

Alles zusammen kam er nie näher als 3,3 cm, außer wo er schon vorher näher stand.

**Echte Rückwege.** In den 77 Aufnahmen der Gegenprobe setzte HomeMY 396-mal zurück. Der Filter sah alle noch einmal an, bei denen es hinten wirklich eng war:

| Was der Filter nach hinten für frei hielt | nur die Räder | berichtigt |
| --- | --- | --- |
| Konsole (w6_3), kurz vor der Berührung | 80, dann 72 cm | 18, 14, 9, 4 cm: Bei 8,6 cm hätte er gehalten |
| Klinke hinter dem Arm (w3_6), wirklich 19 bis 15 cm | 27 bis 30 cm | 16 cm |

Die Klinke in w3_6 kannte er vorher nicht, weil sie für einige Sekunden mehr als 25 cm hinter dem Arm lag. So weit reichte das Gedächtnis hinter dem Roboter; jetzt reicht es 90 cm um seine Mitte.

**Hält er öfter zu Unrecht?** Nein, seltener. Der alte und der neue Filter sahen dieselben 24 engen Stellen aus 16 fremden Wohnungen, zufällig aus den Aufnahmen gewählt (je 25 s, dazu 45 s Vorlauf). „Zu Unrecht“ heißt: Mit den wahren Flächen gerechnet wäre in dieser Richtung deutlich mehr Platz, als der Schutz verlangt. Anteil der Wolken, 8 je Sekunde:

| Hält zu Unrecht | bisher | jetzt |
| --- | --- | --- |
| Haltezone beim Kriechen | 1,2 % | 0,0 % |
| Arme geradeaus | 3,5 % | 1,6 % |
| Drehen nach links | 4,5 % | 0,8 % |
| Drehen nach rechts | 1,2 % | 0,3 % |
| zurück | 5,3 % | 3,5 % |

Zusammen sind das 278 statt 697 Wolken. Umgekehrt stand in 237 Wolken hinten etwas so nah, dass er anhalten muss. In 22 davon (bisher 21) hielt er 9 bis 10 cm für frei, und bis zum Anstoßen waren es noch mindestens 6,4.

**Wie falsch lag Gemerktes?** Dieselben Fahrten (19 h, 2,3 km), wahre Spur und Radwinkel aus der Aufnahme, die Bilder des kleinen LiDAR aus den Wohnungen gerechnet (`python lagefehler.py <Ordner>`). Gemessen an einem Punkt neben einem Arm:

| | gesehen vor | in der Hälfte der Zeit höchstens | in 99 % höchstens | am meisten | über 3 cm |
| --- | --- | --- | --- | --- | --- |
| nur Räder | 5 s | 0,7 cm | 2,8 cm | 46 cm | 0,93 % |
| nur Räder | 15 s | 1,6 cm | 10,1 cm | 73 cm | 21,00 % |
| nur Räder | 30 s | 2,6 cm | 24,1 cm | 95 cm | 45,69 % |
| mit Kreisel | 5 s | 0,3 cm | 1,4 cm | 18 cm | 0,31 % |
| mit Kreisel | 15 s | 0,6 cm | 3,0 cm | 26 cm | 1,00 % |
| mit Kreisel | 30 s | 0,6 cm | 7,4 cm | 46 cm | 1,90 % |
| mit kleinem LiDAR | 5 s | 0,3 cm | 1,1 cm | 2 cm | 0,00 % |
| mit kleinem LiDAR | 15 s | 0,5 cm | 1,5 cm | 3 cm | 0,00 % |
| mit kleinem LiDAR | 30 s | 0,5 cm | 1,9 cm | 3 cm | 0,03 % |

Jedes Bild ist dabei wie am echten Gerät über eine Umdrehung von 0,1 s verteilt, auch während der Roboter dreht. Menschen, die um ihn herumgehen, Luftpunkte an jeder Kante und ein Zwanzigstel fehlender Strahlen machen weniger als 1 cm aus. In einem glatten Flur, dessen Enden er nicht sieht, zählen in Längsrichtung weiter die Räder allein.

## Volle Hände in einer Tür

Das Blatt links offen, die Haltung zum Fahren aus `geometry.yaml`, je 4 Fahrten (`volle_haende`, 29.12.2026). Neben jeder Kante misst jeder zweite Strahl des L2 einen Punkt in der Luft. In der Tür von 68 cm meldet die Türregel die gemessene Linie, in der von 81 cm sagt niemand etwas.

| In den Händen | 68 cm | kleinster Abstand | 81 cm | kleinster Abstand |
| --- | --- | --- | --- | --- |
| nichts | 4 von 4, je 35 s | 2,3 cm | 4 von 4, je 35 s | 8,8 cm |
| links eine Flasche | 4 von 4, je 35 s | 2,0 cm | 4 von 4, je 35 s | 8,4 cm |
| rechts eine Tasse | 4 von 4, je 35 s | 2,3 cm | 4 von 4, je 35 s | 8,7 cm |
| beidseits eine Dose | 4 von 4, je 35 s | 2,0 cm | 4 von 4, je 35 s | 8,4 cm |

Der Riegel ging nie zu. Vor der Änderung hielt er in der engen Tür in 6 solchen Fahrten 7-mal an, und in der von 81 cm blieb der Roboter in 2 von 24 Fahrten bis zum Ende stehen.

**Eine Klinke** steht dem Arm in der engen Tür 0,5, 2,5 oder 3,5 cm im Weg: Mit vollen Händen hält der Roboter an derselben Stelle wie mit leeren, in 24 von 24 Fahrten, 0,9 bis 2,9 cm davor.

**Etwas ragt am Türblatt vor,** neben der vollen Hand, zufällig hoch, dick und lang, und der Roboter fährt stur darauf zu. In der Tür von 81 cm berührte er keines der 21 Dinge, die im Weg standen. In der von 68 cm berührte er die 17 nicht, die 1 cm oder mehr im Weg standen, und streifte 3 von den 4 unter 1 cm. An 64 anderen solchen Dingen in der engen Tür, 34 davon im Weg, berührte er 5, ohne die neue Regel 4, jedes Mal um höchstens 1 cm.

**Feste Hindernisse mit voller Hand** (`hindernisse` und `drehen` mit `--haltung 'Flasche unterwegs'`): 156 Fahrten geradeaus auf 13 Hindernisse mit 0,05 bis 0,50 m/s, nie berührt, am nächsten 1,4 cm (Podest von 4 cm, beim Kriechen). 144-mal Drehen neben Pfosten, Tischkante und Regalbrett in 40 und 50 cm Abstand von der Mitte, nie näher als 4,3 cm.

## Schlechtere Bremse, nur der harte Halt

Der Stuhl trifft den Sockel, der Tisch die Flasche. Beide stehen schon da, der L2 sieht sie also lange vorher. Für etwas, das plötzlich auftaucht, bleibt weniger. Das rechnet Stufe D4 der [Inbetriebnahme](../../../hardware/l2-mount/INBETRIEBNAHME.md) mit der gemessenen Bremse aus.

Stuhl, ohne Last:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| 0.5 m/s², 0.1 s | 3.6 | 5.8 | 9.3 | 11.2 |
| 0.5 m/s², 0.25 s | 3.4 | 2.9 | 3.9 | 8.2 |
| 0.35 m/s², 0.1 s | 3.5 | 4.8 | 5.4 | 0.6 ! |
| 0.35 m/s², 0.25 s | 3.2 | 1.9 ! | 0.1 ! | -0.4 X |
| 0.25 m/s², 0.1 s | 3.4 | 3.1 | 0.4 ! | -1.1 X |
| 0.25 m/s², 0.25 s | 3.1 | 1.2 ! | -0.6 X | -1.2 X |
| 0.15 m/s², 0.1 s | 3.1 | -0.1 X | -0.6 X | -0.7 X |
| 0.15 m/s², 0.25 s | 2.5 | -0.2 X | -0.3 X | -1.4 X |

Tisch 0,75 m, Flasche rechts:

| | 0.05 m/s | 0.15 m/s | 0.30 m/s | 0.50 m/s |
| --- | --- | --- | --- | --- |
| 0.5 m/s², 0.1 s | 9.2 | 10.0 | 12.4 | 15.5 |
| 0.5 m/s², 0.25 s | 8.7 | 7.9 | 8.8 | 7.5 |
| 0.35 m/s², 0.1 s | 9.1 | 9.1 | 8.5 | 4.8 |
| 0.35 m/s², 0.25 s | 8.6 | 7.0 | 4.9 | -0.7 X |
| 0.25 m/s², 0.1 s | 9.0 | 7.8 | 3.4 | -0.7 X |
| 0.25 m/s², 0.25 s | 8.5 | 5.5 | -0.2 X | -0.9 X |
| 0.15 m/s², 0.1 s | 8.7 | 4.8 | -0.3 X | -0.5 X |
| 0.15 m/s², 0.25 s | 8.2 | 2.7 | -1.0 X | -0.7 X |

## Drehen, bis 4 cm übrig sind

`python testfahrten.py nebenan <arm.urdf>`: HomeMY fährt 45 cm an etwas entlang und hält daneben. Dann soll er sich auf der Stelle drehen, erst hin, solange er darf, und danach wieder weg. Neben ihm steht eine Wand, eine Tischplatte, eine Türklinke oder ein Pfosten von 2,5 cm, und zwar 4,5 bis 11 cm neben dem Umriss mit hängenden Armen. Er dreht einmal links und einmal rechts herum, mit leeren Händen und mit einer Flasche in dem Arm, neben dem es steht. 64 Fahrten am 30.12.2026, Rauschen 1 cm:

| | bisher | jetzt |
| --- | --- | --- |
| Berührungen | 0 | 0 |
| kleinster Abstand | 3,2 cm | 3,5 cm |
| näher als 3,9 cm, immer neben dem dünnen Pfosten | 6 Fahrten | 3 Fahrten |
| gar nicht erst gedreht, obwohl mindestens 3° frei waren | 7 von 60 | 3 von 60 |
| leere Hände, 4,5 / 6 / 8 cm daneben: bis 4 cm möglich 48 / 54 / 75° | 47 / 51 / 75° | 39 / 52 / 71° |
| mit Flasche, 4,5 / 6 / 8 cm daneben: bis 4 cm möglich 26 / 36 / 64° | 24 / 35 / 67° | 9 / 32 / 52° |
| 11 cm daneben | ganz herum | ganz herum |

Er beginnt also auch eine Drehung, für die nur noch 2° frei sind, und hält dafür die 4 cm ein. Bisher drehte er entweder gar nicht oder, einmal in Fahrt, bis auf 3 cm heran. Mit etwas in der Hand bleibt er knapp neben Möbeln früher stehen als vorher: Um die Hand hält er 5 cm frei, weil sie einen Teil von dem verdeckt, was neben ihr steht ([Entscheidung](../../../docs/decisions/2026-12-30-turning-until-four-centimetres.md)).

**An engen Stellen fremder Wohnungen** (dieselben aufgezeichneten Fahrten wie [bei den 3 cm](#3-cm-sind-3-cm), 23 Stellen in 15 Wohnungen, je Wolke und Seite gezählt): Wo wirklich noch etwas frei war, darf HomeMY jetzt öfter zu drehen anfangen, und wo nichts mehr frei war, fast nie.

| Bis 4 cm wirklich noch frei | so oft gezählt | durfte anfangen, bisher | jetzt |
| --- | --- | --- | --- |
| mindestens 3° | 8991 | 91,5 % | 96,9 % |
| davon höchstens 30° | 2359 | 67 % | 90 % |
| nichts | 510 | 18,0 % | 1,2 % |

Eine 24. Stelle zählt nicht mit: Dort beginnt die Aufzeichnung erst, als HomeMY schon in der Tür steht, und was die Arme verdecken, hat der Filter nie gesehen.

**Rauscht der L2 stärker als angenommen** (dieselben 64 Drehungen, in Klammern bisher), berührt HomeMY auch nichts, die 4 cm hält er dann aber nicht mehr überall ein. Am nächsten kam er bei 1,5 cm einer Türklinke und bei 2 cm einer Wand:

| Rauschen | kleinster Abstand | näher als 3,9 cm | gar nicht erst gedreht, obwohl mindestens 3° frei waren |
| --- | --- | --- | --- |
| 1 cm | 3,5 cm (3,2) | 3 (6) | 3 von 60 (7) |
| 1,5 cm | 2,7 cm (2,5) | 2 (5) | 5 von 61 (13) |
| 2 cm | 2,8 cm (3,3) | 6 (7) | 2 von 61 (8) |

## Drehen auf der Stelle, mit Regler

Hindernis auf der Seite, zu der er dreht, Abstand von der Robotermitte. Zu schnelle Drehungen macht der Regler langsamer.

Mit Regler brauchte kein Fall eine Person.

Ohne Last:

| | 0.2 rad/s | 0.3 rad/s | 0.4 rad/s | 0.6 rad/s |
| --- | --- | --- | --- | --- |
| Pfosten 0.4 m | 26.5 - | 27.4 - | 22.4 - | 18.1 - |
| Pfosten 0.5 m | 36.4 - | 37.3 - | 37.7 - | 38.5 - |
| Tischkante 0.4 m | 33.4 - | 33.0 - | 30.2 - | 26.5 - |
| Tischkante 0.5 m | 43.4 - | 43.0 - | 42.5 - | 42.3 - |
| Regalbrett 0.4 m | 31.3 - | 31.3 - | 30.2 - | 25.1 - |
| Regalbrett 0.5 m | 41.1 - | 41.1 - | 41.1 - | 41.0 - |

Mit Flasche rechts, beide Arme in „Tragen“:

| | 0.2 rad/s | 0.3 rad/s | 0.4 rad/s | 0.6 rad/s |
| --- | --- | --- | --- | --- |
| Pfosten 0.4 m | 4.8 | 5.1 | 5.1 | 5.3 - |
| Pfosten 0.5 m | 6.8 - | 6.8 - | 6.8 - | 6.8 - |
| Tischkante 0.4 m | 5.8 | 5.8 | 5.8 | 5.8 |
| Tischkante 0.5 m | 6.1 - | 6.1 - | 6.1 - | 6.1 - |
| Regalbrett 0.4 m | 7.5 - | 7.5 - | 7.5 - | 7.5 - |
| Regalbrett 0.5 m | 9.1 - | 9.1 - | 9.1 - | 9.1 - |

## Das Heck schwenkt aus

Der Roboter dreht um die Radachse, 9 cm vor seiner Mitte. Das Heck schwenkt dabei bis zu 9 cm über die Sockelseite hinaus, zur Gegenseite der Drehung. Hier fährt er erst 0,8 m an einer Wand oder einem Pfosten entlang und dreht sich dann davon weg (Ziel 90°), oder er dreht sich vor einer Wand um (Ziel 180°). Abstand von der Robotermitte, der Sockel ist 0,25 m breit nach jeder Seite. In Klammern: so weit kam er.

Ohne Last, mit Regler:

| | 0.2 rad/s | 0.3 rad/s | 0.6 rad/s |
| --- | --- | --- | --- |
| Wand daneben 0.36 m | 4.4 (0 bis 3) | 4.4 (0 bis 3) | 4.4 (0 bis 3) |
| Wand daneben 0.38 m | 4.2 (19 bis 35) | 4.2 (19 bis 35) | 4.2 (19 bis 35) |
| Wand daneben 0.42 m | 7.0 (90 bis 90) | 7.0 (90 bis 90) | 7.0 (90 bis 90) |
| Pfosten am Heck 0.36 m | 9.5 (90 bis 90) | 9.5 (90 bis 90) | 9.5 (90 bis 90) |
| Pfosten am Heck 0.40 m | 12.1 (90 bis 90) | 12.1 (90 bis 90) | 12.1 (90 bis 91) |
| Wand davor 0.42 m | 4.7 (73 bis 74) | 4.7 (72 bis 74) | 4.7 (72 bis 74) |
| Wand davor 0.47 m | 4.1 (107 bis 124) | 4.1 (108 bis 124) | 4.1 (108 bis 124) |
| Wand davor 0.53 m | 8.9 (180 bis 180) | 8.9 (180 bis 180) | 8.9 (180 bis 180) |

Mit Flasche rechts:

| | 0.2 rad/s | 0.3 rad/s | 0.6 rad/s |
| --- | --- | --- | --- |
| Wand daneben 0.36 m | 3.0 (0 bis 0) P | 3.0 (0 bis 0) P | 3.0 (0 bis 0) P |
| Wand daneben 0.38 m | 4.2 (20 bis 34) | 4.2 (20 bis 34) | 4.2 (20 bis 34) |
| Wand daneben 0.42 m | 7.0 (90 bis 91) | 7.0 (90 bis 90) | 7.0 (90 bis 90) |
| Pfosten am Heck 0.36 m | 9.4 (90 bis 91) | 9.4 (90 bis 90) | 9.4 (90 bis 90) |
| Pfosten am Heck 0.40 m | 12.1 (90 bis 91) | 12.1 (90 bis 91) | 12.1 (90 bis 91) |
| Wand davor 0.42 m | 2.9 (0 bis 2) | 2.9 (0 bis 2) | 2.9 (0 bis 2) |
| Wand davor 0.47 m | 5.7 (3 bis 6) | 5.7 (3 bis 6) | 5.7 (3 bis 6) |
| Wand davor 0.53 m | 5.7 (18 bis 20) | 5.7 (18 bis 20) | 5.7 (18 bis 20) |

Von einer Wand in 0,42 m (17 cm neben dem Sockel) dreht er sich frei weg. In 0,38 m hält er an, wenn zwischen Heck und Wand noch 4 cm sind. Mit gestreckten Armen 3 cm vor einer Wand geht es weder hin noch her, da hilft nur zurück; einen Menschen ruft er dort nicht. Mit der Flasche drehte er sich bis zum 30.12. in 3 von 18 Fällen gar nicht erst vom Pfosten oder von der Wand in 0,42 m weg: Strahlen, die den Rand der eigenen Hand streifen, enden in der Luft, und der Filter merkte sich diese Punkte ([Entscheidung](../../../docs/decisions/2026-12-29-full-hands-l2.md)). Umdrehen kann er ab 0,53 m vor einer Wand, mit der Flasche braucht er mehr Platz.

## Zurück nach langem Stehen

Der STL-27L im Sockel sieht rundum auf 16 cm Höhe, mit sechs blinden Winkeln hinter Streben und Stegen. Der Roboter fährt 0,8 m vor und steht 90 s, etwa zum Greifen. Dann taucht hinter ihm etwas auf, und er soll zurück oder sich wegdrehen. Danach ist es weg, und er muss von selbst weiterfahren. In Klammern: so weit kam er, solange es da war.

| | ohne Last | Flasche rechts | Person nötig |
| --- | --- | --- | --- |
| nichts | (60 cm) | (60 cm) | nein |
| Beine 15 cm hinter ihm | 5.9 cm (8 cm) | 5.9 cm (8 cm) | nein |
| Beine 30 cm hinter ihm | 6.3 cm (23 cm) | 6.1 cm (23 cm) | nein |
| Stuhlbein 15 cm hinter ihm | 6.0 cm (8 cm) | 6.0 cm (8 cm) | nein |
| Stuhlbein im toten Winkel hinten | 4.9 cm (8 cm) | 4.7 cm (8 cm) | nein |
| Beine im toten Winkel hinten | 4.5 cm (8 cm) | 4.5 cm (8 cm) | nein |
| Schuhkarton hinter ihm | -12.0 cm X (60 cm) | -12.0 cm X (60 cm) | nein |
| Beine neben dem Heck | 2.5 cm (0°) | 1.7 cm (0°) | nein |
| Stuhlbein im toten Winkel neben dem Heck | 2.8 cm (14°) | 2.8 cm (14°) | nein |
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
| Einen halben Tag lang galt neben den Armen ein Rand, in dem der L2 nichts glaubte, zuerst 2,5 cm, dann 1,3 Grad | ein Pfosten hinter dem hängenden Arm und die Kante eines Bretts wurden beim Drehen berührt, und mit erhobenen Armen drehte er oft nur nach einer Seite. Genützt hat der Rand nichts, jetzt gibt es ihn nicht mehr |
| Fahren von Hand läuft am Haltespeicher vorbei, er merkte sich trotzdem den alten Weg | wäre an einem anderen Ort ins Unbekannte zurückgefahren |

## Grenzen

- Einfache Körper statt der genauen STEP-Form, ebener Boden, kein Schlupf. Der Scan des STL-27L kommt in einem Augenblick, nicht über eine Umdrehung verteilt.
- Glas, Spiegel und schwarze Flächen fehlen. Das misst Stufe D2.
- Wie unsauber der echte L2 an Kanten misst, weiß niemand. Angenommen ist der schlimmste Fall, gemessen wird es in Stufe D2 mit `messen luft`.
- Der nachgebildete Kollisionswächter hielt im Vergleich höchstens 1,3 cm neben dem echten von Nav2 (0,05 bis 0,5 m/s, Räder 17-mal je Sekunde).

Wiederholen: `python testfahrten.py alles <arm.urdf>` und nach jeder Änderung am Schutz `python testfahrten.py zufall <arm.urdf>` und `python testfahrten.py volle_haende <arm.urdf>`, für den harten Halt allein mit `--ohne-regler`, mit dem gemessenen Rauschen des echten L2 mit `--rauschen 0.007`, siehe [README](../README.md).
