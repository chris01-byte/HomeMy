#!/usr/bin/env python3
"""Werkzeug für nachvollziehbare Änderungen am A3-Schaltplan (KiCad 10, Textformat).

Der A2-Schaltplan stammt aus einem Generator (`rev-a/scripts/build_schematic.py`): je Bauteil ein eigenes
Symbol `PMU_RevA:<Ref>`, an jedem Pin eine kurze Leitung mit globalem Netzlabel. Die UUIDs sind aus
Referenz und Pin abgeleitet (uuid5). Dieses Modul nutzt genau diese Struktur:

  set_value(ref, wert, mpn)        Wert/Bauteilnummer eines vorhandenen Bauteils ändern
  set_prop(ref, name, wert)        beliebige Eigenschaft der Instanz ändern (z. B. Footprint)
  set_pin_net(ref, pin, netz)      Netz an einem Pin umhängen (Label-Text ändern)
  connect_nc(ref, pin, netz, typ)  bisher unbeschalteten Pin anschließen
  add_sheet(name, bauteile)        neues Unterblatt mit neuen Bauteilen anlegen
  set_dnp(ref, ja)                 Bestückung an/aus

Nichts hiervon ändert die Leiterplatte. Nach jeder Änderung: ERC und Netzlisten-Vergleich (a3_pruefen.py).
"""
import json
import math
import os
import re
import uuid

NS = uuid.UUID('1f394355-692f-40be-a05c-df7cd87a661a')  # wie im Generator
PROJECT = 'HomeMy_PMU_RevA'
ROOT_UUID = str(uuid.uuid5(NS, 'root'))


def uid(key):
    return str(uuid.uuid5(NS, key))


def q(text):
    return json.dumps(str(text), ensure_ascii=False)


def effect(size=1.0, extra=''):
    return f'(effects (font (size {size} {size})) {extra})'


def prop(key, value, x, y, hidden=False):
    return f'(property {q(key)} {q(value)} (at {x:.3f} {y:.3f} 0) {effect(1.0, "(hide yes)" if hidden else "")})'


def natural(value):
    return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)', value)]


def symbol_definition(c):
    """Symboldefinition wie im Generator (ein Symbol je Bauteil, Pins links/rechts)."""
    ref = c['ref']
    pins = sorted(c['pins'], key=natural)
    count = len(pins)
    half = math.ceil(count / 2)
    height = max(7.62, (half + 1) * 2.54)
    width = 27.94 if count > 4 else 10.16
    simple_resistor = ref.startswith('R') and count == 2
    simple_capacitor = ref.startswith('C') and count == 2
    simple_passive = simple_resistor or simple_capacitor
    if not simple_passive:
        names = [str(c.get('pin_names', {}).get(p, p)) for p in pins]
        left_chars = max((len(n) for n in names[:half]), default=0)
        right_chars = max((len(n) for n in names[half:]), default=0)
        width = max(width, math.ceil(((left_chars + right_chars) * 0.60 + 4.0) / 2.54) * 2.54)
    name = f'PMU_RevA:{ref}'
    pin_names = '(pin_names (offset 0.8) hide)' if simple_passive else '(pin_names (offset 0.8))'
    body = []
    if simple_passive:
        row_y = height / 2 - 2.54
        if simple_resistor:
            body.append(f'(rectangle (start -3.81 {row_y+1.27}) (end 3.81 {row_y-1.27}) (stroke (width 0.254) (type default)) (fill (type none)))')
            inner = 3.81
        else:
            inner = 1.27
            for plate_x in (-inner, inner):
                body.append(f'(polyline (pts (xy {plate_x} {row_y-2.54}) (xy {plate_x} {row_y+2.54})) (stroke (width 0.254) (type default)) (fill (type none)))')
        for sign in (-1, 1):
            body.append(f'(polyline (pts (xy {sign*width/2} {row_y}) (xy {sign*inner} {row_y})) (stroke (width 0.254) (type default)) (fill (type none)))')
    else:
        body.append(f'(rectangle (start {-width/2} {height/2}) (end {width/2} {-height/2}) (stroke (width 0.254) (type default)) (fill (type background)))')
    real = 'no' if c.get('virtual') else 'yes'
    lines = [f'(symbol {q(name)} {pin_names} (in_bom {real}) (on_board {real})',
             prop('Reference', ref, 0, height / 2 + 3),
             prop('Value', c['value'], 0, height / 2 + 5),
             prop('Footprint', c['footprint'], 0, 0, True),
             f'(symbol {q(ref+"_0_1")} ' + ' '.join(body) + ')',
             f'(symbol {q(ref+"_1_1")}']
    geometry = {}
    for idx, pin in enumerate(pins):
        left = idx < half
        row = idx if left else idx - half
        x = -(width / 2 + 5.08) if left else width / 2 + 5.08
        y = height / 2 - 2.54 * (row + 1)
        angle = 0 if left else 180
        pname = c.get('pin_names', {}).get(pin, pin)
        kind = c.get('pin_types', {}).get(pin, 'passive')
        lines.append(f'(pin {kind} line (at {x} {y} {angle}) (length 5.08) (name {q(pname)} {effect(0.95)}) (number {q(pin)} {effect(0.85)}))')
        geometry[pin] = (x, y, left)
    lines.append('))')
    return '\n'.join(lines), geometry, width, height


