#!/usr/bin/env python3
"""Eigene Entwurfsregeln von A4: 42-V-Abstände, Bezugsmasse, Kühlflächen der eFuses; Eintrag in die Regeldatei, Flächen neu füllen.

Aufruf:
  python3 a4_hv_regel.py text                       Regeltext ausgeben
  python3 a4_hv_regel.py eintragen <kicad-ordner>   Regeln in die .kicad_dru schreiben (ersetzt die 42-V-Regeln von A3)
  python3 a4_hv_regel.py fuellen <kicad-ordner>     Flächen mit kicad-cli neu füllen und die Platine speichern
                                                    (der Füller der Python-Anbindung kennt die Regeldatei nicht)

Gegenüber A3 strenger und vollständiger:
  Flächen    jede Fläche an einem 42-V-Netz und jede fremde Fläche neben 42-V-Kupfer: 0,50 mm auf den Außenlagen
  Pads       offene Lötflächen an 42-V-Netzen und fremde Lötflächen neben 42-V-Kupfer: 0,50 mm
  Bahnen     Bahnen und Vias unter Lötstopplack an 42-V-Netzen: 0,30 mm auf den Außenlagen (IPC-2221C, 31 bis 100 V)
  Rand       42-V-Kupfer hält auf allen Lagen 2,0 mm zum Platinenrand
Dazu 0,50 mm zwischen der Freigabe des Motion-Schalters und dauernd hohen Leitungen sowie am Kabelschirm.
Ausnahmen bestehen nur für die Anschlüsse einzeln benannter Feinraster-Bausteine und für einzeln benannte Bahnen.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', 'rev-a3-layout-280x260', 'werkzeuge')))
import a3_hv_regel as A3  # noqa: E402

# In A4 hinzugekommen: Netze hinter Reihenwiderständen oder Dioden, die weiter bis zur vollen Busspannung führen
NEUE_NETZE = ['MAIN_VS', 'CHOP_IN', 'MOTION_CSN_F', 'MOTION_CSP_F', 'SYS_BUS_DAMP',
              'MAIN_KELVIN_N_TP', 'MAIN_KELVIN_P_TP', 'MOTION_KELVIN_N_TP', 'MOTION_KELVIN_P_TP']
HV_NETZE = sorted(A3.HV_NETZE + NEUE_NETZE)
AUSNAHME_ICS = A3.AUSNAHME_ICS
FREIGABE = ('MOTION_GATE_EN', 'MOTION_INP_U2')
HOCH = ('V3V3', 'AON_3V3', 'V5V', 'SW_RESET_N', 'ESP_CHIP_EN', 'AON_WAKE_EN')
LEISTUNGSNETZE = {'SYS_BUS_DAMP': 'PWR_SYS'}          # neue Netze in den Leistungs-Netzklassen
FLAECHE, PAD, BAHN, RAND = 0.5, 0.5, 0.3, 2.0
ANFANG = '# 42-V-Abstandsregeln'
# Kondensatoren an Schwellen- und Zeitgliedern, deren Massepad nur an einer schmalen Bezugsbahn hängt (Signalströme unter 10 mA)
BEZUGS_PADS = {'C6': 'Unterspannungsteiler von U1', 'C406': 'Unterspannungsteiler von U2',
               'C506': 'Stützkondensator 100 nF an U2, Masse über die Bezugsinsel von Pin 6', 'R33': 'Zeitglied MOTION_TMR an U2'}
# Kleine Bauteile an Steuer- und Messströmen (unter 10 mA, R332 2 mA), deren Lötfläche absichtlich nur über eine 0,5 mm breite
# Bahn an der Leistungsfläche hängt, damit beide Lötstellen gleich schnell aufschmelzen (gezeichnet in a4_schritt4_abschluss.py)
SCHMALE_PADS = [*(f'R{i}' for i in range(11, 21)), 'R24', 'R29', 'R64', 'R225', 'R250', 'R332', 'R400', 'C13', 'C505']
KLASSEN = ('PWR_BATTERY', 'PWR_SYS', 'PWR_MOTION', 'PWR_ARM')
# Massepins, die schmaler sind als 1 mm, und die Brücke von dort zur Kühlfläche (so breit wie der Pin). Strom und Wärme der
# Kühlflächen laufen nicht über Kupfer der Oberseite, sondern über je sechs eigene Vias; deren Zahl prüft werkzeuge/a4_masse.py
BEZUGS_PINS = {(u, p): g for u in ('U3', 'U4') for p, g in (('8', 'Massepin 0,25 mm breit'), ('25', 'Kühlfläche, Brücke zu Pin 8 0,2 mm breit'))}


def regeltext():
    a = ' || '.join(f"A.NetName == '{n}'" for n in HV_NETZE)
    t = (f'\n{ANFANG} (A4). Kein Schutzlack. Netzliste, Werte und Begründung der Ausnahmen: werkzeuge/a4_hv_regel.py.\n'
         '(rule "HV42 tracks and vias under solder mask"\n  (layer outer)\n'
         f'  (condition "({a}) && A.Net != B.Net")\n  (constraint clearance (min {BAHN}mm)))\n'
         '(rule "HV42 zones outer layers"\n  (layer outer)\n'
         f'  (condition "({a}) && A.Net != B.Net && (A.Type == \'Zone\' || B.Type == \'Zone\')")\n  (constraint clearance (min {FLAECHE}mm)))\n'
         '(rule "HV42 pad clearance outer layers"\n  (layer outer)\n'
         f'  (condition "({a}) && A.Net != B.Net && (A.Type == \'Pad\' || B.Type == \'Pad\')")\n  (constraint clearance (min {PAD}mm)))\n'
         '(rule "HV42 board edge"\n'
         f'  (condition "({a})")\n  (constraint edge_clearance (min {RAND}mm)))\n')
    hoch = ' || '.join(f"B.NetName == '{n}'" for n in sorted(HOCH))
    frei = ' || '.join(f"A.NetName == '{n}'" for n in sorted(FREIGABE))
    t += ('# Freigabe des Motion-Schalters hinter dem Speicher: Ein Schluss zu einer dauernd hohen Leitung hielte die Antriebe ein.\n'
          '# Ausgenommen sind nur die Lötflächen von U54 untereinander (Raster 0,95 mm).\n'
          '(rule "Gate enable spacing tracks and zones"\n'
          f'  (condition "({frei}) && ({hoch}) && A.Type != \'Pad\' && !B.memberOfFootprint(\'U54\')")\n  (constraint clearance (min 0.5mm)))\n'
          '(rule "Gate enable spacing pads"\n'
          f'  (condition "({frei}) && B.NetName == \'V3V3\' && A.Type == \'Pad\' && B.Type != \'Pad\'")\n  (constraint clearance (min 0.5mm)))\n'
          '# Kabelschirm: Widerstand und Kondensator sind für 400 V und 1 kV gewählt\n'
          '(rule "Cable shield spacing outer layers"\n  (layer outer)\n'
          '  (condition "A.NetName == \'CHASSIS\' && A.Net != B.Net")\n  (constraint clearance (min 0.5mm)))\n')
    t += ('# Bezugs- und Signalmassen an BATT_N: eigene Gruppe statt PWR_TAP_CONTROL. Schutzdioden, eFuse-Masse und Kühlflächen gehören\n'
          '# nicht hinein; werkzeuge/a4_masse.py prüft die angeschlossenen Lötflächen gegen eine Liste.\n'
          '(rule "Reviewed BATT_N reference ground"\n'
          '  (condition "A.memberOfGroup(\'BATT_N_BEZUG\')")\n  (constraint track_width (min 0.2mm))\n  (constraint connection_width (min 0.2mm))\n'
          '  (constraint via_diameter (min 0.6mm))\n  (constraint hole_size (min 0.3mm)))\n'
          '# Vias 0,6/0,3 mm in den Kühlflächen von U3 und U4 (je sechs, von der Rückseite verschlossen)\n'
          '(rule "Reviewed eFuse exposed-pad vias"\n'
          '  (condition "A.memberOfGroup(\'EFUSE_KUEHLFLAECHE\')")\n'
          '  (constraint via_diameter (min 0.6mm))\n  (constraint hole_size (min 0.3mm)))\n')
    for r, grund in BEZUGS_PADS.items():
        t += (f'# {r}: {grund}\n(rule "Bias/reference pad neck {r}"\n'
              f'  (condition "A.Type == \'Pad\' && A.memberOfFootprint(\'{r}\') && A.NetName == \'BATT_N\'")\n  (constraint connection_width (min 0.2mm)))\n')
    t += '# Schmale Anbindung an Leistungsflächen gegen einseitiges Aufschmelzen: Steuer- und Messströme unter 10 mA\n'
    for r in SCHMALE_PADS:
        k = ' || '.join(f"A.hasNetclass('{c}')" for c in KLASSEN)
        t += (f'(rule "Solder-balance pad neck {r}"\n  (condition "A.Type == \'Pad\' && A.memberOfFootprint(\'{r}\') && ({k})")\n'
              '  (constraint connection_width (min 0.2mm)))\n')
    for (r, pin), grund in BEZUGS_PINS.items():
        t += (f'# {r} Pin {pin}: {grund}\n(rule "Bias/reference pin neck {r}.{pin}"\n'
              f'  (condition "A.Type == \'Pad\' && A.memberOfFootprint(\'{r}\') && A.Pad_Number == \'{pin}\' && A.NetName == \'BATT_N\'")\n'
              '  (constraint connection_width (min 0.2mm)))\n')
    for u, grund in AUSNAHME_ICS.items():
        t += (f'# Ausnahme {u} ({grund}): eigene Pins untereinander und Anschlussbahnen im Gehäuseumriss, 0,2 mm.\n'
              f'(rule "HV42 exception {u} pin pitch and fan-out"\n  (layer outer)\n'
              f'  (condition "(A.memberOfFootprint(\'{u}\') || A.intersectsCourtyard(\'{u}\')) && '
              f'(B.memberOfFootprint(\'{u}\') || B.intersectsCourtyard(\'{u}\')) && A.Type != \'Zone\' && B.Type != \'Zone\'")\n'
              '  (constraint clearance (min 0.2mm)))\n')
    return t


def eintragen(kicad):
    dru = [f for f in os.listdir(kicad) if f.endswith('.kicad_dru')][0]
    p = os.path.join(kicad, dru)
    s = open(p, encoding='utf-8').read()
    s = s[:re.search(r'\n# 42-V-Abstandsregel', s).start()].rstrip() + '\n'
    open(p, 'w', encoding='utf-8').write(s + regeltext())
    p = os.path.join(kicad, [f for f in os.listdir(kicad) if f.endswith('.kicad_pro')][0])
    d = json.load(open(p, encoding='utf-8'))
    m = d['net_settings']['netclass_patterns']
    for n, k in LEISTUNGSNETZE.items():
        if not any(q['pattern'] == n for q in m):
            m.append({'netclass': k, 'pattern': n})
    open(p, 'w', encoding='utf-8').write(json.dumps(d, indent=2, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'text':
        print(regeltext())
    elif len(sys.argv) >= 3 and sys.argv[1] == 'eintragen':
        eintragen(sys.argv[2])
        print('Regeln eingetragen')
    elif len(sys.argv) >= 3 and sys.argv[1] == 'fuellen':
        n, o = A3.fuellen(sys.argv[2])
        print(f'Flächen neu gefüllt und gespeichert; DRC dabei: {n} Meldungen, {o} offen')
    else:
        sys.exit(__doc__)
