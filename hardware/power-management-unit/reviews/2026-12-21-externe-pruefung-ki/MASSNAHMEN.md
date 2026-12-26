# Maßnahmenliste – PMU Rev A3

Stand 23. Dezember 2026. Alle Zahlen sind gerechnet, an der Platine ist nichts gemessen. „H“ heißt hoch, „M“ mittel, „N“ niedrig. Koordinaten in Millimetern. Freigaben erteilt nur der Projektinhaber.

## Was vor der Bestellung nötig ist

**Vorgeschlagenes Gesamturteil: `bestellfaehig_nach_behebung`.** Kein Befund hat die Schwere K, und neun haben die Schwere H. Nur zwei davon ([K-003], [K-004]) verlangen neues Kupfer. Beide liegen in einem Feld von rund 26 × 41 mm, und die Änderung ist an einer Kopie der Platine ohne DRC-Fehler erprobt. Die übrigen H-Befunde lösen Stückliste ([K-002], [K-005]), Bestelltext und Bohrmaß ([K-006]), Firmware ([K-008], [K-009]) oder eine Festlegung ([K-007], [K-001]). Messleitungen, Schwellen des Hauptschalters und die übrigen Hochstromwege bleiben unverändert. Eine begrenzte Änderung mit gezielter Nachprüfung genügt deshalb. Bedingung ist, dass alle H-Befunde behoben oder vom Projektinhaber ausdrücklich angenommen sind, ebenso die mittleren Befunde mit Platinenänderung.

**Gegenargumente.** Für nicht_bestellfaehig spricht: Neun H-Befunde sind viele. Sechs Änderungen an der Platine und rund 50 geänderte Bestückungsplätze sind in der Summe fast eine neue Runde. Das Filter an der Stoppkette ist noch an keiner Kopie erprobt, und die Wirkung des Leistungsteils ist gerechnet, nicht gemessen. Der Kurzschluss auf der Platine bleibt unbeherrscht. Startet der Hauptschalter danach wirklich von selbst neu, wird auch [K-017] zu H. Dagegen spricht: Die Felder berühren sich nicht, jede Änderung ist einzeln rücknehmbar, und der Prototyp läuft zuerst am begrenzten Netzteil. Wird Stufe 2 gewählt, gilt diese Begründung nicht mehr; dann lautet das Urteil nicht_bestellfaehig bis zur erneuten Prüfung.

### Kleinstes Paket

Enthalten sind alle Punkte der Stufe H und die Punkte, die nach der Bestellung nicht mehr oder nur mit Nacharbeit gehen.

| Nr. | Was | Paket | Grund nach Abschnitt 6.2 | Befunde |
|---|---|---|---|---|
| 1 | Systembus mit Elko 220 µF und 0,15 Ω stützen | P1 | H: Ein Stopp aus hohem Strom kann den Schutzbaustein des Hauptschalters beschädigen. Die Plätze fehlen auf der Platine. | [K-003] [K-023] |
| 2 | Schutzdiode D2 breit an Minus anschließen | P1 | H: Die Schutzfunktion hängt an einer 0,2 mm schmalen Bahn. Kupfer lässt sich später nur mit einem Draht ersetzen. | [K-004] |
| 3 | R7 bis R10 = 100 Ω, R400 = 4,7 kΩ | P1 | H: Beim Trennen eines Kurzschlusses wird der Treiber des Motion-Schalters überlastet. Muss mit dem Elko zusammen kommen. | [K-005] [K-018] [K-166] |
| 4 | C21 und C26 = 1 µF, C1 = 0,47 µF | P1 | M, gehört untrennbar zum Satz mit dem Elko; sonst Nacharbeit an drei Plätzen. | [K-022] [K-163] |
| 5 | C251 = 33 nF für den schnellen Abbruch | P1 | H: Ohne das kleinere Filter kommt der Abbruch der Firmware zu spät. Die Firmware selbst folgt vor den Antrieben. | [K-008] |
| 6 | U17 = TPS3839G18DBZR | P3 | H: Zwei gesperrte Anforderungen sind verletzt, weil der Hauptschalter ohne Taster wieder einschalten kann. | [K-002] |
| 7 | Dicke 1,60 bis 1,86 mm; 18 Bohrungen auf 0,30 mm | P4 | H: Die Klemmen J1 bis J6 sind für dünnere Platinen nicht zugelassen. Die größeren Bohrungen machen die Dicke fertigbar. | [K-006] [K-182] |
| 8 | Schutzdiode D1 mit 16 Vias und breiter Plusseite | P2 | M mit Platinenänderung: Bei defekter D1 schmelzen sonst ihre Vias, bevor die Akkusicherung öffnet. | [K-031] |
| 9 | 13 Vias aus Lötflächen schieben | P2 | M mit Platinenänderung: Lot läuft ab. Eine offene Lötstelle an D415 nimmt dem Motion-Schalter unbemerkt den Schutz. | [K-040] |
| 10 | Filter vor U27 und U23, Kondensator 100 nF auf den Platz R219 | P2 | M mit Platinenänderung: Eine Entladung kann die Arme fallen lassen. Nachrüsten geht nur 0,20 mm neben einem gefährlichen Nachbarpin. | [K-036] |
| 11 | Einpresslöcher, Oberfläche und Kupferdicke festlegen | P4 | M: Hülse, Oberfläche und Kupfer sind nach der Fertigung endgültig. Muster und Schliff müssen mitbestellt werden. | [K-037] [K-038] [K-039] |
| 12 | Einpressrichtung der Klemmen zeichnen und drucken, Stecker und Messpunkte beschriften | P2 | M: Eingepresste Klemmen lassen sich nicht drehen; an J2 zeigt der Druck die falsche Seite. Vertauschte Stecker fallen ohne Beschriftung nicht auf. | [K-034] [K-046] |
| 13 | Schablone, Lötprofil, Reinigung, Polaritätsprüfung vorschreiben | P4 | M: Fehlende Paste, Rückstände und verdrehte Teile sind später nur mit Nacharbeit zu beheben. | [K-041] [K-042] [K-032] [K-047] |
| 14 | Falsche und nicht lieferbare Teilenummern ersetzen | P3 | M: Zwei Nummern gibt es nicht, 14 weitere sind knapp. Ohne Ersatz ist die Bestückung nicht bestellbar. | [K-013] [K-043] [K-044] [K-045] |
| 15 | Bestückungswerte aus P3 in einem Durchgang ändern | P3 | M: Je Teil kostet das vorher nichts, danach Lötarbeit an rund 30 Plätzen und neue Fehlerquellen. | [K-011] [K-050] [K-020] [K-021] [K-024] [K-025] [K-026] [K-027] [K-028] [K-029] [K-030] [K-033] |
| 16 | Zwei Festlegungen ohne Platinenänderung | P8 | H: Zwei gesperrte Anforderungen sind verletzt. Zeile „15-A-Sicherung“ streichen (P8) und kurze Rückladung regeln (P7). | [K-007] [K-001] |
| 17 | Bestellung unter Auflage: keine Antriebe vor der Firmware | P6 | H: Beides ist nur durch Firmware lösbar. Der Projektinhaber nimmt die offene Zeit ausdrücklich an. | [K-008] [K-009] |

Lässt sich das Filter (Zeile 10) nicht in den beiden kleinen Feldern unterbringen, entfällt es dort. Dann werden 1 nF nachgerüstet und vor Versuchen mit Armen geprüft.

### Nachprüfung der Änderung

1. Netzliste alt gegen neu: Nur die genannten Teile, Werte und Netze unterscheiden sich; ERC und DRC mit Schaltplanabgleich ohne neue Meldung und ohne neue Ausnahme.
2. Kupfer und Bohrungen je Lage alt gegen neu: Unterschiede nur in den genannten Feldern; Zonen neu gefüllt, Kupferinseln mit Viazahl aufgelistet.
3. D2 Pin 2 ohne die alte dünne Bahn mit J2 verbunden, gerechnet höchstens 3 mΩ; D1 mit 16 Vias und 8,4 mm Plusseite.
4. Elko und 0,15 Ω: Polung, Abstand, Höhe 20 mm, Abstand zu Q6, Impulsfestigkeit des Widerstands; Stopp und Kurzschluss mit den Leitungswerten des neuen Layouts nachrechnen.
5. Stoppkette von J22 bis zum Latch U27 und Fehlerweg bis U23 Pin für Pin neu lesen, einschließlich Bruch jedes neuen Bauteils.
6. Alle versetzten Vias, 18 vergrößerten Bohrungen und Pastenfenster einzeln ansehen.
7. Jeder geänderte Wert in Schaltplan, Stückliste, Bestückungsdaten und Firmwareliste gleich; Schwellen der eFuses und der Messteiler neu gerechnet; alle Nummern am Bestelltag abgefragt.
8. Bestelltext, Jobdatei, Bohrliste und Prüfsummen stimmen überein; schriftliche Zusagen des Fertigers zu Dicke, Hülse, Oberfläche und Muster liegen vor.
9. Haltespannung der Schutzdiode PTVS1 an losen Teilen gemessen.
10. Eine zweite Person ohne Anteil an der Änderung prüft. Ändert sich Kupfer außerhalb der Felder oder scheitert ein Punkt, ist eine neue Layoutrunde mit erneuter Prüfung nötig.

## Entscheidungen des Projektinhabers

Geordnet nach Dringlichkeit. Nummer 1 bis 7 vor der Bestellung, 8 und 9 vor dem ersten Akkubetrieb, 10 bis 12 vor den Antrieben.

### 1. Wie viel wird vor der Bestellung an der Platine geändert?

Zwei schwere Mängel lassen sich nur im Kupfer beheben. Einige mittlere Mängel auch; sie kosten jetzt wenig und später viel.

- **Nur die schweren Mängel:** Kleinste Änderung. Es bleiben eine mögliche Brandstelle an D1, offene Lötstellen und ein störempfindlicher Stoppkreis.
- **Kleinstes Paket aus diesem Dokument:** Sechs begrenzte Änderungen: D2 mit Elko, D1, 13 Vias, zwei Filter, 18 Bohrungen und der Aufdruck. Danach genügt eine gezielte Nachprüfung.
- **Zusätzlich Stufe 2 des Leistungsteils:** Zwölf weitere Teile an den Schutzbausteinen. Das ist eine neue Layoutrunde mit erneuter Prüfung.

**Empfehlung:** Das kleinste Paket. Stufe 2 in die nächste Fassung nehmen, wenn Messwerte vorliegen. [K-003] [K-004] [K-031] [K-036] [K-040] [K-182] [K-035] [K-017] [K-178]

### 2. Darf der Hauptschalter nach einem Fehler von selbst wieder einschalten?

Nach einem kurzen Aussetzer des Akkus oder einer Überlast am Netzteil geht der Roboter heute ohne Tastendruck wieder an. Die Antriebe bleiben dabei gesperrt. Ihre eigene Vorgabe verbietet das.

- **Anderen Baustein bestücken:** Gleiche Bauform, keine Platinenänderung. Laut Händlerübersichten im Netz (abgerufen am 23. Dezember 2026, Bestandszahlen ohne Datum) führen DigiKey und Mouser mehrere Tausend Stück; am Bestelltag prüfen.
- **Nur mit Firmware begrenzen:** Wirkt beim ersten Einschalten auf einen Fehler zu spät oder gar nicht.
- **Vorgabe ändern:** Der Roboter darf dann ohne Bedienung wieder angehen.

**Empfehlung:** Anderen Baustein bestücken und am Muster nachweisen, auch mit gedrücktem Taster. [K-002]

### 3. Darf kurz Strom in den Akku zurückfließen?

Nach hoher Last kann für 0,04 bis 0,2 Sekunden Strom in den Akku fließen. Für den Akku ist das unbedeutend, Ihre Vorgabe erlaubt aber gar keine Rückladung.

- **Kurze Rückladung zulassen:** Höchstens 3 Amperesekunden je Vorgang; die Firmware meldet längere Rückströme.
- **Vorgabe unverändert lassen:** Dann ist eine andere Schaltung nötig, und die Bestellung wartet.

**Empfehlung:** Zulassen, mit der Grenze von 3 Amperesekunden, und am Prototyp messen. [K-001] [K-087] [K-209]

### 4. Darf bestellt werden, obwohl zwei schwere Mängel erst durch Firmware enden?

Die Freigabe auf einen Kurzschluss und ein dauernd eingeschalteter Bremswiderstand sind erst mit neuer Firmware beherrscht.

- **Bestellen mit Auflage:** Kein Antrieb und keine Bremswiderstände am Akku, bis beide Punkte nachgewiesen sind.
- **Erst Firmware fertigstellen:** Sicherer Ablauf, aber der Nachweis braucht am Ende doch die Platine.

**Empfehlung:** Bestellen mit Auflage und die Auflage schriftlich festhalten. [K-008] [K-009]

### 5. Welche Risiken nehmen Sie für den Prototyp an?

Ein Kurzschluss direkt auf der Platine oder an der Akkuleitung kann Schutzbausteine zerstören. Einschalten auf einen Kurzschluss kann den Hauptschalter zerstören. Auch einige mittlere Punkte bleiben im Kupfer unverändert. Außerdem sind 72 mittlere Befunde erst vor den Antrieben und 5 erst im Betrieb fällig. Das Prüfkonzept verlangt, mittlere Befunde vor der Bestromung zu klären; die Abweichung nehmen Sie hier mit an.

- **Annehmen, mit Regeln:** Leitung schützen, Klemmen abdecken, nach einem Kurzschluss erst messen. Die Platine gilt danach als beschädigt.
- **Nicht annehmen:** Neue Layoutrunde mit Stufe 2 und 3; der Kurzschluss an J1 und J2 bleibt auch dann offen.

**Empfehlung:** Annehmen. Für den Prototyp genügen Abdeckung, Regeln und eine Ersatzplatine. [K-010] [K-015] [K-016] [K-017] [K-012] [K-014] [K-019] [K-035] [K-097]

### 6. Welche Oberfläche und welcher Fertiger?

Der Hersteller der Klemmen empfiehlt Zinn statt Gold. Nicht jeder Fertiger bietet das an.

- **Zinn bei einem Fertiger, der alles zusagt:** Passt zu den Klemmen; die Platine muss zügig verarbeitet werden.
- **Gold behalten:** Größere Auswahl; vorher ist ein Einpressversuch Pflicht.

**Empfehlung:** Zinn. Gold nur, wenn kein Fertiger zusagt, und dann mit Einpressversuch. [K-037] [K-006] [K-038] [K-180]

### 7. Bleibt die Sicherung im Kabel der Bremswiderstände?

Die externe Stückliste nennt eine 15-A-Sicherung. Ihre Vorgabe erlaubt nur die Akkusicherung. Löst sie aus, fehlt die Bremse, und niemand merkt es.

- **Streichen:** Die Vorgabe bleibt gültig. Das Kabel wird kurz, dick und hitzefest.
- **Behalten:** Zwei Vorgaben sind zu ändern, und die Bremse ist vor jeder Versuchsreihe nachzumessen.

**Empfehlung:** Streichen. [K-007] [K-127] [K-122]

### 8. Wie wird der Akku angeschlossen und im Notfall getrennt?

Der Stopp-Taster hat nur einen Weg. Außerdem werden die Akkukabel öfter gelöst, als bei der Entscheidung gegen einen Verpolschutz angenommen. Zwei Messungen am Akku brauchen Ihre Zustimmung.

- **Trennschalter, verpolsicherer Stecker und passende Sicherung am Akku:** Ein zweiter, unabhängiger Weg; dazu kommen Kosten und Platz.
- **Nur mit Stopp-Taster und Arbeitsregeln:** Ein einzelner Fehler kann den Stopp aufheben, ein Vertauschen die Platine zerstören.

**Empfehlung:** Trennschalter, Stecker und Sicherung vorsehen; Messungen mit eigener Sicherung und höchstens 10 A zulassen. [K-112] [K-113] [K-072] [K-057] [K-198]

### 9. Bekommen Ladeleitung und Abgänge eigene Sicherungen?

Mittlere Fehlerströme in Arm-, Fahr- und Liftkabeln schaltet während einer Bewegung nichts ab. Die Ladeleitung ist ungeschützt. Ihre Vorgabe verbietet weitere Sicherungen.

- **Sicherungen im Kabelbaum zulassen:** Drei Vorgaben sind zu ändern; die Platine bleibt gleich.
- **Vorgabe neu bestätigen:** Betrieb nur unter ständiger Aufsicht mit erreichbarem Trennschalter.

**Empfehlung:** Ladeleitung sofort sichern; Abgänge spätestens vor dem Betrieb ohne ständige Aufsicht. [K-048] [K-134] [K-289]

### 10. Sofort anhalten oder erst die Arme ablegen?

Bei ausgefallenen Messwerten, leerem Akku oder zu hoher Temperatur sperrt die Firmware heute sofort. Die Arme fallen dann.

- **Erst ablegen:** Die Arme fallen nicht; der Roboter läuft höchstens 10 Sekunden länger.
- **Sofort sperren:** Einfach, aber die Arme fallen auch bei harmlosen Ausfällen.

**Empfehlung:** Erst ablegen. Kurzschluss, Not-Halt und Überstrom sperren weiter sofort. [K-141] [K-129] [K-130] [K-224] [K-100]

### 11. Ab welcher Akkuspannung kehrt der Roboter um?

Die heutigen Stufen kommen bei Last zu spät. Höhere Stufen kosten etwas Laufzeit. Zugleich sollen engere Grenzen für Einstellungen gelten, die Sie früher weiter bestätigt haben.

- **35,0 / 34,5 / 33,0 V, Start ab 33,5 V, engere Grenzen:** Frühere Rückkehr, seltener fallende Arme.
- **Heutige Werte behalten:** Mehr Laufzeit; bei schwachem Akku fallen die Arme.

**Empfehlung:** Die höheren Stufen und engeren Grenzen; nach der Messung am Akku endgültig festlegen. [K-094] [K-095] [K-241] [K-215] [K-155] [K-156] [K-234]

### 12. Wer darf nach einem Stopp durch eine Person wieder freigeben?

Heute kann Software einen Halt sofort aufheben. Auch der einzige Bedienknopf hält die Arme nicht an.

- **Nur eine Person:** Der Halt bleibt, bis jemand ihn aufhebt. Ein zweiter Druck hält die Arme in ihrer Stellung.
- **Software darf weiter freigeben:** Bequemer, aber gefährlich, wenn noch jemand im Arbeitsraum ist.

**Empfehlung:** Nur eine Person; Wiederholungen ab dem zweiten gleichen Fehler ebenso. [K-104] [K-102] [K-103] [K-105] [K-106]

