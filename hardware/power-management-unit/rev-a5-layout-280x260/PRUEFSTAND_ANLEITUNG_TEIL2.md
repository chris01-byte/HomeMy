# Prüfstand-Anleitung PMU Rev A5, Teil 2: Stufen 6 bis 10, Abbau, Bedienung, Fehler

Stand 2026-12-27. **Entwurf, noch an keiner Platine durchgeführt, keine Freigabe.** Die Meldungen der Schritte 8.17 bis 8.21 sind mit der nachgebildeten PMU durchgespielt. Reihenfolge, Regeln und Geräte stehen in [Teil 1](PRUEFSTAND_ANLEITUNG.md), Abschnitte 1 bis 3, und gelten hier genauso. Voraussetzung sind die bestandenen Stufen 0 bis 5. Sollwerte und Messkontakte: [MESSLISTE.md](MESSLISTE.md).

## 10. Stufe 6: Abgänge PC und 5 V

Quelle mit mindestens 8 A, 36 V. ESP32 läuft.

| Nr. | Schritt | Soll |
|---|---|---|
| 6.1 | Elektronische Last an `J9`, ab 4,8 A in Schritten von 0,05 A | trennt bei 5,4 bis 6,2 A nach 0,15 bis 0,24 s, 0x040A, bleibt aus. **Kommt nur durch Aus- und Einschalten des Roboters wieder** |
| 6.2 | Ebenso an `J10`, ab 1,5 A; 10 kΩ von `TP39` nach `TP14` | 1,8 bis 2,1 A; `TP39` low |
| 6.3 | Kurzschluss am Ende von 1 m Kabel an `J9`, dann `J10`; Spannung Pin 1 gegen Pin 2 am Stecker mitschreiben | tiefster Wert notieren (gerechnet −2 bis −3,5 V, kurz bis −8 V). Danach stromlos: `TP6` (+) gegen `TP11` und `TP12` viele kΩ, sonst ist der Schalter durchlegiert |
| 6.4 | **12-V-Wandler (Victron 48/12) allein am Labornetzteil.** Typenschild lesen, stromlos Minus gegen Minus messen, bei 36 V auf 12,0 V stellen, Kapazität am Eingang wie in 6.12. **Rechner und L2 bleiben hier noch ab:** Ein Fehler des Wandlers würde sie treffen. Alle Messungen mit einer Ersatzlast (elektronische Last oder 12-V-Lampen), zuerst rund 10 W, dann 85 W (7 A bei 12 V) für 30 min; mehr nur mit einem größeren Wandler | Typ beginnt mit 48/; über 1 MΩ; 11,8 bis 12,2 V, auch bei 31,5 V am Eingang und voller Last (das Datenblatt sagt es erst ab 32 V zu); aus bei rund 28 V, wieder ein bei rund 30 V. Kapazität am Eingang, Einschaltschwelle, Strom in den ersten 200 ms. Gut: nimmt frühestens 150 ms nach dem Anlegen Leistung auf und hat höchstens 1000 µF, oder höchstens 470 µF und höchstens 5 W in den ersten 150 ms. Dazu 51 V für 10 min und 35 / 36 / 42 V, danach bis 27,5 V absenken |
| 6.5 | **Entladeprobe, PC-Wandler allein:** Eingang richtig gepolt über 100 Ω auf 6,0 V laden, Netzteil ab, dann über das `J9`-Kabel mit MOSFET-Schalter und 10 mΩ kurzschließen | Strom nach 8 µs unter 8 A, sonst Schottky-Diode in die Plusleitung |
| 6.6 | **Stecken unter Spannung nachstellen,** 34 V: spannungsfrei Drähte an `C21.1` und `C21.2` löten; an `J9` 1 m Kabel, am Ende 100 µF über Schalter und 1 Ω. Widerstand schrittweise bis 0,1 Ω, Kondensator vor jedem Versuch entladen | zwischen den Drähten unter 60 V. Drähte wieder ablöten |
| 6.7 | PC-Wandler an `J9`, 42 V, Platine auf rund 60 °C erwärmt, zehn Starts | jeder Start gelingt, keine 0x040A |
| 6.8 | 5-V-Wandler an `J10` und `J11` (Labornetzteil weg), LED-Streifen, 42 V, 60 °C, zehn Starts | jeder Start gelingt; vor dem Start der Firmware höchstens 2,5 W am 5-V-Zweig. Die PMU ist nach dem Ausschalten jetzt wirklich stromlos |
| 6.9 | **Reserve der Platine:** Zuerst eine elektronische Last mit 4,8 A direkt an `J9`, ohne Wandler (entspricht 130 W hinter einem größeren Wandler), 30 min bei 31,5 V; Temperatur an `U3` messen. Danach statt der Last den Wandler mit Rechner und L2 anschließen, erst wenn 6.4 bis 6.7, 6.10 und 6.13 bestanden sind, im BIOS beide Leistungsgrenzen des Prozessors (dauernd und kurzzeitig) auf 45 W. ESP32 im Reset mit Haltedraht wie in Stufe 5 (sonst fährt die Firmware herunter), bei 36 V einschalten, unter Volllast langsam bis 31,5 V senken | keine Abschaltung, Eingangsstrom unter 5 A, Gehäuse von `U3` unter 100 °C; höchste Leistung notieren. Tiefer nur mit dem Wandler allein (6.4) |
| 6.10 | **Vor 6.7: Schutzdiode des PC-Wandlers,** allein am Labornetzteil mit 10 mA, erst Ring an Plus, dann umgekehrt | 5KP13A 14,4 bis 15,9 V, umgekehrt unter 1 V. Nach dem Einbau stehen 12 V wie vorher, die Diode bleibt kalt |
| 6.11 | **LED-Begrenzer:** erst allein am Labornetzteil mit 5 V / 3 A: 1 A Last, dann Kurzschluss am Ausgang. Nach 6.8 im Betrieb das Ende des LED-Kabels kurzschließen, `TP13` mitschreiben | 1 A läuft durch. Im Kurzschluss aus nach 3 bis 11 ms, rote LED an, bleibt aus bis zum Abschalten der 5 V. Im Betrieb bleibt `TP13` über 4,5 V und der ESP32 meldet weiter, nur der Streifen ist dunkel |
| 6.12 | **Lift-Wandler (Victron) allein am Labornetzteil.** Stromlos Minus am Eingang gegen Minus am Ausgang messen. Dann bei 36 V den Ausgang auf 23,5 V stellen, danach 33 / 36 / 42 / 47 V mit 4 A, je 10 min. Eingang langsam senken und wieder heben. **Kapazität am Eingang:** entladen, dann über 100 Ω / 10 W an 36 V legen und die Zeit bis 22,8 V messen; Zeit durch 100 Ω ist die Kapazität. Zuletzt mit beiden Liftmotoren einschalten und den Eingangsstrom aufzeichnen | über 1 MΩ; 23,3 bis 23,7 V, nie über 24 V; aus bei rund 28 V, wieder ein bei rund 30 V; Kapazität höchstens 4,7 mF, über 1 mF aufschreiben (dann kann ein plötzlicher Lastabwurf der Arme ab 60 A Räder und Lift abschalten); beim Einschalten höchstens 5 A (damit ist die Einschaltrampe gerechnet) |
| 6.13 | **Vor 6.9: Schutz im Kabel zum L2 (RUEF250).** 12-V-Wandler am Labornetzteil, ohne Rechner und ohne L2, das fertige Kabel mit RUEF250 angeschlossen. 1,5 A Last am Kabelende für 10 min, Spannung dort messen. Dann das Kabelende kurzschließen, dabei Strom und Zeit aufzeichnen und 1 min so lassen. Strom aus, 5 min abkühlen, wieder 1,5 A. Den Kurzschluss dreimal wiederholen | 1,5 A laufen durch, am Kabelende mindestens 11,8 V bei 1,1 A (gerechnet 11,84 V); ist es knapp, den Wandler auf 12,1 V stellen, ohne Last höchstens 12,2 V. Im Kurzschluss sperrt es nach rund 1 s, spätestens nach 3 s, danach unter 0,5 A; das Kabel bleibt handwarm. Nach dem Abkühlen läuft die Last wieder |

