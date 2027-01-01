# homemy_navigation

Standort und Wegplanung von HomeMy.

**Stand:** in der Simulation geprüft: Kartieren mit slam_toolbox, Umschalten auf die gespeicherte Karte mit AMCL, Selbstfinden nach dem Versetzen, Fahren mit Nav2. Am Roboter nie gelaufen.

## Lokalisierungs-Manager

`localization_manager` ist der einzige Bediener von slam_toolbox, Kartenserver und AMCL (alle drei sind Lifecycle-Knoten):

| Lage | slam_toolbox | Kartenserver und AMCL |
| --- | --- | --- |
| Kartiermodus aktiv | aktiv; jede Kartierfahrt beginnt eine neue Karte | aus |
| Jemand fährt von Hand, ohne neue Karte (`drive` in der App) | wie vorher | wie vorher: Die Karte bleibt, AMCL verfolgt die Lage weiter |
| Kartiermodus beendet, Karte nicht gespeichert | angehalten, seine Karte bleibt sichtbar | aus |
| Karte gespeichert (gespeicherte Version = Live-Karte) | aus | Kartenserver lädt genau diese Version; AMCL startet an der letzten SLAM-Lage |
| Start mit gespeicherter Karte | aus | neueste gespeicherte Version; AMCL startet an der zuletzt gesicherten Lage, wenn sie zu genau dieser Karte gehört; passt sie nicht, sucht der Roboter die ganze Karte ab |

**Nach einem Absturz** kommen AMCL, Kartenserver und slam_toolbox leer zurück. Der Manager sieht jede Sekunde nach und richtet sie wieder ein; AMCL bekommt die letzte bekannte Lage plus den Weg der Räder seitdem. Ist er selbst abgestürzt, übernimmt er die Lage von AMCL, das weiterlief. Stürzt slam_toolbox während einer Kartierfahrt ab, ist seine Karte weg: Der Kartiermodus endet mit `map_lost`, damit es der Mensch merkt, und die Karte bis dahin lässt sich noch speichern ([Entscheidung](../../docs/decisions/2026-12-26-every-program-comes-back.md)).

Im Stand rechnet AMCL nur auf Anfrage nach. Nach dem Setzen der Startlage fordert der Manager deshalb bis zu 30 Nachrechnungen an (`request_nomotion_update`), damit der Scan die Lage bestätigt oder widerlegt. Die gesicherte Lage gilt als genau (15 cm, 8°), weil sich ein ausgeschalteter Roboter nicht bewegt.

## Selbstfinden in der Karte

Der Roboter kann jederzeit verschoben oder getragen werden. Passt der Scan nicht zur vermuteten Lage, oder ist gar keine Lage bekannt, sucht der Manager die ganze Karte ab:

1. Auslöser: Der Standort ist seit 5 s nicht sicher, und der Roboter steht (aus `/odom`). Ohne bekannte Lage beginnt die Suche sofort.
2. Suche: Für alle freien Kartenstellen und alle Blickrichtungen wird bewertet, wie gut der aktuelle Scan zu den Wänden der Karte passt und ob die Strahlen durch freien Raum laufen. Erst grob (etwa 10 cm, 5°), dann fein um die besten Stellen. Der Code ist aus Amadeus übernommen (`global_scan_matcher.py`, Commit `05439c7`), samt Tests.
3. Annahme: Die Stelle muss hervorstechen, und zwei Suchen auf verschiedenen Scans müssen dieselbe liefern (20 cm, 8°). Je weniger vom Scan zur Karte passt, desto größer muss der Vorsprung vor der nächsten anderen Stelle sein: 5 %, wenn 95 % passen, 10 % bei 85 % und 17,5 % bei 70 %. Darunter gilt sie nicht. **Ausnahme:** Passt der Scan nirgends besser als dort, wo der Roboter zuletzt stand (30 cm, 15°), steht er dort; dann genügen 60 %. So hilft es ihm, wenn beim Einschalten ein Stuhl oder ein Mensch vor ihm steht.
4. Dann startet AMCL dort. „Standort sicher“ meldet er, wenn dort so viel passt wie bei der Suche, höchstens verlangt er die üblichen 80 %.
5. Ohne Ergebnis nach fünf Versuchen: 10 s Pause, dann von vorn. Nichts rastet ein. Solange meldet der Roboter „nicht lokalisiert“ und nimmt keine Fahrt an.

Die Suche bewegt den Roboter nicht. In der Testwohnung dauert ein Durchgang etwa 2,5 s.

**Abweichungen von Amadeus:**

- Amadeus verlangt 85 % Übereinstimmung und 15 % Vorsprung. In der rechteckigen Küche der Testwohnung lehnte das richtige Treffer ab, weil dort die um 180° gedrehte Lage etwa 90 % des Scans erklärt. Gerechnet an 600 Suchen von 120 Orten in drei Wohnungen, ohne und mit Stuhl, Mensch oder Schrank vor dem Roboter: Falsche Stellen passten bis zu 89 %, lagen aber fast nie mehr als 7 % vorn. Mit 85 % und 5 % wurden 77 % der richtigen und drei falsche angenommen, mit der Regel oben 83 % und keine falsche. Ein völlig symmetrischer Raum wird weiterhin abgelehnt. Die Werte stammen aus der Simulation und müssen an einer echten Karte bestätigt werden.
- Als mögliche Stellen gelten alle, an denen `base_link` mindestens 12 cm Abstand zur nächsten nicht freien Zelle hat, statt 40 cm. Bei HomeMy liegt `base_link` nur 11 cm hinter der Vorderkante; ein Roboter dicht vor einer Wand muss gefunden werden.
- Die Schrittweite der groben Suche richtet sich nach dem Kartenraster.

**Geprüft in der Simulation (19.11.2026):**

