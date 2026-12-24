# Betriebsanleitung HomeMy, Prototyp mit PMU Rev A3 (Entwurf als Prüfwerkzeug)

> **Kein freigegebenes Dokument.** Dieser Entwurf entstand in der Prüfung X04, um Lücken zu finden. Die Platine wurde nie gebaut, die Firmware lief nie auf der Platine [GES 7; FWR]. Jede Aussage trägt ihre Fundstelle. Wo sich kein wahrer, sicherer und einfacher Satz schreiben ließ, steht **[LÜCKE Lnn]**; die Lücken sind in Abschnitt 18 gesammelt.
>
> Geschrieben am 2026-12-22 ohne Kenntnis der bekannten Befunde. Nachtrag vom selben Tag nach dem Abgleich: Zeilen zum Ladegerät und zum Not-Halt als Ausschalter in Abschnitt 2, Berichtigung zu den Farben in 4.2, Lücken L44 und L45, Spalte „Befund“ in Abschnitt 18. Der Stand vor dem Abgleich liegt unter X04_arbeit/betriebsanleitung_vor_abgleich.md.

**Fundstellen (Kürzel).** `ENT` = Entscheidungen E1 bis E13 mit Nachträgen; `REQ` = requirements.yaml; `EV`/`PAR` = pmu-events.yaml / pmu-parameters.yaml; `CAN`, `BAT`, `UPD`, `REC` = Verträge pmu-can-interface, pmu-battery, pmu-update, pmu-recorder; `CPO` = customer-power-on; `LIN`, `LCM`, `SLC` = pmu-linux, lifecycle-manager, system-lifecycle; `FA` = Firmware-Anforderungen; `FW datei:zeile` = Quelltext unter firmware/pmu-esp32; `FWR` = dessen README; `SRV datei:zeile` = PMU-Dienst, `SRVR` = dessen README; `NL` = Netzliste A3; `DB` = Datenblatt; `AKKU` = Produktseite Artikel 36175; `WAKE`, `POW`, `CHM`, `CON` = Auslegungsunterlagen WAKE_IO, POWER_STAGE, CHOPPER_MECHANICS, CONNECTOR_ASSEMBLY; `ARCH` = Entscheidung 2026-09-10; `BRG` = DESIGN_REVIEW_AND_BRINGUP; `VP` = verification-plan; `PST` = Prüfstand-Anleitung; `EXT` = externe Stückliste; `GES` = Gesamtübersicht; `AGT` = AGENTS.md; `SZ n` = Szenario n in X04_szenarien.txt; `Z n` = Abschnitt n in X04_zahlen.txt; `SZ 25` bis `SZ 30` stehen in X04_szenarien2.txt; `QUE n` = Punkt n in X04_quellen.txt.

---

## 1. Bestimmungsgemäße Verwendung

1. HomeMy ist ein Prototyp für Entwicklung und Messung. Er ist nicht für den Einsatz bei Kunden, nicht für unbeaufsichtigten Betrieb und nicht für uneingeschränkte Bewegung freigegeben [ARCH „Prototype-first“; GES Freigabestatus].
2. Der Roboter bewegt sich nur, wenn eine Person anwesend ist, die ihn ausdrücklich freigibt und beobachtet [AGT Regel 1; SRVR „Wirkung auf echte Hardware“].
3. Diese Person ist der Betreiber. Sie kann die Service-Seite auf dem Linux-Rechner bedienen; ohne sie lässt sich eine neue PMU nicht in Betrieb nehmen und ein Teil der Störungen nicht quittieren [FWR Hinweis zur Inbetriebnahme; EV Spalte loeschen].
4. Nur in trockenen Innenräumen: Die Platine hat keinen Schutzlack, gegen Feuchte, Kondenswasser und Schmutz schützt nur das Gehäuse [ENT E8]. Ein Gehäuse ist noch nicht festgelegt [REQ PCB-004]. **[LÜCKE L01: Schutzart, Raumtemperatur, Luftfeuchte und Aufstellhöhe sind nirgends festgelegt.]**
5. Akku laden nur bei 0 bis 45 °C, betreiben bei −20 bis 60 °C [AKKU]; Gelenkantriebe −20 bis 50 °C [DB RS02, Kennwerte Nr. 7]. Die PMU misst die Akkutemperatur nicht: Es gibt keinen Fühler und keinen Messwert dafür [NL Analogeingänge IO1, IO2, IO4 bis IO8; CAN 0x310 bis 0x312]. **[LÜCKE L02]**

**Widerspruch in der Bestimmung:** Der Roboter soll selbstständig zur Station fahren, dort über Stunden laden und sie selbstständig wieder verlassen [ENT E10]. Das ist unbeaufsichtigter Betrieb, den Absatz 1 ausschließt. Bis das geklärt ist, gilt in dieser Anleitung: kein Betrieb und kein Laden ohne Aufsicht. **[LÜCKE L03]**

## 2. Vorhersehbare Fehlanwendung

| Was passieren kann | Was der Roboter tut | Regel für den Betreiber | Lücke |
|---|---|---|---|
| **Kind drückt den Taster, Roboter ist aus** | Ein Druck ab rund 0,2 s schaltet ein [Z 1; WAKE]. Rechner und LED starten, die Antriebe bleiben gesperrt, bis Linux „bereit“ meldet und freigibt [CPO Startup 7; CAN MOTION_ENABLE]. Eine Sperre gegen unbefugtes Einschalten gibt es nicht [NL J20]. | Ausschalten und zusätzlich den Not-Halt gedrückt lassen, wenn der Roboter unbeaufsichtigt steht. | L04 |
| **Kind drückt den Taster, Roboter läuft** | Der Roboter fährt herunter. **Vorher bewegt er die Arme in die Ablage, bis zu 10 s lang** [ENT E4a; PAR arms_park_max_ms; SZ 19]. Wer am Taster steht, steht im Bereich der Arme. | Nach dem Druck sofort zurücktreten; Kinder nicht an den Taster lassen. | **L05** |
| **Haustier unter oder am Roboter** | Bei jedem Sofort-Stopp fallen die Arme, sie haben keine Bremsen [ENT E4a]. Das kann jederzeit und ohne Ankündigung geschehen, auch durch einen Wackelkontakt am Ladestromsensor [SZ 15]. | Tiere und Personen nie unter den Armen dulden. | L06 |
| **Flüssigkeit läuft über den Roboter** | Kein Schutzlack [ENT E8]. Leitet Flüssigkeit über den Tasteranschluss (unter 2,2 bis 4,7 kΩ), gilt der Taster als gedrückt: Der Roboter schaltet sich ein oder fährt herunter. Leitet sie über den geöffneten Not-Halt-Kontakt (unter 2,2 bis 3,6 kΩ), **wirkt der Not-Halt nicht** [Z 2; NL R204, R205, R401, R239, R238, U61]. | Sofort: Taster 10 s halten, Abstand. Danach nicht mehr einschalten, sondern öffnen und trocknen lassen. | L07 |
| **Decke oder Kleidung über dem Roboter** | Die Platine warnt bei 60 °C, stoppt die Antriebe bei 70 °C und fährt bei 80 °C herunter [PAR 0x0301 bis 0x0303]. Eine Anzeige gibt es bis 80 °C nur auf der Service-Seite [SZ 22]. Akku und Bremswiderstände werden nicht berücksichtigt (L02; J15 nur Warnung [EV 0x0305]). | Nicht abdecken. | L02, L08 |
| **Tragen oder Anheben im eingeschalteten Zustand** | Kein Sensor der PMU erkennt das [NL; FA 3.2]. Die Antriebe bleiben freigegeben. | Erst ausschalten, Arme sichern, dann anheben. Gewicht und Griffstellen sind nicht festgelegt. | L09 |
| **Schieben im ausgeschalteten Zustand** | Das Fahrwerk ist durch die 10:1-Untersetzung selbsthemmend, der Lift durch eine Trapezspindel [ARCH Actuator]. **Der Roboter lässt sich ohne Strom nicht wegschieben.** | Nicht schieben oder ziehen. | **L10** |
| **Falsches Ladegerät** | Der Akku wird über einen dreipoligen XLR-Stecker geladen [AKKU]; dieser Stecker ist auch bei anderen Ladegeräten üblich, zum Beispiel mit 54,6 V für 48-V-Fahrräder [QUE 4]. Die PMU sieht den Ladestrom, nicht das Ladegerät [BAT]; über 43,5 V Akkuspannung meldet sie nur eine Warnung [PAR ov_warn_mv]. Ob das BMS eine falsche Spannung oder Polarität übersteht, ist unbekannt [ENT Vorgabe BMS]. | Nur das mitgelieferte Ladegerät 42 V / 2 A [AKKU; ARCH „supplied 42 V charger“]; Stecker kennzeichnen. | L11 |
| **Ladegerät steckt noch, Roboter fährt los** | Die Fahrsperre hängt am Ladestrom, nicht am Stecker. Fällt der Strom unter 0,3 A (Steckdosenleiste aus, Netzstecker gezogen, BMS oder Ladegerät beendet das Laden), ist die Sperre nach 5 s weg [PAR 0x0501, 0x0503; SZ 18, 27]. War nie Strom da, sperrt sie gar nicht [SZ 26]. | Mit Kabel nur im ausgeschalteten Zustand laden; vor dem Einschalten das Kabel ziehen. | **L12** |
| **Ladegerät direkt an der Ladebuchse des Akkus** | Der Ladestromsensor sitzt in der Leitung zu den künftigen Ladekontakten [ENT E10; REQ CTRL-006]. Wird sie abgezogen, um das Ladegerät anzustecken, fließt der Strom voraussichtlich am Sensor vorbei: Die PMU zeigt 0,00 A, sperrt nicht und meldet nichts, der Roboter kann während des Ladens fahren [SZ 25]. | Nur ausgeschaltet laden. | **L45** |
| **Stecker im Betrieb ziehen** | J24 (Ladestromsensor): Antriebe sofort gesperrt, Arme fallen, LED rot [SZ 15]. J22 (Not-Halt): Sofort-Stopp. J16/J17 (CAN) und J9 (PC): Lebenszeichen fehlt, Sofort-Stopp, LED rot, nach 10 min aus [CAN Failure Behavior]. J11 (5 V): alles aus, Rechner ohne Herunterfahren [WAKE U55]. J18 (LED): dunkel, sonst keine Folge. J20 (Taster): **keine Folge, aber der Roboter lässt sich nicht mehr von Hand ausschalten.** Die Phoenix-Stecker sind nicht zum Trennen unter Last ausgelegt [CHM „None of these connectors is credited with live-mating interrupt capability“]. | Stecker nur bei abgeschaltetem Roboter und abgeklemmtem Akku ziehen. | L13 |
| **Laden über Nacht** | Mit 2 A dauert eine volle Ladung ausgeschaltet rund 8 h, eingeschaltet 13 h bis unendlich lang [Z 4]. | Nicht unbeaufsichtigt laden (Abschnitt 1). | L03, L14 |
| **Verlängerungskabel, Steckdosenleiste** | Betrifft nur das Ladegerät. Wird die Leiste ausgeschaltet, endet für die PMU das Laden (siehe oben). | Ladegerät direkt an die Wandsteckdose. | L12 |
| **Roboter fällt um** | Die PMU erkennt es nicht; die Antriebe laufen weiter [NL; FA 3.2]. | Not-Halt drücken, Taster 10 s halten, nicht unter die Arme greifen, erst danach aufrichten. | L09 |
| **Rauch oder Brandgeruch** | Der lange Druck trennt alles hinter dem Hauptschalter [CPO; WAKE]. **Akku, Sicherung, Kabel, J1, RSH1 und Q1 bis Q3 bleiben unter Spannung** [NL BATT_FUSED_P, BATT_SENSED_P]. Einen von außen erreichbaren Akkutrenner gibt es nicht [REQ CTRL-005]. Beim Laden kommt der Ladestrom direkt in den Akku, an der PMU vorbei: **Weder Taster noch Not-Halt beenden das Laden** [REQ BAT-003; ENT E10]. | Beim Laden zuerst den Netzstecker ziehen. Taster 10 s, Raum verlassen, Feuerwehr. | **L15, L43** |
| **Funkstörung, Mobiltelefon in der Nähe** | WLAN und Bluetooth der PMU sind aus [ENT Nachtrag 2026-12-18]. Gestörter CAN-Bus: Lebenszeichen fehlt, Sofort-Stopp, Arme fallen, LED rot; danach erholt sich der Bus von selbst und die Robotersoftware darf wieder freigeben [CAN Failure Behavior; LIN]. | Abstand wie immer. | L06, L16 |
| **Jemand öffnet die Service-Seite und gibt frei** | Service-Seite und Robotersoftware dürfen die Antriebe jederzeit freigeben, auch ohne dass die andere Seite es erwartet [LIN „Residual risk“]. Der Roboter zeigt die Freigabe nicht an (Abschnitt 4.3). | Wer am Roboter arbeitet, drückt vorher den Not-Halt und lässt ihn gedrückt. | L17, L18 |
| **Not-Halt als Ausschalter benutzt** | Nur die Antriebe sind stromlos. Rechner und Platine laufen weiter, die LED zeigt „arbeitet“, und der Roboter schaltet sich nicht von selbst ab, auch wenn „Abschalten bei Nichtgebrauch“ eingestellt ist [SZ 29]. Nach 6 bis 20 h ist der Akku leer [Z 5]. | Zum Ausschalten den Taster kurz drücken. | L44 |

