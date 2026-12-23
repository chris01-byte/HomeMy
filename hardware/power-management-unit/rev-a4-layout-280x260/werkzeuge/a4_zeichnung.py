#!/usr/bin/python3
"""Bestückungs- und Montagezeichnung von A4 als PDF, Maßstab 1:1 auf A3 (Drucken mit „tatsächliche Größe“).

Aufruf:  /usr/bin/python3 a4_zeichnung.py [--kicad <ordner>] [--ziel <datei.pdf>]

Seite 1: jedes Bauteil mit Umriss, Bezeichner im Umriss und Punkt an Anschluss 1, farbig nach Bestückungsart.
Seite 2: Stecker, Klemmen, Schraubseiten, Befestigungslöcher und Handlötteile mit Reihenfolge.
Alles stammt aus der Platinendatei; die Steckertexte aus a4_schritt5_aufdruck.py. Braucht node mit Playwright (Chromium).
"""
import argparse
import hashlib
import html
import os
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
A4 = os.path.abspath(os.path.join(HERE, '..'))
KLEMMEN = {'J1': 'o', 'J3': 'o', 'J5': 'o', 'J2': 'u', 'J4': 'r', 'J6': 'r'}
FARBE = {'werk': '#dfe6ee', 'hand': '#ffe28a', 'press': '#ffb3a7', 'leer': '#ffffff', 'tp': '#cfe8ff'}


def mm(v):
    return v / 1e6