- Die Suche allein, auf einer aus der Testwohnung erzeugten Karte: 17 Lagen, Fehler höchstens 4,5 cm und 1,8°.
- Der ganze Ablauf auf einer von slam_toolbox gebauten Karte: Der Roboter wurde ausgeschaltet an sechs Stellen in vier Räumen gesetzt. Er fand sich jedes Mal mit zwei Suchläufen wieder, etwa 20 s nach dem Start, mit 5 bis 9 cm Fehler, ohne sich zu bewegen. Im Ende-zu-Ende-Test fährt er danach in einen anderen Raum.

An einer echten Karte ist das nicht geprüft.

**Grenzen:** In einem Raum, der von jeder Stelle gleich aussieht (leerer symmetrischer Raum, langer Flur), findet die Suche nichts Eindeutiges. Dann hilft es, den Roboter an eine markantere Stelle zu stellen. Ein falscher Treffer kann den Roboter nicht in ein Hindernis fahren: Der Hindernisschutz der Bewegungsfreigabe nutzt die Kartenlage nicht, und die Prüfung „Standort sicher“ vergleicht beim Fahren weiter Scan und Karte.

**„Standort sicher“** (`/homemy/localization/ready`, 5 Hz) meldet er nur, wenn AMCL sicher ist **und** mindestens 80 % der LiDAR-Endpunkte höchstens 15 cm neben einer belegten Kartenzelle liegen; zum Halten reichen 60 %. Das ist die Lehre aus Amadeus: Dort meldete AMCL einmal sicher eine Lage, die 1,95 m falsch war. Die letzte sichere Lage sichert er alle 2 s, gebunden an den Fingerabdruck der Karte.

**Vor einem offenen Schrank** passt nur noch die Hälfte des Laserbilds: Bei der Kartierfahrt war er zu, die Karte kennt sein Inneres nicht, und die Türen stehen im Raum. HomeMy traute dort seiner richtigen Lage nicht mehr und kam nicht wieder weg (Fund der L2-Sitzung, 27.12.2026). Deshalb zählt dann nur, was auf bekanntem Boden liegt, falls das mindestens die Hälfte der Punkte ist: 65 % genügen zum Halten, 75 % zum Wiederfinden.

| Es passen | alle Punkte | nur bekannter Boden |
| --- | --- | --- |
| richtige Lage, 1,1 bis 0,3 m vor dem Schrank, eine oder zwei Türen offen | 54 bis 90 % | 77 bis 98 % |
| dieselbe, daneben ein Mensch und ein Wäschekorb | 44 bis 63 % | 66 bis 74 % |
| falsche Lagen, die das Halten schaffen (10590 in drei Wohnungen) | 1 bis 6 % | 5 bis 11 % |
| falsche Lagen, die das Wiederfinden schaffen | höchstens 0,1 % | 1 bis 3 % |

Eine falsche Lage geht dort also leichter durch. Drei Dinge fangen das ab:

1. Es gilt nur, wo er schon wusste, wo er steht, nicht nach der Suche in der ganzen Karte.
2. **Die Räder wachen über AMCL.** Von der letzten Stelle an, an der 80 % passten, und zwar nicht schlechter als dort, wo ihn die Räder sahen, rechnet er mit den Rädern weiter. (Ohne diesen Zusatz wanderte AMCL in kleinen Schritten davon: Nach jedem passte es noch gut genug.) Weicht AMCL mehr als 10 cm oder 5° davon ab (dazu 3 cm und 1,5° je Meter), vergleicht er das Laserbild an beiden Lagen, nur auf Boden, den beide kennen. Passt es bei den Rädern klar besser, setzt er AMCL dorthin zurück, das dauert 1 bis 2 s. Passt es bei AMCL nicht schlechter, sind die Räder gerutscht, und er zählt von dort weiter. Dazwischen wartet er, bis es klar ist. In 1080 gerechneten Vergleichen lag er nie falsch.
3. Passt im Stand selbst auf bekanntem Boden zu wenig, vergleicht er das Laserbild mit dem vom Anfang des Halts: Sieht rundherum alles anders aus, hat ihn vielleicht jemand weggetragen, und er sucht sich neu. Der Vergleich bemerkte alle 10590 falschen Lagen.
4. **Rutschen die Räder durch,** etwa wenn an einer Schwelle die Lenkrollen klemmen, sagen ihm die Laserbilder, wie weit er wirklich gekommen ist (30.12.2026). Das L2-Programm legt jedes Bild auf ein früheres (`/l2/footing`, nach 11 Minuten 2,6 cm daneben, die Räder 77 cm); zur Kontrolle vergleicht er das jetzige Bild mit dem von der Stelle, an der er hierher kam. Alle Bilder zeigen die Wohnung von heute; ein Türblatt, das anders steht als auf der Karte, täuscht sie nicht. Schon ab 4 cm rückt er AMCL zurecht, ohne anzuhalten. Vorher lief die Lage in einer Tür 10 bis 45 cm voraus, und erst 10 bis 15 s später rückte sie der Vergleich mit der Karte zurecht, manchmal auch falsch. Wer sich Orte im Rahmen der Räder merkt, erfährt es über `/homemy/localization/real_way`. Zahlen und Grenzen: [Entscheidung](../../docs/decisions/2026-12-30-wheels-that-slip.md).

Ohne Punkt 2 hielt AMCL die Rückwand des offenen Schranks für dessen geschlossene Front, lag nach 70 cm Weg 34 cm falsch, und danach fand die Planung keinen Weg mehr. Mit ihm blieb der Fehler am Schrank unter 16 cm und danach unter 9 cm (vier Anfahrten mit der ganzen Software, Zuhause 2, beide Türen offen).