## 3. Sicherheitshinweise

**GEFAHR – Quetschen und Stoßen.** Arme, Lift und Fahrwerk können sich bei grüner, orangefarbener und türkisfarbener LED jederzeit in Bewegung setzen: Die Robotersoftware darf die Antriebe in diesen Zuständen ohne Zutun einer Person freigeben [LIN Command sources; FW app.c:457]. Die LED zeigt nicht, ob sie freigegeben sind [CAN Displayed LED state; SZ 1, 14]. **[LÜCKE L17]**

**GEFAHR – fallende Arme.** Bei jedem Sofort-Stopp, beim Not-Halt, beim langen Tastendruck und bei leerem Akku verlieren die Arme sofort ihre Kraft und fallen [ENT E4a; SZ 21]. Nie unter die Arme greifen oder den Kopf darunter halten. Wie schwer die Arme sind, ist nicht bekannt [ENT E4a Restrisiko]. **[LÜCKE L06]**

**WARNUNG – Not-Halt.** Der Not-Halt nimmt nur den Antrieben die Kraft. Rechner, Platine und Akku bleiben unter Spannung [ENT E4c]. Er ist einkanalig und nicht als endgültige Sicherheitseinrichtung freigegeben [WAKE J22; REV_B B14].

**WARNUNG – der Taster ist kein Not-Halt.** Nach einem kurzen Druck bewegen sich die Arme noch bis zu 10 s [SZ 19]. Nach einem langen Druck fällt der Strom nach 4,1 bis 9,5 s mitten in dieser Bewegung weg [WAKE; SZ 3]. **[LÜCKE L05]**

**WARNUNG – Akku.** 36 V, 630 Wh, bis 50 A dauernd [AKKU]. Ein Kurzschluss an den Klemmen liefert mehrere hundert Ampere [stand/randbedingungen.md BMS_SC, R_QUELLE_US]. Keine Ringe, Ketten oder losen Werkzeuge in der Nähe offener Klemmen. Der Anschluss ist nicht verpolungsfest [ENT E6].

**WARNUNG – Spannung auch bei ausgeschaltetem Roboter.** An J1, J2, am Messwiderstand RSH1 und an den ersten Leistungstransistoren liegt immer die Akkuspannung, bis 42 V [NL BATT_FUSED_P, BATT_SENSED_P; CPO „In the OFF state“]. Die Fahne von D63 führt die Spannung des Motion-Busses [EXT EXT_D63_ISOLIERUNG].

**WARNUNG – Restspannung.** Nach dem Ausschalten halten die Kondensatoren der Antriebe die Spannung noch minutenlang: ohne Antriebe unter 1 min, mit allen Antrieben rechnerisch 2 bis über 5 min bis unter 5 V [Z 3]. Vor Arbeiten 10 Minuten warten und zwischen TP10 (Motion-Bus) und TP15 (Akku minus) messen; unter 5 V darf gearbeitet werden [NL TP10, TP15; BRG „is not permission to skip a voltage measurement“].

**VORSICHT – heiße Flächen.** Die Bremswiderstände sitzen auf Aluminiumplatten und dürfen über 100 °C heiß werden, bevor auch nur eine Warnung kommt [PAR t_chop_warn_dc; EXT EXT_AL_PANELS]. Die Platine wird an RSH1 bis rund 110 °C heiß [GES 7]. Wo die Bremswiderstände am Roboter sitzen und wie sie abgedeckt sind, ist offen [CHM; EXT EXT_COVERS]. **[LÜCKE L19]**

## 4. Bedienteile und Anzeigen

### 4.1 Was es gibt

| Teil | Funktion | Beleg | Offen |
|---|---|---|---|
| Ein/Aus-Taster (J20) | ein: rund 0,2 s drücken; aus: kurz drücken; Zwangs-Aus: 10 s halten | WAKE; Z 1; FA FW-11, FW-15 | Teil und Einbauort nicht ausgewählt [EXT EXT_BUTTON]; keine Rückmeldung am Taster |
| Not-Halt (J22) | nimmt allen Antrieben sofort die Kraft; Öffner, ein abgezogenes Kabel wirkt wie gedrückt | ENT E4c; NL J22 | Teil, Anzahl und Einbauort nicht ausgewählt [EXT EXT_PERMISSION] |
| LED-Leiste (J18) | acht Zustände, siehe 4.2 | CPO; FW led.c:42–65 | einzige Anzeige am Roboter [REQ CTRL-004] |
| Ladeanschluss | Akku, XLR dreipolig | AKKU | Einbauort am Roboter und Ladekontakte nicht festgelegt; Station in Planung [ENT E10] |
| Service-Seite | Messwerte, Einstellungen, Ereignisse, Freigabe, Update | SRVR | nur über den Linux-Rechner, ab Werk nur `127.0.0.1:8080`, vom Mac über einen SSH-Tunnel |

**Einen Hauptschalter oder Akkutrenner gibt es nicht** [REQ CTRL-005; CPO]. Für Tests mit Antrieben verlangt der Entwurf einen erreichbaren Trenner [REQ rev_a_energization_gates; BRG E2]; in der Stückliste steht keiner [EXT]. **[LÜCKE L15]**

