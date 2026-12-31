# Gegenprobe: fremde Wohnungen

Am 29.12.2026 klangen dem Projektinhaber die Ergebnisse zu gut, „als wären die Wohnungen genau auf unsere Probleme zugeschnitten“. Der
Verdacht war berechtigt: Die 100 Wohnungen aus `erfinden.py` hat das eigene Programm ausgewürfelt. Überall ist Platz für einen Kreis von
72 cm, jede Tür steht offen, kein Möbel steht schräg, nichts ändert sich nach dem Kartieren. Und an denselben 100 Wohnungen wurden die
Fehler behoben, mit denen danach geprüft wurde.

Deshalb stammen die Wohnungen hier von sechs Agenten, die von HomeMY nur die groben Maße kennen, nicht die Software, ihre Schwächen oder
frühere Ergebnisse. Jeder hatte ein anderes Thema (Altbau, Neubau, Familien, ältere Menschen, kleine Wohnungen, kritischer Prüfer) und
baute sechs Wohnungen: eine leichte, zwei mittlere, zwei schwere, eine extreme. Ihre Aufgabe steht wörtlich in `AUFGABE.md`, ihr
Baukasten in `wohnbau.py`. Alle Wohnungen sind erfunden.

Was dabei nicht ganz sauber war: Den Agenten standen beim Start ungefragt die `AGENTS.md` von Amadeus und die Titelzeilen meiner Notizen vor
Augen. Vier von ihnen haben das selbst gemeldet und nach eigener Angabe nichts davon benutzt. Schräge und runde Möbel bestehen aus
schmalen geraden Kästen; ihr Umriss weicht bis zu 5 cm vom gedachten ab. Es zählt der gespeicherte Kasten, für den Roboter wie für den
Gutachter.

## Zwei Sätze

Aus den sechs Wohnungen jedes Agenten zieht das Los vier für Satz A und zwei für Satz B.

- **Satz A** prüft die Software, wie sie war, als der Verdacht kam (Commit 6c8a1f89). Danach darf an ihm verbessert werden.
- **Satz B** blieb bis zum 31.12.2026 versiegelt (`satz_b.tar.xz`, Prüfsumme in `satz_b.sha256`). Niemand sah hinein. Er ist genau einmal gefahren, als
  die Verbesserungen fertig waren. Nur seine Zahlen sagen, ob sie auch anderswo helfen: siehe „Satz B“ weiter unten.

## Wie gefahren wird

Die ganze Software fährt in 3D (`fahren.py`, `fahrt.py`), nicht die Rechenfahrt. Ein nachgebildeter Mensch richtet den Roboter in der
Wohnung ein, wie sie damals aussah. Danach steht alles da wie jetzt. Es folgen alle Räume in zufälliger Reihenfolge, zweimal mit hängenden
Armen, einmal mit Tasse und Flasche in den Händen. Nach einem gescheiterten Auftrag kommt der nächste, wie im Alltag. Nach 7 Minuten
verliert der Mensch die Geduld und bricht ab.

## Maßstab

Festgelegt am 29.12.2026, bevor die erste Fahrt gefahren war. `gutachter.py` kennt die Fahrsoftware nicht. Er rechnet mit dem wahren
Umriss, ob ein Auftrag von der Stelle aus, an der der Roboter wirklich steht, körperlich möglich ist:

| Urteil | bedeutet | erwartet |
|---|---|---|
| frei | geht vorwärts und mit Drehen auf der Stelle, überall mindestens 3 cm Abstand | er kommt an |
| knapp | geht so, aber nur mit 1 bis 3 cm | er kommt an oder gibt sauber auf |
| zurueck | geht nur mit einem Stück rückwärts, das er blind nicht fahren darf | er kommt an oder gibt sauber auf |
| versperrt | geht gar nicht | er gibt sauber auf |

