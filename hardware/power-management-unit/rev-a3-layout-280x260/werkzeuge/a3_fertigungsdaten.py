#!/usr/bin/env python3
"""Fertigungsdaten der A3-Platine als ENTWURF erzeugen (A3-52). Keine Freigabe.

Aufruf:  /usr/bin/python3 a3_fertigungsdaten.py [<kicad-ordner>] [<zielordner>]

Exportiert wird aus einer temporären Kopie des KiCad-Ordners; das Projekt bleibt unverändert. Geschrieben werden
Gerber (elf Lagen und Jobdatei), Bohrdateien (PTH und NPTH getrennt, mm), die SMD-Positionen, die Stückliste der
Platine und ein Manifest, das alle Dateien über SHA-256 an den Stand der Platine bindet. Die gespeicherte
Flächenfüllung wird unverändert ausgegeben (sie ist mit a3_pruefen.py geprüft).
"""
import collections
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
A3 = os.path.abspath(os.path.join(HERE, '..'))
KICAD = sys.argv[1] if len(sys.argv) > 1 else os.path.join(A3, 'kicad')
ZIEL = sys.argv[2] if len(sys.argv) > 2 else os.path.join(A3, 'manufacturing')
PCB = 'HomeMy_PMU_RevA.kicad_pcb'
ENTWURF = 'DRAFT_NOT_RELEASED'
LAGEN = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts'
PRESSFIT = {f'J{i}' for i in range(1, 7)}


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def cli(*args):
    env = dict(os.environ)
    env.setdefault('HOME', tempfile.gettempdir())
    r = subprocess.run(['kicad-cli', *args], capture_output=True, text=True, timeout=900, env=env)
    return r.returncode


