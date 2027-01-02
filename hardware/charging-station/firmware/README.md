# Programme der Ladestation und des Ladebausteins

**Stand 2027-01-02, dritte Fassung: mit nachgebildeter Station geprüft und im Nachbau des Pico am Rechner gelaufen (rp2040js mit MicroPython 1.28), auf keinem echten.** Beide Programme sind in MicroPython geschrieben. Der Ablauf kennt keine Anschlüsse und läuft deshalb auch hier am Rechner im Test.

| Ordner | Läuft auf | Aufgabe |
| --- | --- | --- |
| `station/` | Pico auf der [Stationsplatine](../elektronik/README.md) | erkennt HomeMY, prüft alle Sperren einzeln, schaltet Netz + und Akku +, misst die Temperatur am Akku, beendet das Laden |
| `ladebaustein/` | Pico am USB des Rechners in HomeMY | meldet „die Station liefert“ und die Temperatur am Akku, gibt STOP und HOLD weiter |

Die Zahlen stehen alle in der Klasse `Werte` in [`station/ablauf.py`](station/ablauf.py). Mit `*` versehene stellt man an der fertigen Station ein.

## Aufspielen

1. MicroPython für den Raspberry Pi Pico von micropython.org laden. Taste `BOOTSEL` halten, Pico am Rechner einstecken, die Datei auf das Laufwerk ziehen.
2. `pip install mpremote`, dann im Ordner `station` oder `ladebaustein`: `mpremote cp *.py :` und `mpremote reset`.
3. Die Station meldet über USB einmal je Sekunde Zustand und Messwerte (`mpremote`), der Ladebaustein fünfmal je Sekunde seine Zeile.
4. **Später ändern:** nur in den ersten drei Sekunden nach dem Einschalten. So lange hält Strg-C (oder `mpremote`) das Programm an. Danach setzt der Wachhund den Pico zurück.

**Nie den Pico der Station über USB mit einem Rechner verbinden, der an HomeMY oder an Schutzerde hängt**, solange HomeMY angedockt ist: Das verbände Lademinus und Gestell. Für den Tischversuch ein Notebook im Akkubetrieb nehmen.

## Was passiert, wenn das Programm hängt?

Der Wachhund des Pico startet es nach 2 s neu, dabei sind beide Schalter aus. Zieht jemand HomeMY vorher weg, trennt die Hardware allein (`Q5`, gerechnet nach rund 30 ms).

**Setzt die Erkennung länger als 3 ms aus**, schaltet `sperrt()` in `main.py` beide Schalter sofort aus, auch mitten in einer anderen Arbeit des Programms. Sonst öffnete die Hardware das Relais und schlösse es gleich wieder, mit 24 V dahinter. In den Flash schreibt das Programm nur, wenn alles aus ist, denn dabei ist es bis zu 0,5 s blind.

Hängt der Ladebaustein, sind STOP und HOLD nach höchstens 2 s weg, und die Station lädt allein weiter.

**Zeiten sind in beiden Programmen ganze Millisekunden.** Kommazahlen haben auf dem Pico nur 24 Bit. In der zweiten Fassung blieb die Uhr der Station deshalb nach rund 64 Stunden stehen, und mit ihr jede Grenze, die eine Zeit braucht.

## Tests

```bash
python3 -m unittest discover -s test
micropython test/pruefe_micropython.py
```

Geprüft sind 50 Abläufe, alle mit einer Uhr, die schon drei Tage läuft. Den Messpunkt rechnen die Tests aus [`schaltung.py`](../elektronik/schaltung.py), mit jedem Bauteil, das daran hängt. Darunter: Finger, Draht, zitternde nasse Hände und Metall in Flüssigkeit schalten nie etwas ein; 1000 zufällige Störungen lassen nie länger als 30 ms Spannung ohne HomeMY; jeder einzelne defekte Schalter in der Station und jede defekte Sperre im Roboter fällt spätestens bei der nächsten Prüfung auf, auch wenn HomeMY schon steht, ohne dass Spannung an offene Kontakte kommt; das Relais schließt nie auf eine stehende Spannung; 54,6 V kommen nie an die Kontakte; ein leitender Film zwischen den Kontakten hält nichts eingeschaltet, wenn jemand HomeMY wegschiebt; die Temperatur stimmt auch, wenn der Strom im Minus 130 mV abfallen lässt.

Nicht geprüft ist alles, was erst der echte Pico zeigt: die Genauigkeit seines Messeingangs, das Verhalten der USB-Leitung ohne Zuhörer und die Zeiten.

**Rückfallweg:** Pico herausziehen. Ohne ihn halten `R4`, `R8` und `R30` beide Schalter und das Relais aus.
