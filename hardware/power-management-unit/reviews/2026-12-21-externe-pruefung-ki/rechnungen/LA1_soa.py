#!/usr/bin/python3.12
"""LA1: langsame Vorgänge: Hauptschalter lädt den Pufferkondensator, Hauptschalter und Motion-Gate schalten auf Kurzschluss/Teilkurzschluss ein, Abbruchregel der Firmware.
Kennlinien: Nexperia-Datenblätter 20.10.2025, digitalisiert in T04_kurven.json, SOA-Bilder S. 4 selbst abgelesen (LA1_bilder/soa_*.png). FET-Temperatur mit Zth(j-mb) (Bild 5, max.)."""
import sys,json; sys.dont_write_bytecode=True
import numpy as np
R='A/rechnungen/'; D=json.load(open(R+'T04_kurven.json'))
def kurve(typ):
    a,b=[np.array(c) for c in D[typ]['uebertragung']]; g=np.linspace(2.0,9.0,1401); out=[]
    for c in (a,b):
        c=c[c[:,1]>1.0]; y=np.interp(g,c[:,0],c[:,1]); lo=g<c[0,0]; y[lo]=c[0,1]*np.exp(-(c[0,0]-g[lo])/0.12); hi=g>c[-1,0]; s=(c[-1,1]-c[-30,1])/(c[-1,0]-c[-30,0]); y[hi]=c[-1,1]+s*(g[hi]-c[-1,0]); out.append(y)
    return g,out[0],out[1]
KU={t:kurve(t) for t in ('ASF','ASE')}
def strom(typ,v,T,sk=1.0):
    g,a,b=KU[typ]; i=np.interp(v,g,a); j=np.interp(v,g,b); w=np.clip((T-25)/150,0,1.3); return sk*np.maximum(i*(1-w)+j*w,0)
def foster(typ,k=1.0):
    z=np.array(D[typ]['zth_roh'][-1][1]) if not isinstance(D[typ]['zth_roh'][0][0],(int,float)) or True else None
    c=min(D[typ]['zth_roh'],key=lambda x:np.array(x[1])[0,1]); z=np.array(c[1]); t=np.logspace(-5,1,60); y=np.interp(np.log(t),np.log(z[:,0]),z[:,1])
    from scipy.optimize import nnls
    tau=np.logspace(-5,-1,9); M=1-np.exp(-t[:,None]/tau[None,:]); r,_=nnls(M/y[:,None],np.ones(len(t))); return r*k,tau
SOA={'ASF':{1e-5:[(7.51,3297),(100,298)],1e-4:[(4.9,2154),(100,105.6)],1e-3:[(3.1,1363),(4.66,908),(9.78,432.2),(100,3.32)],1e-2:[(2.03,890),(4.12,437.8),(100,1.64)],1e-1:[(1.31,575),(100,.91)]},
     'ASE':{1e-5:[(6.84,2187),(100,169.3)],1e-4:[(4.3,1374),(100,59.1)],1e-3:[(2.69,860),(4.17,554),(76.5,30.2),(100,22.2)],1e-2:[(1.84,590),(3.91,278),(71.9,15.1),(100,10.)],1e-1:[(1.72,551),(8.45,112.3),(100,4.07)]},
     'ASE125':{1e-5:[(9.33,1360),(100,126.9)],1e-4:[(3.72,1190),(100,44.3)],1e-3:[(2.33,744),(3.68,471),(76.5,22.65),(100,16.6)],1e-2:[(1.6,510),(3.49,234),(71.9,11.3),(100,7.49)],1e-1:[(1.49,477),(8.45,84.2),(100,3.05)]},
     # PSMN1R0-100ASE, S. 4 Bild 3, selbst abgelesen
     'ASE1R0':{1e-5:[(9,3200),(100,300)],1e-4:[(5,2100),(100,105)],1e-3:[(3.2,1300),(100,42)],1e-2:[(2.2,900),(40,45),(100,13)],1e-1:[(2.,800),(4.5,300),(100,4.3)]},
     'ASE1R0_125':{1e-5:[(12.5,1700),(100,215)],1e-4:[(4.2,1700),(100,75)],1e-3:[(2.7,1100),(100,30)],1e-2:[(1.9,750),(40,31),(100,9.3)],1e-1:[(1.7,650),(4.5,220),(100,3.)]}}
