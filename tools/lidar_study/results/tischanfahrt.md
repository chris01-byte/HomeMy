# Virtuelle Tischanfahrt

Stand 24.12.2026, Küchenzeile und Kommode vom 26.12.2026, Regale und Schränke vom 27.12.2026, am 28.12.2026 alles mit unsauberem L2 wiederholt, runde Tische und Abstellen vom 29.12.2026. Ein virtueller Roboter erledigt die ganze Aufgabe am Tisch: Er sucht die Kante, fährt hin, steht 90 s zum Greifen, fährt zurück, nimmt den Arm in „Tragen“, dreht sich um 180° und fährt ab. Treiber, Filter, Kantenmessung, Anfahrt und der ganze Schutz sind der echte Code aus [`src/homemy_l2`](../../../src/homemy_l2/README.md). Sensoren, Antrieb und Odometrie sind nachgebildet. Der Arm springt zwischen seinen festen Haltungen, das Greifen selbst wird nicht gerechnet. **Am echten Roboter ist nichts davon geprüft.**

Gebraucht werden 25 bis 30 cm zwischen Schulter und Kante, höchstens 3° schief. Das Greiffeld reicht 17 cm nach jeder Seite seiner Mitte.

## Zufällige Starts

Wie eine Navigation ihn abliefern könnte: 0,95 bis 1,60 m vor der Kante, bis 20 cm neben der Linie, bis 15° schief. Der gemeldete Gegenstand liegt bis 5 cm daneben, die Odometrie misst bis 3 % falsch, die Tische sind 0,72, 0,75 und 0,78 m hoch.

| Reihe | gelungen | Abstand zur Kante | schief, höchstens | neben der Mitte des Greiffelds | hin | zurück, drehen, abfahren |
| --- | --- | --- | --- | --- | --- | --- |
| 1 cm Messrauschen | 20 von 20 | 28.0 bis 28.5 cm | 0.6° | 9.6 cm | 14 bis 19 s | 31 s |
| 2 cm Messrauschen | 20 von 20 | 28.3 bis 29.5 cm | 1.8° | 9.8 cm | 14 bis 19 s | 32 s |
| 1 cm, gerade ab 72 cm und Abstand nach Höhe (26.12.2026) | 20 von 20 | 27.9 bis 31.4 cm | 1.0° | 5.5 cm | 14 bis 20 s | 31 s |

Keine Berührung und kein Ruf nach einer Person in allen 94 Fahrten. Am engsten wird es, während der Arm am Tisch arbeitet: 2.4 cm zwischen „Bereit“ und der Platte. Beim Hinfahren bleiben mindestens 7 cm, beim Zurückfahren 4 cm.

**Mit dem wirklichen Takt der Räder** (17 Meldungen je Sekunde statt 50, darauf wartet der Kollisionswächter) am 27.12.2026 wiederholt, 110 Fahrten: 20 von 20 am Tisch, 20 von 20 an Küchenzeile und Kommode, 70 von 70 Störfälle. Abstand, Schiefe und Rückweg sind dieselben: höchstens 0,7 cm neben dem Soll, 1,1° schief, 0,3 cm zur Seite bei den zufälligen Starts.

**Mit unsauberem L2** am 28.12.2026 wiederholt, 230 Fahrten: Neben jeder Kante endet jeder zweite Strahl irgendwo in der Luft, so schlimm, wie man es annehmen kann ([Entscheidung](../../../docs/decisions/2026-12-28-points-in-the-air-l2.md)). Es gelingen 40 von 40 an Tischen, 40 von 40 an Küchenzeile und Kommode, 40 von 40 in Regalen, 40 von 40 in Schränken mit offener Tür, alle im ersten Versuch, und 70 von 70 Störfälle. Höchstens 1,5° schief, hin in 11 bis 34 s, zurück, gedreht und abgefahren in 28 bis 33 s.

**Mit dem Tempo der echten Kette:** Seit dem 24.12.2026 abends steht der `velocity_smoother` davor (0,12 m/s vor, 0,05 m/s zurück, 0,25 rad/s), und die Kantenmessung zählt nur noch das, was zum Tisch gehört. Vorher waren mit bis zu 0,15 m/s ebenfalls alle gelungen.

## Gerade hin, gerade zurück

Der Halteriegel fährt genau den Weg zurück, den der Roboter gekommen ist. Der Arm hält dabei still und hat den Gegenstand oft noch über der Fläche, immer an Flächen über 0,79 m. Bis zum 26.12.2026 stellte sich HomeMY erst 0,50 m vor der Kante gerade hin, um bis zu 24°. Auf dem Rückweg wanderte der Gegenstand dort zur Seite, in 5 von 20 Fahrten um 12 bis 17 cm, zwischen allem, was sonst auf der Platte steht. Jetzt stellt er sich 0,72 m davor gerade und dreht danach nicht mehr:

| Reihe | gelungen | Gegenstand wandert über der Fläche zur Seite | hin |
| --- | --- | --- | --- |
| 40 zufällige Starts an Küchenzeile und Kommode, dieselben wie unten | 40 von 40 | höchstens 0,2 cm | 12 bis 22 s, vorher 10 bis 16 s |
| 20 zufällige Starts an Tischen, bei jedem zweiten hält der Arm still | 20 von 20 | höchstens 0,5 cm | 14 bis 20 s |

**Näher als 0,60 m dreht er nie.** Steht er am ersten Halt schief oder daneben, fährt er zurück und setzt neu an, höchstens dreimal, mit der Richtung der Kante, die er aus der Nähe gemessen hat. Bis zum Abend des 26.12.2026 drehte er beim dritten Mal noch bei 0,50 m, und jeder Versuch begann mit dem alten Fehler von weitem. In 120 zufälligen Anfahrten je Rauschen kam das nie vor: Gemessen stand er am ersten Halt höchstens 1,0° schief (1 cm Rauschen), 1,5° (1,5 cm) und 1,5° (2 cm). Sieht die Kante von weitem 8° schief aus, gab er früher nach drei Versuchen auf; jetzt steht er nach dem zweiten richtig, in 4 von 4 Fahrten.

**Behoben dabei:** Endet eine Vorderfront halb tief und halb hoch, war ihre Entfernung von weitem manchmal keine Zahl. Es fiel bei 2 cm Rauschen auf. Die Anfahrt rechnete 1,5 s lang damit weiter und stellte sich zu früh gerade.

## Küchenzeile und Kommode

Seit dem 26.12.2026 fährt HomeMY auch an Flächen bis 0,92 m und wählt den Abstand nach der Regel des Arms. 80 zufällige Starts, 0,85 bis 1,30 m vor der Kante, bis 20 cm neben der Linie, bis 15° schief. Die Fläche ist halb voll gestellt, 4 cm Überstand, Hängeschränke darüber. Der gemeldete Ort des Gegenstands liegt bis 5 cm daneben.

| Höhe | gelungen | Abstand, den der Arm will | Abweichung davon |
| --- | --- | --- | --- |
| 0,80 m | 16 von 16 | 31 bis 40 cm | 0,1 bis 0,7 cm |
| 0,85 m | 16 von 16 | 31 bis 43 cm | 0,1 bis 1,0 cm |
| 0,88 m | 16 von 16 | 40 bis 43 cm | 0,2 bis 0,9 cm |
| 0,91 m | 15 von 16 | 37 bis 43 cm | 0,4 bis 1,0 cm |
| 0,92 m | 16 von 16 | 37 bis 43 cm | 0,4 bis 1,0 cm |

Höchstens 0,7° schief und 8,2 cm neben der Mitte des Greiffelds, in 9 bis 18 s. Beim Hinfahren bleiben mindestens 14 cm, beim Zurückfahren 5,8 cm, und in 28 bis 34 s ist er zurück, gedreht und abgefahren.

Rauscht der L2 stärker als die angenommenen 1 cm, klappt es auch: je 15 von 15 Fahrten mit 1,5 und mit 2 cm, höchstens 1,8 cm neben dem Sollabstand. Mit 2 cm schaut er am ersten Halt vor einer Zeile von 0,91 oder 0,92 m bis zu 9 s, denn nur jede fünfte Wolke zeigt die Platte. Nach 10 s gäbe er auf. Wie stark der echte L2 rauscht, misst Stufe D2.

Der eine Fehlschlag lag am Platz: Für einen Gegenstand 24 cm hinter der Kante nannte die Regel 31 cm Abstand, von wo der Arm nur genau diese Tiefe erreicht. Die Haltung des Arms berührte die Platte um 6 mm. Seitdem zählen nur Plätze, von denen aus er 2 cm mehr und weniger erreicht. Die zweiten 40 Fahrten sind mit dieser Regel gefahren, alle gelungen.

Der Arm hat seit dem 27.12.2026 eigene Werte für 0,88 und 0,93 m (Arm-Repository b21ab3f). Damit noch einmal 40 Starts: 40 von 40, höchstens 1,0 cm neben dem Sollabstand, alle im ersten Versuch. An der Zeile von 0,92 m steht er jetzt 40 oder 43 cm davor.

**Gefundener Fehler:** Mit den ersten sechs Starts kam der Roboter fünfmal nicht mehr weg. Der Geschwindigkeitsglätter lässt jede Fahrt mit 5 mm/s auslaufen, und der Halteriegel fuhr dieses letzte Stück ebenso langsam zurück. So langsam rollend galt er als stehend, und sein Rückweg nahm kein Ende. Jetzt fährt er seinen Weg mit 5 cm/s zurück, gleich wie langsam er kam.

## Regale und Schränke

Seit dem 27.12.2026 nennt der Auftrag die Höhe des Bodens, hier bis zu 5 cm falsch. Gewürfelt sind die Höhe (0,56 bis 0,92 m), die Breite (Regale 33 bis 80 cm, Schränke 36 bis 100 cm), die lichte Höhe der Fächer (26 bis 42 cm), Tiefe und Inhalt aller Fächer, der Start wie bei der Küchenzeile und der gemeldete Ort des Gegenstands (bis 5 cm daneben). An den Schränken steht neben dem Arm eine Tür offen, 11 bis 49 cm neben dem Gegenstand. Alle anderen Türen sind zu, auch die von Nachbarschränken, und vier von fünf Schränken haben Griffe, die 5,5 cm vorstehen.

