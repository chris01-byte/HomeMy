"""Ablauf der Ladestation: bekommt Messwerte und sagt, was eingeschaltet sein soll. Kennt keine Anschlüsse.

Läuft unter MicroPython auf dem Raspberry Pi Pico und zum Testen auf jedem Rechner. Vertrag: contracts/hardware/charging-station.md
Unabhängig davon trennt die Hardware (LM393 und Q5), sobald die Erkennung fehlt.
"""
import math


class Werte:
    """Alle Einstellungen. Gerechnet, nicht gemessen; mit * versehene werden an der fertigen Station eingestellt."""
    unten, oben = 2.17, 2.975           # V am Messpunkt mit starker Speisung, dieselben Grenzen wie in der Hardware
    schwach = 1.20, 1.90                # V mit schwacher Speisung: dazwischen liegt nur HomeMY
    erkannt_s = 0.3
    messen_s = 0.08                     # so lange braucht der Messpunkt nach dem Umschalten der Speisung
    relais_s, diode_s = 0.15, 0.35
    lader_grob = 38.0, 46.0             # V am Ladegerät, ungenau gemessen, vor dem Einschalten
    lader = 41.0, 42.5                  # V, genau gemessen mit dem INA228, ohne Last
    anlaufhilfe = False                 # * True: das Ladegerät gibt ohne Akku keine Spannung aus, R28 und D8 sind bestückt
    dicht_a = 0.05                      # A, mehr darf bei offenem Relais nicht fließen
    sperrt_v = 5.0                      # V an Akku +, mehr darf bei gesperrter Diode nicht zurückkommen
    netz_v = 20.0                       # V an Netz +, weniger ist ein Kurzschluss oder ein schwaches Netzteil
    hoechstens_a, hoechstens_v = 2.6, 42.8
    fliesst_a, ohne_strom_s = 0.10, 5.0
    ende_v, ende_a, ende_s = 41.5, 1.2, 60.0        # *
    laengstens_s = 10 * 3600.0
    wieder_s, blick_s, wieder_a = 1800.0, 5.0, 1.9  # * alle 30 Minuten 5 s nachsehen, ob der Akku wieder Strom nimmt
    kalt, warm, abstand = 2.0, 43.0, 3.0            # Grad; erlaubt sind 0 bis 45, der Fühler darf 2 Grad falsch liegen
    kennung, speisung, feste, schutz = 1.235, 3.3, 4445.0, 2200.0       # V, V, Ohm: starke Speisung, Ohm: R14
    r25, b = 4700.0, 3977.0             # Ohm, K: der Fühler am Akku, Vishay NTCLE100E3472


LEER, PRUEFEN, VERSORGEN, LADEN, NACHSEHEN, VOLL, FEHLER = 'leer', 'pruefen', 'versorgen', 'laden', 'nachsehen', 'voll', 'fehler'
ALLES_AUS = (True, False, False)        # starke Speisung der Erkennung, Netz +, Akku +


def grad(r, w=Werte):
    """Temperatur am Akku aus der Spannung am Messpunkt, None ohne sinnvollen Wert."""
    x = (r - w.kennung) / (w.speisung - w.kennung)
    if not 0.01 < x < 0.99:
        return None
    ohm = w.feste * x / (1 - x) - w.schutz
    return 1 / (1 / 298.15 + math.log(ohm / w.r25) / w.b) - 273.15 if ohm > 10 else None


