"""W01, Aufgabe 4a: Teilschluss 100 Ohm .. 100 kOhm und Leckstrom fuer alle 107 Kondensatoren der Platine.
Je Kondensator: Knotenspannung, Ersatzwiderstand, Wirkung und Klasse je Zustand (A aus, B gesperrt, C freigegeben, D Rueckspeisung)
sowie der kritische Widerstand (typisch / unguenstigste Toleranz), ab dem Schutz oder Grenzwert verloren geht.
Kennwerte: LM74930 SNOSDF6 6.5, TPS4811 SLUSEE5E 6.5, TPS2663 SLVSE94G, LM339B, TLV3011B, REF5025, LTC2954, Netzliste (modell/bauteile.json)."""
import csv, json, math, sys
from pathlib import Path
A = Path('A'); R_ = A / 'rechnungen'
B = json.load(open(A / 'modell/bauteile.json'))
RL = [100.0, 1e3, 1e4, 1e5]
P_G = 0.7            # W: Riss in 0805 mit 100 K/W auf 60 °C warmer Platine erreicht 130 °C (Tg)
par = lambda *r: 1 / sum(1 / x for x in r)
Z = []               # (C, R, U_knoten, I, P_riss, Wirkung, [A,B,C,D], Erkennung)
KR = {}              # C -> (typisch, unguenstig, Bedeutung)
def add(c, r, u, wirk, kl, erk, p=None):
    p = u * u / r if p is None else p
    Z.append((c, r, u, u / r, p, wirk, list(kl), erk))
def leistung(cs, u, zst, erk, extra='', rkrit=None):
    """Kondensator an einer niederohmigen 42-V-Schiene: Waerme im Riss."""
    for c in cs:
        for r in RL:
            p = u * u / r
            heiss = p >= P_G
            add(c, r, u, f'{u/r*1e3:.3g} mA, {p:.2g} W im Riss' + (' – ueber Tg, kein Schutz spricht an' if heiss else ' – ohne Wirkung') + extra, ['G' if (heiss and s in zst) else 'S' for s in 'ABCD'], erk if heiss else '-')
        KR[c] = (u * u / P_G, u * u / 0.35, 'Waerme im Riss ueber 0,7 W bzw. 0,35 W')
# ---- 42-V-Schienen
leistung(['C1'], 42.0, 'ABCD', 'keine: liegt vor Hauptschalter und INA228-Abgriff, Strom unter jeder Schwelle', '; auch bei ausgeschaltetem Geraet')
leistung(['C21', 'C26', 'C408', 'C409', 'C410'], 42.0, 'BCD', 'keine: Hauptschalter 80 A, Ruhestrompruefung misst nur den Motion-Strom')
leistung(['C22', 'C27'], 42.0, 'BCD', 'keine: eFuse-Grenze 2,98 bzw. 1,98 A')
leistung(['C300', 'C312', 'C313'], 42.0, 'CD', 'keine: Ruhestrompruefung erst ab 12 A')
# C8 hinter R418 (100 Ohm, 0,125 W)
for r in RL:
    i = 42 / (100 + r); pr, pc = i * i * 100, i * i * r
    g = pc >= P_G or pr > 0.25
    add('C8', r, i * r, f'VS von U2 {i*r:.1f} V, {pc:.2g} W im Riss, {pr:.2g} W in R418 (0,125 W)', ['S', 'G' if g else 'S', 'G' if g else 'S', 'G' if g else 'S'], 'keine; bei 100 Ohm brennt R418 durch, dann RAMP_TIMEOUT' if g else '-', pc)
KR['C8'] = (42 ** 2 / P_G, 42 ** 2 / 0.35, 'Waerme im Riss')
# C242 hinter R225 (10 Ohm), vor dem Hauptschalter
for r in RL:
    i = 42 / (10 + r); pc = i * i * r; pr = i * i * 10
    add('C242', r, i * r, f'Akkumessung {-(1-i*r/42)*100:.2g} %, {pc:.2g} W im Riss, {pr:.2g} W in R225', ['G' if pc >= P_G else 'S'] * 4, 'keine, auch im ausgeschalteten Zustand (bei 100 Ohm brennt R225 durch: DIP_STOP)' if pc >= P_G else '-', pc)