def place_component(c, x, y, path, geometry):
    ref = c['ref']
    lines = []
    sid = uid('component:' + ref)
    dnp = 'yes' if c.get('dnp') else 'no'
    real = 'no' if c.get('virtual') else 'yes'  # virtual: ERC-Quelle (#PWR...), kein Bauteil
    lines.append(f'(symbol (lib_id {q("PMU_RevA:"+ref)}) (at {x:.3f} {y:.3f} 0) (unit 1) (in_bom {real}) (on_board {real}) (dnp {dnp}) (uuid {sid})')
    top = min(y - v[1] for v in geometry.values()) - 6
    lines.extend([prop('Reference', ref, x, top), prop('Value', c['value'], x, top + 2),
                  prop('Footprint', c['footprint'], x, y, True),
                  prop('Datasheet', c.get('source_url', ''), x, y, True),
                  prop('MPN', c.get('mpn', ''), x, y, True),
                  prop('rev_a_engineering_prototype', 'true', x, y, True),
                  prop('rev_b_production', 'false', x, y, True)])
    for pin in c['pins']:
        lines.append(f'(pin {q(pin)} (uuid {uid(ref+":"+pin)}))')
    lines.append(f'(instances (project {q(PROJECT)} (path {q(path)} (reference {q(ref)}) (unit 1)))))')
    for pin, net in c['pins'].items():
        dx, dy, left = geometry[pin]
        px, py = round(x + dx, 3), round(y - dy, 3)
        if net is None:
            lines.append(f'(no_connect (at {px} {py}) (uuid {uid(ref+":"+pin+":nc")}))')
            continue
        lines.extend(_wire_label(ref, pin, net, px, py, left))
    return lines


def _wire_label(ref, pin, net, px, py, left):
    lx = round(px + (-3.81 if left else 3.81), 3)
    angle = 0 if left else 180
    just = '(justify right)' if left else '(justify left)'
    return [f'(wire (pts (xy {px} {py}) (xy {lx} {py})) (stroke (width 0) (type default)) (uuid {uid(ref+":"+pin+":wire")}))',
            f'(global_label {q(net)} (shape bidirectional) (at {lx} {py} {angle}) {effect(0.9, just)} (uuid {uid(ref+":"+pin+":label")}) {prop("Intersheetrefs", "${INTERSHEET_REFS}", lx, py, True)})']


