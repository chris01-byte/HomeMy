#!/usr/bin/env python3
"""Gegenprüfung der Fertigungsdaten mit einem zweiten Programm (gerbv).

Aufruf:  python3 a3_gerber_gegenpruefung.py <a3-ordner> <bericht.json>

Braucht pcbnew, numpy, Pillow und das Programm gerbv (Paket "gerbv"). Die Platine wird nicht verändert.

1. Jede Gerber-Datei wird von gerbv gelesen und mit 0,025 mm je Bildpunkt gezeichnet. Dagegen steht die Form
   derselben Lage, die pcbnew aus der Platinendatei berechnet. Gemeldet wird, was um mehr als die Toleranz
   (zwei Bildpunkte, 0,05 mm) fehlt oder zu viel ist.
2. Die Bohrdateien werden unabhängig von KiCad gelesen und Loch für Loch (Ort und Durchmesser) mit der Platine
   verglichen. Die Bohrdatei rundet auf 0,001 mm; bis 0,002 mm Lageunterschied gilt als gleich.
3. Die Positionsdatei der Bestückung wird gelesen und Bauteil für Bauteil mit der Platine verglichen.
4. Prüfungen nur an den Fertigungsdateien: Jedes metallisierte Loch sitzt auf Kupfer der Außenlagen, um die
   nicht metallisierten Löcher ist kein Kupfer, jede Pastenöffnung liegt in einer Öffnung der Lötstoppmaske.
"""
import csv
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
import pcbnew
from PIL import Image, ImageDraw, ImageFilter

Image.MAX_IMAGE_PIXELS = None
A3 = Path(sys.argv[1]).resolve()
BERICHT = Path(sys.argv[2])
DPI, TOL, RAND = 1016, 2, 2.0
PX = 25.4 / DPI
X0, Y0, W, H = -RAND, -RAND, 280 + 2 * RAND, 260 + 2 * RAND
NX, NY = int(round(W / PX)), int(round(H / PX))
GERBER = A3 / 'manufacturing' / 'DRAFT_NOT_RELEASED' / 'gerbers'
BOHR = A3 / 'manufacturing' / 'DRAFT_NOT_RELEASED' / 'drill'
NAME = 'HomeMy_PMU_RevA'
LAGEN = [('F_Cu', 'gtl', pcbnew.F_Cu), ('In1_Cu', 'g1', pcbnew.In1_Cu), ('In2_Cu', 'g2', pcbnew.In2_Cu), ('B_Cu', 'gbl', pcbnew.B_Cu),
         ('F_Mask', 'gts', pcbnew.F_Mask), ('B_Mask', 'gbs', pcbnew.B_Mask), ('F_Paste', 'gtp', pcbnew.F_Paste),
         ('B_Paste', 'gbp', pcbnew.B_Paste), ('F_Silkscreen', 'gto', pcbnew.F_SilkS), ('B_Silkscreen', 'gbo', pcbnew.B_SilkS),
         ('Edge_Cuts', 'gm1', pcbnew.Edge_Cuts)]
PCB = A3 / 'kicad' / (NAME + '.kicad_pcb')
b = pcbnew.LoadBoard(str(PCB))
mm = lambda v: v / 1e6                                         # noqa: E731


def gerbv_bild(datei, tmp):
    ziel = Path(tmp) / (Path(datei).name + '.png')
    r = subprocess.run(['gerbv', '-x', 'png', '-D', str(DPI), f'--origin={X0 / 25.4:.5f}x{-(Y0 + H) / 25.4:.5f}',
                        f'--window_inch={(W + 0.01) / 25.4:.5f}x{(H + 0.01) / 25.4:.5f}', '-B', '0', '-b', '#000000',
                        '-f', '#ffffffff', '-o', str(ziel), str(datei)], capture_output=True, text=True)
    meld = Counter(re.sub(r'( at line \d+.*| file ".*?")', '', re.sub(r'^.*?\*\*: (\d\d:\d\d:\d\d\.\d+: )?', '', z)).strip()
                   for z in (r.stdout + r.stderr).splitlines() if 'CRITICAL' in z or 'WARNING' in z or 'rror' in z)
    if r.returncode != 0 or not ziel.exists():
        raise RuntimeError(f'gerbv scheitert an {Path(datei).name}: {(r.stdout + r.stderr)[-300:]}')
    a = np.array(Image.open(ziel).convert('L')) > 127
    ziel.unlink()
    if a.shape != (NY, NX):
        raise RuntimeError(f'Bildgröße {a.shape} statt {(NY, NX)}')
    return a, dict(meld)