KR['C242'] = (42 ** 2 / P_G, 42 ** 2 / 0.35, 'Waerme im Riss')
# ---- 5-V-, 3,3-V-, 10-V-, 2,5-V-Schienen
for c in ('C207', 'C209', 'C236', 'C237', 'C246'):
    for r in RL: add(c, r, 5.0, f'{5/r*1e3:.3g} mA, {25/r:.2g} W, ohne Wirkung auf 5 V', 'SSSS', '-')
    KR[c] = (25 / P_G, 25 / 0.35, 'Waerme im Riss')
for c in ('C30', 'C205', 'C206', 'C208', 'C221', 'C222', 'C223', 'C224', 'C225', 'C226', 'C228', 'C234', 'C235', 'C238', 'C239', 'C240', 'C258', 'C402', 'C405'):
    for r in RL: add(c, r, 3.3, f'{3.3/r*1e3:.3g} mA, {3.3**2/r:.2g} W, ohne Wirkung auf 3,3 V (U12 1 A)', 'SSSS', '-')
    KR[c] = (3.3 ** 2 / P_G, 3.3 ** 2 / 0.35, 'Waerme im Riss')
for c in ('C301', 'C302', 'C304', 'C308', 'C309'):
    for r in RL:
        i = 10.0 / r; pl = 32 * i
        aus = i > 0.045 or pl > 1.5
        add(c, r, 10.0, f'{i*1e3:.3g} mA aus U30 (Grenze 51 bis 200 mA), {pl:.2g} W in U30: ' + ('CHOP_10V bricht ein, Chopper aus' if aus else 'ohne Wirkung'), ['S', 'S', 'E' if aus else 'S', 'G' if aus else 'S'], 'CHOP_NOT_READY nach 0,3 s' if aus else '-')
    KR[c] = (10 / 0.045, 32 * 10 / 1.0, 'U30 an der Strom- bzw. Waermegrenze')
for c in ('C303', 'C311'):
    for r in RL:
        i = 2.5 / r; aus = i > 0.010
        add(c, r, 2.5, f'{i*1e3:.3g} mA aus U31 (zugesichert 10 mA): ' + ('Referenz faellt, U36 nimmt die Freigabe weg' if aus else f'Referenz {-i*1e3*0.05:.2g} mV'), ['S', 'S', 'E' if aus else 'S', 'G' if aus else 'S'], 'CHOP_NOT_READY' if aus else '-')
    KR[c] = (250, 250, 'REF5025 ueber 10 mA')
# ---- AON
iaon = 0.5e-3
for c in ['C201'] + [f'C{n}' for n in (210, 211, 212, 213, 214, 215, 216, 217, 218, 219, 220, 227, 229, 230, 231, 232, 233, 255, 256, 257)]:
    for r in RL:
        need = (3.3 / r + iaon) * 9.98e3 + 3.7
        t = 'AON_3V3 bricht ein: Hauptschalter faellt bzw. laesst sich nicht einschalten' if need > 42 else f'Geraet geht unter {need:.0f} V Akkuspannung von selbst aus' if need > 29 else 'ohne Wirkung'
        add(c, r, 3.3 if need < 42 else 0.3, f'{3.3/r*1e3:.3g} mA ueber R200/R201 (9,98 kOhm): {t}', 'SSSS', 'sichtbar: Geraet aus' if need > 29 else '-', 3.3 ** 2 / r if need < 42 else 0.02)
    KR[c] = (3.3 / ((42 - 3.7) / 9.98e3 - iaon), 3.3 / ((29 - 3.7) / 9.98e3 - iaon), 'AON-Speisung reicht bei 42 V bzw. 29 V nicht mehr (sichere Seite)')