### 4.2 Was die LED zeigt

| LED | heißt | Antriebe | Was tun |
|---|---|---|---|
| dunkel | aus – **oder** Akku leer, Sicherung oder BMS ausgelöst, LED-Kabel oder 5 V fehlen, **oder die Anzeige ist nach 24,9 Tagen Dauerbetrieb ausgefallen, während der Roboter läuft** [CPO; SZ 6] | unbekannt | Wie „eingeschaltet“ behandeln, bis der Taster lange gedrückt wurde und die Restspannung geprüft ist. **[LÜCKE L20, L21]** |
| blau pulsierend | startet, Linux hat sich noch nicht gemeldet [FW lifecycle.c:104] | gesperrt | Bis 2 min warten. Nicht drücken: Ein Druck schaltet den startenden Rechner nach 10 s hart ab [SZ 4]. **[LÜCKE L22]** |
| gelb wandernd | Selbsttest. Dauerhaft gelb: Die Robotersoftware ist nicht verbunden [SRV bridge.py:200] | gesperrt | Bis 1 min warten; sonst Service-Seite. Für „dauerhaft gelb“ gibt es keine Frist und keine Meldung, wenn auch der Lebenszyklus-Manager fehlt [LIN Liveness; LCM; SZ 29]. **[LÜCKE L44]** |
| grün | bereit [SLC] | **freigegeben, gesperrt oder wegen Störung gesperrt – nicht zu erkennen** [SZ 1, 2, 13, 14] | Abstand halten. **[LÜCKE L17]** |
| orange | eingeschränkt bereit, z. B. ohne KI-Server [LCM] | wie grün | wie grün |
| türkis mit laufendem Punkt | arbeitet [SLC] | wie grün; bleibt auch bei gedrücktem Not-Halt türkis [SZ 1] | wie grün |
| rot blinkend | Störung der Stufe Fehler, Lebenszeichen von Linux fehlt oder die Robotersoftware meldet Fehler [FW lifecycle.c:91–103] | gesperrt [FW app.c:453, 470–474] | Abschnitt 10 |
| violett pulsierend | fährt herunter | bewegen sich noch bis 10 s, dann gesperrt [SZ 19]; **bei defektem Motion-Schalter bis zum Aus unter Spannung** [ENT E4b; SZ 11] | Zurücktreten. Aus nach 10 s bis 90 s [SZ 4, 5]. Länger violett: Der Hauptschalter trennt nicht; die Firmware meldet das nicht [FW lifecycle.c:33]. **[LÜCKE L23]** |

Farbe und Muster: „Grün“ und „orange“ leuchten beide ruhig, „blau“ und „violett“ pulsieren beide mit 2 s, „gelb“ und „türkis“ wandern beide [FW led.c:47–61]. Wer Rot und Grün schlecht unterscheidet, kann „grün“ mit „orange“ und „blau“ mit „violett“ verwechseln; „gelb“ und „türkis“ bleiben unterscheidbar [X04_farben.txt]. **[LÜCKE L24]**

Der LED-Test der Service-Seite zeigt 5 s lang Grün, auch wenn der Roboter eine Störung hat; der Befehl erlaubt jeden Zustand einschließlich „dunkel“ bis 255 s [FW app.c:132–136; SRV index.html:62; SZ 8]. Wurde er einmal benutzt, **zeigt die Leiste nach 24,9 Tagen ohne Neustart dauerhaft Grün, auch bei Störung und fehlendem Lebenszeichen** [SZ 7]. **[LÜCKE L20]**

### 4.3 Was die LED nicht zeigt

Not-Halt gedrückt; Antriebe freigegeben oder gesperrt; Akku schwach oder leer; Laden; Überstrom-, Überspannungs- und Temperaturstopp; wartende Quittung; Update; klemmender Motion-Schalter nach dem Wiedereinschalten [SZ 1, 2, 11, 12, 13, 14, 22]. Für „Akku schwach“ hatte der Projektinhaber eine LED-Anzeige beschlossen [ENT E11, Tabelle Stufe 1: „Meldung, LED“]; umgesetzt ist sie nicht. **[LÜCKE L17, L25, L26, L38]**

## 5. Einschalten

1. Akku angeschlossen, Ladekabel gezogen (Abschnitt 7), Arme frei, niemand im Greifraum.
2. **Not-Halt drücken und gedrückt lassen.** Der Roboter startet trotzdem; die Antriebe bleiben in der Hardware gesperrt [NL U29, U50, U27; CPO Startup 7].
3. Taster einmal rund eine halbe Sekunde drücken und loslassen. Unter 0,14 s geschieht nichts, ab 0,23 s schaltet er sicher ein [Z 1]. War der Taster beim Anschließen des Akkus gedrückt, erst loslassen und dann neu drücken [WAKE U18/U19].
4. Bis die LED leuchtet, vergehen einige Sekunden: Der Prozessor startet erst und durchsucht seinen Speicher [FW main.c:104–127; FWR „Startzeit“]. **Nicht noch einmal drücken.** Ein zweiter Druck gilt als „Herunterfahren“, und die Robotersteuerung schaltet 10 s später ab [SZ 20]. **[LÜCKE L22]**
5. Blau pulsierend, dann gelb wandernd, dann grün oder orange [SLC Allowed startup transitions].
6. Bleibt die LED dunkel: Akku unter rund 32 V (Einschaltgrenze 30,7 bis 33,4 V) [POW Main UV rising], Akkusicherung oder BMS ausgelöst, 5-V-Zweig oder LED-Kabel. Der Roboter zeigt keinen dieser Gründe an. **[LÜCKE L21]**
7. Not-Halt entriegeln und **sofort zurücktreten**: Ab jetzt darf die Robotersoftware die Antriebe freigeben, ohne dass jemand etwas bestätigt [SZ 1; LIN]. **[LÜCKE L16]**

**Neue PMU oder ungültige Einstellungen:** LED rot. Service-Seite öffnen, Einstellungen prüfen, „Speichern“ [FWR; FA FW-04; EV 0x0703]. Danach sind alle Kalibrierungen auf den Startwerten und müssen wiederholt werden [FW params.c:114–118].

## 6. Betrieb

1. Der Betreiber bleibt im Raum und kann den Not-Halt erreichen [AGT; ENT E4c].
2. Abstand: mindestens die Reichweite der Arme. **Ein Maß ist nirgends angegeben.** **[LÜCKE L09]**
3. Laufzeit ohne Fahrt rund 6 bis 20 h, je nach Rechnerlast [Z 5]. Die Reichweite im Fahrbetrieb ist nicht gemessen [FA 5].
4. Akku schwach: unter 33,5 V Warnung, unter 33,0 V Bitte an die Robotersoftware „zur Ladestation“, unter 31,5 V Herunterfahren [PAR 0x0101 bis 0x0106]. **Am Roboter ist davon nichts zu sehen**, bis die LED violett wird [SZ 12]. In diesem Augenblick verlieren die Arme sofort ihre Kraft; das geplante Ablegen findet nicht statt [SZ 21]. **[LÜCKE L25, L27]**
5. Spätestens nach **24 Tagen** Dauerbetrieb den Roboter einmal ausschalten und wieder einschalten. Sonst zeigt die LED falsch an [SZ 6, 7], und schon eine einzige Störung auf der Messleitung sperrt die Antriebe für Tage [X04_ina_wiederholung.txt]. **[LÜCKE L20]**
6. Abschalten bei Nichtgebrauch ist ab Werk aus [PAR idle_poweroff_min]. Eingeschaltet wirkt es nur bei „bereit“ und „eingeschränkt bereit“, nicht im Selbsttest, bei Störung oder nach einem Not-Halt im Betrieb [SZ 29]. **[LÜCKE L44]** Startet der Rechner nicht, bleibt der Roboter rot blinkend an, bis der Akku leer ist [SZ 5b].
7. Den Ladestand in Prozent zeigt die Service-Seite erst, wenn die Akkukapazität eingelernt ist und der Akku einmal voll war; bis dahin steht dort ein Strich [BAT State of Charge; SRV app.js:103–106].
8. **Vor langen Arbeiten am Rechner** (BIOS-Update, Neuinstallation, lange Dateisystemprüfung): Die PMU schaltet 10 min nach dem letzten Lebenszeichen den ganzen Roboter ab, auch mitten im Schreiben [PAR linux_lost_poweroff_min; FW lifecycle.c:47–68]. Vorher „Ohne Lebenszeichen von Linux abschalten nach“ auf 120 min setzen oder den Roboter aus- und wieder einschalten und den Rechner nicht erst in Linux starten lassen [FW lifecycle.c:48: gilt nur, wenn Linux seit dem Einschalten schon da war]. **[LÜCKE L42]**
9. Einstellungen im Betrieb ändern: Eine Schutzgrenze wirkt sofort auf den fahrenden Roboter [ENT Nachtrag 2026-12-18]. „Startwerte“ und „Zurück zum Gespeicherten“ wirken ebenfalls sofort, auch wenn „Schutzgrenzen nur bei gesperrten Antrieben ändern“ eingeschaltet ist, und setzen Kalibrierungen zurück; die Rückfrage sagt das nicht [SZ 10; SRV app.js:318–320]. **[LÜCKE L28]**

