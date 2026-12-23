#!/usr/bin/python3
"""Fertigungsdaten, Stückliste, Bestückungsdaten und Bestelltexte von A4. Setzt keine Freigabe.

Aufruf:  /usr/bin/python3 a4_fertigung.py [--paket]

Geschrieben wird nach ../manufacturing/:
  DRAFT_NOT_RELEASED/   Gerber (elf Lagen, Jobdatei), Bohrdateien, IPC-D-356-Netzliste, Positionen, Manifest
  bestellunterlagen/    Bestelltext Leiterplatte und Bestückung (englisch), Stückliste und Positionen für das Werk, Drehlagen, Handteile
  A4_STUECKLISTE_PLATINE.csv
Die Bestückungs- und Montagezeichnung (PDF) erzeugt a4_zeichnung.py.
Mit --paket entsteht zusätzlich das ZIP für den Fertiger (nicht einchecken; Inhalt ist mit DRAFT_NOT_RELEASED gleich).

Alle Zahlen in den Texten (Lochzahlen, Durchmesser, Vias in Kühlflächen, Teilezahlen) stammen aus der Platine. Das Skript bricht ab, wenn
  - reports/<letzte Prüfung> nicht zu dieser Platine gehört oder Meldungen hat (release-status.json, last_check),
  - ein Via in einer Lötfläche mit Paste liegt, ohne als verschlossen geführt zu sein,
  - Bohrdateien, Positionen, Lagenzahl oder Gerber-Köpfe nicht zur Platine passen.
"""
import collections
import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
A4 = os.path.abspath(os.path.join(HERE, '..'))
KICAD, MAN = os.path.join(A4, 'kicad'), os.path.join(A4, 'manufacturing')
ROH, UNT = os.path.join(MAN, 'DRAFT_NOT_RELEASED'), os.path.join(MAN, 'bestellunterlagen')
PCB, SCH = 'HomeMy_PMU_RevA.kicad_pcb', 'HomeMy_PMU_RevA.kicad_sch'
NAME = 'HomeMy_PMU_A4'
LAGEN = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts'
KLEMMEN = {f'J{i}' for i in range(1, 7)}
ZEIT = (2026, 12, 23, 0, 0, 0)
HERSTELLER = {'phoenixcontact': 'Phoenix Contact', 'we-online': 'Würth Elektronik', 'tdk-electronics': 'TDK Electronics (EPCOS)', 'product.tdk': 'TDK', 'onsemi': 'onsemi',
              'jst': 'JST', 'nexperia': 'Nexperia', 'diodes.com': 'Diodes Inc.', 'bourns': 'Bourns', 'panasonic': 'Panasonic', 'chemi-con': 'Nippon Chemi-Con',
              'ti.com': 'Texas Instruments', 'espressif': 'Espressif', 'infineon': 'Infineon', 'analog.com': 'Analog Devices', 'vishay': 'Vishay', 'littelfuse': 'Littelfuse',
              'st.com': 'STMicroelectronics', 'yageo': 'Yageo', 'samtec': 'Samtec', 'murata': 'Murata', 'kemet': 'KEMET', 'samsungsem': 'Samsung Electro-Mechanics'}
VORSILBE = [('RCV', 'Vishay'), ('RC', 'Yageo'), ('RT', 'Yageo'), ('AC', 'Yageo'), ('CC0', 'Yageo'), ('GRM', 'Murata'), ('GCM', 'Murata'), ('NCU', 'Murata'), ('C0805C', 'KEMET'), ('C0805X', 'KEMET'),
            ('C1206C', 'KEMET'), ('C1206X', 'KEMET'), ('C1210C', 'KEMET'), ('C1210X', 'KEMET'), ('C2012', 'TDK'), ('C3216', 'TDK'), ('C3225', 'TDK'), ('CL21', 'Samsung Electro-Mechanics')]
