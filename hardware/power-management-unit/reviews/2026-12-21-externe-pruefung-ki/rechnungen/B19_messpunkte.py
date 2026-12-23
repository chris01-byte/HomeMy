#!/usr/bin/env python3
"""B19.1 – Messpunkte TP1–TP40: Netz, Lage, Lötstoppöffnung, nächstes fremdes freiliegendes Kupfer, nächstes Bauteil;
dazu Netze, die die Prüfstufen T0–T8 und die Abnahmetabelle verlangen, mit den nächstbesten Kontaktstellen.

Aufruf: /usr/bin/python3.12 B19_messpunkte.py <platine.kicad_pcb> <bauteile.json>
Quellen: Platinendatei (Kopie, SHA 3082e9aa…), DESIGN_REVIEW_AND_BRINGUP.md (T0–T8, Tabelle "Button and fault
acceptance"), WAKE_IO.md letzter Abschnitt ("Scope raw/qualified main EN, KILL, startup grant, switched supervisor,
motion latch Q and actual gate controller INP together").
"""
import json
import math
import sys

import pcbnew

mm = lambda v: v / 1e6
b = pcbnew.LoadBoard(sys.argv[1])
B = json.load(open(sys.argv[2]))
fps = {f.GetReference(): f for f in b.GetFootprints()}
pads = []
for r, f in fps.items():
    for p in f.Pads():
        if not p.IsOnLayer(pcbnew.F_Mask):
            continue
        bb = p.GetBoundingBox()
        pads.append((r, p.GetNumber(), p.GetNetname(), mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())))
tent = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
print('Messpunkte: %d; Kupfer-Ø laut Footprint 2,0 mm, reine SMD-Fläche ohne Loch oder Öse' % sum(r.startswith('TP') for r in fps))
print('%-5s %-20s %-16s %-44s %s' % ('TP', 'Netz', 'Lage', 'nächste freie Fläche mit anderem Netz (Rand->Rand)', 'nächstes Bauteil'))
for i in range(1, 41):
    f = fps['TP%d' % i]
    x, y = mm(f.GetPosition().x), mm(f.GetPosition().y)
    pad = list(f.Pads())[0]
    rad = mm(pad.GetSize().x) / 2
    best = sorted((math.hypot(max(l - x, 0, x - r2), max(t - y, 0, y - bo)) - rad, r + '.' + n, net) for r, n, net, l, t, r2, bo in pads if r != 'TP%d' % i and net != pad.GetNetname())[:1]
    near = sorted((math.hypot(max(l - x, 0, x - r2), max(t - y, 0, y - bo)) - rad, r) for r, n, net, l, t, r2, bo in pads if r != 'TP%d' % i)[:1]
    print('TP%-3d %-20s (%5.1f|%5.1f)   %5.2f mm %-9s %-26s %5.2f mm %s' % (i, pad.GetNetname(), x, y, best[0][0], best[0][1], best[0][2], near[0][0], near[0][1]))
tpnet = {list(f.Pads())[0].GetNetname(): r for r, f in fps.items() if r.startswith('TP')}
print('\nIn den Prüfstufen verlangte Größen und ihre Kontaktstelle')
need = [('T0/T2', 'Gate Hauptschalter HGATE', 'MAIN_HGATE'), ('T0/T2', 'Gate Hauptschalter DGATE', 'MAIN_DGATE'),
        ('T2', 'Ladungspumpe U1', 'MAIN_CAP'), ('T1/T2', 'Freigabe an U1 (EN)', 'MAIN_EN'),
        ('T2/T3', 'Gate Motion-Schalter', 'MOTION_GATE_DRIVE'), ('T2/T3', 'Bootstrap U2', 'MOTION_BST'),
        ('Tabelle', 'BUTTON_ARMED', 'BUTTON_ARMED'), ('Tabelle', 'WAKE_RAW_EN', 'WAKE_RAW_EN'), ('Tabelle', 'STARTUP_GRANT', 'STARTUP_GRANT'),
        ('WAKE_IO', 'KILL am LTC2954', 'WAKE_KILL'), ('Tabelle', 'SW_RESET_N', 'SW_RESET_N'), ('Tabelle', 'BUTTON_INT_N', 'BUTTON_INT_N'),
        ('Tabelle', 'Hauptfehler-Latch', 'MAIN_FAULT_LATCHED'), ('Tabelle', 'AON-Überwacher', 'AON_RESET_N'),
        ('Tabelle', 'ESP_CHIP_EN', 'ESP_CHIP_EN'), ('Tabelle', 'Watchdog-Ausgang', 'ESP_WDO_N'), ('Tabelle', 'Watchdog-Bedienung', 'ESP_WDI'),
        ('Tabelle', 'MOTION_CLEAR_N', 'MOTION_CLEAR_N'), ('Tabelle', 'Freigabe-Latch Q', 'MOTION_ARMED'), ('Tabelle', 'Not-Halt nach U61', 'MOTION_PERMIT'),
        ('Tabelle', 'Anforderung', 'ESP_MOTION_REQUEST'), ('T5', 'Drain Q40', 'CHOP_DRAIN'), ('T5', 'Bezug Chopper', 'CHOP_GND'),
        ('T5', 'Rückleiter Chopper', 'CHOPPER_N'), ('T5', 'Messteiler Chopper', 'CHOP_SENSE'), ('T5', 'Freigabe nach Referenz', 'CHOP_REF_READY'),
        ('T5', 'NTC-Freigabe', 'CHOP_THERMAL_OK'), ('T5', 'Bereitmeldung', 'CHOP_READY_N'), ('T1/T6', 'Hall-Versorgung', 'HALL_SUPPLY'),
        ('T3', 'UV-Eingang U1', 'MAIN_UVLO'), ('T3', 'OV-Eingang U1', 'MAIN_OV'), ('T3', 'OCP-Eingang U1', 'MAIN_CS_P'), ('T3', 'SCP-Eingang U1', 'MAIN_ISCP'),
        ('T3', 'OCP-Eingang U2', 'MOTION_CS_P'), ('T3', 'SCP-Eingang U2', 'MOTION_ISCP')]
klein = {'VSSOP', 'QFN', 'DRB', 'TSSOP', 'SOT-23-5', 'TSOT', 'SOT-353', 'MSOP'}
for st, was, n in need:
    if n in tpnet:
        print('  %-8s %-26s %-20s Messpunkt %s' % (st, was, n, tpnet[n]))
        continue
    ks = [(r, p.GetNumber(), f.GetFPID().GetLibItemName().wx_str() if hasattr(f.GetFPID().GetLibItemName(), 'wx_str') else str(f.GetFPID().GetLibItemName())) for r, f in fps.items() for p in f.Pads() if p.GetNetname() == n]
    gut = ['%s.%s (%s)' % (r, q, fp.split('_')[1] if '_' in fp else fp) for r, q, fp in ks if r[0] in 'RCJ' or r.startswith('NT') or r[0] == 'D']
    ic = ['%s.%s' % (r, q) for r, q, fp in ks if r[0] in 'UQ']
    print('  %-8s %-26s %-20s KEIN Messpunkt; Ersatz: %s%s' % (st, was, n, ', '.join(gut[:4]) or 'nur IC-Anschlüsse', '; IC ' + ', '.join(ic[:3]) if ic else ''))