| Reihe | richtiges Fach, richtiger Platz, gerade zurück | Abstand zur Kante | Messung daneben | schief, höchstens | hin | zurück, drehen, abfahren |
| --- | --- | --- | --- | --- | --- | --- |
| Regale | 40 von 40 | 27,7 bis 42,6 cm | höchstens 0,5 cm | 1,6° | 12 bis 25 s | 28 bis 31 s |
| Schränke mit offener Tür | 40 von 40 | 27,9 bis 42,9 cm | höchstens 0,9 cm | 1,0° | 12 bis 33 s | 28 bis 33 s |

Alle im ersten Versuch. Am engsten bleiben 4,2 cm, vor den Griffen. Mit demselben Stand noch einmal: 10 von 10 Starts an Tischen, 10 von 10 an Küchenzeile und Kommode, 35 von 35 Störfälle. Danach kam dazu, dass er erst losfährt, wenn er sich nicht mehr dreht: noch einmal 24 von 24, je sechs an Schränken, Regalen, Tischen und hohen Flächen.

**Platz für den Arm.** Er braucht 35 cm zwischen Schulter und Tür, mit 30 cm geht es meistens, unter 25 cm greift er nicht:

| Platz neben der Schulter, 40 Schränke | HomeMY rückt bis zu 15 cm ab | bis zu 10 cm | er rückt nicht ab |
| --- | --- | --- | --- |
| mindestens 35 cm | 30 | 21 | 7 |
| 30 bis 35 cm | 7 | 9 | 5 |
| 25 bis 30 cm | 3 | 7 | 9 |
| weniger als 25 cm | 0 | 3 | 19 |

Er meldet dem Arm 1,2 bis 1,9 cm weniger, als wirklich frei ist, nie mehr.

Behobene Fehler:

| Fehler | Folge vorher |
| --- | --- |
| Rückwand und Dinge im Fach zählten zur Fläche | keine klare Höhe, er gab auf |
| Geschlossene Türen neben dem Fach und der Boden dahinter lagen für ihn auf einer Linie | Kante bis zu 17° schief |
| Dicht vor dem Schrank verdeckt dessen Seite den Boden bis auf 2 bis 5 cm | in 4 von 14 Fahrten gab er am Ziel auf. Jetzt misst er die Höhe einen halben Meter davor und sucht dann die Vorderkante, die dort endet |
| Er sah sich beim Fahren alle 80 gemerkten Wolken an, 0,3 s lang | rollte 5 cm zu weit und stand nach dem Rückweg 6° schief |
| Ein Griff hielt ihn wenige Millimeter zu früh auf | fuhr bis zu dreimal zurück und wieder hin, in 5 von 24 Fahrten an einem Schrank |
| Er fuhr los, während er sich noch gerade drehte | 5° schief unterwegs und erst 0,62 m vor der Kante wieder gerade, in der ganzen Simulation am Küchentisch |

**In der ganzen Simulation** (`tischfahrt.py schrank`): Neben einer offenen Schranktür verlor die Ortung das Vertrauen, und er kam in 4 von 5 Fahrten nicht mehr weg. Seit die Ortung offene Schränke kennt ([Entscheidung](../../../docs/decisions/2026-12-27-position-at-an-open-cupboard.md)), kommt er in 6 von 6 Fahrten von selbst weg und bis in den Flur.

## Runde Tische

Seit dem 29.12.2026 fährt HomeMY auch an runde Tische ([Entscheidung](../../../docs/decisions/2026-12-29-round-tables.md)). Als Kante gilt die Gerade quer zu ihm, die den Tisch vorn berührt. Gewürfelt sind der Durchmesser (0,6 bis 1,5 m), die Höhe (0,65 bis 0,78 m), der Arm, der Ort des Gegenstands (5 bis 20 cm hinter dem Rand, gemeldet bis 5 cm daneben) und der Start wie oben. Bei jedem vierten Tisch nennt der Auftrag die Höhe.

| Reihe | gelungen | Abstand zur Kante | Messung daneben | hin | Rest |
| --- | --- | --- | --- | --- | --- |
| ohne Stühle, Gegenstand bis 50° neben der Vorderseite | 32 von 32 | 27,6 bis 31,2 cm | höchstens 0,5 cm | 15 bis 30 s | keiner |
| 2 bis 4 Stühle, der nächste 60 bis 80° neben der Vorderseite, die Lehnen 5 bis 35 cm vor dem Rand | 33 von 36 | 27,7 bis 31,2 cm | höchstens 0,7 cm | 15 bis 27 s | 3 abgelehnt: Dort steht ein Stuhl, wo HomeMY hinmüsste |
| Gegenstand bis 100° neben der Vorderseite, Start schon ab 0,70 m | 31 von 32 | 27,2 bis 31,4 cm | höchstens 0,6 cm | 12 bis 34 s | einmal am ersten Halt abgelehnt: 37 cm hinter der Kante, der Arm reicht 26 cm |
| der Arm bekam ihn nicht, derselbe Auftrag noch einmal, 0 bis 2 Stühle | 24 von 24 | 27,6 bis 31,7 cm | höchstens 0,6 cm | 36 bis 62 s, beide Male zusammen | keiner |

