#!/usr/bin/python3.12
"""LA1: Netzlistengenerator und Auswertung für den gesamten Leistungsteil der PMU in ngspice.
Kupfer: LA1_L_2MHz.npz bzw. 50 kHz (Matrix U02, erweitert; geprüft in LA1_feld_konv), Messleitungen LA1_leit_*.npz.
Bausteine: geeichte Werte aus W03_eichung.csv; Randbedingungen aus stand/randbedingungen.json.
Alle Änderungen der Abhilfe sind Parameter von STD (Standard = Platine A3 wie gezeichnet)."""
import numpy as np, subprocess, os, re, json, sys
A='A/'; R=A+'rechnungen/'; SP=R+'LA1_spice/'
class Platine:
    def __init__(s,tag='2MHz'):
        z=np.load(R+'LA1_L_%s.npz'%tag); m=np.load(R+'LA1_leit_%s.npz'%tag); s.w=2*np.pi*float(z['f']); s.L=z['Z'].imag/s.w; s.R=z['Z'].real
        s.L=s.L+0.15e-9*np.eye(len(s.L))    # Anschlussinduktivität je Bauteilanschluss (sichert positive Definitheit nach dem Weglassen kleiner Kopplungen)
        s.n=[tuple(str(q) for q in x) for x in z['namen']]; s.ix={n[2]:i for i,n in enumerate(s.n)}; s.ref={n[2]:n[1] for n in s.n}; s.M={k:m[k].real for k in m['wege']}
    def zeilen(s,T,leit,gR=0.5,kmin=8e-4,rsk=1.0):
        z=[]; G=np.zeros((len(T)+len(leit),)*2); G[:len(T),:len(T)]=np.diag([s.L[s.ix[a],s.ix[a]] for a in T])
        for a in T:
            i=s.ix[a]; r=s.ref[a]; ket=[(b,rsk*s.R[i,s.ix[b]]) for b in T if b!=a and abs(s.R[i,s.ix[b]])>gR*np.sqrt(s.R[i,i]*s.R[s.ix[b],s.ix[b]])]
            z.append('LP_%s %s %s_m %.5gn'%(a,a,a,s.L[i,i]*1e9)); z.append('RPP_%s %s %s_m 15'%(a,a,a)); z.append('VP_%s %s_m %s_n 0'%(a,a,a)); z.append('RP_%s %s_n %s %.5g'%(a,a,('%s_h0'%a) if ket else r,rsk*s.R[i,i]))
            for k,(b,rr) in enumerate(ket): z.append('HP_%s_%d %s_h%d %s VP_%s %.5g'%(a,k,a,k,('%s_h%d'%(a,k+1)) if k<len(ket)-1 else r,b,rr))
        n=0
        for p in range(len(T)):
            for q in range(p+1,len(T)):
                i,j=s.ix[T[p]],s.ix[T[q]]; k=s.L[i,j]/np.sqrt(s.L[i,i]*s.L[j,j])
                
                if abs(k)>kmin: n+=1; z.append('KP%d LP_%s LP_%s %.6f'%(n,T[p],T[q],k)); G[p,q]=G[q,p]=s.L[i,j]
        for wi,(w,(L0,a,b,rs)) in enumerate(leit.items()):       # Messleitung w vom Knoten a zum Knoten b, Eigeninduktivität L0, Widerstand rs
            wi+=len(T); G[wi,wi]=L0
            z.append('LL_%s %s %s_x %g'%(w,a,w,L0)); z.append('RPL_%s %s %s_x 40'%(w,a,w)); z.append('RL_%s %s_x %s %g'%(w,w,b,rs))
            for p,t in enumerate(T):
                i=s.ix[t]; k=s.M[w][i]/np.sqrt(L0*s.L[i,i])
                if abs(k)>kmin*1.25: n+=1; z.append('KP%d LL_%s LP_%s %.6f'%(n,w,t,k)); G[wi,p]=G[p,wi]=s.M[w][i]
        s.eig=np.linalg.eigvalsh(G)[0]*1e9
        if s.eig<=0.005: print('WARNUNG: kleinste Eigeninduktivität %.4f nH'%s.eig)
        return z
_PL={}
def platine(tag):
    if tag not in _PL: _PL[tag]=Platine(tag)
    return _PL[tag]
