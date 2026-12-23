#!/usr/bin/env python3
"""W06, Wärme mit anderem Verfahren als B14, B14X, W10 und das Entwurfsmodell (die alle die Platine in Zellen teilen und h vorgeben):
 A  Energiebilanz der ganzen Platine; Wärmeübergang nicht vorgegeben, sondern nach Lehrbuch aus Lage, Größe und Temperatur (VDI-Wärmeatlas/Churchill-Chu,
    waagerechte Platte Nu = 0,54/0,27 Ra^0,25; Strahlung eps 0,9).
 B  örtliche Übertemperatur mit der geschlossenen Lösung der dünnen Platte (Rippe): Punktquelle K0(r/lambda), Kreisquelle mit K1, Spiegelquellen an den Rändern.
 C  Gehäuse: Energiebilanz eines geschlossenen Kastens mit PC, Wandlern, Akku, Bank und PMU -> Lufttemperatur an der Platine.
Eingangswerte: Platine 280 x 260 mm; Verluste aus Datenblättern (RDS(on) ASE 1,07/1,36, ASF 0,78/0,99 mOhm bei 25 degC, Faktor 1 + 0,0083 (T-25) nach den
Tabellenwerten bei 100 und 175 degC; RSH 0,5 mOhm) und Kupferverlust 4,69 W bei 50 A und 20 degC (laeufe/erwaermung.log; B14X 4,34 W); Orte aus modell/platine_bauteile.json.
Kupferanteile F/I1/I2/B 46/90/83/70 % (laeufe/erwaermung.log) bei 70/35/35/70 um: k*t = 0,0557 W/K als obere Grenze, 0,040 W/K mit Schlitzen (Schätzung)."""
import json, sys
import numpy as np
from scipy.special import k0, k1
sys.dont_write_bytecode = True
A = 'A/'
B = json.load(open(A+'modell/platine_bauteile.json'))
LX, LY = .280, .260; F = LX*LY; SIG = 5.67e-8
def stoff(T):                                   # Luft bei Filmtemperatur (Lehrbuchtabelle, linear)
    k = .0263+7.4e-5*(T-300); nu = 15.9e-6+9.8e-8*(T-300); return k, nu, .707
def h_konv(Ts, Ta, lage):
    Tf = (Ts+Ta)/2+273.15; k, nu, pr = stoff(Tf); dT = max(abs(Ts-Ta), .5); a = nu/pr
    L = LY if lage == 'senkrecht' else F/(2*(LX+LY)); Ra = 9.81/Tf*dT*L**3/(nu*a)
    if lage == 'senkrecht': Nu = .68+.670*Ra**.25/(1+(.492/pr)**(9/16))**(4/9)
    elif lage == 'oben': Nu = .54*Ra**.25
    else: Nu = .27*Ra**.25
    return Nu*k/L
def h_str(Ts, Tw, eps=.9): a, b = Ts+273.15, Tw+273.15; return eps*SIG*(a*a+b*b)*(a+b)      # bezogen auf Ts - Tw
RDS = {'max': (1.36e-3, .99e-3), 'typ': (1.07e-3, .78e-3)}
QU = [('RSH1', 37.5, 50, 7), ('RSH2', 127.5, 50, 7)]+[(q, B[q]['x'], B[q]['y'], 6.8) for q in ('Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9', 'Q10')]
CU = [('A', 28, 50, .240), ('B', 48, 52, .367), ('C', 75, 55, .193), ('D', 108, 52, .393), ('E', 141, 52, .384), ('F', 170, 52, .278), ('G', 205, 32, .420), ('H1a', 252, 52, .288), ('H1b', 232, 80, .288), ('H2', 248, 90, .217)]+[('I%d' % i, x, 112, 1.625/6) for i, x in enumerate((35, 65, 95, 125, 155, 185))]
def spiegel(x, y):
    return [(sx*x+2*m*LX*1e3, sy*y+2*n*LY*1e3) for m in (-1, 0, 1) for n in (-1, 0, 1) for sx in (1, -1) for sy in (1, -1)]
