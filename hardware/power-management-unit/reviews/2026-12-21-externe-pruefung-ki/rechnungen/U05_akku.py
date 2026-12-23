#!/usr/bin/env python3
"""U05: Akkualterung (Innenwiderstand, Kapazität, Zellungleichheit) gegen die Unterspannungsstufen.
Akku: 10s7p 18650, 2,5 Ah je Zelle (Produktseite), BMS 50 A dauernd, 150 A 1-3 s, Abschaltung 27,5 V = 2,75 V je Zelle.
Annahmen: Zelle DC-R 25 mOhm neu (Hochstromzelle 20 A), dazu Verbinder, BMS, Sicherung, Kabel 20 mOhm => Pack 56 mOhm neu. Dokument E2d nennt 60-100 mOhm.
Alterung bei rund 300 Vollzyklen je Jahr und Kalenderalterung: 1 Jahr R x1,25, C 90 %; Lebensende (3-5 Jahre) R x2, C 70-75 %. Kalt: 10 °C x1,6; 0 °C x2,3. Unter 15 % Ladung x1,5.
Ruhekennlinie: typische NMC/NCA-18650."""
S = [0, .02, .05, .10, .20, .30, .40, .50, .60, .70, .80, .90, 1.0]
U = [2.90, 3.12, 3.32, 3.44, 3.54, 3.60, 3.65, 3.71, 3.80, 3.91, 4.01, 4.08, 4.18]
def ocv(s):
    s = min(1, max(0, s))
    for i in range(1, len(S)):
        if s <= S[i]: return U[i - 1] + (U[i] - U[i - 1]) * (s - S[i - 1]) / (S[i] - S[i - 1])
def soc(u):
    if u <= U[0]: return 0
    if u >= U[-1]: return 1.0
    for i in range(1, len(U)):
        if u <= U[i]: return S[i - 1] + (S[i] - S[i - 1]) * (u - U[i - 1]) / (U[i] - U[i - 1])
def rp(kz, kt, s): return 10 / 7 * .025 * kz * kt * (1.5 if s < .15 else 1.0) + .020 * (1 + .2 * (kz - 1))
faelle = (('neu, 25 °C', 1.0, 1.0), ('1 Jahr, 25 °C', 1.25, 1.0), ('5 Jahre, 25 °C', 2.0, 1.0), ('neu, 10 °C', 1.0, 1.6), ('5 Jahre, 10 °C', 2.0, 1.6), ('5 Jahre, 0 °C', 2.0, 2.3))
def grenze(uab, i, kz, kt):
    """größter Ladezustand, bei dem die Klemmenspannung unter uab fällt"""
    b = 0.0
    for k in range(1001):
        s = k / 1000
        if 10 * ocv(s) - i * rp(kz, kt, s) < uab: b = s
    return b
print('Ladezustand, unterhalb dessen die Klemmenspannung bei Strom I die Schwelle unterschreitet (100 %% = nie frei davon)')
for uab, n in ((31.0, 'Software-Einbruch 31,0 V / 20 ms: Motion aus, Arme fallen'), (29.31, 'Motion-Latch U5 29,3 V / 0,13 s'), (29.06, 'Hauptschalter 29,1 V / 0,4 s: alles aus'), (27.5, 'BMS 27,5 V')):
    print('\n%s\n   %-16s %6s | %s' % (n, 'Akku', 'R mOhm', '  '.join('%5d A' % i for i in (10, 15, 20, 25, 35, 45, 60))))
    for t, kz, kt in faelle: print('   %-16s %6.0f | %s' % (t, 1e3 * rp(kz, kt, .5), '  '.join('%5.0f %%' % (100 * grenze(uab, i, kz, kt)) for i in (10, 15, 20, 25, 35, 45, 60))))
print('\nSoftwarestufen auf der gerechneten Ruhespannung (Klemme + I x 80 mOhm, Parameter source_resistance_mohm fest): Ladezustand beim Auslösen')
print('   %-16s | %s' % ('Akku', '  '.join('%s bei %2d A' % (n, i) for n in ('33,5', '33,0', '31,5') for i in (3, 15))))
for t, kz, kt in faelle:
    o = []
    for uab in (33.5, 33.0, 31.5):
        for i in (3, 15):
            b = 0
            for k in range(1001):
                s = k / 1000
                if 10 * ocv(s) - i * rp(kz, kt, s) + i * .080 < uab: b = s
            o.append('%7.1f %%   ' % (100 * b))
    print('   %-16s | %s' % (t, '  '.join(o)))