## 11. Stufe 7: Bremschopper, Motion-Schalter gesperrt

Hauptschalter aus, Netzteil A abgezogen. 5 V an `J11`, ESP32 im Reset (`J21` Pin 5 an Masse), 10 kΩ an `J14` und `J15`. Netzteil B an `J3` (plus) und `J4` (minus), 0,2 A, Überspannungsschutz 47,5 V. **Nicht an `J7`:** Dort liegt der Schalter für Räder und Lift dazwischen, und die Chopper-Schwellen wären um 0,6 bis 0,8 V falsch.

| Nr. | Schritt | Soll |
|---|---|---|
| 7.1 | `J12` abgezogen: Diodentest DT5 der Messliste, Bank am Stecker | 0,2 bis 0,4 V; 4,1 Ω. **Ohne diese Prüfung den Chopper nie schalten lassen** |
| 7.2 | Langsam auf **15 V, anhalten**: `TP27` und `TP28` gegen `TP46` | 9,7 bis 10,3 V; 2,49 bis 2,51 V. 13,5 bis 15 V heißt Regler ungeregelt; 6,7 bis 6,9 V heißt falsches Teil an `U30` |
| 7.3 | 30 V: `TP6`; `TP47` | beide unter 1 V (der Motion-Schalter sperrt rückwärts, der Schalter für Räder und Lift ist offen) |
| 7.4 | 36 V: an `J14` mit der Dekade nacheinander 1,3 kΩ, 1,0 kΩ, offen, 10 kΩ | `TP29` high, low, low, high |
| 7.5 | Langsam auf 47 V und zurück, `TP26` gegen `TP46`, `TP29` | `TP26` ein bei 42,7 bis 43,3 V, aus bei 42,1 bis 42,7 V; `TP29` höchstens 0,4 V ab 45,7 bis 46,3 V. Strom bei 46,0 V notieren |
| 7.6 | Spannungsfrei: Bank an `J12`. Netzteil B 45 V, Strom erst 0,5 A, dann bis 5 A, höchstens 1 s je Versuch | Motion-Bus bleibt bei 43 V stehen. Drain an `J12.2` unter 85 V (sonst `R320` vergrößern), Abschaltflanke an `TP26` unter 1 µs; `D60` leitet nicht |
| 7.7 | 5 A für 60 s (rund 107 W je Widerstand, Nennlast) | `D61` höchstens 25 K über der Umgebung (sie leitet bei jedem Abschalten kurz); Abbruch bei 75 °C am Widerstand |
| 7.8 | Kurze Stöße mit voller Leistung: Energie steigern, zwischen zwei Versuchen mindestens 60 s, beide Widerstände unter 40 °C | höchstens 500 J je Versuch: mit 8 A Quellenstrom (344 W) 1,45 s; mit einer Quelle ab 12 A 1,10 s bei 43 V, 1,00 s bei 45 V, 0,96 s bei 46 V (10,5 / 11,0 / 11,2 A) |
| 7.9 | Mit den echten Fühlern: 5 A dauernd, bis der Fühler an `J14` abschaltet | `TP29` low bei 82 bis 86 °C am Widerstand; Zeit notieren. Abbruch bei 90 °C |
| 7.10 | Nur Fachperson, 46 V mit angeschlossener Bank: Netzteil B **über die Schottky-Diode** an `J3`, 42 V, höchstens 3 A; dann 4,7 mF mit 52 V über 0,3 Ω zuschalten | Bus erreicht kurz 46,2 bis 47,8 V, `TP29` geht low, der Chopper arbeitet weiter |