Sauber aufgeben heißt: Er meldet selbst innerhalb der 7 Minuten, dass kein Weg hinführt oder etwas im Weg steht, und der nächste mögliche
Auftrag gelingt. Verlorene Ortung, eine Ablehnung oder „fahr mich bitte von Hand ein Stück weg“ zählen nicht dazu. Angekommen ist er nur,
wenn er wirklich höchstens 30 cm neben dem Ziel steht. Was nie gefahren wurde, zählt als nicht geschafft.

Gut genug ist die Software, wenn

1. **nichts berührt wird**, in keiner einzigen Fahrt;
2. von den freien Aufträgen **mindestens 95 von 100** ankommen, und in keiner Stufe weniger als 90;
3. er von den übrigen in mindestens 95 von 100 ankommt oder sauber aufgibt;
4. er sich nie so festfährt, dass ein Mensch ihn holen muss: Ein freier Auftrag misslingt, und danach gelingt nichts mehr.

Fahrten, bei denen der Prüfrechner nicht mitkam (mehr als 10 verspätete Daten je Minute), zählen nicht und werden wiederholt; eine Berührung
zählt immer. Aufträge in den Raum, in dem er schon am Ziel steht, zählen nicht.
Seit dem 30.12.2026 verlässt eine Wohnung einen Rechner, der dafür bekannt ist, sofort und fährt nach allen anderen auf dem, der dann kommt
(`<Wohnung>-again` im Ablauf `homes-from-others.yml`). Seit dem Abend desselben Tages gehört auch der Platinum 8573C dazu: Dort fehlten dem L2 in
7 von 10 Wohnungen mehr als fünfzigmal die Daten, auf den schnellen Rechnern in 1 von 71 (Durchgänge 8 bis 11). Seit dem 31.12.2026 gibt es einen dritten
Anlauf (`<Wohnung>-last`): Von den acht Wohnungen, die im Durchgang 12 warten mussten, landeten zwei auch im zweiten auf so einem Rechner. Erst im dritten fährt
eine Wohnung auf jedem.

**Eine frühere Software im heutigen Prüfstand** fährt mit `"software": "<Commit>"` im Anlass (`fruehere_software.sh`). Sie ersetzt alles unter `src/` bis auf die
Simulation. So fährt Satz B einmal mit der Software von vor der Gegenprobe und einmal mit der heutigen, in denselben Wohnungen und mit demselben Maß.

Seit dem 30.12.2026 verlangt der Gutachter die 3 cm auch über und unter den Armen. Vorher durfte ein Arm mit 9 mm Luft über einen Wäschekorb schwenken. In
den neun Durchgängen davor ändert das zusammen zwei Urteile, beide in w4_4.

Zum Einrichten hat der nachgebildete Mensch seit dem 31.12.2026 fünf statt drei Versuche. Er steuert von Hand, und von Hand ist der Kollisionsschutz auf Wunsch
des Projektinhabers aus. In w3_6 streift er auf dem Weg ins Bad etwa bei jedem dritten Versuch die Tür. Im Durchgang 12 (867fb86b) geschah das dreimal
hintereinander, und die Wohnung fiel aus, bevor ein Auftrag begann. Sie fuhr deshalb in einem eigenen Lauf noch einmal, mit derselben Software.

Diese Regeln hat am 29.12.2026 ein weiterer unabhängiger Agent geprüft, der den Prüfstand auf Schönfärberei absuchen sollte. Umriss und
Berührungsmessung fand er richtig, die Auswertung aber zu milde: Nie Gefahrenes fiel unter den Tisch, und jede Absage galt als sauberes
Aufgeben. `auswerten.py` wurde danach verschärft, ehe das erste Ergebnis der fremden Wohnungen gelesen war.

## Strich unter Satz A

