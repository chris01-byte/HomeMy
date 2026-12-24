#!/usr/bin/env python3
"""Prüfungen der Leiterplatte A4: ERC, DRC mit neu gefüllten Flächen und Schaltplanabgleich, DRC mit der gespeicherten Füllung.

Aufruf:
  python3 a4_pruefen.py [--kicad <ordner>] [--bericht <name>]

Gleicher Umfang wie a3_pruefen.py; die drei Läufe rechnen gleichzeitig auf eigenen Kopien. Das Projekt wird nicht verändert.
Dazu prüft es, dass Platine und alle Schaltplanblätter dieselbe Revision und dasselbe Datum tragen.
Mit --bericht entsteht ../reports/<name>.json (nur relative Pfade). Eine fehlende, abgebrochene oder zeitüberschrittene
Prüfung zählt als nicht bestanden. Rückgabewert 0 nur, wenn alle Läufe vollständig und ohne Meldung sind.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
A4 = os.path.abspath(os.path.join(HERE, '..'))
PCB, SCH = 'HomeMy_PMU_RevA.kicad_pcb', 'HomeMy_PMU_RevA.kicad_sch'
LAEUFE = {
    'erc': ('sch', 'erc', '--format', 'json', '--severity-all'),
    'drc': ('pcb', 'drc', '--format', 'json', '--severity-all', '--all-track-errors', '--schematic-parity', '--refill-zones'),
    'drc_gespeicherte_fuellung': ('pcb', 'drc', '--format', 'json', '--severity-all', '--all-track-errors'),
}


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def lauf(name, kicad):
    tmp = tempfile.mkdtemp(prefix='pmu-a4-')
    try:
        k, aus = os.path.join(tmp, 'kicad'), os.path.join(tmp, 'bericht.json')
        shutil.copytree(kicad, k)
        try:
            r = subprocess.run(['kicad-cli', *LAEUFE[name], '-o', aus, os.path.join(k, SCH if name == 'erc' else PCB)], capture_output=True, text=True, timeout=900)
        except subprocess.TimeoutExpired:
            return None
        if r.returncode not in (0, 5) or not os.path.exists(aus):
            return None
        return json.load(open(aus, encoding='utf-8'))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def zeile(x):
    return {'type': x.get('type'), 'severity': x.get('severity'), 'text': x['description'],
            'items': [{'text': i['description'], 'pos': [round(i['pos']['x'], 3), round(i['pos']['y'], 3)] if 'pos' in i else None} for i in x.get('items', [])]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kicad', default=os.path.join(A4, 'kicad'))
    ap.add_argument('--bericht')
    a = ap.parse_args()
    with ThreadPoolExecutor(3) as ex:
        roh = dict(zip(LAEUFE, ex.map(lambda n: lauf(n, a.kicad), LAEUFE)))
    res = {'pcb_sha256': sha(os.path.join(a.kicad, PCB)), 'schaltplan_sha256': hashlib.sha256(b''.join(
        open(os.path.join(a.kicad, f), 'rb').read() for f in sorted(os.listdir(a.kicad)) if f.endswith('.kicad_sch'))).hexdigest(),
        'regeln_sha256': sha(os.path.join(a.kicad, PCB.replace('.kicad_pcb', '.kicad_dru'))), 'vollstaendig': all(v is not None for v in roh.values())}
    schlecht = 0
    felder = {}
    for f in sorted(os.listdir(a.kicad)):
        if f.endswith(('.kicad_sch', '.kicad_pcb')):
            kopf = open(os.path.join(a.kicad, f), encoding='utf-8').read(6000)
            felder[f] = tuple((re.search(r'\(' + k + r' "([^"]*)"\)', kopf) or [None, None])[1] for k in ('rev', 'date'))
    res['schriftfeld'] = {'einheitlich': len(set(felder.values())) == 1, 'revision_datum': sorted({str(v) for v in felder.values()})}
    if not res['schriftfeld']['einheitlich']:
        schlecht += 1
    print('Schriftfeld:', 'einheitlich' if res['schriftfeld']['einheitlich'] else 'VERSCHIEDEN', res['schriftfeld']['revision_datum'])
    for n, d in roh.items():
        if d is None:
            res[n] = None
            schlecht += 1
            print(f'{n}: NICHT GELAUFEN')
            continue
        v = [x for s in d['sheets'] for x in s['violations']] if n == 'erc' else d['violations']
        r = {'meldungen': len(v), 'arten': dict(collections.Counter(f"{x['severity']}:{x['type']}" for x in v)), 'kicad': d.get('kicad_version')}
        if n != 'erc':
            r['offen'] = len(d.get('unconnected_items', []))
        if n == 'drc':
            r['abgleich_schaltplan'] = len(d.get('schematic_parity', []))
        r['liste'] = [zeile(x) for x in v][:200] + [zeile(x) for x in d.get('unconnected_items', [])][:100] + [zeile(x) for x in d.get('schematic_parity', [])][:100]
        res[n] = r
        schlecht += r['meldungen'] + r.get('offen', 0) + r.get('abgleich_schaltplan', 0)
        print(f"{n}: {r['meldungen']} Meldungen {r['arten']}" + (f", offen {r['offen']}" if 'offen' in r else '') +
              (f", Schaltplanabgleich {r['abgleich_schaltplan']}" if 'abgleich_schaltplan' in r else ''))
        for x in r['liste'][:15]:
            print('   ', x['type'], x['text'][:110], '|', ' || '.join(f"{i['text'][:55]} {i['pos']}" for i in x['items'][:2]))
    print('PCB-SHA-256', res['pcb_sha256'])
    if a.bericht:
        os.makedirs(os.path.join(A4, 'reports'), exist_ok=True)
        with open(os.path.join(A4, 'reports', a.bericht + '.json'), 'w', encoding='utf-8') as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
            fh.write('\n')
    sys.exit(0 if not schlecht and res['vollstaendig'] else 1)


if __name__ == '__main__':
    main()
