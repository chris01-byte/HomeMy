#!/usr/bin/env python3
"""Setzt die abzuliefernde Fassung zusammen: bericht_bauen.py <zielordner>. Der Zielordner wird neu angelegt."""
import csv, glob, json, os, re, shutil, subprocess, sys
from collections import Counter
from pathlib import Path
sys.dont_write_bytecode = True
A = Path(__file__).resolve().parent.parent
P = A.parent / 'paket'
sys.path.insert(0, str(A / 'werkzeuge'))
import zusammenbau as zb

ziel = Path(sys.argv[1]).resolve()
assert 'zwischenstand' not in str(ziel)
if ziel.exists():
    shutil.rmtree(ziel)
ziel.mkdir(parents=True)
lade = zb.lade
S = A / 'stand'

# 1. Kopfdaten
paket = lade(S / 'aenderungspaket.json')
fragen = lade(S / 'fragen.json')['fragen']
abd = lade(S / 'abdeckung.json')
v = lade(S / 'verbrauch.json')
kopf = {'pruefung': {'weg': 'K', 'pruefer': 'KI-Agent (Anthropic), viele voneinander getrennte Läufe in einer Cloud-Umgebung; Modellbezeichnung im Gespräch mit dem Projektinhaber genannt', 'datum': '2026-12-23',
                     'pcb_sha256': '3082e9aa4ce4a93a652d83b3fbe6c230f83f38a0e68d489a1941943b575db952', 'commit': '32620f5e7dea3dd7962cda9395031ee8202908bc', 'gesamturteil': paket['urteil']['vorschlag'],
                     'werkzeuge': {'KiCad': '10.0.9', 'Python': '3.12.3 (numpy 1.26.4, scipy 1.11.4, shapely 2.0.3)', 'ngspice': '42', 'gerbv': '2.10.0', 'gcc': '13.3.0', 'pdftotext': '24.02.0', 'ESP-IDF': 'v5.5.7'},
                     'phase2_vor_abgabe_geoeffnet': False, 'bemerkung': 'Nichts gemessen. Unabhängigkeit und Grenzen: BERICHT.md Abschnitt 10 und LAUFPROTOKOLL.md.'},
        'abdeckung': abd, 'fragen': []}
verw = lambda x, nr: re.sub(r'\bTH\d{3}\b', lambda m: nr.get(m.group(0), m.group(0)), x)
zb.schreibe(S / 'angaben.json', json.dumps(kopf, ensure_ascii=False, indent=1))
zb.bauen(ziel)
nr = lade(S / 'kennungen.json')
d = lade(ziel / 'befunde.json')
d['fragen'] = [{'id': f['id'], 'bereich': f['bereich'], 'frage': verw(f['frage'], nr)} for f in fragen]
zb.schreibe(ziel / 'befunde.json', json.dumps(d, ensure_ascii=False, indent=1) + '\n')
bef = {b['id']: b for b in d['befunde']}

# 2. Tabellen
tab = (ziel / 'daten/tabellen.md').read_text(encoding='utf-8')
t4 = tab.split('<!-- Abschnitt 4 -->')[1].split('<!-- Abschnitt 6 -->')[0].strip().split('\n')
t6 = tab.split('<!-- Abschnitt 6 -->')[1].strip()
(ziel / 'daten/tabellen.md').unlink()
auswahl = [z for z in t4[2:] if z.split('|')[3].strip() in 'KHM']
n = Counter(b['schwere'] for b in d['befunde'])
tabelle4 = '\n'.join(t4[:2] + auswahl) + '\n\nDie %d Befunde der Stufe N und die %d Hinweise stehen in [BEFUNDE.md](BEFUNDE.md) und in [befunde.json](befunde.json).' % (n['N'], n['I'])
bericht_befunde = (ziel / 'BEFUNDE.md').read_text(encoding='utf-8')
h = re.search(r'\n## Hoch: .*?\n\n(.*?)(?=\n## )', bericht_befunde, re.S).group(1).strip()
THEMA = dict(re.findall(r'\| (B\d\d) \| ([^|]+?) \|', (P / 'hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/BERICHT_VORLAGE.md').read_text(encoding='utf-8')))
tabelle3 = '| Bereich | Thema | Status | Bemerkung |\n|---|---|---|---|\n' + '\n'.join('| %s | %s | %s | %s |' % (a['bereich'], THEMA[a['bereich']], a['status'], zb.zelle(verw(a.get('bemerkung', ''), nr))) for a in abd)
fp = [f for f in fragen if f['gruppe'] == 'projektinhaber']
tabelle9 = '| Kennung | Bereich | Frage | Antwort | Folge für die Prüfung |\n|---|---|---|---|---|\n' + '\n'.join('| %s | %s | %s | offen | %s |' % (f['id'], f['bereich'], zb.zelle(verw(f['frage'], nr)), zb.zelle(verw(f['folge'], nr))) for f in fp)

# 3. Texte
def text(quelle):
    return verw(Path(quelle).read_text(encoding='utf-8'), nr)