for r in RL:
    v = 42 * r / (r + 9.98e3) - iaon * par(r, 9.98e3)
    add('C200', r, max(v, 0), f'AON_LDO_IN {max(v,0):.1f} V statt {42-iaon*9.98e3:.1f} V' + (': AON aus, Hauptschalter faellt' if v < 3.7 else ''), 'SSSS', 'sichtbar: Geraet aus' if v < 3.7 else '-')
KR['C200'] = (9.98e3 * 3.7 / (42 - 3.7 - iaon * 9.98e3), 9.98e3 * 3.7 / (29 - 3.7 - iaon * 9.98e3), 'AON aus (sichere Seite)')
# ---- Schwellenteiler
def teiler(c, ro, ru, vt, name, sinn, fenster, kl_aus, erk, vtmax=None, rs=0):
    v0 = vt * (1 + ro / ru)
    for r in RL:
        v = vt * (1 + ro / par(ru, r)); aus = v > fenster
        add(c, r, vt, f'{name} {v:.1f} V statt {v0:.1f} V' + (f' – {sinn}' if aus else ''), kl_aus if aus else 'SSSS', erk if aus else '-', vt * vt / r)
    # kritisch: v(r) = fenster
    k = (fenster / vt - 1) / ro - 1 / ru
    KR[c] = (1 / k if k > 0 else float('inf'), 1 / ((fenster / (vtmax or vt) - 1) / ro - 1 / ru) if (fenster / (vtmax or vt) - 1) / ro > 1 / ru else float('inf'), f'{name} ueber {fenster:g} V')
teiler('C6', 523e3, 10.1e3, 0.55, 'Unterspannung aus', 'Hauptschalter schaltet zu frueh ab oder nicht ein (sichere Seite)', 31.0, 'SSSS', 'sichtbar', 0.573)
teiler('C7', 732e3, 10e3, 0.60, 'Ueberspannung aus', 'Ueberspannungsabschaltung ausserhalb 44 bis 47 V bzw. ueber 50 V weg', 47.0, 'SVVV', 'keine Meldung', 0.63)
teiler('C406', 226e3, 10e3, 1.11, 'Motion-Unterspannung aus', 'Gate schliesst nicht oder faellt frueh (sichere Seite)', 29.0, 'SSSS', 'RAMP_TIMEOUT', 1.15)
teiler('C401', 226e3, 10e3, 1.242, 'Latch-Unterspannung', 'Freigabe nicht moeglich oder frueher Stopp (sichere Seite)', 31.0, 'SSSS', 'LATCH_CLEARED', 1.26)
teiler('C305', 161.4e3, 10e3, 2.5, 'Chopper ein', 'Chopper schaltet erst ueber der 46-V-Stufe oder nie, Meldung bleibt „bereit“', 45.5, 'SSVG', 'keine; CHOP_READY prueft nur die Referenz', 2.52)
teiler('C306', 174e3, 10e3, 2.5, '46-V-Stufe', '46-V-Abschaltung kommt ueber 48 V bzw. nie', 48.0, 'SSVV', 'keine', 2.52)
# ---- Zeitglieder U1/U2
def timer(c, cf, rp, i, v, name, kl='SVVV'):
    it, ii = i; vt, vi = v
    for r in RL:
        rq = par(rp, r); vm = it * rq
        if vm <= vt: add(c, r, vm, f'Zeitkondensator erreicht nur {vm:.2f} V statt {vt} V: {name} loest nie aus', kl, 'keine')
        else: add(c, r, vt, f'Abschaltzeit {-rq*cf*math.log(1-vt/vm)*1e3:.0f} ms statt {-rp*cf*math.log(1-vt/(it*rp))*1e3:.0f} ms', 'SSSS', '-')
    def rk(vv, ii_):
        x = vv / ii_; return 1 / (1 / x - 1 / rp)
    KR[c] = (rk(vt, it), rk(vi, ii), f'{name} loest nie aus')
