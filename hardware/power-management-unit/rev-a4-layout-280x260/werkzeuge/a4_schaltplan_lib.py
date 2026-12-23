#!/usr/bin/env python3
"""Ergänzungen zur Schaltplan-Bibliothek von A3 für die Fassung A4.

  remove(ref)                    Bauteil samt Anschlussleitungen und Netzlabeln entfernen (Blatt und Bibliothek)
  set_pin_name(ref, pin, name)   Pinname im Symbol ändern (Blatt und Bibliothek)
  set_type(ref, kind, pin)       Pintyp im Symbol ändern

Alles andere kommt aus ../../rev-a3-layout-280x260/werkzeuge/a3_schaltplan_lib.py.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
A3W = os.path.abspath(os.path.join(HERE, '..', '..', 'rev-a3-layout-280x260', 'werkzeuge'))
sys.path.insert(0, A3W)
from a3_schaltplan_lib import Schaltplan, q, uid  # noqa: E402,F401


def _ende(t, a):
    """Index hinter der Klammer, die bei a öffnet (Zeichenketten werden übersprungen)."""
    tiefe, i, n = 0, a, len(t)
    while i < n:
        c = t[i]
        if c == '"':
            i += 1
            while t[i] != '"':
                i += 2 if t[i] == '\\' else 1
        elif c == '(':
            tiefe += 1
        elif c == ')':
            tiefe -= 1
            if tiefe == 0:
                return i + 1
        i += 1
    raise ValueError('Klammer nicht geschlossen')


class SchaltplanA4(Schaltplan):
    def _weg(self, f, a):
        t = self.files[f]
        b = _ende(t, a)
        if t[b:b + 1] == '\n':
            b += 1
        self.files[f] = t[:a] + t[b:]

    def remove(self, ref):
        f = self.sheet_of(ref)
        t = self.files[f]
        a, b = self._instance_span(f, ref)
        pins = re.findall(r'\(pin "([^"]+)" \(uuid', t[a:b])
        self._weg(f, a)
        for pin in pins:
            for art, kopf in (('wire', '(wire '), ('label', '(global_label '), ('nc', '(no_connect ')):
                u = uid(f'{ref}:{pin}:{art}')
                t = self.files[f]
                i = t.find(u)
                if i >= 0:
                    self._weg(f, t.rindex(kopf, 0, i))
        t = self.files[f]
        self._weg(f, t.index(f'(symbol "PMU_RevA:{ref}"'))
        t = self.files['PMU_RevA.kicad_sym']
        self._weg('PMU_RevA.kicad_sym', t.index(f'(symbol "{ref}"'))
        self.log.append(f'{ref}: entfernt (Pins {", ".join(pins)})')

    def _pin_ersetzen(self, ref, pin, neu):
        """neu: Funktion (typ, geometrie, name) -> (typ, name)"""
        f = self.sheet_of(ref)
        for g in (f, 'PMU_RevA.kicad_sym'):
            a, _ = self._libdef_span(g, ref)
            t = self.files[g]
            end = _ende(t, a)
            block = t[a:end]
            pat = re.compile(r'\(pin (\w+) line (\(at [^)]*\) \(length [^)]*\)) \(name "([^"]*)" (\(effects \(font \(size [^)]*\)\) \)\)) \(number ' + re.escape(q(pin)) + r' ')
            m = pat.search(block)
            if not m:
                raise ValueError(f'{ref}.{pin}: Pin im Symbol nicht gefunden ({g})')
            typ, name = neu(m.group(1), m.group(3))
            block = block[:m.start()] + f'(pin {typ} line {m.group(2)} (name {q(name)} {m.group(4)} (number {q(pin)} ' + block[m.end():]
            self.files[g] = t[:a] + block + t[end:]

    def set_pin_name(self, ref, pin, name):
        self._pin_ersetzen(ref, pin, lambda typ, alt: (typ, name))
        self.log.append(f'{ref}.{pin}: Pinname {name}')

    def set_pin_type(self, ref, pin, typ):
        self._pin_ersetzen(ref, pin, lambda alt, name: (typ, name))
        self.log.append(f'{ref}.{pin}: Pintyp {typ}')
