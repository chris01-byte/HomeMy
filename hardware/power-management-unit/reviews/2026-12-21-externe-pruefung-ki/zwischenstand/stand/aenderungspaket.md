# Änderungspaket

Stand 23. Dezember 2026. Alle Zahlen sind gerechnet, an der Platine ist nichts gemessen. „H“ heißt hoch, „M“ mittel, „N“ niedrig. Koordinaten in Millimetern. Freigaben erteilt nur der Projektinhaber.

## Was vor der Bestellung nötig ist

**Vorgeschlagenes Gesamturteil: `bestellfaehig_nach_behebung`.** Kein Befund hat die Schwere K, und neun haben die Schwere H. Nur zwei davon ([TH216], [TH217]) verlangen neues Kupfer. Beide liegen in einem Feld von rund 26 × 41 mm, und die Änderung ist an einer Kopie der Platine ohne DRC-Fehler erprobt. Die übrigen H-Befunde lösen Stückliste ([TH080], [TH218]), Bestelltext und Bohrmaß ([TH225]), Firmware ([TH047], [TH139]) oder eine Festlegung ([TH015], [TH044]). Messleitungen, Schwellen des Hauptschalters und die übrigen Hochstromwege bleiben unverändert. Eine begrenzte Änderung mit gezielter Nachprüfung genügt deshalb. Bedingung ist, dass alle H-Befunde behoben oder vom Projektinhaber ausdrücklich angenommen sind, ebenso die mittleren Befunde mit Platinenänderung.

**Gegenargumente.** Für nicht_bestellfaehig spricht: Neun H-Befunde sind viele. Sechs Änderungen an der Platine und rund 50 geänderte Bestückungsplätze sind in der Summe fast eine neue Runde. Das Filter an der Stoppkette ist noch an keiner Kopie erprobt, und die Wirkung des Leistungsteils ist gerechnet, nicht gemessen. Der Kurzschluss auf der Platine bleibt unbeherrscht. Startet der Hauptschalter danach wirklich von selbst neu, wird auch [TH036] zu H. Dagegen spricht: Die Felder berühren sich nicht, jede Änderung ist einzeln rücknehmbar, und der Prototyp läuft zuerst am begrenzten Netzteil. Wird Stufe 2 gewählt, gilt diese Begründung nicht mehr; dann lautet das Urteil nicht_bestellfaehig bis zur erneuten Prüfung.

### Kleinstes Paket

Enthalten sind alle Punkte der Stufe H und die Punkte, die nach der Bestellung nicht mehr oder nur mit Nacharbeit gehen.

| Nr. | Was | Paket | Grund nach Abschnitt 6.2 | Befunde |
|---|---|---|---|---|
| 1 | Systembus mit Elko 220 µF und 0,15 Ω stützen | P1 | H: Ein Stopp aus hohem Strom kann den Schutzbaustein des Hauptschalters beschädigen. Die Plätze fehlen auf der Platine. | [TH216] [TH120] |
| 2 | Schutzdiode D2 breit an Minus anschließen | P1 | H: Die Schutzfunktion hängt an einer 0,2 mm schmalen Bahn. Kupfer lässt sich später nur mit einem Draht ersetzen. | [TH217] |
| 3 | R7 bis R10 = 100 Ω, R400 = 4,7 kΩ | P1 | H: Beim Trennen eines Kurzschlusses wird der Treiber des Motion-Schalters überlastet. Muss mit dem Elko zusammen kommen. | [TH218] [TH053] [TH057] |
| 4 | C21 und C26 = 1 µF, C1 = 0,47 µF | P1 | M, gehört untrennbar zum Satz mit dem Elko; sonst Nacharbeit an drei Plätzen. | [TH119] [TH024] |
| 5 | C251 = 33 nF für den schnellen Abbruch | P1 | H: Ohne das kleinere Filter kommt der Abbruch der Firmware zu spät. Die Firmware selbst folgt vor den Antrieben. | [TH047] |
| 6 | U17 = TPS3839G18DBZR | P3 | H: Zwei gesperrte Anforderungen sind verletzt, weil der Hauptschalter ohne Taster wieder einschalten kann. | [TH080] |
| 7 | Dicke 1,60 bis 1,86 mm; 18 Bohrungen auf 0,30 mm | P4 | H: Die Klemmen J1 bis J6 sind für dünnere Platinen nicht zugelassen. Die größeren Bohrungen machen die Dicke fertigbar. | [TH225] [TH240] |
| 8 | Schutzdiode D1 mit 16 Vias und breiter Plusseite | P2 | M mit Platinenänderung: Bei defekter D1 schmelzen sonst ihre Vias, bevor die Akkusicherung öffnet. | [TH197] |
| 9 | 13 Vias aus Lötflächen schieben | P2 | M mit Platinenänderung: Lot läuft ab. Eine offene Lötstelle an D415 nimmt dem Motion-Schalter unbemerkt den Schutz. | [TH229] |
| 10 | Filter vor U27 und U23, R219 = 100 nF | P2 | M mit Platinenänderung: Eine Entladung kann die Arme fallen lassen. Nachrüsten geht nur 0,20 mm neben einem gefährlichen Nachbarpin. | [TH220] |
| 11 | Einpresslöcher, Oberfläche und Kupferdicke festlegen | P4 | M: Hülse, Oberfläche und Kupfer sind nach der Fertigung endgültig. Muster und Schliff müssen mitbestellt werden. | [TH226] [TH227] [TH228] |
| 12 | Einpressrichtung der Klemmen zeichnen und drucken | P2 | M: Eingepresste Klemmen lassen sich nicht drehen; an J2 zeigt der Druck die falsche Seite. | [TH210] |
| 13 | Schablone, Lötprofil, Reinigung, Polaritätsprüfung vorschreiben | P4 | M: Fehlende Paste, Rückstände und verdrehte Teile sind später nur mit Nacharbeit zu beheben. | [TH230] [TH231] [TH208] [TH262] |
| 14 | Falsche und nicht lieferbare Teilenummern ersetzen | P3 | M: Zwei Nummern gibt es nicht, 14 weitere sind knapp. Ohne Ersatz ist die Bestückung nicht bestellbar. | [TH020] [TH232] [TH233] [TH234] |
| 15 | Bestückungswerte aus P3 in einem Durchgang ändern | P3 | M: Je Teil kostet das vorher nichts, danach Lötarbeit an rund 30 Plätzen und neue Fehlerquellen. | [TH018] [TH023] [TH108] [TH111] [TH123] [TH124] [TH145] [TH149] [TH159] [TH160] [TH174] [TH209] |
| 16 | Zwei Festlegungen ohne Platinenänderung | P8 | H: Zwei gesperrte Anforderungen sind verletzt. Zeile „15-A-Sicherung“ streichen (P8) und kurze Rückladung regeln (P7). | [TH015] [TH044] |
| 17 | Bestellung unter Auflage: keine Antriebe vor der Firmware | P6 | H: Beides ist nur durch Firmware lösbar. Der Projektinhaber nimmt die offene Zeit ausdrücklich an. | [TH047] [TH139] |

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

