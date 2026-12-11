#!/usr/bin/env python3
"""Stückliste der A3-Leiterplatte in Bestückgruppen teilen und die Bauteilkosten je Gruppe grob schätzen.

Aufruf:  /usr/bin/python3 a3_bauteilkosten.py   (braucht pcbnew; schreibt ../daten/a3_bauteile_aufteilung.csv)

Gruppen:
  V1      häufige, billige SMD-Kleinteile: Chipwiderstände, Keramikkondensatoren, NTC, kleine Dioden, SOT-23-Transistoren
  V2      kleine SMD-ICs und die SMB/SMC-Schutzdioden (teils feines Raster oder ohne Beinchen)
  SELBST  teure oder große SMD-Teile: Leistungs-MOSFETs, Shunts, Eingangs-TVS, ESP32-Modul, SMD-Stecker
  THT     bedrahtete Teile zum Handlöten
  PRESS   Einpressklemmen (werden eingepresst, nicht gelötet)
Preise: SCHÄTZWERTE in US-Dollar für Kleinmengen bei Katalogdistributoren. Quelle „Suche“ = Suchergebnis vom
2026-12-06, „DigiKey 2026-12-07“ = dort abgerufener Einzelpreis (umgerechnet mit 1,12 $/€), sonst Erfahrungswert.
Genauigkeit etwa ±30 %. Kein Angebot.
"""
import collections
import csv
import os
import re

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, '..', '..', '..', 'rev-a3-layout-280x260', 'kicad', 'HomeMy_PMU_RevA.kicad_pcb')
OUT = os.path.join(HERE, '..', 'daten', 'a3_bauteile_aufteilung.csv')

EINZEL = {
    'PSMN1R0-100ASFJ': (8.5, 'Suche'), 'PSMN1R4-100ASEJ': (8.5, 'Suche (ASE-Variante etwa gleich teuer)'),
    'IPT015N10N5ATMA1': (5.5, 'Erfahrung'), 'PTVS1-043C-H': (4.5, 'Suche'), 'SMCJ43A': (0.5, 'Erfahrung'),
    '7461103': (6.0, 'Suche'), '1776508': (1.5, 'Erfahrung'), '1776511': (2.0, 'Erfahrung'),
    'BM04B-GHS-TBT(LF)(SN)': (0.7, 'Erfahrung'), 'BM03B-GHS-TBT(LF)(SN)': (0.6, 'Erfahrung'),
    'B32524R0336K000': (11.6, 'DigiKey 2026-12-07'), 'B32522C0106J000': (4.1, 'DigiKey 2026-12-07'),
    'EKYC101ELL471MK35S': (2.0, 'Erfahrung'), 'EEU-FR1A102': (0.7, 'Erfahrung'),
    'CSS4J-4026R-L500F': (1.5, 'Suche'), 'ESP32-S3-WROOM-1-N8': (3.5, 'Erfahrung'),
    'LM74930QRGERQ1': (4.0, 'Erfahrung'), 'TPS48110AQDGXRQ1': (3.5, 'Erfahrung'), 'TPS26631RGER': (4.0, 'Erfahrung'),
    'INA228AIDGSR': (6.0, 'Erfahrung'), 'LT3014BIS5#TRPBF': (4.5, 'Erfahrung'), 'LTC2954ITS8-1#TRPBF': (5.5, 'Erfahrung'),
    'LTC6993IS6-1#TRPBF': (4.0, 'Erfahrung'), 'REF5025IDR': (4.5, 'Erfahrung'), 'TPS7A4001DGNR': (3.5, 'Erfahrung'),
    'TCAN1042HGVDRQ1': (2.2, 'Erfahrung'), 'TMUX1511PWR': (1.2, 'Erfahrung'), 'TPS3431SDRBR': (2.2, 'Erfahrung'),
    'TPS3808G01DBVR': (1.6, 'Erfahrung'), 'TPS3839G33DBZR': (0.8, 'Erfahrung'), 'TPS3839K33DBZR': (0.8, 'Erfahrung'),
    'TPS22943DCKR': (0.6, 'Erfahrung'), 'LM339BIPWR': (0.4, 'Erfahrung'), 'UCC27511DBVR': (1.1, 'Erfahrung'),
    'VOS618A-3T': (0.7, 'Erfahrung'), 'TLV3011BIDBVR': (1.3, 'Erfahrung'), 'TLV1117LV33DCYR': (0.5, 'Erfahrung'),
    'ESD2CAN24DBZRQ1': (0.6, 'Erfahrung'), 'SN74AHCT1G125DBVR': (0.3, 'Erfahrung'), 'MBR10100-M3/4W': (0.8, 'Erfahrung'),
    'RC2010FK-074K99L': (0.2, 'Erfahrung'), 'RC2512FK-074K7L': (0.3, 'Erfahrung'), 'NCP18XH103F03RB': (0.2, 'Erfahrung'),
    'TPD1E10B06DYAR': (0.25, 'Erfahrung'), 'MBR140SFT1G': (0.3, 'Erfahrung'), 'PMEG10020ELRX': (0.4, 'Erfahrung'),
    'STPS3H100U': (0.5, 'Erfahrung'), 'BAT46WS-E3-08': (0.15, 'Erfahrung'), 'BAT54S,215': (0.1, 'Erfahrung'),
    'C2012X5R0J476M125AC': (0.6, 'Erfahrung'), 'C2012X5R1E156M125AC': (0.6, 'Erfahrung'),
    'C3225X7S2A475K200AB': (0.9, 'Erfahrung'), 'C1206C473J1GACTU': (0.6, 'Erfahrung'),
}
REGELN = [
    (r'^SN74LVC', 0.3), (r'^TSW-', 0.6), (r'^RT0805BRD', 0.45), (r'^TNPW', 0.7), (r'^RC\d{4}', 0.02),
    (r'^(C1210|C1206|C3216|C3225|GRM31|GRM32)', 0.4), (r'^(C0805|GRM|GCM)', 0.05), (r'^(1N4148|2N7002|BSS|BZT|MMBT)', 0.15),
]
FEIN = ('VQFN', 'QFN', 'VSSOP', 'MSOP', 'DRB', 'DGN', 'CCPAK', 'HSOF', 'DFN', 'ESP32', 'TSOT-23-8')


