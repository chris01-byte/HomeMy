"""Läuft unter MicroPython: dieselben Programme wie auf dem Pico, eine Stunde Laden im Zeitraffer. Aufruf: micropython test/pruefe_micropython.py"""
import sys

for ordner in ('station', 'ladebaustein'):
    sys.path.insert(0, __file__.rsplit('/', 1)[0] + '/../' + ordner if '/' in __file__ else '../' + ordner)

from ablauf import LADEN, VOLL, Ablauf, licht  # noqa: E402
from ina228 import Ina228  # noqa: E402,F401
from zeilen import Wunsch, grad, zustandszeile  # noqa: E402

ablauf, t, aus, zeiten = Ablauf(), 0.0, (True, False, False, False), {}
while t < 3600:
    stark, netz, akku, relais = aus
    netz, akku = stark and netz and relais, stark and akku and relais
    t += 0.01 if t < 5 else 1.0
    r = 3.3 if t < 1.0 else 2.49 if stark else 1.395
    strom = (2.0 if t < 1800 else 1.0) if netz and akku else 0.0
    aus = ablauf.schritt(t, r, 24.0 if netz else 0.0, 42.0, strom, (41.0 if t < 1800 else 41.8) if netz and akku else 42.0 if akku else 0.0)
    zeiten.setdefault(ablauf.zustand, t)
    licht(ablauf.zustand, t)
assert zeiten[LADEN] < 2.5 and 1859 < zeiten[VOLL] < 1863 and aus == (True, True, False, True), (zeiten, aus)
w = Wunsch()
w.zeichen('want stop=1 hold=1\n', 0.0)
assert w.jetzt(1.0) == (True, True) and w.jetzt(3.0) == (False, False) and abs(grad(0.5) - 25) < 0.01
assert zustandszeile(True, 0, 1, None) == 'state supplied=1 stop=0 hold=1 ntc=none'
print('MicroPython: in Ordnung', zeiten)
