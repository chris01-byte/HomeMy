#!/usr/bin/python3.12
"""B19X (Gegenprüfung B19): Messpunkte mit Netz, Lage, Lochung, nächster freiliegender Kupferfläche (Pad mit Lötstoppöffnung) eines fremden Netzes;
Suche nach Messpunkten für die in den Prüfunterlagen verlangten Signale.  Quelle: Platinendatei."""
import math, sys
sys.dont_write_bytecode = True
import pcbnew
b = pcbnew.LoadBoard('A/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb')
mm = 1e6
pads = []
for f in b.GetFootprints():
    for p in f.Pads():
        if p.IsOnLayer(pcbnew.F_Mask) and p.IsOnLayer(pcbnew.F_Cu):
            pads.append((f.GetReference(), p.GetNumber(), p.GetNetname(), p, p.GetEffectivePolygon(pcbnew.F_Cu)))
tp = {f.GetReference(): f for f in b.GetFootprints() if f.GetReference().startswith('TP') and f.GetReference()[2:].isdigit()}
print('%d Messpunkte' % len(tp))
gemessen = set()
for r in sorted(tp, key=lambda s: int(s[2:])):
    f = tp[r]
    p = list(f.Pads())[0]
    gemessen.add(p.GetNetname())
    sh = p.GetEffectivePolygon(pcbnew.F_Cu)
    l = []
    for ref, nr, net, q, qs in pads:
        if ref == r or net == p.GetNetname():
            continue
        c = p.GetPosition()
        dd = math.sqrt(max(0, qs.SquaredDistance(c))) / mm - p.GetSize().x / 2 / mm
        l.append((dd, ref + '.' + nr, net))
    l.sort()
    print('%-5s %-22s (%.1f|%.1f) Ø %.1f %s Bohrung %.1f  nächste: %s' % (r, p.GetNetname(), f.GetPosition().x / mm, f.GetPosition().y / mm, p.GetSize().x / mm, 'oben' if p.IsOnLayer(pcbnew.F_Cu) else 'unten', p.GetDrillSize().x / mm, '; '.join('%.2f %s %s' % x for x in l[:4])))
print()
soll = ['MAIN_HGATE', 'MAIN_DGATE', 'MOTION_GATE_DRIVE', 'MOTION_BST', 'MOTION_PU', 'MAIN_COMMON', 'MOTION_COMMON', 'WAKE_RAW_EN', 'STARTUP_GRANT', 'WAKE_KILL', 'BUTTON_ARMED', 'SW_RESET_N', 'MAIN_FAULT_LATCHED', 'MOTION_ARMED', 'MOTION_CLEAR_N', 'MOTION_PERMIT',
        'ESP_WDO_N', 'ESP_WDI', 'CHOP_GND', 'CHOP_DRAIN', 'CHOP_NTC', 'CHOP_10V', 'PB_CONNECTOR', 'MAIN_EN', 'MAIN_UVLO', 'MAIN_OV', 'AON_WAKE_EN', 'MOTION_GATE_EN', 'MAIN_FAULT_N', 'CHOP_GATE', 'AON_3V3', 'V3V3', 'V5V', 'SYS_BUS_ADC', 'MOTION_BUS_ADC', 'MOTION_IMON_ADC',
        'BUTTON_INT_N', 'ESP_MOTION_REQUEST', 'ESP_MOTION_RESET', 'ESP_MAIN_HOLD', 'CAN_TX', 'CAN_RX', 'CHOP_READY_GPIO_N', 'AON_RESET_N', 'BATT_N', 'LOGIC_GND']
netze = {p[2] for p in pads}
for n in soll:
    k = sorted({'%s.%s' % (r, nr) for r, nr, net, p, s in pads if net == n}, key=lambda s: (s[0] not in 'RCJ', s))
    print('%-20s %-10s %s' % (n, 'TP' if n in gemessen else ('FEHLT' if n in netze else 'Netz?'), ' '.join(k[:12])))