**Kein Weg gefunden, oder etwas steht im Weg** (`/homemy/localization/look_again` vom Auftrag): Dann gleicht er den Laserblick im Stand mit der Karte ab, bis 60 cm und 60° um die geglaubte Lage, und räumt danach beide Hinderniskarten. Auch die örtliche: Von Weitem sieht der L2 Kopf und Schultern eines Menschen, dicht davor reicht kein Strahl mehr so hoch. Der Platz blieb belegt, als niemand mehr dort stand, und der Roboter gab 55 cm vor dem Ziel auf (ganze Software, 25.12.2026). Was wirklich noch da ist, trägt der L2 aus seinem Gedächtnis sofort wieder ein. An 206 Laserbildern aus Fahrten der Simulation lag dieser Abgleich im Mittel 1,6 cm und höchstens 4,9 cm neben der wahren Lage; AMCL lag an 493 Bildern 2,3 und höchstens 15 cm daneben.

**In einem Raum, den die Karte kaum kennt,** zählen dabei nur die Laserpunkte, die auf bekannten Boden oder an eine bekannte Wand fallen. Nach dem Umdrehen in der Küche stand die Ortung einmal 3° schief. Vom ganzen Laserbild passten 72 %, verlangt sind 85, und so blieb der Fehler: Auf der Kostenkarte standen die Pfosten der 68-cm-Tür doppelt, 57 cm auseinander, und nach zwei Minuten war der Auftrag gescheitert (Simulation, 26.12.2026). Von den Punkten auf bekanntem Boden passten an 384 von 385 aufgezeichneten Halten mindestens 85 %. Mehr als 10 cm und 6° rückt er so nicht auf einmal, denn mit einem Menschen dicht vor sich lag die beste Lage auch einmal 47 cm daneben.

**Hatten die Motoren keinen Strom,** etwa nach einem Not-Halt, kann jemand den Roboter geschoben haben, und die Räder melden davon nichts. Sobald sie wieder Strom haben (`/homemy/drivebase/state_json`), vergleicht er zwei Laserbilder: das letzte von vor dem Stromverlust und das erste danach (`scan_pair.py`). Dasselbe tut er, wenn der Treiber einen Motor eine Zeit lang nicht anhalten konnte (`cannot_stop`): Der hat sich dann weitergedreht, und niemand hat es gezählt. Zeigen die Bilder nicht dasselbe, oder kann er es nicht sagen, meldet er das auf `/homemy/localization/moved`. Dann vergisst jeder, was er im Rahmen der Räder weiß, `door_path` den Weg zurück: Auf ihm wäre der Roboter nie gekommen (`contracts/ros/localization.md`).

- Ist höchstens ein Drittel der Strahlenbündel um mehr als 3 cm anders, steht er noch dort.
- Sonst rechnet er aus, wie weit er bewegt wurde, bis 60 cm und 60°. Dafür braucht er die Karte nicht, es geht also auch in einem Raum, den sie kaum kennt. Kennt sie ihn, berichtigt sie das Ergebnis noch um höchstens 20 cm und 10°.
- Passen die Bilder nicht zusammen, gilt der Standort als unsicher, bis die Suche über die ganze Karte ihn gefunden hat. Beide müssen zueinander passen, auch das alte zum neuen: Einmal passte ein Bild aus der Küche fast ganz zu dem aus dem Flur davor, umgekehrt aber nur zu zwei Dritteln.
- Bis der Antrieb den Stromverlust bemerkt, vergehen bis zu 0,4 s, in denen der Roboter ungezählt weiterrollt. Deshalb gilt das Bild von 0,6 s davor.

Gerechnet am 25.12.2026 mit diesem Knoten, an 180 Orten in drei Wohnungen, deren Karte dort nur 60 bis 80 % des Laserbilds kennt:

| Geschoben und gedreht | findet sich wieder | weiß, dass er es nicht weiß | früher, nur mit der Karte (120 Orte) |
| --- | --- | --- | --- |
| 5 cm, 4° | 180 von 180 | 0 | 0, in 64 Fällen vertraute er unbemerkt der alten Lage |
| 10 cm, 20° | 180 von 180 | 0 | 2, in 19 Fällen unbemerkt falsch |
| 25 cm, 12° | 179 von 180 | 1 | 5, in 14 Fällen unbemerkt falsch |
| 40 cm, 12° | 178 von 180 | 2 | 9, in 4 Fällen unbemerkt falsch |
| 55 cm, 30° | 135 von 178 | 43 | 10 |
| 80 cm und mehr oder ab 90° | 0 von 838 | 838 | nicht verglichen |

Eine falsche Lage setzte er in diesen 1916 Fällen nie, auch nicht in 641 weiteren mit zwei Menschen neben dem Roboter; dort fand er sich nach 25 cm in 58 von 60 Fällen wieder. Ohne ein Bild von vorher, zum Beispiel gleich nach dem Einschalten, bleibt es beim Abgleich mit der Karte bis 60 cm und 60°: Passt der Laserblick am Rand der Suche besser, gilt der Standort als unsicher.

Status: `/homemy/localization/status_json` (Modus, Grund, Übereinstimmung, Unsicherheit, Herkunft der Startlage, Stand der Suche, geschätzte Lage).

## Was nicht mehr da ist

Steht beim Kartieren eine Kiste im Flur, bleibt sie für immer auf der Karte. Der Planer fuhr dann um sie herum, und an der schmalen Stelle daneben wartete die Türregel auf eine Tür, die es nicht gibt: Kein Auftrag führte mehr dort vorbei (0 von 4 gerechneten Fahrten, 27.12.2026). Eine verzogene Karte tat dasselbe (ganze Software auf GitHub, am selben Tag).

`gone.py` zählt für jede belegte Zelle der Karte, wie oft der Laser durch sie hindurchsieht. Nach 10 Blicken von zwei Stellen oder 15 von einer gilt sie als frei: für den Planer (`/map_updates`) und für die Türregel. AMCL und der Lokalisierungs-Manager behalten die alte Karte. Gezählt wird nur bei sicherer Lage, höchstens 2,5 m weit und nicht beim Drehen. Taucht das Ding wieder auf, ist es nach drei Blicken wieder da. Gespeichert wird nichts davon. Einzelheiten und Grenzen: `contracts/ros/localization.md`.