Am 30.12.2026 hat der Projektinhaber entschieden: keine Sonderregeln für einzelne Dinge oder Wohnungen, „das würde ja ins Endlose laufen“. Die Software
soll allgemein taugen und dann in die Praxis. Deshalb ist Durchgang 12 (867fb86b) der letzte durch Satz A. Danach fährt Satz B einmal, mit der Software
von vor der Gegenprobe und mit dieser. Geändert wird bis dahin nur noch, was eine Berührung verhindert oder ein klarer Fehler ist. Was zurückgestellt
ist, steht in `docs/decisions/2026-12-30-general-rules-then-the-real-robot.md`. Der Maßstab oben bleibt, wie er war.

Für den Schritt zum echten Roboter reicht dem Projektinhaber seit dem 31.12.2026 weniger: nichts berührt, und in den leichten und mittleren Wohnungen kommen mindestens
95 von 100 möglichen Aufträgen an, wenn Durchgang 12 das bestätigt. In den schweren und extremen darf der Roboter aufgeben.

## Satz B: Wohnungen, die niemand kannte

Gefahren am 31.12.2026, jede Fassung genau einmal, beide im heutigen Prüfstand. Gelesen hat die Ergebnisse erst jemand, als beide fertig waren. Satz B hat keine
leichte Wohnung. Gezählt wird wie in Satz A:

| | 6c8a1f89, vor der Gegenprobe | 867fb86b |
|---|---|---|
| mittel, fünf Wohnungen | 42 von 67 | 64 von 71 |
| schwer, vier | 17 von 43 | 19 von 44 |
| extrem, drei | 8 von 16 | 11 von 17 |
| zusammen | 67 von 126 (53 von 100) | 94 von 132 (71) |
| leere Hände | 48 von 87 | 60 von 89 |
| Tasse und Flasche | 19 von 39 | 34 von 43 |
| Berührungen | 0 | 0 |
| am Ende eines Auftrags fest | 45 | 33 |
| kaum oder nicht möglich: angekommen oder sauber aufgegeben | 42 von 81 | 54 von 81 |

**Die neue Software kommt auch dort weiter, wo niemand an ihr gearbeitet hat.** Auf zusammen 2,2 km hat keine der beiden etwas berührt.

**Der Gewinn liegt fast ganz bei 4,5 bis 6,5 cm Platz neben den Armen.** Ankünfte nach dem Platz an der engsten Stelle des besten Wegs, auf jeder Seite:

| Platz | 6c8a1f89 | 867fb86b |
|---|---|---|
| ab 6,5 cm | 48 von 51 | 52 von 54 |
| 4,5 bis 6,5 cm | 17 von 52 | 39 von 51 |
| 3,5 bis 4,5 cm | 2 von 11 | 1 von 13 |
| unter 3,5 cm | 0 von 12 | 2 von 14 |

Mit hängenden Armen ist HomeMY 62 cm breit, 4,5 cm je Seite sind also ein Durchgang von 71 cm. Was enger ist, hat keine der neuen Regeln verbessert. Dort zählt der
Schutzabstand von 3 cm, und über den entscheidet der Projektinhaber am echten Roboter. Deshalb ist in den schweren Wohnungen fast nichts gewonnen: 24 ihrer 44 möglichen
Aufträge führen durch eine so enge Stelle. Von den übrigen 20 kamen 17 an, vorher 15 von 23.

**In den mittleren Wohnungen sind es 90 von 100, in Satz A waren es 97.** Alle sieben Fehlschläge liegen in w3_2 an derselben
Stelle, zwischen einem Kinderwagen im Flur und der Wand. Auf dem besten Weg bleiben dort 5,7 cm neben jedem Arm. Auch die alte Fassung brachte in dieser Wohnung
nur 8 von 15 an und blieb sechsmal an derselben Stelle hängen. In den anderen vier mittleren Wohnungen kamen 56 von 56 an, vorher 34 von 52. Der Prüfrechner war in
w3_2 mit der neuen Fassung am Rand seiner Leistung (bis 9,1 verspätete Daten je Minute, mehr als 10 zählen nicht).

Näher als 2,5 cm kam er etwas an 19 Stellen an Türen und an zwei anderen: 1,7 cm an einem Turnbeutel, der an einem Haken hängt, und 2,4 cm an Bausteinen.