def soa(typ,v,tp,T=25.):
    def eins(t0):
        ts=np.array(sorted(SOA[t0])); i=[np.exp(np.interp(np.log(v),np.log([a for a,_ in SOA[t0][t]]),np.log([b for _,b in SOA[t0][t]]))) for t in ts]; return float(np.exp(np.interp(np.log(np.clip(tp,1e-5,1e-1)),np.log(ts),np.log(i))))
    if typ=='ASF': return eins('ASF')*(175-T)/150
    a,b=('ASE','ASE125') if typ=='ASE' else ('ASE1R0','ASE1R0_125'); w=(T-25)/100; return float(np.exp((1-w)*np.log(eins(a))+w*np.log(eins(b))))
def haupt(typ='ASF',C=235e-6,RC=.15,Rs=None,Ls=1e-6,U0=42.,RQ=40.8e-3,Ig=55e-6,Ciss=(22e-9,.12e-9),dvth=(0,0,0),T0=60.,Iscp=120.,tver=12e-6,Ilast=1.2,tmax=30e-3,kz=1.0):
    """Hauptschalter: HGATE-Strom Ig in drei Gates, Bus mit C über RC (oder Fehlerwiderstand Rs). dvth: Abweichung der Schwelle je FET"""
    kt='ASE' if typ=='ASE1R0' else typ; sk=1.3 if typ=='ASE1R0' else 1.0; r,tau=foster('ASF' if typ=='ASE1R0' else typ,kz); dt=1e-6; vg=2.0; vb=0.; vc=0.; Th=np.zeros((3,len(r))); E=np.zeros(3); Pm=np.zeros(3); Im=0.; Imf=np.zeros(3); Tm=np.zeros(3)+T0; t=0.; aus=None; Vm=0; t0=None; dv=np.array(dvth); Vw=np.zeros(3)
    while t<tmax:
        T=T0+Th.sum(1); vds=max(U0-Im_*RQ-vb,0) if t>0 else U0
        i=strom(kt,vg-vb_s-dv if False else vg-dv,T,sk)*np.tanh(max(vds,0)/.4)
        I=i.sum(); 
        if Rs is not None: vbn=I*Rs
        else:
            ic=I-Ilast*np.tanh(vb/3); vc+=ic*dt/C; vbn=vc+ic*RC if C>0 else 0
        vbn=min(max(vbn,0),U0); dvb=(vbn-vb)/dt; vb=vbn; Im_=I
        P=i*vds; Th+=dt*(P[:,None]*r[None,:]-Th)/tau[None,:] if dt<tau[0]/2 else 0
        E+=P*dt; Vw+=P*vds*dt; Pm=np.maximum(Pm,P); Imf=np.maximum(Imf,i); Im=max(Im,I); Tm=np.maximum(Tm,T)
        # Gate: Spannung gegen Source; Ladung Ciss je FET, Miller-Anteil über Crss*dVds/dt
        cg=3*Ciss[0]; cr=3*Ciss[1]; vg+=dt*(Ig-cr*max(dvb,0))/cg
        if aus is None and I>Iscp: aus=t+tver
        if aus is not None and t>aus: break
        if Rs is None and vb>U0-1.0: break
        t+=dt
    k=int(np.argmax(E)); te=E[k]/max(Pm[k],1e-9); ve=Vw[k]/max(E[k],1e-9); ie=Pm[k]/ve; return dict(I=Im,Ifet=Imf[k],E=E[k],Pm=Pm[k],te=te,ve=ve,Tj=Tm[k],nutz=ie/soa(typ,ve,te,T0),t=t,abb=aus is not None)