## 7. Laden

**Solange es keine Ladestation gibt:**

1. Roboter ausschalten und warten, bis die LED dunkel ist (Abschnitt 8). Laden im eingeschalteten Zustand ist möglich, aber:
   - Beim Einstecken legt der Roboter die Arme ab; sie bewegen sich dabei bis zu 10 s, während jemand am Ladeanschluss steht [SZ 18]. **[LÜCKE L05]**
   - Mit 2 A Ladestrom und 28 bis 99 W Eigenverbrauch dauert es 13 h bis unendlich lang; so lange bleiben die Antriebe gesperrt [Z 4]. **[LÜCKE L14]**
   - Endet der Ladestrom, darf der Roboter mit gestecktem Kabel losfahren [SZ 18]. **[LÜCKE L12]**
   - Zeigt die Service-Seite dabei 0,00 A Ladestrom, liegt das Ladegerät nicht am Stromsensor: Es gibt keine Fahrsperre [SZ 25]. **[LÜCKE L45]**
2. Nur das mitgelieferte Ladegerät 42 V / 2 A verwenden [AKKU].
3. Akku- und Raumtemperatur zwischen 0 und 45 °C [AKKU]. Der Roboter prüft das nicht. **[LÜCKE L02]**
4. Laden nur unter Aufsicht (Abschnitt 1). Volle Ladung im ausgeschalteten Zustand rund 8 h [Z 4].
5. Ob der Akku lädt, zeigt nur das Ladegerät. Der ausgeschaltete Roboter kann es nicht zeigen, der eingeschaltete hat kein LED-Muster dafür [BAT Limits; SZ 13]. **[LÜCKE L26]**
6. **Der Roboter kann das Laden nicht beenden.** Der Ladestrom fließt über den getrennten Ladeanschluss am Hauptschalter vorbei [REQ BAT-003]; Überspannung, Übertemperatur, Not-Halt und Ausschalten ändern daran nichts. Schutz bietet nur das BMS, zu dem es keine Daten gibt [ENT Vorgabe BMS]. Bei Hitze, Geruch oder Verformung: Netzstecker ziehen. **[LÜCKE L43]**
7. Nach dem Laden im ausgeschalteten Zustand zeigt die Service-Seite einen zu niedrigen Ladestand, bis der Akku einmal ganz voll war [BAT Limits].

**Mit Ladestation (in Planung [ENT E10]):** Der Roboter fährt selbst hinein. Bei rund 95 % schaltet die Station ab, und der Roboter kann sie ohne Ankündigung verlassen, auch nachts [ENT E10; BAT]. **[LÜCKE L03]** Zu den Ladekontakten am Roboter ist nichts festgelegt: weder Berührschutz noch Schutz gegen Kurzschluss durch Metallteile, Tierhalsbänder oder Besteck. Fließt Strom rückwärts aus dem Ladeanschluss, sieht ihn der Ladestromsensor, die Firmware verwirft ihn ohne Meldung [FW battery.c:125; SZ 9]. **[LÜCKE L29]**

## 8. Ausschalten

**Normal (kurzer Druck):**

1. Prüfen, dass niemand im Greifraum steht. Taster kurz drücken (0,1 bis 3 s) und zurücktreten.
2. LED violett. Die Arme fahren in die Ablage, höchstens 10 s; danach sind die Antriebe gesperrt [FA FW-12, FW-64; SZ 19]. Meldet die Robotersoftware die Ablage nicht, fallen die Arme nach 10 s [PAR arms_park_max_ms].
3. Linux fährt herunter und meldet das; 10 s später ist der Roboter aus [LIN Shutdown; PAR poweroff_after_ready_ms]. Spätestens 90 s nach dem Druck schaltet die PMU ab, auch wenn Linux noch schreibt [SZ 5; PAR shutdown_timeout_s]. **[LÜCKE L30]**
4. Der Vorgang lässt sich nicht abbrechen; weitere Tastendrücke bleiben ohne Wirkung [FW lifecycle.c:53].
5. LED dunkel: aus. Erst dann Kabel ziehen, reinigen, anheben.

**Zwangs-Aus (langer Druck):** Reagiert der Roboter nicht, Taster **10 s gedrückt halten**. Nach 4,1 bis 9,5 s trennt die Hardware alles, ohne Rücksicht auf Rechner und Arme [WAKE; REQ CTRL-003]. Die Arme bewegen sich bis dahin und fallen dann [SZ 3]. Der Rechner wird hart ausgeschaltet. **[LÜCKE L05]**

**Wenn der Taster nicht wirkt** (Kabel ab, Taster defekt): Service-Seite → „Herunterfahren“ [SRV index.html:63]. Läuft auch der Rechner nicht, schaltet die PMU 10 min nach dem letzten Lebenszeichen ab [PAR linux_lost_poweroff_min]; hat sich Linux nie gemeldet, gar nicht [SZ 5b]. Dann bleibt nur, die Akkusicherung zu ziehen; sie ist von außen nicht erreichbar [EXT EXT_FUSE]. **[LÜCKE L15]**

**Von selbst schaltet der Roboter ab** bei leerem Akku (31,5 V), bei 80 °C Platinentemperatur, 10 min ohne Linux, defektem Motion-Schalter und bei Hardwarefehlern [EV Stufe abschalten; ENT E4b]. Er schaltet sich nie von selbst wieder ein [REQ SW-003]. **Nach dem Wiedereinschalten zeigt er den Grund nicht an**; er steht im Protokoll der PMU: Service-Seite → Ereignisse → „Letzte 200 Einträge laden“ [SRV index.html:89–93]. **[LÜCKE L31]**

## 9. Not-Halt und Wiederanlauf

### 9.1 Drücken

1. Vor dem Drücken, wenn es geht: Hände unter den Armen weg. Die Arme fallen [ENT E4a].
2. Der Not-Halt sperrt alle Antriebe sofort, in der Hardware und zusätzlich in der Firmware innerhalb von rund 10 ms [NL J22 → U61 → U29 → U50 → U27 → U54; FW app.c:472].
3. **Die LED ändert sich nicht** [SZ 1]. Ob der Not-Halt gewirkt hat, ist nur daran zu sehen, dass sich nichts mehr bewegt, oder auf der Service-Seite („Not-Halt-Schleife offen“) [SRV protocol.py:34]. **[LÜCKE L17]**
4. Der Not-Halt schaltet den Roboter nicht aus; danach mit dem Taster ausschalten [SZ 29]. **[LÜCKE L44]**

### 9.2 Eingeklemmte Person

Die Arme lassen sich ohne Strom von Hand bewegen [ENT E4a Ausgangslage]. **Lift und Fahrwerk nicht**: Beide sind selbsthemmend [ARCH Actuator]. Wer vom Lift oder unter einem Rad eingeklemmt ist, lässt sich durch Not-Halt oder Ausschalten nicht befreien; die Spindel hält die Klemmkraft fest, rechnerisch mehrere hundert Newton [X04_lift.txt]; ein Verfahren dafür ist nicht beschrieben. **[LÜCKE L10]**

### 9.3 Wieder in Betrieb nehmen

1. Ursache beseitigen. Prüfen, dass niemand im Gefahrenbereich steht.
2. Not-Halt entriegeln. **Das allein gibt die Antriebe nicht frei** [NL U27; REQ SW-003], aber es wartet auch niemand auf eine Bestätigung: Die Sperre der PMU ist 20 ms später weg, und die Robotersoftware darf ohne Zutun einer Person freigeben [SZ 1; LIN Command sources]. Ein laufender Auftrag gilt weiter als laufend [LCM: OPERATING endet nur bei Fehler oder Auftragsende]. **Der Roboter kann also direkt nach dem Entriegeln weiterarbeiten.** **[LÜCKE L16]**
3. Sicherer Weg bis zur Klärung: Bei gedrücktem Not-Halt den Roboter mit dem Taster ausschalten, dann entriegeln, dann nach Abschnitt 5 einschalten.

### 9.4 „Sofort stoppen“ auf der Service-Seite

Der Knopf sperrt die Antriebe sofort, aber **nicht dauerhaft**: Es bleibt keine Sperre und keine Quittung zurück, die Robotersoftware darf 20 ms später wieder freigeben [FW motion.c:56–59; SZ 14]. Er ersetzt den Not-Halt nicht. Im Protokoll der PMU steht der Stopp nicht [FW app.c:110; FA FW-72]. **[LÜCKE L41]**

### 9.5 Prüfen, ob der Not-Halt wirkt

Der einfache Test („drücken, Roboter bleibt stehen“) beweist wenig: Firmware und Hardware sperren gleichzeitig. Ist der Hardwareweg ausgefallen, bleibt der Roboter trotzdem stehen, und die PMU meldet nichts [SZ 17]. Aussagekräftig ist nur: Service-Seite → Ein-/Ausgänge, bei gedrücktem Not-Halt müssen `MOTION_PERMIT_SENSE` **und** `MOTION_ARMED_SENSE` auf 0 stehen; vorher müssen die Antriebe einmal freigegeben gewesen sein [NL U61, U27, R402, R240]. **[LÜCKE L32]**

## 10. Störungen

### 10.1 Zuerst nach der LED

