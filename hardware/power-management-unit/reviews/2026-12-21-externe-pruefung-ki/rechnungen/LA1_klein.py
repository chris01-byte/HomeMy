#!/usr/bin/python3.12
"""LA1: verkleinertes ngspice-Modell für Stopp, Rückspeisung, Wackelkontakt (Akkuschleife bis Systembus samt U1, eFuses und Wandlern). Kupfer aus der Matrix verdichtet:
J1 bis C409/410 19 nH (davon 9 nH vor BATT_SENSED), C1-Zweig 17 nH/67 mOhm, Messstrecke A-C 0,63 mOhm/0,71 nH (feine Feldwerte), Zuleitung eFuses 35 nH/35 mOhm. Gleiche Teilschaltungen wie im Gesamtmodell."""
import sys; sys.dont_write_bytecode=True
import numpy as np, subprocess, os, re, json
from LA1_netz import SP,lies,zahl,RB
if not hasattr(np,'trapezoid'): np.trapezoid=np.trapz
S=dict(U0=37.,RQ=40.8e-3,LQ=0.955e-6,I0=45.,t0=1e-6,tf=0.15e-6,IRUECK=0.0,VBR1=50.5,VBR2=50.5,KCS=0.95,KC1=1.0,C1=(100e-9,'CX7R',0.0),BULK=None,D2='bahn',C408N=4.7e-6,CX=0,VREV=10.5e-3,TREV=.63,RCB='entprellt',FET4='RGI=1.28 DVT=0 KC=1 KGD=1',VG4=11.5,kRac=1.0,kLac=1.0,
 CPC=470e-6,RPC=50e-3,LPC=.05e-6,LK9=.375e-6,RK9=30e-3,PPC=35.,C5V=680e-6,R5V=90e-3,L5V=2e-6,LK10=.375e-6,RK10=30e-3,P5V=12.,wandler=True,IOL3=2.98,IOL4=1.98,TFT=3.2,TSCP=.2,TFALL=.25,TRCB=.28,TOVP=11.,VOVP=1.2,CEF=(100e-9,'CX7R',0.0),COVP=0.0,DKL=None,CIN=None,CBUS=0.0,VBUS0=None,kontakt=None,USTUFE=0.0,extra=[],tend=45e-6)