**Empfehlung:** Das kleinste Paket. Stufe 2 in die nächste Fassung nehmen, wenn Messwerte vorliegen. [TH216] [TH217] [TH197] [TH220] [TH229] [TH240] [TH219] [TH036] [TH224]

### 2. Darf der Hauptschalter nach einem Fehler von selbst wieder einschalten?

Nach einem kurzen Aussetzer des Akkus oder einer Überlast am Netzteil geht der Roboter heute ohne Tastendruck wieder an. Die Antriebe bleiben dabei gesperrt. Ihre eigene Vorgabe verbietet das.

- **Anderen Baustein bestücken:** Gleiche Bauform, keine Platinenänderung. Laut Händlerübersichten im Netz (abgerufen am 23. Dezember 2026, Bestandszahlen ohne Datum) führen DigiKey und Mouser mehrere Tausend Stück; am Bestelltag prüfen.
- **Nur mit Firmware begrenzen:** Wirkt beim ersten Einschalten auf einen Fehler zu spät oder gar nicht.
- **Vorgabe ändern:** Der Roboter darf dann ohne Bedienung wieder angehen.

**Empfehlung:** Anderen Baustein bestücken und am Muster nachweisen, auch mit gedrücktem Taster. [TH080]

### 3. Darf kurz Strom in den Akku zurückfließen?

Nach hoher Last kann für 0,04 bis 0,2 Sekunden Strom in den Akku fließen. Für den Akku ist das unbedeutend, Ihre Vorgabe erlaubt aber gar keine Rückladung.

- **Kurze Rückladung zulassen:** Höchstens 3 Amperesekunden je Vorgang; die Firmware meldet längere Rückströme.
- **Vorgabe unverändert lassen:** Dann ist eine andere Schaltung nötig, und die Bestellung wartet.

**Empfehlung:** Zulassen, mit der Grenze von 3 Amperesekunden, und am Prototyp messen. [TH044] [TH039] [TH272]

### 4. Darf bestellt werden, obwohl zwei schwere Mängel erst durch Firmware enden?

Die Freigabe auf einen Kurzschluss und ein dauernd eingeschalteter Bremswiderstand sind erst mit neuer Firmware beherrscht.

- **Bestellen mit Auflage:** Kein Antrieb und keine Bremswiderstände am Akku, bis beide Punkte nachgewiesen sind.
- **Erst Firmware fertigstellen:** Sicherer Ablauf, aber der Nachweis braucht am Ende doch die Platine.

**Empfehlung:** Bestellen mit Auflage und die Auflage schriftlich festhalten. [TH047] [TH139]

### 5. Welche Risiken nehmen Sie für den Prototyp an?

Ein Kurzschluss direkt auf der Platine oder an der Akkuleitung kann Schutzbausteine zerstören. Einschalten auf einen Kurzschluss kann den Hauptschalter zerstören. Auch einige mittlere Punkte bleiben im Kupfer unverändert.

- **Annehmen, mit Regeln:** Leitung schützen, Klemmen abdecken, nach einem Kurzschluss erst messen. Die Platine gilt danach als beschädigt.
- **Nicht annehmen:** Neue Layoutrunde mit Stufe 2 und 3; der Kurzschluss an J1 und J2 bleibt auch dann offen.

**Empfehlung:** Annehmen. Für den Prototyp genügen Abdeckung, Regeln und eine Ersatzplatine. [TH017] [TH034] [TH035] [TH036] [TH019] [TH021] [TH107] [TH219] [TH065]

### 6. Welche Oberfläche und welcher Fertiger?

Der Hersteller der Klemmen empfiehlt Zinn statt Gold. Nicht jeder Fertiger bietet das an.

- **Zinn bei einem Fertiger, der alles zusagt:** Passt zu den Klemmen; die Platine muss zügig verarbeitet werden.
- **Gold behalten:** Größere Auswahl; vorher ist ein Einpressversuch Pflicht.

**Empfehlung:** Zinn. Gold nur, wenn kein Fertiger zusagt, und dann mit Einpressversuch. [TH226] [TH225] [TH227] [TH238]

### 7. Bleibt die Sicherung im Kabel der Bremswiderstände?

Die externe Stückliste nennt eine 15-A-Sicherung. Ihre Vorgabe erlaubt nur die Akkusicherung. Löst sie aus, fehlt die Bremse, und niemand merkt es.

- **Streichen:** Die Vorgabe bleibt gültig. Das Kabel wird kurz, dick und hitzefest.
- **Behalten:** Zwei Vorgaben sind zu ändern, und die Bremse ist vor jeder Versuchsreihe nachzumessen.

**Empfehlung:** Streichen. [TH015] [TH147] [TH140]

### 8. Wie wird der Akku angeschlossen und im Notfall getrennt?

Der Stopp-Taster hat nur einen Weg. Außerdem werden die Akkukabel öfter gelöst, als bei der Entscheidung gegen einen Verpolschutz angenommen. Zwei Messungen am Akku brauchen Ihre Zustimmung.

- **Trennschalter, verpolsicherer Stecker und passende Sicherung am Akku:** Ein zweiter, unabhängiger Weg; dazu kommen Kosten und Platz.
- **Nur mit Stopp-Taster und Arbeitsregeln:** Ein einzelner Fehler kann den Stopp aufheben, ein Vertauschen die Platine zerstören.

**Empfehlung:** Trennschalter, Stecker und Sicherung vorsehen; Messungen mit eigener Sicherung und höchstens 10 A zulassen. [TH105] [TH106] [TH206] [TH066] [TH135]

### 9. Bekommen Ladeleitung und Abgänge eigene Sicherungen?

Mittlere Fehlerströme in Arm-, Fahr- und Liftkabeln schaltet während einer Bewegung nichts ab. Die Ladeleitung ist ungeschützt. Ihre Vorgabe verbietet weitere Sicherungen.

- **Sicherungen im Kabelbaum zulassen:** Drei Vorgaben sind zu ändern; die Platine bleibt gleich.
- **Vorgabe neu bestätigen:** Betrieb nur unter ständiger Aufsicht mit erreichbarem Trennschalter.

**Empfehlung:** Ladeleitung sofort sichern; Abgänge spätestens vor dem Betrieb ohne ständige Aufsicht. [TH014] [TH196] [TH202]

### 10. Sofort anhalten oder erst die Arme ablegen?

Bei ausgefallenen Messwerten, leerem Akku oder zu hoher Temperatur sperrt die Firmware heute sofort. Die Arme fallen dann.