| Beobachtung | Mögliche Ursache | Was tun | Was nicht tun |
|---|---|---|---|
| Taster gedrückt, LED bleibt dunkel | zu kurz gedrückt; Akku unter rund 32 V; Sicherung oder BMS ausgelöst; 5-V-Wandler, LED-Kabel; Hauptschalter hat auf einen Fehler getrennt | 5 s warten. Einmal wiederholen. Dann laden. Dann Fachperson | Nicht immer wieder drücken: Liegt ein Kurzschluss vor, schaltet jeder Versuch wieder darauf |
| LED grün, orange oder türkis, Roboter bewegt sich nicht | Not-Halt gedrückt; Laden; Überstrom, Überspannung, 70 °C, Spannungseinbruch; wartende Quittung; Chopper nicht bereit; Update – **oder er wartet nur auf einen Auftrag** | Service-Seite, Übersicht: „gesperrt: …“ nennt den Grund [SRV app.js:131] | Nicht in den Greifraum gehen |
| blau länger als 2 min, dann rot | Rechner startet nicht (0x0502) | bis 5 min warten, dann kurz drücken | nicht stehen lassen, der Akku entlädt sich |
| gelb länger als 2 min | Robotersoftware nicht verbunden oder Pflichtprüfung schlägt fehl [LCM] | Service-Seite, `/homemy/lifecycle` | Nicht stehen lassen: Er schaltet nie von selbst ab **[LÜCKE L44]** |
| rot blinkend | Störung der Stufe Fehler, Linux ausgefallen oder Linux meldet Fehler | Service-Seite → Ereignisse. Ohne Service-Seite: kurz drücken, bis zu 90 s warten | Nicht unter die Arme greifen |
| violett länger als 90 s | Hauptschalter trennt nicht | Not-Halt drücken, Abstand, Fachperson: Akku trennen | Nicht am Roboter arbeiten |
| plötzlich alles dunkel | Hauptschalter, BMS oder Sicherung hat getrennt | Protokoll nach dem nächsten Start lesen; Fachperson | Nicht wiederholt einschalten |
| LED steht still oder ändert sich nie | Programm der PMU hängt: Der Aufgabenwächter schreibt nur eine Meldung, er startet die PMU nicht neu [sdkconfig.defaults; DB ESP-IDF, Task Watchdog]; oder mehr als 24 Tage Betrieb (Abschnitt 6) **[LÜCKE L40, L20]** | Taster 10 s halten | – |

Die Service-Seite zeigt nur die **Anzahl** der aktiven Ereignisse, nicht welche es sind; in der Ereignisliste steht der Beginn, nie das Ende [SRV app.js:129–130, 199–215; FW events.c:93–110]. „Fehler quittieren“ antwortet immer „erledigt“, auch wenn die Ursache noch ansteht und nichts quittiert wurde [SZ 16; FW app.c:113–115]. **[LÜCKE L31]** Quittieren darf auch die Robotersoftware, ohne Person und beliebig oft [LIN Commands allowed here]. **[LÜCKE L33]**

### 10.2 Alle 56 Ereignisse der PMU

LED „unverändert“ heißt: Der Roboter zeigt weiter Grün, Orange oder Türkis. Von den zwölf Ereignissen der Stufe „Stopp“ sind elf an der LED nicht zu sehen.

