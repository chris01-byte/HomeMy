"""Ablauf der Ladestation: bekommt Messwerte und sagt, was eingeschaltet sein soll. Kennt keine Anschlüsse.

Läuft unter MicroPython auf dem Raspberry Pi Pico und zum Testen auf jedem Rechner. Vertrag: contracts/hardware/charging-station.md
Unabhängig davon trennt die Hardware (LM393 und Q5) Schalter und Relais, sobald die Erkennung fehlt.

Die Zeit ist immer eine ganze Zahl von Millisekunden. Kommazahlen haben auf dem Pico nur 24 Bit: Nach drei Tagen wäre eine Sekundenzahl so
grob, dass 10 ms mehr nichts mehr ändern. Die Uhr bliebe stehen.
"""
import math


class Werte:
    """Alle Einstellungen. Gerechnet, nicht gemessen; mit * versehene werden an der fertigen Station eingestellt."""
    unten, oben = 2.05, 3.05            # V am Messpunkt mit starker Speisung; die Hardware trennt erst bei 1,99 und 3,08 V
    offen = 3.15                        # V: darüber hängt niemand an der Leitung
    kennung, kenn_ab, drift = 1.235, 0.07, 0.015    # V: die Kennspannung im Roboter, wie weit sie daneben liegen, wie weit der Wert nach dem Umschalten noch wandern darf
    minus_hoch = 0.25                   # V: so viel darf der Strom im Minus höchstens abfallen lassen, sonst ist ein Kontakt schlecht
    fremd_ab, sprung, fremd_mal = -0.15, 3.0, 3     # V, Grad, Messungen nacheinander: So weit zu tief oder so plötzlich anders ist es nicht mehr HomeMY, sondern etwas
                                        # Leitendes zwischen R und Minus. Salzwasser an Metall hat selbst eine Spannung, aber kaum je gerade seine Temperatur
    erkannt_s, weg_s = 0.2, 3.0         # s, bis jemand als da und bis er als weggefahren gilt
    leer_v, entladen_s = 2.0, 15.0      # V, s: so weit und so lange dürfen sich die Kontakte vor den Prüfungen entladen
    relais_s = 0.03                     # so lange bleibt das Relais nach den Schaltern noch zu: es schaltet ohne Strom
    lader_grob = 38.0, 46.0             # V am Ladegerät, ungenau gemessen, vor dem Einschalten
    lader = 41.0, 42.5                  # V, genau gemessen mit dem INA228, ohne Last
    anlaufhilfe = False                 # * True: das Ladegerät gibt ohne Akku keine Spannung aus, R28 und D8 sind bestückt
    dicht_a = 0.05                      # A, mehr darf bei offenem Relais im Roboter nicht fließen
    sperrt_v = 5.0                      # V an einem Kontakt, der aus sein soll
    still_a, still_s = 0.1, 0.5         # A, s: Akku + ist aus und führt trotzdem Strom oder Spannung
    netz_v, netz_hoch_v, netz_s = 20.0, 27.0, 0.05  # V an Netz +: weniger ist ein Kurzschluss, mehr kommt von Akku +. s: dann muss sie da sein
    hoechstens_a, stoss_s = 2.6, 0.2    # A, s: Beim Einschalten lädt das Ladegerät kurz seinen eigenen Kondensator in den Akku um
    hoechstens_v, sofort_v, zu_hoch_s = 42.6, 43.5, 1.0
    wenigstens_v, tot_s = 28.0, 5.0     # V an Akku + beim Laden: weniger ist ein Kurzschluss, etwas Leitendes oder ein totes Ladegerät. s: so lange muss es dafür tot bleiben
    fliesst_a, ohne_strom_s = 0.10, 5.0
    ende_v, ende_a, ende_s = 41.5, 1.2, 60.0        # *
    laengstens_s, neu_s = 10 * 3600.0, 600.0        # s: so lange lädt sie höchstens am Stück; nach so langer Pause zählt sie neu
    wieder_s, blick_s, wieder_a = 1800.0, 5.0, 1.9  # * alle 30 Minuten 5 s nachsehen, ob der Akku wieder Strom nimmt
    pruefe_s, pruefe_ruhe_s = 1800.0, 2 * 3600.0    # s: so oft werden alle Sperren beim Laden und danach noch einmal geprüft
    versuche, versuche_s, pause_s = 5, 120.0, 600.0 # so viele Anläufe in dieser Zeit, dann so lange Pause: ein Kontakt wackelt
    netz_versuche = 3                   # so oft darf Netz + beim Einschalten zusammenbrechen, dann dieselbe Pause
    kalt, warm, abstand = 3.0, 42.0, 3.0            # Grad; erlaubt sind 0 bis 45, im ungünstigsten Fall liegt die Messung 2,6 Grad falsch
    speisung, adc_v = 3.3, 3.27         # V: die Referenz des Pico liegt rund 30 mV unter seinen 3,3 V (Datenblatt, 4.3)
    feste, schwache, schutz = 4472.0, 82000.0, 2200.0       # Ohm: starke Speisung samt 30 Ohm im Pico, schwache, R14
    r25, b = 4700.0, 3932.0             # Ohm, K: der Fühler am Akku, Vishay NTCALUG02A472FA, genau bei 25 und 45 Grad