Kleinere Festlegungen gelten ohne Rückfrage, bis der Projektinhaber etwas anderes sagt: Prototyp nur in trockenen Innenräumen, Laden nur ausgeschaltet und unter Aufsicht, höchstens 40 °C Luft an der Platine.

## Pakete

Jeder Befund steht in genau einem Paket. Bedingte Empfehlungen („wird das Layout geöffnet“) gelten nur für die Felder aus P1 und P2; alles andere am Kupfer gehört zu P10.

### P1 Leistungsteil

Stufe 1 gehört in diese Bestellung und nur als Ganzes: Der Elko ohne die 100 Ω belastet U2 stärker als heute. Stufe 2 braucht eine neue Layoutrunde und kommt in der nächsten Fassung. Rücknahme: Elko nicht einlöten, alte Werte bestücken.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Stufe 1: Systembus stützen | Elko: Plus bei (99,5 / 103,95), Minus bei (94,5 / 103,95); Widerstand bei (100,15 / 93,45) | 220 µF/100 V mit 0,15 Ω/1 W in Reihe; zusammen 0,12 bis 0,30 Ω; Elko von Hand nach T2 | [K-003] [K-023] | Stopp aus 110 A gerechnet: Akkueingang nie negativ, eFuse-Eingang höchstens 60 V. Messen mit Lastwiderständen |
| Stufe 1: D2 breit an Minus | In2, x 100–116, y 76–92 mm | eigene BATT_N-Fläche, Mindestbreite 0,5 mm; dünne In1-Bahn und drei Vias löschen | [K-004] | D2 Pin 2 gegen J2 höchstens 3 mΩ |
| Stufe 1: Motion-Gate entlasten | R7 bis R10; R400; C251 | 100 Ω statt 10 Ω; 4,7 kΩ statt 1 kΩ; 33 nF statt 100 nF (für den Abbruch durch die Firmware, P6); D415 bleibt | [K-005] [K-018] [K-166] | SRC von U2 über −20 V beim Kurzschlussversuch mit begrenzter Energie |
| Stufe 1: Eingänge der eFuses und U1 stützen | C21, C26; C1 | 1 µF/100 V X7S; 0,47 µF/100 V X7R (nie 1 µF ohne Vorwiderstand) | [K-022] [K-163] | Kurzschluss an J9: Eingang unter 60 V |
| Kurzschluss direkt an der Klemme | J3 bis J6, J8 | jetzt: Isolierkappen vor jedem Einschalten. Stufe 2: Filter 2 × 4,7 Ω und 2 × 100 nF C0G an U2 | [K-035] | Flanke an TP8 unter 50 V/µs ab 0,3 m Kabel |
| Stufe 2: Versorgung und Pins von U1 | VS von U1; C4 | 100 Ω, Schottkydiode, 1 µF; C4 = 22 nF erst nach Versuch an der Prüfplatine, sonst 1 nF lassen | [K-016] [K-017] | Prüfplatine: Anlauf 28 bis 42 V, kein Schwingen |
| Stufe 2: 10-V-Regler U30 | Eingang U30, C300, D64 | Reihendiode 1N4148WS, 4,7 µF, D64 entfällt; bis dahin nach jedem Kurzschluss messen | [K-012] | TP27 gegen J14.2: 9,97 V ± 0,3 V |
| Risiko Akkuleitung und Start auf Kurzschluss | J1, J2; Q1 bis Q3 | Leitung mechanisch schützen; heutiger Typ, PSMN1R0-100ASE nur bei Lieferbarkeit | [K-010] [K-015] | Entscheidung 5 |
| Offene Bauteileigenschaften | D1, D2, U1 bis U4 | Haltespannung PTVS1 an losen Teilen messen; Fragen an TI und Bourns | [K-178] | Haltespannung bei 42,5 V reicht zum Löschen |

### P2 Übrige Layoutänderungen

Jede Änderung liegt in einem eigenen Feld und lässt sich einzeln zurücknehmen. Alles andere am Kupfer bleibt gleich.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Schutzdiode D1 verstärken | F.Cu x 25–31,2, y 68,4–76 und x 23–30,5, y 61–67,8 mm; LOGIC_GND auf In1 aussparen | 16 statt 4 Vias 0,8/0,4 mm; Plusseite 8,4 mm breit | [K-031] | Kopie erprobt, DRC ohne Fehler; Vias zählen |
| Vias aus Lötflächen schieben | D415, R408, U10.24, U56.4, J16.3 und acht weitere | 13 Vias, mindestens 0,20 mm neben die Lötfläche; zwölf Nachbarn mitprüfen | [K-040] | Prüfung „Bohrung in Pastenöffnung“ meldet nur U3 und U4 |
| Löschwege gegen Störungen filtern | U27 Pin 6, U23 Pin 7, U27 Pin 8 | je 1 kΩ und 2,2 nF C0G; 33 kΩ an U27.6; 100 nF an U27.8; auf den Platz R219 ein Kondensator 100 nF statt 100 kΩ | [K-036] | Not-Halt-Probe; Entladung bis 4 kV vor Versuchen mit Armen |
| Bohrungen vergrößern | 18 Vias in den Masseflächen U10 und U30 | 0,20 auf 0,30 mm; an U30 Pad 0,60 mm | [K-182] | Bohrliste ohne 0,20 mm |
| Klemmen eindeutig drucken | J1 bis J6; Pfeil an J2 auf y ≈ 118,5 mm | Strich an der Schraubseite, dazu bemaßte Montagezeichnung | [K-034] | Zeichnung gegen Platine geprüft |
| Übrigen Druck in einem Zug ändern | J3 bis J24, Messpunkte, C6, R29, Titel | Funktion, Spannung, Polung; „J22 STOPP 3,3 V“; „HomeMy PMU Rev A3“; Striche 0,15 mm | [K-046] [K-188] [K-189] | Druckbild gegen Netzliste gelesen |
| Kleine Fertigungspunkte | J22.1; D1, D2; fünf Messpunkte; 17 Lötflächen | nur mitnehmen, wenn sie in den geöffneten Feldern liegen; sonst Hinweis an den Bestücker | [K-184] [K-185] | Rückfrage des Fertigers beantwortet |
| Masse nach dem Füllen nachweisen | alle Kupferinseln der Leistungsnetze | Liste mit Viazahl; BATT_N in eigener Prüfgruppe | [K-175] | Liste liegt dem Bestellpaket bei |

### P3 Stückliste und Bestückung

Alle Werte in einem Durchgang ändern: Schaltplan, Stückliste und Bestückungsdaten zusammen. Rücknahme je Zeile über den alten Wert.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Selbsttätiges Wiedereinschalten verhindern | U17 | TPS3839G18DBZR statt TPS3839K33DBZR; Aufdruck PZAI | [K-002] | Unterbrechungen 2 bis 50 ms, Überlast 3 bis 6 Ω: nie von selbst ein |
| Fehlereingang mit Reserve | R215 | 10 kΩ statt 47 kΩ; Firmware mit zwei Abtastungen | [K-172] | IO35: mindestens 0,3 V Reserve |
| Not-Halt-Rücklesung und Prellen | R402; C243 | 10 kΩ statt 1 kΩ; 2,2 µF statt 100 nF | [K-020] [K-021] | Stopp 1,5 bis 4,0 ms nach dem Öffnen |
| eFuses anpassen | R41, R47, R51, R57; R46, R56; R40 | 137 kΩ; 100 kΩ; 5,36 kΩ | [K-024] [K-025] | Einbruch 36 auf 22 V für 50 ms ohne Abschalten |
| Hochohmige Knoten und Akkumessung | R417, R29; Kondensator auf R29; R225; Keramik | 22 kΩ; 10 nF C0G; 15 kΩ mit Firmwarefaktor 1,015; weiche Anschlüsse, zuerst C408 bis C410, auch C202 | [K-033] [K-191] [K-011] | R29.1 gegen BATT_N rund 13 kΩ |
| Analogeingänge | R252, R256; R260, R261, R324, R404; R414; Teiler | 6,98 kΩ; 47 kΩ; 22 kΩ; Teiler 0,1 %; Firmware im selben Schritt | [K-028] [K-029] [K-050] | 300 Kaltstarts; Busfehler höchstens ±0,9 V |
| Bremschopper | C305; R329; D416 | 2,2 nF C0G; 10 kΩ; BAV199LT1G | [K-027] [K-170] [K-026] | T5: eine Ausschaltung je Zyklus, Abschaltung bis 84,4 °C |
| CAN und Dienststecker | D40; C245, R245; R226, R227; J23 | nicht bestücken; 4,7 nF/1 kV, 1 MΩ/400 V; 2,2 kΩ und 100 kHz; J23 leer | [K-030] [K-177] [K-173] [K-202] | CAN 1 Mbit/s ohne Fehler |
| Nicht lieferbare und falsche Nummern | C245, D64, C3, C10, R325, U51 und weitere | Ersatz je Zeile mit Hersteller; C10 nur 15-mm-Typ; C3 zuerst sichern | [K-013] [K-165] [K-043] [K-044] [K-045] | alle Nummern am Bestelltag abgefragt |
| Fühler und Regler | TH20, TH21; U12; U21 | NCU18XH103F60RB; U12 und U21 unverändert, nach Fehlstart 6 s warten | [K-171] [K-168] [K-167] | Fühlervergleich unter 15 K |

### P4 Fertigerangaben und Bestelltext

Nach dem Auftrag nicht mehr änderbar. Vorher schriftlich zusagen lassen.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Dicke | Bestelltext, Lagenaufbau | 1,60 bis 1,86 mm zwischen den äußeren Kupferflächen, ohne Lack | [K-006] | Messwerte an den Ecken und neben J1 bis J6 |
| Oberfläche | Bestelltext, Jobdatei | chemisch Zinn, mindestens 1 µm; sonst Entscheidung 6 | [K-037] | Einpressversuch am Muster |
| Einpresslöcher und Kupfer | 48 Löcher; Außen- und Innenlagen; Vias | Hülse 38 bis 50 µm, Ziel 45 µm; außen fertig 70 µm, innen 25 µm; 0,30 und 0,40 mm sind Bohrer | [K-038] [K-039] | Lochprotokoll, Schliff, Musterplatine desselben Loses |
| Pastenschablone | U1; U3, U4, U2, U11; übrige | 0,10 mm; 0,125 mm; 0,15 mm; Fenster nicht zusammenfassen | [K-041] [K-306] | U1 röntgen |
| Bestückerangaben | Lot, Flussmittel, Prüfung | SAC305, Harzflussmittel, IPC-A-610 Klasse 2, optische Prüfung, reinigen, kein Ultraschall | [K-042] [K-032] | Sauberkeitsnachweis, Fotos der ersten Platine |
| Lage und Aufdruck gepolter Teile | 98 Teile, D1 und D2 namentlich; Q1 bis Q10, U17, U26 | Drehsinn, Soll-Lage, Aufdrucktabelle | [K-164] [K-179] [K-047] | Polaritätsprüfung vom Bestücker bestätigt |
| Prüfungen an der Leerplatte | alle Netze; Akku gegen Logikmasse | elektrischer Test, 100 V Isolation, IPC-6012 Klasse 2, NT1 bis NT10 als gewollt nennen | [K-169] [K-174] [K-181] | Prüfberichte liegen bei |
| Machbarkeit klären | Laminat, Lack, Rand, größte Maße | Tg 125 bis 135 °C; Lack höchstens 0,05 mm aufweiten; 280 × 260 mm; Rand ab 5 mm | [K-180] [K-183] [K-187] | schriftliche Zusage zweier Fertiger |
| Bestellpaket stimmig machen | Skripte, Manifest, Textbausteine | Lochzahl, Dicke und Prüfsummen aus der Platine erzeugen | [K-304] [K-186] [K-307] | Zeile für Zeile gegen die Fertigungsdaten gelesen |

### P5 Firmware vor dem ersten Einschalten

Gilt, bevor die PMU mit ESP32 am Hauptpfad läuft. Rücknahme über die vorige Firmware, aber nie mit anderen Widerstandswerten mischen.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Sicherer Start | app_main() | IO11 bis IO13 zuerst low; Freigabe erst nach zwei Lebenszeichen und 250 ms; hängende Aufgabe startet neu | [K-101] [K-142] [K-143] | Absichtlicher Absturz, TP21 und TP34 mitschreiben |
| Messwerte an die neue Bestückung anpassen | ADC | Fühler und IO5 mit 2,5 dB, Busse 6 dB, Teiler 31,65; Bruch am Rohwert 4095 | [K-128] [K-129] [K-200] | Zweipunktabgleich bei 5 und 12 A |
| Ausfall einer Messung beherrschen | INA228, Systembus | gegenseitig prüfen, Fehler neu lesen, höchstens 50 ms halten; INA-Ausfall ist kein Schalterdefekt | [K-130] [K-154] [K-233] | Leitungen im Hosttest trennen |
| Hauptschalter prüfen | ESP_MAIN_HOLD | 100 ms: über 20 mA; 2 s: über 20 mA oder Bus über 15 V und Abfall unter 1 V/s | [K-089] [K-195] | mit Elko und 5 V an J11 kein Fehlalarm |
| Akkustufen und Startsperre | Parameter | 35,0 / 34,5 / 33,0 V; Start gesperrt unter 33,5 V, nach Entscheidung 11 | [K-094] [K-095] | Start bei 30,5 bis 33,7 V erproben |
| Grenzen und Regeln der Parameter | Parametertabelle | ein Schritt vor der ersten Einrichtung: i_stop 50 A, ov_stop 44,2 bis 45,0 V, uv_shutdown − 5 · R ≥ 30,7 V, arms_park_max 9 s | [K-215] [K-155] [K-156] [K-234] [K-235] [K-253] [K-254] | Startwerte gültig, falsche Eingaben abgelehnt |
| Regeltakt schützen | Flash, CAN | 25 ms Pause je Sektor, höchstens acht Rahmen je Durchlauf; Startverzögerung 3 s | [K-236] [K-237] [K-238] | größte Lücke unter 100 ms |
| Taster und Fehlstart | J20, LED | LED vor der Suche im Flash; Linux erst nach 120 s als fehlend werten | [K-244] | Tastendruck während des Hochfahrens |

### P6 Firmware vor den Antrieben

Ohne diese Punkte wird kein Antrieb angeschlossen. Dazu gehören die Verträge mit der Robotersoftware.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Freigabe auf Kurzschluss abbrechen (H) | Motion-Strom, C251 = 33 nF | alle 0,2 ms prüfen, über 15 A sofort sperren, keine Wiederfreigabe ohne Quittung | [K-008] [K-093] | Hochlauf unter 12,5 A; Kurzschluss mit kleiner Energie |
| Bremschopper überwachen (H) | INA228, J15 | Stromprobe über 5 A sperrt; Warnung 65 bis 70 °C, Stopp 75 °C; ungültiger Fühler sperrt nur vor der Freigabe | [K-009] [K-217] [K-124] [K-125] [K-223] | T5 mit Dauerlast aus begrenzter Quelle |
| Q41 auslöten | Q41 Pads 3 und 2 | 0 Ω, erst nach Nachweis des Stopps an J15 | [K-121] | Fühlerbruch im Energieimpuls: Bus bleibt bei 43 V |
| Teilkurzschluss, Rückstrom, Mittelwert | Akkustrom | Differenz über 13 A (nach Abgleich 10 A) stoppt geplant; gesperrt über 8 A öffnet; unter −0,5 A melden; Mittel über 50 A stoppt | [K-086] [K-087] [K-100] [K-203] | Fälle als Hosttest und mit Lastwiderstand |
| Schalter überwachen | Q1 bis Q10, Motion-Bus | 6 V Abstand für 20 ms sperrt; 1 V Abfall in 5 s; bei Defekt nach höchstens 1 s öffnen; Defekt dauerhaft speichern | [K-088] [K-092] [K-111] [K-153] [K-269] | überbrückter Schalter ohne Antriebe |
| Ursachen festhalten, Not-Halt vergleichen | IO35 bis IO38, IO42, IO47 | Flanken per Interrupt; Latch muss nach jedem Stopp fallen | [K-090] [K-116] | Not-Halt-Probe |
| Regeln für die neue Freigabe | CAN-Vertrag | Bus unter 12 V, oder Antriebe aus und Bus fällt seit 3 s; mindestens 5 s; ab zweitem gleichem Ereignis Person | [K-091] [K-106] [K-270] | eine gemeinsame Liste im Vertrag |
| Halt durch eine Person | Service-Seite, Sperrbit 15 | nur eine Person hebt auf; Stopp immer möglich; veraltete Anzeige kennzeichnen | [K-104] [K-105] [K-107] [K-108] | Ablauf ohne Anmeldung und ohne Netz |
| Taster und LED | J20, J18 | Warnung ab 1 s; zweiter Druck hält die Stellung; eigenes Bild für scharfe Antriebe, Leerlauffrist 5 min | [K-102] [K-103] [K-157] | Entscheidung 12 |
| Geordnet statt fallend stoppen | app.c | Stufe 3, 80 °C, Leerlauf und fehlender Ladestromsensor nur mit geplantem Stopp; auf Stillstand warten | [K-141] [K-152] [K-224] | Arme liegen vor dem Sperren |
| Strom, Moment und Haltekraft | Bewegungsvertrag | 45 A Spitze, 35 A dauernd, J8 10 A; RS00 3,6 Nm, RS02 6 Nm dauernd; Rückspeisung höchstens 8,6 A; ohne Chopper sofort flache Rampen | [K-096] [K-098] [K-099] [K-222] | Arm gegen Anschlag höchstens 25 A |
| Ausfall von Leitungen und Diensten | RS485, CAN, Linux-Dienst | 0,3 s ohne Antwort stoppt; CAN_TIMEOUT 0,2 bis 0,5 s; ein Melder; getrennte Verbindungen | [K-109] [K-117] [K-131] [K-144] [K-145] [K-146] [K-239] | Stecker aufgebockt abziehen |
| Bitten, Zustände und Neustart | Verträge Linux und PMU | Ausführender, Frist, Antwort je Bitte; „Antriebe aus“ gilt für alle 16; nach jedem Stopp neu einrichten | [K-218] [K-147] [K-148] [K-149] [K-150] [K-151] | 20-mal herunterfahren |
| Protokoll der Gelenke | RS00, RS02 | privates Protokoll, V_MIN = −33, V_MAX = +33 rad/s; ohne Einlernlauf 14 000 mAh setzen | [K-220] [K-225] [K-138] | Skalierung ohne Strom prüfen |
| Vertrag über Sicherheit | Unterlage | Kraft, Geschwindigkeit, Arbeitsraum mit Zahlen | [K-308] | vor Versuchen mit Personen in Reichweite |

### P7 Prüfstand, Messungen und Kontrolle