| Kennung | Meldung | Stufe / endet | LED | Was passiert ist und was der Roboter tut | Was tun | Was nicht tun | Beleg |
|---|---|---|---|---|---|---|---|
| 0x0101 | Unterspannung: Warnung | warnung / von selbst | unverändert | Akku unter 33,5 V (ohne Lasteinbruch) seit 10 s. Bittet Linux, die Last zu verringern. | Bald laden. | Keine langen Fahrten beginnen. | monitor.c:38–47; SZ 12 |
| 0x0102 | Unterspannung: zur Ladestation | warnung / von selbst | unverändert | Akku unter 33,0 V seit 5 s. Bittet Linux, zur Ladestation zu fahren. | Jetzt laden. | Nicht warten, bis er von selbst ausgeht: Dabei fallen die Arme (0x0103). | monitor.c:95; SZ 12 |
| 0x0103 | Unterspannung: Herunterfahren | abschalten / Neustart | violett | Akku unter 31,5 V seit 5 s. **Antriebe sofort gesperrt, Arme fallen** (geplant war geordnetes Ablegen), Linux fährt herunter, aus nach höchstens 90 s. | Zurücktreten, ausschalten lassen, laden. | Nicht wieder einschalten, ohne zu laden: Er schaltet nach wenigen Sekunden wieder ab. | app.c:453, 472; lifecycle.c:60; SZ 21 |
| 0x0104 | Spannungseinbruch: Antriebe gesperrt | stopp / von selbst | unverändert | Gemessene Spannung kurz unter 31,0 V (20 ms). Antriebe sofort gesperrt, Arme fallen. | Akku laden; weniger Last. | Nicht unter die Arme greifen, auch wenn die LED grün bleibt. | monitor.c:51; FA FW-42 |
| 0x0105 | Ladezustand niedrig: zur Ladestation | warnung / von selbst | unverändert | Ladestand unter 20 %. Bittet Linux, zur Ladestation zu fahren. | Laden. | – | battery.c:168–173 |
| 0x0110 | Überspannung: Warnung | warnung / von selbst | unverändert | Spannung über 43,5 V (Bremsen oder falsches Ladegerät). Nur Meldung. | Ladegerät prüfen (42 V). Häufig beim Bremsen: Bremsrampen verringern. | Nicht mit fremdem Ladegerät weiterladen. | monitor.c:57; ENT Bremsfall |
| 0x0111 | Überspannung: Antriebe gestoppt | stopp / von selbst | unverändert | Spannung über 45,0 V. Antriebe sofort gesperrt, Arme fallen. | Wie 0x0110; Bremswiderstände und Stecker J12 prüfen (Fachperson). | Nicht wiederholt neu freigeben. | monitor.c:58; FA FW-44 |
| 0x0112 | Überspannung ohne Chopper: Antriebe gestoppt | stopp / von selbst | unverändert | Spannung über 43,5 V, während der Bremschopper nicht bereit ist. Antriebe sofort gesperrt. | Fachperson. | Nicht weiterfahren. | app.c:411 |
| 0x0201 | Akkustrom hoch: Warnung | warnung / von selbst | unverändert | Akkustrom über 45 A seit 1 s. Bittet Linux, die Last zu verringern. | Bewegung verringern. | – | monitor.c:63 |
| 0x0202 | Akkustrom zu hoch: Antriebe gestoppt | stopp / Quittung | unverändert | Akkustrom über 50 A seit 2 s. Antriebe sofort gesperrt, bis jemand quittiert. | Blockierte Achse oder Last suchen, dann quittieren. | Nicht quittieren, ohne die Ursache zu kennen. | monitor.c:65; EV |
| 0x0203 | Strom im Stillstand zu hoch | fehler / Quittung | rot | Über 12 A Antriebsstrom im Stillstand seit 2 s. Antriebe sofort gesperrt. | Not-Halt, ausschalten. Leitungen zu Armen, Fahrwerk und Lift auf Scheuerstellen prüfen (Fachperson). | Nicht quittieren und weiterfahren: Verdacht auf beschädigte Leitung, Brandgefahr. | motion.c:155–163; ENT E3 |
| 0x0301 | Platinentemperatur: Warnung | warnung / von selbst | unverändert | Platine über 60 °C. Bittet Linux, die Last zu verringern. | Abdeckungen entfernen, Pause. | Nicht abdecken. | monitor.c:71–84 |
| 0x0302 | Platinentemperatur: Antriebe gestoppt | stopp / von selbst | unverändert | Platine über 70 °C. Arme ablegen, dann Antriebe sperren; frei unter 65 °C. | Abkühlen lassen, Ursache suchen. | – | monitor.c:114; SZ 22 |
| 0x0303 | Platinentemperatur: Herunterfahren | abschalten / Neustart | violett | Platine über 80 °C. Herunterfahren, aus. | Abkühlen lassen; Fachperson. | Nicht sofort wieder einschalten. | lifecycle.c:62; SZ 22 |
| 0x0304 | Temperaturfühler ungültig | fehler / von selbst | rot | Temperaturfühler auf der Platine liefert keinen Wert. **Antriebe sofort gesperrt, Arme fallen.** Endet von selbst. | Fachperson. | Nicht weiterfahren, auch wenn die Meldung wieder verschwindet. | monitor.c:73–75, 111 |
| 0x0305 | Bremswiderstand heiß | warnung / von selbst | unverändert | Bremswiderstand über 100 °C. Nur Meldung. | Bremsen verringern, abkühlen lassen. | Bremswiderstände und Platten nicht berühren. | monitor.c:87–89 |
| 0x0306 | Chopper lange eingeschaltet | warnung / von selbst | – | **Kommt mit dieser Firmware nicht vor** (keine Auslösestelle). **[LÜCKE L39]** | – | – | Suche nach PMU_EV_CHOP_DUTY_WARN: 0 Treffer |
| 0x0401 | Hauptschalter hat abgeschaltet | abschalten / Neustart | dunkel | Der Hauptschalter hat wegen Kurzschluss, Überstrom, Unter- oder Überspannung getrennt. Alles aus, LED dunkel; die Meldung ist nur im Protokoll zu finden, falls sie noch gespeichert wurde. | Akku trennen, Fachperson. Protokoll lesen. | Nicht wiederholt einschalten: Jeder Versuch schaltet wieder auf den Fehler. | app.c:397; NL U23–U25; ENT E2c |
| 0x0402 | Motion-Gate: Überstrom (Hardware) | stopp / Quittung | unverändert | Das Motion-Gate hat wegen Überstrom oder Kurzschluss getrennt, oder die Systemspannung war zu niedrig (U5 nutzt dieselbe Leitung). Arme fallen. | Blockierung und Leitungen prüfen, dann quittieren. | Nicht mehrfach quittieren und neu freigeben. | app.c:398; NL MOTION_FLT_N (U2, U5) |
| 0x0403 | Motion-Gate: Übertemperatur (Hardware) | stopp / Quittung | unverändert | Motion-Transistoren zu heiß (rund 150 °C). Arme fallen. | Abkühlen lassen, Fachperson. | Nicht quittieren und weiterfahren. | app.c:399; POW Q11 |
| 0x0404 | Chopper meldet Fehler | stopp / Quittung | unverändert | Der Bremschopper meldet Fehler: Bus über 46 V, Bremswiderstand über rund 84 °C oder Fühler J14 ab. Arme fallen. | Bremswiderstände, Fühler, Stecker J12 und J14 prüfen (Fachperson), quittieren. | Bremswiderstände nicht berühren. | app.c:400; CHM |
| 0x0405 | Chopper nicht bereit | stopp / von selbst | unverändert | Bremschopper nicht bereit. Beim Freigeben: gleich wieder gesperrt; im Betrieb: Arme ablegen, dann sperren. | Fachperson. | Nicht wiederholt freigeben. | motion.c:133–145; app.c:408–413 |
| 0x0406 | Not-Halt-Schleife offen | stopp / von selbst | unverändert | Not-Halt gedrückt oder Kabel an J22 ab. Antriebe sofort gesperrt, Arme fallen. | Abschnitt 9.3. | Nicht entriegeln, solange jemand im Greifraum ist: Es wartet niemand auf eine Bestätigung. | app.c:401, 460; SZ 1 |
| 0x0407 | Freigabe von der Hardware gelöscht | stopp / Quittung | unverändert | Die Hardware hat die Freigabe gelöscht (Wert 2) oder sie ließ sich nicht setzen (Wert 1); die Ursache ist nicht genannt. | Andere Ereignisse zur selben Zeit lesen, dann quittieren. | – | motion.c:109–153 |
| 0x0408 | Motion-Schalter defekt | fehler / Neustart | violett | **Der Schalter der Antriebe trennt nicht mehr.** Not-Halt und Sperre wirken nicht. Linux soll die Antriebe abschalten, dann aus (nach 2 s, wenn Linux das nicht bestätigt). | Abstand. Akku trennen (Fachperson). | **Nicht wieder einschalten**: Die Antriebe hätten sofort Spannung, und die LED zeigt trotzdem grün. **[LÜCKE L38]** | motion.c:77–84; app.c:442–450; SZ 11 |
| 0x0409 | Motion-Bus läuft nicht hoch | fehler / Quittung | rot | Der Motion-Bus kommt nicht auf Spannung. Gesperrt bis zur Quittung. | Kurzschluss an den Abgängen oder zu viel Kapazität suchen (Fachperson). | Nicht wiederholt freigeben. | motion.c:119–131 |
| 0x040A | PC-Sicherung hat abgeschaltet | warnung / von selbst | rot nach 0,5 s | Die elektronische Sicherung des Rechners hat abgeschaltet. Der Rechner ist aus; danach LED rot und nach 10 min alles aus. | Aus- und wieder einschalten; kommt es wieder, Fachperson. | – | app.c:402; POW MODE |
| 0x040B | Strommessung meldet Grenzwert | warnung / von selbst | – | **Kommt praktisch nicht vor**: Die Firmware stellt am Messbaustein keine Alarmgrenzen ein. | – | – | board.c:70–80, 403 |
| 0x040C | Antriebe geordnet gestoppt | info / von selbst | unverändert | Antriebe geordnet gestoppt. Wert 1: Zeitgrenze erreicht, die Arme lagen nicht ab. | Bei Wert 1: Ablage der Arme prüfen. | – | motion.c:164–167 |
| 0x0501 | Lebenszeichen von Linux fehlt | stopp / von selbst | rot | Kein Lebenszeichen von Linux seit 0,5 s. Antriebe sofort gesperrt, Arme fallen; nach 10 min aus. | 2 min warten (Neustart des Rechners). Sonst kurz drücken: aus nach 90 s. | Nicht unter die Arme greifen: Kommt Linux wieder, darf es sofort wieder freigeben. | lifecycle.c:38, 48–51; SZ 5 |
| 0x0502 | Linux hat nicht gestartet | fehler / von selbst | rot | Linux hat sich 120 s nach dem Einschalten nicht gemeldet. Der Roboter bleibt an. | Bis 5 min warten (Dateisystemprüfung), sonst kurz drücken: aus nach 10 s. | Nicht so stehen lassen: Er entlädt den Akku. | lifecycle.c:36; SZ 5b |
| 0x0503 | Frist beim Herunterfahren abgelaufen | info / von selbst | violett | Linux hat das Herunterfahren nicht innerhalb von 90 s gemeldet. Der Strom wurde trotzdem abgeschaltet. | Rechner beim nächsten Start beobachten. | – | lifecycle.c:81–84 |
| 0x0504 | Taster: Herunterfahren | info / von selbst | violett | Taster gedrückt, Herunterfahren begonnen. | Zurücktreten, bis die LED dunkel ist. | Nicht noch einmal drücken. | lifecycle.c:55 |
| 0x0505 | PMU eingeschaltet | info / von selbst | blau | PMU eingeschaltet. Der Wert soll den Neustartgrund nennen, ist aber immer 0. | – | – | app.c:54 |
| 0x0506 | PMU ausgeschaltet | info / von selbst | dunkel | PMU ausgeschaltet; Wert = Ereigniskennung der Ursache (0: Befehl von Linux). | – | – | lifecycle.c:85 |
| 0x0508 | Abschalten: Linux antwortet nicht mehr | abschalten / Neustart | violett | 10 min ohne Linux: aus. | Einschalten; kommt es wieder, Rechner prüfen. | – | lifecycle.c:66–68 |
| 0x0507 | Abschalten bei Nichtgebrauch | abschalten / Neustart | violett | Abschalten bei Nichtgebrauch (ab Werk aus). | Taster drücken. | – | lifecycle.c:41–45 |
| 0x0601 | Laden begonnen | info / von selbst | unverändert | Ladestrom über 0,3 A erkannt. **Arme werden abgelegt (bis 10 s Bewegung)**, dann Antriebe gesperrt. | Beim Einstecken zurücktreten. | Nicht am Ladeanschluss stehen bleiben. | battery.c:112–119; SZ 18 |
| 0x0602 | Laden beendet | info / von selbst | unverändert | Ladestrom seit 5 s unter 0,3 A. **Die Fahrsperre ist weg, auch wenn das Kabel noch steckt.** | Kabel ziehen. | – | battery.c:131–134; SZ 18 |
| 0x0603 | Ladestromsensor ungültig | fehler / von selbst | rot | Ladestromsensor ohne gültiges Signal, z. B. Stecker J24 locker. **Antriebe sofort gesperrt, Arme fallen**, auch wenn nicht geladen wird. | Stecker J24 prüfen (aus, Akku getrennt). | Nicht weiterfahren, wenn die Meldung kommt und geht: Die Arme fallen jedes Mal. | battery.c:98–101; SZ 15 |
| 0x0604 | Akkukapazität gemessen | info / von selbst | unverändert | Kapazität gemessen (voll bis leer). | Wert prüfen und unter „Akkukapazität“ eintragen, speichern. | – | battery.c:151–158; BAT |
| 0x0605 | Ladezustand auf „voll“ gesetzt | info / von selbst | unverändert | Akku voll erkannt, Zähler gesetzt. | – | – | battery.c:137–147 |
| 0x0701 | Einstellung geändert | info / von selbst | unverändert | Eine Einstellung wurde geändert (Protokoll nennt alten und neuen Wert). | Prüfen, wer es war: Linux-Protokoll. | – | events.c:118–128 |
| 0x0702 | Einstellungen gespeichert | info / von selbst | unverändert | Einstellungen gespeichert. | – | – | app.c:298 |
| 0x0703 | Einstellungssatz fehlt oder ungültig | fehler / von selbst | rot | Kein gültiger Einstellungssatz; es gelten die Startwerte, Antriebe gesperrt. | Werte prüfen, speichern, Kalibrierungen wiederholen. | Nicht ungeprüft speichern. | app.c:434; params.c:106–121 |
| 0x0704 | Einstellungen auf Startwerte | info / von selbst | unverändert | Einstellungen auf Startwerte (Befehl oder nach Update einzelne neue Werte). | Kalibrierung und Akkukapazität prüfen. | – | app.c:55, 300 |
| 0x0801 | Update begonnen | info / von selbst | unverändert | Update beginnt; Antriebe gesperrt. | Warten. | – | update.c:160 |
| 0x0802 | Update installiert | info / von selbst | unverändert | Update geprüft und gewählt; es folgt ein Neustart der PMU. | Warten. | – | update.c:179 |
| 0x0803 | Update bestätigt | info / von selbst | unverändert | Neues Programm bestätigt. | – | – | update.c:152 |
| 0x0804 | Update zurückgenommen | warnung / von selbst | unverändert | Neues Programm nicht bestätigt; das vorherige läuft wieder. | Grund auf der Service-Seite lesen, neu versuchen. | – | app.c:273; UPD |
| 0x0805 | Update fehlgeschlagen | warnung / von selbst | unverändert | Update abgebrochen (Wert: 1 Abbruch, 2 60 s Pause, 3 Speicher, 5 Prüfsumme, 6 kein gültiges Programm). Das alte Programm läuft weiter. | Neu versuchen. | – | update.c:148–189; UPD |
| 0x0901 | CAN-Bus gestört | warnung / von selbst | – | **Kommt mit dieser Firmware nicht vor**: Der gestörte Bus wird erkannt, aber nicht gemeldet. Sichtbar ist nur 0x0501. **[LÜCKE L39]** | – | – | can.c:56–66; Suche PMU_EV_CAN_BUS_OFF: 0 Treffer |
| 0x0902 | Selbsttest fehlgeschlagen | fehler / Neustart | – | **Kommt mit dieser Firmware nicht vor** (keine Auslösestelle). **[LÜCKE L39]** | – | – | Suche PMU_EV_SELF_TEST_FAILED: 0 Treffer |
| 0x0903 | Messwert fehlt | fehler / von selbst | rot | Messwert fehlt seit 1 s (1 Akku, 2 Systembus, 3 Motion-Bus). **Antriebe sofort gesperrt, Arme fallen.** | Aus- und einschalten; kommt es wieder, Fachperson. | Nicht weiterfahren. | monitor.c:31–35, 111 |
| 0x0904 | Aufzeichnung gespeichert | info / von selbst | unverändert | Aufzeichnung gespeichert. | Bei Bedarf unter „Aufzeichnungen“ ansehen. | – | app.c:554 |
| 0x0905 | Aufzeichnung fehlgeschlagen | warnung / von selbst | unverändert | Aufzeichnung nicht gespeichert. | Protokoll genügt meist. | – | app.c:555 |

