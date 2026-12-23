"""LA2: Sätze von Änderungen als Parameter (Leistungskreis, Anschlussnetz). Kapazitäten der Anschlussnetze sind die bei 42 V wirksamen Werte."""
from LA2_pins import KLEIN, KRAFT
C100 = 67e-9                                                                                   # 100 nF/100 V X7R 0805 bei 42 V
U1_VS = dict(Rvs=100., Cvs=.45e-6, Dvs=KRAFT)                                                   # 100 Ohm, 1 uF/100 V, Diode MAIN_COMMON -> VS
U1_CS = dict(Rn=2.2, Dn=KRAFT, Dp=KLEIN, R23a=100., Di1=KLEIN, R23b=3570.)                      # CS- 2,2 Ohm + Klemme, CS+ Klemme hinter R21, ISCP 100 Ohm + Klemme + 3,57 k
U1_C = dict(Rc=10., Dc=KRAFT)
C0G = 100e-9                                                                                    # 100 nF/100 V C0G 1206
U2_CS = dict(Rn2=4.99, Cn2=2 * C0G, Rk2=10., Ck2=C0G, Rs2=10., Cs2=C0G, R30=90.9, C11=10e-9, R32=2800., C12=680e-12, Rt2=.3)   # CS- 4,99 Ohm + 2 x 100 nF, CS+ und ISCP je 10 Ohm + 100 nF nach Masse; Leitung 0,3 Ohm
U11_F = dict(Ri=100., Cic=C100, Civ=C100)
KERN = dict(R710=100., Rc400=1e4, D2breit=1, C29=1e-9, C5x=2.2e-9, C1typ='X7R105', C1n=1, C1R=100., Q1typ='ASE10', tau2=2.9e-6)
EKL = (220e-6, .040, 14e-9, 'EKA')
INP = dict(RCin=(1., 'X7S475', .33, 8e-9), DNin=(.45, .010, 4e-9, 110.), INort='EIN')
EF = dict(Cin3='X7S475', RCin3=.15, Lc21=8e-9)
K = dict(KERN, EK=EKL, dRC408=.2, dLC408=4e-9, **INP, **EF); PK = dict(U1_VS, C4=22e-9, C5=2.2e-9, **U1_CS, **U1_C, **U2_CS, **U11_F, R30U=100., C300=2.5e-6)
O = dict(R710=100., Rc400=1e4, C29=1e-9, C5x=2.2e-9, Q1typ='ASE10', EK=(220e-6, .040, 16e-9, 'C409'), dRC408=100., Cin3='X7S475', RCin3=0., RCin=(1., 'X7S475', .33, 12e-9), DNin=(.5, .018, 10e-9, 110.)); PO = dict(C4=22e-9, C5=2.2e-9, C11=22e-9, Ri=100., Civ=C100)
SAETZE = {'A3': ({}, {}), 'K': (K, PK), 'O': (O, PO)}