Kein Schritt ändert die Platine. Eine anwesende Person gibt jede Stufe frei.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Vor dem ersten Einschalten stromlos messen | T0-Liste | 87 Netzpaare, 40 Sollwerte neu gerechnet; Systembus rund 30 kΩ, NT9 und NT10 unter 0,1 Ω, U2.13 und U1.15 höchstens 0,1 Ω | [K-054] [K-062] [K-069] [K-071] [K-074] | Protokoll vollständig |
| Netzteile und Reihenfolge | T0, Taster, T2, Stufe B | Polung messen; 20 mA, 0,1 A, 1 A; T2 erst ohne, dann mit Elko; J11 ab 3,4 V hochfahren | [K-201] [K-079] [K-080] | TP14 3,25 bis 3,35 V |
| Sicher messen | TP3 bis TP8, C29, TP9 | angelötete Drähte mit 10 kΩ; Differenztastköpfe; USB-Isolator; nie an C9 | [K-081] [K-082] [K-083] [K-084] [K-085] | Abbauliste geführt |
| Schutzstufen einzeln nachweisen | U1, U2, U5, D1, AON_3V3 | Sollfenster; D1 48 bis 53 V bei 10 mA; AON_3V3 3,18 bis 3,51 V | [K-052] [K-053] [K-055] [K-193] [K-194] [K-051] | jede Stufe löst einzeln aus |
| Schwellen und Kurzschlusszeit messen | U1, U2, C6 | Hauptschalter 59 bis 105 A nicht zugesichert; U2 2,7 bis 5 µs | [K-213] [K-309] [K-097] [K-216] | Werte je Platine im Protokoll |
| Not-Halt und Watchdog in Hardware | J22, TP21 | Latch fällt binnen 1 s; TP21 höchstens 10 µs nach U61 Pin 4 | [K-139] | vor jeder Versuchsreihe |
| Bremschopper mit Bank nachweisen | T5 | 43 V und 46 V; Energietafel mit 4,1 Ω: 500 J in höchstens 1,10 s; 10-V-Schiene bei 15 V Bus messen | [K-212] [K-120] [K-123] [K-221] [K-211] | Schwellen 42,7 bis 43,3 V und 45,7 bis 46,3 V |
| Akku und Wandler ausmessen | Akkuschleife, PC- und 5-V-Wandler | PC-Wandler: Last erst nach 150 ms oder höchstens 470 µF und 5 W; 51 V Eingang | [K-063] [K-196] [K-198] | vor dem jeweiligen Anschluss |
| Stecken und Ausschalten | J3 bis J12; Motion-Bus | nur ausgeschaltet stecken; 5 Minuten warten, unter 5 V messen; R332 und R415 unverändert | [K-056] [K-064] | Aufkleber angebracht |
| Wärme und Verbindungen | J1, RSH1, RSH2, Q7 | bei 10 A höchstens 1,5 und 3 mV; eingebaut 20 bis 50 A; Fall 57 bis 64 A | [K-192] [K-135] [K-229] [K-136] [K-323] | Abbruch bei 110 °C |
| Nach Fehlern prüfen | U3, U4, D1, Taster | TP6 gegen TP11 und TP12 über 1 Ω; 12 s langer Druck; Platine mit defekter D1 ersetzen | [K-243] [K-158] [K-197] [K-246] | Eintrag im Wartungsplan |
| Rückspeisung und Alterung messen | INA228, TP6 | höchstens 3 As je Vorgang; Sperrtest mit 0,5 A; Widerstand und Kapazität jährlich | [K-001] [K-241] [K-209] | Integral des negativen Akkustroms |
| Anleitung berichtigen | Prüfstand-Anleitung | erwartete Meldungen, Abbauliste, ausführbare Schritte | [K-210] [K-140] [K-326] | Probelauf ohne Akku |

### P8 Kabel, Stecker, externe Teile und Mechanik

Unabhängig von der Platinenbestellung; der Einkauf kann später folgen.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Bankkabel (H) | J12, Bremswiderstände | ohne 15-A-Sicherung; 2,5 mm², höchstens 0,6 m, hitzefest, Kabelschuhe M6 | [K-007] [K-127] | Bankstecker 4,1 Ω |
| Fühler der Bank | J14, J15 | einzeln isoliert, geklemmt, getrennt von der Bankleitung | [K-122] [K-126] | Schleife höchstens 5 Ω bei überbrücktem Kopf |
| Akkusicherung, Trennschalter, Akkustecker | am Akku | BF1 58 V/60 A bei mindestens 21 mΩ; Schalter mindestens 60 V/60 A unter Last; verpolsicher | [K-057] [K-113] [K-072] | Datenblatt sagt das Trennvermögen zu |
| Not-Halt mit zweitem Weg | J22, J20 | Taster IP65, Goldkontakte, höchstens 400 Ω; J22 als Schraubklemme; Adern getrennt | [K-014] [K-060] [K-112] [K-114] [K-115] | Not-Halt-Probe |
| Leitungen trennen | Akku, Laden, Taster, Sensor, CAN | eigene Hülle, doppelte Isolierung; CAN-Masse an den Armen offen; Lademinus getrennt | [K-049] [K-058] [K-061] [K-133] [K-230] | über 5 kΩ zwischen den Plusleitungen |
| Leitungsschutz der Abgänge | J3, J5, J7, J8 | Arme 30 A, Fahrantrieb 10 bis 15 A, Lift 10 A, nach Entscheidung 9 | [K-134] | Lift-Strom vorher gemessen |
| Laden | Ladeanschluss, J24, Station | Sperrdiode 100 V und 5-A-Sicherung; Sensor ab 60 V; zweite Abschaltung 42,6 V; nur ausgeschaltet; unter 45 °C | [K-048] [K-059] [K-159] [K-160] [K-161] [K-070] | Service-Seite zeigt rund +2 A |
| Wandler und LED-Leiste | J8 bis J11, J18 | 330 µF am PC-Wandler; Diode bei Rückstrom ab 8 A; Kurzschließer oder getrennte Wandler; Begrenzer 1,2 bis 1,38 A | [K-118] [K-119] [K-065] [K-066] [K-199] | Rückstromprobe mit 6 V |
| Stecker unverwechselbar | J7 bis J15; J16, J17, J24 | Kodierteile, Beschriftung; J11 zuletzt lösen; Leitung AWG 26 | [K-190] [K-067] [K-068] | 22 von 25 Verwechslungen gesperrt |
| CAN und RS485 | Abschlüsse, Kennungen | je 120 Ω an den Enden; Kennungsplan für 16 Antriebe | [K-132] [K-226] [K-227] | rund 60 Ω zwischen den Adern |
| Klemmen und Kabelschuhe | J1 bis J6 | M5 8.8 mit Spannscheibe, 2,2 N·m und Gegenhalten; Arme mit 90°-Kabelschuhen | [K-075] [K-076] [K-137] | nach 24 h nachziehen |
| Einpressen, Handlöten, Kleben | J1 bis J6; C3, C10, C312, C313, D63 | höchstens 2,0 kN; vorwärmen; Isolierscheiben 0,5 bis 1 mm; erst messen, dann kleben | [K-204] [K-073] [K-205] [K-208] | Kraftkurve, Sichtprüfung |
| Träger und Gestell | zehn Abstandshalter M3 × 15 mm | Kunststoff; Stütze bei (268 / 252); Löcher 3,4 mm; Gestellbezug an höchstens einer Stelle | [K-228] [K-077] [K-078] [K-207] | Gestell gegen alle Plusklemmen offen |
| Abdeckung und Kühlung | Klemmen, Gehäuse | Kappen 125 °C; Abdeckung durchbrochen ab 43 mm, geschlossen ab 62 mm; 35 m³/h, höchstens 40 °C Luft | [K-162] [K-206] | Fühler neben TH21 |
| Zugentlastung, bewegte Leitungen, Handlösung | J7 bis J18, Lift | vor der Platine abfangen; schleppkettentauglich; Lift ohne Werkzeug lösbar | [K-110] [K-231] [K-232] | Befreien einmal geübt |

### P9 Unterlagen

Ohne Einfluss auf die Bestellung, außer den Angaben, die schon in P4 stehen.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Entscheidungen und Rangfolge | ENTSCHEIDUNGEN.md, requirements.yaml | Entscheidungen vor alte Unterlagen stellen; PCB-002 ohne Kupferschiene; Stopp bei 45 V und 50 A ist sofort | [K-312] [K-314] [K-318] | keine Stelle widerspricht der Entscheidung |
| Platine richtig beschreiben | Änderungsliste, POWER_STAGE.md, WAKE_IO.md, Stromlaufplan | R400 = 4,7 kΩ; U17 = TPS3839G18DBZR; eFuse-Überspannung 49,4 V | [K-313] [K-315] [K-316] [K-317] [K-295] [K-319] [K-322] | Abgleich mit der Netzliste |
| Sollwerte und Schutzbild | Prüfkonzept, FIRMWARE_ANFORDERUNGEN | Motion-Zeit 0,11 bis 0,21 s; eFuses ein ab 22,4 V; Haupt-Überspannung 43,2 bis 47,1 V | [K-294] [K-305] [K-320] [K-298] | Rechenliste mit Stand |
| Bedienung, Lagerung, Laden | Anleitung | 3 s nach Anstecken, 6 s nach Fehlstart, 12 s hart aus; Laderegel; Rechner einrichten | [K-311] [K-310] [K-219] [K-296] [K-297] [K-245] [K-302] | Probelesen am Gerät |
| Verträge berichtigen | CAN-Vertrag, Prüfschritt B16 | Ablegen in STOPPING_PLANNED erlauben; Rangfolge; 100 Hz; ungenutzte Einträge streichen | [K-321] [K-300] [K-301] [K-303] | Vertragstests |
| Prüfwerkzeuge und Zeichnung | Netzklassen, a3_engstellen.py, a3_lochbild.py | alle Netze prüfen; Lochbild in mm; Geltung von PCB-003 | [K-299] [K-324] [K-325] | Lauf wiederholbar |

### P10 Nächste Fassung

Für die nächste Platine und spätere Firmware. Nichts davon hält die Bestellung auf.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Not-Halt und Freigabe robuster | U27 bis U61, J22 | Rücklesen vor U61, zweiter Weg, Ableitwiderstände 22 und 33 kΩ, doppelte Vias | [K-278] [K-279] [K-019] [K-280] [K-281] [K-282] [K-292] | neue Prüfung der ganzen Kette |
| Leistungswege und Kühlung | MOTION_BUS_P, U3, U4, D63, BATT_SENSED_P | Randschiene 6 mm; je fünf Vias; R200 an den Leitungsanfang | [K-273] [K-274] [K-283] [K-284] [K-288] [K-289] | Wärmerechnung neu |
| Abstände und Lötflächen | Regeldatei; RSH1, RSH2 | Flächen 0,50 mm, Bahnen 0,30 mm; Prototyp nur trocken innen betreiben | [K-275] [K-290] [K-176] [K-291] | DRC mit neuen Regeln |
| Einzelbauteile | U2, U5, Hauptschalter, CAN, ESP32 | doppelte Fußpunktwiderstände, leere Vorladeplätze, Schutzdioden im Leitungsweg, Filter am ESP32 | [K-277] [K-214] [K-276] [K-285] [K-286] [K-287] [K-293] | Prüfplatine TPS48110Q1EVM |
| Firmware: Protokoll und Meldungen | Ereignisse, Service-Seite | Ursache, Prüfwert und Wiederholsperre je Eintrag; Teil und Handlung nennen | [K-251] [K-255] [K-256] [K-257] [K-258] [K-259] [K-267] [K-268] | Hosttests |
| Firmware: Update, Zeit, Linux-Dienst | OTA, bridge.py | Rücknahme melden, Neustart einmal senden, monotone Zeit; bis dahin alle drei Wochen neu starten | [K-250] [K-260] [K-261] [K-262] [K-264] [K-272] | Update dreimal wiederholen |
| Firmware: Akku, Laden, Ausschalten, LED | Ladezustand, J24, J18 | Bitte zur Station speichern; Laden nur im Zustand „Laden“ zählen; je Zustand ein eigenes Bild | [K-240] [K-242] [K-247] [K-248] [K-249] [K-252] [K-263] [K-265] [K-266] [K-271] | Tageslauf ohne falsche Meldung |

## Aufgelöste Widersprüche

| Befunde | Worin | Lösung |
|---|---|---|
| [K-003] [K-023] [K-079] | Beim ersten Einschalten sollte einmal der Widerstand, einmal der Elko fehlen. | Der Widerstand kommt ab Werk. Der Elko wird nach bestandener Stufe T2 von Hand eingelötet; vorher kein Antrieb. |
| [K-163] [K-017] [K-003] | C1 mit 1 µF, 0,47 µF oder 0,1 µF. | Jetzt 0,47 µF. 1 µF nur mit Vorwiderstand in der nächsten Fassung. |
| [K-012] [K-043] | Eingang von U30: Vorwiderstand 47 Ω oder Reihendiode; D64 ersetzen oder weglassen. | Nächste Fassung: Reihendiode, denn der Vorwiderstand hält die Grenze von 0,3 V nicht ein. In dieser Bestellung bleibt U30 unverändert, D64 als Ersatztyp. |
| [K-191] [K-033] | Kondensator an MAIN_EN 1 oder 10 nF; R29 und R417 mit 100 oder 22 kΩ. | 10 nF und 22 kΩ. Der Quellwiderstand sinkt von 52 auf 13 kΩ, das Abschalten verzögert sich um höchstens rund 0,2 ms. |
| [K-002] [K-316] [K-164] [K-045] | U17: neuer Typ gegen alten Typ, alten Aufdruck und alten Ersatz. | Überall TPS3839G18DBZR, Aufdruck PZAI. Der alte Typ ist kein Ersatz. |
| [K-015] [K-045] | Q1 bis Q3 stärker bestücken, aber nicht lieferbar. | Die Bestellung wartet nicht; heutiger Typ mit angenommenem Restrisiko. |
| [K-089] [K-195] [K-023] [K-074] | Elko hält den Systembus länger; die Prüfung „über 15 V heißt defekt“ gäbe ohne Wandler Fehlalarm. | Nachgerechnet: 7 bis 9 s über 15 V. Neues Merkmal: kein Abfall um 1 V je Sekunde. Im Aus-Zustand nach 60 s unter 1 V. |
| [K-024] [K-320] [K-002] [K-074] [K-179] [K-079] | Neue Teiler verschieben Sollwerte. | Systembus gegen Minus rund 30 statt 33,5 kΩ; eFuses sicher ein ab 22,4 statt 27,1 V. |
| [K-025] [K-080] [K-051] | Mit R40 = 5,36 kΩ passen die Prüffenster nicht mehr. | U3: 3,1 bis 3,6 A dauernd, rund 6,2 bis 7,2 A kurz; Prüfquelle über 7,5 A. |
| [K-118] [K-063] | PC-Kabel: 220, 330 oder 470 µF. | 330 µF Zusatz, zusammen 220 bis 470 µF. Keine Kondensatoren an R44 und R54, Eingangsprobe bleibt bei 51 V. |
| [K-006] [K-182] | Bohrungen sofort oder erst beim nächsten Layout vergrößern. | Sofort, sonst ist die verlangte Dicke nicht sicher fertigbar. |
| [K-031] [K-246] | Messleitungen unter D1 mitverlegen oder nicht. | Nicht verlegen. Sie gehören zum Überstromschutz und müssten neu geprüft werden. |
| [K-121] [K-009] | Q41 vor der Bestellung weglassen, aber erst nach neuer Firmware zulässig. | Q41 wird bestückt und erst nach dem Nachweis des Stopps an J15 ausgelötet. |
| [K-056] [K-005] | Platz R415 für Widerstand oder Diode. | Bleibt leer; R332 bleibt 22 kΩ. |
| [K-007] [K-127] | Bankleitung 1,5 oder 2,5 mm². | 2,5 mm², höchstens 0,6 m, mit und ohne Sicherung. |
| [K-206] [K-162] | Geschlossene Abdeckung ab 43 mm gegen Wärmeabfuhr. | Durchbrochen ab 43 mm, geschlossen erst ab 62 mm. |
| [K-046] [K-021] [K-282] | Aufdruck „NOT-HALT“ oder „Stopp-Eingang“. | „STOPP 3,3 V“ auf Platine, Kabel und Anleitung. |
| [K-067] [K-129] [K-009] | Sperrt ein fehlender Fühler an J15? | Ja, aber nur vor der Freigabe; im Betrieb geplanter Stopp. Unter rund 7 °C kann ein gesunder Fühler als fehlend gelten; die Meldung muss das sagen. |
| [K-086] [K-130] [K-203] [K-083] | Akkustrom minus Motion-Strom: 13, 12 oder 10 A; Stopp oder Hauptschalter öffnen. | 13 A, nach Abgleich 10 A: geplanter Stopp. Danach gesperrt über 8 A für 1 s: Hauptschalter öffnen. |
| [K-215] [K-156] | Quellwiderstand fest 160 mΩ oder nach Regel. | Regel: Stufe 3 minus 5 A mal Widerstand mindestens 30,7 V; Höchstwert 300 mΩ. Bei 33,0 V erlaubt die Regel bis 460 mΩ, also gilt der Höchstwert. |
| [K-094] [K-095] [K-241] | Stufe 3 bei 32,6 oder 33,0 V, Startsperre 32,0 oder 33,5 V. | 33,0 V und 33,5 V. |
| [K-094] [K-106] | Quittung ab dem zweiten oder dritten Ereignis. | Ab dem zweiten gleichen Ereignis in 10 Minuten, für alle Ursachen. |
| [K-234] [K-148] | Mindestzeit 8 s für das Ablegen ohne Reserve. | Linux höchstens 8 s, PMU mindestens 9 s, Startwert 10 s. |
| [K-096] [K-289] [K-229] | J8 mit 10 oder 12 A; Akkustrom 45 oder 35 A. | J8 dauernd 10 A, J7 12 A. 45 A nur als Spitze, 35 A dauernd bis zur Messung. |
| [K-057] [K-198] | Schaltvermögen der Akkusicherung 2000 oder 2500 A. | 2000 A genügen, wenn der Akku mindestens 21 mΩ hat (42 V geteilt durch 2000 A); sonst 2500 A. |
| [K-061] [K-153] | Hauptschalter sofort öffnen oder erst die Antriebe abschalten. | Sofort anzeigen und abschalten lassen; öffnen, sobald gemeldet, spätestens nach 1 s. |
| [K-091] [K-153] | Bedingung für die neue Freigabe. | Bus unter 12 V, oder Antriebe aus und Bus fällt seit 3 s. |
| [K-089] [K-243] [K-297] | Taster 10 oder 12 s halten. | 12 s, denn ein gutes Gerät braucht bis zu 10,6 s. |
| [K-198] [K-178] | Messungen als Bedingung der Bestellung. | Stufe 1 ist für 0,56 bis 2,22 µH gerechnet und hängt nicht davon ab. Nur die Haltespannung der Schutzdiode vorher an losen Teilen messen. |
| [K-095] [K-296] [K-023] [K-119] [K-251] | Offene Datenblatt- und Messfragen (Einschaltschwelle, Kurzschlusszeit, Rückstrom, Fehlermeldung). | Kein Wert dieser Bestellung hängt davon ab: Die Grenzen halten in beiden Lesarten, oder eine Messschwelle entscheidet (Diode ab 8 A). Gemessen wird am Muster. |

