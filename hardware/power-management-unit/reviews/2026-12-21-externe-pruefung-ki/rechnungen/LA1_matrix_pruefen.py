#!/usr/bin/python3.12
"""LA1: Prüfung der Platinenmatrix aus U02 (2 MHz, 50 kHz): Symmetrie, Definitheit, Verluste, Schleifen im Vergleich zu geschlossenen Formeln und zu den feinen Feldrechnungen anderer Prüfer."""
import numpy as np
R='A/rechnungen/'
a,b=np.load(R+'U02_L_1mm_2MHz.npz'),np.load(R+'U02_L_1mm_50kHz.npz')
n=[str(x[2]) for x in a['namen']]; ref=[str(x[1]) for x in a['namen']]; net=[str(x[0]) for x in a['namen']]
for m,t in ((a,'2 MHz'),(b,'50 kHz')):
    Z=m['Z']; w=2*np.pi*float(m['f']); L=Z.imag/w; Rr=Z.real
    print(t,'f',float(m['f']),'h',float(m['h']),'Asymmetrie',np.abs(Z-Z.T).max(),'L eig nH',np.round(np.linalg.eigvalsh(L)[[0,1,-1]]*1e9,3),'R eig mOhm',np.round(np.linalg.eigvalsh(Rr)[[0,1,-1]]*1e3,4))
I={k:i for i,k in enumerate(n)}
def sch(name,d):
    x=np.zeros(len(n))
    for k,v in d.items(): x[I[k]]+=v
    o=[]
    for m in (a,b):
        Z=m['Z']; w=2*np.pi*float(m['f']); z=x@Z@x; o.append((z.imag/w*1e9,z.real*1e3))
    print('%-62s L %6.2f / %6.2f nH   R %6.2f / %6.2f mOhm (2 MHz / 50 kHz)'%(name,o[0][0],o[1][0],o[0][1],o[1][1]))
# Vorzeichen: Muster = +1 A am Anschluss hinein, -1 A am Bezug; Strom vom Bezug ZUM Anschluss = -1
def weg(*k): return {x:-1 for x in k}
print('--- Schleifen (nur Kupfer, ohne Bauteile)')
sch('J1 -> D1 -> J2',{'D1_1':-1,'D1_2':1})
sch('J1 -> RSH1 -> Q123 -> Q456 -> C409/410 -> J2',{'RSH1_1':-1,'Q123D':-1,'Q456S':-1,'C4910_1':-1,'C4910_2':1})
sch('J1 ... -> C408 -> J2',{'RSH1_1':-1,'Q123D':-1,'Q456S':-1,'C408_1':-1,'C408_2':1})
sch('C409/410 -> D2',{'D2_1':-1,'C4910_1':1,'D2_2':1,'C4910_2':-1})
sch('C409/410 -> D404',{'D404_1':-1,'C4910_1':1,'D404_2':1,'C4910_2':-1})
sch('C409/410 -> C408',{'C408_1':-1,'C4910_1':1,'C408_2':1,'C4910_2':-1})
sch('C409/410 -> U3',{'U3IN':-1,'C4910_1':1,'U3GND':1,'C4910_2':-1})
sch('C409/410 -> U4',{'U4IN':-1,'C4910_1':1,'U4GND':1,'C4910_2':-1})
sch('C409/410 -> RSH2 -> Q7 -> Q9 -> J3/J4',{'RSH2_1':-1,'C4910_1':1,'Q7D':-1,'Q9S':-1,'J3':-1,'J4':1,'C4910_2':-1})
sch('C312 -> J3/J4',{'J3':-1,'C312_1':1,'J4':1,'C312_2':-1})
sch('Q9D -> C312 -> U2GND (SRC-Schleife)',{'C312_1':-1,'C312_2':1,'U2GND':-1})
sch('Q9D -> R415 -> U2GND',{'R415_1':-1,'R415_2':1,'U2GND':-1})