def main():
    pcb_hash = sha(os.path.join(KICAD, PCB))
    out = os.path.join(ZIEL, ENTWURF)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(os.path.join(out, 'gerbers'))
    os.makedirs(os.path.join(out, 'drill'))
    fehler = []
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, 'kicad')
        shutil.copytree(KICAD, work)
        pcb = os.path.join(work, PCB)
        rc = {
            'gerbers': cli('pcb', 'export', 'gerbers', '-o', os.path.join(out, 'gerbers') + os.sep, '-l', LAGEN, pcb),
            'drill': cli('pcb', 'export', 'drill', '-o', os.path.join(out, 'drill') + os.sep, '--format', 'excellon',
                         '--drill-origin', 'absolute', '-u', 'mm', '--excellon-separate-th', '--generate-report',
                         '--report-path', os.path.join(out, 'drill', 'ENTWURF_bohrbericht.txt'), pcb),
            'positions': cli('pcb', 'export', 'pos', '-o', os.path.join(out, 'ENTWURF_SMD_positionen.csv'), '--format', 'csv',
                             '--units', 'mm', '--side', 'both', '--smd-only', '--exclude-dnp', pcb),
        }
    for k, v in rc.items():
        if v != 0:
            fehler.append(f'Export {k}: Rückgabewert {v}')

    b = pcbnew.LoadBoard(os.path.join(KICAD, PCB))
    # ---- Stückliste der Platine
    zeilen = collections.OrderedDict()
    anz = collections.Counter()
    for f in sorted(b.GetFootprints(), key=lambda f: (re.match(r'[A-Za-z]+', f.GetReference()).group(0),
                                                      int(re.sub(r'\D', '', f.GetReference()) or 0))):
        a = f.GetAttributes()
        if a & pcbnew.FP_EXCLUDE_FROM_BOM:
            continue
        ref = f.GetReference()
        fld = {x.GetName(): x.GetText() for x in f.GetFields()}
        if f.IsDNP():
            art = 'nicht bestückt'
        elif ref in PRESSFIT:
            art = 'einpressen'
        elif a & pcbnew.FP_SMD:
            art = 'Werk (SMD)'
        else:
            art = 'von Hand (bedrahtet)'
        anz[art] += 1
        key = (fld.get('MPN', ''), f.GetValue(), str(f.GetFPID().GetLibItemName()), art)
        zeilen.setdefault(key, []).append(ref)
    with open(os.path.join(ZIEL, 'A3_STUECKLISTE_PLATINE.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['referenzen', 'stueck', 'teilenummer', 'wert', 'footprint', 'bestueckung'])
        for (mpn, wert, fp, art), refs in zeilen.items():
            w.writerow([' '.join(refs), len(refs), mpn, wert, fp, art])

    # ---- Abgleich mit der Platine
    vias = collections.Counter()
    verschlossen = []
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            vias[round(t.GetDrill() / 1e6, 3)] += 1
            if t.GetBackPluggingMode() == pcbnew.PLUGGING_MODE_PLUGGED:
                verschlossen.append({'netz': t.GetNetname(), 'x_mm': round(t.GetPosition().x / 1e6, 3),
                                     'y_mm': round(t.GetPosition().y / 1e6, 3), 'bohrung_mm': round(t.GetDrill() / 1e6, 3)})
    pth, npth = collections.Counter(vias), collections.Counter()
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetDrillSize().x > 0:
                d = round(p.GetDrillSize().x / 1e6, 3)
                (npth if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else pth)[d] += 1

    def bohrungen(datei):
        werkzeug, zahl, akt = {}, collections.Counter(), None
        for z in open(datei, encoding='utf-8', errors='replace'):
            m = re.match(r'T(\d+)C([\d.]+)', z)
            if m:
                werkzeug[m.group(1)] = round(float(m.group(2)), 3)
                continue
            m = re.match(r'T(\d+)\s*$', z)
            if m:
                akt = m.group(1)
                continue
            if z.startswith('X') and akt in werkzeug:
                zahl[werkzeug[akt]] += 1
        return zahl

    drl = {f: bohrungen(os.path.join(out, 'drill', f)) for f in sorted(os.listdir(os.path.join(out, 'drill'))) if f.endswith('.drl')}
    datei_pth = [v for k, v in drl.items() if 'NPTH' not in k]
    datei_npth = [v for k, v in drl.items() if 'NPTH' in k]
    if not datei_pth or dict(datei_pth[0]) != dict(pth):
        fehler.append(f'Bohrdatei PTH weicht ab: Datei {dict(datei_pth[0]) if datei_pth else None}, Platine {dict(pth)}')
    if dict(datei_npth[0] if datei_npth else {}) != dict(npth):
        fehler.append(f'Bohrdatei NPTH weicht ab: Datei {dict(datei_npth[0]) if datei_npth else None}, Platine {dict(npth)}')
    pos = list(csv.DictReader(open(os.path.join(out, 'ENTWURF_SMD_positionen.csv'), encoding='utf-8')))
    soll = sorted(f.GetReference() for f in b.GetFootprints()
                  if f.GetAttributes() & pcbnew.FP_SMD and not f.IsDNP() and not f.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    if sorted(r['Ref'] for r in pos) != soll:
        fehler.append(f'Positionsdatei: {len(pos)} Zeilen, erwartet {len(soll)}')
    gerber = sorted(os.listdir(os.path.join(out, 'gerbers')))
    if len([g for g in gerber if not g.endswith('.gbrjob')]) != 11:
        fehler.append(f'Gerber: {len(gerber)} Dateien statt 11 Lagen und Jobdatei')
    # keine absoluten Pfade in den Ausgaben
    dateien = {}
    for wurzel, _, fs in os.walk(out):
        for f in sorted(fs):
            p = os.path.join(wurzel, f)
            rel = os.path.relpath(p, out).replace(os.sep, '/')
            t = open(p, encoding='utf-8', errors='replace').read()
            if re.search(r'/(tmp|home|root|Users)/', t):
                fehler.append(f'absoluter Pfad in {rel}')
            dateien[rel] = sha(p)
    bb = b.GetBoardEdgesBoundingBox()
    strich = max((d.GetWidth() for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts), default=0)
    manifest = {
        'status': 'ENTWURF / NICHT FREIGEGEBEN – NICHT BESTELLBAR',
        'orderable': False, 'fabrication_release': False, 'assembly_release': False, 'production_release': False,
        'energization_release': False,
        'pcb_sha256': pcb_hash,
        'kicad_version': pcbnew.Version(),
        'export_rueckgabewerte': rc,
        'abgleich_bestanden': not fehler,
        'fehler': fehler,
        'platine_mm': [round((bb.GetWidth() - strich) / 1e6, 3), round((bb.GetHeight() - strich) / 1e6, 3)],
        'hinweis_umriss': 'Das Fräsprofil folgt der Mittellinie der Randlinie; die Jobdatei nennt die Hüllbox einschließlich Strichbreite.',
        'lagenaufbau_um': [70, 35, 35, 70],
        'bohrungen_metallisiert': dict(sorted(pth.items())), 'bohrungen_metallisiert_summe': sum(pth.values()),
        'bohrungen_nicht_metallisiert': dict(sorted(npth.items())),
        'pressfit_bohrungen_1_475_mm_fertig': pth.get(1.475, 0),
        'vias_von_der_rueckseite_verschlossen': verschlossen,
        'smd_positionen': len(pos),
        'stueckliste': {'zeilen': len(zeilen), 'bauteile_nach_bestueckung': dict(anz)},
        'vorgaben_fuer_den_fertiger': [
            '4 Lagen, Kupfer 70/35/35/70 µm, 1,6 mm; Basismaterial nach PCB_STACKUP_PRESSFIT.md (Tg 125–135 °C), solange nichts anderes entschieden ist',
            'Oberfläche ENIG; kleinste Leiterbahn und kleinster Abstand 0,20 mm; kleinste Bohrung 0,2 mm',
            '48 Press-fit-Bohrungen 1,475 mm fertig, Toleranz ±0,05 mm (Würth 7461103); der Rohbohrer ist Sache des Fertigers',
            'Vias abgedeckt; die Vias in den Masseflächen von U3 und U4 von der Rückseite verschlossen (IPC-4761 Typ III-a)',
            'Lötpastenschablone 0,15 mm (Nexperia CCPAK1212); Pastenfenster wie in den Pastenlagen',
            'Bestückung durch das Werk: alle SMD-Teile der Oberseite; bedrahtete Teile und Einpressklemmen nicht',
        ],
        'dateien': dateien,
        'stueckliste_sha256': sha(os.path.join(ZIEL, 'A3_STUECKLISTE_PLATINE.csv')),
        'grenzen': [
            'Nur ein Prüfsatz; keine Bestell-, Fertigungs- oder Bestückungsfreigabe.',
            'Maßgeblich bleiben die KiCad-Regeln; die Jobdatei bildet die netzbezogenen Regeln nicht ab.',
            'Kein Nachweis der Stromtragfähigkeit, Erwärmung oder Funktion.',
        ],
    }
    with open(os.path.join(out, 'ENTWURF_MANIFEST.json'), 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
    print('PCB', pcb_hash[:16], '| Gerber', len(gerber), '| Bohrungen PTH', sum(pth.values()), 'NPTH', sum(npth.values()),
          '| Positionen', len(pos), '| Stückliste', len(zeilen), 'Zeilen', dict(anz))
    print('verschlossene Vias:', verschlossen)
    print('Abgleich:', 'bestanden' if not fehler else fehler)
    sys.exit(0 if not fehler else 1)


if __name__ == '__main__':
    main()