RB=json.load(open(A+'stand/randbedingungen.json'))
STD=dict(tag='2MHz',U0=42.0,RQ=40.8e-3,LQ=0.955e-6,           # Quelle (Satz TYP)
 # Wandler: C, ESR, L; Kabel J9/J10 (0,5 m): 0,375 uH, 26 mOhm + 4 mOhm Kontakte
 CPC=470e-6,RPC=50e-3,LPC=0.05e-6,LK9=0.375e-6,RK9=30e-3,PPC=35.0,C5V=680e-6,R5V=90e-3,L5V=2e-6,LK10=0.375e-6,RK10=30e-3,P5V=12.0,wandler=True,
 # Antriebe: Arm links (J3), Arm rechts (J5), Rest (J7+J8 zusammen an J8)
 I3=0.0,I5=0.0,I8=0.0,C3=1288e-6,C5=1288e-6,C8=815e-6,LK3=0.9e-6,RK3=13e-3,LK8=0.26e-6,RK8=25e-3,ESR3=10e-3,ESR8=30e-3,antriebe=True,
 CE=470e-6,ESRE=20e-3,ESLE=12e-9,VBUS0=None,
 # Halbleiter
 VBR1=50.5,VBR2=50.5,RDZ=5.5e-3,VBR60=50.3,DV47=0.0,FET1='RGI=1.28 DVT=0 KC=1 KGD=1',FET4='RGI=1.28 DVT=0 KC=1 KGD=1',FET7='RGI=1.01 DVT=0 KC=1 KGD=1 RDX=0.6m',FET8=None,KCS=0.95,KC1=1.0,
 LSH1=1.0e-9,LSH2=1.0e-9,RAC=0.14e-3,LAC=0.25e-9,
 # U1
 VREV=10.5e-3,TREV=0.63,RCB='entprellt',IDG=2.67,VG1=11.1,VG4=11.5,THSC1=20e-3,TSC1=2.6,RHG=28.0,IHG=0.28,toff1=None,ton_haupt=True,
 # U2
 TSC2=3.7,RPD=1.0,IPD=3.0,VBST=11.8,toff2=None,motion=True,THSC2=7.24e-3,
 # eFuse
 RON=31e-3,IOL3=2.98,IOL4=1.98,TFT=3.2,TSCP=0.20,TFALL=0.25,TRCB=0.28,TOVP=11.0,LPIN=4e-9,LCEF=4.0e-9,
 # Bauteilwerte, die die Abhilfe ändert
 RG=10.0,R400=1000.0,C400=47e-9,R34=180e3,C408N=4.7e-6,ESR408=4e-3,D2='bahn',D404='STPS3H100',N404=1,
 CEF=(100e-9,'CX7R',0.0),COVP=0.0,C1=(100e-9,'CX7R',0.0),C1nah=None,VSRC=None,D1U=None,BULK=None,CX=None,INRC=None,CSR=None,DKL=None,R415=None,CPIN=None,FCS2=None,KIN=None,CS1F=None,C12=1e-9,C11=1e-9,C4=1e-9,D404b=None,DKAB=False,U30R=None,KMIN=8e-4,
 # Kupferwiderstand: GRM = Schwelle, ab der Gegenwiderstände abgebildet werden (Anteil von sqrt(Rii Rjj)); RSK = Faktor auf die 2-MHz-Widerstände (Skineffekt bei tieferer Schwingfrequenz)
 GRM=0.5,RSK=1.0,
 # Fehler: Ort, Zeit, L, R
 fehler=None,tF=1e-6,LF=30e-9,RF=2e-3,LKF=0.0,RKF=0.0,CKF=None,extra=[],u30=True,u11=(10.0,None))