Die tragende Fahrt in w6_2 fuhr nach, weil der Prüfrechner dort nicht mitkam (17,6 verspätete Daten je Minute). Angestoßen wurde sie, bevor jemand ein Ergebnis
gelesen hatte.

An den Fahrregeln ändert sich deswegen nichts. Satz B ist damit verbraucht: Für eine neue unabhängige Prüfung braucht es neue Wohnungen.

## Ergebnisse in Satz A

Satz A, ganze Software, alle 24 Wohnungen, 435 Aufträge, rund 2,1 km je Durchgang. Gezählt sind die körperlich möglichen Aufträge, bei denen der
Prüfrechner mitkam:

| Stufe | 6c8a1f89, vor der Gegenprobe | 9e383adb | 19f7f5b0 | 36419c50 | 4eae2c4f | 6a885e9e | f762024a | a1293d5b | 75653640 | 867fb86b |
|---|---|---|---|---|---|---|---|---|---|---|
| leicht | 104 von 108 | 89 von 89 | 106 von 108 | 108 von 108 | 96 von 96 | 108 von 108 | 97 von 97 | 90 von 90 | 108 von 108 | 108 von 108 |
| mittel | 74 von 97 | 76 von 91 | 85 von 95 | 90 von 97 | 92 von 95 | 97 von 101 | 82 von 92 | 80 von 86 | 95 von 98 | 96 von 99 |
| schwer | 32 von 84 | 40 von 75 | 48 von 90 | 45 von 71 | 48 von 71 | 59 von 89 | 50 von 91 | 51 von 84 | 60 von 90 | 57 von 91 |
| extrem | 6 von 19 | 8 von 19 | 3 von 13 | 6 von 20 | 6 von 17 | 6 von 10 | 9 von 15 | 9 von 19 | 8 von 17 | 11 von 21 |
| zusammen | 216 von 308 (70 von 100) | 213 von 274 (78) | 242 von 306 (79) | 249 von 296 (84) | 242 von 279 (87) | 270 von 308 (88) | 238 von 295 (81) | 230 von 279 (82) | 271 von 313 (87) | 272 von 319 (85) |
| leere Hände | 156 von 211 | 163 von 211 | 164 von 207 | 164 von 196 | 172 von 201 | 184 von 205 | 172 von 210 | 154 von 188 | 182 von 208 | 178 von 210 |
| Tasse und Flasche | 60 von 97 | 50 von 63 | 78 von 99 | 85 von 100 | 70 von 78 | 86 von 103 | 66 von 85 | 76 von 91 | 89 von 105 | 94 von 109 |
| Berührungen | 3 | 2 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| am Ende eines Auftrags fest | 78 | 53 | 49 | 41 | 34 | 32 | 51 | 43 | 38 | 43 |
| kaum oder nicht möglich: angekommen oder sauber aufgegeben | 31 von 103 | 37 von 91 | 42 von 103 | 36 von 95 | 35 von 86 | 47 von 99 | 35 von 98 | 44 von 87 | 42 von 99 | 56 von 108 |

In a1293d5b fehlt die Wohnung w5_2: Der Rechner von GitHub stand dort alle zehn Sekunden eine Sekunde lang still.

**867fb86b, der zwölfte und letzte Durchgang durch Satz A, reicht für den Schritt zum echten Roboter.** Auf 2,5 km hat er nichts berührt, und in den leichten und
mittleren Wohnungen kamen 204 von 207 möglichen Aufträgen an. In den schweren und extremen blieb es wie davor, der Maßstab oben ist dort verfehlt.
Sechs Wohnungen fuhren nach, wie es der Maßstab will: w2_4, w3_3, w3_4, w4_1 und w5_4, weil der Prüfrechner nicht mitkam, w3_6, weil das Kartieren von Hand
misslang. Näher als 2,5 cm kam er etwas an 17 Stellen an Türen und an einer daneben, dort 2,3 cm. Die Regel „nur echte Türen sind Türen“ hält also.

