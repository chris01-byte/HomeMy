#!/usr/bin/python3
"""Masseführung und Kupferinseln der Leistungsnetze von A4 (A4-25).

Aufruf:  /usr/bin/python3 a4_masse.py [--kicad <ordner>] [--bericht <name>]

1. Prüfgruppe BATT_N_BEZUG: Bahnen und Vias dieser Gruppe dürfen schmal sein, weil sie nur Bezugs- und Signalmassen führen.
   Welche Lötflächen daran hängen dürfen, steht in ERLAUBT; jede andere (Schutzdiode, Kühlfläche, Abblockelko) ist ein Fehler.
2. Kühlflächen von U3 und U4: mindestens sechs Vias, alle an der Minusfläche auf In2.
3. Jede gefüllte Kupferinsel der Leistungsnetze mit Fläche, Zahl der Vias und Bohrungen und angeschlossenen Lötflächen.
   Fehler: eine Insel mit Lötflächen von Schutz-, Stütz- oder Leistungsteilen (LAST) hat weniger als zwei Vias 0,8 mm.
   Zur Ansicht werden Inseln ab 5 mm² ohne Lötfläche genannt, die nur an einem einzigen Via hängen.
"""
import argparse
import json
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
A4 = os.path.abspath(os.path.join(HERE, '..'))
LAGEN = {'F': pcbnew.F_Cu, 'In1': pcbnew.In1_Cu, 'In2': pcbnew.In2_Cu, 'B': pcbnew.B_Cu}
NETZE = ['ARM_L_N', 'ARM_R_N', 'BATT_FUSED_P', 'BATT_N', 'BATT_SENSED_P', 'MAIN_COMMON', 'MOTION_BUS_P', 'MOTION_COMMON', 'MOTION_SENSED_P',
         'SYS_BUS_P', 'SYS_BUS_DAMP', 'CHOPPER_N', 'CHOP_DRAIN', 'PC_BUCK_IN_P', 'LOGIC_BUCK_IN_P']
# Schutz-, Stütz- und Leistungsteile, deren Strom nicht über ein einzelnes Via laufen darf
LAST = ['D1', 'D2', 'D404', 'D405', 'D406', 'D501', 'D502', 'C408', 'C409', 'C410', 'C501', 'R501', 'C504', 'C22', 'C27', 'D60', 'D61', 'Q40', 'RSH1', 'RSH2',
        *(f'Q{i}' for i in range(1, 11))]
# Bezugs- und Signalmassen, deren Rückstrom im Bereich weniger Milliampere bleibt (Ausnahme U1/U2: Gatestromspitzen)
ERLAUBT = {
    'U1': 'Steuerbaustein Hauptschalter', 'U2': 'Steuerbaustein Motion-Schalter', 'U5': 'Fehlerlogik Motion', 'U3.8': 'Signalmasse, Strom über Kühlfläche',
    'U4.8': 'Signalmasse, Strom über Kühlfläche', 'U4.25': 'Brücke zu Pin 8, Strom über sechs eigene Vias', 'Q11': 'Temperaturdiode an U2, 0,2 mA'}


