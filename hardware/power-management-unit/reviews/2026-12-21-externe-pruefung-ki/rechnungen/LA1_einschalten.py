#!/usr/bin/python3.12
"""LA1: Hauptschalter schaltet auf den Systembus (ngspice, Transistormodell BANK1R0, HGATE-Konstantstrom): Einschaltstrom, Überschwingen, Energie, Akkueingang"""
import sys,subprocess,os; sys.dont_write_bytecode=True
import numpy as np
from LA1_netz import SP,lies
if not hasattr(np,'trapezoid'): np.trapezoid=np.trapz
def ein(C,R,L,RQ,U=42.,Ig=55e-6,fet='RGI=1.28 DVT=0 KC=1 KGD=1',Rf=None,c1='XC1 bs 0 CX7S CN=1u KC=1',te=14e-3):
    z=['* ein','.include '+SP+'LA1_modelle.lib','.options method=gear maxord=2 reltol=2e-3 abstol=1e-4 vntol=1e-4 itl4=100','VQ o 0 %g'%U,'RQ o q %g'%RQ,'LQ q bs %g'%L,'RPQ q bs 100','XD1 bs 0 PTVS43 VBR=51.5',c1,
       'XQ1 bs g mc BANK1R0 '+fet,'DCL mc g DZ12','.model DZ12 D(IS=1e-9 N=1 BV=11.1 IBV=1m RS=10)','IG 0 gg PWL(0 0 20u 0 21u %g)'%Ig,'RG gg g 3.3','RMC mc 0 50k',
       'DB mc sys DBODY','.model DBODY D(IS=6e-10 N=1.1 RS=0.6m)','XCS sys 0 CX7S CN=14.1u KC=0.95','XD2 sys 0 PTVS43 VBR=51.5','BL sys 0 I=1.2m*V(sys)']+(['LCB sys b1 14n','RCB b1 b2 %g'%R,'CCB b2 0 %g'%C] if C else [])+(['RF sys 0 %g'%Rf] if Rf else [])+['.save v(bs) v(sys) v(mc) v(g) i(lq) v(b2)' if C else '.save v(bs) v(sys) v(mc) v(g) i(lq)','.tran 1u %g 0 4u'%te,'.end']
    f=SP+'ein.cir'; raw=SP+'ein.raw'; open(f,'w').write('\n'.join(z)+'\n')
    if os.path.exists(raw): os.remove(raw)
    subprocess.run(['ngspice','-b','-r',raw,f],capture_output=True,text=True,timeout=60); D=lies(raw); t=D['time']; i=np.abs(D['i(lq)']); vds=D['v(bs)']-D['v(mc)']; P=vds*i; k=np.where(D['v(sys)']>.97*U)[0]
    return dict(Imax=i.max(),E=np.trapezoid(P,t),Pm=P.max(),t=(t[k[0]]*1e3 if len(k) else -1),smax=D['v(sys)'].max(),bsmin=D['v(bs)'].min(),imin=(-D['i(lq)']).min() if D['i(lq)'][np.argmax(i)]<0 else D['i(lq)'].min(),I2=np.trapezoid(i**2,t))
if __name__=='__main__':
    aus=open('LA1_einschalten.txt','w')
    for n,C in (('heute',0),('K4 220 uF',220e-6),('K4 264 uF',264e-6)):
        for nm,L,RQ in (('KS_HART',.56e-6,23.9e-3),('KS_WEICH',2.22e-6,81.6e-3)):
            for g,Ig,fet in (('typ',55e-6,'RGI=1.28 DVT=0 KC=1 KGD=1'),('schnell',75e-6,'RGI=.6 DVT=0 KC=.8 KGD=.6')):
                r=ein(C,.19,L,RQ,Ig=Ig,fet=fet); s='%-10s %-8s %-7s Strom max %5.1f A, zurück %5.1f A, Energie Q1..Q3 zusammen %.3f J, Pmax %4.0f W, Bus auf 97 %% nach %.2f ms, Bus max %.1f V, Akkueingang min %.1f V, I2t %.2f A2s'%(n,nm,g,r['Imax'],r['imin'],r['E'],r['Pm'],r['t'],r['smax'],r['bsmin'],r['I2']); print(s,flush=True); print(s,file=aus)