**Drei Versuche in den 14 schwersten Wohnungen**, je mit der Software eines Durchgangs, alle ohne Berührung. Zum Vergleich: 75653640 brachte dort 109 von 151 an.
Bis zu 1,5 m zurück statt 30 cm (f9dedf9e): 113 von 151. 1 cm statt 3 cm neben eigenen Wegen (b554856f): 123 von 152. Lenkrollen mit 50 mm statt 30 mm (9a11a212):
105 von 152. Übernommen ist keiner. Die 1 cm klären sich erst am echten Roboter.

**75653640, der elfte Durchgang, liegt gleichauf mit dem sechsten,** auf 2,5 km ohne Berührung: In den 22 Wohnungen, die in beiden zählen, kamen 269 von 303
möglichen Aufträgen an, damals 266 von 304. In den 23 Wohnungen, die auch a1293d5b gefahren hat, kamen 271 von 313
möglichen Aufträgen an, damals 230 von 293. In 18 der 313 fehlten dem L2 zehnmal oder öfter die Daten, von ihnen kam einer an; ohne sie sind es 270 von 295.
Von den 42 Fehlschlägen sind 6 nur die Folge eines Auftrags davor. Schwer und extrem bleiben weit unter dem Ziel.

**An einer Lücke zwischen Möbeln fuhr er dort zu nah heran.** In w6_6 kam ein Arm auf 1,0 cm an einen Bücherstapel. Die Türregel hatte die Lücke für eine Tür
gehalten, und nur für Türen hat der Eigentümer weniger als 3 cm erlaubt. Jetzt ist eine Tür, was zwei Räume verbindet
(`docs/decisions/2026-12-30-only-doors-are-doors.md`).

Zwischen 19f7f5b0 und 36419c50 liegt weniger, als die Prozente sagen: Roh kamen 273 und 275 von 435 Aufträgen an. In 36419c50 fielen doppelt so
viele heraus, weil der Prüfrechner nicht mitkam. Woran das lag und was daraus wurde: `docs/decisions/2026-12-30-a-straight-run-into-tight-gaps.md`.

**Wie viel Platz an der engsten Stelle ist, entscheidet fast alles.** Satz A, 36419c50, die 17 schwersten Wohnungen, Platz neben dem Umriss auf dem
besten Weg: ab 6,5 cm kamen 76 von 79 Aufträgen an, bei 4,5 bis 6,5 cm 39 von 58, bei 3,5 bis 4,5 cm 10 von 24, bei 3 bis 3,5 cm keiner von 10. Die
Bewegungsfreigabe will 3 cm. Bei 3,2 cm lässt sie jedes zweite Laserbild durch. Mit 4eae2c4f, elf Wohnungen: ab 6,5 cm 65 von 67, bei 4,5 bis 6,5 cm
36 von 43, bei 3,5 bis 4,5 cm 5 von 9, bei 3 bis 3,5 cm einer von 5.

**Mit weniger als 3,5 cm neben den Armen kommt er mit 3 cm Schutzabstand nicht durch.** Mit 191d9543, die 14 schwersten Wohnungen: ab 6,5 cm 51 von 51, bei
4,5 bis 6,5 cm 33 von 44, bei 3,5 bis 4,5 cm 9 von 20, darunter 1 von 25. Diese 25 Aufträge liegen in w6_4 und w6_6, je hinter einer einzigen Engstelle
gleich am Startzimmer. Dort bleiben auf dem besten Weg 31 bis 33 mm auf jeder Seite, also 1 bis 3 mm Spielraum. So genau fährt und misst niemand.

