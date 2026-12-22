#!/usr/bin/env python3
"""Kopiert die textlichen Arbeitsergebnisse ohne Datenblätter, Bilder und Rohdaten in einen Repository-Ordner.
Absolute Pfade der Prüfumgebung werden durch A/ (Arbeitsordner) und P/ (Prüfpaket) ersetzt.
Aufruf: sichern.py <zielordner>"""
import re, sys, shutil
from pathlib import Path
A = Path(__file__).resolve().parent.parent
P = A.parent / 'paket'
Z = Path(sys.argv[1])
ERSATZ = [(str(P), 'P'), (str(A), 'A'), (str(A.parent.parent), 'SCRATCH'), ('~/.claude', '~/.claude'), ('REPO', 'REPO')]
WAS = {'ergebnisse': ('.json',), 'gegenpruefung': ('.json',), 'zusatz': ('.json',), 'gegenpruefung_einzeln': ('.json',), 'stand': ('.json', '.md', '.txt'), 'endfassung': ('.json', '.md'), 'panel': ('.json',), 'abhilfe': ('.json', '.md'), 'bericht': ('.json', '.md', '.csv', '.txt'), 'auftrag': ('.md',), 'werkzeuge': ('.py',), 'laeufe': ('.json', '.log'),
       'rechnungen': ('.csv', '.py', '.txt', '.cir', '.json', '.md', '.lib', '.sh', '.c'), 'notizen': ('.md',)}
n = b = aus = 0
for ordner, endungen in WAS.items():
    for f in sorted((A / ordner).rglob('*')):
        if not f.is_file() or f.suffix not in endungen or '__pycache__' in f.parts:
            continue
        rel = f.relative_to(A)
        if f.stat().st_size > 250_000 or any(x in str(rel) for x in ('/fw/', '_web/', '/build/', 'pmu_core', 'test_host')):
            aus += 1
            continue
        t = f.read_text(encoding='utf-8', errors='replace')
        for a, e in ERSATZ:
            t = t.replace(a, e)
        ziel = Z / rel
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(t, encoding='utf-8')
        n += 1; b += len(t)
print('%d Dateien, %.1f MB, ausgelassen %d' % (n, b / 1e6, aus))
