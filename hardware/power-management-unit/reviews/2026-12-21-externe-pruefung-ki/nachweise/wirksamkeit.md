# Wie viele Fehler findet diese Prüfung, und was fehlt vermutlich noch?

Anlage zu Abschnitt 10 des Berichts. Die Auswertung stammt vom 22. Dezember 2026, 20 Uhr (UTC), bei 518 Einträgen; Nachträge aus der Zeit danach sind gekennzeichnet.

**Das Wichtigste**

- Fehler, die klar gegen Datenblatt, Vertrag oder Stückliste verstoßen, findet die Prüfung fast immer: 78 von 80 Einzelversuchen, alle vier Prüfer zusammen 20 von 20.
- Falsche Befunde erkennt die Gegenprüfung zuverlässig: Beide Gegenprüfer lagen 24 von 24 Mal richtig.
- Von den echten Mängeln ab Stufe M (mittel), die zu seinem Auftrag passten, fand ein einzelner Prüfer nur rund jeden zehnten. Deshalb waren viele verschiedene Prüfgänge nötig.
- Ab Stufe M sind 140 verschiedene Punkte bekannt. Vermutlich fehlten da noch 12 bis 37, die meisten im Zusammenspiel mit Linux, Antrieben und Kabeln. *Nachtrag:* Acht davon wurden danach gefunden, fast alle in diesen Gebieten; rechnerisch sind also noch rund 4 bis 29 offen.
- Die Prüfung ersetzt weder Messungen am Prototyp noch eine Fachperson.

## Der Versuch

Eine Kopie der Unterlagen bekam 20 Fehler, je zwei aus zehn Arten, zum Beispiel vertauschte Anschlüsse, falsche Werte oder eine falsche Umrechnung in der Firmware. Vier Prüfer suchten getrennt: A1 und A2 in Schaltung und Layout, B1 und B2 in Teilen, Steckern, Firmware und Unterlagen. Zwei Gegenprüfer beurteilten je 24 Befunde zur echten Platine, davon 12 erfundene. Ein Treffer zählt nur, wenn Ort und Art stimmen.

| | richtig | 95-%-Bereich* |
|---|---|---|
| A1, B1, B2, jeder für sich | 20 von 20 | 83 bis 100 % |
| A2 | 18 von 20 | 68 bis 99 % |
| je zwei mit gleichem Auftrag; alle vier zusammen | 20 von 20 | 83 bis 100 % |
| leichte Fehler, alle Einzelversuche | 20 von 20 | 83 bis 100 % |
| mittlere Fehler | 40 von 40 | 91 bis 100 % |
| schwere Fehler | 18 von 20 | 68 bis 99 % |
| je Gegenprüfer: erfundene Befunde widerlegt, ebenso echte bestätigt | je 12 von 12 | 74 bis 100 % |

\* Dort liegt die wahre Quote mit 95 % Sicherheit; bei so wenigen Versuchen ist der Bereich breit.

Beide Gegenprüfer urteilten in allen 24 Fällen gleich. Acht der zehn Fehlerarten wurden in allen acht Versuchen gefunden, zwei in sieben von acht: vertauschte Anschlüsse und falsche Umrechnung in der Firmware. Beide Lücken stammen von A2.

## Warum das obere Grenzen sind

- Die Prüfer wussten, dass Fehler eingebaut sind. Durch eine automatische Einblendung sahen sie sogar die Zahl 20.
- Ihre Aufträge nannten passende Verfahren, und die Fehler verletzten klare Regeln.
- Alle Prüfer sind Läufe desselben KI-Modells und übersehen eher dieselben Dinge.
- Die Kopie enthielt auch alle echten Mängel. Von denen ab Stufe M, die zum Auftrag passten, fanden die Prüfer nur 6 von 50, bei weiterer Abgrenzung 6 von 76, also 8 bis 12 %. Ein Beispiel: TI zeichnet am Hauptschalter einen Kondensator, der auf der Platine fehlt. A1 und A2 nennen genau dieses Bild als Beleg für einen anderen Fehler, den Kondensator meldet keiner der vier.

## „In Ordnung“ ist unsicherer als ein Befund