# Freigegebener Ersatz (nur gleichwertige Teile, vor der Bestellung beide Nummern abfragen); alles andere: kein Ersatz ohne Rückfrage
ERSATZ = {'CC0805KRX7R9BB104': 'C0805C104K5RACTU (KEMET)', 'CC0603KRX7R9BB104': 'GRM188R71H104KA93D (Murata)', 'LT3014BIS5#TRPBF': 'LT3014BIS5#TRMPBF (gleiche Teile, andere Verpackung)',
          'LTC6993IS6-1#TRPBF': 'LTC6993IS6-1#TRMPBF (andere Verpackung)', 'LTC2954ITS8-1#TRPBF': 'LTC2954ITS8-1#TRMPBF (andere Verpackung)', 'REF5025IDR': 'REF5025ID (andere Verpackung)',
          'TPS7A4001DGNR': 'TPS7A4001DGNT (andere Verpackung)', 'AC2010FK-074K99L': 'RC2010JK-074K7L', 'RC0805FR-072R2L': 'TNPW08052R20DEEA (Vishay)'}
AUFDRUCK = {'PSMN1R0-100ASFJ': 'XP1F0S10A', 'PSMN1R4-100ASEJ': 'XP1E4S10A', 'TPS3839G18DBZR': 'PZAI', 'TPS3839G33DBZR': 'PYZI', 'BSS138BK,215': '%SB', '2N7002,215': '12%',
            'TPS7A4001DGNR': 'QVQ', 'TLV1117LV33DCYR': 'TJ', 'SN74LVC1G17DBVR': 'C17x', 'SN74LVC1G14DBVR': 'C14x', 'TPS26631RGER': 'TPS 26631'}

PCB_TEXT = """HomeMy PMU Rev A4 - PCB fabrication notes
==========================================
Status: {status}
Board file SHA-256: {hash}

1  Board
- Size {bx} x {by} mm (routing follows the centre line of the Edge.Cuts line), 4 layers.
- Thickness between the outer copper surfaces, WITHOUT solder mask: 1.60 mm minimum at every point, 1.86 mm maximum
  (nominal 1.6 mm, tolerance +0.26/-0.00 mm). The press-fit terminals do not allow less than 1.60 mm.
- Material FR-4, Tg 125-135 C (qualified range of the press-fit terminals), Td 310 C or higher.
  Name laminate, Tg, Td and CTI in the confirmation. No other Tg without written approval.
- Copper, outer layers: 35 um base foil, plated to 70 um finished. Finished minimum 65 um is accepted.
  Copper, inner layers: 35 um (1 oz) base, finished minimum 25 um (IPC-6012 class 2).
- Copper in the barrels: at least 25 um in all plated holes; 38 to 50 um (target 45 um) in the {pf} press-fit holes.
- Surface finish: immersion tin (chemical tin), at least 1 um, at most 1.2 um. No ENIG, no HASL.
  Solder mask must be resistant to the immersion tin process.
- Solder mask green, both sides, vias covered (tented). Mask openings are drawn 1:1. If registration needs it, enlarge
  them by 0.05 mm per side at most, at the fine-pitch parts U2, U11, U16, U18, U19, U23, U24, U27, U30 and U55 by 0.038 mm at most;
  mask webs of 0.12 mm must remain.
- Minimum track width and spacing 0.20 mm / 0.20 mm. Smallest drill {dmin:.2f} mm.
- Bow and twist 0.75 % maximum. Copper balancing ("thieving") only after approval.
- Layer order: F_Cu (.gtl), In1_Cu (.g1), In2_Cu (.g2), B_Cu (.gbl). B_Paste is empty on purpose; B_Silkscreen has only the circles for the screw heads at J20 and J22.
- Send stack-up with pressed thicknesses and tolerances before production.
- If the assembler needs rails: at least 5 mm on the two 280 mm edges with fiducials of their own; agree the separation method first. No breakaway tabs
  at the lower edge between x = 30 and 200 mm (connectors J16 to J22 are flush with the edge or overhang). Copper reaches to 1.0 mm from the edge.

2  Holes
- {npth_n} non-plated and {pth_n} plated holes, Excellon, metric, absolute coordinates, same origin as the Gerber files.
{lochliste}
- For vias ({viadurch}) the drill file gives the DRILL size. For component, press-fit and mounting holes it gives the FINISHED size.
- {pf} press-fit holes for terminals J1-J6 (Wuerth 7461103) are a separate hole class. Together:
  finished diameter 1.475 mm +/-0.050 mm after tin, raw drill 1.600 mm +0.000/-0.030 mm, barrel copper 38 to 50 um,
  annular ring after registration at least 0.10 mm (pad 2.10 mm), no paste, solder or mask residue in the holes.
  Coordinates of all {pf} holes are listed in {pftab}.
- {nvp} vias of {vpd} in the exposed pads of U3 and U4 must be plugged from the back side (IPC-4761 type III-a). If this is not available:
  filled and capped (type VII) for these vias only, after approval. Coordinates (KiCad, Y down from the upper left corner):
{vialiste}
- All other vias are at least 0.20 mm away from solder pads except: {ausnahmen}.

3  Electrical test and acceptance
- IPC-6012 class 2. Electrical test of every board against the supplied netlist {ipc} (IPC-D-356).
- NT1 to NT10 are intentional connections between two nets (net ties). Do not cut or "repair" them.
- Isolation test of the bare board with at least 100 V between BATT_FUSED_P, BATT_SENSED_P, LOGIC_GND and BATT_N.
- At least 0.40 mm between bare 42 V pads and foreign copper on the finished board (drawn: 0.50 mm).

4  To be supplied with the order
- At least one additional unpopulated board of the same lot as sample for press-fit trials.
- Report: thickness at the four corners and next to J1 to J6; all {pf} press-fit holes checked with a plug gauge (go 1.425 mm, no-go 1.525 mm);
  one microsection of a press-fit barrel with copper thickness; tin thickness.

Report any DFM finding before production. Do not change apertures, hole sizes or copper without approval.
"""

