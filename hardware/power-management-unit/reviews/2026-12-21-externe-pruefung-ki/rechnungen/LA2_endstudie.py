#!/usr/bin/python3.12
"""LA2: Endstudie: Satz K (Endwerte) und je Baustein ohne ihn oder mit anderem Wert; dazu Varianten des Satzes O ohne Kupfer. Aufruf: LA2_endstudie.py Teil/Teile [von bis]"""
from LA2_voll import *; from LA2_saetze import *
EVP = ['Stopp 25 A', 'Stopp 45 A', 'Stopp 110 A', 'Stopp 45 A ohne Wandler', 'Überstrom U1 90 A', 'Kurzschluss J3/J4 Klemme', 'Kurzschluss J3 aus 45 A', 'Kurzschluss Armkabel 0.3 m', 'Kurzschluss J9', 'Kurzschluss J10', 'Kurzschluss Systembus, Motion ein', 'Kurzschluss Systembus, Motion aus', 'Kurzschluss Akkuzuleitung', 'Freigabe auf Kurzschluss, Trennen durch U2', 'Rückspeisung 15 A', 'Wackelkontakt, Bus 8 V tiefer']
o = lambda *k, **v: ({**{a: b for a, b in K.items() if a not in k}, **v}, PK)
VE = {'K': (K, PK), 'K, Eingang 2 C in Reihe': o(RCin=(1.6e-6, 'fest', .33, 9e-9)), 'K ohne RC am Eingang': o('RCin'), 'K ohne Klemmdiode': o('DNin'), 'K ohne Elko': o('EK'), 'K ohne R an C408-C410': o('dRC408'), 'K, C21/C26 100 nF': o('Cin3', 'RCin3'), 'K, C21/C26 1 µF ohne R': o('RCin3', Cin3='X7R105'), 'K, C21/C26 4,7 µF ohne R': o('RCin3'), 'K, R7-R10 47 Ohm': o(R710=47.), 'K, R7-R10 10 Ohm': o(R710=10.), 'K ohne 1 nF an EN': o('C29'),
      'K, Elko 100 µF/0,1 Ohm': o(EK=(100e-6, .08, 12e-9, 'EKA')), 'K, Elko 330 µF/37 mOhm': o(EK=(330e-6, .030, 15e-9, 'EKA')), 'K ohne D2': o(Vbr2=400.), 'K, C5 1 nF': ({**K, 'C5x': 1e-9}, {**PK, 'C5': 1e-9}), 'K, Diode vor den Wandlern': o(DJ9=(.42, .02)), 'K, Q1-Q3 wie heute': o(Q1typ='ASF10'), 'O': (O, PO), 'O, C21/C26 1 µF 0805 (0,3 µF wirksam)': ({**O, 'Cin3': 'X7R105', 'kCin3': 1.}, PO)}
if __name__ == '__main__':
    a, b = map(int, sys.argv[1].split('/')); nm = list(VE); nm = nm[int(sys.argv[2]):int(sys.argv[3])] if len(sys.argv) > 3 else nm; t0 = time.time()
    for k in nm[a::b]:
        D = {e: reihe2(e, VE[k], 24, seed=31) for e in EVP}; json.dump({k: D}, open(WK + 'end_%02d.json' % list(VE).index(k), 'w')); print(k, '%.0f s' % (time.time() - t0), flush=True)
