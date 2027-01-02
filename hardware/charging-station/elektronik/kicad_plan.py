"""Baut aus schaltung.py die KiCad-Schaltpläne und vergleicht deren Netzliste mit der Vorlage.

    python3 kicad_plan.py <ordner>          braucht kicad-cli (KiCad 10)
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid

from schaltung import NAMEN, PLATINEN

G = 2.54
NS = uuid.UUID('5b0f6c1e-3a55-4a58-9a0e-6d1b6f0c2027')
uid = lambda *t: str(uuid.uuid5(NS, '/'.join(map(str, t))))
SCHRIFT = '(effects (font (size 1.27 1.27)))'


def pin(nr, name, x, y, winkel, laenge=G):
    return (f'(pin passive line (at {x:.2f} {y:.2f} {winkel}) (length {laenge:.2f}) (name "{name}" {SCHRIFT}) (number "{nr}" {SCHRIFT}))')


linie = lambda *p: '(polyline (pts ' + ' '.join(f'(xy {x:.2f} {y:.2f})' for x, y in p) + ') (stroke (width 0.25) (type default)) (fill (type none)))'
kasten = lambda x0, y0, x1, y1: f'(rectangle (start {x0:.2f} {y0:.2f}) (end {x1:.2f} {y1:.2f}) (stroke (width 0.25) (type default)) (fill (type background)))'


def zwei(bild):
    return bild, {'1': (0, 2 * G, 270), '2': (0, -2 * G, 90)}


# Sinnbilder, y nach oben. Jedes: Zeichnung und Lage der Anschlüsse
DREIECK = [linie((-1.5, -1.2), (1.5, -1.2), (0, 1.2), (-1.5, -1.2))]                                # Anode unten, Kathode oben
BILDER = {
    'R': zwei([kasten(-1.0, -2.4, 1.0, 2.4)]),
    'C': zwei([linie((-2, 0.6), (2, 0.6)), linie((-2, -0.6), (2, -0.6)), linie((0, 0.6), (0, 2.54)), linie((0, -0.6), (0, -2.54))]),
    'CP': zwei([kasten(-2, 0.5, 2, 1.1), linie((-2, -0.6), (2, -0.6)), linie((0, 1.1), (0, 2.54)), linie((0, -0.6), (0, -2.54)), linie((-2.2, 2), (-1.2, 2)), linie((-1.7, 1.5), (-1.7, 2.5))]),
    'D': zwei(DREIECK + [linie((-1.5, 1.2), (1.5, 1.2)), linie((0, 1.2), (0, 2.54)), linie((0, -1.2), (0, -2.54))]),
    'Z': zwei(DREIECK + [linie((-2.1, 0.7), (-1.5, 1.2), (1.5, 1.2), (2.1, 1.7)), linie((0, 1.2), (0, 2.54)), linie((0, -1.2), (0, -2.54))]),
    # P-Kanal: Quelle oben, Senke unten, Gate links
    'P': ([linie((-1.5, -2.2), (-1.5, 2.2)), linie((-0.8, -2.4), (-0.8, -1.0)), linie((-0.8, -0.7), (-0.8, 0.7)), linie((-0.8, 1.0), (-0.8, 2.4)), linie((-0.8, 1.7), (G, 1.7), (G, 2.54)),
           linie((-0.8, -1.7), (G, -1.7), (G, -2.54)), linie((-0.8, 0), (1.6, 0), (1.6, 1.7)), linie((0.6, 0.5), (1.4, 0), (0.6, -0.5))],
          {'1': (-2 * G, 0, 0, 3.5), '2': (G, -2 * G, 90), '3': (G, 2 * G, 270)}),
    'N': ([linie((-1, -1.8), (-1, 1.8)), linie((-1, 0.8), (G, 2.54)), linie((-1, -0.8), (G, -2.54)), linie((0.9, -2.2), (1.8, -2.05), (1.2, -1.3))],
          {'2': (-2 * G, 0, 0, 4.0), '1': (G, 2 * G, 270), '3': (G, -2 * G, 90)}),
}


def block(links, rechts):
    """Kasten mit benannten Anschlüssen: [(Nummer, Name), ...] je Seite, None lässt eine Lücke."""
    h = (max(len(links), len(rechts)) + 1) * G / 2
    breite = 5 * G
    lage = {}
    for seite, liste, winkel in ((-1, links, 0), (1, rechts, 180)):
        for i, e in enumerate(liste):
            if e:
                lage[e[0]] = (seite * (breite + G), h - (i + 1) * G, winkel, G, e[1])
    return [kasten(-breite, -h, breite, h)], lage


PICO_L = [('1', 'GP0'), ('2', 'GP1'), ('3', 'GND'), ('4', 'GP2'), ('5', 'GP3'), ('6', 'GP4 SDA'), ('7', 'GP5 SCL'), ('8', 'GND'), ('9', 'GP6'), ('10', 'GP7'), ('11', 'GP8'), ('12', 'GP9'), ('13', 'GND'),
          ('14', 'GP10'), ('15', 'GP11'), ('16', 'GP12'), ('17', 'GP13'), ('18', 'GND'), ('19', 'GP14'), ('20', 'GP15')]
PICO_R = [('40', 'VBUS'), ('39', 'VSYS'), ('38', 'GND'), ('37', '3V3_EN'), ('36', '3V3'), ('35', 'VREF'), ('34', 'GP28 A2'), ('33', 'AGND'), ('32', 'GP27 A1'), ('31', 'GP26 A0'), ('30', 'RUN'), ('29', 'GP22'),
          ('28', 'GND'), ('27', 'GP21'), ('26', 'GP20'), ('25', 'GP19'), ('24', 'GP18'), ('23', 'GND'), ('22', 'GP17'), ('21', 'GP16')]


def sinnbild(ref, t):
    n, typ = len(t['pins']), t['typ']
    if t['fp'].startswith('Resistor'): return 'R', *BILDER['R']
    if t['fp'].startswith('Capacitor'): return ('CP', *BILDER['CP']) if 'Elko' in typ else ('C', *BILDER['C'])
    if t['fp'].startswith('Diode'): return ('Z', *BILDER['Z']) if 'Zener' in typ or 'Schutz' in typ else ('D', *BILDER['D'])
    if 'P-Kanal' in typ: return 'P', *BILDER['P']
    if 'BC546' in typ: return 'N', *BILDER['N']
    if 'Pico' in t['wert']: return 'PICO', *block(PICO_L, PICO_R)
    bloecke = {
        'LM393P': ([('3', 'IN1+'), ('2', 'IN1-'), ('5', 'IN2+'), ('6', 'IN2-')], [('8', 'VCC'), ('1', 'OUT1'), ('7', 'OUT2'), ('4', 'GND')]),
        'TSR 1-2450': ([('1', 'VIN'), ('2', 'GND')], [('3', 'VOUT')]),
        'STPS20H100CFP': ([('1', 'A1'), ('3', 'A2')], [('2', 'K')]), 'AQY212EH': ([('1', 'LED+'), ('2', 'LED-')], [('4', 'S1'), ('3', 'S2')]),
        'PC817X3NSZ1B': ([('1', 'LED+'), ('2', 'LED-')], [('4', 'C'), ('3', 'E')]),
        'TMCS1108A2UQDR': ([('1', 'IN+'), ('2', 'IN+'), ('3', 'IN-'), ('4', 'IN-')], [('8', 'VS'), ('7', 'VOUT'), ('6', 'NC'), ('5', 'GND')]),
        'TPS3701DDCR': ([('5', 'VDD'), ('3', 'INA'), ('4', 'INB'), ('2', 'GND')], [('1', 'OUTA'), ('6', 'OUTB')]),
        'LM385BLP-1-2': ([('2', 'K'), ('3', 'A')], [('1', 'NC')]), '40.52.9.024.0000': ([('A1', 'A1'), ('11', '11'), ('12', '12'), ('21', '21'), ('22', '22')], [('A2', 'A2'), ('14', '14'), None, ('24', '24')]),
    }
    if t['wert'] in bloecke: return re.sub(r'\W', '_', t['wert']), *block(*bloecke[t['wert']])
    return f'K{n}', *block([], [(str(i + 1), str(i + 1)) for i in range(n)])


# Lage auf dem Blatt: (x, y) im 2,54-mm-Raster, y nach unten. Gleiche Höhe oder gleiche Spalte wird verdrahtet, alles andere bekommt Namen.
LAGE = {
    'S': {'X2': (12, 12), 'X1': (12, 52), 'X3': (150, 30), 'X4': (150, 60), 'J1': (150, 76),
          'Q1': (40, 20), 'R1': (28, 16), 'D1': (33, 16), 'C1': (33, 26), 'R2': (28, 30), 'Q2': (27, 38), 'R3': (17, 38), 'R4': (12, 40), 'R31': (40, 30), 'R33': (46, 26), 'R34': (46, 36), 'Q7': (54, 40), 'R35': (57, 32), 'D5': (64, 20), 'R26': (70, 20), 'R19': (70, 27), 'R20': (70, 35), 'C8': (76, 35),
          'Q3': (40, 60), 'C10': (21, 58), 'R32': (46, 70), 'R28': (15, 72), 'D8': (15, 62), 'R5': (28, 56), 'D2': (33, 56), 'C2': (33, 66), 'R6': (28, 70), 'Q4': (27, 78), 'R7': (17, 78), 'R8': (12, 80), 'D6': (52, 70), 'R27': (58, 70), 'R21': (64, 70), 'R22': (64, 80), 'C9': (70, 80),
          'Q5': (30, 92), 'R10': (10, 94), 'R9': (17, 94), 'R37': (17, 104), 'C11': (23, 104), 'R36': (38, 102),
          'K1': (90, 48), 'D9': (100, 60), 'Q6': (92, 68), 'R29': (82, 68), 'R30': (77, 74),
          'U2': (92, 12), 'D10': (78, 12), 'C6': (82, 22), 'C7': (102, 18), 'D4': (106, 12), 'U3': (112, 40), 'U1': (84, 98), 'R11': (68, 92), 'R12': (68, 100), 'R13': (68, 108), 'C3': (96, 104),
          'R14': (110, 72), 'D3': (118, 82), 'R15': (124, 72), 'R16': (130, 72), 'R17': (110, 92), 'C4': (110, 102), 'R18': (124, 92), 'C5': (124, 102),
          'R23': (138, 92), 'R24': (143, 92), 'R25': (148, 92), 'J2': (146, 104)},
    'L': {'X1': (12, 14), 'X2': (150, 14), 'F1': (126, 20), 'X3': (150, 30), 'K1': (40, 16), 'D1': (66, 18), 'D8': (132, 32), 'U1': (92, 18), 'C1': (112, 16), 'J1': (150, 46), 'D5': (20, 30), 'R6': (26, 30), 'D4': (32, 30),
          'D2': (48, 34), 'Q1': (47, 46), 'R1': (38, 38), 'J4': (26, 42), 'R2': (60, 36), 'D3': (60, 50), 'C2': (66, 50), 'U2': (84, 46), 'R3': (100, 34), 'R5': (100, 43), 'R12': (106, 43), 'R4': (100, 52), 'C3': (106, 52),
          'D6': (20, 62), 'D9': (12, 66), 'J2': (20, 76), 'U3': (50, 66), 'U4': (50, 78), 'U5': (50, 90), 'R7': (32, 66), 'R8': (32, 78), 'R9': (32, 92), 'D7': (32, 101), 'R11': (68, 86), 'U6': (100, 80), 'R10': (130, 74), 'C4': (136, 84), 'J3': (150, 84)},
    'W': {'X1': (12, 14), 'X2': (12, 34), 'X3': (12, 54), 'D1': (50, 16), 'D2': (50, 36), 'X4': (84, 16), 'X5': (84, 36), 'D3': (40, 52), 'R1': (40, 62), 'U1': (58, 62), 'X6': (84, 62)},
}
TITEL = {
    'S': ((8, 6, 'Netz + (24 V) schalten'), (8, 46, 'Akku + (42 V) schalten'), (8, 87, 'Ohne gültige Erkennung sperrt Q5 alles'), (76, 41, 'Zweite Sperre: Relais, schaltet ohne Strom'), (74, 6, 'Versorgung 5 V, hält bei einem Kurzschluss 0,25 s'), (100, 24, 'Steuerung'), (62, 86, 'Erkennung: Fenster in Hardware'),
          (106, 64, 'Erkennung: Messpunkt'), (134, 86, 'Anzeige'), (142, 22, 'Zu den Kontakten'), (136, 54, 'Messmodul INA228 im Weg von Akku +'), (62, 14, 'Messen und Schützen'), (44, 19, 'Ableiten und melden')),
    'L': ((8, 6, 'Weg des Ladestroms: Relais, Diode, Stromsensor, Akku'), (34, 28, 'Relais: zieht nur mit Netz + an'), (78, 28, 'Aus über 42,6 V und unter 25,5 V, ohne Programm'), (118, 26, 'Hält den Wandler vom Streifen fern'), (8, 56, 'Erkennung'), (28, 60, 'Optokoppler zum Rechner'),
          (92, 62, 'Kleiner Rechner am USB'), (142, 40, 'Zur PMU'), (142, 6, 'Zum Akku, höchstens 5 cm')),
    'W': ((6, 6, 'Es liefert die Seite mit der höheren Spannung'), (34, 46, 'Schaltet die PMU J9 ab, geht auch der 24/48 aus')),
}
PAPIER = {'S': ('A3', 165, 117), 'L': ('A3', 165, 117), 'W': ('A4', 117, 82)}


def blatt(name, teile):
    projekt, wurzel = f'homemy_{NAMEN[name].lower()}', uid(name, 'blatt')
    bib, aus, enden = {}, [], []
    for ref, t in teile.items():
        art, bild, lage = sinnbild(ref, t)
        x, y = (v * G for v in LAGE[name][ref])
        if art not in bib:
            stifte = [pin(nr, p[4] if len(p) > 4 else '~', p[0], p[1], p[2], p[3] if len(p) > 3 else G) for nr, p in lage.items()]
            namen = '' if any(len(p) > 4 for p in lage.values()) else '(pin_numbers (hide yes)) (pin_names (offset 0) (hide yes)) '
            bib[art] = (f'(symbol "HomeMy:{art}" {namen}(in_bom yes) (on_board yes) (property "Reference" "{ref[0]}" (at 0 0 0) {SCHRIFT}) (property "Value" "{art}" (at 0 0 0) {SCHRIFT}) '
                        f'(property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes))) (symbol "{art}_0_1" {" ".join(bild)}) (symbol "{art}_1_1" {" ".join(stifte)}))')
        oben = max(p[1] for p in lage.values()) + G
        rechts = art in BILDER                                      # Name und Wert neben dem Sinnbild, bei Kästen darüber
        tx, ty = (x + (4.2 if art in 'PN' else 1.6), y - 1.0) if rechts else (x, y - oben - 2.6)
        recht = ' (justify left)' if rechts else ''
        eig = ''.join(f'(property "{k}" "{v}" (at {tx:.2f} {ty + dy:.2f} 0) (effects (font (size 1.27 1.27)){recht}{" (hide yes)" if weg else ""}))'
                      for k, v, dy, weg in (('Reference', ref, 0, False), ('Value', t['wert'], 2.0, False), ('Footprint', t['fp'], 0, True), ('Typ', t['typ'], 0, True)))
        stifte = ''.join(f'(pin "{nr}" (uuid "{uid(name, ref, nr)}"))' for nr in lage)
        aus.append(f'(symbol (lib_id "HomeMy:{art}") (at {x:.2f} {y:.2f} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp {"yes" if t.get("option") else "no"}) (uuid "{uid(name, ref)}") {eig} {stifte} '
                   f'(instances (project "{projekt}" (path "/{wurzel}" (reference "{ref}") (unit 1)))))')
        for nr, p in lage.items():
            enden.append((round(x + p[0], 2), round(y - p[1], 2), p[2], t['pins'][nr], ref, nr))
    # gerade Verbindungen zeichnen, wo zwei Anschlüsse eines Netzes in einer Linie liegen und nichts dazwischen ist
    verbunden = set()
    for i, a in enumerate(enden):
        for b in enden[i + 1:]:
            if a[3] != b[3] or a[3] == 'NC' or (a[4] == b[4] and a[0] != b[0]): continue
            fest, lauf = (0, 1) if a[0] == b[0] else (1, 0) if a[1] == b[1] else (None, None)
            if fest is None or abs(a[lauf] - b[lauf]) > 14 * G: continue
            von, bis = sorted((a[lauf], b[lauf]))
            if any(e[fest] == a[fest] and von <= e[lauf] <= bis and e is not a and e is not b for e in enden): continue
            # Der Draht muss außen ansetzen: Anschlüsse schauen einander an oder liegen am selben Punkt
            if von != bis:
                aus.append(f'(wire (pts (xy {a[0]:.2f} {a[1]:.2f}) (xy {b[0]:.2f} {b[1]:.2f})) (stroke (width 0) (type default)) (uuid "{uid(name, "draht", a[4:], b[4:])}"))')
            verbunden.add((a[4], a[5], b[4], b[5]))
    # Jede zusammenhängende Gruppe bekommt einen Namen
    gruppe = {(e[4], e[5]): (e[4], e[5]) for e in enden}
    def kopf(k):
        while gruppe[k] != k: k = gruppe[k]
        return k
    for a, b, p, q in verbunden: gruppe[kopf((a, b))] = kopf((p, q))
    benannt = set()
    for x, y, winkel, netz, ref, nr in enden:
        if netz == 'NC':
            aus.append(f'(no_connect (at {x:.2f} {y:.2f}) (uuid "{uid(name, "frei", ref, nr)}"))')
            continue
        k = kopf((ref, nr))
        if k in benannt: continue
        benannt.add(k)
        dreh = {0: 180, 180: 0, 270: 90, 90: 270}[winkel]
        aus.append(f'(global_label "{netz}" (shape passive) (at {x:.2f} {y:.2f} {dreh}) (effects (font (size 1.27 1.27)) (justify {"right" if dreh in (180, 270) else "left"})) (uuid "{uid(name, "name", ref, nr)}"))')
    aus += [f'(text "{t}" (exclude_from_sim no) (at {x * G:.2f} {y * G:.2f} 0) (effects (font (size 2 2) (bold yes)) (justify left)) (uuid "{uid(name, "titel", x, y)}"))' for x, y, t in TITEL[name]]
    return (f'(kicad_sch (version 20250114) (generator "homemy_ladestation") (uuid "{wurzel}") (paper "{PAPIER[name][0]}") '
            f'(title_block (title "HomeMy {NAMEN[name]}") (date "2027-01-02") (rev "2") (comment 1 "Erzeugt aus schaltung.py, nicht von Hand ändern") (comment 2 "Nichts davon ist gebaut oder gemessen"))\n'
            f'(lib_symbols {" ".join(bib.values())})\n' + '\n'.join(aus) + '\n(sheet_instances (path "/" (page "1"))))\n'), projekt


def vergleichen(pfad, teile):
    with tempfile.NamedTemporaryFile('r', suffix='.net') as f:
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', f.name, pfad], capture_output=True, check=True)
        netz = open(f.name).read()
    gefunden = {}
    for m in re.finditer(r'\(net\s+\(code "?\d+"?\)\s+\(name "([^"]*)"\)(.*?)(?=\(net\s+\(code|\Z)', netz, re.S):
        for ref, nr in re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', m.group(2)):
            gefunden[ref, nr] = m.group(1)
    soll = {(ref, nr): n for ref, t in teile.items() for nr, n in t['pins'].items() if n != 'NC'}
    return [f'{k}: soll {n}, ist {gefunden.get(k)}' for k, n in soll.items() if gefunden.get(k) != n]


if __name__ == '__main__':
    ordner = sys.argv[1]
    os.makedirs(ordner, exist_ok=True)
    schlecht = 0
    for name, teile in PLATINEN.items():
        text, projekt = blatt(name, teile)
        pfad = os.path.join(ordner, projekt + '.kicad_sch')
        open(pfad, 'w', encoding='utf-8').write(text)
        if not os.path.exists(pfad.replace('.kicad_sch', '.kicad_pro')):
            json.dump({'meta': {'filename': projekt + '.kicad_pro', 'version': 3}}, open(pfad.replace('.kicad_sch', '.kicad_pro'), 'w'), indent=1)
        fehler = vergleichen(pfad, teile)
        schlecht += len(fehler)
        print(f'{NAMEN[name]}: {"Schaltplan stimmt mit der Netzliste überein" if not fehler else fehler[:5]}')
        subprocess.run(['kicad-cli', 'sch', 'export', 'svg', '--black-and-white', '--exclude-drawing-sheet', '-o', ordner, pfad], capture_output=True)
    raise SystemExit(bool(schlecht))
