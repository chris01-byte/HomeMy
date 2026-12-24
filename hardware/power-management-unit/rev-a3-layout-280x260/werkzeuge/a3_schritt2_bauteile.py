#!/usr/bin/env python3
"""A3 Schritt 2: Leiterplatte an den Schaltplan aus Schritt 1 anpassen.

Aufruf:  /usr/bin/python3 a3_schritt2_bauteile.py [kicad-ordner]

- Werte/Bestellnummern vorhandener Bauteile nachziehen, Footprint von C10 tauschen
- sechs neue M3-Löcher (H5–H10) setzen, damit neue Bahnen sie von Anfang an meiden
- umgehängte Pins: Netz auftrennen und Serienbauteil einsetzen oder alte Anbindung entfernen
- neue Bauteile setzen und anschließen

Jede Verbindung wird einmal versucht (bei Misserfolg einmal mit größerem Suchfenster und Innenlagen).
Was nicht gelingt, steht am Ende unter OFFEN und bleibt als offene Verbindung in der KiCad-Prüfung sichtbar.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a3_bauteil_hilfen import *  # noqa: E402,F401,F403  (Platine P, Listen NEU/OFFEN, Hilfsfunktionen)

# =====================================================================================================
# 1. Werte und Bestellnummern vorhandener Bauteile
for ref, value, mpn, url in S.WERTE:
    f = P.fp(ref)
    f.SetValue(value)
    f.SetField('MPN', mpn)
    if url:
        f.SetField('Datasheet', url)
for ref, mpn in S.NUR_MPN:
    P.fp(ref).SetField('MPN', mpn)

# 2. C10: Footprint mit zwei Rastern
old = P.fp('C10')
pos, ang, path = old.GetPosition(), old.GetOrientationDegrees(), old.GetPath().AsString()
felder = {f.GetName(): f.GetText() for f in old.GetFields() if f.GetName() not in ('Reference', 'Value')}
refpos = old.Reference().GetPosition()
P.rm(old)
f = P.add_fp('PMU_RevA', 'C_Rect_L31.5mm_W13mm_P27.5mm_P15mm', 'C10', 'x', mm(pos.x), mm(pos.y), rot=ang,
             nets={'1': 'MOTION_TMR', '2': 'BATT_N'}, fields=felder, ref_size=1.0)
f.SetValue(dict((w[0], w[1]) for w in S.WERTE)['C10'])
f.SetPath(pcbnew.KIID_PATH(path))
f.Reference().SetPosition(refpos)
c10 = sorted([(mm(q.GetPosition().x), mm(q.GetPosition().y)) for q in f.Pads() if q.GetNumber() == '1'])
verbinde('MOTION_TMR', (c10[0][0], c10[0][1], 'F'), (c10[1][0], c10[1][1], 'F'), w=0.5, layers=('F',))

# 3. neue M3-Löcher mit 1,5 mm kupferfreiem Ring. H1–H4 bleiben unverändert (dort liegt eine vorhandene Bahn auf
#    In2 0,93 mm neben dem Loch H3; das ist zulässig und wird nicht angefasst).
h1 = P.fp('H1')
for ref, (x, y) in LOECHER.items():
    g = pcbnew.Cast_to_FOOTPRINT(h1.Duplicate(False))
    P.b.Add(g)
    g.SetPosition(V(x, y))
    g.SetReference(ref)
    for q in g.Pads():
        q.SetLocalClearance(MM(1.5))


# =====================================================================================================
# 4. Serienbauteile in vorhandene Netze einsetzen
def serie(ref, net, new_pads, new_net, pad_new, pad_old, prefer='new', smin=1.5, window=None):
    """Serienbauteil zwischen new_pads und dem Rest des Netzes einsetzen.

    1. Wahl: direkt in ein gerades Bahnstück auf F.Cu (keine neue Bahn nötig).
    2. Wahl: Bahn auftrennen, Bauteil daneben setzen, beide Enden anschließen (höchstens vier Stellen probieren).
    """
    c = NEU[ref]
    w, h, _, _, pads = lib_pads(c)
    d_new, d_old = abs(pads[pad_new][0]), abs(pads[pad_old][0])

    def ok(x, y, horiz):
        W, H = (w + 0.3, h + 0.3) if horiz else (h + 0.3, w + 0.3)
        if P.courtyard_hits(x, y, W, H):
            return False
        if not P.free_rect(x, y, W, H, layers=('F',), clr=0.25, own=net):
            return False
        for t in P.b.GetTracks():                      # kein eigenes Via unter dem Bauteil
            if t.GetClass() == 'PCB_VIA' and t.GetNetname() == net:
                if abs(mm(t.GetPosition().x) - x) < W / 2 + 0.3 and abs(mm(t.GetPosition().y) - y) < H / 2 + 0.3:
                    return False
        return True

    r = P.split_inline(net, new_pads, new_net, ok, d_new, d_old, prefer=prefer, smin=smin, window=window)
    if r:
        x, y, horiz, (nx, ny), _ = r
        ths = (0, 180) if horiz else (90, 270)
        th = min(ths, key=lambda t: math.hypot(rot(*pads[pad_new], t)[0] - nx * d_new, rot(*pads[pad_new], t)[1] - ny * d_new))
        setze(ref, x, y, th)
        return

    def frei(x, y, weit=False):
        return P.find_free(x, y, w + 0.3, h + 0.3, rmax=8.0 if weit else 3.0, zones_block=True) or \
            (P.find_free(x, y, w + 0.3, h + 0.3, rmax=10.0, zones_block=False) if weit else None)

    start = smin
    for versuch in range(4):
        before = uuids()
        e_new, e_old, spot, undo = P.split(net, new_pads, new_net, prefer=prefer, smin=start, window=window, place=frei)
        x, y, rotated, _ = spot

        def kosten(th):
            a = rot(*pads[pad_new], th)
            b = rot(*pads[pad_old], th)
            return math.hypot(x + a[0] - e_new[0], y + a[1] - e_new[1]) + math.hypot(x + b[0] - e_old[0], y + b[1] - e_old[1])

        th = min((90, 270) if rotated else (0, 180), key=kosten)
        f = setze(ref, x, y, th)
        n0 = len(OFFEN)
        ok1 = verbinde(new_net, e_new, pad_xy(ref, pad_new))
        ok2 = ok1 and verbinde(net, e_old, pad_xy(ref, pad_old))
        if ok1 and ok2:
            return
        # zurücknehmen und weiter hinten an der Strecke probieren
        del OFFEN[n0:]
        made = {m.m_Uuid.AsString() for m in undo['made']}
        for t in new_items(before):
            if t.m_Uuid.AsString() not in made:
                P.rm(t)
        P.rm(f)
        NEUE_REFS.remove(ref)
        P.uncut(undo)
        start += 7.0
    raise RuntimeError(f'{ref}: Serienbauteil ließ sich nicht einsetzen')


serie('R410', 'MAIN_FAULT_GPIO_N', ['U10.28'], 'MAIN_FAULT_ESP_N', '2', '1')
serie('R411', 'MOTION_FLT_N', ['U10.29'], 'MOTION_FLT_ESP_N', '2', '1')
serie('R412', 'MOTION_TEMP_FLT_N', ['U10.30'], 'MOTION_TEMP_FLT_ESP_N', '2', '1')
serie('R413', 'CHOP_FAULT_N', ['U10.31'], 'CHOP_FAULT_ESP_N', '2', '1')
serie('R416', 'MOTION_LATCH_UV_SENSE', ['U5.3'], 'MOTION_LATCH_UV_IN', '2', '1', smin=1.0)
# R414: Stecker (J15.1) und Teilerwiderstand (R324.2) hängen an den beiden Enden einer durchgehenden Bahn, der
# Filterkondensator C310 und der ESP-Eingang zweigen in der Mitte ab. Dort gibt es keine einzelne Trennstelle:
# beide Abzweige werden an der Stammbahn gelöst, die Stammbahn heißt CHOP_TEMP_CONNECTOR, R414 verbindet sie
# mit den beiden gelösten Abzweigen (CHOP_TEMP_ADC).
ab = [P.detach('CHOP_TEMP_ADC', [pd]) for pd in ('U10.4', 'C310.1')]
P.rename_rest('CHOP_TEMP_ADC', ['J15.1', 'R324.2'], 'CHOP_TEMP_CONNECTOR')
for t in list(P.b.GetTracks()):        # das Via am gelösten Abzweig zu C310 hätte nur noch eine Lage
    if t.GetClass() == 'PCB_VIA' and t.GetNetname() == 'CHOP_TEMP_ADC' and \
            math.hypot(mm(t.GetPosition().x) - ab[1][0], mm(t.GetPosition().y) - ab[1][1]) < 0.05:
        P.rm(t)
platz('R414', (267.3, 225.0), rmax=8)
verbinde('CHOP_TEMP_ADC', pad_xy('R414', '2'), ab[0])
verbinde('CHOP_TEMP_ADC', pad_xy('R414', '2'), ab[1])
verbinde('CHOP_TEMP_CONNECTOR', pad_xy('R414', '1'), (265.5, round(P.pp('R414', '1')[1], 1), 'B'))
serie('R417', 'AON_WAKE_EN', ['U1.6', 'U1.7', 'R29.1'], 'MAIN_EN', '2', '1')
serie('R421', 'CHOP_NTC', ['U32.9', 'U32.10'], 'CHOP_NTC_CMP', '2', '1')
# R418: U2.20 und C8.1 hängen mitten in einer durchgeschleiften SYS_BUS_P-Steuerleitung
# (Via 169,97|95,48 – drei Bahnstücke auf F – Via 172,52|93,49; von beiden Vias geht es auf In2 weiter).
# Eine einzelne Trennstelle gibt es deshalb nicht. Die Durchschleifung wird zwischen den beiden Vias auf In2
# verlegt; die Bahnstücke auf F, die U2.20 und C8.1 verbinden, bleiben liegen und heißen MOTION_VS.
def bahn(net, layer, a, b):
    for t in P.b.GetTracks():
        if t.GetClass() != 'PCB_VIA' and t.GetNetname() == net and t.GetLayer() == LAY[layer]:
            e = ((mm(t.GetStart().x), mm(t.GetStart().y)), (mm(t.GetEnd().x), mm(t.GetEnd().y)))
            if all(min(math.hypot(q[0] - r[0], q[1] - r[1]) for r in e) < 0.01 for q in (a, b)):
                return t
    raise KeyError(f'{net}: keine Bahn {a} – {b} auf {layer}')


VIA_W, VIA_O = (169.9703, 95.481), (172.5189, 93.491)
for a, b in ((VIA_W, (171.2, 95.481)), (VIA_O, (171.2, 94.8099)), (VIA_O, (173.05, 92.9599))):
    P.rm(bahn('SYS_BUS_P', 'F', a, b))
P.rename_rest('SYS_BUS_P', ['U2.20', 'C8.1'], 'MOTION_VS')
verbinde('SYS_BUS_P', (*VIA_W, 'In2'), (*VIA_O, 'In2'), layers=('In2',))
verbinde('MOTION_VS', (171.2, 94.8099, 'F'), (173.05, 92.9599, 'F'), layers=('F',))
platz('R418', P.pp('C8', '1'), rmax=8)
verbinde('MOTION_VS', pad_xy('R418', '2'), (*P.pp('C8', '1'), 'F'))
x, y = P.pp('R418', '1')
verbinde('SYS_BUS_P', pad_xy('R418', '1'), (*min((VIA_W, VIA_O), key=lambda v: math.hypot(v[0] - x, v[1] - y)), 'F'))


# 5. Pins, die das Netz wechseln, ohne Serienbauteil
def umhaengen(ref, num, old_net, new_net, window=18):
    x, y = P.pp(ref, num)
    P.strip(old_net, [f'{ref}.{num}'], window=(x - window, y - window, x + window, y + window))
    P.pad(ref, num).SetNet(P.net(new_net))


umhaengen('J22', '1', 'V3V3', 'MOTION_PERMIT_SUPPLY')
umhaengen('R263', '2', 'LOGIC_GND', 'V3V3')
umhaengen('U55', '1', 'SW_RESET_N', 'SW_POWER_CLK')
# U24: der Masseanschluss von Pin 4 lief bisher über das Pad von Pin 5; diese Bahn entfällt, Pin 4 bekommt ein Via
x, y = P.pp('U24', '5')
x4, y4 = P.pp('U24', '4')
n = P.del_tracks(lambda t: t.GetClass() != 'PCB_VIA' and t.GetNetname() == 'LOGIC_GND' and
                 {(round(mm(t.GetStart().x), 2), round(mm(t.GetStart().y), 2)), (round(mm(t.GetEnd().x), 2), round(mm(t.GetEnd().y), 2))}
                 == {(round(x, 2), round(y, 2)), (round(x4, 2), round(y4, 2))})
assert n == 1, n
P.strip('LOGIC_GND', ['U24.5', 'U24.6'], window=(x - 15, y - 15, x + 15, y + 15))
if P.tap('U24', '4', allow_zone=POURS) is None:
    OFFEN.append('U24.4 LOGIC_GND')
for n in ('5', '6'):
    P.pad('U24', n).SetNet(P.net('SW_RESET_ASSERTED'))
for j in ('J16', 'J17'):
    umhaengen(j, '3', 'LOGIC_GND', 'CAN_GND')
for ref, num, net, _ in S.ANSCHLIESSEN:
    P.pad(ref, num).SetNet(P.net(net))
# Kontrolle: alle umgehängten Pins tragen das neue Netz
for ref, num, net in S.UMHAENGEN:
    got = P.pad(ref, num).GetNetname()
    if got != net:
        raise SystemExit(f'{ref}.{num}: Netz {got}, erwartet {net}')

# R263: jetzt Pull-up nach V3V3
if P.tap('R263', '2', allow_zone=POURS) is None:
    OFFEN.append('R263.2 V3V3')
# U24: beide Eingänge des freien NAND an SW_RESET_ASSERTED, Ausgang an den Takteingang von U55
P.track('SW_RESET_ASSERTED', [P.pp('U24', '5'), P.pp('U24', '6')], 0.2, 'F')
n = P.nearest_pad('SW_RESET_ASSERTED', *P.pp('U24', '5'), exclude=('U24',))
verbinde('SW_RESET_ASSERTED', pad_xy('U24', '5'), (n[3][0], n[3][1], 'F'))
verbinde('SW_POWER_CLK', pad_xy('U24', '3'), pad_xy('U55', '1'))
# CAN-Masse: J16.3 und J17.3 verbinden, über R419 an die Logikmasse
verbinde('CAN_GND', pad_xy('J16', '3'), pad_xy('J17', '3'))
platz('R419', (43.0, 246.5), rmax=8)
alle_pads('R419')

# =====================================================================================================
# 6. Neue Bauteile
# A3-10 / M-03: Gate-Kondensator, Entladewiderstand, Klemmdiode
# Die Anode der Klemmdiode hängt über eine kleine Kupferfläche (kein dünner Abgriff) am SRC-Bezug bei C9
cx, cy = P.pp('C9', '2')
platz('D415', (cx + 3.6, cy), rmax=5, thetas=(180,), need={'1': None, '2': None})
bruecke('MOTION_COMMON', ('C9', '2'), ('D415', '2'), 'A3/D415_A_MOTION_COMMON')
# Kathode an die vorhandene Gate-Leitung auf In1 (eine Bahn auf F entlang der MOTION_COMMON-Fläche würde deren
# Anbindung an C29 auf unter 1 mm einengen)
verbinde('MOTION_GATE_DRIVE', pad_xy('D415', '1'), (179.482, 106.0, 'In1'), layers=('F', 'In1'), layer_cost={'F': 4.0})
platz('R400', (188.0, 104.2), rmax=14, need={'2': 'BATT_N', '1': None})
platz('C400', P.pp('R400', '1'), rmax=7)
an_netz('C400', '2', ziel=pad_xy('R400', '1'))
an_netz('C400', '1')
# A3-11 / M-01
platz('C401', (206.5, 98.5), rmax=7)
alle_pads('C401')
# Masserückleitung von C406 nicht als dünne Stichbahn in der Ausnahmegruppe, sondern als kleine Fläche mit Via 0,8/0,4
try:
    platz('C406', (158.0, 96.5), rmax=7, vias={'2': 1})
    an_netz('C406', '1')
    flaechenanschluss('C406', '2', n_vias=1)
except RuntimeError:
    print('C406: kein Platz mit Flächenanschluss, Rückfall auf Stichbahn mit Via 0,6/0,3 (Ausnahmegruppe, zu begründen)')
    platz('C406', (158.0, 96.5), rmax=7)
    alle_pads('C406')
# A3-12 / A3-13: Not-Halt-Stecker J22
platz('R401', (209.0, 226.5), rmax=7)
an_netz('R401', '2', ziel=(213.0, 228.0, 'F'))
an_netz('R401', '1')
platz('D400', (216.5, 226.5), rmax=7)
alle_pads('D400')
platz('D401', (216.5, 231.5), rmax=7)
alle_pads('D401')
platz('R402', (199.5, 227.5), rmax=7)
alle_pads('R402')
# A3-14: Hall-Stromsensor
platz('J24', (263.0, 226.0), rmax=22)
jx, jy = P.pp('J24', '2')
platz('U401', (jx, jy - 5.0), rmax=9)
platz('C403', P.pp('U401', '1'), rmax=6)
platz('D403', P.pp('J24', '1'), rmax=7)
platz('C402', P.pp('U401', '5'), rmax=6)
platz('D402', P.pp('J24', '2'), rmax=8)
platz('R403', P.pp('J24', '2'), rmax=9)
platz('R404', P.pp('J24', '2'), rmax=10)
platz('C404', (256.0, 223.3), rmax=8)
an_netz('U401', '1', ziel=pad_xy('J24', '1'))
an_netz('C403', '1')
an_netz('D403', '1')
an_netz('U401', '5')
verbinde('V3V3', pad_xy('U401', '4'), pad_xy('U401', '5'), layers=('F',))
an_netz('C402', '1', ziel=pad_xy('U401', '5'))
an_netz('D402', '1', ziel=pad_xy('J24', '2'))
an_netz('R403', '1')
an_netz('R404', '1')
an_netz('R404', '2', ziel=pad_xy('C404', '1'))
an_netz('C404', '1', ziel=pad_xy('U10', '12'))
for r, n in (('U401', '2'), ('C403', '2'), ('D403', '2'), ('C402', '2'), ('D402', '2'), ('R403', '2'), ('C404', '2'), ('J24', '3')):
    an_netz(r, n)
# beide Haltelaschen von J24 liegen an Logikmasse: je ein Via in die Massefläche, sonst Bahn zum Massepin
for q in P.fp('J24').Pads():
    if q.GetNumber() == 'MP':
        if P.tap('J24', 'MP', allow_zone=POURS, pad=q) is None:
            verbinde('LOGIC_GND', (mm(q.GetPosition().x), mm(q.GetPosition().y), 'F'), pad_xy('J24', '3'))
# U401 Pin 3 (OC_N) bleibt offen; das Netz heißt wie im Schaltplan
P.pad('U401', '3').SetNet(P.net('unconnected-(U401-OC_N-Pad3)'))
# A3-15: Chopper bereit
platz('R405', (163.0, 210.0), rmax=8)
platz('U400', (156.5, 210.5), rmax=9, thetas=(180,))
an_netz('R405', '1')
an_netz('U400', '1', ziel=pad_xy('R405', '2'))
an_netz('U400', '2')
an_netz('U400', '3')
platz('R406', P.pp('U400', '4'), rmax=9)
platz('R407', P.pp('R406', '2'), rmax=6)
an_netz('R407', '2', ziel=pad_xy('U10', '25'))
an_netz('R407', '1', ziel=pad_xy('R406', '2'))
an_netz('R406', '1')
an_netz('U400', '4', ziel=pad_xy('R406', '2'))
# A3-16: Fehler der PC-eFuse
platz('R409', (257.0, 228.4), rmax=9)
platz('R408', P.pp('R409', '1'), rmax=6)
an_netz('R409', '2', ziel=pad_xy('U10', '8'))
an_netz('R408', '2', ziel=pad_xy('R409', '1'))
an_netz('R408', '1')
an_netz('R409', '1', ziel=pad_xy('TP37', '1'))
# A3-20: ESD-Dioden
platz('D407', (26.5, 227.0), rmax=7)
alle_pads('D407')
platz('D408', (265.0, 189.5), rmax=8)
an_netz('D408', '1', ziel=(269.0, 186.0, 'F'))
an_netz('D408', '2')
platz('D409', (118.0, 246.0), rmax=7)
alle_pads('D409')
platz('D410', (265.0, 209.0), rmax=8)
an_netz('D410', '1', ziel=(269.0, 212.0, 'F'))
an_netz('D410', '2')
# CH-09: Schutz des NTC-Eingangs
x, y = P.pp('U32', '9')
platz('D416', (x + 3.5, y), rmax=8)
alle_pads('D416')
# E-06, EW-05
platz('C405', (256.0, 234.5), rmax=13)
an_netz('C405', '1', ziel=pad_xy('U10', '2'), w=0.4)
an_netz('C405', '2')
platz('C407', (130.0, 197.5), rmax=7)
alle_pads('C407')

# Leistungsbauteile: Pads liegen in den Flächen oder bekommen eine eigene kleine Fläche mit Vias 0,8/0,4
platz('D404', (109.0, 92.5), rmax=14, need={'1': 'SYS_BUS_P', '2': None}, vias={'2': 3})
flaechenanschluss('D404', '2', n_vias=3)
for ref, ax in (('C408', 120.5), ('C409', 104.5), ('C410', 96.5)):
    platz(ref, (ax, 92.3), rmax=10, need={'1': 'SYS_BUS_P', '2': None}, vias={'2': 2})
    flaechenanschluss(ref, '2', n_vias=2)
# Klemmdioden an den eFuse-Ausgängen: beide Anschlüsse als kleine Fläche mit zwei Vias 0,8/0,4 – Kathode in die
# Zuleitungsfläche des Ausgangs (PC: In1 „A2/PC_FEED“, Logik: B „A2/LOGIC_BUCK_FEED“), Anode in die BATT_N-Lage.
# Keine dünne Bahn zu einem Widerstandspad (so entstand im ersten Lauf eine 14 mm lange 0,6-mm-Bahn).
for ref, anchor in (('D405', (46.0, 167.0)), ('D406', (97.0, 182.5))):
    platz(ref, anchor, rmax=10, need={'1': None, '2': None}, vias={'1': 2, '2': 2})
    flaechenanschluss(ref, '1', n_vias=2)
    flaechenanschluss(ref, '2', n_vias=2)
# Massedioden nahe am Sternpunkt NT9: ein Pad in der BATT_N-Fläche, das andere bekommt eine eigene Fläche mit Vias
# in die Logikmasse (In1)
frei_oder_n = (None, 'BATT_N')
for ref, ax, need in (('D411', 106.0, {'1': 'BATT_N', '2': frei_oder_n}), ('D412', 103.0, {'2': 'BATT_N', '1': frei_oder_n}),
                      ('D413', 100.0, {'1': 'BATT_N', '2': frei_oder_n}), ('D414', 97.0, {'2': 'BATT_N', '1': frei_oder_n})):
    platz(ref, (ax, 152.0), rmax=30, need=need, vias={('2' if need['1'] == 'BATT_N' else '1'): 2})
    flaechenanschluss(ref, '2' if need['1'] == 'BATT_N' else '1', n_vias=2)
platz('R415', (209.0, 93.0), rmax=16, need={'1': 'MOTION_BUS_P', '2': None}, vias={'2': 2})
flaechenanschluss('R415', '2', n_vias=2)

fehlt = [r for r in NEU if r not in NEUE_REFS]
if fehlt:
    raise SystemExit(f'nicht gesetzt: {fehlt}')
P.fill()


def inseln():
    """Neue Pads an Flächennetzen, die nach dem Füllen nicht am Hauptteil ihres Netzes hängen (KiCad-Verbindungsdaten)."""
    P.b.BuildConnectivity()
    conn = P.b.GetConnectivity()
    gross, out = {}, []
    for ref in NEUE_REFS:
        for q in P.fp(ref).Pads():
            net = q.GetNetname()
            if net not in FLAECHEN:
                continue
            if net not in gross:
                alle = [p2 for f in P.b.GetFootprints() for p2 in f.Pads() if p2.GetNetname() == net]
                gross[net] = max(len(conn.GetConnectedItems(p2, 0)) for p2 in alle[::max(1, len(alle) // 40)])
            if len(conn.GetConnectedItems(q, 0)) < gross[net]:
                out.append((ref, q, net, gross[net]))
    return out, conn


lose, conn = inseln()
for ref, q, net, n in lose:
    # einmal nachbessern: Bahn zum nächsten Pad, das am Hauptteil des Netzes hängt
    x, y = mm(q.GetPosition().x), mm(q.GetPosition().y)
    best = None
    for f in P.b.GetFootprints():
        if f.GetReference() == ref:
            continue
        for p2 in f.Pads():
            if p2.GetNetname() == net and p2.IsOnLayer(pcbnew.F_Cu):
                d = math.hypot(mm(p2.GetPosition().x) - x, mm(p2.GetPosition().y) - y)
                if d < 25 and (best is None or d < best[0]) and len(conn.GetConnectedItems(p2, 0)) >= n:
                    best = (d, mm(p2.GetPosition().x), mm(p2.GetPosition().y))
    P.log.append(f'{ref}.{q.GetNumber()} {net}: landet auf einer Insel, Nachbesserung ' + ('zum Pad bei (%.2f, %.2f)' % best[1:] if best else 'nicht möglich'))
    if best:
        verbinde(net, (x, y, 'F'), (best[1], best[2], 'F'))
if lose:
    P.fill()
    for ref, q, net, n in inseln()[0]:
        OFFEN.append(f'{ref}.{q.GetNumber()} {net}: nach dem Füllen nicht am Netz')
for ref in NEUE_REFS + list(LOECHER):
    P.place_ref(ref)
P.save()
for line in P.log:
    print(line)
print('OFFEN:', len(OFFEN))
for o in OFFEN:
    print('  ', o)
