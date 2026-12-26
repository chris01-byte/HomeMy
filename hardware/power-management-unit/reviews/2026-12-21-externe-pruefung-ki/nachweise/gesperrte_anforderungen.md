# Gesperrte Anforderungen (LOCKED) gegen alle Themen

Stand 2026-12-22. Grundlage: Prüfkonzept 1.2, 6.2 und 7, `requirements.yaml` (27 Anforderungen mit LOCKED), `anforderungen_stand.csv`, `bewertungsliste.md` (326 Themen), Volltexte in `endfassung/` für die Themen mit Bezug. Pfade ohne Zusatz liegen in `hardware/power-management-unit/`.

## Ergebnis

Von 27 gesperrten Anforderungen sind nach der Regel unten **vier verletzt**: BAT-003, TOP-005, MAIN-001 und SW-003. Dahinter stehen drei Themen, deren Schwere damit auf **H** steigt:

| Thema | bisher | nach der Regel | verletzt | was die Verletzung beendet |
|---|---|---|---|---|
| [K-007] | M | H | TOP-005 | 15-A-Sicherung aus der externen Stückliste streichen, oder der Projektinhaber ändert TOP-005 (und CHOP-001) |
| [K-001] | N | H | BAT-003 | Der Projektinhaber lässt eine kurze Rückladung ausdrücklich zu (Vorschlag in K-001: 3 As je Vorgang); danach wieder N |
| [K-002] | M | H | MAIN-001, SW-003 | U17 vor der Bestellung der Bestückung auf TPS3839G18DBZR ändern und den Selbststart am Muster ausschließen |

**K-017 bleibt M mit Vorbehalt:** Startet U1 nach einem Kurzschluss am Systembus wirklich von selbst neu, ist MAIN-001 auch dadurch verletzt, und K-017 wird H. Heute ist das nur ein Verdacht.

Die Regel betrifft nur H. Ob ein Thema aus einem anderen Grund K oder H ist, entscheidet sie nicht. Nach dieser Matrix braucht keine der drei Heraufstufungen ein neues Layout.

## Regel: Wann ist eine gesperrte Anforderung „verletzt“?

**Wortlaut.** 6.2 nennt unter H: „Schutzfunktion unzuverlässig oder nur in Toleranzfällen wirksam; gesperrte Anforderung (LOCKED) verletzt; …“. Unter M steht: „Toleranz- oder Fehlerfall nicht abgedeckt“, unter I: „Widerspruch in Unterlagen“. `requirements.yaml` erklärt LOCKED als `implement_as_written`. Maßstab ist also der geschriebene Text, und verletzt wird er durch die Ausführung.

| Fall | verletzt? | Begründung |
|---|---|---|
| **1. Fehlerfreier Betrieb** | **ja**, wenn Platine, Stückliste (auch die externe), Bestelltext oder Firmware im Auslieferungsstand vom Text abweichen | 6.2 nennt bei H keine Mindestfolge. Ein kleiner Schaden hebt die Verletzung deshalb nicht auf; er gehört in die Begründung und in die Entscheidung des Projektinhabers. |
| **2. Ungünstige Toleranz** | **nein**, wenn nur die Toleranzecke abweicht; **ja**, wenn die Anforderung selbst eine Grenze nennt (`minimum_…`, `maximum_…`) | „Toleranzfall nicht abgedeckt“ steht wörtlich bei M. Eine geschriebene Unter- oder Obergrenze gilt dagegen für jedes Exemplar. |
| **3a. Nach einem Einzelfehler, allgemein** | **nein** | „Fehlerfall nicht abgedeckt“ steht wörtlich bei M. Sonst wäre jede Anforderung durch irgendeinen Bauteilfehler verletzt. |
| **3b. Die Anforderung regelt selbst einen Fehler- oder Ausfallfall** (MAIN-001 `fault_retry`, MOT-001 `hard_fault_retry`, SW-003 `automatic_restart_after_fault`, CTRL-005 `open_or_unpowered_state`) | **ja**, wenn die sonst gesunde PMU in genau diesem Fall anders handelt | Der genannte Fehler ist hier die Betriebsbedingung der Anforderung. Erst ein **zweiter**, davon unabhängiger Fehler fällt unter 3a. |
| **4. Nur in einer Unterlage** | **nein**, wenn eine beschreibende Unterlage falsch ist (Matrix, Anleitung, Übersicht); **ja**, wenn die Unterlage festlegt, was gebaut oder bestellt wird | „Widerspruch in Unterlagen“ steht bei I. Stücklisten und Bestelltext sind aber die Ausführung selbst, solange es kein Gerät gibt. Eine offene Festlegung (noch kein Teil gewählt) ist keine Verletzung, sondern ein fehlender Nachweis. |
| **5. Durch eine Entscheidung des Projektinhabers überholt** | **nein**, wenn die Entscheidung den Punkt ausdrücklich trifft, auch ohne die Kennung zu nennen | Die Folge von H lautet „beheben oder vom Projektinhaber ausdrücklich annehmen“; das Annehmen ist dann schon geschehen. Es bleibt ein Hinweis (I), den Text nachzuführen. Ein bloßer Verweis auf eine nicht auffindbare Entscheidung genügt nicht. |