Gerechnet mit Kisten, die nur noch auf der Karte stehen: 54 von 54 Fahrten kamen im ersten Anlauf an, vorher 30 von 41. Auf eigenen Karten ohne solche Kisten 50 von 50, vorher 53 von 53. Je Runde durch alle Räume verschwanden 80 bis 95 von 100 Zellen der Kisten, von 4000 bis 5000 echten Zellen höchstens 43, auch mit einem Laser, der neben Kanten Punkte in der Luft misst und jeden zwanzigsten Strahl verliert. Dabei war die Karte um bis zu 4 cm verzogen, und die Lage schwankte um 2 cm und ein halbes Grad. Ein Blick kostet 3 ms, einer je Sekunde (`wegprobe.py --nur-karte`, 27.12.2026).

## Enge Stellen mit der wahren Form

Der Planer kennt HomeMY als Kreis von 26 cm. Seine Arme stehen 62 cm auseinander, und manche Stelle passt nur, wenn er genau gerade oder genau schräg steht. Darum prüft `door_path` zuletzt den wahren Umriss auf den nächsten 1,2 m (`true_shape.py`, [Entscheidung](../../docs/decisions/2026-12-29-homes-of-others.md)). Das Laserbild dafür ist über die letzten acht Umläufe gemittelt (`calm_scan.py`), und muss er unterwegs auf der Stelle drehen, kommt die Antwort genau dann, wenn er dort ist:

- **Passt der Weg nicht, sucht er einen eigenen** über Ort und Richtung: vorwärts, in Bögen ab 1 m, mit Drehungen auf der Stelle, bis der Weg wieder passt. 4,2 cm bleiben frei, und nur wo sonst nichts weiterführt 3,8 cm: Mit weniger lässt ihn die Bewegungsfreigabe wegen des Laserrauschens praktisch nicht durch.
- **Führt gar nichts hindurch**, gilt die Stelle nach drei Suchen als zu, wie eine Engstelle, die er in Ruhe lässt. Dann findet der Planer einen anderen Weg oder sagt, dass es keinen gibt.
- **Auf jedem Türblatt sitzt eine Klinke**, auch wenn der L2 sie nicht zeigt und das Blatt schräg steht.
- **Zurück nur, wo der ganze Umriss Platz hat**, auch für die Drehung am Anfang.
- **An einer Schwelle dreht er nicht:** Stehen die Lenkrollen noch im Türrahmen, fährt er erst geradeaus hindurch, in jeder Tür bis 1 m Breite.
- Die gemessenen Linien durch Türen behalten ihre kleineren Abstände, solange der Umriss dort findet, was die Türbreite verspricht.

## Lieber außen herum, sonst durch die Mitte

Drei Regeln aus 100 erfundenen Wohnungen (`docs/decisions/2026-12-29-another-way-round.md`):

- **Engstellen lässt er in Ruhe, wenn ein anderer Weg führt** (`another_way.py`): gleich, wenn der Umweg höchstens 3 m lang ist, und bei jeder Länge, wenn die Stelle enger ist als jede Tür (66 cm) oder er dort zweimal steckte. `door_path` nennt solche Stellen auf `/homemy/door_path/shut`, der Lokalisierungs-Manager macht daraus für den Planer eine Wand. Nach der Fahrt sind alle wieder offen, und auch, wenn der Planer 6 s lang keinen anderen Weg findet.
- **Neben Ecken rückt der Weg in die Mitte** (`in_the_middle.py`): 39 cm Abstand auf den nächsten 2,5 m, oder so viel, wie da ist. Der Planer kennt nur einen Kreis von 26 cm und führte 32 cm an einer Blattkante vorbei, wo 38 frei waren. Die gemessene Linie durch eine Tür bleibt.
- **Ein Tisch hört nicht an seinen Beinen auf** (`DoorPath.look_near`): Wo er sich dreht, zählt alles, was der L2 mindestens 3 cm vor den Dingen sieht, die der kleine Laser zeigt. Für den Weg durch eine Tür zählen solche Punkte erst ab 8 cm, sonst machte ihr Rauschen die Tür zu eng.

## Kartieren mit slam_toolbox

`launch/slam.launch.py` startet das Programm slam_toolbox (online, asynchron) mit `config/slam_toolbox.yaml`; ein- und ausgeschaltet wird es allein vom `localization_manager`. Ausgangspunkt ist Amadeus (`slam_toolbox_amadeus.yaml`, Commit `05439c7`) mit den strengeren Schwellen für Schleifenschlüsse aus dem Amadeus-Prüfstand. Eingang ist `/scan_masked`; 3-cm-Raster wie auf Amadeus, damit schmale Türen in der Karte offen bleiben.

## Fahren mit Nav2

Stürzt eines der fünf Programme von Nav2 ab, starten alle fünf zusammen neu; der Auftrag geht danach weiter. Die anderen werden dabei sofort hart beendet, zu verlieren haben sie nichts. Gebeten brauchte jedes unterschiedlich lange, und zweimal blieb HomeMY für immer stehen (ganze Software, 26.12.2026): Ihr Verwalter (`lifecycle_manager`) wartete ohne Ende auf das tote Programm, oder der neue fragte einen alten `bt_navigator`, der gerade erst aufhörte.

`launch/navigation.launch.py` startet Kartenserver, AMCL, Planer (Theta*, als Ersatz NavFn), `door_path`, Regler (Regulated Pure Pursuit), Geschwindigkeitsglätter und `bt_navigator`. `config/nav2.yaml` folgt den bei Amadeus real gefahrenen Werten (Commit `05439c7`, Regler aus `71d3a87`):

