# Aufgabe: Wohnungen erfinden, in denen ein Haushaltsroboter geprüft wird

Ein Haushaltsroboter soll allein durch fremde Wohnungen fahren. Bisher wurde er nur in Wohnungen geprüft, die seine eigenen Entwickler
erfunden haben. Der Besitzer traut den guten Ergebnissen nicht und will Wohnungen von Leuten, die mit der Software nichts zu tun haben.
Das bist du.

**Bleib unabhängig.** Lies nichts außer diesem Ordner (`baukasten`) und deinem eigenen Entwurfsordner: keine Repositories, keine Notizen
aus dem Gedächtnis, keine Ergebnisse, keine anderen Entwürfe. Baue echte Wohnungen, wie Menschen sie bewohnen, nicht Prüfstrecken.

## Was du über den Roboter wissen darfst

Er ist rund 62 cm breit, 50 cm lang und 1,3 m hoch, dreht sich auf der Stelle (Drehkreis gut 70 cm) und rollt über Teppiche bis 1 cm und
Schwellen bis 5 mm. Beim Einrichten hat ein Mensch ihn einmal von Hand durch alle Räume gefahren; daraus hat er eine Karte. Seitdem fährt
er allein, wenn jemand sagt: „Fahre in die Küche.“ Mehr weißt du nicht, und mehr sollst du nicht wissen.

## Was du ablieferst

Sechs Wohnungen, jede als eigenes kurzes Skript in deinem Ordner: eine der Stufe `leicht`, zwei `mittel`, zwei `schwer`, eine `extrem`.

- **leicht**: aufgeräumt, viel Platz, übliche Türen.
- **mittel**: gewöhnlicher Alltag. Etwas steht herum, manches ist eng.
- **schwer**: vollgestellt, enge Stellen, einiges ist anders als beim Einrichten.
- **extrem**: So eine Wohnung gibt es, aber auch ein Mensch mit einem vollen Wäschekorb käme kaum durch.

Jede Wohnung hat vier bis acht Räume und einen anderen Grundriss als deine übrigen. Über alle sechs verteilt sollen vorkommen:

- schmale, übliche und breite Türen, auch Flügeltüren, Schiebetüren, Durchgänge ohne Tür;
- Türen, die nur halb offen stehen, und Türen, die **jetzt geschlossen** sind, obwohl sie beim Einrichten offen waren;
- viele verschiedene Möbel, auch schräg gestellte und runde, hohe und niedrige, solche mit dünnen Beinen und solche, die in der Luft enden;
- Gegenstände am Boden, wie sie im Alltag dort liegen;
- Dinge, die seit dem Einrichten verschoben, verschwunden oder dazugekommen sind (mindestens in vier deiner Wohnungen).

Nicht jeder Raum muss jetzt erreichbar sein. Ist er versperrt, gehört das zur Prüfung: Dann soll der Roboter es merken und sagen.

## Der Baukasten

`wohnbau.py` stellt Räume, Türen und rund dreißig Möbel und Gegenstände bereit; Eigenes geht mit `ding(...)` aus Quadern `q(...)` und
Zylindern `z(...)`. Lies die Kopfzeilen der Funktionen. Meter, Grad gegen den Uhrzeigersinn, x nach Osten, y nach Norden. Starte deine
Skripte mit `/usr/bin/python3.12`, nur dort läuft scipy.

```python
import sys; sys.path.insert(0, "../baukasten")
from wohnbau import *

w = Wohnung("beispiel_1", "Zwei Zimmer", "leicht", "Kurzer Satz, wer hier wohnt.")
w.raum("diele", "Diele", 0, 3.0, 0, 1.6, ziel=(1.5, 0.8, 0))
w.raum("stube", "Stube", 0, 4.2, 1.7, 5.4, ziel=(2.8, 2.9, 90))              # genau eine Wandstärke (0,10) weiter
w.raum("kammer", "Kammer", 3.1, 4.6, 0, 1.6)                                 # ohne Ziel: dorthin schickt ihn niemand
w.tuer("Stubentür", "diele", "stube", mitte=1.0, weite=0.81, auf="stube", band="west", grad=90)
w.tuer("Kammertür", "diele", "kammer", mitte=0.8, weite=0.69, auf="kammer", band="nord", grad=0)
w.sofa("Sofa", *w.wand("stube", "nord", 2.0, tiefe=0.9))                     # Rücken an der Nordwand, Mitte bei x = 2,0
w.stuhl("Stuhl", 0.6, 3.2, 30)
with w.spaeter():
    w.tasche("Einkaufstasche", 2.4, 0.35, 15)                                # steht erst jetzt da
w.verschoben("Stuhl", 0.5, -0.2, 40)
w.tuer_jetzt("Stubentür", 65)
w.speichern(".")
```

`speichern` prüft, ob alles zusammenpasst, und sagt sonst, was klemmt. Es zeichnet immer ein Bild (`<kennung>.png`, oben beim Einrichten,
unten jetzt). **Sieh dir jedes Bild an** und verbessere, bis die Wohnung aussieht wie eine echte.

Regeln der Prüfung: Zum Ziel jedes Raums mit `ziel` muss beim Einrichten ein 64 cm breites Gerät gekommen sein, und dort waren 40 cm frei
ringsum (danach darf sich alles ändern). Räume ohne Zugang bekommen `ziel=None`. Eine Wohnung braucht mindestens drei Räume mit Ziel.

Übliche lichte Weiten in Deutschland: Zimmertür 0,69 · 0,81 · 0,94 m, Kammer oder Gäste-WC 0,56 m, barrierefrei ab 0,90 m, Altbau 0,75 bis
1,05 m, Flügeltür 1,2 bis 1,8 m. `weite` meint die Öffnung ohne Blatt; ein ganz offenes Blatt nimmt 3 cm davon weg. Flure sind 0,90 bis
1,50 m breit.
