#!/usr/bin/env python3
"""Endredaktion des Prüfberichts K: sammeln und Form prüfen. Ändert keine fachlichen Texte.

endredaktion.py eintraege                 alle Befunde aller Runden mit Urteil -> stand/eintraege.json, stand/eintraege.md
endredaktion.py themen <datei>            Themengruppen prüfen: jeder Eintrag genau einmal
endredaktion.py endfassung <datei> [...]  Endfassungen je Thema prüfen
endredaktion.py panel <datei> [...]       Schwerebewertungen prüfen
endredaktion.py abhilfe <datei> [...]     nachgerechnete Abhilfen prüfen
Rückgabe 0 = gültig.
"""
import copy
import glob
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
A = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(A.parent / 'paket/hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge'))
import befunde_pruefen as bp  # noqa: E402

SCHEMA = bp.lade_schema()
PUNKTE = bp.lade_pruefpunkte()
TEXT = {'type': 'string', 'minLength': 5}
GRAD = {'enum': ['K', 'H', 'M', 'N', 'I']}
KUERZEL = re.compile(r'(?<![\w.])(?:[BFLSTUNVWXY]\d\d[a-cA-CX]{0,2}-\d\d|Z[PTW]\d+|NEU[12]|Finder|Gegenprüfer|Suchrunde)(?!\w)')
WANN = {'enum': ['vor_bestellung', 'vor_bestromung', 'vor_antrieben', 'im_betrieb', 'rev_b', 'unterlagen']}
WEG = {'enum': ['layout', 'bestueckung', 'fertigungsangaben', 'firmware', 'montage', 'messung', 'kabel_extern', 'unterlage', 'entscheidung', 'keine']}


