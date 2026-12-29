"""Baukasten für erfundene Wohnungen. Maße in Metern, Winkel in Grad gegen den Uhrzeigersinn, x nach Osten, y nach Norden, z nach oben.

Jede Wohnung hat zwei Zustände: „karte“ (so sah sie aus, als jemand den Roboter herumgefahren und die Karte gemacht hat) und „jetzt“
(so sieht sie aus, wenn er seine Aufträge fährt). Ohne Änderungen sind beide gleich. Beschreibung mit Beispiel: AUFGABE.md.
"""
import json
import math
from contextlib import contextmanager
from pathlib import Path

import numpy as np

HOLZ, WEISS, GRAU, STOFF, METALL, GRUEN = "#a9794b", "#f4f1ea", "#8d9499", "#7a6f9b", "#5b6166", "#5c8a5a"
SEITEN = {"sued": (0.0, 0, -1), "nord": (180.0, 0, 1), "west": (-90.0, -1, 0), "ost": (90.0, 1, 0)}       # Drehung, wo die Wand steht
HOCH = 1.35                     # m: höher ist der Roboter nicht


class Fehler(ValueError):
    """Etwas an der Wohnung passt nicht zusammen."""


def _dreh(x, y, grad):
    c, s = math.cos(math.radians(grad)), math.sin(math.radians(grad))
    return c * x - s * y, s * x + c * y


def q(cx, cy, b, t, z0, z1, grad=0.0):
    """Quader um (cx, cy), b breit (x), t tief (y), von z0 bis z1, gedreht."""
    return ("q", cx, cy, b, t, z0, z1, grad)


def z(cx, cy, r, z0, z1):
    """Zylinder um (cx, cy)."""
    return ("z", cx, cy, r, z0, z1)


