"""Ein- und Ausschalten der beiden Schalter in der Station, mit ngspice gerechnet.

    python3 schalten.py [bildname.png]

Die Transistoren sind mit vereinfachten Modellen nachgebildet (Schwelle und Widerstand nach Datenblatt), der Eingang des Wandlers mit 1 mF
angenommen; die Messung am Wandler steht im Prüfplan.
"""
import os
import subprocess
import sys
import tempfile
from multiprocessing import Pool

import numpy as np

NETZ = """* Schalter S+ : 24 V auf den Wandlereingang
.model P4905 VDMOS(pchan Vto=-3.3 Kp=45 Rd=9m Rs=5m Cgs=3.1n Cgdmax=2.2n Cgdmin=0.35n Cjo=1.5n Is=1p)
.model Q546 NPN(Bf=300 Is=2e-14 Vaf=60 Rb=100 Rc=1)
.model Z12 D(Bv=12 Ibv=5m Rs=5)
Vp p0 0 PWL(0 0 {HOCH} 24)
Lp p0 p1 2u
Rp p1 p 30m
Cp p 0 1000u
Vm p pp 0
M1 s g pp P4905
R1 p g 6.8k
DZ g p Z12
C3 g s {C}
R2 g k 6.8k
Q2 k b e Q546
Qe e be 0 Q546
Rb en b 10k
Rbe frei be 10k
Ven en 0 PWL(0 0 {AN} 0 {AN1} 3.3 {AUS} 3.3 {AUS1} 0)
Vfrei frei 0 PWL(0 3.3 {WEG} 3.3 {WEG1} 0.1)
Rk s w 60m
Cw w 0 1000u
* der Wandler läuft 30 ms nach dem Einschalten an und zieht dann gleichbleibend 120 W
Vlz lz 0 PWL(0 0 150m 0 155m 1)
Bw w 0 I = V(lz)*{P}/max(V(w),15)*(0.5+0.5*tanh((V(w)-15)*3))
.control
tran 50u {ENDE} 0 50u uic
wrdata {DATEI} v(s) i(Vp) v(w) i(Vm) v(p)
quit
.endc
.end
"""
AKKU = """* Schalter B+ : Ladegeraet 42 V, 2 A auf den Akku
.model P5210 VDMOS(pchan Vto=-3.2 Kp=20 Rd=25m Rs=15m Cgs=2.5n Cgdmax=1.8n Cgdmin=0.3n Cjo=1.2n Is=1p)
.model Q546 NPN(Bf=300 Is=2e-14 Vaf=60 Rb=100 Rc=1)
.model Z12 D(Bv=12 Ibv=5m Rs=5)
.model DS D(Is=2u N=1.05 Rs=12m)
* Ladegeraet: haelt 42 V, liefert hoechstens 2 A, dahinter 1 mF
Vl q 0 PWL(0 0 {HOCH} 42)
Bl 0 p I = 1+tanh((V(q)-V(p))*20-1)
Cl p 0 1000u
Vm p pp 0
M1 b g pp P5210
R4 p g 10k
DZ g p Z12
C4 g b {C}
R5 g k 22k
Q4 k bb e Q546
Qe e be 0 Q546
Rb en bb 10k
Rbe frei be 10k
Ven en 0 PWL(0 0 {AN} 0 {AN1} 3.3 {AUS} 3.3 {AUS1} 0)
Vfrei frei 0 3.3
Rm b m 15m
Lk m n 2u
Rk n d 120m
Rab b 0 10k
D1 d a DS
Ra a z 100m
Vz z 0 35
.control
tran 50u {ENDE} 0 50u uic
wrdata {DATEI} v(b) i(Vz) v(p) i(Vm) v(p)
quit
.endc
.end
"""


def ms(t):
    return {'AN': f'{t[0]}m', 'AN1': f'{t[0] + .01}m', 'AUS': f'{t[1]}m', 'AUS1': f'{t[1] + .01}m'}


def rechnen(vorlage, **werte):
    with tempfile.TemporaryDirectory() as ordner:
        datei = os.path.join(ordner, 'aus.txt')
        text = vorlage
        for name, wert in dict(werte, DATEI=datei).items():
            text = text.replace('{' + name + '}', str(wert))
        pfad = os.path.join(ordner, 'netz.cir')
        open(pfad, 'w').write(text)
        lauf = subprocess.run(['ngspice', '-b', pfad], capture_output=True, text=True, timeout=40)
        if not os.path.exists(datei):
            sys.exit(lauf.stdout[-1500:] + lauf.stderr[-1500:])
        d = np.loadtxt(datei)
    return d[:, 0], d[:, 1], -d[:, 3], d[:, 5], d[:, 7], d[:, 9]


def fall(vorlage, werte):
    return rechnen(vorlage, **werte)


def satz(t, u, strom, p, an, aus, name):
    ab, ein, weg, hoch = strom * np.maximum(p - u, 0), (t > an) & (t < aus), t > aus, t < an
    print(f'{name}: vor dem Einschalten höchstens {u[hoch].max():.2f} V am Kontakt; ein: 90 % nach {1000 * (t[ein][np.where(u[ein] > .9 * u[ein].max())[0][0]] - an):.0f} ms, '
          f'Spitze {strom[ein].max():.1f} A, Transistor {np.trapezoid(ab[ein], t[ein]):.2f} J, höchstens {ab[ein].max():.0f} W; '
          f'aus: unter 0,1 A nach {1000 * (t[weg][np.where(strom[weg] < 0.1)[0][0]] - aus):.0f} ms, Transistor {np.trapezoid(ab[weg], t[weg]):.2f} J')


if __name__ == '__main__':
    faelle = (('Netz +, Programm schaltet', NETZ, dict(C='470n', P=120, HOCH='80m', WEG='900m', WEG1='900.01m', ENDE='260m', **ms((120, 200)))),
              ('Netz +, Erkennung fällt weg, Programm hängt (dazu 10 ms Filter)', NETZ, dict(C='470n', P=120, HOCH='80m', WEG='200m', WEG1='200.01m', ENDE='260m', **ms((120, 900)))),
              ('Akku +, Programm schaltet', AKKU, dict(C='100n', HOCH='80m', ENDE='260m', **ms((120, 200)))))
    with Pool(3) as pool:
        ergebnis = pool.starmap(fall, [(v, w) for _, v, w in faelle])
    bild = []
    for (name, _, _), (t, u, _, _, strom, p) in zip(faelle, ergebnis):
        satz(t, u, np.abs(strom), p, .120, .200, name)
        bild.append((t, u, np.abs(strom)))
    if len(sys.argv) > 1:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        f, achsen = plt.subplots(1, 2, figsize=(11, 3.8))
        for a, (t, u, i), titel in zip(achsen, (bild[0], bild[2]), ('Netz + (24 V) auf den Wandler, 120 W', 'Akku + (42 V, 2 A) auf einen Akku mit 35 V')):
            a.plot(t * 1000, u, color='#2166ac', label='Spannung am Kontakt [V]'), a.plot(t * 1000, i, color='#c9772b', label='Strom [A]')
            a.set_title(titel, fontsize=11), a.set_xlabel('Zeit [ms]'), a.grid(alpha=.3), a.legend(fontsize=9, loc='upper left')
        f.tight_layout(), f.savefig(sys.argv[1], dpi=110)