Ergänzend:

- **Verdacht:** Ist die Abweichung nur ein Verdacht, gilt die Anforderung nicht als verletzt; der Vorbehalt wird genannt.
- **Anforderung eingehalten, Folge unerwünscht:** Entsteht ein Risiko gerade dadurch, dass die Anforderung befolgt wird (TOP-004, TOP-005, MOT-005, LIFT-002), ist sie nicht verletzt.
- **M „lösbar durch Bestückung, Firmware …“** hebt H nicht auf: Der Eintrag bei M beschreibt den Weg der Behebung, der Eintrag bei H gilt ohne diese Einschränkung.

**Ermessen:** Eindeutig sind die Fälle 1, 3a und 5. Anders auslegen ließen sich 3b (betrifft K-002), der zweite Teil von 4 (betrifft K-007) und das Fehlen einer Bagatellgrenze in 1 (betrifft K-001).

## Matrix

„Fehlerfrei“ = eingehalten im fehlerfreien Betrieb. Themen der Stufen H und M sind **fett**. Aufgeführt sind Themen, die den Inhalt der Anforderung berühren, nicht jedes Thema am selben Bauteil.

| Kennung | Kurzfassung | Fehlerfrei | Betroffene Themen | Verletzt nach 6.2 | Grund |
|---|---|---|---|---|---|
| BAT-001 | Li-Ion 10s7p, 36 V, höchstens 42 V, BMS trennt bei 27,5 V, 17,5 Ah | ja | **K-095**, **K-057**, **K-160**, K-059, K-241 | nein | Die Platine ist für 27,5 bis 42 V ausgelegt; die Akkudaten selbst sind ohne den Akku nicht prüfbar. |
| BAT-002 | höchstens 50 A dauernd; 150 A für 1 bis 3 s ist kein Betriebsziel | teilweise | **K-096**, **K-097**, **K-134**, **K-135**, K-100, K-215, K-229 | nein | Die Firmware stoppt im Auslieferungsstand über 50 A nach 2 s; höhere Werte bis 56 A setzt nur eine Person, und das hat der Projektinhaber zugelassen. |
| BAT-003 | keine Rückspeisung in den Akku; getrennte Lade- und Entladeanschlüsse | nein | **K-087**, **K-058**, K-001, K-209 | **ja** | Bei 8,6 A Rückspeisung spricht die schnelle Sperre von U1 typisch nicht an; nach hoher Last fließen rechnerisch 38 bis 186 ms lang Ströme in den Akku, und keine Entscheidung lässt das zu (K-001). |
| TOP-001 | Pluspfad: 60-A-Sicherung, Shunt 0,5 mΩ, LM74930 Rücken an Rücken, Systembus | ja | **K-048**, **K-010**, **K-057**, **K-031**, **K-072**, **K-003** | nein | Reihenfolge und Bauteile stimmen; die Akkusicherung ist vorgesehen, ihr Typ ist offen. |
| TOP-002 | Systembus-Abgänge: PC-eFuse, 5-V-eFuse, Motion-Gate | ja | **K-086**, **K-022**, **K-023**, **K-119**, **K-024**, **K-004** | nein | Genau diese drei Lastabgänge liegen am Systembus; die Themen betreffen ihre Festigkeit, nicht die Topologie. |
| TOP-003 | Motion-Bus: zwei Arme, Fahrantrieb, Lift-Wandler, unabhängiger analoger Chopper | ja | **K-012**, **K-098**, **K-120**, **K-123**, **K-124**, K-289 | nein | Alle fünf Abgänge sind vorhanden, und der Chopper arbeitet ohne Firmware; er fällt nur nach einem Bauteilfehler aus. |
| TOP-004 | keine Vorladung bestückt; Einschaltstrom messen | ja | **K-015**, **K-008**, **K-064**, **K-080**, K-277 | nein | Es gibt keinen Vorladezweig, und die Messung ist als T2 vorgesehen; die Themen sind Folgen der eingehaltenen Anforderung. |
| TOP-005 | keine Schmelzsicherung in Abgängen; einzige ist die 60-A-Akkusicherung | nein | **K-048**, **K-007**, **K-122**, **K-134** | **ja** | Die externe Stückliste sieht eine 15-A-Sicherung im Bankkabel an J12 vor; der genannte Beschluss „CH-04“ ist nicht festgehalten, E3 bestätigt TOP-005 ausdrücklich (K-007). |
| TOP-006 | Leistung sternförmig, CAN linear, kein Hochstrom über Logikmasse | ja | **K-133**, **K-071**, **K-078**, K-203 | nein | Die Masseführung ist richtig gezeichnet; ein Hochstrom über Logikmasse oder CAN-Masse entsteht erst durch einen Montage- oder Verbindungsfehler. |
| MON-001 | INA228, Plusseite nach der Hauptsicherung, 3,3 V | ja | **K-010**, **K-130**, **K-003**, **K-154** | nein | Baustein, Lage und Versorgung stimmen; die Themen betreffen Beschädigung und Auswertung. |
| MAIN-001 | LM74930, Rücken an Rücken, 3 MOSFETs je Bank, 100 V, Rückstromsperre, neuer Versuch nach Fehler nur mit dem Taster | teilweise | **K-017**, **K-087**, **K-002**, K-001, K-194 | **ja** | Nach kurzem Aussetzer des Akkus oder Überlast am vorgeschriebenen Prüfnetzteil schaltet der Hauptschalter der gesunden PMU ohne Taster wieder ein (K-002). |
| MOT-001 | TPS48110, Rücken an Rücken, 2 MOSFETs je Bank, 100 V, Grundzustand aus, nach Hardwarefehler nur ausdrücklicher Reset | ja | **K-008**, **K-090**, **K-092**, **K-054**, **K-093**, **K-106**, **K-116** | nein | Nur eine Flanke des ESP32 setzt die Freigabe wieder; das selbsttätige Wiedereinschalten in K-092 braucht einen Kontaktfehler auf der Platine. |
| MOT-005 | je Arm keine eFuse, kein MOSFET, kein Shunt | ja | **K-134** | nein | J3 bis J6 sind passiv; der fehlende Leitungsschutz ist die Folge der eingehaltenen Anforderung und mit E3 angenommen. |
| SW-003 | keine selbsttätige Bewegung nach Neustart, kein selbsttätiger Wiederanlauf nach Fehler | teilweise | **K-017**, **K-092**, **K-002**, **K-105**, **K-106**, **K-142**, K-194 | **ja** | Die Versorgung läuft nach einem Fehler von selbst wieder an (K-002); die Antriebe bleiben dabei gesperrt, der erste Teil ist eingehalten. |
| PC-001 | TPS26631, externer Wandler 8 bis 55 V auf 12 V, kein eigener Stromsensor | ja | **K-119**, **K-025**, **K-063**, **K-066**, K-313 | nein | Schaltung wie geschrieben; Eingangsbereich und 12 V des Wandlers ohne Typenschild sind noch zu messen. |
| PC-002 | 65 W Budget, durchgesetzt über Linux und BIOS | teilweise | **K-025**, K-219 | nein | Die 65 W brauchen 2,36 A bei 27,5 V, U3 lässt mindestens 2,77 A zu; die Einstellung am Rechner ist noch nicht nachgewiesen. |
| LOGIC-001 | TPS26631, externer Wandler 5,0 V, mindestens 5 A, keine Software-Strombegrenzung nötig | ja | **K-024**, **K-065**, K-196, K-168, K-199 | nein | Der Wandler liefert 6 A, und U4 lässt den nötigen Eingangsstrom zu; K-065 betrifft die fehlende Begrenzung an der LED-Leiste. |
| LIFT-001 | externer Wandler 20 bis 60 V auf 24 V, 10 A laut Etikett, 4 bis 5 A dauernd | teilweise | **K-066**, **K-134**, K-313, K-289 | nein | Gekauft ist ein Wandler mit 20 A; der Projektinhaber hat das am 2026-12-16 entschieden und in der Anforderung selbst vermerkt. |
| LIFT-002 | keine eFuse im Lift-Zweig; Schutz durch Wandler und Motion-Gate | ja | **K-066**, **K-134** | nein | Der Zweig ist wie geschrieben ausgeführt; dass der 20-A-Wandler J8 und die Leitung nicht schützt, hat der Projektinhaber angenommen (Nachtrag zu E3). |
| CTRL-002 | im Aus-Zustand nur BMS, LM74930 und Weckschaltung versorgt | ja | **K-048**, **K-011**, **K-049**, **K-060**, K-273, K-056 | nein | ESP32, LED, PC und 5-V-Wandler hängen hinter dem Hauptschalter; K-060 braucht einen Schluss oder eine offene Lötstelle. |
| CTRL-004 | keine eingebaute Anzeige; LED-Streifen; HDMI zur Entwicklung | ja | **K-065**, K-263 | nein | Der LED-Anschluss ist vorhanden, eine Anzeige nicht; K-263 betrifft die Aussage der Farben. |
| CTRL-005 | Hardware-Eingang sperrt die Antriebe; offen oder stromlos: aus; kein Hauptschalter für Kunden | ja | **K-014**, **K-112**, **K-113**, **K-019**, **K-020**, **K-114**, **K-115**, **K-021**, **K-116**, **K-139**, K-282 | nein | Die offene oder stromlose Schleife sperrt die Antriebe; die Themen setzen einen Schluss, einen Bauteilfehler oder ein fremdes Kabel voraus. |
| COM-001 | klassisches CAN, 1 Mbit/s, 12 Gelenke und PMU, 100 Hz, Buslast höchstens 50 % | ja | **K-030**, **K-131**, K-225, K-249, K-321 | nein | Bitrate und Transceiver stimmen; die Buslast ist als Messziel geschrieben und am Roboter noch zu messen. |
| COM-002 | CAN linear, 120 Ω, genau zwei Abschlüsse, isolierter USB-CAN-Adapter | teilweise | **K-132**, **K-133** | nein | Die Platine ist linear und als mittlerer Teilnehmer richtig unbestückt; offen ist, welche Teile die zwei Abschlüsse tragen, falsch ist nur die Prüfstand-Anleitung. |
| COM-004 | kein RS485 auf der Platine; je ein isolierter Adapter für Fahrantrieb und Lift | ja | **K-109**, K-226 | nein | Die Stückliste der Platine enthält keinen RS485-Baustein; K-109 betrifft das Verhalten der Antriebe. |
| PCB-002 | breite Außenflächen, dichte Viafelder, berechnete Kupferschiene; keine gewöhnliche Bahn für 45 bis 60 A | teilweise | **K-135**, K-312, K-313, K-314, K-229, K-289 | nein | Die Schienen fehlen, weil der Projektinhaber sie mit E1 gestrichen hat; der Text von PCB-002 ist nachzuführen (K-314 bleibt I). |
| PCB-003 | Klemmen mindestens 70 A; Akku 6 mm², Arme 4 mm²; kein XT-Stecker im Endprodukt | ja | **K-006**, **K-037**, **K-038**, **K-075**, **K-076**, **K-137**, K-325 | nein | Klemmen (160 A) und Querschnitte sind richtig gewählt; K-006 bis K-038 lassen eine schlechte Fertigung zu, belegen aber keine Tragfähigkeit unter 70 A. |