def steckertexte():
    """STECKER aus dem Aufdruckskript lesen, ohne es auszuführen."""
    import ast
    t = ast.parse(open(os.path.join(HERE, 'a4_schritt5_aufdruck.py'), encoding='utf-8').read())
    d = next(n.value for n in t.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'STECKER')
    return {ast.literal_eval(k): ast.literal_eval(v)[0].replace('\n', ' ') for k, v in zip(d.keys, d.values)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kicad', default=os.path.join(A4, 'kicad'))
    ap.add_argument('--ziel', default=os.path.join(A4, 'manufacturing', 'A4_BESTUECKUNGSZEICHNUNG.pdf'))
    a = ap.parse_args()
    p = os.path.join(a.kicad, 'HomeMy_PMU_RevA.kicad_pcb')
    h = hashlib.sha256(open(p, 'rb').read()).hexdigest()
    b = pcbnew.LoadBoard(p)
    s1, s2, hand = [], [], []
    namen = steckertexte()
    for f in sorted(b.GetFootprints(), key=lambda f: -f.GetCourtyard(pcbnew.F_CrtYd).Area()):
        r = f.GetReference()
        cy = f.GetCourtyard(pcbnew.F_CrtYd)
        if not cy.OutlineCount():
            continue
        art = ('leer' if f.IsDNP() else 'press' if r in KLEMMEN else 'tp' if r.startswith('TP') else 'werk' if f.GetAttributes() & pcbnew.FP_SMD else 'hand')
        if r.startswith(('H', 'NT')):
            art = 'leer'
        o = cy.Outline(0)
        pts = ' '.join(f'{mm(o.CPoint(i).x):.2f},{mm(o.CPoint(i).y):.2f}' for i in range(o.PointCount()))
        k = cy.BBox()
        x0, y0, w, hh = mm(k.GetX()), mm(k.GetY()), mm(k.GetWidth()), mm(k.GetHeight())
        strich = ' stroke-dasharray="0.6 0.4"' if art == 'leer' else ''
        s1.append(f'<polygon points="{pts}" fill="{FARBE[art]}" stroke="#444" stroke-width="0.12"{strich}/>')
        for q in f.Pads():
            c = q.GetBoundingBox()
            if q.IsOnCopperLayer():
                s1.append(f'<rect x="{mm(c.GetX()):.2f}" y="{mm(c.GetY()):.2f}" width="{mm(c.GetWidth()):.2f}" height="{mm(c.GetHeight()):.2f}" fill="#9aa7b4" fill-opacity="0.45"/>')
        eins = [q for q in f.Pads() if q.GetNumber() == '1']
        zahl = len({q.GetNumber() for q in f.Pads() if q.GetNumber()})
        if eins and not r.startswith(('TP', 'NT')) and (zahl > 2 or r[0] in 'DQJU' or r in ('C501', 'C312', 'C313', 'C246')) and r not in KLEMMEN:
            q = eins[0].GetPosition()
            s1.append(f'<circle cx="{mm(q.x):.2f}" cy="{mm(q.y):.2f}" r="0.45" fill="#c00000"/>')
        hoch = hh > w * 1.15
        lang, quer = (hh, w) if hoch else (w, hh)
        g = max(0.75, min(2.6, lang * 0.92 / (len(r) * 0.62), quer * 0.8))
        cx, cyy = x0 + w / 2, y0 + hh / 2
        dreh = f' transform="rotate(-90 {cx:.2f} {cyy:.2f})"' if hoch else ''
        s1.append(f'<text x="{cx:.2f}" y="{cyy + g * 0.35:.2f}" font-size="{g:.2f}" text-anchor="middle"{dreh}>{r}</text>')
        # Seite 2
        if art in ('hand', 'press') or r.startswith('J') or r.startswith('H'):
            s2.append(f'<polygon points="{pts}" fill="{FARBE[art]}" stroke="#444" stroke-width="0.2"{strich}/>')
            if r.startswith('H'):
                q = f.GetPosition()
                s2.append(f'<circle cx="{mm(q.x):.2f}" cy="{mm(q.y):.2f}" r="1.6" fill="none" stroke="#000" stroke-width="0.25"/>'
                          f'<text x="{mm(q.x):.2f}" y="{mm(q.y) + 6.2:.2f}" font-size="2.4" text-anchor="middle">{r} ({mm(q.x):.1f} | {mm(q.y):.1f})</text>')
                continue
            t = namen.get(r, {'J1': 'J1 AKKU + 42V', 'J2': 'J2 AKKU -'}.get(r, r))
            links, rechts, unten = cx < 40 and cyy < 244, cx > 240 and r not in ('J3', 'J5'), cyy > 244
            tx, an = (x0 + w + 1.5, 'start') if links else (x0 - 1.5, 'end') if rechts else (cx, 'middle')
            ty = cyy + 1 if links or rechts else (y0 - 1.5 if cyy > 130 else y0 + hh + 3)
            if unten:                                # Stecker am unteren Rand: Texte in drei Höhen, damit sie sich nicht überdecken
                ty = {'J16': 243.5, 'J17': 235, 'J20': 244, 'J18': 240, 'J23': 235, 'J22': 238.5, 'J21': 243.5, 'C246': 246}.get(r, ty)
                if r in ('J16', 'J17', 'J20', 'J18', 'J23', 'J22', 'J21'):
                    s2.append(f'<line x1="{cx:.2f}" y1="{ty + 0.6:.2f}" x2="{cx:.2f}" y2="{y0:.2f}" stroke="#888" stroke-width="0.15"/>')
            s2.append(f'<text x="{tx:.2f}" y="{ty:.2f}" font-size="2.6" text-anchor="{an}">{html.escape(t)}</text>')
            if r in KLEMMEN:
                l = {'o': (x0, y0 - 1, x0 + w, y0 - 1), 'u': (x0, y0 + hh + 1, x0 + w, y0 + hh + 1), 'r': (x0 + w + 1, y0, x0 + w + 1, y0 + hh)}[KLEMMEN[r]]
                s2.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#c00000" stroke-width="1"/>' % l)
            if eins and r not in KLEMMEN:
                q = eins[0].GetPosition()
                s2.append(f'<circle cx="{mm(q.x):.2f}" cy="{mm(q.y):.2f}" r="0.8" fill="#c00000"/>')
            if art == 'hand':
                hand.append((r, f.GetValue()))
    rand = '<rect x="0" y="0" width="280" height="260" fill="none" stroke="#000" stroke-width="0.3"/>'
    leg = ''.join(f'<div><span style="background:{c};border:0.2mm solid #444;display:inline-block;width:7mm;height:4mm"></span> {t}</div>' for c, t in (
        (FARBE['werk'], 'Werk (SMD)'), (FARBE['hand'], 'von Hand gelötet'), (FARBE['press'], 'eingepresst'), (FARBE['tp'], 'Messpunkt'), (FARBE['leer'], 'gestrichelt: bleibt leer, Netzbrücke oder Loch')))
    hinweis1 = ('<p><b style="color:#c00000">●</b> Anschluss 1. Bei Dioden ist das die Kathode, bei D1, D2, D501 und D502 der schmale Anschluss: Diese vier sehen symmetrisch aus, schließen um 180° gedreht '
                'aber den Akku oder den Systembus kurz.</p><p>RSH1 und RSH2: schmale Messflächen nach oben, Aufdruck von oben nach unten lesbar.</p>')
    hinweis2 = ('<p><b style="color:#c00000">Roter Strich</b>: Schraubseite der Klemmen. Schraubenkopf und Kabelschuh liegen dort außen.</p><p><b>Reihenfolge:</b> SMD vom Werk, reinigen; '
                'bedrahtete Teile von Hand löten; örtlich reinigen; Messliste T0; J1 bis J6 einpressen, Späne absaugen; C501 erst nach der ersten Einschaltstufe (T2) löten.</p>'
                '<p><b>Von Hand:</b> ' + ', '.join(f'{r}' for r, _ in sorted(hand, key=lambda x: (x[0].rstrip('0123456789'), int(''.join(c for c in x[0] if c.isdigit()) or 0)))) + '</p>'
                '<p>J20 und J22 vor dem Löten mit je zwei Blechschrauben 2,2 × 4,5 mm von der Lötseite anschrauben; die Front schließt mit dem Rand ab.</p>'
                '<p>Kühlfahne von D63 führt Motion-Bus-Spannung: isolieren. C312, C313 und D63 an den aufgedruckten Flächen kleben.</p>')
    seite = ('<div class="s"><svg viewBox="-1 -1 282 262" style="width:282mm;height:262mm">{0}{1}</svg><div class="r"><h1>{2}</h1><p>HomeMy PMU Rev A4, Oberseite, Maßstab 1:1<br>'
             'Entwurf, nicht freigegeben<br>Platine SHA-256<br><code>{3}</code></p>{4}</div></div>')
    dok = ('<html><head><meta charset="utf-8"><style>@page{size:420mm 297mm;margin:0}body{margin:0;font-family:DejaVu Sans,Arial,sans-serif}.s{width:420mm;height:296mm;page-break-after:always;'
           'display:flex;padding:15mm 0 0 12mm;box-sizing:border-box}.r{width:110mm;padding-left:8mm;font-size:3.4mm}h1{font-size:6mm}code{font-size:2.6mm;word-break:break-all}svg text{font-family:DejaVu Sans,Arial}'
           '</style></head><body>' + seite.format(rand, ''.join(s1), 'Bestückung', h, leg + hinweis1) + seite.format(rand, ''.join(s2), 'Montage und Anschlüsse', h, leg + hinweis2) + '</body></html>')
    os.makedirs(os.path.dirname(a.ziel), exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        q = os.path.join(t, 'z.html')
        open(q, 'w', encoding='utf-8').write(dok)
        js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage();await p.goto('file://'+process.argv[1]);"
              "await p.pdf({path:process.argv[2],width:'420mm',height:'297mm',printBackground:true,preferCSSPageSize:true});await b.close()})()")
        r = subprocess.run(['node', '-e', js, q, os.path.abspath(a.ziel)], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-800:])
            sys.stdout.flush()
            os._exit(1)
    print('Zeichnung geschrieben,', len(hand), 'Handlötteile')
    sys.stdout.flush()
    os._exit(0)


if __name__ == '__main__':
    main()