def lade(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def eintraege():
    urteil = {}
    for f in sorted(glob.glob(str(A / 'gegenpruefung/*.json'))):
        for x in lade(f)['urteile']:
            urteil.setdefault(x['befund'], []).append(dict(x, geprueft_in=os.path.basename(f)))
    einwand = {}
    for f in sorted(glob.glob(str(A / 'zusatz/*.json'))):
        for w in lade(f).get('bekannte_widersprochen', []):
            for k in re.findall(r'[A-Z]\d\d[A-CX]?-\d\d', w['befund']):
                einwand.setdefault(k, []).append({'von': os.path.basename(f)[:-5], 'grund': w['grund']})
    out = []
    for ordner, feld in (('ergebnisse', 'befunde'), ('gegenpruefung', 'neue_befunde'), ('zusatz', 'befunde')):
        for f in sorted(glob.glob(str(A / ordner / '*.json'))):
            for b in lade(f)[feld]:
                x = dict(b)
                x['fundstelle'] = '%s/%s' % (ordner, os.path.basename(f))
                x['urteile'] = urteil.get(b['id'], [])
                if b['id'] in einwand:
                    x['einwaende'] = einwand[b['id']]
                out.append(x)
    ids = [x['id'] for x in out]
    doppelt = [i for i, n in Counter(ids).items() if n > 1]
    (A / 'stand/eintraege.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    z = ['# Alle Einträge aller Runden', '', '| Kennung | Finder | Gegenprüfung | Bereich | Titel | Bauteile / Netze |', '|---|---|---|---|---|---|']
    for x in out:
        u = ', '.join('%s %s' % (y['urteil'], y['schwere']) for y in x['urteile']) or 'ohne'
        o = x['ort']
        z.append('| %s | %s | %s | %s | %s | %s |' % (x['id'], x['schwere'], u, x.get('pruefpunkt') or x['bereich'], x['titel'].replace('|', '/'),
                                                  ', '.join((o.get('refdes') or [])[:8] + (o.get('netze') or [])[:5])))
    (A / 'stand/eintraege.md').write_text('\n'.join(z) + '\n', encoding='utf-8')
    ohne = [x['id'] for x in out if not x['urteile']]
    fremd = sorted(k for k in einwand if k not in ids)
    print(len(out), 'Einträge |', 'doppelte Kennungen', doppelt, '| ohne Urteil', len(ohne), ohne, '| mit Einwand', len(einwand) - len(fremd), '| Einwand ohne Eintrag', fremd)
    return 1 if doppelt else 0


def themen(pfad):
    f = []
    d = lade(pfad)
    bekannt = {x['id']: x for x in lade(A / 'stand/eintraege.json')}
    n = Counter()
    for t in d['themen']:
        for k in ('id', 'titel', 'bereich', 'mitglieder', 'kern'):
            if not t.get(k):
                f.append('%s: Feld %s fehlt' % (t.get('id'), k))
        if t.get('bereich') not in PUNKTE:
            f.append('%s: Bereich %s' % (t.get('id'), t.get('bereich')))
        n.update(t.get('mitglieder', []))
    for v in d.get('verworfen', []):
        n[v['id']] += 1
        if len(v.get('grund', '')) < 10:
            f.append('verworfen %s ohne Grund' % v['id'])
    ids = [t['id'] for t in d['themen']]
    f += ['Thema %s doppelt' % i for i, c in Counter(ids).items() if c > 1]
    f += ['Eintrag %s %d-mal vergeben' % (i, c) for i, c in n.items() if c > 1]
    f += ['unbekannter Eintrag %s' % i for i in n if i not in bekannt]
    f += ['Eintrag %s fehlt' % i for i in bekannt if i not in n]
    print(pfad, 'GÜLTIG' if not f else 'FEHLER (%d)' % len(f), '|', len(ids), 'Themen,', len(d.get('verworfen', [])), 'verworfen')
    for x in f[:60]:
        print('   ', x)
    return 1 if f else 0


BEF = copy.deepcopy(SCHEMA['properties']['befunde']['items'])
del BEF['properties']['id']
BEF['required'] = [x for x in BEF['required'] if x != 'id'] + ['thema', 'mitglieder', 'pruefpunkt', 'auswirkung', 'abgleich', 'massnahme_kurz', 'wege', 'eintritt']
BEF['properties'].update({'thema': {'type': 'string', 'pattern': r'^TH[0-9]{3}$'}, 'mitglieder': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1},
                          'weitere_pruefpunkte': {'type': 'array', 'items': {'type': 'string'}}, 'abgleich': TEXT, 'massnahme_kurz': TEXT,
                          'wege': {'type': 'array', 'items': WEG, 'minItems': 1}, 'eintritt': {'enum': ['normalbetrieb', 'bedienung', 'einzelfehler', 'mehrfachfehler', 'fertigung', 'dokument']}, 'nachweisdateien': {'type': 'array', 'items': {'type': 'string'}}})
ENDF = {'type': 'object', 'additionalProperties': False, 'required': ['art_der_datei', 'kennung', 'befunde'],
        'properties': {'art_der_datei': {'const': 'endfassung'}, 'kennung': {'type': 'string'}, 'befunde': {'type': 'array', 'items': BEF}, 'bemerkung': {'type': 'string'}}}
PANEL = {'type': 'object', 'additionalProperties': False, 'required': ['art_der_datei', 'bewerter', 'urteile'],
         'properties': {'art_der_datei': {'const': 'panel'}, 'bewerter': {'type': 'string'}, 'bemerkung': {'type': 'string'},
                        'urteile': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['thema', 'schwere', 'begruendung', 'wann'],
                                    'properties': {'thema': {'type': 'string'}, 'schwere': GRAD, 'begruendung': TEXT, 'wann': WANN}}}}}
ABH = {'type': 'object', 'additionalProperties': False, 'required': ['art_der_datei', 'kennung', 'abhilfen'],
       'properties': {'art_der_datei': {'const': 'abhilfe'}, 'kennung': {'type': 'string'}, 'bemerkung': {'type': 'string'}, 'dateien': {'type': 'array', 'items': {'type': 'string'}},
                      'abhilfen': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False,
                                   'required': ['thema', 'ergebnis', 'empfehlung', 'massnahme_kurz', 'wege', 'wann', 'nachweis'],
                                   'properties': {'thema': {'type': 'string'}, 'massnahme_kurz': TEXT, 'ergebnis': {'enum': ['wirkt', 'wirkt_mit_aenderung', 'wirkt_nicht', 'nicht_nachrechenbar']},
                                                  'empfehlung': TEXT, 'wege': {'type': 'array', 'items': WEG, 'minItems': 1}, 'wann': WANN, 'nachweis': TEXT,
                                                  'konflikte': {'type': 'array', 'items': {'type': 'string'}}, 'nebenwirkungen': {'type': 'string'}}}}}}