print('\nRückfahrschwelle 20 % Ladezustand mit festem battery_capacity_mah = 17500: wirklicher Rest, wenn die Anzeige 20 % zeigt (voll = 95 %)')
for c in (1.0, .9, .8, .7): d = .75 * 17.5; print('   Kapazität %3.0f %%: entnommen %.1f Ah, wirklicher Rest %4.1f %% von neu -> %s' % (c * 100, d, 100 * (.95 * c - .75), 'Reserve %.1f Ah' % ((.95 * c - .75) * 17.5) if .95 * c > .75 else 'Stufe wird nie erreicht, nur die Spannungsstufen wirken'))
print('\nZellungleichheit: Packspannung in dem Augenblick, in dem die schwächste Zellgruppe 2,75 V erreicht und das BMS die Entladung abschaltet (I klein, Gruppe hat dK weniger Ladung)')
for dk in (.0, .02, .05, .10, .15):
    for i, kz in ((3, 1.0), (15, 2.0)):
        # schwächste Gruppe bei Zellspannung 2,75 unter Last: OCV_w = 2,75 + I/7*0,025*kz*1,5
        uw = 2.75 + i / 7 * .025 * kz * 1.5; sw = soc(uw); s = sw + dk
        pack = 9 * (ocv(s) - i / 7 * .025 * kz * (1.5 if s < .15 else 1)) + 2.75 - i * .020
        print('   dK %4.0f %%, %2d A, R x%.0f: Pack %.1f V an der PMU, gerechnete Ruhespannung %.1f V -> %s' % (100 * dk, i, kz, pack, pack + i * .08, 'BMS trennt VOR Stufe 3 (31,5 V)' + (' und vor Stufe 2 (33,0 V)' if pack + i * .08 > 33 else '') if pack + i * .08 > 31.5 else 'Stufe 3 kommt zuerst'))
print('\nWas fällt weg, wenn das BMS trennt: Rechner und Logik ohne Herunterfahren, Arme fallen, Protokoll endet ohne Ursache; Einschalten geht erst nach dem Laden wieder.')
print('Ruhestrom der PMU im Aus rund 0,4-0,5 mA (B07.1): Rest nach Stufe 3 (rund 2-4 %% = 0,35-0,7 Ah neu, 0,25-0,5 Ah gealtert) reicht %d-%d Tage neu, %d-%d Tage gealtert, dann BMS-Unterspannung.' % (.35 / .0005 / 24, .7 / .0004 / 24, .25 / .0005 / 24, .5 / .0004 / 24))

print('\nZeit von Stufe 2 „zur Ladestation“ (33,0 V gerechnete Ruhespannung, 5 s) bis zum Trennen durch das BMS (schwächste Gruppe 2,75 V unter Last), Pack 17,5 Ah')
print('   %-22s %8s | %s' % ('Ladungsunterschied', 'I', 'Stufe 2 bei Rest / BMS trennt bei Rest der übrigen Zellen / Zeit dazwischen / Stufe 3 erreicht?'))
def lauf(dk, i, kz, kap=17.5, zw=None):
    zk = .025 * kz; s = .30; dt = 1.0; t2 = tb = t3 = None; t = 0
    while s > -0.02 and tb is None:
        sw = s - dk; f = 1.5 if s < .15 else 1.0; fw = 1.5 if sw < .15 else 1.0
        ug = ocv(s) - i / 7 * zk * f; uw = (ocv(sw) if sw > 0 else 2.90 + (sw / .02) * .6) - i / 7 * zk * fw
        pack = 9 * ug + uw - i * .020; ruhe = pack + i * .080
        if t2 is None and ruhe < 33.0: t2 = (t, s)
        if t3 is None and ruhe < 31.5: t3 = (t, s)
        if uw < 2.75: tb = (t, s)
        s -= i * dt / 3600 / kap; t += dt
    return t2, t3, tb