def netz(p):
    q=dict(STD); unb=set(p)-set(q); assert not unb,unb; q.update(p); z=[]; F8=q['FET8'] or q['FET7']; PL=platine(q['tag'])
    itot=(q['I3']+q['I5']+q['I8'] if q['motion'] else 0)+(q['PPC']+q['P5V'])/q['U0']*bool(q['wandler'])
    rn=10.4e-3/max(itot,0.05)-0.42e-3; vg4=min(q['VG4'],3.82+0.499e-3/rn) if rn>0 else q['VG4']; q['vg4']=vg4   # Regelung auf 10,4 mV bei kleinem Strom
    T=['RSH1_1','D1_1','Q123D','VSB','Q456S','AT','C408_1','C4910_1','D404_1','RSH2_1','C21_1','C26_1','CT','Q7D','Q8D','Q8S','Q9S','Q10S','SRCT','Q10D','J3','J5','J8_1','C312_1','C313_1','D60_1',
       'J4','J6','J8_2','D1_2','C408_2','C4910_2','D404_2','U3GND','U4GND','C21_2','C26_2','C312_2','C313_2','D60_2','U2GND','U1GND','C1_2','D2_1']
    if q['D2']!='fehlt': T.append('D2_2' if q['D2']=='breit' else 'TP15')
    if q['u30']: T+=['J12_1','Q40S']
    if q['BULK']: T+=['CB_1','CB_2']
    if q['CX']: T+=['CX_1','CX_2']
    if q['INRC'] or q['DKL']: T+=['DN_1','DN_2']
    if q['R415']: T+=['R415_1','R415_2']
    leit={'VS':(10.5e-9,'VSB','vs',0.045),'VSC1':(5.6e-9,'vs','c1a',0.022),'CSN1':(45e-9,'RSH1_4','csn1' if not q['CS1F'] else 'csn1l',0.2),'CSP1':(42e-9,'RSH1_1','csp1' if not q['CS1F'] else 'csp1l',0.2),'A1':(6e-9,'AT','apin',0.03),'OUT1':(10e-9,'AT','outpin',0.05),'C1P':(16e-9,'CT','cpin0',0.08),
          'CSN2':(60e-9,'RSH2_4','csn2' if not q['FCS2'] else 'csn2l',0.3),'CSP2':(60e-9,'RSH2_1','csp2' if not q['FCS2'] else 'csp2l',0.3),'SRC2':(18e-9,'SRCT','src',0.06)}
    if q['D2']=='bahn': leit['D2G']=(15e-9,'d2g','TP15',0.081)
    z+=PL.zeilen(T,leit,gR=q['GRM'],kmin=q['KMIN'],rsk=q['RSK'])
    # Quelle; J2 = Bezug
    z+=['RJ2 J2 0 1u','VQ ocv 0 %g'%q['U0'],'RQ ocv oq1 %g'%q['RQ'],'LQ oq1 J1 %g'%q['LQ']]
    z+=[('XD1 D1_1 D1_2 PTVS43 VBR=%g RDZ=%g'%(q['VBR1'],q['RDZ'])) if not q['D1U'] else 'XD1 D1_1 D1_2 PTVSU VBR=%g RDZ=%g VF0=%g RF=%g'%(q['VBR1'],q['RDZ'],*q['D1U'])]
    z+=['RRSH1 RSH1_1 rs1m 0.5m','LRSH1 rs1m RSH1_4 %g'%q['LSH1']]
    # C1, VS-Beschaltung
    vsp='vs'
    if q['VSRC']:   # (Rvs, Cvs, KC, Diode von MAIN_COMMON) unmittelbar am Pin
        rv,cv,typ,dio=q['VSRC']; vsp='vsp'; z+=['RVS vs vsp %g'%rv,'XCVS vsp U1GND %s CN=%g KC=%g'%(typ,cv,q['KC1'])]+(['DVS outpin vsp PMEG10020'] if dio else [])
    c1n,c1t,c1r=q['C1']; z+=['LC1N c1b C1_2 1.3n','XC1 c1a c1r %s CN=%g KC=%g'%(c1t,c1n,q['KC1']),'RC1 c1r c1b %g'%max(c1r,1e-4)]
    if q['C1nah']: c,typ,r,l=q['C1nah']; z+=['LC1h VSB c1h1 %g'%l,'XC1h c1h1 c1h2 %s CN=%g KC=%g'%(typ,c,q['KC1']),'RC1h c1h2 C1_2 %g'%r]
    if q['INRC']: c,typ,r,l=q['INRC']; z+=['LIN DN_1 cin1 %g'%l,'XCIN cin1 cin2 %s CN=%g KC=%g'%(typ,c,q['KC1']),'RIN cin2 DN_2 %g'%r]
    if q['DKL']: vf,rf,l,v=q['DKL']; z+=['LDK DN_1 dk1 %g'%l,'XDK dk1 DN_2 PTVSU VBR=%g RDZ=5.5m VF0=%g RF=%g'%(v,vf,rf)]
    z+=['VCAP cap %s 12.7'%vsp]
    # Q1..Q3, U1 HGATE
    z+=['XQ1 Q123D hg1 Q123S BANK1R0 '+q['FET1'],'RHGx hg hg1 3.333','XQ4 Q456Dx dg1 Q456S BANK1R0 '+q['FET4'],'RAC Q456Dx Q456Dy %g'%q['RAC'],'LAC Q456Dy Q456D %g'%q['LAC'],'RDGx dg dg1 3.333']
    t1=q['toff1']; ein=q['ton_haupt']
    z+=['Vh1e h1e 0 '+('PWL(0 0 %g 0 %g 1)'%(t1,t1+20e-9) if t1 is not None else ('0' if ein else '1')),'Bh1 h1o 0 V=max(V(h1e),V(lh1))',
        'BHG hg Q123S I=V(h1o)*%g*tanh(V(hg,Q123S)/%g)'%(q['IHG'],q['IHG']*q['RHG']),'VHH hgh Q123S %g'%(q['VG1'] if ein else 0),'RHH hgh hg 20k']
    cs='csn1'
    if q['CS1F']: rr,cc,dd=q['CS1F']; z+=['RFN1 csn1l csn1 %g'%rr,'RFP1 csp1l csp1 %g'%rr,'CFN1 csn1 U1GND %g'%cc,'CFP1 csp1 U1GND %g'%cc]+(['DFN1 U1GND csn1 PMEG10020','DFP1 U1GND csp1 PMEG10020'] if dd else [])
    z+=['R23 csp1 iscp1 3650','C5 iscp1 csn1 1n','IISCP1 iscp1 0 11u','R21 csp1 cspp1 49.9','C4 cspp1 csn1 %g'%q['C4'],'Cp1 cspp1 U1GND 10p','Cp2 csn1 U1GND 10p',
        'Bsc1 0 ts1 I=(time>0.4u ? (V(iscp1,csn1)>%g ? 0.5m*(1+tanh((%g-V(ts1))*8)) : -50m*tanh(V(ts1)/0.02)) : -1m*V(ts1))'%(q['THSC1'],q['TSC1']+1),'Cts1 ts1 0 1n IC=0',
        'Blh1 0 lh1 I=(time>0.4u ? ((V(ts1)>%g || V(lh1)>0.5) ? 10m*(1-V(lh1)) : -10m*V(lh1)) : -10m*V(lh1))'%q['TSC1'],'Clh1 lh1 0 100p IC=0','Rlh1 lh1 0 1e6']
    # U1 Rückstromvergleicher und DGATE
    merk='|| V(tr1)>0.03' if q['RCB']=='speichert' else ''
    z+=['Bac vac 0 V=V(apin,cpin)','Rcp cpin0 cpin %g'%(q['CSR']['RC'] if q['CSR'] else 0.01),'Rvcf vac vacf 100','Cvcf vacf 0 500p',
        'Btr1 0 tr1 I=(time>0.4u ? ((V(vacf)<-%g %s) ? 0.5m*(1+tanh((%g-V(tr1))*8)) : -50m*tanh(V(tr1)/0.02)) : -1m*V(tr1))'%(q['VREV'],merk,q['TREV']+1),'Ctr1 tr1 0 1n IC=0',
        'Bld1 0 ld1 I=(time>0.4u ? (((V(tr1)>%g || V(ld1)>0.5) && V(tfw)<2.0) ? 10m*(1-V(ld1)) : -10m*V(ld1)) : -10m*V(ld1))'%q['TREV'],'Cld1 ld1 0 100p IC=0','Rld1 ld1 0 1e6',
        'BDG dg Q456S I=V(ld1)*%g*tanh(V(dg,Q456S)/1.2)'%q['IDG'],'VDH dgh Q456S %g'%(vg4 if ein else 0),'RDH dgh dg 20k',
        # Vorwärtserkennung: V(A)-V(C) > 177 mV für 2 us -> DGATE wird mit 18,5 mA wieder aufgesteuert (SNOSDF6 S. 8)
        'Btfw 0 tfw I=(time>0.4u ? (V(vacf)>0.177 ? 0.5m*(1+tanh((3-V(tfw))*8)) : -50m*tanh(V(tfw)/0.02)) : -1m*V(tfw))','Ctfw tfw 0 1n IC=0','Bdgf Q456S dg I=(V(tfw)>2.0 ? 9.25m*(1+tanh((%g-V(dg,Q456S))/0.3)) : 0)'%q['VG4']]
    # Systembus
    z+=['XC408 C408_1 C408_2 CX7S CN=%g KC=%g ESR=%g'%(q['C408N'],q['KCS'],q['ESR408']),'XC409 C4910_1 C4910_2 CX7S CN=%g KC=%g ESR=%g'%(q['C408N'],q['KCS'],q['ESR408']),'XC410 C4910_1 C4910_2 CX7S CN=%g KC=%g ESR=%g'%(q['C408N'],q['KCS'],q['ESR408'])]
    if q['D2']!='fehlt': z+=['XD2 D2_1 %s PTVS43 VBR=%g RDZ=%g'%('D2_2' if q['D2']=='breit' else 'd2g',q['VBR2'],q['RDZ'])]
    z+=['LD404 D404_2 d404a 2n','RLD404 D404_2 d404a 20','DD404 d404a D404_1 %s area=%g'%(q['D404'],q['N404'])]
    if q['D404b']: ar,l=q['D404b']; z+=['LD4b C4910_2 d4b %g'%l,'DD4b d4b C4910_1 STPS3H100 area=%g'%ar]
    if q['BULK']: c,esr,l,rd=q['BULK']; z+=['LCB CB_1 cb1 %g'%l,'RLCB CB_1 cb1 20','RCB cb1 cb2 %g'%(esr+rd),'CCB cb2 CB_2 %g'%c]
    if q['CX']: n,c,typ,esr=q['CX']; z+=['XCX%d CX_1 CX_2 %s CN=%g KC=%g ESR=%g'%(k,typ,c,q['KCS'],esr) for k in range(n)]
    # RSH2, Q7..Q10, Gate-Netz, U2
    z+=['RRSH2 RSH2_1 rs2m 0.5m','LRSH2 rs2m RSH2_4 %g'%q['LSH2'],'XQ7 Q7D g7 Q7S FET1R4 '+q['FET7'],'XQ8 Q8D g8 Q8S FET1R4 '+F8,'XQ9 Q9D g9 Q9S FET1R4 '+q['FET7'],'XQ10 Q10D g10 Q10S FET1R4 '+q['FET7']]
    z+=['R%d gd g%d %g'%(k,k,q['RG']) for k in (7,8,9,10)]+['C400 gd c400 %g'%q['C400'],'R400 c400 U2GND %g'%q['R400'],'D415 src gd BZT15']
    if q['motion']: z+=['VBST bst src %g'%q['VBST'],'R34 bst gd %g'%q['R34']]
    else: z+=['R34 gd src 1meg']
    t2=q['toff2']; z+=['Vpe pe 0 '+('PWL(0 0 %g 0 %g 1)'%(t2,t2+25e-9) if t2 is not None else ('0' if q['motion'] else '1')),'Bpx pdx 0 V=max(V(pe),V(lp2))','BPD gd src I=V(pdx)*%g*tanh(V(gd,src)/%g)'%(q['IPD'],q['IPD']*q['RPD'])]
    if q['FCS2']: z+=['RFN2 csn2l csn2 %g'%q['FCS2'][0],'RFP2 csp2l csp2 %g'%q['FCS2'][0],'CFN2 csn2 U2GND %g'%q['FCS2'][1],'CFP2 csp2 U2GND %g'%q['FCS2'][1]]
    z+=['R32 csp2 iscp2 2740','C12 iscp2 csn2 %g'%q['C12'],'IISCP2 iscp2 0 15.6u','R30 csp2 cspp2 100','C11 cspp2 csn2 %g'%q['C11'],'Cq1 cspp2 U2GND 10p','Cq2 csn2 U2GND 10p',
        'Bsc2 0 ts2 I=(time>0.4u ? (V(iscp2,csn2)>%g ? 0.5m*(1+tanh((%g-V(ts2))*8)) : -50m*tanh(V(ts2)/0.02)) : -1m*V(ts2))'%(q['THSC2'],q['TSC2']+1),'Cts2 ts2 0 1n IC=0',
        'Blp2 0 lp2 I=(time>0.4u ? ((V(ts2)>%g || V(lp2)>0.5) ? 40m*(1-V(lp2)) : -10m*V(lp2)) : -10m*V(lp2))'%q['TSC2'],'Clp2 lp2 0 1n IC=0','Rlp2 lp2 0 1e6']
    # Motorbus
    z+=['XC312 C312_1 C312_2 ELKO CE=%g ESR=%g ESL=%g'%(q['CE'],q['ESRE'],q['ESLE']),'XC313 C313_1 C313_2 ELKO CE=%g ESR=%g ESL=%g'%(q['CE'],q['ESRE'],q['ESLE']),'XD60 D60_1 D60_2 SMCJ43 VBR=%g'%q['VBR60']]
    for n,a,b,L,Rk,C,E,I in (('3','J3','J4',q['LK3'],q['RK3'],q['C3'],q['ESR3'],q['I3']),('5','J5','J6',q['LK3'],q['RK3'],q['C5'],q['ESR3'],q['I5']),('8','J8_1','J8_2',q['LK8'],q['RK8'],q['C8'],q['ESR8'],q['I8'])):
        z+=['LK%s %s a%s1 %g'%(n,a,n,L),'RK%s a%s1 a%s2 %g'%(n,n,n,Rk),'BL%s a%s2 %s I=%g*tanh(V(a%s2,%s)/3)'%(n,n,b,I,n,b)]+(['RE%s a%s2 a%s3 %g'%(n,n,n,E),'CA%s a%s3 %s %g'%(n,n,b,C)] if q['antriebe'] else ['RE%s a%s2 %s 1e5'%(n,n,b)])
    if q['u30']: z+=['Lu30 J12_1 u30a 10n','Ru30 u30a u30in %g'%(q['U30R'][0] if q['U30R'] else 5e-3),'C300 u30in c300m 0.54u','RC300 c300m Q40S 8m','D64 v10 u30in BAT46','C10V v10 Q40S 9.5u IC=10','R10V v10 Q40S 2.2k','BU30 u30in v10 I=0.12*(tanh((9.99-V(v10,Q40S))*5)+1)/2*(tanh(V(u30in,v10)-1.5)+1)/2']
    if q['u30'] and q['U30R'] and q['U30R'][1]: z+=['DU30 Q40S u30in PMEG10020']
    if q['R415']: c,typ,r,l=q['R415']; z+=['L415 R415_1 r415a %g'%l]+(['XC415 r415a r415b %s CN=%g'%(typ,c),'R415 r415b R415_2 %g'%r] if typ!='diode' else ['DD415 R415_2 r415a PMEG10020 area=%g'%c])
    # eFuses
    for n,te,tg,iol,Lk,Rk,Lw,Rw,Cw,P,rob in (('3','C21','U3GND',q['IOL3'],q['LK9'],q['RK9'],q['LPC'],q['RPC'],q['CPC'],q['PPC'],'J9'),('4','C26','U4GND',q['IOL4'],q['LK10'],q['RK10'],q['L5V'],q['R5V'],q['C5V'],q['P5V'],'J10')):
        cn,ct,cr=q['CEF']
        z+=['LCE%s %s_1 ce%sa %g'%(n,te,n,q['LCEF']),'RCE%s ce%sa ce%sb %g'%(n,n,n,cr+8e-3),'XCE%s ce%sb %s_2 %s CN=%g KC=%g'%(n,n,te,ct,cn,q['KC1']),'LIN%s %s_1 in%s %g'%(n,te,n,q['LPIN']),
            'R43%s in%s ov%s 402k'%(n,n,n),'R44%s ov%s %s 10k'%(n,n,tg),'C44%s ov%s %s %g'%(n,n,tg,q['COVP']+20e-12),
            'Vch%s in%s ic%s 0'%(n,n,n),'Bch%s ic%s out%s I=V(ilm%s)*tanh(V(in%s,out%s)/(%g*max(V(ilm%s),1m)))'%(n,n,n,n,n,n,q['RON'],n),'DB%s out%s in%s DBEF'%(n,n,n),
            'Bih%s 0 ih%s I=(V(of%s)<0.5 ? 0.1*(max(I(Vch%s),0)-V(ih%s)) : 0)'%(n,n,n,n,n),'Cih%s ih%s 0 1n'%(n,n),'Rih%s ih%s 0 1e9'%(n,n),'Brm%s 0 rm%s I=(V(of%s)>0.5 ? %g : -10m*V(rm%s))'%(n,n,n,1e-9/(q['TFALL']*1e-6),n),'Crm%s rm%s 0 1n IC=0'%(n,n),'Rrm%s rm%s 0 1e7'%(n,n),
            'Bilm%s ilm%s 0 V=(1-V(of%s))*150+V(of%s)*V(ih%s)*max(0,1-V(rm%s))+2m'%(n,n,n,n,n,n),
            'Btf%s 0 tf%s I=(time>0.4u ? (I(Vch%s)>%g ? 0.5m*(1+tanh((%g-V(tf%s))*8)) : -50m*tanh(V(tf%s)/0.02)) : -1m*V(tf%s))'%(n,n,n,3*iol,q['TFT']+1,n,n,n),'Ctf%s tf%s 0 1n IC=0'%(n,n),'Bts%s 0 tq%s I=(time>0.4u ? (I(Vch%s)>45 ? 0.5m*(1+tanh((%g-V(tq%s))*8)) : -50m*tanh(V(tq%s)/0.02)) : -1m*V(tq%s))'%(n,n,n,q['TSCP']+1,n,n,n),'Ctq%s tq%s 0 1n IC=0'%(n,n),
            'Btb%s 0 tb%s I=(time>0.4u ? (V(in%s,out%s)<-15m ? 0.5m*(1+tanh((%g-V(tb%s))*8)) : -50m*tanh(V(tb%s)/0.02)) : -1m*V(tb%s))'%(n,n,n,n,q['TRCB']+1,n,n,n),'Ctb%s tb%s 0 1n IC=0'%(n,n),'Bto%s 0 to%s I=(time>0.4u ? (V(ov%s,%s)>1.2 ? 0.5m*(1+tanh((%g-V(to%s))*8)) : -50m*tanh(V(to%s)/0.02)) : -1m*V(to%s))'%(n,n,n,tg,q['TOVP']+1,n,n,n),'Cto%s to%s 0 1n IC=0'%(n,n)]
        z+=['Bof%s 0 of%s I=(time>0.4u ? ((V(tf%s)>%g || V(tq%s)>%g || V(tb%s)>%g || V(to%s)>%g || V(of%s)>0.5) ? 10m*(1-V(of%s)) : -10m*V(of%s)) : -10m*V(of%s))'%(n,n,n,q['TFT'],n,q['TSCP'],n,q['TRCB'],n,q['TOVP'],n,n,n,n),'Cof%s of%s 0 100p IC=0'%(n,n),'Rof%s of%s 0 1e6'%(n,n)]
        if q['CPIN']: z+=['XCPI%s in%s %s CX7R CN=%g KC=%g ESL=1.2n'%(n,n,tg,q['CPIN'],q['KC1'])]
        if q['KIN']: z+=['LKI%s in%s ki%s %g'%(n,n,n,q['KIN'][1]),'XKI%s ki%s %s PTVS43 VBR=%g RDZ=%g'%(n,n,tg,q['KIN'][0] or q['VBR2'],q['KIN'][2])]
        z+=['XCO%s out%s %s CX7S CN=1u KC=1 ESR=8m ESL=2n'%(n,n,tg),'LDO%s %s do%s 5n'%(n,tg,n),'DO%s do%s out%s PMEG10020'%(n,n,n)]
        if q['wandler']: z+=(['DKA%s out%s kd%s DKABEL'%(n,n,n),'RKA%s out%s kd%s 1e6'%(n,n,n)] if q['DKAB'] else [])+['LKW%s %s w%s1 %g'%(n,('kd'+n) if q['DKAB'] else 'out'+n,n,Lk+Lw),'RKW%s w%s1 w%s %g'%(n,n,n,Rk+Rw),'CW%s w%s %s %g'%(n,n,tg,Cw),'BW%s w%s %s I=%g*V(w%s,%s)/(V(w%s,%s)^2+9)'%(n,n,tg,P,n,tg,n,tg)]
        else: z+=['RW%s out%s %s 1e5'%(n,n,tg)]
    z+=['.model DKABEL D(IS=2e-5 N=1.05 RS=15m CJO=800p M=0.45 VJ=0.5)','.model DBEF D(IS=1e-9 N=1.05 RS=8m TT=0 CJO=600p M=0.4 VJ=0.7)']
    # U11: Eingänge hinter R (bzw. mit C nach Masse), Schutzstruktur gegen Masse ab -0,3..-0,6 V nicht modelliert
    r11,c11=q['u11']; z+=['R224 RSH1_4 in11n %g'%r11,'R223 RSH1_1 in11p %g'%r11,'C241 in11p in11n 100n','R225 Q123D in11b %g'%r11,'C242 in11b J2 10n']
    if c11: z+=['C11a in11n J2 %g'%c11,'C11b in11p J2 %g'%c11,'C11c in11b J2 %g'%c11]
    if q['CSR']: # Reihenwiderstände und Klemmdioden an C, CS- und VS von U1
        z+=['DCc U1GND cpin PMEG10020']
    # Fehler
    if q['fehler']:
        ort={'J3':('J3','J4'),'J5':('J5','J6'),'arm':('a32','J4'),'J8':('J8_1','J8_2'),'J9':('out3','U3GND'),'J10':('out4','U4GND'),'SYS':('C4910_1','C4910_2'),'SYSQ':('CT','C4910_2'),'AKKU':('J1','J2'),'KAB':('J3','J4')}[q['fehler']]
        a=ort[0]
        if q['fehler'] in ('KAB','J9','J10','J8') and q['LKF']>0: z+=['LKX %s kx1 %g'%(ort[0],q['LKF']),'RKX kx1 kx2 %g'%q['RKF']]; a='kx2'
        z+=['SF %s fx fc 0 SWF'%a,'.model SWF SW(VT=0.5 VH=0.1 RON=%g ROFF=1e6)'%q['RF'],'LFX fx %s %g'%(ort[1] if not q['CKF'] else 'fy',max(q['LF'],1e-9)),'VFC fc 0 '+('1' if q['tF']<=0 else 'PWL(0 0 %g 0 %g 1)'%(q['tF'],q['tF']+10e-9))]
        if q['CKF']: z+=['CKX fy %s %g IC=0'%(ort[1],q['CKF']),'RCKX fy %s 1e5'%ort[1]]
    z+=q['extra']
    U=q['U0']; vb=(U if q['motion'] else 0.0) if q['VBUS0'] is None else q['VBUS0']; us=U if q['ton_haupt'] else 0.0; ns={}
    for t in T:
        r=PL.ref[t]; w={'J1':U,'RSH1_4':U,'Q123S':us,'Q456D':us,'RSH2_4':us,'Q7S':vb if q['motion'] else 0.0,'Q9D':vb,'J2':0.0,'Q40D':vb}[r]
        for x in (t,t+'_m',t+'_n',r): ns[x]=w
        for k in range(8):
            if any(('%s_h%d'%(t,k)) in y for y in z[:900]): ns['%s_h%d'%(t,k)]=w
    ns.update(ocv=U,oq1=U,vs=U,c1a=U,c1r=U,csn1=U,csp1=U,iscp1=U,cspp1=U,apin=us,outpin=us,cpin0=us,cpin=us,cap=U+12.7,hg=us+q['VG1']*q['ton_haupt'],hg1=us+q['VG1']*q['ton_haupt'],dg=us+vg4*q['ton_haupt'],dg1=us+vg4*q['ton_haupt'],hgh=us+q['VG1']*q['ton_haupt'],dgh=us+vg4*q['ton_haupt'],rs1m=U,rs2m=us,csn2=us,csp2=us,csn2l=us,csp2l=us,csn1l=U,csp1l=U,ki3=us,ki4=us,kd3=us-.3,kd4=us-.3,cspp2=us,iscp2=us,
        src=vb,gd=vb+q['VBST']*q['motion'],bst=vb+q['VBST'],g7=vb+q['VBST']*q['motion'],g8=vb+q['VBST']*q['motion'],g9=vb+q['VBST']*q['motion'],g10=vb+q['VBST']*q['motion'],in3=us,in4=us,out3=us,out4=us,w3=us,w4=us,a31=vb,a32=vb,a33=vb,a51=vb,a52=vb,a53=vb,a81=vb,a82=vb,a83=vb,v10=min(10,vb),u30in=vb,Q456Dx=us,Q456Dy=us,cb1=us,cb2=us,ov3=us/41.2,ov4=us/41.2,ilm3=150,ilm4=150,ic3=us,ic4=us)
    # innere Knoten der Teilschaltungen
    nl={k.lower():v for k,v in ns.items()}; g=lambda n: nl.get(n.lower(),0.0)
    for x in z:
        w=x.split()
        if x[0]!='X': continue
        nm=w[0].lower(); ty=next(a for a in w[1:] if a in ('FET1R4','BANK1R0','PTVS43','PTVSU','SMCJ43','CX7S','CX7R','ELKO')); kn=w[1:w.index(ty)]
        if ty in ('FET1R4','BANK1R0'): nl.update({nm+'.di':g(kn[0]),nm+'.gi':g(kn[1]),nm+'.si':g(kn[2])})
        elif ty in ('CX7S','CX7R','ELKO'): nl.update({nm+'.a1':g(kn[0]),nm+'.a2':g(kn[0])})
        elif ty in ('PTVS43','PTVSU'): nl.update({nm+'.ai':g(kn[0]),nm+'.x1':g(kn[1])+q['VBR1'],nm+'.y1':g(kn[1]),nm+'.x2':g(kn[0])+q['VBR1'],nm+'.y2':g(kn[0])})
        else: nl.update({nm+'.ki':g(kn[0]),nm+'.x':g(kn[1])+q['VBR60'],nm+'.y':g(kn[1])})
    txt=' '.join(z).lower(); da=set(re.findall(r'[a-z0-9_]+',txt)); ns=[(k,v) for k,v in nl.items() if '.' in k or k in da]
    for k in range(0,len(ns),12): z.append('.nodeset '+' '.join('v(%s)=%.4g'%kv for kv in ns[k:k+12]))
    return z,T,q