## Prüfung an der Primärquelle

### Zeilen mit „ja“

- **BAT-003 / K-001.** Text: `regenerative_current_into_battery_allowed: false`; der Architekturbeschluss vom 2026-09-10 (Abschnitt Regeneration) verlangt es ausdrücklich für den „normal operation“, und ENTSCHEIDUNGEN.md, Z. 57, bestätigt: „Der Akku ist nicht für Rückspeisung freigegeben.“ Netzliste: U1 misst zwischen Pin 2 (A, MAIN_COMMON) und Pin 24 (C, SYS_BUS_P), also nur über Q4 bis Q6. Datenblatt LM74930-Q1, Kennwerte: schnelle Sperre bei −5/−10,5/−16 mV, Regelsenke 5 µA (kleinster Wert) und 13,5 µA (typisch). Eigene Nachrechnung mit 0,78 mΩ je MOSFET und 0,13 mΩ Kupfer: 8,6 A ergeben 3,4 mV bei 25 °C und 4,7 mV bei 100 °C. Nur mit größtem Widerstand, heißen MOSFETs und kleinster Schwelle (5,7 gegen 5 mV) spricht die schnelle Sperre an. Danach entlädt nur die Regelsenke die Gates: typisch 38 ms und 0,3 As, ungünstig 180 ms und 1,5 As (K-001 nennt 44 und 186 ms).
  Einschränkung: gerechnet, nicht gemessen, und nur nach vorher hoher Last; bei kleiner Last sind es wenige Millisekunden. Der Schaden für den Akku ist unbedeutend. „Verletzt“ folgt allein aus dem Wortlaut ohne Mengen- oder Zeitgrenze.
