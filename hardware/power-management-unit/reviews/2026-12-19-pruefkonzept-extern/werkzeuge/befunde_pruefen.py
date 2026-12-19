#!/usr/bin/env python3
"""Befunddateien der externen Prüfung PMU Rev A3 prüfen und zwei Berichte abgleichen.

Aufruf:
  python3 befunde_pruefen.py pruefen <befunde.json> [--pcb-hash <sha256>]
  python3 befunde_pruefen.py vergleich <befunde_M.json> <befunde_K.json> [--ausgabe <abgleich.md>]
  python3 befunde_pruefen.py --selbsttest

Grundlage sind ../befunde.schema.json (Format, Pflichtbereiche je Prüfweg) und ../PRUEFKONZEPT.md
(Kennungen der Prüfpunkte, Prüfmatrix). Nur Standardbibliothek.
Rückgabewert: 0 gültig, 1 Fehler gefunden, 2 Datei nicht lesbar oder Selbsttest fehlgeschlagen.
"""
import argparse
import copy
import json
import re
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
ORDNER = HIER.parent
SCHEMA_DATEI = ORDNER / 'befunde.schema.json'
KONZEPT_DATEI = ORDNER / 'PRUEFKONZEPT.md'
STATUS_DATEI = ORDNER.parent.parent / 'rev-a3-layout-280x260' / 'release-status.json'
BEREICHE = ['B%02d' % i for i in range(1, 21)]
SCHWERE_ORDNUNG = {'K': 0, 'H': 1, 'M': 2, 'N': 3, 'I': 4}


def lade_schema():
    return json.loads(SCHEMA_DATEI.read_text(encoding='utf-8'))


def lade_pruefpunkte(text=None):
    """Kennungen der Prüfpunkte je Bereich aus PRUEFKONZEPT.md (Zeilen '- **B04.3** ...')."""
    text = text if text is not None else KONZEPT_DATEI.read_text(encoding='utf-8')
    punkte = {}
    for m in re.finditer(r'^- \*\*(B\d\d)\.(\d+)\*\*', text, re.M):
        punkte.setdefault(m.group(1), []).append(int(m.group(2)))
    return {b: ['%s.%d' % (b, n) for n in nr] for b, nr in punkte.items()}


def lade_matrix(text=None):
    """Prüfmatrix aus PRUEFKONZEPT.md: Zeilen '| B01 | Thema | E | P |'."""
    text = text if text is not None else KONZEPT_DATEI.read_text(encoding='utf-8')
    m = {}
    for z in re.finditer(r'^\| (B\d\d) \| ([^|]+) \| ([PEO]) \| ([PEO]) \|$', text, re.M):
        m[z.group(1)] = {'titel': z.group(2).strip(), 'M': z.group(3), 'K': z.group(4)}
    return m


# --- kleine Teilmenge von JSON Schema (genau das, was befunde.schema.json benutzt) ---

def _typ_ok(wert, typ):
    return {
        'object': isinstance(wert, dict),
        'array': isinstance(wert, list),
        'string': isinstance(wert, str),
        'number': isinstance(wert, (int, float)) and not isinstance(wert, bool),
        'boolean': isinstance(wert, bool),
    }[typ]


