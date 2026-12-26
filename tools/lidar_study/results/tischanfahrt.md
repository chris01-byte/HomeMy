# Virtuelle Tischanfahrt

Stand 24.12.2026. Ein virtueller Roboter erledigt die ganze Aufgabe am Tisch: Er sucht die Kante, fährt hin, steht 90 s zum Greifen, fährt zurück, nimmt den Arm in „Tragen“, dreht sich um 180° und fährt ab. Treiber, Filter, Kantenmessung, Anfahrt und der ganze Schutz sind der echte Code aus [`src/homemy_l2`](../../../src/homemy_l2/README.md). Sensoren, Antrieb und Odometrie sind nachgebildet. Der Arm springt zwischen seinen festen Haltungen, das Greifen selbst wird nicht gerechnet. **Am echten Roboter ist nichts davon geprüft.**

Gebraucht werden 25 bis 30 cm zwischen Schulter und Kante, höchstens 3° schief. Das Greiffeld reicht 17 cm nach jeder Seite seiner Mitte.

## Zufällige Starts

Wie eine Navigation ihn abliefern könnte: 0,95 bis 1,60 m vor der Kante, bis 20 cm neben der Linie, bis 15° schief. Der gemeldete Gegenstand liegt bis 5 cm daneben, die Odometrie misst bis 3 % falsch, die Tische sind 0,72, 0,75 und 0,78 m hoch.

| Reihe | gelungen | Abstand zur Kante | schief, höchstens | neben der Mitte des Greiffelds | hin | zurück, drehen, abfahren |
| --- | --- | --- | --- | --- | --- | --- |
| 1 cm Messrauschen | 20 von 20 | 28.0 bis 28.5 cm | 0.6° | 9.6 cm | 14 bis 19 s | 31 s |
| 2 cm Messrauschen | 20 von 20 | 28.3 bis 29.5 cm | 1.8° | 9.8 cm | 14 bis 19 s | 32 s |

Keine Berührung und kein Ruf nach einer Person in allen 94 Fahrten. Am engsten wird es, während der Arm am Tisch arbeitet: 2.4 cm zwischen „Bereit“ und der Platte. Beim Hinfahren bleiben mindestens 7 cm, beim Zurückfahren 4 cm.

**Mit dem Tempo der echten Kette:** Seit dem 24.12.2026 abends steht der `velocity_smoother` davor (0,12 m/s vor, 0,05 m/s zurück, 0,25 rad/s), und die Kantenmessung zählt nur noch das, was zum Tisch gehört. Vorher waren mit bis zu 0,15 m/s ebenfalls alle gelungen.

## Knappe Starts und Störfälle