def _streifen(form):
    """Achsparallele Kästen (x0, x1, y0, y1, z0, z1), so fein wie nötig."""
    if form[0] == "z":
        _, cx, cy, r, z0, z1 = form
        if r <= 0.04:
            h = 0.886 * r
            return [(cx - h, cx + h, cy - h, cy + h, z0, z1)]
        n = max(4, min(12, math.ceil(2 * r / 0.045)))
        aus = []
        for a in range(n):
            u = -r + (a + 0.5) * 2 * r / n
            h = math.sqrt(max(r * r - u * u, 1e-6))
            aus.append((cx + u - r / n, cx + u + r / n, cy - h, cy + h, z0, z1))
        return aus
    _, cx, cy, b, t, z0, z1, grad = form
    g = grad % 180.0
    if min(g, 180.0 - g) < 0.6:
        return [(cx - b / 2, cx + b / 2, cy - t / 2, cy + t / 2, z0, z1)]
    if abs(g - 90.0) < 0.6:
        return [(cx - t / 2, cx + t / 2, cy - b / 2, cy + b / 2, z0, z1)]
    ecken = [_dreh(sx * b / 2, sy * t / 2, grad) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    laengs = b if b >= t else t
    richtung = grad if b >= t else grad + 90.0
    entlang_x = abs(math.cos(math.radians(richtung))) >= abs(math.sin(math.radians(richtung)))
    k = 0 if entlang_x else 1
    von, bis = min(e[k] for e in ecken), max(e[k] for e in ecken)
    duenn = min(b, t)
    if laengs < 0.07:
        h = [max(abs(e[0]) for e in ecken) * 0.85, max(abs(e[1]) for e in ecken) * 0.85]
        return [(cx - h[0], cx + h[0], cy - h[1], cy + h[1], z0, z1)]
    n = max(3, min(24, math.ceil((bis - von) / (max(0.02, 0.9 * duenn) if duenn < 0.12 else 0.08))))
    aus = []
    for a in range(n):
        u0, u1 = von + a * (bis - von) / n, von + (a + 1) * (bis - von) / n
        m, treffer = (u0 + u1) / 2, []
        for p, r in zip(ecken, ecken[1:] + ecken[:1]):
            if (p[k] - m) * (r[k] - m) <= 0 and abs(p[k] - r[k]) > 1e-9:
                treffer.append(p[1 - k] + (r[1 - k] - p[1 - k]) * (m - p[k]) / (r[k] - p[k]))
        if len(treffer) < 2 or max(treffer) - min(treffer) < 1e-4:
            continue
        v0, v1 = min(treffer), max(treffer)
        aus.append((cx + u0, cx + u1, cy + v0, cy + v1, z0, z1) if entlang_x else (cx + v0, cx + v1, cy + u0, cy + u1, z0, z1))
    return aus


class Wohnung:
    def __init__(self, kennung, titel, stufe, beschreibung="", wand=0.10, hoehe=2.5):
        if stufe not in ("leicht", "mittel", "schwer", "extrem"):
            raise Fehler("stufe ist leicht, mittel, schwer oder extrem")
        self.kennung, self.titel, self.stufe, self.beschreibung, self.wandstaerke, self.hoehe = kennung, titel, stufe, beschreibung, wand, hoehe
        self.raeume, self.tueren, self.dinge, self.boden, self.aenderungen, self._spaeter = {}, {}, [], [], [], False

    # ---- Räume und Türen ------------------------------------------------------------------------------------------------------

    def raum(self, kennung, titel, x0, x1, y0, y1, ziel=None, boden="parkett"):
        """Ein rechteckiger Raum. Nachbarräume liegen genau eine Wandstärke auseinander. ziel: (x, y, Blickrichtung in Grad) oder None:
        dorthin soll der Roboter fahren, wenn jemand „fahre in diesen Raum“ sagt."""
        if kennung in self.raeume or x1 - x0 < 0.6 or y1 - y0 < 0.6:
            raise Fehler(f"Raum {kennung}: doppelt oder zu klein")
        self.raeume[kennung] = dict(titel=titel, box=[x0, x1, y0, y1], ziel=ziel, boden=boden)

    def _zwischen(self, a, b, mitte, weite):
        """(Öffnung als Kasten, läuft die Wand nach x?)"""
        A, B = self.raeume[a]["box"], self.raeume[b]["box"]
        for (P, Q) in ((A, B), (B, A)):
            if 0.0 < Q[2] - P[3] <= 0.45 and max(P[0], Q[0]) - 1e-6 <= mitte - weite / 2 and mitte + weite / 2 <= min(P[1], Q[1]) + 1e-6:
                return [mitte - weite / 2, mitte + weite / 2, P[3], Q[2]], True
            if 0.0 < Q[0] - P[1] <= 0.45 and max(P[2], Q[2]) - 1e-6 <= mitte - weite / 2 and mitte + weite / 2 <= min(P[3], Q[3]) + 1e-6:
                return [P[1], Q[0], mitte - weite / 2, mitte + weite / 2], False
        raise Fehler(f"zwischen {a} und {b} liegt bei {mitte} keine gemeinsame Wand für {weite} m")

    def durchgang(self, name, a, b, mitte, weite, hoehe=None):
        """Eine Öffnung ohne Türblatt. Ohne hoehe bis zur Decke: So werden auch L-förmige und offene Räume aus zwei Rechtecken."""
        kasten, _ = self._zwischen(a, b, mitte, weite)
        self.tueren[name] = dict(kasten=kasten, hoehe=hoehe or self.hoehe, blaetter=[], raeume=(a, b))

    def tuer(self, name, a, b, mitte, weite, auf, band, grad=90.0, klinke=True, hoehe=2.0, schwelle=0.0):
        """Eine Drehtür. mitte: Stelle entlang der Wand. weite: lichte Öffnung ohne Blatt (ein ganz offenes Blatt nimmt davon 3 cm weg).
        auf: in diesen Raum geht sie auf. band: an welcher Seite der Öffnung die Bänder sitzen: west, ost, sued oder nord.
        grad: 0 ist zu, 90 steht senkrecht zur Wand, 180 liegt an der Wand."""
        kasten, waag = self._zwischen(a, b, mitte, weite)
        self.tueren[name] = dict(kasten=kasten, hoehe=hoehe, raeume=(a, b), waag=waag, auf=auf, klinke=klinke,
                                 blaetter=[dict(band=band, weite=weite, grad=grad, jetzt=grad)])
        self._pruefe_band(name, band)
        if schwelle:
            self.boden.append(dict(name="Schwelle " + name, box=kasten, height=min(schwelle, 0.006), farbe=GRAU))

    def fluegeltuer(self, name, a, b, mitte, weite, auf, grade=(90.0, 90.0), klinke=True, hoehe=2.1):
        """Zwei Blätter, jedes halb so breit wie die Öffnung. grade: das Blatt im Westen oder Süden, das im Osten oder Norden."""
        kasten, waag = self._zwischen(a, b, mitte, weite)
        seiten = ("west", "ost") if waag else ("sued", "nord")
        self.tueren[name] = dict(kasten=kasten, hoehe=hoehe, raeume=(a, b), waag=waag, auf=auf, klinke=klinke,
                                 blaetter=[dict(band=s, weite=weite / 2, grad=g, jetzt=g) for s, g in zip(seiten, grade)])

    def schiebetuer(self, name, a, b, mitte, weite, vor, nach, offen=1.0, hoehe=2.0):
        """Ein Blatt, das vor der Wand läuft. vor: in diesem Raum. nach: wohin es aufgeht (west, ost, sued, nord). offen: 0 zu, 1 ganz auf."""
        kasten, waag = self._zwischen(a, b, mitte, weite)
        self.tueren[name] = dict(kasten=kasten, hoehe=hoehe, raeume=(a, b), waag=waag, auf=vor, klinke=False,
                                 blaetter=[dict(schiebe=nach, weite=weite, grad=offen, jetzt=offen)])

    def _pruefe_band(self, name, band):
        if band not in (("west", "ost") if self.tueren[name]["waag"] else ("sued", "nord")):
            raise Fehler(f"{name}: das Band sitzt {'im Westen oder Osten' if self.tueren[name]['waag'] else 'im Süden oder Norden'} der Öffnung")

    def tuer_jetzt(self, name, *grad):
        """Seit dem Kartieren steht diese Tür anders: 0 ist zu. Bei einer Flügeltür zwei Winkel, bei einer Schiebetür 0 bis 1."""
        blaetter = self.tueren[name]["blaetter"]
        if len(grad) != len(blaetter):
            raise Fehler(f"{name} braucht {len(blaetter)} Angaben")
        for blatt, g in zip(blaetter, grad):
            blatt["jetzt"] = g
        self.aenderungen.append(f"{name}: {', '.join(f'{g:g}' for g in grad)}" + ("" if any(b.get("schiebe") for b in blaetter) else "°"))

    def _blaetter(self, name, wann):
        """(Formen der Blätter, Formen der Klinken)"""
        t = self.tueren[name]
        if not t["blaetter"]:
            return [], []
        x0, x1, y0, y1 = t["kasten"]
        A = self.raeume[t["auf"]]["box"]
        if t["waag"]:                                           # Wand nach x: die Seite, in die sie aufgeht
            oben = A[2] >= y1 - 1e-6
            n, flaeche = (0, 1 if oben else -1), y1 if oben else y0
        else:
            rechts = A[0] >= x1 - 1e-6
            n, flaeche = (1 if rechts else -1, 0), x1 if rechts else x0
        formen, klinken = [], []
        for blatt in t["blaetter"]:
            g = blatt["grad" if wann == "karte" else "jetzt"]
            if "schiebe" in blatt:
                hin = {"west": -1, "ost": 1, "sued": -1, "nord": 1}[blatt["schiebe"]]
                mitte = ((x0 + x1) / 2 if t["waag"] else (y0 + y1) / 2) + hin * g * blatt["weite"]
                dicke = flaeche + (n[1] if t["waag"] else n[0]) * 0.03
                formen.append(q(mitte, dicke, blatt["weite"] + 0.04, 0.03, 0.008, 1.985) if t["waag"] else
                              q(dicke, mitte, 0.03, blatt["weite"] + 0.04, 0.008, 1.985))
                continue
            am_anfang = blatt["band"] in ("west", "sued")
            u = ((1 if am_anfang else -1), 0) if t["waag"] else (0, (1 if am_anfang else -1))
            kante = (x0 if am_anfang else x1) if t["waag"] else (y0 if am_anfang else y1)
            H = (kante - 0.01 * u[0], flaeche) if t["waag"] else (flaeche, kante - 0.01 * u[1])
            c, s, L = math.cos(math.radians(g)), math.sin(math.radians(g)), blatt["weite"] + 0.01
            d = (u[0] * c + n[0] * s, u[1] * c + n[1] * s)                  # am Blatt entlang
            e = (-n[0] * c + u[0] * s, -n[1] * c + u[1] * s)                # seine Dicke
            winkel = math.degrees(math.atan2(d[1], d[0]))
            stelle = lambda laengs, quer: (H[0] + d[0] * laengs + e[0] * quer, H[1] + d[1] * laengs + e[1] * quer)      # noqa: E731
            formen.append(q(*stelle(L / 2, 0.02), L, 0.04, 0.008, 1.985, winkel))
            if t["klinke"] and L > 0.35:
                klinken += [q(*stelle(L - 0.12, quer), 0.13, 0.055, 1.04, 1.06, winkel) for quer in (-0.0275, 0.0675)]
        return formen, klinken

    # ---- Dinge ----------------------------------------------------------------------------------------------------------------

    @contextmanager
    def spaeter(self):
        """Was hierin aufgestellt wird, kam erst nach dem Kartieren dazu; die Karte kennt es nicht."""
        self._spaeter = True
        try:
            yield self
        finally:
            self._spaeter = False

    def weg(self, name):
        """Dieses Ding stand beim Kartieren da und ist jetzt fort."""
        self._finde(name)["jetzt"] = None
        self.aenderungen.append(f"{name} ist weg")

    def verschoben(self, name, dx, dy, dreh=0.0):
        """Dieses Ding wurde seit dem Kartieren verschoben und um dreh Grad um seine Mitte gedreht."""
        ding = self._finde(name)
        cx, cy = ding["mitte"]
        neu = []
        for f in ding["karte"] or ding["jetzt"]:
            rx, ry = _dreh(f[1] - cx, f[2] - cy, dreh)
            neu.append((f[0], cx + rx + dx, cy + ry + dy, *f[3:7], f[7] + dreh) if f[0] == "q" else (f[0], cx + rx + dx, cy + ry + dy, *f[3:]))
        ding["jetzt"] = neu
        self.aenderungen.append(f"{name} steht {math.hypot(dx, dy) * 100:.0f} cm daneben" + (f", um {dreh:g}° gedreht" if dreh else ""))

    def _finde(self, name):
        treffer = [d for d in self.dinge if d["name"] == name]
        if len(treffer) != 1:
            raise Fehler(f"„{name}“ gibt es {len(treffer)}-mal; Dinge, die sich ändern, brauchen einen eigenen Namen")
        return treffer[0]

    def ding(self, name, cx, cy, grad, formen, farbe=HOLZ):
        """Etwas Eigenes aus Quadern q(...) und Zylindern z(...). Ihre Maße gelten im Ding selbst: x ist seine Breite, y seine Tiefe
        (die Rückseite liegt bei -y, vorn ist +y). Das Ganze steht dann um grad gedreht bei (cx, cy)."""
        gedreht = []
        for f in formen:
            x, y = _dreh(f[1], f[2], grad)
            gedreht.append(("q", cx + x, cy + y, *f[3:7], f[7] + grad) if f[0] == "q" else ("z", cx + x, cy + y, *f[3:]))
        self.dinge.append(dict(name=name, farbe=farbe, mitte=(cx, cy), karte=None if self._spaeter else gedreht, jetzt=gedreht))
        if self._spaeter:
            self.aenderungen.append(f"{name} ist dazugekommen")

    def wand(self, raum, seite, bei, tiefe, luft=0.01):
        """(cx, cy, grad) für ein Ding dieser Tiefe mit dem Rücken an der Wand. bei: Stelle entlang der Wand (x bei nord und sued, sonst y)."""
        x0, x1, y0, y1 = self.raeume[raum]["box"]
        grad, dx, dy = SEITEN[seite]
        ab = tiefe / 2 + luft
        return (bei, y0 + ab if dy < 0 else y1 - ab, grad) if dy else (x0 + ab if dx < 0 else x1 - ab, bei, grad)

    def teppich(self, name, x0, x1, y0, y1, dicke=0.008, farbe="#8fa3b8"):
        self.boden.append(dict(name=name, box=[x0, x1, y0, y1], height=min(dicke, 0.010), farbe=farbe, weich=True))

    # Fertige Möbel. (cx, cy) ist die Mitte ihrer Stellfläche, grad ihre Drehung; bei 0 zeigt die Vorderseite nach Norden (+y).

    def kasten(self, name, cx, cy, grad, breite, tiefe, hoehe, von=0.0, farbe=HOLZ):
        self.ding(name, cx, cy, grad, [q(0, 0, breite, tiefe, von, hoehe)], farbe)

    def tisch(self, name, cx, cy, grad=0.0, breite=1.4, tiefe=0.8, hoehe=0.75, ueberstand=0.05, fuss="beine", farbe=HOLZ):
        """fuss: beine, saeule (ein Fuß in der Mitte) oder wangen (zwei Platten an den Enden)."""
        platte, unten = [q(0, 0, breite, tiefe, hoehe - 0.03, hoehe)], hoehe - 0.03
        x, y = breite / 2 - ueberstand - 0.03, tiefe / 2 - ueberstand - 0.03
        teile = {"beine": [q(a * x, b * y, 0.06, 0.06, 0.0, unten) for a in (-1, 1) for b in (-1, 1)],
                 "saeule": [q(0, 0, 0.12, 0.12, 0.04, unten), q(0, 0, breite * 0.55, tiefe * 0.6, 0.0, 0.04)],
                 "wangen": [q(a * x, 0, 0.05, tiefe - 2 * ueberstand, 0.0, unten) for a in (-1, 1)]}[fuss]
        self.ding(name, cx, cy, grad, platte + teile, farbe)

    def runder_tisch(self, name, cx, cy, durchmesser=1.1, hoehe=0.75, fuss="saeule", farbe=HOLZ):
        r, unten = durchmesser / 2, hoehe - 0.03
        teile = ([z(0, 0, 0.06, 0.04, unten), z(0, 0, 0.55 * r, 0.0, 0.04)] if fuss == "saeule" else
                 [z(*_dreh(0.75 * r, 0, a), 0.03, 0.0, unten) for a in (45, 135, 225, 315)])
        self.ding(name, cx, cy, 0.0, [z(0, 0, r, unten, hoehe)] + teile, farbe)

    def stuhl(self, name, cx, cy, grad=0.0, farbe=HOLZ):
        """0,44 x 0,46 m mit Lehne hinten; vorn ist die Seite, von der man sich setzt."""
        beine = [q(a * 0.19, b * 0.19, 0.035, 0.035, 0.0, 0.43) for a in (-1, 1) for b in (-1, 1)]
        self.ding(name, cx, cy, grad, [q(0, 0, 0.44, 0.44, 0.43, 0.46), q(0, -0.21, 0.42, 0.03, 0.46, 0.90)] + beine, farbe)

    def drehstuhl(self, name, cx, cy, grad=0.0, farbe=METALL):
        """Bürostuhl mit fünf Rollen."""
        kreuz = [q(0.16 * math.cos(math.radians(a)), 0.16 * math.sin(math.radians(a)), 0.32, 0.05, 0.03, 0.10, a) for a in range(18, 378, 72)]
        self.ding(name, cx, cy, grad, kreuz + [z(0, 0, 0.03, 0.10, 0.44), z(0, 0, 0.25, 0.44, 0.52), q(0, -0.24, 0.44, 0.06, 0.55, 1.05)], farbe)

    def hocker(self, name, cx, cy, radius=0.18, hoehe=0.45, farbe=HOLZ):
        self.ding(name, cx, cy, 0.0, [z(0, 0, radius, hoehe - 0.04, hoehe)] + [z(*_dreh(0.75 * radius, 0, a), 0.018, 0.0, hoehe - 0.04) for a in (90, 210, 330)], farbe)

    def sessel(self, name, cx, cy, grad=0.0, breite=0.85, tiefe=0.85, farbe=STOFF):
        b, t = breite, tiefe
        self.ding(name, cx, cy, grad, [q(0, 0, b, t, 0.10, 0.42), q(0, -t / 2 + 0.10, b, 0.20, 0.42, 0.95), q(-b / 2 + 0.08, 0.05, 0.16, t - 0.1, 0.42, 0.60),
                                       q(b / 2 - 0.08, 0.05, 0.16, t - 0.1, 0.42, 0.60)] + [z(a * (b / 2 - 0.08), c * (t / 2 - 0.08), 0.025, 0.0, 0.10) for a in (-1, 1) for c in (-1, 1)], farbe)

    def sofa(self, name, cx, cy, grad=0.0, breite=2.1, tiefe=0.90, ecke=None, ecktiefe=1.6, farbe=STOFF):
        """ecke: links oder rechts (von vorn gesehen vom Sitzenden aus) mit einem Schenkel, der ecktiefe weit nach vorn reicht."""
        b, t = breite, tiefe
        teile = [q(0, 0, b, t, 0.08, 0.43), q(0, -t / 2 + 0.11, b, 0.22, 0.43, 0.84)]
        teile += [q(a * (b / 2 - 0.10), 0.05, 0.20, t - 0.1, 0.43, 0.62) for a in (-1, 1)]
        teile += [q(a * (b / 2 - 0.10), c * (t / 2 - 0.10), 0.05, 0.05, 0.0, 0.08) for a in (-1, 1) for c in (-1, 1)]
        if ecke:
            a = 1 if ecke == "links" else -1
            teile.append(q(a * (b / 2 - 0.45), t / 2 + (ecktiefe - t) / 2, 0.90, ecktiefe - t, 0.08, 0.43))
        self.ding(name, cx, cy, grad, teile, farbe)

    def bett(self, name, cx, cy, grad=0.0, breite=1.6, laenge=2.05, hoehe=0.50, beine=False, farbe="#6f8f86"):
        """Das Kopfende ist die Rückseite."""
        von = 0.22 if beine else 0.0
        teile = [q(0, 0, breite, laenge, von, hoehe), q(0, -laenge / 2 + 0.03, breite, 0.06, hoehe, 0.95)]
        if beine:
            teile += [q(a * (breite / 2 - 0.05), c * (laenge / 2 - 0.05), 0.06, 0.06, 0.0, von) for a in (-1, 1) for c in (-1, 1)]
        self.ding(name, cx, cy, grad, teile, farbe)

    def schrank(self, name, cx, cy, grad=0.0, breite=1.8, tiefe=0.60, hoehe=2.1, farbe=HOLZ):
        self.kasten(name, cx, cy, grad, breite, tiefe, hoehe, farbe=farbe)

    def regal(self, name, cx, cy, grad=0.0, breite=0.8, tiefe=0.30, hoehe=1.9, farbe=HOLZ):
        self.kasten(name, cx, cy, grad, breite, tiefe, hoehe, farbe=farbe)

    def kommode(self, name, cx, cy, grad=0.0, breite=1.0, tiefe=0.45, hoehe=0.85, beine=0.0, farbe=HOLZ):
        """beine: so hoch steht sie auf Füßen."""
        fuesse = [q(a * (breite / 2 - 0.05), c * (tiefe / 2 - 0.05), 0.04, 0.04, 0.0, beine) for a in (-1, 1) for c in (-1, 1)] if beine else []
        self.ding(name, cx, cy, grad, [q(0, 0, breite, tiefe, beine, hoehe)] + fuesse, farbe)

    def kuechenzeile(self, name, cx, cy, grad=0.0, breite=2.4, tiefe=0.60, farbe=WEISS):
        self.ding(name, cx, cy, grad, [q(0, -0.02, breite, tiefe - 0.04, 0.0, 0.10), q(0, 0, breite, tiefe, 0.10, 0.88), q(0, 0.01, breite, tiefe + 0.02, 0.88, 0.92)], farbe)

    def geraet(self, name, cx, cy, grad=0.0, breite=0.60, tiefe=0.60, hoehe=0.85, farbe="#eef0f0"):
        """Waschmaschine, Trockner, Kühlschrank (hoehe=1.85) …"""
        self.kasten(name, cx, cy, grad, breite, tiefe, hoehe, farbe=farbe)

    def wc(self, name, cx, cy, grad=0.0):
        """0,38 x 0,62 m, Rückseite an der Wand."""
        self.ding(name, cx, cy, grad, [q(0, 0.09, 0.36, 0.44, 0.0, 0.42), q(0, -0.22, 0.38, 0.18, 0.0, 0.85)], WEISS)

    def waschbecken(self, name, cx, cy, grad=0.0, breite=0.55, tiefe=0.45, schrank=False):
        """Hängt an der Wand; darunter ein Schrank oder nur der Abfluss."""
        self.ding(name, cx, cy, grad, [q(0, 0, breite, tiefe, 0.70, 0.86),
                                       q(0, -0.03, breite - 0.06, tiefe - 0.08, 0.08, 0.70) if schrank else q(0, -tiefe / 2 + 0.09, 0.16, 0.18, 0.0, 0.70)], WEISS)

    def dusche(self, name, cx, cy, grad=0.0, breite=0.90, tiefe=0.90, glas=False):
        """Duschwanne, 6 cm hoch; mit glas steht vorn und an einer Seite eine Scheibe (undurchsichtig für Laser)."""
        teile = [q(0, 0, breite, tiefe, 0.0, 0.06)]
        if glas:
            teile += [q(0, tiefe / 2 - 0.015, breite, 0.03, 0.06, 1.95), q(breite / 2 - 0.015, 0, 0.03, tiefe, 0.06, 1.95)]
        self.ding(name, cx, cy, grad, teile, "#e6eef0")

    def badewanne(self, name, cx, cy, grad=0.0, breite=1.70, tiefe=0.75):
        self.kasten(name, cx, cy, grad, breite, tiefe, 0.57, farbe=WEISS)

    def heizkoerper(self, name, cx, cy, grad=0.0, breite=1.0, tiefe=0.10):
        self.kasten(name, cx, cy, grad, breite, tiefe, 0.75, von=0.12, farbe=WEISS)

    def stehlampe(self, name, cx, cy, farbe=METALL):
        self.ding(name, cx, cy, 0.0, [z(0, 0, 0.14, 0.0, 0.025), z(0, 0, 0.015, 0.025, 1.6)], farbe)

    def pflanze(self, name, cx, cy, topf=0.17, krone=0.28, hoehe=1.3):
        """Topf und Blätter, die darüber hinausragen."""
        self.ding(name, cx, cy, 0.0, [z(0, 0, topf, 0.0, 0.32), z(0, 0, 0.03, 0.32, 0.55), z(0, 0, krone, 0.55, hoehe)], GRUEN)

    def waeschestaender(self, name, cx, cy, grad=0.0, breite=1.5, tiefe=0.55, waesche=True):
        """Dünne Stangen; mit waesche hängen Tücher bis 35 cm über dem Boden."""
        teile = [q(a * breite / 4, c * (tiefe / 2 - 0.01), 0.02, 0.02, 0.0, 0.95) for a in (-1, 1) for c in (-1, 1)] + [q(0, 0, breite, tiefe, 0.95, 0.98)]
        if waesche:
            teile += [q(0, c * 0.12, breite - 0.2, 0.04, 0.35, 0.95) for c in (-1, 1)]
        self.ding(name, cx, cy, grad, teile, "#cfd8e6")

    def fahrrad(self, name, cx, cy, grad=0.0):
        """1,75 m lang (Breite), Lenker 0,58 m."""
        self.ding(name, cx, cy, grad, [q(a * 0.53, 0, 0.66, 0.05, 0.0, 0.66) for a in (-1, 1)] + [q(0, 0, 0.6, 0.05, 0.45, 0.80), q(-0.2, 0, 0.26, 0.14, 0.85, 0.92),
                                       q(0.45, 0, 0.05, 0.58, 0.95, 1.0), q(0, 0, 0.12, 0.34, 0.22, 0.32)], "#b5443c")

    def kinderwagen(self, name, cx, cy, grad=0.0):
        self.ding(name, cx, cy, grad, [q(a * 0.27, c * 0.32, 0.05, 0.22, 0.0, 0.22) for a in (-1, 1) for c in (-1, 1)] +
                  [q(0, 0, 0.42, 0.72, 0.35, 0.75), q(0, -0.40, 0.50, 0.10, 0.90, 1.05)], "#3d5a80")

    def rollator(self, name, cx, cy, grad=0.0):
        self.ding(name, cx, cy, grad, [q(a * 0.27, c * 0.27, 0.05, 0.18, 0.0, 0.18) for a in (-1, 1) for c in (-1, 1)] +
                  [q(a * 0.27, 0, 0.03, 0.55, 0.18, 0.60) for a in (-1, 1)] + [q(0, 0, 0.46, 0.25, 0.56, 0.60)] + [q(a * 0.25, -0.22, 0.04, 0.18, 0.82, 0.88) for a in (-1, 1)], METALL)

    def staubsauger(self, name, cx, cy, grad=0.0):
        self.ding(name, cx, cy, grad, [q(0, 0, 0.28, 0.42, 0.0, 0.27), q(0.35, 0.05, 0.45, 0.05, 0.0, 0.05)], "#c1504a")

    def karton(self, name, cx, cy, grad=0.0, breite=0.45, tiefe=0.35, hoehe=0.35):
        self.kasten(name, cx, cy, grad, breite, tiefe, hoehe, farbe="#c9a26b")

    def tasche(self, name, cx, cy, grad=0.0, breite=0.38, tiefe=0.22, hoehe=0.42):
        self.kasten(name, cx, cy, grad, breite, tiefe, hoehe, farbe="#4a5a6a")

    def schuhe(self, name, cx, cy, grad=0.0, paare=1):
        """Paare nebeneinander, 11 cm hoch, Spitzen nach vorn."""
        breit = 0.22 * paare
        self.ding(name, cx, cy, grad, [q(-breit / 2 + 0.055 + 0.11 * i, 0, 0.09, 0.28, 0.0, 0.11) for i in range(2 * paare)], "#6b4a3a")

    def ball(self, name, cx, cy, radius=0.11):
        self.ding(name, cx, cy, 0.0, [z(0, 0, radius, 0.0, 2 * radius)], "#d9a13b")

    def kloetze(self, name, cx, cy, anzahl=8, streu=0.35, saat=1):
        """Bauklötze und kleines Spielzeug, 4 bis 9 cm, verstreut im Umkreis streu."""
        r = np.random.default_rng(saat)
        teile = []
        for _ in range(anzahl):
            a, w, g = streu * math.sqrt(r.random()), 2 * math.pi * r.random(), r.uniform(0.04, 0.09)
            teile.append(q(a * math.cos(w), a * math.sin(w), g, g * r.uniform(0.8, 1.5), 0.0, g))
        self.ding(name, cx, cy, 0.0, teile, "#4f8fc0")

    def napf(self, name, cx, cy, radius=0.10):
        self.ding(name, cx, cy, 0.0, [z(0, 0, radius, 0.0, 0.05)], METALL)

    def saeule(self, name, cx, cy, breite=0.30, tiefe=0.30, grad=0.0):
        """Eine Stütze des Hauses, bis zur Decke."""
        self.kasten(name, cx, cy, grad, breite, tiefe, self.hoehe, farbe="#efe9df")

    # ---- Prüfen, Zeichnen, Speichern -------------------------------------------------------------------------------------------

    def _welt(self, wann):
        koerper, klinken = [], []
        for name in self.tueren:
            formen, griffe = self._blaetter(name, wann)
            if formen:
                koerper.append(dict(name="Türblatt " + name, farbe=WEISS, boxes=[k for f in formen for k in _streifen(f)]))
            klinken += [k for f in griffe for k in _streifen(f)]
        if klinken:
            koerper.append(dict(name="Türklinken", farbe=GRAU, boxes=klinken))
        koerper += [dict(name=d["name"], farbe=d["farbe"], boxes=[k for f in d[wann] for k in _streifen(f)]) for d in self.dinge if d[wann]]
        for k in koerper:
            k["boxes"] = [[round(float(v), 4) for v in b] for b in k["boxes"]]
        erster = next(r for r in self.raeume.values() if r["ziel"])
        ziel = lambda z: [z[0], z[1], round(math.radians(z[2]), 4)]                                                                  # noqa: E731
        raeume = {n: dict(titel=r["titel"], box=r["box"], boden=r["boden"], **({"ziel": ziel(r["ziel"])} if r["ziel"] else {})) for n, r in self.raeume.items()}
        return dict(format=2, name=self.titel, description=self.beschreibung, units="metres, world frame; x east, y north, z up", start=ziel(erster["ziel"]),
                    walls=dict(thickness=self.wandstaerke, height=self.hoehe), rooms=raeume,
                    doors=[dict(name=n, box=t["kasten"], height=t["hoehe"]) for n, t in self.tueren.items()], floor_patches=self.boden, bodies=koerper, mapping_route=[])

    def _frei(self, wann, zelle=0.01):
        """(Raster des freien Bodens, Ursprung): alles unter der Höhe des Roboters zählt."""
        x0, y0 = min(r["box"][0] for r in self.raeume.values()) - 0.2, min(r["box"][2] for r in self.raeume.values()) - 0.2
        x1, y1 = max(r["box"][1] for r in self.raeume.values()) + 0.2, max(r["box"][3] for r in self.raeume.values()) + 0.2
        frei = np.zeros((int((x1 - x0) / zelle) + 1, int((y1 - y0) / zelle) + 1), dtype=bool)
        fleck = lambda b: (slice(max(0, round((b[0] - x0) / zelle)), max(0, round((b[1] - x0) / zelle))),                             # noqa: E731
                           slice(max(0, round((b[2] - y0) / zelle)), max(0, round((b[3] - y0) / zelle))))
        for r in self.raeume.values():
            frei[fleck(r["box"])] = True
        for t in self.tueren.values():
            frei[fleck(t["kasten"])] = True
        for k in self._welt(wann)["bodies"]:
            for b in k["boxes"]:
                if b[4] < HOCH and b[5] > 0.02:
                    a, c = fleck(b)
                    frei[slice(a.start, max(a.stop, a.start + 1)), slice(c.start, max(c.stop, c.start + 1))] = False
        return frei, (x0, y0), zelle

    def erreichbar(self, wann, radius=0.32):
        """Räume, deren Ziel ein rundes Gerät mit diesem Radius vom ersten Ziel aus erreicht."""
        from scipy.ndimage import distance_transform_edt, label
        frei, (x0, y0), zelle = self._frei(wann)
        teile, _ = label(distance_transform_edt(np.pad(frei, 1))[1:-1, 1:-1] * zelle >= radius)
        ziele = {n: teile[round((r["ziel"][0] - x0) / zelle), round((r["ziel"][1] - y0) / zelle)] for n, r in self.raeume.items() if r["ziel"]}
        erster = next(iter(ziele.values()))
        return {n: bool(t and t == erster) for n, t in ziele.items()}

    def pruefen(self):
        """Liste dessen, was nicht stimmt; leer ist gut."""
        klagen, namen = [], list(self.raeume)
        for i, a in enumerate(namen):
            for b in namen[i + 1:]:
                A, B = self.raeume[a]["box"], self.raeume[b]["box"]
                luecke_x, luecke_y = max(A[0], B[0]) - min(A[1], B[1]), max(A[2], B[2]) - min(A[3], B[3])
                if luecke_x < self.wandstaerke - 0.005 and luecke_y < self.wandstaerke - 0.005:
                    klagen.append(f"{a} und {b} liegen näher als eine Wandstärke beieinander oder ineinander")
        if not any(r["ziel"] for r in self.raeume.values()):
            return klagen + ["kein Raum hat ein Ziel"]
        for wann in ("karte", "jetzt"):
            koerper = [(k["name"], k["boxes"]) for k in self._welt(wann)["bodies"]]
            for name, kaesten in koerper:
                drin = [any(r["box"][0] - 0.012 <= b[0] and b[1] <= r["box"][1] + 0.012 and r["box"][2] - 0.012 <= b[2] and b[3] <= r["box"][3] + 0.012
                            for r in self.raeume.values()) for b in kaesten]
                in_tuer = [any(b[1] > t["kasten"][0] - 0.02 and b[0] < t["kasten"][1] + 0.02 and b[3] > t["kasten"][2] - 0.02 and b[2] < t["kasten"][3] + 0.02
                               for t in self.tueren.values()) for b in kaesten]
                schlecht = [b for b, d, t in zip(kaesten, drin, in_tuer) if not d and not t]
                if schlecht:
                    klagen.append(f"[{wann}] {name} ragt aus dem Raum oder in eine Wand, bei x {schlecht[0][0]:.2f} bis {schlecht[0][1]:.2f}, y {schlecht[0][2]:.2f} bis {schlecht[0][3]:.2f}")
            for i, (a, ka) in enumerate(koerper):
                for b, kb in koerper[i + 1:]:
                    if a == "Türklinken" or b == "Türklinken":
                        continue
                    tief = max((min(p[1], r[1]) - max(p[0], r[0]) if min(p[1], r[1]) - max(p[0], r[0]) < min(p[3], r[3]) - max(p[2], r[2]) else min(p[3], r[3]) - max(p[2], r[2])
                                for p in ka for r in kb if min(p[5], r[5]) - max(p[4], r[4]) > 0.005 and min(p[1], r[1]) > max(p[0], r[0]) and min(p[3], r[3]) > max(p[2], r[2])), default=0.0)
                    if tief > 0.03:
                        klagen.append(f"[{wann}] {a} und {b} stecken {100 * tief:.0f} cm ineinander")
        from scipy.ndimage import distance_transform_edt
        frei, (x0, y0), zelle = self._frei("karte")
        weit = distance_transform_edt(np.pad(frei, 1))[1:-1, 1:-1] * zelle
        for n, r in self.raeume.items():
            if r["ziel"]:
                luft = weit[round((r["ziel"][0] - x0) / zelle), round((r["ziel"][1] - y0) / zelle)]
                if luft < 0.40:
                    klagen.append(f"[karte] am Ziel von {n} sind nur {100 * luft:.0f} cm Platz ringsum, es müssen 40 sein: Dort hat jemand den Roboter hingefahren und gedreht")
        if not klagen:
            for n, ja in self.erreichbar("karte").items():
                if not ja:
                    klagen.append(f"[karte] zum Ziel von {n} kommt ein 64 cm breites Gerät nicht hin; niemand konnte es ihm zeigen, also ziel=None oder mehr Platz")
        anzahl = sum(len(k["boxes"]) for k in self._welt("jetzt")["bodies"])
        if anzahl > 900:
            klagen.append(f"zu viele Einzelteile ({anzahl}, höchstens 900): weniger schräge oder runde Dinge")
        return klagen

    def bild(self, pfad, breite=1000):
        """Beide Zustände untereinander von oben; dunkler heißt höher, der Punkt mit Strich ist das Ziel eines Raums."""
        from PIL import Image, ImageDraw
        x0, y0 = min(r["box"][0] for r in self.raeume.values()) - 0.15, min(r["box"][2] for r in self.raeume.values()) - 0.15
        x1, y1 = max(r["box"][1] for r in self.raeume.values()) + 0.15, max(r["box"][3] for r in self.raeume.values()) + 0.15
        m = breite / (x1 - x0)
        hoch = int((y1 - y0) * m)
        im = Image.new("RGB", (breite, 2 * hoch + 60), "white")
        d = ImageDraw.Draw(im)
        for k, wann in enumerate(("karte", "jetzt")):
            oben = 30 + k * (hoch + 30)
            P = lambda b: [(b[0] - x0) * m, oben + (y1 - b[3]) * m, (b[1] - x0) * m, oben + (y1 - b[2]) * m]                          # noqa: E731,B023
            d.text((6, oben - 18), f"{self.kennung} ({self.stufe}): {'beim Kartieren' if wann == 'karte' else 'jetzt'}", fill="black")
            d.rectangle([0, oben, breite, oben + hoch], fill="#4a4a4a")
            for r in self.raeume.values():
                d.rectangle(P(r["box"]), fill="#f3ede2")
            for t in self.tueren.values():
                d.rectangle(P(t["kasten"]), fill="#ffe9a8")
            for f in self.boden:
                d.rectangle(P(f["box"]), outline="#7d93a8")
            for koerper in self._welt(wann)["bodies"]:
                for b in sorted(koerper["boxes"], key=lambda b: b[5]):
                    tief = int(200 - 110 * min(b[5], 1.35) / 1.35)
                    d.rectangle(P(b), fill="#c03030" if koerper["name"] == "Türklinken" else (tief, tief + 10, min(255, tief + 30)))
            for n, r in self.raeume.items():
                d.text(((r["box"][0] - x0) * m + 4, oben + (y1 - r["box"][3]) * m + 3), r["titel"], fill="#803000")
                if r["ziel"]:
                    a, b, g = r["ziel"]
                    u, v = (a - x0) * m, oben + (y1 - b) * m
                    d.ellipse([u - 5, v - 5, u + 5, v + 5], fill="#0a7a3a")
                    d.line([u, v, u + 22 * math.cos(math.radians(g)), v - 22 * math.sin(math.radians(g))], fill="#0a7a3a", width=3)
        im.save(pfad)

    def speichern(self, ordner):
        """Prüft und schreibt <kennung>.json und <kennung>.png. Mit Klagen wird nichts geschrieben."""
        klagen = self.pruefen()
        Path(ordner).mkdir(parents=True, exist_ok=True)
        self.bild(Path(ordner) / f"{self.kennung}.png")
        if klagen:
            print(f"{self.kennung}: noch nicht gespeichert")
            print("\n".join("  - " + k for k in klagen))
            return False
        jetzt = self.erreichbar("jetzt")
        daten = dict(kennung=self.kennung, titel=self.titel, stufe=self.stufe, beschreibung=self.beschreibung, aenderungen=self.aenderungen,
                     karte=self._welt("karte"), jetzt=self._welt("jetzt"))
        (Path(ordner) / f"{self.kennung}.json").write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
        teile = sum(len(k["boxes"]) for k in daten["jetzt"]["bodies"])
        print(f"{self.kennung}: gespeichert, {len(self.raeume)} Räume, {len(self.tueren)} Türen und Durchgänge, {teile} Einzelteile, "
              f"{len(self.aenderungen)} Änderungen; jetzt mit 64 cm Breite erreichbar: {', '.join(n for n, ja in jetzt.items() if ja)}"
              + (f"; nicht erreichbar: {', '.join(n for n, ja in jetzt.items() if not ja)}" if not all(jetzt.values()) else ""))
        return True