- Umriss: die abgerundete HomeMy-Grundfläche, `base_link` auf der Antriebsachse;
- Hindernisquelle: der maskierte LiDAR-Scan; keine VL53, noch keine OAK-Tiefe;
- unbekannte Zellen sind nie frei (`allow_unknown: false`);
- der Planer hält mehr Abstand zu Wänden und Ecken, als Nav2 vorgibt (`w_traversal_cost` 4 statt 2). An der Ecke eines 1,05 m breiten Flurs führte der Weg sonst 38 cm neben der Kante vorbei. Beim Drehen brauchen die Arme 34,5 cm und die Bewegungsfreigabe 3 cm mehr; gerechnet auf der eigenen Karte des Roboters blieb er dort in 3 von 29 Fahrten stehen, jetzt in keiner von 40. Die Wege werden 1 bis 3 % länger;
- **neu geplant wird, bevor etwas im Weg ist.** Nav2 behält einen Weg, bis etwas näher als 26 cm an seiner Mitte steht; die Arme brauchen 31. Sieht `door_path` auf den nächsten 2 m etwas, das ihm näher als 34 cm kommt, schreibt es „anew“ auf `/homemy/door_path/plan`, und der Ablaufplan fragt den Planer nach einem anderen, höchstens dreimal im Abstand von 2 s. Findet der keinen, gilt der alte weiter. Schuhe im Flur, die der L2 erst nach dem Umdrehen sah, kosteten vorher bis zu 17 Abbrüche und 150 s, jetzt keinen (74 s, ganze Software, Zuhause 3);
- zwischen den Pfosten einer engen Tür wird nicht neu geplant: Dort führt die gemessene Linie, und auf der Karte kann der Platz des Roboters als belegt gelten;
- Verhaltensbaum ohne Recovery (`config/navigate_to_pose_no_recovery.xml`): kein Drehen, kein Zurücksetzen auf eigene Faust; geheilt wird im Auftrag. Einzige Ausnahme: Er klemmt in einer Tür (siehe unten);
- die Befehle gehen über den Glätter an `/homemy/cmd_vel/nav`, also an die Bewegungsfreigabe, nie direkt an den Antrieb.

Alle Werte sind Simulationswerte; die Werte für den Roboter kommen aus der Inbetriebnahme.

**Ankunft:** Ab 15 cm vor dem Ziel dreht sich der Roboter nur noch in die gewünschte Richtung. Genau auf dieser Grenze pendelte er zwischen „bin da“ und „bin nicht da“ und drehte sich hin und her, bis die Zeit um war. Deshalb gilt er jetzt als da, bis seine Lage mehr als 16,4 cm vom Ende des Wegs entfernt ist (`door_path`, gefunden von der L2-Sitzung in der Simulation, 24.12.2026). Der Planer beendet seinen Weg in der Mitte einer Kartenzelle, bis zu 3,5 cm neben dem Ziel. Dem Navigationsbaum genügen deshalb 20 cm bis zum Ziel; mit gleichen Grenzen sagte der eine „bleib stehen“ und der andere „noch nicht da“ (26.12.2026). Endet die Fahrt da, wo die Anfahrt an einen Tisch beginnt (`/homemy/mission/to_a_table`), muss er auf dem letzten halben Meter gerade stehen, auf 3° statt 17° (`at_a_table`, `/homemy/door_path/goal_checker`). Steht er schief, sieht der L2 nicht weit genug hinter eine der Schultern, und der Arm greift nicht. Kann er sich 8 s lang nicht weiter drehen, genügen wieder 17°. Näher als in einem Raum kommt er dem Ziel dabei nicht: Mit 8 statt 15 cm fuhr er zwischen Tisch und Arbeitsplatte dahin, wo er sich nicht mehr drehen konnte ([Nachweis](../../docs/decisions/2027-01-01-where-a-table-approach-begins.md)).

**Mit dem Unitree L2** (`use_l2:=true`, ausgeliefert `false`) kommt `config/nav2_with_l2.yaml` dazu: Beide Kostenkarten kennen dann auch Tischplatten und offene Schubladen. Die Fahrbefehle laufen vor der Bewegungsfreigabe durch Tempowächter, Haltezonen und Riegel aus `homemy_l2`. Entscheidung und Zahlen: `docs/decisions/2026-12-23-l2-in-navigation.md`.

## Gerade durch Türen

Mit hängenden Armen ist HomeMy 62 cm breit. In einer 80-cm-Tür bleiben 9 cm je Seite, die gespeicherte Karte liegt aber 2 bis 5 cm neben der Wirklichkeit. Deshalb misst der Knoten `door_path` jede Tür beim Anfahren selbst:

1. Die gespeicherte Karte sagt, wo auf dem Weg eine Engstelle unter 1,00 m ist. Eine Kiste oder ein Mensch macht keine Tür. Ihre Richtung ergibt sich aus der Wand, in der sie sitzt, und daraus, in welcher Richtung alle Wände ringsum rechtwinklig stehen. Am Ende eines 1,10 m breiten Flurs bleiben neben der Tür nur 6 und 15 cm Wand; damit allein galt sie als 12° schräg, und der Roboter stand schief zwischen den Pfosten. Verglichen an 1938 Türen auf fünf Karten, die der Roboter in den drei Wohnungen der Simulation selbst gemacht hat: höchstens 3,5° daneben statt 36°. Ein schmaler Flur ist keine Tür: Geht es neben der Engstelle genauso schmal weiter, ist der Flur 60 bis 90 cm davor und dahinter genauso schmal, oder liegt sie quer vor einer echten Tür, führt dort der Planer.
2. Der LiDAR misst einmal je Sekunde die Öffnung und ihre Richtung, aus Wand, Pfosten und offenem Türblatt. Zeigt ein einzelner Blick sie viel schmaler, zählt er erst, wenn der nächste dasselbe sagt: Aus 1 m schräg daneben war eine 69 cm breite Tür einmal 62 cm breit, und HomeMY hielt sie für den Rest der Fahrt für zu schmal (1.1.2027).
3. Was nur der L2 sieht, zählt beim Anfahren und dahinter als Hindernis. Vermessen wird die Tür allein mit dem genaueren kleinen Laser.
4. Der Weg läuft dort gerade durch die gemessene Mitte, von höchstens 0,80 m davor bis 0,62 m dahinter, neben einem offenen Türblatt so weit, bis die Arme beim Drehen frei sind. So lange dreht er nicht auf der Stelle, außer der Weg führt woandershin und rundherum ist Platz dafür.