<!-- LED unverändert bei 33 von 56; davon Stufe stopp: 11, warnung: 10 -->

Meldungen der Robotersoftware [LCM Fault Records]: E-SYS-001 Pflichtprüfung im Betrieb ausgefallen; E-SYS-002 Selbsttest nicht bestanden; E-SAFE-002 Antriebe vor dem Abschalten nicht als gesperrt gemeldet; E-PWR-xxxx PMU-Ereignis ab Stufe Fehler. Ereignisse der Stufe Stopp, auch der Not-Halt, kommen dort nicht an.

## 11. Reinigung

1. Ausschalten, LED dunkel, **Not-Halt gedrückt lassen**: Ein Druck auf den Taster beim Wischen startet sonst den Roboter [SZ 1; Z 1].
2. Außen nur mit einem trockenen oder nebelfeuchten Tuch. Keine Flüssigkeit an Taster, Not-Halt, LED-Leiste, Ladekontakte und Lüftungsöffnungen [ENT E8; Z 2]. **[LÜCKE L07, L01]**
3. Im Inneren reinigt nur eine Fachperson, stromlos mit getrenntem Akku. Rückstände auf der Platine können Schutzschwellen verschieben; im ungünstigen Fall schaltet der Roboter bei vollem Akku ab [ENT E8].
4. Kommt der Roboter aus der Kälte, warten, bis er trocken ist: Gegen Kondenswasser schützt nur das Gehäuse [ENT E8].

## 12. Transport

1. Ausschalten (Abschnitt 8), nicht mit dem Zwangs-Aus: Beim kurzen Druck liegen die Arme danach in der Ablage.
2. Arme befestigen; sie haben ohne Strom keinen Halt [ENT E4a]. Womit, ist nicht festgelegt.
3. Der Roboter rollt ausgeschaltet nicht (Selbsthemmung) [ARCH Actuator]. Gewicht, Anschlagpunkte und Zahl der Träger sind nicht festgelegt. **[LÜCKE L09, L10]**
4. Akku vor dem Transport trennen. Dafür muss der Roboter geöffnet werden (Abschnitt 14). **[LÜCKE L15]** Der Akku hat 630 Wh [AKKU]; Vorschriften für den Versand sind in den Unterlagen nicht behandelt. **[LÜCKE L34]**

## 13. Längere Lagerung

1. Ausgeschaltet versorgt der Akku weiter die Weckschaltung der PMU; der Entwurf setzt dafür 0,60 mA an, das sind rund 430 mAh im Monat, ohne das BMS [WAKE; Z 5].
2. Mit gut geladenem Akku ist das über Monate unkritisch. **Schaltet der Roboter wegen leerem Akku ab und bleibt stehen, reicht der Rest nur rund 3 bis 14 Wochen**, bis das BMS bei 27,5 V trennt [Z 5; AKKU]. Danach entlädt das BMS selbst die Zellen weiter.
3. Vor mehr als zwei Wochen Pause: laden, ausschalten, Akku trennen. Ein Trenner ist nicht vorhanden. **[LÜCKE L15]** Ein Ladezustand für die Lagerung ist nicht genannt.
4. Nach der Lagerung zuerst laden, dann einschalten. Hat das BMS getrennt, erwacht es voraussichtlich erst am Ladegerät [ENT Vorgabe BMS].

## 14. Akku tauschen (nur Fachperson [ENT E6])

1. Roboter ausschalten, Not-Halt drücken, 10 min warten, Restspannung an TP10 messen (Abschnitt 3).
2. Zuerst die Akkusicherung ausbauen, dann J2 (minus), dann J1 (plus) lösen. Kein Metallteil zwischen J1 und J2. **Die Reihenfolge „Sicherung zuletzt einsetzen“ und das Messen der Polarität sind nur ein nicht entschiedener Vorschlag** [ENT E6]. **[LÜCKE L35]**
3. Nur denselben Akkutyp einbauen: 10S7P, 36 V, 17,5 Ah, 50 A dauernd, getrennte Anschlüsse für Laden und Entladen [AKKU; REQ BAT-001 bis BAT-003].
4. **Polarität messen, bevor etwas angeschlossen wird.** Vertauschte Anschlüsse zerstören U1 und U11 und verbrennen zwei Widerstände; die Sicherung löst dabei nicht aus [ENT E6].
5. Kabelschuhe mit höchstens 2,2 Nm anziehen und mit einem zweiten Schlüssel gegenhalten [ENT E6; CON]. Kabel nach links aus der Platine führen, eng nebeneinander [ENT E6 Nachtrag, E3 Nachtrag].
6. Nach dem Einsetzen der Sicherung 5 s warten, dann einschalten [ENT E2d: rund 0,7 s].
7. **Ladestand zurücksetzen:** Die PMU übernimmt den Zählerstand des alten Akkus aus ihrem Speicher und zeigt bis zur nächsten vollen Ladung einen falschen Wert [FW battery.c:34–53]. Einen Befehl dafür gibt es nicht. Ersatz: „Akkukapazität“ auf 0 setzen und speichern; dann gelten nur die Spannungsstufen [BAT]. **[LÜCKE L36]**

## 15. Wartung und wiederkehrende Prüfungen

**Einen Wartungsplan gibt es nicht; Fristen sind nirgends festgelegt. [LÜCKE L37]** Aus den Unterlagen ergeben sich mindestens diese Prüfungen:

| Prüfung | Wie | Soll | Beleg |
|---|---|---|---|
| Not-Halt, Hardwareweg | Abschnitt 9.5 | `MOTION_ARMED_SENSE` und `MOTION_PERMIT_SENSE` gehen auf 0 | NL; SZ 17 |
| Watchdog-Hardware | Antriebe freigeben, PMU-Dienst beenden, wieder starten, Aufzeichnung zu 0x0501 als CSV laden | in der Spalte „Eingänge“ wird Bit 6 (`MOTION_ARMED_SENSE`) spätestens 1,9 s nach dem Auslöser 0. **Auf der Seite selbst ist es nicht zu sehen**; die Firmware prüft es nicht | FA FW-20; REC; SRV protocol.py:268–285 |
| Zwangs-Aus | Taster halten, Zeit messen | 4,1 bis 9,5 s, LED dunkel | WAKE; PST B12 |
| Hauptschalter trennt | nach dem Ausschalten TP6 gegen TP15 | fällt auf 0 V | PST B11 |
| LED | LED-Test | alle LEDs grün | PST B5 |
| Akkuspannung | Service-Seite gegen Multimeter an J1/J2 | Abweichung notieren | PST B3 |
| Nullpunkt Ladestrom | „Ladestrom-Nullpunkt abgleichen“ ohne Ladegerät | 1650 mV ± 50 mV | PST B6 |
| Akkukapazität | ein Zyklus voll bis Stufe 3 | Wert eintragen; **am Ende fallen die Arme** (SZ 21) | BAT Learning |
| Protokoll | „Letzte 200 Einträge laden“ | keine unerklärten Stopps | SRVR |
| Schrauben, Kabel, Stecker | Sichtprüfung stromlos; M5 höchstens 2,2 Nm mit Gegenhalten | fest, keine Scheuerstellen | CON; ENT E3 |
| Bremswiderstände und Fühler | Sichtprüfung kalt | fest, abgedeckt | CHM |

