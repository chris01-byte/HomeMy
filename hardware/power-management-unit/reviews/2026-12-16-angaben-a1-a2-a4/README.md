# Angaben A1, A2 und A4 des Projektinhabers (2026-12-16)

Die drei fehlenden Angaben aus der Bestandsaufnahme vom 2026-12-06 (Abschnitt 2.2) sind eingegangen. Diese Mappe hält sie fest und rechnet sie gegen die Auslegung. An Schaltplan und Platine wurde nichts geändert; alle Freigaben bleiben `false`.

## Eingegangen

| Nr. | Angabe des Projektinhabers |
|---|---|
| A1 | 24-V-Wandler für den Lift: Eingang bis 90 V, Ausgang 24 V / 20 A. Eingangskapazität gemessen: 404 µF (1 kHz), 415,6 µF (100 Hz). Hersteller und Typ nicht genannt. |
| A2 | PC-Wandler: Eingang bis 60 V, Ausgang 12 V, 200 W. Gemessen: 4,7 nF (100 Hz), 3,46 nF (1 kHz). Hersteller und Typ nicht genannt. |
| A2 | 5-V-Wandler: Mean Well DDR-30L-5. Gemessen: 6 nF (100 Hz), 5 nF (1 kHz). |
| A4 | Akkuleitung rund 60 cm je Ader (6 mm² Silikon, Entscheidung E3). Plus und Minus können getrennt verlegt werden. |

## Bewertung

Rechnung: [`werkzeuge/angaben_rechnung.py`](werkzeuge/angaben_rechnung.py) (nur Grundrechnungen, keine neue Simulation).

### A1 Lift-Wandler

- **Einschaltrampe des Motion-Gates: in Ordnung.** Der Bus wächst von 3921 auf 4337 µF, der Ladestrom der Rampe von 3,9 auf 4,3 A. Gerechnet war bis 8621 µF (Entscheidung E2a zu GP-04).
- **Spannungsfestigkeit: in Ordnung.** 90 V gegen höchstens 46 V am Motion-Bus.
- **Abweichung von LIFT-001 und LIFT-002.** Geplant war ein Wandler mit 10 A Nennstrom und 4–5 A Nutzung. Der Schutz des Abgangs stützt sich auf die Strombegrenzung des Wandlers. Der gekaufte Wandler begrenzt erst bei 20 A. Bei leerem Akku (27,5 V) zieht er dann rund 19 A aus dem Abgang; der Stecker J8 ist für 12 A, die Leitung 1,0 mm² für rund 13 A ausgelegt. Im geplanten Betrieb (5 A am Ausgang) fließen nur rund 5 A.
- Die beiden Messwerte stimmen überein; das spricht für einen direkt am Eingang liegenden Kondensator.

### A2 PC-Wandler

- **Spannungsfestigkeit: in Ordnung.** 60 V gegen die Abschaltschwelle der eFuse von höchstens 50,6 V.
- **Leistung:** Die eFuse U3 begrenzt auf 2,98 A (2,76–3,20 A). Bei 27,5 V kommen am Ausgang des Wandlers rund 68–74 W an. Das passt zum Budget von 65 W (PC-002). Die 200 W des Wandlers sind über diesen Abgang nicht nutzbar.
- **Eingangskapazität und Anlauf: weiter offen.** Der Messwert im Nanofarad-Bereich ist nicht die wirksame Kapazität (siehe unten). Für die eFuse ist reine Kapazität bis 10 mF unkritisch; kritisch ist, ob der Wandler schon während der 18-ms-Rampe Leistung zieht (EW-03). Das wird am Prototyp beim ersten Einschalten aufgezeichnet.

### A2 5-V-Wandler Mean Well DDR-30L-5

Datenblatt DDR-30-SPEC vom 2026-03-31, lokal aus dem PDF gelesen:

| Kaufkriterium | Datenblatt | erfüllt |
|---|---|---|
| Eingang 25–43 V im Betrieb, mindestens 55 V | 18–75 V; ein ab 18 V, aus ab 17 V | ja |
| 5,0 V, mindestens 5 A dauernd | 5 V, 6 A, 30 W; Toleranz ±2 % | ja |
| eigener Kurzschluss- und Überlastschutz | Strombegrenzung bei 110–150 %, erholt sich selbst | ja |
| Anlauf deutlich unter 0,5 s | 120 ms, 85 ms bei Volllast | ja |
| galvanisch getrennt (E5, Pflicht) | 4 kV Eingang gegen Ausgang | ja |
| Lastkapazität | höchstens 3300 µF; auf der Platine 1000 µF | ja |
| Eingangsstrom unter der Grenze von U4 (1,98 A) | 1,27 A bei 27,5 V und Volllast | ja |
| **Ausgang fest, Überspannungsschutz unter 5,5 V (EW-04)** | einstellbar 4,5–5,5 V; Abschaltung erst bei 5,75–7 V | **nein** |