SAVE=['v(vs)','v(vsp)','v(U1GND)','v(csn1)','v(cspp1)','v(iscp1)','v(apin)','v(cpin)','v(cpin0)','v(outpin)','v(cap)','v(J1)','v(D1_1)','v(D1_2)','v(RSH1_1)','v(RSH1_4)','v(in11p)','v(in11n)','v(in11b)','v(Q123D)','v(Q123S)','v(Q456S)','v(Q456Dx)','v(hg1)','v(hg)','v(dg)','v(dg1)','v(vacf)','v(ld1)','v(lh1)','v(ts1)',
 'v(C4910_1)','v(C4910_2)','v(C408_1)','v(C408_2)','v(D2_1)','v(CT)','v(csn2)','v(cspp2)','v(U2GND)','v(src)','v(gd)','v(Q7D)','v(Q8D)','v(Q7S)','v(Q8S)','v(Q9S)','v(Q10S)','v(Q9D)','v(Q10D)','v(g7)','v(g8)','v(lp2)','v(ts2)','v(J3)','v(J4)','v(C312_1)','v(C312_2)','v(D60_1)','v(D60_2)',
 'v(in3)','v(out3)','v(U3GND)','v(in4)','v(out4)','v(U4GND)','v(of3)','v(of4)','v(ov3)','v(to3)','v(u30in)','v(v10)','v(Q40S)','v(cb2)','v(CB_2)','v(w3)','v(w4)',
 'i(LQ)','i(VP_D1_1)','i(VP_D2_1)','i(VP_D404_1)','i(VP_RSH1_1)','i(VP_RSH2_1)','i(VP_Q7D)','i(VP_Q8D)','i(VP_Q456S)','i(VP_C312_1)','i(VP_C21_1)','i(VP_C26_1)','i(Vch3)','i(Vch4)','i(LCB)','i(VP_J3)','i(VP_C4910_1)','i(LIN)','i(LDK)','i(VP_Q123D)']