timer('C3', 33e-6, 100e3, (85e-6, 65e-6), (1.2, 1.4), 'Ueberstromstufe des Hauptschalters (80 A)')
timer('C10', 10e-6, 100e3, (82e-6, 73e-6), (1.2, 1.3), 'Ueberstromstufe des Motion-Gates (60 A)', 'SSVV')
# ---- Kurzschlussstufen
def scp(c, risc, i, voff, rs, name, imax, kl='SVVV'):
    for r in RL:
        v = voff * (1 + risc / r) + i * risc; a = v / rs
        aus = a > imax
        add(c, r, 0.04, f'{name} {a:.0f} A statt {(voff+i*risc)/rs:.0f} A' + (' – ausserhalb der Toleranz' if aus else ''), kl if aus else 'SSSS', 'keine' if aus else '-', 1e-6)
    KR[c] = (risc * voff / (imax * rs - voff - i * risc), risc * voff * 1.1 / max(imax * rs - voff * 1.1 - i * 1.09 * risc, 1e-9), f'{name} ueber {imax:.0f} A')
scp('C5', 3650, 11e-6, 20e-3, 0.5e-3, 'Kurzschlussstufe Hauptschalter', 150)
scp('C12', 2740, 15.6e-6, 7.3e-3, 0.5e-3, 'Kurzschlussstufe Motion-Gate', 130, 'SSVV')
for c, n in (('C4', 'U1 CS+'), ('C11', 'U2 CS+')):
    for r in RL: add(c, r, 0.002, f'{n}: der Strommessverstaerker haelt beide Anschluesse auf gleicher Spannung, durch den Riss fliesst praktisch kein Strom', 'SSSS', '-', 1e-6)
    KR[c] = (0, 0, 'unkritisch')
# ---- Ladungspumpen
for r in RL:
    i = 12.0 / r; v = min(12.2, 2.7e-3 * r)
    zu = v < 6.6; tot = v < 5.5
    add('C2', r, v, f'CAP–VS {v:.1f} V: ' + ('Unterspannung der Ladungspumpe, beide Gates fallen, Hauptschalter aus' if tot else 'Gates mit verminderter Spannung' if zu else 'ohne Wirkung'), 'SSSS' if not (zu and not tot) else 'SVVV', 'sichtbar: Geraet aus' if tot else '-')
KR['C2'] = (6.6 / 2.7e-3, 9.2 / 1.3e-3, 'Gate-Spannung unter 6,6 V bzw. unter 9,2 V')
for c in ('C9', 'C29'):
    for r in RL:
        v = min(12.0, 100e-6 * r)
        t = 'BST-Unterspannung (6,0 bis 6,9 V): Gate faellt ohne gesicherten Ableitstrom, 60 bis 80 ms Linearbetrieb moeglich' if v < 6.5 else 'Treiberspannung %.1f V (unguenstig %.1f V)' % (v, min(12, 80e-6 * r))
        add(c, r, v, t, 'SSGS' if v < 6.5 else 'SSSS', 'CHOP_NOT_READY nach 0,3 s, zu spaet fuer Q7/Q8' if v < 6.5 else 'TH21 bei 80 µA und warmer Platine', v * v / r)
    KR[c] = (6.5 / 100e-6, 6.9 / 80e-6, 'BST–SRC unter der Unterspannungsschwelle')
# ---- C400 vom Gate-Knoten nach Masse
def c400(r, vb=42.0, vth=4.0):
    rr = r + 1e3; k = rr / (rr + 180e3); vg = k * (vb + 12)
    if vg - vb >= 6.0: return vb, vg - vb
    vs = min(vb, max(0.0, (12 * k - vth) / (1 - k)));  # Sourcefolger: vg = k (vs+12), vg = vs+vth
    return vs, vth
for r in RL:
    vs, vgs = c400(r)
    add('C400', r, vs + vgs, f'Gate-Knoten kann {vs:.0f} V am Motion-Bus halten: ' + ('Q7/Q8 zwangsweise im Linearbetrieb, Bus bricht ein' if vs < 41.9 else 'ohne Wirkung'), 'SSGG' if vs < 41.9 else 'SSSS', 'CHOP_NOT_READY erst nach Bus unter 20 V und 0,3 s, danach geplanter Stopp bis 10 s mit anstehendem Gate-Befehl')