b = text(A / 'bericht/BERICHT_text.md')
for marke, inhalt in (('<!--TABELLE3-->', tabelle3), ('<!--TABELLE4-->', tabelle4), ('<!--BEFUNDE_H-->', h), ('<!--TABELLE9-->', tabelle9)):
    assert b.count(marke) == 1, marke
    b = b.replace(marke, inhalt)
zb.schreibe(ziel / 'BERICHT.md', b.rstrip() + '\n')
zb.schreibe(ziel / 'README.md', text(A / 'bericht/README_text.md').rstrip() + '\n')
liste = (ziel / 'MASSNAHMEN.md').read_text(encoding='utf-8')
liste = liste.replace('# Maßnahmen – was wann zu tun ist', '# Alle Befunde nach Zeitpunkt').replace('\n## ', '\n### ').replace('# Alle Befunde', '## Alle Befunde', 1)
pk = text(S / 'aenderungspaket.md')
pk = re.sub(r'^# .*', '# Maßnahmenliste – PMU Rev A3', pk, count=1)
zb.schreibe(ziel / 'MASSNAHMEN.md', pk.rstrip() + '\n\n' + liste.rstrip() + '\n')
zb.schreibe(ziel / 'PRUEFPUNKTE.md', '# Prüfpunkte – Prüfung K, PMU Rev A3\n\nAlle 132 Prüfpunkte des Prüfkonzepts. „befund“ steht schon bei einem einzigen Hinweis oder niedrigen Befund; die Schwere steht in [BEFUNDE.md](BEFUNDE.md).\n\n' + t6 + '\n')
GR = [('projektinhaber', 'Fragen an den Projektinhaber'), ('hersteller', 'Fragen an Hersteller und Lieferanten'), ('fertiger', 'Fragen an Fertiger und Bestücker')]
z = ['# Fragen – Prüfung K, PMU Rev A3', '', 'Hier stehen nur Tatsachen, die der Prüfung fehlen. Entscheidungen stehen in [MASSNAHMEN.md](MASSNAHMEN.md), Messungen und fertige Anfragetexte in [KLAERUNGSPLAN.md](KLAERUNGSPLAN.md). Bis zur Antwort gilt die genannte Annahme.', '']
for g, titel in GR:
    ff = [f for f in fragen if f['gruppe'] == g]
    z += ['## %s (%d)' % (titel, len(ff)), '', '| Kennung | Bereich | An | Frage | Bisherige Annahme | Was davon abhängt | Befunde | Antwort |', '|---|---|---|---|---|---|---|---|']
    z += ['| %s | %s | %s | %s | %s | %s | %s | |' % (f['id'], f['bereich'], zb.zelle(f.get('an', '')), zb.zelle(verw(f['frage'], nr)), zb.zelle(verw(f['annahme'], nr)), zb.zelle(verw(f['folge'], nr)), ', '.join(sorted(nr[t] for t in f['themen']))) for f in ff] + ['']
zb.schreibe(ziel / 'FRAGEN.md', '\n'.join(z).rstrip() + '\n')
for q, k in (('bericht/klaerungsplan.md', 'KLAERUNGSPLAN.md'), ('bericht/LAUFPROTOKOLL.md', 'LAUFPROTOKOLL.md'), ('bericht/quellen.md', 'quellen.md'), ('bericht/nachweise.md', 'nachweise/nachweise.md'), ('bericht/wirksamkeit.md', 'nachweise/wirksamkeit.md'),
             ('abhilfe/LA3.md', 'nachweise/leistungsteil.md'), ('stand/locked_matrix.md', 'nachweise/gesperrte_anforderungen.md'), ('bericht/schlusskontrolle.md', 'nachweise/schlusskontrolle.md'), ('stand/randbedingungen.md', 'nachweise/annahmen.md')):
    if (A / q).exists():
        zb.schreibe(ziel / k, text(A / q).rstrip() + '\n')
if (A / 'bericht/bilder').exists():
    shutil.copytree(A / 'bericht/bilder', ziel / 'nachweise/bilder')

# 4. Daten, Läufe, Rechnungen (absolute Pfade durch Kürzel ersetzt)
ERSATZ = [(str(P), 'P'), (str(A), 'A'), (str(A.parent.parent), 'SCRATCH'), ('~/.claude', '~/.claude'), ('REPO', 'REPO')]
def kopiere(q, k):
    t = Path(q).read_text(encoding='utf-8', errors='replace')
    for a, e in ERSATZ:
        t = t.replace(a, e)
    zb.schreibe(ziel / k, t)
for f in ('nachweis_bauteile.csv', 'randbedingungen.csv', 'kippwerte.csv'):
    kopiere(S / f, 'daten/' + f)
kopiere(S / 'locked_matrix.md', 'nachweise/gesperrte_anforderungen.md')
zb.schreibe(ziel / 'nachweise/gesperrte_anforderungen.md', verw((ziel / 'nachweise/gesperrte_anforderungen.md').read_text(encoding='utf-8'), nr))
for f in sorted((A / 'laeufe').glob('*')):
    if f.suffix in ('.json', '.log'):
        kopiere(f, 'nachweise/laeufe/' + f.name)
