#!/usr/bin/env python3
"""Vergleicht die Netzlisten von A3 und A4 und prüft, dass nur die in a4_schritt1_schaltplan.py genannten Änderungen darin stehen.

Aufruf:  python3 a4_netzvergleich.py [--bericht <name>]
Rückgabewert 0: jeder Unterschied ist beabsichtigt und jede beabsichtigte Änderung ist vorhanden; 1: Abweichung; 2: unvollständig.
"""
import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import a4_schritt1_schaltplan as S  # noqa: E402

A3 = os.path.join(HERE, '..', '..', 'rev-a3-layout-280x260', 'kicad', 'HomeMy_PMU_RevA.kicad_sch')
A4 = os.path.join(HERE, '..', 'kicad', 'HomeMy_PMU_RevA.kicad_sch')


def netzliste(sch):
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'n.xml')
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', out, sch], check=True, capture_output=True, timeout=300)
        r = ET.parse(out).getroot()
    teile = {}
    for c in r.find('components'):
        felder = {f.get('name'): (f.text or '') for f in (c.find('fields') if c.find('fields') is not None else [])}
        eig = {p.get('name') for p in c.findall('property')}
        teile[c.get('ref')] = {'wert': c.findtext('value') or '', 'footprint': c.findtext('footprint') or '', 'mpn': felder.get('MPN', ''),
                               'dnp': 'dnp' in eig, 'stueckliste': 'exclude_from_bom' not in eig}
    pins = {}
    for n in r.find('nets'):
        for k in n.findall('node'):
            pins[(k.get('ref'), k.get('pin'))] = n.get('name')
    return teile, pins


def main():
    (t3, p3), (t4, p4) = netzliste(A3), netzliste(A4)
    fehler, zahl = [], {}
    neu = {c['ref']: c for c in S.NEU if not c.get('virtual')}
    if set(t4) - set(t3) != set(neu):
        fehler.append(f'neue Bauteile weichen ab: {sorted((set(t4) - set(t3)) ^ set(neu))}')
    if set(t3) - set(t4) != set(S.ENTFAELLT):
        fehler.append(f'entfallene Bauteile weichen ab: {sorted((set(t3) - set(t4)) ^ set(S.ENTFAELLT))}')
    for r, c in neu.items():
        ist = {'wert': c['value'], 'footprint': c['footprint'], 'mpn': c['mpn'], 'dnp': False, 'stueckliste': not r.startswith('TP')}
        if t4.get(r) != ist:
            fehler.append(f'{r}: {t4.get(r)} statt {ist}')
        for pin, netz in c['pins'].items():
            if p4.get((r, pin)) != netz:
                fehler.append(f'{r}.{pin}: {p4.get((r, pin))} statt {netz}')
    werte = {r: (w, m) for r, w, m, _, _ in S.WERTE}
    fps = dict(S.FOOTPRINT)
    geaendert = 0
    for r in sorted(set(t3) & set(t4)):
        soll = dict(t3[r])
        if r in werte:
            soll['wert'], soll['mpn'] = werte[r][0], werte[r][1] or soll['mpn']
        if r in fps:
            soll['footprint'] = fps[r]
        if r in S.NICHT_BESTUECKEN:
            soll['dnp'] = True
        geaendert += soll != t3[r]
        if t4[r] != soll:
            fehler.append(f'{r}: {t4[r]} statt {soll}')
    um = {(r, p): n for r, p, n, _ in S.UMHAENGEN}
    for k in sorted(set(p3) & set(p4)):
        soll = um.get(k, p3[k])
        if p4[k] != soll:
            fehler.append(f'{k[0]}.{k[1]}: Netz {p4[k]} statt {soll}')
    for k in set(p3) ^ set(p4):
        if k[0] not in neu and k[0] not in S.ENTFAELLT:
            fehler.append(f'Pin {k} nur in einer Netzliste')
    zahl = {'bauteile_a3': len(t3), 'bauteile_a4': len(t4), 'neu': len(neu), 'entfallen': len(S.ENTFAELLT), 'geaenderte_bauteile': geaendert,
            'umgehaengte_pins': len(um), 'netze_a3': len(set(p3.values())), 'netze_a4': len(set(p4.values())), 'abweichungen': len(fehler)}
    print(json.dumps(zahl, ensure_ascii=False))
    for f in fehler:
        print('ABWEICHUNG', f)
    if '--bericht' in sys.argv:
        ziel = os.path.join(HERE, '..', 'reports', sys.argv[sys.argv.index('--bericht') + 1] + '.json')
        json.dump({'schema': 'homemy_pmu_a4_netzvergleich_v1', 'ergebnis': zahl, 'abweichungen': fehler}, open(ziel, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 1 if fehler else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (subprocess.SubprocessError, OSError, ET.ParseError) as e:
        print('UNVOLLSTÄNDIG:', e)
        sys.exit(2)
