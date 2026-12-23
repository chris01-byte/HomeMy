#!/usr/bin/env python3
"""B01.1/B01.3: vollständiger Abgleich Schaltplan <-> Netzliste <-> Platine <-> Stücklisten <-> Positionsdateien.

Quellen (nur Primärdaten): kicad/*.kicad_sch und HomeMy_PMU_RevA.kicad_pcb aus dem Paket (eigener S-Ausdruck-Leser),
modell/netz.xml (kicad-cli-Export), manufacturing/*.csv, DRAFT_NOT_RELEASED/ENTWURF_SMD_positionen.csv.
Aufruf: python3 B01_abgleich.py  -> B01_abgleich.txt
"""
import csv, json, re, sys, collections, xml.etree.ElementTree as ET, hashlib
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from B01_sexpr import lies, kinder, kind, eig
A = Path(__file__).resolve().parent.parent
P = A.parent / 'paket/hardware/power-management-unit/rev-a3-layout-280x260'
out = open(Path(__file__).with_suffix('.txt'), 'w', encoding='utf-8')
def p(*a):
    print(*a); print(*a, file=out)
nat = lambda s: (re.sub(r'\d+$', '', s), int(re.search(r'(\d+)$', s).group(1)) if re.search(r'(\d+)$', s) else 0)
# ---------- 1. Schaltplan direkt ----------
SCH = {}; texte = []; titel = {}
for f in sorted((P/'kicad').glob('*.kicad_sch')):
    w = lies(f.read_text(encoding='utf-8'))[0]
    tb = kind(w, 'title_block')
    titel[f.name] = {k[0]: str(k[1]) if k[0] != 'comment' else str(k[2]) for k in tb[1:]}
    for t in kinder(w, 'text'):
        texte.append((f.name, str(t[1])))
    for s in kinder(w, 'symbol'):
        e = eig(s)
        ref = None
        for pr in kinder(kind(s, 'instances') or [], 'project'):
            for pa in kinder(pr, 'path'):
                ref = str(kind(pa, 'reference')[1])
        flags = {k: (kind(s, k) or [k, 'fehlt'])[1] for k in ('in_bom', 'on_board', 'dnp', 'exclude_from_sim', 'in_pos_files')}
        ref = ref or e.get('Reference')
        if ref in SCH: p('DOPPELT im Schaltplan', ref)
        if ref != e.get('Reference'): p('Instanz-Referenz weicht von Property ab', ref, e.get('Reference'))
        SCH[ref] = dict(wert=e.get('Value', ''), fp=e.get('Footprint', ''), mpn=e.get('MPN', ''), ds=e.get('Datasheet', ''), blatt=f.stem, eig=e, **flags)
p('Schaltplan: %d Symbole auf %d Blättern' % (len(SCH), len(titel)))
p('Schriftfeld rev/date:', collections.Counter((t.get('rev'), t.get('date')) for t in titel.values()))
p('Flags:', {k: collections.Counter(v[k] for v in SCH.values()) for k in ('in_bom', 'on_board', 'dnp', 'in_pos_files')})
# ---------- 2. Netzliste ----------
r = ET.parse(A/'modell/netz.xml').getroot()
NL = {}
for c in r.find('components'):
    f = {x.get('name'): (x.text or '') for x in c.findall('fields/field')}
    pr = {x.get('name'): x.get('value') for x in c.findall('property')}
    NL[c.get('ref')] = dict(wert=c.findtext('value') or '', fp=c.findtext('footprint') or '', mpn=f.get('MPN', ''), dnp='dnp' in pr, nbom='exclude_from_bom' in pr, blatt=pr.get('Sheetname', ''))
NETZ = collections.defaultdict(dict)
for n in r.find('nets'):
    for k in n.findall('node'):
        NETZ[k.get('ref')][k.get('pin')] = n.get('name')
p('Netzliste: %d Bauteile, %d Netze' % (len(NL), len(r.find('nets'))))
ab = 0
for ref in sorted(set(SCH) | set(NL), key=nat):
    a, b = SCH.get(ref), NL.get(ref)
    if not a or not b: p('nur in', 'Netzliste' if b else 'Schaltplan', ref); ab += 1; continue
    for k in ('wert', 'fp', 'mpn', 'blatt'):
        if a[k] != b[k]: p('Schaltplan/Netzliste', ref, k, repr(a[k]), repr(b[k])); ab += 1
    if (a['dnp'] == 'yes') != b['dnp']: p('DNP', ref, a['dnp'], b['dnp']); ab += 1