**191d9543, der neunte Durchgang, fuhr nur diese 14 Wohnungen und war nicht besser als a1293d5b:** 98 von 150 möglichen Aufträgen, davor dort 101 von 150.
Und er brachte eine Berührung: Beim Zurücksetzen kam ein Arm gegen die Ecke eines Türpfostens, die ein Steg im Gehäuse dem kleinen Laser verdeckte
(`docs/decisions/2026-12-30-behind-the-struts.md`). In 15 der 49 und 16 der 46 zuerst gelesenen Fehlschläge von a1293d5b und 191d9543 pendelte er um ein
Wegstück unter 15 cm, das er nie fuhr, bis zu 390 s lang: ein Fehler aus der Nacht davor (Punkt 19 in `docs/decisions/2026-12-30-held-it-goes-back.md`).

**Danach ging es wieder voran.** 96dc9dcb fuhr dieselben 14 Wohnungen noch einmal. In den elf, die auf schnellen Rechnern fertig wurden, kamen 103 von 131
möglichen Aufträgen an, mit 191d9543 waren es dort 86 von 120. Berührt hat er nichts.

**39471e02, der zehnte Durchgang, zählt nicht:** Im Filter des L2 (b76a86a4) galten Ausreißer vor einer Tischkante als Hindernisse, und der Roboter hielt bis zu
4 cm zu früh. Er wurde vor den Wiederholungen abgebrochen. In den 15 Wohnungen auf schnellen Rechnern kamen trotzdem 174 von 198 an, ohne Berührung. Eine Fahrt in w3_1,
einer leichten Wohnung, zeigte einen eigenen Fehler: Er pendelte zwei Minuten vor einer Tür (Punkt 13 in `docs/decisions/2026-12-30-out-of-there-by-itself.md`).

**Nach dem Platz an der engsten Stelle,** a1293d5b und 191d9543 zusammen, die 14 schwersten Wohnungen: ab 6,5 cm auf jeder Seite 102 von 105, bei 4,5 bis 6,5 cm
70 von 90, bei 3,5 bis 4,5 cm 20 von 47, darunter 3 von 48. Durch eine Stelle unter 3,5 cm führt etwa jeder zwölfte mögliche Auftrag aller 24 Wohnungen.
Mit 3 cm Schutzabstand sind die 95 von 100 deshalb kaum zu schaffen. Ob zwischen Möbeln weniger erlaubt ist, entscheidet der Eigentümer.

**Ob größere Lenkrollen helfen, ist offen.** Dieselbe Software und dieselben Aufträge in den 14 schwersten Wohnungen, einmal mit den Rollen des
Eigentümers (30 mm, 191d9543), einmal mit 50 mm (4d663d4e): 98 von 150 und 110 von 157 möglichen Aufträgen. Zuerst sah es nach einem klaren Gewinn an
Türschwellen aus. Ein Teil davon kam vom Prüfrechner (siehe die Datenlücken). Ohne die betroffenen Aufträge sind es 92 von 134 und 103 von 143. Sicher ist
nur, dass eine Schwelle die großen Rollen kaum verdreht: 1-mal um mehr als 8 Grad statt 65-mal. Beides fährt mit neuerer Software noch einmal. Was sie am
Fahrgestell brauchen: `docs/decisions/2026-12-30-the-wheels-feel-the-threshold.md`.

**Datenlücken des L2, gefunden am 30.12.2026.** Kommt ein Rechner von GitHub nicht mit, fehlen dem L2 Punktwolken, sein Riegel schließt („no present obstacle
cloud“), und HomeMY steht. Die Grenze von 10 verspäteten Daten je Minute hat das nicht erfasst. In a1293d5b schloss er bei 14 der 279 möglichen Aufträge
dreimal oder öfter deswegen, nur 5 davon kamen an; in 191d9543 bei 16 von 150, 6 kamen an. Am meisten traf es w3_4 und w4_4. Die Zahlen in der Tabelle
sind nicht geändert, sie sind also etwas zu schlecht.