- **Erst ablegen:** Die Arme fallen nicht; der Roboter läuft höchstens 10 Sekunden länger.
- **Sofort sperren:** Einfach, aber die Arme fallen auch bei harmlosen Ausfällen.

**Empfehlung:** Erst ablegen. Kurzschluss, Not-Halt und Überstrom sperren weiter sofort. [TH277] [TH162] [TH163] [TH166] [TH070]

### 11. Ab welcher Akkuspannung kehrt der Roboter um?

Die heutigen Stufen kommen bei Last zu spät. Höhere Stufen kosten etwas Laufzeit. Zugleich sollen engere Grenzen für Einstellungen gelten, die Sie früher weiter bestätigt haben.

- **35,0 / 34,5 / 33,0 V, Start ab 33,5 V, engere Grenzen:** Frühere Rückkehr, seltener fallende Arme.
- **Heutige Werte behalten:** Mehr Laufzeit; bei schwachem Akku fallen die Arme.

**Empfehlung:** Die höheren Stufen und engeren Grenzen; nach der Messung am Akku endgültig festlegen. [TH062] [TH063] [TH075] [TH072] [TH292] [TH293] [TH297]

### 12. Wer darf nach einem Stopp durch eine Person wieder freigeben?

Heute kann Software einen Halt sofort aufheben. Auch der einzige Bedienknopf hält die Arme nicht an.

- **Nur eine Person:** Der Halt bleibt, bis jemand ihn aufhebt. Ein zweiter Druck hält die Arme in ihrer Stellung.
- **Software darf weiter freigeben:** Bequemer, aber gefährlich, wenn noch jemand im Arbeitsraum ist.

**Empfehlung:** Nur eine Person; Wiederholungen ab dem zweiten gleichen Fehler ebenso. [TH096] [TH081] [TH082] [TH097] [TH098]

Kleinere Festlegungen gelten ohne Rückfrage, bis der Projektinhaber etwas anderes sagt: Prototyp nur in trockenen Innenräumen, Laden nur ausgeschaltet und unter Aufsicht, höchstens 40 °C Luft an der Platine.

## Pakete

Jeder Befund steht in genau einem Paket. Bedingte Empfehlungen („wird das Layout geöffnet“) gelten nur für die Felder aus P1 und P2; alles andere am Kupfer gehört zu P10.

### P1 Leistungsteil

Stufe 1 gehört in diese Bestellung und nur als Ganzes: Der Elko ohne die 100 Ω belastet U2 stärker als heute. Stufe 2 braucht eine neue Layoutrunde und kommt in der nächsten Fassung. Rücknahme: Elko nicht einlöten, alte Werte bestücken.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Stufe 1: Systembus stützen | Elko (99,5|103,95) und (94,5|103,95); Widerstand (100,15|93,45) | 220 µF/100 V mit 0,15 Ω/1 W in Reihe; zusammen 0,12 bis 0,30 Ω; Elko von Hand nach T2 | [TH216] [TH120] | Stopp aus 110 A gerechnet: Akkueingang nie negativ, eFuse-Eingang höchstens 60 V. Messen mit Lastwiderständen |
| Stufe 1: D2 breit an Minus | In2, x 100–116, y 76–92 mm | eigene BATT_N-Fläche, Mindestbreite 0,5 mm; dünne In1-Bahn und drei Vias löschen | [TH217] | D2 Pin 2 gegen J2 höchstens 3 mΩ |
| Stufe 1: Motion-Gate entlasten | R7 bis R10; R400 | 100 Ω statt 10 Ω; 4,7 kΩ statt 1 kΩ; D415 bleibt | [TH218] [TH053] [TH057] | SRC von U2 über −20 V beim Kurzschlussversuch mit begrenzter Energie |
| Stufe 1: Eingänge der eFuses und U1 stützen | C21, C26; C1 | 1 µF/100 V X7S; 0,47 µF/100 V X7R (nie 1 µF ohne Vorwiderstand) | [TH119] [TH024] | Kurzschluss an J9: Eingang unter 60 V |
| Kurzschluss direkt an der Klemme | J3 bis J6, J8 | jetzt: Isolierkappen vor jedem Einschalten. Stufe 2: Filter 2 × 4,7 Ω und 2 × 100 nF C0G an U2 | [TH219] | Flanke an TP8 unter 50 V/µs ab 0,3 m Kabel |
| Stufe 2: Versorgung und Pins von U1 | VS von U1; C4 | 100 Ω, Schottkydiode, 1 µF; C4 = 22 nF erst nach Versuch an der Prüfplatine, sonst 1 nF lassen | [TH035] [TH036] | Prüfplatine: Anlauf 28 bis 42 V, kein Schwingen |
| Stufe 2: 10-V-Regler U30 | Eingang U30, C300, D64 | Reihendiode 1N4148WS, 4,7 µF, D64 entfällt; bis dahin nach jedem Kurzschluss messen | [TH019] | TP27 gegen J14.2: 9,97 V ± 0,3 V |
| Risiko Akkuleitung und Start auf Kurzschluss | J1, J2; Q1 bis Q3 | Leitung mechanisch schützen; heutiger Typ, PSMN1R0-100ASE nur bei Lieferbarkeit | [TH017] [TH034] | Entscheidung 5 |
| Offene Bauteileigenschaften | D1, D2, U1 bis U4 | Haltespannung PTVS1 an losen Teilen messen; Fragen an TI und Bourns | [TH224] | Haltespannung bei 42,5 V reicht zum Löschen |

### P2 Übrige Layoutänderungen