## 12. Stufe 8: Motion-Schalter und Schalter für Räder und Lift, ohne Antriebe (eigene Freigabe)

**Voraussetzungen:** Stufen 0 bis 7 bestanden und durchgesehen, Freigabe erteilt, eine Person am Netzteil. `J3` bis `J8` frei und isoliert, Bank an `J12` mit echten Fühlern an `J14` und `J15` (10-kΩ-Widerstände entfernt), **echter Stopp-Taster an `J22`, keine Brücke**. Netzteil A 36 V / 3 A, 5 V vom Labornetzteil an `J11`, `J9` und `J10` leer. Dienst mit `--linux-state READY`; diese Angabe nur hier und in Stufe 9. Weil keine Robotersoftware „Arme abgelegt“ meldet, dauert ein geordneter Stopp immer 20 s.

| Nr. | Schritt | Soll |
|---|---|---|
| 8.1 | Stromlos `TP10` gegen `TP15` (W3) | über 5 kΩ, sonst Kurzschluss suchen |
| 8.2 | `J22` offen, einschalten, 10 s warten | `TP9`, `TP10` und `TP47` unter 1 V |
| 8.3 | `J22` schließen, warten, bis kein Sperrgrund mehr steht, „Antriebe freigeben“ | 2 s Warnblinken, dann blinken die Enden des Streifens; `TP10` steigt in 27 bis 54 ms auf 36 V, `TP47` bleibt dabei unter 3 V; danach `TP48` high und `TP47` nach höchstens 0,6 s in 20 bis 35 ms auf 36 V. Erst jetzt meldet die Seite „freigegeben“ und „Räder und Lift: Strom an“; Strom dabei unter 12,5 A; `R7.1` gegen `TP9` und `R605.1` gegen `TP47` über 10 V mit einem batteriebetriebenen Multimeter (ein Differenztastkopf belastet die Leitung und zeigt 1 bis 2 V weniger) |
| 8.4 | **Stopp-Taster drücken**, Kontakt, `TP42`, `TP21`, `TP48` mitschreiben, beim zweiten Mal `TP10` und `TP47` | `TP42` low nach 1,5 bis 4,0 ms, `TP21` und `TP48` höchstens 10 µs später, `TP41` low; 0x0406. Fällt `TP21` erst nach 10 ms oder später, hat nur die Firmware gesperrt: **abbrechen** |
| 8.5 | **Watchdog:** freigeben, Dienst beenden | 0x0501 nach 0,5 s, `TP21` low; `TP41` low 1,85 bis 2,35 s nach dem letzten Lebenszeichen |
| 8.6 | **Jede Löschleitung:** je neu freigeben, dann `TP22`, `TP23`, `TP43` über 330 Ω und `TP29` über 2,2 kΩ kurz an `TP16` | `TP21` low in weniger als 1 ms, `TP41` bleibt danach low; 0x0402, 0x0403, 0x0407, 0x0404 |
| 8.7 | **Überstrom mit Messstrom** (Zelle wie 5.5): 3,9 kΩ an `C11.1`, Draht an `C11.2`; danach 47 kΩ an `C12.1`, Draht an `C12.2`; danach wieder ablöten | `C11`: aus nach 0,11 bis 0,21 s, 0x0402. Mit 3 kΩ zusätzlich kein 0x0402; der Messstrom täuscht dann 47 A vor, deshalb sind 0x0204 nach 1 s und ein geordneter Stopp nach 21 s richtig. `C12`: sofort aus, 0x0402; mit 68 kΩ zusätzlich bleibt es ein |
| 8.8 | 33 kΩ parallel zu `R63` (`R63.1` nach `R63.2`) bei 36 V | `TP22` low, Freigabe gelöscht |
| 8.9 | 33 Ω / 50 W an `J3`–`J4`, freigeben, „Busspannung abgleichen“, geordnet stoppen, speichern (geht nur bei gesperrten Antrieben). **33 Ω spannungsfrei wieder abnehmen** | **Gegenprobe von Hand:** Akku, Systembus und Motion-Bus auf der Seite je höchstens 0,3 V neben dem Multimeter; Motion-Strom bei gesperrten Antrieben 0 ±0,5 A; Temperaturen gleich Raum ±5 K |
| 8.10 | Fühler an `J15` durch die Dekade ersetzen: 1,6 kΩ (rund 72 °C), dann 1,3 kΩ (rund 79 °C); danach `J14` abziehen | 0x0305; 0x0307 und geordneter Stopp; 0x0404 sofort. Quittieren geht erst, wenn der Fühler steckt oder der Motion-Bus leer ist |
| 8.11 | „Geordnet stoppen“ | 20 s Zustand „stoppt geordnet“, dann 0x040C mit Wert 1 |
| 8.12 | **Abbruch auf einen Kurzschluss, begrenzte Energie:** 22 mF an `J1`/`J2`, geladen über Netzteil A; 1 Ω / 100 W an `J3`–`J4`; freigeben | 0x0410, Gate schließt bei rund 15 A, noch in der Rampe; ohne Quittung keine neue Freigabe. **Danach die 22 mF entladen, 22 mF und 1 Ω entfernen,** sonst misslingen alle folgenden Schritte |
| 8.13 | Aus- und einschalten, **nicht freigeben** (danach lehnt die PMU Updates ab), Prüffassung 0.99.0 aufspielen. Je mit offenem Gate eine Taste an `J21`: `c` (Absturz), `r` (Neustart), `h` (Regelaufgabe hängt); `TP21`, `TP34`, `TP6` mitschreiben | `c`: `TP21` low, bevor der Absturzbericht erscheint. `r`: `TP21` low mit den ersten Befehlen des neuen Starts, spätestens nach 0,5 s. `h`: `TP21` low durch den Hardware-Watchdog nach höchstens 1,84 s, Neustart nach 2 s. `TP34` nie mit Puls. `TP6` bleibt an. Nach dem Neustart keine Freigabe von selbst. `c` und `h` zusammen höchstens zweimal, sonst 0x0509 und Herunterfahren; dann `J21` Pin 5 kurz an Masse |
| 8.14 | Aus- und einschalten, nicht freigeben, **Betriebsfassung aufspielen, Version prüfen.** Dann bei gesperrten Antrieben 1 kΩ / 2 W von `TP6` nach `TP10` | nach 5 s 0x0408, Hauptschalter öffnet. Brücke weg, neu starten, „Defekt Motion-Schalter löschen“ |
| 8.15 | 1 kΩ / 2 W von `TP2` nach `TP6`, dann herunterfahren | 0x040D, Streifen rot („Akku trennen“). Brücke weg, `J21` Pin 5 kurz an Masse (der Taster allein genügt nicht), Taster kurz, „Defekt Hauptschalter löschen“ |
| 8.16 | Nach einem Stopp die Spannung an `TP10` und `TP47` aufzeichnen | je Zeit bis 12 V und bis 5 V notieren |
| 8.17 | **Nur Räder und Lift aus** (Knopf auf der Seite) bei freigegebenen Antrieben; `TP48`, `TP47`, `TP10` mitschreiben. Danach „Antriebe freigeben“ | `TP48` sofort low, `TP47` fällt, `TP10` bleibt auf 36 V; 0x041B, Zustand „nur Arme, Räder und Lift aus“. Nach dem Warnblinken kommt `TP47` wieder |
| 8.18 | **Überstrom mit Messstrom** (Zelle wie 5.5): 3,9 kΩ an `C612.1`, Draht an `C612.2`; danach 47 kΩ an `C613.1`, Draht an `C613.2`; danach wieder ablöten | `C612`: `TP47` weg nach 10 bis 23 ms; mit 3 kΩ zusätzlich bleibt er an. `C613`: sofort weg; mit 68 kΩ zusätzlich bleibt er an. Jedes Mal 0x0418, `TP10` bleibt noch 20 s auf 36 V (geordneter Stopp), dann alles aus. Neue Freigabe erst nach „Fehler quittieren“ |
| 8.19 | Bei freigegebenen Antrieben `TP49` über 1 kΩ kurz an `TP16` | wie 8.18. Bleibt die Meldung aus, liest der ESP32 den Fehlerausgang nicht: **abbrechen** |
| 8.20 | **Klemmender Schalter:** 100 Ω / 10 W von `TP10` nach `TP47`, freigeben. Danach ohne den Widerstand freigeben, ihn bei offenem Motion-Schalter anlegen (nur mit isolierter Klemme) und „Nur Räder und Lift aus“ drücken. **Widerstand wieder abnehmen** | keine Freigabe, 0x041A. Im zweiten Fall geht nach 0,3 bis 2 s alles aus, 0x041A. Nach „Fehler quittieren“ ohne den Widerstand gelingt die Freigabe |
| 8.21 | **Arme behalten Strom ohne Rechner:** `arms_hold_max_min` auf 10 stellen, nicht speichern. Dienst ohne `--linux-state` und zwei weitere Fenster starten (Befehle unten), freigeben, dann alle drei Programme auf einmal beenden oder den CAN-Stecker ziehen; `TP48`, `TP47`, `TP21`, `TP10` mitschreiben. Noch einmal mit `data: false` im letzten Befehl | Mit `true`: nach 0,5 s `TP48` low und `TP47` fällt, `TP21` und `TP10` bleiben; 0x050C, Streifen rot, seine Enden blinken gelb. Nach dem Neustart des Dienstes „Arme halten ohne Rechner“, eine Freigabe wird abgelehnt; „Sofort stoppen“ beendet es. Mit `false`: nach 0,5 s alles aus, 0x0501. Danach `arms_hold_max_min` wieder 0 |