def netz(p):
    q=dict(S); u=set(p)-set(q); assert not u,u; q.update(p); z=[]; U=q['U0']-q['USTUFE']
    Iw=(q['PPC']+q['P5V'])/U*bool(q['wandler']); itot=q['I0']+Iw-q['IRUECK']; rn=10.4e-3/max(abs(itot),.05)-.42e-3; vg4=min(q['VG4'],3.82+.499e-3/rn) if (rn>0 and itot>0) else q['VG4']
    if q['USTUFE']: z+=['VQ ocv 0 PWL(0 %g %g %g %g %g)'%(U,q['t0'],U,q['t0']+20e-9,q['U0']),'RQ ocv q1 %g'%q['RQ'],'LQ q1 n1 %g'%q['LQ']]
    elif q['kontakt'] is None: z+=['VQ ocv 0 %g'%U,'RQ ocv q1 %g'%q['RQ'],'LQ q1 n1 %g'%q['LQ']]
    else: t1,t2,rk=q['kontakt']; z+=['VQ ocv 0 %g'%U,'SK ocv ocs kc 0 SWK','.model SWK SW(VT=0.5 VH=0.1 RON=1u ROFF=%g)'%rk,'VKC kc 0 PWL(0 1 %g 1 %g 0 %g 0 %g 1)'%(t1,t1+50e-9,t2,t2+20e-9),'RQ ocs q1 %g'%q['RQ'],'LQ q1 n1 %g'%q['LQ']]
    z+=['Ln1 n1 bs0 4n','LD1 n1 d1a 5n','XD1 d1a 0 PTVS43 VBR=%g'%q['VBR1'],'RSH bs0 bs1 0.5m','LSH bs1 bs 5n','RPS bs0 bs 10','RPD n1 d1a 10']
    c,ty,r=q['C1']; z+=['LC1a bs vs 11n','RC1a vs c1a 45m','LC1b c1a c1b 7n','XC1 c1b c1r %s CN=%g KC=%g'%(ty,c,q['KC1']),'RC1 c1r 0 %g'%(22e-3+r),'RPC1 bs vs 40']
    if q['CIN']: ci,ty2,ri,li=q['CIN']; z+=['LCIN bs cin1 %g'%li,'RPCIN bs cin1 30','XCIN cin1 cin2 %s CN=%g KC=%g'%(ty2,ci,q['KC1']),'RCIN cin2 0 %g'%ri]
    if q['DKL']: vf,rf,l=q['DKL']; z+=['LDK bs dk1 %g'%l,'XDK dk1 0 PTVSU VBR=%g VF0=%g RF=%g'%(q['VBR1'],vf,rf)]
    z+=['RQ1 bs a 0.26m','RCU a s4 %g'%(.21e-3*q['kRac']),'LCU s4 s4b %g'%(.45e-9*q['kLac']),'XQ4 c4 dg1 s4b BANK1R0 '+q['FET4'],'RDX dg dg1 3.333','RCU2 c4 c4b %g'%(.16e-3*q['kRac']),'VIA c4b c 0','LSY c sys 5n','RPY c sys 5']
    z+=['Bac vac 0 V=V(a,c)','Rvf vac vf 100','Cvf vf 0 500p','Btr 0 tr I=(time>0.4u ? ((V(vf)<-%g %s) ? 0.5m*(1+tanh((%g-V(tr))*8)) : -50m*tanh(V(tr)/0.02)) : -1m*V(tr))'%(q['VREV'],'|| V(tr)>0.03' if q['RCB']=='speichert' else '',q['TREV']+1),'Ctr tr 0 1n IC=0',
        'Btw 0 tw I=(time>0.4u ? (V(vf)>0.177 ? 0.5m*(1+tanh((3-V(tw))*8)) : -50m*tanh(V(tw)/0.02)) : -1m*V(tw))','Ctw tw 0 1n IC=0',
        'Bld 0 ld I=(time>0.4u ? (((V(tr)>%g || V(ld)>0.5) && V(tw)<2.0) ? 10m*(1-V(ld)) : -10m*V(ld)) : -10m*V(ld))'%q['TREV'],'Cld ld 0 100p IC=0','Rld ld 0 1e6','BDG dg s4b I=V(ld)*2.67*tanh(V(dg,s4b)/1.2)','VDH dh s4b %g'%vg4,'RDH dh dg 20k','BDF s4b dg I=(V(tw)>2.0 ? 9.25m*(1+tanh((%g-V(dg,s4b))/0.3)) : 0)'%q['VG4']]
    n=3+q['CX']; z+=['XCS sys 0 CX7S CN=%g KC=%g ESR=%g ESL=0.8n'%(q['C408N']*3+4.7e-6*q['CX'],q['KCS'],4e-3/n+1.5e-3),'LD2 sys d2a 3n','RPD2 sys d2a 10','XD2 d2a d2g PTVS43 VBR=%g'%q['VBR2']]+(['RD2 d2g d2h 82m','LD2G d2h 0 18n','RPD2G d2h 0 20'] if q['D2']=='bahn' else ['RD2 d2g 0 2m']) 
    z+=['DD4 0 sys STPS3H100']
    if q['BULK']: C,R,L=q['BULK']; z+=['LCB sys b1 %g'%L,'RPB sys b1 20','RCB b1 b2 %g'%R,'CCB b2 0 %g'%C]
    if q['CBUS']: z+=['CBUS sys 0 %g'%q['CBUS']]
    # Laststrom der Antriebe, endet bei t0 in tf; Rückspeisung als eingeprägter Strom
    z+=['BIL sys 0 I=%g*V(il)*tanh(V(sys)/2)'%q['I0'],'VIL il 0 PWL(0 1 %g 1 %g 0)'%(q['t0'],q['t0']+q['tf'])]
    if q['IRUECK']: z+=['IRU 0 sys PWL(0 %g %g %g)'%(q['IRUECK'],q['tend'],q['IRUECK'])]
    for k,iol,Lk,Rk,Cw,P in ((3,q['IOL3'],q['LK9']+q['LPC'],q['RK9']+q['RPC'],q['CPC'],q['PPC']),(4,q['IOL4'],q['LK10']+q['L5V'],q['RK10']+q['R5V'],q['C5V'],q['P5V'])):
        cn,ct,cr=q['CEF']
        z+=['LF%d sys f%da 32n'%(k,k),'RPF%d sys f%da 20'%(k,k),'RF%d f%da f%d 35m'%(k,k,k),'LCE%d f%d ce%da 4.5n'%(k,k,k),'RCE%d ce%da ce%db %g'%(k,k,k,cr+15e-3),'XCE%d ce%db 0 %s CN=%g KC=%g'%(k,k,ct,cn,q['KC1']),'LIN%d f%d in%d 4n'%(k,k,k),'RPI%d f%d in%d 20'%(k,k,k),
            'Vch%d in%d ic%d 0'%(k,k,k),'Bch%d ic%d out%d I=V(ilm%d)*tanh(V(in%d,out%d)/(31m*max(V(ilm%d),1m)))'%(k,k,k,k,k,k,k),'DB%d out%d in%d DBEF'%(k,k,k),'Bih%d 0 ih%d I=(V(of%d)<0.5 ? 0.1*(max(I(Vch%d),0)-V(ih%d)) : 0)'%(k,k,k,k,k),'Cih%d ih%d 0 1n'%(k,k),'Rih%d ih%d 0 1e9'%(k,k),
            'Brm%d 0 rm%d I=(V(of%d)>0.5 ? %g : -10m*V(rm%d))'%(k,k,k,1e-9/(q['TFALL']*1e-6),k),'Crm%d rm%d 0 1n IC=0'%(k,k),'Rrm%d rm%d 0 1e7'%(k,k),'Bilm%d ilm%d 0 V=(1-V(of%d))*150+V(of%d)*V(ih%d)*max(0,1-V(rm%d))+2m'%(k,k,k,k,k,k),
            'Rov%d in%d ov%d 402k'%(k,k,k),'Rou%d ov%d 0 10k'%(k,k),'Cov%d ov%d 0 %g'%(k,k,q['COVP']+20e-12)]
        for nm,cond,lim in (('tf','I(Vch%d)>%g'%(k,3*iol),q['TFT']),('tq','I(Vch%d)>45'%k,q['TSCP']),('tb','V(in%d,out%d)<-15m'%(k,k),q['TRCB']),('to','V(ov%d)>%g'%(k,q['VOVP']),q['TOVP'])):
            z+=['B%s%d 0 %s%d I=(time>0.4u ? (%s ? 0.5m*(1+tanh((%g-V(%s%d))*8)) : -50m*tanh(V(%s%d)/0.02)) : -1m*V(%s%d))'%(nm,k,nm,k,cond,lim+1,nm,k,nm,k,nm,k),'C%s%d %s%d 0 1n IC=0'%(nm,k,nm,k)]
        z+=['Bof%d 0 of%d I=(time>0.4u ? ((V(tf%d)>%g || V(tq%d)>%g || V(tb%d)>%g || V(to%d)>%g || V(of%d)>0.5) ? 10m*(1-V(of%d)) : -10m*V(of%d)) : -10m*V(of%d))'%(k,k,k,q['TFT'],k,q['TSCP'],k,q['TRCB'],k,q['TOVP'],k,k,k,k),'Cof%d of%d 0 100p IC=0'%(k,k),'Rof%d of%d 0 1e6'%(k,k),
            'XCO%d out%d 0 CX7S CN=1u ESR=8m ESL=2n'%(k,k),'DO%d 0 out%d PMEG10020'%(k,k)]
        if q['wandler']: z+=['LKW%d out%d w%d1 %g'%(k,k,k,Lk),'RKW%d w%d1 w%d %g'%(k,k,k,Rk),'CW%d w%d 0 %g'%(k,k,Cw),'BW%d w%d 0 I=%g*V(w%d)/(V(w%d)^2+9)'%(k,k,P,k,k)]
        else: z+=['RW%d out%d 0 1e5'%(k,k)]
    z+=['.model DBEF D(IS=1e-9 N=1.05 RS=8m TT=0 CJO=600p M=0.4 VJ=0.7)','RLSY sys 0 27k']+q['extra']
    us=U-itot*q['RQ'] if q['VBUS0'] is None else q['VBUS0']; ns={k:us for k in ('n1','bs0','bs1','bs','a','s4','s4b','c4','c4b','c','sys','vs','c1a','c1b','d1a','d2a','b1','b2','cin1')}; ns.update(ocv=U,ocs=U,q1=us,dg=us+vg4,dg1=us+vg4,dh=us+vg4,ilm3=150,ilm4=150,il=1)
    for k in (3,4): ns.update({'f%da'%k:us,'f%d'%k:us,'in%d'%k:us,'ic%d'%k:us,'out%d'%k:us,'w%d'%k:us,'w%d1'%k:us,'ov%d'%k:us/41.2,'ce%da'%k:us,'ce%db'%k:us})
    for x in z:
        w=x.split()
        if x[0]=='X':
            nm=w[0].lower(); ty=next(a for a in w[1:] if a in ('BANK1R0','PTVS43','PTVSU','CX7S','CX7R')); kn=w[1:w.index(ty)]; g=lambda n: ns.get(n.lower(),0.0)
            if ty=='BANK1R0': ns.update({nm+'.di':us,nm+'.gi':us+vg4,nm+'.si':us})
            elif ty in('CX7S','CX7R'): ns.update({nm+'.a1':us,nm+'.a2':us})
            else: ns.update({nm+'.ai':g(kn[0]),nm+'.x1':50.,nm+'.y1':0.,nm+'.x2':g(kn[0])+50.,nm+'.y2':g(kn[0])})
    da=set(re.findall(r'[a-z0-9_]+',' '.join(z).lower())); ns=[(k,v) for k,v in ns.items() if '.' in k or k in da]
    for k in range(0,len(ns),12): z.append('.nodeset '+' '.join('v(%s)=%.4g'%kv for kv in ns[k:k+12]))
    return z,q