Alle ohne Berührung. Meistens dreht er sich nur und fährt gerade hin, höchstens 54° musste er um den Tisch herum. In den ersten beiden Reihen lag der Gegenstand danach jedes Mal so nah hinter der Kante, dass der Arm ihn von dort erreicht, in der dritten 29-mal von 31. Zweimal waren es bis zu 2 cm zu viel, weil der gemeldete Ort nicht stimmte. Dann misst der Arm nach, und HomeMY kommt noch einmal ([Regel 6](../../../contracts/ros/table-approach.md#rules-for-the-caller)).

**Wo der Arm hinsieht:** Weicht der Rand dort zurück, wo die Hand hindurch muss, sieht die Handkamera nur den fernen Boden, und der Arm bleibt stehen. Das hat die Arm-Sitzung am 29.12.2026 gerechnet. Seitdem fährt HomeMY so weit herum, bis die Mitte des Tisches höchstens 25° außen oder 40° innen neben dem Gegenstand liegt. Vorher lag sie bei 19 von 96 Ankünften weiter daneben, jetzt noch bei 9, und bis auf eine um höchstens 6°, weil der gemeldete Ort bis 5 cm falsch ist. An der einen lag der Gegenstand 8 cm neben der Tischmitte, dort ist jede Richtung gleich gut. Fehlt der Platz zum Herumfahren, fährt er erst ein Stück zurück.

**Der zweite Versuch** beginnt 68 cm vor der Kante. Die Mitte des Tisches lag vorher bis 31° neben dem Gegenstand, danach in 20 der 24 Fahrten höchstens 7°. Zweimal ging es wegen eines Stuhls nicht näher als 21 und 29°.

**Zwischen Stühlen stimmt auch das Nein:** Nachgerechnet gab es bei keinem der abgelehnten Tische eine Richtung, in der HomeMY 40 cm nach beiden Seiten frei gehabt hätte. Mit dem anderen Arm ginge es an zwei der drei Tische, denn dann steht HomeMY auf der anderen Seite des Gegenstands.

**Rauscht der L2 doppelt so stark** (2 cm), gelingen 12 von 12 Fahrten ohne Stühle und 15 von 16 mit Stühlen, höchstens 1,1 cm daneben gemessen. Am letzten Tisch gab es keinen freien Weg.

Behobene Fehler:

| Fehler | Folge vorher |
| --- | --- |
| Zwei Stuhllehnen links und rechts sind so hoch wie der Tisch, und dahinter ist er zu sehen: Sie galten als gerade Kante | mal rund, mal gerade: In einer von 32 Fahrten irrte er zwei Minuten lang davor herum |
| Lag die Tischmitte weit neben ihm, sah er nur die Seite des Tisches und hielt sie für gerade | dasselbe |
| Ob etwas im Weg steht, prüfte er in Richtung des Gegenstands und nicht dort, wo er hinfahren wollte | lehnte 3 von 12 Tischen mit Stühlen grundlos ab |
| Ein Stuhlbein bis 12 cm vor der Kante galt als frei, wie der Griff einer Schranktür | blieb 9 cm zu früh stehen und gab nach einer Minute auf |
| Erst was 15 cm hinter der Kante liegt, galt als Platte. Bei einem kleinen runden Tisch ist das nur noch die Mitte | bei doppeltem Rauschen fand er einen von 9 Tischen zwischen Stühlen nicht. Jetzt genügen dort 0,3 Halbmesser |

**An geraden Kanten ist alles wie vorher:** noch einmal je 40 von 40 an Tischen, an Küchenzeile und Kommode, in Regalen und in Schränken mit offener Tür, mit denselben Starts wie am 28.12.2026. Abstand, Schieflage und Dauer sind dieselben.

## Etwas abstellen

Seit dem 29.12.2026 fährt HomeMY auch mit vollem Greifer an einen Tisch (`tischanfahrt.py abstellen`). Er steht dann immer 42 cm vor der Kante, die Arm-Sitzung hat 39 bis 44 cm vorgegeben. In der Hand ist eine Flasche, eine Tasse oder eine Dose, bis 40° von oben gegriffen. Gewürfelt ist alles andere wie in den Reihen oben, ab 0,61 m Höhe. Am Standplatz hört der Arm 3 s lang zu, dann steht der Gegenstand auf der Fläche, der Arm hängt, und HomeMY fährt gerade zurück, dreht sich und fährt ab.

| Reihe | steht richtig | Abstand zur Kante | schief, höchstens | hin | der Arm hört genug, um anzufangen |
| --- | --- | --- | --- | --- | --- |
| Tische | 15 von 15 | 41,4 bis 42,0 cm | 0,9° | 12 bis 18 s | 15 von 15 |
| Küchenzeile und Kommode | 15 von 15 | 42,0 bis 42,6 cm | 0,5° | 12 bis 20 s | 15 von 15 |
| runde Tische | 15 von 15 | 41,1 bis 42,2 cm | 0° | 13 bis 27 s | 15 von 15 |
| Regale | 14 von 14 | 40,8 bis 41,8 cm | 1,6° | 13 bis 20 s | 14 von 14 |
| Schränke mit offener Tür | 14 von 14 | 41,3 bis 43,6 cm | 0,7° | 12 bis 50 s | 12 von 14 |

Keine Berührung, kein Ruf nach einer Person. Beim Hinfahren bleiben mindestens 10 cm, beim Zurückfahren 18 cm. Bis auf die beiden Schränke, an denen der Arm zu wenig hört, gelang alles im ersten Versuch.

**Mit der ganzen Software** in der eigenen Testwohnung, zweimal von Tisch zu Tisch: [`src/homemy_l2/README.md`](../../../src/homemy_l2/README.md#table-approach).

**Die Hand verdeckt etwas.** Drei Dinge waren dafür zu ändern:

| Gefunden | Folge vorher | Jetzt |
| --- | --- | --- |
| Strahlen, die Hand oder Flasche nur streifen, enden daneben in der Luft | HomeMY hielt das für eine offene Tür und wich 11 cm aus, 8 bis 15 s umsonst | Solche Punkte kommen nicht mehr in die Wolke, mit der gemessen wird |
| Aus weniger als 80 cm Abstand verdeckt eine Flasche jeden zehnten Platz neben ihm | der Arm hörte nichts über den Platz und wäre stehen geblieben | HomeMY fährt einmal zurück und kommt mit mehr Anlauf neu |
| Wo der Schatten der Hand auf der Fläche endet, schien sie erst zu beginnen, 2 bis 3 cm zu weit weg | Kante an schmalen Böden bis 7° schief, zweimal 12 und 15° | Solche Streifen zählen nicht, und eine andere Kante als die angefahrene meldet er nicht |

**Kante für den Arm, auch beim Greifen.** Neu geprüft ist, ob der Arm die gemeldete Kante annimmt. Er tut es nur, wenn sie auf 3 cm genau bekannt ist. 120 Plätze an Regalen und Schränken, je 60 mit leeren Händen 28 cm davor und mit vollen 42 cm davor:

| | leere Hände, Regale | leere Hände, offene Schränke | volle Hand, Regale | volle Hand, offene Schränke |
| --- | --- | --- | --- | --- |
| vorher | 19 von 30 | 17 von 30 | 18 von 30 | 17 von 30 |
| jetzt | 30 von 30 | 28 von 30 | 29 von 30 | 25 von 30 |

HomeMY meldete die Kante dort, wo seine Mittellinie sie trifft. Ein Boden in einem Schrank liegt aber oft einen halben Meter daneben, und so weit verlängert ist eine Kante nur auf 2 cm bekannt. Jetzt meldet er den Punkt, an dem er sie sieht, dort auf 5 mm genau. Außerdem zählt, dass er im Stand sechs Wolken zusammennimmt. In keinem der 120 Fälle war die Kante weiter weg gemeldet, als der Arm es einplant.

**Zum Greifen fährt er wie vorher** (am selben Abend wiederholt): 12 von 12 an Tischen, 12 von 12 an Küchenzeile und Kommode, 16 von 16 an Regalen, 16 von 16 an Schränken mit offener Tür, 26 von 28 an runden Tischen. An den zwei übrigen steht wie vorher ein Stuhl, wo er hinmüsste.

**Vor offenen Schränken** verdeckt die volle Hand manchmal den ganzen Boden, wenn HomeMY dort steht. Dann sagt er dem Arm nichts, und der Arm bleibt stehen.

**Wie viel Platz braucht der Arm?** Aus 42 cm stellt er überall 5 bis 14 cm hinter der Kante ab, von 20 cm außen bis 10 cm innen neben der Schulter (gerechnet mit `abstellen.py` der Arm-Sitzung). Neben einer Wand braucht er dafür 40 cm neben der Schulter und 10 cm nach hinten, oder 35 und 30 cm. Er muss am Gegenstand in seiner Hand vorbei hinsehen, das ist enger als der Weg allein (Arm-Sitzung, 30.12.2026).

Deshalb rückt HomeMY zum Abstellen schon ab, wenn weniger als 42 cm neben der Schulter frei sind, beim Greifen erst unter 37 cm. An 40 Wänden, 13 bis 43 cm neben dem Platz, bleiben so in 26 Fällen mindestens 40 cm, vorher in 7. Nach dem Maß der Arm-Sitzung reicht es wie vorher in 34 Fällen, jetzt mit mehr Reserve. Steht die Wand näher als 17 cm am Platz, reicht es nicht: Weiter als 15 cm rückt er nicht ab, denn dann käme der Arm nicht mehr hin.

## Jemand tritt neben ihn

Was neben und hinter den Schultern liegt, weiß HomeMY nur vom Heranfahren. Seit dem Abend des 27.12.2026 achtet der kleine LiDAR im Sockel darauf, ob dort danach jemand hintritt. Gerechnet sind 3000 Anfahrten mit Umwegen, bis zu 3 % falscher Odometrie und bis zu vier Möbeln am Weg. Danach kommt jedes Mal ein Mensch aus einer zufälligen Richtung und bleibt neben oder hinter dem Roboter stehen. Der LiDAR misst dabei so unruhig, wie es ein echter könnte: 1 cm Rauschen, neben Kanten endet jeder zweite Strahl irgendwo in der Luft dahinter, und jeder zwanzigste kommt gar nicht zurück. Das ist angenommen, gemessen ist er noch nicht.

| | Ergebnis |
| --- | --- |
| Fehlalarme, bevor jemand kommt | 0 in 90 000 Umläufen |
| Körper nirgends in dem Platz, der dem Arm gemeldet wird | 2996 von 3000 |
| Die übrigen 4 | erst mehr als 60 cm neben der Mitte des Roboters. Dort ist der Arm selten: höchstens 71 cm, meistens unter 36 cm |
| So viel kleiner als nötig ist der gemeldete Platz | im Mittel 15 cm, in 9 von 10 Fällen höchstens 25 cm |
| Doppeltes Rauschen, jede Kante mit Punkten in der Luft, jeder siebte Strahl verloren (300 Anfahrten) | 0 Fehlalarme, 299 von 300 |
| Rechenzeit | 0,5 ms je Umlauf |

Ohne die Regel, dass sechs Strahlen nebeneinander auf ihn treffen müssen, gab es mit diesem LiDAR in 3 von 100 Umläufen Fehlalarm.

**In der ganzen Simulation am Küchentisch** (`tischfahrt.py daneben`): Vorher hört der Arm auf beiden Seiten 80 cm. Jemand kommt durch die Küchentür und bleibt 69 cm links neben der Mitte des Roboters stehen, der Arm hört links 41 bis 43 cm. Er geht wieder, der Arm hört 80 cm. Gefragt hat auch das Leseprogramm des Arms selbst (58f0805).

**Grenze:** Eine Strebe im Sockel verdeckt schräg hinter jeder Schulter einen 14° breiten Streifen. Wer dort hineingeht, wurde vorher daneben gesehen und gilt bis zu eine Minute lang als anwesend. Unbemerkt bleibt nur, wer genau in diesem Streifen von weitem herankommt. Eine Hand, die jemand von weiter weg hereinstreckt, sieht der kleine LiDAR nicht.

Wiederholen: `test_newcomers.py` rechnet bei jeder Prüfung die ersten 24 davon, dieselbe Funktion `visit` nimmt jede Zufallszahl.

## Knappe Starts und Störfälle

Am 28.12.2026 mit unsauberem L2 neu gerechnet, jeder Fall zweimal: 70 von 70 wie gewünscht. Am 29.12.2026 mit den runden Tischen noch einmal, 82 von 82, und am Abend mit dem Abstellen und einem Zimmer ringsum 80 von 82: Mit dem Arm in „Bereit“ kommt er nicht mehr hin, siehe unten. In jeder zweiten Fahrt hält der Arm den Gegenstand still, statt in „Tragen am Tisch“ zu gehen.

| Fall | Ergebnis | Dauer |
| --- | --- | --- |
| gerade davor | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.4° | 17 s hin |
| nur 0,75 m davor, 20 cm daneben | ganze Aufgabe gelungen, 28.3 bis 31.3 cm, höchstens 0.6° | 25 s hin |
| nur 0,65 m davor, 10 cm daneben | ganze Aufgabe gelungen, 28.4 bis 28.5 cm, höchstens 0.1° | 24 s hin |
| 40 Grad schief | ganze Aufgabe gelungen, 28.1 bis 28.2 cm, höchstens 0.3° | 20 bis 21 s hin |
| 35 cm daneben | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.3° | 22 s hin |
| Tisch 0,60 m hoch | ganze Aufgabe gelungen, 28.1 bis 28.2 cm, höchstens 0.1° | 16 bis 17 s hin |
| Tisch 0,79 m hoch | ganze Aufgabe gelungen, 30.9 bis 31.0 cm, höchstens 0.3° | 16 bis 17 s hin |
| Gegenstand an der linken Tischecke | ganze Aufgabe gelungen, 28.0 bis 28.2 cm, höchstens 0.6° | 17 s hin |
| Gegenstand an der rechten Tischecke | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.5° | 17 s hin |
| Vase und Teller am Tischrand | ganze Aufgabe gelungen, 28.3 bis 28.3 cm, höchstens 0.4° | 16 bis 17 s hin |
| Tischdecke hängt 20 cm herunter | ganze Aufgabe gelungen, 28.7 bis 28.8 cm, höchstens 0.4° | 16 bis 17 s hin |
| Kante sieht von weitem 8° schief aus | ganze Aufgabe gelungen, im zweiten Versuch, 28.2 bis 28.3 cm, höchstens 0.2° | 41 bis 42 s hin |
| Küchenzeile sieht von weitem 8° schief aus | ganze Aufgabe gelungen, im zweiten Versuch, 40.1 bis 40.5 cm, höchstens 0.4° | 40 bis 48 s hin |
| Person tritt für 6 s dazwischen | ganze Aufgabe gelungen, 28.5 bis 28.5 cm, höchstens 0.3° | 24 s hin |
| Netzwerkkabel 2 s ab, beim Fahren | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.2° | 22 s hin |
| Netzwerkkabel 2 s ab, beim Kriechen | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.4° | 22 s hin |
| L2 startet neu, 40 s | ganze Aufgabe gelungen, 28.2 bis 28.4 cm, höchstens 0.5° | 60 s hin |
| Scan vom Sockel fehlt 5 s | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.4° | 17 s hin |
| schwache Bremse 0,25 m/s², 0,25 s | ganze Aufgabe gelungen, 27.1 bis 27.2 cm, höchstens 0.6° | 17 s hin |
| Odometrie 10 % falsch | ganze Aufgabe gelungen, 28.6 bis 28.7 cm, höchstens 0.4° | 17 bis 18 s hin |
| Person steht 10 s hinter ihm | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.4° | 17 s hin |
| Scan fehlt beim Zurück 8 s | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.4° | 17 s hin |
| Stuhl steht davor | lehnt ab: etwas steht vor der Kante, steht 130 cm davor | 12 s |
| Küchenzeile 0,92 m, leer | ganze Aufgabe gelungen, 40.2 bis 40.3 cm, höchstens 0.3° | 15 s hin |
| Küchenzeile 0,92 m, 1,3 m davor, 15 Grad schief | ganze Aufgabe gelungen, 40.3 bis 40.4 cm, höchstens 0.7° | 14 bis 15 s hin |
| Küchenzeile, Kühlschrank gleich daneben | ganze Aufgabe gelungen, 40.3 bis 40.4 cm, höchstens 0.2° | 15 s hin |
| Kommode 0,85 m, 80 cm breit | ganze Aufgabe gelungen, 37.1 bis 37.1 cm, höchstens 0.6° | 15 bis 16 s hin |
| offene Schublade in der Küchenzeile, 30 cm weit | lehnt ab: die Stelle liegt außer Reichweite, steht 51 cm vor der Schublade | 8 bis 9 s |
| Anrichte 0,96 m | lehnt ab: keine Tischplatte, steht 130 cm davor | 12 s |
| Gegenstand 45 cm hinter der Kante | lehnt ab: die Stelle liegt außer Reichweite, steht 51 cm davor | 11 bis 12 s |
| Wand statt Tisch | lehnt ab: keine Tischplatte, steht 130 cm davor | 12 s |
| runder Tisch, 1,2 m und 0,6 m (29.12.2026) | ganze Aufgabe gelungen, 27.8 bis 28.3 cm | 17 bis 20 s hin |
| runder Tisch, Gegenstand 60° neben der Vorderseite | ganze Aufgabe gelungen, 27.9 cm, um 10° herum | 23 bis 24 s hin |
| runder Tisch, Gegenstand in der Mitte, 60 cm hinter dem Rand | lehnt am ersten Halt ab: außer Reichweite, steht 51 cm davor | 28 s |
| runder Tisch, Person tritt für 6 s dazwischen | ganze Aufgabe gelungen, 28.1 bis 28.2 cm | 25 s hin |
| runder Tisch, ein Stuhl steht genau davor | sucht eine freie Seite, lehnt dann ab, keine Berührung | 25 bis 27 s |
| ovaler Tisch, 1,8 x 1,0 m, lange Seite | ganze Aufgabe gelungen, 28.5 bis 28.6 cm | 17 s hin |
| Arm schon beim ersten Halt in „Bereit“ | bleibt 38 bis 41 cm davor stehen und gibt nach einer Minute auf: Die vorgestreckte Hand käme der Dose zu nah. Bis zum 29.12.2026 stand er 33 cm davor, denn was die Hand verdeckte, vergaß der L2 | 73 bis 77 s |
| Arm schon beim ersten Halt in „Kamera vorn“ | ganze Aufgabe gelungen, 28.0 bis 28.1 cm, höchstens 0.4° | 17 s hin |
| Rechner stockt: Wolken fehlen 3 s | ganze Aufgabe gelungen, 28.1 bis 28.2 cm, höchstens 0.3° | 22 s hin |

## Ein Tisch, den er nicht kennt

Vor jedem Auftrag fährt HomeMY zuerst vom Tisch weg, falls er an einem steht. Kennt er keinen, sieht er nach. In zwei Wohnungen der
[Gegenprobe](../../fahrsimulation/gegenprobe/README.md) hielt er dabei etwas **neben** sich für einen Tisch vor sich: Windelkartons 29 cm
neben seiner Mitte (w2_4) und die Ecke des Küchentischs (w5_4). Den Abstand maß er zu einer Kante ohne Ende, und sein eigener Rückweg führte
an ihr entlang. So wartete er dreimal eine Minute, der Auftrag war gescheitert, und der nächste auch, denn die Kante hatte er sich gemerkt.

Seit dem 29.12.2026 zählt nur, was bis auf 25 cm an seine Mitte heranreicht und vor seiner eigenen Vorderkante beginnt. Kommt er 3 s lang
nicht weiter weg, sieht er von dort noch einmal nach. Nach 20 s überlässt er den Rest der Navigation. Merken tut er sich nur Tische, zu
denen er selbst gefahren ist.

**Mit der ganzen Software** neben den Windelkartons, von Hand dorthin gefahren, dann der Auftrag „Fahre ins Wohnzimmer“ (4 m): vorher 117 s,
davon 61 s Warten vor dem vermeintlichen Tisch, jetzt 52 s. In der Gegenprobe selbst war der Auftrag nach 189 s gescheitert.

An 60 zufälligen Stellen in den 24 Wohnungen, je 3 bis 20 cm neben etwas und mit einem Möbel in Tischhöhe vor oder schräg vor ihm:

| | vorher | jetzt |
| --- | --- | --- |
| vermutet einen Tisch | 12 | 6 |
| kommt nicht weiter (nach 30 s) | 5, darunter der Küchentisch aus w5_4 | 0 |
| braucht dafür | 10 s und länger | 4 bis 11 s |
| fährt rückwärts, alle Stellen zusammen | 4,9 m | 0,8 m |

Einen echten Tisch darf er darüber nicht übersehen. Nach einem Neustart steht er an seinem Standplatz und weiß es nicht mehr:

| Je 36 Stellen | vorher erkannt | jetzt |
| --- | --- | --- |
| Tisch, Küchenzeile und Kommode, runder Tisch | 108 von 108 | 108 von 108 |
| Regalfach | 23 | 23 |
| Schrank mit offener Tür | 7 | 5 |

An Regal und Schrank sieht er ohne die Höhe des Bodens oft keine Kante. Dann dreht ihn die Navigation dort, und der Riegel hält die Arme 3 cm
davor an. Das gilt nur nach einem Neustart des Rechners. Startet bloß das Tischprogramm neu, kennt es seinen Tisch noch.

Wiederholen: `python wegfahren.py stellen|zufall|neustart <arm.urdf>`.

## Was die Simulation gezeigt hat

- **Der Arm darf erst am Tisch hoch.** Hebt er schon beim ersten Halt in „Bereit“, hält der Schutz den Roboter 38 bis 41 cm vor der Kante auf: Die Hand käme dem Gegenstand auf der Platte zu nah. Hängend oder in „Kamera vorn“ kommt er an.
- **22 cm zurück genügen nicht zum Wegdrehen.** Dort (0,50 m vor der Kante) kann er sich mit einem Gegenstand in „Tragen“ zur anderen Seite nur 16° drehen. Ab 0,58 m ist er nach beiden Seiten frei. Er fährt deshalb 0,68 m weit zurück, der Arm bleibt so lange in „Tragen am Tisch“.

Behobene Fehler:

| Fehler | Folge vorher |
| --- | --- |
| Die Kante wurde nur geradeaus gesucht | bei 40° schiefem oder 35 cm versetztem Start nicht gefunden |
| Der Haltespeicher zählte rückwärts gefahrene Strecke nicht mit | rief nach dem Zurückfahren grundlos nach einer Person |
| Er fuhr Drehungen auf der Stelle beim Zurückfahren einzeln zurück | Rückweg nach Hin- und Herdrehen aufgebraucht |
| Ein runder Tisch galt als gerade Kante | mehrere vergebliche Anläufe |
| Einzelne Messungen zeigen einen runden Tisch gerade, vier davon genügten zum Losfahren | fuhr in 8 von 16 Anläufen los und irrte minutenlang davor herum. Seit dem 29.12.2026 fährt er dort hin, siehe [runde Tische](#runde-tische) |

## Grenzen

- Anderen Dingen auf dem Tisch weicht der Arm hier nicht aus, das ist Sache seiner Bahnplanung. In einem ersten Aufbau stand die Vase im Weg des Arms, und er berührte sie in beiden Fahrten (bis 1,2 cm tief). Diese zwei Fahrten sind oben nicht mitgezählt. Danach stand die Vase neben seinem Weg.
- Der Tisch steht still und ist ein Kasten mit Beinen. Glasplatten fehlen, das misst Stufe D2.
- Ein Stuhl vor dem Platz beendet die Anfahrt mit einer Begründung. Einen anderen Platz muss der Planer wählen.
- Lage der Räder, Bremse und Reaktion sind Annahmen (0,5 m/s², 0,1 s).
- In der ganzen Simulation, mit den echten Programmen und einer Küche voller Möbel, fährt [`tischfahrt.py`](../tischfahrt.py); Ergebnisse in [`src/homemy_l2/README.md`](../../../src/homemy_l2/README.md#table-approach). Dort zeigte sich, was hier fehlte: Hier steht der Tisch immer frei im Raum.

Wiederholen: `python tischanfahrt.py alles <arm.urdf>`, mit `roboterarm_planning` aus dem Arm-Repository in `PYTHONPATH`.