def soll_bild(lid):
    """Form der Lage laut pcbnew (Flächen, Bahnen, Pads mit Masken- und Pastenzugabe, Grafik, Text)."""
    ps = pcbnew.SHAPE_POLY_SET()
    b.ConvertBrdLayerToPolygonalContours(lid, ps)
    ps.Simplify()
    img = Image.new('L', (NX, NY), 0)
    d = ImageDraw.Draw(img)
    pl = []
    px = lambda o: [((mm(o.CPoint(k).x) - X0) / PX, (mm(o.CPoint(k).y) - Y0) / PX) for k in range(o.PointCount())]   # noqa: E731
    for i in range(ps.OutlineCount()):
        pl.append((abs(ps.Outline(i).Area()), px(ps.Outline(i)), 255))
        for h in range(ps.HoleCount(i)):
            pl.append((abs(ps.Hole(i, h).Area()), px(ps.Hole(i, h)), 0))
    for _, pts, c in sorted(pl, key=lambda q: -q[0]):            # große zuerst: Inseln in Löchern bleiben stehen
        if len(pts) >= 3:
            d.polygon(pts, fill=c)
    return np.array(img) > 127


def weiten(a, n):
    return np.array(Image.fromarray(a.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(2 * n + 1))) > 127


def stellen(m, n=8):
    """Die Millimeterfelder mit den meisten abweichenden Bildpunkten."""
    yy, xx = np.nonzero(m)
    if len(yy) == 0:
        return []
    c = Counter(zip((xx * PX + X0).astype(int).tolist(), (yy * PX + Y0).astype(int).tolist()))
    return [{'x_mm': x, 'y_mm': y, 'bildpunkte': k} for (x, y), k in c.most_common(n)]


def vergleich(ist, soll):
    fehlt, zuviel = soll & ~weiten(ist, TOL), ist & ~weiten(soll, TOL)
    return {'flaeche_gerber_mm2': round(float(ist.sum()) * PX * PX, 1), 'flaeche_platine_mm2': round(float(soll.sum()) * PX * PX, 1),
            'fehlt_bildpunkte': int(fehlt.sum()), 'zuviel_bildpunkte': int(zuviel.sum()),
            'fehlt_stellen': stellen(fehlt), 'zuviel_stellen': stellen(zuviel)}


def excellon(datei):
    """Liest Werkzeuge und Treffer einer Bohrdatei; gibt [(x, y, durchmesser)] in mm, y wie in KiCad (nach unten)."""
    werkzeug, akt, out, metrisch = {}, None, [], False
    for z in Path(datei).read_text().splitlines():
        z = z.strip()
        if z == 'METRIC' or z.startswith('METRIC,'):
            metrisch = True
        m = re.fullmatch(r'T(\d+)C([\d.]+)', z)
        if m:
            werkzeug[int(m.group(1))] = float(m.group(2))
            continue
        m = re.fullmatch(r'T(\d+)', z)
        if m:
            akt = int(m.group(1))
            continue
        m = re.fullmatch(r'X(-?[\d.]+)Y(-?[\d.]+)', z)
        if m:
            out.append((round(float(m.group(1)), 3), round(-float(m.group(2)), 3), werkzeug[akt]))
        elif z.startswith(('G85', 'G00', 'G01', 'M15')):
            raise RuntimeError(f'Langloch oder Fräsweg in {Path(datei).name}: wird hier nicht ausgewertet')
    if not metrisch:
        raise RuntimeError(f'{Path(datei).name} ist nicht metrisch')
    return out


def platinen_loecher():
    pth, npth = [], []
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            pth.append((round(mm(t.GetPosition().x), 3), round(mm(t.GetPosition().y), 3), round(mm(t.GetDrill()), 3)))
    for f in b.GetFootprints():
        for p in f.Pads():
            dr = p.GetDrillSize()
            if dr.x <= 0:
                continue
            if dr.x != dr.y:
                raise RuntimeError(f'Langloch an {f.GetReference()}.{p.GetNumber()}')
            e = (round(mm(p.GetPosition().x), 3), round(mm(p.GetPosition().y), 3), round(mm(dr.x), 3))
            (npth if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else pth).append(e)
    return pth, npth