- **TOP-005 / K-007.** `A3_EXTERNE_STUECKLISTE.csv`, Z. 3: `EXT_RBANK_SICHERUNG, 1, „Träge Sicherung 15 A mit Halter im Bankkabel“, nicht ausgewählt, offen, CH-04`. „Offen“ heißt dort nur, dass der Typ fehlt: Die Akkusicherung `EXT_FUSE` trägt denselben Stand. „CH-04“ steht sonst nur im Arbeitsprotokoll (Z. 380), nicht in ENTSCHEIDUNGEN.md. E3 (2026-12-06): „TOP-005, MOT-005 und LIFT-002 bleiben unverändert und gesperrt.“ Die Platine selbst hält TOP-005 ein; ihre Stückliste enthält keine Schmelzsicherung.
- **MAIN-001 und SW-003 / K-002.** Netzliste: U16 (Pin 1) und U17 (Pin 3) hängen an derselben Schiene AON_3V3. Datenblätter: U17 meldet Unterspannung bei 2,857 bis 2,974 V und gibt nach 120 bis 350 ms wieder frei; U16 verliert seinen Zustand erst bei 2,2 bis 2,5 V. Dazwischen bleibt „ein“ gespeichert. AON_RESET_N führt nur auf U18, U19, U25 und U63: U25 nimmt die Freigabe weg und gibt sie danach selbst zurück; das Fehler-Latch U23 wird nicht gesetzt, weil U63 die Erfassung im selben Moment sperrt. Die Prüfstand-Anleitung schreibt für Stufe B 36,0 V/1,0 A am Akkueingang und 5 V an J11 vor, also genau den Aufbau, in dem die Simulation (`rechnungen/U03_ueberlast.txt`) bei 3 bis 10 Ω alle rund 0,2 s einen neuen Einschaltversuch zeigt.
  Einschränkung: Die Schaltungslogik ist belegt, das Wiedereinschalten ist simuliert, nicht gemessen. Am Akku braucht es einen Aussetzer von etwa 10 bis 25 ms bei ausgeschaltetem Rechner oder im Startfenster. Die Antriebe bleiben gesperrt.

