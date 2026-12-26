"""spl – Zeichner für den lesbaren Stromlaufplan der PMU Rev A3.

Jede Seite wird in einer Datei ``seite_NN_*.py`` beschrieben: Bauteile werden auf
einem Raster platziert und mit Leitungen verbunden. Netznamen (Fahnen, Masse- und
Versorgungssymbole) verbinden über Seiten hinweg.

Beim Bauen prüft spl jede gezeichnete Verbindung gegen die Netzliste des
KiCad-Schaltplans: Was im Plan verbunden aussieht, muss in der Netzliste
verbunden sein, und jeder Anschluss jedes Bauteils muss genau einmal im Plan
vorkommen. Der Plan ist damit eine geprüfte Darstellung, keine zweite Quelle.

Koordinaten: Rastereinheiten (1 Einheit = 2,54 mm), Ursprung links oben,
x nach rechts, y nach unten. Seite A3 quer = 165 x 116 Einheiten.
"""
import collections
import math
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

U = 2.54                       # mm je Rastereinheit
PAGE_W, PAGE_H = 420.0, 297.0  # A3 quer, mm
GW, GH = PAGE_W / U, PAGE_H / U
DRAW_X0, DRAW_Y0, DRAW_X1, DRAW_Y1 = 3, 3, 162, 113     # zeichenbarer Bereich
TITLE_X0, TITLE_Y0 = 100, 104                             # Schriftfeld (rechts unten) freihalten

HERE = os.path.dirname(os.path.abspath(__file__))
SCH = os.path.normpath(os.path.join(HERE, "..", "..", "kicad", "HomeMy_PMU_RevA.kicad_sch"))

HEAVY = "#9b1c1c"   # Hochstromleitungen
INK = "#111"
GREY = "#666"
LABEL = "#1d3d7a"

# ---------------------------------------------------------------- Netzliste
_NL = None


def netlist():
    """Lädt die Netzliste (kicad-cli-Export des A3-Schaltplans oder $PMU_NETLIST)."""
    global _NL
    if _NL:
        return _NL
    path = os.environ.get("PMU_NETLIST")
    if not path:
        tmp = tempfile.mkdtemp(prefix="spl-")
        path = os.path.join(tmp, "netlist.xml")
        env = dict(os.environ)
        env.setdefault("HOME", tmp)
        r = subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml", "-o", path, SCH],
                           capture_output=True, text=True, env=env)
        if not os.path.exists(path):
            raise SystemExit("Netzlistenexport fehlgeschlagen:\n" + r.stdout + r.stderr)
    root = ET.parse(path).getroot()
    comps, pins, nets = {}, collections.defaultdict(dict), collections.defaultdict(set)
    for c in root.find("components"):
        fields = {x.get("name"): x.text for x in (c.find("fields") or [])}
        props = {p.get("name"): p.get("value") for p in c.findall("property")}
        comps[c.get("ref")] = {"value": c.findtext("value") or "", "mpn": fields.get("MPN") or props.get("MPN") or "",
                               "footprint": c.findtext("footprint") or "", "dnp": "dnp" in props}
    for net in root.find("nets"):
        name = net.get("name")
        for nd in net.findall("node"):
            fn = nd.get("pinfunction") or nd.get("pin")
            role = re.sub(r"_\d+$", "", fn)
            pins[nd.get("ref")][nd.get("pin")] = (name, role)
            nets[name].add((nd.get("ref"), nd.get("pin")))
    _NL = {"comps": comps, "pins": pins, "nets": nets, "path": path}
    return _NL


def is_nc(net):
    return net.startswith("unconnected-")


def natkey(s):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", str(s))]


def short_value(ref):
    """Kurzer Wert für die Beschriftung (R/C: Wert und Spannung, sonst Teilenummer)."""
    c = netlist()["comps"][ref]
    v = c["value"].strip()
    if re.match(r"^(R|TH)\d", ref):
        m = re.match(r"^(\d+(?:\.\d+)?)(?:([RrKkMm])(\d+(?!\d*%))?)?", v)
        if not m:
            return v.split()[0]
        return m.group(0) if m.group(2) else m.group(1) + " Ω"
    if re.match(r"^RSH\d", ref):
        return "0,5 mΩ, 4-Leiter (Kelvin)"
    if re.match(r"^C\d", ref):
        m = re.match(r"^([\d.]+)\s*([pnuµm]?F?)", v)
        cap = (m.group(1) + (m.group(2) or "")) if m else v.split()[0]
        cap = cap.replace("u", "µ")
        if not cap.endswith("F"):
            cap += "F"
        vm = re.search(r"(\d+)\s*V", v)
        return cap + (" " + vm.group(1) + "V" if vm else "")
    mpn = c["mpn"] or v
    return mpn.split("#")[0]


def show(ref):
    """Zeigt Anschlussnamen (Funktion), Pinnummern und Netze eines Bauteils – Hilfe beim Zeichnen."""
    nl = netlist()
    c = nl["comps"][ref]
    print(f"{ref}: {c['value']} | {c['mpn']} | {c['footprint'].split(':')[-1]}{' | DNP' if c['dnp'] else ''}")
    groups = collections.defaultdict(list)
    for num, (net, role) in nl["pins"][ref].items():
        groups[role].append((num, net))
    for role, items in sorted(groups.items(), key=lambda t: natkey(min(n for n, _ in t[1]))):
        nets = sorted({n for _, n in items})
        others = sorted({r for n in nets if not is_nc(n) for r, _ in nl["nets"][n]} - {ref}, key=natkey)
        print(f"  {role:<16} Pin {','.join(sorted((n for n, _ in items), key=natkey)):<10} Netz {'/'.join(nets):<26} "
              f"-> {' '.join(others[:14])}{' …' if len(others) > 14 else ''}")


# ---------------------------------------------------------------- Geometrie
def _rot(x, y, rot, mirror):
    if mirror:
        x = -x
    r = rot % 360
    if r == 0:
        return x, y
    if r == 90:
        return -y, x
    if r == 180:
        return -x, -y
    if r == 270:
        return y, -x
    raise ValueError("Drehung nur 0/90/180/270")


def _key(pt):
    return (round(pt[0] * 100), round(pt[1] * 100))


class Pin:
    def __init__(self, comp, role, x, y, nums, net):
        self.comp, self.role, self.x, self.y, self.nums, self.net = comp, role, x, y, nums, net

    @property
    def pt(self):
        return (self.x, self.y)

    def __iter__(self):
        return iter((self.x, self.y))

    def __getitem__(self, i):
        return (self.x, self.y)[i]

    def __repr__(self):
        return f"{self.comp.ref}.{self.role}({'/'.join(self.nums)})@({self.x},{self.y})"


