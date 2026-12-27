#!/usr/bin/env python3
"""Prüfpakete für die externe Prüfung der PMU Rev A5 erzeugen (Phase 1 und Phase 2); das Paket für A4 baut Commit 80bd2f6, das für A3 Commit 6c418a4.

Aufruf:
  python3 pruefpaket.py --ausgabe <ordner ausserhalb des repositorys> [--erlaube-aenderungen]
  python3 pruefpaket.py --liste            # nur anzeigen, welche Dateien in welches Paket kommen

Nimmt nur von Git verfolgte Dateien auf, mit unveränderten Pfaden ab der Repository-Wurzel. Jedes Paket enthält
MANIFEST.json (Commit, PCB-Hash, SHA-256 und Größe jeder Datei) und LIESMICH.txt. Die Zip-Dateien sind
wiederholbar: gleicher Commit ergibt gleiche Bytes.
Bricht ab (Rückgabewert 1), wenn der PCB-Hash nicht dem Stand in release-status.json entspricht, wenn
aufgenommene Dateien ungespeicherte Änderungen haben oder wenn die Ausgabe im Repository liegen würde.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

HIER = Path(__file__).resolve().parent
P = 'hardware/power-management-unit/'
A3 = P + 'rev-a3-layout-280x260/'
A4 = P + 'rev-a4-layout-280x260/'
A5 = P + 'rev-a5-layout-280x260/'
PCB = A5 + 'kicad/HomeMy_PMU_RevA.kicad_pcb'
STATUS = A5 + 'release-status.json'
KICAD_VERSION = '10.0.9'

# Phase 1: alles, was zur Prüfung gebraucht wird (PRUEFKONZEPT.md, Abschnitt 4.2, und NACHTRAG_A5.md).
PHASE1 = [
    'AGENTS.md',
    P + 'reviews/2026-12-19-pruefkonzept-extern/',
    P + 'AGENTS.md', P + 'README.md', P + 'requirements.yaml', P + 'ASTRA_PCB_HANDOFF.md',
    P + 'interfaces-and-layout.md', P + 'REQUIREMENTS_TRACEABILITY.md', P + 'REV_A_ASSUMPTIONS.md',
    P + 'REV_B_VALIDATION.md', P + 'verification-plan.md', P + 'DESIGN_REVIEW_AND_BRINGUP.md',
    P + 'FIRMWARE_ANFORDERUNGEN.md', P + 'FIRMWARE_PLATINENDATEN.md',
    P + 'rev-a/',
    A5,
    P + 'reviews/2026-12-27-eigener-schalter-raeder-lift/',
    A4 + 'kicad/', A4 + 'werkzeuge/', A4 + 'reports/', A4 + 'README.md', A4 + 'A4_ARBEITSPROTOKOLL.md', A4 + 'AENDERUNGSLISTE_A4.md', A4 + 'release-status.json',
    A3 + 'kicad/', A3 + 'stromlaufplan/', A3 + 'werkzeuge/', A3 + 'README.md', A3 + 'A3_ARBEITSPROTOKOLL.md',
    P + 'reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md',
    P + 'reviews/2026-12-06-stand-simulation-kosten/AENDERUNGSLISTE_A3.md',
    P + 'reviews/2026-12-06-stand-simulation-kosten/WERTVORSCHLAEGE.md',
    P + 'reviews/2026-12-06-stand-simulation-kosten/SIMULATION.md',
    P + 'reviews/2026-12-06-stand-simulation-kosten/daten/',
    P + 'reviews/2026-12-06-stand-simulation-kosten/werkzeuge/',
    'docs/decisions/2026-09-10-battery-monitor-and-power-architecture.md',
    'docs/decisions/2026-12-06-pmu-software-first-protection.md',
    'docs/decisions/2026-12-19-pmu-linux-integration.md',
    'firmware/pmu-esp32/',
    'contracts/hardware/pmu-',
    'contracts/hardware/customer-power-on.md',
    'contracts/ros/',
    'src/homemy_pmu_service/', 'src/homemy_pmu_bridge/', 'src/homemy_boot_manager/',
    'deployment/',
    'tools/contracts/',
]

# Ältere Prüfergebnisse zu Rev A innerhalb von rev-a/: gehören nicht in Phase 1, sondern in Phase 2.
FRUEHERE_PRUEFUNG = [
    P + 'rev-a/evidence/power/INDEPENDENT_REVIEW.md',
    P + 'rev-a/design/CIRCUIT_CROSS_REVIEW.md',
    P + 'rev-a/design/CRITICAL_ROUTING_REVIEW.md',
]

# Phase 2: frühere Prüfungen und Vergleichsstand; erst nach Abgabe des eigenen Berichts (Abschnitt 4.3).
PHASE2 = FRUEHERE_PRUEFUNG + [
    P + 'reviews/2026-11-16-rev-a2-gegenpruefung/',
    P + 'reviews/2026-12-07-vorpruefung-a3/',
    P + 'reviews/2026-12-06-stand-simulation-kosten/README.md',
    P + 'reviews/2026-12-06-stand-simulation-kosten/KOSTEN_PCBWAY.md',
    P + 'reviews/2026-12-11-kosten-a3/',
    P + 'reviews/2026-12-16-angaben-a1-a2-a4/',
    P + 'rev-a2-layout-280x260/',
]

AUSSCHLUSS = ('__pycache__/', '.pyc', '.kicad_prl', 'fp-info-cache', '.DS_Store')

# Absolute Pfade mit lokalem Kontonamen (Entscheidung E9, zurückgestellt). Platzhalter wie /Users/<name> oder
# /Users/… sind erlaubt. Betroffene Dateien kommen nicht ins Paket; das Manifest nennt sie.
KONTONAME = re.compile(rb'(?:/Users/|[Cc]:[\\/]+Users[\\/]+)(?![<.\xe2])[A-Za-z0-9._-]+')

LIESMICH = {
    1: """HomeMy PMU Rev A5 - Prüfpaket Phase 1