def schema_pruefen(wert, schema, pfad, fehler):
    if 'const' in schema and wert != schema['const']:
        fehler.append('%s: erwartet %r' % (pfad, schema['const']))
        return
    if 'enum' in schema and wert not in schema['enum']:
        fehler.append('%s: %r nicht erlaubt (%s)' % (pfad, wert, ', '.join(map(str, schema['enum']))))
        return
    typ = schema.get('type')
    if typ and not _typ_ok(wert, typ):
        fehler.append('%s: Typ %s erwartet' % (pfad, typ))
        return
    if isinstance(wert, str):
        if len(wert) < schema.get('minLength', 0):
            fehler.append('%s: zu kurz' % pfad)
        if 'pattern' in schema and not re.search(schema['pattern'], wert):
            fehler.append('%s: %r passt nicht zu %s' % (pfad, wert, schema['pattern']))
    if isinstance(wert, list):
        if len(wert) < schema.get('minItems', 0) or len(wert) > schema.get('maxItems', 10 ** 9):
            fehler.append('%s: Anzahl der Einträge passt nicht' % pfad)
        if 'items' in schema:
            for i, w in enumerate(wert):
                schema_pruefen(w, schema['items'], '%s[%d]' % (pfad, i), fehler)
    if isinstance(wert, dict):
        for k in schema.get('required', []):
            if k not in wert:
                fehler.append('%s: Feld %r fehlt' % (pfad, k))
        props = schema.get('properties', {})
        zusatz = schema.get('additionalProperties', True)
        for k, w in wert.items():
            if k in props:
                schema_pruefen(w, props[k], '%s.%s' % (pfad, k), fehler)
            elif zusatz is False:
                fehler.append('%s: unbekanntes Feld %r' % (pfad, k))
            elif isinstance(zusatz, dict):
                schema_pruefen(w, zusatz, '%s.%s' % (pfad, k), fehler)


# --- Regeln aus dem Prüfkonzept ---