Befehle für 8.21, jeder in einem eigenen Fenster mit geladener ROS-2-Umgebung:

```bash
cd src/homemy_pmu_service && python3 -m homemy_pmu_service --can can0 --api-socket /tmp/pmu.sock
```

```bash
cd src/homemy_pmu_bridge && python3 -m homemy_pmu_bridge.node --ros-args -p socket_path:=/tmp/pmu.sock -p fixed_lifecycle_state:=READY
```

```bash
ros2 topic pub -r 10 /arm/frei std_msgs/msg/Bool "{data: true}"
```

## 13. Stufe 9: Strom, Wärme, Kurzschluss (Fachperson, eigene Freigabe)

- **Aufbau (Vorschlag, von der Fachperson zu bestätigen):** Die Platine läuft an Netzteil A mit 36 V. Der hohe Strom kommt aus einer **potentialfreien** Quelle mit wenigen Volt, die den Plusweg von `J1` nach `J3` durchströmt, in einem zweiten Lauf den Rückweg von `J4` nach `J2`. So genügen statt 1800 W rund 250 W. Alle Teile dieser Quelle liegen dabei an 36 V.
- **Bei 10 A, zuerst:** Spannung über den Lötstellen: `TP1`–`TP3` höchstens 1,5 mV, `TP4`–`TP2`, `TP6`–`TP7` und `TP8` gegen die Fahne von `Q7` je höchstens 3 mV (jedes Milliohm mehr sind 10 mV, bei 50 A 2,5 W). `R32.1`–`R32.2` 38 bis 48 mV, `R31.1` rund 0,22 V, `TP25` rund 0,117 V, `C31.1` 1,24 V, `C13.1` rund 0,6 V, Gate-Source jedes Leistungs-MOSFETs über 9 V (Multimeter). Spannungsabfall Motion-Schalter zu Hauptschalter rund 2,1; unter 1,5 sind wahrscheinlich Typen vertauscht.
- **Abgleich Motion-Strom** an zwei Punkten bei 5 und 12 A gegen den INA228 („Motion-Strom: Empfindlichkeit“ und „Nullpunkt“), speichern. INA228 bei 1, 5, 10 und 25 A gegen ein Referenzgerät: ±1,5 %.
- **Erwärmung:** „Akkustrom: Stopp über“ befristet auf 56 A stellen, sonst stoppt die Firmware bei 50 A nach 2 s. 20, 30, 40, 50 A je bis zur Beharrung im eingebauten Zustand, Luft an der Platine höchstens 40 °C. Messen: `TH20`, `TH21`, `RSH1`, `RSH2`, `Q7`, `J1` mit Kabelschuh und Kappe, Stelle 276 | 60. **Abbruch bei 110 °C.** Danach 57 A, höchstens 2 s, dann stoppt die Firmware: Zwischen 50 A und 58 bis 66 A schützen nur die Fühler und die Firmware, `Q11` kommt dafür zu spät. Mit den Messwerten Temperaturstufen und Dauerstrom festlegen. **Bis dahin höchstens 35 A Dauerstrom**, ohne Temperaturfühler am Akku höchstens 10 A.
- **Kurzschlussversuche** brauchen einen eigenen, geprüften Plan mit begrenzter Energie. Zu messen sind: Zeit von 50 mV an `RSH2` bis zum Abfall des Gates (gerechnet 2,7 bis 5 µs), Flanken an `TP8` (unter 50 V/µs), `TP6`, `J9`, und ob Rechner und 5 V weiterlaufen. Danach entscheiden, ob `C4` auf 22 nF geändert wird.
- **Schalter für Räder und Lift:** Last von 10 A an `J7`: `TP10` gegen `TP47` höchstens 80 mV. Dann 14 A bis zur Beharrung: `Q601` und `RSH3` unter 110 °C (gerechnet 102 und 104 °C bei 40 °C Luft, zugleich 50 A im Hauptpfad). Kurzschluss hinter `J7` nach demselben Plan mit begrenzter Energie, am Stecker und am Ende von 0,5 und 1 m Kabel: Differenztastkopf an `C608.2` gegen `TP15`, **nie unter −25 V** (Grenze −30 V, gerechnet höchstens −25 V); Spannung zwischen `TP10` und `C608.2` unter 80 V; aufschreiben, ab welcher Kabellänge `TP10` dabei auf 36 V bleibt (gerechnet ab 0,5 m).