**Enge Türen (unter 0,75 m)** fährt er strenger, nach den Regeln von Amadeus: nur auf der gemessenen Linie, mit 0,05 m/s und dem eigenen Regler `Door`. Ist die Tür noch nicht gemessen oder steht jemand darin, endet der Weg davor; er fragt jede Sekunde neu, höchstens 40 Sekunden lang. Bei 0,68 m lichter Weite bleiben 3 cm je Seite. Auf der gemessenen Linie genügt der Bewegungsfreigabe dort seitlich 1 cm, unter 0,70 m Breite 0,5 cm (Entscheidung des Projektinhabers, 23.12.2026); nach vorn und hinten bleiben 3 cm.

**Das gilt nur an echten Türen.** Eine Tür ist eine Engstelle, die zwei Räume verbindet, so wie sie in der App eingezeichnet sind (`/homemy/room_manager/status_json`). Liegt sie mitten in einem Raum, ist sie eine Lücke zwischen Möbeln: Dort bleiben es 3 cm, und unter 3,3 cm je Seite fährt er nicht hinein. Ist auf einer Seite kein Raum eingezeichnet, entscheidet die Karte: Eine Wand ist dünn und geht neben der Tür weiter. Entscheidung und Zahlen: `docs/decisions/2026-12-30-only-doors-are-doors.md`.

Die Ortung berichtigt die Lage auf der Karte alle paar Zentimeter, selten um 6 cm auf einmal. In der Tür bewegt das den Roboter nicht. Darum geht alles mit, was er an der Tür gemessen hat; zwischen zwei Antworten zählen nur die Räder, und der Regler bekommt den Weg nahe einer engen Tür im Rahmen der Radmessung (`odom`). Vorher fand er die Tür nach so einem Sprung zwischen den Pfosten nicht wieder und blieb darin stehen (Simulation, 24.12.2026).

**Reicht der übliche Weg nicht** (weniger als 8 mm mehr Platz, als die Bewegungsfreigabe verlangt), sucht er sich eine bessere Linie (`door_line.py`): Aus den Laserpunkten rechnet er von hinten nach vorn durch, auf welcher Linie seine wirkliche Form den meisten Platz hat, etwa 50 ms je Antwort. Das braucht er bei tiefen Zargen und bei Türblättern, die in den Weg lehnen, auch hinter breiteren Türen. Ob eine Schwelle da ist, sieht er nicht; eine scharfe Kante richtet ihn gerade, also rechnet er mit beiden Fällen. Dabei rutschen die Räder um bis zu 6 cm; wie weit, zeigt der Vergleich mit dem Laserbild von vorher. Das Türblatt zählt bei der Richtung der Tür kaum noch mit: Ein Blatt mit 85 Grad verdrehte vorher die ganze Messung um bis zu 6 Grad. Entscheidung, Zahlen und Grenzen: `docs/decisions/2026-12-24-roomiest-line-through-doors.md`.

**Was nur der L2 gesehen hat,** etwa eine Tischplatte neben dem Weg, merkt er sich bis zu 5 Minuten, solange der L2 nicht wieder dorthin schauen kann (`seen_before.py`). Stand es auf etwas, das auch der kleine Laser sah, ist es vergessen, sobald der dort hindurchsieht: Ein Mensch, der zur Seite weggeht, steht ihm nicht mehr im Weg (31.12.2026).

**Zwischen den Pfosten einer engen Tür richtet er sich nur noch gerade aus** (`turn_straight`). Liegt er dann noch neben der Linie, bleibt er so weit daneben und kommt erst zurück, wenn die Arme draußen sind. Vorher lenkte er dort zur Linie zurück und stand dabei bis zu 11° schief. Verlässt ein Rad eine 5 mm hohe Schwelle vor dem anderen, neigt ihn das um 0,7°, an den Schultern 1,3 cm, und so streifte am 1.1.2027 ein Arm die Wand. Steht er auf der Schwelle trotzdem schief, verlangt die Bewegungsfreigabe dort bis zu 13,5 mm statt 5. Zahlen: `docs/decisions/2027-01-01-straight-between-the-posts.md`.

**Türklinken** stehen bei einem offenen Blatt 5 bis 6 cm in den Weg, etwa 0,60 m hinter oder vor der Wand und genau in der Höhe, in der die hängenden Arme am breitesten sind. Der kleine Laser sieht sie nicht, der L2 schon (`/l2/standing_out`). Zwischen den Pfosten bleibt HomeMy in der Mitte und rückt dann in zwei Bögen zur Seite, bei 0,68 m um 7,5 cm; die Arme kommen mit etwa 5 cm Abstand vorbei. Steht er schon näher vor der Tür, als diese Linie beginnt, geht er gleich auf sie, sofern dort nichts steht, auch wenn der Planer weiter um das Blatt ausholt. Er merkt sich die Klinke für den Rückweg und vergisst sie erst, wenn der L2 sie nicht mehr zeigt und der kleine Laser dort auch kein Türblatt mehr sieht. Näher als 15 cm hinter oder vor der Wand ist es keine Klinke, sondern die Wand selbst. Steckt er in derselben Tür zum zweiten Mal fest, glaubt er seinen gemerkten Klinken dort nicht mehr, und der L2 sieht neu nach. Steht er nach einem Schubs von Hand schief neben einer Klinke, dreht er dort, wo die Arme dabei am meisten Platz haben, meist ein paar Zentimeter weiter vorn. Stürzt `door_path` ab, während er in einer engen Tür steht, misst es sie von dort aus neu, und solange es noch nichts sieht, steht er. Dieselbe Karte, nach einem Absturz der Ortung noch einmal geladen, lässt es nichts vergessen. Vor einer Tür unter 0,83 m wartet er, bis der L2 ohne Drehen zweimal eine Klinke oder dreimal keine gesehen hat, meist 2 bis 4 s. Ist auf der anderen Seite kein Platz, fährt er nicht hinein. Was weiter hinten im Flur steht, etwa Schuhe an der Wand gegenüber, ist keine Klinke: Kann er vorher auf der Stelle drehen, biegt er vorher ab, dort, wo auch der Weg des Planers durch den Flur führt. Steht ein Blatt weiter als 90° offen, ist seine Klinke auf dem geraden Weg nicht im Weg; er merkt sie sich trotzdem und dreht hinter der Tür nicht zu dicht neben ihr, solange der kleine Laser das Blatt dort sieht. Solange die Stützrollen auf einer Schwelle sein können, lenkt er nicht (Regler `Over`): Gegen die erste Rolle zu lenken verklemmt die zweite. Dahinter nimmt er den schnellsten Weg zur Seite, den seine Arme erlauben: einschlagen, geradeaus, zurücklenken, jede Sekunde neu von dort, wo er gerade ist. Käme er zu spät, hält er vor der Klinke und setzt zurück.

