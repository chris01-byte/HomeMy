#!/usr/bin/env python3
"""Bestellpaket-Kandidat für Leiterplatte und Werksbestückung aus dem geprüften Entwurfssatz.

Aufruf:  python3 a3_bestellpaket.py            (aus dem Ordner werkzeuge/)

Setzt keine Freigabe. Das Skript stellt nur zusammen, was ein Fertiger für ein Angebot oder eine Bestellung
braucht, und bindet es über SHA-256 an den Stand der Platine. Es bricht ab, wenn
- die Platinendatei nicht zum Entwurfssatz unter manufacturing/DRAFT_NOT_RELEASED/ passt,
- eine Datei des Entwurfssatzes nicht mehr zu ihrem Manifest passt,
- die letzte Prüfung in release-status.json nicht zu dieser Platine gehört oder Meldungen hat,
- die Gegenprüfung mit gerbv fehlt, eine andere Platine betrifft oder Abweichungen nennt.

Ausgabe: manufacturing/BESTELLPAKET_KANDIDAT/
"""
import csv
import hashlib
import json
import os
import sys
import zipfile

HIER = os.path.dirname(os.path.abspath(__file__))
A3 = os.path.normpath(os.path.join(HIER, '..'))
MAN = os.path.join(A3, 'manufacturing')
ENTWURF = os.path.join(MAN, 'DRAFT_NOT_RELEASED')
ZIEL = os.path.join(MAN, 'BESTELLPAKET_KANDIDAT')
PCB = os.path.join(A3, 'kicad', 'HomeMy_PMU_RevA.kicad_pcb')
GERBV_BERICHT = 'reports/2026-12-18-gerber-gegenpruefung-gerbv.json'
NAME = 'HomeMy_PMU_A3'
ZEIT = (2026, 12, 18, 0, 0, 0)          # fester Zeitstempel im Zip, damit die Prüfsumme wiederholbar ist


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def stop(msg):
    print('ABBRUCH:', msg)
    sys.exit(1)


FERTIGER = """HomeMy PMU Rev A3 - PCB fabrication notes
==========================================
Status: {status}

Board
- Size 280 x 260 mm (routing follows the centre line of the Edge.Cuts line), 4 layers, finished thickness 1.6 mm.
- Material FR-4 with Tg 125-135 C. This is the range in which the press-fit terminal manufacturer has qualified
  the press-in process. Do not substitute a higher-Tg laminate without written approval.
  Please name the laminate type, Tg/Td and CTI in your confirmation.
- Copper: outer layers 70 um (2 oz), inner layers 35 um (1 oz). These are FINISHED minimum thicknesses.
- Nominal build-up 70 + 150 + 35 + 1090 + 35 + 150 + 70 um = 1.60 mm; please send your actual stack-up
  with pressed thicknesses and tolerances before production.
- At least 25 um copper in the barrel of all plated holes and vias.
- Surface finish: ENIG.
- Minimum track width and spacing 0.20 mm / 0.20 mm. Smallest drill 0.2 mm (18 holes, in pads).
- Solder mask on both sides, vias covered (tented). Colours: no requirement.
- Layer order: F_Cu (.gtl), In1_Cu (.g1), In2_Cu (.g2), B_Cu (.gbl).
- B_Paste and B_Silkscreen are empty on purpose (no SMD parts and no legend on the back).

Holes
- 2306 plated and 10 non-plated holes, Excellon, metric, absolute coordinates, same origin as the Gerber files.
- 48 press-fit holes for terminals J1-J6 (Wuerth 7461103), a separate hole class. All three values apply together:
  finished diameter 1.475 mm +/-0.050 mm with chemical surface finish,
  raw drill 1.600 mm +0.000/-0.030 mm, copper in the barrel 25 to 60 um.
  The drill file gives the finished size (1.475 mm); do not change it. The general via/PTH tolerance must not
  be applied to these holes. Annular ring after registration at least 0.10 mm (pad diameter 2.10 mm).
  No solder, paste or mask residue in these holes.
- 10 mounting holes 3.2 mm, non-plated.
- Two vias must be plugged from the back side (IPC-4761 type III-a), because they sit in exposed pads:
  X 40.0 mm / Y 176.0 mm (drill 0.4 mm) and X 90.0 mm / Y 176.0 mm (drill 0.3 mm), KiCad coordinates,
  Y pointing down from the upper left board corner (Gerber Y = -176.0).

Please report any DFM finding before production. Do not change apertures, hole sizes or copper without approval.
"""