## Alle Befunde nach Zeitpunkt

Eine Zeile je Befund, geordnet nach dem spätesten sinnvollen Zeitpunkt und der Schwere. Der volle Wortlaut mit Werten und Nachweis steht unter der Kennung in [BEFUNDE.md](BEFUNDE.md). Die Liste ist eine Empfehlung; entscheiden muss der Projektinhaber.

### Vor der Bestellung (75)

Danach geht es nicht mehr, nur mit Nacharbeit an der fertigen Platine, oder die Bestellung selbst ist betroffen.

| Befund | Schwere | Maßnahme | Weg |
|---|---|---|---|
| [K-001] | H | BAT-003 um eine zulässige kurze Rückladung ergänzen (Vorschlag 3 As je Vorgang) und am Prototyp mit dem INA228 messen. | Entscheidung, Unterlage, Messung, Layout |
| [K-002] | H | U17 von TPS3839K33DBZR auf TPS3839G18DBZR ändern, dazu zwei Abtastungen an IO35 in der Firmware; Unterbrechungen am Prototyp prüfen. | Bestückung, Firmware, Messung, Unterlage |
| [K-003] | H | Elko 220 µF/100 V mit 0,15 Ω am Systembus vorsehen, nur zusammen mit R7 bis R10 = 100 Ω und C21/C26 = 1 µF. | Layout, Bestückung, Messung, Unterlage |
| [K-004] | H | D2 Pin 2 breit an BATT_N anbinden: eigene In2-Fläche mit 0,5 mm Mindestbreite, dünne In1-Bahn löschen; nur mit dem Elko. | Layout, Fertigungsangaben, Unterlage |
| [K-005] | H | R7 bis R10 von 10 auf 100 Ω und zugleich R400 auf 4,7 kΩ (Paket P1, Stufe 1). | Bestückung, Messung, Layout |
| [K-006] | H | Bestelltext: Dicke zwischen den Außenkupferflächen 1,60 bis 1,86 mm (+0,26/−0) für die Einpressklemmen J1 bis J6 vorgeben. | Fertigungsangaben, Unterlage, Messung, Layout |
| [K-010] | M | Risiko annehmen und Akkuleitung mechanisch schützen; sonst voller Teilsatz der Stufe 3, Dioden allein genügen nicht. | Layout, Entscheidung, Kabel/externe Teile, Messung |
| [K-011] | M | C408 bis C410 und übrige 42-V- und 5-V-Keramik mit weicher Anschlussmetallisierung bestücken; R225 = 15 kΩ mit Firmwarefaktor 1,015. | Bestückung, Firmware, Messung, Layout |
| [K-012] | M | Nächste Fassung: U30 über Reihendiode 1N4148WS, C300 = 4,7 µF/100 V, ohne D64; bis dahin nach jedem Kurzschluss D64 und TP27 prüfen. | Layout, Bestückung, Messung |
| [K-013] | M | C3 (33 µF, B32524R0336K000) zuerst beschaffen; C10 nur als 15-mm-Typ B32522C0106K000; C312/C313 nur 470 µF/100 V, ≥ 2,9 A. | Bestückung, Unterlage, Messung |
| [K-014] | M | J22 und J20 mit verriegelten, unverwechselbaren Steckern ausführen, sonst J22 als Schraubklemme und J20 mechanisch sichern; beschriften. | Layout, Bestückung, Kabel/externe Teile, Unterlage |
| [K-015] | M | Q1 bis Q3 nur bei Lieferbarkeit als PSMN1R0-100ASE, sonst Restrisiko annehmen; nach jeder Kurzschlussabschaltung erst messen, dann einschalten. | Bestückung, Unterlage, Messung, Entscheidung |
| [K-016] | M | C4 auf 22 nF C0G ändern, VS über 100 Ω mit Diode versorgen, J3 bis J6 abdecken; Platine nach solchem Fehler nicht weiterverwenden. | Bestückung, Layout, Montage, Messung |
| [K-017] | M | VS von U1 über 100 Ω und 1 µF versorgen, Diode PMEG10020ELR von MAIN_COMMON nach VS, 1 µF an den Drains von Q1 bis Q3. | Layout, Bestückung, Messung |
| [K-018] | M | Rückfallweg vom 2026-12-18 ersetzen: D415 bleibt bestückt, R400 = 4,7 kΩ statt 0 Ω, R7 bis R10 = 100 Ω. | Unterlage, Bestückung, Messung |
| [K-019] | M | Bei offenem Layout R402 (10 kΩ) an MOTION_PERMIT_RAW legen, R401 und R239 je 120 Ω; sonst nur R402 = 10 kΩ bestücken. | Layout, Bestückung, Firmware, Entscheidung |
| [K-020] | M | R402 vor der Bestellung von 1 kΩ auf 10 kΩ ändern (RC0805FR-0710KL); nach dem Handlöten J22 Pin 2 gegen R402 Pin 2 messen. | Bestückung, Layout, Messung |
| [K-021] | M | C243 von 100 nF auf 2,2 µF X7R 25 V 0805 ändern (GRM21BR71E225KE11L); Taster mit vergoldeten Kontakten für 1 mA festlegen. | Bestückung, Kabel/externe Teile, Firmware, Messung, Layout |
| [K-022] | M | C21 und C26 auf 1 µF/100 V X7S; bei Layoutöffnung je eine PTVS1-043C-H unmittelbar vor C21 und C26. | Bestückung, Layout, Messung |
| [K-023] | M | Elko 220 µF/100 V mit 0,15 Ω in Reihe bei C409/C410 vorsehen, nur zusammen mit R7 bis R10 = 100 Ω und C21/C26 = 1 µF. | Bestückung, Layout, Kabel/externe Teile, Messung |
| [K-024] | M | R41, R47, R51, R57 = 137 kΩ (0,1 %) statt 191 kΩ und R46, R56 = 100 kΩ statt 82 kΩ bestücken. | Bestückung, Messung |
| [K-025] | M | R40 von 6,04 kΩ auf 5,36 kΩ (1 %) ändern und die 65-W-Grenze im BIOS setzen; Spitzenleistung des Rechners messen. | Bestückung, Messung, Unterlage, Layout |
| [K-026] | M | D416 vor der Bestellung von BAT54S auf BAV199LT1G (SOT-23) ändern, R421 bei 10 kΩ lassen. | Bestückung, Messung |
| [K-027] | M | C305 von 100 pF auf 2,2 nF ändern (C0G, 50 V, 0603); vor dem ersten Schalten Diodentest an J12. | Bestückung, Messung, Layout |
| [K-028] | M | R252 und R256 auf 6,98 kΩ, R260, R261, R324 und R404 auf 47 kΩ ändern, Sensor an J24 mit Nullpunkt unter 1,4 V, Firmware anpassen | Bestückung, Firmware, Kabel/externe Teile, Messung |
| [K-029] | M | R252 und R256 auf 6,98 kΩ, Busteiler mit 0,1 % und 25 ppm/K bestellen, Firmware auf 6 dB und Teiler 31,65 umstellen | Bestückung, Firmware, Unterlage, Messung |
| [K-030] | M | D40 nicht bestücken oder durch zweikanaligen Typ in SOT-23 ab 48 V Arbeitsspannung ersetzen (Kandidat PESD2CANFD54LT-Q) | Bestückung, Kabel/externe Teile |
| [K-031] | M | Vor Bestellung D1 verstärken: 16 statt 4 Vias 0,8/0,4 mm an Pin 2 und BATT_FUSED_P-Fläche an Pin 1 auf 8,4 mm verbreitern | Layout, Fertigungsangaben, Kabel/externe Teile, Unterlage |
| [K-032] | M | Reinigung, Trocknung und dafür freigegebenes Flussmittel vorschreiben; R225 von 10 Ω auf 15 kΩ ändern, Firmwarefaktor 1,015. | Fertigungsangaben, Bestückung, Firmware, Montage, Unterlage |
| [K-033] | M | E8 ergänzen: Betauung ausschließen oder hochohmige Knoten örtlich lackieren; R417 und R29 von 100 auf 22 kΩ ändern. | Entscheidung, Bestückung, Fertigungsangaben, Messung |
| [K-034] | M | Schraubseite an J1–J6 aufdrucken, Pfeil an J2 auf y ≈ 118,5 mm setzen, bemaßte Montagezeichnung ins Bestellpaket | Layout, Fertigungsangaben, Montage, Unterlage, Entscheidung |
| [K-035] | M | R7 bis R10 = 100 Ω; bei Layoutöffnung Filter 4,7 Ω und 100 nF C0G an beide Messleitungen von U2. | Bestückung, Messung, Layout |
| [K-036] | M | Vor U27 Pin 6 und U23 Pin 7 je 1 kΩ und 2,2 nF setzen; R219 durch 100 nF ersetzen; Entladungsprüfung bis 4 kV vor Versuchen mit Armen | Layout, Bestückung, Montage, Messung |
| [K-037] | M | Vor der Bestellung chemisch Zinn (≥ 1 µm) für die Einpresslöcher J1 bis J6 festlegen oder ENIG bewusst annehmen. | Entscheidung, Fertigungsangaben, Messung, Unterlage |
| [K-038] | M | Bestelltext für J1 bis J6: Hülsenkupfer 38 bis 50 µm, Musterplatine desselben Loses, Lochprotokoll und Schliff verlangen. | Fertigungsangaben, Layout, Montage, Messung |
| [K-039] | M | Bestelltext: außen 35-µm-Folie, fertig ≥ 70 µm; innen 1 oz, fertig ≥ 25 µm; Vias 0,30 und 0,40 mm sind Bohrermaße. | Fertigungsangaben, Unterlage |
| [K-040] | M | 13 Vias (0,30 mm) aus den Lötflächen von D415, R408, U10.24, U56.4, J16.3 u. a. schieben, ≥ 0,20 mm neben die Lötfläche. | Layout, Fertigungsangaben, Bestückung, Messung |
| [K-041] | M | Pastenschablone: 0,10 mm an U1, 0,125 mm an U3/U4, sonst 0,15 mm, oder Nickelschablone; Flächenverhältnis ≥ 0,66 bzw. 0,57. | Fertigungsangaben, Bestückung |
| [K-042] | M | Bestückerangaben ergänzen: SAC305, Harzflussmittel, IPC-A-610 Klasse 2, AOI, Röntgen, U10 höchstens 250 °C, kein Ultraschall. | Fertigungsangaben, Bestückung |
| [K-043] | M | C245 durch GRM31BR73A472KW01L (4,7 nF, 1 kV) und D64 durch BAT46WS-TP (MCC) oder BAT46JFILM (ST) ersetzen. | Bestückung, Unterlage |
| [K-044] | M | In den Stücklisten Hersteller und Ersatz je Zeile eintragen, Fremdteile ausschließen, U61, U62 und U64 (TI) beistellen. | Unterlage, Fertigungsangaben, Bestückung, Messung |
| [K-045] | M | Vor der Anfrage je fehlender Nummer Ersatz freigeben (46 × 100 nF C0805C104K4RACTU, R325 = 115 kΩ), C3 und U51 früh sichern. | Bestückung, Unterlage |
| [K-046] | M | Funktion, Spannung, Richtung und Polung an alle Stecker J3–J24 drucken, Messpunkte benennen, Bestückungszeichnung für A3 | Layout, Unterlage, Montage |
| [K-047] | M | Optische Polaritätsprüfung aller 98 gepolten Teile verlangen; T0 um Messungen mit Sollwert ergänzen, U51 zuerst an R233 | Fertigungsangaben, Messung, Unterlage |
| [K-163] | N | C21 und C26 auf 1 µF; C1 nur hinter 100 Ω auf 1 µF, ohne Layoutänderung höchstens 0,47 µF; C2 = 2,2 µF freiwillig. | Bestückung, Layout, Messung |
| [K-164] | N | Aufdrucke von Q1–Q10, U17 (PZAI) und U26 (PYZI) in Bestückerangaben und V1 nennen; R26, R31, C5 (1 nF) und C12 (1 nF) stromlos messen. | Fertigungsangaben, Bestückung, Messung, Unterlage |
| [K-165] | N | Je auslaufendem Typ eine Zweitnummer freigeben, z. B. 46 × 100 nF C0805C104K4RACTU; TH20/TH21 auf NCU18XH103F60RB ändern. | Bestückung, Unterlage |
| [K-166] | N | R7 bis R10 auf 100 Ω erhöhen (gemeinsamer Bauteilsatz, Paket P1); bleiben 10 Ω, C11 auf 22 nF vergrößern. | Bestückung |
| [K-167] | N | U21 vor der Bestellung auf LTC6993IS6-2 ändern oder in die Anleitungen schreiben: nach einem Fehlstart 6 s warten. | Bestückung, Unterlage |
| [K-168] | N | U12 durch LDL1117S33R (20 V) ersetzen, wenn er am Muster mit 42 µF stabil ist; Satz „Motion bleibt gesperrt“ in E5 einschränken. | Entscheidung, Bestückung, Unterlage, Messung, Layout |
| [K-169] | N | Elektrischen Test der Leerplatte bestellen, jede Schwelle in T3 und T5 einzeln nachweisen; im Layout zweite Vias, R308 getrennt anbinden. | Fertigungsangaben, Messung, Layout, Unterlage |
| [K-170] | N | R329 in der Bestellstückliste von 100 kΩ auf 10 kΩ (0805) ändern. | Bestückung, Unterlage, Messung |
| [K-171] | N | TH20 und TH21 durch Murata NCU18XH103F60RB ersetzen; Firmware meldet Fühlerfehler bei mehr als 15 K Unterschied. | Bestückung, Firmware |
| [K-172] | N | R215 von 47 auf 10 kΩ ändern; Firmware verlangt an IO35 und IO21 zwei gleiche Abtastungen; später je 1 nF an U10 Pin 28 und 23 | Bestückung, Firmware, Layout |
| [K-173] | N | R226 und R227 von 4,7 auf 2,2 kΩ ändern und den I²C-Takt in board.c von 400 auf 100 kHz senken; J23 am Roboter frei lassen | Bestückung, Firmware, Kabel/externe Teile |
| [K-174] | N | Unbestückte Platine mit mindestens 100 V auf Isolation prüfen lassen; nach dem Einpressen von J1 gegen LOGIC_GND und BATT_N messen | Fertigungsangaben, Messung, Layout |
| [K-175] | N | Nach jedem Füllen alle Kupferinseln der Leistungsnetze mit Viazahl auflisten; BATT_N-Stücke in eigene Gruppe; zweite Vias an R26 und R36 | Unterlage, Layout |
| [K-176] | N | Umgebungsbedingungen festlegen und Schutzlackverzicht nach IPC-2221C neu entscheiden; Bahnen und Vias an 42 V auf 0,30 mm bringen | Entscheidung, Unterlage, Layout, Fertigungsangaben |
| [K-177] | N | CAN-Schirm am Rahmen auflegen, nicht an J16.4/J17.4; C245 = 4,7 nF, 1 kV, 1206 und R245 = RCV0805, 1 MΩ, 400 V. | Kabel/externe Teile, Bestückung, Layout, Entscheidung |
| [K-178] | N | Fünf Eigenschaften von U1 bis U4, D1 und D2 vor der Bestellung beim Hersteller erfragen und auf Evaluationsplatinen messen. | Entscheidung, Messung, Unterlage, Layout, Bestückung |
| [K-179] | N | Bestückerangaben: Drehsinn, Nulllage und Soll-Lage aller 98 gepolten Teile nennen, D1 und D2 namentlich als lagepflichtig. | Fertigungsangaben, Bestückung, Messung, Unterlage, Layout |
| [K-180] | N | Berichtigten Bestelltext (Tg, 1,60–1,86 mm, Hülse 38–50 µm, Lack grün) bei zwei Fertigern schriftlich abfragen. | Fertigungsangaben, Entscheidung |
| [K-181] | N | Bestelltext: IPC-6012 Klasse 2, Test gegen IPC-D-356, Verzug ≤ 0,75 %, ≥ 0,40 mm an 42 V, NT1 bis NT10 als gewollt nennen. | Fertigungsangaben, Layout |
| [K-182] | N | 18 Bohrungen in den Masseflächen von U10 und U30 von 0,20 auf 0,30 mm vergrößern, an U30 Pad auf 0,60 mm. | Layout, Fertigungsangaben |
| [K-183] | N | Bestelltext: Lötstopp 1:1 lassen oder um höchstens 0,05 mm je Seite aufweiten, an den zehn ICs mit 0,20 mm Abstand 0,038 mm. | Fertigungsangaben, Layout |
| [K-184] | N | Wärmefallen an 17 SMD-Lötflächen (u. a. R24, R29, R33, R64) setzen; bis dahin den Bestücker auf die Stellen hinweisen | Layout, Fertigungsangaben |
| [K-185] | N | Via an J22.1 auf 0,45 mm Lochabstand, Spalte im selben Netz ab 0,25 mm, Paste an D1/D2 vierteilen, Vias aus 5 Messpunkten rücken | Layout |
| [K-186] | N | Bestelltext aus der Platine erzeugen, Bohrkopf und Jobdatei prüfen, Prüfsummen binden; bis dahin Text Zeile für Zeile lesen | Fertigungsangaben, Unterlage |
| [K-187] | N | Mit dem Bestücker klären: Rand ab 5 mm an den 280-mm-Kanten, keine Trennstege bei J18 und J21, Maß 280 × 260 mm bestätigen | Fertigungsangaben |
| [K-188] | N | Text „C6“ nach (66,1/102) und „R29“ nach (67,4/106,5) setzen; bis dahin Bestückungsplan, R29 stromlos mit rund 52 kΩ prüfen | Layout, Unterlage, Messung |
| [K-189] | N | Titel durch „HomeMy PMU Rev A3“ mit Datum ersetzen, Druckstriche auf 0,15 mm und 71 Texte auf 1,0 mm Höhe setzen | Layout, Fertigungsangaben |
| [K-304] | I | Textbausteine der Fassung A berichtigt in die A3-Bestellunterlagen übernehmen: Dicke 1,60–1,86 mm, Hülsenkupfer 38–50 µm. | Fertigungsangaben, Unterlage |
| [K-305] | I | Zehn V0-Rechnungen in eigener Liste mit Stand führen; Abschalten Q7 bis Q10, Stromaufteilung, Shuntfehler, Bremsenergie nachtragen. | Unterlage |
| [K-306] | I | Kupfer nicht ändern; nur ohne weiche Endkontaktierung die Paste an C1, C21 und C26 auf rund 1,1 mm² verkleinern. | Fertigungsangaben, Bestückung |
| [K-307] | I | Entwurfsmanifest neu erzeugen: Laminat Tg 125 bis 135 °C, Rohbohrer 1,600 +0/−0,030 mm; Lochzahlen und Prüfsummen nachführen. | Unterlage, Fertigungsangaben |