Jede Änderung liegt in einem eigenen Feld und lässt sich einzeln zurücknehmen. Alles andere am Kupfer bleibt gleich.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Schutzdiode D1 verstärken | F.Cu x 25–31,2, y 68,4–76 und x 23–30,5, y 61–67,8 mm; LOGIC_GND auf In1 aussparen | 16 statt 4 Vias 0,8/0,4 mm; Plusseite 8,4 mm breit | [TH197] | Kopie erprobt, DRC ohne Fehler; Vias zählen |
| Vias aus Lötflächen schieben | D415, R408, U10.24, U56.4, J16.3 und acht weitere | 13 Vias, mindestens 0,20 mm neben die Lötfläche; zwölf Nachbarn mitprüfen | [TH229] | Prüfung „Bohrung in Pastenöffnung“ meldet nur U3 und U4 |
| Löschwege gegen Störungen filtern | U27 Pin 6, U23 Pin 7, U27 Pin 8 | je 1 kΩ und 2,2 nF C0G; 33 kΩ an U27.6; 100 nF an U27.8; R219 = 100 nF | [TH220] | Not-Halt-Probe; Entladung bis 4 kV vor Versuchen mit Armen |
| Bohrungen vergrößern | 18 Vias in den Masseflächen U10 und U30 | 0,20 auf 0,30 mm; an U30 Pad 0,60 mm | [TH240] | Bohrliste ohne 0,20 mm |
| Klemmen eindeutig drucken | J1 bis J6; Pfeil an J2 auf y ≈ 118,5 mm | Strich an der Schraubseite, dazu bemaßte Montagezeichnung | [TH210] | Zeichnung gegen Platine geprüft |
| Übrigen Druck in einem Zug ändern | J3 bis J24, Messpunkte, C6, R29, Titel | Funktion, Spannung, Polung; „J22 STOPP 3,3 V“; „HomeMy PMU Rev A3“; Striche 0,15 mm | [TH235] [TH246] [TH247] | Druckbild gegen Netzliste gelesen |
| Kleine Fertigungspunkte | J22.1; D1, D2; fünf Messpunkte; 17 Lötflächen | nur mitnehmen, wenn sie in den geöffneten Feldern liegen; sonst Hinweis an den Bestücker | [TH242] [TH243] | Rückfrage des Fertigers beantwortet |
| Masse nach dem Füllen nachweisen | alle Kupferinseln der Leistungsnetze | Liste mit Viazahl; BATT_N in eigener Prüfgruppe | [TH192] | Liste liegt dem Bestellpaket bei |

### P3 Stückliste und Bestückung

Alle Werte in einem Durchgang ändern: Schaltplan, Stückliste und Bestückungsdaten zusammen. Rücknahme je Zeile über den alten Wert.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Selbsttätiges Wiedereinschalten verhindern | U17 | TPS3839G18DBZR statt TPS3839K33DBZR; Aufdruck PZAI | [TH080] | Unterbrechungen 2 bis 50 ms, Überlast 3 bis 6 Ω: nie von selbst ein |
| Fehlereingang mit Reserve | R215 | 10 kΩ statt 47 kΩ; Firmware mit zwei Abtastungen | [TH182] | IO35: mindestens 0,3 V Reserve |
| Not-Halt-Rücklesung und Prellen | R402; C243 | 10 kΩ statt 1 kΩ; 2,2 µF statt 100 nF | [TH108] [TH111] | Stopp 1,5 bis 4,0 ms nach dem Öffnen |
| eFuses anpassen | R41, R47, R51, R57; R46, R56; R40 | 137 kΩ; 100 kΩ; 5,36 kΩ | [TH123] [TH124] | Einbruch 36 auf 22 V für 50 ms ohne Abschalten |
| Hochohmige Knoten und Akkumessung | R417, R29; Kondensator auf R29; R225; Keramik | 22 kΩ; 10 nF C0G; 15 kΩ mit Firmwarefaktor 1,015; weiche Anschlüsse, zuerst C408 bis C410 | [TH209] [TH046] [TH018] | R29.1 gegen BATT_N rund 13 kΩ |
| Analogeingänge | R252, R256; R260, R261, R324, R404; R414; Teiler | 6,98 kΩ; 47 kΩ; 22 kΩ; Teiler 0,1 %; Firmware im selben Schritt | [TH159] [TH160] [TH023] | 300 Kaltstarts; Busfehler höchstens ±0,9 V |
| Bremschopper | C305; R329; D416 | 2,2 nF C0G; 10 kΩ; BAV199LT1G | [TH149] [TH154] [TH145] | T5: eine Ausschaltung je Zyklus, Abschaltung bis 84,4 °C |
| CAN und Dienststecker | D40; C245, R245; R226, R227; J23 | nicht bestücken; 4,7 nF/1 kV, 1 MΩ/400 V; 2,2 kΩ und 100 kHz; J23 leer | [TH174] [TH222] [TH184] [TH183] | CAN 1 Mbit/s ohne Fehler |
| Nicht lieferbare und falsche Nummern | C245, D64, C3, C10, R325, U51 und weitere | Ersatz je Zeile mit Hersteller; C10 nur 15-mm-Typ; C3 zuerst sichern | [TH020] [TH029] [TH232] [TH233] [TH234] | alle Nummern am Bestelltag abgefragt |
| Fühler und Regler | TH20, TH21; U12; U21 | NCU18XH103F60RB; U12 und U21 unverändert, nach Fehlstart 6 s warten | [TH173] [TH134] [TH093] | Fühlervergleich unter 15 K |

### P4 Fertigerangaben und Bestelltext

Nach dem Auftrag nicht mehr änderbar. Vorher schriftlich zusagen lassen.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Dicke | Bestelltext, Lagenaufbau | 1,60 bis 1,86 mm zwischen den äußeren Kupferflächen, ohne Lack | [TH225] | Messwerte an den Ecken und neben J1 bis J6 |
| Oberfläche | Bestelltext, Jobdatei | chemisch Zinn, mindestens 1 µm; sonst Entscheidung 6 | [TH226] | Einpressversuch am Muster |
| Einpresslöcher und Kupfer | 48 Löcher; Außen- und Innenlagen; Vias | Hülse 38 bis 50 µm, Ziel 45 µm; außen fertig 70 µm, innen 25 µm; 0,30 und 0,40 mm sind Bohrer | [TH227] [TH228] | Lochprotokoll, Schliff, Musterplatine desselben Loses |
| Pastenschablone | U1; U3, U4, U2, U11; übrige | 0,10 mm; 0,125 mm; 0,15 mm; Fenster nicht zusammenfassen | [TH230] [TH032] | U1 röntgen |
| Bestückerangaben | Lot, Flussmittel, Prüfung | SAC305, Harzflussmittel, IPC-A-610 Klasse 2, optische Prüfung, reinigen, kein Ultraschall | [TH231] [TH208] | Sauberkeitsnachweis, Fotos der ersten Platine |
| Lage und Aufdruck gepolter Teile | 98 Teile, D1 und D2 namentlich; Q1 bis Q10, U17, U26 | Drehsinn, Soll-Lage, Aufdrucktabelle | [TH027] [TH236] [TH262] | Polaritätsprüfung vom Bestücker bestätigt |
| Prüfungen an der Leerplatte | alle Netze; Akku gegen Logikmasse | elektrischer Test, 100 V Isolation, IPC-6012 Klasse 2, NT1 bis NT10 als gewollt nennen | [TH148] [TH191] [TH239] | Prüfberichte liegen bei |
| Machbarkeit klären | Laminat, Lack, Rand, größte Maße | Tg 125 bis 135 °C; Lack höchstens 0,05 mm aufweiten; 280 × 260 mm; Rand ab 5 mm | [TH238] [TH241] [TH245] | schriftliche Zusage zweier Fertiger |
| Bestellpaket stimmig machen | Skripte, Manifest, Textbausteine | Lochzahl, Dicke und Prüfsummen aus der Platine erzeugen | [TH004] [TH244] [TH248] | Zeile für Zeile gegen die Fertigungsdaten gelesen |