BESTUECKUNG = """HomeMy PMU Rev A3 - assembly notes
===================================
Status: {status}

Scope
- Assemble all {n_werk} SMD parts listed in {bom} ({n_zeilen} lines). All of them are on the top side.
- Placement data: {cpl}. Units mm, origin and axes as in the Gerber files (Y is negative),
  rotation as exported by KiCad 10. Please confirm polarity and pin 1 of all ICs, diodes, the MOSFETs
  Q1-Q10 and the polarised parts in your DFM preview before production.
- Do NOT assemble (left empty on purpose): {dnp}.
- Do NOT assemble the through-hole parts and the press-fit terminals J1-J6; they are fitted by the customer.

Solder paste
- Stencil thickness 0.15 mm.
- The paste layer contains split windows: six windows per MOSFET thermal pad (Q1-Q10) and four windows on U1.
  Do not merge them into one opening and do not add paste to pads that have none in the paste layer.

Parts
- Use the exact manufacturer part numbers. No substitutes without approval; this applies in particular to the
  0.1 % resistors, the MOSFETs, the shunts RSH1/RSH2, the protection diodes and all ICs.
- Moisture-sensitive parts (ESP32-S3 module U10, ICs) according to their MSL.
"""


def main():
    man = json.load(open(os.path.join(ENTWURF, 'ENTWURF_MANIFEST.json'), encoding='utf-8'))
    h = sha(PCB)
    if man['pcb_sha256'] != h:
        stop('Platinendatei passt nicht zum Entwurfssatz; erst a3_fertigungsdaten.py und die Prüfungen neu laufen lassen.')
    for rel, soll in man['dateien'].items():
        if sha(os.path.join(ENTWURF, rel)) != soll:
            stop(f'Datei des Entwurfssatzes verändert: {rel}')
    rs = json.load(open(os.path.join(A3, 'release-status.json'), encoding='utf-8'))
    lc = rs['last_check']
    if lc['pcb_sha256'] != h or any(lc[k] for k in ('erc', 'drc', 'drc_stored_fill', 'unconnected', 'schematic_parity')):
        stop('Letzte Prüfung in release-status.json gehört nicht zu dieser Platine oder hat Meldungen.')
    gb = json.load(open(os.path.join(A3, GERBV_BERICHT), encoding='utf-8'))
    if gb['pcb_sha256'] != h or not gb['ohne_abweichung']:
        stop('Gegenprüfung mit gerbv fehlt für diese Platine oder nennt Abweichungen.')
    frei = bool(rs.get('fabrication_release')) and bool(rs.get('assembly_release'))
    status = 'RELEASED FOR ORDER' if frei else 'CANDIDATE - NOT RELEASED FOR ORDER'
    os.makedirs(ZIEL, exist_ok=True)

    # --- Gerber und Bohrdaten als ein Zip (flach, feste Reihenfolge und Zeitstempel)
    quellen = sorted(r for r in man['dateien'] if r.startswith(('gerbers/', 'drill/')) and r.endswith(('.drl', '.gbrjob')) or
                     r.startswith('gerbers/') and '.g' in os.path.basename(r))
    quellen = [r for r in quellen if not r.endswith('.txt')]
    zname = f'{NAME}_Gerber_Bohrdaten.zip'
    with zipfile.ZipFile(os.path.join(ZIEL, zname), 'w', zipfile.ZIP_DEFLATED) as z:
        for rel in quellen:
            zi = zipfile.ZipInfo(os.path.basename(rel), ZEIT)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, open(os.path.join(ENTWURF, rel), 'rb').read())
    with zipfile.ZipFile(os.path.join(ZIEL, zname)) as z:
        for rel in quellen:
            if hashlib.sha256(z.read(os.path.basename(rel))).hexdigest() != man['dateien'][rel]:
                stop(f'Zip-Inhalt weicht ab: {rel}')

    # --- Stückliste und Positionen nur für die Werksbestückung
    if sha(os.path.join(MAN, 'A3_STUECKLISTE_PLATINE.csv')) != man['stueckliste_sha256']:
        stop('Stückliste passt nicht zum Entwurfssatz.')
    zeilen = list(csv.DictReader(open(os.path.join(MAN, 'A3_STUECKLISTE_PLATINE.csv'), encoding='utf-8')))
    werk = [z for z in zeilen if z['bestueckung'].startswith('Werk')]
    rest = [z for z in zeilen if not z['bestueckung'].startswith('Werk')]
    werk_refs = [r for z in werk for r in z['referenzen'].split()]
    if any(not z['teilenummer'].strip() for z in werk):
        stop('Zeile ohne Teilenummer in der Werksbestückung.')
    bom = f'{NAME}_BOM_Werksbestueckung.csv'
    with open(os.path.join(ZIEL, bom), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['Item', 'Designator', 'Qty', 'Mfg Part Number', 'Description / Value', 'Package / Footprint', 'Type'])
        for i, z in enumerate(werk, start=1):
            refs = z['referenzen'].split()
            if len(refs) != int(z['stueck']):
                stop(f"Stückzahl passt nicht: {z['referenzen']}")
            w.writerow([i, ','.join(refs), len(refs), z['teilenummer'], z['wert'], z['footprint'], 'SMD'])
    pos = list(csv.DictReader(open(os.path.join(ENTWURF, 'ENTWURF_SMD_positionen.csv'), encoding='utf-8')))
    pos_werk = [p for p in pos if p['Ref'] in set(werk_refs)]
    if sorted(p['Ref'] for p in pos_werk) != sorted(werk_refs):
        stop('Positionsdatei und Werksbestückung nennen nicht dieselben Bauteile.')
    if any(p['Side'] != 'top' for p in pos_werk):
        stop('SMD-Bauteil auf der Rückseite; die Hinweise gehen von einseitiger Bestückung aus.')
    cpl = f'{NAME}_Positionen_Werksbestueckung.csv'
    with open(os.path.join(ZIEL, cpl), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['Designator', 'Value', 'Package', 'Mid X (mm)', 'Mid Y (mm)', 'Rotation', 'Layer'])
        for p in pos_werk:
            w.writerow([p['Ref'], p['Val'], p['Package'], p['PosX'], p['PosY'], p['Rot'], 'Top'])
    hand = f'{NAME}_Teile_nicht_vom_Werk.csv'
    with open(os.path.join(ZIEL, hand), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['referenzen', 'stueck', 'teilenummer', 'wert', 'footprint', 'wer'])
        for z in rest:
            w.writerow([z['referenzen'], z['stueck'], z['teilenummer'], z['wert'], z['footprint'], z['bestueckung']])
    dnp = ', '.join(r for z in rest if z['bestueckung'] == 'nicht bestückt' for r in z['referenzen'].split())
    fn, bn = f'{NAME}_PCB_fabrication_notes_EN.txt', f'{NAME}_assembly_notes_EN.txt'
    open(os.path.join(ZIEL, fn), 'w', encoding='utf-8').write(FERTIGER.format(status=status))
    open(os.path.join(ZIEL, bn), 'w', encoding='utf-8').write(
        BESTUECKUNG.format(status=status, n_werk=len(werk_refs), n_zeilen=len(werk), bom=bom, cpl=cpl, dnp=dnp))

    dateien = {f: sha(os.path.join(ZIEL, f)) for f in (zname, bom, cpl, hand, fn, bn)}
    manifest = {
        'status': 'FREIGEGEBEN' if frei else 'KANDIDAT – NICHT FREIGEGEBEN, NICHT BESTELLEN',
        'freigabe_fertigung': bool(rs.get('fabrication_release')), 'freigabe_bestueckung': bool(rs.get('assembly_release')),
        'pcb_sha256': h, 'kicad_version': man['kicad_version'],
        'grundlage': {'entwurfssatz': 'manufacturing/DRAFT_NOT_RELEASED/ENTWURF_MANIFEST.json', 'letzte_pruefung': lc['report'],
                      'gegenpruefung_gerbv': GERBV_BERICHT, 'stromlaufplan_pruefbericht': 'stromlaufplan/pruefbericht.json'},
        'zip_inhalt': [os.path.basename(r) for r in quellen],
        'werksbestueckung': {'bauteile': len(werk_refs), 'zeilen': len(werk), 'seite': 'oben'},
        'nicht_vom_werk': {z['bestueckung']: sum(int(x['stueck']) for x in rest if x['bestueckung'] == z['bestueckung']) for z in rest},
        'dateien': dateien,
        'vor_einer_bestellung_offen': [
            'ausdrückliche Fertigungs- und Bestückungsfreigabe des Projektinhabers (release-status.json)',
            'Durchsicht durch den Fertiger (DFM) oder eine Fachperson; Polarität und Drehlage in der Vorschau des Bestückers bestätigen',
            'Lieferbarkeit der Teilenummern ist nicht geprüft',
            'Messungen an den Wandlern ohne Typenschild vor dem Anschließen (verification-plan.md)'],
    }
    with open(os.path.join(ZIEL, 'MANIFEST.json'), 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    print(f"{manifest['status']}: {len(quellen)} Dateien im Zip, {len(werk_refs)} Bauteile in {len(werk)} Zeilen für das Werk, "
          f"{len(pos_werk)} Positionen, nicht bestückt: {dnp}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
