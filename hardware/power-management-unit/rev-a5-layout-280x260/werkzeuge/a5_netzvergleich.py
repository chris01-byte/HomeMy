#!/usr/bin/env python3
"""Vergleicht A4 und A5: Netzlisten und Lage der Bauteile. Es dürfen nur die Änderungen aus a5_schritt1_schaltplan.py darin stehen.

Aufruf:  python3 a5_netzvergleich.py [--kicad <ordner>] [--bericht <name>]
Rückgabewert 0: jeder Unterschied ist beabsichtigt und jede beabsichtigte Änderung ist vorhanden; 1: Abweichung; 2: unvollständig.
Lage: Jedes Bauteil von A4 liegt in A5 am selben Ort, gleich gedreht, auf derselben Seite und mit derselben Bauform.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
A4W = os.path.abspath(os.path.join(HERE, '..', '..', 'rev-a4-layout-280x260', 'werkzeuge'))
sys.path[:0] = [HERE, A4W]
import a5_schritt1_schaltplan as S  # noqa: E402
from a4_netzvergleich import netzliste  # noqa: E402

NAME = 'HomeMy_PMU_RevA'


def lagen(pcb):
    """{Bezeichner: (Bauform, Seite, x, y, Drehung)} aus der Platinendatei, als Text gelesen."""
    s, aus = open(pcb, encoding='utf-8').read(), {}
    for t in re.split(r'\n\t\(footprint ', s)[1:]:
        ref = re.search(r'\(property "Reference" "([^"]+)"', t)[1]
        x, y, w = re.search(r'\n\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', t).groups()
        aus[ref] = (re.match(r'"([^"]+)"', t)[1], re.search(r'\(layer "([^"]+)"\)', t)[1], float(x), float(y), float(w or 0) % 360)
    return aus


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kicad', default=os.path.join(HERE, '..', 'kicad'))
    ap.add_argument('--bericht')
    a = ap.parse_args()
    alt = os.path.join(A4W, '..', 'kicad')
    (t4, p4), (t5, p5) = netzliste(os.path.join(alt, NAME + '.kicad_sch')), netzliste(os.path.join(a.kicad, NAME + '.kicad_sch'))
    fehler = []
    neu = {c['ref']: c for c in S.NEU if not c.get('virtual')}
    if set(t5) ^ set(t4) != set(neu) or set(t4) - set(t5):
        fehler.append(f'neue oder fehlende Bauteile weichen ab: {sorted((set(t5) ^ set(t4)) ^ set(neu))}')
    for r, c in neu.items():
        ist = {'wert': c['value'], 'footprint': c['footprint'], 'mpn': c['mpn'], 'dnp': False, 'stueckliste': not r.startswith('TP')}
        if t5.get(r) != ist:
            fehler.append(f'{r}: {t5.get(r)} statt {ist}')
        for pin, netz in c['pins'].items():
            if p5.get((r, pin)) != netz and not (netz is None and str(p5.get((r, pin))).startswith('unconnected-')):
                fehler.append(f'{r}.{pin}: {p5.get((r, pin))} statt {netz}')
    neue_werte = {r: {'wert': w, 'mpn': m} for r, w, m, _, _ in S.WERTE}
    for r in sorted(set(t4) & set(t5)):
        soll = t4[r] | neue_werte.get(r, {})
        if t5[r] != soll:
            fehler.append(f'{r}: {t5[r]} statt {soll}')
    if not neue_werte:
        fehler.append('Liste der neuen Werte ist leer')
    platine = open(os.path.join(a.kicad, NAME + '.kicad_pcb'), encoding='utf-8').read()
    for r, w in neue_werte.items():
        block = platine[platine.index(f'(property "Reference" "{r}"'):][:4000]
        ist = {'wert': re.search(r'\(property "Value" "([^"]*)"', block)[1], 'mpn': re.search(r'\(property "MPN" "([^"]*)"', block)[1]}
        if ist != w:
            fehler.append(f'{r} auf der Platine: {ist} statt {w}')
    um = {(r, p): n for r, p, n, _ in [*S.UMHAENGEN, *S.ANSCHLIESSEN]}
    for k in sorted(set(p4) | set(p5)):
        if k[0] in neu:
            continue
        soll = um.get(k, p4.get(k))
        if p5.get(k) != soll:
            fehler.append(f'{k[0]}.{k[1]}: Netz {p5.get(k)} statt {soll}')
    # Folgen für die alten Netze: welche Anschlüsse von A4 hängen jetzt an einem anderen Netz
    umgehaengt = {f'{r}.{p}': [p4.get((r, p)), n] for (r, p), n in sorted(um.items())}
    l4, l5 = lagen(os.path.join(alt, NAME + '.kicad_pcb')), lagen(os.path.join(a.kicad, NAME + '.kicad_pcb'))
    bewegt = [f'{r}: {l4[r]} -> {l5.get(r)}' for r in l4 if l4[r] != l5.get(r)]
    fehler += [f'Lage {b}' for b in bewegt]
    if set(l5) - set(l4) != set(neu):
        fehler.append(f'neue Bauteile auf der Platine weichen ab: {sorted((set(l5) - set(l4)) ^ set(neu))}')
    zahl = {'bauteile_a4': len(t4), 'bauteile_a5': len(t5), 'neu': len(neu), 'davon_messpunkte': sum(r.startswith('TP') for r in neu), 'neue_werte': neue_werte, 'umgehaengte_pins': umgehaengt,
            'netze_a4': len(set(p4.values())), 'netze_a5': len(set(p5.values())), 'bauteile_a4_am_alten_ort': len(l4) - len(bewegt), 'abweichungen': len(fehler)}
    print(json.dumps(zahl, ensure_ascii=False))
    for f in fehler:
        print('ABWEICHUNG', f)
    if a.bericht:
        os.makedirs(os.path.join(HERE, '..', 'reports'), exist_ok=True)
        with open(os.path.join(HERE, '..', 'reports', a.bericht + '.json'), 'w', encoding='utf-8') as fh:
            json.dump({'schema': 'homemy_pmu_a5_netzvergleich_v1', 'ergebnis': zahl, 'abweichungen': fehler}, fh, ensure_ascii=False, indent=1)
            fh.write('\n')
    return 1 if fehler else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (subprocess.SubprocessError, OSError, ET.ParseError) as e:
        print('UNVOLLSTÄNDIG:', e)
        sys.exit(2)
