# Fahrsimulation: HomeMY in einer virtuellen Wohnung

Die echte Roboter-Software (`robot.launch.py`) fährt unverändert gegen nachgebildete Geräte durch eine Wohnung in 3D. **Nur Simulation, nie am Roboter starten.**

| Teil | Wo |
| --- | --- |
| Wohnungen, erfunden | `src/homemy_simulation/worlds/zuhause_*.json` |
| Physik mit Gewicht, Rollen und Motorrampen (MuJoCo) | `src/homemy_simulation/homemy_simulation/mujoco_world.py` |
| Gewicht und Schwerpunkt | `src/homemy_simulation/config/mass_model.yaml` |
| Startdatei | `ros2 launch homemy_bringup home_sim.launch.py` |
| Fahrten ausführen und aufnehmen | `fahrt.py`, `rekorder.py` in diesem Ordner |
| Wie mittig er durch die Türen fuhr | `tueren.py <Aufnahme>` |
| App zum Ansehen | `tools/fahrsimulation_app/` |

## Einrichten

Ubuntu 24.04 mit ROS 2 Jazzy, dazu MuJoCo 4.2.0 wie im Arm-Projekt, in einer eigenen Umgebung neben dem System-Python:

```bash
python3 -m venv --system-site-packages ~/fahrsim-venv
```

```bash
~/fahrsim-venv/bin/pip install "mujoco==4.2.0" "numpy<2"
```

Der Herstellertreiber des STL-27L wird mit `src/homemy_lidar_bringup/vendor/build_vendor_driver.sh` gebaut. Ohne MuJoCo überspringen sich die Prüfungen der 3D-Welt, alles andere läuft weiter.

## Fahren

```bash
python3 fahrt.py kartieren --lager ~/fahrsim/zuhause_1
```

```bash
python3 fahrt.py raum --ziel kueche,bad --lager ~/fahrsim/zuhause_1
```

`kartieren` spielt den Menschen am Controller, speichert Karte und Räume und merkt sich, wo der Roboter steht. `raum` startet dort neu und schickt „fahre in Raum ...“ wie die HomeMY-App. Mit `--kg` ändert sich das Gewicht, mit `--werte` die örtlichen Werte des Roboters. Jede Fahrt endet mit einer Datei für die App und einer Zeile Ergebnis.

## Was die Simulation kann und was nicht

- **Wie an Amadeus gemessen:** Motorrampen und Laufzeit der ESS23-RS.
- **Aus dem CAD:** Maße, Räder, Stützrollen, blinde Sektoren des STL-27L mit Schlitzring, hängende Arme.
- **Angenommen:** Gewichtsverteilung (35 kg, geschätzt sind 30 bis 40), Reifensteife, Haftung. Der Platz von Akku und PC ist offen.
- **Fehlt noch:** Unitree L2 (kommt mit dem Zweig `claude/l2-integration`), bewegte Menschen, Glas und Spiegel, Teppichkanten als eigene Versuche.
