# Einzelauftrag ZT1: Stopp aus hohem Strom und Akkueingang (T04-01, T04-02)

T04-01 ist der schwerste noch ungeprüfte Befund (vorgeschlagen H): Beim Öffnen des Motion-Gates unter Last soll der Systembus überschwingen, Strom in den Akku zurückfließen, U1 die FETs Q4 bis Q6 im Rückstrom sperren und der Akkueingang für unter 1 µs tief negativ werden. Drei Prüfer arbeiten getrennt daran, jeder mit einem anderen Weg; danach entscheidet ein vierter. Sprich dich mit niemandem ab und lies die Dateien der anderen beiden (`A/gegenpruefung_einzeln/ZT1*.json`, `A/notizen/ZT1*`, `A/rechnungen/ZT1*`) nicht.

Klären muss jeder für sich, mit Zahlen min/typ/max:

1. Welche FETs sperren wann, und welcher Strom fließt dann in welche Richtung? (Netzliste, Lage der Body-Dioden, LM74930: Schwellen und Verzugszeiten für Vorwärts- und Rückstrom, Pulldown-Strom an DGATE und HGATE, Gate-Ladung von je drei parallelen FETs: Wie schnell reißt der Strom wirklich ab?)
2. Welche Elemente begrenzen oder dämpfen: C1, C408 bis C410 bei Gleichspannung, D1, D2 mit ihrer wirklichen Masseanbindung, eFuses U3/U4 und Eingangskondensatoren der Wandler, Avalanche von Q1 bis Q6, Kernverluste und Widerstand der Akkuschleife, Schaltgeschwindigkeit von Q7 bis Q10 über U2 (Pulldown, R7 bis R10, C400).
3. Induktivität und Widerstand der Akkuschleife: Kabel, Akku, BMS, Sicherung, Flächen der Platine; begründete Spanne.
4. Welcher Pin welches Bausteins sieht welche Spannung gegen seinen Massepin, wie lange, und was sagt das Datenblatt dazu (absolute Grenzwerte, Fußnoten, Pulsangaben, Anwendungshinweise, empfohlene Beschaltung)?
5. Bei welchen Motorströmen tritt es auf, und sind diese im bestimmungsgemäßen Betrieb zu erwarten (requirements.yaml, Entscheidungen, Stromgrenzen der Firmware)? Zählt ein Stopp aus diesem Strom zum normalen Betrieb?
6. Welche Schwere folgt daraus nach 6.2, und wie sicher ist die Aussage?
7. Welche Abhilfe wirkt nachweislich, und welche macht es schlimmer?

Ergebnis nach `A/gegenpruefung_einzeln/<deine Kennung>.json` in der Form der Gegenprüfung (`art_der_datei: "gegenpruefung"`, `bereich`: deine Kennung), Skripte `A/rechnungen/<deine Kennung>_*`, Notizen `A/notizen/<deine Kennung>.md`.
