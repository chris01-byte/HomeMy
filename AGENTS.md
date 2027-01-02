# AGENTS.md

## Zweck

HomeMy ist ein ROS-2-Projekt fuer einen Haushaltsroboter. Der Standardzustand ist Simulation oder motorloser Test. Reale Hardware kann physische Wirkung haben.

## Sicherheitsregeln

1. Keine Aktoren, Motoren oder Endeffektoren ohne ausdrueckliche Freigabe einer anwesenden Person.
2. Erst Offline-, Simulations- oder motorlose Pruefung; danach nur ein begrenzter beaufsichtigter Realtest.
3. Keine Tokens, Schluessel, Zugangsdaten, Wohnungsdaten, Kamerabilder, Karten oder ROS-Bags committen.
4. Sicherheits-, Sensor-, Netzwerk- und Kalibrierungsaenderungen bleiben je Aenderung getrennt und brauchen einen Rueckfallweg.
5. Keine unbekannten Hardware- oder Konfigurationsdateien ueberschreiben.

## Kontext mit kleinem Budget

1. Zuerst `CURRENT_STATE.md` lesen.
2. Danach in `context/index.json` genau den Bereich der Aufgabe waehlen.
3. Nur die dort genannten Dateien und den betroffenen Vertrag laden; nicht pauschal `docs/` oder alle Transfers lesen.
4. Historische Evidenz nur bei einer konkreten Frage laden.
5. Nach einer Entscheidung nur die passende Status-, ADR- oder Transferdatei aktualisieren.

Der aktive Agentenkontext soll klein, aktuell und nach Themen getrennt bleiben. Lange Logs gehoeren nach `docs/archive/`, nicht in den Standardkontext.

## Transfers aus roboter_ws

- Nie ganze Pakete oder Verzeichnisse blind kopieren.
- Jeder Transfer beginnt mit Quelle, Commit, Ziel, Schnittstellenvertrag, Tests und Rueckfallweg in `integration/roboter_ws/TRANSFER_MANIFEST.md`.
- Erst die Schnittstelle stabilisieren, dann Implementierung uebernehmen.
- Echte Umgebungsdaten bleiben lokal; das Repository enthaelt nur anonymisierte oder synthetische Fixtures.

## Arbeitsweise

- Eine Branch-Aenderung hat ein fachliches Thema.
- Vor Parameteraenderungen messen oder einen klaren Test formulieren.
- Tests, bekannte Grenzen und Rueckfallweg in der passenden Dokumentation festhalten.
- `main` bleibt ein nachvollziehbar getesteter Stand.

## Mehrere Sitzungen

Fuenf Sitzungen arbeiten gleichzeitig am selben Roboter, jede auf ihrem Zweig. Regeln des Eigentuemers vom 2026-12-24 ([Entscheidung](docs/decisions/2026-12-24-several-sessions-one-robot.md)):

1. Jedes Gebiet gehoert einer Sitzung. Wuensche an ein fremdes Gebiet gehen mit Messung oder Test an dessen Sitzung, statt sie selbst einzubauen.
2. Nach jedem fertigen Baustein wird zusammengefuehrt: die anderen Zweige in den eigenen mergen, testen, hochladen und den anderen Sitzungen den Commit nennen.
3. Was fuer alle Sitzungen gilt, steht in dieser Datei und nicht nur im Chat.
4. GitHub fuehrt den Zweig nach jedem Push probeweise mit jedem der anderen zusammen (`Branches fit together`). Ist das rot, geht Zusammenfuehren vor neuer Arbeit.
5. Was fuer Amadeus und HomeMY gilt (Arm, Auftraege in Worten, Gegenstaende finden), liegt in gemeinsamen Repositorys und wird in fester Version eingebunden, nie kopiert ([Entscheidung](docs/decisions/2026-12-26-one-repository-per-robot.md)). Nach `main` kommt der gemeinsame Stand nur als Merge-Commit, nie als Squash, und nur mit einem Ja des Eigentuemers.

| Zweig | Gebiet |
| --- | --- |
| `claude/l2-integration` | `src/homemy_l2`, `hardware/l2-mount`, `tools/l2_mount`, `tools/lidar_study` |
| `claude/elegant-galileo-ymh7qq` (PMU) | `hardware/power-management-unit`, `firmware`, `deployment`, `src/homemy_pmu_service`, `src/homemy_pmu_bridge`, `src/homemy_pmu_dummy`, `src/homemy_boot_manager`, `contracts/hardware/pmu-*`, in `contracts/ros` die Dateien `lifecycle-manager.md`, `motion-control.md` und `pmu-linux.md` |
| `claude/elegant-volta-xvjv5r` (Arm) | `docs/knowledge/arm-integration.md`, `hardware/arm-body-model`, `integration/arm`, die Entscheidungen zum Arm in `docs/decisions`; die Software des Arms und des Greifers liegt im Arm-Repository |
| `claude/ladestation` | `hardware/charging-station`, `contracts/hardware/charging-station.md`, `src/homemy_docking` |
| `claude/fahrsimulation` | alles andere unter `src/`, das Uebrige in `contracts/ros`, dazu `contracts/api`, `tools/fahrsimulation*` |

Der Rest gehoert niemandem fest, zum Beispiel `ios/`, `contracts/hardware`, `docs/` und `CURRENT_STATE.md`: erst zusammenfuehren, dann klein aendern und gleich hochladen. Eine neue Sitzung traegt ihren Zweig hier und in `.github/workflows/branches.yml` ein.
