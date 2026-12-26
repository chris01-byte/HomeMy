#!/usr/bin/python3.12
"""Schmale Stellen im Kupfer der Leistungsnetze, unabhängig von der Engstellenprüfung in KiCad (L-04, A3-51).

Aufruf:  /usr/bin/python3.12 a3_engstellen.py <kicad-ordner> <ausgabe.json>

Warum: KiCad sucht Engstellen zwar selbst, entscheidet aber anhand der ersten zwei Elemente in der Nähe, welche
Regel gilt. Liegen dort Bahnen fremder Netze, bleibt eine Engstelle ohne Meldung. Dieses Skript arbeitet nur
mit dem Kupferbild: Je Leistungsnetz und Außenlage wird das Kupfer mit 0,05 mm gerastert. Was eine Kreisscheibe
von 1,0 mm Durchmesser nicht erreicht, ist schmaler als 1,0 mm. Diese Reste werden eingeteilt in
- Brücke: verbindet zwei breite Flächen; gemeldet wird die kleinere Seite mit ihren Pads,
- Ausläufer: hängt an einer breiten Fläche und ist länger als 0,3 mm (Stichleitung zu einem Pad),
- Insel: Kupfer des Netzes, das auf dieser Lage nirgends 1,0 mm breit ist.
Ecken breiter Flächen (kürzer als 0,3 mm) zählen nicht.
"""
import json
import sys
from collections import defaultdict

import numpy as np
import pcbnew
from scipy import ndimage as ndi

import a3_stromverteilung as S                                 # lädt die Platine aus sys.argv[1]

PX = S.FEIN
GRENZE = 1.0
R = GRENZE / 2 / PX - 0.5                                       # Scheibe in Bildpunkten; 1,0 mm breite Bahnen bleiben stehen
KLASSEN = ('PWR_BATTERY', 'PWR_SYS', 'PWR_MOTION', 'PWR_ARM')
LAGEN = (('F.Cu', pcbnew.F_Cu), ('B.Cu', pcbnew.B_Cu))
ACHT = np.ones((3, 3), bool)
KLEIN = 20.0                                                    # mm²: bis hier gilt eine breite Fläche als Pad oder Padgruppe


def netze():
    return sorted(str(n) for n, net in S.b.GetNetsByName().items() if net.GetNetClassName() in KLASSEN or
                  any(k in net.GetNetClassName() for k in KLASSEN))


def pads(net, lid):
    out = []
    for f in S.b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == net and p.IsOnLayer(lid):
                out.append((f.GetReference() + '.' + p.GetNumber(), S.mm(p.GetPosition().x), S.mm(p.GetPosition().y),
                            f.GetValue() + (' / ' + p.GetPinFunction() if p.GetPinFunction() else '')))
    return out


def vias(net):
    return [(S.mm(v.GetPosition().x), S.mm(v.GetPosition().y)) for v in S.b.GetTracks() if v.GetClass() == 'PCB_VIA' and v.GetNetname() == net]


def untersuche(net, ln, lid):
    voll = S.kupfer_fein(lid, net)
    if not voll.any():
        return []
    yy, xx = np.nonzero(voll)
    y0, y1, x0, x1 = max(yy.min() - 12, 0), yy.max() + 13, max(xx.min() - 12, 0), xx.max() + 13
    cu = voll[y0:y1, x0:x1]
    d_in = ndi.distance_transform_edt(cu)
    kern = d_in > R
    breit = (ndi.distance_transform_edt(~kern) <= R) & cu if kern.any() else np.zeros_like(cu)
    rest = cu & ~breit
    lb, nb = ndi.label(breit, structure=ACHT)
    lr, nr = ndi.label(rest, structure=ACHT)
    if nr == 0:
        return []
    fl_b = ndi.sum(breit, lb, index=np.arange(1, nb + 1)) * PX * PX if nb else np.array([])
    d_zu_breit = ndi.distance_transform_edt(~breit) if nb else np.full(cu.shape, 1e6)
    zelle = lambda x, y: (int(y / PX) - y0, int(x / PX) - x0)                     # noqa: E731
    in_b, in_r = defaultdict(list), defaultdict(list)
    for name, x, y, wert in pads(net, lid):
        r, c = zelle(x, y)
        if 0 <= r < cu.shape[0] and 0 <= c < cu.shape[1]:
            if lb[r, c]:
                in_b[int(lb[r, c])].append((name, wert))
            elif lr[r, c]:
                in_r[int(lr[r, c])].append((name, wert))
    via_b, via_r = defaultdict(int), defaultdict(int)
    for x, y in vias(net):
        r, c = zelle(x, y)
        if 0 <= r < cu.shape[0] and 0 <= c < cu.shape[1]:
            if lb[r, c]:
                via_b[int(lb[r, c])] += 1
            elif lr[r, c]:
                via_r[int(lr[r, c])] += 1
    out = []
    for i, sl in enumerate(ndi.find_objects(lr), start=1):
        if sl is None:
            continue
        gs = (slice(max(sl[0].start - 1, 0), sl[0].stop + 1), slice(max(sl[1].start - 1, 0), sl[1].stop + 1))
        m = lr[gs] == i
        nachbarn = sorted(set(np.unique(lb[gs][ndi.binary_dilation(m, structure=ACHT)]).tolist()) - {0})
        laenge = float(d_zu_breit[gs][m].max()) * PX
        flaeche = float(m.sum()) * PX * PX
        breite = 2 * float(d_in[gs][m].max()) * PX
        cy, cx = ndi.center_of_mass(m)
        ort = [round((cx + gs[1].start + x0) * PX, 2), round((cy + gs[0].start + y0) * PX, 2)]
        if len(nachbarn) >= 2:
            klein = min(nachbarn, key=lambda k: fl_b[k - 1])
            out.append({'art': 'Brücke', 'netz': net, 'lage': ln, 'ort_mm': ort, 'breite_mm': round(breite, 2), 'laenge_mm': round(2 * laenge, 2),
                        'kleine_seite': int(klein), 'kleine_seite_mm2': round(float(fl_b[klein - 1]), 2),
                        'kleine_seite_pads': in_b.get(klein, []), 'kleine_seite_vias': via_b.get(klein, 0),
                        'seiten_mm2': [round(float(fl_b[k - 1]), 1) for k in nachbarn], 'pads_in_engstelle': in_r.get(i, [])})
        elif len(nachbarn) == 1:
            if laenge >= 0.3:
                k = nachbarn[0]
                out.append({'art': 'Ausläufer', 'netz': net, 'lage': ln, 'ort_mm': ort, 'breite_mm': round(breite, 2), 'laenge_mm': round(laenge, 2),
                            'flaeche_mm2': round(flaeche, 2), 'pads': in_r.get(i, []), 'vias': via_r.get(i, 0),
                            'angrenzend_mm2': round(float(fl_b[k - 1]), 2), 'angrenzend_pads': in_b.get(k, []) if fl_b[k - 1] < KLEIN else [],
                            'angrenzend_vias': via_b.get(k, 0)})
        elif flaeche >= 0.05:
            out.append({'art': 'Insel', 'netz': net, 'lage': ln, 'ort_mm': ort, 'breite_mm': round(breite, 2), 'flaeche_mm2': round(flaeche, 2),
                        'pads': in_r.get(i, []), 'vias': via_r.get(i, 0)})
    return out