_G = {}
def gruen(H, kt, ziele):
    """Einflussmatrix Ziel x Quelle in K/W (einmal je H und k*t)"""
    key = (round(H, 4), kt, tuple(ziele))
    if key in _G: return _G[key]
    lam = (kt/H)**.5*1e3; namen = [q[0] for q in QU]+list(ziele)
    zx = np.array([q[1] for q in QU]+[B[z]['x'] for z in ziele]); zy = np.array([q[2] for q in QU]+[B[z]['y'] for z in ziele])
    qs = [(q[0], q[1], q[2], q[3]) for q in QU]+[(c[0], c[1], c[2], 12.) for c in CU]
    M = np.zeros((len(namen), len(qs)))
    for j, (n, x, y, r0) in enumerate(qs):
        s = np.array(spiegel(x, y)); d = np.hypot(zx[:, None]-s[:, 0], zy[:, None]-s[:, 1])
        innen = (1-(r0/lam)*k1(r0/lam)*np.i0(np.minimum(d, r0)/lam))/(np.pi*(r0*1e-3)**2*H)      # Kreisscheibe
        M[:, j] = np.where(d < r0, innen, k0(np.maximum(d, .1)/lam)/(2*np.pi*kt)).sum(1)
    _G[key] = (namen, [q[0] for q in qs], M); return _G[key]
def feld(I, H, kt, Ta, rds, ziele, it=25):
    """Temperaturen der Quellen und Ziele; H = Summe der Wärmeübergänge beider Seiten, Ta = Umgebungstemperatur (gewichtet aus Luft und Wänden)"""
    namen, qn, M = gruen(H, kt, ziele); T = np.full(len(namen), Ta+30.); Tcu = Ta+25.; ix = {n: i for i, n in enumerate(namen)}
    cu = {c[0]: c[3] for c in CU}
    for _ in range(it):
        P = []
        for n in qn:
            if n.startswith('RSH'): P.append(.5e-3*I*I)
            elif n in cu: P.append(cu[n]*(I/50.)**2*(1+.0039*(Tcu-20)))
            elif n in ('Q7', 'Q8', 'Q9', 'Q10'): P.append(RDS[rds][0]*(1+.0083*(min(T[ix[n]], 400)-25))*(I/2)**2)
            else: P.append(RDS[rds][1]*(1+.0083*(min(T[ix[n]], 400)-25))*(I/3)**2)
        P = np.array(P); T = Ta+M@P; s = P.sum(); Tcu = min(Ta+s/(F*H)*1.6, 400)
    return dict(zip(namen, T)), s, Ta+s/(F*H)
ZIEL = ['TH20', 'TH21', 'Q11', 'J1', 'J2', 'J3', 'D416', 'U1', 'U2', 'U10', 'C312']
def zeile(T): return 'RSH1 %3.0f RSH2 %3.0f Q1-6 %3.0f..%3.0f Q7 %3.0f Q8 %3.0f Q9 %3.0f TH20 %3.0f TH21 %3.0f Q11 %3.0f J1 %3.0f J2 %3.0f D416 %3.0f' % (T['RSH1'], T['RSH2'], min(T['Q%d' % i] for i in range(1, 7)), max(T['Q%d' % i] for i in range(1, 7)), T['Q7'], T['Q8'], T['Q9'], T['TH20'], T['TH21'], T['Q11'], T['J1'], T['J2'], T['D416'])
def lehrbuch(I, kt, Ta, Tw, lage, rds):
    """Konvektion gegen die Luft, Strahlung gegen die Wände; Tu = gewichtete Umgebungstemperatur"""
    Tm = Ta+15
    for _ in range(60):
        hr = h_str(Tm, Tw)
        if lage == 'senkrecht': hc = 2*h_konv(Tm, Ta, 'senkrecht'); hs = 2*hr; hx = 0.
        elif lage == 'waagerecht': hc = h_konv(Tm, Ta, 'oben')+h_konv(Tm, Ta, 'unten'); hs = 2*hr; hx = 0.
        else: hc = h_konv(Tm, Ta, 'oben'); hs = hr; hx = 1/(1/(.028/.012+hr)+1/8.)          # unten: 12 mm Luft und Strahlung zum Träger, dieser gibt mit 8 W/(m2 K) an die Luft ab
        H = hc+hs+hx; Tu = (hc*Ta+hs*Tw+hx*Ta)/H
        T, P, Tn = feld(I, H, kt, Tu, rds, ZIEL, 15); Tm = .5*Tm+.5*Tn
    return hc, hs, H, Tu, T, P, Tm