BEST_TEXT = """HomeMy PMU Rev A4 - assembly notes
===================================
Status: {status}
Board file SHA-256: {hash}

1  Scope
- Assemble all {n_werk} SMD parts in {bom} ({n_zeilen} lines), all on the top side. Placement: {cpl}.
- Do NOT assemble: {dnp}. The paste layer also has openings at {paste_leer}; this is intended (empty places and net ties).
- Through-hole parts and the press-fit terminals J1-J6 are fitted by the customer afterwards.
- Do not power the assembly.
- Board size for assembly: 280 x 260 mm. Confirm that the line takes it, and agree on rails and separation with the board manufacturer.

2  Placement and orientation
- Units mm, origin and axes as in the Gerber files (Y negative). Rotation counter-clockwise seen from the top, 0 to 360 degrees, zero position of
  the KiCad 10 libraries. Use correction angles per part number, not per package (in particular U15, U16, U21).
- {dreh} lists rotation and position of pin 1 for all {n_dreh} parts whose orientation matters. Check every one of them.
- D1, D2, D501, D502 (PTVS1-043C-H) are electrically symmetrical, but turned by 180 degrees they short the battery or the system bus.
  Pin 1 is the narrow pad, marked with a dot and "1" on the board.
- RSH1, RSH2: narrow sense pads towards the top edge, marking readable from the top edge downwards.
- Send photos of the first board and a confirmation of the tape orientation for D1, D2, D501, D502, D503, D504, D509, J16, J17, J24, Q40, RSH1, RSH2 and Q1-Q10
  before the remaining boards are built.

3  Solder paste
- Paste release ratio (area ratio) of every window: at least 0.66 with laser-cut or 0.57 with electroformed nickel stencils.
  Step stencil: 0.15 mm for Q1-Q10, Q40, D1, D2, D501, D502, RSH1, RSH2; 0.10 mm at U1; 0.125 mm at U2, U3, U4, U11 and the VSSOP-8 parts.
- Windows in the paste layer are split on purpose (Q1-Q10, Q40, U1, U3, U4, U10, U30, D1, D2, D501, D502). Do not merge them.

4  Process
- Lead-free, for example SAC305. Rosin-based flux with at most 0.1 % halogen that is approved for cleaning; no "no-clean", no water-soluble flux.
- Profile measured with thermocouples at one MOSFET and at U1. ESP32 module U10: 250 C maximum, one reflow pass only.
- Moisture sensitive: U10 and ICs according to their MSL; the TVS diodes D60, D61 and the ESD diodes are MSL 3 or as marked on the reel.
- Clean and dry after SMD soldering and supply a cleanliness record. No ultrasonic cleaning (crystal inside U10).
- If another flux is used, leave out TH20 and TH21; they are then soldered by hand after cleaning.

5  Inspection
- IPC-A-610 class 2. Optical inspection of all joints, values and orientations; list of the reels used (part number and lot) with the delivery.
- X-ray of Q1-Q10, Q40, U1, U3, U4, U10 and U30. Voids in the thermal pads at most 25 % in total.
- First article: measure R26, R31, C5, C12 and R300 to R332 before mounting or out of circuit.
- Top markings to compare: {marken}.
- Joints of D411 to D414 cannot be tested electrically on the board: inspect them under magnification.

6  Parts
- Exact manufacturer part numbers. Column "Approved alternative" lists the only substitutes that need no question. Packaging variants (reel, tape, tube) are free.
- Parts of the same name from other manufacturers are not accepted, in particular for U30 (TPS7A4001), U61, U62, U64 (SN74LVC1G17), U3, U4 (TPS26631), D60 and D61 (SMCJ43A).
"""


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def stop(m):
    print('ABBRUCH:', m)
    sys.stdout.flush()
    os._exit(1)