def regeln_pruefen(d, schema, punkte, pcb_hash):
    fehler, warnungen = [], []
    p = d['pruefung']
    weg = p['weg']
    pflicht = {b: v[weg] for b, v in schema['x-pruefbereiche'].items()}

    if pcb_hash and p['pcb_sha256'] != pcb_hash:
        fehler.append('pruefung.pcb_sha256 ist nicht der erwartete Stand %s…' % pcb_hash[:12])
    if p.get('phase2_vor_abgabe_geoeffnet'):
        warnungen.append('Phase-2-Unterlagen wurden vor Abgabe geöffnet: Unabhängigkeit eingeschränkt')

    abd = {}
    for e in d['abdeckung']:
        if e['bereich'] in abd:
            fehler.append('abdeckung: %s doppelt' % e['bereich'])
        abd[e['bereich']] = e['status']
        if e['status'] != 'geprueft' and not e.get('bemerkung'):
            fehler.append('abdeckung %s: Status %s ohne Bemerkung (Grund)' % (e['bereich'], e['status']))
    for b in BEREICHE:
        if b not in abd:
            fehler.append('abdeckung: %s fehlt (jeder Bereich braucht einen Status)' % b)

    pflicht_offen = [b for b in BEREICHE if pflicht.get(b) == 'P' and abd.get(b) != 'geprueft']

    ids = [b['id'] for b in d['befunde']]
    for i in sorted(set(x for x in ids if ids.count(x) > 1)):
        fehler.append('befunde: Kennung %s doppelt' % i)
    for b in d['befunde']:
        k = b['id']
        if not k.startswith(weg + '-'):
            fehler.append('%s: Kennung passt nicht zum Prüfweg %s' % (k, weg))
        if b.get('pruefpunkt') and not b['pruefpunkt'].startswith(b['bereich'] + '.'):
            fehler.append('%s: Prüfpunkt %s gehört nicht zu %s' % (k, b['pruefpunkt'], b['bereich']))
        if b.get('pruefpunkt') and b['pruefpunkt'] not in punkte.get(b['bereich'], []):
            fehler.append('%s: Prüfpunkt %s gibt es im Prüfkonzept nicht' % (k, b['pruefpunkt']))
        ort = b['ort']
        if b['schwere'] != 'I' and not (ort.get('refdes') or ort.get('netze') or ort.get('datei')):
            fehler.append('%s: ohne Ort (refdes, netze oder datei) nur als Hinweis (I) zulässig' % k)
        if b['sicherheit'] == 'verdacht' and not b.get('klaerung'):
            fehler.append('%s: Verdacht ohne Angabe, wie er zu klären ist (klaerung)' % k)
        if abd.get(b['bereich']) in ('nicht_geprueft', 'nicht_pruefbar'):
            warnungen.append('%s: Befund in einem Bereich mit Status %s' % (k, abd[b['bereich']]))

    pp = {}
    for e in d.get('pruefpunkte', []):
        if e['id'] in pp:
            fehler.append('pruefpunkte: %s doppelt' % e['id'])
        pp[e['id']] = e
        bereich = e['id'].split('.')[0]
        if e['id'] not in punkte.get(bereich, []):
            fehler.append('pruefpunkte: %s gibt es im Prüfkonzept nicht' % e['id'])
        if not e.get('nachweis'):
            fehler.append('pruefpunkte %s: Ergebnis %s ohne Nachweis oder Grund' % (e['id'], e['ergebnis']))
        if e['ergebnis'] == 'befund':
            bez = e.get('befunde', [])
            if not bez:
                fehler.append('pruefpunkte %s: Ergebnis befund ohne Verweis auf einen Befund' % e['id'])
            for x in bez:
                if x not in ids:
                    fehler.append('pruefpunkte %s: Befund %s gibt es nicht' % (e['id'], x))
        if abd.get(bereich) == 'geprueft' and e['ergebnis'] == 'nicht_geprueft':
            fehler.append('pruefpunkte %s ist nicht geprüft, Bereich %s steht aber auf geprueft' % (e['id'], bereich))

    for b in BEREICHE:
        if abd.get(b) in ('geprueft', 'teilweise'):
            fehlend = [x for x in punkte.get(b, []) if x not in pp]
            if fehlend and weg == 'K':
                fehler.append('pruefpunkte: zu %s fehlen %s (für Prüfweg K Pflicht)' % (b, ', '.join(fehlend)))
            elif fehlend and pp:
                warnungen.append('pruefpunkte: zu %s fehlen %s' % (b, ', '.join(fehlend)))

    fids = [f['id'] for f in d.get('fragen', [])]
    for f in d.get('fragen', []):
        if not f['id'].startswith('F' + weg + '-'):
            fehler.append('%s: Kennung passt nicht zum Prüfweg %s' % (f['id'], weg))
    for i in sorted(set(x for x in fids if fids.count(x) > 1)):
        fehler.append('fragen: Kennung %s doppelt' % i)

    urteil = p['gesamturteil']
    schwer = {b['schwere'] for b in d['befunde']}
    if pflicht_offen and urteil != 'kein_urteil':
        fehler.append('Gesamturteil %s, obwohl Pflichtbereiche nicht vollständig geprüft sind: %s → nur kein_urteil zulässig'
                      % (urteil, ', '.join(pflicht_offen)))
    if urteil == 'bestellfaehig' and schwer & {'K', 'H'}:
        fehler.append('Gesamturteil bestellfaehig trotz Befunden der Schwere K oder H')
    if 'K' in schwer and urteil not in ('nicht_bestellfaehig', 'kein_urteil'):
        fehler.append('Befund der Schwere K, aber Gesamturteil %s' % urteil)
    return fehler, warnungen


def pruefe_daten(d, pcb_hash=None, schema=None, punkte=None):
    schema = schema or lade_schema()
    punkte = punkte if punkte is not None else lade_pruefpunkte()
    fehler = []
    schema_pruefen(d, schema, '$', fehler)
    if fehler:
        return fehler, []
    f2, w = regeln_pruefen(d, schema, punkte, pcb_hash)
    return fehler + f2, w


def erwarteter_hash():
    try:
        return json.loads(STATUS_DATEI.read_text(encoding='utf-8'))['last_check']['pcb_sha256']
    except (OSError, KeyError, ValueError):
        return None


def zusammenfassung(d):
    z = {s: 0 for s in SCHWERE_ORDNUNG}
    for b in d['befunde']:
        z[b['schwere']] += 1
    abd = {e['bereich']: e['status'] for e in d['abdeckung']}
    geprueft = sum(1 for s in abd.values() if s == 'geprueft')
    return ('Weg %s, %s, Urteil %s | Befunde K %d, H %d, M %d, N %d, I %d | Bereiche geprüft %d von 20'
            % (d['pruefung']['weg'], d['pruefung']['datum'], d['pruefung']['gesamturteil'],
               z['K'], z['H'], z['M'], z['N'], z['I'], geprueft))