def mm(v):
    return v / 1e6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kicad', default=os.path.join(A4, 'kicad'))
    ap.add_argument('--bericht')
    a = ap.parse_args()
    b = pcbnew.LoadBoard(os.path.join(a.kicad, 'HomeMy_PMU_RevA.kicad_pcb'))
    fehler, res = [], {}
    pads = [(f.GetReference(), q) for f in b.GetFootprints() for q in f.Pads() if q.GetNumber() and q.IsOnCopperLayer()]
    vias = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
    klein = {}                                       # Bauform bis 1206: Widerstände und Kondensatoren an Bezugspunkten
    for f in b.GetFootprints():
        n = str(f.GetFPID().GetLibItemName())
        klein[f.GetReference()] = f.GetReference()[0] in 'RC' and any(k in n for k in ('0603', '0805', '1206'))
    # --- 1. Gruppe
    gr = [g for g in b.Groups() if g.GetName() == 'BATT_N_BEZUG']
    an = {}
    if len(gr) != 1:
        fehler.append(f'Gruppe BATT_N_BEZUG {len(gr)}-mal vorhanden')
    else:
        for it in gr[0].GetItems():
            if it.GetNetname() != 'BATT_N':
                fehler.append(f'Gruppe BATT_N_BEZUG enthält {it.GetNetname()} bei ({mm(it.GetPosition().x):.2f}, {mm(it.GetPosition().y):.2f})')
            for ref, q in pads:
                if q.GetNetname() == 'BATT_N' and it.GetClass() != 'PCB_VIA' and q.IsOnLayer(it.GetLayer()) and (q.HitTest(it.GetStart()) or q.HitTest(it.GetEnd())):
                    an.setdefault(f'{ref}.{q.GetNumber()}', 0)
                    an[f'{ref}.{q.GetNumber()}'] += 1
        for k in sorted(an):
            ref = k.split('.')[0]
            if not (klein.get(ref) or ref in ERLAUBT or k in ERLAUBT) or ref in LAST and ref not in ('C22', 'C27'):
                fehler.append(f'Bezugsmasse: {k} gehört nicht an eine schmale Bezugsbahn')
    res['bezugsmasse'] = {'stuecke': len(list(gr[0].GetItems())) if gr else 0, 'loetflaechen': sorted(an)}
    # --- 2. Kühlflächen
    res['kuehlflaechen'] = {}
    for ref in ('U3', 'U4'):
        ep = [q for r, q in pads if r == ref and q.GetNumber() == '25'][0]
        n = [v for v in vias if v.GetNetname() == 'BATT_N' and ep.HitTest(v.GetPosition())]
        drin = [v for v in n if any(z.GetNetname() == 'BATT_N' and z.IsOnLayer(pcbnew.In2_Cu) and not z.GetIsRuleArea() and
                                    z.HitTestFilledArea(pcbnew.In2_Cu, v.GetPosition(), pcbnew.FromMM(0.4)) for z in b.Zones())]
        res['kuehlflaechen'][ref] = {'vias': len(n), 'an_in2': len(drin)}
        if len(drin) < 6:
            fehler.append(f'{ref}: nur {len(drin)} Vias der Kühlfläche an der Minusfläche auf In2')
    # --- 3. Inseln
    res['inseln'] = []
    for net in NETZE:
        for name, l in LAGEN.items():
            poly = pcbnew.SHAPE_POLY_SET()
            for z in b.Zones():
                if not z.GetIsRuleArea() and z.GetNetname() == net and z.IsOnLayer(l):
                    poly.Append(z.GetFilledPolysList(l))
            if not poly.OutlineCount():
                continue
            poly.Simplify()
            for i in range(poly.OutlineCount()):
                eins = pcbnew.SHAPE_POLY_SET(poly.UnitSet(i))
                fl = eins.Area() / 1e12
                nv = [v for v in vias if v.GetNetname() == net and eins.Collide(v.GetPosition(), pcbnew.FromMM(0.05))]
                gross = sum(1 for v in nv if mm(v.GetWidth(pcbnew.F_Cu)) >= 0.8)
                p = sorted({r for r, q in pads if q.GetNetname() == net and q.IsOnLayer(l) and eins.Collide(q.GetPosition(), pcbnew.FromMM(0.05))}, key=lambda r: (r.rstrip('0123456789'), r))
                loch = sum(1 for r, q in pads if q.GetNetname() == net and q.GetDrillSize().x > 0 and eins.Collide(q.GetPosition(), pcbnew.FromMM(0.4 + mm(q.GetSize().x) / 2)))
                c = eins.BBox()
                e = {'netz': net, 'lage': name, 'flaeche_mm2': round(fl, 1), 'vias_08': gross, 'vias_06': len(nv) - gross, 'bohrungen': loch, 'bauteile': p,
                     'bereich_mm': [round(mm(c.GetX()), 1), round(mm(c.GetY()), 1), round(mm(c.GetRight()), 1), round(mm(c.GetBottom()), 1)]}
                res['inseln'].append(e)
                last = [r for r in p if r in LAST]
                if last and gross + loch < 2 and len(p) < 2:
                    fehler.append(f'Insel {net} {name} {e["bereich_mm"]} mit {last}: {gross} Vias 0,8 mm und {loch} Bohrungen')
    res['fehler'] = fehler
    res['einzeln_angebunden'] = [e for e in res['inseln'] if not e['bauteile'] and e['vias_08'] + e['vias_06'] + e['bohrungen'] == 1 and e['flaeche_mm2'] >= 5]
    for n in NETZE:
        for name in LAGEN:
            k = [e for e in res['inseln'] if e['netz'] == n and e['lage'] == name]
            if k:
                print(f"{n:16s} {name:3s} {len(k)} Inseln: " + ', '.join(f"{e['flaeche_mm2']:.0f} mm² ({e['vias_08']}+{e['vias_06']} Vias, {e['bohrungen']} Bohr.)" for e in sorted(k, key=lambda e: -e['flaeche_mm2'])[:7]))
    print('Inseln an nur einem Via:', [(e['netz'], e['lage'], e['flaeche_mm2'], e['bereich_mm']) for e in res['einzeln_angebunden']] or 'keine')
    print('Kühlflächen:', res['kuehlflaechen'])
    print('Bezugsmasse:', res['bezugsmasse']['stuecke'], 'Stücke an', len(an), 'Lötflächen:', ' '.join(sorted(an)))
    print('FEHLER:', fehler or 'keine')
    if a.bericht:
        os.makedirs(os.path.join(A4, 'reports'), exist_ok=True)
        with open(os.path.join(A4, 'reports', a.bericht + '.json'), 'w', encoding='utf-8') as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
            fh.write('\n')
    sys.stdout.flush()
    os._exit(1 if fehler else 0)


if __name__ == '__main__':
    main()
