from LA1_verlauf2 import SP2
from LA1_verlauf import *
import time
H=dict(fehler='SYS',LF=60e-9,RF=2e-3,U0=42.,VBR1=50.5,VBR2=50.5)
for n,p in (('100n',H),('1u X7S',dict(H,C1=(1e-6,'CX7S',0.0))),('1u X7S schnell',dict(H,C1=(1e-6,'CX7S',0.0),RHG=20.,IHG=.45,FET1='RGI=0.6 DVT=0 KC=0.75 KGD=0.6')),('100n schnell',dict(H,RHG=20.,IHG=.45,FET1='RGI=0.6 DVT=0 KC=0.75 KGD=0.6'))):
    D=lauf('verl3',p,'2n 22u 0 5n'); r=kenn(D); t=D['time']; vs=SP2['VS'](lambda k:D[k]); k=int(vs.argmax()) if vs.max()>43 else 0; tm=t[k]*1e6
    print(n,'VS max %.1f V bei %.2f us, CS1max %.1f, OVSmin %.1f, SYSmin %.1f'%(r['VS1max'],tm,r['CS1max'],r['OVSmin'],r['SYSmin'])); zeig(D,[tm-.6,tm-.5,tm-.4,tm-.3,tm-.2,tm-.15,tm-.1,tm-.05,tm,tm+.05,tm+.1,tm+.2,tm+.3,tm+.5],SP2)