def suche(ziel, vb):
    lo, hi = 1e4, 1e8
    for _ in range(80):
        m = math.sqrt(lo * hi); k = (m + 1e3) / (m + 181e3)
        if k * (vb + 12) - vb < ziel: lo = m
        else: hi = m
    return hi
KR['C400'] = (suche(4.5, 42.0), suche(6.0, 42.0), 'V(GS) unter 4,5 V bzw. unter 6 V bei 42 V')
# ---- Temperaturdiode, IMON, Referenz U5
vthd = 1.380649e-23 * (150 + 273) / 1.602e-19 * math.log(16)          # Schwelle Delta-V_BE bei 150 °C
for r in RL:
    d = 150e-6 * r
    if 10e-6 * r < 0.4:
        aus = d < vthd; add('C13', r, min(0.6, 160e-6 * r), f'Diodenstrom fliesst durch den Riss: Delta-V {d*1e3:.0f} mV gegen {vthd*1e3:.0f} mV bei 150 °C – ' + ('Uebertemperaturabschaltung blind' if aus else 'meldet sofort Uebertemperatur (sichere Seite)'), 'SSVV' if aus else 'SSSS', 'keine' if aus else 'HW_MOTION_OVERTEMP')
    else: add('C13', r, 0.6, f'Anzeige zu heiss, Abschaltung frueher (sichere Seite): Leck {0.6/r*1e6:.0f} µA von 10 µA', 'SSSS', 'HW_MOTION_OVERTEMP')
KR['C13'] = (vthd / 150e-6, vthd / 150e-6 * 1.1, 'Delta-V unter der Ausloeseschwelle')
rq = par(10e3, 20e3 + 10e3) ; # nur zur Kontrolle
def imon(c, q, zusatz=''):
    f0 = 100e3 / (100e3 + q) if c == 'C251' else 1
    for r in RL:
        f = par(r, 100e3) / (par(r, 100e3) + q) / (100e3 / (100e3 + q))
        sch = 12 / f; aus = sch > 13
        add(c, r, 0.12, f'Motion-Strom wird mit Faktor {f:.2f} gelesen, Ruhestrompruefung wirkt ab {sch:.0f} A statt 12 A' + (' – ueber der Leitungsgrenze 13 A' if aus else ''), 'SSVS' if aus else 'SSSS', 'keine' if aus else '-', 1e-6)
    # kritisch: Faktor 12/13
    x = 12 / 13 * 100e3 / (100e3 + q); rp = x * q / (1 - x); KR[c] = (1 / (1 / rp - 1 / 100e3), 1 / (1 / rp - 1 / 100e3) * 1.6, 'Ruhestrompruefung ueber 13 A')
imon('C28', 7.5e3); imon('C251', 7.5e3)
for r in RL:
    i = 1.242 / r; aus = i > 0.5e-3
    add('C31', r, 1.242, f'{i*1e3:.2g} mA aus dem Referenzausgang von U5 (zugesichert 0,5 mA)' + (': Referenz und 29,3-V-Schwelle sinken' if aus else ''), 'SSVV' if aus else 'SSSS', 'keine' if aus else '-')
KR['C31'] = (1.242 / 1e-3, 1.242 / 0.5e-3, 'Referenzstrom ueber 0,5 mA')
# ---- eFuse-Rampe
for c, n in (('C20', 'PC'), ('C25', '5-V')):
    for r in RL: add(c, r, 2e-6 * r, f'dVdT haelt nur {2e-6*r:.2g} V: Ausgang {25*2e-6*r:.2g} V, eFuse im Linearbetrieb, Waermeabschaltung, {n}-Zweig aus', 'SSSS', 'PC_EFUSE_FAULT/HEARTBEAT_LOST bzw. 3,3 V fehlt')
    KR[c] = (42 / 25 / 2e-6, 42 / 25 / 1.75e-6, 'Ausgang erreicht 42 V nicht (sichere Seite)')
