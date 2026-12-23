#!/usr/bin/env python3
"""Baut bericht/quellen.md aus den Quellenangaben der Endfassung und den Indexdateien der Datenblätter. Ändert nichts an den Befunden."""
import glob, json, os, re, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.dont_write_bytecode = True
A = Path(__file__).resolve().parent.parent
D = A / 'datenblaetter'
NAME = {'TI': 'Texas Instruments', 'Analog Devices (Linear)': 'Analog Devices', 'Analog Devices (Linear Technology)': 'Analog Devices', 'Linear Technology': 'Analog Devices', 'Würth': 'Würth Elektronik', 'Phoenix': 'Phoenix Contact',
        'KEMET (YAGEO)': 'KEMET', 'Yageo': 'YAGEO', 'TDK Electronics': 'TDK', 'MEAN WELL': 'Mean Well', 'Vishay Dale': 'Vishay', 'Vishay BCcomponents': 'Vishay', 'RobStride Dynamics': 'RobStride', 'STMicroelectronics': 'STMicroelectronics', 'ST': 'STMicroelectronics',
        'Nippon Chemi-Con': 'Nippon Chemi-Con', 'Chemi-Con': 'Nippon Chemi-Con', 'United Chemi-Con': 'Nippon Chemi-Con'}
ENDUNG = re.compile(r'\.(md|c|h|py|yaml|yml|json|csv|txt|kicad_pcb|kicad_sch|kicad_pro|js|html|service|rules|cpp|toml|gbr|gbrjob|net|sh)\b')
PROJEKT = re.compile(r'^(ENTSCHEIDUNGEN|requirements|Platinendatei|Netzliste|Stückliste|Bestelltext|PRUEF|Prüfkonzept|Prüfstand|Gerber|Schaltplan|eigene|Eigene|Rechnung|Simulation)')


def teile(q):
    t = [x.strip() for x in q.split(',')]
    return t


def seiten_ab(t):
    for i, x in enumerate(t):
        if re.match(r'^(S\.|PDF-S|gedruckte S|Kennwerte|Kennlinie|Maßbild|Bestelltabelle|DC-Bias|Minimum Character|Lochabstand|Oberflächen|„|0x200A|Parametertabelle|Adhesives|Isolationswiderstand|Seite|Tab|Tabelle|Bild|Abschnitt|Abb|Fig|Table|Kap|Z\.|Zeile|§|Punkt|Nr\.|Errata|Pin|Blatt)', x):
            return i
    return len(t)


def main():
    B = [(b['thema'], q) for f in sorted(glob.glob(str(A / 'endfassung/E*.json'))) for b in json.load(open(f))['befunde'] for q in b.get('quellen', [])]
    ext, proj = defaultdict(lambda: [set(), []]), Counter()
    pth = defaultdict(set)
    for t, q in B:
        for q1 in re.split(r';\s+(?=[A-ZÄÖÜ])', q):
            z = teile(q1)
            if ENDUNG.search(z[0]) or PROJEKT.match(z[0]) or '/' in z[0]:
                n = re.sub(r'\s*\(.*', '', z[0]); n = os.path.basename(n.strip('`')) if ENDUNG.search(n) else n
                pth[n].add(t)
                continue
            i = seiten_ab(z)
            h = NAME.get(z[0], z[0])
            k = ', '.join(z[1:i]) if i > 1 else ''
            ext[(h, k)][0].add(t)
            ext[(h, k)][1].append(', '.join(z[i:]))
    return B, ext, pth



