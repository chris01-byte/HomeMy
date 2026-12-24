#!/usr/bin/python3.12
"""LA1: Widerstand der Schleife Systembus - RSH2 - Q7/Q8 - Q9/Q10 - J3 - J4 - Systembus: aus der vollen Matrix und so, wie LA1_netz.py sie abbildet (Gegenwiderstände unter 50 % weggelassen)"""
import numpy as np; from LA1_netz import platine
def schleife(tag,wege,gR):
    P=platine(tag); n=P.n; ix=P.ix; ref=P.ref; w=P.w
    # Stromvektor: Summe je Insel null
    I=np.zeros(len(n)); 
    for a,x in wege.items():
        if a in ix: I[ix[a]]=x     # fehlende Namen sind die Bezugsklemmen ihrer Insel (Strom ergibt sich)
    L=P.L; R=P.R; Rv=float(I@R@I); Lv=float(I@L@I)
    d=np.sqrt(np.diag(R)); M=(np.abs(R)>gR*np.outer(d,d))|np.eye(len(R),dtype=bool); same=np.array([[ref[a[2]]==ref[b[2]] for b in n] for a in n]); Rn=np.where(M,R,0); return Lv*1e9,Rv*1e3,float(I@Rn@I)*1e3
# Strom I in die Insel hinein positiv: Bus: C409 speist ein, RSH2 nimmt ab; Q7/Q8 je halb, Q9/Q10 je halb
W={'C4910_1':1,'RSH2_1':-1,'Q7D':-.5,'Q8D':-.5,'Q8S':.5,'Q9S':-.5,'Q10S':-.5,'Q10D':.5,'J3':-1,'J4':1,'C4910_2':-1}
for tag in ('2MHz','50kHz'):
    P=platine(tag); print(tag,'Klemmen je Insel:',{r:[k[2] for k in P.n if k[1]==r][:14] for r in sorted({k[1] for k in P.n})} if tag=='2MHz' else '')
    for g in (0.5,0.2,0.0): L,Rv,Rn=schleife(tag,W,g); print('  Schleife C409/410 - RSH2 - Q7..Q10 - J3: L %.1f nH, R voll %.2f mOhm, R wie im Netz (gR=%.1f) %.2f mOhm'%(L,Rv,g,Rn))
P=platine('2MHz'); 
for k in W:
    if k not in P.ix: continue
    i=P.ix[k]; print('   %-8s Bezug %-10s L %.2f nH, R %.2f mOhm (2 MHz), %.2f mOhm (50 kHz)'%(k,P.ref[k],P.L[i,i]*1e9,P.R[i,i]*1e3,platine('50kHz').R[platine('50kHz').ix[k],platine('50kHz').ix[k]]*1e3))
