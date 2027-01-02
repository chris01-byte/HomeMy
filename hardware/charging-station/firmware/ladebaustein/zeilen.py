"""Zeilen zwischen dem Ladebaustein und dem Rechner (src/homemy_docking/homemy_docking/module_link.py). Kennt keine Anschlüsse.

    vom Rechner   want stop=0 hold=1
    zum Rechner   state supplied=1 stop=0 hold=1 ntc=23.4
"""
import math

GILT_MS = 2000                                                      # so lange gilt ein Wunsch, den niemand wiederholt


class Wunsch:
    """STOP und HOLD, so wie der Rechner sie zuletzt gewünscht hat. Schweigt er, gilt keiner mehr: Die Station lädt allein weiter."""

    def __init__(self):
        self.stop, self.hold, self.gehoert, self.rest = False, False, None, ''

    def zeichen(self, text, t):
        self.rest += text
        while '\n' in self.rest:
            zeile, self.rest = self.rest.split('\n', 1)
            self._zeile(zeile.strip(), t)
        self.rest = self.rest[-80:]

    def _zeile(self, zeile, t):
        if zeile in ('want stop={} hold={}'.format(a, b) for a in (0, 1) for b in (0, 1)):
            self.stop, self.hold, self.gehoert = zeile[10] == '1', zeile[17] == '1', t

    def jetzt(self, t):
        if self.gehoert is None or t - self.gehoert > GILT_MS:
            self.stop = self.hold = False
        return self.stop, self.hold


def grad(anteil, oben=4700.0, r25=4700.0, b=3932.0):
    """Temperatur aus dem Anteil der 3,3 V am Fühler 2 (R10 oben, Fühler unten; Vishay NTCALUG02A472FA). None: nicht angeschlossen oder kurzgeschlossen."""
    if not 0.03 < anteil < 0.97:
        return None
    return 1 / (1 / 298.15 + math.log(oben * anteil / (1 - anteil) / r25) / b) - 273.15


def zustandszeile(versorgt, stop, hold, celsius):
    return 'state supplied={} stop={} hold={} ntc={}'.format(int(versorgt), int(stop), int(hold), 'none' if celsius is None else '{:.1f}'.format(celsius))
