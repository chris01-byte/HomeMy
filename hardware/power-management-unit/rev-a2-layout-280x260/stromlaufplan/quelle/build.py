#!/usr/bin/env python3
"""Baut den lesbaren Stromlaufplan der PMU Rev A2.

Aufruf (aus diesem Verzeichnis):
  python3 build.py                 alle Seiten, Prüfung, PDF nach ../HomeMy_PMU_RevA2_Stromlaufplan_lesbar.pdf
  python3 build.py --only 2,3      nur diese Seiten (Teilprüfung), Ausgabe in --out
  python3 build.py --out DIR       Zielverzeichnis für SVG/PNG/PDF (Standard: ..)
  python3 build.py --png           zusätzlich PNG-Vorschauen je Seite
Benötigt kicad-cli (Netzlistenexport) und Node mit Playwright (PDF).
Bricht mit Exit 1 ab, wenn die Prüfung gegen die Netzliste Fehler findet.
"""
import argparse, datetime, glob, hashlib, importlib, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spl  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--only")
ap.add_argument("--out", default=os.path.join(HERE, ".."))
ap.add_argument("--png", action="store_true")
ap.add_argument("--no-pdf", action="store_true")
a = ap.parse_args()

mods = sorted(glob.glob(os.path.join(HERE, "seite_*.py")))
only = {int(x) for x in a.only.split(",")} if a.only else None
pages = []
for f in mods:
    if only and int(os.path.basename(f)[6:8]) not in only:
        continue
    m = importlib.import_module(os.path.basename(f)[:-3])
    pg = spl.Page(m.NUMBER, m.TITLE)
    m.draw(pg)
    pages.append(pg)
pages.sort(key=lambda p: p.number)
assignment = json.load(open(os.path.join(HERE, "zuordnung.json"), encoding="utf-8"))
complete = only is None and {str(p.number) for p in pages if p.comps} >= set(assignment)
res = spl.verify(pages, assignment, complete=complete)
for w in res.warnings:
    print("WARNUNG", w)
for e in res.errors:
    print("FEHLER ", e)
sch_hash = hashlib.sha256(open(spl.SCH, "rb").read()).hexdigest()[:12]
total = max([p.number for p in pages] + [len(assignment) + 1]) if complete else "?"
meta = {"stand": f"Aus KiCad-Schaltplan {os.path.basename(spl.SCH)} (SHA-256 {sch_hash}…), erzeugt {datetime.date.today().isoformat()}",
        "pruefung": ("Alle Verbindungen automatisch gegen die KiCad-Netzliste geprüft: " +
                     ("keine Abweichung" if not res.errors else f"{len(res.errors)} FEHLER")),
        "seiten": total}
os.makedirs(a.out, exist_ok=True)
svgdir = os.path.join(a.out, "svg") if not complete else __import__("tempfile").mkdtemp(prefix="spl-svg-")
os.makedirs(svgdir, exist_ok=True)
files = []
for pg in pages:
    f = os.path.join(svgdir, f"seite_{pg.number:02d}.svg")
    open(f, "w", encoding="utf-8").write(spl.render_svg(pg, meta, res.label_pages))
    files.append(f)
pdf = os.path.join(a.out, "HomeMy_PMU_RevA2_Stromlaufplan_lesbar.pdf" if complete else "vorschau.pdf")
if not a.no_pdf:
    subprocess.run(["node", os.path.join(HERE, "pdf.cjs"), pdf] + files, check=True)
    if a.png:
        import pypdfium2
        doc = pypdfium2.PdfDocument(pdf)
        for i, pg in enumerate(pages):
            doc[i].render(scale=2.2).to_pil().save(os.path.join(a.out, f"seite_{pg.number:02d}.png"))
report = {"fehler": res.errors, "warnungen": res.warnings, "statistik": res.stats, "vollstaendig": complete,
          "schaltplan_sha256_12": sch_hash, "datum": datetime.date.today().isoformat()}
if complete:
    json.dump(report, open(os.path.join(HERE, "..", "pruefbericht.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(f"{len(pages)} Seite(n), {res.stats['bauteile']} Bauteile, {len(res.errors)} Fehler, {len(res.warnings)} Warnungen -> {pdf}")
sys.exit(1 if res.errors else 0)