OPTS=['method=gear maxord=2 reltol=2e-3 abstol=1e-3 vntol=2e-4 chgtol=1e-12 itl4=60','method=gear maxord=2 reltol=2e-3 abstol=1e-3 vntol=1e-3 chgtol=1e-12 itl4=100','method=trap reltol=3e-3 abstol=2e-3 vntol=1e-3 chgtol=1e-11 itl4=150','method=gear reltol=4e-3 abstol=3e-3 vntol=2e-3 chgtol=1e-11 itl4=200 trtol=7 gmin=1e-9']
def zahl(x): m=re.match(r'([0-9.eE+-]+)([a-z]*)',x); return float(m.group(1))*{'':1,'u':1e-6,'n':1e-9,'m':1e-3,'p':1e-12}[m.group(2)]
def lies(raw):
    b=open(raw,'rb').read(); i=b.index(b'Binary:\n'); h=b[:i].decode('latin1'); nv=int(re.search(r'No\. Variables:\s*(\d+)',h).group(1)); names=[l.split()[1] for l in h.split('Variables:\n')[1].strip().split('\n')[:nv]]
    a=np.frombuffer(b[i+8:],dtype=np.float64); n=len(a)//nv; a=a[:n*nv].reshape(n,nv); return {k:a[:,j] for j,k in enumerate(names)}