## 14. Stufe 10: Akku (eigene Freigabe)

1. Ablesen und aufschreiben: Sicherung im Akku (60 A, mindestens 58 V Gleichspannung), Akku- und BMS-Daten. Ohne diese Angaben kein Anschluss.
2. Schritt 5.8 (Schutzdiode am Akkueingang) noch einmal.
3. Akku getrennt: Kabelschuhe an `J1` und `J2` **einmal** montieren, Durchgang und Polung bis zum Akkustecker messen, Kappen auf. Danach nicht mehr lösen. Hin- und Rückleiter eng zusammen führen.
4. Mit Zustimmung des Projektinhabers und eigener Sicherung (15 bis 20 A, über 60 V Gleichspannung): Induktivität der Akkuleitung (erwartet 0,6 bis 2,2 µH), Spannungseinbruch des Akkus nach 10 ms und 1 s bei 10 A. Den Innenwiderstand in die Einstellungen eintragen.
5. **Vor dem ersten Anstecken Spannung und Polung an der Akkuseite des Steckers messen** und mit der Kabelseite aus Nr. 3 vergleichen: Der Eingang ist nicht verpolfest. Dann anstecken; die Trennstelle ist der Akkustecker und muss **jederzeit in Reichweite** sein. `TP1` gegen `TP15`: Akkuspannung, richtige Polung. 3 s warten, Taster.
6. **Geladen wird nur am Akku bei ausgeschaltetem Roboter.** Am Roboter bleibt die Ladeleitung ab, bis das Projekt Ladestation sie freigibt.