def paaren(dat, pla, tol=0.002):
    """Gleicht zwei Lochlisten ab: erst genau, den Rest über den nächsten Nachbarn gleichen Durchmessers."""
    cd, cp = Counter(dat), Counter(pla)
    rd, rp = list((cd - cp).elements()), list((cp - cd).elements())
    groesste = 0.0
    for e in list(rd):
        kand = [q for q in rp if q[2] == e[2] and math.hypot(q[0] - e[0], q[1] - e[1]) <= tol]
        if kand:
            q = min(kand, key=lambda k: math.hypot(k[0] - e[0], k[1] - e[1]))
            groesste = max(groesste, math.hypot(q[0] - e[0], q[1] - e[1]))
            rd.remove(e)
            rp.remove(q)
    return rd, rp, len(dat) - len((cd - cp)) - sum((cd - cp).values()) + len((cd - cp)), groesste


def positionen():
    """Positionsdatei gegen die Platine: Ort, Drehung, Seite; und ob genau die SMD-Bauteile genannt sind."""
    zeilen = list(csv.DictReader((A3 / 'manufacturing' / 'DRAFT_NOT_RELEASED' / 'ENTWURF_SMD_positionen.csv').open(encoding='utf-8')))
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    falsch = []
    for z in zeilen:
        f = fps.get(z['Ref'])
        if f is None:
            falsch.append(z['Ref'] + ': nicht auf der Platine')
            continue
        dx, dy = float(z['PosX']) - mm(f.GetPosition().x), -float(z['PosY']) - mm(f.GetPosition().y)
        dw = (float(z['Rot']) - f.GetOrientationDegrees() + 180) % 360 - 180
        seite = 'bottom' if f.IsFlipped() else 'top'
        if abs(dx) > 0.001 or abs(dy) > 0.001 or abs(dw) > 0.01 or z['Side'] != seite:
            falsch.append(f"{z['Ref']}: dx {dx:.4f} dy {dy:.4f} Drehung {dw:.2f} Seite {z['Side']}/{seite}")
    smd = {r for r, f in fps.items() if f.GetAttributes() & pcbnew.FP_SMD and not f.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_POS_FILES}
    leer = {r for r in smd if fps[r].IsDNP()}                     # unbestückte Plätze stehen nicht in der Datei
    ist = {z['Ref'] for z in zeilen}
    return {'zeilen': len(zeilen), 'abweichend': falsch, 'nur_in_datei': sorted(ist - (smd - leer)),
            'nur_auf_platine': sorted(smd - leer - ist), 'unbestueckt_nicht_in_datei': sorted(leer - ist)}


