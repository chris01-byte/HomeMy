"""Druckt die drei Platinen in Originalgröße auf A4: Darauf legt man die echten Bauteile, ehe man die Platinen bestellt.

    python3 papierprobe.py          schreibt plaene/papierprobe.pdf; braucht kicad-cli und Chromium (sein Pfad kann in CHROMIUM stehen)
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

from schaltung import NAMEN

HIER = os.path.dirname(os.path.abspath(__file__))
GROESSE = {'S': (150, 100), 'L': (126, 120), 'W': (100, 70)}
SEITE = '''<section><h1>HomeMY {name}</h1>
<p>Beim Drucken „100 %“ oder „tatsächliche Größe“ wählen, nicht „an Seite anpassen“. Erst die zwei Linien nachmessen: Beide müssen genau 100 mm lang sein.</p>
<svg width="120mm" height="9mm" viewBox="0 0 120 9"><path d="M1 1V7M101 1V7M1 4H101" stroke="#000" stroke-width="0.25" fill="none"/><text x="103" y="5.2" font-size="3.4">100 mm</text></svg>
<div class="platte" style="width:{b}mm;height:{h}mm"><svg class="hoch" width="6mm" height="102mm" viewBox="0 0 6 102"><path d="M1 1H5M1 101H5M3 1V101" stroke="#000" stroke-width="0.25" fill="none"/></svg>{bild}</div>
<p>Ansicht von oben, auf die Seite mit den Bauteilen. Schwarz sind die Lötstellen, weiß darin die Löcher.</p></section>'''


def chromium():
    for p in (os.environ.get('CHROMIUM'), '/opt/pw-browsers/chromium', shutil.which('chromium'), shutil.which('google-chrome')):
        if p and os.path.exists(p):
            return p
    sys.exit('Chromium fehlt: Pfad in CHROMIUM angeben')


if __name__ == '__main__':
    seiten = []
    with tempfile.TemporaryDirectory() as o:
        for k, (b, h) in GROESSE.items():
            pfad = os.path.join(HIER, 'kicad', f'homemy_{NAMEN[k].lower()}.kicad_pcb')
            subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--mode-single', '--page-size-mode', '2', '--exclude-drawing-sheet', '--black-and-white', '--drill-shape-opt', '2',
                            '--layers', 'F.Mask,F.Silkscreen,Edge.Cuts', '-o', o + '/p.svg', pfad], check=True, capture_output=True)
            with open(o + '/p.svg', encoding='utf-8') as f:
                bild = f.read()
            w, t = (float(v) for v in re.search(r'width="([\d.]+)mm" height="([\d.]+)mm"', bild).groups())
            if abs(w - b) > 0.1 or abs(t - h) > 0.1:
                sys.exit(f'{NAMEN[k]}: {w} x {t} mm, erwartet {b} x {h} mm')
            seiten.append(SEITE.format(name=NAMEN[k], b=b, h=h, bild=bild[bild.index('<svg'):]))
        with open(o + '/s.html', 'w', encoding='utf-8') as f:
            f.write('<!DOCTYPE html><meta charset="utf-8"><title>HomeMY Ladestation, Papierprobe</title><style>@page{size:A4 portrait;margin:0}body{margin:0;font-family:Arial,Helvetica,sans-serif}'
                    'section{box-sizing:border-box;height:296mm;padding:16mm 18mm;page-break-after:always}section:last-child{page-break-after:auto}h1{font-size:15pt;margin:0 0 2mm}p{font-size:9.5pt;margin:0 0 3mm}'
                    'svg{display:block;overflow:visible}.platte{position:relative;margin:2mm 0 5mm}.hoch{position:absolute;left:-9mm;top:-1mm}</style>' + ''.join(seiten))
        ziel = os.path.join(HIER, 'plaene', 'papierprobe.pdf')
        subprocess.run([chromium(), '--headless', '--no-sandbox', '--disable-gpu', '--no-pdf-header-footer', f'--print-to-pdf={ziel}', 'file://' + o + '/s.html'], check=True, capture_output=True, timeout=60)
    print(ziel)