def cli(*a):
    r = subprocess.run(['kicad-cli', *a], capture_output=True, text=True, timeout=900)
    if r.returncode:
        stop(f'kicad-cli {" ".join(a[:4])}: {r.returncode} {r.stderr[-300:]}')


def mm(v):
    return v / 1e6


def nr(ref):
    return re.match(r'[A-Za-z]+', ref).group(0), int(re.sub(r'\D', '', ref) or 0)


def hersteller(mpn, url):
    for v, h in VORSILBE:
        if mpn.startswith(v):
            return h
    for k, h in HERSTELLER.items():
        if k in url:
            return h
    return ''


def bohrungen(datei):
    werkzeug, zahl, akt = {}, collections.Counter(), None
    for z in open(datei, encoding='utf-8', errors='replace'):
        z = z.strip()
        if m := re.fullmatch(r'T(\d+)C([\d.]+)', z):
            werkzeug[m[1]] = round(float(m[2]), 3)
        elif m := re.fullmatch(r'T(\d+)', z):
            akt = m[1]
        elif re.fullmatch(r'X-?[\d.]+Y-?[\d.]+', z):
            zahl[werkzeug[akt]] += 1
        elif not (z.startswith((';', '%', 'M', 'G', 'FMAT')) or z in ('METRIC', '')):
            stop(f'unbekannte Zeile in {os.path.basename(datei)}: {z}')
    return zahl