### Vor dem ersten Einschalten (60)

Bestückung, Kontrolle, Messung, Firmware oder Anleitung, bevor der Akku angeschlossen wird.

| Befund | Schwere | Maßnahme | Weg |
|---|---|---|---|
| [K-007] | H | Vor dem Bau des Bankkabels entscheiden: 15-A-Sicherung an J12 streichen, Kabel mit 2,5 mm² kurz und hitzefest ausführen. | Kabel/externe Teile, Unterlage, Entscheidung, Messung |
| [K-048] | M | Sperrdiode (100 V) und 5-A-Schmelzsicherung (mindestens 58 V DC) direkt am Ladeanschluss des Akkus einbauen. | Kabel/externe Teile, Messung, Entscheidung, Unterlage |
| [K-049] | M | Tasterleitung zu J20 isoliert und getrennt von 42 V und 24 V verlegen; R204 = 10 kΩ belassen, J13 unbestückt lassen. | Kabel/externe Teile, Unterlage, Entscheidung |
| [K-050] | M | Sensorleitung an J24 isoliert und getrennt von der Ladeleitung führen, Sensor mit fester Isolation; R404 auf 47 kΩ, R414 auf 22 kΩ | Montage, Kabel/externe Teile, Bestückung, Layout |
| [K-051] | M | In T3, T4 und T5 Sollfenster vorgeben, z. B. Haupt-Überspannung 43,2 bis 47,1 V und Chopper ein 42,7 bis 43,3 V; bei Wartung wiederholen. | Unterlage, Messung, Layout, Bestückung |
| [K-052] | M | D1 vor dem ersten Akkuanschluss und bei jeder Wartung mit 55 V/10 mA an J1/J2 prüfen; Spannung muss bei 48 bis 53 V stehen. | Messung, Unterlage, Layout |
| [K-053] | M | Vor dem ersten Akkubetrieb jede Schutzstufe von U1 bei 36 V/2 A mit 1,5-V-Zelle an C4 und C5 auslösen; Leitungen vorher messen. | Messung, Unterlage, Layout |
| [K-054] | M | U2.13 und U1.15 vor dem ersten Einschalten vierdrähtig messen (höchstens 0,1 Ω); bei Layoutänderung je zwei Vias. | Messung, Montage, Layout |
| [K-055] | M | Schutzstufen von U2 und U5 bei Inbetriebnahme, nach Transport und regelmäßig messen (R31 0,20 V, R32 43 mV bei 10 A). | Messung, Firmware, Unterlage, Montage |
| [K-056] | M | Arbeitsregel: Akku trennen, 5 Minuten warten, unter 5 V messen; Warnhinweis an J1, Q1–Q3, C312, C313; R332 und R415 unverändert. | Unterlage, Layout |
| [K-057] | M | Akkusicherung Littelfuse BF1 58 V/60 A direkt am Akku, wenn der Akku mindestens 21 mΩ hat; BMS-Daten beim Lieferanten erfragen. | Kabel/externe Teile, Unterlage, Entscheidung, Messung |
| [K-058] | M | Lademinus überall vom Roboter-Minus (BATT_N), Rahmen und Schirm getrennt halten und dies in E10 und im Kabelplan festschreiben. | Kabel/externe Teile, Unterlage, Messung |
| [K-059] | M | Ladebuchse und Ladegerät beschriften („Nur dieses Gerät, 42 V, 2 A“), danach unübliche Steckform mit festem Adapter am Ladegerät | Kabel/externe Teile, Unterlage |
| [K-060] | M | Tasterleitung J20 getrennt und doppelt isoliert führen, C202 (10 nF) mit weicher Metallisierung wählen, Dauerdruck ab 1 s melden. | Kabel/externe Teile, Bestückung, Firmware, Messung, Unterlage |
| [K-061] | M | Akku- und Ladeleitung getrennt von J3 bis J12 führen, Trennstelle am Akku, vor jeder Versuchsreihe über 5 kΩ messen | Kabel/externe Teile, Firmware, Messung, Unterlage |
| [K-062] | M | Nach dem Handlöten J22, C3 (TP20), C10 (TP24), D63 und J20 stromlos auf Brücken messen und protokollieren; R402 = 10 kΩ. | Messung, Montage, Bestückung, Layout, Unterlage |
| [K-063] | M | PC-Wandler vor Anschluss an J9 messen: Last erst nach 150 ms und höchstens 1000 µF, oder höchstens 470 µF und 5 W in der Rampe. | Messung, Unterlage, Kabel/externe Teile |
| [K-064] | M | Regel in Anleitung und Aufkleber: J3 bis J10 und J12 nur bei ausgeschaltetem Roboter stecken, Motion-Bus vorher unter 5 V. | Unterlage, Montage, Bestückung, Messung |
| [K-065] | M | Elektronischen Begrenzer ins LED-Kabel an J18 setzen, z. B. TPS2553-1 mit 20 kΩ (1,2 bis 1,38 A); LED-Strom per Firmware begrenzen. | Kabel/externe Teile, Firmware, Messung, Unterlage, Entscheidung, Layout |
| [K-066] | M | Wandler an J8/J9 prüfen; nicht getrennte nur mit Kurzschließer (rund 15 V am PC, 28 V am Lift) oder durch getrennte ersetzen. | Kabel/externe Teile, Messung, Unterlage, Entscheidung |
| [K-067] | M | J7–J15 mit CR-MSTB 1734401 und CP-MSTB 1734634 kodieren, Kabel beschriften, ungültiger Wert an J15 sperrt die Freigabe | Montage, Kabel/externe Teile, Firmware, Messung, Entscheidung |
| [K-068] | M | J11 kodieren und beschriften, vor dem ersten Anstecken Polung und 4,75–5,25 V messen; nächste Platine mit Eingangsschutz | Montage, Messung, Layout |
| [K-069] | M | In T0 J12 abziehen, Diodentest J12.2 gegen J12.1 (0,2 bis 0,4 V), Bank 4,1 Ω messen; Kathode von D63 im Druck kennzeichnen. | Messung, Montage, Unterlage, Fertigungsangaben, Kabel/externe Teile, Layout |
| [K-070] | M | Statt Pololu 5240 einen Hall-Stromsensor mit Zusage für mindestens 60 V wählen und in den Plusleiter der Ladeleitung setzen. | Kabel/externe Teile, Unterlage |
| [K-071] | M | Vor der ersten Bestromung NT9 (TP16–TP15) und NT10 (J14 Pin 2–TP15) messen: je unter 0,1 Ω; im Bestelltext das Trennen verbieten | Messung, Fertigungsangaben, Unterlage, Firmware, Layout |
| [K-072] | M | E6 neu entscheiden: verpolsicherer Stecker (mindestens 60 V, 60 A) im Akkukabel; bis dahin Polarität messen, Sicherung zuletzt. | Entscheidung, Kabel/externe Teile, Unterlage, Montage |
| [K-073] | M | C312 und C313 vor dem Löten auf gelochte Isolierscheiben von 0,5 bis 1 mm setzen und seitlich halogenfrei verkleben | Montage, Layout |
| [K-074] | M | Vor dem ersten Einschalten 87 Netzpaare und 40 Sollwerte stromlos messen, danach TP22, TP23, R233.2 und TP29 als Funktionsprobe. | Messung, Unterlage, Fertigungsangaben, Layout |
| [K-075] | M | Montageanleitung für A3 schreiben: M5-Schrauben mit 2,2 N·m und Gegenhalten, J2 vor J20 mit Kugelkopf-Bit und 2,1 N·m | Montage, Unterlage |
| [K-076] | M | Sechs Schrauben ISO 4762 M5 (8.8) mit Spannscheiben DIN 6796 beschaffen, 2,2 N·m, nach 24 h und warmem Lauf nachziehen | Montage, Kabel/externe Teile, Messung, Unterlage |
| [K-077] | M | Zehn Kunststoff-Abstandshalter M3 × 15 mm, Stütze unten rechts bei (268/252), Drähte unten auf höchstens 2,5 mm kürzen | Montage, Unterlage |
| [K-078] | M | Kunststoff-Abstandshalter M3 × 15 mm, an H8 und H9 auch Kunststoffschrauben, keine Metallscheiben; später Ring 2,2 bis 2,5 mm | Montage, Messung, Layout |
| [K-079] | M | Vor J11 und J1/J2 Spannung und Polarität messen, Überspannungsschutz 5,5 V und 43 V; erstes Einschalten mit 20 mA, dann 0,1 A. | Unterlage, Messung |
| [K-080] | M | Feste Reihenfolge T0, Taster bei gesperrtem U1 (Draht R29.1 nach BATT_N), T2 mit Oszilloskop, Stufe B, T3, T4 vorgeben. | Unterlage, Messung |
| [K-081] | M | Tabelle der Ersatzkontakte aufnehmen, Drähte in T0 anlöten (an 42 V mit je 10 kΩ); TP38 bis TP40 mit 10 kΩ nach TP14 messen. | Unterlage, Messung, Montage, Layout, Bestückung |
| [K-082] | M | Nur an in T0 angelöteten Drähten mit 10 kΩ messen (TP19 mit 100 kΩ), nahe Anschlüsse abkleben; bei Layoutänderung 3 mm Abstand. | Unterlage, Montage, Messung, Layout |
| [K-083] | M | An TP3, TP4, TP7 und TP8 nur über Drähte mit 10 kΩ messen; nach jedem Zwischenfall die Messleitungen stromlos nachprüfen. | Unterlage, Messung, Firmware, Layout |
| [K-084] | M | BST nur an C29.1 und SRC nur an TP9 über Drähte mit je 10 kΩ messen, nie an C9; C9 und R30 abkleben. | Unterlage, Montage, Messung, Layout |
| [K-085] | M | Zwei Differenztastköpfe (mindestens 100 V Gleichtakt) und USB-Isolator vorschreiben; Masseklemmen nur an einen Bügel, nie an 42 V. | Unterlage, Montage, Messung |
| [K-190] | N | Für J16, J17 und J24 Leitung AWG 26 mit höchstens 1,0 mm Isolation in die externe Stückliste, Crimpmuster auf Auszug prüfen | Kabel/externe Teile, Unterlage |
| [K-191] | N | 10 nF C0G 0805 (C0805C103J5GACTU) auf R29 löten; beim nächsten Layout festen Platz an U1 vorsehen und MAIN_EN nicht unter SYS_BUS_P führen. | Bestückung, Montage, Messung, Layout |
| [K-192] | N | Platine nach dem Handlöten reinigen und die Gate-Source-Spannung von Q7 bis Q10 im Betrieb messen (Soll über 10 V). | Montage, Messung, Firmware, Layout |
| [K-193] | N | AON_3V3 an TP17 vor dem ersten Start messen (3,18 bis 3,51 V); Rev B: Klemmung bei 5,1 bis 5,6 V an AON_3V3. | Messung, Unterlage, Layout |
| [K-194] | N | Latch (TP19 über 1 kΩ an TP16), Zwangs-Aus, 3,3-V-Einbruch und Loslass-Sperre in Stufe B und bei jeder Wartung prüfen. | Messung, Firmware, Unterlage |
| [K-195] | N | Test in T1: erst Taster, 1 s später 5 V an J11 zuschalten, dann abschalten; Firmware löst ESP_MAIN_HOLD, wenn der Systembus fehlt. | Unterlage, Messung, Firmware |
| [K-196] | N | Hochlauf von U4 mit DDR-30L-5 und LED-Leiste bei 42 V und 60 °C aufzeichnen; Startlast vor Firmwarestart höchstens 2,5 W. | Messung, Unterlage, Layout |
| [K-197] | N | In T4 OUT gegen GND am Baustein messen; bei Layoutänderung 10-A-Schottky (100 V) und C22/C27 mit eigenen Vias direkt an U3/U4. | Messung, Layout |
| [K-198] | N | Akkuschleife vor dem ersten Akkubetrieb, PC- und 5-V-Wandler vor dem Anschluss messen; die Bestellung mit Stufe 1 hängt nicht davon ab. | Messung, Unterlage, Kabel/externe Teile, Bestückung, Entscheidung |
| [K-199] | N | DDR-30L-5: gemeinsame Masse bei Mean Well klären; senkrechte Lage, Abstände 5/40/20 mm und höchstens 60 °C in die Montageunterlage. | Unterlage, Montage |
| [K-200] | N | Firmware: Nullabgleich im ganzen Bereich von hall_zero_mv nach Bestätigung annehmen; Prüfstand-Ersatz an J24 mit 2 × 470 Ω | Firmware, Unterlage |
| [K-201] | N | U12 Pin 1 auf Durchgang prüfen, J11 langsam von 3,4 auf 5,0 V hochfahren und TP14 beobachten (3,25 bis 3,35 V); zweites Masse-Via. | Messung, Unterlage, Layout |
| [K-202] | N | J23 nicht bestücken; J21 nur mit getrenntem 3,3-V-Adapter und drei Adern nutzen; beim nächsten Layout Schutzdioden und Vorwiderstände | Bestückung, Unterlage, Layout, Kabel/externe Teile |
| [K-203] | N | NT9 vor der ersten Bestromung messen; Firmware stoppt, wenn der Akkustrom länger als 1 s um mehr als 13 A über dem Motion-Strom liegt | Firmware, Messung, Unterlage, Entscheidung |
| [K-204] | N | Lötvorschrift schreiben: erst C3.1 und C10.1, dann mit 80–100 °C Vorwärmung und breiter Spitze C3.2 und die schweren Stifte. | Bestückung, Unterlage, Messung |
| [K-205] | N | Einpressvorschrift J1 bis J6: Abbruch bei 2,0 kN je Klemme, üblich 0,8–1,2 kN, 0,1 mm Luftspalt, Hub 100–250 mm/min. | Unterlage, Montage |
| [K-206] | N | Kappen für J1–J6 über die ganze Klemme, an J1/J2 für 125 °C, kein Weich-PVC; Abdeckung durchbrochen ab 43 mm, geschlossen ab 62 mm Innenhöhe | Montage, Kabel/externe Teile, Unterlage, Entscheidung |
| [K-207] | N | Träger mit Durchgangslöchern 3,4 oder 3,6 mm nach lochbild.csv bohren; Abstandshalter zuerst an der Platine festschrauben | Montage, Unterlage |
| [K-208] | N | C3 (33 µF, 27,5 mm Raster) in EXT_KLEBER aufnehmen und an beiden Längsseiten verkleben | Montage, Unterlage |
| [K-209] | N | Sperrtest in Stufe B aufnehmen: Systembus an TP6 mit höchstens 0,5 A auf 38 bis 40 V heben, kein Strom zurück nach J1. | Unterlage, Messung |
| [K-210] | N | Erwartete Meldungen je Stufe nennen, in A5 auch „INA228 setup failed“ ausschließen, für Stufe C 10 kΩ oder den Fühler an J14 stecken. | Unterlage, Messung |

### Vor dem ersten Versuch mit Antrieben (105)

Betrifft Motoren, Stopp, Bremsen und Personen in der Nähe.