## 15. Abbauliste

Vor dem Einbau und vor jedem Versuch mit Antrieben abhaken:

- [ ] 10-kΩ-Widerstände an `J14` und `J15` entfernt, echte Fühler stecken. **Ein vergessener Widerstand an `J14` macht die Bremsbank ohne Übertemperaturschutz.**
- [ ] Brücke an `J22` entfernt, echter Stopp-Taster steckt und ist erprobt (8.4)
- [ ] Sperrdraht an `R29.1`, Draht `TP14`–`TP33`, Brücken an `R63`, `TP6`–`TP10`, `TP2`–`TP6`, `TP10`–`TP47` entfernt
- [ ] Lasten an `J3`–`J4` (33 Ω, 1 Ω), 22 mF an `J1`, 10 kΩ `TP39`–`TP14`, Brücken an `J21` entfernt
- [ ] Widerstände und Drähte an `C4`, `C5`, `C11`, `C12`, `C21`, `C612`, `C613` abgelötet; übrige Messdrähte abgelötet oder einzeln isoliert, Zahl stimmt mit 0.9 überein
- [ ] Betriebsfassung der Firmware, nicht 0.99.0; Version aufgeschrieben
- [ ] „Frist für die Bestätigung neuer Firmware“ 120 s, „Anzahl LEDs“ für den echten Streifen, „Akkustrom: Stopp über“ 50 A, `arms_hold_max_min` 0, übrige Grenzen auf Startwert, gespeichert; Einstellungen notiert
- [ ] Dienst startet ohne `--linux-state`
- [ ] Netzteil an `J11` ab, 5-V-Wandler angeschlossen

