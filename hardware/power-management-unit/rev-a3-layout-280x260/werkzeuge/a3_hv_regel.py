#!/usr/bin/env python3
"""42-V-Abstandsregel für A3 (A3-33, Entscheidungen E8 und E13/F8): Netzliste, Regeltext, Probelauf.

Aufruf:
  python3 a3_hv_regel.py text                      Regeltext ausgeben
  python3 a3_hv_regel.py probe <kicad-ordner> <arbeitsordner> [--liste]
                                                   Regel an eine Kopie hängen, Zonen neu füllen, DRC, Zusammenfassung
  python3 a3_hv_regel.py fuellen <kicad-ordner>    Flächen mit kicad-cli neu füllen und die Platine speichern
                                                   (der Füller der Python-Anbindung kennt die Regeldatei nicht)

Die Regel: Auf den Außenlagen hält jedes offene Pad eines 42-V-Netzes mindestens 0,4 mm Abstand zu jedem
anderen Netz, und jedes fremde Pad mindestens 0,4 mm zu Kupfer eines 42-V-Netzes. Bahnen und Vias sind mit
Lötstopplack bedeckt und zählen nur, wenn ein Pad beteiligt ist.
"""
import collections
import json
import os
import re
import shutil
import subprocess
import sys

# Netze, die bis zur vollen Busspannung führen. Grundlage: Liste der Gegenprüfung vom 2026-11-16.
# Für A3 geändert: SYS_DIV_MID und MOT_DIV_MID (Teilermitte, 52 % der Busspannung, höchstens 26,5 V bei
# 50,6 V) und CHOP_SENSE_TOP (6,7 %, rund 3 V) entfallen; MOTION_VS (über 100 Ohm an SYS_BUS_P) kommt hinzu.
HV_NETZE = ['AON_FEED_MID', 'AON_LDO_IN', 'BATT_FUSED_P', 'BATT_SENSED_P', 'CHOP_DRAIN', 'INA_IN_N', 'INA_IN_P',
            'INA_VBUS', 'LOGIC_BUCK_IN_P', 'MAIN_CAP', 'MAIN_COMMON', 'MAIN_CS_P', 'MAIN_DGATE', 'MAIN_HGATE',
            'MAIN_ISCP', 'MAIN_KELVIN_N', 'MAIN_KELVIN_P', 'MOTION_BST', 'MOTION_BUS_P', 'MOTION_COMMON',
            'MOTION_CS_P', 'MOTION_GATE_DRIVE', 'MOTION_ISCP', 'MOTION_KELVIN_N', 'MOTION_KELVIN_P', 'MOTION_PU',
            'MOTION_SENSED_P', 'MOTION_VS', 'PC_BUCK_IN_P', 'Q10_G', 'Q1_G', 'Q2_G', 'Q3_G', 'Q4_G', 'Q5_G',
            'Q6_G', 'Q7_G', 'Q8_G', 'Q9_G', 'SYS_BUS_P']

# Benannte Ausnahme je Feinraster-IC (E13/F8): Das Gehäuseraster legt den Abstand zwischen den Pins fest, und
# der Hersteller spezifiziert den Baustein für diese Spannung in diesem Gehäuse. Die Ausnahme gilt nur für die
# eigenen Pads des Bausteins gegeneinander und gegen Bahnen und Vias, die in seinen Gehäuseumriss hineinreichen
# (Anschlussbahn eines Nachbarpins: sie beginnt auf dem Pad und kann nicht weiter weg liegen als das Pad selbst).
# Die Erweiterung auf Bahnen und Vias im Gehäuseumriss hat der Projektinhaber am 2026-12-18 bestätigt.
AUSNAHME_ICS = {
    'U1': 'LM74930, VQFN-24, Raster 0,5 mm',
    'U2': 'TPS48110, VSSOP-19, Raster 0,5 mm',
    'U3': 'TPS26631, VQFN-24, Raster 0,5 mm',
    'U4': 'TPS26631, VQFN-24, Raster 0,5 mm',
    'U11': 'INA228, MSOP-10, Raster 0,5 mm',
    'U15': 'LT3014B, SOT-23-5, Raster 0,95 mm',
    'U30': 'TPS7A4001, HVSSOP-8, Raster 0,65 mm',
}
KENNUNG = 'HV42 pad clearance outer layers'


def regeltext():
    a = ' || '.join(f"A.NetName == '{n}'" for n in HV_NETZE)
    t = ('\n# 42-V-Abstandsregel (A3-33, E8, E13/F8). Kein Schutzlack; dafür halten offene Pads an 42-V-Netzen und\n'
         '# 42-V-Kupfer an fremden Pads auf den Außenlagen mindestens 0,4 mm Abstand. Netzliste und Begründung der\n'
         '# Ausnahmen: werkzeuge/a3_hv_regel.py.\n'
         f'(rule "{KENNUNG}"\n  (layer outer)\n'
         f'  (condition "({a}) && A.Net != B.Net && (A.Type == \'Pad\' || B.Type == \'Pad\')")\n'
         '  (constraint clearance (min 0.4mm)))\n')
    for u, grund in AUSNAHME_ICS.items():
        t += (f'# Ausnahme {u} ({grund}): eigene Pins untereinander und Anschlussbahnen im Gehäuseumriss, 0,2 mm.\n'
              f'(rule "HV42 exception {u} pin pitch and fan-out"\n  (layer outer)\n'
              f'  (condition "A.Type == \'Pad\' && A.memberOfFootprint(\'{u}\') && '
              f'(B.memberOfFootprint(\'{u}\') || B.intersectsCourtyard(\'{u}\'))")\n'
              '  (constraint clearance (min 0.2mm)))\n')
    return t