def P(a):
    """Punkt aus Pin oder Tupel."""
    if isinstance(a, Pin):
        return (a.x, a.y)
    return (float(a[0]), float(a[1]))


# ---------------------------------------------------------------- Symbole
# Jede Funktion liefert (Grafik, Pins, Körperrechteck) in lokalen Koordinaten.
# Grafik: ("line", [(x,y),...], breite_mm) | ("poly", pts, fill) | ("circle", cx, cy, r, fill)
#         | ("rect", x0, y0, x1, y1, fill, dash) | ("text", x, y, s, size_mm, anchor)

def _sym_r(_):
    g = [("line", [(0, 0), (1, 0)], .25), ("line", [(3, 0), (4, 0)], .25), ("rect", 1, -.45, 3, .45, None, None)]
    return g, {"1": (0, 0), "2": (4, 0)}, (1, -.5, 3, .5)


def _sym_ntc(_):
    g, p, b = _sym_r(_)
    g += [("line", [(1.1, .85), (2.9, -.85), (3.4, -.85)], .2), ("text", 3.3, .75, "ϑ", 1.6, "start")]
    return g, p, b


def _sym_c(_):
    g = [("line", [(0, 0), (1.75, 0)], .25), ("line", [(2.25, 0), (4, 0)], .25),
         ("line", [(1.75, -1), (1.75, 1)], .45), ("line", [(2.25, -1), (2.25, 1)], .45)]
    return g, {"1": (0, 0), "2": (4, 0)}, (1.6, -1.05, 2.4, 1.05)


def _sym_cp(_):
    g = [("line", [(0, 0), (1.75, 0)], .25), ("line", [(2.55, 0), (4, 0)], .25),
         ("rect", 1.55, -1, 1.75, 1, None, None), ("rect", 2.25, -1, 2.55, 1, INK, None),
         ("text", 1.05, -1.0, "+", 2.0, "middle")]
    return g, {"1": (0, 0), "2": (4, 0)}, (1.5, -1.05, 2.6, 1.05)


def _diode_core(kind):
    g = [("line", [(0, 0), (1.4, 0)], .25), ("line", [(2.6, 0), (4, 0)], .25),
         ("poly", [(1.4, -.8), (1.4, .8), (2.6, 0)], None), ("line", [(2.6, -.8), (2.6, .8)], .3)]
    if kind == "z":
        g.append(("line", [(2.6, .8), (2.25, .8)], .3))
    if kind == "s":
        g += [("line", [(2.6, -.8), (2.9, -.8), (2.9, -.55)], .3), ("line", [(2.6, .8), (2.3, .8), (2.3, .55)], .3)]
    return g


def _sym_d(_):
    return _diode_core(""), {"A": (0, 0), "K": (4, 0)}, (1.3, -.9, 2.7, .9)


def _sym_dz(_):
    return _diode_core("z"), {"A": (0, 0), "K": (4, 0)}, (1.3, -.9, 2.7, .9)


def _sym_ds(_):
    return _diode_core("s"), {"A": (0, 0), "K": (4, 0)}, (1.3, -.9, 3.0, .9)


def _sym_tvs2(_):
    g = [("line", [(0, 0), (1, 0)], .25), ("line", [(3, 0), (4, 0)], .25),
         ("poly", [(1, -.8), (1, .8), (2, 0)], None), ("poly", [(3, -.8), (3, .8), (2, 0)], None),
         ("line", [(1.7, -.8), (2, -.8), (2, .8), (2.3, .8)], .3)]
    return g, {"TVS_A": (0, 0), "TVS_B": (4, 0)}, (.9, -.9, 3.1, .9)


def _mos_core(p_channel, body_diode):
    g = [("line", [(0, 0), (1.4, 0)], .25), ("line", [(1.4, -1), (1.4, 1)], .3),
         ("line", [(1.8, -1.1), (1.8, -.5)], .35), ("line", [(1.8, -.25), (1.8, .25)], .35), ("line", [(1.8, .5), (1.8, 1.1)], .35),
         ("line", [(1.8, -.8), (3, -.8), (3, -3)], .25), ("line", [(1.8, .8), (3, .8), (3, 3)], .25)]
    if not p_channel:   # N: Bulk an Source (unten), Pfeil zum Kanal
        g += [("line", [(2.3, 0), (3, 0), (3, .8)], .25), ("poly", [(1.85, 0), (2.4, -.3), (2.4, .3)], INK)]
    else:               # P: Bulk an Source (oben), Pfeil vom Kanal weg
        g += [("line", [(1.85, 0), (3, 0), (3, -.8)], .25), ("poly", [(2.45, 0), (1.95, -.3), (1.95, .3)], INK)]
    if body_diode:
        if not p_channel:   # Kathode oben (Drain)
            g += [("line", [(3, 1.7), (3.9, 1.7), (3.9, .4)], .2), ("poly", [(3.5, .4), (4.3, .4), (3.9, -.3)], None),
                  ("line", [(3.5, -.3), (4.3, -.3)], .25), ("line", [(3.9, -.3), (3.9, -1.7), (3, -1.7)], .2),
                  ("circle", 3, 1.7, .12, INK), ("circle", 3, -1.7, .12, INK)]
        else:
            g += [("line", [(3, 1.7), (3.9, 1.7), (3.9, .3)], .2), ("poly", [(3.5, -.4), (4.3, -.4), (3.9, .3)], None),
                  ("line", [(3.5, .3), (4.3, .3)], .25), ("line", [(3.9, -.4), (3.9, -1.7), (3, -1.7)], .2),
                  ("circle", 3, 1.7, .12, INK), ("circle", 3, -1.7, .12, INK)]
    return g


def _sym_nmos(o):
    pins = {"G": (0, 0), "D": (3, -3), "S": (3, 3)}
    return _mos_core(False, o.get("body_diode", False)), pins, (1.2, -1.3, 4.4 if o.get("body_diode") else 3.2, 1.3)


def _sym_pmos(o):
    pins = {"G": (0, 0), "S": (3, -3), "D": (3, 3)}
    return _mos_core(True, o.get("body_diode", False)), pins, (1.2, -1.3, 4.4 if o.get("body_diode") else 3.2, 1.3)