def form(pfade, schema, zusatz=None):
    rc = 0
    for p in pfade:
        f = []
        try:
            d = lade(p)
        except (OSError, ValueError) as e:
            print(p, 'NICHT LESBAR', e)
            rc = 1
            continue
        bp.schema_pruefen(d, schema, '$', f)
        if not f and zusatz:
            zusatz(d, f)
        print(p, 'GÜLTIG' if not f else 'FEHLER (%d)' % len(f))
        for x in f[:40]:
            print('   ', x)
        rc = rc or (1 if f else 0)
    return rc


def soll(kennung, d, liste, f):
    p = A / 'stand/verteilung.json'
    if p.exists():
        v = lade(p).get(kennung)
        if v:
            ist = [x['thema'] for x in liste]
            f += ['Thema %s fehlt' % t for t in v if t not in ist]
            f += ['Thema %s gehört nicht hierher' % t for t in ist if t not in v]
            f += ['Thema %s doppelt' % t for t, c in Counter(ist).items() if c > 1]


def z_endfassung(d, f):
    th = {t['id']: t for t in lade(A / 'stand/themen.json')['themen']}
    soll(d['kennung'], d, d['befunde'], f)
    for b in d['befunde']:
        t = th.get(b['thema'])
        if not t:
            f.append('%s: unbekanntes Thema' % b['thema'])
            continue
        if sorted(b['mitglieder']) != sorted(t['mitglieder']):
            f.append('%s: Mitglieder weichen von themen.json ab' % b['thema'])
        for pp in [b['pruefpunkt']] + b.get('weitere_pruefpunkte', []):
            if pp not in PUNKTE.get(pp.split('.')[0], []):
                f.append('%s: Prüfpunkt %s gibt es nicht' % (b['thema'], pp))
        if b['pruefpunkt'].split('.')[0] != b['bereich']:
            f.append('%s: Prüfpunkt %s passt nicht zu %s' % (b['thema'], b['pruefpunkt'], b['bereich']))
        o = b['ort']
        if b['schwere'] != 'I' and not (o.get('refdes') or o.get('netze') or o.get('datei')):
            f.append('%s: ohne Ort nur I' % b['thema'])
        if b['sicherheit'] == 'verdacht' and not b.get('klaerung'):
            f.append('%s: Verdacht ohne klaerung' % b['thema'])
        for n in b.get('nachweisdateien', []):
            if not (A / n).exists():
                f.append('%s: Nachweisdatei fehlt: %s' % (b['thema'], n))
        for feld in ('titel', 'beschreibung', 'nachweis', 'empfehlung', 'auswirkung'):
            if '/tmp/' in b.get(feld, '') or '/home/' in b.get(feld, ''):
                f.append('%s: absoluter Pfad in %s' % (b['thema'], feld))
        if len(b['titel']) > 170:
            f.append('%s: Titel zu lang (%d Zeichen, höchstens 170)' % (b['thema'], len(b['titel'])))
        if len(b['massnahme_kurz']) > 170:
            f.append('%s: massnahme_kurz zu lang (%d Zeichen, höchstens 170)' % (b['thema'], len(b['massnahme_kurz'])))
        for v in re.findall(r'\[(TH\d{3})\]', ' '.join(b.get(x, '') for x in ('beschreibung', 'nachweis', 'empfehlung', 'auswirkung', 'klaerung'))):
            if v not in th:
                f.append('%s: Verweis auf unbekanntes Thema %s' % (b['thema'], v))
        for feld in ('titel', 'beschreibung', 'nachweis', 'empfehlung', 'auswirkung', 'klaerung', 'massnahme_kurz'):
            m = KUERZEL.search(b.get(feld, ''))
            if m:
                f.append('%s: Arbeitskürzel „%s“ in %s' % (b['thema'], m.group(0), feld))


def z_liste(feld, name):
    def g(d, f):
        soll(d[name], d, d[feld], f)
        if name == 'kennung':
            for n in d.get('dateien', []):
                if not (A / n).exists():
                    f.append('Datei fehlt: %s' % n)
    return g


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    b, r = sys.argv[1], sys.argv[2:]
    if b == 'eintraege':
        sys.exit(eintraege())
    if b == 'themen':
        sys.exit(themen(r[0]))
    if b == 'endfassung':
        sys.exit(form(r, ENDF, z_endfassung))
    if b == 'panel':
        sys.exit(form(r, PANEL, z_liste('urteile', 'bewerter')))
    if b == 'abhilfe':
        sys.exit(form(r, ABH, z_liste('abhilfen', 'kennung')))
    sys.exit(__doc__)