gen = set()
for f in glob.glob(str(A / 'endfassung/E*.json')):
    for x in lade(f)['befunde']:
        gen |= set(x.get('nachweisdateien') or [])
if (S / 'nachweise_dateien.json').exists():
    for x in lade(S / 'nachweise_dateien.json'):
        gen.add(x if x.startswith('rechnungen/') or '/' in x else 'rechnungen/' + x)
gen |= {'rechnungen/' + os.path.basename(f) for f in glob.glob(str(A / 'rechnungen/LA[123]_*')) if f.endswith(('.py', '.txt', '.md', '.csv', '.cir', '.c'))}
for f in list(ziel.rglob('*.md')) + list((ziel / 'daten').glob('*.csv')):
    for m in re.finditer(r'rechnungen/([A-Za-z0-9_./-]+\.(?:py|txt|csv|cir|c|md|json|sh))', f.read_text(encoding='utf-8')):
        if (A / 'rechnungen' / m.group(1)).is_file():
            gen.add('rechnungen/' + m.group(1))
aus = []
for x in sorted(gen):
    q = A / x
    if not q.is_file():
        aus.append((x, 'nicht vorhanden')); continue
    if q.stat().st_size > 250_000 or q.suffix not in ('.py', '.txt', '.csv', '.json', '.md', '.cir', '.lib', '.sh', '.c', '.jsonl'):
        aus.append((x, 'zu groß oder kein Text')); continue
    kopiere(q, x)
zb.schreibe(ziel / 'rechnungen/README.md', '# Rechnungen\n\nSkripte und Ausgaben, auf die sich Befunde und Nachweise stützen. `A/` steht für den Arbeitsordner der Prüfung, `P/` für das ausgepackte Prüfpaket. '
            'Die Skripte laufen mit Python 3.12, numpy, scipy und (wo genannt) ngspice 42 oder pcbnew 10.0.9. Alle übrigen Zwischenergebnisse stehen in der Versionsgeschichte dieses Ordners (Unterordner `zwischenstand`, Commit 8c9e255).\n'
            + ('\nNicht übernommen: ' + ', '.join('`%s` (%s)' % y for y in aus) + '\n' if aus else ''))

# 5. Kontrollen
fehler = []
for f in ziel.rglob('*.md'):
    t = f.read_text(encoding='utf-8')
    if f.parent.name != 'rechnungen':
        for m in re.finditer(r'(/tmp/claude|/root/|/home/user|scratchpad)', t):
            fehler.append('%s: absoluter Pfad %r' % (f.relative_to(ziel), t[max(0, m.start() - 30):m.end() + 30]))
        for m in re.finditer(r'\bTH\d{3}\b|<!--(TAB|BEF)', t):
            fehler.append('%s: Platzhalter %s' % (f.relative_to(ziel), m.group(0)))
        for m in re.finditer(r'(?i)\b(opus|sonnet|haiku|fable)\b|claude-[a-z]+-\d', t):
            fehler.append('%s: Modellbezeichnung %s' % (f.relative_to(ziel), m.group(0)))
        for m in re.finditer(r'\bK-(\d{3})\b', t):
            if m.group(0) not in bef:
                fehler.append('%s: unbekannter Befund %s' % (f.relative_to(ziel), m.group(0)))
        for m in re.finditer(r'\]\((?!https?:|#|mailto:)([^)#\s]+)', t):
            if not (f.parent / m.group(1)).exists():
                fehler.append('%s: Link ins Leere %s' % (f.relative_to(ziel), m.group(1)))
        K = re.compile(r'(?<![\w.\[`/])(?:[BFLSTUNVWXY]\d\d[a-cA-CX]{0,2}-\d\d|Z[PTUVW]\d+|NEU[12]|EF_\w+|W\d\d_\w+|LA[123])(?![\w.])')
        for m in K.finditer(t):
            fehler.append('%s: Arbeitskürzel %s in „%s“' % (f.relative_to(ziel), m.group(0), t[max(0, m.start() - 25):m.end() + 25].replace('\n', ' ')))
r = subprocess.run([sys.executable, str(P / 'hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge/befunde_pruefen.py'), 'pruefen', str(ziel / 'befunde.json')], capture_output=True, text=True)
print(r.stdout[-1500:], r.stderr[-500:], 'rc', r.returncode)
print('Hinweise', len(fehler)); [print(' -', x) for x in fehler[:60]]
g = sum(f.stat().st_size for f in ziel.rglob('*') if f.is_file())
print('%d Dateien, %.1f MB | Rechendateien %d, ausgelassen %d' % (sum(f.is_file() for f in ziel.rglob('*')), g / 1e6, len(gen) - len(aus), len(aus)))
sys.exit(1 if r.returncode or fehler else 0)