def lauf(name,p,tran='2n 40u 0 5n',keep=False,timeout=280,ic=''):
    z,T,q=netz(p); el=[x.split()[0].lower() for x in z if x and x[0] not in '.*+']; dop=sorted({x for x in el if el.count(x)>1}); assert not dop,('doppelte Elemente',dop)
    txt='\n'.join(z).lower(); f=SP+name+'.cir'; raw=SP+name+'.raw'; da=set(re.findall(r'[a-z0-9_]+',txt))
    mess=[m for m in SAVE if re.match(r'[vi]\((.*)\)',m).group(1).lower() in da]; fehl=''
    for o in OPTS:
        t=['* LA1 '+name,'.include '+SP+'LA1_modelle.lib','.options '+o]+z+([('.ic '+ic)] if ic else [])+['.save '+' '.join(mess),'.tran '+tran,'.end']
        open(f,'w').write('\n'.join(t)+'\n')
        if os.path.exists(raw): os.remove(raw)
        try: r=subprocess.run(['ngspice','-b','-r',raw,f],capture_output=True,text=True,timeout=timeout)
        except subprocess.TimeoutExpired: fehl='Zeitgrenze'; continue
        fehl=(r.stdout+r.stderr)[-900:]
        if not os.path.exists(raw): continue
        D=lies(raw)
        if len(D['time'])>10 and D['time'][-1]>0.97*zahl(tran.split()[1]): break
    else: raise RuntimeError(name+': '+fehl)
    if not keep: os.remove(raw)
    D['_q']=q; D['_o']=o; return D