### P5 Firmware vor dem ersten Einschalten

Gilt, bevor die PMU mit ESP32 am Hauptpfad läuft. Rücknahme über die vorige Firmware, aber nie mit anderen Widerstandswerten mischen.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Sicherer Start | app_main() | IO11 bis IO13 zuerst low; Freigabe erst nach zwei Lebenszeichen und 250 ms; hängende Aufgabe startet neu | [TH078] [TH278] [TH279] | Absichtlicher Absturz, TP21 und TP34 mitschreiben |
| Messwerte an die neue Bestückung anpassen | ADC | Fühler und IO5 mit 2,5 dB, Busse 6 dB, Teiler 31,65; Bruch am Rohwert 4095 | [TH161] [TH162] [TH168] | Zweipunktabgleich bei 5 und 12 A |
| Ausfall einer Messung beherrschen | INA228, Systembus | gegenseitig prüfen, Fehler neu lesen, höchstens 50 ms halten; INA-Ausfall ist kein Schalterdefekt | [TH163] [TH291] [TH294] | Leitungen im Hosttest trennen |
| Hauptschalter prüfen | ESP_MAIN_HOLD | 100 ms: über 20 mA; 2 s: über 20 mA oder Bus über 15 V und Abfall unter 1 V/s | [TH042] [TH092] | mit Elko und 5 V an J11 kein Fehlalarm |
| Akkustufen und Startsperre | Parameter | 35,0 / 34,5 / 33,0 V; Start gesperrt unter 33,5 V, nach Entscheidung 11 | [TH062] [TH063] | Start bei 30,5 bis 33,7 V erproben |
| Grenzen und Regeln der Parameter | Parametertabelle | ein Schritt vor der ersten Einrichtung: i_stop 50 A, ov_stop 44,2 bis 45,0 V, uv_shutdown − 5 · R ≥ 30,7 V, arms_park_max 9 s | [TH072] [TH292] [TH293] [TH297] [TH298] [TH299] [TH300] | Startwerte gültig, falsche Eingaben abgelehnt |
| Regeltakt schützen | Flash, CAN | 25 ms Pause je Sektor, höchstens acht Rahmen je Durchlauf; Startverzögerung 3 s | [TH301] [TH302] [TH303] | größte Lücke unter 100 ms |
| Taster und Fehlstart | J20, LED | LED vor der Suche im Flash; Linux erst nach 120 s als fehlend werten | [TH090] | Tastendruck während des Hochfahrens |

### P6 Firmware vor den Antrieben

Ohne diese Punkte wird kein Antrieb angeschlossen. Dazu gehören die Verträge mit der Robotersoftware.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Freigabe auf Kurzschluss abbrechen (H) | Motion-Strom, C251 = 33 nF | alle 0,2 ms prüfen, über 15 A sofort sperren, keine Wiederfreigabe ohne Quittung | [TH047] [TH052] | Hochlauf unter 12,5 A; Kurzschluss mit kleiner Energie |
| Bremschopper überwachen (H) | INA228, J15 | Stromprobe über 5 A sperrt; Warnung 65 bis 70 °C, Stopp 75 °C; ungültiger Fühler sperrt nur vor der Freigabe | [TH139] [TH076] [TH143] [TH144] [TH153] | T5 mit Dauerlast aus begrenzter Quelle |
| Q41 auslöten | Q41 Pads 3 und 2 | 0 Ω, erst nach Nachweis des Stopps an J15 | [TH138] | Fühlerbruch im Energieimpuls: Bus bleibt bei 43 V |
| Teilkurzschluss, Rückstrom, Mittelwert | Akkustrom | Differenz über 13 A (nach Abgleich 10 A) stoppt geplant; gesperrt über 8 A öffnet; unter −0,5 A melden; Mittel über 50 A stoppt | [TH038] [TH039] [TH070] [TH190] | Fälle als Hosttest und mit Lastwiderstand |
| Schalter überwachen | Q1 bis Q10, Motion-Bus | 6 V Abstand für 20 ms sperrt; 1 V Abfall in 5 s; bei Defekt nach höchstens 1 s öffnen; Defekt dauerhaft speichern | [TH040] [TH050] [TH103] [TH290] [TH322] | überbrückter Schalter ohne Antriebe |
| Ursachen festhalten, Not-Halt vergleichen | IO35 bis IO38, IO42, IO47 | Flanken per Interrupt; Latch muss nach jedem Stopp fallen | [TH048] [TH112] | Not-Halt-Probe |
| Regeln für die neue Freigabe | CAN-Vertrag | Bus unter 12 V, oder Antriebe aus und Bus fällt seit 3 s; mindestens 5 s; ab zweitem gleichem Ereignis Person | [TH049] [TH098] [TH323] | eine gemeinsame Liste im Vertrag |
| Halt durch eine Person | Service-Seite, Sperrbit 15 | nur eine Person hebt auf; Stopp immer möglich; veraltete Anzeige kennzeichnen | [TH096] [TH097] [TH099] [TH100] | Ablauf ohne Anmeldung und ohne Netz |
| Taster und LED | J20, J18 | Warnung ab 1 s; zweiter Druck hält die Stellung; eigenes Bild für scharfe Antriebe, Leerlauffrist 5 min | [TH081] [TH082] [TH313] | Entscheidung 12 |
| Geordnet statt fallend stoppen | app.c | Stufe 3, 80 °C, Leerlauf und fehlender Ladestromsensor nur mit geplantem Stopp; auf Stillstand warten | [TH277] [TH289] [TH166] | Arme liegen vor dem Sperren |
| Strom, Moment und Haltekraft | Bewegungsvertrag | 45 A Spitze, 35 A dauernd, J8 10 A; RS00 3,6 Nm, RS02 6 Nm dauernd; Rückspeisung höchstens 8,6 A; ohne Chopper sofort flache Rampen | [TH064] [TH067] [TH068] [TH152] | Arm gegen Anschlag höchstens 25 A |
| Ausfall von Leitungen und Diensten | RS485, CAN, Linux-Dienst | 0,3 s ohne Antwort stoppt; CAN_TIMEOUT 0,2 bis 0,5 s; ein Melder; getrennte Verbindungen | [TH101] [TH114] [TH175] [TH281] [TH282] [TH283] [TH315] | Stecker aufgebockt abziehen |
| Bitten, Zustände und Neustart | Verträge Linux und PMU | Ausführender, Frist, Antwort je Bitte; „Antriebe aus“ gilt für alle 16; nach jedem Stopp neu einrichten | [TH084] [TH284] [TH285] [TH286] [TH287] [TH288] | 20-mal herunterfahren |
| Protokoll der Gelenke | RS00, RS02 | privates Protokoll, V_MIN = −33, V_MAX = +33 rad/s; ohne Einlernlauf 14 000 mAh setzen | [TH118] [TH178] [TH261] | Skalierung ohne Strom prüfen |
| Vertrag über Sicherheit | Unterlage | Kraft, Geschwindigkeit, Arbeitsraum mit Zahlen | [TH002] | vor Versuchen mit Personen in Reichweite |