# ---- LTC2954
for r in RL:
    add('C203', r, 3e-6 * r, f'ONT erreicht {3e-6*r:.2g} V (Schwelle 1,2 V bei 3 µA): Einschalten ueber den Taster nicht mehr moeglich', 'SSSS', 'sichtbar: Geraet startet nicht')
    add('C204', r, 3e-6 * r, f'PDT erreicht {3e-6*r:.2g} V: das harte Ausschalten durch langen Druck kommt nie', 'SVVV', 'keine; faellt erst bei der Anforderung auf')
KR['C203'] = (1.2 / 3e-6, 1.3 / 2.4e-6, 'Einschalten unmoeglich'); KR['C204'] = (1.2 / 3e-6, 1.3 / 2.4e-6, 'hartes Ausschalten verloren')
for r in RL:
    v = 3.3 * r / (r + 10e3)
    add('C202', r, v, f'PB_RAW_N {v:.2f} V (Schmitt 0,98 bis 1,32 V fallend): ' + ('gilt als gedrueckt, kein Start bzw. Herunterfahren und Aus' if v < 1.32 else 'ohne Wirkung'), 'SSSS', 'BUTTON_SHUTDOWN' if v < 1.32 else '-')
KR['C202'] = (10e3 * 1.15 / (3.3 - 1.15), 10e3 * 1.32 / (3.3 - 1.32), 'gilt als gedrueckt (sichere Seite)')
for r in RL:
    v = 3.3 * r / (r + 4.7e3); aus = v < 1.6
    add('C254', r, v, f'MAIN_CAPTURE_RC {v:.2f} V (Einschaltschwelle U62 1,48 bis 2,06 V): ' + ('Erfassung von Hauptfehler und 3,3-V-Ausfall wird nie scharf' if aus else 'ohne Wirkung'), 'SVVV' if aus else 'SSSS', 'keine' if aus else '-')
KR['C254'] = (4.7e3 * 1.75 / (3.3 - 1.75), 4.7e3 * 2.06 / (3.2 - 2.06), 'Fehlererfassung wird nicht scharf')
for r in RL:
    v = 3.3 * r / (r + 47e3)
    add('C407', r, v, f'MAIN_FAULT_N {v:.2f} V: ' + ('gilt als Fehler, Hauptschalter aus und verriegelt (sichere Seite)' if v < 0.8 else 'zwischen 0,8 und 2,0 V, kann jederzeit abschalten' if v < 2.0 else 'ohne Wirkung'), 'SSSS', 'Hauptfehlerlatch' if v < 2 else '-')
KR['C407'] = (47e3 * 1.5 / 1.8, 47e3 * 2.0 / 1.3, 'gilt als Fehler (sichere Seite)')
# ---- Freigabeschleife
for r in RL:
    ru = par(1.5e3, r); v = 3.3 * ru / (ru + 440)
    add('C243', r, v, f'PERMIT_RAW {v:.2f} V statt 2,55 V, Zeitkonstante bei offener Schleife {ru*1e-7*1e6:.0f} µs statt 150 µs: ' + ('Motion gesperrt (sichere Seite)' if v < 1.32 else 'Einschaltschwelle 2,06 V nicht mehr sicher, spricht auf kuerzere Unterbrechungen an' if v < 2.06 else 'ohne Wirkung'), 'SSSS', 'PERMIT_LOOP_OPEN' if v < 1.32 else '-')