Nach dem Firmware-Update: Version auf der Service-Seite prüfen. Ein Abbruch schadet nicht; ohne Bestätigung kehrt die PMU zur alten Version zurück [UPD].

## 16. Entsorgung

Den Akku ausbauen (Abschnitt 14) und getrennt vom Gerät entsorgen; bis dahin die Kabelenden isolieren. Vorschriften und Rückgabewege nennt keine Unterlage. **[LÜCKE L34]**

## 17. Kurzfassung für andere Personen im Raum

- **Abstand halten.** Auch bei grünem Licht kann sich der Roboter jederzeit bewegen.
- **Nie unter die Arme greifen.** Sie können ohne Ankündigung fallen.
- **Gefahr? Not-Halt drücken.** Das Licht ändert sich dabei nicht.
- **Ausschalten? Taster kurz drücken und zurücktreten.** Die Arme bewegen sich noch bis zu 10 Sekunden.
- **Rauch? Ladegerät aus der Steckdose, Taster 10 Sekunden halten, Raum verlassen, 112.** Der Akku bleibt unter Spannung.

Jede dieser fünf Regeln ist nur nötig, weil der Roboter sein Verhalten nicht selbst anzeigt oder absichert (L05, L06, L15, L16, L17, L43).

## 18. Lücken: Stellen, an denen kein wahrer, sicherer und einfacher Satz möglich war

| Nr. | Lücke | Warum kein guter Satz möglich ist | Befund |
|---|---|---|---|
| L01 | Schutzart, Temperatur, Feuchte, Aufstellhöhe | nicht festgelegt | X04-08, U05-03 |
| L02 | Akkutemperatur wird nicht gemessen; Laden unter 0 °C oder über 45 °C wird nicht verhindert | nicht erkennbar, gefährlich | W14-01, U04-03 |
| L03 | Selbstständiges Laden und Verlassen der Station ist unbeaufsichtigter Betrieb, der ausgeschlossen ist | widersprüchlich | W14-02 |
| L04 | Kein Schutz gegen unbefugtes oder versehentliches Einschalten | nicht festgelegt | X04-08 |
| L05 | Taster und Ladestecker lösen eine Armbewegung bis 10 s aus, während die Person am Roboter steht; der lange Druck nimmt den Strom mitten in dieser Bewegung | gefährlich | U04-01, S02-09, B20-13 |
| L06 | Arme fallen jederzeit, auch wegen eines losen Sensorkabels; Armgewicht unbekannt | gefährlich, nicht erkennbar | F07-11, U04-04 |
| L07 | Flüssigkeit am Not-Halt-Kontakt kann ihn unwirksam machen, am Taster den Roboter einschalten | gefährlich | U05-03, F05-01, F07-02 |
| L08 | Übertemperatur 60 und 70 °C ohne Anzeige am Roboter | nicht erkennbar | T05-04, S05-04 |
| L09 | Kippen und Anheben werden nicht erkannt; Reichweite, Gewicht, Griffstellen, Abstand nicht angegeben | nicht festgelegt | X04-08 |
| L10 | Lift und Fahrwerk selbsthemmend: ausgeschalteter Roboter nicht schiebbar, Eingeklemmte nicht befreibar | gefährlich | X04-02 |
| L11 | Ladestecker XLR verwechselbar, kein Schutz gegen falsches Ladegerät beschrieben | gefährlich | X04-06 |
| L12 | Fahrsperre hängt am Ladestrom, nicht am Stecker | gefährlich | X04-01 |
| L13 | Tasterkabel ab: keine Meldung, kein zweiter Weg zum Ausschalten von Hand | nicht erkennbar | F07-02 |
| L14 | Laden mit eingeschaltetem Roboter dauert 13 h bis unendlich, solange gesperrt | zu kompliziert | U04-03, W14-02 |
| L15 | Kein erreichbarer Akkutrenner für Rauch, Störung, Lagerung, Transport | gefährlich | B08X-02, S02-08 |
| L16 | Nach dem Entriegeln des Not-Halt darf die Software sofort wieder freigeben | gefährlich | B08-03, W09-06 |
| L17 | LED zeigt weder Not-Halt noch Freigabe noch elf der zwölf Stopp-Ereignisse | nicht erkennbar | T05-04, U04-02 |
| L18 | Service-Seite und Robotersoftware dürfen unabhängig voneinander freigeben | gefährlich | W09-06, N41-01 |
| L19 | Bremswiderstände: Einbauort, Abdeckung und zulässige Berührtemperatur offen; Warnung erst bei 100 °C | nicht festgelegt | W14-04, B06X-03 |
| L20 | Nach 24,86 Tagen ohne Neustart zeigt die LED dunkel oder dauerhaft grün; ein einzelner I²C-Fehler legt die Akkumessung für Tage lahm | falsch, gefährlich | T05-02 |
| L21 | „LED dunkel“ hat mindestens fünf Bedeutungen | nicht erkennbar | S01-03, T05-02 |
| L22 | Zweiter Druck beim Start: Rechner wird 10 s später hart abgeschaltet; in den ersten Sekunden keine Rückmeldung | zu kompliziert | T05-05, N24-02 |
| L23 | Hauptschalter trennt nicht: nur „violett ohne Ende“, keine Meldung | nicht erkennbar | F01-02, F05-02 |
| L24 | Drei Paare der LED-Zustände unterscheiden sich nur in der Farbe; zwei davon sind bei Rot-Grün-Schwäche schlecht zu trennen | nicht erkennbar | X04-07 |
| L25 | Akku schwach wird am Roboter nicht angezeigt, obwohl beschlossen | nicht erkennbar | S05-04 |
| L26 | Laden wird am Roboter nicht angezeigt (als offen bekannt) | nicht erkennbar | offen im Vertrag, S05-04 |
| L27 | Bei 31,5 V fallen die Arme sofort, statt abgelegt zu werden | widersprüchlich, gefährlich | N28-01, N44-01 |
| L28 | „Startwerte“ und „Zurück“ umgehen den Schalter für Schutzgrenzen und löschen Kalibrierungen | widersprüchlich | S05-02 |
| L29 | Ladekontakte: Berührschutz, Kurzschlussschutz, Verpolung offen; Rückstrom wird verworfen | nicht festgelegt, nicht erkennbar | F07-06, B20X-03, B11-06 |
| L30 | Die PMU schaltet 90 s nach dem Druck ab, auch wenn Linux noch schreibt | gefährlich für Daten | W09-09, S01-02 |
| L31 | Grund einer Abschaltung und aktive Störung nicht angezeigt; „Fehler quittieren: erledigt“ auch ohne Wirkung | nicht erkennbar | X04-03, W14-06 |
| L32 | Ausfall des Not-Halt-Hardwarewegs und des Watchdog-Wegs bleibt unbemerkt | nicht erkennbar | B08-02, B20-06, B19X-02 |
| L33 | Quittieren und Neufreigeben durch Software beliebig oft | gefährlich | U04-05 |
| L34 | Transportrecht und Entsorgung nicht behandelt | nicht festgelegt | S02-08 |
| L35 | Reihenfolge und Polaritätsmessung beim Akkutausch nur vorgeschlagen, nicht entschieden | nicht festgelegt | S02-05 |
| L36 | Ladestand nach Akkutausch falsch, kein Befehl zum Zurücksetzen | nicht erkennbar | S02-08 |
| L37 | Kein Wartungsplan, keine Fristen | nicht festgelegt | F02-03, F03-04, F04-04; Fristen: X04-08 |
| L38 | Defekter Motion-Schalter: nach dem Wiedereinschalten LED grün, Antriebe sofort unter Spannung, kein gespeicherter Fehler | gefährlich, widersprüchlich | B05X-02, B08X-01, B20X-01 |
| L39 | Drei Ereignisse kommen nie, drei Werte sind immer 0 oder anders als beschrieben | widersprüchlich | B20-11, B01X-03, B20-09, W11-01 |
| L40 | Hängt das PMU-Programm, bleibt die LED stehen und der kurze Druck ohne Wirkung; die PMU startet nicht neu | nicht erkennbar | B20-05 |
| L41 | „Sofort stoppen“ auf der Service-Seite hält nicht: keine Sperre, keine Quittung, kein Protokolleintrag | gefährlich, widersprüchlich | N41-01, S01-04 |
| L42 | Abschaltung 10 min nach dem letzten Lebenszeichen trifft auch BIOS-Update und Neuinstallation | gefährlich für den Rechner | X04-04 |
| L43 | Der Roboter kann das Laden nicht beenden; Taster, Not-Halt und PMU-Schutz wirken nicht auf den Ladestrom | gefährlich | U04-03 |
| L44 | Im Selbsttest, bei Störung und nach einem Not-Halt im Betrieb schaltet der Roboter nie von selbst ab; fehlt die Robotersoftware, bleibt er ohne Meldung gelb (Nachtrag) | nicht erkennbar | X04-05 |
| L45 | Mit dem mitgelieferten Ladegerät fließt der Ladestrom voraussichtlich am Sensor vorbei: keine Fahrsperre (Nachtrag) | gefährlich, nicht erkennbar | X04-01 |