## 16. Bedienung in Kürze (gleicher Text für Aufkleber und Anleitung)

> **Kurz drücken:** Ein- oder Ausschalten. Beim Ausschalten bewegen sich die Arme noch bis zu 20 Sekunden.
> **Halten:** nach 3 Sekunden blitzt der Streifen violett. Hört das Blitzen nach 5 Sekunden auf, loslassen: Der Roboter geht aus, sobald die Arme liegen. Wer weiter hält, trennt hart, und die Arme können fallen.
> **Sofort anhalten: Stopp-Taster.** Die Arme können dabei fallen.
> **Streifen blinkt gelb:** Die Antriebe werden freigegeben oder sind es. Abstand halten.

Außerdem: Nach dem Anstecken des Akkus 3 s warten. Nach einem Fehlstart 6 s. Unter rund 33,7 V kann das Einschalten ausbleiben, dann zuerst laden. Geht der Roboter auch nach 25 s Halten nicht aus, Akku trennen. Geht nur der Rechner aus, hilft Aus- und Einschalten.

## 17. Vor Schritt 2 der Arm-Regel: vier Versuche

**Mit der A5 verlieren Räder und Lift ohne Rechner immer den Strom, freie Arme behalten ihren, auch in der Fahrt** ([Vertrag](../../../contracts/hardware/pmu-arms-hold.md); ausgeschaltet, `arms_hold_max_min` = 0). **17.1 ist seit dem 2026-12-31 bestanden.** Dauerhaft eingeschaltet wird es trotzdem erst, wenn auch 17.3 bestanden ist ([Bedingungen](../../../contracts/hardware/pmu-arms-hold.md#before-it-is-switched-on-at-the-robot), [Entscheidung](../../../docs/decisions/2026-12-25-arms-go-down-first.md)). Versuch 17.2 ist damit überholt. 17.1 und 17.2 ohne PMU und ohne Roboterarm, 17.3 und 17.4 am ganzen Roboter. Alle nur mit ausdrücklicher Freigabe und einer anwesenden Person, die den Strom sofort wegnehmen kann.

| Nr. | Versuch | Soll |
|---|---|---|
| 17.1 | **Ein RS00 und ein RS02, einzeln auf dem Tisch,** mit `python3 tools/haltetest --lang` aus dem Arm-Projekt (Zweig `claude/haltetest-lang`, Commit `e264063`), höchstens 1 Nm, etwa 20 min je Motor: 1 min schweigt das Programm bei gestecktem Kabel, 10 min ohne USB-Kabel, zehn kurze Aussetzer. Ohne Kabel verliert auch der Adapter seinen Strom, wie bei einem ausgeschalteten Rechner | Beide Motoren: nach jeder Lücke noch in Betrieb und höchstens 1° neben der Stellung, an der Hand genauso fest, nie über 1 Nm. Lässt einer auch nur einmal los, bleibt `arms_hold_max_min` auf 0. **Bestanden am 2026-12-31** ([Bericht](../../../docs/archive/2026-12-31-haltetest-rs00-rs02.txt)): Beide hielten jedes Mal, höchstens 0,13° daneben. Das Moment meldeten sie selbst mit 0,94 Nm (RS00) und 1,03 Nm (RS02); das sind beim RS02 3 % über dem Soll, ohne Grenze wären es 3,6 Nm. Ein erster Lauf des RS00 brach beim achten Aussetzer ab, weil der Rechner das USB-Board nicht mehr sah. Nicht geprüft: Last, warme Motoren, mehrere Motoren an einem Bus |
| 17.2 | **Räder und Lift.** Am Tisch gemessen (2026-12-26, [`tools/radmotortest`](../../../tools/radmotortest/README.md)): Mit Drehzahlbefehlen dreht ein ESS23-RS ohne Signal weiter. **Entfällt, solange das Fahrprogramm Drehzahlen befiehlt** (`contracts/ros/motion-control.md`). Sonst: der Roboter aufgebockt, Räder frei, Lift ohne Last in der Mitte. Bei langsamer Bewegung: Fahrprogramm mit `kill -9` beenden, USB-Stecker ziehen, Rechner hart ausschalten, je zehnmal. Der Strom der Motoren bleibt an; am Motor stecken Strom und Daten in einem Stecker | Alles steht in höchstens 0,5 s; Zeit aufschreiben |
| 17.3 | **Arme halten ohne Rechner.** Erst nach 17.1 und 8.21, wenn die Arme `arm/frei` melden und sich nach einem Neustart ablegen lassen. Roboter aufgebockt, Arme abgestützt, Not-Halt in Reichweite. Auf der Service-Seite `arms_hold_max_min` auf 10 stellen. Arme frei, Räder drehen langsam: Rechner hart ausschalten, zehnmal, einmal davon 10 min warten. Dann einmal, während ein Arm greift. **Die Temperatur der Armmotoren vorher und nach den 10 min aufschreiben:** Warm und unter echter Last hat sie Versuch 17.1 nicht geprüft | Frei: Räder und Lift nach 0,5 s ohne Strom, Arme halten, Lichtstreifen rot mit blinkenden Enden; nach dem Neustart legen sie sich ab, dann sperrt die PMU. Beim Greifen: alles aus, der Arm fällt |
| 17.4 | **Wie weit rollt er nach dem Abschalten?** Gilt für jeden Not-Halt, auch ohne die Arm-Regel: Nach dem Abschalten laufen die Motoren weiter, bis die Kondensatoren leer sind. Roboter aufgebockt, Räder mit 0,1 m/s, Arme abgelegt. Je fünfmal: Not-Halt drücken; Rechner hart ausschalten. Zeit bis zum Stillstand mit Video oder Encoder messen, dazu die Spannung an `J7`. Danach am Boden mit 2 m freiem Weg, zuerst mit hängenden, dann mit angewinkelten Armen ohne Last. **Eine Person hält ihn dabei gegen Kippen nach vorn,** nie mit gestreckten Armen: Beide gestreckt mit je 0,85 kg kippt er gerechnet schon ab rund 0,1 m/s | Aufschreiben: Zeit, Weg und wie schnell die Spannung fällt; in der Fahrt muss sie nach 0,3 s mindestens 3 V unter dem Motion-Bus liegen, im Stand alle 2 s um 0,4 V fallen, sonst hält die PMU den Schalter für defekt. Gerechnet 0,02 bis 0,08 s Nachlauf mit eigenem Schalter (vorher 0,1 bis 0,4 s). Die Simulation nimmt den ungünstigsten Fall an, 1,4 s und 14 cm. Über 0,5 s: Schutzabstände der Navigation prüfen, bevor er frei fährt |

## 18. Wenn etwas nicht geht

| Beobachtung | Prüfen |
|---|---|
| Keine Ausgabe an `J21` | 3,3 V an `TP14`; TX und RX vertauscht; Adapter auf 3,3 V |
| esptool findet den ESP32 nicht | Brücke Pin 4 nach Pin 1 schon beim Neustart gesteckt; dann erst Pin 5 |
| 0x0903 mit Wert 1 | Strommessung antwortet nicht: 3,3 V an `U11`, `R226`, `R227` |
| Kein CAN | 1 Mbit/s, 60 Ω zwischen CAN_H und CAN_L, Belegung `J16` |
| Seite meldet „Tabelle passt nicht“ | Firmware und Dienst aus demselben Commit |
| Alles dunkel nach dem Tastendruck | 3 s nach dem Anlegen gewartet? Spannung über 33,7 V? Sperrdraht an `R29.1`? |
| 0x0419, Räder und Lift ohne Spannung | `TP48` high? Sonst Freigabe: `U602`, `R620`, `R621`. `TP48` high, `TP47` 0 V: `U601`, Bootstrap `C608`, Gate `R605.1` gegen `TP47` |
| Neustart in Schleife | Ausgabe an `J21` sichern, nach Stufe 1 neu aufspielen |
| Hauptschalter geht beim Update-Neustart aus | abbrechen: Die Haltefunktion von `ESP_MAIN_HOLD` wirkt nicht wie erwartet |