KR['C243'] = (1 / (1 / (440 * 1.15 / 2.15) - 1 / 1.5e3), 1 / (1 / (440 * 2.06 / 1.24) - 1 / 1.5e3), 'Motion gesperrt (sichere Seite)')
# ---- ADC
def busteiler(c, q, hinten, wer):
    for r in RL:
        f = (par(r, 100e3) / (par(r, 100e3) + 0) if False else None)
    f0 = par(10e3, 100e3) / (par(10e3, 100e3) + 200e3)
    for r in RL:
        ru = par(10e3, 100e3, r); f = ru / (ru + 200e3) / f0; u = 42 * f
        if wer == 'SYS': add(c, r, 42 * f0 * f, f'Systembus wird mit {f*100:.0f} % gelesen; Ueberspannung wird weiter aus Akku- und Motion-Messung erkannt (Hoechstwert)', 'SSSS', '-', 1e-5)
        else:
            blind = 42 - u >= 3.0
            add(c, r, 42 * f0 * f, f'Motion-Bus wird mit {f*100:.0f} % gelesen ({u:.1f} V bei 42 V)' + (': Pruefung „Motion-Schalter defekt“ blind, naechste Freigabe endet mit RAMP_TIMEOUT' if blind else ''), 'SEEE' if blind else 'SSSS', 'RAMP_TIMEOUT bei der naechsten Freigabe' if blind else '-', 1e-5)
    k = lambda a: 1 / (1 / par(10e3, 100e3) * (1 / a - 1))     # kleine Naeherung: f = a
    KR[c] = (k(1 - 3 / 42) if wer != 'SYS' else 0, k(1 - 3 / 29) if wer != 'SYS' else 0, 'Anzeige 3 V zu klein' if wer != 'SYS' else 'unkritisch (redundant)')
busteiler('C247', 0, 0, 'SYS'); busteiler('C248', 0, 0, 'SYS'); busteiler('C249', 0, 0, 'MOT'); busteiler('C250', 0, 0, 'MOT')
def ntc_r(t): return 1e4 * math.exp(3380 * (1 / (t + 273.15) - 1 / 298.15))
def ntc_t(r): return 1 / (1 / 298.15 + math.log(r / 1e4) / 3380) - 273.15
for c, n in (('C252', 'TH20'), ('C253', 'TH21')):
    for r in RL:
        t = ntc_t(par(r, ntc_r(40))); t2 = ntc_t(par(r, ntc_r(80)))
        ung = par(r, ntc_r(40)) / (par(r, ntc_r(40)) + 1e4) < 0.01
        add(c, r, 3.3 * par(r, ntc_r(40)) / (par(r, ntc_r(40)) + 1e4), f'{n} zeigt {t:.0f} °C statt 40 °C, {t2:.0f} °C statt 80 °C (zu heiss, sichere Seite)' + ('; ungueltig' if ung else ''), 'SSSS', 'T_WARN/T_STOP bzw. T_SENSOR_INVALID' if t > 70 or ung else '-', 1e-3)
    KR[c] = (1 / (1 / ntc_r(80) - 1 / ntc_r(40)), 0, 'Fehlabschaltung (sichere Seite)')
for r in RL:
    tb = lambda q: 1 / (1 / 298.15 + math.log(q / 1e4) / 3970) - 273.15; t = 'meldet sofort Uebertemperatur' if par(r, 1e4) < 1101 else 'Abschaltung bei %.0f °C statt 84 °C' % tb(1 / (1 / 1101 - 1 / r))
    aus = par(r, 1e4) < 1101
    add('C307', r, 2.5 * par(r, 1e4) / (par(r, 1e4) + 1e4), t + ' (sichere Seite)', 'SSSG' if aus else 'SSSS', 'CHOP_FAULT_N' if aus else '-')
KR['C307'] = (1 / (1 / 1101 - 1 / 1e4), 0, 'meldet Uebertemperatur (beim Bremsen G)')
for r in RL: add('C310', r, 1.0, 'nur Anzeige und Warnung der Banktemperatur, zeigt zu heiss', 'SSSS', '-', 1e-4)
KR['C310'] = (0, 0, 'Telemetrie')
for r in RL:
    f = r / (r + 20); aus = 50 / f > 55
    add('C241', r, 0.025, f'Akkustrom wird mit Faktor {f:.3f} gelesen: I_STOP bei {50/f:.0f} A statt 50 A', 'SVVV' if aus else 'SSSS', 'keine' if aus else '-', 1e-5)
