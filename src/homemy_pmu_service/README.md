# homemy_pmu_service – PMU-Dienst und Service-Seite

Stand 2026-12-27: **Entwurf, nur mit der nachgebildeten PMU getestet.** Kein ROS-2-Paket; die Verbindung zur Robotersoftware stellt `src/homemy_pmu_bridge` her.

Der Dienst läuft auf dem Linux-PC des Roboters. Er ist das einzige Programm, das dort mit der PMU spricht (Vertrag, Abschnitt „Security“), sendet das Lebenszeichen und die Uhrzeit und stellt eine Service-Seite im Browser bereit. Der Mac verbindet sich mit dem Linux-PC, nicht direkt mit der PMU (Entscheidung `docs/decisions/2026-12-18-pmu-service-access-and-can-update.md`).

| | |
|---|---|
| Verantwortlich | Projektinhaber |
| Vertrag | `contracts/hardware/pmu-can-interface.md`, Tabellen `pmu-parameters.yaml` und `pmu-events.yaml` (werden zur Laufzeit gelesen, nicht abgeschrieben) |
| Simulation | `firmware/pmu-esp32/sim` (echter Firmware-Kern mit Platinennachbildung, CAN als UDP) |
| Abhängigkeiten | Python 3.10 oder neuer, PyYAML; für die Tests pytest |

## Was die Seite kann

Die Stoppknöpfe stehen fest über jedem Reiter und wirken auch mit abgelaufener Anmeldung. **Sie sind kein Not-Halt.** Kommt 1,5 s lang kein neues Bild oder antwortet die PMU nicht, zeigt die Seite „unbekannt“ und verweist auf den Stopp-Taster am Roboter.

- **Übersicht:** Zustand der PMU und der Antriebe, alle Sperrgründe im Klartext, Bitten der PMU an Linux, Messwerte (Spannungen, Ströme, Temperaturen, Energie), Verlauf der letzten Minute, Befehle (Antriebe freigeben mit Rückfrage, geordnet oder sofort stoppen, nur Räder und Lift ausschalten, Fehler quittieren, Busspannung abgleichen, LED-Test, Herunterfahren).
- **Einstellungen:** alle Einstellungen mit aktivem, gespeichertem und Startwert, erlaubtem Bereich und Einheit (V, A, °C statt mV, mA, 0,1 °C). Ändern wirkt sofort, „Speichern“ macht es dauerhaft, „Zurück zum Gespeicherten“ und „Startwerte“ setzen zurück. Schutzgrenzen fragen vor dem Ändern nach. Die PMU prüft jeden Wert selbst und lehnt Werte außerhalb des Bereichs oder gegen eine Regel ab; die Seite zeigt den Grund. Passt die Tabelle der PMU nicht zum Vertrag (Prüfsumme), ist Ändern gesperrt.
- **Ereignisse:** alle Meldungen der PMU seit dem Start des Dienstes, mit deutscher Bezeichnung; auf Knopfdruck die letzten 200 Einträge aus dem Protokoll im Speicher der PMU (auch aus Zeiten, in denen Linux nicht lief).
- **Aufzeichnungen:** Liste der gespeicherten Aufzeichnungen (Auslöser, Zeit); eine Aufzeichnung als Kurven um den Auslöser (10 s fein, 120 s grob: Spannungen, Ströme, Temperaturen) mit den Werten beim Auslöser; Download als CSV (Tabellenkalkulation, Dezimalkomma) oder Rohdaten. Die Prüfsummen werden beim Lesen geprüft. Darunter der Verlauf (kleinster, mittlerer, größter Wert je Abschnitt) als Kurven.
- **Firmware:** laufende Version; neues Programm (.bin) wählen und über das CAN-Kabel aufspielen. Der Dienst überträgt, lässt die PMU neu starten, vergleicht die Version und bestätigt erst dann. Ohne Bestätigung kehrt die PMU von selbst zur vorherigen Version zurück (`contracts/hardware/pmu-update.md`).
- **Ein-/Ausgänge:** Pegel der Eingänge und Ausgänge des ESP, Chopper-Zähler.
- **Simulation** (nur mit `--sim`): Linux-Zustand und Kennzeichen setzen, Akkuspannung, Ströme, Ladestrom und Temperaturen vorgeben, Störungen auslösen (Not-Halt-Schleife, Chopper, klemmender Schalter, Überstrom, Sicherung, abgezogener Ladestromsensor), Taster drücken.

