# homemy_way_search

Die zwei langsamen Schleifen der Wegsuche an engen Stellen, als übersetztes Programm: wie viel Platz der Umriss von HomeMY an jeder Stelle und in jeder Richtung hat, und der günstigste Weg hindurch. Die Regeln und ihre Gründe stehen in `src/homemy_navigation/homemy_navigation/true_shape.py`.

Stand: nur in der Simulation gelaufen. Das Paket kennt kein ROS, keinen Sensor und keinen Motor.

**Warum es das gibt:** In Python dauerte eine Suche auf langsamen Rechnern 1 bis 6 Sekunden. So lange fuhr HomeMY mit dem weiter, was er zuletzt gehört hatte. Übersetzt braucht sie ein Drittel bis ein Fünftel der Zeit, und die Laserbilder werden währenddessen weiter ausgewertet.

**Ohne das Paket** rechnet `homemy_navigation` dieselben Regeln in Python: langsamer, nicht anders. `HOMEMY_WAY_SEARCH=numpy` erzwingt das, `HOMEMY_WAY_SEARCH=<Datei>` nimmt eine bestimmte Bibliothek.

Die Bibliothek trägt eine Versionsnummer. Passt sie nicht zum Python-Teil, etwa weil nach einer Änderung nur ein Teil neu gebaut wurde, rechnet er ebenfalls in Python.

**Prüfung:** `src/homemy_navigation/test/test_compiled_search.py` übersetzt die Quelle und vergleicht beide Fassungen in erfundenen Engstellen: gleicher Platz an jeder Stelle, und ein Weg, der überall frei ist und nicht mehr kostet als der aus Python.