class Ablauf:
    def __init__(self, werte=Werte):
        self.w = werte
        self.zustand, self.grund, self.seit, self.teil = LEER, '', None, 0
        self.da_seit = self.allein_seit = self.ohne_seit = self.ende_seit = self.beginn = None
        self.warten_bis, self.ausfaelle, self.runden, self.lader_grund, self.temperatur = 0.0, 0, 0, '', None
        self.aus = ALLES_AUS

    def _geh(self, zustand, t, grund='', aus=ALLES_AUS):
        self.zustand, self.grund, self.seit, self.teil = zustand, grund, t, 0
        self.ohne_seit = self.ende_seit = None
        self.aus = aus
        return aus

    def schritt(self, t, r, s, ch, strom, bplus):
        """t in s. Spannungen in V: Messpunkt der Erkennung, Netz +, Ladegerät. strom (A) und bplus (V) vom Messmodul, None: es schweigt."""
        if self.seit is None:
            self.seit = t
        da = self.w.unten <= r <= self.w.oben
        if self.zustand == PRUEFEN and self.teil < 2:
            pass                                                    # die Speisung ist gerade umgeschaltet: der Messpunkt sagt nichts
        elif da and self.aus[0]:
            gemessen = grad(r, self.w)
            self.temperatur = gemessen if self.temperatur is None or gemessen is None else self.temperatur + 0.05 * (gemessen - self.temperatur)
        elif self.zustand != LEER and not (self.zustand == FEHLER and self.grund.startswith('Schalter')):
            self._geh(LEER, t)
            self.da_seit = self.temperatur = None
        return getattr(self, '_' + self.zustand)(t, da, r, s, ch, strom, bplus)

    def _leer(self, t, da, r, s, ch, strom, bplus):
        """Niemand da. Steht trotzdem Spannung an, ist ein Schalter der Station selbst defekt."""
        allein = r > self.w.oben and (s > self.w.sperrt_v or (bplus or 0) > self.w.sperrt_v)
        self.allein_seit = (t if self.allein_seit is None else self.allein_seit) if allein else None
        if allein and t - self.allein_seit > 2.0:
            return self._geh(FEHLER, t, 'Schalter Netz +' if s > self.w.sperrt_v else 'Schalter Akku +')
        if r > self.w.oben:
            self.runden = self.ausfaelle = 0                        # HomeMY ist weggefahren: alles beginnt neu
        self.da_seit = (t if self.da_seit is None else self.da_seit) if da else None
        if da and t - self.da_seit >= self.w.erkannt_s and t >= self.warten_bis:
            return self._geh(PRUEFEN, t, aus=(False, False, False))
        return ALLES_AUS

    def _pruefen(self, t, da, r, s, ch, strom, bplus):
        w, dauer = self.w, t - self.seit

        def weiter(aus):
            self.teil, self.seit, self.aus = self.teil + 1, t, aus
            return aus

        if self.teil == 0:                                          # schwach gespeist: ist es wirklich HomeMY?
            if dauer < w.messen_s:
                return self.aus
            if not w.schwach[0] < r < w.schwach[1]:
                self.da_seit, self.warten_bis = None, t + 1.0
                return self._geh(LEER, t)
            return weiter(ALLES_AUS)
        if self.teil == 1:                                          # wieder stark, damit die Hardware freigibt
            if dauer < w.messen_s:
                return self.aus
            if not da:
                self.da_seit = None
                return self._geh(LEER, t)
            grob = w.lader_grob[0] if not w.anlaufhilfe else 15.0
            self.lader_grund = ('Messmodul antwortet nicht' if strom is None or bplus is None else 'kein Ladegerät' if ch < grob else
                                'falsches Ladegerät' if ch > w.lader_grob[1] else '')
            if self.lader_grund:
                self.teil = 2
                return weiter((True, True, False))
            return weiter((True, False, True))
        if self.teil == 2:                                          # nur Akku +: das Relais im Roboter muss offen sein
            if dauer < w.relais_s:
                return self.aus
            if strom is None or bplus is None:
                self.lader_grund = 'Messmodul antwortet nicht'
            elif strom > w.dicht_a:
                self.lader_grund = 'Relais im Roboter sperrt nicht'
            elif bplus > w.lader[1] or bplus < w.lader[0] and not w.anlaufhilfe:
                self.lader_grund = 'Ladegerät: {:.1f} V'.format(bplus)
            return weiter((True, True, False))
        if dauer < w.diode_s:                                       # nur Netz +: das Relais ist zu, die Diode muss sperren
            return self.aus
        if s < w.netz_v:
            return self._netz_fehlt(t)
        self.ausfaelle = 0
        if not self.lader_grund and bplus is not None and bplus > w.sperrt_v:
            self.lader_grund = 'Diode im Roboter sperrt nicht'
        if self.lader_grund:
            return self._geh(FEHLER, t, self.lader_grund, (True, True, False))
        return self._versorgt(t)

    def _netz_fehlt(self, t):
        """Kurzschluss, schwaches Netzteil, oder die Hardware hat am Rand ihres Fensters getrennt."""
        self.ausfaelle += 1
        self.da_seit, self.warten_bis = None, t + 5.0
        return self._geh(FEHLER, t, 'Netz + bleibt aus') if self.ausfaelle >= 3 else self._geh(LEER, t)

    def _versorgt(self, t):
        """Nach den Prüfungen: laden, wenn die Temperatur es erlaubt."""
        if self._temperatur_gut(self.w.abstand):
            self.beginn = t
            return self._geh(LADEN, t, aus=(True, True, True))
        return self._geh(VERSORGEN, t, 'Temperatur', (True, True, False))

    def _temperatur_gut(self, abstand=0.0):
        g = self.temperatur
        return g is not None and self.w.kalt + abstand <= g <= self.w.warm - abstand

    def _versorgen(self, t, da, r, s, ch, strom, bplus):
        if s < self.w.netz_v:
            return self._netz_fehlt(t)
        if self.grund == 'Temperatur':
            return self._versorgt(t) if self._temperatur_gut(self.w.abstand) else self.aus
        return self._vielleicht_nachsehen(t)

    _voll = _versorgen

    def _vielleicht_nachsehen(self, t):
        if t - self.seit < self.w.wieder_s or not self._temperatur_gut():
            return self.aus
        zurueck = self.zustand, self.grund
        aus = self._geh(NACHSEHEN, t, aus=(True, True, True))
        self.zurueck = zurueck
        return aus

    def _nachsehen(self, t, da, r, s, ch, strom, bplus):
        if s < self.w.netz_v:
            return self._netz_fehlt(t)
        if strom is None or bplus is None or strom > self.w.hoechstens_a or bplus > self.w.hoechstens_v:
            return self._laden(t, da, r, s, ch, strom, bplus)       # dieselben Fehler wie beim Laden
        if t - self.seit < self.w.blick_s:
            return self.aus
        if strom >= self.w.wieder_a:
            self.beginn = t
            return self._geh(LADEN, t, aus=(True, True, True))
        return self._geh(self.zurueck[0], t, self.zurueck[1], (True, True, False))

    def _laden(self, t, da, r, s, ch, strom, bplus):
        w, nur_netz = self.w, (True, True, False)
        if s < w.netz_v:
            return self._netz_fehlt(t)
        if strom is None or bplus is None:
            return self._geh(FEHLER, t, 'Messmodul antwortet nicht', nur_netz)
        if strom > w.hoechstens_a:
            return self._geh(FEHLER, t, 'zu viel Strom', nur_netz)
        if bplus > w.hoechstens_v:
            return self._geh(FEHLER, t, 'zu viel Spannung', nur_netz)
        if not self._temperatur_gut():
            return self._geh(VERSORGEN, t, 'Temperatur', nur_netz)
        self.ohne_seit = (t if self.ohne_seit is None else self.ohne_seit) if strom < w.fliesst_a else None
        if self.ohne_seit is not None and t - self.ohne_seit >= w.ohne_strom_s:
            return self._geh(VERSORGEN, t, 'kein Strom', nur_netz)  # HomeMY hält an, die Abschaltung bei 42,6 V, oder die Kontakte
        ende = bplus >= w.ende_v and w.fliesst_a <= strom <= w.ende_a
        self.ende_seit = (t if self.ende_seit is None else self.ende_seit) if ende else None
        if ende and t - self.ende_seit >= w.ende_s:
            self.runden = 0
            return self._geh(VOLL, t, aus=nur_netz)
        if t - self.beginn >= w.laengstens_s:
            self.runden += 1
            return self._geh(FEHLER, t, 'wird nicht voll', nur_netz) if self.runden >= 2 else self._geh(VOLL, t, aus=nur_netz)
        return self.aus

    def _fehler(self, t, da, r, s, ch, strom, bplus):
        """Bleibt, bis HomeMY wegfährt oder die Station kurz ausschalten lässt. Ein eigener defekter Schalter bleibt ein Fehler, bis er sperrt."""
        if self.grund.startswith('Schalter'):
            if s > self.w.sperrt_v or (bplus or 0) > self.w.sperrt_v:
                self.seit = t
            return self._geh(LEER, t) if t - self.seit > 2.0 else ALLES_AUS
        if self.aus[1] and s < self.w.netz_v:
            return self._netz_fehlt(t)
        return self.aus


FARBEN = {LEER: (0.06, 0.06, 0.06), PRUEFEN: (1.0, 0.6, 0.0), VERSORGEN: (0.0, 0.6, 0.0), LADEN: (1.0, 0.6, 0.0), NACHSEHEN: (0.0, 0.6, 0.0),
          VOLL: (0.0, 0.6, 0.0), FEHLER: (1.0, 0.0, 0.0)}


def licht(zustand, t):
    """Rot, Grün, Blau von 0 bis 1. Beim Laden atmet es langsam."""
    hell = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(2 * math.pi * (t % 4.0) / 4.0)) if zustand == LADEN else 1.0
    return tuple(hell * f for f in FARBEN[zustand])