| Befund | Schwere | Maßnahme | Weg |
|---|---|---|---|
| [K-008] | H | Firmware: in der Rampe Motion-Strom alle 0,2 ms prüfen, über 15 A Gate sofort sperren; C251 auf 33 nF. | Firmware, Bestückung, Messung, Layout |
| [K-009] | H | Firmware: Stromprobe am INA228 vor der Freigabe (über 5 A = Bank dauernd ein) und Stopp mit Quittung ab 75 °C an J15. | Firmware, Montage, Messung, Unterlage, Entscheidung, Layout |
| [K-086] | M | Firmware: Akku- minus Motion-Strom über 13 A für 1 s stoppt geplant; über 8 A bei gesperrten Antrieben Hauptschalter öffnen. | Firmware, Messung |
| [K-087] | M | Firmware: Akkustrom unter −0,5 A für 0,3 s als Rückstrom melden und bei Wiederholung geplant stoppen. | Firmware, Messung, Layout |
| [K-088] | M | Bei 10 A prüfen: TP5–TP6 unter 20 mV, HGATE 10 bis 14,5 V; Firmware: TH20 mehr als 8 K über TH21 als Fehler melden. | Messung, Firmware, Fertigungsangaben, Layout |
| [K-089] | M | Firmware: 100 ms und 2 s nach Lösen von ESP_MAIN_HOLD Akkustrom (20 mA) und Abfall des Systembusses prüfen, melden, Antriebe sperren. | Firmware, Messung, Unterlage, Layout |
| [K-090] | M | Fallende Flanken an IO35, IO36, IO37, IO38 und IO47 per Interrupt festhalten und im nächsten Regelschritt der Ursache zuordnen. | Firmware, Layout, Messung |
| [K-091] | M | Neue Freigabe erst, wenn MOTION_BUS_P unter 12 V lag oder DRIVES_OFF gemeldet ist und der Bus seit 3 s fällt; Stoppzeit und Restweg messen | Firmware, Messung, Unterlage |
| [K-092] | M | Firmware: Motion-Bus im Betrieb mit dem Systembus vergleichen; über 6 V Abstand für 20 ms Freigabe wegnehmen und verriegeln. | Firmware, Messung, Layout |
| [K-093] | M | Firmware: Steht der Motion-Bus schon binnen 20 ms nach der Anforderung, C400/R400 als defekt melden und Freigabe sperren. | Firmware, Messung, Layout |
| [K-094] | M | uv_warn_mv, uv_dock_mv und uv_shutdown_mv auf 35000, 34500 und 33000 anheben; Bewegungsleistung nach Akkuspannung begrenzen. | Firmware, Entscheidung, Messung |
| [K-095] | M | Beim Kaltstart unter uv_shutdown_mv + 500 mV Ruhespannung die Selbsthaltung sofort lösen und „Akku leer“ anzeigen. | Firmware, Unterlage, Messung, Bestückung, Layout |
| [K-096] | M | Vertrag: Akkustrom höchstens 45 A, dauernd 35 A; J8 dauernd höchstens 10 A; je Gelenk Momentgrenze beim 1,3-Fachen des Haltemoments | Firmware, Unterlage, Messung |
| [K-097] | M | Ansprech- und Rückfallschwellen von U1 und U2 je Platine messen; Unterlagen auf „59 bis 105 A, nicht zugesichert“ berichtigen. | Messung, Unterlage, Entscheidung, Bestückung |
| [K-098] | M | Restrisiko neu entscheiden; Firmware fordert ohne Bereitmeldung sofort flache Rampen an; Rev B: 46-V-Stufe mit eigenem TLV3011B an 3,3 V. | Layout, Firmware, Messung, Unterlage, Entscheidung |
| [K-099] | M | Dauernde Haltegrenze 3,6 Nm (RS00) und 6 Nm (RS02) festlegen, Gelenktemperatur überwachen, Arm vor der Abschaltung ablegen. | Firmware, Montage, Messung, Unterlage |
| [K-100] | M | Zusätzlich gleitenden Mittelwert des Akkustroms (5 s) auswerten: Warnung über 45 A, geplanter Stopp über 50 A. | Firmware, Entscheidung, Messung |
| [K-101] | M | In app_main() vor storage_init() IO11, IO12 und IO13 auf low setzen; ESP_WDI erst bedienen, wenn MOTION_ARMED_SENSE low war. | Firmware, Unterlage, Messung, Entscheidung |
| [K-102] | M | Stopp-Taster an J22 erreichbar anbringen, Knopf J20 beschriften und festlegen: zweiter Druck hält die Arme in ihrer Stellung an. | Firmware, Unterlage, Kabel/externe Teile, Entscheidung |
| [K-103] | M | Firmware warnt, wenn BUTTON_INT_N länger als 1 s low bleibt; Taster beschriften, C204 = 1 µF belassen, FW-15 anpassen. | Firmware, Unterlage, Entscheidung |
| [K-104] | M | Firmware U10: Halt einer Person als Sperrbit 15 speichern; lösen nur durch eine Person über „Halt aufheben“, ohne Freigabe | Firmware, Unterlage, Entscheidung, Kabel/externe Teile |
| [K-105] | M | Vertrag: Bewegungssteuerung verwirft Auftrag und Sollwerte nach jedem Stopp und fährt nur nach selbst angeforderter Freigabe | Firmware, Unterlage, Entscheidung |
| [K-106] | M | Firmware U10: ab dem zweiten gleichen Ereignis in 10 min nur über die Service-Seite quittieren; mindestens 5 s zwischen Freigaben | Firmware, Unterlage |
| [K-107] | M | Service-Dienst (web.py): Stopp und Anzeige auch mit abgelaufener Anmeldung zulassen; Stoppknöpfe auf jedem Reiter zeigen | Firmware, Entscheidung |
| [K-108] | M | Service-Seite (app.js): nach 1,5 s ohne neues Bild „Anzeige veraltet, Not-Halt benutzen“ zeigen; Befehle nach 2 s abbrechen | Firmware, Unterlage, Messung |
| [K-109] | M | Fahrantrieb mit kurzen Lageschritten statt Drehzahl führen; ohne Antwort eines Antriebs nach höchstens 0,3 s MOTION_STOP_NOW senden | Firmware, Unterlage, Messung |
| [K-110] | M | Je Liftspindel eine Handlösung ohne Werkzeug (0,05 bis 0,34 Nm) und ein Verfahren zum Befreien vorsehen | Montage, Unterlage, Firmware, Messung |
| [K-111] | M | Firmware: Kennzeichen „Motion-Schalter Q7/Q8 defekt“ im Flash speichern und den Motion-Bus auch gesperrt dauernd prüfen. | Firmware, Unterlage, Messung |
| [K-112] | M | Unabhängige Trennung am Akku bereithalten, R402 auf 10 kΩ ändern und das Restrisiko in E4c vervollständigen; Rev B mit zweitem Weg. | Kabel/externe Teile, Bestückung, Layout, Firmware, Messung, Unterlage, Entscheidung |
| [K-113] | M | Gleichstrom-Trennschalter (mindestens 60 V, 60 A, unter Last) am Akku in die Stückliste; Prüfplan V5 berichtigen, Brücke an J22 entfernen. | Kabel/externe Teile, Unterlage, Montage, Entscheidung |
| [K-114] | M | Stopp- und Einschalttaster mindestens IP65, Adern einzeln führen, Masse J22 Pin 3 als dritte Ader; U61 nur von TI bestücken. | Kabel/externe Teile, Bestückung, Messung, Unterlage |
| [K-115] | M | Leitung zu J22 isoliert und getrennt von 42 V und 24 V verlegen, „STOPP 3,3 V“ kennzeichnen, R402 = 10 kΩ; Rev B 42-V-fester Eingang. | Kabel/externe Teile, Bestückung, Unterlage, Layout |
| [K-116] | M | Firmware: IO47 und IO42 vergleichen, nach jedem Stopp ESP_WDI aussetzen, bis das Latch U27 fällt; sonst 0x0902 melden und sperren. | Firmware, Messung |
| [K-117] | M | Beide Fahrantriebe ESS23 alle 50 bis 100 ms abfragen; bei Alarm oder Ausfall des einen den anderen sofort über 0x0027 Bit 9 anhalten. | Firmware, Unterlage |
| [K-118] | M | PC-Wandler ausmessen und mit 330 µF/63 V auf zusammen 220 bis 470 µF ergänzen; keine Kondensatoren an R44 und R54. | Kabel/externe Teile, Bestückung, Layout, Messung |
| [K-119] | M | PC-Wandler ausmessen; bei Rückstrom ab 8 A in der 6-V-Probe Schottky-Diode (100 V, mindestens 5 A) zwischen J9 und Wandler. | Messung, Kabel/externe Teile, Firmware, Layout |
| [K-120] | M | T5 ergänzen: J12 im Diodentest prüfen, Bank 4,1 Ω messen, Schwellen 43 V und 46 V ohne Bank nachweisen; wiederkehrend ausführen. | Firmware, Messung, Unterlage, Layout |
| [K-121] | M | Q41 in dieser Bestellung bestücken; erst nach dem Nachweis des Firmware-Stopps über J15 auslöten und Pads 3 und 2 mit 0 Ω verbinden. | Bestückung, Firmware, Messung, Unterlage, Entscheidung |
| [K-122] | M | Fühlerdrähte an J14 und J15 bis zum Kopf einzeln isolieren, Isolation gegen Bankklemmen messen; Firmware: Stromprobe am INA228. | Montage, Kabel/externe Teile, Messung, Firmware, Unterlage |
| [K-123] | M | Beim ersten Hochfahren bei 15 V Bus anhalten und TP27 gegen J14 Pin 2 messen: 9,97 V ± 0,3 V; Rev B: 10-V-Schiene überwachen. | Messung, Unterlage, Bestückung, Layout |
| [K-124] | M | Firmware: Fehlzeiten der Bereitmeldung aufsummieren, fünf Wegfälle in 10 s als CHOP_NOT_READY mit Quittung melden. | Firmware, Unterlage |
| [K-125] | M | Firmware: vor der ersten Freigabe CHOP_READY_N high bei entladenem Bus (unter 2 V) verlangen; Chopperstufen wiederkehrend prüfen. | Firmware, Messung, Unterlage, Layout |
| [K-126] | M | Firmware-Stopp über J15; Fühler an J14 klemmen und zugentlasten, Schleife bei überbrücktem Fühlerkopf messen (höchstens 5 Ω). | Firmware, Montage, Messung, Layout |
| [K-127] | M | Bankleitung 2,5 mm², höchstens 0,6 m, PTFE oder Silikon mit Glasseide, Ringkabelschuhe M6 mit Federscheibe, 20 mm Abstand zu Druckkunststoff | Kabel/externe Teile, Montage, Unterlage, Entscheidung |
| [K-128] | M | IO5 mit 2,5 dB statt 12 dB messen, idle_current_ma auf 11 000 senken und bei rund 5 und 12 A gegen den INA228 abgleichen | Firmware, Messung, Unterlage |
| [K-129] | M | Firmware: Bruchgrenze der Fühler TH20, TH21 und J15 auf 2750 mV senken, mit 47 kΩ und 2,5 dB den Rohwert 4095 auswerten | Firmware, Messung, Entscheidung |
| [K-130] | M | Firmware: Messwerte von INA228, Systembus und Motion-Strom gegeneinander prüfen und ADC_CONFIG des INA228 jede Sekunde zurücklesen | Firmware, Entscheidung, Messung |
| [K-131] | M | CAN_TIMEOUT in allen zwölf Gelenken auf 4000 bis 10000 (0,2 bis 0,5 s) setzen, speichern und nach jedem Einschalten zurücklesen | Firmware, Unterlage, Messung |
| [K-132] | M | Lage der PMU im CAN-Bus festlegen, beide Abschlüsse (je 120 Ω) als Teile benennen, vor Betrieb 60 Ω zwischen CAN_H und CAN_L messen. | Entscheidung, Kabel/externe Teile, Unterlage, Messung, Bestückung |
| [K-133] | M | Kabelplan: CAN_GND (J16.3, J17.3) an den Armen offen lassen, vor dem Anstecken messen; Schrauben an J4 und J6 sichern. | Kabel/externe Teile, Unterlage, Montage, Messung, Layout |
| [K-134] | M | Sicherungen ab 60 V DC im Kabelbaum: Arme 30 A, Fahrantrieb 10 bis 15 A, Lift 10 A; oder E3 ausdrücklich neu bestätigen. | Kabel/externe Teile, Entscheidung, Messung, Firmware, Bestückung |
| [K-135] | M | Q11 nicht als Platinenschutz führen; Stopp über TH20/TH21 nachweisen, 57 bis 64 A messen (Abbruch 110 °C), notfalls R31 vergrößern | Unterlage, Firmware, Messung, Bestückung, Montage, Entscheidung, Layout |
| [K-136] | M | Bei 10 A messen: TP1–TP3 höchstens 1,5 mV, TP4–TP2 und die Stellen an RSH2 höchstens 3 mV; Lötstellen von RSH1 und RSH2 ansehen | Messung, Montage, Unterlage |
| [K-137] | M | 90°-Rohrkabelschuhe 4 mm² M5 (z. B. Weidmüller 1495310000) an J3–J6, Kopf außen, J3/J5 nach links, J4/J6 nach oben | Kabel/externe Teile, Montage, Unterlage, Entscheidung |
| [K-138] | M | Keinen Einlernlauf fahren; battery_capacity_mah (0x010B) von Hand auf 14000 setzen und die Anleitung ändern. | Unterlage, Firmware, Messung |
| [K-139] | M | Prüfschritt vor Stufe C ergänzen: J22 öffnen, MOTION_ARMED_SENSE muss binnen 1 s auf 0 gehen, TP21 folgt U61 Pin 4 in höchstens 10 µs | Unterlage, Messung |
| [K-140] | M | Abbauliste nach Stufe B: Ersatzteile an J14, J15, J24, Brücke J22 und Messdrähte entfernen; 0x0804 auf 120 s zurückstellen. | Unterlage, Montage |
| [K-141] | M | In app.c UV_SHUTDOWN, T_SHUTDOWN und IDLE_POWEROFF aus Sofort-Stopp und Bit 14 nehmen; Sperre nur über den geplanten Stopp. | Firmware, Unterlage |
| [K-142] | M | Sperrbits 0 und 10 in pmu_app_init() vorbelegen; MOTION_ENABLE erst nach zwei Lebenszeichen und 250 ms annehmen. | Firmware, Messung |
| [K-143] | M | CONFIG_ESP_TASK_WDT_PANIC=y setzen; Flash-Suche beim Start in Stücke unter 0,5 s teilen; LED bei stehender Regelaufgabe auf FAULT. | Firmware, Unterlage, Messung |
| [K-144] | M | Linux-Dienst: Sendefehler am CAN in bridge.py abfangen und weiterlaufen; restart-ms für can0 setzen, Sendeschlange verlängern. | Firmware, Messung |
| [K-145] | M | Linux-Dienst: vor dem ersten CAN-Rahmen eine gemeinsame Sperre belegen; nur eine Verbindung darf den Zustand melden. | Firmware |
| [K-146] | M | Vertrag: motion_flags mit 20 Hz, Laufnummer und Höchstalter 0,5 s; Auftragsebene in die Pflichtprüfungen (5 s) aufnehmen. | Unterlage, Firmware |
| [K-147] | M | CAN-Vertrag: „Antriebe aus“ für alle 16 Antriebe festlegen, auch Fahrantrieb und Lift; RS485-Adapter eindeutig zuordnen. | Unterlage, Firmware |
| [K-148] | M | Verträge: für PARK_ARMS, DRIVES_OFF, GO_TO_DOCK, REDUCE_LOAD und CHARGING je Ausführenden, Frist und Antwort festlegen. | Unterlage, Firmware |
| [K-149] | M | Vertrag: nach jedem Stopp Sollwerte verwerfen, Antriebe neu einrichten (Lage, Grenzen, Typ 3) und den Lift referenzieren. | Unterlage, Firmware |
| [K-150] | M | Armgelenke 2 und 3: Untersetzung × (Arbeitsbereich + Reserve) höchstens 360° oder absoluter Geber am Gelenk. | Entscheidung, Montage, Messung |
| [K-151] | M | Vertrag und systemd: vor jedem Neustart oder Ausschalten /pmu/motion_stop_planned rufen und auf LOCKED warten (Frist über 15 s). | Unterlage, Firmware |
| [K-152] | M | Firmware: geordneten Stopp erst beenden, wenn ARMS_PARKED nach der Bitte neu gemeldet ist und MOTION_IDLE steht. | Firmware, Unterlage |
| [K-153] | M | Firmware: Bei gesperrtem Gate von Q7/Q8 muss der Motion-Bus über 12 V alle 5 s um 1 V fallen, sonst Defekt melden. | Firmware, Messung, Unterlage, Entscheidung, Layout |
| [K-154] | M | Firmware: Prüfung des Motion-Schalters Q7/Q8 ohne gültigen INA228-Wert als „nicht möglich“ melden, nur Freigabe sperren. | Firmware |
| [K-155] | M | Abgleichwerte in Firmware und Vertrag wie Schutzwerte behandeln: engere Grenzen, Rückfrage, Prüfung an zweiter Messung | Firmware, Unterlage, Entscheidung |
| [K-156] | M | Grenzen ändern: ov_stop_mv 44200 bis 45000, idle_current_ma 11000, switch_check_time_ms ab 3500, t_shutdown_dc höchstens 800 | Firmware, Unterlage, Entscheidung, Messung |
| [K-157] | M | Firmware U10: Frist für Leerlauf mit Freigabe (Startwert 5 min) und eigenes LED-Bild für READY mit freigegebenen Antrieben | Firmware, Unterlage, Entscheidung |
| [K-211] | N | Chopper-Nachweise vor T5 auf 2 × 8,2 Ω (4,1 Ω) umrechnen: 500 J bei 43 V in höchstens 1,10 s statt 1,34 s. | Unterlage, Messung |
| [K-212] | N | 43-V-Typen D2, D60 und D61 behalten; Temperaturbereich ab 0 °C festhalten und den Strom beider Busse bei 46 V messen. | Unterlage, Messung |
| [K-213] | N | C6 (47 µF) behalten; Abschaltschwelle kalt und warm sowie die Überbrückung bei 36 auf 25 V messen, Werte in E2d berichtigen. | Messung, Unterlage, Layout |
| [K-214] | N | An der Prüfplatine TPS48110Q1EVM BST gegen SRC mit 0,1, 1 und 10 Ω schließen und messen, ob PD das Gate abschaltet. | Messung, Montage, Bestückung, Layout |
| [K-215] | N | i_warn_ma/i_stop_ma höchstens 50000, i_stop_delay_ms 5000, dip_stop_delay_ms 30; Regel uv_shutdown_mv − 5 · R ≥ 30700 ergänzen. | Firmware, Unterlage, Entscheidung |
| [K-216] | N | E2d ergänzen: Schwellen von U5 und U1 überlappen; beide messen; R62/R63 nur nach Entscheidung um rund 1 V anheben. | Unterlage, Messung, Entscheidung |
| [K-217] | N | t_chop_warn_dc sofort auf 730 bis 790 setzen; Firmware: J15 mit eigenem B-Wert 3977 K umrechnen und bei Warnung REDUCE_LOAD setzen | Firmware, Messung |
| [K-218] | N | Fristen abstimmen: Ablaufverwaltung arms_park_max_ms + 2 s, TimeoutStopSec 10 s; Halt erst bei LOCKED und Motion-Bus unter 12 V | Firmware, Unterlage, Messung |
| [K-219] | N | Einrichtungsliste für den Rechner an J9: BIOS „bei Spannungswiederkehr einschalten“, Recht zum Ausschalten, kein Ruhezustand | Unterlage, Montage, Firmware |
| [K-220] | N | RS00 mit V_MIN = −33 und V_MAX = +33 rad/s skalieren und mit −33, 0 und +33 rad/s testen, bevor ein Gelenk Strom bekommt. | Firmware |
| [K-221] | N | V3 und T5: Kriterium „keine Leitung“ nur auf D60 beziehen; für D61 höchstens 25 K Erwärmung nach 60 s bei 5 A festlegen. | Unterlage, Messung |
| [K-222] | N | Rückspeisung aller Antriebe auf höchstens 8,6 A (370 W) als Anforderung, im Bewegungsvertrag und in V5/V6 festschreiben. | Unterlage, Messung |
| [K-223] | N | Firmware: CHOP_FAULT_N bei gesperrten Antrieben und Motion-Bus unter 10 V erst nach 3 s ununterbrochen low werten. | Firmware, Messung |
| [K-224] | N | Bei Signal unter hall_valid_min_mv geplant stoppen statt sofort; Parameter „Ladestromsensor vorhanden“ ergänzen. | Firmware, Unterlage, Bestückung, Entscheidung |
| [K-225] | N | CAN-Vertrag: privates Protokoll der Gelenke vorschreiben, Kennungen beim Start prüfen; sonst Motor-IDs nur ab 64. | Unterlage, Firmware, Messung |
| [K-226] | N | RS485 an Fahrantrieb und Lift: 120 Ω im Adapter und im letzten Motor, GND-Ader mitführen; stromlos rund 60 Ω zwischen A und B messen. | Kabel/externe Teile, Unterlage, Messung |
| [K-227] | N | Kennungsplan für 12 CAN-Gelenke und 4 RS485-Motoren erstellen; jeden Antrieb einzeln einstellen, bevor sie zusammengeschaltet werden. | Unterlage, Montage |
| [K-228] | N | Gestellbezug festlegen (schwimmend oder an einer Stelle an Minus) und nach dem Einbau alle Plusklemmen gegen das Gestell messen | Entscheidung, Unterlage, Messung |
| [K-229] | N | Platine eingebaut bei 20, 30, 40 und 50 A messen, danach Temperaturstufen und Dauerstrom festlegen; bis dahin höchstens 35 A dauernd | Messung, Firmware, Unterlage, Entscheidung |
| [K-230] | N | J3 mit J4 und J5 mit J6 höchstens 10 cm hinter den Klemmen zusammenführen, danach verdrillen; in EXT_CABLES eintragen | Kabel/externe Teile, Unterlage |
| [K-231] | N | Kabel an J7 bis J12, J14, J15 und J18 direkt vor der Platine abfangen, nicht nachbohren; Löcher 2,4 mm in der nächsten Fassung. | Montage, Layout |
| [K-232] | N | Leitungen an J3 bis J6, J16 und J17 schleppkettentauglich mit Biegeradius und Zugentlastung vorgeben; Durchgang unter Bewegung prüfen. | Kabel/externe Teile, Unterlage, Messung |
| [K-233] | N | INA228 nach Lesefehler im nächsten Takt neu lesen, letzten Wert höchstens 50 ms halten, Fehler je 10 s zählen und über CAN melden. | Firmware, Bestückung, Montage, Messung, Entscheidung |
| [K-234] | N | Mindestabstände als Regeln ergänzen (z. B. t_shutdown_dc ≥ t_stop_dc + 50) und Grenzen wie heartbeat_stale_ms ≥ 350 anheben. | Firmware, Unterlage, Entscheidung, Messung |
| [K-235] | N | REVERT_ALL, RESTORE_START und WRITE 0x040C = 0 bei laufenden Antrieben ablehnen (Status 6); Abgleich von RESTORE_START ausnehmen. | Firmware, Unterlage |
| [K-236] | N | motion_start_delay_ms mindestens 2000, Startwert 3000, ab gültigem Systembus zählen; ramp_timeout_ms mindestens 250. | Firmware, Unterlage, Messung, Entscheidung |
| [K-237] | N | Nach jedem gelöschten Flash-Sektor 25 ms Pause; neue Freigabe erst nach fertig geschriebener Aufzeichnung. | Firmware, Unterlage, Messung, Entscheidung |
| [K-238] | N | Je Durchlauf höchstens 8 CAN-Rahmen und je Sekunde höchstens ein SAVE_ALL annehmen; SAVE_ALL bei freigegebenen Antrieben ablehnen. | Firmware, Unterlage |
| [K-239] | N | Vertrag: getrennte Verbindungen zum Linux-Dienst für Zustandsmeldungen und für Befehle verlangen. | Unterlage, Firmware, Messung |
| [K-308] | I | Vertrag über Sicherheit und Aufträge vorlegen oder schreiben: Kraft, Geschwindigkeit, Arbeitsraum und Verhalten bei Personen mit Zahlen | Unterlage, Entscheidung, Firmware |
| [K-309] | I | Für die Kurzschlusszeit von U2 mit 2,7 bis 5 µs rechnen und sie beim ersten Kurzschlussversuch an TP7/TP8 messen. | Unterlage, Messung |