SV='v(vs) v(bs) v(sys) v(a) v(c) v(vf) v(ld) v(in3) v(in4) v(out3) v(out4) v(of3) v(of4) v(ov3) v(to3) v(dg) v(s4b) i(lq) i(via) i(lcb) v(w3) v(w4) v(b2)'.split()
O=['method=gear maxord=2 reltol=2e-3 abstol=1e-4 vntol=1e-4 chgtol=1e-12 itl4=60','method=gear maxord=2 reltol=2e-3 abstol=1e-3 vntol=5e-4 chgtol=1e-12 itl4=100','method=trap reltol=3e-3 abstol=1e-3 vntol=1e-3 chgtol=1e-11 itl4=150']
def lauf(name,p,tmax=60e-9,timeout=60):
    z,q=netz(p); da=set(re.findall(r'[a-z0-9_]+',' '.join(z).lower())); mess=[m for m in SV if m[2:-1] in da]; f=SP+name+'.cir'; raw=SP+name+'.raw'
    for o in O:
        open(f,'w').write('\n'.join(['* klein','.include '+SP+'LA1_modelle.lib','.options '+o]+z+['.save '+' '.join(mess),'.tran 5n %g 0 %g'%(q['tend'],tmax),'.end'])+'\n')
        if os.path.exists(raw): os.remove(raw)
        try: r=subprocess.run(['ngspice','-b','-r',raw,f],capture_output=True,text=True,timeout=timeout)
        except subprocess.TimeoutExpired: continue
        if not os.path.exists(raw): continue
        try: D=lies(raw)
        except ValueError: continue
        if len(D['time'])>10 and D['time'][-1]>.97*q['tend']: os.remove(raw); D['_q']=q; return D
    raise RuntimeError(name+' '+(r.stdout+r.stderr)[-300:])
