# HomeMY Simulator, die App zur Fahrsimulation

Eine Webseite mit 3D-Ansicht: spielt aufgenommene Fahrten ab, zeigt die Logs passend zur Zeit und den laufenden Arbeitsstand. Sie rechnet nichts selbst. Was sie zeigt, stammt aus der Aufnahme von `tools/fahrsimulation/rekorder.py`.

| Datei | Inhalt |
| --- | --- |
| `index.html`, `stil.css` | Aufbau und Aussehen, Handy und Rechner, hell und dunkel |
| `szene.js` | Wohnung, Roboter, Laserpunkte, Karte, Weg (three.js) |
| `app.js` | Wiedergabe, Kurven, Logs, Arbeitsstand aus der Datenbank der Seite |
| `daten/modell.json` | HomeMY aus dem CAD, 88 000 Dreiecke, `base_footprint`, Meter. Farbe je Teil in `farbe`; `stoff: true` bezieht es mit Gewebe (Turm, Deckel, Glocke). `arm` enthält die Glieder eines Arms mit ihren Achsen, der linke ist das Spiegelbild |
| `daten/zuhause_*.json` | die Wohnungen, geschrieben von `app_daten.py` aus denselben Dateien, mit denen auch die Physik rechnet; jede Fahrt nennt ihre |
| `daten/fahrten.json`, `daten/fahrten/` | Liste und Aufnahmen, nicht im Repo. Nennt ein Eintrag seinen `ort`, gliedert die App danach. Eine Wohnung, die nicht ins Repo gehört, liegt neben ihren Aufnahmen; die Fahrt nennt sie dann `fahrten/<Name>` |
| `symbol.png` | Programmsymbol, wenn die App auf dem Rechner installiert ist |
| `eine_datei.py` | packt alles in eine HTML-Datei zum Doppelklicken, ohne Internet |
| `lib/holen.sh` | holt three.js 0.147.0 von npm und prüft die Prüfsummen |

Das Modell setzt zusammen, was bisher nur einzeln lag: STEP vom 20.11.2026 mit neuem Rad (rechts gespiegelt), Schlitzring, schmale Glocke, Turmsegment mit L2 und beide Arme in Ruhehaltung.

Bewegt ein Programm einen Arm (`fahrt.py --arm-programm left:mug`), nimmt der Rekorder dessen Gelenke auf, und die App zeigt ihn mit dem Gegenstand: vor dem Greifen auf dem ersten Tisch, danach in der Hand, zuletzt auf dem zweiten.

Ansehen auf dem eigenen Rechner, nachdem `lib/holen.sh` gelaufen ist und eine `daten/fahrten.json` da ist (leer: `[]`):

```bash
python3 -m http.server --directory tools/fahrsimulation_app 8000
```

Als eigenes Programm: in der Claude-Desktop-App öffnen, oben links „Als Programm installieren“. Ohne Claude, als einzelne Datei:

```bash
python3 tools/fahrsimulation_app/eine_datei.py "HomeMY Simulator.html"
```

Der Arbeitsstand erscheint nur in der veröffentlichten Fassung, weil er aus deren Datenbank kommt: `stand/jetzt`, `stand/gesamtbild` (wie weit jedes Teil des Roboters ist), `stand/schritte`, `stand/fragen` und `protokoll/*`.