=====================================

Inhalt: alles, was für die unabhängige Prüfung gebraucht wird. Pfade wie im Repository.
Beginnen Sie mit:
  hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/NACHTRAG_A5.md
  hardware/power-management-unit/rev-a5-layout-280x260/GESAMTUEBERSICHT.md
  hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/PRUEFKONZEPT.md

Prüfgegenstand: PCB-SHA-256 {pcb}, Commit {commit}, KiCad {kicad}.
Frühere Prüfungen sind absichtlich nicht enthalten (Phase 2, nach Abgabe des eigenen Berichts).
Die Pflichtkontext-Liste in hardware/power-management-unit/AGENTS.md nennt die Gegenprüfung vom 2026-11-16;
für diese Prüfung gilt abweichend das Prüfkonzept: diese Unterlagen erst in Phase 2.
Alle Freigaben sind false. Keine Bestellung, Bestückung oder Bestromung auf Grund dieses Pakets.
MANIFEST.json nennt SHA-256 und Größe jeder Datei.
""",
    2: """HomeMy PMU Rev A5 - Prüfpaket Phase 2 (Abgleich)
================================================

Erst öffnen, wenn der eigene Prüfbericht abgegeben ist.
Inhalt: Gegenprüfung A2 (2026-11-16), Vorprüfung A3 (2026-12-07), drei ältere Prüfdokumente zu Rev A,
Status- und Kostenberichte, Vergleichsstand A2.
Gebrauch: PRUEFKONZEPT.md, Abschnitt 10 (Abgleich). Commit {commit}.
""",
}


def git(*args, cwd=HIER):
    return subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def wurzel():
    return Path(git('rev-parse', '--show-toplevel').strip())


def verfolgte_dateien(root):
    return [x for x in git('ls-files', '-z', cwd=root).split('\0') if x]


def auswahl(dateien, muster):
    gewaehlt = []
    for f in dateien:
        if any(a in f for a in AUSSCHLUSS):
            continue
        if any(f == m or (m.endswith('/') and f.startswith(m)) or (m.endswith('-') and f.startswith(m)) for m in muster):
            gewaehlt.append(f)
    return sorted(gewaehlt)


def mit_kontoname(root, dateien):
    treffer = []
    for f in dateien:
        daten = (root / f).read_bytes()
        if b'\0' in daten[:8192]:
            continue
        if KONTONAME.search(daten):
            treffer.append(f)
    return treffer


def sha256(pfad):
    h = hashlib.sha256()
    with open(pfad, 'rb') as fh:
        for block in iter(lambda: fh.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def zip_schreiben(ziel, root, dateien, manifest, liesmich):
    with zipfile.ZipFile(ziel, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        def add(name, daten):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, daten)
        add('LIESMICH.txt', liesmich.encode('utf-8'))
        add('MANIFEST.json', (json.dumps(manifest, ensure_ascii=False, indent=1) + '\n').encode('utf-8'))
        for f in dateien:
            add(f, (root / f).read_bytes())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ausgabe')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--erlaube-aenderungen', action='store_true',
                    help='ungespeicherte Änderungen zulassen; das Manifest vermerkt sie')
    a = ap.parse_args()
    root = wurzel()
    alle = verfolgte_dateien(root)
    fehlt = [f for f in FRUEHERE_PRUEFUNG if f not in alle]
    if fehlt:
        print('Fehler: frühere Prüfdokumente nicht gefunden (Liste anpassen):', fehlt)
        return 1
    p1 = [f for f in auswahl(alle, PHASE1) if f not in FRUEHERE_PRUEFUNG]
    p2 = auswahl(alle, PHASE2)
    doppelt = set(p1) & set(p2)
    if doppelt:
        print('Fehler: Dateien in beiden Phasen:', sorted(doppelt)[:5])
        return 1
    if a.liste:
        for n, fl in ((1, p1), (2, p2)):
            print('Phase %d: %d Dateien' % (n, len(fl)))
            for f in fl:
                print('  ', f)
        return 0
    if not a.ausgabe:
        ap.error('--ausgabe fehlt')
    aus = Path(a.ausgabe).resolve()
    if aus == root or root in aus.parents:
        print('Fehler: Ausgabe liegt im Repository (%s). Bitte einen Ordner außerhalb wählen.' % aus)
        return 1

    status = json.loads((root / STATUS).read_text(encoding='utf-8'))
    soll = status['last_check']['pcb_sha256']
    ist = sha256(root / PCB)
    if ist != soll:
        print('Fehler: PCB-Hash %s… entspricht nicht release-status.json (%s…).' % (ist[:12], soll[:12]))
        return 1
    ausgelassen = mit_kontoname(root, p1 + p2)
    for f in ausgelassen:
        print('ausgelassen (absoluter Pfad mit Kontonamen, E9):', f)
    p1 = [f for f in p1 if f not in ausgelassen]
    p2 = [f for f in p2 if f not in ausgelassen]
    geaendert = [z[3:] for z in git('status', '--porcelain', '--', *(p1 + p2), cwd=root).splitlines() if z.strip()]
    if geaendert and not a.erlaube_aenderungen:
        print('Fehler: ungespeicherte Änderungen in aufgenommenen Dateien:', geaendert[:10])
        return 1
    commit = git('rev-parse', 'HEAD', cwd=root).strip()
    aus.mkdir(parents=True, exist_ok=True)
    for n, fl in ((1, p1), (2, p2)):
        manifest = {
            'paket': 'HomeMy PMU Rev A4 Pruefpaket Phase %d' % n,
            'commit': commit,
            'ungespeicherte_aenderungen': geaendert,
            'pcb_sha256': ist,
            'ausgelassen_wegen_kontoname': ausgelassen,
            'kicad_version_erwartet': KICAD_VERSION,
            'freigaben': {k: v for k, v in status.items() if isinstance(v, bool)},
            'dateien': [{'pfad': f, 'sha256': sha256(root / f), 'bytes': (root / f).stat().st_size} for f in fl],
        }
        name = 'HomeMy_PMU_A5_Pruefpaket_%s_%s.zip' % ('Phase1' if n == 1 else 'Phase2_Abgleich', commit[:7])
        ziel = aus / name
        zip_schreiben(ziel, root, fl, manifest, LIESMICH[n].format(pcb=ist, commit=commit, kicad=KICAD_VERSION))
        print('%s: %d Dateien, %.1f MB, SHA-256 %s' % (ziel, len(fl), ziel.stat().st_size / 1e6, sha256(ziel)))
    if geaendert:
        print('Hinweis: Pakete enthalten ungespeicherte Änderungen; das Manifest nennt sie.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