KANON = [  # Muster in der Quellenangabe -> (Hersteller, Schlüssel)
    (r'LM74930-Q1.*SFFS950|SFFS950', 'SFFS950'), (r'SNOM787', 'SNOM787'), (r'SNOSDF6', 'SNOSDF6'), (r'SLUUCW6', 'SLUUCW6'), (r'SLUSEE5', 'SLUSEE5'), (r'SLVSE94', 'SLVSE94'), (r'SFFS364', 'SFFS364'),
    (r'SLYS021|^INA228$', 'SLYS021'), (r'SLLSES9', 'SLLSES9'), (r'SBVS160', 'SBVS160'), (r'SBVS193|TPS3839', 'SBVS193'), (r'SNVSB66|^TPS3431$', 'SNVSB66'), (r'SBVS050', 'SBVS050'), (r'SBVS162', 'SBVS162'),
    (r'SBOS410|REF50', 'SBOS410'), (r'SLCS006|^LM339B$', 'SLCS006'), (r'SLUSAW9', 'SLUSAW9'), (r'SBOS300', 'SBOS300'), (r'SCDS390', 'SCDS390'), (r'SLVS832', 'SLVS832'), (r'SLLSEB1', 'SLLSEB1'), (r'SLVSFW5', 'SLVSFW5'),
    (r'SCES794', 'SCES794'), (r'SCES193', 'SCES193'), (r'SCES218', 'SCES218'), (r'SCES219', 'SCES219'), (r'SCES487', 'SCES487'), (r'SCES351', 'SCES351'), (r'SCLS378', 'SCLS378'), (r'SLVA673', 'SLVA673'), (r'SCBA004', 'SCBA004'),
    (r'SLUUCO3', 'SLUUCO3'), (r'SLUUCK8', 'SLUUCK8'), (r'SLVAFU3', 'SLVAFU3'), (r'SLUA271', 'SLUA271'), (r'SNOAA35', 'SNOAA35'), (r'SBOS825', 'SBOS825'), (r'SLVUBI8', 'SLVUBI8'), (r'SLYT862', 'SLYT862'),
    (r'LT3014B', 'LT3014B'), (r'LTC2954', 'LTC2954'), (r'LTC6993', 'LTC6993'), (r'CSS4J', 'CSS4J-4026'), (r'PTVS1.*10/26', 'PTVS1 REV. 10/26'), (r'PTVS1', 'PTVS1-xxxC-H'), (r'ACS71240', 'ACS71240-DS'),
    (r'Hardware Design Guidelines', 'ESP32-S3-HDG'), (r'Technical Reference Manual', 'ESP32-S3-TRM'), (r'ESP32-S3-WROOM', 'ESP32-S3-WROOM-1'), (r'ESP32-S3 (Series )?Datasheet', 'ESP32-S3 Series Datasheet'),
    (r'IPT015N10N5', 'IPT015N10N5'), (r'PSMN1R0-100ASE', 'PSMN1R0-100ASE'), (r'PSMN1R0-100ASF', 'PSMN1R0-100ASF'), (r'PSMN1R4-100ASE', 'PSMN1R4-100ASE'), (r'PMEG10020ELR', 'PMEG10020ELR'), (r'BAT54S', 'BAT54S'), (r'BSS84', 'BSS84'),
    (r'^BF1', 'BF1 58 V'), (r'MIDI 498|498 \(32', 'MIDI 498 32 V'), (r'MIDI 70 V|4998', 'MIDI 70 V'), (r'DDR-30L-5', 'Test Report DDR-30L-5'), (r'DDR-30-SPEC', 'DDR-30-SPEC'),
    (r'NCP18XH103F03RB|NTHCG83', 'NTHCG83'), (r'NCP18 series', 'JEWB01BR-2600G'), (r'GCM21BR72A104KA37', 'GCM21BR72A104KA37'), (r'C02E', 'C02E'), (r'^KYC|EKYC101ELL471MK35S$', 'KYC'), (r'Precautions and Guidelines', 'NCC Precautions'),
    (r'B32520|B32522', 'B32520'), (r'General technical information', 'Film Capacitors GTI'), (r'C2012X5R0J476M125AC', 'C2012X5R0J476M125AC'), (r'C3225X7S2A475K200AB', 'C3225X7S2A475K200AB'),
    (r'1776508|1777989', '1776508/1777989'), (r'RS00', 'RS00'), (r'RS02', 'RS02'), (r'RS03|RS04', 'RS03/RS04'), (r'ESS-RS Modbus|Modbus-Funktionshandbuch|Modbus Series Bus', 'ESS-RS Modbus'), (r'ESS(23|17)-RS (Hardware|und)', 'ESS-RS Hardware'),
    (r'SMCJ, 88394', '88394'), (r'^SMCJ', 'SMCJ Littelfuse'), (r'BAT46W', '86406'), (r'MBR10100', '89193'), (r'NTCLE100E3', '29049'), (r'^RH/NH', '30201'), (r'VOS618A', '83465'), (r'F-226', 'F-226'), (r'GH Connector', 'JST GH'),
    (r'^7461103', '7461103'), (r'REDCUBE Terminals', 'REDCUBE Application Note'), (r'36175', 'Akku 36175'), (r'^RC(-Serie|_L)', 'RC_L series'), (r'^RT series', 'RT series'), (r'^X7R 6', 'X7R V.29'), (r'MBR140SFT1', 'MBR140SFT1/D'),
    (r'^PCB Capabilities', 'PCB Capabilities'), (r'^(PCB )?Assembly', 'Assembly'), (r'STPS3H100', 'DS6597'), (r'BZT52C', 'DS18004'), (r'C1002_X7R', 'C1002_X7R'), (r'C1206C475K3RACTU', 'C1206C475K3RACTU'), (r'C1206C105K3RACTU', 'C1206C105K3RACTU')]