def main():
    erg = {'pruefung': 'Gegenprüfung der Fertigungsdaten mit gerbv', 'pcb': str(PCB.relative_to(A3)),
           'pcb_sha256': hashlib.sha256(PCB.read_bytes()).hexdigest(),
           'gerbv_version': subprocess.run(['dpkg-query', '-W', '-f', '${Version}', 'gerbv'], capture_output=True, text=True).stdout,
           'kicad_version': pcbnew.GetBuildVersion(), 'bildpunkt_mm': PX, 'toleranz_mm': TOL * PX, 'lagen': {}}
    bild = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, endung, lid in LAGEN:
            datei = GERBER / f'{NAME}-{name}.{endung}'
            ist, meld = gerbv_bild(datei, tmp)
            v = vergleich(ist, soll_bild(lid))
            v['datei'], v['meldungen_gerbv'] = str(datei.relative_to(A3)), meld
            erg['lagen'][name] = v
            if name in ('F_Cu', 'In1_Cu', 'In2_Cu', 'B_Cu', 'F_Mask', 'B_Mask', 'F_Paste', 'B_Paste', 'Edge_Cuts'):
                bild[name] = ist
            print(f"{name:13s} Gerber {v['flaeche_gerber_mm2']:9.1f} mm²  Platine {v['flaeche_platine_mm2']:9.1f} mm²  "
                  f"fehlt {v['fehlt_bildpunkte']:7d}  zuviel {v['zuviel_bildpunkte']:7d}  Meldungen {sum(meld.values())}", flush=True)
    # --- Bohrdateien ------------------------------------------------------------------------------------------------
    pth_d, npth_d = excellon(BOHR / f'{NAME}-PTH.drl'), excellon(BOHR / f'{NAME}-NPTH.drl')
    pth_p, npth_p = platinen_loecher()
    bohr = {}
    for art, dat, pla in (('metallisiert', pth_d, pth_p), ('nicht_metallisiert', npth_d, npth_p)):
        rd, rp, _, groesste = paaren(dat, pla)
        bohr[art] = {'in_datei': len(dat), 'auf_platine': len(pla), 'nur_in_datei': len(rd), 'nur_auf_platine': len(rp),
                     'groesste_lageabweichung_mm': round(groesste, 4), 'beispiele': [list(e) for e in (rd + rp)[:10]],
                     'durchmesser_mm': {str(k): v for k, v in sorted(Counter(d for _, _, d in dat).items())}}
        print(f"Bohrungen {art}: Datei {len(dat)}, Platine {len(pla)}, nur Datei {len(rd)}, nur Platine {len(rp)}, "
              f"größte Lageabweichung {groesste * 1000:.1f} µm", flush=True)
    erg['bohrungen'] = bohr
    pos = positionen()
    erg['positionsdatei'] = pos
    print(f"Positionsdatei: {pos['zeilen']} Zeilen, abweichend {len(pos['abweichend'])}, nur Datei {len(pos['nur_in_datei'])}, "
          f"nur Platine {len(pos['nur_auf_platine'])}", flush=True)
    # --- Prüfungen nur an den Fertigungsdateien -----------------------------------------------------------------------
    pix = lambda x, y: (int((y - Y0) / PX), int((x - X0) / PX))                # noqa: E731
    ohne = {ln: 0 for ln in ('F_Cu', 'B_Cu')}
    for x, y, _ in pth_d:
        r, c = pix(x, y)
        for ln in ohne:
            ohne[ln] += 0 if bild[ln][r, c] else 1
    kupfer_an_npth = 0
    for x, y, dm in npth_d:
        r, c = pix(x, y)
        n = int((dm / 2 + 0.2) / PX)
        yy, xx = np.ogrid[-n:n + 1, -n:n + 1]
        kreis = yy * yy + xx * xx <= n * n
        for ln in ('F_Cu', 'In1_Cu', 'In2_Cu', 'B_Cu'):
            kupfer_an_npth += int((bild[ln][r - n:r + n + 1, c - n:c + n + 1] & kreis).sum() > 0)
    paste = {}
    for s in ('F', 'B'):
        frei = bild[s + '_Paste'] & ~weiten(bild[s + '_Mask'], TOL)
        paste[s] = {'bildpunkte_ausserhalb_der_maskenoeffnung': int(frei.sum()), 'stellen': stellen(frei)}
    yy, xx = np.nonzero(bild['Edge_Cuts'])
    umriss = [round(float(v), 3) for v in (xx.min() * PX + X0, yy.min() * PX + Y0, (xx.max() + 1) * PX + X0, (yy.max() + 1) * PX + Y0)]
    kupfer_draussen = sum(int(bild[ln][:, :int(RAND / PX)].sum() + bild[ln][:, -int(RAND / PX):].sum() + bild[ln][:int(RAND / PX), :].sum()
                              + bild[ln][-int(RAND / PX):, :].sum()) for ln in ('F_Cu', 'In1_Cu', 'In2_Cu', 'B_Cu'))
    erg['nur_fertigungsdateien'] = {'metallisierte_loecher_ohne_kupfer': ohne, 'npth_mit_kupfer_im_umkreis_0_2_mm': kupfer_an_npth,
                                    'paste_in_maske': paste, 'umriss_aussenkante_mm': umriss,
                                    'kupfer_ausserhalb_des_umrisses_bildpunkte': kupfer_draussen}
    print('Löcher ohne Kupfer', ohne, '| NPTH mit Kupfer', kupfer_an_npth, '| Paste außerhalb Maske',
          {s: p['bildpunkte_ausserhalb_der_maskenoeffnung'] for s, p in paste.items()}, '| Umriss', umriss,
          '| Kupfer außerhalb', kupfer_draussen, flush=True)
    job = json.loads((GERBER / f'{NAME}-job.gbrjob').read_text())
    erg['jobdatei'] = {'lagen_genannt': len(job.get('FilesAttributes', [])),
                       'groesse_mm': [job['GeneralSpecs']['Size']['X'], job['GeneralSpecs']['Size']['Y']],
                       'lagenzahl': job['GeneralSpecs'].get('LayerNumber'), 'dicke_mm': job['GeneralSpecs'].get('BoardThickness')}
    ok = (all(v['fehlt_bildpunkte'] == 0 and v['zuviel_bildpunkte'] == 0 for v in erg['lagen'].values())
          and all(v['nur_in_datei'] == 0 and v['nur_auf_platine'] == 0 for v in bohr.values())
          and not any(ohne.values()) and kupfer_an_npth == 0 and kupfer_draussen == 0
          and all(p['bildpunkte_ausserhalb_der_maskenoeffnung'] == 0 for p in paste.values())
          and not pos['abweichend'] and not pos['nur_in_datei'] and not pos['nur_auf_platine'])
    erg['ohne_abweichung'] = bool(ok)
    BERICHT.write_text(json.dumps(erg, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('ohne Abweichung' if ok else 'ABWEICHUNGEN – siehe Bericht')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
