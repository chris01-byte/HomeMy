"""Ein- und Ausschalten der beiden Schalter in der Station, mit ngspice gerechnet. Dazu die Selbstprüfung des Relais und ein Kurzschluss am Kontakt.

    python3 schalten.py [bildname.png]

Die Transistoren sind mit vereinfachten Modellen nachgebildet (Schwelle und Widerstand nach Datenblatt). Der Eingang des Wandlers ist mit 1 mF
angenommen; die Messung am Wandler steht im Prüfplan. Das Netzteil liefert bei Überlast höchstens 12,5 A (150 %, Datenblatt OWA-200E). Hält die
Überlast an, setzt es ganz aus und beginnt neu; wie schnell und wie lange, sagt das Datenblatt nicht. Hier liefert es durchgehend.
"""
import os
import subprocess
import sys
import tempfile
from multiprocessing import Pool

import numpy as np

NETZ = """* Schalter S+ : 24 V ueber Q1 und K1 auf den Wandlereingang
.model P4905 VDMOS(pchan Vto=-3.3 Kp=45 Rd=9m Rs=5m Cgs=3.1n Cgdmax=2.2n Cgdmin=0.35n Cjo=1.5n Is=1p)
.model Q546 NPN(Bf=300 Is=2e-14 Vaf=60 Rb=100 Rc=1)
.model Z12 D(Bv=12 Ibv=5m Rs=5)
.model DS D(Is=2u N=1.05 Rs=12m)
.model DN D(Is=1n N=1.8 Rs=50m)
.model REL SW(Vt=0.5 Vh=0.1 Ron=10m Roff=1e12)
* Netzteil: haelt 24 V, liefert hoechstens 12,5 A, am Ausgang 1,5 mF
Vl q 0 PWL(0 0 {HOCH} 24)
Bl 0 p0 I = 6.25*(1+tanh((V(q)-V(p0))*20-1))
Cl p0 0 1500u
Lp p0 p1 2u
Rp p1 p 30m
Vm p pp 0
M1 s g pp P4905
R1 p g 6.8k
DZ g p Z12
C1 g s 470n
R2 g k 6.8k
R31 s 0 {R31}
Q2 k b e Q546
Qe e be 0 Q546
Rb en b 10k
R9 frei fx 680
C11 fx 0 22u ic=1.6
R37 fx be 820
Ven en 0 PWL({EN})
Vfrei frei 0 PWL(0 2.4 {WEG} 2.4 {WEG1} 0.1)
Vk kk 0 PWL({K1})
S1 s s2 kk 0 REL
Vi s2 s3 0
Rk s3 w 50m
Rkurz w 0 {KURZ}
D8 w w1 DS
Cw w1 0 {CW}
Rl w 0 6.8k
* der Wandler laeuft 30 ms nach dem Einschalten an und zieht dann gleichbleibend {P} W
Vlz lz 0 PWL(0 0 150m 0 155m 1)
Bw w1 0 I = V(lz)*{P}/max(V(w1),15)*(0.5+0.5*tanh((V(w1)-15)*3))
* Versorgung des Pico: D10, C6, 0,45 W
D10 p v24 DN
C6 v24 0 470u
Bp v24 0 I = 0.45/max(V(v24),6)*(0.5+0.5*tanh((V(v24)-5)*3))
.control
tran 50u {ENDE} 0 50u uic
wrdata {DATEI} v(s) v(w1) v(w) i(Vm) v(p) v(w1) i(Vi) v(v24)
quit
.endc
.end
"""
AKKU = """* Schalter B+ : Ladegeraet 42 V, 2 A auf den Akku
.model P5210 VDMOS(pchan Vto=-3.2 Kp=20 Rd=25m Rs=15m Cgs=2.5n Cgdmax=1.8n Cgdmin=0.3n Cjo=1.2n Is=1p)
.model Q546 NPN(Bf=300 Is=2e-14 Vaf=60 Rb=100 Rc=1)
.model Z12 D(Bv=12 Ibv=5m Rs=5)
.model DS D(Is=2u N=1.05 Rs=12m)
* Ladegeraet: haelt 42 V, liefert hoechstens 2 A, dahinter 1 mF, auf der Platine 22 uF
Vl q 0 PWL(0 0 {HOCH} 42)
Bl 0 p I = 1+tanh((V(q)-V(p))*20-1)
Cl p 0 1022u
Vm p pp 0
M1 b g pp P5210
R5 p g 10k
DZ g p Z12
C2 g b 100n
R6 g k 22k
R32 b 0 22k
Q4 k bb e Q546
Qe e be 0 Q546
Rb en bb 10k
R9 frei fx 680
C11 fx 0 22u ic=1.6
R37 fx be 820
Ven en 0 PWL({EN})
Vfrei frei 0 2.4
Rm b m 15m
Lk m n 2u
Rk n d 120m
Rab b 0 10k
D1 d a DS
Ra a z 100m
Vz z 0 35
.control
tran 50u {ENDE} 0 50u uic
wrdata {DATEI} v(b) v(b) v(p) i(Vm) v(p) i(Vz) v(b) v(p)
quit
.endc
.end
"""
AN, AUS, NIE = '0 0 120m 0 120.01m 3.3', ' 200m 3.3 200.01m 0', '0 1'
GRUND = dict(HOCH='80m', EN=AN + AUS, K1=NIE, WEG='900m', WEG1='900.01m', R31='10k', KURZ='1e9', CW='1000u', P=120, ENDE='260m')
# Selbstprüfung: Q1 50 ms an bei offenem Relais, Pause, Relais zu bei gesperrtem Q1
PRUEFUNG = dict(EN='0 0 120m 0 120.01m 3.3 170m 3.3 170.01m 0', P=0, ENDE='320m')