def kenn(D):
    t=D['time']; q=D['_q']; m=t>=q['t0']-.02e-6; v=lambda n:D.get('v(%s)'%n,np.zeros(len(t))); iq=D['i(lq)']; iq=iq if iq[0]>=0 else iq
    ti=lambda n:(float(t[np.where(v(n)>.5)[0][0]]*1e6-q['t0']*1e6) if (v(n)>.5).any() else -1.)
    r=dict(VSmin=float(v('vs')[m].min()),VSmax=float(v('vs')[m].max()),BSmin=float(v('bs')[m].min()),SYSmax=float(v('sys')[m].max()),SYSmin=float(v('sys')[m].min()),IN3=float(v('in3')[m].max()),IN4=float(v('in4')[m].max()),iqmin=float(D['i(via)'][m].min()),vac=float(v('vf')[m].min()*1e3),t_rcb=ti('ld'),t3=ti('of3'),t4=ti('of4'),ovp3=float(v('ov3')[m].max()),SYSend=float(v('sys')[-1]),w3=float(v('w3')[m].min()))
    dt=np.diff(t); a=v('ov3')>q['VOVP']; r['t_ovp']=float((dt*(a[:-1]&a[1:])).sum()*1e6); a=v('vs')<-1; r['t_neg']=float((dt*(a[:-1]&a[1:])).sum()*1e6)
    k=np.where(v('ld')>.5)[0]; r['I_rcb']=float(D['i(via)'][k[0]]) if len(k) else 0.; r['ovp']=float(v('to3').max()>=q['TOVP']-.01)
    r['SYS0']=float(v('sys')[0]); soll=(q['U0']-q['USTUFE'])-(q['I0']+(q['PPC']+q['P5V'])/q['U0']-q['IRUECK'])*q['RQ']; r['opok']=float(abs(r['SYS0']-soll)<1.5)
    if q['BULK']: ib=D['i(lcb)']; r.update(Ib=float(np.abs(ib[m]).max()),Eb=float(np.trapezoid(ib**2,t)*q['BULK'][1]),I2tb=float(np.trapezoid(ib**2,t)),Vb=float(v('b2').max()))
    return r
if __name__=='__main__':
    import time
    for I in (45.,60.,80.,100.):
        t0=time.time(); D=lauf('klein',dict(I0=I,VBR1=51.5,VBR2=51.5)); r=kenn(D); print(I,'%.1f s'%(time.time()-t0),len(D['time']),{k:round(v,2) for k,v in r.items()})