if __name__ == '__main__':
    print(__doc__)
    print('--- 1. Gegenprobe zum Verfahren: vorgegebene h wie in den anderen Modellen, 50 A, 40 degC Luft, RDS(on) max ---')
    for h, kts in ((5., (.040, .0557)), (10., (.040, .0557))):
        for kt in kts:
            T, P, Tm = feld(50, 2*h, kt, 40., 'max', ZIEL); print('  h %4.1f k*t %.4f: %.1f W, Mittel %.0f degC | %s' % (h, kt, P, Tm, zeile(T)))
    print('  Vergleich h 5: B14X 15,4 W, RSH1 87/90, RSH2 93/97, Q1-6 79..85, Q7 94, TH20 81, TH21 86, Q11 85, J1 82, J2 60; Entwurf 16,5 W, RSH1 110, RSH2 107, Q7 105, TH20 86, TH21 90, Q11 89, J2 62; W10 17,0 W, RSH2 100, Q7 96, TH21 88')
    print('  Vergleich h 10: B14X RSH2 72/75, Q7 72, TH20 62, TH21 65')
    print('\n--- 2. Wärmeübergang nach Lehrbuch (je Seite, W/(m2 K)) ---')
    for lage in ('senkrecht', 'waagerecht', 'waagerecht, Rückseite 12 mm über Träger'):
        for Tw_off, wn in ((0, 'Wände auf Lufttemperatur'), (-10, 'Wände 10 K kälter'), (10, 'Wände 10 K wärmer (PC, Bank)')):
            z = []
            for I in (15, 45, 50):
                hc, hs, H, Tu, T, P, Tm = lehrbuch(I, .048, 40., 40.+Tw_off, lage if 'Träger' not in lage else 'traeger', 'max'); z.append('%d A: h %.1f (Konvektion %.1f, Strahlung %.1f), Mittel %.0f, TH21 %.0f, Q7 %.0f, RSH2 %.0f' % (I, H/2, hc/2, hs/2, Tm, T['TH21'], T['Q7'], T['RSH2']))
            print('  %-42s %-30s %s' % (lage, wn, '; '.join(z)))
    print('  Welcher Einbau entspricht welchem h? (je Seite, Spalt mit ruhender Luft und Strahlung zum Nachbarblech, dieses gibt außen mit 8 W/(m2 K) ab)')
    for sp in (.006, .012, .025):
        for eps, n in ((.82, 'lackiert oder eloxiert'), (.09, 'blankes Aluminium')):
            i = .028/sp+6.6*eps/.9*.9; print('    Spalt %2.0f mm, Blech %-24s h = %.1f' % (sp*1e3, n, 1/(1/i+1/8.)))
    print('    -> 5 W/(m2 K) des Entwurfs liegt zwischen dem freien Einbau (8 bis 11) und dem beidseitig engen Einbau (3,6 bis 4,5 vor lackierten, 1,4 bis 3,2 vor blanken Blechen). Für den engen Einbau ist die Annahme des Entwurfs also nicht die ungünstigste.')
    for dT in (5, 10, 20):                                       # Grenzschicht der freien Konvektion, senkrechte Platte, isotherm (Lehrbuchformel, Pr 0,71)
        nu = 1.7e-5; Gr = 9.81/320*dT*LY**3/nu**2; d = LY*3.93*.71**-.5*(.952+.71)**.25*Gr**-.25
        print('    Grenzschichtdicke am oberen Rand der senkrecht stehenden Platine (260 mm) bei %2.0f K: %.0f mm' % (dT, d*1e3))
    print('    -> Ein senkrechter, oben und unten offener Spalt ab rund 25 mm behindert die Konvektion kaum. Die Tabelle darüber gilt für geschlossene Spalte (waagerechter Einbau oder oben zu).')
    print('\n--- 3. Tabelle über h und Luft: Temperaturen bei 45 und 50 A, RDS(on) max, k*t 0,048 ---')
    erg = {}
    for h in (3., 5., 8., 12.):
        for Ta in (40., 50., 60.):
            for I in (45., 50.):
                T, P, Tm = feld(I, 2*h, .048, Ta, 'max', ZIEL); erg[h, Ta, I] = T
                print('  h %4.1f Luft %2.0f %2.0f A: %4.1f W Mittel %3.0f | %s' % (h, Ta, I, P, Tm, zeile(T)))
    print('\n--- 4. Welcher Befund besteht? (Grenzstrom je Kriterium in A, RDS(on) max / typ) ---')
    def grenz(h, Ta, krit, rds='max', kt=.048):
        lo, hi = 0., 120.
        for _ in range(16):
            m = (lo+hi)/2
            try: T, P, Tm = feld(m, 2*h, kt, Ta, rds, ZIEL, 14); ok = krit(T)
            except Exception: ok = True
            if ok: hi = m
            else: lo = m
        return hi if hi > .1 else 0.
    KR = [('B14-02/B06X-05: Stopp bei 70 degC am wärmeren Fühler', lambda T: max(T['TH20'], T['TH21']) >= 70),
          ('   Herunterfahren bei 80 degC', lambda T: max(T['TH20'], T['TH21']) >= 80),
          ('B14-03/B05-03: Kupfer über 130 degC (bestelltes Material TG 130)', lambda T: max(T['RSH1'], T['RSH2'], T['Q7']) >= 130),
          ('   Q11 erreicht 140 degC (früheste Abschaltung)', lambda T: T['Q11'] >= 140),
          ('   Sperrschicht Q7 175 degC (Q7 + 5 K)', lambda T: T['Q7']+5 >= 175),
          ('B10-02: D416 über 55 degC', lambda T: T['D416'] >= 55),
          ('   D416 über 70 degC', lambda T: T['D416'] >= 70),
          ('Elko C312 über 85 degC', lambda T: T['C312'] >= 85)]
    print('  %-62s' % 'Kriterium', ' '.join('h%2.0f/%2.0fC ' % (h, Ta) for h in (3, 5, 8, 12) for Ta in (40, 50, 60)))
    tab = {}
    for n, k in KR:
        z = []
        for h in (3., 5., 8., 12.):
            for Ta in (40., 50., 60.):
                a, b = grenz(h, Ta, k), grenz(h, Ta, k, 'typ'); tab[n, h, Ta] = (a, b); z.append('%3.0f/%-3.0f ' % (a, b))
        print('  %-62s %s' % (n, ' '.join(z)))
    json.dump({'%s|%g|%g' % k: v for k, v in tab.items()}, open(A+'rechnungen/W06_waerme.json', 'w'), indent=0)
    print('\n  Lücke B14-03/B05-03: Strombereich, in dem das Kupfer schon über 130 degC liegt, Q11 aber noch unter 140 degC, gegen die Überstromstufe von U2 (57,3/61,2/64,2 A):')
    for h in (3., 5., 8., 12.):
        for Ta in (40., 50., 60.):
            a = tab[KR[2][0], h, Ta]; b = tab[KR[3][0], h, Ta]
            print('    h %4.1f Luft %2.0f: %3.0f bis %3.0f A (max), %3.0f bis %3.0f A (typ) -> %s' % (h, Ta, a[0], b[0], a[1], b[1], 'Lücke liegt unter 64,2 A: Befund besteht' if a[0] < 64.2 else 'U2 löst vorher aus: Befund besteht nicht'))
    print('\n--- 5. Randschiene MOTION_BUS_P (3 mm, F und B, 70 um) als Rippe (B14-04) ---')
    # Streifen 3 mm auf zwei Lagen, Wärme in die Platine quer: Quelle je Länge, Platte k*t mit H; Rand bei x = 280, Schiene bei x = 273
    rho = 1.724e-8
    for h in (3., 5., 8., 12.):
        z = []
        for Ta in (40., 50., 60.):
            for I in (18., 25.8):
                kt = .032; H = 2*h; lam = (kt/H)**.5; T = Ta+40
                for _ in range(40):
                    q = I*I*rho*(1+.0039*(T-20))/(2*3e-3*70e-6)            # W/m, beide Lagen parallel
                    dT = q/(H*(lam+.007+.0015)); T = min(Ta+dT, 600)       # links Rippe (lam), rechts 7 mm bis zum Rand
                z.append('%2.0f degC/%4.1f A: %3.0f' % (Ta, I, T))
        print('  h %4.1f: %s' % (h, '; '.join(z)))
    print('  Vergleich h 5, 40 degC: B14 81 und 105 degC, B14X 83 und 108 degC (dort mit den übrigen Verlusten der Platine, rund +10 K an dieser Stelle).')
    print('\n--- 6. Einbau: Lufttemperatur im geschlossenen Gehäuse ---')
    print('  Annahmen (Gehäuse nicht festgelegt): Kasten 0,5 x 0,4 x 0,3 m (0,94 m2) oder 0,4 x 0,35 x 0,2 m (0,58 m2), Blech, U = 1/(1/9+1/10) = 4,7 W/(m2 K), kein Lüfter nach außen.')
    for nm, posten in (('ruhig, 15 A', dict(PC=35, Wandler_PC=3, Wandler_5V=2, Lift=1, Akku=15**2*.0565, PMU=2.0, Bank=0)), ('zügig, 25 A', dict(PC=45, Wandler_PC=4, Wandler_5V=3, Lift=3, Akku=25**2*.0565, PMU=4.5, Bank=10)), ('Dauergrenze, 45 A', dict(PC=65, Wandler_PC=6, Wandler_5V=4, Lift=5, Akku=45**2*.0565, PMU=13, Bank=20)), ('45 A, Akku außerhalb', dict(PC=65, Wandler_PC=6, Wandler_5V=4, Lift=5, Akku=0, PMU=13, Bank=20))):
        s = sum(posten.values()); z = []
        for a in (.94, .58):
            d = 0.
            for _ in range(50): d = s/(a*4.7*(max(d, 1)/20.)**.15)
            z.append('%.2f m2: +%.0f K -> %.0f/%.0f degC bei 25/35 degC Raum' % (a, d, 25+d, 35+d))
        print('  %-22s %4.0f W (%s): %s' % (nm, s, ', '.join('%s %.0f' % kv for kv in posten.items() if kv[1] >= 1), '; '.join(z)))
    print('  Nötige Belüftung für höchstens 40 degC Luft bei 30 degC Raum: P/(rho cp 10 K): 56 W %.0f, 105 W %.0f, 227 W %.0f m3/h (ohne Abgabe über die Wände)' % tuple(p_/(1.13*1007*10)*3600 for p_ in (56, 105, 227)))
    print('\n--- 7. Kippwerte des Wärmeübergangs (je Seite), bis zu denen der Befund gilt ---')
    def kipp(f, lo=2., hi=20.):
        a, b = f(lo), f(hi)
        if not a: return None
        if b: return hi
        for _ in range(14):
            m = (lo*hi)**.5
            if f(m): lo = m
            else: hi = m
        return lo
    for nm, I, krit in (('B14-03/B05-03: über 130 degC bei 64,2 A (oberste Schwelle von U2)', 64.2, lambda T: max(T['RSH1'], T['RSH2'], T['Q7']) >= 130),
                        ('B14-03/B05-03: dasselbe bei 61,2 A (typische Schwelle)', 61.2, lambda T: max(T['RSH1'], T['RSH2'], T['Q7']) >= 130),
                        ('B14-02: Stopp bei 50 A Dauerstrom', 50., lambda T: max(T['TH20'], T['TH21']) >= 70),
                        ('B14-02: Stopp bei 45 A', 45., lambda T: max(T['TH20'], T['TH21']) >= 70),
                        ('B14-02: Stopp bei 25 A', 25., lambda T: max(T['TH20'], T['TH21']) >= 70)):
        z = []
        for Ta in (40., 50., 60.):
            w = [kipp(lambda h: krit(feld(I, 2*h, .048, Ta, r, ZIEL, 20)[0])) for r in ('max', 'typ')]
            z.append('%2.0f degC: h bis %s (max) / %s (typ)' % (Ta, *('%.1f' % x if x else 'nie' for x in w)))
        print('  %-72s %s' % (nm, '; '.join(z)))