### Im Betrieb (39)

Regelmäßige Kontrolle oder Verhalten im Betrieb.

| Befund | Schwere | Maßnahme | Weg |
|---|---|---|---|
| [K-158] | M | Nach jedem Kurzschluss und jährlich stromlos TP6 gegen TP11 und TP12 messen (unter 1 Ω = defekt); Grenzen von U3/U4 protokollieren. | Messung, Unterlage, Layout |
| [K-159] | M | Regel in E10 und an der Ladebuchse: mit Kabel nur ausgeschaltet laden; Stromsensor an J24 direkt am Ladeanschluss des Akkus | Unterlage, Kabel/externe Teile, Montage, Entscheidung |
| [K-160] | M | Akku an einem Platz mit höchstens 30 °C Luft einbauen, Temperaturfühler außen am Akku an den Rechner anschließen, erst unter 45 °C laden | Montage, Kabel/externe Teile, Messung, Unterlage |
| [K-161] | M | Ladestation mit zweiter unabhängiger Abschaltung bei 42,6 V bauen; Firmware meldet Überspannung und überlanges Laden | Kabel/externe Teile, Firmware, Unterlage |
| [K-162] | M | Grenze festlegen (höchstens 40 °C Luft neben TH21 bei 30 °C im Raum) und Lüfter oder Öffnungen für rund 35 m³/h vorsehen | Entscheidung, Montage, Unterlage, Messung |
| [K-240] | N | Bitte „zur Ladestation“ nach Stufe 2 speichern und nur durch erkanntes Laden oder einen Neustart löschen. | Firmware, Unterlage |
| [K-241] | N | BMS-Daten klären oder Akku mit Last bis zur Abschaltung prüfen; Stufen auf 35,0/34,5/33,0 V; Widerstand und Kapazität jährlich messen | Messung, Firmware, Unterlage, Entscheidung |
| [K-242] | N | PMU_RESTART beim Herunterfahren ablehnen, Rückkehr zur alten Firmware zurückstellen, Ausschaltwunsch im RTC-Speicher sichern. | Firmware, Unterlage |
| [K-243] | N | Anleitung: Geht der Roboter nach 12 s langem Druck nicht aus, Akku trennen; bei jeder Wartung prüfen. | Unterlage, Messung, Layout |
| [K-244] | N | Firmware: Linux erst nach linux_start_timeout_s (120 s) als nicht vorhanden werten, Ausschaltwunsch merken, led_start() vorziehen. | Firmware, Unterlage |
| [K-245] | N | Anleitung für Lagerung, Transport und Akkutausch schreiben; Firmware: Befehl „Akku getauscht“ und Vergleich mit der Ruhespannung | Unterlage, Firmware |
| [K-246] | N | Platine mit ausgefallener D1 nicht reparieren; sonst vor dem Akku 10 A durch RSH1 schicken, an TP3/TP4 müssen 5,0 mV stehen | Messung, Layout, Unterlage |
| [K-247] | N | hall_valid_max_mv (0x0505) auf 2800 setzen; Firmware: Ladestrom unter −1 A länger als 0,5 s als Sensorfehler melden | Firmware, Unterlage, Messung |
| [K-248] | N | Firmware: Ladestrom nur im Zustand „Laden“ zählen oder Werte unter charge_threshold_ma als 0 werten; Nullpunkt abgleichen | Firmware |
| [K-249] | N | Firmware: verworfene CAN-Rahmen nur bei gültigem Lebenszeichen zählen; Dienst: PMU-Protokoll beim ersten Kontakt nachlesen. | Firmware |
| [K-250] | N | Zeitvergleiche in app.c Z. 527 und board.c Z. 86/87 auf 64 bit oder vorzeichenlos umstellen; bis dahin alle drei Wochen neu starten. | Firmware |
| [K-251] | N | 0x040A erst nach 50 ms low und Systembus höchstens 3 V unter Akku melden; Ereignis „Hauptschalter ohne Befehl geöffnet“ ergänzen. | Firmware, Messung |
| [K-252] | N | Leerlauf beim Laden und Update nicht zählen; uv_shutdown_mv höchstens 34000; shutdown_timeout_s mindestens 75 s plus Nachlauf. | Firmware, Unterlage, Entscheidung, Messung |
| [K-253] | N | Prüfsumme über Folgenummer, Länge und Daten bilden; unveränderte Startwerte beim Update nachziehen; Ladepuffer auf 4 KiB statisch. | Firmware |
| [K-254] | N | In table_crc32() die 13 Regeln und die Ereignistabelle aufnehmen; Firmware und Dienst aus demselben Stand einspielen. | Firmware, Unterlage |
| [K-255] | N | Ereignis „Sofort-Stopp durch Linux“ mit Grund ergänzen; MOTION_STOPPED_PLANNED mit dem Ereigniscode der Ursache schreiben. | Firmware, Unterlage |
| [K-256] | N | Firmware U10: Protokolleintrag 2.0 mit Ereigniswert (Byte 26 bis 29) und CRC-16 (Byte 30 bis 31); Linux-Dienst prüft zuerst die Version | Firmware, Unterlage |
| [K-257] | N | Firmware U10: Suche im Protokoll auf einen Sektor (128 Plätze) begrenzen; im neuen Eintragsformat CRC-16 je Eintrag prüfen | Firmware, Messung |
| [K-258] | N | Firmware U10: je Meldung höchstens ein Flash-Eintrag in 10 s mit wachsendem Abstand; je Ursache eine neue Aufzeichnung erst nach 10 min | Firmware, Unterlage |
| [K-259] | N | Firmware U10: HEARTBEAT_LOST nicht melden, wenn die Antriebe beim letzten Lebenszeichen gesperrt waren und das Ausschalten läuft | Firmware |
| [K-260] | N | Firmware U10: ota_cancel() löscht nur den neuen otadata-Eintrag und ruft esp_ota_set_boot_partition() nicht auf | Firmware, Unterlage |
| [K-261] | N | Linux-Dienst: UPDATE_CONFIRM erst senden, wenn die PMU UPDATING (5) meldet; Firmware U10: rb_seen in ota_select() löschen | Firmware, Unterlage |
| [K-262] | N | Linux-Dienst: PMU_RESTART nur einmal senden; Firmware U10: in der ersten Sekunde nach dem Start mit DONE antworten, ohne neu zu starten | Firmware |
| [K-263] | N | Firmware U10 und Verträge: LED-Bilder an J18 neu festlegen, Bild „Antriebe gestoppt“ ergänzen, je Zustand ein eigenes bewegtes Muster | Firmware, Unterlage, Entscheidung, Messung |
| [K-264] | N | Linux-Dienst: Folgenummer mit Zufallswert beginnen und protocol_version prüfen; PMU: Wiederholung nur binnen 2 s werten. | Firmware, Unterlage |
| [K-265] | N | Ablaufverwaltung: /pmu/shutdown schon zu Beginn des Herunterfahrens senden, nur zusammen mit den neuen Fristen. | Firmware, Unterlage |
| [K-266] | N | Firmware: Leerlaufzeit bei gesperrten Antrieben immer zählen; Dienst: nach 120 s ohne Robotersoftware FAULT senden. | Firmware, Unterlage |
| [K-267] | N | pmu-events.yaml: Felder für Teil und Handlung ab Stufe „stopp“ ergänzen und anzeigen; E-SYS-001 eindeutig festlegen. | Firmware, Unterlage |
| [K-268] | N | Service-Seite: Zahl aus detail zeigen, bei 0 „nichts quittiert“; danach CAN-Rahmen 0x315 mit einem Bit je Ereignis senden. | Firmware, Unterlage |
| [K-269] | N | Firmware und Linux gemeinsam: DRIVES_OFF nach Ende des Lebenszeichens behalten, Linux wartet bis zu 2 s auf die PMU. | Firmware, Unterlage |
| [K-270] | N | Firmware: MOTION_ENABLE erst 250 ms nach der ersten Flanke an ESP_WDI annehmen, bis dahin „Startverzögerung“ melden | Firmware, Unterlage |
| [K-271] | N | Vollpunkt (SOC 95 %) nur unter 3 A und 60 s nach höherer Last setzen; 0x010B auf 14 000 mAh, 0x0109 auf den Messwert stellen. | Firmware, Messung |
| [K-272] | N | In bridge.py last_rx und das Alter des PMU-Zustands mit time.monotonic() statt time.time() bilden. | Firmware |
| [K-310] | I | Laderegel für die Station festlegen und in E10, CTRL-006 und Stückliste eintragen; bis dahin nur unter Aufsicht und ausgeschaltet laden | Entscheidung, Unterlage |

### Nächste Fassung (Rev B) (21)

Für den Prototyp nicht nötig.

| Befund | Schwere | Maßnahme | Weg |
|---|---|---|---|
| [K-273] | N | R200 (4,99 kΩ) an den Anfang der Leitung BATT_SENSED_P bei RSH1 setzen; bis dahin den linken Platinenrand frei halten | Layout, Montage |
| [K-274] | N | Unter U3 und U4 je fünf weitere Vias 0,60/0,30 mm nach BATT_N auf In2 setzen; U4 Pin 8 mit eigenem Via an BATT_N legen | Layout, Fertigungsangaben |
| [K-275] | N | Footprint von RSH1 und RSH2: Messflächen (Pads 2 und 3) von 0,80 auf 0,90 mm verlängern, Abstand 0,80 mm. | Layout, Messung |
| [K-276] | N | Rev B: R36 und R63 je aus zwei parallelen 20-kΩ-Widerständen mit eigenen Masse-Vias; Pinspannung regelmäßig messen. | Layout, Bestückung, Messung |
| [K-277] | N | Matrixzeile 22 (TOP-004) berichtigen; bei Layoutänderung zwei leere 0805-Plätze in Reihe von MAIN_HGATE nach BATT_N vorsehen. | Unterlage, Layout |
| [K-278] | N | Rev B: 10 kΩ in INP und je 1 kΩ in FLT_I und FLT_T direkt an U2; an A3 Bahn MOTION_GATE_EN mit 10 kΩ überbrücken. | Layout, Montage, Messung |
| [K-279] | N | A3 unverändert lassen und Abweichungen dokumentieren; Rev B: Schmitt-Eingänge für U22, U28, U29, 33 Ω an U25/U54, R246 = 1 kΩ. | Unterlage, Layout |
| [K-280] | N | Bei offenem Layout Ableitwiderstände am Empfänger vorsehen: 22 kΩ an U25 Pin 1, je 33 kΩ an acht weiteren Eingängen; sonst Rev B. | Layout, Bestückung |
| [K-281] | N | Beim nächsten Layout zweite Vias an Masse und 3,3 V der Stoppkette (U27, U29, U50, U51, U54, U61), Ableitwiderstände an die Empfänger | Layout, Fertigungsangaben, Firmware |
| [K-282] | N | Zielniveau für den Not-Halt (PL d prüfen, mindestens c) in E4c eintragen; J22 überall als „STOPP 3,3 V“ beschriften | Unterlage, Entscheidung, Layout, Kabel/externe Teile |
| [K-283] | N | Nach jedem Löten an C313 oder D63 Diodentest an J12; bei Layoutänderung zweite Verbindung mit drei Vias 0,8/0,4 mm neben D60 | Layout, Messung, Fertigungsangaben |
| [K-284] | N | A3 unverändert lassen und in T5 auf Störungen prüfen; später Hals in CHOPPER_N auf 7,4 mm verbreitern und C304 direkt an U32 setzen | Layout, Messung |
| [K-285] | N | Temperaturstufen über 1 bis 2 s mitteln; beim nächsten Layout 10 kΩ und 100 nF an U10.38 und U10.39, 100 nF an U10.5 bis U10.7 | Firmware, Messung, Layout |
| [K-286] | N | Nächste Layoutrunde: 330 Ω bis 1 kΩ in CAN_RX nahe U13; am Prototyp Pegel an TP32 beim Einschalten messen. | Layout, Messung |
| [K-287] | N | Funk ausgeschaltet lassen; bei Layoutänderung Zuleitung zu U10 Pin 2 auf 0,6 mm verbreitern, C405 dorthin setzen, IO3 mit 10 kΩ festlegen | Layout, Firmware |
| [K-288] | N | A3 so lassen; beim Kurzschlussversuch C11, C12 und U2 Pin 20–6 messen; bei Layoutänderung 100 nF/100 V direkt an U2 setzen | Messung, Layout |
| [K-289] | N | Schiene MOTION_BUS_P auf F.Cu und B.Cu von 3 auf rund 6 mm verbreitern; bis dahin den Lift-Zweig an J8 auf 10 A dauernd begrenzen | Layout, Kabel/externe Teile, Messung |
| [K-290] | N | 42-V-Abstandsregel aufteilen: Flächen und Pads 0,50 mm, Gate-Netze 0,63 mm, Messpunkte 0,80 mm, Rand 2 mm, Innenlagen 0,2 mm | Layout, Unterlage |
| [K-291] | N | V3V3 und die Fühlerleitungen von TH20 und TH21 mit mindestens 0,5 mm Abstand an 42-V-Vias und 42-V-Bahnen vorbeiführen | Layout, Bestückung |
| [K-292] | N | Stelle zwischen R250 und R417 reinigen und prüfen; bei Layoutänderung R250 in die Fläche SYS_BUS_P versetzen (Pin 1 ohne Via) | Layout, Montage |
| [K-293] | N | Rev A annehmen, WAKE_IO.md berichtigen; Rev B: Bahn vom Stecker zuerst über das Pad von D40, D407 und D402 führen. | Unterlage, Layout |

### Nur Unterlagen (26)

Texte, Tabellen und Verweise berichtigen.