def _sym_npn(_):
    g = [("line", [(0, 0), (1.6, 0)], .25), ("line", [(1.6, -1), (1.6, 1)], .4),
         ("line", [(1.6, -.45), (3, -1.4), (3, -3)], .25), ("line", [(1.6, .45), (3, 1.4), (3, 3)], .25),
         ("poly", [(3, 1.4), (2.35, 1.3), (2.6, .9)], INK), ("circle", 2.3, 0, 1.75, None)]
    return g, {"B": (0, 0), "C": (3, -3), "E": (3, 3)}, (.55, -1.75, 4.05, 1.75)


def _sym_shunt(_):
    g = [("line", [(0, 0), (2, 0)], .25), ("line", [(6, 0), (8, 0)], .25), ("rect", 2, -.6, 6, .6, None, None),
         ("line", [(3, .6), (3, 2)], .2), ("line", [(5, .6), (5, 2)], .2)]
    return g, {"FORCE_P": (0, 0), "FORCE_N": (8, 0), "SENSE_P": (3, 2), "SENSE_N": (5, 2)}, (2, -.7, 6, .7)


def _sym_esd(_):
    """Zweiseitige Schutzdiode, Anschlüsse über die Pinnummern 1 und 2."""
    g, _, body = _sym_tvs2(_)
    return g, {"1": (0, 0), "2": (4, 0)}, body


def _sym_opto(_):
    g = [("rect", 1.5, -2.6, 6.5, 2.6, None, (.6, .4)),
         ("line", [(0, -1), (3, -1), (3, -.5)], .25), ("poly", [(2.5, -.5), (3.5, -.5), (3, .3)], None),
         ("line", [(2.5, .3), (3.5, .3)], .3), ("line", [(3, .3), (3, 1), (0, 1)], .25),
         ("line", [(3.6, -.3), (4.4, .2)], .2), ("poly", [(4.4, .2), (4.05, .2), (4.3, -.05)], INK),
         ("line", [(3.6, .3), (4.4, .8)], .2), ("poly", [(4.4, .8), (4.05, .8), (4.3, .55)], INK),
         ("line", [(5, -.9), (5, .9)], .4), ("line", [(5, -.4), (6, -1), (8, -1)], .25),
         ("line", [(5, .4), (6, 1), (8, 1)], .25), ("poly", [(6, 1), (5.45, .95), (5.65, .6)], INK)]
    return g, {"A": (0, -1), "K": (0, 1), "C": (8, -1), "E": (8, 1)}, (1.5, -2.6, 6.5, 2.6)


def _sym_tp(_):
    return [("line", [(0, 0), (0, -.8)], .25), ("circle", 0, -1.2, .4, None)], {"1": (0, 0)}, (-.45, -1.65, .45, -.75)


def _sym_bc(_):
    g = [("line", [(0, 0), (0, -.8)], .25), ("circle", 0, -1.5, .7, None),
         ("line", [(-.5, -2.0), (.5, -1.0)], .2), ("line", [(-.5, -1.0), (.5, -2.0)], .2)]
    return g, {"1": (0, 0)}, (-.75, -2.25, .75, -.75)


def _sym_nt(_):
    g = [("line", [(0, 0), (1.5, 0)], .25), ("line", [(2.5, 0), (4, 0)], .25), ("line", [(1.5, 0), (2.5, 0)], 1.0)]
    return g, {"1": (0, 0), "2": (4, 0)}, (1.4, -.5, 2.6, .5)


SYMBOLS = {"R": _sym_r, "NTC": _sym_ntc, "C": _sym_c, "CP": _sym_cp, "D": _sym_d, "DZ": _sym_dz, "DS": _sym_ds,
           "TVS2": _sym_tvs2, "ESD": _sym_esd, "NMOS": _sym_nmos, "PMOS": _sym_pmos, "NPN": _sym_npn, "SHUNT": _sym_shunt,
           "OPTO": _sym_opto, "TP": _sym_tp, "BC": _sym_bc, "NT": _sym_nt}

TWO_TERMINAL = {"R", "NTC", "C", "CP", "D", "DZ", "DS", "TVS2", "ESD", "NT"}
ROLE_ALIAS = {"S": {"S", "S_LEADS_2_TO_8"}, "D": {"D", "D_TAB"}}


def _text_w(s, size):
    return len(s) * size * 0.63 / U   # grobe Textbreite in Rastereinheiten (DejaVu Sans)


# ---------------------------------------------------------------- Bauteil
class Comp:
    def __init__(self, page, ref, sym, x, y, rot=0, mirror=False, lab=None, text=None, opts=None,
                 graphics=None, pins_local=None, body_local=None, label_lines=None):
        nl = netlist()
        if ref not in nl["comps"]:
            raise SystemExit(f"{ref} gibt es in der Netzliste nicht")
        self.page, self.ref, self.sym, self.x, self.y, self.rot, self.mirror = page, ref, sym, x, y, rot, mirror
        opts = opts or {}
        if graphics is None:
            graphics, pins_local, body_local = SYMBOLS[sym](opts)
        self.graphics_local = graphics
        groups = collections.defaultdict(list)
        for num, (net, role) in nl["pins"][ref].items():
            groups[role].append(num)
        used = set()
        self.pins = {}
        for role, (lx, ly) in pins_local.items():
            match = [r for r in groups if r == role or r in ROLE_ALIAS.get(role, ())]
            if not match and role in nl["pins"][ref]:      # Symbolanschluss über Pinnummer
                match = [nl["pins"][ref][role][1]]
            if len(match) != 1:
                raise SystemExit(f"{ref}: Symbolanschluss {role} passt zu Netzlisten-Anschlüssen {match} "
                                 f"(vorhanden: {sorted(groups)})")
            nums = sorted(groups[match[0]], key=natkey)
            netsset = {nl["pins"][ref][n][0] for n in nums}
            if len(netsset) > 1 and all(is_nc(x) for x in netsset):
                netsset = {sorted(netsset)[0]}
            if len(netsset) != 1:
                raise SystemExit(f"{ref}.{role}: Anschlüsse {nums} liegen auf verschiedenen Netzen {netsset}")
            used.add(match[0])
            gx, gy = self.tf(lx, ly)
            self.pins[role] = Pin(self, role, gx, gy, nums, netsset.pop())
        missing = sorted(set(groups) - used)
        if missing:
            raise SystemExit(f"{ref}: nicht gezeichnete Anschlüsse {missing}")
        bx0, by0, bx1, by1 = body_local
        c = [self.tf(bx0, by0), self.tf(bx1, by1)]
        self.body = (min(c[0][0], c[1][0]), min(c[0][1], c[1][1]), max(c[0][0], c[1][0]), max(c[0][1], c[1][1]))
        self.lab, self.text, self.label_lines = lab, text, label_lines

    def tf(self, lx, ly):
        rx, ry = _rot(lx, ly, self.rot, self.mirror)
        return (self.x + rx, self.y + ry)

    def __getitem__(self, role):
        role = str(role)
        if role in self.pins:
            return self.pins[role]
        for r, p in self.pins.items():   # auch über Pinnummer erreichbar
            if role in p.nums:
                return p
        raise KeyError(f"{self.ref} hat keinen Anschluss {role}; vorhanden: {list(self.pins)}")

    @property
    def dnp(self):
        return netlist()["comps"][self.ref]["dnp"]

    def label_text(self):
        if self.label_lines is not None:
            return self.label_lines
        lines = [self.ref, self.text if self.text is not None else short_value(self.ref)]
        if self.dnp:
            lines.append("nicht bestückt")
        return [x for x in lines if x]