| Fall | Ergebnis | Dauer |
| --- | --- | --- |
| gerade davor | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.1° | 16 s hin |
| nur 0,75 m davor, 20 cm daneben | ganze Aufgabe gelungen, 28.3 bis 28.3 cm, höchstens 0.7° | 20 s hin |
| 40 Grad schief | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.4° | 20 s hin |
| 35 cm daneben | ganze Aufgabe gelungen, 28.2 bis 28.2 cm, höchstens 0.5° | 21 s hin |
| Tisch 0,60 m hoch | ganze Aufgabe gelungen, 28.0 bis 28.0 cm, höchstens 0.1° | 16 s hin |
| Tisch 0,79 m hoch | ganze Aufgabe gelungen, 28.2 bis 28.3 cm, höchstens 0.2° | 16 s hin |
| Gegenstand an der linken Tischecke | ganze Aufgabe gelungen, 28.2 bis 28.8 cm, höchstens 0.7° | 18 s hin |
| Gegenstand an der rechten Tischecke | ganze Aufgabe gelungen, 28.2 bis 28.2 cm, höchstens 0.3° | 16 s hin |
| Tischdecke hängt 20 cm herunter | ganze Aufgabe gelungen, 28.9 bis 29.0 cm, höchstens 0.1° | 16 s hin |
| Person tritt für 6 s dazwischen | ganze Aufgabe gelungen, 28.4 bis 28.5 cm, höchstens 0.6° | 23 s hin |
| Netzwerkkabel 2 s ab, beim Fahren | ganze Aufgabe gelungen, 28.1 bis 28.2 cm, höchstens 0.2° | 21 s hin |
| Netzwerkkabel 2 s ab, beim Kriechen | ganze Aufgabe gelungen, 28.3 bis 28.4 cm, höchstens 0.5° | 21 s hin |
| L2 startet neu, 40 s | ganze Aufgabe gelungen, 28.2 bis 28.3 cm, höchstens 0.4° | 59 s hin |
| Scan vom Sockel fehlt 5 s | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.1° | 16 s hin |
| schwache Bremse 0,25 m/s², 0,25 s | ganze Aufgabe gelungen, 27.3 bis 27.5 cm, höchstens 0.1° | 16 s hin |
| Odometrie 10 % falsch | ganze Aufgabe gelungen, 28.6 bis 28.9 cm, höchstens 0.1° | 16 s hin |
| Person steht 10 s hinter ihm | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.1° | 16 s hin |
| Scan fehlt beim Zurück 8 s | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.1° | 16 s hin |
| Stuhl steht davor | lehnt ab: etwas steht vor der Kante oder die Kante ist rund, steht 130 cm davor | 12 s |
| Arbeitsplatte 0,90 m | lehnt ab: der Tisch ist 0,90 m hoch, steht 130 cm davor | 12 s |
| Wand statt Tisch | lehnt ab: keine Tischplatte, steht 130 cm davor | 12 s |
| runder Tisch, 1,2 m | lehnt ab: die Kante ist rund, steht 130 cm davor | 12 s |
| Arm schon beim ersten Halt in „Bereit“ | **kommt nicht an**: Der Schutz hält ihn 33 cm vor der Kante auf | 74 s |
| Arm schon beim ersten Halt in „Kamera vorn“ | ganze Aufgabe gelungen, 28.1 bis 28.3 cm, höchstens 0.1° | 16 s hin |
| Rechner stockt: Wolken fehlen 3 s | ganze Aufgabe gelungen, 28.2 bis 28.2 cm, höchstens 0.5° | 21 s hin |
| nur 0,65 m davor, 10 cm daneben | ganze Aufgabe gelungen, 28.1 bis 28.2 cm, höchstens 0.3° | 18 s hin |
| Vase und Teller am Tischrand | ganze Aufgabe gelungen, 28.3 bis 28.3 cm, höchstens 0.1° | 16 s hin |

## Was die Simulation gezeigt hat

- **Der Arm darf erst am Tisch hoch.** Hebt er schon beim ersten Halt in „Bereit“, hält der Schutz den Roboter 33 cm vor der Kante auf: Die Hand käme der Platte zu nah. Hängend oder in „Kamera vorn“ kommt er an.
- **22 cm zurück genügen nicht zum Wegdrehen.** Dort (0,50 m vor der Kante) kann er sich mit einem Gegenstand in „Tragen“ zur anderen Seite nur 16° drehen. Ab 0,58 m ist er nach beiden Seiten frei. Er fährt deshalb 0,68 m weit zurück, der Arm bleibt so lange in „Tragen am Tisch“.

Behobene Fehler:

| Fehler | Folge vorher |
| --- | --- |
| Die Kante wurde nur geradeaus gesucht | bei 40° schiefem oder 35 cm versetztem Start nicht gefunden |
| Der Haltespeicher zählte rückwärts gefahrene Strecke nicht mit | rief nach dem Zurückfahren grundlos nach einer Person |
| Er fuhr Drehungen auf der Stelle beim Zurückfahren einzeln zurück | Rückweg nach Hin- und Herdrehen aufgebraucht |
| Ein runder Tisch galt als gerade Kante | mehrere vergebliche Anläufe |

## Grenzen

- Anderen Dingen auf dem Tisch weicht der Arm hier nicht aus, das ist Sache seiner Bahnplanung. In einem ersten Aufbau stand die Vase im Weg des Arms, und er berührte sie in beiden Fahrten (bis 1,2 cm tief). Diese zwei Fahrten sind oben nicht mitgezählt. Danach stand die Vase neben seinem Weg.
- Der Tisch steht still und ist ein Kasten mit Beinen. Glasplatten fehlen, das misst Stufe D2.
- Ein Stuhl vor dem Platz beendet die Anfahrt mit einer Begründung. Einen anderen Platz muss der Planer wählen.
- Lage der Räder, Bremse und Reaktion sind Annahmen (0,5 m/s², 0,1 s).
- In der ganzen Simulation, mit den echten Programmen und einer Küche voller Möbel, fährt [`tischfahrt.py`](../tischfahrt.py); Ergebnisse in [`src/homemy_l2/README.md`](../../../src/homemy_l2/README.md#table-approach). Dort zeigte sich, was hier fehlte: Hier steht der Tisch immer frei im Raum.

Wiederholen: `python tischanfahrt.py alles <arm.urdf>`.