def rechnen(vorlage, werte):
    with tempfile.TemporaryDirectory() as ordner:
        datei = os.path.join(ordner, 'aus.txt')
        text = vorlage
        for name, wert in dict(GRUND, **werte, DATEI=datei).items():
            text = text.replace('{' + name + '}', str(wert))
        pfad = os.path.join(ordner, 'netz.cir')
        open(pfad, 'w').write(text)
        lauf = subprocess.run(['ngspice', '-b', pfad], capture_output=True, text=True, timeout=40)
        if not os.path.exists(datei):
            sys.exit(lauf.stdout[-1500:] + lauf.stderr[-1500:])
        d = np.loadtxt(datei)
    return [d[:, 0]] + [d[:, i] for i in range(1, 16, 2)]           # Zeit, dann die acht Größen


def satz(t, u, strom, p, an, aus, name):
    ab, ein, weg, hoch = strom * np.maximum(p - u, 0), (t > an) & (t < aus), t > aus, t < an
    print(f'{name}: vor dem Einschalten höchstens {u[hoch].max():.2f} V; ein: 90 % nach {1000 * (t[ein][np.where(u[ein] > .9 * u[ein].max())[0][0]] - an):.0f} ms, '
          f'Spitze {strom[ein].max():.1f} A, Transistor {np.trapezoid(ab[ein], t[ein]):.2f} J, höchstens {ab[ein].max():.0f} W; '
          f'aus: unter 0,1 A nach {1000 * (t[weg][np.where(strom[weg] < 0.1)[0][0]] - aus):.0f} ms, Transistor {np.trapezoid(ab[weg], t[weg]):.2f} J')


if __name__ == '__main__':
    weich = (('Netz +, Programm schaltet', NETZ, {}), ('Netz +, Erkennung fällt weg, Programm hängt (C11 eingerechnet)', NETZ, dict(EN=AN, WEG='200m', WEG1='200.01m')),
             ('Akku +, Programm schaltet', AKKU, {}))
    relais = (('ohne R31, Pause 30 ms (erste Fassung)', dict(PRUEFUNG, R31='1e9', K1='0 0 200m 0 200.01m 1')), ('mit R31, Pause 30 ms', dict(PRUEFUNG, K1='0 0 200m 0 200.01m 1')),
              ('mit R31, Pause 100 ms (jetzt)', dict(PRUEFUNG, K1='0 0 270m 0 270.01m 1')))
    kurz = (('geschaltet wird auf einen Kurzschluss von 50 mOhm', dict(EN='0 0 120m 0 120.01m 3.3 180m 3.3 180.01m 0', KURZ='50m', P=0, ENDE='300m')),)
    with Pool() as pool:
        alles = pool.starmap(rechnen, [(v, w) for _, v, w in weich] + [(NETZ, w) for _, w in relais + kurz])
    print('== Weich ein und aus ==')
    bild = []
    for (name, _, _), (t, u, _, _, strom, p, *_) in zip(weich, alles):
        satz(t, u, np.abs(strom), p, .120, .200, name)
        bild.append((t, u, np.abs(strom)))
    print('\n== Selbstprüfung: Das Relais schließt auf den leeren Wandler, Q1 soll gesperrt sein ==')
    for (name, w), (t, s, _, kontakt, _, _, _, durch, _) in zip(relais, alles[3:6]):
        zu = float(w['K1'].split()[2][:-1]) / 1000
        print(f'{name}: S_Q davor {s[np.searchsorted(t, zu - 1e-4)]:.2f} V, durch K1 höchstens {np.abs(durch).max():.1f} A (erlaubt 15 A), am Kontakt danach {kontakt[-1]:.2f} V (das Programm erlaubt 5 V)')
    print('\n== Kurzschluss am Kontakt Netz + ==')
    for (name, w), (t, s, _, kontakt, strom, p, _, _, v24) in zip(kurz, alles[6:]):
        ab, mitte = np.abs(strom) * np.maximum(p - s, 0), (t > .13) & (t < .18)
        print(f'{name}: {np.abs(strom)[mitte].mean():.1f} A, das Netzteil bricht auf {p[mitte].mean():.1f} V ein, in Q1 {ab[mitte].mean():.0f} W; nach 60 ms schaltet das Programm ab, bis dahin {np.trapezoid(ab, t):.1f} J. '
              f'Der Pico behält {v24[(t > .12) & (t < .25)].min():.1f} V (nötig 6,5 V). Setzt das Netzteil danach länger aus, geht er aus; sein Zähler steht im Flash')
    if len(sys.argv) > 1:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        f, achsen = plt.subplots(1, 2, figsize=(11, 3.8))
        for a, (t, u, i), titel in zip(achsen, (bild[0], bild[2]), ('Netz + (24 V) auf den Wandler, 120 W', 'Akku + (42 V, 2 A) auf einen Akku mit 35 V')):
            a.plot(t * 1000, u, color='#2166ac', label='Spannung am Kontakt [V]'), a.plot(t * 1000, i, color='#c9772b', label='Strom [A]')
            a.set_title(titel, fontsize=11), a.set_xlabel('Zeit [ms]'), a.grid(alpha=.3), a.legend(fontsize=9, loc='upper left')
        f.tight_layout(), f.savefig(sys.argv[1], dpi=110)