Im_=0.; vb_s=0.
def motion(Rk,U0=42.,RQ=40.8e-3,Tmb=60.,dvth=(-.125,.125),Is=15.,Ts=.2e-3,tau=(67e-6,.65e-3),VB=11.8,Rpu=180e3,C400=47e-9,Cg=(19e-9,24e-9),phase=1.0,Cbus=0.,nul=0.0,Iscp=100.,tscp=8e-6,tmax=.25,kz=1.0,abbr=True,typ='ASE',Ilast=0.0):
    """Motion-Gate-Rampe auf Widerstand Rk (und Cbus). Gate gegen Masse als Zustand; Quelle folgt. Abbruch der Firmware: gefilterter IMON > Is bei Abtastung alle Ts (ungünstigste Phase); sonst Kurzschlussstufe Iscp"""
    r,tz=foster(typ,kz); m=tz>4e-5; r0=r[~m].sum(); r1=r[m]; tz=tz[m]; dt=5e-6; VG=2.0; vb=0.; vba=0.; Th=np.zeros((2,len(r1))); E=np.zeros(2); Pm=np.zeros(2); Vw=np.zeros(2); Tm=np.zeros(2)+Tmb; f1=f2=0.; t=0.; na=0.; aus=None; Im=0.; dv=np.array(dvth); grund='Ende'; P=np.zeros(2); Cgs=2*Cg[0]+2*Cg[1]; ein=0.
    while t<tmax:
        T=Tmb+Th.sum(1)+r0*P
        def ist(v):
            vds=max(U0-v*(1+RQ/Rk)-0*RQ,0.) if Cbus==0 else max(U0-v,0.); return strom(typ,VG-v-dv,T)*np.tanh(vds/.4),vds
        if Cbus==0:
            lo,hi=0.,U0
            for _ in range(22):
                mi=.5*(lo+hi); i,_v=ist(mi)
                if i.sum()*Rk>mi: lo=mi
                else: hi=mi
            vb=.5*(lo+hi)
        i,vds=ist(vb); I=i.sum()
        if Cbus>0: vds=max(U0-I*RQ-vb,0.); i=strom(typ,VG-vb-dv,T)*np.tanh(vds/.4); I=i.sum(); vb+=dt*(I-vb/Rk-Ilast*np.tanh(vb/3))/Cbus
        P=i*vds; Th+=(P[:,None]*r1[None,:]-Th)*(1-np.exp(-dt/tz[None,:])); E+=P*dt; Vw+=P*vds*dt; Pm=np.maximum(Pm,P); Tm=np.maximum(Tm,Tmb+Th.sum(1)+r0*P); Im=max(Im,I)
        dvs=(vb-vba)/dt; vba=vb; vgs=VG-vb; VG+=dt*max(((VB-vgs)/Rpu+Cgs*dvs)/(C400+Cgs+.6e-9),0.)
        f1+=dt*(I-f1)/tau[0]; f2+=dt*(f1-f2)/tau[1]
        if abbr and aus is None and t>=na:
            na+=Ts
            if f2+nul>Is and vds>3.0: aus=t+Ts*phase+30e-6; grund='Firmware'
        if aus is None and I>Iscp: aus=t+tscp; grund='U2'
        if aus is not None and t>aus: break
        if vds<.5 and t>2e-3: ein=t; grund='eingeschaltet'; break
        t+=dt
    k=int(np.argmax(E)); te=E[k]/max(Pm[k],1e-9); ve=Vw[k]/max(E[k],1e-9); return dict(I=Im,E=E[k],Pm=Pm[k],te=te,ve=ve,Tj=Tm[k],nutz=Pm[k]/ve/soa(typ,ve,min(te,.1),Tmb),t=t,grund=grund,vb=vb)
if __name__=='__main__':
    aus=open(R+'LA1_soa.txt','w')
    def p(*a): print(*a,flush=True); print(*a,file=aus)
    p('Stützwerte SOA 42 V, 25 °C (A) bei 0,1/1/10 ms: ASF %s, 1R4-ASE %s, 1R0-ASE %s'%tuple('/'.join('%.0f'%soa(t,42.,x) for x in (1e-4,1e-3,1e-2)) for t in ('ASF','ASE','ASE1R0')))
    p('Zth(1 ms), Zth(10 ms) aus dem Ersatznetz: ASF %.4f %.4f, ASE %.4f %.4f K/W'%tuple(float((foster(t)[0]*(1-np.exp(-x/foster(t)[1]))).sum()) for t in ('ASF','ASE') for x in (1e-3,1e-2)))
    p('\n1) Hauptschalter lädt den Systembus (PSMN1R0-100ASF, Tmb 60 °C)')
    for C in (14e-6,114e-6,234e-6,280e-6,484e-6):
        for n,k in (('typ',dict()),('schnell',dict(Ig=75e-6,Ciss=(17e-9,.06e-9))),('ein FET trägt alles, schnell',dict(Ig=75e-6,Ciss=(17e-9,.06e-9),dvth=(0,2,2)))):
            r=haupt(C=C,**k); p('  C %3.0f uF %-30s Strom max %5.1f A | je FET %5.1f A, E %.3f J, Pmax %4.0f W, t_eq %.2f ms bei %.0f V | SOA-Ausnutzung %.2f | Tj %.0f °C | Dauer %.1f ms'%(C*1e6,n,r['I'],r['Ifet'],r['E'],r['Pm'],r['te']*1e3,r['ve'],r['nutz'],r['Tj'],r['t']*1e3))