def klasse(ref, fp, art, dnp):
    r = re.sub(r'\d', '', ref)
    if dnp:
        return 'DNP'
    if art == 'THT':
        return 'PRESS' if 'Wurth' in fp else 'THT'
    if r in ('R', 'C', 'TH'):
        return 'V1'
    if r == 'D' and fp.startswith(('D_SOD', 'Nexperia_CFP3', 'SOT-23')):
        return 'V1'
    if r == 'Q' and fp == 'SOT-23':
        return 'V1'
    if (r == 'U' and ref != 'U10') or (r == 'D' and fp in ('D_SMB', 'D_SMC')):
        return 'V2'
    return 'SELBST'


def preis(mpn):
    if mpn in EINZEL:
        return EINZEL[mpn]
    for pat, p in REGELN:
        if re.search(pat, mpn):
            return p, 'Erfahrung (Regel)'
    raise SystemExit(f'kein Preis für {mpn}')


b = pcbnew.LoadBoard(PCB)
pos = collections.OrderedDict()
for f in sorted(b.GetFootprints(), key=lambda f: (re.sub(r'\d', '', f.GetReference()), int(re.sub(r'\D', '', f.GetReference()) or 0))):
    a = f.GetAttributes()
    if a & pcbnew.FP_BOARD_ONLY or a & pcbnew.FP_EXCLUDE_FROM_BOM:
        continue
    mpn = f.GetFieldText('MPN') if f.HasField('MPN') else ''
    fp = f.GetFPIDAsString().split(':')[1]
    art = 'SMD' if a & pcbnew.FP_SMD else 'THT'
    k = klasse(f.GetReference(), fp, art, f.IsDNP())
    e = pos.setdefault((k, mpn, fp), {'refs': [], 'pads': 0})
    e['refs'].append(f.GetReference())
    e['pads'] += sum(1 for p in f.Pads() if p.GetNumber())
zeilen, summen = [], collections.defaultdict(lambda: {'pos': 0, 'teile': 0, 'usd': 0.0, 'fein': 0, 'pads': 0})
je_mpn = collections.Counter()
for (k, mpn, fp), e in pos.items():
    if k in ('V1', 'V2'):
        je_mpn[mpn] += len(e['refs'])
for (k, mpn, fp), e in pos.items():
    n = len(e['refs'])
    p, q = (0.0, 'nicht bestückt') if k == 'DNP' else preis(mpn)
    haeufig = 'ja' if k in ('V1', 'V2') and je_mpn[mpn] >= 4 else ''
    zeilen.append([k, haeufig, n, mpn, fp, ' '.join(e['refs']), e['pads'], p, round(n * p, 2), q])
    s = summen[k]
    s['pos'] += 1; s['teile'] += n; s['usd'] += n * p; s['pads'] += e['pads']
    s['fein'] += n if any(x in fp for x in FEIN) else 0
    if haeufig:
        h = summen['V0 (Teilmenge: Teilenummern mit mindestens 4 Stück)']
        h['pos'] += 1; h['teile'] += n; h['usd'] += n * p; h['pads'] += e['pads']
        h['fein'] += n if any(x in fp for x in FEIN) else 0
with open(OUT, 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['gruppe', 'ab_4_stueck', 'stueck', 'teilenummer', 'footprint', 'referenzen', 'pads', 'preis_usd_geschaetzt', 'summe_usd', 'quelle'])
    w.writerows(zeilen)
for k, s in summen.items():
    print(f"{k:58} {s['pos']:4} Zeilen {s['teile']:4} Teile {s['pads']:5} Pads  fein/ohne Beinchen {s['fein']:3}  {s['usd']:8.2f} $")
print('Summe bestückte Teile:', sum(s['teile'] for k, s in summen.items() if k in ('V1', 'V2', 'SELBST', 'THT', 'PRESS')),
      ' Summe $:', round(sum(s['usd'] for k, s in summen.items() if k in ('V1', 'V2', 'SELBST', 'THT', 'PRESS')), 2))