KR['C241'] = (20 * 50 / 5, 20 * 50 / 5, 'I_STOP ueber 55 A')
for r in RL:
    i = 3.3 / r + 9e-3; aus = i > 0.040
    add('C403', r, 3.3, f'{i*1e3:.0f} mA aus U401 (Grenze 40 mA)' + (': Versorgung des Stromsensors faellt aus' if aus else ''), 'SEEE' if aus else 'SSSS', 'HALL_SIGNAL_INVALID nach 0,2 s' if aus else '-')
KR['C403'] = (3.3 / 0.031, 3.3 / 0.031, 'U401 begrenzt')
for r in RL:
    f = r / (r + 1e3); null = (1.65 * f - 1.65) / 0.132; lade = (0.0)
    unter = 1.65 * f < 0.3
    schw = (1.65 / f - 1.65) / 0.132 + 1.0 / f
    add('C404', r, 1.65 * f, 'Ausgang unter 0,3 V: als ungueltig erkannt' if unter else f'Ladestrom wird um {null:.1f} A zu klein gelesen, Laden wird erst ab rund {schw:.1f} A erkannt (statt 1 A)', 'SEEE' if unter else ('SVVV' if schw > 2 else 'SSSS'), 'HALL_SIGNAL_INVALID' if unter else ('keine' if schw > 2 else '-'))
KR['C404'] = (1.65e3 / 0.13 , 1.65e3 / 0.13, 'Ladeerkennung um 1 A verschoben')
for r in RL: add('C244', r, 0.0, 'Abschluss nicht bestueckt (R243/R244), Knoten frei', 'SSSS', '-', 0.0)
KR['C244'] = (0, 0, 'unkritisch')
for r in RL: add('C245', r, 0.0, 'Gehaeuse ueber den Riss statt ueber 1 MOhm an LOGIC_GND; ohne zweiten Fehler ohne Strom', 'SSSS', '-', 0.0)
KR['C245'] = (0, 0, 'nur mit zweitem Fehler')
if __name__ == '__main__':
    alle = {r for r in B if r[0] == 'C' and r[1:].isdigit()}
    da = {z[0] for z in Z}
    print('Kondensatoren', len(alle), 'bearbeitet', len(da), 'fehlend', sorted(alle - da), 'fremd', sorted(da - alle))
    f = lambda x: '%.3g' % x
    with open(R_ / 'W01_leck.csv', 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh, delimiter=';'); w.writerow(['Kondensator', 'Wert', 'Netze', 'Teilschluss Ohm', 'Spannung am Riss V', 'Strom mA', 'Verlust W', 'Wirkung', 'A aus', 'B gesperrt', 'C freigegeben', 'D Rückspeisung', 'erkannt durch'])
        for c, r, u, i, p, t, kl, e in sorted(Z, key=lambda z: (int(z[0][1:]), z[1])):
            w.writerow([c, B[c]['wert'], '–'.join(B[c]['pins'][q]['netz'] for q in ('1', '2')), f(r), f(u), f(u / r * 1e3), f(p), t] + kl + [e])
    with open(R_ / 'W01_leck_grenzen.csv', 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh, delimiter=';'); w.writerow(['Kondensator', 'kritischer Widerstand typisch Ohm', 'ungünstig Ohm', 'Bedeutung'])
        for c in sorted(KR, key=lambda c: int(c[1:])): w.writerow([c, f(KR[c][0]), f(KR[c][1]), KR[c][2]])
    import collections
    print(collections.Counter(k for z in Z for k in z[6]))
    n = collections.OrderedDict()
    for z in sorted(Z, key=lambda z: (int(z[0][1:]), z[1])):
        k = ''.join(z[6]); 
        if k != 'SSSS': print(z[0], f(z[1]), k, '|', z[5][:150], '| ERK', z[7][:80])
