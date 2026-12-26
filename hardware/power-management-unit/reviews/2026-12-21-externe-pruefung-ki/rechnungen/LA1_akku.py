#!/usr/bin/python3.12
"""LA1: Unterbrechung der Akkuleitung unter Last (Lichtbogen als Widerstand) und Anstecken des Akkus bei ausgeschaltetem Hauptschalter."""
import sys; sys.dont_write_bytecode=True
import LA1_klein as K, numpy as np, subprocess, os
from LA1_netz import SP,lies
aus=open('LA1_akku.txt','w')
def p(*a): print(*a,flush=True); print(*a,file=aus)
V={'heute':{},'K4':dict(D2='breit',C1=(1e-6,'CX7S',0.),CEF=(1e-6,'CX7S',0.),BULK=(220e-6,.19,15e-9)),'OE47':dict(C1=(.47e-6,'CX7R',0.),CEF=(1e-6,'CX7S',0.),BULK=(220e-6,.19,45e-9))}
p('Unterbrechung der Akkuleitung bei I (Antriebskondensatoren 4,3 mF mit 8 mOhm am Bus, Last läuft weiter)')
for n,v in V.items():
    for I in (5.,45.,80.):
        for rk in (.5,20.):
            D=K.lauf('akku',dict(U0=42.,I0=I,t0=1.,tend=60e-6,kontakt=(1e-6,1.,rk),extra=['RMO sys mo1 8m','CMO mo1 0 4.3m IC=%g'%(42.-(I+1.1)*40.8e-3),'.ic v(mo1)=%g'%(42.-(I+1.1)*40.8e-3)],**v)); D['_q']=dict(D['_q'],t0=1e-6); r=K.kenn(D); t=D['time']; m=t>1e-6
            p('  %-6s %3.0f A, Bogen %4.1f Ohm: VS min %6.1f, RSH1 min %6.1f, VS max %5.1f, SYS min %5.1f max %5.1f, U1 sperrt %.1f us'%(n,I,rk,D['v(vs)'][m].min(),D['v(bs)'][m].min(),D['v(vs)'][m].max(),D['v(sys)'][m].min(),D['v(sys)'][m].max(),r['t_rcb']))
p('\nAnstecken des Akkus, Hauptschalter aus: L aus Rechensatz, C1 mit Zuleitung, D1, Q1..Q3 gesperrt (Coss 3 x 2 nF), VS-Eigenbedarf vernachlässigt')
def stecken(L,R,c1,vsf,vbr=53.,U=42.):
    c,ty,r=c1; z=['* anstecken','.include '+SP+'LA1_modelle.lib','.options method=gear maxord=2 reltol=1e-3 abstol=1e-5 vntol=1e-4','VQ o 0 PWL(0 0 0.1u 0 0.11u %g)'%U,'RQ o q %g'%R,'LQ q n1 %g'%L,'RPQ q n1 200','XD1 n1 0 PTVS43 VBR=%g'%vbr,'RSH n1 bs 0.6m','COS bs 0 6n','LC1a bs vs 11n','RC1a vs c1a 45m','LC1b c1a c1b 7n','XC1 c1b 0 %s CN=%g KC=1'%(ty,c),'RPC bs vs 40']+(['RV vs vsp 100','XCV vsp 0 CX7R CN=1u KC=1'] if vsf else ['RV vs vsp 1m'])+['.tran 2n 40u 0 5n uic','.end']
    f=SP+'steck.cir'; raw=SP+'steck.raw'; open(f,'w').write('\n'.join(z)+'\n'); 
    if os.path.exists(raw): os.remove(raw)
    subprocess.run(['ngspice','-b','-r',raw,f],capture_output=True,text=True,timeout=60); D=lies(raw); return D['v(vsp)'].max(),D['v(vs)'].max(),D['v(bs)'].max(),np.abs(D['i(lq)']).max(),D['v(bs)'].min()
for nm,L,R in (('KS_HART',.56e-6,23.9e-3),('TYP',.955e-6,40.8e-3),('KS_WEICH',2.22e-6,81.6e-3)):
    for n,c1,vf in (('heute',(100e-9,'CX7R',0.),False),('K4',(1e-6,'CX7S',0.),True),('OE47',(.47e-6,'CX7R',0.),False)):
        a=stecken(L,R,c1,vf); p('  %-8s %-6s Pin VS max %.1f V, C1 max %.1f V, RSH1 max %.1f V, Strom max %.0f A, RSH1 min %.1f V'%((nm,n)+a))