p('Abweichungen Schaltplan/Netzliste:', ab)
# ---------- 3. Platine direkt ----------
w = lies((P/'kicad/HomeMy_PMU_RevA.kicad_pcb').read_text(encoding='utf-8'))[0]
PCB = {}
for fp in kinder(w, 'footprint'):
    e = eig(fp); at = kind(fp, 'at'); attr = kind(fp, 'attr') or []
    pads = []
    for pd in kinder(fp, 'pad'):
        n = kind(pd, 'net')
        pads.append((str(pd[1]), pd[2], str(n[-1]) if n else ''))
    ref = e.get('Reference')
    if ref in PCB: p('DOPPELT auf Platine', ref)
    PCB[ref] = dict(fp=str(fp[1]), wert=e.get('Value', ''), mpn=e.get('MPN', ''), eig=e, at=[float(x) for x in at[1:]], lage=str(kind(fp, 'layer')[1]), attr=[str(x) for x in attr[1:]], pads=pads)
tb = kind(w, 'title_block')
p('Platine: %d Footprints, Schriftfeld %s' % (len(PCB), [[str(y) for y in x] for x in (tb or [])[1:]]))
p('Footprint-Attribute:', collections.Counter(tuple(v['attr']) for v in PCB.values()))
nur = sorted(set(PCB) - set(SCH), key=nat)
p('nur auf Platine:', nur)
p('nur im Schaltplan:', sorted(set(SCH) - set(PCB), key=nat))
ab = 0
for ref in sorted(set(SCH) & set(PCB), key=nat):
    a, b = SCH[ref], PCB[ref]
    if a['fp'] != b['fp']: p('Footprint', ref, a['fp'], b['fp']); ab += 1
    if a['wert'] != b['wert']: p('Wert', ref, repr(a['wert']), repr(b['wert'])); ab += 1
    if a['mpn'] != b['mpn']: p('MPN', ref, repr(a['mpn']), repr(b['mpn'])); ab += 1
    if (a['dnp'] == 'yes') != ('dnp' in b['attr']): p('DNP-Merkmal', ref, a['dnp'], b['attr']); ab += 1
    if (a['in_bom'] == 'no') != ('exclude_from_bom' in b['attr']): p('BOM-Merkmal', ref, a['in_bom'], b['attr']); ab += 1
    # Netze je Pad
    pn = collections.defaultdict(set)
    for nr, art, n in b['pads']:
        if nr: pn[nr].add(n)
    for pin, n in NETZ[ref].items():
        m = pn.get(pin)
        if m is None: p('Pin ohne Pad', ref, pin, n); ab += 1
        elif m != {n}: p('Netz Pin/Pad', ref, pin, n, m); ab += 1
    for nr in pn:
        if nr not in NETZ[ref]: p('Pad ohne Pin in der Netzliste', ref, nr, pn[nr]); ab += 1
p('Abweichungen Schaltplan/Platine:', ab)
# ---------- 4. Stücklisten ----------
M = P/'manufacturing'
def lese(n):
    with (M/n).open(encoding='utf-8') as fh: return list(csv.DictReader(fh))
ges = {}
for z in lese('A3_STUECKLISTE_PLATINE.csv'):
    refs = z['referenzen'].split()
    if len(refs) != int(z['stueck']): p('Stückzahl falsch', z)
    for x in refs:
        if x in ges: p('doppelt in Stückliste', x)
        ges[x] = z
soll = {x for x in PCB if x in SCH and SCH[x]['in_bom'] == 'yes'}
p('Stückliste Platine: %d Bauteile, %d Zeilen; Soll laut Schaltplan (in_bom) %d; fehlt %s; zuviel %s' % (len(ges), len(lese('A3_STUECKLISTE_PLATINE.csv')), len(soll), sorted(soll-set(ges)), sorted(set(ges)-soll)))
ab = 0
def art(ref):
    b = PCB[ref]
    if 'dnp' in b['attr']: return 'nicht bestückt'
    if b['fp'].endswith('Wurth_7461103'): return 'einpressen'
    if 'smd' in b['attr']: return 'Werk (SMD)'
    if 'through_hole' in b['attr']: return 'von Hand (bedrahtet)'
    return '?'
