#!/usr/bin/env python3
"""Native Prüfungen der A3-Leiterplatte: ERC, DRC mit neu gefüllten Zonen, Schaltplan-Parität.

Aufruf:
  python3 a3_pruefen.py [--kicad <ordner>] [--bericht <name>]

Arbeitet auf einer temporären Kopie des KiCad-Ordners; das Projekt selbst wird nicht verändert.
Mit --bericht wird eine Zusammenfassung nach ../reports/<name>.json geschrieben (nur relative Pfade).
Geprüft wird zweimal: mit neu gefüllten Flächen (dazu Parität) und mit der gespeicherten Füllung. Jede Bahn meldet
alle ihre Fehler (--all-track-errors).
Eine fehlende, abgebrochene oder zeitüberschrittene Prüfung zählt als nicht bestanden (Rückgabewert 2).
"""
import argparse
import collections
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
A3 = os.path.abspath(os.path.join(HERE, '..'))
PCB = 'HomeMy_PMU_RevA.kicad_pcb'
SCH = 'HomeMy_PMU_RevA.kicad_sch'


def cli(*args, timeout=900):
    env = dict(os.environ)
    env.setdefault('HOME', tempfile.gettempdir())
    try:
        return subprocess.run(['kicad-cli', *args], env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for blk in iter(lambda: fh.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def run(kicad_dir, keep=None):
    tmp = tempfile.mkdtemp(prefix='pmu-a3-')
    work = os.path.join(tmp, 'kicad')
    shutil.copytree(kicad_dir, work)
    res = {'pcb_sha256': sha(os.path.join(kicad_dir, PCB)), 'complete': True}
    # ERC
    erc_json = os.path.join(tmp, 'erc.json')
    r = cli('sch', 'erc', '--format', 'json', '--severity-all', '-o', erc_json, os.path.join(work, SCH))
    if r is None or not os.path.exists(erc_json):
        res['erc'] = None
        res['complete'] = False
    else:
        d = json.load(open(erc_json, encoding='utf-8'))
        v = [x for s in d.get('sheets', []) for x in s.get('violations', [])]
        res['erc'] = {'violations': len(v), 'by_type': dict(collections.Counter(f"{x['severity']}:{x['type']}" for x in v)),
                      'kicad_version': d.get('kicad_version')}
        res['erc_items'] = [{'type': x['type'], 'severity': x['severity'], 'text': x['description'],
                             'items': [i['description'] for i in x.get('items', [])]} for x in v][:200]
    # DRC mit Neufüllen und Parität
    drc_json = os.path.join(tmp, 'drc.json')
    r = cli('pcb', 'drc', '--format', 'json', '--severity-all', '--all-track-errors', '--schematic-parity', '--refill-zones',
            '-o', drc_json, os.path.join(work, PCB))
    if r is None or not os.path.exists(drc_json):
        res['drc'] = None
        res['complete'] = False
    else:
        d = json.load(open(drc_json, encoding='utf-8'))
        v = d.get('violations', [])
        res['drc'] = {'violations': len(v), 'unconnected': len(d.get('unconnected_items', [])),
                      'parity': len(d.get('schematic_parity', [])),
                      'by_type': dict(collections.Counter(f"{x['severity']}:{x['type']}" for x in v)),
                      'kicad_version': d.get('kicad_version')}

        def items(x):
            return [{'text': i['description'], 'pos': [round(i['pos']['x'], 3), round(i['pos']['y'], 3)] if 'pos' in i else None}
                    for i in x.get('items', [])]
        res['drc_items'] = [{'type': x['type'], 'severity': x['severity'], 'text': x['description'], 'items': items(x)} for x in v][:400]
        res['unconnected_items'] = [{'text': x['description'], 'items': items(x)} for x in d.get('unconnected_items', [])][:200]
        res['parity_items'] = [{'type': x.get('type'), 'text': x['description'], 'items': items(x)} for x in d.get('schematic_parity', [])][:200]
    # Gegenprobe ohne Neufüllen: die gespeicherte Flächenfüllung selbst. Die Engstellenprüfung von KiCad hängt von
    # der Elementreihenfolge ab; beide Läufe müssen sauber sein.
    drc2 = os.path.join(tmp, 'drc_gespeichert.json')
    r = cli('pcb', 'drc', '--format', 'json', '--severity-all', '--all-track-errors', '-o', drc2, os.path.join(work, PCB))
    if r is None or not os.path.exists(drc2):
        res['drc_gespeicherte_fuellung'] = None
        res['complete'] = False
    else:
        d2 = json.load(open(drc2, encoding='utf-8'))
        v2 = d2.get('violations', [])
        res['drc_gespeicherte_fuellung'] = {
            'violations': len(v2), 'unconnected': len(d2.get('unconnected_items', [])),
            'by_type': dict(collections.Counter(f"{x['severity']}:{x['type']}" for x in v2)),
            'items': [{'type': x['type'], 'text': x['description'],
                       'items': [i['description'] for i in x.get('items', [])]} for x in v2][:100]}
    if keep:
        for f in ('erc.json', 'drc.json'):
            if os.path.exists(os.path.join(tmp, f)):
                shutil.copy(os.path.join(tmp, f), os.path.join(keep, f))
    shutil.rmtree(tmp, ignore_errors=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kicad', default=os.path.join(A3, 'kicad'))
    ap.add_argument('--bericht')
    ap.add_argument('--roh', help='Ordner für die rohen KiCad-Berichte (erc.json, drc.json)')
    a = ap.parse_args()
    res = run(a.kicad, a.roh)
    e, d = res.get('erc'), res.get('drc')
    print('ERC      :', e and e['violations'], e and e['by_type'])
    print('DRC      :', d and d['violations'], d and d['by_type'])
    print('offen    :', d and d['unconnected'])
    print('Parität  :', d and d['parity'])
    g = res.get('drc_gespeicherte_fuellung')
    print('DRC ohne Neufüllen:', g and g['violations'], g and g['by_type'], '| offen', g and g['unconnected'])
    print('PCB-Hash :', res['pcb_sha256'])
    if a.bericht:
        os.makedirs(os.path.join(A3, 'reports'), exist_ok=True)
        with open(os.path.join(A3, 'reports', a.bericht + '.json'), 'w', encoding='utf-8') as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
    if not res['complete']:
        sys.exit(2)
    ok = (e['violations'] == 0 and d['violations'] == 0 and d['unconnected'] == 0 and d['parity'] == 0
          and g['violations'] == 0 and g['unconnected'] == 0)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