def _teile(x):
    its = []
    for it in x['items']:
        d = it['description']
        pm = re.search(r'(?:[Pp]ad|PTH pad) (\S+) \[([^\]]*)\] of (\w+)', d)
        nm = re.search(r'\[([^\]]+)\]', d)
        its.append({'art': d.split()[0], 'ref': pm.group(3) if pm else None, 'pad': pm.group(1) if pm else None,
                    'netz': pm.group(2) if pm else (nm.group(1) if nm else ''),
                    'x': it['pos']['x'], 'y': it['pos']['y'], 'uuid': it.get('uuid')})
    m = re.search(r'actual ([\d.]+) mm', x['description'])
    return {'regel': re.search(r'Rule: ([^;)]+)', x['description']).group(1) if 'Rule:' in x['description'] else '',
            'ist': float(m.group(1)) if m else None, 'teile': its, 'text': x['description'], 'typ': x['type']}


def probe(kicad, arbeit, regel=True):
    """DRC mit neu gefüllten Zonen auf einer Kopie. Rückgabe: (Meldungen der 42-V-Regel, übrige Meldungen, offen)."""
    shutil.rmtree(arbeit, ignore_errors=True)
    shutil.copytree(kicad, arbeit)
    pcb = [f for f in os.listdir(arbeit) if f.endswith('.kicad_pcb')][0]
    dru = os.path.join(arbeit, pcb.replace('.kicad_pcb', '.kicad_dru'))
    if regel and KENNUNG not in open(dru, encoding='utf-8').read():
        with open(dru, 'a', encoding='utf-8') as fh:
            fh.write(regeltext())
    out = os.path.join(arbeit, 'drc_hv.json')
    r = subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--all-track-errors', '--severity-all', '--format', 'json', '-o', out,
                        os.path.join(arbeit, pcb)], capture_output=True, text=True, timeout=900)
    if not os.path.exists(out):
        raise SystemExit('DRC ohne Ergebnis: ' + r.stderr[-400:])
    rep = json.load(open(out, encoding='utf-8'))
    alle = [_teile(x) for x in rep['violations']]
    hv = [v for v in alle if 'HV42' in v['text']]
    rest = [v for v in alle if 'HV42' not in v['text']]
    return hv, rest, rep.get('unconnected_items', [])


def fuellen(kicad):
    """Flächen mit kicad-cli neu füllen und speichern. Nur so gelten die Abstände aus der .kicad_dru auch für die
    gespeicherte Füllung. Die Projektdatei wird unverändert zurückgeschrieben, Nebendateien werden entfernt."""
    import tempfile
    pcb = [f for f in os.listdir(kicad) if f.endswith('.kicad_pcb')][0]
    pro = os.path.join(kicad, pcb.replace('.kicad_pcb', '.kicad_pro'))
    alt = open(pro, 'rb').read()
    vorher = set(os.listdir(kicad))
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'drc.json')
        r = subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--save-board', '--all-track-errors',
                            '--severity-all', '--format', 'json', '-o', out, os.path.join(kicad, pcb)],
                           capture_output=True, text=True, timeout=900)
        if not os.path.exists(out):
            raise SystemExit('kicad-cli ohne Ergebnis: ' + r.stderr[-400:])
        rep = json.load(open(out, encoding='utf-8'))
    with open(pro, 'wb') as fh:
        fh.write(alt)
    for f in set(os.listdir(kicad)) - vorher:
        q = os.path.join(kicad, f)
        shutil.rmtree(q) if os.path.isdir(q) else os.remove(q)
    return len(rep['violations']), len(rep.get('unconnected_items', []))


def art(v):
    k = sorted(t['art'] for t in v['teile'])
    return '-'.join(k)


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'text':
        print(regeltext())
    elif len(sys.argv) >= 4 and sys.argv[1] == 'probe':
        hv, rest, offen = probe(sys.argv[2], sys.argv[3])
        print('42-V-Regel:', len(hv), dict(collections.Counter(art(v) for v in hv)))
        print('Ausnahme-Regeln unter 0,2 mm:', sum('exception' in v['text'] for v in hv))
        print('übrige Meldungen:', len(rest), dict(collections.Counter(v['typ'] for v in rest)), '| offen:', len(offen))
        pads = collections.Counter()
        for v in hv:
            for t in v['teile']:
                if t['ref']:
                    pads[f"{t['ref']}.{t['pad']}"] += 1
        print('beteiligte Pads:', len(pads), dict(sorted(pads.items())))
        if '--liste' in sys.argv:
            for v in sorted(hv, key=lambda v: (v['teile'][0]['x'], v['teile'][0]['y'])):
                a, b = v['teile']
                print(f"{v['ist']} | {a['art']} {a['ref'] or ''}.{a['pad'] or ''} [{a['netz']}] ({a['x']}, {a['y']}) | "
                      f"{b['art']} {b['ref'] or ''}.{b['pad'] or ''} [{b['netz']}] ({b['x']}, {b['y']})")
    elif len(sys.argv) >= 3 and sys.argv[1] == 'fuellen':
        n, o = fuellen(sys.argv[2])
        print(f'Flächen neu gefüllt und gespeichert; DRC dabei: {n} Meldungen, {o} offen')
    else:
        sys.exit(__doc__)