# --- Abgleich ---

def _bauteile(b):
    return {r.split('.')[0].upper() for r in b['ort'].get('refdes', [])}


def _netze(b):
    return {n.upper() for n in b['ort'].get('netze', [])}


def abgleichen(a, b):
    """Ordnet Befunde mit gleichem Bereich und gemeinsamem Bauteil oder Netz einander zu (gierig nach Punktzahl)."""
    paare = []
    for x in a['befunde']:
        for y in b['befunde']:
            if x['bereich'] != y['bereich']:
                continue
            s = len(_bauteile(x) & _bauteile(y)) + len(_netze(x) & _netze(y))
            if x.get('pruefpunkt') and x.get('pruefpunkt') == y.get('pruefpunkt'):
                s += 1
            if s > 0:
                paare.append((s, x['id'], y['id']))
    paare.sort(key=lambda t: (-t[0], t[1], t[2]))
    belegt_a, belegt_b, treffer = set(), set(), []
    for s, ia, ib in paare:
        if ia not in belegt_a and ib not in belegt_b:
            belegt_a.add(ia)
            belegt_b.add(ib)
            treffer.append((ia, ib, s))
    nur_a = [x for x in a['befunde'] if x['id'] not in belegt_a]
    nur_b = [y for y in b['befunde'] if y['id'] not in belegt_b]
    return treffer, nur_a, nur_b


def _zelle(t):
    return str(t).replace('|', '/').replace('\n', ' ')


def abgleich_markdown(a, b):
    treffer, nur_a, nur_b = abgleichen(a, b)
    ia = {x['id']: x for x in a['befunde']}
    ib = {y['id']: y for y in b['befunde']}
    wa, wb = a['pruefung']['weg'], b['pruefung']['weg']
    z = ['# Abgleich der Prüfberichte', '',
         '- ' + zusammenfassung(a), '- ' + zusammenfassung(b), '',
         'Die Zuordnung ist ein Vorschlag (gleicher Bereich, gemeinsames Bauteil oder Netz). Jede Zeile von Hand bestätigen.', '',
         '## Von beiden gefunden (%d)' % len(treffer), '',
         '| %s | %s | Bereich | Schwere %s / %s | Titel %s | Titel %s |' % (wa, wb, wa, wb, wa, wb), '|---|---|---|---|---|---|']
    for x, y, _ in sorted(treffer, key=lambda t: (min(SCHWERE_ORDNUNG[ia[t[0]]['schwere']], SCHWERE_ORDNUNG[ib[t[1]]['schwere']]), t[0])):
        sa, sb = ia[x]['schwere'], ib[y]['schwere']
        z.append('| %s | %s | %s | %s / %s%s | %s | %s |' % (x, y, ia[x]['bereich'], sa, sb,
                 ' (abweichend)' if sa != sb else '', _zelle(ia[x]['titel']), _zelle(ib[y]['titel'])))
    for titel, liste, weg in (('Nur %s' % wa, nur_a, wa), ('Nur %s' % wb, nur_b, wb)):
        z += ['', '## %s (%d)' % (titel, len(liste)), '', '| Befund | Bereich | Schwere | Sicherheit | Titel | Stellungnahme des anderen Wegs |',
              '|---|---|---|---|---|---|']
        for x in sorted(liste, key=lambda b: (SCHWERE_ORDNUNG[b['schwere']], b['id'])):
            z.append('| %s | %s | %s | %s | %s | offen |' % (x['id'], x['bereich'], x['schwere'], x['sicherheit'], _zelle(x['titel'])))
    aa = {e['bereich']: e['status'] for e in a['abdeckung']}
    ab = {e['bereich']: e['status'] for e in b['abdeckung']}
    z += ['', '## Abdeckung', '', '| Bereich | %s | %s |' % (wa, wb), '|---|---|---|']
    for ber in BEREICHE:
        z.append('| %s | %s | %s |' % (ber, aa.get(ber, '–'), ab.get(ber, '–')))
    return '\n'.join(z) + '\n'