def abhaengig(stellen):
    """Pads, die nur über schmales Kupfer an ihrem Netz hängen, mit der schmalsten Stelle auf dem Weg."""
    d = {}

    def merke(pad, wert, s, weg):
        k = (pad, s['netz'], s['lage'])
        if k not in d or s['breite_mm'] < d[k]['breite_mm']:
            d[k] = {'pad': pad, 'bauteil': wert, 'netz': s['netz'], 'lage': s['lage'], 'breite_mm': s['breite_mm'], 'weg': weg, 'ort_mm': s['ort_mm']}

    for s in stellen:
        if s['art'] == 'Brücke' and s['kleine_seite_mm2'] < KLEIN and s['kleine_seite_vias'] == 0:
            for pad, wert in s['kleine_seite_pads'] + s['pads_in_engstelle']:     # ohne eigenes Via in der Fläche
                merke(pad, wert, s, 'Bahn zur Fläche')
        elif s['art'] == 'Ausläufer':
            for pad, wert in s['pads']:
                merke(pad, wert, s, 'Bahn zur Fläche')
            if s['angrenzend_mm2'] < KLEIN and s['angrenzend_vias'] == 0:        # ohne eigenes Via in der Fläche
                for pad, wert in s['angrenzend_pads']:
                    merke(pad, wert, s, 'Bahn und Via')
        elif s['art'] == 'Insel':
            for pad, wert in s['pads']:
                merke(pad, wert, s, 'nur Via')
    return sorted(d.values(), key=lambda e: (e['netz'], e['pad']))


def main():
    alle = []
    for net in netze():
        for ln, lid in LAGEN:
            e = untersuche(net, ln, lid)
            alle += e
            c = defaultdict(int)
            for x in e:
                c[x['art']] += 1
            print(f'{net:16s} {ln}: ' + (', '.join(f'{k} {v}' for k, v in sorted(c.items())) or 'nichts'), flush=True)
    ab = abhaengig(alle)
    gross = [s for s in alle if s['art'] == 'Brücke' and s['kleine_seite_mm2'] >= KLEIN]
    nur_via = sum(1 for s in alle if (s['art'] == 'Insel' and not s['pads']) or
                  (s['art'] == 'Ausläufer' and not s['pads'] and not s['angrenzend_pads']))
    json.dump({'grenze_mm': GRENZE, 'bildpunkt_mm': PX, 'netze': netze(), 'stellen_gesamt': len(alle),
               'nur_via_oder_stichbahn_ohne_pad': nur_via, 'bruecken_zwischen_grossen_flaechen': gross,
               'pads_an_schmalem_kupfer': ab, 'stellen': alle}, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(alle), 'Stellen;', nur_via, 'nur Via oder Stichbahn ohne Pad;', len(gross), 'Brücken zwischen großen Flächen;',
          len(ab), 'Pads an schmalem Kupfer')
    for e in ab:
        print(f"  {e['pad']:8s} {e['netz']:15s} {e['lage']} {e['breite_mm']:.2f} mm  {e['weg']:16s} {e['bauteil'][:44]}")


if __name__ == '__main__':
    main()