## Starten mit der nachgebildeten PMU

Aus dem Wurzelverzeichnis des Repositorys:

```bash
cmake -S firmware/pmu-esp32/sim -B firmware/pmu-esp32/build/sim
cmake --build firmware/pmu-esp32/build/sim
firmware/pmu-esp32/build/sim/pmu_sim
```

In einem zweiten Terminal einmalig ein Passwort setzen (mindestens 10 Zeichen; gespeichert wird nur ein Hash in `~/.config/homemy/pmu-service.pw`, nie im Repository) und den Dienst starten:

```bash
cd src/homemy_pmu_service
python3 -m homemy_pmu_service set-password
python3 -m homemy_pmu_service --sim
```

Dann im Browser `http://127.0.0.1:8080/` öffnen. Eine neue PMU meldet zuerst „Einstellungssatz ungültig“ (FW-04): unter „Einstellungen“ einmal „Speichern“, dann „Fehler quittieren“; nach einer kurzen Wartezeit lassen sich die Antriebe freigeben. Das alles geht auch komplett auf dem Mac (Xcode-Befehlszeilenwerkzeuge, CMake, Python 3 mit PyYAML).

## Am Roboter ohne PMU: der Dummy

Bis es die Platine gibt, läuft der Dienst mit `--dummy` gegen die nachgebildete PMU auf demselben Rechner: Den Zustand meldet die Robotersoftware, und die Seite sagt oben rot, dass nichts geschaltet und nichts gemessen wird. Gestartet wird er mit allem anderen zusammen: [`homemy_pmu_dummy`](../homemy_pmu_dummy/README.md), [Anleitung](../../docs/runbooks/pmu-dummy.md).

## Am Roboter

```bash
python3 -m homemy_pmu_service --can can0
```

Der Dienst lauscht standardmäßig nur auf `127.0.0.1:8080`. Vom Mac aus über einen SSH-Tunnel verbinden und dann `http://127.0.0.1:8080/` öffnen:

```bash
ssh -L 8080:127.0.0.1:8080 benutzer@linux-pc
```

So geht das Passwort verschlüsselt über das Netz und die Seite ist im Heimnetz nicht offen erreichbar.

Update über die Kommandozeile (der Dienst muss dafür beendet sein, nur ein Programm spricht mit der PMU); `--no-confirm` lässt die neue Firmware unbestätigt, damit die PMU nach der Frist zur vorherigen zurückkehrt (Prüfstand, Schritt B17):

```bash
python3 -m homemy_pmu_service update --can can0 --file pmu_esp32.bin
```

**Anbindung an die Robotersoftware** (`contracts/ros/pmu-linux.md`): Der Dienst öffnet eine lokale Schnittstelle (`/run/homemy/pmu.sock` unter systemd, sonst im Laufzeitordner des Benutzers). Darüber meldet die Robotersoftware ihren Lebenszyklus-Zustand und schickt Befehle; der ROS-2-Knoten `../homemy_pmu_bridge` nutzt sie. Am echten Bus trägt das Lebenszeichen dann diesen Zustand: „Selbsttest“, solange keine Robotersoftware verbunden ist, „Fehler“, wenn sie länger als 0,5 s schweigt. `--linux-state` legt ihn fest (Prüfstand). `--poweroff-on-request` fährt Linux herunter, wenn die PMU darum bittet und keine Robotersoftware das übernimmt. Am Ende jedes Herunterfahrens (nicht beim Neustart) meldet `python3 -m homemy_pmu_service poweroff-ready --can can0` der PMU „Linux ist aus“. Vorlagen für systemd: `deployment/systemd`.

