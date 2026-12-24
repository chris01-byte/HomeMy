#!/usr/bin/python3.12
"""LA1: Einwand W23 zu B16-10 nachgerechnet: Schluss mit 5 nH/0,5 mOhm unmittelbar an J3, mit und ohne Wandler und Antriebe, geladene Motorbus-Elkos. Zeitverlauf der ersten 3 us."""
import sys; from LA1_tab12 import *
from LA1_kenn import dauer
aus=open('LA1_w23.txt','w')
def p(*a): print(*a,flush=True); print(*a,file=aus)
F={'heute':lambda e:{},'K4':K4,'OE47':OE47}
def lauf1(nm,ec,plus,verlauf=False):
    q=dict(EC[ec]); q.update(FO['hart'],fehler='J3'); q.update(F[nm](ec)); q.update(plus); D=lauf('w23_%d'%os.getpid(),q,'2n 14u 0 10n',timeout=200); t=D['time']; v=lambda n:D.get('v(%s)'%n.lower(),np.zeros(len(t))); i=lambda n:D.get('i(%s)'%n.lower(),np.zeros(len(t)))
    sy=v('c4910_1')-v('c4910_2'); j=v('j3')-v('j4'); i2=np.abs(i('vp_rsh2_1')); d4=np.abs(i('vp_d404_1')); m=t>1e-6; vs=(v('vsp') if q.get('VSRC') else v('vs'))-v('u1gnd'); cs=v('csn1')-v('u1gnd'); i3=v('in3')-v('u3gnd'); i4=v('in4')-v('u4gnd')
    p('%-6s %-5s %-34s Bus min %6.1f V, unter 0 V %.2f us, unter -0,6 V %.2f us | D404 %4.0f A | RSH2 %4.0f A | VS min %6.1f CS min %6.1f | IN3 min %5.1f IN4 min %5.1f'%(nm,ec,'; '.join(k for k in plus if k in('wandler','antriebe')) or 'mit Wandler und Antrieben',sy[m].min(),dauer(t,(sy<0)&m)*1e6,dauer(t,(sy<-.6)&m)*1e6,d4[m].max(),i2[m].max(),vs[m].min(),cs[m].min(),i3[m].min(),i4[m].min()))
    if verlauf:
        ib=np.abs(i('vp_c312_1'))+np.abs(i('vp_c313_1')); iq=i('lq')
        for x in np.arange(1.0,4.01,.2): 
            k=x*1e-6; f=lambda y:float(np.interp(k,t,y)); p('    t %.1f us: Bus %6.1f V, J3 %6.1f V, RSH2 %5.0f A, Elkos %5.0f A, Akku %5.0f A, C408 %5.0f, C409/410 %5.0f, U3 %5.0f, U4 %5.0f'%(x-1,f(sy),f(j),f(i('vp_rsh2_1')),f(ib),f(iq),f(i('vp_c408_1')),f(i('vp_c4910_1')),f(i('vp_c21_1')),f(i('vp_c26_1'))))
o=dict(wandler=False,antriebe=False)
if __name__=='__main__':
    lauf1('heute','hart',o,True); lauf1('heute','typ',o,True)
    for nm in ('heute','K4','OE47'):
        for ec in ('typ','hart'):
            for pl in ({},dict(wandler=False),dict(antriebe=False),o): lauf1(nm,ec,pl)