OHNE = {'SCES351Y': 'Texas Instruments', 'SCES487J': 'Texas Instruments', 'SCES794G': 'Texas Instruments', 'Test Report DDR-30L-5': 'Mean Well', 'MIDI 70 V': 'Littelfuse', 'Via Covering': 'PCBWay und JLCPCB', 'Akkushop24': 'Akkushop-24', 'akkushop-24.de': 'Akkushop-24', 'murata.com': 'Murata', 'ti.com': 'Texas Instruments', 'JLCPCB und PCBWay': 'PCBWay und JLCPCB'}
KEINE = re.compile(r'^(HomeMy_PMU|homemy_pmu_service|CSS4J_4026_Kelvin|Wurth_7461103|KiCad-Platinendatei)')

FEST = {'RS00': 'https://github.com/RobStride/Product_Information', 'RS02': 'https://github.com/RobStride/Product_Information', 'RS03/RS04': 'https://github.com/RobStride/Product_Information',
        'LTC2954': 'https://www.analog.com/media/en/technical-documentation/data-sheets/2954fb.pdf', 'LT3014B': 'https://www.analog.com/media/en/technical-documentation/data-sheets/3014bfb.pdf'}


def index():
    out = []
    for f in sorted(glob.glob(str(D / 'index_*.json'))):
        for x in json.load(open(f)):
            x['_i'] = Path(f).stem
            out.append(x)
    return out


def finde(key, h, idx):
    n = lambda s: re.sub(r'[^a-z0-9]', '', str(s or '').lower())
    k = n(key.split('/')[0].replace(' REV. 10/26', ''))
    besten = []
    for x in idx:
        feld = [x.get('dokument'), ' '.join(x.get('mpn') or []), x.get('datei')]
        if any(k and k in n(y) for y in feld):
            rang = (x.get('datei') is None, not str(x.get('herkunft', '')).startswith('hersteller'), x['_i'] != 'index_nutzer')
            besten.append((rang, id(x), x))
    return sorted(besten, key=lambda y: y[:2])[0][2] if besten else None


def urls():
    reg = Counter()
    for f in glob.glob(str(A / 'notizen/*.md')) + glob.glob(str(A / 'zusatz/*.json')) + glob.glob(str(A / 'ergebnisse/*.json')) + glob.glob(str(A / 'gegenpruefung/*.json')) + glob.glob(str(A / 'notizen/*/*.txt')):
        for u in re.findall(r'https?://[^\s"\'<>)\]|`]+', open(f, encoding='utf-8', errors='replace').read()):
            reg[u.rstrip('.,;:')] += 1
    return reg


def bauen():
    B, ext, pth = main()
    idx, reg = index(), urls()
    gruppen = {}
    for (h, k), (themen, stellen) in ext.items():
        if KEINE.match(h):
            pth[h] |= themen
            continue
        h = OHNE.get(h, h) if h in OHNE else h
        voll = k or next((o for o in ('SCES351Y', 'SCES487J', 'SCES794G', 'Test Report DDR-30L-5', 'MIDI 70 V') if ext.get((o, k)) and ext[(o, k)][0] is themen), '')
        c = next((key for pat, key in KANON if re.search(pat, k or '') or (not k and re.search(pat, voll))), None)
        g = gruppen.setdefault((h, c or k or h), {'texte': Counter(), 'themen': set(), 'stellen': Counter(), 'kanon': bool(c)})
        g['texte'][k] += len(themen); g['themen'] |= themen
        for s in stellen:
            g['stellen'][s] += 1
    zeilen = []
    for (h, c), g in gruppen.items():
        x = finde(c, h, idx) if g['kanon'] else None
        text = max(g['texte'], key=lambda s: (g['texte'][s], len(s) if len(s) < 80 else 0))
        text = re.sub(r'(\d), (\d{1,3})(?=[ \/,)-]|$)', r'\1,\2', text)
        fassung = adresse = herkunft = ''
        if x:
            fassung = '; '.join(dict.fromkeys(str(y) for y in (x.get('revision'), x.get('datum')) if y and not re.search(r'fehlt|keine Angabe|nicht im Text|^ohne|siehe', str(y))))
            adresse = x.get('offizieller_link') if str(x.get('herkunft', '')).startswith('hersteller') else (x.get('url') or x.get('offizieller_link'))
            herkunft = str(x.get('herkunft', ''))
        adresse = FEST.get(c) or adresse
        if not adresse:
            tok = [w.lower() for w in re.findall(r'[A-Za-z0-9-]{5,}', c + ' ' + text) if re.search(r'\d', w)]
            tr = [u for u in reg if any(w in u.lower().split('?')[0] for w in tok) and 'product-selector' not in u and '...' not in u and '…' not in u]
            adresse = max(tr, key=lambda u: (u.lower().endswith('.pdf'), reg[u])) if tr else ''
        zeilen.append((h, text, fassung, adresse, herkunft, len(g['themen']), c))
    return B, sorted(zeilen, key=lambda z: (z[0].lower(), z[1].lower())), pth, idx, reg