# ---------------------------------------------------------------- Seite
class Page:
    def __init__(self, number, title):
        self.number, self.title = number, title
        self.comps = {}
        self.wires = []      # (p1, p2, heavy)
        self.labels = []     # dict(pt, net, kind, dir)
        self.ncs = []        # Pin
        self.extra = []      # freie Grafik (Rahmen, Texte)

    # --- Bauteile
    def add(self, ref, sym, x, y, rot=0, mirror=False, lab=None, text=None, **opts):
        """Platziert ein Bauteil. sym: R, C, CP, NTC, D, DZ, DS, TVS2, ESD, NMOS, PMOS, NPN, SHUNT, OPTO, TP, BC, NT.
        Pin 1 (bzw. G/A/B/FORCE_P) liegt bei (x, y). rot: 0/90/180/270 im Uhrzeigersinn.
        lab: Beschriftung 'above'|'below'|'left'|'right' oder (dx, dy) relativ zum Körpermittelpunkt."""
        if ref in self.comps:
            raise SystemExit(f"{ref} ist auf Seite {self.number} doppelt gezeichnet")
        c = Comp(self, ref, sym, x, y, rot, mirror, lab, text, opts)
        self.comps[ref] = c
        return c

    def ic(self, ref, x, y, left=(), right=(), top=(), bottom=(), w=None, pitch=2, text=None, lab=None):
        """IC als Kasten. left/right/top/bottom: Listen von Anschlussnamen (Netzlisten-Funktion, z. B. 'EN', 'VS');
        None lässt eine Lücke. (x, y) ist die linke obere Ecke des Kastens. Pins liegen 2 Einheiten außerhalb."""
        nl = netlist()
        groups = collections.defaultdict(list)
        for num, (net, role) in nl["pins"][ref].items():
            groups[role].append(num)
        n_lr = max(len(left), len(right), 1)
        n_tb = max(len(top), len(bottom), 0)
        names = [r for r in list(left) + list(right) if r]
        if w is None:
            longest_l = max([_text_w(r, 1.4) for r in left if r] + [0])
            longest_r = max([_text_w(r, 1.4) for r in right if r] + [0])
            w = max(6, math.ceil(longest_l + longest_r + 2), (n_tb + 1) * pitch)
        h = (n_lr + 1) * pitch
        g = [("rect", 0, 0, w, h, None, None)]
        pins = {}

        def pinlabel(role):
            return role

        for i, r in enumerate(left):
            if r is None:
                continue
            yy = (i + 1) * pitch
            pins[r] = (-2, yy)
            g += [("line", [(-2, yy), (0, yy)], .25), ("text", .35, yy, pinlabel(r), 1.4, "start"),
                  ("pinnum", -1, yy - .8, r, 1.1, "middle")]
        for i, r in enumerate(right):
            if r is None:
                continue
            yy = (i + 1) * pitch
            pins[r] = (w + 2, yy)
            g += [("line", [(w, yy), (w + 2, yy)], .25), ("text", w - .35, yy, pinlabel(r), 1.4, "end"),
                  ("pinnum", w + 1, yy - .8, r, 1.1, "middle")]
        for i, r in enumerate(top):
            if r is None:
                continue
            xx = (i + 1) * pitch
            pins[r] = (xx, -2)
            g += [("line", [(xx, -2), (xx, 0)], .25), ("vtext", xx, .4, pinlabel(r), 1.4, "end"),
                  ("pinnum", xx + .5, -1.1, r, 1.1, "start")]
        for i, r in enumerate(bottom):
            if r is None:
                continue
            xx = (i + 1) * pitch
            pins[r] = (xx, h + 2)
            g += [("line", [(xx, h), (xx, h + 2)], .25), ("vtext", xx, h - .4, pinlabel(r), 1.4, "start"),
                  ("pinnum", xx + .5, h + 1.1, r, 1.1, "start")]
        # Pinnummern-Text auflösen
        g2 = []
        for item in g:
            if item[0] == "pinnum":
                _, px, py, role, size, anc = item
                match = [rr for rr in groups if rr == role]
                nums = ",".join(sorted(groups[match[0]], key=natkey)) if match else "?"
                g2.append(("text", px, py, nums, size, anc))
            else:
                g2.append(item)
        lines = [ref, text if text is not None else short_value(ref)]
        c = Comp(self, ref, "IC", x, y, graphics=g2, pins_local=pins, body_local=(0, 0, w, h),
                 lab=lab or "above", label_lines=lines)
        c.ic_size = (w, h)
        if ref in self.comps:
            raise SystemExit(f"{ref} ist auf Seite {self.number} doppelt gezeichnet")
        self.comps[ref] = c
        return c

    def conn(self, ref, x, y, side="left", pitch=2, order=None, text=None, lab=None, w=None):
        """Steckverbinder als Kasten mit Pins auf einer Seite (side='left': Pins zeigen nach links).
        Gleiche Anschlussnamen (z. B. J1 Pin 1–8) werden zu einem Pin zusammengefasst."""
        nl = netlist()
        groups = collections.defaultdict(list)
        for num, (net, role) in nl["pins"][ref].items():
            groups[role].append(num)
        roles = order or sorted(groups, key=lambda r: natkey(min(groups[r], key=natkey)))
        def _numtxt(r):
            nums = sorted(groups[r], key=natkey)
            return nums[0] if len(nums) == 1 else f"{nums[0]}–{nums[-1]}"
        if w is None:
            w = max(4, math.ceil(max(_text_w(_numtxt(r), 1.4) for r in roles) + 1.5))
        h = (len(roles) + 1) * pitch
        g = [("rect", 0, 0, w, h, None, None)]
        pins = {}
        for i, r in enumerate(roles):
            yy = (i + 1) * pitch
            nums = sorted(groups[r], key=natkey)
            numtxt = nums[0] if len(nums) == 1 else f"{nums[0]}–{nums[-1]}"
            if side == "left":
                pins[r] = (-2, yy)
                g += [("line", [(-2, yy), (0, yy)], .25), ("text", .35, yy, numtxt, 1.4, "start")]
            else:
                pins[r] = (w + 2, yy)
                g += [("line", [(w, yy), (w + 2, yy)], .25), ("text", w - .35, yy, numtxt, 1.4, "end")]
        lines = [ref, text if text is not None else short_value(ref)]
        c = Comp(self, ref, "CONN", x, y, graphics=g, pins_local=pins, body_local=(0, 0, w, h),
                 lab=lab or "above", label_lines=lines)
        if ref in self.comps:
            raise SystemExit(f"{ref} ist auf Seite {self.number} doppelt gezeichnet")
        self.comps[ref] = c
        return c

    # --- Leitungen und Netznamen
    def wire(self, *pts, heavy=False):
        """Leitung durch die Punkte (Pins oder (x, y)). Jedes Teilstück muss waagrecht oder senkrecht sein."""
        q = [P(a) for a in pts]
        for a, b in zip(q, q[1:]):
            self.wires.append((a, b, heavy))
        return q[-1]

    def L(self, a, b, first="h", heavy=False):
        """Winkelleitung von a nach b: erst waagrecht (first='h') oder erst senkrecht ('v')."""
        a, b = P(a), P(b)
        if a[0] == b[0] or a[1] == b[1]:
            return self.wire(a, b, heavy=heavy)
        mid = (b[0], a[1]) if first == "h" else (a[0], b[1])
        return self.wire(a, mid, b, heavy=heavy)

    def label(self, at, net, dir="right"):
        """Netzfahne (verbindet mit allen gleichnamigen Fahnen/Symbolen, auch auf anderen Seiten).
        dir: Richtung, in die die Fahne vom Punkt aus zeigt: right|left|up|down."""
        self.labels.append({"pt": P(at), "net": net, "kind": "label", "dir": dir})

    def gnd(self, at, net="LOGIC_GND", dir="down"):
        """Massesymbol mit Netzname (verbindet wie eine Fahne)."""
        self.labels.append({"pt": P(at), "net": net, "kind": "gnd", "dir": dir})

    def supply(self, at, net, dir="up"):
        """Versorgungssymbol (Pfeil) mit Netzname, z. B. V3V3, AON_3V3, V5V, CHOP_10V."""
        self.labels.append({"pt": P(at), "net": net, "kind": "supply", "dir": dir})

    def nc(self, pin):
        """Kennzeichnet einen offenen Anschluss (Netzliste 'unconnected-…')."""
        self.ncs.append(pin)

    # --- Hilfsgrafik
    def frame(self, x0, y0, x1, y1, title=None):
        """Gestrichelter Rahmen um eine Funktionsgruppe."""
        self.extra.append(("rect", x0, y0, x1, y1, None, (1.2, .8), GREY))
        if title:
            self.extra.append(("text", x0 + .5, y0 + .9, title, 1.8, "start", "bold", GREY))

    def note(self, x, y, s, size=1.6, anchor="start", bold=False, color=GREY):
        """Hinweistext; mehrzeilig mit \\n."""
        for i, line in enumerate(s.split("\n")):
            self.extra.append(("text", x, y + i * size * 1.25 / U, line, size, anchor, "bold" if bold else "normal", color))

    def box(self, x0, y0, x1, y1, text=None, fill="#f4f4f4"):
        """Neutraler Kasten (z. B. externe Baugruppe in der Übersicht); keine elektrische Bedeutung."""
        self.extra.append(("rect", x0, y0, x1, y1, fill, None, INK))
        if text:
            lines = text.split("\n")
            cy = (y0 + y1) / 2 - (len(lines) - 1) * 0.6
            for i, ln in enumerate(lines):
                self.extra.append(("text", (x0 + x1) / 2, cy + i * 1.2, ln, 1.8, "middle", "normal", INK))

    def arrow(self, *pts, heavy=False):
        """Pfeil ohne elektrische Bedeutung (nur Übersichtsbilder)."""
        self.extra.append(("arrow", [P(a) for a in pts], heavy))