Von 548 gegengeprüften Einträgen wurde keiner widerlegt; bei 271 wurden Schwere, Zahlen oder Umfang berichtigt. Aussagen „in Ordnung“ sind weniger verlässlich: A2 führte den Baustein mit den vertauschten Anschlüssen als richtig. Den fehlenden Kondensator hatte ein früherer Prüfer gesehen, aber für überflüssig gehalten.

530 solche Aussagen wurden in drei Durchgängen noch einmal angegriffen: 416 halten, 91 gelten nur mit einer Einschränkung, 15 halten nicht, 8 ließen sich nicht nachprüfen. Die Punkte, die dabei zum Vorschein kamen, sind erfasst. Rund 190 Aussagen aus der fünften Suchrunde wurden nicht noch einmal angegriffen.

## Was vermutlich noch fehlt

Finden getrennt arbeitende Prüfer überwiegend dieselben Punkte, ist wenig übrig; findet jeder etwas anderes, fehlt noch viel. Daraus folgt diese Schätzung aus 57 getrennten Prüfgängen und den späteren Runden:

| Gebiet, Punkte ab Stufe M | bekannt | fehlen vermutlich | obere Grenze der Schätzung |
|---|---|---|---|
| Leistungsteil und Schutz | 48 | 0 bis 1 | 11 |
| Not-Halt, Freigabe, Taster | 14 | 0 bis 1 | 15 |
| Messen und Laden | 9 | 0 bis 1 | 8 |
| Firmware der PMU | 10 | 0 | 3 |
| Kupfer, Wärme, Abstände | 7 | 0 | 3 |
| Fertigung und Teile | 13 | 1 bis 3 | 22 |
| Prüfstand, Messpunkte, Unterlagen | 6 | 0 bis 1 | 8 |
| Mechanik, Stecker, Kabel | 12 | 2 bis 7 | 42 |
| Verträge, Linux, Antriebe | 21 | 7 bis 35 | nicht begrenzbar |
| **zusammen** (eigene Schätzung, nicht die Summe) | **140** | **12 bis 37** | **83** |

**Die Zahlen sind eher zu niedrig.** Die Rechnung setzt voraus, dass alle Punkte gleich leicht zu finden sind und die Prüfer unabhängig arbeiten; beides stimmt nur zum Teil. Rückblickend sagte sie nach Runde 1 bis 4 noch 37, 22, 8 und 12 weitere Punkte voraus; gefunden wurden danach 59, 29, 23 und 15, jedes Mal noch innerhalb der Spanne. Die 140 Punkte sind von Hand gebildet; der Bericht grenzt sie anders ab und zählt 162 Befunde ab Stufe M.

Die vier Punkte, die damals als hoch (H) galten, wurden von je vier bis acht der 57 Prüfgänge gefunden. Einen gleich gut erkennbaren hätten alle zusammen nur mit rund 2 % Wahrscheinlichkeit übersehen. Für einen gut versteckten gilt das nicht.

## Nachprüfung der echten Platine

Vier Verfahren wurden vollständig auf die echte Platine angewandt:

- **586 Anschlüsse** gegen den Text der Datenblätter: keiner vertauscht.
- **191 Schutz- und Leistungsanschlüsse** auf dünne Stellen: nur die Schutzdiode D2, schon bekannt.
- **Alle Messwege, Schwellen und Pegel** durch die unveränderte Firmware: richtig, außer der Temperatur am Bremswiderstand (bekannt).
- **Schaltbilder der Hersteller** für alle 49 Bausteine: 40 vollständig, acht mit bekannten Abweichungen, eine neue.

Die ersten drei Verfahren fanden vorher in der Versuchskopie alle Fehler ihrer Art. Neu sind zwei kleine Punkte: Das Ereignis „Lebenszeichen von Linux fehlt“ meldet immer den Wert 0 (Stufe N, niedrig), und an U36 fehlt ein kleiner Kondensator gegen Störungen, nach Rechnung ohne Folge (Stufe I, Hinweis).

## Was daraus folgt

1. Weitere Prüfer mit demselben Auftrag bringen wenig, andere Verfahren viel.
2. Am meisten offen ist das Zusammenspiel mit Linux, Antrieben und Kabeln. Dort hilft ein Probelauf aller Abläufe am Prüfstand, zuerst ohne Motoren, mehr als weiteres Lesen.
3. Stützt sich eine Freigabe auf eine Aussage „in Ordnung“, sollte diese vorher ein zweites Mal geprüft werden.