LEER, PRUEFEN, VERSORGEN, LADEN, NACHSEHEN, VOLL, FEHLER = 'leer', 'pruefen', 'versorgen', 'laden', 'nachsehen', 'voll', 'fehler'
# Starke Speisung der Erkennung, Netz +, Akku +, Relais
ALLES_AUS, SCHWACH, NUR_RELAIS, VERSORGT, LAEDT = (True, False, False, False), (False, False, False, False), (True, False, False, True), (True, True, False, True), (True, True, True, True)
# Die Prüfungen beim Andocken: Name, Dauer in s, was dabei eingeschaltet ist. Geprüft wird am Ende jedes Schritts
SCHRITTE = (('stark', 0.04, ALLES_AUS), ('schwach', 0.06, SCHWACH)) * 3 + (
    ('sperre', 0.05, (False, True, False, False)),      # Q1 an, aber schwach gespeist: die Hardware darf ihn nicht freigeben. Ohne Relais, falls sie es doch tut
    ('frei', 0.08, ALLES_AUS),                          # wieder stark gespeist: jetzt muss sie freigeben
    ('relais', 0.05, (True, True, True, False)),        # beide Schalter an, das Relais aus
    ('leeren', 0.10, ALLES_AUS),                        # hinter Q1 darf nichts stehen bleiben, ehe das Relais schließt
    ('schalter', 0.05, NUR_RELAIS),                     # das Relais an, beide Schalter aus
    ('akku', 0.15, (True, False, True, True)),          # nur Akku +: das Relais im Roboter muss offen sein
    ('netz', 0.35, VERSORGT))                           # nur Netz +: das Relais im Roboter ist zu, seine Diode muss sperren
ERKANNT = 6                                             # ab diesem Schritt ist es HomeMY, vorher nur etwas im richtigen Spannungsbereich
WACKELT, NETZ_AUS = 'Kontakt wackelt', 'Netz + bleibt aus'


def kennung(stark, schwach, w=Werte):
    """Kennspannung (V) und Widerstand dahinter (Ohm) aus den Werten am Messpunkt mit starker und mit schwacher Speisung.

    Was der Strom im Minus an Spannung abfallen lässt, hebt beide Werte gleich und steckt nur in der Kennspannung, nicht im Widerstand."""
    i, j = (w.speisung - stark) / w.feste, (w.speisung - schwach) / w.schwache
    ohm = (stark - schwach) / (i - j)
    return stark - i * ohm, ohm


def grad(ohm, w=Werte):
    """Temperatur am Akku, None ohne sinnvollen Wert."""
    fuehler = ohm - w.schutz
    return 1 / (1 / 298.15 + math.log(fuehler / w.r25) / w.b) - 273.15 if 100.0 < fuehler < 100e3 else None


