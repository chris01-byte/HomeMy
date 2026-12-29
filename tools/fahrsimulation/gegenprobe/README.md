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
- **Satz B** bleibt versiegelt (`satz_b.tar.xz`, Prüfsumme in `satz_b.sha256`). Niemand sieht hinein. Er wird genau einmal gefahren, wenn
  die Verbesserungen fertig sind. Nur seine Zahlen sagen dann, ob sie auch anderswo helfen.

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

Sauber aufgeben heißt: Er meldet selbst innerhalb der 7 Minuten, dass er nicht hinkommt, und der nächste mögliche Auftrag gelingt.

Gut genug ist die Software, wenn

1. **nichts berührt wird**, in keiner einzigen Fahrt;
2. von den freien Aufträgen **mindestens 95 von 100** ankommen, und in keiner Stufe weniger als 90;
3. er von den übrigen in mindestens 95 von 100 ankommt oder sauber aufgibt;
4. er sich nie so festfährt, dass ein Mensch ihn holen muss.

Fahrten, bei denen der Prüfrechner nicht mitkam (mehr als 10 verspätete Daten je Minute), zählen nicht und werden wiederholt.