**Klemmt er in einer Tür**, 8 s ohne Fortschritt oder mit durchdrehenden Rädern, setzt er höchstens 30 cm auf seiner eigenen Spur zurück, mit 0,05 m/s, und versucht es neu, je Tür dreimal (Entscheidung des Projektinhabers, 23.12.2026); konnte er sich dabei nicht bewegen, zählt der Versuch nicht. Hat er sich dort gerade auf der Stelle gedreht, nimmt er erst diese Drehung zurück: Schräg zu seiner Spur geriet er sonst neben die Klinke. Beginnt ein Auftrag zwischen den Pfosten einer engen Tür, etwa nach einem Not-Halt, setzt er zuerst zurück und nimmt Anlauf, sofern er in der letzten Minute dorthin gefahren ist: Aus der Türmitte kommt er zu spät um eine Klinke dahinter herum. Danach steht er einen Augenblick, misst von dort neu, und hat wieder 8 s, um vorwärtszukommen. Solange der Halteriegel des L2 nur auf Daten wartet (`/stop_latch/state`), läuft diese Uhr nicht: Dann steht nichts im Weg. Die Spur ist die, die der Laser zwischen den Pfosten gemessen hat; die Räder melden auf einer Schwelle Drehungen, die es nicht gab. Sind die Arme schon hinter den Pfosten, setzt er nur so weit zurück, dass sie nicht wieder dazwischengeraten, und sind die Stützrollen über die Schwelle, nicht wieder darauf. Hat das kurze Stück nicht geholfen, darf der nächste Versuch die ganzen 30 cm nutzen, gemessen ab der ersten Klemmstelle. War er in einer Tür unter 0,80 m stecken geblieben, fährt er sie danach wie eine enge: langsam, auf der gemessenen Linie und mit 1 cm Abstand. Nur der Regler `Back` darf rückwärts fahren. Ob die Räder durchdrehen, sagt `spin_watch.py`: Die Radlage meldet Fahrt, der Laser sieht aber dasselbe Bild. Zurück fährt er überall nur, wo neben seinem wahren Umriss Platz ist. In Türen zählt dafür, was nur der L2 zeigt oder gezeigt hat, solange er dort nicht nachsehen kann, höchstens 5 Minuten (`seen_before.py`): Eine Tischplatte hinter dem Arm sieht der kleine Laser nicht.

**Kommt mitten in einer engen Tür ein Auftrag zurück,** kann er dort nicht umdrehen. Reichen 30 cm rückwärts, setzt er zurück. Steckt er tiefer drin, fährt er erst auf der gemessenen Linie ganz hindurch, dreht dahinter und kommt durch die Tür zurück. Die App sagt das dazu. Solange er andersherum in der Tür steht, zählt sie auf dem Rückweg nicht als Tür, durch die er fährt. Stand er 3 bis 5 cm hinter der Vorderkante der Wand, hing das vorher an einem Zentimeter: Sie galt als versperrt, und nach dem Zurücksetzen schickte sie ihn wieder hinein, fünf Minuten lang (ganze Software auf GitHub, 27.12.2026; 5 von 60 gerechneten Halten).

**An einer Teppichkante** und überall sonst außerhalb von Türen setzt er genauso zurück, aber nur, wenn die Räder durchdrehen (Entscheidung des Projektinhabers, 23.12.2026; aus mit `go_back_on_floor: false`). Steht er bloß, ist vielleicht jemand im Weg, und er wartet. Beim Durchdrehen läuft die geglaubte Position ohne ihn weiter. `door_path` meldet deshalb, seit wann die Räder drehen, und `localization_manager` findet ihn dort wieder, wo er vorher stand: Er vergleicht den Scan nur in der Nähe mit der Karte, das dauert 0,1 s statt mehrerer Sekunden. Hilft das Zurücksetzen viermal nicht, oder kennt er keinen Weg zurück, steht er 4 s und versucht es weiter. Beim dritten Mal an derselben Stelle endet der Auftrag mit `wheels_spin`.

**Dicht neben einer Wand, einem Pfosten oder einem Tisch** kann er sich nicht auf der Stelle drehen: Die Arme und die hinteren Ecken schwenken 34,3 cm um die Radachse, dazu kommen 3 cm der Bewegungsfreigabe und das Rauschen des Lasers. Mit einem Arm 3,6 cm neben einem Stuhlbein stand er deshalb gut zwei Minuten und gab den Auftrag auf. Jetzt rangiert er (`way_off.py`): Aus Drehungen um 10° und Vorwärtsbögen von 5 cm sucht er mit seinem genauen Umriss den kürzesten Weg dorthin, wo er sich zu seinem Weg drehen kann, 0,05 bis 0,3 s je Suche. Längs einer geraden Wand gelingt das ab 5,5 cm neben einem Arm, näher dran nur, wenn er schon von ihr weg schaut. Sonst sperrt die Bewegungsfreigabe jede Drehung, denn sie schaut 1 s voraus. Führt vorwärts nichts heraus, setzt er nach 4 s höchstens 30 cm auf seiner eigenen Spur zurück, je Stelle viermal. Das entscheidet der Halteriegel des L2 nach seiner Regel: Spur bekannt, hinten frei. Auch eine Spur, auf der ihn jemand mit dem Controller gefahren hat, zählt dabei. Bis er zurücksetzt, steht er; vorher drehte ihn der Regler in diesen 4 s so weit, dass die Spur nicht mehr passte. Er setzt auch dann zurück, wenn er laut Rechnung weiter könnte, aber 4 s nicht vorankommt. Steht nur jemand vor ihm, wartet er weiter. Näher als 5,5 cm neben etwas kriecht er mit 0,05 m/s, weil der L2 schneller mehr Platz verlangt.