### Zeilen mit „nein“ trotz Thema der Stufe M oder H

| Kennung | An der Primärquelle geprüft |
|---|---|
| BAT-001 | Akkudaten in `requirements.yaml` und Beschluss 2026-09-10, Z. 244, gleich. K-095, K-057 und K-160 betreffen Anlaufspannung, Sicherungstyp und Ladetemperatur, nicht die gesperrten Werte. |
| BAT-002 | `pmu-parameters.yaml`: `i_stop_ma` Start 50000, höchstens 56000, Verzögerung 2000 ms; `monitor.c` Z. 65 vergleicht den Akkustrom damit. Ändern im Betrieb hat der Projektinhaber am 2026-12-18 zugelassen. |
| TOP-001 | Netzliste: J1 – RSH1 – BATT_SENSED_P – Q1 bis Q3 – MAIN_COMMON – Q4 bis Q6 – SYS_BUS_P. `EXT_FUSE` 60 A steht in der externen Stückliste. K-003: Am Akkueingang liegt nur C1, an MAIN_COMMON kein Kondensator; das ist eine Schwäche des Pfads, keine andere Topologie. |
| TOP-002 | Netzliste SYS_BUS_P: Lastabgänge nur U3, U4 und RSH2; sonst Stützkondensatoren, die Dioden D2 und D404, Teiler, Steuerleitungen von U2 und ein Messpunkt. K-004: Masse von D2 bestätigt (In1, 0,2 mm breit, 31,4 + 1,4 mm). |
| TOP-003 | Netzliste MOTION_BUS_P: J3, J5, J7, J8, J12 und die Versorgung der Chopper-Steuerung U30. K-098, K-120, K-123 und K-124 sind Fehlerfälle dieser Steuerung (Fall 3a). |
| TOP-004 | Netzliste ohne Vorladezweig. K-008: R34 = 180 kΩ und C400 = 47 nF bestimmen die Gate-Rampe; sie ist keine Vorladung und widerspricht dem Text nicht. |
| TOP-006 | Netzliste: CAN_GND nur an J16.3, J17.3 und R419 (100 Ω). Platine: bei H9 beginnt CHOP_DRAIN 3,2 mm neben der Lochmitte, unten liegt LOGIC_GND. Für K-078 muss eine Metallscheibe den Lötstopplack durchdrücken, für K-133 muss sich ein Arm-Minus lösen. |
| MON-001 | Netzliste: U11.6 an V3V3, INA_VBUS über R225 (10 Ω) an BATT_SENSED_P. K-003 und K-010 beschreiben, wie U11 Schaden nimmt, nicht eine falsche Ausführung. |
| MOT-001 | Netzliste: Takt von U27 nur ESP_MOTION_RESET, Löschen über MOTION_CLEAR_N; MOTION_GATE_EN mit R39 und R237 auf low. K-092: `motion.c` prüft im Zustand ENABLED den Busspannungswert nicht, das Wiedereinschalten braucht aber den Kontaktfehler (Fall 3a). K-106: Der neue Versuch ist ein ausdrücklicher Befehl. |
| MOT-005, LIFT-002 | Netzliste: zwischen MOTION_BUS_P und J3, J5, J7, J8 liegt kein Bauteil. K-134 und K-066 folgen aus der eingehaltenen Anforderung; E3 mit Nachtrag vom 2026-12-16 nimmt das Risiko an. |
| SW-003, übrige Themen | K-142 am Code bestätigt: `main.c` startet den CAN-Empfang vor `pmu_app_init()`, und `app.c` (Z. 104) prüft vor dem ersten Regelschritt gegen leere Sperrgründe. Es ist aber ein gesendeter Befehl, kein selbsttätiger Anlauf. K-105 hängt an einer Software, die nicht vorlag. |
| PC-001, PC-002 | Netzliste: U3 = TPS26631, R40 = 6,04 kΩ, MODE und IMON offen, kein Shunt. 65 W/27,5 V = 2,36 A liegt unter der kleinsten Grenze von 2,77 A. |
| LOGIC-001 | Netzliste: U4 = TPS26631; J18.1 liegt direkt an V5V (K-065 bestätigt). Externe Stückliste: DDR-30L-5. |
| LIFT-001 | `requirements.yaml`, Kommentar vom 2026-12-16 unter LIFT-001: gekauft 24 V/20 A, „values below stay as planned“. |
| CTRL-002 | Netzliste BATT_SENSED_P: nur U1 mit Teilern, C1, C2, R200 (Weckschaltung), R225 (U11) und TP2; U3 und U4 hängen am Systembus. K-011 (C242) und K-049 sind Fehlerfälle. |
| CTRL-004 | Netzliste: J18 vorhanden; keine Anzeige in der Stückliste. |
| CTRL-005 | Netzliste: R238 (1,5 kΩ) zieht MOTION_PERMIT_RAW nach LOGIC_GND, U61 führt über U50 auf den Löscheingang von U27. K-114: Schluss zwischen den Adern ist weder „offen“ noch „stromlos“. |
| COM-001 | `can.c`: `TWAI_TIMING_CONFIG_1MBITS`. K-030 und K-131 betreffen Überspannung und Leitungsbruch. |
| COM-002 | Netzliste: R243, R244 und C244 nicht bestückt. Prüfstand-Anleitung, Abschnitt 1: „die PMU schließt das andere Ende fest ab“ ist falsch, aber nur eine Anleitung (Fall 4). |
| COM-004 | Stückliste der Platine ohne RS485-Baustein. |
| PCB-002 | ENTSCHEIDUNGEN.md, E1: „Alle Kupferschienen BB1–BB7 … entfallen“; Prüfkonzept, Abschnitt 7, führt den Punkt als entschieden. |
| PCB-003 | Stückliste: Würth 7461103; externe Stückliste: 6 mm² und Kabelschuhe für 4 mm². K-006 bestätigt: Der Bestelltext nennt nur „finished thickness 1.6 mm“ ohne Mindestmaß. K-006 bleibt aus eigenem Grund H (Fertigung), nicht wegen PCB-003. |

## Hinweise für Bewertung und Bericht

- **Empfehlungen, die selbst gegen eine gesperrte Anforderung stoßen:** Die Schmelzsicherung im Ladekabel (K-048), die Feinsicherung in der Fühlerleitung (K-122) und die Sicherungen in den Abgängen (K-134) brauchen eine Änderung von TOP-005, bei K-134 auch von MOT-005 und LIFT-002. Die Volltexte sagen das; die Kurzfassung von K-048 in der Bewertungsliste nicht.
- **Passende Fragen an den Projektinhaber:** (1) Entfällt die 15-A-Sicherung an J12? (2) Welche kurze Rückladung ist in BAT-003 zulässig? (3) Soll PCB-002 um die Entscheidung E1 berichtigt werden?
- **Grenzen:** Nicht jede Einzelangabe der Themen ist hier neu nachgerechnet, nur die Aussage, an der „verletzt“ hängt. Angaben zu Akku, Wandlern, Kabelbaum und Rechner lassen sich mit dem Prüfpaket nicht belegen.

[K-001]: ../befunde/B04.md#k-001
[K-002]: ../befunde/B07.md#k-002
[K-007]: ../befunde/B02.md#k-007
