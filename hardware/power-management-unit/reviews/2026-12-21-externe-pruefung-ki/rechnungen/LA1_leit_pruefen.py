#!/usr/bin/python3.12
"""LA1: Messstrecke A–C von U1 und die Abgriffe VS, CS- aus Matrix und Leitungsintegralen; Vergleich mit ZT1s (0,5/0,3-mm-Raster: 0,63 mOhm, 0,71 nH bei 60 kHz, darin 0,26 mOhm Kanal)."""
import numpy as np
R='A/rechnungen/'
for tag in ('50kHz','2MHz'):
    z=np.load(R+'LA1_L_%s.npz'%tag); m=np.load(R+'LA1_leit_%s.npz'%tag); n=[str(x[2]) for x in z['namen']]; ix={k:i for i,k in enumerate(n)}; w=2*np.pi*float(z['f']); Z=z['Z']
    def I(**k):
        v=np.zeros(len(n)); 
        for a,b in k.items(): v[ix[a]]+=b
        return v
    haupt=dict(RSH1_1=-1,Q123D=-1,Q456S=-1); PF={}
    PF['zu C408..C410']=I(**haupt,C4910_1=-2/3,C408_1=-1/3,C4910_2=2/3,C408_2=1/3)
    PF['zu den Antrieben']=I(**haupt,RSH2_1=-1,Q7D=-.5,Q8D=-.5,Q8S=.5,Q9S=-.5,Q10S=-.5,Q10D=.5,J3=-1,J4=1)
    PF['zu den eFuses']=I(**haupt,U3IN=-.6,U4IN=-.4,U3GND=.6,U4GND=.4)
    print('==',tag)
    for k,i in PF.items():
        phi=Z@i; g=lambda a: phi[ix[a]]; le=lambda a: -1j*w*(m[a]@i)
        ac=(g('AT')+le('A1'))-(g('Q456S'))-(g('CT')+le('C1P'))       # ohne Bauteil Q4..Q6 (Kanal und Bügel getrennt)
        ohne=g('AT')-g('Q456S')-g('CT')
        vs=(g('VSB')+le('VS')); print('%-20s A–C Kupfer und Leitungen %.3f mOhm %.3f nH (ohne Leitungen %.3f nH) | VS-Pin gegen RSH1_4 %.2f nH'%(k,ac.real*1e3,ac.imag/w*1e9,ohne.imag/w*1e9,vs.imag/w*1e9))