### P7 Prüfstand, Messungen und Kontrolle

Kein Schritt ändert die Platine. Eine anwesende Person gibt jede Stufe frei.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Vor dem ersten Einschalten stromlos messen | T0-Liste | 87 Netzpaare, 40 Sollwerte neu gerechnet; Systembus rund 30 kΩ, NT9 und NT10 unter 0,1 Ω, U2.13 und U1.15 höchstens 0,1 Ω | [TH051] [TH113] [TH141] [TH189] [TH215] | Protokoll vollständig |
| Netzteile und Reihenfolge | T0, Taster, T2, Stufe B | Polung messen; 20 mA, 0,1 A, 1 A; T2 erst ohne, dann mit Elko; J11 ab 3,4 V hochfahren | [TH180] [TH263] [TH264] | TP14 3,25 bis 3,35 V |
| Sicher messen | TP3 bis TP8, C29, TP9 | angelötete Drähte mit 10 kΩ; Differenztastköpfe; USB-Isolator; nie an C9 | [TH265] [TH266] [TH267] [TH268] [TH269] | Abbauliste geführt |
| Schutzstufen einzeln nachweisen | U1, U2, U5, D1, AON_3V3 | Sollfenster; D1 48 bis 53 V bei 10 mA; AON_3V3 3,18 bis 3,51 V | [TH037] [TH041] [TH054] [TH088] [TH089] [TH271] | jede Stufe löst einzeln aus |
| Schwellen und Kurzschlusszeit messen | U1, U2, C6 | Hauptschalter 59 bis 105 A nicht zugesichert; U2 2,7 bis 5 µs | [TH045] [TH061] [TH065] [TH074] | Werte je Platine im Protokoll |
| Not-Halt und Watchdog in Hardware | J22, TP21 | Latch fällt binnen 1 s; TP21 höchstens 10 µs nach U61 Pin 4 | [TH270] | vor jeder Versuchsreihe |
| Bremschopper mit Bank nachweisen | T5 | 43 V und 46 V; Energietafel mit 4,1 Ω: 500 J in höchstens 1,10 s; 10-V-Schiene bei 15 V Bus messen | [TH025] [TH137] [TH142] [TH150] [TH157] | Schwellen 42,7 bis 43,3 V und 45,7 bis 46,3 V |
| Akku und Wandler ausmessen | Akkuschleife, PC- und 5-V-Wandler | PC-Wandler: Last erst nach 150 ms oder höchstens 470 µF und 5 W; 51 V Eingang | [TH125] [TH132] [TH135] | vor dem jeweiligen Anschluss |
| Stecken und Ausschalten | J3 bis J12; Motion-Bus | nur ausgeschaltet stecken; 5 Minuten warten, unter 5 V messen; R332 und R415 unverändert | [TH060] [TH126] | Aufkleber angebracht |
| Wärme und Verbindungen | J1, RSH1, RSH2, Q7 | bei 10 A höchstens 1,5 und 3 mV; eingebaut 20 bis 50 A; Fall 57 bis 64 A | [TH056] [TH198] [TH199] [TH201] [TH205] | Abbruch bei 110 °C |
| Nach Fehlern prüfen | U3, U4, D1, Taster | TP6 gegen TP11 und TP12 über 1 Ω; 12 s langer Druck; Platine mit defekter D1 ersetzen | [TH086] [TH127] [TH133] [TH167] | Eintrag im Wartungsplan |
| Rückspeisung und Alterung messen | INA228, TP6 | höchstens 3 As je Vorgang; Sperrtest mit 0,5 A; Widerstand und Kapazität jährlich | [TH044] [TH075] [TH272] | Integral des negativen Akkustroms |
| Anleitung berichtigen | Prüfstand-Anleitung | erwartete Meldungen, Abbauliste, ausführbare Schritte | [TH273] [TH275] [TH276] | Probelauf ohne Akku |

### P8 Kabel, Stecker, externe Teile und Mechanik

Unabhängig von der Platinenbestellung; der Einkauf kann später folgen.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Bankkabel (H) | J12, Bremswiderstände | ohne 15-A-Sicherung; 2,5 mm², höchstens 0,6 m, hitzefest, Kabelschuhe M6 | [TH015] [TH147] | Bankstecker 4,1 Ω |
| Fühler der Bank | J14, J15 | einzeln isoliert, geklemmt, getrennt von der Bankleitung | [TH140] [TH146] | Schleife höchstens 5 Ω bei überbrücktem Kopf |
| Akkusicherung, Trennschalter, Akkustecker | am Akku | BF1 58 V/60 A bei mindestens 21 mΩ; Schalter mindestens 60 V/60 A unter Last; verpolsicher | [TH066] [TH106] [TH206] | Datenblatt sagt das Trennvermögen zu |
| Not-Halt mit zweitem Weg | J22, J20 | Taster IP65, Goldkontakte, höchstens 400 Ω; J22 als Schraubklemme; Adern getrennt | [TH021] [TH079] [TH105] [TH109] [TH110] | Not-Halt-Probe |
| Leitungen trennen | Akku, Laden, Taster, Sensor, CAN | eigene Hülle, doppelte Isolierung; CAN-Masse an den Armen offen; Lademinus getrennt | [TH022] [TH069] [TH104] [TH188] [TH223] | über 5 kΩ zwischen den Plusleitungen |
| Leitungsschutz der Abgänge | J3, J5, J7, J8 | Arme 30 A, Fahrantrieb 10 bis 15 A, Lift 10 A, nach Entscheidung 9 | [TH196] | Lift-Strom vorher gemessen |
| Laden | Ladeanschluss, J24, Station | Sperrdiode 100 V und 5-A-Sicherung; Sensor ab 60 V; zweite Abschaltung 42,6 V; nur ausgeschaltet; unter 45 °C | [TH014] [TH073] [TH158] [TH164] [TH165] [TH172] | Service-Seite zeigt rund +2 A |
| Wandler und LED-Leiste | J8 bis J11, J18 | 330 µF am PC-Wandler; Diode bei Rückstrom ab 8 A; Kurzschließer oder getrennte Wandler; Begrenzer 1,2 bis 1,38 A | [TH121] [TH122] [TH128] [TH129] [TH136] | Rückstromprobe mit 6 V |
| Stecker unverwechselbar | J7 bis J15; J16, J17, J24 | Kodierteile, Beschriftung; J11 zuletzt lösen; Leitung AWG 26 | [TH031] [TH130] [TH131] | 22 von 25 Verwechslungen gesperrt |
| CAN und RS485 | Abschlüsse, Kennungen | je 120 Ω an den Enden; Kennungsplan für 16 Antriebe | [TH176] [TH185] [TH186] | rund 60 Ω zwischen den Adern |
| Klemmen und Kabelschuhe | J1 bis J6 | M5 8.8 mit Spannscheibe, 2,2 N·m und Gegenhalten; Arme mit 90°-Kabelschuhen | [TH249] [TH250] [TH251] | nach 24 h nachziehen |
| Einpressen, Handlöten, Kleben | J1 bis J6; C3, C10, C312, C313, D63 | höchstens 2,0 kN; vorwärmen; Isolierscheiben 0,5 bis 1 mm; erst messen, dann kleben | [TH204] [TH207] [TH237] [TH256] | Kraftkurve, Sichtprüfung |
| Träger und Gestell | zehn Abstandshalter M3 × 15 mm | Kunststoff; Stütze (268|252); Löcher 3,4 mm; Gestellbezug an höchstens einer Stelle | [TH194] [TH252] [TH253] [TH255] | Gestell gegen alle Plusklemmen offen |
| Abdeckung und Kühlung | Klemmen, Gehäuse | Kappen 125 °C; Abdeckung durchbrochen ab 43 mm, geschlossen ab 62 mm; 35 m³/h, höchstens 40 °C Luft | [TH200] [TH254] | Fühler neben TH21 |
| Zugentlastung, bewegte Leitungen, Handlösung | J7 bis J18, Lift | vor der Platine abfangen; schleppkettentauglich; Lift ohne Werkzeug lösbar | [TH102] [TH257] [TH258] | Befreien einmal geübt |