# --- Selbsttest ---

def _beispiel(weg, schema, punkte):
    d = {'format': 'homemy-pmu-a3-befunde-v1',
         'pruefung': {'weg': weg, 'pruefer': 'synthetisch', 'datum': '2026-12-19', 'pcb_sha256': 'a' * 64,
                      'commit': '0123456', 'gesamturteil': 'bestellfaehig_nach_behebung', 'werkzeuge': {'kicad-cli': '10.0.9'}},
         'abdeckung': [{'bereich': b, 'status': 'geprueft'} for b in BEREICHE],
         'pruefpunkte': [], 'befunde': [], 'fragen': []}
    for b in BEREICHE:
        for x in punkte[b]:
            d['pruefpunkte'].append({'id': x, 'ergebnis': 'bestanden', 'nachweis': 'synthetisch'})
    d['befunde'].append({'id': weg + '-001', 'bereich': 'B05', 'pruefpunkt': 'B05.2', 'schwere': 'H', 'art': 'neu',
                         'sicherheit': 'sicher', 'titel': 'Beispiel Motion-Zeitglied', 'ort': {'refdes': ['U2.7', 'C10'], 'netze': ['MOTION_TMR']},
                         'beschreibung': 'synthetischer Befund', 'nachweis': 'synthetischer Nachweis', 'empfehlung': 'keine'})
    for e in d['pruefpunkte']:
        if e['id'] == 'B05.2':
            e['ergebnis'], e['befunde'] = 'befund', [weg + '-001']
    return d


def selbsttest():
    schema = lade_schema()
    text = KONZEPT_DATEI.read_text(encoding='utf-8')
    punkte = lade_pruefpunkte(text)
    matrix = lade_matrix(text)
    probleme = []
    for b in BEREICHE:
        nr = [int(x.split('.')[1]) for x in punkte.get(b, [])]
        if not nr or nr != list(range(1, len(nr) + 1)):
            probleme.append('Prüfpunkte %s im Prüfkonzept fehlen oder sind nicht fortlaufend: %s' % (b, nr))
        sx, mx = schema['x-pruefbereiche'].get(b), matrix.get(b)
        if not mx or not sx or (sx['M'], sx['K'], sx['titel']) != (mx['M'], mx['K'], mx['titel']):
            probleme.append('Prüfmatrix %s: Schema %s, Prüfkonzept %s' % (b, sx, mx))

    def erwarte(d, teil, name):
        f, _ = pruefe_daten(d, None, schema, punkte)
        if teil is None and f:
            probleme.append('%s: unerwartete Fehler %s' % (name, f[:3]))
        if teil is not None and not any(teil in x for x in f):
            probleme.append('%s: erwarteter Fehler „%s“ nicht gemeldet (%s)' % (name, teil, f[:3]))

    if not probleme:
        gut = _beispiel('K', schema, punkte)
        erwarte(gut, None, 'gültiges Beispiel')
        d = copy.deepcopy(gut); d['pruefung']['gesamturteil'] = 'bestellfaehig'
        erwarte(d, 'trotz Befunden der Schwere K oder H', 'Urteil trotz H')
        d = copy.deepcopy(gut); d['abdeckung'] = d['abdeckung'][1:]
        erwarte(d, 'B01 fehlt', 'fehlender Bereich')
        d = copy.deepcopy(gut); d['abdeckung'][3]['status'] = 'teilweise'; d['abdeckung'][3]['bemerkung'] = 'Zeit'
        erwarte(d, 'nur kein_urteil zulässig', 'Pflichtbereich teilweise')
        d = copy.deepcopy(gut); d['befunde'][0]['sicherheit'] = 'verdacht'
        erwarte(d, 'Verdacht ohne Angabe', 'Verdacht ohne Klärung')
        d = copy.deepcopy(gut); d['pruefpunkte'] = [e for e in d['pruefpunkte'] if e['id'] != 'B07.8']
        erwarte(d, 'fehlen B07.8', 'fehlender Prüfpunkt Weg K')
        d = copy.deepcopy(gut); d['befunde'][0]['schwere'] = 'K'
        erwarte(d, 'Schwere K, aber Gesamturteil', 'K-Befund')
        d = copy.deepcopy(gut); d['befunde'][0]['ort'] = {}
        erwarte(d, 'ohne Ort', 'Befund ohne Ort')
        d = copy.deepcopy(gut); d['befunde'][0]['zusatz'] = 1
        erwarte(d, 'unbekanntes Feld', 'unbekanntes Feld')
        d = copy.deepcopy(gut)
        f, _ = pruefe_daten(d, 'b' * 64, schema, punkte)
        if not any('erwartete Stand' in x for x in f):
            probleme.append('falscher PCB-Hash nicht gemeldet')
        m = _beispiel('M', schema, punkte)
        m['befunde'][0]['ort']['refdes'] = ['C10']
        m['befunde'].append({'id': 'M-002', 'bereich': 'B14', 'schwere': 'M', 'art': 'neu', 'sicherheit': 'wahrscheinlich',
                             'titel': 'Nur im Bericht M', 'ort': {'refdes': ['RSH1']}, 'beschreibung': 'synthetischer Befund',
                             'nachweis': 'synthetischer Nachweis', 'empfehlung': 'keine'})
        treffer, nur_m, nur_k = abgleichen(m, gut)
        if [(t[0], t[1]) for t in treffer] != [('M-001', 'K-001')] or [x['id'] for x in nur_m] != ['M-002'] or nur_k:
            probleme.append('Abgleich ordnet falsch zu: %s %s %s' % (treffer, nur_m, nur_k))
        if 'Nur M (1)' not in abgleich_markdown(m, gut):
            probleme.append('Abgleich-Text unvollständig')
    for p in probleme:
        print('FEHLER', p)
    print('Selbsttest bestanden' if not probleme else 'Selbsttest fehlgeschlagen (%d)' % len(probleme))
    return 0 if not probleme else 2