class Schaltplan:
    def __init__(self, kicad_dir):
        self.dir = kicad_dir
        self.files = {}
        for f in sorted(os.listdir(kicad_dir)):
            if f.endswith('.kicad_sch') or f == 'PMU_RevA.kicad_sym':
                with open(os.path.join(kicad_dir, f), encoding='utf-8') as fh:
                    self.files[f] = fh.read()
        self.log = []

    # ---------- Hilfen ----------
    def sheet_of(self, ref):
        hits = [f for f, t in self.files.items() if f.endswith('.kicad_sch') and f'(symbol (lib_id "PMU_RevA:{ref}")' in t]
        if len(hits) != 1:
            raise ValueError(f'{ref}: in {len(hits)} Blättern gefunden')
        return hits[0]

    def _instance_span(self, f, ref):
        t = self.files[f]
        a = t.index(f'(symbol (lib_id "PMU_RevA:{ref}")')
        b = t.index('(instances (project', a)
        b = t.index('\n', b)
        return a, b

    def _libdef_span(self, f, ref):
        t = self.files[f]
        key = f'(symbol "PMU_RevA:{ref}"' if f.endswith('.kicad_sch') else f'(symbol "{ref}"'
        a = t.index(key)
        b = t.index(f'(symbol "{ref}_0_1"', a)
        return a, b

    def _sub_prop(self, f, span, name, value):
        t = self.files[f]
        a, b = span
        block = t[a:b]
        pat = re.compile(r'\(property ' + re.escape(q(name)) + r' "((?:[^"\\]|\\.)*)"')
        m = pat.search(block)
        if not m:
            raise ValueError(f'Eigenschaft {name} nicht gefunden')
        old = json.loads('"' + m.group(1) + '"')
        block = block[:m.start()] + f'(property {q(name)} {q(value)}' + block[m.end():]
        self.files[f] = t[:a] + block + t[b:]
        return old

    # ---------- Operationen ----------
    def set_prop(self, ref, name, value, also_lib=None):
        f = self.sheet_of(ref)
        old = self._sub_prop(f, self._instance_span(f, ref), name, value)
        if also_lib is None:
            also_lib = name in ('Value', 'Footprint')
        if also_lib:
            self._sub_prop(f, self._libdef_span(f, ref), name, value)
            self._sub_prop('PMU_RevA.kicad_sym', self._libdef_span('PMU_RevA.kicad_sym', ref), name, value)
        self.log.append(f'{ref}: {name} {old!r} -> {value!r}')
        return old

    def set_value(self, ref, value, mpn=None, datasheet=None):
        self.set_prop(ref, 'Value', value)
        if mpn is not None:
            self.set_prop(ref, 'MPN', mpn)
        if datasheet is not None:
            self.set_prop(ref, 'Datasheet', datasheet)

    def set_dnp(self, ref, dnp):
        f = self.sheet_of(ref)
        a, b = self._instance_span(f, ref)
        t = self.files[f]
        head_end = t.index('\n', a)
        head = re.sub(r'\(dnp (yes|no)\)', f'(dnp {"yes" if dnp else "no"})', t[a:head_end])
        self.files[f] = t[:a] + head + t[head_end:]
        self.log.append(f'{ref}: dnp -> {dnp}')

    def set_pin_net(self, ref, pin, net):
        f = self.sheet_of(ref)
        t = self.files[f]
        lab = uid(f'{ref}:{pin}:label')
        pat = re.compile(r'\(global_label "((?:[^"\\]|\\.)*)" (\(shape bidirectional\) \(at [^)]*\) \(effects \(font \(size [^)]*\)\) \(justify \w+\)\) \(uuid ' + re.escape(lab) + r'\))')
        m = pat.search(t)
        if not m:
            raise ValueError(f'{ref}.{pin}: Label nicht gefunden')
        self.files[f] = t[:m.start()] + f'(global_label {q(net)} ' + m.group(2) + t[m.end():]
        self.log.append(f'{ref}.{pin}: Netz {m.group(1)} -> {net}')
        return m.group(1)

    def connect_nc(self, ref, pin, net, kind='input'):
        f = self.sheet_of(ref)
        t = self.files[f]
        ncid = uid(f'{ref}:{pin}:nc')
        m = re.search(r'\(no_connect \(at ([-\d.]+) ([-\d.]+)\) \(uuid ' + re.escape(ncid) + r'\)\)\n?', t)
        if not m:
            raise ValueError(f'{ref}.{pin}: kein no_connect gefunden')
        px, py = float(m.group(1)), float(m.group(2))
        a, _ = self._instance_span(f, ref)
        sx = float(re.search(r'\(at ([-\d.]+) ', t[a:a + 200]).group(1))
        left = px < sx
        new = '\n'.join(_wire_label(ref, pin, net, px, py, left)) + '\n'
        t = t[:m.start()] + new + t[m.end():]
        self.files[f] = t
        # Pintyp in der Symboldefinition (Blatt und Bibliothek)
        for g in (f, 'PMU_RevA.kicad_sym'):
            a, _ = self._libdef_span(g, ref)
            tt = self.files[g]
            end = tt.index('\n))', a)
            block = tt[a:end]
            pat = re.compile(r'\(pin (\w+) line (\(at [^)]*\) \(length [^)]*\) \(name "[^"]*" \(effects \(font \(size [^)]*\)\) \)\) \(number ' + re.escape(q(pin)) + r' )')
            mm = pat.search(block)
            if not mm:
                raise ValueError(f'{ref}.{pin}: Pin in Symboldefinition nicht gefunden ({g})')
            block = block[:mm.start()] + f'(pin {kind} line ' + mm.group(2) + block[mm.end():]
            self.files[g] = tt[:a] + block + tt[end:]
        self.log.append(f'{ref}.{pin}: angeschlossen an {net} (Pintyp {kind})')

    def add_sheet(self, name, title, comps, page, rev='A3', date='2026-12-07'):
        """Neues Unterblatt mit den Bauteilen `comps` (dicts wie im Generator) anlegen."""
        fname = name + '.kicad_sch'
        if fname in self.files:
            raise ValueError(f'Blatt {name} existiert schon')
        sheet_id = uid('sheet:' + name)
        path = '/' + ROOT_UUID + '/' + sheet_id
        defs, geoms = [], {}
        libdefs = []
        for c in comps:
            d, g, w, h = symbol_definition(c)
            defs.append(d)
            libdefs.append(d.replace('"PMU_RevA:', '"', 1))
            geoms[c['ref']] = (g, w, h)
        lines = [f'(kicad_sch (version 20250114) (generator "homemy_pmu_builder") (uuid {sheet_id}) (paper "A2")',
                 f'(title_block (title {q(title)}) (date {q(date)}) (rev {q(rev)}) (company "HomeMy") (comment 1 "rev_a_engineering_prototype: true") (comment 2 "rev_b_production: false") (comment 3 "Entwurf, nicht freigegeben; siehe release-status.json"))',
                 '(lib_symbols ' + '\n'.join(defs) + ')',
                 f'(text {q(name.replace("_", " "))} (at 18.000 13.000 0) {effect(2, "(justify left)")} (uuid {uid("text:" + name)}))']
        x, y, row_h = 70.0, 35.0, 0.0
        for c in comps:
            g, w, h = geoms[c['ref']]
            cell_w = 135.0 if len(c['pins']) > 4 else 107.0
            cell_h = h + 22.0
            if x + cell_w / 2 > 575:
                x, y, row_h = 70.0, y + row_h, 0.0
            if y + cell_h > 383:
                raise ValueError(f'Blatt {name} ist voll')
            gx = round(x / 1.27) * 1.27
            gy = round((y + h / 2 + 7) / 1.27) * 1.27
            lines += place_component(c, gx, gy, path, g)
            x += cell_w
            row_h = max(row_h, cell_h)
        lines.append(')')
        self.files[fname] = '\n'.join(lines)
        # Bibliothek ergänzen
        lib = self.files['PMU_RevA.kicad_sym'].rstrip()
        assert lib.endswith(')')
        self.files['PMU_RevA.kicad_sym'] = lib[:-1] + '\n' + '\n'.join(libdefs) + ')'
        # Blatt im Wurzelblatt eintragen
        root = self.files[PROJECT + '.kicad_sch']
        idx = page - 2
        sx, sy = 25 + (idx % 3) * 182, 80 + (idx // 3) * 52
        entry = (f'(sheet (at {sx} {sy}) (size 163 34) (stroke (width 0.3) (type default)) (fill (color 0 0 0 0)) (uuid {sheet_id}) '
                 f'(property "Sheetname" {q(name)} (at {sx} {sy-2} 0) {effect(1.3, "(justify left)")}) '
                 f'(property "Sheetfile" {q(fname)} (at {sx} {sy+37} 0) {effect(1.0, "(justify left)")}) '
                 f'(instances (project {q(PROJECT)} (path {q("/" + ROOT_UUID)} (page {q(page)})))))')
        marker = '(sheet_instances'
        i = root.index(marker)
        self.files[PROJECT + '.kicad_sch'] = root[:i] + entry + '\n' + root[i:]
        self.log.append(f'Blatt {name}: {len(comps)} neue Bauteile')

    def set_title_rev(self, rev, date, comment3=None):
        for f in list(self.files):
            if not f.endswith('.kicad_sch'):
                continue
            t = self.files[f]
            t = re.sub(r'\(title_block \(title "([^"]*)"\) \(date "[^"]*"\) \(rev "[^"]*"\)',
                       lambda m: f'(title_block (title "{m.group(1)}") (date "{date}") (rev "{rev}")', t, count=1)
            if comment3:
                t = re.sub(r'\(comment 3 "[^"]*"\)', f'(comment 3 {q(comment3)})', t, count=1)
            self.files[f] = t

    def save(self):
        for f, t in self.files.items():
            with open(os.path.join(self.dir, f), 'w', encoding='utf-8') as fh:
                fh.write(t)