Freigeben dürfen Robotersoftware und Service-Seite (Entscheidung 2026-12-19); jeder Befehl wird mit seiner Herkunft protokolliert, die Seite zeigt, wer zuletzt freigegeben hat.

**Wirkung auf echte Hardware:** Über die Seite lassen sich die Antriebe freigeben und Schutzgrenzen ändern. Am echten Roboter nur mit einer anwesenden Person, die den Roboter beobachtet (AGENTS.md). Ohne Angabe meldet der Dienst auf dem echten Bus den Linux-Zustand „Selbsttest“; damit bleiben die Antriebe gesperrt, bis die Robotersoftware „bereit“ meldet (`--linux-state` nur für beaufsichtigte Tests). Den Linux-Zustand von der Seite aus setzen geht nur in der Simulation.

**Rückfallweg:** Dienst beenden. Ohne Lebenszeichen sperrt die PMU die Antriebe nach 500 ms (die Hardware spätestens nach 1,36 bis 1,84 s). Die gespeicherten Einstellungen bleiben unverändert; nicht gespeicherte Änderungen gelten nur bis zum nächsten Ausschalten der PMU.

## Sicherheit der Seite

Anmeldung mit Passwort (PBKDF2-Hash), Sitzungs-Cookie `HttpOnly` und `SameSite=Strict`, jede Änderung braucht zusätzlich den Kopf `X-PMU-Request` (Schutz gegen fremde Seiten), Content-Security-Policy ohne fremde Quellen, Dateizugriff nur im Ordner `static/`. Jede Änderung protokollieren Dienst (mit Absenderadresse) und PMU (Ereignis mit altem und neuem Wert).

## Tests

```bash
cd src/homemy_pmu_service
python3 -m pytest -q test
```

Stand: 37 Tests, 0 Fehler, zusammen mit Firmware und ROS-Paketen auch über `firmware/pmu-esp32/tools/alles_pruefen.sh` (dazu `test_local_api.py`: Lebenszyklus, Befehle und Herkunft, verbotene Befehle, erst Arme ablegen und dann „Fehler“, wenn die Robotersoftware schweigt, Herunterfahren auf Bitte, „Linux ist aus“). `test_protocol.py` prüft die Byte-Belegung ohne Netz. `test_with_simulated_pmu.py` startet die nachgebildete PMU und prüft über die Schnittstelle der Seite: Anmeldung und Schutz der Anfragen, neue PMU mit Fehler bis zum ersten Speichern, Einstellung ändern und Ablehnung außerhalb des Bereichs, Speichern, Freigabe der Antriebe, Sperre bei offener Not-Halt-Schleife, Sperre bei Ausfall des Lebenszeichens, Ablegen der Arme vor dem Sperren bei ausgefallener Akkumessung und leerem Akku, Einschalten mit leerem Akku abgelehnt, Warnblinken vor der Freigabe, gehaltener Taster, Laden (Sperre, Bitte an Linux, Ende ohne Freigabe), abgezogener Ladestromsensor, Protokoll aus dem Speicher der PMU, Firmware-Update mit Bestätigung, Rücknahme ohne Bestätigung, falsche Prüfsumme. Fehlt das Simulationsprogramm, werden diese Tests übersprungen (dann gilt die Prüfung nicht als bestanden).

## Grenzen

- Eine ganze Aufzeichnung über den echten Bus zu lesen dauert etwa 8 s; die Seite zeigt solange „Lese Aufzeichnung …“.
- „Arme abgelegt“ und „Stillstand“ kann nur die Robotersoftware melden. Mit festem Zustand (`--linux-state`) meldet der Dienst am echten Bus keines von beiden: Ein geordneter Stopp dauert dann die volle Höchstzeit (20 s), und ein Update geht nur, solange die Antriebe seit dem Start der PMU nicht freigegeben waren.
- Der Weg über SocketCAN ist geschrieben, aber noch nicht mit einem echten oder virtuellen CAN-Bus getestet.
- Sitzungen liegen nur im Speicher; nach einem Neustart des Dienstes neu anmelden.