for dk in (0, .02, .05, .10):
    for i, kz in ((3, 1.0), (8, 1.25), (15, 1.25)):
        a, c, b = lauf(dk, i, kz)
        zwt = '-' if a is None or b is None else '%4.1f min' % ((b[0] - a[0]) / 60)
        print('   %4.0f %%                 %5d A | %s / %.1f %% / %s / %s' % (100 * dk, i, 'nie' if a is None else '%.1f %%' % (100 * a[1]), 100 * b[1], zwt if a else 'BMS zuerst', 'ja' if c and c[0] + 5 < b[0] else 'NEIN'))
print('Entstehen des Unterschieds: Streuung der Selbstentladung zwischen den Zellgruppen 0,2-1 %/Monat (Annahme) ohne Ausgleich: 5 % nach 5-25 Monaten, 10 % nach 10-50 Monaten.')
print('Ausgleich: übliche passive Balancer arbeiten erst ab 4,18-4,20 V je Zelle; die Station endet bei 95 % (soc_full_mv 40,8 V = 4,08 V je Zelle), dort nie.')

print('\nEmpfehlung nachgerechnet: Stufen 1/2/3 auf gerechneter Ruhespannung (Klemme + I x 80 mOhm), Verzögerung 10/5/5 s; Regel uv_warn_mv > uv_dock_mv (pmu-parameters.yaml)')
def stufen(dk, i, kz, sw, verz=(10, 5, 5), kap=17.5):
    """Zeitpunkt [s] und Restladung der starken Gruppen beim Auslösen jeder Stufe und beim Trennen durch das BMS"""
    zk = .025 * kz; s = .60; t = 0; seit = [None] * 3; aus = [None] * 3
    while s > -0.02:
        sg = s - dk; f = 1.5 if s < .15 else 1.0; fw = 1.5 if sg < .15 else 1.0
        ug = ocv(s) - i / 7 * zk * f; uw = (ocv(sg) if sg > 0 else 2.90 + (sg / .02) * .6) - i / 7 * zk * fw
        ruhe = 9 * ug + uw - i * .020 + i * .080
        for n in range(3):
            if aus[n] is None:
                if ruhe < sw[n]:
                    if seit[n] is None: seit[n] = t
                    if t - seit[n] >= verz[n]: aus[n] = (t, s)
                else: seit[n] = None
        if uw < 2.75: return aus, (t, s)
        s -= i / 3600 / kap; t += 1
    return aus, (t, s)
for name, sw in (('heute 33,5 / 33,0 / 31,5 V', (33.5, 33.0, 31.5)), ('Vorschlag 35,0 / 34,5 / 33,0 V', (35.0, 34.5, 33.0)), ('Variante 35,0 / 34,5 / 33,5 V', (35.0, 34.5, 33.5))):
    print('  ', name)
    for dk in (0, .02, .05, .10):
        for i, kz in ((3, 1.0), (8, 1.25), (15, 1.25)):
            a, b = stufen(dk, i, kz, sw)
            txt = ['%s' % ('nicht erreicht' if x is None else 'bei %4.1f %%, %5.1f min vor BMS' % (100 * x[1], (b[0] - x[0]) / 60)) for x in a]
            print('     Unterschied %3.0f %%, %2d A: Stufe 1 %s | Stufe 2 %s | Stufe 3 %s | BMS bei %.1f %%' % (100 * dk, i, txt[0], txt[1], txt[2], 100 * b[1]))

print('\nAb welchem Ladungsunterschied trennt ein BMS mit Zellgrenze 2,75 V vor der jeweiligen Stufe? (heutige Stufen, Verzögerungen eingerechnet)')
for i, kz in ((3, 1.0), (8, 1.25), (15, 1.25)):
    e = []
    for n in range(3):
        g = None
        for z in range(0, 201):
            a, b = stufen(z / 1000, i, kz, (33.5, 33.0, 31.5))
            if a[n] is None: g = z / 10; break
        e.append(g)
    dk = e[2] / 100; a, b = stufen(dk, i, kz, (33.5, 33.0, 31.5)); f = 1.5; zk = .025 * kz
    dU = ocv(b[1]) - (ocv(b[1] - dk) if b[1] > dk else 2.90 + ((b[1] - dk) / .02) * .6)
    print('   %2d A: vor Stufe 3 ab %.1f %% (Rückstand der schwächsten Gruppe dann %.2f V), vor Stufe 2 ab %.1f %%, vor Stufe 1 ab %.1f %%' % (i, e[2], dU, e[1], e[0]))
