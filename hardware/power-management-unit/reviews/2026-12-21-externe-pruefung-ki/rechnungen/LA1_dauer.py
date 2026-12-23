import sys; sys.dont_write_bytecode=True
from LA1_tab14 import *
from LA1_kenn import dauer
aus=open('LA1_dauer.txt','w')
for ev in ('SYS Motion aus','SYS Motion an'):
    for nm,ec,plus in (('15 nH typ','typ',{}),('2 nH hart','hart',{}),('5 nH typ','typ',dict(LF=5e-9,RF=2e-3)),('30 nH typ','typ',dict(LF=30e-9,RF=3e-3))):
        p=dict(EC[ec]); p.update(EV[ev][0](ec)); p.update(K4(ec)); p.update(plus); D=lauf('dauer',p,'2n 20u 0 10n'); t=D['time']; v=lambda n:D['v(%s)'%n.lower()]; i3=v('in3')-v('u3gnd'); i4=v('in4')-v('u4gnd'); c2=v('csn2')-v('u2gnd'); m=t>1e-6
        s='%-15s %-10s IN3 min %.1f V, unter -0,3 V %.2f us; IN4 min %.1f V, %.2f us; CS- von U2 min %.1f V, unter -1 V %.2f us'%(ev,nm,i3[m].min(),dauer(t,(i3<-.3)&m)*1e6,i4[m].min(),dauer(t,(i4<-.3)&m)*1e6,c2[m].min(),dauer(t,(c2<-1)&m)*1e6); print(s,flush=True); print(s,file=aus)