def main():
    paket = '--paket' in sys.argv
    rs = json.load(open(os.path.join(A4, 'release-status.json'), encoding='utf-8'))
    h = sha(os.path.join(KICAD, PCB))
    lc = rs.get('last_check', {})
    if lc.get('pcb_sha256') != h or any(lc.get(k, 1) for k in ('erc', 'drc', 'drc_stored_fill', 'unconnected', 'schematic_parity')):
        stop('last_check in release-status.json gehört nicht zu dieser Platine oder hat Meldungen')
    frei = bool(rs.get('fabrication_release')) and bool(rs.get('assembly_release'))
    status = 'RELEASED FOR ORDER' if frei else 'CANDIDATE - NOT RELEASED FOR ORDER'
    for d in (ROH, UNT):
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
    ipc = f'{NAME}_netlist_IPC-D-356.ipc'
    with tempfile.TemporaryDirectory() as t:
        k = os.path.join(t, 'kicad')
        shutil.copytree(KICAD, k)
        p = os.path.join(k, PCB)
        os.makedirs(os.path.join(ROH, 'gerbers'))
        os.makedirs(os.path.join(ROH, 'drill'))
        cli('pcb', 'export', 'gerbers', '-o', os.path.join(ROH, 'gerbers') + os.sep, '-l', LAGEN, p)
        cli('pcb', 'export', 'drill', '-o', os.path.join(ROH, 'drill') + os.sep, '--format', 'excellon', '--drill-origin', 'absolute', '-u', 'mm',
            '--excellon-separate-th', '--generate-report', '--report-path', os.path.join(ROH, 'drill', 'ENTWURF_bohrbericht.txt'), p)
        cli('pcb', 'export', 'ipcd356', '-o', os.path.join(ROH, ipc), p)
        cli('pcb', 'export', 'pos', '-o', os.path.join(ROH, 'ENTWURF_SMD_positionen.csv'), '--format', 'csv', '--units', 'mm', '--side', 'both', '--smd-only', '--exclude-dnp', p)

    b = pcbnew.LoadBoard(os.path.join(KICAD, PCB))
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    # --- Bohrungen und Vias
    vias, verschlossen, pth, npth, pf = collections.Counter(), [], collections.Counter(), collections.Counter(), []
    pastenpads = [(r, q, q.GetBoundingBox(), q.GetEffectivePolygon(pcbnew.F_Cu, pcbnew.ERROR_INSIDE)) for r, f in fps.items() for q in f.Pads() if q.GetNumber() and q.IsOnLayer(pcbnew.F_Cu) and q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD
                  and not r.startswith(('TP', 'FID', 'NT'))]
    nah = []
    for v in (t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA'):
        d = round(mm(v.GetDrill()), 3)
        vias[d] += 1
        zu = v.GetBackPluggingMode() == pcbnew.PLUGGING_MODE_PLUGGED
        if zu:
            verschlossen.append((mm(v.GetPosition().x), mm(v.GetPosition().y), d, v.GetNetname()))
        x, y = v.GetPosition().x, v.GetPosition().y
        for r, q, k, form in pastenpads:
            if not (k.GetX() - 1e6 < x < k.GetRight() + 1e6 and k.GetY() - 1e6 < y < k.GetBottom() + 1e6):
                continue
            e = (0.0 if form.Contains(v.GetPosition()) else math.sqrt(form.SquaredDistance(v.GetPosition(), False)) / 1e6) - mm(v.GetWidth(pcbnew.F_Cu)) / 2
            if e < 0.198:
                if e < 0.10 and not zu:
                    stop(f'Via bei ({mm(v.GetPosition().x):.2f}, {mm(v.GetPosition().y):.2f}) ragt an Lötfläche {r}.{q.GetNumber()} heran ({e:.2f} mm) und ist nicht verschlossen')
                if not zu:
                    nah.append(f'{r} pin {q.GetNumber()} {e:.2f} mm')
    pth.update(vias)
    for r, f in fps.items():
        for q in f.Pads():
            if q.GetDrillSize().x > 0:
                d = round(mm(q.GetDrillSize().x), 3)
                (npth if q.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else pth)[d] += 1
                if r in KLEMMEN:
                    pf.append((r, q.GetNumber(), mm(q.GetPosition().x), mm(q.GetPosition().y), d))
    dr = {f: bohrungen(os.path.join(ROH, 'drill', f)) for f in os.listdir(os.path.join(ROH, 'drill')) if f.endswith('.drl')}
    dp, dn = next(v for k, v in dr.items() if 'NPTH' not in k), next(v for k, v in dr.items() if 'NPTH' in k)
    if dict(dp) != dict(pth) or dict(dn) != dict(npth):
        stop(f'Bohrdateien weichen ab: {dict(dp)} gegen {dict(pth)}, {dict(dn)} gegen {dict(npth)}')
    if len(pf) != 48 or {p[4] for p in pf} != {1.475}:
        stop(f'Einpresslöcher: {len(pf)} mit {set(p[4] for p in pf)}')
    # --- Gerber-Köpfe und Jobdatei
    ger = sorted(f for f in os.listdir(os.path.join(ROH, 'gerbers')) if not f.endswith('.gbrjob'))
    if len(ger) != 11:
        stop(f'{len(ger)} Gerber-Lagen statt 11')
    for f in ger:
        kopf = open(os.path.join(ROH, 'gerbers', f), encoding='utf-8', errors='replace').read(3000)
        if '%TF.FileFunction,' not in kopf or '%MOMM*%' not in kopf:
            stop(f'Gerber-Kopf unvollständig: {f}')
    job = json.load(open(os.path.join(ROH, 'gerbers', next(f for f in os.listdir(os.path.join(ROH, 'gerbers')) if f.endswith('.gbrjob'))), encoding='utf-8'))
    spez = job['GeneralSpecs']
    if spez.get('LayerNumber') != 4 or 'tin' not in str(spez.get('Finish', '')).lower():
        stop(f"Jobdatei: {spez.get('LayerNumber')} Lagen, Oberfläche {spez.get('Finish')}")
    # --- Stückliste
    zeilen = collections.OrderedDict()
    for r in sorted(fps, key=nr):
        f = fps[r]
        a = f.GetAttributes()
        if a & pcbnew.FP_EXCLUDE_FROM_BOM:
            continue
        fld = {x.GetName(): x.GetText() for x in f.GetFields()}
        art = 'nicht bestückt' if f.IsDNP() else 'einpressen' if r in KLEMMEN else 'Werk (SMD)' if a & pcbnew.FP_SMD else 'von Hand (bedrahtet)'
        zeilen.setdefault((fld.get('MPN', ''), str(f.GetFPID().GetLibItemName()), art), []).append((r, f.GetValue(), fld.get('Datasheet', '')))
    kopf = ['referenzen', 'stueck', 'hersteller', 'teilenummer', 'freigegebener_ersatz', 'wert', 'bauform', 'bestueckung', 'aufdruck']
    liste = []
    for (mpn, bf, art), x in zeilen.items():
        werte = list(dict.fromkeys(w for _, w, _ in x))
        liste.append([' '.join(r for r, _, _ in x), len(x), hersteller(mpn, x[0][2]), mpn, ERSATZ.get(mpn, ''), ' / '.join(werte[:3]) + (' …' if len(werte) > 3 else ''), bf, art, AUFDRUCK.get(mpn, '')])
    with open(os.path.join(MAN, 'A4_STUECKLISTE_PLATINE.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(kopf)
        w.writerows(liste)
    werk = [z for z in liste if z[7] == 'Werk (SMD)']
    werk_refs = [r for z in werk for r in z[0].split()]
    if any(not z[3] or not z[2] for z in werk):
        stop('Zeile ohne Teilenummer oder Hersteller: ' + ', '.join(z[0] for z in werk if not z[3] or not z[2])[:300])
    n = {k: f'{NAME}_{v}' for k, v in dict(bom='BOM_factory.csv', cpl='placement_factory.csv', dreh='orientation_pin1.csv', hand='parts_customer.csv', fab='PCB_fabrication_notes.txt',
                                            ass='assembly_notes.txt', pf='pressfit_holes.csv').items()}

    def schreibe(name, kopf_, z):
        with open(os.path.join(UNT, name), 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(kopf_)
            w.writerows(z)
    schreibe(n['bom'], ['Item', 'Designator', 'Qty', 'Manufacturer', 'Mfg Part Number', 'Approved alternative', 'Value', 'Package', 'Top marking'],
             [[i, z[0].replace(' ', ','), z[1], z[2], z[3], z[4], z[5], z[6], z[8]] for i, z in enumerate(werk, 1)])
    pos = [p for p in csv.DictReader(open(os.path.join(ROH, 'ENTWURF_SMD_positionen.csv'), encoding='utf-8')) if p['Ref'] in set(werk_refs)]
    if sorted(p['Ref'] for p in pos) != sorted(werk_refs) or any(p['Side'] != 'top' for p in pos):
        stop('Positionsdatei und Stückliste nennen nicht dieselben Bauteile der Oberseite')
    schreibe(n['cpl'], ['Designator', 'Mid X (mm)', 'Mid Y (mm)', 'Rotation', 'Layer', 'Mid X from lower left (mm)', 'Mid Y from lower left (mm)', 'Mfg Part Number', 'Package'],
             [[p['Ref'], p['PosX'], p['PosY'], f"{float(p['Rot']) % 360:.1f}", 'Top', p['PosX'], f"{260 + float(p['PosY']):.4f}",
               next(z[3] for z in werk if p['Ref'] in z[0].split()), p['Package']] for p in sorted(pos, key=lambda p: nr(p['Ref']))])
    dreh = []
    for r in sorted(werk_refs, key=nr):
        f = fps[r]
        q = [q for q in f.Pads() if q.GetNumber() in ('1', 'A1')]
        zahl = len({q.GetNumber() for q in f.Pads() if q.GetNumber()})
        if (r[0] in 'RC' and not r.startswith('RSH') and zahl <= 2) or r.startswith('TH') or not q:
            continue
        c, x = f.GetBoundingBox(False).GetCenter(), q[0].GetPosition()
        dx, dy = mm(x.x - c.x), mm(x.y - c.y)
        wo = ('top' if dy < -0.25 else 'bottom' if dy > 0.25 else '') + (' ' if abs(dx) > 0.25 and abs(dy) > 0.25 else '') + ('left' if dx < -0.25 else 'right' if dx > 0.25 else '')
        dreh.append([r, next(z[3] for z in werk if r in z[0].split()), f'{f.GetOrientationDegrees() % 360:.0f}', wo, f'{mm(x.x):.2f}', f'{mm(x.y):.2f}'])
    schreibe(n['dreh'], ['Designator', 'Mfg Part Number', 'Rotation (deg, CCW, KiCad)', 'Pin 1 seen from part centre (board as in top view)', 'Pin 1 X (mm)', 'Pin 1 Y (mm, down)'], dreh)
    schreibe(n['hand'], ['referenzen', 'stueck', 'hersteller', 'teilenummer', 'wert', 'bauform', 'wer'], [[z[0], z[1], z[2], z[3], z[5], z[6], z[7]] for z in liste if z[7] != 'Werk (SMD)'])
    schreibe(n['pf'], ['Terminal', 'Pin', 'X (mm)', 'Y (mm, down)', 'Gerber Y (mm)', 'Finished diameter (mm)'], [[r, p_, f'{x:.3f}', f'{y:.3f}', f'{-y:.3f}', d] for r, p_, x, y, d in sorted(pf, key=lambda p: (nr(p[0]), int(p[1])))])
    dnp = sorted((r for z in liste if z[7] == 'nicht bestückt' for r in z[0].split()), key=nr)
    leer = sorted({r for r, f in fps.items() if (f.IsDNP() or r.startswith('NT')) and any(q.IsOnLayer(pcbnew.F_Paste) for q in f.Pads())}, key=nr)
    bb = b.GetBoardEdgesBoundingBox()
    strich = max(d.GetWidth() for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts)
    via_d = sorted(vias)
    lochliste = '\n'.join(f'  {d:.3f} mm: {pth[d]:5d} plated' + (f' ({vias[d]} vias)' if d in vias else '') + (' = press-fit J1-J6' if d == 1.475 else '') for d in sorted(pth)) + \
        '\n' + '\n'.join(f'  {d:.3f} mm: {npth[d]:5d} non-plated ' + ('(mounting holes H1-H10)' if d > 3 else '(screw holes of J20 and J22)') for d in sorted(npth))
    vp = sorted(verschlossen)
    text = PCB_TEXT.format(status=status, hash=h, bx=f'{mm(bb.GetWidth() - strich):.0f}', by=f'{mm(bb.GetHeight() - strich):.0f}', pf=len(pf), dmin=min(list(pth) + list(npth)), npth_n=sum(npth.values()),
                           pth_n=sum(pth.values()), lochliste=lochliste, viadurch=' and '.join(f'{d:.2f} mm' for d in via_d), pftab=n['pf'], nvp=len(vp), vpd=' and '.join(sorted({f'{v[2]:.2f} mm' for v in vp})),
                           vialiste='\n'.join('  ' + ', '.join(f'({x:.2f} | {y:.2f}) {d:.2f}' for x, y, d, _ in vp[i:i + 4]) for i in range(0, len(vp), 4)), ausnahmen='; '.join(sorted(set(nah))) or 'none', ipc=ipc)
    open(os.path.join(UNT, n['fab']), 'w', encoding='utf-8').write(text)
    marken = ', '.join(f"{' '.join(z[0].split()[:1]) + (' ff.' if z[1] > 1 else '')} \"{z[8]}\"" for z in werk if z[8])
    open(os.path.join(UNT, n['ass']), 'w', encoding='utf-8').write(BEST_TEXT.format(
        status=status, hash=h, n_werk=len(werk_refs), bom=n['bom'], n_zeilen=len(werk), cpl=n['cpl'], dnp=', '.join(dnp), paste_leer=', '.join(leer), dreh=n['dreh'], n_dreh=len(dreh), marken=marken))
    # --- keine absoluten Pfade, Manifest
    dateien = {}
    for d in (ROH, UNT):
        for wz, _, fs in os.walk(d):
            for f in sorted(fs):
                p = os.path.join(wz, f)
                if re.search(r'/(tmp|home|root|Users)/', open(p, encoding='utf-8', errors='replace').read()):
                    stop(f'absoluter Pfad in {f}')
                dateien[os.path.relpath(p, MAN)] = sha(p)
    man = {'status': 'FREIGEGEBEN' if frei else 'ENTWURF / NICHT FREIGEGEBEN – NICHT BESTELLBAR', 'orderable': frei, 'fabrication_release': bool(rs.get('fabrication_release')),
           'assembly_release': bool(rs.get('assembly_release')), 'pcb_sha256': h, 'kicad_version': pcbnew.Version(), 'letzte_pruefung': lc.get('report'),
           'platine_mm': [round(mm(bb.GetWidth() - strich), 3), round(mm(bb.GetHeight() - strich), 3)], 'lagen': 4, 'dicke_mm': 'mindestens 1,60, höchstens 1,86', 'oberflaeche': spez.get('Finish'),
           'bohrungen_metallisiert': dict(sorted(pth.items())), 'davon_vias': dict(sorted(vias.items())), 'bohrungen_nicht_metallisiert': dict(sorted(npth.items())), 'einpressloecher': len(pf),
           'vias_von_hinten_verschlossen': [{'x_mm': round(x, 3), 'y_mm': round(y, 3), 'bohrung_mm': d, 'netz': m} for x, y, d, m in vp], 'vias_naeher_als_0_20_mm': sorted(set(nah)),
           'werksbestueckung': {'bauteile': len(werk_refs), 'zeilen': len(werk)}, 'nicht_bestueckt': dnp, 'dateien': dateien}
    json.dump(man, open(os.path.join(ROH, 'ENTWURF_MANIFEST.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if paket:
        ziel = os.path.join(MAN, f'{NAME}_Paket.zip')
        with zipfile.ZipFile(ziel, 'w', zipfile.ZIP_DEFLATED) as z:
            for f in sorted(dateien):
                if not f.endswith(('ENTWURF_bohrbericht.txt', 'ENTWURF_SMD_positionen.csv')):
                    zi = zipfile.ZipInfo(os.path.basename(f), ZEIT)
                    zi.compress_type, zi.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
                    z.writestr(zi, open(os.path.join(MAN, f), 'rb').read())
        print('Paket:', os.path.relpath(ziel, A4), sha(ziel)[:16])
    print(man['status'])
    print('Bohrungen', dict(sorted(pth.items())), dict(npth), '| verschlossen', len(vp), '| nahe Vias', sorted(set(nah)))
    print(f'Werk {len(werk_refs)} Teile in {len(werk)} Zeilen, Drehlagen {len(dreh)}, nicht bestückt {dnp}, Paste ohne Teil {leer}')
    sys.stdout.flush()
    os._exit(0)


if __name__ == '__main__':
    main()