def seit(wann, t):
    """Sekunden zwischen zwei Zeiten in ms."""
    return (t - wann) / 1000


class Ablauf:
    def __init__(self, werte=Werte, abgebrochen=0):
        """abgebrochen: So oft hat der Pico beim Einschalten von Netz + seine eigene Versorgung verloren, zuletzt ohne Erfolg dazwischen."""
        self.w = werte
        self.zustand, self.grund, self.seit, self.teil = LEER, '', None, 0
        self.da_seit = self.allein_seit = self.weg_seit = self.ohne_seit = self.ende_seit = self.hoch_seit = self.tief_seit = self.laut_seit = self.minus_seit = self.viel_seit = None
        self.beginn = self.geladen = self.danach = self.stumm_seit = self.paar_zeit = None
        self.geprueft = self.anlauf_seit = self.relais_bis = self.warten_bis = 0
        self.ausfaelle, self.runden, self.anlaeufe, self.fremd = abgebrochen, 0, 0, 0
        self.lader_grund, self.temperatur, self.minus, self.zuletzt, self.stark, self.frueh = '', None, 0.0, (None, None), 0.0, None
        self.gesehen = None                                         # Kennspannung und Wandern (V) bei der letzten Erkennung, für den Versuch am Tisch
        self.aus = ALLES_AUS

    def _geh(self, zustand, t, grund='', aus=ALLES_AUS):
        self.zustand, self.grund, self.seit, self.teil, self.fremd = zustand, grund, t, 0, 0
        self.ohne_seit = self.ende_seit = self.hoch_seit = self.tief_seit = self.laut_seit = self.minus_seit = self.viel_seit = None
        if self.aus[3] and (self.aus[1] or self.aus[2]) and not aus[3]:
            self.relais_bis = t + int(1000 * self.w.relais_s)
        self.aus = aus
        return aus

    def _dauert(self, name, wahr, t, sekunden):
        """Gilt etwas schon so lange ohne Unterbrechung?"""
        beginn = getattr(self, name)
        if wahr and beginn is None:
            beginn = t
        setattr(self, name, beginn if wahr else None)
        return bool(wahr) and seit(beginn, t) >= sekunden

    def schritt(self, t, r, s, ch, strom, bplus, paar=None, sq=None, frei=None, frueh=None, aussetzer=False):
        """Sagt, was eingeschaltet sein soll. t in ganzen ms. Spannungen in V: Messpunkt der Erkennung, Netz +, Ladegerät.

        strom (A) und bplus (V) vom Messmodul, None: es schweigt. paar: der Messpunkt mit starker und mit schwacher Speisung kurz nacheinander.
        sq: Hinter Q1, vor dem Relais, steht Spannung. frei: Die Hardware gibt frei. None: unbekannt. frueh: der Messpunkt 0,3 ms, nachdem die
        Speisung schwach wurde. aussetzer: Die Hardware hat seit dem letzten Mal länger gesperrt, vielleicht ist das Relais schon abgefallen."""
        w = self.w
        if self.seit is None:
            self.seit = t
        if strom is not None and bplus is not None:
            self.zuletzt, self.stumm_seit = (strom, bplus), None
        elif not self._dauert('stumm_seit', True, t, 0.1):          # ein einzelner Lesefehler zählt nicht
            strom, bplus = self.zuletzt
        else:
            strom = bplus = None
        da = w.unten <= r <= w.oben
        if self._dauert('weg_seit', r > w.offen and self.aus[0], t, w.weg_s):       # HomeMY ist weggefahren: alles beginnt neu
            self.runden = self.ausfaelle = self.anlaeufe = 0
            self.beginn, self.warten_bis = None, min(self.warten_bis, t)
        if paar and self.aus[0]:
            self.fremd = 0 if self._messen(t, *paar) else self.fremd + 1
        self.frueh = frueh if frueh is not None else self.frueh
        if aussetzer:
            self.da_seit = None
        # Fährt HomeMY weg, während etwas Nasses zwischen R und Minus klebt, bleibt der Messpunkt im erlaubten Bereich. Nur seine Kennspannung fehlt
        fremd = self.fremd >= w.fremd_mal and (self.aus[1] or self.aus[2])
        if (aussetzer or (fremd or not da) and not (self.zustand == PRUEFEN and self.teil <= 7)) and self.zustand != LEER and not (self.zustand == FEHLER and self.grund.startswith('Station defekt')):
            self._geh(LEER, t)
            self.da_seit, self.temperatur, self.minus = None, None, 0.0
            if aussetzer or not da:                                 # die Hardware öffnet das Relais ohnehin. Bliebe es angesteuert, schlösse es, sobald R wieder da ist
                self.relais_bis = t
        if self.aus[1] and s > w.netz_hoch_v:                       # Metall verbindet Akku + und Netz +
            self._geh(FEHLER, t, 'Netz + zu hoch')
        elif self.aus[3] and self._dauert('minus_seit', self.minus > w.minus_hoch, t, 1.0):
            self._geh(FEHLER, t, 'Kontakt Minus schlecht')
        elif self.aus == VERSORGT and self.zustand != PRUEFEN and self._dauert('laut_seit', (strom or 0) > w.still_a or (bplus or 0) > w.sperrt_v, t, w.still_s):
            self._geh(FEHLER, t, 'Station: Q3' if (strom or 0) > w.still_a else 'Diode im Roboter sperrt nicht')       # jetzt hilft nur noch das Relais
        stark, netz, akku, relais = getattr(self, '_' + self.zustand)(t, da, r, s, ch, strom, bplus, sq, frei)
        return stark, netz, akku, relais or t < self.relais_bis

    def _messen(self, t, stark, schwach):
        """Temperatur und Spannungsabfall im Minus, geglättet über eine halbe Sekunde. Sagt, ob das noch HomeMY sein kann.

        Was nicht passt, verändert auch nichts: Ein einzelner Ausreißer zählt nicht."""
        w = self.w
        if stark - schwach < 0.2:
            return False
        volt, ohm = kennung(stark, schwach, w)
        g = grad(ohm, w)
        if g is None or volt - w.kennung <= w.fremd_ab:
            return False
        springt = self.temperatur is not None and abs(g - self.temperatur) > w.sprung
        if springt and self.zustand != PRUEFEN:
            return False
        self.paar_zeit = t
        self.minus += 0.2 * (volt - w.kennung - self.minus)
        self.temperatur = g if self.temperatur is None or springt else self.temperatur + 0.2 * (g - self.temperatur)
        return True

    def _leer(self, t, da, r, s, ch, strom, bplus, sq, frei):
        """Niemand da. Steht trotzdem Spannung an oder gibt die Hardware frei, ist die Station selbst defekt."""
        w = self.w
        niemand, spannung = r > w.offen, s > w.sperrt_v or (bplus or 0) > w.sperrt_v
        if self._dauert('allein_seit', niemand and (spannung or frei), t, 2.0):
            return self._geh(FEHLER, t, 'Station defekt: ' + ('Netz +' if s > w.sperrt_v else 'Akku +' if spannung else 'Vergleicher'))
        if not self._dauert('da_seit', da, t, w.erkannt_s) or t < self.warten_bis:
            return ALLES_AUS
        if (s > w.leer_v or (bplus or 0) > w.sperrt_v) and seit(self.da_seit, t) < w.entladen_s:
            return ALLES_AUS                                        # der Kondensator im Roboter leert sich noch
        if self.ausfaelle >= w.netz_versuche:
            self.ausfaelle = 0
            return self._pause(t, NETZ_AUS)
        if seit(self.anlauf_seit, t) > w.versuche_s:
            self.anlaeufe, self.anlauf_seit = 0, t
        self.anlaeufe += 1
        if self.anlaeufe > w.versuche:
            self.anlaeufe = 0
            return self._pause(t, WACKELT)
        self.danach = None
        return self._geh(PRUEFEN, t)

    def _pause(self, t, grund):
        """Rot und aus, danach ein neuer Anlauf. Wer wegfährt und wiederkommt, muss nicht warten."""
        self.warten_bis = t + int(1000 * self.w.pause_s)
        return self._geh(FEHLER, t, grund)

    def _pruefen(self, t, da, r, s, ch, strom, bplus, sq, frei):
        """Erst: Ist das HomeMY? Dann jede Sperre einzeln, ehe etwas an die Kontakte kommt."""
        w = self.w
        name, dauer, _ = SCHRITTE[self.teil]
        vorbei = seit(self.seit, t)
        if name == 'netz' and vorbei >= w.netz_s and s < w.netz_v:
            return self._netz_fehlt(t)
        if vorbei < dauer:
            return self.aus
        still = s < w.sperrt_v and (bplus is None or bplus < w.sperrt_v)
        if name == 'stark':
            self.stark, self.frueh = r, None
        elif name == 'schwach':
            if sq:
                return self._geh(FEHLER, t, 'Station: Q1')
            # Zwei nasse Finger haben gar keine Kennspannung. Metall in Flüssigkeit hat eine, aber sie hängt vom Strom ab und folgt ihm erst nach
            # einigen Millisekunden: Sofort nach dem Umschalten und am Ende des Schritts zeigt es Verschiedenes, HomeMY dasselbe
            volt, ohm = kennung(self.stark, r, w) if self.stark - r > 0.2 else (0.0, 0.0)
            self.gesehen = volt, 9.9 if self.frueh is None else self.frueh - r
            if not (w.unten <= self.stark <= w.oben and abs(volt - w.kennung) <= w.kenn_ab and self.frueh is not None and abs(r - self.frueh) <= w.drift and grad(ohm, w) is not None):
                self.da_seit, self.warten_bis, self.anlaeufe = None, t + 1000, max(0, self.anlaeufe - 1)
                return self._geh(LEER, t)
            self._messen(t, self.stark, r)
        elif name == 'sperre' and (not still or sq or frei):
            return self._geh(FEHLER, t, 'Station: Hardware-Sperre')
        elif name == 'frei':
            if not da or frei is False:
                self.da_seit = None
                return self._geh(LEER, t)
            grob = w.lader_grob[0] if not w.anlaufhilfe else 15.0
            self.lader_grund = ('Messmodul antwortet nicht' if strom is None or bplus is None else 'kein Ladegerät' if ch < grob else
                                'falsches Ladegerät' if ch > w.lader_grob[1] else '')
        elif name == 'relais' and (not still or sq is False):
            return self._geh(FEHLER, t, 'Station: Relais K1' if not still else 'Station: Q1')
        elif name == 'leeren' and sq:                               # Q1 leitet weiter: Das Relais jetzt zu schließen könnte es verschweißen
            return self._geh(FEHLER, t, 'Station: Q1')
        elif name == 'schalter' and not still:
            return self._geh(FEHLER, t, 'Station: Q1' if s >= w.sperrt_v else 'Station: Q3')
        elif name == 'akku' and not self.lader_grund:
            if strom is None or bplus is None:
                self.lader_grund = 'Messmodul antwortet nicht'
            elif strom > w.dicht_a:
                self.lader_grund = 'Strom an Akku +, obwohl das Relais im Roboter offen ist'
            elif bplus > w.lader[1] or bplus < w.lader[0] and not w.anlaufhilfe:
                self.lader_grund = 'Ladegerät: {:.1f} V'.format(bplus)
        elif name == 'netz':
            self.ausfaelle, self.geprueft = 0, t
            if bplus is not None and bplus > w.sperrt_v:            # Akku-Plus läge am Kontakt: ohne Netz + öffnet das Relais im Roboter
                return self._geh(FEHLER, t, 'Diode im Roboter sperrt nicht')
            if self.lader_grund:
                return self._geh(FEHLER, t, self.lader_grund, VERSORGT)
            return self._versorgt(t)
        self.teil, self.seit = self.teil + 1, t
        self.aus = SCHRITTE[self.teil][2] if SCHRITTE[self.teil][0] != 'akku' or not self.lader_grund else NUR_RELAIS
        return self.aus

    def _noch_einmal(self, t, danach=None):
        """Alle Prüfungen noch einmal, während HomeMY steht. Sein Rechner läuft in der einen Sekunde vom Akku."""
        self.danach = danach
        return self._geh(PRUEFEN, t)

    def _netz_fehlt(self, t):
        """Kurzschluss, schwaches Netzteil, oder die Hardware hat am Rand ihres Fensters getrennt. Nach drei Malen ist Pause, siehe _leer."""
        self.ausfaelle += 1
        self.da_seit, self.warten_bis = None, t + 5000
        return self._geh(LEER, t)

    def _versorgt(self, t):
        """Nach den Prüfungen: laden, wenn die Temperatur es erlaubt. Oder dort weiter, wo die Prüfung unterbrochen hat."""
        danach, self.danach = self.danach, None
        if danach and danach[0] != LADEN:
            return self._geh(danach[0], t, danach[1], VERSORGT)
        if self._temperatur_gut(t, 0.0 if danach else self.w.abstand):
            if self.beginn is None or self.geladen is None or seit(self.geladen, t) > self.w.neu_s:
                self.beginn = t                                     # nach einer langen Pause ist es ein neues Laden
            return self._geh(LADEN, t, aus=LAEDT)
        return self._geh(VERSORGEN, t, 'Temperatur', VERSORGT)

    def _temperatur_gut(self, t, abstand=0.0):
        g = self.temperatur
        return g is not None and self.paar_zeit is not None and seit(self.paar_zeit, t) < 2.0 and self.w.kalt + abstand <= g <= self.w.warm - abstand

    def _versorgen(self, t, da, r, s, ch, strom, bplus, sq, frei):
        if s < self.w.netz_v:
            return self._netz_fehlt(t)
        if seit(self.geprueft, t) >= self.w.pruefe_ruhe_s:
            return self._noch_einmal(t, (self.zustand, self.grund))
        if self.grund == 'Temperatur':
            return self._versorgt(t) if self._temperatur_gut(t, self.w.abstand) else self.aus
        return self._vielleicht_nachsehen(t)

    _voll = _versorgen

    def _vielleicht_nachsehen(self, t):
        if seit(self.seit, t) < self.w.wieder_s or not self._temperatur_gut(t):
            return self.aus
        zurueck = self.zustand, self.grund
        aus = self._geh(NACHSEHEN, t, aus=LAEDT)
        self.zurueck = zurueck
        return aus

    def _stoerung(self, t, strom, bplus):
        """Was das Laden beendet, sobald Akku + eingeschaltet ist."""
        w = self.w
        if strom is None or bplus is None:
            return 'Messmodul antwortet nicht'
        if self._dauert('viel_seit', strom > w.hoechstens_a, t, w.stoss_s):
            return 'zu viel Strom'
        if self._dauert('hoch_seit', bplus > w.hoechstens_v, t, w.zu_hoch_s) or bplus > w.sofort_v:
            return 'zu viel Spannung'
        if self._dauert('tief_seit', bplus < w.wenigstens_v, t, w.zu_hoch_s):
            return 'Kurzschluss an Akku +'
        return ''

    def _nachsehen(self, t, da, r, s, ch, strom, bplus, sq, frei):
        if s < self.w.netz_v:
            return self._netz_fehlt(t)
        stoerung = self._stoerung(t, strom, bplus)
        if stoerung:
            return self._geh(FEHLER, t, stoerung, VERSORGT)
        if seit(self.seit, t) < self.w.blick_s:
            return self.aus
        if strom >= self.w.wieder_a:
            self.beginn = t
            return self._geh(LADEN, t, aus=LAEDT)
        return self._geh(self.zurueck[0], t, self.zurueck[1], VERSORGT)

    def _laden(self, t, da, r, s, ch, strom, bplus, sq, frei):
        w, nur_netz = self.w, VERSORGT
        if s < w.netz_v:
            return self._netz_fehlt(t)
        stoerung = self._stoerung(t, strom, bplus)
        if stoerung:
            return self._geh(FEHLER, t, stoerung, nur_netz)
        if not self._temperatur_gut(t):
            return self._geh(VERSORGEN, t, 'Temperatur', nur_netz)
        if strom >= w.fliesst_a:
            self.geladen = t
        if self._dauert('ohne_seit', strom < w.fliesst_a, t, w.ohne_strom_s):
            self.runden = 0
            # HomeMY hält an, die Abschaltung bei 42,6 V, ein zu leerer Akku, die Kontakte. Oder er ist weg, und etwas Nasses sieht aus wie er
            return self._noch_einmal(t, (VERSORGEN, 'kein Strom'))
        if self._dauert('ende_seit', bplus >= w.ende_v and w.fliesst_a <= strom <= w.ende_a, t, w.ende_s):
            self.runden = 0
            return self._geh(VOLL, t, aus=nur_netz)
        if seit(self.beginn, t) >= w.laengstens_s:
            self.runden, self.beginn = self.runden + 1, None
            return self._geh(FEHLER, t, 'wird nicht voll', nur_netz) if self.runden >= 2 else self._geh(VOLL, t, aus=nur_netz)
        if seit(self.geprueft, t) >= w.pruefe_s:                    # Ist inzwischen etwas Leitendes zwischen die Kontakte geraten?
            return self._noch_einmal(t, (LADEN, ''))
        return self.aus

    def _fehler(self, t, da, r, s, ch, strom, bplus, sq, frei):
        """Bleibt, bis HomeMY wegfährt oder die Station kurz ausschalten lässt. Ein eigener Defekt bleibt, bis er behoben ist."""
        w = self.w
        if self.grund.startswith('Station defekt'):
            gut = r > w.offen and not frei if self.grund.endswith('Vergleicher') else s <= w.sperrt_v and (bplus or 0) <= w.sperrt_v
            return self._geh(LEER, t) if self._dauert('ohne_seit', gut, t, 2.0) else ALLES_AUS
        if self.grund in (WACKELT, NETZ_AUS) and t >= self.warten_bis:
            return self._geh(LEER, t)
        if self.aus[1]:
            if s < w.netz_v:
                return self._netz_fehlt(t)
            if self.grund.startswith('Kurzschluss') and self._dauert('ohne_seit', ch < w.lader_grob[0], t, w.tot_s):
                return self._geh(FEHLER, t, 'kein Ladegerät', VERSORGT)     # nicht die Kontakte waren es, das Ladegerät ist ausgefallen
            # Nach einem Netzausfall kommt das Ladegerät vielleicht später als die Station
            besser = {'kein Ladegerät': ch >= w.lader_grob[0], 'falsches Ladegerät': w.lader_grob[0] <= ch <= w.lader_grob[1], 'Messmodul antwortet nicht': strom is not None}
            wartet = 10.0 if besser.get(self.grund) else w.wieder_s if self.grund.startswith('Ladegerät:') else w.pause_s if self.grund.startswith('Kurzschluss') else None
            if wartet is not None and seit(self.seit, t) >= wartet:
                return self._noch_einmal(t)
        return self.aus


FARBEN = {LEER: (0.06, 0.06, 0.06), PRUEFEN: (1.0, 0.6, 0.0), VERSORGEN: (0.0, 0.6, 0.0), LADEN: (1.0, 0.6, 0.0), NACHSEHEN: (0.0, 0.6, 0.0),
          VOLL: (0.0, 0.6, 0.0), FEHLER: (1.0, 0.0, 0.0)}


def licht(zustand, t):
    """Rot, Grün, Blau von 0 bis 1. Beim Laden atmet es langsam. t in ms."""
    hell = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(2 * math.pi * (t % 4000) / 4000)) if zustand == LADEN else 1.0
    return tuple(hell * f for f in FARBEN[zustand])
