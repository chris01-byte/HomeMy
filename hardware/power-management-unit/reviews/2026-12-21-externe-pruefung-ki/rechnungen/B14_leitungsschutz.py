#!/usr/bin/python3.12
"""B14.5 (Auftrag aus B02.7): Folgen fehlender Abgangssicherungen. Fehlerstrom in EINEM Abgang, den keine Stufe abschaltet:
 - Hardware Motion-Überstrom 57,1–64,4 A (Toleranz lt. POWER_STAGE; hier nur als Obergrenze benutzt), Haupt-Überstrom 80 A,
 - Firmware: Warnung > 45 A, Stopp > 50 A Gesamtstrom nach 2 s (SW-001).
 a) Leitung: ein Knoten je Meter, Wärmeabgabe h am Isoliermantel: 24 W/(m² K) einzeln frei in Luft (passt zum Tabellenwert 19 A für 1,0 mm²
    bei 30 °C und 70 °C Leiter), 12 im Gehäuse locker verlegt, 6 gebündelt oder verdeckt. PVC-Isolierung.
 b) Stecker MSTB 2,5: Erwärmung aus der Deratingkurve (12 A bei 65 °C, Grenze 100 °C): dT = 35 K*(I/12)².
 c) Randschiene MOTION_BUS_P auf der Platine (3 mm breit, F und B je 70 µm, x=275..278): zeitabhängig mit B14_puls.Lokal."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from B14_puls import *

RHO, AL = 1.7241e-8, 0.00393
def leitung(q, d_iso, I, h, Ta=40.0, T0=None, t_end=600.0):
    """q mm², d_iso Außendurchmesser mm. Rückgabe: Endtemperatur, Zeit bis 105/160/300 °C"""
    r = 1.05 * RHO / (q * 1e-6)                                   # Litzenzuschlag 5 %
    cv = 3.45e6 * q * 1e-6 + 1.8e6 * (math.pi * d_iso ** 2 / 4 - q) * 1e-6 * 0.9
    U = math.pi * d_iso * 1e-3
    T = T0 if T0 is not None else Ta + 10; t, dt = 0.0, 0.05; zeit = {}
    while t < t_end:
        T += dt * (I * I * r * (1 + AL * (T - 20)) - h * U * (T - Ta)) / cv; t += dt
        for g in (105, 160, 300):
            if T >= g and g not in zeit: zeit[g] = round(t, 1)
        if T > 600: break
    return T, zeit
def zulaessig(q, d_iso, Tmax, h, Ta=40.0):
    r = 1.05 * RHO / (q * 1e-6) * (1 + AL * (Tmax - 20))
    return math.sqrt(h * math.pi * d_iso * 1e-3 * (Tmax - Ta) / r)
print('a) Leitungen (PVC, 40 °C Umgebung)')
for nm, q, d in (('J8 Lift 1,0 mm²', 1.0, 2.6), ('J7 und J12 1,5 mm²', 1.5, 3.0), ('Arme 4 mm²', 4.0, 4.2), ('Akku 6 mm² Silikon', 6.0, 4.9)):
    print('  %-22s Dauerstrom frei/locker/gebündelt: 70 °C Leiter %s A; 105 °C %s A%s' % (nm, '/'.join('%.0f' % zulaessig(q, d, 70, h) for h in (24, 12, 6)), '/'.join('%.0f' % zulaessig(q, d, 105, h) for h in (24, 12, 6)), '; 180 °C ' + '/'.join('%.0f' % zulaessig(q, d, 180, h) for h in (24, 12, 6)) + ' A' if 'Silikon' in nm else ''))
    for I in ((18, 25, 35, 45, 57) if q < 2 else (50, 57, 64)):
        for h in (24, 12, 6):
            T, z = leitung(q, d, I, h)
            print('      %2d A, h=%2d: nach 10 min %s; Zeit bis 105/160/300 °C: %s s' % (I, h, '%.0f °C' % T if T < 600 else '> 600 °C (abgebrochen)', '/'.join(str(z.get(g, '–')) for g in (105, 160, 300))))
print('b) Stecker MSTB 2,5 2-polig: 12 A bis 65 °C Umgebung (MVSTBR/MSTBV-Kurve), Grenze 100 °C')
for I in (8, 10, 10.5, 12, 15, 17.8, 19, 25):
    print('      %4.1f A: Eigenerwärmung %.0f K; bei 40/60/80 °C Umgebung am Stecker %s °C' % (I, 35 * (I / 12) ** 2, '/'.join('%.0f' % (u + 35 * (I / 12) ** 2) for u in (40, 60, 80))))
print('c) Randschiene 3 mm × 2 × 70 µm: Streifenmodell quer zur Schiene (x=100..280, 0,5-mm-Zellen, 4 Lagen, Bedeckung gemittelt über y=45..100),')
print('   Oberfläche h=5+5 W/(m² K), Luft 40 °C, Start 60 °C')
dx, nx = 0.5e-3, 360
cov = {l: FEIN[l][180:400, 400:1120].mean(0).reshape(nx, 2).mean(1) for l in LAGEN}
frd = {'F': .075e-3, 'I1': .62e-3, 'I2': .62e-3, 'B': .075e-3}
N = 4 * nx; ix = {l: np.arange(nx) + k * nx for k, l in enumerate(LAGEN)}
I_, J_, g_ = [], [], []; kap = np.zeros(N)
for l in LAGEN:
    k = K_CU * T_CU[l] * cov[l] + K_XY * frd[l]
    I_.append(ix[l][:-1]); J_.append(ix[l][1:]); g_.append(2 * k[:-1] * k[1:] / (k[:-1] + k[1:]) / dx)      # je Meter Schienenlänge
    kap[ix[l]] = dx * (C_CU * T_CU[l] * cov[l] + C_FR4 * (frd[l] + T_CU[l] * (1 - cov[l])))
for (o, u), dd in zip((('F', 'I1'), ('I1', 'I2'), ('I2', 'B')), D_ISO):
    I_.append(ix[o]); J_.append(ix[u]); g_.append(np.full(nx, K_Z * dx / dd))
I_, J_, g_ = map(np.concatenate, (I_, J_, g_))
dg = np.zeros(N); np.add.at(dg, I_, g_); np.add.at(dg, J_, g_)
ob = np.zeros(N); ob[ix['F']] = 5 * dx; ob[ix['B']] = 5 * dx
nn = np.arange(N)
K0 = sp.coo_matrix((np.concatenate([-g_, -g_, dg + ob]), (np.concatenate([I_, J_, nn]), np.concatenate([J_, I_, nn]))), shape=(N, N)).tocsc()
xs = 100 + (np.arange(nx) + .5) * .5
sch = np.where((xs > 275) & (xs < 278))[0]
zel = np.concatenate([ix['F'][sch], ix['B'][sch]]); Aq = 2 * 3e-3 * 70e-6
for I in (18, 25.8, 28.5, 35, 45, 57):
    lus = {s_: spl.splu((K0 + sp.diags(kap / s_)).tocsc()) for s_ in (0.1, 2.0)}
    T = np.full(N, 60.0); z = {}; t = 0.0
    while t < 3600:
        s_ = 0.1 if t < 30 else 2.0
        Q = ob * 40.0; np.add.at(Q, zel, I * I * RHO / Aq / len(zel) * (1 + AL * (T[zel] - 20)))
        T = lus[s_].solve(Q + kap / s_ * T); t += s_; m = T[zel].max()
        for g in (130, 200, 260):
            if m >= g and g not in z: z[g] = round(t, 1)
        if m > 400: break
    print('      %4.1f A (J=%.0f A/mm²): Endwert %s; Zeit bis 130/200/260 °C: %s s' % (I, I / (Aq * 1e6), '%.0f °C' % m if m < 400 else '> 400 °C (Rechnung abgebrochen)', '/'.join(str(z.get(g, '–')) for g in (130, 200, 260))))