| Befund | Schwere | Maßnahme | Weg |
|---|---|---|---|
| [K-294] | N | FW-51 und Tabelle 3.1 auf 0,11 bis 0,21 s ab 57 A ändern; i_stop_delay_ms auf höchstens 5 s begrenzen. | Unterlage, Firmware, Entscheidung |
| [K-295] | N | Nennspannung und Dielektrikum in den Werttext von C200, C241, C242 (100 V) und C245 (1 kV) aufnehmen. | Unterlage |
| [K-296] | N | Bedienhinweis: nach dem Anstecken des Akkus 3 s warten, dann starten; Satz zum Taster in E2d berichtigen; C6 nicht verkleinern. | Unterlage, Messung |
| [K-297] | N | Anleitungen: loslassen, 1 s warten, neu drücken und 12 s halten; Prüffenster in B12 auf 4,4 bis 10,0 s bei Raumtemperatur ändern. | Unterlage |
| [K-298] | N | FW-73 auf „Chopper hat in den letzten 10 ms gearbeitet“ beschränken, chop_warn_duty_permille streichen. | Unterlage, Firmware |
| [K-299] | N | Zweignetze (DRIVE_N, LIFT_N, CHOPPER_N, V5V u. a.) in eigene Netzklassen aufnehmen; a3_engstellen.py auf alle Netze und Lagen erweitern | Unterlage, Layout |
| [K-300] | N | In Schritt B16 den Dienst mit „--linux-state SELF_TEST“ starten und vorher ein Passwort setzen; vor READY in Stufe B warnen. | Unterlage |
| [K-301] | N | CAN-Vertrag Zeile 111: In STOPPING_PLANNED Arme ablegen, Basis und Lift anhalten erlauben; dabei kein Stoppbefehl Typ 4. | Unterlage |
| [K-302] | N | Anleitung: vor Arbeiten am Rechner ohne Linux den Roboter aus- und einschalten und direkt in BIOS oder USB-Stick starten. | Unterlage, Firmware |
| [K-303] | N | Firmware: shunt_main_uohm (0x0609) in measure() auswerten, CAN_BUS_OFF melden, INA228-Alarm auf 70 A setzen oder Einträge streichen. | Firmware, Unterlage |
| [K-311] | I | Seite „Kenndaten und Einsatzgrenzen“ ausfüllen, bevor andere Personen im Raum mit dem laufenden Roboter sind | Unterlage, Entscheidung |
| [K-312] | I | ENTSCHEIDUNGEN.md in beide Ranglisten direkt hinter requirements.yaml aufnehmen und überholte Stellen kennzeichnen. | Unterlage |
| [K-313] | I | Neun Matrixzeilen, zwei Zeilen ohne Kennung und sechs Annahmen auf A3 umstellen; A3-53 bis dahin als teilweise umgesetzt führen. | Unterlage |
| [K-314] | I | PCB-002 mit Verweis auf Entscheidung E1 neu fassen: Strombelastbarkeit nur über Kupfer und Vias, ohne Schiene. | Unterlage |
| [K-315] | I | Sechs Widerstandswerte in den Unterlagen berichtigen; R400 künftig 4,7 kΩ, D415 immer bestücken, Rückfallweg Z. 491 streichen. | Unterlage |
| [K-316] | I | A3-Abschnitte in POWER_STAGE.md und WAKE_IO.md vervollständigen; U17 als TPS3839G18DBZR (Aufdruck PZAI) eintragen. | Unterlage, Fertigungsangaben |
| [K-317] | I | Fünf Angaben im lesbaren Stromlaufplan berichtigen, vor allem eFuse-Abschaltung 49,4 statt 46,1 V; spl.py Z. 99 ändern. | Unterlage |
| [K-318] | I | Bei 45,0 V und 50 A überall „sofortiger Stopp, die Arme fallen“ eintragen; Satz zu 10 Minuten in pmu-linux.md Z. 74 berichtigen. | Unterlage, Entscheidung |
| [K-319] | I | Eine Steckertabelle für A3 aus der Netzliste erzeugen, mit CAN_GND an J16/J17 Pin 3, J20 bis J24 und Querschnitt an J9. | Unterlage, Kabel/externe Teile, Entscheidung |
| [K-320] | I | Sollwerte berichtigen: eFuses ein ab 22,4 V, Haupt-Überspannung 43,2 bis 47,1 V, Motion-Zeit 0,11 bis 0,21 s; Schutzbild ergänzen. | Unterlage, Messung |
| [K-321] | I | CAN-Vertrag: Satz zur Rangfolge berichtigen, Regeltakt der Gelenke auf 100 Hz, höchstens 125 Hz, festschreiben. | Unterlage, Messung |
| [K-322] | I | Zahlen und Begründung zu A3-36 in Arbeitsprotokoll und Entscheidungen berichtigen; Messleitung zu Q11 in A3 so lassen | Unterlage, Messung, Layout |
| [K-323] | I | Randzellen in a3_erwaermung.py nach Fläche gewichten; Abstand der Fühler zur wärmsten Stelle aus der Messung bestimmen | Unterlage, Messung |
| [K-324] | I | In a3_lochbild.py Breite und Höhe in mm ausgeben, Rand auf 13 mm kürzen, 100-mm-Kontrollstrecke einzeichnen | Unterlage |
| [K-325] | I | PCB-003 auf Platine und Akku begrenzen; Gegenstecker XT30(2+2)-F mit Sicherung gegen Abziehen in die Stückliste aufnehmen. | Unterlage, Kabel/externe Teile |
| [K-326] | I | Prüfplan an A3 anpassen: 27,5 V streichen, Masse an J22.3 nehmen, Schritte für Kurzschluss an J22 und PC-eFuse ergänzen, D4 berichtigen. | Unterlage |

[K-001]: befunde/B04.md#k-001
[K-002]: befunde/B07.md#k-002
[K-003]: befunde/B16.md#k-003
[K-004]: befunde/B16.md#k-004
[K-005]: befunde/B16.md#k-005
[K-006]: befunde/B17.md#k-006
[K-007]: befunde/B02.md#k-007
[K-008]: befunde/B05.md#k-008
[K-009]: befunde/B10.md#k-009
[K-010]: befunde/B03.md#k-010
[K-011]: befunde/B03.md#k-011
[K-012]: befunde/B03.md#k-012
[K-013]: befunde/B03.md#k-013
[K-014]: befunde/B03.md#k-014
[K-015]: befunde/B04.md#k-015
[K-016]: befunde/B04.md#k-016
[K-017]: befunde/B04.md#k-017
[K-018]: befunde/B05.md#k-018
[K-019]: befunde/B08.md#k-019
[K-020]: befunde/B08.md#k-020
[K-021]: befunde/B08.md#k-021
[K-022]: befunde/B09.md#k-022
[K-023]: befunde/B09.md#k-023
[K-024]: befunde/B09.md#k-024
[K-025]: befunde/B09.md#k-025
[K-026]: befunde/B10.md#k-026
[K-027]: befunde/B10.md#k-027
[K-028]: befunde/B11.md#k-028
[K-029]: befunde/B11.md#k-029
[K-030]: befunde/B12.md#k-030
[K-031]: befunde/B14.md#k-031
[K-032]: befunde/B15.md#k-032
[K-033]: befunde/B15.md#k-033
[K-034]: befunde/B15.md#k-034
[K-035]: befunde/B16.md#k-035
[K-036]: befunde/B16.md#k-036
[K-037]: befunde/B17.md#k-037
[K-038]: befunde/B17.md#k-038
[K-039]: befunde/B17.md#k-039
[K-040]: befunde/B17.md#k-040
[K-041]: befunde/B17.md#k-041
[K-042]: befunde/B17.md#k-042
[K-043]: befunde/B17.md#k-043
[K-044]: befunde/B17.md#k-044
[K-045]: befunde/B17.md#k-045
[K-046]: befunde/B17.md#k-046
[K-047]: befunde/B19.md#k-047
[K-048]: befunde/B02.md#k-048
[K-049]: befunde/B03.md#k-049
[K-050]: befunde/B03.md#k-050
[K-051]: befunde/B03.md#k-051
[K-052]: befunde/B04.md#k-052
[K-053]: befunde/B04.md#k-053
[K-054]: befunde/B05.md#k-054
[K-055]: befunde/B05.md#k-055
[K-056]: befunde/B05.md#k-056
[K-057]: befunde/B06.md#k-057
[K-058]: befunde/B06.md#k-058
[K-059]: befunde/B06.md#k-059
[K-060]: befunde/B07.md#k-060
[K-061]: befunde/B08.md#k-061
[K-062]: befunde/B08.md#k-062
[K-063]: befunde/B09.md#k-063
[K-064]: befunde/B09.md#k-064
[K-065]: befunde/B09.md#k-065
[K-066]: befunde/B09.md#k-066
[K-067]: befunde/B09.md#k-067
[K-068]: befunde/B09.md#k-068
[K-069]: befunde/B10.md#k-069
[K-070]: befunde/B11.md#k-070
[K-071]: befunde/B13.md#k-071
[K-072]: befunde/B15.md#k-072
[K-073]: befunde/B15.md#k-073
[K-074]: befunde/B15.md#k-074
[K-075]: befunde/B18.md#k-075
[K-076]: befunde/B18.md#k-076
[K-077]: befunde/B18.md#k-077
[K-078]: befunde/B18.md#k-078
[K-079]: befunde/B19.md#k-079
[K-080]: befunde/B19.md#k-080
[K-081]: befunde/B19.md#k-081
[K-082]: befunde/B19.md#k-082
[K-083]: befunde/B19.md#k-083
[K-084]: befunde/B19.md#k-084
[K-085]: befunde/B19.md#k-085
[K-086]: befunde/B04.md#k-086
[K-087]: befunde/B04.md#k-087
[K-088]: befunde/B04.md#k-088
[K-089]: befunde/B04.md#k-089
[K-090]: befunde/B05.md#k-090
[K-091]: befunde/B05.md#k-091
[K-092]: befunde/B05.md#k-092
[K-093]: befunde/B05.md#k-093
[K-094]: befunde/B06.md#k-094
[K-095]: befunde/B06.md#k-095
[K-096]: befunde/B06.md#k-096
[K-097]: befunde/B06.md#k-097
[K-098]: befunde/B06.md#k-098
[K-099]: befunde/B06.md#k-099
[K-100]: befunde/B06.md#k-100
[K-101]: befunde/B07.md#k-101
[K-102]: befunde/B07.md#k-102
[K-103]: befunde/B07.md#k-103
[K-104]: befunde/B08.md#k-104
[K-105]: befunde/B08.md#k-105
[K-106]: befunde/B08.md#k-106
[K-107]: befunde/B08.md#k-107
[K-108]: befunde/B08.md#k-108
[K-109]: befunde/B08.md#k-109
[K-110]: befunde/B08.md#k-110
[K-111]: befunde/B08.md#k-111
[K-112]: befunde/B08.md#k-112
[K-113]: befunde/B08.md#k-113
[K-114]: befunde/B08.md#k-114
[K-115]: befunde/B08.md#k-115
[K-116]: befunde/B08.md#k-116
[K-117]: befunde/B08.md#k-117
[K-118]: befunde/B09.md#k-118
[K-119]: befunde/B09.md#k-119
[K-120]: befunde/B10.md#k-120
[K-121]: befunde/B10.md#k-121
[K-122]: befunde/B10.md#k-122
[K-123]: befunde/B10.md#k-123
[K-124]: befunde/B10.md#k-124
[K-125]: befunde/B10.md#k-125
[K-126]: befunde/B10.md#k-126
[K-127]: befunde/B10.md#k-127
[K-128]: befunde/B11.md#k-128
[K-129]: befunde/B11.md#k-129
[K-130]: befunde/B11.md#k-130
[K-131]: befunde/B12.md#k-131
[K-132]: befunde/B12.md#k-132
[K-133]: befunde/B13.md#k-133
[K-134]: befunde/B14.md#k-134
[K-135]: befunde/B14.md#k-135
[K-136]: befunde/B14.md#k-136
[K-137]: befunde/B18.md#k-137
[K-138]: befunde/B19.md#k-138
[K-139]: befunde/B19.md#k-139
[K-140]: befunde/B19.md#k-140
[K-141]: befunde/B20.md#k-141
[K-142]: befunde/B20.md#k-142
[K-143]: befunde/B20.md#k-143
[K-144]: befunde/B20.md#k-144
[K-145]: befunde/B20.md#k-145
[K-146]: befunde/B20.md#k-146
[K-147]: befunde/B20.md#k-147
[K-148]: befunde/B20.md#k-148
[K-149]: befunde/B20.md#k-149
[K-150]: befunde/B20.md#k-150
[K-151]: befunde/B20.md#k-151
[K-152]: befunde/B20.md#k-152
[K-153]: befunde/B20.md#k-153
[K-154]: befunde/B20.md#k-154
[K-155]: befunde/B20.md#k-155
[K-156]: befunde/B20.md#k-156
[K-157]: befunde/B20.md#k-157
[K-158]: befunde/B09.md#k-158
[K-159]: befunde/B11.md#k-159
[K-160]: befunde/B11.md#k-160
[K-161]: befunde/B11.md#k-161
[K-162]: befunde/B14.md#k-162
[K-163]: befunde/B03.md#k-163
[K-164]: befunde/B03.md#k-164
[K-165]: befunde/B03.md#k-165
[K-166]: befunde/B05.md#k-166
[K-167]: befunde/B07.md#k-167
[K-168]: befunde/B09.md#k-168
[K-169]: befunde/B10.md#k-169
[K-170]: befunde/B10.md#k-170
[K-171]: befunde/B11.md#k-171
[K-172]: befunde/B12.md#k-172
[K-173]: befunde/B12.md#k-173
[K-174]: befunde/B13.md#k-174
[K-175]: befunde/B13.md#k-175
[K-176]: befunde/B15.md#k-176
[K-177]: befunde/B16.md#k-177
[K-178]: befunde/B16.md#k-178
[K-179]: befunde/B17.md#k-179
[K-180]: befunde/B17.md#k-180
[K-181]: befunde/B17.md#k-181
[K-182]: befunde/B17.md#k-182
[K-183]: befunde/B17.md#k-183
[K-184]: befunde/B17.md#k-184
[K-185]: befunde/B17.md#k-185
[K-186]: befunde/B17.md#k-186
[K-187]: befunde/B17.md#k-187
[K-188]: befunde/B17.md#k-188
[K-189]: befunde/B17.md#k-189
[K-190]: befunde/B03.md#k-190
[K-191]: befunde/B04.md#k-191
[K-192]: befunde/B05.md#k-192
[K-193]: befunde/B07.md#k-193
[K-194]: befunde/B07.md#k-194
[K-195]: befunde/B07.md#k-195
[K-196]: befunde/B09.md#k-196
[K-197]: befunde/B09.md#k-197
[K-198]: befunde/B09.md#k-198
[K-199]: befunde/B09.md#k-199
[K-200]: befunde/B11.md#k-200
[K-201]: befunde/B12.md#k-201
[K-202]: befunde/B12.md#k-202
[K-203]: befunde/B13.md#k-203
[K-204]: befunde/B14.md#k-204
[K-205]: befunde/B17.md#k-205
[K-206]: befunde/B18.md#k-206
[K-207]: befunde/B18.md#k-207
[K-208]: befunde/B18.md#k-208
[K-209]: befunde/B19.md#k-209
[K-210]: befunde/B19.md#k-210
[K-211]: befunde/B01.md#k-211
[K-212]: befunde/B03.md#k-212
[K-213]: befunde/B04.md#k-213
[K-214]: befunde/B05.md#k-214
[K-215]: befunde/B06.md#k-215
[K-216]: befunde/B06.md#k-216
[K-217]: befunde/B06.md#k-217
[K-218]: befunde/B07.md#k-218
[K-219]: befunde/B07.md#k-219
[K-220]: befunde/B08.md#k-220
[K-221]: befunde/B10.md#k-221
[K-222]: befunde/B10.md#k-222
[K-223]: befunde/B10.md#k-223
[K-224]: befunde/B11.md#k-224
[K-225]: befunde/B12.md#k-225
[K-226]: befunde/B12.md#k-226
[K-227]: befunde/B12.md#k-227
[K-228]: befunde/B13.md#k-228
[K-229]: befunde/B14.md#k-229
[K-230]: befunde/B16.md#k-230
[K-231]: befunde/B18.md#k-231
[K-232]: befunde/B18.md#k-232
[K-233]: befunde/B20.md#k-233
[K-234]: befunde/B20.md#k-234
[K-235]: befunde/B20.md#k-235
[K-236]: befunde/B20.md#k-236
[K-237]: befunde/B20.md#k-237
[K-238]: befunde/B20.md#k-238
[K-239]: befunde/B20.md#k-239
[K-240]: befunde/B06.md#k-240
[K-241]: befunde/B06.md#k-241
[K-242]: befunde/B07.md#k-242
[K-243]: befunde/B07.md#k-243
[K-244]: befunde/B07.md#k-244
[K-245]: befunde/B07.md#k-245
[K-246]: befunde/B11.md#k-246
[K-247]: befunde/B11.md#k-247
[K-248]: befunde/B11.md#k-248
[K-249]: befunde/B12.md#k-249
[K-250]: befunde/B20.md#k-250
[K-251]: befunde/B20.md#k-251
[K-252]: befunde/B20.md#k-252
[K-253]: befunde/B20.md#k-253
[K-254]: befunde/B20.md#k-254
[K-255]: befunde/B20.md#k-255
[K-256]: befunde/B20.md#k-256
[K-257]: befunde/B20.md#k-257
[K-258]: befunde/B20.md#k-258
[K-259]: befunde/B20.md#k-259
[K-260]: befunde/B20.md#k-260
[K-261]: befunde/B20.md#k-261
[K-262]: befunde/B20.md#k-262
[K-263]: befunde/B20.md#k-263
[K-264]: befunde/B20.md#k-264
[K-265]: befunde/B20.md#k-265
[K-266]: befunde/B20.md#k-266
[K-267]: befunde/B20.md#k-267
[K-268]: befunde/B20.md#k-268
[K-269]: befunde/B20.md#k-269
[K-270]: befunde/B20.md#k-270
[K-271]: befunde/B20.md#k-271
[K-272]: befunde/B20.md#k-272
[K-273]: befunde/B02.md#k-273
[K-274]: befunde/B03.md#k-274
[K-275]: befunde/B03.md#k-275
[K-276]: befunde/B03.md#k-276
[K-277]: befunde/B04.md#k-277
[K-278]: befunde/B05.md#k-278
[K-279]: befunde/B07.md#k-279
[K-280]: befunde/B08.md#k-280
[K-281]: befunde/B08.md#k-281
[K-282]: befunde/B08.md#k-282
[K-283]: befunde/B10.md#k-283
[K-284]: befunde/B10.md#k-284
[K-285]: befunde/B11.md#k-285
[K-286]: befunde/B12.md#k-286
[K-287]: befunde/B12.md#k-287
[K-288]: befunde/B13.md#k-288
[K-289]: befunde/B14.md#k-289
[K-290]: befunde/B15.md#k-290
[K-291]: befunde/B15.md#k-291
[K-292]: befunde/B15.md#k-292
[K-293]: befunde/B16.md#k-293
[K-294]: befunde/B01.md#k-294
[K-295]: befunde/B03.md#k-295
[K-296]: befunde/B07.md#k-296
[K-297]: befunde/B07.md#k-297
[K-298]: befunde/B10.md#k-298
[K-299]: befunde/B14.md#k-299
[K-300]: befunde/B19.md#k-300
[K-301]: befunde/B20.md#k-301
[K-302]: befunde/B20.md#k-302
[K-303]: befunde/B20.md#k-303
[K-304]: befunde/B01.md#k-304
[K-305]: befunde/B01.md#k-305
[K-306]: befunde/B03.md#k-306
[K-307]: befunde/B17.md#k-307
[K-308]: befunde/B01.md#k-308
[K-309]: befunde/B05.md#k-309
[K-310]: befunde/B01.md#k-310
[K-311]: befunde/B01.md#k-311
[K-312]: befunde/B01.md#k-312
[K-313]: befunde/B01.md#k-313
[K-314]: befunde/B01.md#k-314
[K-315]: befunde/B01.md#k-315
[K-316]: befunde/B01.md#k-316
[K-317]: befunde/B01.md#k-317
[K-318]: befunde/B01.md#k-318
[K-319]: befunde/B03.md#k-319
[K-320]: befunde/B06.md#k-320
[K-321]: befunde/B12.md#k-321
[K-322]: befunde/B13.md#k-322
[K-323]: befunde/B14.md#k-323
[K-324]: befunde/B18.md#k-324
[K-325]: befunde/B18.md#k-325
[K-326]: befunde/B19.md#k-326