Der letzte Punkt ist der einzige Widerspruch. U12 verträgt höchstens 6 V. Ein Regelfehler im Wandler kann die 5-V-Leitung also über diese Grenze heben, bevor der Wandler abschaltet. Dieses Restrisiko ist in E5 bereits beschrieben und vom Projektinhaber getragen. Maßnahme ohne Änderung der Platine: Einsteller auf 5,0 V lassen und mit Lack sichern.

Die Eingangskapazität ergibt sich aus der Haltezeit (18 ms bei 48 V) zu rund 620 µF. Damit ist die Rampe an U4 bereits gerechnet (1,42–1,73 A, 18–24 ms, `../2026-12-07-vorpruefung-a3/berichte/efuse_wake.md`).

### A4 Akkuleitung

- Widerstand hin und zurück 3,6 mΩ. Bei 60 A sind das 0,21 V und 13 W.
- Induktivität der Leitung: 0,4 µH eng nebeneinander, 1,1 µH bei 10 cm Abstand, 1,35 µH bei 30 cm Abstand. Dazu kommt das Innenleben des Akkus (nicht bekannt).
- Die bisherigen Rechnungen (HS-01, Kurzschlussfälle) nahmen 2 µH an und prüften 1 bis 4 µH. Die wirkliche Leitung liegt darunter; die Rechnungen decken sie ab.
- **Plus und Minus werden eng nebeneinander verlegt** (Zusage des Projektinhabers vom 2026-12-16), nicht getrennt. Das drittelt die Induktivität der Leitung und damit den Spannungsstoß beim Abschalten unter Last.

### Zu den Messwerten im Nanofarad-Bereich

Ein LCR-Messgerät misst mit einer kleinen Wechselspannung ohne Gleichspannung. Sitzt am Eingang des Wandlers ein Schutzelement in Serie, sieht das Messgerät nur dessen Sperrschichtkapazität. Beim DDR-30L-5 ist das belegt: „REVERSE POLARITY: By internal MOSFET". Beim PC-Wandler ist dieselbe Ursache anzunehmen; 4,7 nF sind für den Eingang eines 200-W-Wandlers nicht plausibel. Eine neue Messung ist nicht nötig, weil die Kapazität allein für die eFuses unkritisch ist.

## Entscheidungen und Stand (2026-12-16)

1. **Lift-Abgang — entschieden:** Keine Sicherung. Der Projektinhaber trägt das Restrisiko (Nachtrag zu E3 in `../2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md`). Empfohlen war eine 10-A-Sicherung in der Zuleitung zum Wandler; sie lässt sich ohne Änderung der Platine nachrüsten.
2. **5-V-Wandler — entschieden:** E5 gilt weiter, der Projektinhaber trägt das Restrisiko. Einsteller auf 5,0 V lassen und mit Lack sichern. Nicht verfolgt: U12 durch einen anschlussgleichen Regler mit mindestens 7 V Eingangsfestigkeit ersetzen.
3. **PC- und Lift-Wandler ohne Typenschild:** Beide sind Wandler ohne Herstellerangabe und ohne Datenblatt. Eingangsfestigkeit, Einschaltschwelle, Anlauf und Leerlaufstrom werden deshalb vor dem Anschluss an die Platine am Labornetzteil gemessen (`../../verification-plan.md`, V3, Abschnitt „Small branches and external converters“). Bis dahin sind 60 V, 90 V, 200 W und 20 A unbelegte Angaben des Verkäufers.

## Nicht belegt

- Wirkungsgrad 0,90 der Wandler für Lift und PC ist eine Annahme.
- Anlaufverhalten und Einschaltschwelle von Lift- und PC-Wandler.
- Induktivität und Innenwiderstand des Akkus.
- Die Texte in `REV_A_ASSUMPTIONS.md` (A09), `requirements.yaml` (LIFT-001, PC-001, LOGIC-002) und die externe Stückliste sind noch nicht nachgezogen (A3-53).

## Quellen

- Mean Well DDR-30, Datenblatt: `https://www.meanwell.com/Upload/PDF/DDR-30/DDR-30-SPEC.PDF`