**Mit der Nase dicht vor einer Wand** (näher als etwa 10 cm) liegt die Radachse dort, wo laut Kostenkarte kein Roboter stehen kann, und der Planer nennt keinen Weg. Wer ihn mit dem Controller so geparkt hatte, bekam für jeden Auftrag nach zwei Minuten „kein freier Weg“. Jetzt fragt der Ablaufbaum `door_path` nach einem Weg von 30 cm weiter hinten auf der eigenen Spur (Aktion `plan_from_behind`), und er setzt erst dorthin zurück. Kennt die Karte nicht, was da steht, ist es vielleicht ein Mensch, und er wartet 20 s. Weiß er nicht, auf welchem Weg er kam, etwa gleich nach dem Einschalten, endet der Auftrag nach 20 s mit `too_close`, und die App bittet, ihn von Hand ein Stück wegzufahren.

**Kommt er weder vor noch zurück,** befreit er sich selbst (30.12.2026). Nach 10 s, gezählt ab dem Auftrag, sucht er mit seinem genauen Umriss den nächsten Platz, an dem er sich ganz umdrehen kann, erst 1,2 m, dann 2,4 m rundum, fährt dorthin und fragt von da nach einem neuen Weg. Findet der Planer von seinem Platz aus gar keinen, darf der Weg ebenfalls dort beginnen. Soll er sich drehen und steht vier Antworten lang, obwohl vor ihm nichts ist, beginnt sein nächster Weg nicht mehr mit dieser Drehung. Und nach dem vierten Zurücksetzen an derselben Stelle gibt er sie für dieses Ziel auf: Er nimmt einen anderen Weg oder meldet, dass es keinen gibt. Das meldet er nicht aus einer engen Stelle heraus: Erst fährt er dorthin, wo er sich umdrehen kann. Drehen beim Wenden auf der Stelle die Räder durch, etwa mit den Lenkrollen an einer Mattenkante, und setzt er nicht zurück, rollt er erst 12 cm geradeaus. Hält ihn der L2 länger als 4 s fest, obwohl er fahren soll, setzt er auf seinem eigenen Weg zurück, insgesamt höchstens 30 cm. Steht er trotzdem 10 s lang, steht der Grund im Log. Schließt sich ein kurzer Weg plötzlich und der andere ist über 2 m länger, wartet er erst bis zu 6 s, ob er wieder frei wird. Zahlen und Gründe: `docs/decisions/2026-12-30-out-of-there-by-itself.md`.

**Vor der Tür** kommt er schräg auf die Linie und dreht sich dort einmal. Bis zum 25.12.2026 sprang der Weg quer zur Linie, sobald sie weniger als 25 cm neben ihm lag, und zwei ähnlich gute Wege wechselten sich ab: bis zu 340° auf der Stelle und 36 s vor einer einzigen Tür. Jetzt zählt auch die erste Drehung aus dem Stand, und eine einzelne verrauschte Messung aus der Ferne wirft die gerade Linie nicht mehr um.

**Neben flachen Dingen**, die nur der L2 sieht, etwa einem 10 cm hohen Schuhregal im Flur, fährt er wie durch eine Tür (`beside_low_things.py`). Ist daneben weniger als 95 cm Platz, misst er die Lücke aus, stellt sich bis zu 80 cm davor in ihre Mitte und fährt gerade hindurch, unter 78 cm mit 0,05 m/s. Der Weg des Planers erreicht die Mitte erst hinter der Vorderkante; damit brauchte er 86 cm, jetzt kommt er bei 74 cm hin und zurück ohne Halt vorbei. Aus der Nähe sieht der L2 über das Regal hinweg, deshalb bleibt die Linie, bis er vorbei ist. Ein Mensch gilt nie als flaches Ding: Sieht der kleine Laser daneben etwas, das nicht auf der Karte steht, wartet er oder fährt herum wie bisher. Entscheidung und Zahlen: `docs/decisions/2026-12-25-past-low-things.md`.

Zahlen dazu: `docs/decisions/2026-12-23-door-handles-and-backing-up.md`. Ob die Regeln auch für Türen gelten, die niemand vorher kannte, zeigt `tools/fahrsimulation/tuerprobe.py` an zufälligen erfundenen Türen.

Bei breiteren Türen bleibt im Zweifel der Weg des Planers: ohne Karte, Standort, frischen Scan oder glaubhafte Messung, und wenn etwas in der Tür steht. Der Knoten sendet keinen Fahrbefehl; Regler und Bewegungsfreigabe prüfen den Weg wie jeden anderen.

Status: `/homemy/door_path/status_json` (je Tür: Breite, gemessen oder aus der Karte, Abstand der gemessenen Mitte zur Karte, wie weit etwas in den Weg steht und wie weit er deshalb vor und hinter der Tür zur Seite rückt; dazu die Lücke neben etwas Niedrigem, durch die der Weg gerade führt, worauf er wartet, welcher Regler fährt und ob er gerade einen anderen Weg angefordert hat). Der gefahrene Weg liegt auf `/homemy/door_path/path`. Zahlen und Grenzen: `docs/decisions/2026-12-23-doors-measured-by-lidar.md`.