# ---------------------------------------------------------------- Prüfung
class Result:
    def __init__(self):
        self.errors, self.warnings = [], []

    def e(self, page, msg):
        self.errors.append(f"S.{page}: {msg}")

    def w(self, page, msg):
        self.warnings.append(f"S.{page}: {msg}")


def _on_segment_interior(pt, a, b):
    (x, y), (x1, y1), (x2, y2) = pt, a, b
    eps = 1e-6
    if abs(x1 - x2) < eps:
        return abs(x - x1) < eps and min(y1, y2) + eps < y < max(y1, y2) - eps
    if abs(y1 - y2) < eps:
        return abs(y - y1) < eps and min(x1, x2) + eps < x < max(x1, x2) - eps
    return False


class _UF:
    def __init__(self):
        self.p = {}

    def f(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def u(self, a, b):
        self.p[self.f(a)] = self.f(b)


def analyse_page(page, res):
    """Verbindungen einer Seite rein geometrisch ermitteln (wie ein Mensch den Plan liest)."""
    uf = _UF()
    pin_at = collections.defaultdict(list)
    for c in page.comps.values():
        for p in c.pins.values():
            k = _key(p.pt)
            pin_at[k].append(p)
            uf.f(k)
            if not (DRAW_X0 <= p.x <= DRAW_X1 and DRAW_Y0 <= p.y <= DRAW_Y1):
                res.e(page.number, f"{p} liegt außerhalb der Zeichenfläche")
    for k, ps in pin_at.items():
        for p in ps[1:]:
            uf.u(k, k)
        if len({id(p.comp) for p in ps}) > 1:
            res.w(page.number, "Pins verschiedener Bauteile berühren sich direkt: " + ", ".join(map(str, ps)))
    endpoints = collections.Counter()
    segs = []
    for a, b, heavy in page.wires:
        if a == b:
            res.e(page.number, f"Leitung der Länge 0 bei {a}")
            continue
        if a[0] != b[0] and a[1] != b[1]:
            res.e(page.number, f"schräge Leitung {a}–{b}")
        segs.append((a, b))
        uf.u(_key(a), _key(b))
        endpoints[_key(a)] += 1
        endpoints[_key(b)] += 1
        for q in (a, b):
            if not (DRAW_X0 <= q[0] <= DRAW_X1 and DRAW_Y0 <= q[1] <= DRAW_Y1):
                res.e(page.number, f"Leitung außerhalb der Zeichenfläche bei {q}")
            if q[0] >= TITLE_X0 and q[1] >= TITLE_Y0:
                res.e(page.number, f"Leitung im Schriftfeld bei {q}")
    lab_at = collections.defaultdict(list)
    for L in page.labels:
        k = _key(L["pt"])
        lab_at[k].append(L)
        uf.f(k)
    # T-Abzweige und Pins auf Leitungsmitte
    tees = set()
    points = set(endpoints) | set(lab_at) | set(pin_at)
    for a, b in segs:
        for k in points:
            pt = (k[0] / 100, k[1] / 100)
            if _on_segment_interior(pt, a, b):
                if k in pin_at:
                    res.e(page.number, f"Pin liegt mitten auf einer Leitung: {pin_at[k]} auf {a}–{b}")
                else:
                    uf.u(k, _key(a))
                    tees.add(k)
    # überlappende Leitungen
    for i, (a, b) in enumerate(segs):
        for c, d in segs[i + 1:]:
            same_v = a[0] == b[0] == c[0] == d[0]
            same_h = a[1] == b[1] == c[1] == d[1]
            if same_v:
                lo, hi = max(min(a[1], b[1]), min(c[1], d[1])), min(max(a[1], b[1]), max(c[1], d[1]))
                if hi - lo > 1e-6:
                    res.e(page.number, f"Leitungen überlappen: {a}–{b} und {c}–{d}")
            elif same_h:
                lo, hi = max(min(a[0], b[0]), min(c[0], d[0])), min(max(a[0], b[0]), max(c[0], d[0]))
                if hi - lo > 1e-6:
                    res.e(page.number, f"Leitungen überlappen: {a}–{b} und {c}–{d}")
    # Verbindungspunkte (Punkte) bestimmen
    degree = collections.Counter()
    for k in endpoints:
        degree[k] += endpoints[k]
    for k in tees:
        degree[k] += 2
    for k, ps in pin_at.items():
        degree[k] += len(ps)
    for k, ls in lab_at.items():
        degree[k] += len(ls)
    page._dots = [k for k, d in degree.items() if d >= 3 and (k in tees or endpoints[k] >= 2 or (endpoints[k] and k in pin_at))]
    # offene Pins: jeder Pin braucht Leitung, Fahne, anderen Pin oder NC-Kreuz
    nc_keys = {_key(p.pt) for p in page.ncs}
    for k, ps in pin_at.items():
        touched = endpoints[k] or k in tees or k in lab_at or len(ps) > 1
        for p in ps:
            if is_nc(p.net):
                if touched:
                    res.e(page.number, f"{p} ist laut Netzliste offen, im Plan aber verbunden")
                if k not in nc_keys:
                    res.e(page.number, f"{p} ist offen (Netzliste) und braucht ein NC-Kreuz: p.nc(...)")
            elif not touched:
                res.e(page.number, f"{p} hängt in der Luft (Netz {p.net})")
    # Leitungsenden ohne Gegenstelle
    for k, n in endpoints.items():
        if n == 1 and k not in pin_at and k not in lab_at and k not in tees:
            connected_interior = any(_on_segment_interior((k[0] / 100, k[1] / 100), a, b) for a, b in segs)
            if not connected_interior:
                res.e(page.number, f"Leitungsende ohne Anschluss bei ({k[0] / 100}, {k[1] / 100})")
    # Gruppen
    groups = collections.defaultdict(lambda: {"pins": [], "labels": []})
    for k, ps in pin_at.items():
        groups[uf.f(k)]["pins"].extend(ps)
    for k, ls in lab_at.items():
        groups[uf.f(k)]["labels"].extend(ls)
    page._groups = list(groups.values())
    # Lint: Leitung durch Bauteilkörper, Körper überlappen
    bodies = [(c, c.body) for c in page.comps.values()]
    for a, b in segs:
        xa, xb = sorted((a[0], b[0]))
        ya, yb = sorted((a[1], b[1]))
        for c, (x0, y0, x1, y1) in bodies:
            if xa < x1 - .05 and xb > x0 + .05 and ya < y1 - .05 and yb > y0 + .05:
                res.w(page.number, f"Leitung {a}–{b} läuft durch den Körper von {c.ref}")
    for i, (c1, b1) in enumerate(bodies):
        for c2, b2 in bodies[i + 1:]:
            if b1[0] < b2[2] + .2 and b2[0] < b1[2] + .2 and b1[1] < b2[3] + .2 and b2[1] < b1[3] + .2:
                res.w(page.number, f"Bauteile überlappen: {c1.ref} und {c2.ref}")
    for c in page.comps.values():
        x0, y0, x1, y1 = c.body
        if x1 > TITLE_X0 and y1 > TITLE_Y0:
            res.e(page.number, f"{c.ref} ragt ins Schriftfeld")


def verify(pages, assignment=None, complete=False):
    """Prüft Seiten gegen die Netzliste. complete=True: alle Bauteile/Netze müssen vollständig gezeichnet sein."""
    nl = netlist()
    res = Result()
    drawn = {}
    for pg in pages:
        analyse_page(pg, res)
        for ref in pg.comps:
            if ref in drawn:
                res.e(pg.number, f"{ref} ist schon auf Seite {drawn[ref]} gezeichnet")
            drawn[ref] = pg.number
        if assignment is not None and str(pg.number) in assignment:
            want = set(assignment[str(pg.number)]["bauteile"])
            have = set(pg.comps)
            if want - have:
                res.e(pg.number, "fehlende Bauteile dieser Seite: " + " ".join(sorted(want - have, key=natkey)))
            if have - want:
                res.e(pg.number, "Bauteile gehören auf eine andere Seite: " + " ".join(sorted(have - want, key=natkey)))
    # Gruppen gegen Netzliste
    groups_by_net = collections.defaultdict(list)
    label_names = collections.defaultdict(set)
    for pg in pages:
        for g in pg._groups:
            pnets = {p.net for p in g["pins"]}
            lnets = {L["net"] for L in g["labels"]}
            for L in g["labels"]:
                label_names[L["net"]].add(pg.number)
            real = {n for n in pnets if not is_nc(n)}
            if len(real) > 1:
                res.e(pg.number, "Kurzschluss im Plan zwischen Netzen " + ", ".join(sorted(real)) + ": " +
                      ", ".join(f"{p.comp.ref}.{p.role}" for p in g["pins"]))
            if real and lnets and lnets != real:
                res.e(pg.number, f"Netzname {sorted(lnets)} an Netz {sorted(real)}")
            if not real and len(lnets) > 1:
                res.e(pg.number, f"verschiedene Netznamen verbunden: {sorted(lnets)}")
            if lnets and not real:
                pass
            net = (real or lnets or {None}).pop()
            if net and not is_nc(net):
                groups_by_net[net].append((pg.number, g))
    for name, pgs in label_names.items():
        if name not in nl["nets"]:
            res.e(sorted(pgs)[0], f"Netzname {name} gibt es in der Netzliste nicht")
    # Jedes gezeichnete Teilstück, das nicht alle Anschlüsse seines Netzes enthält, braucht den Netznamen
    for net, items in groups_by_net.items():
        total = len(nl["nets"][net])
        for pgn, g in items:
            npins = sum(len(p.nums) for p in g["pins"])
            if g["pins"] and npins < total and not any(L["net"] == net for L in g["labels"]):
                res.e(pgn, f"Netz {net}: Teilstück ohne Netznamen (weitere Anschlüsse liegen woanders): " +
                      ", ".join(f"{p.comp.ref}.{p.role}" for p in g["pins"][:6]))
            if not g["pins"]:
                res.w(pgn, f"Netzname {net} ohne angeschlossenes Bauteil")
    if complete:
        drawn_pins = collections.defaultdict(set)
        for pg in pages:
            for c in pg.comps.values():
                for p in c.pins.values():
                    for n in p.nums:   # zusammengefasste offene Pins haben je ein eigenes unconnected-Netz
                        drawn_pins[nl["pins"][c.ref][n][0]].add((c.ref, n))
        for net, members in nl["nets"].items():
            missing = members - drawn_pins.get(net, set())
            if missing:
                res.e(0, f"Netz {net}: nicht gezeichnete Anschlüsse " + ", ".join(f"{r}.{n}" for r, n in sorted(missing)))
    if complete:
        for ref in nl["comps"]:
            if ref not in drawn:
                res.e(0, f"{ref} fehlt im Plan")
    res.label_pages = {k: sorted(v) for k, v in label_names.items()}
    res.stats = {"seiten": len(pages), "bauteile": len(drawn), "netze_mit_namen": len(label_names)}
    return res


# ---------------------------------------------------------------- Ausgabe (SVG)
def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _mm(v):
    return f"{v * U:.3f}"


GROUND_NETS = {"BATT_N", "LOGIC_GND", "CHOP_GND", "CHOPPER_N", "LOGIC_5V_N", "PC_N", "LOGIC_BUCK_N", "DRIVE_N",
               "LIFT_N", "ARM_L_N", "ARM_R_N", "LIFT_24V_N", "CHASSIS"}


def render_svg(page, meta, label_pages=None):
    label_pages = label_pages or {}
    o = []
    add = o.append
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{PAGE_W}mm" height="{PAGE_H}mm" '
        f'viewBox="0 0 {PAGE_W} {PAGE_H}" font-family="DejaVu Sans, Arial, sans-serif">')
    add(f'<rect x="0" y="0" width="{PAGE_W}" height="{PAGE_H}" fill="#fff"/>')
    add(f'<rect x="5" y="5" width="{PAGE_W - 10}" height="{PAGE_H - 10}" fill="none" stroke="{INK}" stroke-width=".5"/>')

    def line(pts, w=.25, color=INK, dash=None):
        d = " ".join(f"{_mm(x)},{_mm(y)}" for x, y in pts)
        da = f' stroke-dasharray="{dash[0]},{dash[1]}"' if dash else ""
        add(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"{da}/>')

    def text(x, y, s, size, anchor="start", weight="normal", color=INK, vertical=False):
        tr = f' transform="rotate(-90 {_mm(x)} {_mm(y)})"' if vertical else ""
        add(f'<text x="{_mm(x)}" y="{_mm(y)}" font-size="{size}" text-anchor="{anchor}" dominant-baseline="middle" '
            f'font-weight="{weight}" fill="{color}"{tr}>{_esc(s)}</text>')

    # Zusatzgrafik
    for it in page.extra:
        if it[0] == "rect":
            _, x0, y0, x1, y1, fill, dash, color = it
            da = f' stroke-dasharray="{dash[0]},{dash[1]}"' if dash else ""
            add(f'<rect x="{_mm(x0)}" y="{_mm(y0)}" width="{_mm(x1 - x0)}" height="{_mm(y1 - y0)}" '
                f'fill="{fill or "none"}" stroke="{color}" stroke-width=".3"{da}/>')
        elif it[0] == "text":
            _, x, y, s, size, anchor, weight, color = it
            text(x, y, s, size, anchor, weight, color)
        elif it[0] == "arrow":
            _, pts, heavy = it
            line(pts, .6 if heavy else .3, HEAVY if heavy else INK)
            (xa, ya), (xb, yb) = pts[-2], pts[-1]
            ang = math.atan2(yb - ya, xb - xa)
            h = [(xb, yb), (xb - .8 * math.cos(ang) + .35 * math.sin(ang), yb - .8 * math.sin(ang) - .35 * math.cos(ang)),
                 (xb - .8 * math.cos(ang) - .35 * math.sin(ang), yb - .8 * math.sin(ang) + .35 * math.cos(ang))]
            add('<polygon points="' + " ".join(f"{_mm(x)},{_mm(y)}" for x, y in h) +
                f'" fill="{HEAVY if heavy else INK}"/>')
    # Leitungen
    for a, b, heavy in page.wires:
        line([a, b], .55 if heavy else .25, HEAVY if heavy else INK)
    for k in getattr(page, "_dots", []):
        add(f'<circle cx="{_mm(k[0] / 100)}" cy="{_mm(k[1] / 100)}" r=".55" fill="{INK}"/>')
    # Bauteile
    for c in page.comps.values():
        color = GREY if c.dnp else INK
        for it in c.graphics_local:
            kind = it[0]
            if kind == "line":
                line([c.tf(x, y) for x, y in it[1]], it[2], color)
            elif kind == "poly":
                pts = [c.tf(x, y) for x, y in it[1]]
                add('<polygon points="' + " ".join(f"{_mm(x)},{_mm(y)}" for x, y in pts) +
                    f'" fill="{it[2] or "none"}" stroke="{color}" stroke-width=".25" stroke-linejoin="round"/>')
            elif kind == "circle":
                cx, cy = c.tf(it[1], it[2])
                add(f'<circle cx="{_mm(cx)}" cy="{_mm(cy)}" r="{it[3] * U:.3f}" fill="{it[4] or "none"}" stroke="{color}" stroke-width=".25"/>')
            elif kind == "rect":
                _, x0, y0, x1, y1, fill, dash = it
                p0, p1 = c.tf(x0, y0), c.tf(x1, y1)
                da = f' stroke-dasharray="{dash[0]},{dash[1]}"' if dash else ""
                add(f'<rect x="{_mm(min(p0[0], p1[0]))}" y="{_mm(min(p0[1], p1[1]))}" width="{_mm(abs(p1[0] - p0[0]))}" '
                    f'height="{_mm(abs(p1[1] - p0[1]))}" fill="{fill or "#fff" if c.sym in ("IC", "CONN") else fill or "none"}" '
                    f'stroke="{color}" stroke-width=".3"{da}/>')
            elif kind in ("text", "vtext"):
                _, x, y, s, size, anchor = it
                tx, ty = c.tf(x, y)
                if c.sym in ("IC", "CONN"):
                    text(tx, ty, s, size, anchor, color=color, vertical=(kind == "vtext"))
                else:
                    text(tx, ty, s, size, "middle" if anchor == "middle" else anchor, color=color)
        # Beschriftung
        lines = c.label_text()
        x0, y0, x1, y1 = c.body
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        lab = c.lab
        if lab is None:
            if c.sym in TWO_TERMINAL:
                lab = "right" if c.rot % 180 == 90 else "above"
            else:
                lab = "above" if (x1 - x0) >= (y1 - y0) else "right"
        sizes = [1.7] + [1.45] * (len(lines) - 1)
        lh = [s * 1.2 / U for s in sizes]
        if isinstance(lab, tuple):
            tx, ty, anc = cx + lab[0], cy + lab[1], "start"
        elif lab == "above":
            tx, ty, anc = cx, y0 - .35 - sum(lh) + lh[0] / 2, "middle"
        elif lab == "below":
            tx, ty, anc = cx, y1 + .35 + lh[0] / 2, "middle"
        elif lab == "left":
            tx, ty, anc = x0 - .4, cy - (sum(lh) - lh[0]) / 2, "end"
        else:
            tx, ty, anc = x1 + .4, cy - (sum(lh) - lh[0]) / 2, "start"
        yy = ty
        for i, (s, size) in enumerate(zip(lines, sizes)):
            text(tx, yy, s, size, anc, "bold" if i == 0 else "normal", color)
            yy += lh[i]
    # NC
    for p in page.ncs:
        line([(p.x - .45, p.y - .45), (p.x + .45, p.y + .45)], .3, "#b00")
        line([(p.x - .45, p.y + .45), (p.x + .45, p.y - .45)], .3, "#b00")
    # Netznamen
    for L in page.labels:
        x, y = L["pt"]
        net, d = L["net"], L["dir"]
        if L["kind"] == "gnd":
            dx, dy = {"down": (0, 1), "up": (0, -1), "left": (-1, 0), "right": (1, 0)}[d]
            ex, ey = x + dx * 1.2, y + dy * 1.2
            line([(x, y), (ex, ey)], .25)
            px, py = -dy, dx
            for i, half in enumerate((1.0, .65, .3)):
                ox, oy = ex + dx * .35 * i, ey + dy * .35 * i
                line([(ox - px * half, oy - py * half), (ox + px * half, oy + py * half)], .3 if net == "BATT_N" else .25)
            tx, ty = ex + dx * 1.7, ey + dy * 1.7
            text(tx + (0 if dx == 0 else dx * .2), ty, net, 1.25, "middle" if dx == 0 else ("start" if dx > 0 else "end"), color=LABEL)
        elif L["kind"] == "supply":
            dx, dy = {"down": (0, 1), "up": (0, -1), "left": (-1, 0), "right": (1, 0)}[d]
            ex, ey = x + dx * 1.2, y + dy * 1.2
            line([(x, y), (ex, ey)], .25)
            px, py = -dy, dx
            line([(ex - px * .8, ey - py * .8), (ex + px * .8, ey + py * .8)], .35)
            tx, ty = ex + dx * .9, ey + dy * .9
            text(tx, ty, net, 1.35, "middle" if dx == 0 else ("start" if dx > 0 else "end"), "bold", LABEL)
        else:
            others = [n for n in label_pages.get(net, []) if n != page.number]
            s = net + (("  → " + ",".join(map(str, others))) if others else "")
            tw = _text_w(s, 1.4) + .8
            if d in ("up", "down"):
                sy = y - 1.5 if d == "up" else y + 1.5
                line([(x, y), (x, sy)], .25)
                x, y, d = x, sy, "right"
            sgn = 1 if d == "right" else -1
            pts = [(x, y), (x + sgn * .6, y - .65), (x + sgn * (.6 + tw), y - .65), (x + sgn * (.6 + tw), y + .65), (x + sgn * .6, y + .65)]
            add('<polygon points="' + " ".join(f"{_mm(a)},{_mm(b)}" for a, b in pts) + f'" fill="#eef3fb" stroke="{LABEL}" stroke-width=".25"/>')
            text(x + sgn * (.6 + tw / 2), y, s, 1.4, "middle", color=LABEL)
    # Schriftfeld
    bx, by = TITLE_X0 * U + 5, TITLE_Y0 * U + 3
    bw, bh = PAGE_W - 5 - bx, PAGE_H - 5 - by
    add(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="#fff" stroke="{INK}" stroke-width=".4"/>')
    add(f'<text x="{bx + 3}" y="{by + 5}" font-size="3.4" font-weight="bold">{_esc(page.title)}</text>')
    add(f'<text x="{bx + 3}" y="{by + 10}" font-size="2.2">HomeMy PMU Rev A3 (280 × 260 mm) – lesbarer Stromlaufplan</text>')
    add(f'<text x="{bx + 3}" y="{by + 14}" font-size="1.8" fill="{GREY}">{_esc(meta.get("stand", ""))}</text>')
    add(f'<text x="{bx + 3}" y="{by + 17.5}" font-size="1.8" fill="{GREY}">{_esc(meta.get("pruefung", ""))}</text>')
    add(f'<text x="{bx + bw - 3}" y="{by + 5}" font-size="3" text-anchor="end">Seite {page.number} / {meta.get("seiten", "?")}</text>')
    add("</svg>")
    return "\n".join(o)