### P9 Unterlagen

Ohne Einfluss auf die Bestellung, außer den Angaben, die schon in P4 stehen.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Entscheidungen und Rangfolge | ENTSCHEIDUNGEN.md, requirements.yaml | Entscheidungen vor alte Unterlagen stellen; PCB-002 ohne Kupferschiene; Stopp bei 45 V und 50 A ist sofort | [TH005] [TH007] [TH011] | keine Stelle widerspricht der Entscheidung |
| Platine richtig beschreiben | Änderungsliste, POWER_STAGE.md, WAKE_IO.md, Stromlaufplan | R400 = 4,7 kΩ; U17 = TPS3839G18DBZR; eFuse-Überspannung 49,4 V | [TH006] [TH008] [TH009] [TH010] [TH030] [TH033] [TH195] | Abgleich mit der Netzliste |
| Sollwerte und Schutzbild | Prüfkonzept, FIRMWARE_ANFORDERUNGEN | Motion-Zeit 0,11 bis 0,21 s; eFuses ein ab 22,4 V; Haupt-Überspannung 43,2 bis 47,1 V | [TH001] [TH012] [TH077] [TH151] | Rechenliste mit Stand |
| Bedienung, Lagerung, Laden | Anleitung | 3 s nach Anstecken, 6 s nach Fehlstart, 12 s hart aus; Laderegel; Rechner einrichten | [TH003] [TH013] [TH085] [TH087] [TH091] [TH095] [TH318] | Probelesen am Gerät |
| Verträge berichtigen | CAN-Vertrag, Prüfschritt B16 | Ablegen in STOPPING_PLANNED erlauben; Rangfolge; 100 Hz; ungenutzte Einträge streichen | [TH187] [TH274] [TH316] [TH325] | Vertragstests |
| Prüfwerkzeuge und Zeichnung | Netzklassen, a3_engstellen.py, a3_lochbild.py | alle Netze prüfen; Lochbild in mm; Geltung von PCB-003 | [TH203] [TH259] [TH260] | Lauf wiederholbar |

### P10 Nächste Fassung

Für die nächste Platine und spätere Firmware. Nichts davon hält die Bestellung auf.

| Schritt | Ort | Wert | Befunde | Nachweis |
|---|---|---|---|---|
| Not-Halt und Freigabe robuster | U27 bis U61, J22 | Rücklesen vor U61, zweiter Weg, Ableitwiderstände 22 und 33 kΩ, doppelte Vias | [TH059] [TH094] [TH107] [TH115] [TH116] [TH117] [TH214] | neue Prüfung der ganzen Kette |
| Leistungswege und Kühlung | MOTION_BUS_P, U3, U4, D63, BATT_SENSED_P | Randschiene 6 mm; je fünf Vias; R200 an den Leitungsanfang | [TH016] [TH026] [TH155] [TH156] [TH193] [TH202] | Wärmerechnung neu |
| Abstände und Lötflächen | Regeldatei; RSH1, RSH2 | Flächen 0,50 mm, Bahnen 0,30 mm; Prototyp nur trocken innen betreiben | [TH028] [TH211] [TH212] [TH213] | DRC mit neuen Regeln |
| Einzelbauteile | U2, U5, Hauptschalter, CAN, ESP32 | doppelte Fußpunktwiderstände, leere Vorladeplätze, Schutzdioden im Leitungsweg, Filter am ESP32 | [TH043] [TH055] [TH058] [TH171] [TH177] [TH181] [TH221] | Prüfplatine TPS48110Q1EVM |
| Firmware: Protokoll und Meldungen | Ereignisse, Service-Seite | Ursache, Prüfwert und Wiederholsperre je Eintrag; Teil und Handlung nennen | [TH295] [TH304] [TH305] [TH306] [TH307] [TH308] [TH320] [TH321] | Hosttests |
| Firmware: Update, Zeit, Linux-Dienst | OTA, bridge.py | Rücknahme melden, Neustart einmal senden, monotone Zeit; bis dahin alle drei Wochen neu starten | [TH280] [TH309] [TH310] [TH311] [TH314] [TH326] | Update dreimal wiederholen |
| Firmware: Akku, Laden, Ausschalten, LED | Ladezustand, J24, J18 | Bitte zur Station speichern; Laden nur im Zustand „Laden“ zählen; je Zustand ein eigenes Bild | [TH071] [TH083] [TH169] [TH170] [TH179] [TH296] [TH312] [TH317] [TH319] [TH324] | Tageslauf ohne falsche Meldung |

## Aufgelöste Widersprüche