def lies(pfad):
    try:
        return json.loads(Path(pfad).read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        print('nicht lesbar: %s (%s)' % (pfad, e))
        sys.exit(2)


def main():
    if '--selbsttest' in sys.argv[1:]:
        sys.exit(selbsttest())
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='befehl', required=True)
    p1 = sub.add_parser('pruefen')
    p1.add_argument('datei')
    p1.add_argument('--pcb-hash', help='erwarteter PCB-SHA-256; Vorgabe aus release-status.json')
    p2 = sub.add_parser('vergleich')
    p2.add_argument('datei_a')
    p2.add_argument('datei_b')
    p2.add_argument('--ausgabe')
    p2.add_argument('--pcb-hash')
    a = ap.parse_args()
    soll = a.pcb_hash or erwarteter_hash()
    dateien = [a.datei] if a.befehl == 'pruefen' else [a.datei_a, a.datei_b]
    daten, rc = [], 0
    for pfad in dateien:
        d = lies(pfad)
        f, w = pruefe_daten(d, soll)
        print('==', pfad)
        for x in f:
            print('FEHLER  ', x)
        for x in w:
            print('WARNUNG ', x)
        if not f:
            print(zusammenfassung(d))
            print('gültig' + (' (mit Warnungen)' if w else ''))
        rc = rc or (1 if f else 0)
        daten.append(d)
    if a.befehl == 'vergleich':
        if rc:
            print('Abgleich nicht erstellt: erst die Fehler beheben.')
        else:
            text = abgleich_markdown(*daten)
            if a.ausgabe:
                Path(a.ausgabe).write_text(text, encoding='utf-8')
                print('Abgleich geschrieben:', a.ausgabe)
            else:
                print(text)
    sys.exit(rc)


if __name__ == '__main__':
    main()
