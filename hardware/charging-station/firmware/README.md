# Programme der Ladestation und des Ladebausteins

**Stand 2027-01-01: mit nachgebildeter Station geprüft, auf keinem Pico gelaufen.** Beide Programme sind in MicroPython geschrieben. Der Ablauf kennt keine Anschlüsse und läuft deshalb auch hier am Rechner im Test.

| Ordner | Läuft auf | Aufgabe |
| --- | --- | --- |
| `station/` | Pico auf der [Stationsplatine](../elektronik/README.md) | erkennt HomeMY, prüft alle Sperren einzeln, schaltet Netz + und Akku +, beendet das Laden |
| `ladebaustein/` | Pico am USB des Rechners in HomeMY | meldet „die Station liefert“ und die Temperatur am Akku, gibt STOP und HOLD weiter |

Die Zahlen stehen alle in der Klasse `Werte` in [`station/ablauf.py`](station/ablauf.py). Mit `*` versehene stellt man an der fertigen Station ein.

## Aufspielen

1. MicroPython für den Raspberry Pi Pico von micropython.org laden. Taste `BOOTSEL` halten, Pico am Rechner einstecken, die Datei auf das Laufwerk ziehen.
2. `pip install mpremote`, dann im Ordner `station` oder `ladebaustein`: `mpremote cp *.py :` und `mpremote reset`.
3. Die Station meldet über USB einmal je Sekunde Zustand und Messwerte (`mpremote`), der Ladebaustein fünfmal je Sekunde seine Zeile.

**Nie den Pico der Station über USB mit einem Rechner verbinden, der an HomeMY oder an Schutzerde hängt**, solange HomeMY angedockt ist: Das verbände Lademinus und Gestell. Für den Tischversuch ein Notebook im Akkubetrieb nehmen.

## Was passiert, wenn das Programm hängt?

Der Wachhund des Pico startet es nach 2 s neu, dabei sind beide Schalter aus. Zieht jemand HomeMY vorher weg, trennt die Hardware allein (`Q5`, gerechnet nach rund 22 ms). Hängt der Ladebaustein, sind STOP und HOLD nach höchstens 2 s weg, und die Station lädt allein weiter.

## Tests

```bash
python3 -m unittest discover -s test
micropython test/pruefe_micropython.py
```

Geprüft sind 26 Abläufe, darunter: Finger, Draht und Wasser an den Kontakten schalten nie etwas ein; 1000 zufällige Störungen lassen nie länger als 30 ms Spannung ohne HomeMY; jeder einzelne defekte Schalter in der Station und jede defekte Sperre im Roboter fällt beim nächsten Andocken auf, ohne dass Spannung an offene Kontakte kommt; 54,6 V kommen nie an die Kontakte.

Nicht geprüft ist alles, was erst der echte Pico zeigt: die Genauigkeit seines Messeingangs, das Verhalten der USB-Leitung ohne Zuhörer und die Zeiten.

**Rückfallweg:** Pico herausziehen. Ohne ihn halten `R4`, `R8` und `R30` beide Schalter und das Relais aus.