| Befunde | Worin | Lösung |
|---|---|---|
| [TH216] [TH120] [TH263] | Beim ersten Einschalten sollte einmal der Widerstand, einmal der Elko fehlen. | Der Widerstand kommt ab Werk. Der Elko wird nach bestandener Stufe T2 von Hand eingelötet; vorher kein Antrieb. |
| [TH024] [TH036] [TH216] | C1 mit 1 µF, 0,47 µF oder 0,1 µF. | Jetzt 0,47 µF. 1 µF nur mit Vorwiderstand in der nächsten Fassung. |
| [TH019] [TH232] | Eingang von U30: Vorwiderstand 47 Ω oder Reihendiode; D64 ersetzen oder weglassen. | Nächste Fassung: Reihendiode, denn der Vorwiderstand hält die Grenze von 0,3 V nicht ein. In dieser Bestellung bleibt U30 unverändert, D64 als Ersatztyp. |
| [TH046] [TH209] | Kondensator an MAIN_EN 1 oder 10 nF; R29 und R417 mit 100 oder 22 kΩ. | 10 nF und 22 kΩ. Der Quellwiderstand sinkt von 52 auf 13 kΩ, das Abschalten verzögert sich um höchstens rund 0,2 ms. |
| [TH080] [TH009] [TH027] [TH234] | U17: neuer Typ gegen alten Typ, alten Aufdruck und alten Ersatz. | Überall TPS3839G18DBZR, Aufdruck PZAI. Der alte Typ ist kein Ersatz. |
| [TH034] [TH234] | Q1 bis Q3 stärker bestücken, aber nicht lieferbar. | Die Bestellung wartet nicht; heutiger Typ mit angenommenem Restrisiko. |
| [TH042] [TH092] [TH120] [TH215] | Elko hält den Systembus länger; die Prüfung „über 15 V heißt defekt“ gäbe ohne Wandler Fehlalarm. | Nachgerechnet: 7 bis 9 s über 15 V. Neues Merkmal: kein Abfall um 1 V je Sekunde. Im Aus-Zustand nach 60 s unter 1 V. |
| [TH123] [TH077] [TH080] [TH215] [TH236] [TH263] | Neue Teiler verschieben Sollwerte. | Systembus gegen Minus rund 30 statt 33,5 kΩ; eFuses sicher ein ab 22,4 statt 27,1 V. |
| [TH124] [TH264] [TH271] | Mit R40 = 5,36 kΩ passen die Prüffenster nicht mehr. | U3: 3,1 bis 3,6 A dauernd, rund 6,2 bis 7,2 A kurz; Prüfquelle über 7,5 A. |
| [TH121] [TH125] | PC-Kabel: 220, 330 oder 470 µF. | 330 µF Zusatz, zusammen 220 bis 470 µF. Keine Kondensatoren an R44 und R54, Eingangsprobe bleibt bei 51 V. |
| [TH225] [TH240] | Bohrungen sofort oder erst beim nächsten Layout vergrößern. | Sofort, sonst ist die verlangte Dicke nicht sicher fertigbar. |
| [TH197] [TH167] | Messleitungen unter D1 mitverlegen oder nicht. | Nicht verlegen. Sie gehören zum Überstromschutz und müssten neu geprüft werden. |
| [TH138] [TH139] | Q41 vor der Bestellung weglassen, aber erst nach neuer Firmware zulässig. | Q41 wird bestückt und erst nach dem Nachweis des Stopps an J15 ausgelötet. |
| [TH060] [TH218] | Platz R415 für Widerstand oder Diode. | Bleibt leer; R332 bleibt 22 kΩ. |
| [TH015] [TH147] | Bankleitung 1,5 oder 2,5 mm². | 2,5 mm², höchstens 0,6 m, mit und ohne Sicherung. |
| [TH254] [TH200] | Geschlossene Abdeckung ab 43 mm gegen Wärmeabfuhr. | Durchbrochen ab 43 mm, geschlossen erst ab 62 mm. |
| [TH235] [TH111] [TH117] | Aufdruck „NOT-HALT“ oder „Stopp-Eingang“. | „STOPP 3,3 V“ auf Platine, Kabel und Anleitung. |
| [TH130] [TH162] [TH139] | Sperrt ein fehlender Fühler an J15? | Ja, aber nur vor der Freigabe; im Betrieb geplanter Stopp. Unter rund 7 °C kann ein gesunder Fühler als fehlend gelten; die Meldung muss das sagen. |
| [TH038] [TH163] [TH190] [TH267] | Akkustrom minus Motion-Strom: 13, 12 oder 10 A; Stopp oder Hauptschalter öffnen. | 13 A, nach Abgleich 10 A: geplanter Stopp. Danach gesperrt über 8 A für 1 s: Hauptschalter öffnen. |
| [TH072] [TH293] | Quellwiderstand fest 160 mΩ oder nach Regel. | Regel: Stufe 3 minus 5 A mal Widerstand mindestens 30,7 V; Höchstwert 300 mΩ. Bei 33,0 V erlaubt die Regel bis 460 mΩ, also gilt der Höchstwert. |
| [TH062] [TH063] [TH075] | Stufe 3 bei 32,6 oder 33,0 V, Startsperre 32,0 oder 33,5 V. | 33,0 V und 33,5 V. |
| [TH062] [TH098] | Quittung ab dem zweiten oder dritten Ereignis. | Ab dem zweiten gleichen Ereignis in 10 Minuten, für alle Ursachen. |
| [TH297] [TH285] | Mindestzeit 8 s für das Ablegen ohne Reserve. | Linux höchstens 8 s, PMU mindestens 9 s, Startwert 10 s. |
| [TH064] [TH202] [TH199] | J8 mit 10 oder 12 A; Akkustrom 45 oder 35 A. | J8 dauernd 10 A, J7 12 A. 45 A nur als Spitze, 35 A dauernd bis zur Messung. |
| [TH066] [TH135] | Schaltvermögen der Akkusicherung 2000 oder 2500 A. | 2000 A genügen, wenn der Akku mindestens 21 mΩ hat (42 V geteilt durch 2000 A); sonst 2500 A. |
| [TH104] [TH290] | Hauptschalter sofort öffnen oder erst die Antriebe abschalten. | Sofort anzeigen und abschalten lassen; öffnen, sobald gemeldet, spätestens nach 1 s. |
| [TH049] [TH290] | Bedingung für die neue Freigabe. | Bus unter 12 V, oder Antriebe aus und Bus fällt seit 3 s. |
| [TH042] [TH086] [TH091] | Taster 10 oder 12 s halten. | 12 s, denn ein gutes Gerät braucht bis zu 10,6 s. |
| [TH135] [TH224] | Messungen als Bedingung der Bestellung. | Stufe 1 ist für 0,56 bis 2,22 µH gerechnet und hängt nicht davon ab. Nur die Haltespannung der Schutzdiode vorher an losen Teilen messen. |
| [TH063] [TH087] [TH120] [TH122] [TH295] | Offene Datenblatt- und Messfragen (Einschaltschwelle, Kurzschlusszeit, Rückstrom, Fehlermeldung). | Kein Wert dieser Bestellung hängt davon ab: Die Grenzen halten in beiden Lesarten, oder eine Messschwelle entscheidet (Diode ab 8 A). Gemessen wird am Muster. |