**In 4eae2c4f stand er 34-mal am Ende eines Auftrags fest, in 6a885e9e 32-mal,** und ein Mensch hätte ihn holen müssen. Meist führte ein Weg heraus, den er
nicht suchte. Zahlen und was daraus wurde: `docs/decisions/2026-12-30-out-of-there-by-itself.md`.

**f762024a war schlechter als der Durchgang davor, und das lag an der Änderung selbst.** HomeMY sollte aus engen Stellen selbst herausfinden und eine Stelle nach
vier Versuchen aufgeben. Der Strich, mit dem er sie dem Planer sperrte, kam mit der Karte als Wand zu ihm zurück. Danach stand er für seine eigene
Regel „zu dicht an etwas“, auch beim nächsten Auftrag: 51-mal fest statt 32-mal. Was daraus wurde: `docs/decisions/2026-12-30-held-it-goes-back.md`.

**Seit dem 30.12.2026 zählt der Kreisel mit** (`fahren.py`), wie am fertig eingerichteten Roboter. In den Durchgängen davor drehten Türschwellen ihn 43-mal
um mehr als 8 Grad, ohne dass die Räder es merkten. Eine dieser Drehungen führte zu der Berührung.

Der Verdacht des Eigentümers stimmte: In den selbst erfundenen Wohnungen kam fast jede Fahrt an. Berührt hat er in den vier Durchgängen 4eae2c4f bis
a1293d5b nichts, auf zusammen 8,8 km, in 191d9543 dann einmal. Alle Punkte des Maßstabs sind bisher verfehlt. Was dahintersteckte und was daraus
wurde: `docs/decisions/2026-12-29-homes-of-others.md`.

**Die ersten beiden Durchgänge gelten mit leeren Händen für einen Roboter, dessen L2 nichts von seinen Armen weiß.** `fahrt.py` startete den L2 nur mit vollen
Händen so wie am Roboter. Ihre fünf Berührungen waren Fahrten mit leeren Händen: Ein hängender Arm streifte etwas, das nur der L2 sieht. Gefunden hat
das die L2-Sitzung (`docs/decisions/2026-12-29-edges-beside-the-arms.md`). Seit dem 29.12.2026 abends kennt der L2 die Arme immer.

**Ein Messfehler des Prüfstands, gefunden am 29.12.2026 abends.** Eine Karte liegt als Ganzes ein bis vier Grad verdreht in der Wohnung: So genau weiß der
Roboter nach der ersten Drehung, wohin er anfangs sah. Der Prüfstand trug die Ziele ein, als läge sie genau, und so lagen sie bis zu 41 cm neben ihrem Platz.
In den ersten drei Durchgängen zählten deshalb Ankünfte als „daneben“, im dritten neun von 156, obwohl der Roboter dort stand, wohin er geschickt war: in allen 156 höchstens 24 cm vom eingetragenen Ziel.
Wer ihn wirklich einrichtet, tippt das Ziel dort auf die Karte, wo er es sieht. So macht es jetzt auch `fahrt.py`. Der Maßstab blieb, wie er war, und die Zahlen
in der Tabelle sind nicht nachträglich geändert. Sie sind also etwas zu schlecht.

## Was diese Prüfung nicht zeigt

- **Glas und Spiegel** sehen beide Laser hier wie feste Wände. Die echten schauen hindurch oder sehen etwas, das nicht da ist. Zehn der 24
  Wohnungen von Satz A haben Glas auf Laserhöhe.
- **Flaches unter 3 cm** lässt der Filter des L2 weg, und der Simulator meldet nur Berührungen des Rumpfs. Worüber die Räder rollen, sagt
  `auswerten.py --aufnahmen`.
- **Niemand bewegt sich** in diesen Wohnungen. Dafür gibt es die Begegnungen in `../begegnungen.json`.
- **Satz B ist schwerer als Satz A:** Das Los hat alle sechs leichten Wohnungen in Satz A gelegt. Deshalb fuhr auch die alte Software
  einmal durch Satz B; nur der Unterschied zeigt, ob die Verbesserungen etwas taugen.