if __name__ == '__main__':
    B, zeilen, pth, idx, reg = bauen()
    zitiert = {z[6] for z in zeilen}
    HK = {'hersteller': 'Hersteller', 'distributor': 'Distributor', 'pruefpaket': 'Prüfpaket', 'fehlt': '–', '': ''}
    def hk(s):
        return 'Hersteller, vom Projektinhaber geladen' if 'Projektinhaber' in s else HK.get(s, s)
    z = ['# Quellen – Prüfung K, PMU Rev A3', '',
         'Die genaue Seite steht bei jedem Befund in [BEFUNDE.md](BEFUNDE.md) und je Bauteil in [daten/nachweis_bauteile.csv](daten/nachweis_bauteile.csv). Hier stehen die Unterlagen selbst. '
         'Die Dateien der Hersteller liegen wegen des Urheberrechts nicht im Repository. Abgerufen wurden sie, wenn nichts anderes angegeben ist, am 21. und 22. Dezember 2026.', '',
         '## Unterlagen von Herstellern, Fertigern und Normgebern (%d)' % len(zeilen), '',
         '| Herausgeber | Unterlage | Fassung | Herkunft | Befunde | Adresse |', '|---|---|---|---|---|---|']
    s = lambda t: str(t or '').replace('|', '/').replace('\n', ' ').strip()
    for h, text, fas, adr, her, n, c in zeilen:
        z.append('| %s | %s | %s | %s | %d | %s |' % (s(h), s(text) or s(c), s(fas), hk(her), n, '<%s>' % adr if adr else ''))
    z += ['', '## Projektunterlagen (%d)' % len(pth), '', 'Alle im Stand des Commits aus Abschnitt 1 des Berichts. Zeilennummern in den Befunden beziehen sich auf diesen Stand.', '', '| Datei oder Unterlage | in so vielen Befunden zitiert |', '|---|---|']
    for k, v in sorted(pth.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        z.append('| `%s` | %d |' % (k, len(v)) if ENDUNG.search(k) or '.' in k else '| %s | %d |' % (k, len(v)))
    n = lambda q: re.sub(r'[^a-z0-9]', '', str(q or '').lower())
    alle = ' '.join(n(x[1]) + n(x[6]) for x in zeilen)
    uebrig = {}
    for x in idx:
        if x.get('datei') and not any(n(k) and n(k) in alle for k in [x.get('dokument')] + (x.get('mpn') or [])):
            uebrig.setdefault((x.get('hersteller'), x.get('dokument')), x)
    z += ['', '## Weitere eingesehene Datenblätter ohne eigenen Befund (%d)' % len(uebrig), '', 'Aus ihnen stammen Angaben in der Bauteiltabelle; ein Befund stützt sich nicht auf sie.', '', '| Herausgeber | Unterlage | Fassung | Bauteile |', '|---|---|---|---|']
    for (h, d), x in sorted(uebrig.items(), key=lambda kv: (str(kv[0][0]).lower(), str(kv[0][1]))):
        z.append('| %s | %s | %s | %s |' % (s(h), s(d), s(' '.join(str(y) for y in (x.get('revision'), x.get('datum')) if y)), s(x.get('refs'))))
    ziel = A / 'bericht/quellen.md'
    ziel.write_text('\n'.join(z) + '\n', encoding='utf-8')
    print(len(B), 'Angaben |', len(zeilen), 'externe Unterlagen, davon', sum(bool(x[3]) for x in zeilen), 'mit Adresse |', len(pth), 'Projektunterlagen |', len(uebrig), 'weitere')