for x, z in ges.items():
    s = SCH[x]
    if z['teilenummer'] != s['mpn'] or z['wert'] != s['wert'] or z['footprint'] != s['fp'].split(':')[1]:
        p('Stückliste weicht ab', x, z['teilenummer'], s['mpn'], z['wert'], s['wert'], z['footprint'], s['fp']); ab += 1
    if z['bestueckung'] != art(x): p('Bestückart', x, z['bestueckung'], art(x), PCB[x]['attr']); ab += 1
p('Abweichungen Stückliste Platine:', ab, collections.Counter(z['bestueckung'] for z in ges.values()))
werk = {}
for z in lese('BESTELLPAKET_KANDIDAT/HomeMy_PMU_A3_BOM_Werksbestueckung.csv'):
    refs = z['Designator'].split(',')
    if len(refs) != int(z['Qty']): p('Stückzahl Werk', z)
    for x in refs:
        if x in werk: p('doppelt Werk', x)
        werk[x] = z
hand = {}
for z in lese('BESTELLPAKET_KANDIDAT/HomeMy_PMU_A3_Teile_nicht_vom_Werk.csv'):
    refs = z['referenzen'].split()
    if len(refs) != int(z['stueck']): p('Stückzahl Hand', z)
    for x in refs: hand[x] = z
p('Werk %d, nicht vom Werk %d, Schnitt %s, Vereinigung = Stückliste: %s' % (len(werk), len(hand), set(werk) & set(hand), set(werk) | set(hand) == set(ges)))
ab = 0
for x, z in werk.items():
    s = SCH[x]
    if (z['Mfg Part Number'], z['Description / Value'], z['Package / Footprint']) != (s['mpn'], s['wert'], s['fp'].split(':')[1]): p('Werk weicht ab', x, z); ab += 1
    if art(x) != 'Werk (SMD)': p('Werk: Bestückart', x, art(x)); ab += 1
for x, z in hand.items():
    s = SCH[x]
    if (z['teilenummer'], z['wert'], z['footprint'], z['wer']) != (s['mpn'], s['wert'], s['fp'].split(':')[1], art(x)): p('Hand weicht ab', x, z, art(x)); ab += 1
p('Abweichungen Werk/Hand:', ab)
# ---------- 5. Positionsdateien ----------
for name, sp in (('DRAFT_NOT_RELEASED/ENTWURF_SMD_positionen.csv', ('Ref', 'Val', 'Package', 'PosX', 'PosY', 'Rot', 'Side')),
                 ('BESTELLPAKET_KANDIDAT/HomeMy_PMU_A3_Positionen_Werksbestueckung.csv', ('Designator', 'Value', 'Package', 'Mid X (mm)', 'Mid Y (mm)', 'Rotation', 'Layer'))):
    pos = {z[sp[0]]: z for z in lese(name)}
    ab = 0
    for x, z in pos.items():
        b = PCB[x]; at = b['at']; rot = (at[2] if len(at) > 2 else 0.0) % 360
        dx, dy = abs(float(z[sp[3]]) - at[0]), abs(-float(z[sp[4]]) - at[1])
        dr = abs((float(z[sp[5]]) - rot + 180) % 360 - 180)
        if dx > 0.001 or dy > 0.001 or dr > 0.01: p('Position', x, z, at); ab += 1
        if z[sp[1]] != b['wert'] or z[sp[2]] != b['fp'].split(':')[1]: p('Wert/Gehäuse Position', x, z[sp[1]], b['wert'], z[sp[2]], b['fp']); ab += 1
        if (z[sp[6]].lower() == 'top') != (b['lage'] == 'F.Cu'): p('Seite', x); ab += 1
    p('%s: %d Zeilen, Abweichungen %d, nicht im Werk-Umfang %s, fehlt %s' % (name, len(pos), ab, sorted(set(pos)-set(werk)), sorted(set(werk)-set(pos))))
# ---------- 6. Texte im KiCad-Schaltplan ----------
p('\n== Texte in den KiCad-Blättern')
for f, t in texte: p('%s: %s' % (f, t.replace('\n', ' / ')))
json.dump({'SCH': {k: {a: b for a, b in v.items() if a != 'eig'} for k, v in SCH.items()}, 'PCB': {k: {a: b for a, b in v.items()} for k, v in PCB.items()}}, open(A/'rechnungen/B01_abgleich.json', 'w'), ensure_ascii=False)
